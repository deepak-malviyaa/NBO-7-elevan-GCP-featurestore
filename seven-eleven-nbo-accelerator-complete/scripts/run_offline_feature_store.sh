#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?}"; : "${BQ_DATASET:=nbo_7eleven_mvp}"; : "${BQ_LOCATION:=asia-south1}"
for f in sql/offline_feature_store/*.sql; do
  echo "Running $f"
  sed -e "s/\${PROJECT_ID}/${PROJECT_ID}/g" -e "s/\${DATASET}/${BQ_DATASET}/g" "$f" | bq query --project_id="$PROJECT_ID" --location="$BQ_LOCATION" --use_legacy_sql=false
 done
