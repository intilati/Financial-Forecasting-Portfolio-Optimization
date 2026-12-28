"""Rebuild each order with physically truncated inputs. Independent cash reconstruction."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
from .book import Book, RUNS, ticks, records, ZONE, H, NAMES
from .study import guard, action, dump
from .learn import fit
from .portfolio import NAMES as POLICIES


def independent_ledger(study):
    err = 0.0
    for k in POLICIES:
        h = np.zeros(len(NAMES))
        cash = 100000.0
        for order, row in zip(study["months"], study["paths"][k], strict=True):
            pre = cash + h.sum()
            trades = np.array(row["transactions"])
            cash -= trades.sum() + abs(trades).sum() * 0.0005
            h += trades
            np.testing.assert_allclose(
                h / h.sum(), order["targets"][k], rtol=0, atol=1e-9
            )
            h *= 1 + np.array(order["outcome"])
            err = max(
                err,
                abs(pre - row["start"]),
                abs(cash),
                abs(h.sum() + cash - row["net"]),
            )
    if err > 1e-6:
        raise ArithmeticError("independent cash audit")
    return err


def audit(root=Path("results")):
    key = guard()
    raw = records()
    # Different expression for the admission test. Both dates must precede yesterday, ET.
    accepted = (
        pd.to_datetime(raw.accepted, utc=True)
        .dt.tz_convert(ZONE)
        .dt.tz_localize(None)
        .dt.normalize()
    )
    filed = pd.to_datetime(raw.filed)
    summaries = {}
    for phase in RUNS:
        baseline = json.loads((root / (phase + ".json")).read_bytes())
        if baseline["run"] != key + "-" + phase:
            raise ValueError("run mismatch")
        previous = {}
        audits = []
        for record in baseline["months"]:
            m = pd.Period(record["month"], freq="M")
            cutoff = ticks(m)[0].tz_convert(ZONE).tz_localize(None).normalize()
            bound = cutoff - pd.Timedelta(days=1)
            public = raw.loc[(filed < bound) & (accepted < bound)].copy()
            view = Book(public, strict=False)
            if m in view.marks or m not in view.states:
                raise AssertionError("outcome disclosed too early")
            # A decision cannot even request a later feature row.
            view.states = {date: s for date, s in view.states.items() if date <= m}
            first = pd.Period(f"{m.year}-01", "M")
            # Fit using a physically separate prefix containing only admissible training outcomes.
            frozen_cut = ticks(first)[0].tz_convert(ZONE).tz_localize(
                None
            ).normalize() - pd.Timedelta(days=1)
            training = Book(
                raw.loc[(filed < frozen_cut) & (accepted < frozen_cut)].copy(),
                strict=False,
            )
            training.states = {
                date: state for date, state in training.states.items() if date <= first
            }
            training.states[m] = view.states[m]
            for h in H:
                dates, _, meta = training.split(first, h)
                if meta != baseline["splits"][str(m.year)][str(h)]:
                    raise AssertionError("label mismatch")
                if not all(d + h - 1 < first for d in dates):
                    raise AssertionError("pending label")
            p, _ = fit(training, first, [m])
            order = action(view.states[m], previous, {k: v[0] for k, v in p.items()}, m)
            for item in ["asof", "available", "cut", "entry", "exit"]:
                if order[item] != record[item]:
                    raise ValueError(item)
            np.testing.assert_allclose(
                order["inputs"], record["inputs"], rtol=0, atol=1e-11
            )
            for k, v in order["v2_votes"].items():
                np.testing.assert_array_equal(v, record["v2_votes"][k])
            delta = max(
                np.max(abs(x - record["targets"][k]))
                for k, x in order["targets"].items()
            )
            if delta > 1e-7:
                raise AssertionError(str(m) + " changed orders")
            for k, v in order["scores"].items():
                np.testing.assert_allclose(v, record["scores"][k], atol=1e-8, rtol=0)
            previous = order["targets"]
            audits.append(
                dict(
                    month=str(m),
                    visible_filings=len(public),
                    last_joint_report=order["asof"],
                    max_weight_error=delta,
                )
            )
            if m.month % 3 == 0:
                print(phase, m, "replayed through this month", flush=True)
        summaries[phase] = dict(
            cash_error_usd=independent_ledger(baseline),
            decisions=audits,
            max_weight_error=max(a["max_weight_error"] for a in audits),
        )
    result = dict(
        run=key, checks=summaries, instruments=len(NAMES), policies=len(POLICIES)
    )
    dump(Path("runs") / key / "audit.json", result)
    print("PASS all month-by-month truncated refits and independent cash checks")
    return result
