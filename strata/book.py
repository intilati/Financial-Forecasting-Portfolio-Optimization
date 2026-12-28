"""Point-in-time SEC book. Only a dated Snapshot may enter a model or allocation."""

from dataclasses import dataclass
from pathlib import Path
import json
import pandas as pd
import numpy as np
import exchange_calendars as xc

FUNDS = json.loads(Path("config/funds.json").read_text())
NAMES = list(FUNDS)
N = len(NAMES)
ZONE = "America/New_York"
H = (1, 2, 3, 6)
CAL = xc.get_calendar("XNYS", start="2018-01-01", end="2027-12-31")
START = pd.Period("2019-07", "M")
END = pd.Period("2026-09", "M")
RUNS = {"development": ("2023-01", "2023-12"), "evaluation": ("2024-01", "2026-09")}


def period(s):
    return pd.Period(s, "M")


def ticks(m):
    m = period(m)
    s = CAL.schedule
    prev = s.loc[str(m - 1)]
    prev_close = prev["close"].iloc[-1]
    cut = (prev.index[-2] + pd.Timedelta(hours=18)).tz_localize(ZONE).tz_convert("UTC")
    close = s.loc[str(m), "close"].iloc[-1]
    if not cut < prev_close < close:
        raise ValueError("clock order")
    return cut, prev_close, close


def available(file_day, accepted):
    first = pd.Timestamp(accepted)
    if first.tzinfo is None:
        raise ValueError("acceptance must have an offset")
    last = max(first.tz_convert(ZONE).date(), pd.Timestamp(file_day).date())
    return (
        (pd.Timestamp(last) + pd.Timedelta(days=2)).tz_localize(ZONE).tz_convert("UTC")
    )


def records():
    return pd.read_csv(
        "data/filings.csv", dtype={"accession": str}, float_precision="round_trip"
    )


@dataclass(frozen=True)
class Snapshot:
    through: pd.Period
    released: pd.Timestamp
    x: np.ndarray
    seq: np.ndarray
    risk: np.ndarray
    high: bool
    accessions: tuple


BASE = [
    "last",
    "two",
    "quarter",
    "half",
    "mom",
    "vol",
    "down",
    "draw",
    "ma",
    "strength_fraction",
    "beta",
    "corr",
    "excess",
    "mom_rank",
    "vol_rank",
    "last_rank",
    "quarter_rank",
]
EXTRA = ["year", "stress", "stress_mom", "stress_beta", "age", "age_mom", "age_last"]
DISC = ["net_flow", "log_size", "concentration", "fresh_flow", "fresh_hhi"]
COLUMNS = BASE + EXTRA + DISC


def rank(a):
    from scipy.stats import rankdata

    return 2 * (rankdata(a, axis=-1) - 1) / (a.shape[-1] - 1) - 1


def features(r, meta, m, through):
    """Input r contains only fully released history, ordered oldest first."""
    from sklearn.covariance import ledoit_wolf

    if len(r) < 12:
        raise ValueError("12 months required")
    u = r[-12:]

    def gain(k):
        return (1 + u[-k:]).prod(0) - 1

    q = gain(3)
    mom = (1 + u[:-1]).prod(0) - 1
    vol = u[-6:].std(0, ddof=1)
    p = np.cumprod(1 + u, axis=0)
    market = r.mean(1)
    v = u - u.mean(0)
    z = v.mean(1)
    beta = (z @ v) / max(z @ z, 1e-12)
    corr = (z @ v) / np.maximum(np.linalg.norm(z) * np.linalg.norm(v, axis=0), 1e-12)
    rv = np.lib.stride_tricks.sliding_window_view(market, 3).std(1, ddof=1)
    stress = bool(rv[-1] > np.quantile(rv[:-1][-36:], 0.75))
    age = m.ordinal - through.ordinal - 1
    lag = np.ones(N) * age / 6
    balance = meta.flow_ratio.to_numpy(float)
    hhi = meta.hhi.to_numpy(float)
    a = [
        u[-1],
        gain(2),
        q,
        gain(6),
        mom,
        vol,
        np.square(np.minimum(0, u[-6:])).mean(0) ** 0.5,
        p[-1] / p[-6:].max(0) - 1,
        p[-1] / p[-3:].mean(0) - 1,
        u[-3:].clip(0).sum(0) / np.maximum(abs(u[-3:]).sum(0), 1e-12),
        beta,
        corr,
        q - q.mean(),
        rank(mom),
        rank(vol),
        rank(u[-1]),
        rank(q),
        gain(12),
        np.full(N, float(stress)),
        mom * stress,
        beta * stress,
        lag,
        lag * mom,
        lag * u[-1],
        balance,
        np.log(meta.net_assets.to_numpy(float)),
        hhi,
        balance / max(age, 1),
        hhi / max(age, 1),
    ]
    x = np.column_stack(a)
    seq = np.stack(
        (u, u - market[-12:, None], rank(u), np.minimum(u, 0)), axis=2
    ).transpose(1, 0, 2)
    cov = ledoit_wolf(r[-24:])[0]
    if not np.isfinite(x).all() or x.shape != (N, len(COLUMNS)):
        raise ValueError("features")
    return x, seq, cov, stress


class Book:
    def __init__(self, frame=None, strict=True):
        f = records() if frame is None else frame.copy()
        if f.duplicated(["symbol", "report"]).any() or f.accession.duplicated().any():
            raise ValueError("duplicate fund report or accession")
        if not set(f.symbol) <= set(NAMES):
            raise ValueError("new ticker")
        f["available"] = [available(a, b) for a, b in zip(f.filed, f.accepted)]
        f["period"] = pd.PeriodIndex(f.report, freq="M")
        for a in f.itertuples():
            if [a.series, a.share_class] != FUNDS[a.symbol][:2]:
                raise ValueError("series mismatch")
            if (
                a.period.month % 3
                or str(a.period.end_time.date()) != a.report
                or pd.Timestamp(a.filed) <= pd.Timestamp(a.report)
                or pd.Timestamp(a.accepted).tz_convert(ZONE).date()
                <= pd.Timestamp(a.report).date()
            ):
                raise ValueError("filing time")
        if (
            not np.isfinite(f[["net_assets", "flow_ratio", "hhi"]]).all().all()
            or (f.net_assets <= 0).any()
            or not f.hhi.between(0, 1).all()
        ):
            raise ValueError("invalid fund fields")
        self.rows = f
        self.blocks = []
        self.marks = {}
        self.ready = {}
        for p in pd.period_range(START + 2, END, freq="3M").asfreq("M", "start"):
            g = f[f.period == p].set_index("symbol")
            if set(g.index) != set(NAMES):
                if strict:
                    raise ValueError(f"missing filing for {p}")
                break
            g = g.loc[NAMES]
            a = g.available.max()
            if self.blocks and a <= self.blocks[-1][1]:
                raise ValueError("nonmonotonic joint release")
            u = g[["r1_pct", "r2_pct", "r3_pct"]].to_numpy(float).T / 100
            if not np.isfinite(u).all() or (u <= -1).any():
                raise ValueError("return")
            self.blocks.append((p, a, g, u))
            for j in range(3):
                self.marks[p - 2 + j] = u[j]
                self.ready[p - 2 + j] = a
        if strict and (len(f) != 319 or len(self.marks) != 87):
            raise ValueError("incomplete history")
        self.states = {}
        for m in pd.period_range(START, END, freq="M"):
            cut = ticks(m)[0]
            known = [block for block in self.blocks if block[1] < cut]
            if len(known) < 4:
                continue
            p, a, g, _ = known[-1]
            if p >= m:
                raise ValueError("unavailable statement")
            self.states[m] = Snapshot(
                p,
                a,
                *features(np.vstack([b[3] for b in known]), g, m, p),
                tuple(g.accession),
            )

    def outcome(self, m, h):
        dates = [m + i for i in range(h)]
        if not all(t in self.ready for t in dates):
            raise ValueError("incomplete outcome")
        return np.prod([1 + self.marks[t] for t in dates], axis=0) - 1

    def split(self, m, h):
        cut = ticks(m)[0]
        earlier = [t for t in self.states if t < m]
        dates = [
            t
            for t in earlier
            if t + h - 1 < m and t + h - 1 in self.ready and self.ready[t + h - 1] < cut
        ]
        if not dates:
            raise ValueError("no mature training examples")
        if any(self.states[t].released >= ticks(t)[0] for t in dates):
            raise ValueError("training lookahead")
        y = np.stack([self.outcome(t, h) for t in dates])
        return (
            dates,
            y - y.mean(axis=1, keepdims=True),
            dict(
                first=str(dates[0]),
                last=str(dates[-1]),
                months=len(dates),
                excluded=len(earlier) - len(dates),
                horizon=h,
                latest_label=str(dates[-1] + h - 1),
                available=str(self.ready[dates[-1] + h - 1]),
                cutoff=str(cut),
            ),
        )
