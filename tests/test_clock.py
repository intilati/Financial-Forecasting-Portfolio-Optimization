from dataclasses import replace
import numpy as np
import pandas as pd
import pytest
from strata.book import Book, H, records, ticks, period, available, N, rank
from strata.portfolio import ledger, solve
from strata.study import guard, action, cached
from strata.learn import fit


@pytest.fixture(scope="module")
def book():
    return Book()


def test_digests_and_publication(book):
    assert len(guard()) == 16
    assert (len(book.rows), len(book.blocks), len(book.marks)) == (319, 29, 87)
    assert len(set(book.rows.accession)) == 319
    assert all(a.available > pd.Timestamp(a.accepted) for a in book.rows.itertuples())
    assert available("2024-02-27", "2024-02-27T21:00:00Z") == pd.Timestamp(
        "2024-02-29 05:00Z"
    )
    with pytest.raises(ValueError):
        available("2024-02-27", "2024-02-27 21:00")
    assert available("2024-03-08", "2024-03-09T19:00:00Z") == pd.Timestamp(
        "2024-03-11 04:00Z"
    )


def test_period_end_time_and_embargo(book):
    m = period("2024-01")
    cut, entry, exit = ticks(m)
    assert (cut, entry, exit) == tuple(
        pd.Timestamp(x)
        for x in ["2023-12-28 23:00Z", "2023-12-29 21:00Z", "2024-01-31 21:00Z"]
    )
    assert book.states[m].through == period("2023-09")
    for yr in range(2023, 2027):
        first = period(f"{yr}-01")
        for h in H:
            tr, rel, log = book.split(first, h)
            assert rel.shape == (len(tr), N)
            assert all(
                (d + h - 1) < first and book.ready[d + h - 1] < ticks(first)[0]
                for d in tr
            )
            assert log["excluded"] >= 3
            assert pd.Timestamp(log["available"]) < pd.Timestamp(log["cutoff"])
            np.testing.assert_allclose(rel.sum(axis=1), 0, atol=1e-12)


def test_all_inputs_lag(book):
    for m, state in book.states.items():
        cut, start, end = ticks(m)
        assert state.released < cut < start < end < book.ready[m]
        assert (
            max(book.rows.loc[book.rows.accession.isin(state.accessions), "available"])
            == state.released
        )
        assert len(state.accessions) == N
        assert state.seq.shape == (N, 12, 4)
        np.testing.assert_array_equal(state.seq[:, -1, 0], book.marks[state.through])
        assert not np.shares_memory(state.x, book.marks[m])


def test_duplicate_missing_or_changed():
    f = records()
    with pytest.raises(ValueError, match="duplicate"):
        Book(pd.concat([f, f.iloc[[0]]]))
    with pytest.raises(ValueError, match="missing"):
        Book(f.iloc[1:])
    f.loc[0, "symbol"] = "other"
    with pytest.raises(ValueError, match="ticker"):
        Book(f)
    f = records()
    f.loc[0, "r1_pct"] = -100.0
    with pytest.raises(ValueError, match="return"):
        Book(f)
    f = records()
    f.loc[0, "share_class"] = "wrong"
    with pytest.raises(ValueError, match="series"):
        Book(f)


def test_single_late_series_holds_all(book):
    f = records()
    ix = f[(f.report == "2023-09-30") & (f.symbol == "XLK")].index[0]
    f.loc[ix, "filed"] = "2023-12-28"
    new = Book(f)
    m = period("2024-01")
    assert book.states[m].through == period("2023-09")
    assert new.states[m].through == period("2023-06")
    assert len(new.split(m, 1)[0]) == len(book.split(m, 1)[0]) - 3


def test_same_day_is_blocked(book):
    m = period("2024-02")
    with pytest.raises(ValueError, match="future"):
        action(replace(book.states[m], released=ticks(m)[0]), {}, {}, m)


def test_real_future_alteration_and_refit(book):
    f = records()
    # Alter every field consumed by training from Q4 2023 on, including unpublished 2023 data.
    mask = f.report >= "2023-12-31"
    rng = np.random.default_rng(8901)
    for c in ["r1_pct", "r2_pct", "r3_pct"]:
        f.loc[mask, c] = rng.normal(0, 15, mask.sum())
    f.loc[mask, "net_assets"] *= 1.3
    f.loc[mask, "hhi"] = 0.9
    f.loc[mask, "flow_ratio"] = -0.25
    alt = Book(f)
    test = pd.period_range("2024-01", "2024-05", freq="M")
    p0, _ = fit(book, test[0], test)
    p1, _ = fit(alt, test[0], test)
    assert not np.allclose(book.marks[test[0]], alt.marks[test[0]])
    prior = {}
    for j, m in enumerate(test[:2]):
        for k in p0:
            np.testing.assert_allclose(p0[k][j], p1[k][j], rtol=0, atol=1e-9)
        original, changed = [
            action(b.states[m], prior, {k: v[j] for k, v in p.items()}, m)
            for p, b in [(p0, book), (p1, alt)]
        ]
        for k in original["targets"]:
            np.testing.assert_allclose(
                original["targets"][k], changed["targets"][k], atol=1e-9, rtol=0
            )
        prior = original["targets"]
    assert not np.allclose(p0["v3"][-1], p1["v3"][-1])
    assert np.allclose(p0["v3"], p0["components"].sum(2) + p0["intercept"][:, None])


def test_compounding_entry_fee_and_drift():
    r = np.array([[0.2, 0], [0, 0]])
    w = [np.ones(2) / 2] * 2
    rows = ledger(w, r, 0)
    assert rows[0]["net"] == pytest.approx(110000)
    assert rows[1]["turn"] == pytest.approx(1 / 11)
    rows = ledger(w, r)
    assert rows[0]["fee"] == pytest.approx(100000 * 0.0005 / 1.0005)
    assert rows[0]["net"] == pytest.approx(110000 / 1.0005)
    assert rows[1]["fee"] == pytest.approx(abs(rows[1]["transactions"]).sum() * 0.0005)
    with pytest.raises(ValueError):
        ledger([np.ones(2)], r[:1])


def test_symmetric_infeasible_and_ties():
    z = np.zeros(N)
    np.testing.assert_allclose(solve(z, np.eye(N), z), 1 / N)
    assert np.isfinite(solve(z, np.zeros((N, N)), z)).all()
    with pytest.raises(ValueError):
        solve(z, np.eye(N), z, cap=0.05)
    np.testing.assert_allclose(rank(z), z)


def test_cache_recovers(book, tmp_path):
    months = pd.period_range("2023-01", "2023-03", freq="M")
    p, _ = cached(book, months, tmp_path)
    (tmp_path / "2023.npz").write_bytes(b"interrupted")
    q, _ = cached(book, months, tmp_path)
    for k in p:
        np.testing.assert_allclose(p[k], q[k], atol=1e-10)
