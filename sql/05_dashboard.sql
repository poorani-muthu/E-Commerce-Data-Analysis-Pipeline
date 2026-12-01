-- One row per delivered order item, Jan-Aug 2018. Feeds every pivot table.
CREATE OR REPLACE VIEW mart.dashboard_sales AS
WITH base AS (
  SELECT f.order_id, f.order_item_id, f.price AS revenue,
         o.purchased_at, o.customer_state, p.category
  FROM mart.fact_order_items f
  JOIN mart.fact_orders o USING (order_id)
  JOIN mart.dim_product p USING (product_id)
  WHERE o.order_status = 'delivered'
    AND o.purchased_at >= '2018-01-01' AND o.purchased_at < '2018-09-01'
), top_state AS (
  SELECT customer_state FROM base GROUP BY 1 ORDER BY SUM(revenue) DESC LIMIT 3
), top_category AS (
  SELECT category FROM base GROUP BY 1 ORDER BY SUM(revenue) DESC LIMIT 8
)
SELECT order_id,
       STRFTIME(purchased_at, '%Y-%m-%d') AS order_date,
       STRFTIME(purchased_at, '%b') AS month,
       STRFTIME(purchased_at, '%a') AS weekday,
       HOUR(purchased_at) AS hour,
       CASE WHEN customer_state IN (SELECT * FROM top_state)
            THEN customer_state ELSE 'Other states' END AS state,
       CASE WHEN category IN (SELECT * FROM top_category)
            THEN category ELSE 'all_other' END AS category,
       revenue,
       -- flags let a plain Sum count orders and days without double counting
       CAST(ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_item_id) = 1 AS INT) AS orders,
       1 AS items,
       CAST(ROW_NUMBER() OVER (PARTITION BY CAST(purchased_at AS DATE)
                               ORDER BY order_id, order_item_id) = 1 AS INT) AS days
FROM base
ORDER BY order_date, order_id, order_item_id;
