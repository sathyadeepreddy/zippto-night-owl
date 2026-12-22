# Night Owl data dictionary

All nine [processed Parquet tables](../data/processed) use Indian rupees (₹) and local dates in IST. The launch covers 28 September through 22 November 2026. Night includes 00:00 and excludes 04:00. The original order sets the hour, date and store even when a refund posts six hours later.

## Deliveries and assignments

### `deliveries.parquet` · 316,981 delivered orders

One row per real, deduplicated delivery. Count rows for orders. Multiple deliveries can share the same buyer, hour and store. Original transaction IDs are omitted.

| Column | Meaning and unit |
|---|---|
| `buyer` | Integer surrogate customer key. Join many deliveries to one assignment. |
| `city`, `store_id` | Canonical city from the store master and fulfilling store code. |
| `service_date`, `hr` | Local placement date and hour (0–23). |
| `wk` | Monday-based week, −7 through 0 before launch and 1–8 after launch. Add 8 for the dashboard’s weeks 1–16. |
| `arm` | Assigned night fee policy, `control` (₹25) or `free_delivery` (₹0). Applies to night fees only. |
| `on_time` | True when delivery took at most the promised minutes (15 night, 10 day). |
| `gmv`, `discount` | Gross basket value and discount, both positive or zero in ₹ per order. |
| `delivery_fee` | Fee collected, ₹ per order. |
| `refund` | Linked reversal as a positive ₹ amount, zero if absent. A refund adds no trip. |
| `rider`, `pack` | Rider and packaging cost, ₹ per order. Rider costs ₹58 at night, ₹42 at 04–06 and 22–24, ₹34 otherwise. Packaging costs ₹7. |
| `rate` | Goods margin fraction, 0.22. |
| `fixed`, `store_orders` | Entire shift cost in ₹ and its full delivered count, repeated on each night delivery. Both zero by day. Never sum these repeated values. |

### `users.parquet` · 42,000 assigned customers

| Column | Meaning and unit |
|---|---|
| `buyer` | Unique project-specific integer assigned by ranking hashed source IDs. Use this table as the starting point for intent-to-treat estimates so non-buyers remain included. |
| `city` | Customer city at assignment. |
| `arm` | Randomised fee group, same codes as deliveries. |
| `tenure` | Days from signup to assignment. |

### `store_nights.parquet` · 896 scheduled shifts

| Column | Meaning and unit |
|---|---|
| `store_id`, `service_date` | Joint key, one enabled store and local night date. Join only night orders on both fields. |
| `city` | Store city. |
| `orders` | Delivered orders across all four hours and both groups, including zero if idle. |
| `fixed` | ₹2,300 per scheduled store-night. Sum here for the full bill. |
| `unallocated` | ₹ charge without a delivery to absorb it. Equals the full cost on empty nights, zero otherwise. |

### Derived measures in DuckDB

The [orders view](../sql/01_clean.sql) adds `night` and `post` flags, `period` (Day or Night) and `band` (hour range). All amounts below are ₹ per delivery.

- Gross AOV is mean `gmv`. Net AOV is mean `net_gmv` = mean of GMV less refunds. Refund rate divides total refunds by total gross GMV.
- `goods` = 0.22 × (GMV − discount). `revenue` adds the delivery fee. `variable_cm` subtracts rider and packaging costs from revenue.
- `store_night_cost_share` = `fixed / store_orders` at night, zero by day. Freeze the denominator before filtering. A 50-order night costs ₹46 per trip. A subset of 20 trips carries ₹920. Add idle costs separately for full-night, all-arm totals only.
- Cost-sheet contribution `cm` = 0.22 × (GMV − discount) + delivery fee − rider − packaging − frozen share. `net_cm` deducts 22% of the refund and `full_cm` deducts 100%. `floor_delta` is the extra margin from flooring negative refund-adjusted goods margin at zero. The published estimate allows negatives.
- Repeat rate is the fraction of buyers with at least two delivered orders within the selection. On-time rate is the fraction of deliveries meeting their own promise.

## Experiment estimates

`weekly_experiment.parquet` contains 32 night estimates. `week` is launch week 1–8 and `calendar_week` is dashboard week 9–16. One row per week and `metric`.

`halo_summary.parquet` contains 18 daytime estimates, one per `source`, `metric` and `window`. Windows are `pre`, `post` (eight weeks each) and `change` (post minus pre per customer). Under `assignment`, compare randomised groups. Under `self_selected`, compare observed night buyers with non-buyers. This second comparison is descriptive.

| Shared column | Meaning and unit |
|---|---|
| `metric` | `trips` (orders/user), `gross` (₹ GMV/user), `variable` (₹ variable CM/user), `conversion_pct` (% of users buying) or `aov` (₹ gross GMV/order). |
| `control`, `free` | Reference and comparison estimates in metric units. For self-selection these mean non-buyers and night buyers respectively. |
| `n_control`, `n_free` | Customer counts in those groups. |
| `delta`, `low`, `high` | Comparison minus reference and lower/upper 95% confidence limits in metric units. Conversion differences are percentage points. |
| `lift`, `lift_low`, `lift_high` | Relative effect and 95% limits in %. Divide by the absolute reference estimate. Null when the reference is too close to zero for a meaningful ratio. |
| `test`, `p` | Test name and two-sided p-value (0–1). |
| `se`, `mde` | Standard error and approximate minimum detectable effect at 80% power, in difference units. |
| `smd` | Standardised mean difference, in pooled standard deviations. |

## Night demand forecasts

`forecast_backtest.parquet` has 336 rows, one per city, model, training cutoff and held-out day.

| Column | Meaning and unit |
|---|---|
| `city`, `model` | Market and candidate model (seasonal, mean7, ridge or damped). |
| `origin`, `date` | Last training date and predicted date in the following seven days. |
| `actual`, `prediction` | Observed and estimated city night orders for that day. Actuals repeat across models. |
| `selected` | True for the model with the lowest city WAPE across three validation weeks. |

### Outlook from 23 November to 20 December 2026

`forecast_daily.parquet` (140 rows), `forecast_weekly.parquet` (20) and `forecast_period.parquet` (5) each have one row per market and starting date. Choose one time grain. The Network row already includes all four cities.

| Column | Meaning and unit |
|---|---|
| `city`, `model` | Market and selected model. Network uses the bottom-up sum of city estimates. |
| `date`, `end` | Inclusive start and end dates for the selected horizon. |
| `week` | Forecast week of the start date, 1–4. The 28-day file starts in week 1. |
| `calibration_n` | Number of historical errors used for the interval. Daily errors pool within lead week. Period estimates use 15 overlapping 28-day errors. |
| `orders`, `paid_orders` | Expected delivered trips under the observed mix and modeled all-paid policy. |
| `cm`, `paid_cm` | Total contribution after staffing in ₹ for those two scenarios. |
| `density`, `paid_density` | Expected trips per scheduled store-night under each scenario. |
| `target`, `paid_target`, `free_target` | Minimum whole trips per store-night to break even at current, paid and free unit margins. Null for Network because these targets are city-specific. |

The following fields use the units of their point estimate. Each pair lists the lower and upper planning bounds. The [calibration method](forecast.md) uses rolling RMSE and normal multipliers. Recompute aggregate uncertainty from joint errors rather than adding interval endpoints.

| Estimate | 80% bounds | 95% bounds |
|---|---|---|
| `orders` | `orders_low80`, `orders_high80` | `orders_low95`, `orders_high95` |
| `paid_orders` | `paid_orders_low80`, `paid_orders_high80` | `paid_orders_low95`, `paid_orders_high95` |
| `cm` | `cm_low80`, `cm_high80` | `cm_low95`, `cm_high95` |
| `paid_cm` | `paid_cm_low80`, `paid_cm_high80` | `paid_cm_low95`, `paid_cm_high95` |

Only the period file also retains the earlier empirical half-widths (absolute errors, same units as the estimate).

- `orders_empirical_radius80` and `orders_empirical_radius95`
- `paid_orders_empirical_radius80` and `paid_orders_empirical_radius95`
- `cm_empirical_radius80` and `cm_empirical_radius95`
- `paid_cm_empirical_radius80` and `paid_cm_empirical_radius95`
