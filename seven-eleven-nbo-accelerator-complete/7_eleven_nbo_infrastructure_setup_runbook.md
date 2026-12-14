# 7-Eleven Next Best Offer (NBO) Accelerator — Infrastructure, Setup & Runbook

This file provides a complete, reproducible blueprint to **provision GCP infrastructure from scratch**, **configure the local environment**, **deploy services**, and **start/stop compute resources** for the 7-Eleven NBO Accelerator (`gcp-accelerator-internal`, `asia-south1`).

---

## 1. Project Directory Structure

Place this file at the root of the repository alongside the lifecycle scripts and deployment manifests:

```text
seven-eleven-nbo-accelerator-complete/
├── SETUP_AND_INFRA.md          # Complete infra provisioning, setup & runbook (this file)
├── README.md                   # Architecture overview & live demo walkthrough
├── .env                        # Local environment configuration
├── .demo_state.env             # Auto-generated state snapshot saved by stop_demo.sh
├── requirements.txt            # Python dependencies for Decision Layer & scripts
├── scripts/
│   ├── start_demo.sh           # Recreates Bigtable, deploys Vertex AI model, wakes Cloud Run
│   └── stop_demo.sh            # Scales Cloud Run to 0, undeploys Vertex AI model, deletes Bigtable
├── src/
│   └── nbo/                    # Decision Layer FastAPI app, Bigtable/BigQuery/Vertex adapters
└── ui/
    └── shopper-ui/frontend/    # React 7Rewards Storefront & Smart Cart UI
```

---

## 2. Prerequisites & GCP APIs

Ensure you have `gcloud`, `bq`, `cbt`, **Python 3.10+**, and **Node.js 18+ / npm** installed, then authenticate and enable all required Google Cloud APIs:

```bash
export PROJECT_ID="gcp-accelerator-internal"
export REGION="asia-south1"
export ZONE="asia-south1-a"

gcloud auth login
gcloud auth application-default login
gcloud config set project "${PROJECT_ID}"
gcloud config set run/region "${REGION}"

gcloud services enable \
  bigquery.googleapis.com \
  bigtable.googleapis.com \
  bigtableadmin.googleapis.com \
  aiplatform.googleapis.com \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  --project="${PROJECT_ID}"
```

---

## 3. Infrastructure Setup (From Scratch / Clean Environment)

Run these commands if provisioning the infrastructure in a fresh environment or recovering deleted resources.

### A. BigQuery Dataset & Core Tables (`nbo_7eleven_mvp`)

```bash
bq --location="${REGION}" mk --dataset --description="7-Eleven NBO offline warehouse & telemetry" \
  "${PROJECT_ID}:nbo_7eleven_mvp" || true

# Verify existing tables (customers, products, stores, offers, transactions, transaction_items,
# inventory_latest, *_feature_history, point_in_time_training_set, offer_exposures, feedback_events)
bq ls --project_id="${PROJECT_ID}" nbo_7eleven_mvp
```

### B. Cloud Bigtable Instance & Online Feature Tables (`nbo-7eleven-mvp`)

```bash
gcloud bigtable instances create nbo-7eleven-mvp \
  --project="${PROJECT_ID}" \
  --display-name="NBO 7-Eleven MVP" \
  --cluster-config="id=nbo-7eleven-mvp-c1,zone=${ZONE},nodes=1"

# Create online feature & real-time session tables if starting from a blank instance
cbt -project="${PROJECT_ID}" -instance=nbo-7eleven-mvp createtable customer_features families=hist,rtm || true
cbt -project="${PROJECT_ID}" -instance=nbo-7eleven-mvp createtable session_state families=rtm || true
cbt -project="${PROJECT_ID}" -instance=nbo-7eleven-mvp createtable store_inventory families=inv || true
cbt -project="${PROJECT_ID}" -instance=nbo-7eleven-mvp createtable offer_features families=hist || true
```

### C. Vertex AI Endpoint & Model Deployment (`3485023050515087360`)

* **Registered Model:** `projects/845787173671/locations/asia-south1/models/2565692791229251584` (`lightgbm-champion`)
* **Endpoint ID:** `3485023050515087360` (`seven-eleven-offer-response-endpoint`)

```bash
# Create endpoint only if it does not already exist
gcloud ai endpoints create \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --display-name="seven-eleven-offer-response-endpoint"

# Deploy registered LightGBM champion model onto the endpoint
gcloud ai endpoints deploy-model 3485023050515087360 \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --model="2565692791229251584" \
  --display-name="lightgbm-champion" \
  --machine-type="n1-standard-2" \
  --min-replica-count=1 \
  --max-replica-count=1 \
  --traffic-split="0=100"
```

---

## 4. Application & Local Environment Setup

```bash
cd ~/seven-eleven-nbo-accelerator-complete

# 1. Python environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Frontend dependencies
npm --prefix ui/shopper-ui/frontend install

# 3. Create .env file for local execution & scripts
cat <<'EOF' > .env
GCP_PROJECT_ID=gcp-accelerator-internal
GCP_REGION=asia-south1
BQ_DATASET=nbo_7eleven_mvp
BIGTABLE_INSTANCE_ID=nbo-7eleven-mvp
VERTEX_ENDPOINT_ID=3485023050515087360
VERTEX_MODEL_ID=2565692791229251584
DECISION_API_URL=https://nbo-decision-layer-845787173671.asia-south1.run.app
SHOPPER_UI_URL=https://nbo-shopper-ui-845787173671.asia-south1.run.app
EOF
```

---

## 5. Cloud Run Deployment (API + Storefront UI)

### Deploy Decision Layer API (`nbo-decision-layer`)

```bash
cd ~/seven-eleven-nbo-accelerator-complete
gcloud run deploy nbo-decision-layer \
  --project="gcp-accelerator-internal" \
  --region="asia-south1" \
  --source="." \
  --min-instances=0 \
  --update-env-vars="GCP_PROJECT_ID=gcp-accelerator-internal,BQ_DATASET=nbo_7eleven_mvp,BIGTABLE_INSTANCE_ID=nbo-7eleven-mvp,VERTEX_ENDPOINT_ID=3485023050515087360"
```

### Build & Deploy 7Rewards Storefront UI (`nbo-shopper-ui`)

```bash
cd ~/seven-eleven-nbo-accelerator-complete
npm --prefix ui/shopper-ui/frontend run build
rm -rf .deploy_ui/ui/shopper-ui/frontend/dist
cp -r ui/shopper-ui/frontend/dist .deploy_ui/ui/shopper-ui/frontend/

gcloud run deploy nbo-shopper-ui \
  --project="gcp-accelerator-internal" \
  --region="asia-south1" \
  --source="./.deploy_ui" \
  --min-instances=0 \
  --update-env-vars="GCP_PROJECT_ID=gcp-accelerator-internal,BQ_DATASET=nbo_7eleven_mvp,DECISION_API_URL=https://nbo-decision-layer-845787173671.asia-south1.run.app"
```

---

## 6. Day-to-Day Start, Run & Cost-Pause Operations

### Start Everything Before a Demo (~3–5 mins for Vertex AI node provisioning)

```bash
cd ~/seven-eleven-nbo-accelerator-complete
./scripts/start_demo.sh
```

### Run Locally During Development

```bash
# Terminal 1: Decision Layer API (port 8080)
cd ~/seven-eleven-nbo-accelerator-complete
source .venv/bin/activate
PYTHONPATH=src uvicorn nbo.api.main:app --host 0.0.0.0 --port 8080 --reload

# Terminal 2: React Storefront UI (port 5173)
cd ~/seven-eleven-nbo-accelerator-complete/ui/shopper-ui/frontend
npm run dev -- --host 0.0.0.0 --port 5173
```

### Stop / Pause All Hourly Compute Charges After a Demo

```bash
cd ~/seven-eleven-nbo-accelerator-complete
./scripts/stop_demo.sh
```

---

## 7. Quick Health & Verification Checklist

```bash
# 1. Verify Cloud Run services
gcloud run services list --project="gcp-accelerator-internal" --region="asia-south1"

# 2. Verify Vertex AI Endpoint deployment & traffic split
gcloud ai endpoints describe 3485023050515087360 \
  --project="gcp-accelerator-internal" \
  --region="asia-south1" \
  --format="yaml(displayName,trafficSplit,deployedModels[].id,deployedModels[].displayName)"

# 3. Verify Cloud Bigtable instance & tables
gcloud bigtable instances list --project="gcp-accelerator-internal"
cbt -project="gcp-accelerator-internal" -instance=nbo-7eleven-mvp ls

# 4. Verify live event logging in BigQuery
bq query --use_legacy_sql=false --project_id=gcp-accelerator-internal \
  'SELECT * FROM `gcp-accelerator-internal.nbo_7eleven_mvp.feedback_events` ORDER BY 1 DESC LIMIT 10;'
```