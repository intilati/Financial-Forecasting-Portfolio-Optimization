"""Expanding annual estimators. Targets enter via Book.split and inputs via dated states."""

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from .book import rank, H, BASE, COLUMNS, DISC, N


def fit(book, first, test):
    import lightgbm as lgb
    from catboost import CatBoostRegressor
    from xgboost import XGBRanker
    from .temporal import neural
    from threadpoolctl import threadpool_limits

    def design(m):
        return np.stack([book.states[t].x for t in m]).reshape(-1, len(COLUMNS))

    def linear(x, y, penalty):
        return make_pipeline(StandardScaler(), Ridge(alpha=penalty)).fit(x, y)

    B = design(test)
    output = {}
    logs = {}
    with threadpool_limits(limits=1):
        for h in H:
            dates, relative, logs[str(h)] = book.split(first, h)
            X = design(dates)
            y = rank(relative).ravel()
            if h == 1:
                v1 = HistGradientBoostingRegressor(
                    max_iter=100,
                    max_depth=3,
                    learning_rate=0.05,
                    min_samples_leaf=60,
                    l2_regularization=1,
                    early_stopping=False,
                    random_state=42,
                )
                v1.fit(X[:, : len(BASE)], relative.ravel())
                output["v1"] = v1.predict(B[:, : len(BASE)]).reshape(-1, N)
                for k, j in [("price", len(COLUMNS) - len(DISC)), ("v3", len(COLUMNS))]:
                    reg = linear(X[:, :j], y, 200)
                    output[k] = reg.predict(B[:, :j]).reshape(-1, N)
                    if k == "v3":
                        output["components"] = (
                            reg[0].transform(B) * reg[1].coef_
                        ).reshape(len(test), N, -1)
                        output["intercept"] = np.full(len(test), reg[1].intercept_)
                        output["coefficients"] = np.tile(reg[1].coef_, (len(test), 1))
                        output["relative_ridge"] = (
                            linear(X, relative.ravel(), 200).predict(B).reshape(-1, N)
                        )
                        output["historical"] = np.tile(relative.mean(0), (len(test), 1))
            # The earlier model sees only price and age features, with no new fund fields.
            A = X[:, : -len(DISC)]
            T = B[:, : -len(DISC)]
            xgb = XGBRanker(
                tree_method="hist",
                objective="rank:pairwise",
                learning_rate=0.06,
                max_depth=3,
                n_estimators=40,
                n_jobs=1,
                reg_lambda=4,
                random_state=42,
                lambdarank_num_pair_per_sample=4,
            )
            xgb.fit(
                A, np.rint((y + 1) * 5).astype("int32"), group=np.full(len(dates), N)
            )
            light = lgb.LGBMRegressor(
                n_estimators=55,
                learning_rate=0.05,
                max_depth=3,
                num_leaves=7,
                min_child_samples=100,
                reg_lambda=5,
                n_jobs=1,
                random_state=42,
                verbosity=-1,
                deterministic=True,
                force_col_wise=True,
            )
            light.fit(A, y)
            cat = CatBoostRegressor(
                iterations=45,
                depth=4,
                learning_rate=0.05,
                random_seed=42,
                l2_leaf_reg=8,
                verbose=False,
                allow_writing_files=False,
                thread_count=1,
            )
            cat.fit(A, y)
            for name, values in [
                ("ridge", linear(A, y, 2000).predict(T)),
                ("xgb", xgb.predict(T)),
                ("lgb", light.booster_.predict(T, num_threads=1)),
                ("cat", cat.predict(T, thread_count=1)),
            ]:
                output.setdefault(name, []).append(values.reshape(-1, N))
        for name in ("ridge", "xgb", "lgb", "cat"):
            output[name] = np.stack(output[name], axis=1)
        # The common neural sample is the longest-horizon eligible history.
        dates, _, _ = book.split(first, max(H))
        target = np.stack(
            [rank(np.stack([book.outcome(m, h) for m in dates])) for h in H], axis=2
        )

        def seq(days):
            return np.concatenate([book.states[d].seq for d in days], axis=0)

        for name in ("tcn", "fusion"):
            outputs = [
                neural(seq(dates), seq(test), target.reshape(-1, len(H)), name, seed)
                for seed in (17, 42, 73)
            ]
            output[name] = (
                np.mean(outputs, 0).reshape(len(test), N, len(H)).transpose(0, 2, 1)
            )
            output[name + "_spread"] = (
                np.std(outputs, axis=0).reshape(len(test), N, len(H)).mean((1, 2))
            )
    if not all(np.isfinite(z).all() for z in output.values()):
        raise ArithmeticError("nonfinite forecast")
    return output, logs
