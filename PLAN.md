# PFI (Peg Fatigue Index) test plan

Written on 2026-12-01, before any hazard model was fitted. The event definitions and sample choices were set by
checking known crises against the data, without looking at any predictor. What was added after the first run is
listed at the end.

## Data
- Regimes: Ilzetzki, Reinhart and Rogoff, monthly fine classification 1940-2025 (ilzetzki.com, file
  ERA_Classification_Monthly_1940-2025.xlsx, sha256 ab62b84f3ef8e86e...), plus monthly anchor currencies.
- Exchange rates: BIS WS_XRU. Daily rates (82 currencies) feed the stress paths; monthly end-of-period rates (191
  currencies) are used for event dating.
- Reserves: IMF International Liquidity, reserves excluding gold, USD, monthly.

## Events
- A managed month has IRR fine code 2-11 (pegs, crawling pegs, bands up to +/-5%).
- An event in month t requires all of the following:
  - the country was managed in t-1, and in at least 6 of the 12 months before;
  - t is 1975 or later;
  - there was no event in the 3 months before.
- An event is triggered by either of:
  - depreciation against the anchor of t-1 that exceeds the median monthly depreciation of the previous 12 months
    by 5% or more;
  - an IRR switch to managed float, float or freely falling, with at least 5% depreciation over months t to t+2.
- Sensitivity: a raw 10% depreciation threshold (Kraay 2003), jumps only, and the sample without Hungary.

## Stress path and damage
- x = log price of the anchor currency, from daily BIS rates. It is chained through anchor switches, so a switch is
  not a move.
- Rainflow by the four-point method on turning points, with a hysteresis gate of 0.5% (sensitivity 0.25% and 1%).
  The method is checked against the `rainflow` package (ASTM E1049).
- Damage at the end of month t-1 sums, over the current spell:
  - full cycles counted once and the residue counted as half cycles;
  - each cycle contributes (range / 1%)^m, for m = 1, 2, 3, 4.
- Sequence variant: cycles taken in order of closing, with D_k = D_{k-1} + d_k (1 + beta D_{k-1}).

## Hazard models
Pooled logit on spell months, with features known at the end of t-1.

| model | features | tests |
|---|---|---|
| M0 duration | log months in the spell and its square (Klein-Marion, Walti) | |
| M1 current state | M0 + last-month depreciation, deviation from the 250-day mean, log 22-day volatility, 6-month reserve change lagged one month | |
| M2 linear memory | M1 + log(1 + D_1) | |
| M3 fatigue | M1 + log(1 + D_m), m > 1; m is chosen inside each training window | H2 against M1, H2' against M2 |
| M4 short memory | M1 + days with a move above 1% in the last 63 sessions | the aftershock rival to M3 |
| M5 sequence | M3 with beta > 0 | H3 |

## Evaluation
- Walk-forward: fit on all months before year Y, predict year Y, for Y = 1990-2025.
- Main metric: out-of-sample log loss. Also reported: Brier score and PR-AUC.
- Confidence intervals: cluster bootstrap by country of the log-loss differences.
- In sample: likelihood-ratio tests with country-clustered errors. For beta >= 0 the null distribution is the mixture
  0.5 chi2(0) + 0.5 chi2(1).
- Horizons of 1 and 3 months.

## Checks
- Synthetic pegs with and without built-in fatigue, to show the test can find the effect when it exists (power) and
  stays silent when it does not (size).
- Placebo for H3: shuffle the order of cycles within each spell.
- Prior expectation from commodity-range-forecast: damage there was another volatility measure. A null result is
  reported as a result.

## Added after the first run (not pre-registered)
- **M6, cycle shape (D1 and D2 together).** Found in sample, then tested out of sample, with and without regime
  dummies.
- **Stress variables other than the exchange-rate path:**
  - a stronger baseline M7, adding real overvaluation (KLR), the spread to the anchor rate and the reserve drawdown;
  - fatigue on the reserve path (rainflow);
  - fatigue on Eichengreen-Rose-Wyplosz market pressure.
- **An L2 penalty (C = 0.03) for the watchlist model.** It was chosen among C in {1e4, 1, 0.1, 0.03} by
  out-of-sample log loss, so its out-of-sample figures are mildly optimistic.
- **Two sensitivity runs:** pegs only (IRR codes 2-8), and the euro adoption of Bulgaria in 2026 as a regime
  override.
- **Scoring rules:** months whose last daily rate is older than 31 days are not scored, and reserves and rates
  carry their last value for up to 3 months.
- **Training windows:** labels whose outcome window reaches into the test year are dropped from the training data.
- **A screen of ten literature-based additions** to M7 with regime type. Three were kept as M8:
  - regional contagion;
  - the 6-month change of the US 3-month rate;
  - the 12-month change of the commodity terms of trade.

  They were chosen on the same test period, so M8's out-of-sample figures are optimistic.
