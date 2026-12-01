-- name: kpi_summary
SELECT COUNT(*) AS delivered_orders,
       COUNT(DISTINCT customer_unique_id) AS customers,
       ROUND(SUM(gmv), 0) AS gmv,
       ROUND(AVG(gmv), 2) AS aov,
       ROUND(AVG(delivery_days), 1) AS avg_delivery_days,
       ROUND(100 * AVG(is_late), 2) AS late_pct,
       ROUND(AVG(review_score), 2) AS avg_review
FROM mart.fact_orders WHERE order_status = 'delivered';

-- name: monthly_sales
WITH m AS (
  SELECT STRFTIME(purchased_at, '%Y-%m') AS year_month, COUNT(*) AS orders,
         ROUND(SUM(gmv), 2) AS gmv
  FROM mart.fact_orders
  WHERE order_status = 'delivered'
    AND purchased_at >= '2017-01-01' AND purchased_at < '2018-09-01'
  GROUP BY 1
)
SELECT *, ROUND(100 * (gmv / LAG(gmv) OVER (ORDER BY year_month) - 1), 1) AS mom_pct
FROM m ORDER BY year_month;

-- name: category_performance
SELECT p.category, COUNT(DISTINCT f.order_id) AS orders,
       ROUND(SUM(f.price), 0) AS gmv,
       ROUND(100 * SUM(f.price) / SUM(SUM(f.price)) OVER (), 2) AS gmv_share_pct,
       ROUND(100 * SUM(f.freight_value) / SUM(f.price), 1) AS freight_to_price_pct
FROM mart.fact_order_items f JOIN mart.dim_product p USING (product_id)
WHERE f.order_status = 'delivered'
GROUP BY 1 ORDER BY gmv DESC;

-- name: state_performance
SELECT customer_state AS state, COUNT(*) AS orders, ROUND(SUM(gmv), 0) AS gmv,
       ROUND(AVG(delivery_days), 1) AS delivery_days,
       ROUND(100 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(review_score), 2) AS avg_review
FROM mart.fact_orders WHERE order_status = 'delivered'
GROUP BY 1 ORDER BY gmv DESC;

-- name: delivery_vs_review
SELECT CASE is_late WHEN 1 THEN 'Late' ELSE 'On time' END AS delivery,
       COUNT(*) AS orders, ROUND(AVG(review_score), 2) AS avg_review,
       ROUND(100 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS bad_review_pct
FROM mart.fact_orders
WHERE order_status = 'delivered' AND is_late IS NOT NULL AND review_score IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- name: rfm_segments
SELECT segment, COUNT(*) AS customers, ROUND(SUM(monetary), 0) AS gmv,
       ROUND(AVG(monetary), 1) AS avg_spend,
       ROUND(AVG(recency_days), 0) AS avg_recency_days
FROM feat.customer GROUP BY 1 ORDER BY gmv DESC;

-- name: seller_scorecard
SELECT f.seller_id, COUNT(DISTINCT f.order_id) AS orders,
       ROUND(SUM(f.price), 0) AS gmv,
       ROUND(100 * AVG(o.is_late), 1) AS late_pct,
       ROUND(AVG(o.review_score), 2) AS avg_review
FROM mart.fact_order_items f JOIN mart.fact_orders o USING (order_id)
WHERE f.order_status = 'delivered'
GROUP BY 1 HAVING COUNT(DISTINCT f.order_id) >= 30
ORDER BY gmv DESC;

-- name: payment_mix
SELECT r.payment_type, COUNT(DISTINCT r.order_id) AS orders,
       ROUND(SUM(r.payment_value), 0) AS value,
       ROUND(AVG(r.payment_installments), 1) AS avg_installments
FROM raw.order_payments r
JOIN mart.fact_orders o USING (order_id)
WHERE o.order_status = 'delivered'
GROUP BY 1 ORDER BY value DESC;

-- name: cohort_retention
WITH o AS (
  SELECT customer_unique_id, DATE_TRUNC('month', purchased_at) AS m
  FROM mart.fact_orders WHERE order_status = 'delivered'
), first AS (
  SELECT customer_unique_id, MIN(m) AS cohort FROM o GROUP BY 1
), a AS (
  SELECT cohort, DATE_DIFF('month', cohort, m) AS month_n,
         COUNT(DISTINCT customer_unique_id) AS customers
  FROM o JOIN first USING (customer_unique_id) GROUP BY 1, 2
)
SELECT STRFTIME(cohort, '%Y-%m') AS cohort, month_n, customers,
       ROUND(100.0 * customers /
             FIRST_VALUE(customers) OVER (PARTITION BY cohort ORDER BY month_n), 2) AS retention_pct
FROM a WHERE cohort >= '2017-01-01' AND month_n <= 6
ORDER BY cohort, month_n;
