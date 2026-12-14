"""Model Output & Scoring Contract Validation (Local Artifact + Optional Vertex AI Endpoint)."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import requests

from nbo.adapters.local import LocalJoblibRanker
from nbo.features.contracts import FEATURES, align_feature_row


def _build_golden_candidates() -> list[dict]:
    """Construct representative 7-Eleven shopper-offer rows covering high/low affinity & discounts."""
    scenarios = [
        {
            "label": "High-affinity GOLD coffee shopper + moderate discount",
            "offer_id": "O01",
            "category": "COFFEE",
            "loyalty_tier": "GOLD",
            "affinity_score": 0.65,
            "visit_count_30d": 14,
            "average_basket_value_30d": 420.0,
            "promotion_response_rate_90d": 0.45,
            "discount_value": 20.0,
            "post_discount_margin": 35.0,
            "bundle_flag": 1,
        },
        {
            "label": "Low-affinity NEW shopper + minimal discount",
            "offer_id": "O04",
            "category": "READY_MEAL",
            "loyalty_tier": "BRONZE",
            "affinity_score": 0.02,
            "visit_count_30d": 1,
            "average_basket_value_30d": 110.0,
            "promotion_response_rate_90d": 0.05,
            "discount_value": 5.0,
            "post_discount_margin": 45.0,
            "bundle_flag": 0,
        },
        {
            "label": "Frequent SILVER snack buyer + combo bundle",
            "offer_id": "O08",
            "category": "SNACKS",
            "loyalty_tier": "SILVER",
            "affinity_score": 0.38,
            "visit_count_30d": 9,
            "average_basket_value_30d": 280.0,
            "promotion_response_rate_90d": 0.28,
            "discount_value": 15.0,
            "post_discount_margin": 24.0,
            "bundle_flag": 1,
        },
        {
            "label": "High-value GOLD bakery shopper + high discount",
            "offer_id": "O02",
            "category": "BAKERY",
            "loyalty_tier": "GOLD",
            "affinity_score": 0.52,
            "visit_count_30d": 12,
            "average_basket_value_30d": 390.0,
            "promotion_response_rate_90d": 0.40,
            "discount_value": 35.0,
            "post_discount_margin": 30.0,
            "bundle_flag": 0,
        },
    ]

    rows = []
    for s in scenarios:
        base = {col: 0.0 for col in FEATURES}
        base.update(s)
        base.update(
            {
                "base_score": s["affinity_score"],
                "offer_redemption_rate_30d": 0.18,
                "frequency_cap_remaining": 3,
                "in_stock_flag": 1,
                "sales_velocity_7d": 15.0,
                "store_format": "URBAN",
                "region": "WEST",
            }
        )
        base["feature_vector"] = align_feature_row(base)
        rows.append(base)
    return rows


def _validate_scores(scores: list[float], candidates: list[dict], latency_ms: float, sla_ms: float = 500.0) -> None:
    assert len(scores) == len(candidates), f"Expected {len(candidates)} scores, got {len(scores)}"

    for idx, (sc, cand) in enumerate(zip(scores, candidates)):
        assert isinstance(sc, (int, float)) and not math.isnan(sc) and not math.isinf(sc), (
            f"Invalid numeric score at index {idx}: {sc}"
        )
        assert 0.0 <= float(sc) <= 1.0, f"Score out of probability bounds [0, 1] at index {idx}: {sc}"
        print(f"   [{idx + 1}] {cand['offer_id']} ({cand['category']:10s}) -> P(redeem) = {sc:.4f} | {cand['label']}")

    unique_rounded = {round(float(s), 4) for s in scores}
    assert len(unique_rounded) >= 2, f"Model output collapsed to constant score: {scores}"
    assert latency_ms <= sla_ms, f"Latency SLA breached: {latency_ms:.1f} ms > {sla_ms:.1f} ms"
    print(f"   Latency: {latency_ms:.1f} ms (SLA <= {sla_ms:.0f} ms) | Distinct scores: {len(unique_rounded)}")


def _test_vertex_endpoint(candidates: list[dict]) -> None:
    project_id = os.environ.get("PROJECT_ID")
    region = os.environ.get("REGION", "asia-south1")
    endpoint_id = os.environ.get("VERTEX_ENDPOINT_ID")
    if not (project_id and endpoint_id):
        print("\n[SKIP] Vertex AI Endpoint check skipped (set PROJECT_ID and VERTEX_ENDPOINT_ID to test live endpoint).")
        return

    print(f"\n2. Testing Live Vertex AI Endpoint ({endpoint_id} in {region})...")
    token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    url = f"https://{region}-aiplatform.googleapis.com/v1/projects/{project_id}/locations/{region}/endpoints/{endpoint_id}:predict"
    instances = [
        {k: v for k, v in c.items() if k not in ("label", "feature_vector")}
        for c in candidates
    ]

    t0 = time.perf_counter()
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"instances": instances},
        timeout=20,
    )
    latency_ms = (time.perf_counter() - t0) * 1000.0
    assert resp.ok, f"Vertex Endpoint HTTP {resp.status_code}: {resp.text}"

    preds = resp.json().get("predictions", [])
    scores = [float(p["score"] if isinstance(p, dict) else p) for p in preds]
    _validate_scores(scores, candidates, latency_ms, sla_ms=1500.0)


def main() -> None:
    model_name = os.environ.get("MODEL_NAME", "lightgbm")
    candidates = _build_golden_candidates()

    print(f"1. Testing Local Champion Artifact (.artifacts/{model_name})...")
    ranker = LocalJoblibRanker(".artifacts", model_name=model_name)
    t0 = time.perf_counter()
    scores = ranker.score(candidates)
    latency_ms = (time.perf_counter() - t0) * 1000.0
    _validate_scores(scores, candidates, latency_ms, sla_ms=250.0)

    _test_vertex_endpoint(candidates)
    print("\nMODEL_OUTPUT_VALIDATION_PASSED")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as err:
        print(f"\nMODEL_OUTPUT_VALIDATION_FAILED: {err}", file=sys.stderr)
        sys.exit(1)
