-- Returns zero rows when all point-in-time anti-leakage and target checks pass.
SELECT decision_id, exposed_at, c_ft, cc_ft, o_ft, co_ft, sp_ft, y_offer_redeemed_7d
FROM `${PROJECT_ID}.${DATASET}.point_in_time_training_set`
WHERE exposed_at IS NULL
   OR y_offer_redeemed_7d NOT IN (0, 1)
   OR (c_ft IS NOT NULL AND c_ft > exposed_at)
   OR (cc_ft IS NOT NULL AND cc_ft > exposed_at)
   OR (o_ft IS NOT NULL AND o_ft > exposed_at)
   OR (co_ft IS NOT NULL AND co_ft > exposed_at)
   OR (sp_ft IS NOT NULL AND sp_ft > exposed_at);
