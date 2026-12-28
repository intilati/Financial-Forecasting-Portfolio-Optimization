"""Pure target policy. Scoring uses a separate ex-post ledger."""

import numpy as np
import scipy.sparse as sp
import clarabel
from .book import N, rank

FEE = 0.0005
CAP = 0.25
NAMES = {
    "v3": "Strata V3",
    "v1": "V1 monthly",
    "v2": "V2 monthly",
    "momentum": "Momentum",
    "equal": "Equal weight",
    "blend": "50/50 blend",
    "off": "Signal off",
    "price": "V3 price only",
}
EQ = np.ones(N) / N


def solve(a, cov, prev, gamma=5, cap=CAP):
    """Minimize tracking risk, linear trades and negative score via a convex QP."""
    n = len(a)
    if cap * n < 1 or np.linalg.eigvalsh(cov).min() < -1e-9:
        raise ValueError("infeasible risk program")
    eye = np.eye(n)
    zero = np.zeros_like(eye)
    A = np.vstack(
        [
            np.r_[np.ones(n), np.zeros(n)],
            np.block([[eye, zero], [-eye, zero], [eye, -eye], [-eye, -eye]]),
        ]
    )
    b = np.r_[1, np.full(n, cap), np.zeros(n), prev, -prev]
    p = sp.block_diag((gamma * cov, zero), format="csc") * 1e4
    q = np.r_[-a, np.full(n, FEE)] * 1e4
    opt = clarabel.DefaultSettings()
    opt.verbose = False
    sol = clarabel.DefaultSolver(
        p,
        q,
        sp.csc_matrix(A),
        b,
        [clarabel.ZeroConeT(1), clarabel.NonnegativeConeT(4 * n)],
        opt,
    ).solve()
    w = np.asarray(sol.x[:n])
    if (
        str(sol.status) != "Solved"
        or not np.isfinite(w).all()
        or min(w) < -1e-8
        or max(w) > cap + 1e-8
        or abs(w.sum() - 1) > 1e-8
    ):
        raise RuntimeError("solver failure " + str(sol.status))
    w = np.maximum(w, 0)
    return w / w.sum()


def center(a):
    return a - np.mean(a)


def signals(pred):
    scores = np.stack(
        [rank(pred[k]) for k in ("ridge", "xgb", "lgb", "cat", "tcn", "fusion")]
    )
    consensus = scores.mean((0, 1))
    sd = scores.std((0, 1))
    return dict(
        v2=0.006 * center(consensus / (1 + 2 * sd)),
        v1=0.5 * center(pred["v1"]),
        v3=0.006 * center(np.clip(pred["v3"], -1, 1)),
        price=0.006 * center(np.clip(pred["price"], -1, 1)),
        off=np.zeros(N),
    )


def decide(state, prev, pred):
    """Signature intentionally omits outcomes, mark-to-market values and realized drift."""
    m = np.zeros(N)
    m[np.argsort(-state.x[:, 4], kind="stable")[:4]] = 0.25
    b = (EQ + m) * 0.5
    score = signals(pred)
    weights = dict(momentum=m, equal=EQ, blend=b)
    for k, a in score.items():
        cov = state.risk
        gamma = 10 if state.high else 5
        before = prev.get(k, np.zeros(N))
        if k == "v1":
            w = solve(a, cov, before, gamma)
        else:
            z = solve(a + gamma * cov @ b, cov, (before - 0.8 * b) / 0.2, gamma)
            w = 0.8 * b + 0.2 * z
        weights[k] = w
    for w in weights.values():
        if not (
            np.isfinite(w).all()
            and abs(w.sum() - 1) < 1e-9
            and w.min() >= 0
            and w.max() <= 0.25000001
        ):
            raise ArithmeticError("invalid target")
    return weights, score


def ledger(weights, returns, cost=FEE):
    """Target-date orders fixed in advance. Solve the exact post-fee budget by bisection."""
    n = len(weights[0])
    if len(weights) != len(returns) or not 0 <= cost < 1:
        raise ValueError("invalid ledger inputs")
    h = np.zeros(n)
    cash = 100000.0
    out = []
    for w, r in zip(np.asarray(weights), np.asarray(returns)):
        if (
            not np.isfinite(w + r).all()
            or min(w) < 0
            or abs(w.sum() - 1) > 1e-8
            or min(r) <= -1
        ):
            raise ValueError("invalid order or return")
        b = h.sum() + cash
        lo, hi = 0.0, b
        for _ in range(60):
            v = (lo + hi) / 2
            if v + cost * abs(v * w - h).sum() > b:
                hi = v
            else:
                lo = v
        trade = v * w - h
        fee = abs(trade).sum() * cost
        cash -= trade.sum() + fee
        h = v * w * (1 + r)
        value = h.sum() + cash
        if abs(cash) > 1e-6 or abs(b - fee - v) > 1e-6:
            raise ArithmeticError("cash error")
        out.append(
            dict(
                start=b,
                net=value,
                fee=fee,
                turn=abs(trade).sum() / b,
                ret=value / b - 1,
                transactions=trade,
            )
        )
    return out
