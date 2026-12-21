# Demand and store costs · 23 November to 20 December 2026

**Plan for about 14,141 night deliveries if fees stay unchanged.** That is 31.56 orders per store-night across 16 enabled stores. Break-even at the network’s historical mix requires 48. Even the upper planning range leaves a material loss.

![City forecasts](../reports/figures/10_forecast.png)

## How the models were chosen

Each city has 56 daily observations beginning Monday 28 September. The three forecast origins end on 1, 8 and 15 November, after 35, 42 and 49 training days. Each predicts seven unseen days before the next refit. We compare the same 21 target dates in each city.

- Seasonal naive repeats the last observed week.
- Mean7 holds the last seven-day average constant.
- Ridge uses day-of-week indicators and a linear trend with a damped future slope.
- Damped smoothing updates a local level, trend and additive weekly seasonal pattern. Coefficients are fixed in [the implementation](../src/forecast.py).

Pick the lowest WAPE in each city and refit on all 56 days. Add the chosen city forecasts for network demand. The model comparison uses future observations only to score predictions. The displayed network score is a selection-period estimate and may be optimistic. We have no separate four-week test period.

| City | Same weekday WAPE | Mean7 WAPE | Ridge WAPE | Damped WAPE | Winner | MAE | RMSE | MAPE |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| Bengaluru | 9.05% | 6.95% | 7.16% | 7.26% | Mean7 | 11.97 | 14.74 | 7.24% |
| Gurugram | 10.18% | 6.89% | 7.27% | 8.26% | Mean7 | 6.35 | 7.79 | 7.03% |
| Hyderabad | 9.96% | 7.57% | 7.43% | 8.32% | Ridge | 6.50 | 7.94 | 7.38% |
| Mumbai | 9.39% | 8.59% | 9.50% | 8.68% | Mean7 | 13.72 | 16.82 | 8.85% |

The network sum has daily MAE 16.66 orders, RMSE 21.18, WAPE 3.26% and MAPE 3.29%. WAPE divides total absolute error by total observed demand. MAPE weights small days more heavily and excludes any zero actual. All observed city-days were positive.

## Weekly outlook

| Week starting | Bengaluru | Gurugram | Hyderabad | Mumbai | Network | 80% range | 95% range |
|---|---:|---:|---:|---:|---:|---:|---:|
| 23 Nov | 1,223 | 619 | 584 | 1,111 | 3,537 | 3,417–3,658 | 3,353–3,722 |
| 30 Nov | 1,223 | 619 | 582 | 1,111 | 3,535 | 3,357–3,713 | 3,263–3,807 |
| 7 Dec | 1,223 | 619 | 581 | 1,111 | 3,534 | 3,372–3,697 | 3,286–3,783 |
| 14 Dec | 1,223 | 619 | 581 | 1,111 | 3,534 | 3,339–3,729 | 3,236–3,833 |

Summing unrounded forecasts gives 14,141.1 for the full period. The central 80% planning range is 13,378–14,905 and the 95% range is 12,973–15,309. Rounding each week first changes the sum.

## Scenario economics

Current mix uses each city’s observed variable contribution and projected volume. For the all-paid scenario, multiply city forecasts by the historical ratio of control orders per assigned customer to pooled orders per assigned customer. Multiply by paid variable contribution per order. Both cases subtract ₹2,300 for each of 112 store-nights per city. Contribution is before other overhead. These are modeled scenarios under stable order mix and capacity, not causal forecasts.

| City | Orders | Current density / required | Paid density / required | Free required |
|---|---:|---:|---:|---:|
| Bengaluru | 4,892 | 43.68 / 47 | 41.43 / 38 | 60 |
| Gurugram | 2,476 | 22.11 / 49 | 19.95 / 38 | 64 |
| Hyderabad | 2,329 | 20.80 / 47 | 19.76 / 37 | 62 |
| Mumbai | 4,444 | 39.68 / 48 | 36.35 / 38 | 64 |

| City | Current CM (95% range), ₹ | Paid CM (95% range), ₹ |
|---|---:|---:|
| Bengaluru | −15,971 (−43,700 to +11,758) | +29,328 (−3,600 to +62,256) |
| Gurugram | −139,533 (−149,464 to −129,602) | −121,159 (−132,635 to −109,682) |
| Hyderabad | −141,948 (−154,290 to −129,607) | −117,546 (−132,492 to −102,600) |
| Mumbai | −44,251 (−56,874 to −31,628) | −5,454 (−20,373 to +9,464) |
| Network | −341,703 (−398,835 to −284,571) | −214,831 (−282,600 to −147,062) |

Bengaluru warrants a paid test. Mumbai is near the boundary. In Gurugram and Hyderabad, pricing alone is unlikely to fix low volume. Confirm how much of the staffing bill is avoidable before shortening hours.

## What the ranges mean

For each selected model, refit at daily rolling origins after at least 14 observations. Collect signed errors by forecast horizon. Pool daily errors within each lead week. Use whole seven-day errors for weekly totals and intact 28-day errors for the full period. Sum contemporaneous city errors before calibrating network ranges so offsetting errors survive. The radius uses the root mean squared error for the relevant horizon multiplied by 1.28155 or 1.95996. This approximates errors with a zero-centred normal distribution and incorporates squared bias in the scale. Interval endpoints across weeks or cities should not be added.

There are only 15 overlapping 28-day error windows. The original empirical 95% radius hit the maximum absolute error. The old 80% and 95% network ranges were 13,313–14,970 and 13,297–14,985. The period file retains those empirical radii. The updated normal approximation can extend beyond observed extrema. Overlap reduces effective information and the shape of the tails is uncertain. Independent coverage has not been established. The same short history informed model selection. The ranges propagate demand error only and hold margins, price response, staffing and the four-store footprint fixed. They omit weather, holidays, promotions, competitor response and any new pricing regime. The trial-wide paid-to-pooled ratio could overstate the demand loss if the waiver’s effect continues to fade.

[Daily and weekly results](estimates.md#demand--daily) · [Model scores](estimates.md#forecast-validation) · [Daily forecast file](../data/processed/forecast_daily.parquet) · [Rolling predictions](../data/processed/forecast_backtest.parquet)
