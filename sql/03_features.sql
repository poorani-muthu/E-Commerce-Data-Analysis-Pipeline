CREATE SCHEMA IF NOT EXISTS feat;

-- Customer features (RFM). Snapshot = day after the last delivered purchase.
CREATE OR REPLACE TABLE feat.customer AS
WITH snap AS (
  SELECT MAX(purchased_at) + INTERVAL 1 DAY AS snapshot_at
  FROM mart.fact_orders WHERE order_status = 'delivered'
), base AS (
  SELECT customer_unique_id,
         DATE_DIFF('day', MAX(purchased_at), ANY_VALUE(snapshot_at)) AS recency_days,
         COUNT(*) AS frequency,
         SUM(gmv) AS monetary,
         AVG(review_score) AS avg_review,
         AVG(is_late) AS late_share
  FROM mart.fact_orders, snap
  WHERE order_status = 'delivered'
  GROUP BY customer_unique_id
), scored AS (
  SELECT *,
         NTILE(5) OVER (ORDER BY recency_days DESC, customer_unique_id) AS r_score,
         NTILE(5) OVER (ORDER BY monetary, customer_unique_id) AS m_score
  FROM base
)
SELECT *,
  -- frequency is ~always 1 here, so use rules instead of quintiles
  CASE WHEN frequency >= 2 AND r_score >= 3 THEN 'Loyal'
       WHEN frequency >= 2 THEN 'Lapsing repeat'
       WHEN r_score >= 4 AND m_score >= 4 THEN 'New high value'
       WHEN r_score >= 4 THEN 'New'
       WHEN m_score >= 4 THEN 'At risk high value'
       ELSE 'Dormant' END AS segment
FROM scored;

-- Order features: ONLY information known at the moment of purchase
CREATE OR REPLACE TABLE feat.order_delivery AS
WITH item AS (
  SELECT i.order_id,
         ARG_MAX(i.seller_id, i.price) AS seller_id,
         ARG_MAX(p.category, i.price) AS category,
         SUM(p.weight_g) AS weight_g,
         SUM(p.volume_cm3) AS volume_cm3
  FROM raw.order_items i JOIN stg.products p USING (product_id)
  GROUP BY i.order_id
), base AS (
  SELECT o.order_id, o.purchased_at, o.delivered_at, o.is_late,
         o.customer_state, s.seller_state, item.seller_id, item.category,
         CAST(o.customer_state = s.seller_state AS INT) AS same_state,
         o.n_items, o.n_sellers, o.gmv, o.freight,
         item.weight_g, item.volume_cm3,
         DATE_DIFF('day', o.purchased_at, o.estimated_at) AS promised_days,
         MONTH(o.purchased_at) AS month, ISODOW(o.purchased_at) AS weekday,
         HOUR(o.purchased_at) AS hour
  FROM mart.fact_orders o
  JOIN item USING (order_id)
  JOIN mart.dim_seller s ON s.seller_id = item.seller_id
  WHERE o.order_status = 'delivered' AND o.delivered_at IS NOT NULL
)
-- Seller history uses only deliveries completed BEFORE this purchase
SELECT b.*, h.seller_prior_orders, h.seller_prior_late_rate
FROM base b
LEFT JOIN LATERAL (
  SELECT COUNT(*) AS seller_prior_orders, AVG(x.is_late) AS seller_prior_late_rate
  FROM base x
  WHERE x.seller_id = b.seller_id AND x.delivered_at < b.purchased_at
) h ON TRUE;
