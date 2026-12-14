#!/usr/bin/env bash
set -euo pipefail
PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-asia-south1}"
AR_REPO="${AR_REPO:-nbo-repo}"
API_IMG="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/nbo-api:v1"

gcloud artifacts repositories create "$AR_REPO" --project="$PROJECT_ID" --location="$REGION" --repository-format=docker 2>/dev/null || true
gcloud builds submit . --project="$PROJECT_ID" --region="$REGION" --config=/dev/stdin <<EOF
steps:
- name: 'gcr.io/cloud-builders/docker'
  args: ['build', '-f', 'serving/api/Dockerfile', '-t', '${API_IMG}', '.']
images: ['${API_IMG}']
EOF

gcloud run deploy nbo-7eleven-api --project="$PROJECT_ID" --region="$REGION" \
  --image="$API_IMG" --memory=1Gi --cpu=1 --min-instances=0 --max-instances=2 --no-allow-unauthenticated \
  --set-env-vars="PROJECT_ID=${PROJECT_ID},REGION=${REGION},NBO_BACKEND=gcp,VERTEX_ENDPOINT_ID=${VERTEX_ENDPOINT_ID:-}"
echo "CLOUD_RUN_DEPLOY_OK"
