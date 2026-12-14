from __future__ import annotations

import json
import os
import numpy as np
import xgboost as xgb
from fastapi import FastAPI
from google.cloud import storage

app = FastAPI(title="7-Eleven XGBoost Vertex Predictor")


def _load_booster() -> tuple[xgb.Booster, dict]:
    local_dir = "/tmp/xgb_model"
    os.makedirs(local_dir, exist_ok=True)
    uri = os.environ.get("AIP_STORAGE_URI", "")
    if uri.startswith("gs://"):
        bname, _, prefix = uri[5:].partition("/")
        prefix = prefix.rstrip("/")
        bucket = storage.Client().bucket(bname)
        bucket.blob(f"{prefix}/model.json" if prefix else "model.json").download_to_filename(f"{local_dir}/model.json")
        bucket.blob(f"{prefix}/feature_manifest.json" if prefix else "feature_manifest.json").download_to_filename(f"{local_dir}/feature_manifest.json")
    else:
        local_dir = ".artifacts/xgboost"
    manifest = json.loads(open(f"{local_dir}/feature_manifest.json", encoding="utf-8").read())
    booster = xgb.Booster()
    booster.load_model(f"{local_dir}/model.json")
    return booster, manifest


BOOSTER, MANIFEST = _load_booster()


@app.get("/health")
def health():
    return {"status": "healthy", "framework": "xgboost", "version": MANIFEST.get("version")}


@app.post("/predict")
def predict(payload: dict):
    instances = payload.get("instances", [])
    if not instances:
        return {"predictions": []}
    scores = BOOSTER.predict(xgb.DMatrix(np.array(instances, dtype=float))).tolist()
    return {"predictions": [float(s) for s in scores]}
