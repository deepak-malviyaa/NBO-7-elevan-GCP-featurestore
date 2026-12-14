#!/usr/bin/env bash
set -euo pipefail
ACTION="${1:-pause}"
PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-asia-south1}"
BIGTABLE_INSTANCE="${BIGTABLE_INSTANCE:-nbo-7eleven-mvp}"
BIGTABLE_ZONE="${BIGTABLE_ZONE:-${REGION}-a}"

case "$ACTION" in
  pause)
    echo "Undeploying Vertex AI Endpoint models and deleting Bigtable to stop hourly charges..."
    for ep in $(gcloud ai endpoints list --project="$PROJECT_ID" --region="$REGION" --filter="displayName=seven-eleven-offer-response-endpoint" --format="value(name.basename())"); do
      for dep in $(gcloud ai endpoints describe "$ep" --project="$PROJECT_ID" --region="$REGION" --format="value(deployedModels[].id)"); do
        gcloud ai endpoints undeploy-model "$ep" --project="$PROJECT_ID" --region="$REGION" --deployed-model-id="$dep" --quiet || true
      done
    done
    gcloud bigtable instances delete "$BIGTABLE_INSTANCE" --project="$PROJECT_ID" --quiet || true
    echo "PAUSED_OK"
    ;;
  resume)
    gcloud bigtable instances create "$BIGTABLE_INSTANCE" --project="$PROJECT_ID" \
      --display-name="NBO 7-Eleven MVP" \
      --cluster-config="id=nbo-7eleven-c1,zone=${BIGTABLE_ZONE},nodes=1" \
      --cluster-storage-type=SSD || true
    gcloud bigtable instances tables create customer-features --project="$PROJECT_ID" --instance="$BIGTABLE_INSTANCE" --column-families=profile,affinity,meta 2>/dev/null || true
    gcloud bigtable instances tables create session-features --project="$PROJECT_ID" --instance="$BIGTABLE_INSTANCE" --column-families=ctx,basket,intent,meta 2>/dev/null || true
    gcloud bigtable instances tables create recommendations --project="$PROJECT_ID" --instance="$BIGTABLE_INSTANCE" --column-families=recommendation,meta 2>/dev/null || true
    echo "RESUMED_OK (run python scripts/materialize_bigtable.py)"
    ;;
  *)
    echo "Usage: $0 {pause|resume}" && exit 2 ;;
esac
