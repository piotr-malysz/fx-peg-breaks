"""Power and size of the walk-forward test: synthetic events drawn on the real covariates."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from .models import CURRENT, cluster_boot, design, loglik, walk_forward


def simulate(f, settings=(("none", 0.0), ("D2", 0.25), ("D2", 0.5), ("S0.5", 0.5)), reps=12, seed=7):
    X = design(f)
    Z = (X - X.mean()) / X.std().replace(0, 1)
    y_real = f["event"].astype(int).values
    base = sm.GLM(y_real, sm.add_constant(Z[CURRENT]), family=sm.families.Binomial()).fit()
    eta0 = (sm.add_constant(Z[CURRENT]) @ base.params).values
    models = {"M1": CURRENT, "M2": CURRENT + ["D1"], "M3": CURRENT + ["D2"], "M5": CURRENT + ["S0.5"]}
    rng = np.random.default_rng(seed)
    rows = []
    for truth, beta in settings:
        for rep in range(reps):
            eta = eta0 + (0.0 if beta == 0 else beta * Z[truth].values)
            eta += np.log(y_real.mean() / (1 / (1 + np.exp(-eta))).mean())     # keep the real event rate
            y = (rng.random(len(eta)) < 1 / (1 + np.exp(-eta))).astype(int)
            pr, _ = walk_forward(f, y, models)
            ok = ~np.isnan(pr["M1"])
            row = {"truth": truth, "beta": beta, "rep": rep, "events_test": int(y[ok].sum())}
            for a, b in (("M3", "M1"), ("M3", "M2"), ("M5", "M3")):
                s, lo, _ = cluster_boot(loglik(y[ok], pr[a][ok]) - loglik(y[ok], pr[b][ok]), f["country"].values[ok],
                                        n=500, seed=rep)
                row[f"{a}-{b}"], row[f"{a}-{b} significant"] = s, lo > 0
            rows.append(row)
    return pd.DataFrame(rows)
