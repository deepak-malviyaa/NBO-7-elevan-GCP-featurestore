CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.store_product_feature_history`
PARTITION BY snapshot_date
CLUSTER BY store_id, product_id AS
WITH sales AS (
  SELECT
    t.store_id,
    ti.product_id,
    s.snapshot_date,
    s.feature_timestamp,
    COALESCE(SUM(IF(t.transaction_timestamp > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 7 DAY), ti.quantity, 0)), 0) / 7.0 AS sales_velocity_7d,
    COUNTIF(t.transaction_timestamp > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 30 DAY)) AS store_product_popularity_30d
  FROM `${PROJECT_ID}.${DATASET}.feature_snapshot_calendar` s
  CROSS JOIN `${PROJECT_ID}.${DATASET}.inventory_latest` i
  LEFT JOIN `${PROJECT_ID}.${DATASET}.transactions` t
    ON t.store_id = i.store_id
   AND t.transaction_timestamp <= s.feature_timestamp
  LEFT JOIN `${PROJECT_ID}.${DATASET}.transaction_items` ti
    ON ti.transaction_id = t.transaction_id
   AND ti.product_id = i.product_id
  GROUP BY 1, 2, 3, 4
)
SELECT
  i.store_id,
  i.product_id,
  s.snapshot_date,
  s.feature_timestamp,
  i.quantity_available,
  i.quantity_available > 0 AS in_stock_flag,
  COALESCE(s.sales_velocity_7d, 0.0) AS sales_velocity_7d,
  COALESCE(s.store_product_popularity_30d, 0) AS store_product_popularity_30d,
  'store-product-v1' AS definition_version
FROM `${PROJECT_ID}.${DATASET}.inventory_latest` i
JOIN sales s USING (store_id, product_id);
