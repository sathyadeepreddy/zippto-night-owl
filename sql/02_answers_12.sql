-- 1. How many **delivered orders** are there after cleaning (all 16 weeks)?
SELECT count(*) AS delivered FROM orders;

-- 2. What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.
SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS position, city,
       sum(net_gmv) AS net_gmv_inr
FROM orders WHERE post GROUP BY city ORDER BY position;

-- 3. What **share of orders** since launch are night orders (%)?
SELECT round(100.0 * count(*) FILTER (night) / count(*),8) AS night_pct
FROM orders WHERE post;

-- 4. What is the **average order value** (GMV) of night orders and of day orders since launch?
SELECT period, round(avg(gmv),8) AS gross_aov, round(avg(net_gmv),8) AS net_aov
FROM orders WHERE post GROUP BY period ORDER BY period DESC;

-- 5. What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?
SELECT period, round(100.0 * count(*) FILTER (on_time) / count(*),8) AS on_time_pct
FROM orders WHERE post GROUP BY period ORDER BY period DESC;

-- 6. What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?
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

-- 7. Which **city** has the most negative contribution margin per night order?
WITH costs AS (
    SELECT city,sum(fixed) AS charge FROM store_nights GROUP BY city
)
SELECT city, round((sum(variable_cm)-charge)/count(*),8) AS cm,
       round((sum(variable_cm-refund*rate)-charge)/count(*),8) AS net_cm,
       round((sum(variable_cm-refund)-charge)/count(*),8) AS full_cm
FROM orders JOIN costs USING(city)
WHERE night AND post GROUP BY city,charge ORDER BY cm LIMIT 1;

-- 8. What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?
WITH buyers AS (
    SELECT buyer,count(*) AS n FROM orders WHERE night AND post GROUP BY buyer
)
SELECT count(*) AS buyers,count(*) FILTER(n>=2) AS repeat_buyers,
       round(100.0 * count(*) FILTER(n>=2)/count(*),8) AS repeat_pct
FROM buyers;

-- 9. What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?
SELECT period,round(100.0 * sum(refund)/sum(gmv),8) AS refund_pct
FROM orders WHERE post GROUP BY period ORDER BY period DESC;

-- 10. How many **duplicate order rows** did you remove?
SELECT duplicates FROM audit;

-- 11. How many **raw rows** have timestamps stamped in UTC?
SELECT utc_rows FROM audit;

-- 12. Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?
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
