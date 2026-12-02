"""Panel, events, features and models on small synthetic data (no downloads)."""
import numpy as np
import pandas as pd
import pytest

from pegbreaks import config as C
from pegbreaks import features, models, panel

MONTHS = pd.period_range("1980-01", "1999-12", freq="M")


def _world(dev_month="1990-06", dev=0.15, anchor_switch="1985-01"):
    """Country X pegged (IRR 4) to DEM, then to USD from `anchor_switch`; devalues by `dev` in `dev_month`."""
    fine = pd.DataFrame({"Xland": 4.0, "Yland": 13.0}, index=MONTHS)
    anchor = pd.DataFrame({"Xland": ["DEM"] * len(MONTHS), "Yland": [None] * len(MONTHS)}, index=MONTHS)
    anchor.loc[pd.Period(anchor_switch, "M"):, "Xland"] = "USD"
    meta = pd.DataFrame({"country": ["Xland", "Yland"], "iso3": ["XLD", "YLD"], "iso2": ["XL", "YL"]})
    rng = np.random.default_rng(0)
    de = np.exp(np.cumsum(rng.normal(0, 0.02, len(MONTHS))))            # DEM per USD moves a lot
    x = np.where(MONTHS < pd.Period(anchor_switch, "M"), 2.0 * de, 2.0 * de[MONTHS.get_loc(pd.Period(anchor_switch, "M")) - 1])
    x = x * np.where(MONTHS >= pd.Period(dev_month, "M"), np.exp(dev), 1.0)
    fx = pd.DataFrame({"US": 1.0, "DE": de, "XL": x, "YL": np.exp(np.cumsum(rng.normal(0, 0.03, len(MONTHS))))},
                      index=MONTHS)
    return fine, anchor, meta, fx


def test_devaluation_is_an_event_and_anchor_switch_is_not():
    fine, anchor, meta, fx = _world()
    p = panel.mark_events(panel.build_panel(fine, anchor, meta, fx))
    ev = p[p.event]
    assert list(ev["country"]) == ["Xland"]
    assert ev["month"].iat[0] == pd.Period("1990-06", "M")
    # in the switch month the move is measured against the old anchor (DEM); after it, against the USD. The level gap
    # between the two cross rates never shows up as a depreciation.
    x = p[p.country == "Xland"].set_index("month")
    sw = pd.Period("1985-01", "M")
    d_de = np.log(fx["DE"]).diff()
    assert x.loc[sw, "dep"] == pytest.approx(-d_de.loc[sw], abs=1e-12)
    assert x.loc[sw + 1:pd.Period("1990-05", "M"), "dep"].abs().max() < 1e-12
    assert abs(x.loc[sw, "dep"]) < 0.1


def test_small_devaluation_and_floaters_are_not_events():
    fine, anchor, meta, fx = _world(dev=0.03)
    p = panel.mark_events(panel.build_panel(fine, anchor, meta, fx))
    assert not p["event"].any()


def test_raw_threshold_and_cooldown():
    fine, anchor, meta, fx = _world(dev=0.08)
    p = panel.build_panel(fine, anchor, meta, fx)
    assert panel.mark_events(p)["event"].sum() == 1
    assert panel.mark_events(p, raw_thr=0.10)["event"].sum() == 0


def test_assumed_months_and_overrides():
    fine, anchor, meta, fx = _world()
    fine = fine.loc[:"1998-12"]
    anchor = anchor.loc[:"1998-12"]
    p = panel.build_panel(fine, anchor, meta, fx, extend_to="2000-02")
    x = p[p.country == "Xland"].set_index("month")
    assert x["regime_assumed"].loc["1999-01":].all() and not x["regime_assumed"].loc[:"1998-12"].any()
    assert (x["regime"].loc["1999-01":] == 4).all()
    old = C.REGIME_OVERRIDES
    C.REGIME_OVERRIDES = [("Xland", "1999-06", 1)]
    try:
        p2 = panel.build_panel(fine, anchor, meta, fx, extend_to="2000-02").set_index(["country", "month"])
        assert p2.loc[("Xland", pd.Period("1999-06", "M")), "regime"] == 1
        assert not p2.loc[("Xland", pd.Period("1999-06", "M")), "managed"]
    finally:
        C.REGIME_OVERRIDES = old


def _daily_world(seed=1, shock_day=None):
    days = pd.bdate_range("1985-01-01", "1995-12-29")
    rng = np.random.default_rng(seed)
    x = 2.0 * np.exp(np.cumsum(rng.normal(0, 0.002, len(days))))
    if shock_day is not None:
        x[days >= shock_day] *= 1.3
    fx_d = pd.DataFrame({"US": 1.0, "XL": x}, index=days)
    fx_m = fx_d.groupby(days.to_period("M")).last()
    m = fx_m.index
    fine = pd.DataFrame({"Xland": 4.0}, index=m)
    anchor = pd.DataFrame({"Xland": "USD"}, index=m)
    meta = pd.DataFrame({"country": ["Xland"], "iso3": ["XLD"], "iso2": ["XL"]})
    d = {"fx_daily": fx_d, "cpi": pd.DataFrame(index=m), "rates": pd.DataFrame(index=m),
         "reserves": pd.DataFrame(index=m)}
    return d, fine, anchor, meta, fx_m


def test_features_use_only_past_data():
    d, fine, anchor, meta, fx_m = _daily_world()
    p = panel.mark_events(panel.build_panel(fine, anchor, meta, fx_m))
    f1 = features.build(d, p).set_index("month")
    d2, *_ = _daily_world(shock_day="1992-03-10")                         # change data from March 1992 on
    f2 = features.build(d2, p).set_index("month")
    cols = ["dev250", "vol22", "D1", "D2", "S0.5", "big63", "spell_months", "res6", "R1", "E1"]
    upto = pd.Period("1992-03", "M")                                      # rows up to March use data to February
    a, b = f1.loc[:upto, cols], f2.loc[:upto, cols]
    pd.testing.assert_frame_equal(a, b)
    assert not np.allclose(f1.loc[pd.Period("1992-04", "M"), "vol22"], f2.loc[pd.Period("1992-04", "M"), "vol22"])


def test_stale_daily_data_is_not_scored():
    d, fine, anchor, meta, fx_m = _daily_world()
    d["fx_daily"] = d["fx_daily"].loc[:"1993-06-30"]
    p = panel.mark_events(panel.build_panel(fine, anchor, meta, fx_m))
    f = features.build(d, p)
    assert f["month"].max() == pd.Period("1993-07", "M")


def test_walk_forward_finds_a_planted_signal():
    rng = np.random.default_rng(3)
    n = 6000
    f = pd.DataFrame({"country": rng.choice(list("ABCDEFGHIJ"), n),
                      "month": pd.PeriodIndex(rng.choice(pd.period_range("1980-01", "2005-12", freq="M"), n)),
                      "spell_months": rng.integers(1, 200, n), "dep1": rng.normal(0, 0.01, n),
                      "dev250": rng.normal(0, 0.02, n), "vol22": np.exp(rng.normal(-6, 0.5, n)),
                      "res6": rng.normal(0, 0.1, n), "big63": rng.integers(0, 5, n), "regime_prev": 4.0})
    for k in C.MS:
        f[f"D{k}"] = np.exp(rng.normal(3, 1, n))
    for b in C.BETAS:
        f[f"S{b}"] = f["D2"]
    f["W1"] = f["W2"] = 1.0
    eta = -4.5 + 1.2 * (np.log1p(f["D2"]) - np.log1p(f["D2"]).mean())
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(int)
    res, _, _ = models.evaluate(f, y, {"M1 current state": models.CURRENT, "fat": models.CURRENT + ["D2"]},
                                label="t")
    r = res.set_index("model")
    assert r.loc["fat", "ci_low"] > 0
    assert np.isfinite(models.design(f).values).all()


def test_cluster_bootstrap_interval_contains_sum():
    rng = np.random.default_rng(0)
    d = rng.normal(0.1, 1, 500)
    s, lo, hi = models.cluster_boot(d, rng.integers(0, 25, 500), n=500)
    assert lo < s < hi
    assert s == pytest.approx(d.sum())


def test_training_labels_do_not_reach_into_the_test_year():
    f = pd.DataFrame({"month": pd.period_range("1998-01", "2000-12", freq="M")})
    m1, m3 = models.train_mask(f, 2000, 1), models.train_mask(f, 2000, 3)
    assert f["month"][m1].max() == pd.Period("1999-12", "M")
    assert f["month"][m3].max() == pd.Period("1999-10", "M")


def test_calibration_of_true_probabilities():
    rng = np.random.default_rng(5)
    p = 1 / (1 + np.exp(-rng.normal(-3, 1, 40000)))
    y = (rng.random(len(p)) < p).astype(int)
    a, b = models.calibration(y, p)
    assert abs(a) < 0.15 and abs(b - 1) < 0.07
