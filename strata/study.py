"""The trading policy never receives ex-post performance. Fit and score are separate stages."""

import hashlib
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .book import Book, NAMES as TICKERS, RUNS, ticks, rank
from .portfolio import FEE, NAMES, decide, ledger
from .learn import fit
from .sec import atomic, hashfile

LOCK = Path("config/frozen.json")


def digest():
    return {
        k: hashfile(k)
        for k in [
            "PROTOCOL.md",
            "config/funds.json",
            "data/filings.csv",
            "requirements.lock",
        ]
        + [
            "strata/" + k + ".py"
            for k in ["sec", "book", "learn", "temporal", "portfolio", "study"]
        ]
    }


def guard():
    frozen = json.loads(LOCK.read_bytes())
    actual = digest()
    if actual != frozen["hashes"]:
        raise ValueError(
            "Frozen code, configuration or data changed. Restore the supplied files to reproduce published results."
        )
    return hashlib.sha256(json.dumps(actual, sort_keys=True).encode()).hexdigest()[:16]


def encoded(x):
    def clean(v):
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, (np.integer, np.floating)):
            return v.item()
        if isinstance(v, np.bool_):
            return bool(v)
        return str(v)

    return json.dumps(x, default=clean, indent=1, sort_keys=True, allow_nan=False)


def dump(p, v):
    atomic(p, encoded(v))


def cached(book, dates, folder):
    p = folder / (str(dates[0].year) + ".npz")
    ok = p.with_suffix(".json")
    if ok.exists() and p.exists():
        stored = json.loads(ok.read_bytes())
        if stored["sha256"] == hashfile(p) and stored["dates"] == list(map(str, dates)):
            with np.load(p, allow_pickle=False) as f:
                return dict(f), stored["splits"]
    pred, log = fit(book, dates[0], dates)
    buf = io.BytesIO()
    np.savez_compressed(buf, **pred)
    atomic(p, buf.getvalue())
    dump(ok, dict(sha256=hashfile(p), splits=log, dates=list(map(str, dates))))
    return pred, log


def action(state, prior, pred, m):
    cut, start, end = ticks(m)
    if state.released >= cut or state.through >= m:
        raise ValueError("future input rejected")
    targets, scores = decide(state, prior, pred)
    # A raw return is absent from this record until mark-to-market in score().
    return dict(
        month=str(m),
        asof=str(state.through),
        available=str(state.released),
        cut=str(cut),
        entry=str(start),
        exit=str(end),
        age=m.ordinal - state.through.ordinal - 1,
        high=state.high,
        accessions=state.accessions,
        targets=targets,
        scores=scores,
        inputs=state.x,
        components=pred["components"],
        intercept=pred["intercept"],
        coefficients=pred["coefficients"],
        rank_estimate=pred["v3"],
        momentum=state.x[:, 4],
        numeric={k: pred[k] for k in ["relative_ridge", "historical", "v1"]},
        v2_votes={
            k: rank(pred[k]) for k in ["ridge", "xgb", "lgb", "cat", "tcn", "fusion"]
        },
        model_spread={k: pred[k + "_spread"] for k in ["tcn", "fusion"]},
    )


def plan(book, phase, folder):
    dates = pd.period_range(*RUNS[phase], freq="M")
    splits = {}
    tickets = []
    prior = {}
    for year in sorted(set(dates.year)):
        test = dates[dates.year == year]
        pred, splits[str(year)] = cached(book, test, folder)
        for j, m in enumerate(test):
            o = action(book.states[m], prior, {k: v[j] for k, v in pred.items()}, m)
            tickets.append(o)
            prior = o["targets"]
    return tickets, splits


def ce(r):
    return 12 * (r.mean(axis=-1) - 2.5 * r.var(axis=-1, ddof=1))


def interval(a, b, block=3):
    rng = np.random.default_rng(351)
    n = len(a)
    ix = rng.integers(0, n - block + 1, (5000, (n + block - 1) // block))
    idx = (ix[:, :, None] + np.arange(block)).reshape(5000, -1)[:, :n]
    lo, hi = np.percentile((ce(a[idx]) - ce(b[idx])) * 1e4, [2.5, 97.5])
    return dict(effect=(ce(a) - ce(b)) * 1e4, low=lo, high=hi, block=block, draws=5000)


def metrics(records):
    r = np.array([e["ret"] for e in records])
    nav = np.r_[1, np.cumprod(1 + r)]
    if not abs(nav[-1] * 1e5 - records[-1]["net"]) < 1e-6:
        raise ArithmeticError("wealth identity")
    return dict(
        total=nav[-1] - 1,
        growth=nav[-1] ** (12 / len(r)) - 1,
        vol=r.std(ddof=1) * np.sqrt(12),
        sharpe=np.sqrt(12) * r.mean() / r.std(ddof=1)
        if r.std(ddof=1) > 1e-12
        else None,
        dd=(nav / np.maximum.accumulate(nav) - 1).min(),
        ce=ce(r),
        end=records[-1]["net"],
        fees=sum(x["fee"] for x in records),
        turnover=np.mean([x["turn"] for x in records]) * 12,
    )


def ic(a, b):
    x, y = rank(a), rank(b)
    denom = np.linalg.norm(x) * np.linalg.norm(y)
    return (x @ y) / denom if denom > 1e-12 else None


def score(book, tickets, phase, splits, tag):
    perf = {}
    costs = {}
    path = {}
    rs = {}
    for o in tickets:
        m = pd.Period(o["month"], freq="M")
        o["outcome"] = book.marks[m]
        o["outcome_available"] = str(book.ready[m])
        if book.ready[m] <= ticks(m)[2]:
            raise ValueError("invalid outcome time")
        o["ic"] = {
            k: ic(x, o["outcome"])
            for k, x in {**o["scores"], "momentum": o["momentum"]}.items()
        }
    returns = [o["outcome"] for o in tickets]
    for name in NAMES:
        w = [o["targets"][name] for o in tickets]
        path[name] = records = ledger(w, returns)
        rs[name] = np.array([x["ret"] for x in records])
        perf[name] = metrics(records)
        valid = [o["ic"].get(name) for o in tickets if o["ic"].get(name) is not None]
        perf[name]["ic"] = np.mean(valid) if valid else None
        perf[name]["ic_count"] = len(valid)
        costs[name] = {
            str(bp): metrics(ledger(w, returns, bp / 10000))["total"]
            for bp in [0, 5, 10, 25]
        }
    blocks = {
        k: [interval(rs["v3"], rs[k], b) for b in [3, 1, 6]] for k in NAMES if k != "v3"
    }
    rr = np.array(returns)
    relative = rr - rr.mean(axis=1, keepdims=True)
    err = {}
    for name in ["relative_ridge", "historical", "v1", "zero"]:
        pred = (
            np.zeros_like(rr)
            if name == "zero"
            else np.array([x["numeric"][name] for x in tickets])
        )
        z = pred - relative
        err[name] = dict(
            mae=np.mean(abs(z)),
            rmse=np.sqrt(np.mean(z * z)),
            r2=1 - (z * z).sum() / (relative * relative).sum(),
        )
    return dict(
        run=tag + "-" + phase,
        phase=phase,
        metrics=perf,
        splits=splits,
        months=tickets,
        costs=costs,
        paths=path,
        comparisons=blocks,
        numeric=err,
        assets=TICKERS,
        names=NAMES,
        fee=FEE,
    )


def run(phase, root=Path("runs")):
    tag = guard()
    book = Book()
    folder = root / tag
    orders, splits = plan(book, phase, folder)
    dump(folder / (phase + "-orders.json"), orders)
    result = score(book, orders, phase, splits, tag)
    dump(folder / (phase + ".json"), result)
    print(result["run"], len(orders), "monthly allocations", flush=True)
    for k, row in result["metrics"].items():
        print(
            f"{NAMES[k]:20} total {row['total']:8.2%}   max drawdown {row['dd']:8.2%}"
        )
    return result
