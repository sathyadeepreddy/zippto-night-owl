SET threads = 2;
SET preserve_insertion_order = true;

CREATE OR REPLACE TEMP TABLE raw AS
SELECT row_number() OVER () AS seq, *
FROM read_csv('data/raw/orders.csv', types={
    'created_at':'VARCHAR', 'gmv':'DECIMAL(12,2)', 'discount':'DECIMAL(12,2)',
    'delivery_fee':'DECIMAL(12,2)'});

CREATE OR REPLACE TEMP TABLE stores AS FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TEMP TABLE riders AS FROM read_csv('data/raw/riders.csv');
CREATE OR REPLACE TEMP TABLE customers AS FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TEMP TABLE assignment AS FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TEMP TABLE rates AS FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TEMP TABLE costs AS
SELECT gross_margin_on_goods::DECIMAL(5,4) AS rate,
       packaging_cost_per_order::INTEGER AS pack,
       night_store_cost_per_store_per_night_inr::INTEGER AS fixed
FROM read_json_auto('data/raw/cost_sheet.json');

CREATE OR REPLACE MACRO is_night(t) AS hour(t) < 4;
CREATE OR REPLACE MACRO launched(t) AS t >= TIMESTAMP '2026-09-28 00:00:00';
CREATE OR REPLACE MACRO idle_cost(n, price) AS IF(n=0, price, 0);

CREATE OR REPLACE TEMP TABLE people AS
SELECT customer_id, row_number() OVER (ORDER BY md5(customer_id))::INTEGER AS buyer,
       city, experiment_group AS arm, assigned_at - signup_date AS tenure
FROM customers JOIN assignment USING(customer_id);

-- Only legacy_pos uses UTC. Parsing both formats as instants would move app orders.
CREATE OR REPLACE TEMP TABLE stamped AS
SELECT a.* EXCLUDE(city), a.city AS label, s.city, s.night_enabled,
       replace(left(created_at,19),'T',' ')::TIMESTAMP AS wall,
       wall + IF(source_system='legacy_pos', INTERVAL '330 minutes', INTERVAL '0 minutes') AS ist
FROM raw a LEFT JOIN stores s USING(store_id);

-- Preserve the refund suffix until each event has a single surviving row.
CREATE OR REPLACE TEMP TABLE events AS
FROM stamped QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY seq)=1;

CREATE OR REPLACE TEMP TABLE refunds AS
SELECT left(order_id,length(order_id)-2) AS parent, customer_id, store_id,
       ist AS posted, -gmv AS refund
FROM events WHERE status='REFUNDED' AND NOT is_test;

CREATE OR REPLACE TEMP TABLE delivered AS
SELECT e.*, p.buyer, p.arm, coalesce(f.refund,0) AS refund, f.posted,
       e.ist::DATE AS service_date, hour(e.ist)::UTINYINT AS hr,
       is_night(e.ist) AS night, launched(e.ist) AS post,
       (1+floor((e.ist::DATE-DATE '2026-09-28')/7))::TINYINT AS wk,
       e.delivered_minutes<=e.promised_minutes AS on_time,
       r.rider_cost_per_order::INTEGER AS rider, c.pack, c.rate
FROM events e
LEFT JOIN people p USING(customer_id)
LEFT JOIN refunds f ON e.order_id=f.parent AND e.customer_id=f.customer_id AND e.store_id=f.store_id
LEFT JOIN rates r ON r.hour=hour(e.ist)
CROSS JOIN costs c
WHERE e.status='DELIVERED' AND NOT e.is_test;

CREATE OR REPLACE TEMP TABLE calendar AS
WITH volume AS (
    SELECT store_id, service_date, count(*)::INTEGER AS n
    FROM delivered WHERE night AND post GROUP BY ALL
)
SELECT s.store_id, s.city, d::DATE AS service_date, coalesce(v.n,0) AS orders,
       c.fixed, idle_cost(coalesce(v.n,0), c.fixed) AS unallocated
FROM stores s CROSS JOIN costs c
CROSS JOIN generate_series(DATE '2026-09-28',DATE '2026-11-22',INTERVAL '1 day') AS days(d)
LEFT JOIN volume v ON v.store_id=s.store_id AND v.service_date=d
WHERE s.night_enabled;

-- The denominator is fixed before any hour, city or treatment filter.
CREATE OR REPLACE TEMP TABLE facts AS
SELECT d.buyer,d.city,d.store_id,d.service_date,d.wk,d.hr,d.arm,d.on_time,
       d.gmv,d.discount,d.delivery_fee,d.refund,d.rider,d.pack,d.rate,
       coalesce(c.fixed,0) AS fixed,coalesce(c.orders,0) AS store_orders
FROM delivered d LEFT JOIN calendar c
ON d.night AND d.store_id=c.store_id AND d.service_date=c.service_date;

COPY (FROM facts ORDER BY city,store_id,service_date,hr,buyer,gmv)
TO 'data/processed/deliveries.parquet' (FORMAT parquet, COMPRESSION zstd);
COPY (SELECT * EXCLUDE(customer_id) FROM people ORDER BY buyer)
TO 'data/processed/users.parquet' (FORMAT parquet, COMPRESSION zstd);
COPY (FROM calendar ORDER BY store_id, service_date)
TO 'data/processed/store_nights.parquet' (FORMAT parquet, COMPRESSION zstd);

CREATE OR REPLACE VIEW users AS FROM 'data/processed/users.parquet';
CREATE OR REPLACE VIEW store_nights AS FROM 'data/processed/store_nights.parquet';
CREATE OR REPLACE VIEW orders AS
SELECT *, hr<4 AS night, wk>0 AS post, IF(hr<4,'Night','Day') AS period,
       CASE WHEN hr<4 THEN '00–04' WHEN hr<6 THEN '04–06' WHEN hr<12 THEN '06–12'
            WHEN hr<18 THEN '12–18' WHEN hr<22 THEN '18–22' ELSE '22–24' END AS band,
       gmv-refund AS net_gmv, (gmv-discount)*rate AS goods,
       goods+delivery_fee AS revenue, revenue-rider-pack AS variable_cm,
       coalesce(fixed/nullif(store_orders,0),0) AS store_night_cost_share,
       variable_cm-store_night_cost_share AS cm,
       cm-refund*rate AS net_cm, cm-refund AS full_cm,
       greatest(discount-net_gmv,0)*rate AS floor_delta
FROM 'data/processed/deliveries.parquet';

CREATE OR REPLACE TABLE audit AS
SELECT count(*) AS raw_rows, count(*)-count(DISTINCT order_id) AS duplicates,
       count(*) FILTER (ends_with(created_at,'Z')) AS utc_rows,
       count(*) FILTER (is_test) AS raw_tests,
       count(*) FILTER (delivered_minutes IS NULL) AS missing_minutes,
       count(*) FILTER (label<>city) AS city_changes,
       count(*) FILTER (discount>gmv AND status<>'REFUNDED') AS bad_discounts,
       max(ist) AS last_event
FROM stamped;
