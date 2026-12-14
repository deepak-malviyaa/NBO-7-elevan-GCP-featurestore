CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.customer_offer_feature_history`
PARTITION BY snapshot_date
CLUSTER BY customer_id, offer_id AS
SELECT
  c.customer_id,
  o.offer_id,
  s.snapshot_date,
  s.feature_timestamp,
  COUNTIF(e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 7 DAY)) AS impressions_7d,
  COUNTIF(e.clicked AND e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 30 DAY)) AS clicks_30d,
  COUNTIF(e.redeemed_at IS NOT NULL AND e.redeemed_at <= s.feature_timestamp AND e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 90 DAY)) AS redemptions_90d,
  COALESCE(DATE_DIFF(s.snapshot_date, DATE(MAX(e.exposed_at)), DAY), 999) AS days_since_offer_last_shown,
  GREATEST(0, o.frequency_cap_7d - COUNTIF(e.exposed_at > TIMESTAMP_SUB(s.feature_timestamp, INTERVAL 7 DAY))) AS frequency_cap_remaining,
  'customer-offer-v1' AS definition_version
FROM `${PROJECT_ID}.${DATASET}.customers` c
CROSS JOIN `${PROJECT_ID}.${DATASET}.offers` o
CROSS JOIN `${PROJECT_ID}.${DATASET}.feature_snapshot_calendar` s
LEFT JOIN `${PROJECT_ID}.${DATASET}.offer_exposures` e
  ON e.customer_id = c.customer_id
 AND e.offer_id = o.offer_id
 AND e.exposed_at <= s.feature_timestamp
GROUP BY 1, 2, 3, 4, o.frequency_cap_7d;
