#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="gcp-accelerator-internal"
REGION="asia-south1"
BT_INSTANCE="nbo-7eleven-mvp"
ENDPOINT_ID="3485023050515087360"
DEPLOYED_MODEL_ID="7573763746586165248"
REGISTERED_MODEL_ID="2565692791229251584"
STATE_FILE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.demo_state.env"

echo "=== Stopping 7-Eleven NBO Demo Resources in ${PROJECT_ID} (${REGION}) ==="

# 1. Scale Cloud Run services to 0 min instances
for svc in nbo-decision-layer nbo-shopper-ui; do
  if gcloud run services describe "${svc}" --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
    echo "Scaling Cloud Run service ${svc} to --min-instances=0..."
    gcloud run services update "${svc}" \
      --project="${PROJECT_ID}" \
      --region="${REGION}" \
      --min-instances=0 \
      --quiet
  else
    echo "Skipping Cloud Run service ${svc} (not found)."
  fi
done

# 2. Undeploy Vertex AI model to stop dedicated n1-standard-2 VM charges
if gcloud ai endpoints describe "${ENDPOINT_ID}" --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
  ACTIVE_DM=$(gcloud ai endpoints describe "${ENDPOINT_ID}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format="value(deployedModels[0].id)" 2>/dev/null || true)
  if [[ -n "${ACTIVE_DM}" ]]; then
    echo "Undeploying model deployment ${ACTIVE_DM} from Vertex AI endpoint ${ENDPOINT_ID}..."
    gcloud ai endpoints undeploy-model "${ENDPOINT_ID}" \
      --project="${PROJECT_ID}" \
      --region="${REGION}" \
      --deployed-model-id="${ACTIVE_DM}" \
      --quiet
  else
    echo "Vertex AI endpoint ${ENDPOINT_ID} already has no deployed model."
  fi
fi

# 3. Save Bigtable cluster settings and delete instance to halt node billing
BT_CLUSTER_ID="nbo-7eleven-mvp-c1"
BT_ZONE="asia-south1-a"
BT_NODES="1"

if gcloud bigtable instances describe "${BT_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  CLUSTER_LINE=$(gcloud bigtable clusters list \
    --project="${PROJECT_ID}" \
    --instance="${BT_INSTANCE}" \
    --format="csv[no-heading](name,zone,serveNodes)" | head -n 1 || true)
  if [[ -n "${CLUSTER_LINE}" ]]; then
    IFS=',' read -r C_NAME C_ZONE C_NODES <<< "${CLUSTER_LINE}"
    BT_CLUSTER_ID="${C_NAME##*/}"
    [[ -n "${C_ZONE}" ]] && BT_ZONE="${C_ZONE}"
    [[ -n "${C_NODES}" ]] && BT_NODES="${C_NODES}"
  fi

  cat > "${STATE_FILE}" <<STATE
PROJECT_ID="${PROJECT_ID}"
REGION="${REGION}"
BT_INSTANCE="${BT_INSTANCE}"
BT_CLUSTER_ID="${BT_CLUSTER_ID}"
BT_ZONE="${BT_ZONE}"
BT_NODES="${BT_NODES}"
ENDPOINT_ID="${ENDPOINT_ID}"
REGISTERED_MODEL_ID="${REGISTERED_MODEL_ID}"
STATE

  echo "Deleting Cloud Bigtable instance ${BT_INSTANCE} (cluster=${BT_CLUSTER_ID}, zone=${BT_ZONE}, nodes=${BT_NODES})..."
  gcloud bigtable instances delete "${BT_INSTANCE}" \
    --project="${PROJECT_ID}" \
    --quiet
else
  echo "Cloud Bigtable instance ${BT_INSTANCE} already absent."
fi

echo "=== Stop complete. Ongoing Bigtable and Vertex AI endpoint node charges are halted. ==="
