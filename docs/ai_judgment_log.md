# AI judgment log

AI assisted with the draft pipeline, SQL, tests, notebook and wording. The checks below show where the calculations changed and how to reproduce them.

| Check | What went wrong or needed judgment | Evidence and correction |
|---|---|---|
| Event identity | The initial exact-row check caught 1,133 copies. | Grouping by complete event ID found 2,569 more. Compare economic fields after correcting both clock and city. See test_duplicate_equivalence and the conflicting-copies assertion. |
| Metric definitions | The preliminary analysis used net AOV and netted refunds before applying 22%. | Q4 asks for GMV. The cost sheet applies 22% to GMV less discounts. Night AOV changes from ₹462.16 to ₹475.08. The base margin is −₹21.52 per trip. Keep −₹24.36 and −₹34.44 as sensitivities. |
| Currency precision | The initial floating-point comparison counted 277 trips below the discount. | ₹245.66 less ₹208.81 equals ₹36.85. ₹258.71 less ₹219.90 equals ₹38.81. Both equal the recorded discount. Integer paise and DuckDB decimals agree on 275 strictly negative bases. test_refund_precision reproduces both results. |
| Fixed cost | A direct floating-point sum returned ₹2,060,799.999999941 for a ₹2,060,800 bill. | Q6 and Q7 take the bill from the calendar. Grouped slices use compensated summation. Each store-night reconciles after splitting by arm and hour. |
| Execution | The notebook kernel could not open a network socket in the build environment. | The runner executes each cell in order in a fresh IPython process, captures rich output and validates the notebook. The final cell reruns the 12 queries against the snapshot. |

These checks establish agreement between implementations under the documented assumptions. They do not establish the organiser’s private answer key or the causal effect of launching the service.

## Phase 2 checks

- The order lift displays as 14.855% at three decimals. Rounding that display again changes the hundredths digit. The unrounded count ratio gives 14.8549978189…%, so the two-decimal answer is 14.85%.
- A two-term bridge using just incremental trips and lost fees missed ₹3,745.99 under the base formula. The fee-exclusive contribution per order differs between arms. Including this mix term reconciles the bridge to the direct customer-level estimate. The test checks all three bases.
- The first halo reconciliation test requested the internal all_hours name instead of the SQL result variable_per_user. The corrected test compares both arms against the actual output. The calculation itself did not change.
- The joint pre-period check and linear slope test gave different signals. Both appear in the experiment note. The preferred estimate uses assignment and the post-period outcome. A regression using only baseline controls checks the sensitivity.

## Interval calibration and balance

The initial empirical 95% radius used the maximum of just 15 overlapping 28-day errors. The network radius barely moved from 80% to 95%. The updated calculation uses normal multipliers on the horizon-specific rolling RMSE and retains both empirical radii in the period file. P&L ranges now propagate the change. A paid Bengaluru result can fall below zero. These are planning ranges without independent coverage validation.

Separate balance checks understated the joint signal. A covariance-aware ten-contrast test gives p = 0.000740. Adjusted night and all-hour estimates retain the direction of the unadjusted effects.

## Dashboard verification

The first weekly lift query crossed all assignees with eight weeks and joined orders through an OR condition. It hit the five-second interrupt. Counting night trips by week and dividing by fixed assignment totals removed that join. All eight lifts agree with the customer-level experiment output. People with zero orders remain in the denominator.

An early question parser treated “by day of week” as a daytime filter. The corrected query groups by local weekday and keeps the selected hours. A regression test checks Wednesday’s 4,308 night orders. The interface declines combined groupings it cannot represent. The optional external classifier was left off during validation.

## Final checks

The Community Cloud environment selected Python 3.14.11. The initial deployment started compiling pandas 2.2.3. A smaller app dependency file pins pandas 2.3.3, which ships a compatible wheel. The public app loaded after a reboot. In a separate browser, the filtered Bengaluru slice showed ₹272,754.76 of staffing cost, Q12 returned both arm frequencies, and a write request was refused. Browser review also replaced internal column names and missing-value labels.

A repeat run differed by ₹0.00000001 on the midnight-hour allocation. Summing exact fractions of ₹2,300 by store-night size confirmed ₹860,804.01272820 to eight decimals. The economics view now accumulates decimal shares before rounding. The strict comparison remains in place.

The first report test looked for a negative number where the memo expressed a decrease in words. The memo now gives signed per-user effects. The report suite checks the published SQL, all twelve answer rows, scenario amounts, PDF links and the identical memo on page two.

## 23 December 2026 · Waiver bridge

The dashboard caption attributed extra trips to the control group’s margin. I checked the calculation in `src/experiment_and_bonus.py` against the breakdown in `docs/experiment.md`. The control trip rate estimates how many trips would have paid ₹25. The extra trips occurred under free delivery, so the bridge values them at that group’s average variable contribution per trip. I corrected the caption shared by all three windows. The calculation and reported amounts are unchanged.

## 25 December 2026 · Forecast leakage check

The first-fold leakage test compared freshly computed predictions against predictions archived in `data/processed/forecast_backtest.parquet` and failed on a bitwise equality check. In a clean Python 3.12 checkout, the largest absolute difference in the `prediction` column (orders) was 1.9895196601282805e-13 over all 336 rows, and 1.1368683772161603e-13 over the 112 first-fold rows after perturbing future observations. This is consistent with floating-point rounding in the ridge solver across numerical runtimes; the precise library-level cause was not established.

The test keeps the committed baseline comparison for both the full backtest and the perturbed first fold, with explicit absolute tolerance 1e-9 orders and zero relative tolerance, matching the existing per-model reproduction check. It checks matching city, model, origin and date keys. As a separate leakage check, adding 10,000 orders to each held-out observation changed the actuals by exactly 10,000 but left first-fold predictions exactly identical between the two fresh runs (maximum difference 0). No forecast code, data, report values or analytical conclusions changed.
