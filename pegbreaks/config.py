"""Paths, sources and fixed choices of the study (set before the models were fitted, see PLAN.md)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("PEGBREAKS_DATA", ROOT / "data"))
RESULTS = Path(os.environ.get("PEGBREAKS_RESULTS", ROOT / "results"))

# Ilzetzki, Reinhart and Rogoff (2019, 2021 update), monthly classification and anchor currencies to 2025
IRR_FINE_URL = ("https://www.ilzetzki.com/_files/ugd/b3763a_3ca6759e41694e34a7c8d2be1f03f6d2.xlsx"
                "?dn=ERA_Classification_Monthly_1940-2025.xlsx")
IRR_ANCHOR_URL = ("https://www.ilzetzki.com/_files/ugd/b3763a_4c0cbdb614a54dbda4ce87db5e20a0ee.xlsx"
                  "?dn=Anchor_monthly_1946-2025.xlsx")
BIS_DAILY_URL = "https://stats.bis.org/api/v1/data/WS_XRU/D...A?format=csv"
BIS_MONTHLY_URL = "https://stats.bis.org/api/v1/data/WS_XRU/M...E?format=csv"
IMF = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,"
IMF_RESERVES_URL = IMF + "IL,13.0.1/.RXF11_REVS.USD.M"
IMF_RATES_URLS = {"money_market": IMF + "MFS_IR,9.0.0/.MMRT_RT_PT_A_PT.M",
                  "discount": IMF + "MFS_IR,9.0.0/.DISR_RT_PT_A_PT.M"}
IMF_CPI_URL = IMF + "CPI,5.0.0/.CPI._T.IX.M"
# Gruss and Kebhaj commodity terms of trade, trade-weighted by GDP, fixed weights
IMF_CTOT_URL = "https://api.imf.org/external/sdmx/2.1/data/IMF.RES,CTOT,5.0.1/.CEMPI_CTOTXM_GDP.R_FW_IX.M"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
# OECD 3-month interbank rates (via FRED), used where the IMF has no money-market or discount rate
OECD_3M = {"DEU": "DE", "GBR": "GB", "FRA": "FR", "ITA": "IT", "ESP": "ES", "PRT": "PT", "IRL": "IE", "SWE": "SE",
           "FIN": "FI", "NOR": "NO", "DNK": "DK", "BEL": "BE", "NLD": "NL", "AUT": "AT", "CHE": "CH", "JPN": "JP",
           "USA": "US", "GRC": "GR", "AUS": "AU", "NZL": "NZ", "CAN": "CA", "ISL": "IS", "HUN": "HU", "POL": "PL",
           "CZE": "CZ", "SVK": "SK", "SVN": "SI", "EST": "EE", "KOR": "KR", "MEX": "MX", "TUR": "TR", "ZAF": "ZA",
           "ISR": "IL", "CHL": "CL", "IDN": "ID", "RUS": "RU", "CHN": "CN"}

# regimes (IRR fine codes)
MANAGED = set(range(2, 12))      # pre-announced and de facto pegs, crawling pegs, bands up to +/-5%
LOOSE = {12, 13, 14}             # managed float, free float, freely falling
EXCLUDE = {"United States of America"}
# regime changes after the last IRR month (2025-12): (country, first month, IRR fine code)
REGIME_OVERRIDES = [("Bulgaria", "2026-01", 1)]   # euro adoption on 1 January 2026; no separate currency since
MAX_STALE_DAYS = 31              # a month is scored only if the daily rate was observed within this many days

# events
START = "1975-01"
EXCESS_THR = 0.05                # depreciation above the 12-month median monthly depreciation
MIN_PRIOR = 6                    # managed months among the previous 12
COOLDOWN = 3                     # months after an event before the next can count

# damage
GATE = 0.005                     # hysteresis gate of the turning points (0.5%)
R0 = 0.01                        # cycle ranges in units of 1%
MS = (1, 2, 3, 4)
BETAS = (0.5, 2.0)
SEQ_M = 2

# evaluation
FIRST_TEST_YEAR = 1990
LAST_TEST_YEAR = 2025
N_BOOT = 2000

# anchor currency -> BIS area of its USD rate (euro-area legacy series are in EUR at the fixed conversion rates)
ANCHOR_AREA = {"USD": "US", "DEM": "DE", "EUR": "XM", "FRF": "FR", "GBP": "GB", "JPY": "JP", "YEN": "JP", "CHF": "CH",
               "AUD": "AU", "ZAR": "ZA", "INR": "IN", "RUB": "RU", "SDR": "XW", "SGD": "SG", "BEF": "BE", "ITL": "IT",
               "PTE": "PT", "ESP": "ES", "NZD": "NZ", "MYR": "MY", "CNY": "CN", "HKD": "HK"}
# anchor currency -> ISO3 of the price level and interest rate used for it (Germany stands in for the euro area)
ANCHOR_ISO3 = {"USD": "USA", "DEM": "DEU", "EUR": "DEU", "FRF": "FRA", "GBP": "GBR", "JPY": "JPN", "YEN": "JPN",
               "CHF": "CHE", "AUD": "AUS", "ZAR": "ZAF", "INR": "IND", "RUB": "RUS", "SDR": "USA", "SGD": "SGP",
               "BEF": "BEL", "ITL": "ITA", "PTE": "PRT", "ESP": "ESP", "NZD": "NZL", "MYR": "MYS", "CNY": "CHN",
               "HKD": "HKG"}
