-- Reconciles live feedback impressions with 7-day redemption outcomes for future retraining.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.reconciled_training_feedback` AS
WITH imps AS (
  SELECT event_id AS exposure_id, customer_id, store_id, offer_id, event_time AS exposed_at
  FROM `${PROJECT_ID}.${DATASET}.feedback_events`
  WHERE event_type = 'OFFER_DISPLAYED'
    AND event_time <= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
),
redeems AS (
  SELECT customer_id, offer_id, event_time AS redeemed_at
  FROM `${PROJECT_ID}.${DATASET}.feedback_events`
  WHERE event_type = 'OFFER_REDEEMED'
)
SELECT
  i.exposure_id,
  i.customer_id,
  i.store_id,
  i.offer_id,
  i.exposed_at,
  MIN(r.redeemed_at) AS redeemed_at,
  CASE
    WHEN MIN(r.redeemed_at) >= i.exposed_at
     AND MIN(r.redeemed_at) < TIMESTAMP_ADD(i.exposed_at, INTERVAL 7 DAY)
    THEN 1 ELSE 0
  END AS y_offer_redeemed_7d
FROM imps i
LEFT JOIN redeems r
  ON r.customer_id = i.customer_id
 AND r.offer_id = i.offer_id
 AND r.redeemed_at >= i.exposed_at
 AND r.redeemed_at < TIMESTAMP_ADD(i.exposed_at, INTERVAL 7 DAY)
GROUP BY 1, 2, 3, 4, 5;
