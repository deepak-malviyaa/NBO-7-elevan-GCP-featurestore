#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_FILE="${REPO_ROOT}/.demo_state.env"

PROJECT_ID="gcp-accelerator-internal"
REGION="asia-south1"
BT_INSTANCE="nbo-7eleven-mvp"
BT_CLUSTER_ID="nbo-7eleven-mvp-c1"
BT_ZONE="asia-south1-a"
BT_NODES="1"
ENDPOINT_ID="3485023050515087360"
REGISTERED_MODEL_ID="2565692791229251584"
MACHINE_TYPE="n1-standard-2"

if [[ -f "${STATE_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${STATE_FILE}"
fi

echo "=== Starting 7-Eleven NBO Demo Resources in ${PROJECT_ID} (${REGION}) ==="

# 1. Recreate Cloud Bigtable instance if absent
if ! gcloud bigtable instances describe "${BT_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "Creating Cloud Bigtable instance ${BT_INSTANCE} in ${BT_ZONE} (${BT_NODES} node)..."
  gcloud bigtable instances create "${BT_INSTANCE}" \
    --project="${PROJECT_ID}" \
    --display-name="NBO 7-Eleven MVP" \
    --cluster-config="id=${BT_CLUSTER_ID},zone=${BT_ZONE},nodes=${BT_NODES}" \
    --quiet
else
  echo "Cloud Bigtable instance ${BT_INSTANCE} already exists."
fi

# 2. Run Bigtable table/feature sync script if present
if [[ -f "${REPO_ROOT}/scripts/seed_bigtable.py" ]]; then
  if [[ -x "${REPO_ROOT}/.venv/bin/python" ]]; then
    "${REPO_ROOT}/.venv/bin/python" "${REPO_ROOT}/scripts/seed_bigtable.py"
  else
    python3 "${REPO_ROOT}/scripts/seed_bigtable.py"
  fi
elif [[ -f "${REPO_ROOT}/scripts/seed_bigtable.sh" ]]; then
  bash "${REPO_ROOT}/scripts/seed_bigtable.sh"
fi

# 3. Redeploy LightGBM model onto Vertex AI endpoint if no model is active
DEPLOYED_COUNT=$(gcloud ai endpoints describe "${ENDPOINT_ID}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --format="value(deployedModels[].id)" 2>/dev/null | wc -w | tr -d ' ')

if [[ "${DEPLOYED_COUNT}" == "0" ]]; then
  echo "Deploying model ${REGISTERED_MODEL_ID} to Vertex AI endpoint ${ENDPOINT_ID}..."
  gcloud ai endpoints deploy-model "${ENDPOINT_ID}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --model="${REGISTERED_MODEL_ID}" \
    --display-name="lightgbm-champion" \
    --machine-type="${MACHINE_TYPE}" \
    --min-replica-count=1 \
    --max-replica-count=1 \
    --traffic-split="0=100" \
    --quiet
else
  echo "Vertex AI endpoint ${ENDPOINT_ID} already has a deployed model."
fi

# 4. Wake and verify Cloud Run services
for svc in nbo-decision-layer nbo-shopper-ui; do
  if gcloud run services describe "${svc}" --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
    SVC_URL=$(gcloud run services describe "${svc}" \
      --project="${PROJECT_ID}" \
      --region="${REGION}" \
      --format="value(status.url)")
    echo "Service ${svc}: ${SVC_URL}"
    curl -sS -o /dev/null -w "  HTTP status: %{http_code}\n" "${SVC_URL}" || true
  fi
done

echo "=== Demo environment is ready. ==="
