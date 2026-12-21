CREATE OR REPLACE VIEW economics AS
WITH ledger AS (
    SELECT period, city, hr, band, wk, arm, store_id, 1 AS trips,
           gmv, refund, discount, goods, delivery_fee, revenue, rider, pack,
           variable_cm, store_night_cost_share AS charge, refund*rate AS reversal
    FROM orders WHERE post
    UNION ALL
    -- Idle nights have no observed hour or arm to absorb their charge.
    SELECT 'Night', city, NULL, '00–04',
           1+floor((service_date-DATE '2026-09-28')/7), NULL, store_id,
           0, 0,0,0,0,0,0,0,0,0,unallocated,0
    FROM store_nights WHERE unallocated>0
), amounts AS (
    SELECT period, city, hr, band, wk, arm, store_id,
           CASE grouping_id(city,hr,band,wk,arm,store_id)
             WHEN 63 THEN 'period' WHEN 31 THEN 'city' WHEN 47 THEN 'hour'
             WHEN 55 THEN 'band' WHEN 59 THEN 'week' WHEN 61 THEN 'arm'
             WHEN 15 THEN 'city_hour' WHEN 23 THEN 'city_band'
             WHEN 29 THEN 'city_arm' WHEN 30 THEN 'store'
           END AS grain,
           sum(trips) AS n, sum(gmv) AS gross, sum(refund) AS refunds,
           sum(discount) AS discounts, sum(goods) AS goods_margin,
           sum(delivery_fee) AS fees, sum(revenue) AS net_revenue,
           sum(rider) AS rider_cost, sum(pack) AS packaging,
           sum(variable_cm) AS variable_total, round(sum(charge::DECIMAL(30,14)),8)::DOUBLE AS store_cost,
           sum(reversal) AS goods_reversal
    FROM ledger
    GROUP BY GROUPING SETS ((period),(period,city),(period,hr),(period,band),
         (period,wk),(period,arm),(period,city,hr),(period,city,band),
         (period,city,arm),(period,city,store_id))
)
SELECT *, gross/n AS aov, (gross-refunds)/n AS net_aov,
       variable_total/n AS variable_per_order,
       variable_total-store_cost AS contribution,
       contribution/n AS cm_per_order,
       (contribution-goods_reversal)/n AS net_cm_per_order,
       (contribution-refunds)/n AS full_cm_per_order
FROM amounts;

CREATE OR REPLACE VIEW breakeven AS
WITH footprint AS (
    SELECT city,count(*) AS nights,max(fixed) AS cost FROM store_nights GROUP BY city
), audience AS (
    SELECT city,arm,count(*) AS assigned,
           sum(count(*)) OVER (PARTITION BY city) AS population
    FROM users GROUP BY city,arm
)
SELECT e.city, coalesce(e.arm,'Observed') AS regime, e.n, f.nights,
       e.variable_per_order, e.cm_per_order, e.net_cm_per_order, e.full_cm_per_order,
       e.n/f.nights AS trips_per_night,
       e.n/f.nights*coalesce(a.population/a.assigned,1) AS projected_density,
       CASE WHEN e.variable_per_order>0 THEN ceil(f.cost/e.variable_per_order) END AS minimum_orders,
       e.contribution,
       CASE WHEN e.grain='city' THEN 100*e.contribution /
           sum(e.contribution) FILTER (e.grain='city') OVER () END AS loss_pct
FROM economics e JOIN footprint f USING(city)
LEFT JOIN audience a ON e.city=a.city AND e.arm=a.arm
WHERE e.period='Night' AND e.grain IN ('city','city_arm');
