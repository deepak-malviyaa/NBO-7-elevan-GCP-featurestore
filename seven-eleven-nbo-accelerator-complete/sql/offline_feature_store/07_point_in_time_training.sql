CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.point_in_time_training_set`
PARTITION BY DATE(exposed_at)
CLUSTER BY customer_id, offer_id AS
WITH c_pit AS (
  SELECT e.exposure_id, c.visit_count_30d, c.average_basket_value_30d, c.days_since_last_visit,
         c.promotion_response_rate_90d, c.loyalty_tier, c.cold_customer, c.feature_timestamp AS c_ft
  FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
  LEFT JOIN `${PROJECT_ID}.${DATASET}.customer_feature_history` c
    ON c.customer_id = e.customer_id AND c.feature_timestamp <= e.exposed_at
  QUALIFY ROW_NUMBER() OVER (PARTITION BY e.exposure_id ORDER BY c.feature_timestamp DESC) = 1
),
cc_pit AS (
  SELECT e.exposure_id, cc.category_affinity_30d, cc.category_purchase_count_30d, cc.feature_timestamp AS cc_ft
  FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
  JOIN `${PROJECT_ID}.${DATASET}.offers` raw_o USING (offer_id)
  LEFT JOIN `${PROJECT_ID}.${DATASET}.customer_category_feature_history` cc
    ON cc.customer_id = e.customer_id AND cc.category = raw_o.category AND cc.feature_timestamp <= e.exposed_at
  QUALIFY ROW_NUMBER() OVER (PARTITION BY e.exposure_id ORDER BY cc.feature_timestamp DESC) = 1
),
o_pit AS (
  SELECT e.exposure_id, o.discount_value, o.post_discount_margin, o.bundle_flag, o.campaign_priority, o.feature_timestamp AS o_ft
  FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
  LEFT JOIN `${PROJECT_ID}.${DATASET}.offer_feature_history` o
    ON o.offer_id = e.offer_id AND o.feature_timestamp <= e.exposed_at
  QUALIFY ROW_NUMBER() OVER (PARTITION BY e.exposure_id ORDER BY o.feature_timestamp DESC) = 1
),
co_pit AS (
  SELECT e.exposure_id, co.impressions_7d, co.clicks_30d, co.redemptions_90d, co.feature_timestamp AS co_ft
  FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
  LEFT JOIN `${PROJECT_ID}.${DATASET}.customer_offer_feature_history` co
    ON co.customer_id = e.customer_id AND co.offer_id = e.offer_id AND co.feature_timestamp <= e.exposed_at
  QUALIFY ROW_NUMBER() OVER (PARTITION BY e.exposure_id ORDER BY co.feature_timestamp DESC) = 1
),
sp_pit AS (
  SELECT e.exposure_id, sp.quantity_available, sp.feature_timestamp AS sp_ft
  FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
  JOIN `${PROJECT_ID}.${DATASET}.offers` raw_o USING (offer_id)
  LEFT JOIN `${PROJECT_ID}.${DATASET}.store_product_feature_history` sp
    ON sp.store_id = e.store_id AND sp.product_id = raw_o.product_id AND sp.feature_timestamp <= e.exposed_at
  QUALIFY ROW_NUMBER() OVER (PARTITION BY e.exposure_id ORDER BY sp.feature_timestamp DESC) = 1
)
SELECT
  e.exposure_id AS decision_id,
  e.customer_id,
  e.store_id,
  e.offer_id,
  raw_o.category,
  e.exposed_at,
  CASE
    WHEN e.redeemed_at >= e.exposed_at
     AND e.redeemed_at < TIMESTAMP_ADD(e.exposed_at, INTERVAL 7 DAY)
    THEN 1 ELSE 0
  END AS y_offer_redeemed_7d,
  COALESCE(c.visit_count_30d, 0) AS visit_count_30d,
  COALESCE(c.average_basket_value_30d, 0.0) AS average_basket_value_30d,
  COALESCE(c.days_since_last_visit, 999) AS days_since_last_visit,
  COALESCE(c.promotion_response_rate_90d, 0.0) AS promotion_response_rate_90d,
  COALESCE(c.loyalty_tier, 'BRONZE') AS loyalty_tier,
  COALESCE(c.cold_customer, FALSE) AS cold_customer,
  COALESCE(cc.category_affinity_30d, 0.0) AS category_affinity_30d,
  COALESCE(cc.category_purchase_count_30d, 0) AS category_purchase_count_30d,
  COALESCE(o.discount_value, raw_o.discount_value) AS discount_value,
  COALESCE(o.post_discount_margin, raw_o.post_discount_margin) AS post_discount_margin,
  COALESCE(o.bundle_flag, raw_o.bundle_flag) AS bundle_flag,
  COALESCE(o.campaign_priority, raw_o.campaign_priority) AS campaign_priority,
  COALESCE(co.impressions_7d, 0) AS impressions_7d,
  COALESCE(co.clicks_30d, 0) AS clicks_30d,
  COALESCE(co.redemptions_90d, 0) AS redemptions_90d,
  COALESCE(sp.quantity_available, 0) AS quantity_available,
  c.c_ft, cc.cc_ft, o.o_ft, co.co_ft, sp.sp_ft,
  'retail-nbo-features-v1' AS feature_contract_version
FROM `${PROJECT_ID}.${DATASET}.offer_exposures` e
JOIN `${PROJECT_ID}.${DATASET}.offers` raw_o USING (offer_id)
LEFT JOIN c_pit c USING (exposure_id)
LEFT JOIN cc_pit cc USING (exposure_id)
LEFT JOIN o_pit o USING (exposure_id)
LEFT JOIN co_pit co USING (exposure_id)
LEFT JOIN sp_pit sp USING (exposure_id);
