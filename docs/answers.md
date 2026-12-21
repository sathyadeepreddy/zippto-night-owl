# Twelve business questions

All dates use IST. Launch covers 28 September through 22 November 2026. Night starts at 00:00 and ends just before 04:00. The counts include only unique delivered orders from real customers unless the question explicitly concerns raw events. Amounts are INR. Currency and percentages below use two decimal places. The SQL returns ratios at eight decimal places and never uses rounded arm frequencies to calculate lift.

| Query | Measure | Answer |
|---|---|---|
| [Q1](#q1) | Deliveries, all 16 weeks | 316,981 |
| [Q2](#q2) | Launch net GMV, ranked | 1. Bengaluru ₹32,123,771.74 · 2. Mumbai ₹29,164,027.49 · 3. Gurugram ₹17,017,372.66 · 4. Hyderabad ₹16,815,852.52 |
| [Q3](#q3) | Night share | 29,343 of 173,726 orders, 16.89% |
| [Q4](#q4) | Gross AOV | Night ₹475.08 · Day ₹575.30. Net AOV ₹462.16 and ₹564.89 respectively. |
| [Q5](#q5) | Delivered within promise | Night 80.31% · Day 66.58%. The promises are 15 and 10 minutes respectively. |
| [Q6](#q6) | Contribution per order, night / day | Base −₹21.52 / ₹97.17 · Refund before 22% −₹24.36 / ₹94.88 · Full refund −₹34.44 / ₹86.76 |
| [Q7](#q7) | Lowest night contribution per order | Hyderabad −₹52.14 · Refund before 22% −₹54.67 · Full refund −₹63.64 |
| [Q8](#q8) | Night repeat | 7,687 of 8,968 buyers, 85.72% |
| [Q9](#q9) | Refunded value / gross GMV | Night 2.72% · Day 1.81% |
| [Q10](#q10) | Duplicate event rows | 3,702 before test and status filters. Excluding tests first gives 3,685. Real deliveries alone give 3,461. |
| [Q11](#q11) | Raw UTC timestamps | 102,224 before cleaning. The first surviving copy gives 95,320 among real deliveries. |
| [Q12](#q12) | Night orders per assigned user | Free 15,754 / 21,098 = 0.74670585 · Control 13,589 / 20,902 = 0.65012917 · Lift 14.85% |

Refunds reduce the original order’s GMV by their recorded value. They never add a trip. Q6 and Q7 charge the calendar independently of order volume. The primary formula follows the cost sheet. See [margin definitions](economics.md) for the two sensitivities. Q8 allows two deliveries on the same night. Q12 includes non-buyers. Buyers alone averaged 3.46851607 free and 3.07026661 paid. That conditional comparison selects customers after assignment.

The queries below run from the repository root against [night_owl.duckdb](../data/processed/night_owl.duckdb) with its adjacent Parquet files. [SQL source](../sql/02_answers_12.sql) · [Results at query precision](../data/processed/metrics_snapshot.json)

## Q1

How many **delivered orders** are there after cleaning (all 16 weeks)?

```sql
SELECT count(*) AS delivered FROM orders;
```

## Q2

What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.

```sql
SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS position, city,
       sum(net_gmv) AS net_gmv_inr
FROM orders WHERE post GROUP BY city ORDER BY position;
```

## Q3

What **share of orders** since launch are night orders (%)?

```sql
SELECT round(100.0 * count(*) FILTER (night) / count(*),8) AS night_pct
FROM orders WHERE post;
```

## Q4

What is the **average order value** (GMV) of night orders and of day orders since launch?

```sql
SELECT period, round(avg(gmv),8) AS gross_aov, round(avg(net_gmv),8) AS net_aov
FROM orders WHERE post GROUP BY period ORDER BY period DESC;
```

## Q5

What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?

```sql
SELECT period, round(100.0 * count(*) FILTER (on_time) / count(*),8) AS on_time_pct
FROM orders WHERE post GROUP BY period ORDER BY period DESC;
```

## Q6

What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

```sql
WITH totals AS (
    SELECT period,count(*) AS n,sum(variable_cm) AS earnings,
           sum(refund*rate) AS reversal,sum(refund) AS refunds
    FROM orders WHERE post GROUP BY period
)
SELECT period, round((earnings-cost)/n,8) AS cm,
       round((earnings-cost-reversal)/n,8) AS net_cm,
       round((earnings-cost-refunds)/n,8) AS full_cm
FROM totals CROSS JOIN LATERAL (
    SELECT IF(period='Night',(SELECT sum(fixed) FROM store_nights),0) AS cost
) ORDER BY period DESC;
```

## Q7

Which **city** has the most negative contribution margin per night order?

```sql
WITH costs AS (
    SELECT city,sum(fixed) AS charge FROM store_nights GROUP BY city
)
SELECT city, round((sum(variable_cm)-charge)/count(*),8) AS cm,
       round((sum(variable_cm-refund*rate)-charge)/count(*),8) AS net_cm,
       round((sum(variable_cm-refund)-charge)/count(*),8) AS full_cm
FROM orders JOIN costs USING(city)
WHERE night AND post GROUP BY city,charge ORDER BY cm LIMIT 1;
```

## Q8

What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?

```sql
WITH buyers AS (
    SELECT buyer,count(*) AS n FROM orders WHERE night AND post GROUP BY buyer
)
SELECT count(*) AS buyers,count(*) FILTER(n>=2) AS repeat_buyers,
       round(100.0 * count(*) FILTER(n>=2)/count(*),8) AS repeat_pct
FROM buyers;
```

## Q9

What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?

```sql
SELECT period,round(100.0 * sum(refund)/sum(gmv),8) AS refund_pct
FROM orders WHERE post GROUP BY period ORDER BY period DESC;
```

## Q10

How many **duplicate order rows** did you remove?

```sql
SELECT duplicates FROM audit;
```

## Q11

How many **raw rows** have timestamps stamped in UTC?

```sql
SELECT utc_rows FROM audit;
```

## Q12

Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?

```sql
WITH groups AS (
    SELECT u.arm,count(DISTINCT u.buyer) AS assigned,count(o.buyer) AS trips,
           count(DISTINCT o.buyer) AS buyers
    FROM users u LEFT JOIN orders o ON u.buyer=o.buyer AND o.post AND o.night
    GROUP BY u.arm
), rates AS (
    SELECT *,trips/assigned AS frequency FROM groups
)
SELECT arm,assigned,trips,round(frequency,8) AS orders_per_user,
       round(trips/buyers,8) AS orders_per_buyer,
       round(100*(frequency/(SELECT frequency FROM rates WHERE arm='control')-1),8) AS lift_pct
FROM rates ORDER BY arm DESC;
```
