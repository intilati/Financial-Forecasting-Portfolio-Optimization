"""Reviewable exports and an offline, pickle-free V3 model per year."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from .book import COLUMNS, Book, RUNS, rank, NAMES as tickers
from .study import guard, dump
from .sec import atomic, hashfile
from .portfolio import NAMES

ROOT = Path("results")


def read(p):
    return json.loads(Path(p).read_bytes())


def verify():
    key = guard()
    manifest = read(ROOT / "manifest.json")
    if key != manifest["run"]:
        raise ValueError("study ID mismatch")
    for k, v in manifest["files"].items():
        if hashfile(ROOT / k) != v:
            raise ValueError("evidence changed: " + k)
    return {p: read(ROOT / (p + ".json")) for p in RUNS}


def export():
    key = guard()
    root = Path("runs") / key
    book = Book()
    models = {}
    tables = {
        n: []
        for n in [
            "performance",
            "paths",
            "forecasts",
            "orders",
            "splits",
            "signals",
            "costs",
            "intervals",
            "calendar",
            "yearly",
        ]
    }
    for phase in RUNS:
        p = phase + ".json"
        s = read(root / p)
        atomic(ROOT / p, (root / p).read_bytes())
        for yr, splits in s["splits"].items():
            for val in splits.values():
                tables["splits"].append(dict(phase=phase, year=yr, **val))
            tr, _, _ = book.split(pd.Period(yr + "-01", freq="M"), 1)
            x = np.vstack([book.states[k].x for k in tr])
            scaler = StandardScaler().fit(x)
            example = next(t for t in s["months"] if t["month"][:4] == yr)
            models[yr] = dict(
                mean=scaler.mean_,
                scale=scaler.scale_,
                beta=example["coefficients"],
                bias=example["intercept"],
                fit=splits["1"]["cutoff"],
            )
        for k in NAMES:
            tables["performance"].append(
                dict(phase=phase, strategy=k, **s["metrics"][k])
            )
            for b, v in s["costs"][k].items():
                tables["costs"].append(dict(phase=phase, strategy=k, bps=b, total=v))
            for values in s["comparisons"].get(k, []):
                tables["intervals"].append(dict(phase=phase, control=k, **values))
            for year in s["splits"]:
                subset = [
                    p["ret"]
                    for o, p in zip(s["months"], s["paths"][k])
                    if o["month"][:4] == year
                ]
                tables["yearly"].append(
                    dict(
                        phase=phase,
                        year=year,
                        months=len(subset),
                        strategy=k,
                        total=np.prod(1 + np.array(subset)) - 1,
                    )
                )
        for j, o in enumerate(s["months"]):
            month = o["month"]
            tag = dict(phase=phase, month=month)
            tables["calendar"].append(
                dict(
                    **tag,
                    **{
                        k: o[k]
                        for k in [
                            "asof",
                            "available",
                            "cut",
                            "entry",
                            "exit",
                            "outcome_available",
                            "high",
                            "age",
                        ]
                    },
                )
            )
            y = models[month[:4]]
            np.testing.assert_allclose(
                replay(y, o["inputs"]), o["rank_estimate"], atol=1e-9, rtol=0
            )
            for k in NAMES:
                v = s["paths"][k][j]
                tables["paths"].append(
                    dict(
                        **tag,
                        strategy=k,
                        **{t: u for t, u in v.items() if t != "transactions"},
                    )
                )
                for i, symbol in enumerate(s["assets"]):
                    tables["orders"].append(
                        dict(
                            **tag,
                            strategy=k,
                            symbol=symbol,
                            weight=o["targets"][k][i],
                            trade_usd=v["transactions"][i],
                        )
                    )
            for i, symbol in enumerate(s["assets"]):
                tables["signals"].append(
                    dict(
                        **tag,
                        symbol=symbol,
                        accession=o["accessions"][i],
                        estimate=o["rank_estimate"][i],
                        score=o["scores"]["v3"][i],
                        realized=o["outcome"][i],
                        **dict(zip(COLUMNS, o["inputs"][i])),
                    )
                )
                tables["forecasts"].append(
                    dict(
                        **tag,
                        symbol=symbol,
                        realized_rank=rank(np.asarray(o["outcome"]))[i],
                        **{k: v[i] for k, v in o["scores"].items()},
                        momentum=o["momentum"][i],
                    )
                )
    dump(ROOT / "models.json", dict(columns=COLUMNS, years=models))
    for name, rows in tables.items():
        atomic(
            ROOT / (name + ".csv"),
            pd.DataFrame(rows).to_csv(
                index=False, float_format="%.12g", lineterminator="\n"
            ),
        )
    atomic(ROOT / "audit.json", (root / "audit.json").read_bytes())
    dump(
        ROOT / "manifest.json",
        dict(
            run=key,
            files={
                p.name: hashfile(p)
                for p in sorted(ROOT.iterdir())
                if p.is_file() and p.name != "manifest.json"
            },
        ),
    )
    verify()


def replay(model, x):
    return (np.array(x) - model["mean"]) / model["scale"] @ model["beta"] + model[
        "bias"
    ]


def predict(month):
    verify()
    study = read(ROOT / "models.json")
    b = Book()
    date = pd.Period(month, freq="M")
    if date not in b.states or str(date.year) not in study["years"]:
        raise ValueError("Choose a month from 2023-01 to 2026-09")
    snap = b.states[date]
    print(
        "Historical decision for",
        str(date),
        "| latest disclosed month",
        snap.through,
        "| standardized rank predictions",
    )
    scores = replay(study["years"][str(date.year)], snap.x)
    for i in np.argsort(-scores):
        print(f"{tickers[i]:5} {scores[i]:+.5f}")
    return scores


def compare(new, stored):
    for k in NAMES:
        for field in ["total", "dd", "growth", "ce"]:
            np.testing.assert_allclose(
                new["metrics"][k][field], stored["metrics"][k][field], rtol=0, atol=1e-6
            )
        np.testing.assert_allclose(
            [o["targets"][k] for o in new["months"]],
            [o["targets"][k] for o in stored["months"]],
            atol=1e-6,
            rtol=0,
        )
    print("All monthly weights and performance checks passed within 0.000001.")
