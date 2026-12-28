from pathlib import Path
import json
import pandas as pd
import numpy as np
import pytest
from strata.evidence import verify, read, replay
from strata.audit import independent_ledger
from strata.portfolio import NAMES
from strata.book import N, Book, period
from strata.sec import hashfile


@pytest.fixture(scope="module")
def release():
    return verify()


def test_records_and_models(release):
    b = Book()
    models = read("results/models.json")["years"]
    for phase, s in release.items():
        assert len(s["months"]) == (12 if phase == "development" else 33)
        assert set(s["metrics"]) == set(NAMES)
        for item in s["months"]:
            p = period(item["month"])
            state = b.states[p]
            np.testing.assert_allclose(item["inputs"], state.x, rtol=0, atol=1e-10)
            np.testing.assert_allclose(
                replay(models[str(p.year)], state.x),
                item["rank_estimate"],
                rtol=0,
                atol=1e-9,
            )
            assert list(state.accessions) == item["accessions"]
            for key, w in item["targets"].items():
                assert (
                    min(w) >= 0
                    and max(w) <= 0.25000001
                    and sum(w) == pytest.approx(1, abs=1e-8)
                )
                if key in ("off", "price", "v2", "v3"):
                    sleeve = (
                        np.array(w) - 0.8 * np.array(item["targets"]["blend"])
                    ) / 0.2
                    assert sleeve.min() > -1e-8 and sleeve.max() <= 0.2500001
            assert np.count_nonzero(item["targets"]["momentum"]) == 4
            np.testing.assert_allclose(item["targets"]["equal"], 1 / N)
            np.testing.assert_allclose(item["scores"]["off"], 0)
            np.testing.assert_allclose(item["outcome"], b.marks[p], rtol=0, atol=1e-10)


def test_all_portfolio_paths(release):
    table = pd.read_csv("results/performance.csv").set_index(["phase", "strategy"])
    assert len(table) == 16
    for p, s in release.items():
        assert independent_ledger(s) < 1e-6
        for k, m in s["metrics"].items():
            path = s["paths"][k]
            total = np.prod([r["ret"] + 1 for r in path]) - 1
            assert 1e5 * (1 + total) == pytest.approx(m["end"], abs=1e-6)
            assert total == pytest.approx(table.loc[(p, k), "total"], abs=1e-9)
            assert (1 + total) ** (12 / len(path)) - 1 == pytest.approx(
                m["growth"], abs=1e-10
            )
            assert all(
                s["costs"][k][a] >= s["costs"][k][b]
                for a, b in [("0", "5"), ("5", "10"), ("10", "25")]
            )
        ci = s["comparisons"]["off"][0]
        assert ci["effect"] == pytest.approx(
            1e4 * (s["metrics"]["v3"]["ce"] - s["metrics"]["off"]["ce"])
        )
        assert ci["draws"] == 5000 and ci["block"] == 3


def test_evidence_audit(release):
    log = read("results/audit.json")
    for p, s in release.items():
        vals = log["checks"][p]
        assert vals["max_weight_error"] <= 1e-7
        assert vals["cash_error_usd"] <= 1e-6
        assert [z["month"] for z in vals["decisions"]] == [
            x["month"] for x in s["months"]
        ]
    assert len(pd.read_csv("results/orders.csv")) == 45 * 8 * 11


def test_evidence_mutation(tmp_path, monkeypatch):
    from strata import evidence

    path = tmp_path / "facts"
    path.write_text("true")
    (tmp_path / "manifest.json").write_text(
        json.dumps({"run": evidence.guard(), "files": {"facts": hashfile(path)}})
    )
    path.write_text("changed")
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="evidence changed"):
        evidence.verify()


def test_public_claims(release):
    s = release["evaluation"]
    for k in ("v3", "v2", "v1", "momentum", "equal"):
        assert f"{s['metrics'][k]['total']:.2%}" in Path("README.md").read_text(
            encoding="utf8"
        )
    assert len(read("config/funds.json")) == 11
