# The forward risk premium in PJM: selling ICE next-day power, hedged with DEC bids

Electricity cannot be stored cheaply, so its wholesale price can spike far above normal: in PJM, the grid operator for much of the eastern US, power that usually costs about \$40/MWh averaged over \$1,000 during a 2022 winter storm. Utilities that must keep supplying customers at fixed rates therefore pay a little extra to lock in tomorrow's price, and whoever sells them that certainty earns a premium, much like an insurer.

One such contract is the next-day forward for PJM peak power traded on ICE (Intercontinental Exchange). Is it priced above PJM's day-ahead price? And can a simple forecast pick the days on which selling it pays after costs? This repository tests both out of sample on delivery days Jan 2, 2020 – Oct 30, 2026, the last day with data.

The short answer is yes, but only with a selective strategy. The forward has been priced above day-ahead by about \$0.74/MWh on average, a premium that trading costs nearly erase. A ridge-regression forecast that sells only on days with a large expected premium turns it into an out-of-sample **Sharpe ratio of 1.14** and an **annual return on capital of about 23%** over 2020–2025, net of costs.

![Cumulative profit: ridge rule vs selling every day](figures/headline_pnl.png)

## Background

**Two prices for the same hour.** PJM runs two wholesale markets for each hour of electricity, where generators, utilities and traders buy and sell power:
- the **day-ahead (DA) market**: bids close at 11:00 Eastern Prevailing Time (EPT) on the day before delivery, and hourly prices are posted by 1:30 p.m.;
- the **real-time (RT) market**, which settles any difference from the day-ahead schedule every 5 minutes on the day itself.

The two prices are close on average but behave very differently. At PJM Western Hub, peak hours (hours ending 08–23, i.e., 7:00–23:00; HE08–23) of 2019–2024:

| Daily peak average, \$/MWh | Mean | Std | Max | Skewness |
|---|---:|---:|---:|---:|
| Day-ahead | 44.0 | 26.1 | 180 | 2.0 |
| Real-time | 43.6 | 41.0 | 1,112 | 14.2 |

Real-time prices have rare but extreme spikes: the real-time peak average was more than twice the day-ahead one on 10 of the 1,451 days.

**Why not trade DA − RT directly?** In an earlier study of virtual bids (INCs and DECs, defined below) at 1,072 PJM nodes, forecasts of the DA − RT spread built from public data were not reliably profitable after trading costs over 2024–2026, and both their gains and their losses came mostly from a few real-time price spikes. This study instead explores a way to earn a premium while largely avoiding RT exposure.

**The forward contract.** ICE's **PDP** (PJM Western Hub Real-Time Peak Daily) is a next-day forward settled on PJM's real-time price:
- one lot is 50 MW over the 16 peak hours of one day (800 MWh);
- it is cash-settled at the average real-time price of those hours;
- it is traded mostly in the morning of the day before.

Its price F is a market forecast of tomorrow's real-time price plus whatever buyers are willing to pay for certainty. A seller of PDP collects that extra payment, but, like an insurer, pays out when the real-time price spikes (Bessembinder & Lemmon, 2002).

## The trade

**Removing the real-time risk.** To remove the real-time exposure, the PDP sale is paired with a DEC. A DEC (decrement bid) is a purely financial bid in PJM's day-ahead market: it buys power at the day-ahead price and sells it back at the real-time price, earning RT − DA with no physical delivery (an INC, or increment bid, is the reverse). For each delivery day D, the trade combines the two:

| Leg | When | Earns per MWh |
|---|---|---|
| Sell 1 lot of ICE **PDP** | morning of D−1 | F − RT |
| **DEC** 50 MW at Western Hub | bid by 11:00 EPT on D−1 | RT − DA |
| **Net** | | **F − DA** |

The real-time price cancels, so the position earns the forward premium F − DA.

## Main results

The results below are evidence of a premium and of a filter that helps. They do **not** describe a production strategy: see [Limitations](#limitations).

**Baseline: trade every day, no model.** Before any forecast, this is what each position earns if it is simply held on every delivery day, Jan 3, 2019 – Dec 31, 2024 (1,451 days; [results/premium_2019_2024.csv](results/premium_2019_2024.csv)). The forecasting rules below are judged against this baseline.

| Position held every day, \$/MWh | Mean | 95% confidence interval of mean | Std | Worst day | Sharpe |
|---|---:|---:|---:|---:|---:|
| Sell PDP only (F − RT) | +1.11 | [−0.58, 2.42] | 31.0 | −930 | 0.57 |
| DEC only (RT − DA) | −0.37 | [−1.70, 1.36] | 30.8 | −101 | −0.19 |
| Sell PDP + DEC (F − DA), zero cost | **+0.74** | **[0.39, 1.12]** | 6.2 | −63 | 1.91 |
| Sell PDP + DEC, cost \$0.65/MWh | +0.09 | [−0.26, 0.47] | 6.2 | −64 | 0.24 |

Day by day, F − DA is positive on 56% of days, within ±\$5/MWh on 82% of them, and right-skewed (panels a–b below).

![The premium F - DA](figures/premium.png)

The premium exists: its 95% confidence interval, [0.39, 1.12] \$/MWh, stays above zero when any single year or the 5% most extreme days are left out (panel c; ISO-week block bootstrap; [results/premium_robustness.csv](results/premium_robustness.csv)). Hedging cuts the daily standard deviation from about \$31 to \$6/MWh. But the premium is of the same size as the estimated all-in cost of \$0.65/MWh: the all-years interval contains that cost, and without the 5% most extreme days the interval, [0.17, 0.54], lies wholly below it. Trading every day therefore earns close to nothing, and earning the premium after costs requires selling only on selected days, which is what the forecast below does.

**With a model: sell only on days with a large forecast premium.** Each trade day, before the 11:00 EPT day-ahead deadline, a model forecasts the next delivery day's premium F − DA from 27 features known at that time (ICE trading, recent PJM prices, natural gas prices and the calendar). The rule sells 1 lot plus the DEC if the forecast premium exceeds the cost of \$0.65/MWh, and stays out otherwise. Each test year is forecast by a model fit only on earlier years; the other models use similar rules (see [Method](#method)). Walk-forward test, 2020–2025, per lot, net of costs ([results/strategies_2020_2025.csv](results/strategies_2020_2025.csv)):

| Rule | Sharpe | Net \$k / yr | ARR* | Max drawdown \$k (% of capital) | Days traded |
|---|---:|---:|---:|---:|---:|
| **Ridge, selective** (sell if forecast premium > \$0.65) | **1.14** | **+97** | **22.7%** | 124 (29%) | 693 |
| Ridge, selective, cost \$1.05/MWh | 0.98 | +79 | 18.5% | 113 (26%) | 438 |
| Boosted trees | 0.84 | +73 | 17.2% | 122 (29%) | 808 |
| Neural net (MLP, 2 hidden layers 32→16, 5 seeds) | 0.89 | +77 | 18.0% | 118 (28%) | 638 |
| Logistic (direction) | 0.97 | +81 | 19.0% | 149 (35%) | 840 |
| Always sell | 0.02 | +2 | 0.4% | 242 (57%) | 1,436 |
| Extreme-day filter (skip predicted spike days) | −0.62 | −46 | −10.7% | 314 (73%) | 1,333 |

\*Annual return on capital (ARR): average annual net P&L ÷ \$427k of capital per lot (see [Capital](#capital)).

Cumulative net P&L per lot, 2020–2026 (2026 shaded), and drawdown:

![Cumulative profit](figures/cumulative_pnl.png)

### What we learned

1. **The value comes from skipping low-premium days, not from avoiding spikes.** Every rule that sells only on days with a high forecast premium beats always selling. Over 2020–2025, the ridge rule earns \$571k more per lot in total, with a 95% interval of [\$415k, \$754k] from an ISO-week block bootstrap ([results/vs_always_sell.csv](results/vs_always_sell.csv)). A classifier that only skips predicted spike days does worse than always selling: −\$46k a year against +\$2k.
2. **A regularized linear model is enough.** With about 240 delivery days a year and low signal (out-of-sample rank correlation of the forecast with the outcome is 0.06–0.38 by year, [results/forecast_skill.csv](results/forecast_skill.csv)), a neural network does not beat ridge. The MLP has 1,633 parameters against 249–1,685 training days, and early stopping picked a very early epoch: within the first 20 in 31 of 35 fits, and the very first one in 9, so there was little non-linear structure for it to learn. In a pre-registered research run, done once, it earned \$122k less than ridge over 2020–2025, with a 95% interval of [−\$303k, +\$31k] (ISO-week block bootstrap), so the difference is not statistically significant.
3. **Results vary a lot by year** ([results/ridge_by_year.csv](results/ridge_by_year.csv)): +\$408k in 2022 and +\$214k in 2024, but −\$76k in 2023 and close to zero in 2020 and 2025. With one decision a day, the 2020–2025 Sharpe ratio has a standard error of about 0.41, so its 95% interval is roughly [0.3, 1.9].
4. **2026 is reported separately.** January 2 – October 30, 2026 added +\$570k per lot, but it also contains the worst day of the sample. On Jan 26, 2026, a Monday cold-snap delivery sold on the Friday before, the day-ahead price (\$638.7) overshot both the forward (\$412.8) and the real-time price (\$338.6), and the position lost \$181k per lot. Every forecasting model sold that day. Including 2026, the ridge Sharpe is 1.19 and the maximum drawdown \$225k (53% of capital); see [results/risk.csv](results/risk.csv).

### How accurate is the forecast?

The forecast itself is weak: it gets the direction right on 54% of days. As a filter, though, it is useful: the days it sells earn a mean premium of +\$1.70/MWh, while the skipped days average −\$0.31. The three years with the weakest forecasts (rank correlation of 0.11 or less: 2020, 2023 and 2025) are also the years with little or no profit (+\$5k, −\$76k and +\$2k per lot).

<details>
<summary>Accuracy by year</summary>

Ridge rule (sell if the forecast premium exceeds the cost), cost \$0.65/MWh ([results/forecast_skill.csv](results/forecast_skill.csv)). Premium = F − DA in \$/MWh. "Direction right" means the forecast and the realized premium have the same sign.

| Year | Rank correlation of forecast with outcome | Direction right | Days sold | Mean premium, days sold | Mean premium, days skipped |
|---|---:|---:|---:|---:|---:|
| 2020 | 0.11 | 51.8% | 22 | +0.96 | +0.34 |
| 2021 | 0.27 | 57.6% | 147 | +0.90 | −1.09 |
| 2022 | 0.38 | 58.5% | 164 | +3.76 | −0.16 |
| 2023 | 0.06 | 48.4% | 127 | −0.09 | −0.45 |
| 2024 | 0.26 | 55.6% | 71 | +4.41 | −0.35 |
| 2025 | 0.08 | 53.4% | 162 | +0.67 | −1.10 |
| **2020–2025** | **0.16** | **54.2%** | **693** | **+1.70** | **−0.31** |
| 2026 (to Oct 30) | 0.29 | 63.2% | 155 | +5.25 | +1.20 |

</details>

### What the model learned

Ridge coefficients are in \$/MWh of forecast premium per one standard deviation of each feature. They are refit for every test year ([results/ridge_coefficients.csv](results/ridge_coefficients.csv)). The largest coefficients in the last fit (2019–2025), with the number of the 7 yearly fits that agree in sign:

| Feature | Coefficient | Same sign | Reading |
|---|---:|---:|---|
| Forward price F | +0.53 | 7/7 | The higher the price level, the larger the premium |
| Latest known DA price | +0.51 | 7/7 | (moves with F: together, a price-level effect) |
| F − day's lowest ICE trade | +0.26 | 7/7 | Buyers paying up during the session |
| Season (month sine) | +0.18 | 7/7 | Larger premium in spring (Mar–May), smaller in fall (Aug–Nov) |
| ICE high − low | +0.15 | 7/7 | Wide trading range, uncertain buyers |
| 20-day RT volatility | −0.13 | 7/7 | Possibly, recent volatility is already priced into DA |
| Henry Hub gas price | −0.12 | 6/7 | For a given power price, cheaper gas means a tighter market (higher implied heat rate) |
| ICE volume | +0.12 | 7/7 | Heavy hedging demand |
| Monday delivery (sold Friday) | +0.11 | 7/7 | A weekend of uncertainty |

This reads like hedging pressure: the premium is larger when prices are high, the market is tight and buyers are active. Three caveats apply:
- The size of the coefficients changes a lot between fits, because cross-validation picks a different penalty each year: the coefficient on F ranges from +0.09 (fit for 2022) to +0.83 (fit for 2025). Read the ranking and the signs, not the values.
- The features are correlated (F and DA move together), so no single coefficient is a causal effect.
- Some features change sign from fit to fit and should not be interpreted: the recent realized premia, the latest real-time prices and the 7-day DA − RT spread agree in sign in at most 4 of the 7 fits.

## Method

**Timing.** Every feature is known before **11:00 EPT on the trade day**, PJM's day-ahead bid deadline. That day is usually D−1; for a Monday delivery it is the Friday before.

**Features** (27 per delivery day, [premium/features.py](premium/features.py)):
- ICE trading (8): price, high − low range and where the price sits in it (4 in total), trades, counterparties, volume, change from the previous day;
- recent PJM Western Hub prices (6);
- recent realized premia (3);
- Henry Hub gas price and its change (2);
- calendar (8).

**Models** ([premium/models.py](premium/models.py)):
- The main model is ridge regression of y = DA − F. The target is winsorized: values beyond its 2.5% and 97.5% quantiles in the training years are set to those quantiles, so a few spike days do not dominate the fit. The features are standardized to mean 0 and standard deviation 1 using the training years, so the ridge penalty treats them equally. α is chosen from 21 values by leave-one-out cross-validation inside the training set.
- Comparison models: median gradient boosting, logistic regression for the sign, a boosted classifier for spike days, and a neural network: a multilayer perceptron with two hidden layers of 32 and 16 ReLU units (27 features plus 6 missing-value indicators give 33 inputs; 33 → 32 → 16 → 1; 1,633 parameters, against 34 for ridge), trained with Adam and L2 penalty 1e-3, early-stopped on the last 20% of training days in time order, and averaged over 5 seeds. The architecture was fixed in advance as a deliberately small network and was not tuned.

**Walk-forward.** Each test year from 2020 to 2026 is predicted by models fit on all earlier delivery days, starting in 2019. All settings were fixed before looking at test years.

**Rules and P&L.** Each rule turns the forecasts into a position for every delivery day: +1 = sell 1 lot plus the DEC (earns F − DA), −1 = the reverse (buy 1 lot plus an INC, earns DA − F), 0 = no trade.

<details>
<summary>Position rule for each model</summary>

| Rule | Position |
|---|---|
| Ridge, boosted trees, neural net | +1 if the forecast premium −ŷ exceeds the cost c, else 0 (ŷ is the model's forecast of y = DA − F) |
| Logistic (direction) | +1 if P(DA > F) < 0.4; −1 if > 0.6; else 0 |
| Extreme-day filter | +1 every day, except 0 when the predicted probability of DA − F > \$10/MWh is more than twice its training-period rate |
| Always sell | +1 every day (the baseline) |

</details>

Daily P&L = 800 × (position × (F − DA) − |position| × c), so a day without a trade counts as 0. The cost c = \$0.65/MWh (central estimate) or \$1.05 (high estimate) covers exchange, clearing and broker fees, PJM virtual-bid charges and slippage.

<details>
<summary>Cost breakdown</summary>

These are estimates, not measured execution costs: PJM operating-reserve (uplift) charges on DECs of \$0.21–0.46/MWh depending on the year (PJM market monitor's 2023 State of the Market report), ICE exchange, clearing and broker fees of \$0.05–0.10 (assumed), and slippage of \$0.25–0.60 (from the daily range of ICE trade prices); PJM's Schedule 9-1 administrative fee (about \$0.28/MWh) is not included, as it is unclear whether it applies to virtual bids.

</details>

**Statistics.**
- Sharpe = mean / std of delivery-day P&L × √250, with days without a trade counted as 0.
- Drawdown is measured from the previous peak of cumulative P&L, starting from 0; profits are not reinvested.
- Intervals come from an ISO-week block bootstrap with 3,000 draws.

## Capital

Returns are expressed on **\$427k per lot**, an estimate of the collateral needed for the hedged position. It has three parts, using 2022–2026 quantiles:
- \$197k for the ICE leg's 99.5% one-day loss;
- \$49k for the PJM leg's 97% one-day loss;
- \$181k for the worst observed strategy day.

PJM's minimum capitalization for virtual bidders is not included; counting it would lower the ridge rule's ARR to about 10%.

## Limitations

- **Small sample and unstable years.** One decision a day, about 240 a year.
- **The left tail is not controlled.** One day lost 42% of the assumed capital.
- **Thin market.** The median day in 2019–2024 traded 12,800 MWh (16 lots) in EIA's window, so even 2–5 lots a day would be 13–31% of the day's volume and would likely move the price.
- **Price is a daily average, not a fill.** F is EIA's volume-weighted average of ICE trades between 07:00 and 12:00 EPT, a window that runs one hour past the 11:00 decision time. Real fills would differ.
- **Costs are estimates**, not measured executions.

## Reproduce

The repository contains no price data (see [Data](#data)). Steps 1–2 download it: PJM prices with your own Data Miner 2 API key, and public EIA files.

<details>
<summary>Commands</summary>

```bash
pip install -r requirements.txt
export PJM_API_KEY=...               # your PJM Data Miner 2 key (PowerShell: setx PJM_API_KEY "...")
python scripts/01_download_pjm.py    # Western Hub hourly DA and RT, 2019 to Oct 2026 (~40 min: 6 requests per minute)
python scripts/02_download_eia.py    # ICE next-day trades and Henry Hub prices from EIA
python scripts/03_build_features.py
python scripts/04_walk_forward.py    # ~15 s on 2 cores (most of it the MLP); --no-mlp to skip it
python scripts/05_evaluate.py        # writes results/
python scripts/06_figures.py         # writes figures/cumulative_pnl.png
python scripts/07_premium_figure.py  # writes figures/premium.png and results/premium_robustness.csv
python scripts/08_headline_figure.py # writes figures/headline_pnl.png
pytest tests
```

Raw and intermediate files go to `./data` and `./outputs` (or `$PREMIUM_DATA_DIR`, `$PREMIUM_OUT_DIR`). Both are git-ignored.

</details>

## Data

This repository contains **code, aggregate statistics and figures only**: no prices, features or daily P&L, because PJM's terms do not allow redistributing its data, or data derived from them, without a Redistribution License.

<details>
<summary>Data sources</summary>

- **PJM Western Hub hourly LMPs** (pnode 51288), feeds `da_hrl_lmps` and `rt_hrl_lmps`, from [PJM Data Miner 2](https://dataminer2.pjm.com/).
- **ICE next-day trades** (product "PJM WH Real Time Peak") from [EIA's wholesale market data](https://www.eia.gov/electricity/wholesale/).
- **Henry Hub daily spot price** from [EIA](https://www.eia.gov/dnav/ng/hist/rngwhhdd.htm).

</details>

## Reference

Bessembinder, H. and Lemmon, M. L. (2002). Equilibrium pricing and optimal hedging in electricity forward markets. *Journal of Finance* 57(3), 1347–1382. https://doi.org/10.1111/1540-6261.00463

## License

MIT
