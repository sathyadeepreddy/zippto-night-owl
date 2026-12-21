-- The assignment spine preserves non-buyers and weeks with no trips.
WITH customer_week AS (
    SELECT buyer, wk, night, count(*) AS trips, sum(gmv) AS gross,
           sum(refund) AS refunds, sum(discount) AS discounts,
           sum(delivery_fee) AS fees, sum(variable_cm) AS variable,
           fsum(store_night_cost_share) AS allocated, sum(on_time::INTEGER) AS timely
    FROM orders GROUP BY buyer, wk, night
), windows AS (
    SELECT wk, false AS night FROM range(-7,9) t(wk)
    UNION ALL SELECT wk, true AS night FROM range(1,9) t(wk)
)
SELECT u.buyer, u.arm, u.city, u.tenure, w.wk, w.night,
       coalesce(c.trips,0) AS trips, coalesce(c.gross,0) AS gross,
       coalesce(c.refunds,0) AS refunds, coalesce(c.discounts,0) AS discounts,
       coalesce(c.fees,0) AS fees, coalesce(c.variable,0) AS variable,
       coalesce(c.allocated,0) AS allocated, coalesce(c.timely,0) AS timely
FROM users u CROSS JOIN windows w
LEFT JOIN customer_week c ON c.buyer=u.buyer AND c.wk=w.wk AND c.night=w.night
ORDER BY w.night,w.wk,u.buyer;
