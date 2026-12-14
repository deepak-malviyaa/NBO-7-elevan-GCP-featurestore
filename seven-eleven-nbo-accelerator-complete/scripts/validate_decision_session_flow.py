"""End-to-End Decision API Validation: Publish Session Event to Bigtable -> Verify /decide Output."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
import requests

from nbo.adapters.gcp.bigtable import BigtableFeatureProvider

PROJECT_ID = os.environ["PROJECT_ID"]
BT_INSTANCE = os.environ.get("BIGTABLE_INSTANCE", "nbo-7eleven-mvp")
API_URL = os.environ.get("DECISION_API_URL", "http://127.0.0.1:8090").rstrip("/")


def _auth_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if API_URL.startswith("https://"):
        token = subprocess.check_output(["gcloud", "auth", "print-identity-token"], text=True).strip()
        headers["Authorization"] = f"Bearer {token}"
    return headers


def main() -> None:
    headers = _auth_headers()
    cust_bt = BigtableFeatureProvider(PROJECT_ID, BT_INSTANCE, "customer-features")
    sess_bt = BigtableFeatureProvider(PROJECT_ID, BT_INSTANCE, "session-features")
    rec_bt = BigtableFeatureProvider(PROJECT_ID, BT_INSTANCE, "recommendations")

    print(f"Target Decision API: {API_URL}")

    # 1. Readiness & Bootstrap check
    ready = requests.get(f"{API_URL}/ready", headers=headers, timeout=15)
    assert ready.ok, f"/ready failed ({ready.status_code}): {ready.text}"
    print("1. Readiness:", json.dumps(ready.json()))

    boot = requests.get(f"{API_URL}/bootstrap", headers=headers, timeout=15).json()
    customer = next(c for c in boot["customers"] if not c.get("optedOut"))
    biscuit_item = next(p for p in boot["products"] if p["category"] == "BISCUITS")
    session_id = f"SES_E2E_{uuid.uuid4().hex[:6].upper()}"

    cust_cells = cust_bt.read(f"customer#{customer['id']}")
    assert cust_cells, f"Missing Bigtable customer-features row for customer#{customer['id']}"
    print(f"2. Verified Bigtable customer#{customer['id']} ({len(cust_cells)} cells loaded)")

    # 2. Publish BASKET_ITEM_SCANNED event -> updates Bigtable session-features
    event_payload = {
        "event_id": f"EVT_{uuid.uuid4().hex[:8]}",
        "event_type": "BASKET_ITEM_SCANNED",
        "event_time": datetime.now(timezone.utc).isoformat(),
        "customer_id": customer["id"],
        "session_id": session_id,
        "store_id": customer["storeId"],
        "product_id": biscuit_item["id"],
        "category": biscuit_item["category"],
        "quantity": 1,
        "unit_price": biscuit_item["unitPrice"],
    }
    ev_resp = requests.post(f"{API_URL}/events", headers=headers, json=event_payload, timeout=15)
    assert ev_resp.ok, f"/events failed ({ev_resp.status_code}): {ev_resp.text}"
    print(f"3. Published POS Scan ({biscuit_item['name']} / {biscuit_item['category']}) -> {ev_resp.json()}")

    # 3. Verify Bigtable session-features row persisted basket state
    sess_cells = sess_bt.read(f"session#{session_id}")
    assert sess_cells, f"Session row session#{session_id} was not written to Bigtable!"
    assert int(float(sess_cells.get("basket:basket_item_count", 0))) >= 1, f"Unexpected item count: {sess_cells}"
    assert "BISCUITS" in sess_cells.get("basket:basket_categories", ""), (
        f"Expected BISCUITS in basket:basket_categories, got: {sess_cells}"
    )
    print("4. Bigtable session-features verified:", json.dumps(sess_cells, indent=2))

    # 4. Call /decide for that session_id and validate business & ML contract
    dec_resp = requests.post(
        f"{API_URL}/decide",
        headers=headers,
        json={
            "customer_id": customer["id"],
            "store_id": customer["storeId"],
            "session_id": session_id,
            "max_offers": 3,
        },
        timeout=20,
    )
    assert dec_resp.ok, f"/decide failed ({dec_resp.status_code}): {dec_resp.text}"
    decision = dec_resp.json()

    assert decision["feature_store"] == "bigtable", f"Expected feature_store=bigtable, got {decision['feature_store']}"
    assert decision["mode"] == "FULL_REALTIME", f"Expected FULL_REALTIME scoring, got {decision['mode']} ({decision['model_name']})"
    assert len(decision["offers"]) > 0, "Expected at least 1 recommended offer"

    # Ensure BISCUITS offers are NOT recommended and ARE suppressed
    rec_categories = [o["category"] for o in decision["offers"]]
    assert "BISCUITS" not in rec_categories, f"Duplicate category BISCUITS leaked into offers: {decision['offers']}"

    suppressed_biscuits = [
        s for s in decision.get("suppressed", [])
        if s["category"] == "BISCUITS" and s["reason"] == "ITEM_ALREADY_IN_BASKET"
    ]
    assert suppressed_biscuits, f"Expected BISCUITS suppressed with ITEM_ALREADY_IN_BASKET: {decision.get('suppressed')}"

    # Ensure descending rank order and positive margin
    scores = [o["score"] for o in decision["offers"]]
    assert scores == sorted(scores, reverse=True), f"Offers not sorted descending by score: {scores}"
    for o in decision["offers"]:
        assert o["post_discount_margin"] > 0, f"Margin floor violated on offer {o}"

    print(f"5. Decision API Output Verified (Mode={decision['mode']}, Model={decision['model_name']}):")
    for o in decision["offers"]:
        print(f"   Rank #{o['rank']}: {o['offer_id']} | {o['offer_title']} | {o['category']} | Score={o['score']:.4f} | NetMargin=₹{o['post_discount_margin']}")
    print("   Suppressed:", json.dumps(suppressed_biscuits))

    # 5. Verify recommendations persisted to Bigtable
    rec_cells = rec_bt.read(f"customer#{customer['id']}")
    assert rec_cells, f"Recommendations not persisted to Bigtable for customer#{customer['id']}"
    print("6. Bigtable recommendations table updated:", json.dumps(rec_cells, indent=2))
    print("\nDECISION_SESSION_FLOW_PASSED")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as err:
        print(f"\nDECISION_SESSION_FLOW_FAILED: {err}", file=sys.stderr)
        sys.exit(1)
