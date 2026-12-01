CREATE SCHEMA IF NOT EXISTS stg;

-- One review per order: keep the latest answer
CREATE OR REPLACE TABLE stg.reviews AS
SELECT order_id, review_score, review_comment_message
FROM raw.order_reviews
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id
        ORDER BY review_answer_timestamp DESC, review_id) = 1;

CREATE OR REPLACE TABLE stg.products AS
SELECT p.product_id,
       COALESCE(t.product_category_name_english,
                p.product_category_name, 'unknown') AS category,
       p.product_weight_g AS weight_g,
       p.product_length_cm * p.product_height_cm * p.product_width_cm AS volume_cm3,
       p.product_photos_qty AS photos_qty
FROM raw.products p
LEFT JOIN raw.product_category_name_translation t USING (product_category_name);

-- Payments rolled up to order grain to avoid join fan-out
CREATE OR REPLACE TABLE stg.payments AS
SELECT order_id,
       SUM(payment_value) AS payment_value,
       MAX(payment_installments) AS max_installments,
       ARG_MAX(payment_type, payment_value) AS main_payment_type
FROM raw.order_payments
GROUP BY order_id;
