"""Full study: events, pre-registered test, sensitivity, extensions, power, oil exporters and the current watchlist."""
import sys
import time

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.metrics import average_precision_score

from . import config as C
from . import data, features, models, panel, power

BLUE, ORANGE, GREY, INK, INK2 = "#257de0", "#f47230", "#bdbdbd", "#191919", "#666666"
OIL = ["Russia", "Kazakhstan", "Saudi Arabia", "United Arab Emirates", "Oman", "Qatar", "Kuwait", "Bahrain", "Algeria",
       "Trinidad and Tobago", "Azerbaijan", "Nigeria", "Angola"]


class Tee:
    def __init__(self, path):
        self.f, self.out = open(path, "w"), sys.stdout

    def write(self, s):
        self.f.write(s)
        self.out.write(s)

    def flush(self):
        self.f.flush()
        self.out.flush()


def fmt(df):
    return df.to_string(index=False, float_format=lambda v: f"{v:.4f}" if abs(v) < 0.1 else f"{v:.2f}")


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(GREY)
    ax.spines["bottom"].set_color(GREY)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="x", color="#eeeeee", lw=0.6)


def fig_gains(pre, pairs, path):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), gridspec_kw={"width_ratios": [1, 1]})
    left = pre[(pre.horizon == "3 months") & ~pre.model.isin(["M1 current state", "M0 duration"])].iloc[::-1]
    right = pairs[(pairs.horizon == "3 months") & (pairs.penalty_C == pairs.penalty_C.max())].iloc[::-1]
    short = {"M6 cycle shape + regime type": "cycle shape (D1+D2) vs none, with regime type",
             "M7 + FX fatigue m=2": "FX-path fatigue (m=2) vs none, macro model",
             "M7 + reserve fatigue (R2)": "reserve-path fatigue (m=2) vs linear (m=1)",
             "M7 + pressure over the spell, convex (E2)": "market-pressure fatigue (squared) vs linear"}
    panels = ((left, left.model, left.gain_vs_ref, "Pre-registered: memory of the exchange-rate path, vs M1"),
              (right, right.model.map(short), right.gain, "Added later: convex term vs its linear counterpart"))
    for ax, (d, labels, gain, title) in zip(axes, panels, strict=True):
        yy = np.arange(len(d))
        col = [BLUE if any(k in m for k in ("fatigue", "convex", "sequence")) else INK2 for m in d.model]
        ax.hlines(yy, d.ci_low, d.ci_high, color=col, lw=2.2)
        ax.plot(gain, yy, "o", color=INK, ms=4, zorder=3)
        ax.axvline(0, color=INK2, lw=0.8)
        ax.set_yticks(yy, labels, fontsize=8)
        ax.set_title(title, fontsize=9, color=INK, loc="left")
        ax.set_xlabel("gain in out-of-sample log likelihood, 3-month horizon\n(nats, 95% CI resampling countries)",
                      fontsize=7.5, color=INK2)
        _style(ax)
    fig.text(0.01, 0.01, "Blue: fatigue variants (convex or sequence-dependent damage). Right of zero = the extra "
             "term helps.", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_power(pw, observed, path):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    groups = [("none", 0.0, "no effect"), ("D2", 0.25, "fatigue, 0.25 SD"), ("D2", 0.5, "fatigue, 0.5 SD")]
    for i, (t, b, _lab) in enumerate(groups):
        v = pw[(pw.truth == t) & (pw.beta == b)]["M3-M1"].values
        ax.plot(v, np.full(len(v), i) + np.linspace(-0.12, 0.12, len(v)), "o", color=BLUE, ms=4, alpha=0.8)
        share = (pw[(pw.truth == t) & (pw.beta == b)]["M3-M1 significant"]).mean()
        ax.text(17.5, i, f"detected {share:.0%}", fontsize=8, color=INK2, va="center")
    ax.axvline(observed, color=ORANGE, lw=1.5)
    ax.text(observed, -0.45, f" observed in the data: {observed:+.1f}", color=INK, fontsize=8)
    ax.axvline(0, color=INK2, lw=0.6)
    ax.set_yticks(range(3), [g[2] for g in groups], fontsize=8)
    ax.set_ylim(-0.6, 2.5)
    ax.set_xlim(right=21)
    ax.set_xlabel("M3 (fatigue m=2) vs M1, 1-month horizon, synthetic events on the real covariates (nats)",
                  fontsize=7.5, color=INK2)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_lift(y, p, path):
    d = pd.DataFrame({"y": y, "p": p}).dropna()
    d["decile"] = pd.qcut(d["p"].rank(method="first"), 10, labels=False) + 1
    g = d.groupby("decile").agg(rate=("y", "mean"), pred=("p", "mean"))
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.bar(g.index - 0.2, g["rate"] * 100, width=0.38, color=BLUE, label="realised")
    ax.bar(g.index + 0.2, g["pred"] * 100, width=0.38, color=GREY, label="predicted")
    ax.axhline(d["y"].mean() * 100, color=INK2, lw=0.8, ls="--")
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("decile of predicted risk (out of sample, 1990-2025)", fontsize=8, color=INK2)
    ax.set_ylabel("break within 3 months (%)", fontsize=8, color=INK2)
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    ax.grid(axis="y", color="#eeeeee", lw=0.6)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run(quick=False):
    t0 = time.time()
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    sys.stdout = Tee(C.RESULTS / "run_log.txt")
    d = data.load_all()
    last_day = d["fx_daily"].index.max()
    p = panel.mark_events(panel.build_panel(d["fine"], d["anchor"], d["meta"], d["fx_monthly"],
                                            extend_to=(last_day.to_period("M") + 1)))
    f_all = features.build(d, p).sort_values(["country", "month"]).reset_index(drop=True)
    p_rt = panel.mark_events(p, allow_assumed=True)          # also counts breaks in months not yet classified
    f_all = features.add_context(f_all, p_rt, d)
    f = f_all[~f_all["regime_assumed"]].reset_index(drop=True)
    now = f_all[f_all["regime_assumed"] & (f_all["month"] == f_all["month"].max())].reset_index(drop=True)
    y1, y3 = f["event"].astype(int).values, features.horizon_labels(f, 3)

    ev = p[p.event].merge(f[["country", "month"]].assign(in_hazard=True), how="left", on=["country", "month"])
    ev["in_hazard"] = ev["in_hazard"].fillna(False).astype(bool)
    ev[["country", "month", "event_type", "dep", "regime", "anchor", "in_hazard"]].to_csv(C.RESULTS / "events.csv", index=False)
    print(f"Data to {last_day.date()}. Events since {C.START}: {len(ev)} in {ev.country.nunique()} countries; "
          f"with daily exchange rates: {int(ev.in_hazard.sum())}.")
    print(f"Hazard panel: {len(f)} at-risk months, {int(y1.sum())} events, {f.country.nunique()} countries. "
          f"Test period {C.FIRST_TEST_YEAR}-{C.LAST_TEST_YEAR}: base rate "
          f"{y1[f.month.dt.year >= C.FIRST_TEST_YEAR].mean():.4f} a month.\n")

    print("== Pre-registered walk-forward test ==")
    pre = []
    for y, lab, h in ((y1, "1 month", 1), (y3, "3 months", 3)):
        r, _, chosen = models.evaluate(f, y, models.PREREG, label=lab, horizon=h)
        pre.append(r)
        print(fmt(r))
        print("m chosen in the training windows:", pd.Series(chosen).value_counts().to_dict(), "\n")
    pre = pd.concat(pre)
    pre.to_csv(C.RESULTS / "prereg.csv", index=False)

    print("== In sample, logit with errors clustered by country ==")
    ins = []
    for extra in (["D1"], ["D2"], ["D3"], ["big63"], ["S0.5"], ["D1", "D2"]):
        row, _ = models.insample(f, y1, models.CURRENT, extra)
        ins.append(row)
    full = models.insample(f, y1, models.BASE, models.CURRENT[2:])[1]
    ins = pd.DataFrame(ins)
    print(fmt(ins))
    print("current-state terms (z):", {k: round(v, 2) for k, v in full.tvalues.items() if k != "const"}, "\n")
    ins.to_csv(C.RESULTS / "insample.csv", index=False)

    sens = []
    if not quick:
        print("== Sensitivity of the pre-registered test ==")
        keep = ["M1 current state", "M2 linear memory (m=1)", "M3 fatigue m=2", "M5 sequence (beta=0.5)"]
        sub = {k: models.PREREG[k] for k in keep}
        base_p = panel.build_panel(d["fine"], d["anchor"], d["meta"], d["fx_monthly"])
        runs = [("gate 0.25%", {"gate": 0.0025}, {}, ()), ("gate 1%", {"gate": 0.01}, {}, ()),
                ("events: raw 10% (Kraay)", {}, {"raw_thr": 0.10}, ()),
                ("events: jumps only", {}, {"jumps_only": True}, ()),
                ("without Hungary", {}, {}, ("Hungary",)),
                ("pegs only (IRR codes 2-8, no bands)", {}, {"pegs_only": True}, ())]
        for name, fkw, ekw, excl in runs:
            bp = base_p.copy()
            if ekw.pop("pegs_only", False):
                bp["managed"] = bp["regime"].isin(range(2, 9))
            ekw = dict(ekw)
            pp = panel.mark_events(bp, **ekw)
            ff = features.build(d, pp, exclude=excl, macro=False, **fkw)
            ff = ff.sort_values(["country", "month"]).reset_index(drop=True)
            ff["res6"] = f.set_index(["country", "month"])["res6"].reindex(
                pd.MultiIndex.from_frame(ff[["country", "month"]])).values
            for y, lab, h in ((ff["event"].astype(int).values, "1 month", 1),
                              (features.horizon_labels(ff, 3), "3 months", 3)):
                r, _, _ = models.evaluate(ff, y, sub, label=lab, horizon=h)
                r.insert(0, "run", name)
                sens.append(r)
        sens = pd.concat(sens)
        print(fmt(sens[["run", "horizon", "model", "events", "gain_vs_ref", "ci_low", "ci_high"]]), "\n")
        sens.to_csv(C.RESULTS / "sensitivity.csv", index=False)

    print("== Extensions: other stress variables and a stronger baseline ==")
    ext, pairs = [], []
    for c_reg in (1e4, models.FINAL_C):
        for y, lab, h in ((y1, "1 month", 1), (y3, "3 months", 3)):
            r, preds, _ = models.evaluate(f, y, models.EXTENDED, c_reg=c_reg, label=lab, horizon=h)
            r.insert(0, "penalty_C", c_reg)
            ext.append(r)
            ok_ = ~np.isnan(preds["M1 current state"])
            for a, b in models.PAIRS:
                diff = models.loglik(y[ok_], preds[a][ok_]) - models.loglik(y[ok_], preds[b][ok_])
                s_, lo, hi = models.cluster_boot(diff, f["country"].values[ok_])
                pairs.append({"penalty_C": c_reg, "horizon": lab, "model": a, "against": b, "gain": s_,
                              "ci_low": lo, "ci_high": hi})
    ext = pd.concat(ext)
    print(fmt(ext[["penalty_C", "horizon", "model", "gain_vs_ref", "ci_low", "ci_high", "brier", "pr_auc"]]), "\n")
    ext.to_csv(C.RESULTS / "extended.csv", index=False)
    pairs = pd.DataFrame(pairs)
    print("Convex or shape terms against their linear counterpart:")
    print(fmt(pairs), "\n")
    pairs.to_csv(C.RESULTS / "extended_pairs.csv", index=False)

    print("== Additions from the literature (penalised logit, C = %s) ==" % models.FINAL_C)
    lit, dec_rows = [], []
    ref = "M7 + regime type"
    for y, lab, h in ((y1, "1 month", 1), (y3, "3 months", 3)):
        r, preds, _ = models.evaluate(f, y, models.LITERATURE, ref=ref, c_reg=models.FINAL_C, label=lab, horizon=h)
        lit.append(r)
        ok_ = ~np.isnan(preds[ref])
        decade = (f["month"].dt.year // 10 * 10).values[ok_]
        for name in list(models.LITERATURE)[1:]:
            diff = models.loglik(y[ok_], preds[name][ok_]) - models.loglik(y[ok_], preds[ref][ok_])
            by_c = pd.Series(diff).groupby(f["country"].values[ok_]).sum()
            row = {"horizon": lab, "model": name, **{f"{k}s": v for k, v in pd.Series(diff).groupby(decade).sum().items()},
                   "without_best_country": diff.sum() - by_c.max(), "best_country": by_c.idxmax()}
            dec_rows.append(row)
        if lab == "3 months":
            oos = preds[models.FINAL]
        for name, cols in (("gradient boosting, M7 features", models.LITERATURE[ref]),
                           ("gradient boosting, M8 features", models.LITERATURE[models.FINAL])):
            pr = models.gbm_walk_forward(f, y, cols, h)
            diff = models.loglik(y[ok_], pr[ok_]) - models.loglik(y[ok_], preds[ref][ok_])
            s_, lo_, hi_ = models.cluster_boot(diff, f["country"].values[ok_])
            lit.append(pd.DataFrame([{"horizon": lab, "model": name, "gain_vs_ref": s_, "ci_low": lo_, "ci_high": hi_,
                                      "brier": float(np.mean((pr[ok_] - y[ok_]) ** 2)),
                                      "pr_auc": average_precision_score(y[ok_], pr[ok_])}]))
    lit = pd.concat(lit)
    print(fmt(lit[["horizon", "model", "gain_vs_ref", "ci_low", "ci_high", "brier", "pr_auc"]]))
    dec = pd.DataFrame(dec_rows)
    print("Gain by test decade and without the country that contributes most:")
    print(fmt(dec), "\n")
    lit.to_csv(C.RESULTS / "literature.csv", index=False)
    dec.to_csv(C.RESULTS / "literature_by_decade.csv", index=False)
    in_rows = []
    for extra in (["cont_region3"], ["us_rate_ch6"], ["ctot12"]):
        row, _ = models.insample(f, y3, models.LITERATURE[ref], extra)
        in_rows.append(row)
    print("In sample, 3 months, clustered by country:", [{k: round(v, 2) if not isinstance(v, str) else v
                                                         for k, v in x.items()} for x in in_rows], "\n")

    ok = ~np.isnan(oos)
    yy, pp = y3[ok], oos[ok]
    top = pp >= np.quantile(pp, 0.9)
    a, b = models.calibration(yy, pp)
    lift = {"events_3m": int(yy.sum()), "share_in_top_decile": yy[top].sum() / yy.sum(),
            "rate_top_decile": yy[top].mean(), "rate_all": yy.mean(), "calibration_intercept": a,
            "calibration_slope": b}
    # does the risk rise ahead of a break? percentile of the predicted risk among all test months of the same year
    sc = f.loc[ok, ["country", "month"]].assign(p=pp)
    sc["pct"] = sc.groupby(sc["month"].dt.year)["p"].rank(pct=True)
    pct = sc.set_index(["country", "month"])["pct"]
    brk = f.loc[ok & (y1 == 1), ["country", "month"]]
    for k in (0, 3, 6, 12):
        v = [pct.get((c, m - k), np.nan) for c, m in zip(brk["country"], brk["month"], strict=True)]
        lift[f"median_percentile_{k}m_before"] = float(np.nanmedian(v))
    print("Final model, out of sample, 3 months:", {k: round(v, 3) for k, v in lift.items()}, "\n")
    pd.DataFrame([lift]).to_csv(C.RESULTS / "lift.csv", index=False)
    print("Break rate within 3 months by decade:",
          pd.Series(y3).groupby((f["month"].dt.year // 10 * 10).values).mean().round(4).to_dict())
    fin = {models.FINAL: models.LITERATURE[models.FINAL]}
    drift = []
    for name, kw in (("expanding window", {}), ("last 20 years", {"window": 20}), ("last 15 years", {"window": 15}),
                     ("expanding + time trend", {"trend": True})):
        pr = models.walk_forward(f, y3, fin, models.FINAL_C, horizon=3, **kw)[0][models.FINAL]
        ll = models.loglik(yy, pr[ok])
        s_, lo_, hi_ = models.cluster_boot(ll - models.loglik(yy, pp), f["country"].values[ok])
        a_, b_ = models.calibration(yy, pr[ok])
        drift.append({"training": name, "logloss": -ll.mean(), "gain_vs_expanding": s_, "ci_low": lo_, "ci_high": hi_,
                      "mean_prediction": pr[ok].mean(), "realised_rate": yy.mean(), "calibration_intercept": a_,
                      "calibration_slope": b_})
    drift = pd.DataFrame(drift)
    print(fmt(drift), "\n")
    drift.to_csv(C.RESULTS / "training_window.csv", index=False)

    pw = pd.DataFrame()
    if not quick:
        print("== Power: synthetic events on the real covariates ==")
        pw = power.simulate(f)
        pw.to_csv(C.RESULTS / "power.csv", index=False)
        print(fmt(pw.groupby(["truth", "beta"]).mean(numeric_only=True).reset_index()
                  [["truth", "beta", "M3-M1", "M3-M1 significant", "M3-M2 significant", "M5-M3 significant"]]), "\n")

    print("== Oil exporters, July 2014 - December 2016 ==")
    oil = []
    for c in OIL:
        g = p[p.country == c].set_index("month")
        if g.empty:
            continue
        evs = g.loc["2014-07":"2016-12"]
        evs = evs[evs.event]
        iso = g["iso3"].iat[0]
        res = d["reserves"][iso] if iso in d["reserves"].columns else None
        dd = (res.loc["2014-07":"2016-12"].min() / res.get(pd.Period("2014-06", "M")) - 1) if res is not None else np.nan
        oil.append({"country": c, "IRR regime 2014-06": g["regime"].get(pd.Period("2014-06", "M")),
                    "breaks": ", ".join(f"{m} ({v:.0%})" for m, v in zip(evs.index.astype(str), evs.dep, strict=True)) or "none",
                    "largest reserve fall": dd, "daily FX": c in set(f.country)})
    oil = pd.DataFrame(oil)
    print(fmt(oil), "\n")
    oil.to_csv(C.RESULTS / "oil_exporters.csv", index=False)

    print(f"== Watchlist: {models.FINAL}, fitted on all classified months, 3-month horizon ==")
    X, Xn = models.design(f), models.design(now)
    keep = (f["month"] <= f["month"].max() - 2).values      # outcome window inside the classified period
    pred, coef = models.fit(X[keep], y3[keep], models.LITERATURE[models.FINAL], models.FINAL_C)
    wl = now[["country", "anchor", "regime_prev", "spell_months", "last_day"]].copy()
    wl["type"] = np.where(wl["regime_prev"] <= 8, "peg or crawl", "band (IRR 9-11)")
    wl["p_break_3m"] = pred(Xn)
    wl["vs_base_rate"] = wl["p_break_3m"] / y3[keep].mean()
    # the out-of-sample predictions overstate risk (break rates fell over the decades); recalibrate the level with
    # the intercept and slope measured on 1990-2025
    lo = np.log(wl["p_break_3m"] / (1 - wl["p_break_3m"]))
    wl["p_break_3m_recalibrated"] = 1 / (1 + np.exp(-(lift["calibration_intercept"] + lift["calibration_slope"] * lo)))
    for c in ("dep1", "vol22", "rer_dev", "res6", "spread", "cont_region3", "us_rate_ch6", "ctot12"):
        wl[c] = now[c].values
    wl = wl.sort_values("p_break_3m", ascending=False)
    pd.Series(coef, index=models.LITERATURE[models.FINAL], name="log-odds per unit").to_csv(
        C.RESULTS / "watchlist_model_coefficients.csv")
    wl.to_csv(C.RESULTS / "watchlist.csv", index=False)
    print(f"{len(wl)} managed currencies scored with data to {wl['last_day'].max()}; IRR regime as of 2025-12.")
    print(fmt(wl.head(15)), "\n")

    fig_gains(pre, pairs, C.RESULTS / "fig1_gains.png")
    if len(pw):
        obs = pre[(pre.horizon == "1 month") & (pre.model == "M3 fatigue m=2")]["gain_vs_ref"].iat[0]
        fig_power(pw, obs, C.RESULTS / "fig2_power.png")
    fig_lift(y3[ok], oos[ok], C.RESULTS / "fig3_lift.png")
    print(f"Done in {time.time() - t0:.0f}s. Results in {C.RESULTS.name}/")
    sys.stdout = sys.stdout.out
