"""Hazard panel: one row per at-risk month, with features known at the end of the previous month.

Data lags: exchange rates and interest rates to the end of t-1, CPI and reserves to the end of t-2."""
import numpy as np
import pandas as pd
import pycountry_convert as pcc

from . import config as C
from .data import log_or_nan
from .fatigue import StreamingRainflow, window_damage


def daily_path(fx_daily, g, a2):
    """Daily log change of the anchor's price in local currency, using the anchor of each day's month."""
    cur = log_or_nan(fx_daily[a2])
    codes = g.set_index("month")["anchor"].reindex(cur.index.to_period("M")).values
    areas = np.array([C.ANCHOR_AREA.get(c, "US") if isinstance(c, str) else "US" for c in codes])
    areas = np.where((areas == a2) | ~np.isin(areas, fx_daily.columns), "US", areas)
    d_cur = np.diff(cur.values, prepend=np.nan)
    dx = np.full(len(cur), np.nan)
    for area in np.unique(areas):
        sel = areas == area
        d_a = np.diff(log_or_nan(fx_daily[area]).values, prepend=np.nan)
        dx[sel] = (d_cur - d_a)[sel]
    s = pd.Series(dx, index=cur.index)
    return s[np.isfinite(s)]


def macro_series(g, cpi, rates, reserves):
    """Monthly real price of the anchor (chained), spread to the anchor rate, log reserves and Eichengreen-Rose-Wyplosz
    exchange market pressure (each component scaled by its trailing 60-month standard deviation)."""
    g = g.set_index("month")
    iso3, m = g["iso3"].iat[0], g.index
    anc = g["anchor"].map(lambda a: C.ANCHOR_ISO3.get(a, "USA") if isinstance(a, str) else "USA")
    prev = anc.shift(1).fillna(anc)
    lp = log_or_nan(cpi[iso3]).reindex(m) if iso3 in cpi.columns else pd.Series(np.nan, index=m)
    dpi_a, i_a = pd.Series(np.nan, index=m), pd.Series(np.nan, index=m)
    for a in prev.unique():
        sel = prev == a
        if a in cpi.columns:
            dpi_a[sel] = log_or_nan(cpi[a]).diff().reindex(m)[sel]
        if a in rates.columns:
            i_a[sel] = rates[a].reindex(m)[sel]
    dq = g["dep"] + dpi_a - lp.diff()
    q = dq.fillna(0).cumsum().where(dq.notna().cumsum() > 0)
    i_loc = rates[iso3].reindex(m) if iso3 in rates.columns else pd.Series(np.nan, index=m)
    lres = log_or_nan(reserves[iso3]).reindex(m) if iso3 in reserves.columns else pd.Series(np.nan, index=m)
    # publication gaps: carry the last published value for up to 3 months
    lres, i_loc = lres.ffill(limit=3), i_loc.ffill(limit=3)
    i_a = i_a.ffill(limit=3)
    out = pd.DataFrame({"dep": g["dep"], "q": q, "spread": (i_loc - i_a).clip(-50, 200), "lres": lres}, index=m)
    dres, dspr = lres.diff(), out["spread"].diff() / 100

    def z(s):
        sd = s.rolling(60, min_periods=24).std().shift(1)
        return (s / sd).replace([np.inf, -np.inf], np.nan)
    out["emp"] = z(out["dep"]).fillna(0) - z(dres).fillna(0) + z(dspr).fillna(0)
    out.loc[out["dep"].isna() & dres.isna(), "emp"] = np.nan
    return out


def _daily_month_change(xv, day_m, ptr, mt):
    """Change of the path over month t-1 from daily data (used when the monthly rate is not yet published)."""
    prev = np.where(day_m[:ptr] <= mt - 2)[0]
    return xv[ptr - 1] - xv[prev[-1]] if len(prev) else np.nan


def _macro_row(s, t, start):
    q = s["q"].loc[:t - 2]
    rer = -(q.iloc[-1] - q.iloc[-60:].mean()) if q.notna().sum() >= 36 and np.isfinite(q.iloc[-1]) else np.nan
    spr = s["spread"].get(t - 1, np.nan)
    lr = s["lres"].loc[start:t - 2].dropna()
    row = {"rer_dev": rer, "spread": spr, "spread_ch3": spr - s["spread"].get(t - 4, np.nan),
           "res6": s["lres"].get(t - 2, np.nan) - s["lres"].get(t - 8, np.nan),
           "res_dd": lr.iloc[-1] - lr.max() if len(lr) >= 3 else np.nan, "R1": np.nan, "R2": np.nan}
    if len(lr) >= 6:                       # rainflow on the reserve path: drain-and-refill cycles, 10% units
        sr = StreamingRainflow(0.05, ms=(1, 2), r0=0.10)
        for v in lr.values:
            sr.update(v)
        row["R1"], row["R2"] = sr.damage()[1], sr.damage()[2]
    e = s["emp"].loc[start:t - 2].dropna().clip(lower=0)
    row.update({"emp_last": s["emp"].get(t - 2, np.nan), "E1": e.sum(), "E2": (e ** 2).sum()})
    return row


def build(d, p, gate=C.GATE, start=C.START, min_prior=C.MIN_PRIOR, cooldown=C.COOLDOWN, exclude=(), macro=True):
    fx = d["fx_daily"]
    rows = []
    for c, g in p.groupby("country", sort=False):
        a2 = g["iso2"].iat[0]
        if a2 not in fx.columns or c in C.EXCLUDE or c in exclude or a2 == "US":
            continue
        g = g.sort_values("month").reset_index(drop=True)
        dx = daily_path(fx, g, a2)
        if len(dx) < 300:
            continue
        x = dx.cumsum()
        xv, dxv, day_m = x.values, dx.values, x.index.to_period("M").values
        ms_ = macro_series(g, d["cpi"], d["rates"], d["reserves"]) if macro else None
        man, ev, months = g["managed"].values, g["event"].values, g["month"].values
        sr, last_event, ptr = None, -10**9, 0
        spell_months, spell_start_day, spell_start_month = 0, 0, None
        for t in range(len(g)):
            mt = months[t]
            fresh = ptr > 0 and (mt.start_time - x.index[ptr - 1]).days <= C.MAX_STALE_DAYS
            at_risk = (sr is not None and t >= 12 and man[t - 1] and man[t - 12:t].sum() >= min_prior
                       and t - last_event > cooldown and mt >= pd.Period(start, "M") and ptr >= 260 and fresh)
            if at_risk:
                dmg = sr.damage()
                res_half = 0.5 * float(np.sum((sr.residue_ranges() / gate) ** C.SEQ_M))
                spell_dx = dxv[spell_start_day:ptr]
                row = {"country": c, "month": mt, "event": bool(ev[t]), "event_type": g["event_type"].iat[t],
                       "regime_prev": g["regime"].iat[t - 1], "regime_assumed": bool(g["regime_assumed"].iat[t]),
                       "anchor": g["anchor"].iat[t - 1], "spell_months": spell_months,
                       "dep1": g["dep"].iat[t - 1] if np.isfinite(g["dep"].iat[t - 1]) else _daily_month_change(
                           xv, day_m, ptr, mt),
                       "dev250": xv[ptr - 1] - xv[ptr - 250:ptr].mean(),
                       "vol22": float(np.std(dxv[ptr - 22:ptr])),
                       "vol250": float(np.std(dxv[ptr - 250:ptr])),
                       "spell_vol": float(np.std(spell_dx)) if len(spell_dx) > 20 else np.nan,
                       "big63": int(np.sum(np.abs(dxv[ptr - 63:ptr]) > 0.01)),
                       "n_cycles": sr.n_closed, "last_day": str(x.index[ptr - 1].date())}
                for m in C.MS:
                    row[f"D{m}"] = dmg[m]
                for b in C.BETAS:
                    row[f"S{b}"] = sr.seq[b] + res_half
                w = window_damage(sr, max(0, sr.n_updates - 250))
                row["W1"], row["W2"] = w[1], w[2]
                if macro:
                    row.update(_macro_row(ms_, mt, spell_start_month))
                rows.append(row)
            while ptr < len(dxv) and day_m[ptr] <= mt:      # feed the days of month t
                if day_m[ptr] == mt and sr is not None:
                    sr.update(xv[ptr])
                ptr += 1
            if ev[t] or not man[t]:                          # an event or a non-managed month ends the spell
                if ev[t]:
                    last_event = t
                sr = None
            elif sr is None:                                 # a new spell starts at the end of month t
                sr = StreamingRainflow(gate, ms=C.MS, r0=C.R0, betas=C.BETAS)
                sr.seq_m = C.SEQ_M
                spell_months, spell_start_day, spell_start_month = 0, max(0, ptr - 1), mt
                if ptr > 0:
                    sr.update(xv[ptr - 1])
            if sr is not None:
                spell_months += 1
    return pd.DataFrame(rows)


def horizon_labels(f, h):
    """1 if an event occurs in months t .. t+h-1 of the same country."""
    ev = f.set_index(["country", "month"])["event"]
    return np.array([any(ev.get((c, m + k), False) for k in range(h))
                     for c, m in zip(f["country"], f["month"], strict=True)]).astype(int)


def continent(iso2):
    try:
        return pcc.country_alpha2_to_continent_code(iso2)
    except (KeyError, TypeError):
        return "other"


def add_context(f, p_rt, d):
    """Features from outside the country, known at the end of t-1 (commodity terms of trade at t-2). p_rt must mark
    breaks in recent, not yet classified months too, since they are counted for contagion.
      - cont_region3 / cont_global3 / cont_anchor3: peg breaks in other countries of the same continent / anywhere /
        with the same anchor in t-3..t-1 (Eichengreen, Rose and Wyplosz 1996; Glick and Rose 1999)
      - past_breaks_60: the country's own breaks in the previous 60 months
      - us_rate_ch6: 6-month change of the US 3-month bill rate; vix; dollar12 (broad dollar, 12-month log change);
        oil12 (WTI, 12-month log change)
      - ctot12: 12-month log change of the country's commodity terms of trade (Gruss and Kebhaj)"""
    f = f.copy()
    meta = p_rt.drop_duplicates("country").set_index("country")
    cont = meta["iso2"].map(continent)
    ev = p_rt[p_rt["event"]][["country", "month", "anchor"]].assign(cont=lambda e: e["country"].map(cont))
    by_cont = ev.groupby(["cont", "month"]).size()
    by_anc = ev.groupby(["anchor", "month"]).size()
    by_all = ev.groupby("month").size()
    own = ev.groupby(["country", "month"]).size()
    lags = (1, 2, 3)
    rows = list(zip(f["country"], f["month"], f["anchor"], strict=True))
    own3 = [sum(own.get((c, m - k), 0) for k in lags) for c, m, _ in rows]
    f["cont_region3"] = [sum(by_cont.get((cont.get(c), m - k), 0) for k in lags) - o for (c, m, _), o in zip(rows, own3, strict=True)]
    f["cont_global3"] = [sum(by_all.get(m - k, 0) for k in lags) - o for (_, m, _), o in zip(rows, own3, strict=True)]
    f["cont_anchor3"] = [sum(by_anc.get((a, m - k), 0) for k in lags) - o if isinstance(a, str) else 0
                         for (_, m, a), o in zip(rows, own3, strict=True)]
    f["past_breaks_60"] = [sum(own.get((c, m - k), 0) for k in range(1, 61)) for c, m, _ in rows]
    g = d["global"]
    vix = g["VIXCLS"].combine_first(g["VXOCLS"])
    dl = np.log(g["TWEXBMTH"]).diff().where(g.index < pd.Period("2006-01", "M"), np.log(g["DTWEXBGS"]).diff())
    dollar12 = dl.rolling(12).sum()
    oil = np.log(g["WTISPLC"])
    f["us_rate_ch6"] = [g["TB3MS"].get(m - 1, np.nan) - g["TB3MS"].get(m - 7, np.nan) for m in f["month"]]
    f["vix"] = [vix.get(m - 1, np.nan) for m in f["month"]]
    f["dollar12"] = [dollar12.get(m - 1, np.nan) for m in f["month"]]
    f["oil12"] = [oil.get(m - 1, np.nan) - oil.get(m - 13, np.nan) for m in f["month"]]
    ct = log_or_nan(d["ctot"])
    ct = ct.reindex(pd.period_range(ct.index.min(), max(ct.index.max(), f["month"].max()), freq="M")).ffill(limit=4)
    iso3 = f["country"].map(meta["iso3"])
    f["ctot12"] = [ct[i].get(m - 2, np.nan) - ct[i].get(m - 14, np.nan) if i in ct.columns else np.nan
                   for i, m in zip(iso3, f["month"], strict=True)]
    return f
