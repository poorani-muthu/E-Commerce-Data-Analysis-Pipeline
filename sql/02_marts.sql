CREATE SCHEMA IF NOT EXISTS mart;

CREATE OR REPLACE TABLE mart.dim_customer AS
SELECT customer_id, customer_unique_id, customer_city, customer_state,
       customer_zip_code_prefix
FROM raw.customers;

CREATE OR REPLACE TABLE mart.dim_seller AS SELECT * FROM raw.sellers;
CREATE OR REPLACE TABLE mart.dim_product AS SELECT * FROM stg.products;

CREATE OR REPLACE TABLE mart.dim_date AS
SELECT CAST(d AS DATE) AS date_key, YEAR(d) AS year, MONTH(d) AS month,
       STRFTIME(d, '%Y-%m') AS year_month, DAYNAME(d) AS day_name
FROM GENERATE_SERIES(TIMESTAMP '2016-01-01', TIMESTAMP '2018-12-31',
                     INTERVAL 1 DAY) AS g(d);

-- Grain: one row per order item
CREATE OR REPLACE TABLE mart.fact_order_items AS
SELECT i.order_id, i.order_item_id, i.product_id, i.seller_id, o.customer_id,
       CAST(o.order_purchase_timestamp AS DATE) AS date_key,
       o.order_status, i.price, i.freight_value
FROM raw.order_items i
JOIN raw.orders o USING (order_id);

-- Grain: one row per order
CREATE OR REPLACE TABLE mart.fact_orders AS
WITH items AS (
  SELECT order_id, COUNT(*) AS n_items,
         COUNT(DISTINCT seller_id) AS n_sellers,
         SUM(price) AS gmv, SUM(freight_value) AS freight
  FROM raw.order_items GROUP BY order_id
)
SELECT o.order_id, o.customer_id, c.customer_unique_id, c.customer_state,
       o.order_status,
       o.order_purchase_timestamp AS purchased_at,
       o.order_approved_at AS approved_at,
       o.order_delivered_carrier_date AS shipped_at,
       o.order_delivered_customer_date AS delivered_at,
       o.order_estimated_delivery_date AS estimated_at,
       i.n_items, i.n_sellers, i.gmv, i.freight,
       p.payment_value, p.max_installments, p.main_payment_type,
       r.review_score,
       DATE_DIFF('day', o.order_purchase_timestamp,
                 o.order_delivered_customer_date) AS delivery_days,
       -- compare dates: the estimate is stored as midnight
       CASE WHEN o.order_delivered_customer_date IS NULL THEN NULL
            WHEN CAST(o.order_delivered_customer_date AS DATE)
               > CAST(o.order_estimated_delivery_date AS DATE) THEN 1
            ELSE 0 END AS is_late
FROM raw.orders o
JOIN raw.customers c USING (customer_id)
LEFT JOIN items i USING (order_id)
LEFT JOIN stg.payments p USING (order_id)
LEFT JOIN stg.reviews r USING (order_id);
