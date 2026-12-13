# fx-peg-breaks

Do currency pegs wear out? Does fatigue, accumulated from past swings of the exchange rate by rainflow counting and
Miner's rule, predict a peg break better than the current state of the peg?

**Answer: no.** Accumulated damage does not predict a break better than the current state, whether it is convex,
weighted by the order of the shocks, or computed on reserves or market pressure. The null is informative: a fatigue
effect as large as that of volatility would be found half the time. What does predict a break is the current state
(reserve losses, volatility, real overvaluation, the type of regime) and three outside signals: breaks of other pegs
in the region, a falling US short rate and a fall in the country's commodity terms of trade.

## Key results

220 breaks in 76 countries since 1975; a pre-registered walk-forward test 1990-2025. Gain in out-of-sample log
likelihood in nats over 17,752 months, with 95 % intervals from resampling countries.

| Model | 1 month | 3 months |
|---|---|---|
| Fatigue (M3, exponent chosen in training) against the current state (M1) | -1.2 [-3.5, 0.9] | -1.8 [-5.9, 1.8] |
| Sequence-dependent damage (M5) against M1 | -0.2 [-4.1, 3.5] | -1.4 [-6.1, 3.3] |
| **M8:** regional breaks + US rate + terms of trade, against M7 | **+12.4** [5.0, 20.6] | **+29.0** [13.9, 46.2] |

- **Power:** a fatigue effect of half a standard deviation, about the effect of volatility, is detected in 50 % of
  synthetic runs.
- **Screening value:** the base rate is 0.84 % a month; M8's top decile of risk holds 34 % of the breaks within three
  months (8.3 % of its months, against 2.4 % overall).
- **Caution:** the three M8 additions were picked among ten candidates on the same test period, and most of the gain
  comes from 2008, so read M8 as a promising screen, not a confirmed model.
- **Watchlist** (daily data to 24 November 2026): Algeria is the clear outlier at 6.6 % within three months (5.2 %
  recalibrated); the hard pegs are at the bottom.

![Fatigue variants against the current state](results/fig1_gains.png)

*Out-of-sample gain of each fatigue variant over the current state of the peg, 3-month horizon; right of zero means the extra term helps.*

![Breaks by decile of predicted risk](results/fig3_lift.png)

*Realised and predicted chance of a break within three months by decile of predicted risk (M8).*

## How it was done

- **Events:** managed regimes up to ±5 % bands by the Ilzetzki-Reinhart-Rogoff fine codes; a break is a depreciation
  of 5 % beyond the past year's median move, or a switch to a float with 5 % depreciation.
- **Damage:** rainflow on the daily log rate against the anchor over the current spell, cycles counted only once
  closed, damage as the sum of (range / 1 %)^m with m from 1 to 4, plus a sequence-dependent variant.
- **Evaluation:** pooled logits, each year predicted by a model fitted on earlier months only; the test was written
  down in [PLAN.md](PLAN.md) before any model was fitted; power from synthetic breaks on the real covariates.

## More

- [DETAILS.md](DETAILS.md): how to install and run it, what a portfolio manager can take from it, literature, data,
  method, every result, notes on the fatigue specification, limitations, outputs and references
- [PLAN.md](PLAN.md): the pre-registration
- [results/watchlist.csv](results/watchlist.csv): current scores; `results/run_log.txt`: the full run

## Data and licence

All public and downloaded by the code: IRR regimes, BIS exchange rates, IMF reserves, CPI, rates and commodity terms
of trade, FRED; [results/data_manifest.csv](results/data_manifest.csv) records the date and SHA-256 of each download.
The IRR classification uses later data to classify a month, which affects the at-risk sample of all models equally.
Code: MIT.
