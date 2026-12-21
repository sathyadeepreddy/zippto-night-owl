# Delivery audit

The order file contains events. A refund has its own ID, a negative value and a later timestamp. Count it once as a reversal of the original sale. A completed delivery remains a trip even if the customer later receives a full refund.

![Delivery count and NIGHT15 validation](../reports/figures/01_cleaning.png)

| Step | Before | Removed from delivery count | Remaining |
|---|---:|---:|---:|
| Deduplicate full event IDs | 340,249 | 3,702 | 336,547 |
| Exclude tests | 336,547 | 900 | 335,647 |
| Exclude cancellations | 335,647 | 8,661 | 326,986 |
| Link refunds to parent trips | 326,986 | 10,005 | 316,981 |

## Identity and location

Every repeated event ID has two copies. There are 1,133 identical pairs, 1,022 with different city labels only, 775 with different source clocks only and 772 with both differences. The build stops on any remaining disagreement after normalisation. The first source row represents the pair for timestamp diagnostics.

All 917 raw invalid customer references belong to tests. Removing 17 copies leaves 870 test deliveries and 30 test cancellations. Of 171 positive-order records with discounts above GMV, all are tests. There are 168 after deduplication. Negative reversal rows are excluded from that comparison.

Match store IDs to 28 stores, then check the 240 riders and 42,000 customer records against the store city. Thirteen spellings map to four cities. Of 102,359 raw labels that differ, 20,665 contain outer whitespace. All retained customer, rider and store cities agree. The [snapshot](../data/processed/metrics_snapshot.json) records every spelling and count.

## Clocks and fulfilment

- 102,224 legacy timestamps end in Z. Add 330 minutes once. The 238,025 app timestamps already use IST. Among completed unique trips, 8,835 enter the 00–04 window and 6,767 leave it. All 5,317 NIGHT15 deliveries fall inside after conversion, compared with 3,751 before.
- Midnight belongs to night. Exactly one order arrived in the placement log at 00:00:00 IST on 25 October. No order occurred at 04:00:00 or the launch instant. Synthetic fixtures exercise both cutoffs.
- The rider table has one row per local hour. Charge ₹58 before 04:00, ₹42 from 04:00 to 06:00 and from 22:00 to midnight, and ₹34 otherwise. All 29,173 deliveries in the late shoulder match ₹42. The early shoulder has no real deliveries, so the 04:00 fixture tests that join.
- The 18,921 missing times are 8,793 cancelled and 10,128 refunded raw records. Remove 102 duplicate cancellations, 123 duplicate refunds and 30 unique test cancellations. All 18,666 remaining blanks are explained by 8,661 cancellations and 10,005 refunds. No completed trip lacks a delivery time.
- Of 280,899 raw blank promo codes, 259,991 remain among deliveries. Keep those orders. Use the numeric discount field. The other deliveries carry SAVE15 (51,673) or NIGHT15 (5,317).

## Refund and cost attribution

All 10,005 unique reversals match a single delivery by parent ID, customer and store. Each posts six hours after placement. There are 66 full and 9,939 partial reversals. Of these, 33 cross launch. A further diagnostic counts 2,946 daytime sales with night postings, including 1,251 at stores without night service. These diagnostics can overlap. Only the parent determines membership in a period.

The final refund posts at 05:03:47 IST on 23 November. The last delivery was placed at 23:59:33 IST on 22 November. The 16 enabled stores have 56 nights each beginning 28 September. They range from 10 to 66 deliveries per store-night. No empty night appears in v1.1. A synthetic test leaves 895 nights empty and checks the entire ₹2,060,800 still enters the ledger.

The assignment table covers every customer. The trial has 21,098 free and 20,902 control assignees. All night fees match assignment. No pre-launch night order appears. The [accounting note](economics.md) covers discounts on refunded goods and the treatment of fixed costs.
