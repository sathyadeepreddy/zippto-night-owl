# What a delivery earns

The 29,343 night deliveries generated ₹1,429,286.57 after rider and packaging costs. The 16 stores charged ₹2,060,800 over 56 nights. The resulting ₹631,513.43 loss equals ₹21.52 per delivery. The supplied costs cover contribution only. No daytime store overhead was supplied.

![Night contribution waterfall](../reports/figures/02_margin.png)

## Launch ledger

Deductions appear as positive costs. The goods margin already reflects discounts. Figures are calculated at full precision before display.

| Measure | Night total | Night / order | Day total | Day / order |
|---|---:|---:|---:|---:|
| Deliveries | 29,343 | | 144,383 | |
| Gross GMV | ₹13,940,154.26 | ₹475.08 | ₹83,063,651.18 | ₹575.30 |
| Discount | ₹318,078.94 | ₹10.84 | ₹1,693,106.82 | ₹11.73 |
| Goods margin | ₹2,996,856.57 | ₹102.13 | ₹17,901,519.76 | ₹123.99 |
| Delivery fee | ₹339,725.00 | ₹11.58 | ₹2,165,745.00 | ₹15.00 |
| Net revenue | ₹3,336,581.57 | ₹113.71 | ₹20,067,264.76 | ₹138.99 |
| Rider | ₹1,701,894.00 | ₹58.00 | ₹5,026,270.00 | ₹34.81 |
| Packaging | ₹205,401.00 | ₹7.00 | ₹1,010,681.00 | ₹7.00 |
| Variable contribution | ₹1,429,286.57 | ₹48.71 | ₹14,030,313.76 | ₹97.17 |
| Store charge | ₹2,060,800.00 | ₹70.23 | ₹0.00 | ₹0.00 |
| Base contribution | −₹631,513.43 | −₹21.52 | ₹14,030,313.76 | ₹97.17 |
| Refund before 22% | −₹714,893.05 | −₹24.36 | ₹13,699,481.55 | ₹94.88 |
| Full refund loss | −₹1,010,511.71 | −₹34.44 | ₹12,526,531.01 | ₹86.76 |

Base contribution equals 0.22 × (GMV − discount) + fee − rider − packaging − store charge. Linked refunds total ₹378,998.28 at night and ₹1,503,782.75 by day. The two alternatives subtract 22% or 100% of those values from base contribution. Neither changes fees, discounts or fulfilment costs.

We allow negative goods margin in the first sensitivity. Flooring it at zero would raise night earnings by ₹231.3432 across 30 deliveries, and daytime earnings by ₹1,001.6842 across 144 launch deliveries plus ₹630.7158 across 101 earlier deliveries. All 16 weeks of daytime orders therefore gain ₹1,632.4000. Two binary floating-point ties explain the earlier count of 277 versus the verified 275.

## Density and fee mix

![Observed density and break-even](../reports/figures/04_breakeven.png)

Each city has 224 store-nights. Actual density divides orders by that exposure. Minimum volume is the ceiling of ₹2,300 divided by variable contribution per order, at the observed basket and fee mix. Each fee column below gives **variable contribution per delivery / whole orders needed**. Neither half of the experiment independently operated a store.

| City | Trips / night | Observed | Paid control | Free delivery | Share of loss |
|---|---:|---:|---:|---:|---:|
| Bengaluru | 44.96 | ₹49.39 / 47 | ₹61.83 / 38 | ₹38.37 / 60 | 2.82% |
| Mumbai | 40.06 | ₹48.01 / 48 | ₹61.93 / 38 | ₹36.47 / 64 | 13.37% |
| Gurugram | 23.39 | ₹47.68 / 49 | ₹61.08 / 38 | ₹36.49 / 64 | 42.02% |
| Hyderabad | 22.59 | ₹49.66 / 47 | ₹63.28 / 37 | ₹37.31 / 62 | 41.79% |

| City | Base CM / order | Refund before 22% | Full refund | Base loss |
|---|---:|---:|---:|---:|
| Bengaluru | −₹1.77 | −₹4.69 | −₹15.06 | ₹17,815.72 |
| Mumbai | −₹9.41 | −₹12.34 | −₹22.73 | ₹84,421.58 |
| Gurugram | −₹50.65 | −₹53.49 | −₹63.53 | ₹265,379.95 |
| Hyderabad | −₹52.14 | −₹54.67 | −₹63.64 | ₹263,896.17 |

The breakeven view also reports projected density. It scales each arm’s volume by total city assignees divided by that arm’s city assignees. This scenario assumes demand remains stable when the entire city receives the same fee.

## Slicing the ledger

The store charge uses the complete store-night denominator before filters. If 40 orders share a shift and a filter selects ten, the slice carries ₹575. The other thirty retain ₹1,725. Empty nights retain their full cost in the calendar. They enter network, store, week and city totals without inventing an arm or an order hour.

![Order density and allocated contribution by hour](../reports/figures/03_city_hours.png)

Query one grain at a time. Each grain repeats the same business activity at a different level of detail. Hours with no deliveries have no per-order margin. There were no deliveries between 04:00 and 06:00.

```sql
SELECT city, hr, n, variable_per_order, cm_per_order, net_cm_per_order, full_cm_per_order
FROM economics WHERE grain='city_hour' AND period='Night' ORDER BY city, hr;

SELECT * FROM breakeven ORDER BY city, regime;
```
