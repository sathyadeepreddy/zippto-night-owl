WITH activity AS (
    SELECT u.buyer, u.arm,
           count(*) FILTER (o.night) AS night_trips,
           count(*) FILTER (NOT o.post) AS before_trips,
           count(*) FILTER (o.post AND NOT o.night) AS after_trips,
           coalesce(sum(variable_cm) FILTER (o.post),0) AS all_hours
    FROM users u LEFT JOIN orders o USING(buyer) GROUP BY u.buyer, u.arm
)
SELECT arm, count(*) AS assigned, sum(night_trips) AS night_trips,
       avg(after_trips) AS day_trips, avg(after_trips-before_trips) AS day_change,
       avg(all_hours) AS variable_per_user
FROM activity GROUP BY arm ORDER BY arm;

SELECT city, service_date, sum(orders) AS trips, count(*) AS stores, sum(fixed) AS bill
FROM store_nights GROUP BY city, service_date ORDER BY service_date, city;
