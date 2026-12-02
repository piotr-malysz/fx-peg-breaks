"""Download, cache and load the public data. Raw files are reduced to compact tables on first download; a manifest
records when each source was fetched and its SHA-256, because BIS and IMF revise their data."""
import hashlib
import io
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pycountry

from . import config as C

UA = {"User-Agent": "Mozilla/5.0 (research; fx-peg-breaks)"}
SDMX_CSV = {"Accept": "application/vnd.sdmx.data+csv;version=1.0.0"}

FINE_TO_ANCHOR = {
    'Cote D"Ivoire': "Cote d'Ivoire", "Guinea Bissau": "Guinea-Bissau", "Azerbaijan Rep. of": "Azerbaijan",
    "Kyrgyz Rep.": "Kyrgyzstan", "Liechtesntein": "Liechtenstein", "Yemen Rep. of": "Yemen",
    "Marshall   Islands": "Marshall Islands", "China, PR": "China", "Lao  Dem. Rep.": "Laos",
    "El  Salvador": "El Salvador", "United States": "United States of America", "UAE": "United Arab Emirates",
    "Central  African Rep.": "Central African Republic", "Korea": "Korea, South", "Bahrain Kingdom of": "Bahrain",
    "Curacao": "Curacao & St. Maarten", "The Gambia": "Gambia", "Congo Dem. Rep. of": "Congo, Democratic Republic of",
    "Micronesia": "Micronesia, Federated States of", "Macedonia FYR": "Macedonia, FYR",
    "Trinidad Tobago": "Trinidad and Tobago", "The Bahamas": "Bahamas",
    "St Vincent & Grenadines": "St. Vincent and the Grenadines", "United  Kingdom": "United Kingdom",
    "Serbia,  Rep. of": "Serbia", "Bosnia & Herzegovina": "Bosnia and Herzegovina", "Czech Rep.": "Czech Republic",
    "Congo Rep. of": "Congo, Republic of", "Syrian Arab Rep.": "Syria", "Sao Tome & Principe": "Sao Tome and Principe",
    "PNG": "Papua New Guinea"}


def _fetch(url, headers=None, tries=4):
    h = dict(UA)
    h.update(headers or {})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=900) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, OSError):
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


def _log(name, url, raw):
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    f = C.RESULTS / "data_manifest.csv"
    row = pd.DataFrame([{"file": name, "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                         "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "url": url}])
    old = pd.read_csv(f) if f.exists() else pd.DataFrame()
    old = old[old["file"] != name] if len(old) else old
    pd.concat([old, row]).sort_values("file").to_csv(f, index=False)


def _sdmx_month(df):
    return pd.PeriodIndex(df["TIME_PERIOD"].astype(str).str.replace("-M", "-"), freq="M")


def _cached(name, build):
    path = C.DATA / name
    if not path.exists():
        C.DATA.mkdir(parents=True, exist_ok=True)
        build().to_pickle(path)
    return pd.read_pickle(path)


# ---------- IRR classification ----------
def _irr_sheet(raw, sheet):
    x = pd.read_excel(io.BytesIO(raw), sheet, header=None)
    names = []
    for j in range(2, x.shape[1]):
        parts = [str(x.iat[r, j]) for r in (4, 5) if pd.notna(x.iat[r, j])]
        names.append(" ".join(parts).strip())
    body = x.iloc[7:, :]
    d = body.iloc[:, 1].astype(str).str.strip()
    ok = d.str.match(r"^\d{4}M\d{1,2}$")
    body = body[ok]
    idx = pd.PeriodIndex([pd.Period(f"{s[:4]}-{s.split('M')[1]}", "M") for s in d[ok]])
    v = body.iloc[:, 2:].apply(pd.to_numeric, errors="coerce")
    v.index, v.columns = idx, names
    return v.rename(columns=FINE_TO_ANCHOR)


def _irr_anchor(raw):
    x = pd.read_excel(io.BytesIO(raw), "Master", header=None)
    names = x.iloc[6, 1:].astype(str).tolist()
    meta = pd.DataFrame({"country": names, "iso3": x.iloc[5, 1:].astype(str).tolist()})
    body = x.iloc[10:, :]
    d = body.iloc[:, 0].astype(str).str.strip()
    ok = d.str.match(r"^\d{4}M\d{1,2}$")
    body = body[ok]
    idx = pd.PeriodIndex([pd.Period(f"{s[:4]}-{s.split('M')[1]}", "M") for s in d[ok]])
    v = body.iloc[:, 1:]
    v.index, v.columns = idx, names
    return v, meta


def _iso2(iso3):
    try:
        return pycountry.countries.get(alpha_3=iso3).alpha_2
    except (AttributeError, LookupError, TypeError):
        return None


def irr():
    """Fine regime codes, anchor currencies and country metadata (country, iso3, iso2)."""
    def build_all():
        raw_f = _fetch(C.IRR_FINE_URL)
        _log("irr_fine.xlsx", C.IRR_FINE_URL, raw_f)
        raw_a = _fetch(C.IRR_ANCHOR_URL)
        _log("irr_anchor.xlsx", C.IRR_ANCHOR_URL, raw_a)
        fine = _irr_sheet(raw_f, "Fine")
        anchor, meta = _irr_anchor(raw_a)
        meta["iso2"] = meta["iso3"].map(_iso2)
        return fine, anchor, meta
    names = ("irr_fine.pkl", "irr_anchor.pkl", "irr_meta.pkl")
    if not all((C.DATA / n).exists() for n in names):
        C.DATA.mkdir(parents=True, exist_ok=True)
        for n, obj in zip(names, build_all(), strict=True):
            obj.to_pickle(C.DATA / n)
    return tuple(pd.read_pickle(C.DATA / n) for n in names)


# ---------- BIS exchange rates ----------
def _bis(url, name, daily):
    raw = _fetch(url)
    _log(name, url, raw)
    d = pd.read_csv(io.BytesIO(raw), usecols=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"]).dropna()
    d["t"] = pd.to_datetime(d["TIME_PERIOD"]) if daily else pd.PeriodIndex(d["TIME_PERIOD"], freq="M")
    w = d.pivot_table(index="t", columns="REF_AREA", values="OBS_VALUE", aggfunc="last").sort_index()
    w["US"] = 1.0
    w.index.name = None
    return w


def bis_daily():
    """Local currency per USD, daily, by ISO2 area."""
    return _cached("bis_daily.pkl", lambda: _bis(C.BIS_DAILY_URL, "bis_daily.csv", True))


def bis_monthly():
    """Local currency per USD, end of month, by ISO2 area."""
    return _cached("bis_monthly.pkl", lambda: _bis(C.BIS_MONTHLY_URL, "bis_monthly.csv", False))


# ---------- IMF ----------
def _imf_wide(url, name):
    raw = _fetch(url, SDMX_CSV)
    _log(name, url, raw)
    d = pd.read_csv(io.BytesIO(raw), usecols=["COUNTRY", "TIME_PERIOD", "OBS_VALUE"], low_memory=False)
    d["month"] = _sdmx_month(d)
    return d.pivot_table(index="month", columns="COUNTRY", values="OBS_VALUE", aggfunc="last")


def reserves():
    """Reserves excluding gold, USD, by ISO3."""
    return _cached("imf_reserves.pkl", lambda: _imf_wide(C.IMF_RESERVES_URL, "imf_reserves.csv"))


def cpi():
    """Consumer price index, all items, by ISO3."""
    return _cached("imf_cpi.pkl", lambda: _imf_wide(C.IMF_CPI_URL, "imf_cpi.csv"))


def ctot():
    """Commodity terms of trade index by ISO3 (IMF CTOT, Gruss and Kebhaj)."""
    return _cached("imf_ctot.pkl", lambda: _imf_wide(C.IMF_CTOT_URL, "imf_ctot.csv"))


def _fred_monthly(sid):
    raw = _fetch(C.FRED_URL.format(sid))
    _log(f"fred_{sid}.csv", C.FRED_URL.format(sid), raw)
    s = pd.read_csv(io.BytesIO(raw))
    s.columns = ["date", "v"]
    s["v"] = pd.to_numeric(s["v"], errors="coerce")
    s = s.dropna()
    x = pd.Series(s["v"].values, index=pd.to_datetime(s["date"]))
    return x.groupby(x.index.to_period("M")).mean()


GLOBAL_FRED = ("TB3MS", "VIXCLS", "VXOCLS", "TWEXBMTH", "DTWEXBGS", "WTISPLC")


def global_series():
    """Monthly averages from FRED: US 3-month bill rate, VIX (VXO before 1990), broad dollar (two vintages), WTI."""
    return _cached("fred_global.pkl", lambda: pd.DataFrame({s: _fred_monthly(s) for s in GLOBAL_FRED}))


def _fred_oecd():
    out = {}
    for iso3, c2 in C.OECD_3M.items():
        sid = f"IR3TIB01{c2}M156N"
        try:
            raw = _fetch(C.FRED_URL.format(sid), tries=2)
        except (urllib.error.URLError, TimeoutError, OSError):
            print(f"FRED series {sid} not available, skipped")
            continue
        s = pd.read_csv(io.BytesIO(raw))
        s.columns = ["date", "v"]
        s["v"] = pd.to_numeric(s["v"], errors="coerce")
        s = s.dropna()
        out[iso3] = pd.Series(s["v"].values, index=pd.PeriodIndex(pd.to_datetime(s["date"]), freq="M"))
        time.sleep(0.3)
    _log("fred_oecd_3m", C.FRED_URL.format("IR3TIB01xxM156N"), repr(sorted(out)).encode())
    return pd.DataFrame(out)


def rates():
    """Short rate by ISO3: IMF money-market rate, else IMF discount rate, else OECD 3-month interbank (FRED)."""
    def build():
        mm = _imf_wide(C.IMF_RATES_URLS["money_market"], "imf_money_market.csv")
        dr = _imf_wide(C.IMF_RATES_URLS["discount"], "imf_discount.csv")
        fr = _fred_oecd()
        cols = sorted(set(mm.columns) | set(dr.columns) | set(fr.columns))
        idx = mm.index.union(dr.index).union(fr.index)
        r = mm.reindex(index=idx, columns=cols)
        for other in (dr, fr):
            r = r.combine_first(other.reindex(index=idx, columns=cols))
        return r
    return _cached("rates.pkl", build)


def load_all():
    fine, anchor, meta = irr()
    return {"fine": fine, "anchor": anchor, "meta": meta, "fx_daily": bis_daily(), "fx_monthly": bis_monthly(),
            "reserves": reserves(), "cpi": cpi(), "rates": rates(), "ctot": ctot(), "global": global_series()}


def anchor_code(a):
    if not isinstance(a, str):
        return None
    a = a.strip().upper()
    if a in C.ANCHOR_AREA:
        return a
    first = re.split(r"[-/ ]", a)[0]
    return first if first in C.ANCHOR_AREA else None


def log_or_nan(s):
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.log(s)
    return out.replace([np.inf, -np.inf], np.nan)
