# Cloud Shell quick start
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,models,gcp,api]'
pytest -q
nbo generate --config configs/mvp.yaml --output .generated
export PROJECT_ID=$(gcloud config get-value project)
export BQ_DATASET=nbo_7eleven_mvp
bq --location=asia-south1 mk --dataset ${PROJECT_ID}:${BQ_DATASET}
python - <<'PY'
from nbo.adapters.gcp.bigquery import BigQueryLoader
import os
BigQueryLoader(os.environ['PROJECT_ID'],os.environ['BQ_DATASET'],'asia-south1').load_parquet_dir('.generated')
PYCODE
bash scripts/run_offline_feature_store.sh
# Export point_in_time_training_set to .generated/point_in_time_training_set.parquet, then train:
nbo train --config configs/mvp.yaml --input .generated --output .artifacts
```
