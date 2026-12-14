import json
import os
import uuid
from datetime import datetime, timezone
import requests
from nbo.adapters.gcp.bigtable import BigtableFeatureProvider

PROJECT_ID = os.environ["PROJECT_ID"]
BT_INST = os.environ.get("BIGTABLE_INSTANCE", "nbo-7eleven-mvp")
API_URL = os.environ.get("DECISION_API_URL", "http://127.0.0.1:8090")


def post_json(url: str, payload: dict) -> dict:
    r = requests.post(url, json=payload, timeout=15)
    if not r.ok:
        raise RuntimeError(f"HTTP {r.status_code} from {url}: {r.text}")
    return r.json()


def main() -> None:
    cust_bt = BigtableFeatureProvider(PROJECT_ID, BT_INST, "customer-features")
    sess_bt = BigtableFeatureProvider(PROJECT_ID, BT_INST, "session-features")
    rec_bt = BigtableFeatureProvider(PROJECT_ID, BT_INST, "recommendations")

    boot = requests.get(f"{API_URL}/bootstrap", timeout=15).json()
    customer = next(c for c in boot["customers"] if not c["optedOut"])
    coffee = next(p for p in boot["products"] if p["category"] == "COFFEE")
    session_id = f"SES_VAL_{uuid.uuid4().hex[:6].upper()}"

    print(f"1. CUSTOMER: {customer['id']} (Tier={customer['tier']}, Store={customer['storeId']})")
    print("   Bigtable [customer-features]:", json.dumps(cust_bt.read(f"customer#{customer['id']}"), indent=2))

    ev_res = post_json(f"{API_URL}/events", {
        "event_id": f"EVT_{uuid.uuid4().hex[:8]}",
        "event_type": "BASKET_ITEM_SCANNED",
        "event_time": datetime.now(timezone.utc).isoformat(),
        "customer_id": customer["id"],
        "session_id": session_id,
        "store_id": customer["storeId"],
        "product_id": coffee["id"],
        "category": coffee["category"],
        "quantity": 1,
        "unit_price": coffee["unitPrice"],
    })
    print(f"\n2. SCANNED: {coffee['name']} -> {ev_res}")
    print("   Bigtable [session-features]:", json.dumps(sess_bt.read(f"session#{session_id}"), indent=2))

    dec = post_json(f"{API_URL}/decide", {
        "customer_id": customer["id"],
        "store_id": customer["storeId"],
        "session_id": session_id,
        "max_offers": 3,
    })
    print(f"\n3. REAL ML DECISION (Model={dec['model_name']}, Store={dec['feature_store']}, Mode={dec['mode']}):")
    for o in dec["offers"]:
        print(f"   Rank #{o['rank']}: {o['offer_id']} | {o['offer_title']} | {o['category']} | P={o['score']}")
    print("   Suppressed:", dec["suppressed"])

    print("\n4. Bigtable [recommendations]:", json.dumps(rec_bt.read(f"customer#{customer['id']}"), indent=2))


if __name__ == "__main__":
    main()
