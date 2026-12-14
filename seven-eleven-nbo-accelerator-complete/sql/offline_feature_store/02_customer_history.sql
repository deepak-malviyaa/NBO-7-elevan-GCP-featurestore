CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.customer_feature_history`
PARTITION BY snapshot_date
CLUSTER BY customer_id AS
WITH txn_stats AS (
  SELECT
    c.customer_id,
    s.snapshot_date,
    s.feature_timestamp,
    c.loyalty_tier,
    c.cold_customer,
    COUNT(DISTINCT IF(t.transaction_timestamp > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 30 DAY), t.transaction_id, NULL)) AS visit_count_30d,
    COALESCE(AVG(IF(t.transaction_timestamp > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 30 DAY), t.basket_total, NULL)), 0.0) AS average_basket_value_30d,
    COALESCE(DATE_DIFF(s.snapshot_date, DATE(MAX(t.transaction_timestamp)), DAY), 999) AS days_since_last_visit
  FROM `${PROJECT_ID}.${DATASET}.customers` c
  CROSS JOIN `${PROJECT_ID}.${DATASET}.feature_snapshot_calendar` s
  LEFT JOIN `${PROJECT_ID}.${DATASET}.transactions` t
    ON t.customer_id = c.customer_id
   AND t.transaction_timestamp <= s.feature_timestamp
  GROUP BY 1, 2, 3, 4, 5
),
promo_stats AS (
  SELECT
    c.customer_id,
    s.snapshot_date,
    COALESCE(SAFE_DIVIDE(
      COUNTIF(e.redeemed_at IS NOT NULL AND e.redeemed_at <= s.feature_timestamp AND e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 90 DAY)),
      NULLIF(COUNTIF(e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 90 DAY)), 0)
    ), 0.0) AS promotion_response_rate_90d
  FROM `${PROJECT_ID}.${DATASET}.customers` c
  CROSS JOIN `${PROJECT_ID}.${DATASET}.feature_snapshot_calendar` s
  LEFT JOIN `${PROJECT_ID}.${DATASET}.offer_exposures` e
    ON e.customer_id = c.customer_id
   AND e.exposed_at <= s.feature_timestamp
  GROUP BY 1, 2
)
SELECT
  t.customer_id,
  t.snapshot_date,
  t.feature_timestamp,
  t.loyalty_tier,
  t.cold_customer,
  t.visit_count_30d,
  t.average_basket_value_30d,
  t.days_since_last_visit,
  COALESCE(p.promotion_response_rate_90d, 0.0) AS promotion_response_rate_90d,
  'customer-v1' AS definition_version
FROM txn_stats t
LEFT JOIN promo_stats p USING (customer_id, snapshot_date);
