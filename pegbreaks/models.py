"""Hazard models (pooled logit), walk-forward evaluation, cluster bootstrap and in-sample tests."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from . import config as C


def design(f):
    f = f.replace([np.inf, -np.inf], np.nan)
    col = lambda name: f[name] if name in f.columns else pd.Series(np.nan, index=f.index)
    X = pd.DataFrame(index=f.index)
    X["dur"] = np.log1p(f["spell_months"])
    X["dur2"] = X["dur"] ** 2
    X["dep1"] = f["dep1"].fillna(0).clip(-0.2, 0.2)
    X["dev250"] = f["dev250"].clip(-0.3, 0.3)
    X["lvol"] = np.log(f["vol22"] + 1e-4)
    X["res6"] = col("res6").fillna(0).clip(-1, 1)
    X["res_na"] = col("res6").isna().astype(float)
    X["big63"] = np.log1p(f["big63"])
    for m in C.MS:
        X[f"D{m}"] = np.log1p(f[f"D{m}"])
    for b in C.BETAS:
        X[f"S{b}"] = np.log1p(f[f"S{b}"])
    X["W1"], X["W2"] = np.log1p(f["W1"]), np.log1p(f["W2"])
    for code in (4, 7, 8, 10):
        X[f"reg{code}"] = (f["regime_prev"] == code).astype(float)
    for c, lo, hi in (("rer_dev", -0.5, 0.5), ("spread", -20, 50), ("spread_ch3", -20, 20), ("res_dd", -3, 0)):
        X[c] = col(c).clip(lo, hi).fillna(0)
        X[c + "_na"] = col(c).isna().astype(float)
    for c in ("R1", "R2", "E1", "E2"):
        X[c] = np.log1p(col(c).fillna(0))
    X["emp_last"] = col("emp_last").clip(-5, 5).fillna(0)
    for c in ("cont_region3", "cont_global3", "cont_anchor3", "past_breaks_60"):
        X[c] = np.log1p(col(c).fillna(0).clip(lower=0))
    for c, lo, hi in (("vix", 5, 80), ("dollar12", -0.3, 0.3), ("oil12", -1.5, 1.5)):
        X[c] = col(c).clip(lo, hi).fillna(col(c).median() if col(c).notna().any() else 0)
        X[c + "_na"] = col(c).isna().astype(float)
    X["vix"] = np.log(X["vix"].clip(lower=1))
    X["us_rate_ch6"] = col("us_rate_ch6").clip(-5, 5).fillna(0)
    X["ctot12"] = col("ctot12").clip(-0.5, 0.5).fillna(0)
    X["ctot12_na"] = col("ctot12").isna().astype(float)
    return X


BASE = ["dur", "dur2"]
CURRENT = BASE + ["dep1", "dev250", "lvol", "res6", "res_na"]
REG = ["reg4", "reg7", "reg8", "reg10"]
MACRO = CURRENT + ["rer_dev", "rer_dev_na", "spread", "spread_na", "spread_ch3", "res_dd", "res_dd_na"]

# pre-registered comparison (PLAN.md)
PREREG = {
    "M0 duration": BASE,
    "M1 current state": CURRENT,
    "M2 linear memory (m=1)": CURRENT + ["D1"],
    "M3 fatigue (m chosen in training)": None,
    "M3 fatigue m=2": CURRENT + ["D2"],
    "M3 fatigue m=3": CURRENT + ["D3"],
    "M4 short memory (moves >1% in 63 days)": CURRENT + ["big63"],
    "M5 sequence (beta=0.5)": CURRENT + ["S0.5"],
    "M5 sequence (beta=2)": CURRENT + ["S2.0"],
}
# added after the first run: other stress variables and a stronger baseline
EXTENDED = {
    "M1 current state": CURRENT,
    "M6 cycle shape (D1 + D2)": CURRENT + ["D1", "D2"],
    "M6 cycle shape + regime type": CURRENT + REG + ["D1", "D2"],
    "M1 + regime type": CURRENT + REG,
    "M7 macro (real overvaluation, spread, reserve drawdown)": MACRO,
    "M7 + regime type": MACRO + REG,
    "M7 + FX fatigue m=2": MACRO + ["D2"],
    "M7 + reserve cycles, linear (R1)": MACRO + ["R1"],
    "M7 + reserve fatigue (R2)": MACRO + ["R2"],
    "M7 + market pressure now (EMP)": MACRO + ["emp_last"],
    "M7 + pressure over the spell, linear (E1)": MACRO + ["emp_last", "E1"],
    "M7 + pressure over the spell, convex (E2)": MACRO + ["emp_last", "E2"],
}
# additions from the literature, screened after the extensions (see DETAILS.md)
CONTEXT = ["cont_region3", "us_rate_ch6", "ctot12", "ctot12_na"]
LITERATURE = {
    "M7 + regime type": MACRO + REG,
    "+ peg breaks in the same region (contagion)": MACRO + REG + ["cont_region3"],
    "+ peg breaks anywhere": MACRO + REG + ["cont_global3"],
    "+ peg breaks with the same anchor": MACRO + REG + ["cont_anchor3"],
    "+ own breaks in the last 5 years": MACRO + REG + ["past_breaks_60"],
    "+ US 3-month rate, 6-month change": MACRO + REG + ["us_rate_ch6"],
    "+ VIX": MACRO + REG + ["vix", "vix_na"],
    "+ broad dollar, 12-month change": MACRO + REG + ["dollar12", "dollar12_na"],
    "+ oil, 12-month change": MACRO + REG + ["oil12", "oil12_na"],
    "+ commodity terms of trade, 12-month change": MACRO + REG + ["ctot12", "ctot12_na"],
    "M8 = M7 + regime type + regional contagion, US rate, terms of trade": MACRO + REG + CONTEXT,
}
# convex (fatigue) or shape terms against the model without them
PAIRS = [("M6 cycle shape + regime type", "M1 + regime type"),
         ("M7 + FX fatigue m=2", "M7 macro (real overvaluation, spread, reserve drawdown)"),
         ("M7 + reserve fatigue (R2)", "M7 + reserve cycles, linear (R1)"),
         ("M7 + pressure over the spell, convex (E2)", "M7 + pressure over the spell, linear (E1)")]
FINAL = "M8 = M7 + regime type + regional contagion, US rate, terms of trade"   # watchlist model, with FINAL_C
FINAL_C = 0.03


def fit(Xtr, ytr, cols, c_reg):
    mu, sd = Xtr[cols].mean(), Xtr[cols].std().replace(0, 1)
    clf = LogisticRegression(C=c_reg, max_iter=5000).fit((Xtr[cols] - mu) / sd, ytr)
    return lambda Xn: clf.predict_proba((Xn[cols] - mu) / sd)[:, 1], clf.coef_[0] / sd.values


def loglik(y, p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return y * np.log(p) + (1 - y) * np.log(1 - p)


def train_mask(f, Y, horizon=1):
    """Months before year Y whose outcome window of `horizon` months also ends before Y."""
    mnum = (f["month"].dt.year * 12 + f["month"].dt.month - 1).values
    return mnum + horizon - 1 < Y * 12


def calibration(y, p):
    """Intercept and slope of a logit of the outcome on the predicted log odds (1 and 0 when calibrated)."""
    lo = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    r = sm.GLM(y, sm.add_constant(lo), family=sm.families.Binomial()).fit()
    return float(r.params[0]), float(r.params[1])


def walk_forward(f, y, models, c_reg=1e4, first=C.FIRST_TEST_YEAR, last=C.LAST_TEST_YEAR, horizon=1, window=None,
                 trend=False):
    """Each year Y is predicted by models fitted on the months before Y whose outcome window (horizon months) ends
    before Y, so no training label looks into the test year."""
    X = design(f)
    years = f["month"].dt.year.values
    if trend:
        X["trend"] = (years - 2000) / 10.0
        models = {k: (v + ["trend"] if v is not None else v) for k, v in models.items()}
    preds = {k: np.full(len(f), np.nan) for k in models}
    chosen = []
    for Y in range(first, last + 1):
        tr, te = train_mask(f, Y, horizon), years == Y
        if window is not None:
            tr = tr & (years >= Y - window)
        if te.sum() == 0 or y[tr].sum() < 10:
            continue
        for name, cols in models.items():
            if cols is None:                        # choose m on the training window
                best = max((2, 3, 4), key=lambda m: loglik(y[tr], fit(X[tr], y[tr], CURRENT + [f"D{m}"], c_reg)[0](X[tr])).sum())
                preds[name][te] = fit(X[tr], y[tr], CURRENT + [f"D{best}"], c_reg)[0](X[te])
                chosen.append(best)
            else:
                preds[name][te] = fit(X[tr], y[tr], cols, c_reg)[0](X[te])
    return preds, chosen


def gbm_walk_forward(f, y, cols, horizon=1, first=C.FIRST_TEST_YEAR, last=C.LAST_TEST_YEAR):
    """Shallow gradient-boosted trees in the same walk-forward scheme."""
    X = design(f)
    years = f["month"].dt.year.values
    pr = np.full(len(f), np.nan)
    for Y in range(first, last + 1):
        tr, te = train_mask(f, Y, horizon), years == Y
        if te.sum() == 0 or y[tr].sum() < 10:
            continue
        clf = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=200,
                                             l2_regularization=1.0, random_state=0)
        pr[te] = clf.fit(X.loc[tr, cols], y[tr]).predict_proba(X.loc[te, cols])[:, 1]
    return pr


def cluster_boot(diff, clusters, n=C.N_BOOT, seed=0):
    """Sum of a per-month difference with a 95% interval from resampling countries."""
    by = pd.Series(diff).groupby(np.asarray(clusters)).sum()
    draws = np.random.default_rng(seed).integers(0, len(by), size=(n, len(by)))
    tot = by.values[draws].sum(axis=1)
    return by.sum(), np.percentile(tot, 2.5), np.percentile(tot, 97.5)


def evaluate(f, y, models, ref="M1 current state", c_reg=1e4, label="", horizon=1):
    preds, chosen = walk_forward(f, y, models, c_reg, horizon=horizon)
    ok = ~np.isnan(preds[ref])
    yy, base = y[ok], loglik(y[ok], preds[ref][ok])
    rows = []
    for name, p in preds.items():
        ll = loglik(yy, p[ok])
        s, lo, hi = cluster_boot(ll - base, f["country"].values[ok])
        rows.append({"horizon": label, "model": name, "events": int(yy.sum()), "months": int(ok.sum()),
                     "logloss": -ll.mean(), "gain_vs_ref": s, "ci_low": lo, "ci_high": hi,
                     "brier": float(np.mean((p[ok] - yy) ** 2)), "pr_auc": average_precision_score(yy, p[ok])})
    return pd.DataFrame(rows), preds, chosen


def insample(f, y, base_cols, extra):
    """Logit with country-clustered errors: z of the added terms and the likelihood-ratio statistic."""
    X = design(f)
    Z = (X - X.mean()) / X.std().replace(0, 1)
    groups = pd.factorize(f["country"])[0]

    def run(cols):
        return sm.GLM(y, sm.add_constant(Z[cols]), family=sm.families.Binomial()).fit(
            cov_type="cluster", cov_kwds={"groups": groups})
    b, r = run(base_cols), run(base_cols + extra)
    return {"added": "+".join(extra), "lr": 2 * (r.llf - b.llf),
            **{f"z_{c}": r.tvalues[c] for c in extra}}, r
