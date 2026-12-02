"""Monthly country panel (regime, anchor, depreciation against the anchor) and peg-failure events."""
import numpy as np
import pandas as pd

from . import config as C
from .data import anchor_code, log_or_nan


def build_panel(fine, anchor, meta, fx_monthly, extend_to=None):
    """One row per country and month. The IRR regime and anchor of the last classified month are carried forward
    to `extend_to` (flag `regime_assumed`), so that the most recent months can be scored."""
    usd = fx_monthly.copy()
    if extend_to is not None and pd.Period(extend_to, "M") > usd.index.max():
        usd = usd.reindex(pd.period_range(usd.index.min(), extend_to, freq="M"))
    last_irr = fine.dropna(how="all").index.max()
    rows = []
    for _, m in meta.iterrows():
        c, a2 = m["country"], m["iso2"]
        if c not in fine.columns or a2 is None or a2 not in usd.columns:
            continue
        reg = fine[c].reindex(usd.index)
        anc = (anchor[c].reindex(usd.index).map(anchor_code) if c in anchor.columns
               else pd.Series(None, index=usd.index, dtype=object))
        assumed = usd.index > last_irr
        reg[assumed] = fine[c].get(last_irr, np.nan)
        for oc, first, code in C.REGIME_OVERRIDES:
            if oc == c:
                reg[usd.index >= pd.Period(first, "M")] = code
        anc[assumed] = anchor_code(anchor[c].get(last_irr)) if c in anchor.columns else None
        rows.append(pd.DataFrame({"country": c, "iso2": a2, "iso3": m["iso3"], "regime": reg, "anchor": anc,
                                  "regime_assumed": assumed, "e_usd": log_or_nan(usd[a2])}))
    p = pd.concat(rows).reset_index(names="month").sort_values(["country", "month"]).reset_index(drop=True)
    # depreciation in month t against the anchor of month t-1, so an anchor switch is not a move
    p["dep"] = np.nan
    for _, g in p.groupby("country"):
        prev = g["anchor"].shift(1)
        d_usd = g["e_usd"].diff()
        dep = d_usd.copy()
        for code in prev.dropna().unique():
            area = C.ANCHOR_AREA.get(code)
            if area is None or area == g["iso2"].iat[0] or area not in usd.columns:
                continue
            sel = prev == code
            d_a = pd.Series(log_or_nan(usd[area]).reindex(g["month"]).values, index=g.index).diff()
            dep[sel] = (d_usd - d_a)[sel]
        p.loc[g.index, "dep"] = dep
    p["managed"] = p["regime"].isin(C.MANAGED)
    return p


def mark_events(p, start=C.START, excess_thr=C.EXCESS_THR, raw_thr=None, min_prior=C.MIN_PRIOR,
                cooldown=C.COOLDOWN, jumps_only=False, allow_assumed=False):
    """Event in month t of a managed spell: managed in t-1 and in >= min_prior of the 12 months before, no event in
    the previous `cooldown` months, and either
      - a depreciation against the anchor exceeding the median monthly depreciation of the previous 12 months by
        `excess_thr` (or, with raw_thr, a depreciation >= raw_thr, as in Kraay 2003), or
      - an IRR switch to managed float, float or freely falling with >= excess_thr depreciation over t to t+2.
    Months with an assumed (not yet classified) regime are never events, unless allow_assumed (used only to count
    recent breaks elsewhere for the contagion feature)."""
    p = p.copy()
    ev_all, typ_all = np.zeros(len(p), bool), np.array([""] * len(p), dtype=object)
    for c, g in p.groupby("country", sort=False):
        if c in C.EXCLUDE:
            continue
        man, reg, dep = g["managed"].values, g["regime"].values, g["dep"].values
        assumed, months = g["regime_assumed"].values, g["month"].values
        med = pd.Series(dep).shift(1).rolling(12, min_periods=6).median().values
        last = -10**9
        for t in range(12, len(g)):
            if months[t] < pd.Period(start, "M") or (assumed[t] and not allow_assumed):
                continue
            if not man[t - 1] or man[t - 12:t].sum() < min_prior or t - last <= cooldown:
                continue
            ok = np.isfinite(dep[t])
            if raw_thr is not None:
                jump = ok and dep[t] >= raw_thr
            else:
                jump = ok and np.isfinite(med[t]) and dep[t] - max(med[t], 0.0) >= excess_thr
            ex = reg[t] in C.LOOSE and not jumps_only and np.nansum(dep[t:t + 3]) >= excess_thr
            if jump or ex:
                i = g.index[t]
                ev_all[i] = True
                typ_all[i] = "jump+exit" if (jump and reg[t] in C.LOOSE) else ("jump" if jump else "exit")
                last = t
    p["event"], p["event_type"] = ev_all, typ_all
    return p
