from __future__ import annotations

import json
import os
import lightgbm as lgb
import numpy as np
from fastapi import FastAPI
from google.cloud import storage

app = FastAPI(title="7-Eleven LightGBM Vertex Predictor")


def _load_booster() -> tuple[lgb.Booster, dict]:
    local_dir = "/tmp/lgbm_model"
    os.makedirs(local_dir, exist_ok=True)
    uri = os.environ.get("AIP_STORAGE_URI", "")
    if uri.startswith("gs://"):
        bname, _, prefix = uri[5:].partition("/")
        prefix = prefix.rstrip("/")
        bucket = storage.Client().bucket(bname)
        bucket.blob(f"{prefix}/model.txt" if prefix else "model.txt").download_to_filename(f"{local_dir}/model.txt")
        bucket.blob(f"{prefix}/feature_manifest.json" if prefix else "feature_manifest.json").download_to_filename(f"{local_dir}/feature_manifest.json")
    else:
        local_dir = ".artifacts/lightgbm"
    manifest = json.loads(open(f"{local_dir}/feature_manifest.json", encoding="utf-8").read())
    return lgb.Booster(model_file=f"{local_dir}/model.txt"), manifest


BOOSTER, MANIFEST = _load_booster()


@app.get("/health")
def health():
    return {"status": "healthy", "framework": "lightgbm", "version": MANIFEST.get("version")}


@app.post("/predict")
def predict(payload: dict):
    instances = payload.get("instances", [])
    if not instances:
        return {"predictions": []}
    scores = BOOSTER.predict(np.array(instances, dtype=float)).tolist()
    return {"predictions": [float(s) for s in scores]}
