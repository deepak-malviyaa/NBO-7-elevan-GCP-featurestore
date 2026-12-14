"""Register both LightGBM & XGBoost challengers in Vertex AI Model Registry; deploy ONLY Champion."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from google.cloud import aiplatform, storage

PROJECT_ID = os.environ["PROJECT_ID"]
REGION = os.environ.get("REGION", "asia-south1")
AR_REPO = os.environ.get("AR_REPO", "nbo-repo")
BUCKET = os.environ["BUCKET_NAME"]


def _build_image(dockerfile: str, image_uri: str) -> None:
    cfg = f"""steps:
- name: 'gcr.io/cloud-builders/docker'
  args: ['build', '-f', '{dockerfile}', '-t', '{image_uri}', '.']
images: ['{image_uri}']
"""
    subprocess.run(
        ["gcloud", "builds", "submit", ".", f"--project={PROJECT_ID}", f"--region={REGION}", "--config=/dev/stdin"],
        input=cfg.encode(),
        check=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", default=".artifacts")
    ap.add_argument("--reports", default=".reports")
    ap.add_argument("--deploy-endpoint", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    args = ap.parse_args()

    decision = json.loads((Path(args.reports) / "champion_decision.json").read_text())
    champion_name = decision["champion_model"]

    aiplatform.init(project=PROJECT_ID, location=REGION, staging_bucket=f"gs://{BUCKET}")
    bucket = storage.Client(project=PROJECT_ID).bucket(BUCKET)

    specs = {
        "lightgbm": {
            "display_name": "seven-eleven-offer-response-lightgbm",
            "dockerfile": "serving/lgbm_predictor/Dockerfile",
            "image": f"{REGION}-docker.pkg.dev/{PROJECT_ID}/{AR_REPO}/nbo-lgbm-predictor:v1",
            "files": ["model.txt", "feature_manifest.json", "metrics.json"],
        },
        "xgboost": {
            "display_name": "seven-eleven-offer-response-xgboost",
            "dockerfile": "serving/xgb_predictor/Dockerfile",
            "image": f"{REGION}-docker.pkg.dev/{PROJECT_ID}/{AR_REPO}/nbo-xgb-predictor:v1",
            "files": ["model.json", "feature_manifest.json", "metrics.json"],
        },
    }

    registered = {}
    for fw, sp in specs.items():
        art_dir = Path(args.artifacts) / fw
        if not art_dir.exists():
            continue
        gcs_prefix = f"models/{fw}/v1"
        for fname in sp["files"]:
            bucket.blob(f"{gcs_prefix}/{fname}").upload_from_filename(str(art_dir / fname))
        if not args.skip_build:
            _build_image(sp["dockerfile"], sp["image"])

        status = "champion" if fw == champion_name else "challenger"
        existing = aiplatform.Model.list(filter=f'display_name="{sp["display_name"]}"')
        model = aiplatform.Model.upload(
            display_name=sp["display_name"],
            parent_model=existing[0].resource_name if existing else None,
            artifact_uri=f"gs://{BUCKET}/{gcs_prefix}/",
            serving_container_image_uri=sp["image"],
            serving_container_predict_route="/predict",
            serving_container_health_route="/health",
            serving_container_ports=[8080],
            version_aliases=[status],
            labels={"framework": fw, "approval_status": status, "target": "y_offer_redeemed_7d"},
        )
        registered[fw] = model
        print(f"REGISTERED {sp['display_name']} -> {model.resource_name} (status={status})")

    if args.deploy_endpoint and champion_name in registered:
        ep_name = "seven-eleven-offer-response-endpoint"
        eps = aiplatform.Endpoint.list(filter=f'display_name="{ep_name}"')
        ep = eps[0] if eps else aiplatform.Endpoint.create(display_name=ep_name)
        registered[champion_name].deploy(
            endpoint=ep,
            deployed_model_display_name=f"{champion_name}-champion",
            machine_type="n1-standard-2",
            min_replica_count=1,
            max_replica_count=1,
            traffic_split={"0": 100},
        )
        print(f"DEPLOYED_CHAMPION_ENDPOINT: {ep.resource_name.split('/')[-1]}")


if __name__ == "__main__":
    main()
