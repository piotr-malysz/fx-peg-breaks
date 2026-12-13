# fx-peg-breaks: details

The short version is in [README.md](README.md). This file holds the full write-up.

Contents: [Answer](#answer) · [For a portfolio manager](#for-a-portfolio-manager) · [What was known, and what this adds](#what-was-known-and-what-this-adds) · [Data](#data) · [Method](#method) · [Results](#results) · [Notes on the fatigue specification](#notes-on-the-fatigue-specification) · [Limitations](#limitations) · [Usage](#usage) · [Outputs (`results/`)](#outputs-results) · [References](#references)

**Do currency pegs wear out?** A test of fatigue (rainflow counting and Miner's rule) as a predictor of peg breaks,
against the current state of the peg, reserves, real overvaluation and regime type, followed by a screen of
predictors from the early-warning literature. The test covers 220 breaks in 76 countries from 1975 to 2025.

![Fatigue variants against the current state](results/fig1_gains.png)

## Answer

**No.** Accumulated damage from past swings of the exchange rate does not predict a break any better than the
current state of the peg. This holds whether the damage is:
- convex (m > 1);
- weighted by the order of the shocks;
- computed on the path of reserves;
- computed on exchange market pressure.

The test was specified before any model was fitted ([PLAN.md](PLAN.md)) and run walk-forward from 1990 to 2025, on
149 breaks at a one-month horizon.

The null is informative, not just a lack of power. In simulations on the real covariates:
- a fatigue effect as large as the effect of volatility is detected half the time;
- every one of the 12 simulated runs with such an effect beats the real data's result.

What does predict a break is the current state:
- reserve losses;
- volatility;
- real overvaluation;
- the type of regime: wide crawling bands break most often, hard pegs least.

Three predictors from outside the country improve on the current state, with intervals clear of zero:
- breaks of other pegs in the same region (contagion);
- a falling US short rate, which marks episodes of global stress;
- a fall in the country's commodity terms of trade.

The model with these three (M8) puts 34% of all breaks within three months in its top 10% of risk.

## For a portfolio manager

- **Watch reserves and real overvaluation, not the history of attacks.** A peg that has absorbed many small swings is
  not "tired". In sample, the total of past cycles has a negative sign once their size is controlled for.
- **The regime decides more than the stress.** After the 2014 oil crash:
  - Russia's band, Kazakhstan, Algeria, Azerbaijan and Nigeria broke.
  - The Gulf hard pegs held, despite reserve losses of 21-28%, and 70% for Bahrain
    ([oil_exporters.csv](results/oil_exporters.csv)).
- **Look outside the country too.** A break in a neighbouring peg raises the hazard of the next one. So do episodes
  when US short rates are falling, which in this sample means global stress (2001, 2008, 2020) rather than easy
  money, and a fall in the prices of the country's commodity exports. Each is significant in sample (|z| of 2.2 to
  3.9) and adds out of sample.
- **The signal is weak and best used as a screen.** The base rate is 0.84% a month. In the top decile of predicted
  risk, 8.3% of months see a break within three months, against 2.4% overall.
- **Risk is visible early, but it barely rises before the break.** A country that breaks sits around the 76th-77th
  percentile of predicted risk 3 to 12 months before and the 82nd in the month itself. Fragile pegs look fragile
  for a long time; the timing is not predictable.
- **Read the levels with care.** Breaks became rarer: within three months, 5.9% of months in the 1970s against 1.8%
  in the 2020s. The model, trained on the past, overstates risk (calibration intercept −0.65, slope 0.85). The
  watchlist therefore also shows probabilities recalibrated on 1990-2025.
- **Current watchlist** ([watchlist.csv](results/watchlist.csv)): daily data to 24 November 2026, IRR regimes as of
  December 2025.
  - Algeria is the clear outlier: 6.6% within three months (5.2% recalibrated), 2.3 times the average. A
    regional break counts for it and for Mauritius: Botswana's 28% move in September 2026 in the BIS monthly data,
    which could not be confirmed elsewhere.
  - The hard pegs (HKD, DKK, the Gulf) are at the bottom.
  - IRR classifies several floating currencies (GBP, CAD, SEK, PLN) as de facto moving bands (code 11), so they are
    scored too.

## What was known, and what this adds

- **Duration models of pegs.** Klein and Marion (1997) and Tudela (2004) model how the hazard of a devaluation
  depends on time spent in the peg. Tudela finds the hazard highest early in a peg, and Wälti (2005) finds that
  duration dependence is not monotonic. Duration is model
  M0 here.
- **Early-warning indicators.** Kaminsky, Lizondo and Reinhart (1998) find real overvaluation and reserve losses
  among the best signals. Frankel and Rose (1996) model currency crashes with a probit. Both feed model M7.
- **Failed attacks.** Kraay (2003) counts 117 failed speculative attacks among 192 episodes. These are the
  "absorbed shocks" a fatigue model would accumulate.
- **Speculative-attack models.** Krugman (1979) makes the break a barrier crossing by reserves. Exchange market
  pressure follows Eichengreen, Rose and Wyplosz (1995).
- **Contagion.** Eichengreen, Rose and Wyplosz (1996) find that a crisis elsewhere raises the probability of an
  attack, and Glick and Rose (1999) that crises spread along trade lines, which are mostly regional.
- **Global and commodity shocks.** Global risk and the dollar matter for capital flows, but the evidence for
  currency crises is mixed. Mitchener and Pina (2016) show that falling export prices raise the probability of
  leaving a peg. Gruss and Kebhaj (2019) build country-specific commodity terms of trade.
- **Methods.** Bussière and Fratzscher (2006) correct the post-crisis bias with a multinomial logit. Beutel, List and
  von Schweinitz (2018) find that a logit beats machine learning out of sample for banking crises; others find the
  opposite.
- **Rainflow outside engineering.** Rainflow counting (ASTM E1049) and Miner's rule have been suggested for finance,
  but no published test against peg breaks was found.

This repository is that test, with a power analysis that says how large an effect the data could have found, and a
screen of ten literature-based additions to the baseline.

## Data

All public, downloaded by the code. [data_manifest.csv](results/data_manifest.csv) records the date and SHA-256 of
each download.

| source | content |
|---|---|
| Ilzetzki, Reinhart and Rogoff | monthly de facto regime (fine codes) and anchor currency, 1940-2025 |
| BIS WS_XRU | daily USD rates for 82 currencies; end-of-month rates for 191 |
| IMF International Liquidity | reserves excluding gold, USD, monthly |
| IMF CPI; IMF MFS_IR and OECD 3-month rates (FRED) | real exchange rate; spread to the anchor rate |
| IMF Commodity Terms of Trade (Gruss and Kebhaj) | country commodity terms of trade, monthly |
| FRED | US 3-month bill rate, VIX (VXO before 1990), broad dollar index, WTI |

## Method

- **At-risk months.** The regime is a peg, crawling peg or band up to ±5% (IRR fine codes 2-11). It was managed in
  the previous month and in at least 6 of the previous 12. The daily rate was observed within the last 31 days.
- **Events.** One of:
  - depreciation against the anchor of 5% or more beyond the median monthly move of the past year;
  - an IRR switch to a float that comes with 5% depreciation.

  A break is followed by a three-month cooldown, and an anchor switch is not counted as a move.
- **Damage.** Rainflow is run on the daily log price of the anchor over the current spell:
  - Turning points are confirmed by a 0.5% hysteresis gate.
  - A cycle counts only from the day it closes, so there is no look-ahead.
  - The residue counts as half cycles.
  - Damage is the sum of (range / 1%)^m, with m from 1 to 4.
  - In the sequence variant, damage already accumulated raises the exponent of the next cycle.
- **Models.** Pooled logit with features known at the end of the previous month:

  | model | features |
  |---|---|
  | M0 | duration |
  | M1 | M0 + last move, deviation from the 250-day mean, 22-day volatility, 6-month reserve change |
  | M2 | M1 + linear memory (m=1) |
  | M3 | M1 + fatigue (m > 1) |
  | M4 | M1 + count of recent large moves |
  | M5 | M1 + sequence-dependent damage |
  | M7 | M1 + real overvaluation, rate spread, reserve drawdown from the spell peak, regime type (added later) |
  | M8 | M7 + regional peg breaks in the last 3 months, 6-month change of the US 3-month rate, 12-month change of the commodity terms of trade (added last; the watchlist model) |

- **Evaluation.**
  - Each year from 1990 to 2025 is predicted by a model fitted on all earlier months whose three-month outcome window
    closes before that year, so no training label looks into the test year.
  - Models are compared by out-of-sample log likelihood, with 95% intervals from resampling countries.
  - In-sample tests use errors clustered by country.
  - Power comes from synthetic breaks drawn on the real covariates.

## Results

**Pre-registered test.** Each figure is the gain in out-of-sample log likelihood over M1, in nats summed over 17,752
months ([prereg.csv](results/prereg.csv)).

| model | 1 month | 3 months |
|---|---|---|
| M2 linear memory (m=1) | +2.0 [−2.8, 6.5] | +3.1 [−5.3, 11.6] |
| M3 fatigue, m chosen in training | −1.2 [−3.5, 0.9] | −1.8 [−5.9, 1.8] |
| M3 fatigue m=2 | −0.4 [−2.8, 1.9] | −1.8 [−3.0, −0.6] |
| M4 large moves in the last 63 days | −6.3 [−17.1, 4.2] | −16.0 [−40.4, 6.5] |
| M5 sequence (β=0.5) | −0.2 [−4.1, 3.5] | −1.4 [−6.1, 3.3] |

**In sample** ([insample.csv](results/insample.csv)):
- The 6-month reserve change has z = −4.7, and volatility z = +2.9.
- Fatigue m=2 has z = −0.4, and the sequence variant z = −0.9.

**Sensitivity.** The conclusion does not change with any of these ([sensitivity.csv](results/sensitivity.csv)):
- a gate of 0.25% or 1%;
- Kraay's raw 10% definition of a break;
- jumps only;
- the sample without Hungary (25 breaks, mostly discrete devaluations under a crawling band);
- pegs only (codes 2-8).

**Other stress variables, convex against linear** ([extended_pairs.csv](results/extended_pairs.csv)). The gain is at
the 3-month horizon.

| comparison | gain |
|---|---|
| fatigue of the exchange-rate path, added to M7 | −1.8 [−3.3, −0.2] |
| fatigue of the reserve path (m=2 vs m=1) | +2.9 [−1.3, 7.7] |
| fatigue of market pressure (squared vs linear) | +2.0 [−1.4, 5.4] |
| cycle shape (D1 + D2), with regime type | +6.5 [−10.0, 23.2] |

The cycle-shape model was found in sample. Without regime dummies it is significant out of sample, +18.5
[3.5, 33.4]. Once the regime type is controlled, it is not: the shape of the cycles mostly measures how wide the
band is.

**Power** ([fig2_power.png](results/fig2_power.png), [power.csv](results/power.csv)). There are 12 synthetic runs per
setting.

| true effect of D2 in the log odds | M3 significantly better than M1 |
|---|---|
| none | 0% |
| 0.25 SD | 8% |
| 0.5 SD (about the effect of volatility) | 50% |

The sequence test has no power at all. Sequence-dependent damage is about 99% rank-correlated with plain D2, so the
data cannot tell the two apart even when the sequence variant generates the breaks.

**Additions from the literature** ([literature.csv](results/literature.csv),
[literature_by_decade.csv](results/literature_by_decade.csv)). Ten candidates were each added to M7 with regime type,
as a penalised logit (C = 0.03). The table shows the gain over that baseline.

| addition | 1 month | 3 months |
|---|---|---|
| peg breaks in the same region, last 3 months | +8.2 [1.3, 15.8] | +11.3 [−1.1, 24.9] |
| peg breaks anywhere | +3.4 [0.8, 6.5] | +2.5 [−3.0, 8.3] |
| peg breaks with the same anchor | +4.7 [−0.3, 10.0] | +8.3 [−3.6, 22.1] |
| own breaks in the last 5 years | +1.7 [−2.4, 6.4] | +4.5 [−8.3, 19.1] |
| US 3-month rate, 6-month change | +3.2 [1.8, 4.7] | +14.5 [8.2, 20.7] |
| VIX | +2.9 [−2.8, 8.4] | −2.3 [−22.5, 17.0] |
| broad dollar, 12-month change | −1.8 [−5.8, 2.1] | −11.3 [−22.3, −1.2] |
| oil, 12-month change | −0.6 [−3.0, 1.9] | −3.5 [−8.2, 0.8] |
| commodity terms of trade, 12-month change | +2.1 [0.0, 4.9] | +6.6 [−0.6, 15.3] |
| **M8: regional breaks + US rate + terms of trade** | **+12.4 [5.0, 20.6]** | **+29.0 [13.9, 46.2]** |
| gradient boosting on the M8 features | +13.5 [−9.7, 35.8] | +27.6 [−29.3, 91.0] |

- **Signs, in sample at 3 months:**
  - regional breaks z = +3.6;
  - US rate change z = −3.9 (falling US rates, more breaks);
  - terms of trade z = −2.2 (falling export prices, more breaks).
- **When the gain is earned.** M8's gain at 3 months by test decade is +1.8 in the 1990s, +19.1 in the 2000s, +8.1
  in the 2010s and 0.0 in the 2020s. It survives dropping the country that contributes most (+25.7).
- **Read it as a promising screen, not a confirmed model.**
  - The three were picked from these ten on the same test period, so the M8 figures are optimistic.
  - Most of the gain comes from 2008.
  - The 2020s add nothing so far.
- **Not worth the complexity.** Gradient boosting matches the logit on average, with far wider intervals.
- **Not tested, for lack of free monthly data:**
  - elections (Blomberg, Frieden and Stein 2005 find pegs more likely to be kept before an election);
  - forward or NDF devaluation premia;
  - short-term external debt.

**Screening value** ([fig3_lift.png](results/fig3_lift.png), [lift.csv](results/lift.csv)). The out-of-sample
predicted risk of the final model (M8, L2 penalty), at a 3-month horizon, by decile. The top decile holds 34% of the
breaks. A rolling 15- or 20-year training window and a time trend were also tried; neither improved
the out-of-sample log loss ([training_window.csv](results/training_window.csv)).

![Lift](results/fig3_lift.png)

## Notes on the fatigue specification

- **The multiplicative update is order-free.** D += d(1 + βD) gives the same total in any order of the cycles,
  because 1 + βD is a product, so it cannot test sequence effects. The variant used here raises the exponent of each
  cycle with the damage already done.
- **The direction of an exponent rule depends on units.** With an exponent of the form m(1 − βD), whether damage
  makes a shock count more or less depends on whether the cycle is measured above or below one unit. Here cycles
  are measured against the gate, so they are always at least one unit.
- **In a hard peg the rate hardly moves until it breaks.** That is why reserves, the rate spread and market pressure
  are also tested as the stressed quantity.

## Limitations

- **Look-ahead in the regime classification.** The IRR de facto classification uses later data to classify a
  month. This affects the at-risk sample of all models equally.
- **Missing countries.** Daily BIS rates are missing for several breaks: Azerbaijan, Nigeria, Egypt, Argentina in
  2002. Of 694 breaks since 1975, 220 can be scored.
- **Choices made after seeing out-of-sample results.** These figures are optimistic:
  - The final model's penalty was picked among four values.
  - The regime dummies were added in the second round.
  - The three M8 additions were picked among ten candidates.
- **Unconfirmed recent moves.** Contagion counts breaks in months the IRR has not classified yet, using the same
  rule. These moves come from BIS monthly data that may be revised, such as Botswana's in September 2026.
- **Wide intervals.** Breaks cluster in a few countries. In the test period, Hungary and South Korea each have more than 30
  months with a break within three months, and India and Pakistan 21 each.

## Usage

```bash
pip install -r requirements.txt
python -m pegbreaks download   # about 1 GB of raw downloads, cached as compact tables in data/
python -m pegbreaks run        # about 6 minutes; --quick skips the sensitivity runs and the power simulation
pytest -q                      # synthetic tests, no downloads
```

## Outputs (`results/`)

| file | content |
|---|---|
| `run_log.txt` | full console output of the last run |
| `events.csv` | every break since 1975, with its type, size and whether it is in the hazard sample |
| `prereg.csv`, `insample.csv`, `sensitivity.csv` | pre-registered test |
| `extended.csv`, `extended_pairs.csv` | stronger baseline and other stress variables |
| `power.csv` | synthetic power study |
| `literature.csv`, `literature_by_decade.csv` | screen of ten literature-based additions, boosting, M8 by decade |
| `lift.csv`, `training_window.csv` | final model: screening value, calibration, lead time, training window |
| `watchlist.csv`, `watchlist_model_coefficients.csv` | current scores and the model behind them |
| `oil_exporters.csv` | breaks and reserve losses after the 2014 oil crash |
| `fig1_gains.png`, `fig2_power.png`, `fig3_lift.png` | figures |

## References

- ASTM E1049-85 (2017), Standard Practices for Cycle Counting in Fatigue Analysis.
- Beutel J., List S., von Schweinitz G. (2018), An evaluation of early warning models for systemic banking crises:
  does machine learning improve predictions?, Deutsche Bundesbank Discussion Paper 48/2018.
- Blomberg S. B., Frieden J., Stein E. (2005), Sustaining fixed rates: the political economy of currency pegs in
  Latin America, Journal of Applied Economics 8(2), 203-225.
- Bussière M., Fratzscher M. (2006), Towards a new early warning system of financial crises, Journal of
  International Money and Finance 25(6).
- Eichengreen B., Rose A., Wyplosz C. (1996), Contagious currency crises, NBER Working Paper 5681.
- Eichengreen B., Rose A., Wyplosz C. (1995), Exchange market mayhem: the antecedents and aftermath of speculative
  attacks, Economic Policy 10(21).
- Frankel J., Rose A. (1996), Currency crashes in emerging markets: an empirical treatment, Journal of International
  Economics 41(3-4).
- Glick R., Rose A. (1999), Contagion and trade: why are currency crises regional?, Journal of International Money
  and Finance 18(4), 603-617.
- Gruss B., Kebhaj S. (2019), Commodity terms of trade: a new database, IMF Working Paper.
- Ilzetzki E., Reinhart C., Rogoff K. (2019), Exchange arrangements entering the twenty-first century: which anchor
  will hold?, Quarterly Journal of Economics 134(2).
- Kaminsky G., Lizondo S., Reinhart C. (1998), Leading indicators of currency crises, IMF Staff Papers 45(1).
- Klein M., Marion N. (1997), Explaining the duration of exchange-rate pegs, Journal of Development Economics 54(2), 387-404.
- Kraay A. (2003), Do high interest rates defend currencies during speculative attacks?, Journal of International
  Economics 59(2).
- Krugman P. (1979), A model of balance-of-payments crises, Journal of Money, Credit and Banking 11(3), 311-325.
- Mitchener K., Pina G. (2016), Pegxit pressure: evidence from the classical gold standard, NBER Working Paper 22844.
- Miner M. (1945), Cumulative damage in fatigue, Journal of Applied Mechanics 12.
- Tudela M. (2004), Explaining currency crises: a duration model approach, Journal of International Money and
  Finance 23(5), 799-816.
- Wälti S. (2005), The duration of fixed exchange rate regimes, IIIS Discussion Paper 96, Trinity College Dublin.
