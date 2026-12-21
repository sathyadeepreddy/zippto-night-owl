# Keep the ₹25 night fee

**The waiver bought frequency at a loss.** For every 1,000 assigned customers, free delivery produced approximately 97 more night trips but ₹12,477 less variable contribution over eight weeks. Even including daytime orders, contribution fell by ₹7,465 per 1,000. No city recovered the lost fees.

[Full estimates and intervals](estimates.md) · [Assignment SQL](../sql/04_experiment.sql) · [Forecast](forecast.md)

## What was randomised?

The experiment assigned 21,098 customers to free night delivery and 20,902 to the ₹25 fee. All 29,343 night delivery fees match assignment. Both groups had access to delivery. The trial identifies the effect of offering the waiver under the observed operating conditions. It cannot measure the effect of opening stores compared with leaving them closed.

The split passes a Pearson χ² check against 21,000 per arm (χ² = 0.915, 1 df, p = 0.339). City shares give χ² = 2.406 on 3 df, p = 0.492. Before launch the future treatment group had 1.052 percentage points more active customers and 2.95 fewer days of tenure. The largest absolute standardised difference was 0.031. Both differences are small but detectable. Prior order volume and GMV were similar. All 42,000 assignees remain in the analysis.

![Balance across arms](../reports/figures/05_balance.png)

A joint Wald test of ten baseline contrasts gives χ² = 30.389 (10 df, p = 0.000740). It combines three independent city shares, tenure, activity, trips, spend, AOV, refund share and timeliness using customer influence covariances. The realised arms differ jointly even though individual imbalances are small. This warrants checking assignment implementation and adjustment. It alone cannot establish a randomisation failure. The baseline-adjusted HC3 estimates are +0.09689 night orders per user (95% CI +0.06725 to +0.12654), −₹12.49 night variable contribution (−₹14.17 to −₹10.81) and −₹7.13 across all hours (−₹12.31 to −₹1.95).

## What changed?

| Per assigned customer | Paid | Free | Difference | 95% interval |
|---|---:|---:|---:|---:|
| Converted at night | 21.18% | 21.53% | +0.35 pp | −0.43 to +1.14 pp |
| Night trips | 0.6501 | 0.7467 | +0.0966 | +0.0670 to +0.1262 |
| Night GMV | ₹308.51 | ₹355.09 | +₹46.57 | +₹32.03 to +₹61.11 |
| Night variable contribution | ₹40.30 | ₹27.82 | −₹12.48 | −₹14.16 to −₹10.80 |
| Night allocated contribution | −₹5.41 | −₹24.58 | −₹19.17 | −₹20.50 to −₹17.84 |
| All hours, variable | ₹371.84 | ₹364.37 | −₹7.47 | −₹13.77 to −₹1.16 |
| All hours, allocated | ₹326.13 | ₹311.97 | −₹14.16 | −₹20.39 to −₹7.93 |

The pricing measure is variable contribution. Both arms share the same overnight staff. More orders shift part of the existing store bill onto the free group. Allocated outcomes retain those original shares. Their intervals hold the observed allocations fixed. Use the full bill to assess the service footprint.

For Q12 the exact expression is 100 × [(15,754 × 20,902) / (21,098 × 13,589) − 1] = 14.8549978189…%. Round once to **14.85%**. Differences and intervals always use unrounded inputs.

### Where the money went

Scale paid-arm behaviour to 21,098 customers. The counterfactual contains 13,716.43 trips. Free delivery added an estimated 2,037.57 trips. We cannot identify which individual trips were incremental.

| Eight-week bridge | Cost sheet | Refund before 22% | Entire refund |
|---|---:|---:|---:|
| Extra trips at treatment unit contribution | +₹75,917 | +₹70,151 | +₹49,708 |
| ₹25 waived on baseline trips | −₹342,911 | −₹342,911 | −₹342,911 |
| Remaining basket, discount and refund mix | +₹3,746 | +₹4,095 | +₹5,334 |
| Total variable contribution change | −₹263,248 | −₹268,664 | −₹287,868 |
| Per assignee | −₹12.48 | −₹12.73 | −₹13.64 |

The mix term is baseline volume times the difference between free contribution per order and paid contribution per order excluding the fee. The three terms reconcile before rounding. The bridge describes the difference in means. Its individual components are not separate causal effects.

![Fee bridge](../reports/figures/06_fee_bridge.png)

### Is this just a few heavy buyers?

In both groups the median customer placed zero night orders and the maximum was 11. Paid versus free P95 was 4 versus 5 and P99 was 6 versus 7. Capping at the pooled P99 of 6 still gives a 13.91% increase. Winsorising variable contribution separately at pooled P1 and P99 gives −₹11.26 per customer. The direction survives both checks.

A 10,000-draw customer bootstrap puts extra orders at 0.0665 to 0.1262 and the night variable contribution difference at −₹14.20 to −₹10.78. The all-hours interval is −₹13.68 to −₹1.08. Sequential draws share the same sampled customers across metrics within an arm. The generator seed is 20261221.

## The lift shrank over time

![Weekly frequency](../reports/figures/07_novelty.png)

The weekly free-minus-paid order gap decreased by 0.00337 per customer per week (95% CI −0.00425 to −0.00250, p < 0.001). The treatment-by-week slope equals the difference in mean customer slopes for this balanced eight-week panel. Taking one slope per customer preserves within-customer dependence.

Among buyers from weeks 1–2, 2,266 of 2,872 free buyers (78.90%) and 1,855 of 2,361 paid buyers (78.57%) returned in weeks 5–8. The 0.33-point difference has a 95% interval of −1.90 to +2.56 points. The offer could influence membership in this cohort. There is no unexposed follow-up period to measure lasting habit.

### The final weeks

| Window | Order lift | Incremental CM | Lost fees | Mix | Net impact |
|---|---:|---:|---:|---:|---:|
| Weeks 5–8 | +7.46% | +₹19,245 | −₹172,856 | +₹50 | −₹153,561 |
| Week 8 alone | −0.03% | −₹19 | −₹44,438 | −₹1,322 | −₹45,779 |

The late windows overlap. W8 is a single observation of late behaviour and cannot establish a permanent steady state.

## Which customers responded?

![Baseline segment comparisons](../reports/figures/08_segments.png)

All four cities lost variable contribution from the waiver. The joint city interaction for this outcome gives p = 0.604. Tenure and prior-order interactions give p = 0.084 and 0.134. The minimum adjusted q among nine interaction tests is 0.241. There is no convincing evidence for targeting a particular group.

The 2.62-point conversion increase among people with zero prior trips is interesting. That group still lost ₹8.19 per assignee, and the conversion interaction across prior-order groups has p = 0.113. A within-group finding alone cannot justify a targeted waiver.

Hyderabad’s estimated gain of 0.0675 orders per user has a 95% interval from −0.0017 to +0.1367. The approximate detectable gain at 80% power is 0.0988. This city could have a modest lift. Network conversion likewise has an approximate minimum detectable change of 1.12 points.

The midnight hour accounted for 6,601 free trips and 5,680 paid trips. Weekend totals were 4,443 and 3,932 over 16 days, versus 11,311 and 9,657 over 40 weekdays. The [hour and day breakdown](estimates.md#hour-and-weekday-mix) uses trips as denominators. Customers chose when to order.

## Did daytime business make up the loss?

![Daytime baseline and effect](../reports/figures/09_halo.png)

The seven-degree joint pre-period test gives p = 0.121. A linear slope test detects a small decline in the future free group relative to control (−0.00211 orders per user per week, p = 0.032). Parallel trends are uncertain. Prefer the randomised post-period comparison. Treat changes from baseline as a sensitivity check.

| Daytime outcome per assignee | Post difference (95% CI) | Difference in changes (95% CI) |
|---|---:|---:|
| Orders | +0.0326 (−0.0260 to +0.0912) | +0.0392 (−0.0109 to +0.0893) |
| GMV | +₹27.40 (−₹7.69 to +₹62.48) | +₹38.53 (+₹6.49 to +₹70.56) |
| Variable contribution | +₹5.01 (−₹1.07 to +₹11.09) | +₹7.18 (+₹1.43 to +₹12.93) |

The combined estimate sums day and night for each customer before inference. The observed +₹5.01 daytime gain falls short of the ₹12.48 night reduction. The combined estimate remains negative when refunds reduce the goods base (−₹7.75) or are charged in full (−₹8.77).

As a sensitivity check, regress each outcome on assignment, city, tenure and prior activity, orders and gross spend with HC3 standard errors. Adjusted daytime contribution increases by ₹5.36 (95% CI ₹0.46 to ₹10.27). Adjusted all-hours contribution falls by ₹7.13 (95% CI −₹12.31 to −₹1.95). The evidence for a positive daytime effect depends on adjustment. The overall decision does not.

A separate comparison groups customers by observed night use. Daytime orders changed from 3.454 to 3.439 among 8,968 night buyers and from 3.399 to 3.437 among the other 33,032 customers. The difference in changes was −0.053 (95% CI −0.114 to +0.008, p = 0.089). Personal schedules and demand can drive both night use and daytime purchases. This comparison cannot identify cannibalisation.

## Inference and limitations

- Use two-sided Welch tests for independent customer averages, including within-customer changes. Test binary customer proportions with pooled two-sample z tests and report unpooled intervals. The ₹25 fee difference is fixed by design.
- For order or buyer ratios, aggregate each customer’s numerator and denominator. Divide the centred numerator by the arm’s mean denominator to form customer influence values. Their variance divided by arm size gives the cluster variance. This includes within-buyer dependence for AOV, refund value share and on-time rates. Balance SMDs use pooled root-mean-square within-arm standard deviations, using influence values for ratios.
- Relative intervals use the delta method. Changes are divided by the absolute control level to retain direction for losses. Suppress ratios where the reference interval spans zero. The approximate MDE is 2.80 times the observed standard error. Pointwise 95% intervals do not cover a whole family simultaneously.
- Compare disjoint subgroup effects using inverse-variance Wald tests of equality. Apply Benjamini–Hochberg separately to nine interaction tests and 33 within-group contrasts. Weekly and other secondary comparisons are exploratory.
- Shared stores and rider pools allow one customer’s treatment to affect another’s wait time or availability. This can violate no-interference assumptions. Customer-level intervals do not capture system-wide shocks. Eight weeks cannot distinguish fading novelty from a slower habit cycle or sales pulled forward from later weeks.
- Marketing costs, acquisition, competitors, weather and holiday effects are missing. The synthetic October–November data cannot identify festival demand. Results describe 16 enabled stores in four cities. Pricing the entire network may alter dispatch and order density.
