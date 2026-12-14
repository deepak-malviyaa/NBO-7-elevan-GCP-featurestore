CREATE OR REPLACE TABLE `${PROJECT_ID}.${DATASET}.feature_snapshot_calendar` AS
WITH b AS (SELECT DATE(MIN(transaction_timestamp)) mn,DATE(MAX(transaction_timestamp)) mx FROM `${PROJECT_ID}.${DATASET}.transactions`)
SELECT d snapshot_date,TIMESTAMP(DATETIME(d,TIME '23:59:59.999999')) feature_timestamp,'weekly-v1' definition_version FROM b,UNNEST(GENERATE_DATE_ARRAY(mn,mx,INTERVAL 7 DAY)) d;
