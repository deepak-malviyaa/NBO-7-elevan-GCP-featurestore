from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd

from nbo.application.candidates import LocalCandidateProvider
from nbo.application.decision_service import AffinityFallbackRanker, DecisionService
from nbo.application.rules import (
    BasketRule,
    CampaignValidityRule,
    ConsentRule,
    FrequencyCapRule,
    InventoryRule,
    MarginRule,
)
from nbo.adapters.local import (
    InMemoryDecisionRepo,
    InMemoryRecommendationStore,
    LocalFeatureProvider,
    LocalJoblibRanker,
)
from nbo.domain.models import DecisionContext
from nbo.events.contracts import RetailEventV1

app = FastAPI(title="Seven-Eleven NBO API")

DATA_DIR = os.environ.get("NBO_DATA_DIR", ".generated")
ARTIFACTS_DIR = os.environ.get("NBO_ARTIFACTS_DIR", ".artifacts")
REPORTS_DIR = os.environ.get("NBO_REPORTS_DIR", ".reports")
BACKEND_MODE = os.environ.get("NBO_BACKEND", "local")

CATEGORY_LABELS = {
    "COFFEE": "Freshly Brewed Coffee",
    "BAKERY": "Artisan Bakery Treat",
    "BISCUITS": "Crunchy Biscuits Pack",
    "SNACKS": "Savory Snacks",
    "BEVERAGES": "Chilled Beverage Saver",
    "READY_MEAL": "Hot Ready-to-Eat Meal",
}

_state: dict = {
    "service": None,
    "feature_provider": None,
    "rec_store": None,
    "offers_map": {},
    "seen_events": set(),
    "bt_rec_tbl": None,
}


class BigtableOnlineFeatureAdapter:
    """Reads live customer (profile + affinity) & session features from Bigtable; inventory from BigQuery."""

    def __init__(self, project: str, dataset: str, location: str, instance: str):
        from google.cloud import bigquery
        from nbo.adapters.gcp.bigtable import BigtableFeatureProvider

        self.cust_bt = BigtableFeatureProvider(project, instance, "customer-features")
        self.sess_bt = BigtableFeatureProvider(project, instance, "session-features")
        self.sessions: dict[str, dict] = {}

        bq = bigquery.Client(project=project, location=location)
        self.inv_by_store: dict[str, dict[str, int]] = {}
        for r in bq.query(f"SELECT store_id, product_id, quantity_available FROM `{project}.{dataset}.inventory_latest`").result():
            self.inv_by_store.setdefault(r["store_id"], {})[r["product_id"]] = int(r["quantity_available"])

    def get(self, context: DecisionContext, candidates=None) -> dict:
        c_row = self.cust_bt.read(f"customer#{context.customer_id}")
        s_row = self.sess_bt.read(f"session#{context.session_id}")
        mem_s = self.sessions.get(context.session_id, {})

        cat_affs = {}
        cat_cnts = {}
        for k, v in c_row.items():
            if k.startswith("affinity:"):
                qual = k.split(":", 1)[1]
                if qual.endswith("_count"):
                    cat_cnts[qual[:-6]] = int(float(v))
                else:
                    cat_affs[qual] = float(v)

        from nbo.features.contracts import FEATURES
        defaults = {col: 0.0 for col in FEATURES}
        defaults.update({
            "loyalty_tier": c_row.get("profile:loyalty_tier", "SILVER"),
            "visit_count_30d": float(c_row.get("profile:visit_count_30d", 3.0) or 3.0),
            "average_basket_value_30d": float(c_row.get("profile:average_basket_value_30d", 250.0) or 250.0),
            "days_since_last_visit": float(c_row.get("profile:days_since_last_visit", 2.0) or 2.0),
            "promotion_response_rate_90d": float(c_row.get("profile:promotion_response_rate_90d", 0.15) or 0.15),
            "clicks_30d": 1.0,
            "redemptions_90d": 1.0,
            "offer_redemption_rate_30d": 0.12,
            "frequency_cap_remaining": 3.0,
            "in_stock_flag": 1.0,
            "sales_velocity_7d": 12.0,
            "store_format": "URBAN",
            "region": "WEST",
        })
        return {
            **defaults,
            "clicks_30d": 0,
            "redemptions_90d": 0,
            "offer_redemption_rate_30d": 0.0,
            "marketing_consent": c_row.get("profile:marketing_consent", "False").lower() == "true",
            "loyalty_tier": c_row.get("profile:loyalty_tier", "BRONZE"),
            "visit_count_30d": int(float(c_row.get("profile:visit_count_30d", 0))),
            "average_basket_value_30d": float(c_row.get("profile:average_basket_value_30d", 0.0)),
            "days_since_last_visit": int(float(c_row.get("profile:days_since_last_visit", 999))),
            "promotion_response_rate_90d": float(c_row.get("profile:promotion_response_rate_90d", 0.0)),
            "category_affinities": cat_affs,
            "category_counts": cat_cnts,
            "inventory": self.inv_by_store.get(context.store_id, {}),
            "impressions_7d": {},
            "feature_version": c_row.get("meta:feature_version", "bigtable-v1"),
            "basket_item_count": int(float(s_row.get("basket:basket_item_count", mem_s.get("basket_item_count", 0)))),
            "current_basket_value": float(s_row.get("basket:current_basket_value", mem_s.get("current_basket_value", 0.0))),
            "basket_has_coffee": int(float(s_row.get("basket:basket_has_coffee", mem_s.get("basket_has_coffee", 0)))),
            "basket_categories": sorted(
                {
                    c.strip().upper()
                    for c in s_row.get("basket:basket_categories", "").split(",")
                    if c.strip()
                }
                | set(mem_s.get("basket_categories", []))
            ),
        }

    def record_basket_event(self, session_id: str, customer_id: str, store_id: str, product_id: str | None, category: str | None, unit_price: float) -> None:
        existing_bt = self.sess_bt.read(f"session#{session_id}")
        bt_cats = {
            c.strip().upper()
            for c in existing_bt.get("basket:basket_categories", "").split(",")
            if c.strip()
        }
        s = self.sessions.setdefault(
            session_id,
            {
                "basket_item_count": int(float(existing_bt.get("basket:basket_item_count", 0))),
                "current_basket_value": float(existing_bt.get("basket:current_basket_value", 0.0)),
                "basket_has_coffee": int(float(existing_bt.get("basket:basket_has_coffee", 0))),
                "basket_categories": list(bt_cats),
            },
        )
        s["basket_item_count"] += 1
        s["current_basket_value"] += float(unit_price)
        cat_upper = (category or "").strip().upper()
        if cat_upper == "COFFEE":
            s["basket_has_coffee"] = 1
        if cat_upper and cat_upper not in s["basket_categories"]:
            s["basket_categories"].append(cat_upper)
        all_cats = sorted(bt_cats | set(s["basket_categories"]))

        row = self.sess_bt.table.direct_row(f"session#{session_id}".encode())
        row.set_cell("ctx", b"customer_id", customer_id.encode())
        row.set_cell("ctx", b"store_id", store_id.encode())
        row.set_cell("basket", b"basket_item_count", str(s["basket_item_count"]).encode())
        row.set_cell("basket", b"current_basket_value", f"{s['current_basket_value']:.2f}".encode())
        row.set_cell("basket", b"basket_has_coffee", str(s["basket_has_coffee"]).encode())
        row.set_cell("basket", b"basket_categories", ",".join(all_cats).encode())
        if product_id:
            row.set_cell("intent", b"last_scanned_product_id", product_id.encode())
        if category:
            row.set_cell("intent", b"last_scanned_category", category.encode())
        row.set_cell("meta", b"updated_at", datetime.now(timezone.utc).isoformat().encode())
        row.commit()


def _format_offer_meta(row: dict) -> dict:
    cat = str(row["category"])
    disc = float(row["discount_value"])
    margin = float(row["post_discount_margin"])
    bundle = int(row["bundle_flag"])
    base_name = CATEGORY_LABELS.get(cat, cat.title())
    suffix = "Bundle" if bundle == 1 else "Deal"
    return {
        "offer_title": f"{base_name} {suffix} — ₹{disc:.0f} Off",
        "category": cat,
        "discount_value": disc,
        "post_discount_margin": margin,
        "bundle_flag": bundle,
    }


def _build_service() -> DecisionService:
    if _state["service"] is not None:
        return _state["service"]

    champ_file = Path(REPORTS_DIR) / "champion_decision.json"
    champ_name = "lightgbm"
    if champ_file.exists():
        champ_name = json.loads(champ_file.read_text()).get("champion_model", "lightgbm")

    repo = InMemoryDecisionRepo()

    if BACKEND_MODE == "gcp" and os.environ.get("PROJECT_ID"):
        from google.cloud import bigquery
        from nbo.adapters.gcp.bigtable import BigtableFeatureProvider, BigtableRecommendationStore

        project = os.environ["PROJECT_ID"]
        dataset = os.environ.get("BQ_DATASET", "nbo_7eleven_mvp")
        location = os.environ.get("BQ_LOCATION", "asia-south1")
        bt_inst = os.environ.get("BIGTABLE_INSTANCE", "nbo-7eleven-mvp")

        bq = bigquery.Client(project=project, location=location)
        offers_df = bq.query(f"SELECT * FROM `{project}.{dataset}.offers`").to_dataframe()
        fp = BigtableOnlineFeatureAdapter(project, dataset, location, bt_inst)
        bt_rec_provider = BigtableFeatureProvider(project, bt_inst, "recommendations")
        rec_store = BigtableRecommendationStore(bt_rec_provider)
        _state["bt_rec_tbl"] = bt_rec_provider
    else:
        offers_df = pd.read_parquet(Path(DATA_DIR) / "offers.parquet")
        fp = LocalFeatureProvider(DATA_DIR)
        rec_store = InMemoryRecommendationStore()

    _state["offers_map"] = {
        str(r["offer_id"]): _format_offer_meta(r) for r in offers_df.to_dict("records")
    }

    if BACKEND_MODE == "gcp" and os.environ.get("VERTEX_ENDPOINT_ID"):
        from nbo.adapters.gcp.vertex import VertexEndpointRanker
        ranker = VertexEndpointRanker(
            project=os.environ["PROJECT_ID"],
            region=os.environ.get("REGION", "asia-south1"),
            endpoint_id=os.environ["VERTEX_ENDPOINT_ID"],
            name=champ_name,
        )
    elif (Path(ARTIFACTS_DIR) / champ_name / "model.joblib").exists():
        ranker = LocalJoblibRanker(ARTIFACTS_DIR, model_name=champ_name)
    else:
        ranker = AffinityFallbackRanker()

    svc = DecisionService(
        candidates=LocalCandidateProvider(offers_df),
        offline=fp,
        online=fp,
        ranker=ranker,
        rules=[ConsentRule(), CampaignValidityRule(), InventoryRule(), MarginRule(), FrequencyCapRule(), BasketRule()],
        repository=repo,
        recommendations=rec_store,
        candidate_limit=10,
    )
    _state["service"] = svc
    _state["feature_provider"] = fp
    _state["rec_store"] = rec_store
    return svc


class DecideRequest(BaseModel):
    customer_id: str = "C00001"
    store_id: str = "S001"
    session_id: str = "SES_DEFAULT"
    max_offers: int = 3


@app.get("/health")
def health():
    return {"status": "ok", "backend_mode": BACKEND_MODE}


@app.get("/ready")
def ready():
    try:
        svc = _build_service()
        return {
            "status": "ready",
            "model": svc.ranker.name,
            "version": svc.ranker.version,
            "feature_store": "bigtable" if BACKEND_MODE == "gcp" else "local",
        }
    except Exception as exc:
        return {"status": "not_ready", "detail": str(exc)}


@app.get("/bootstrap")
def bootstrap(limit_customers: int = 25, limit_products: int = 20):
    if BACKEND_MODE == "gcp" and os.environ.get("PROJECT_ID"):
        from google.cloud import bigquery
        project = os.environ["PROJECT_ID"]
        dataset = os.environ.get("BQ_DATASET", "nbo_7eleven_mvp")
        bq = bigquery.Client(project=project, location=os.environ.get("BQ_LOCATION", "asia-south1"))
        cust_rows = list(bq.query(
            f"SELECT customer_id, home_store_id, loyalty_tier, marketing_consent "
            f"FROM `{project}.{dataset}.customers` ORDER BY customer_id LIMIT {int(limit_customers)}"
        ).result())
        prod_rows = list(bq.query(
            f"SELECT product_id, category, unit_price "
            f"FROM `{project}.{dataset}.products` ORDER BY product_id LIMIT {int(limit_products)}"
        ).result())
        return {
            "source": "bigquery",
            "customers": [
                {
                    "id": r["customer_id"], "name": r["customer_id"], "storeId": r["home_store_id"],
                    "tier": r["loyalty_tier"], "optedOut": not bool(r["marketing_consent"]),
                }
                for r in cust_rows
            ],
            "products": [
                {
                    "id": r["product_id"],
                    "name": f"{CATEGORY_LABELS.get(r['category'], r['category'].title())} ({r['product_id']})",
                    "category": r["category"], "unitPrice": float(r["unit_price"]),
                }
                for r in prod_rows
            ],
        }
    cust_df = pd.read_parquet(Path(DATA_DIR) / "customers.parquet").head(limit_customers)
    prod_df = pd.read_parquet(Path(DATA_DIR) / "products.parquet").head(limit_products)
    return {
        "source": "local",
        "customers": [
            {
                "id": str(r["customer_id"]), "name": str(r["customer_id"]), "storeId": str(r["home_store_id"]),
                "tier": str(r["loyalty_tier"]), "optedOut": not bool(r["marketing_consent"]),
            }
            for r in cust_df.to_dict("records")
        ],
        "products": [
            {
                "id": str(r["product_id"]),
                "name": f"{CATEGORY_LABELS.get(str(r['category']), str(r['category']).title())} ({r['product_id']})",
                "category": str(r["category"]), "unitPrice": float(r["unit_price"]),
            }
            for r in prod_df.to_dict("records")
        ],
    }


@app.post("/decide")
def decide(req: DecideRequest):
    svc = _build_service()
    ctx = DecisionContext(
        request_id=f"REQ_{uuid.uuid4().hex[:8]}",
        customer_id=req.customer_id,
        session_id=req.session_id,
        store_id=req.store_id,
        event_time=datetime.now(timezone.utc),
        max_offers=req.max_offers,
    )
    d = svc.decide(ctx)
    offers_out = []
    for o in d.selected:
        meta = _state["offers_map"].get(o.offer_id, {})
        offers_out.append({
            "offer_id": o.offer_id,
            "offer_title": meta.get("offer_title", o.offer_id),
            "category": meta.get("category", "GENERAL"),
            "discount_value": meta.get("discount_value", 0.0),
            "post_discount_margin": meta.get("post_discount_margin", 0.0),
            "bundle_flag": meta.get("bundle_flag", 0),
            "score": o.score,
            "rank": o.rank,
            "reason_code": o.reason_code,
        })
    suppressed_out = [
        {"offer_id": oid, "offer_title": _state["offers_map"].get(oid, {}).get("offer_title", oid), "category": _state["offers_map"].get(oid, {}).get("category", ""), "reason": rsn}
        for oid, rsn in d.suppressed
    ]
    return {
        "request_id": d.request_id,
        "customer_id": d.customer_id,
        "model_name": d.model_name,
        "model_version": d.model_version,
        "feature_version": d.feature_version,
        "feature_store": "bigtable" if BACKEND_MODE == "gcp" else "local",
        "mode": d.mode,
        "offers": offers_out,
        "suppressed": suppressed_out,
    }


@app.get("/recommendations/{customer_id}")
def get_recommendations(customer_id: str):
    _build_service()
    if _state["bt_rec_tbl"] is not None:
        row = _state["bt_rec_tbl"].read(f"customer#{customer_id}")
        return {"customer_id": customer_id, "source": "bigtable", "found": bool(row), "cells": row}
    rec = _state["rec_store"].get(customer_id)
    if not rec:
        return {"customer_id": customer_id, "source": "local", "found": False, "offers": []}
    return {"found": True, "source": "local", **rec}


@app.post("/events")
def ingest_event(ev: RetailEventV1):
    _build_service()
    dup = ev.event_id in _state["seen_events"]
    if not dup:
        _state["seen_events"].add(ev.event_id)
        if ev.event_type == "BASKET_ITEM_SCANNED":
            fp = _state["feature_provider"]
            if isinstance(fp, BigtableOnlineFeatureAdapter):
                fp.record_basket_event(ev.session_id, ev.customer_id, ev.store_id, ev.product_id, ev.category, ev.unit_price)
            else:
                fp.record_basket_event(ev.session_id, ev.category, ev.unit_price)
        bq_logged = False
        if BACKEND_MODE == "gcp" and os.environ.get("PROJECT_ID"):
            try:
                from nbo.adapters.gcp.feedback import BigQueryFeedbackLogger
                BigQueryFeedbackLogger(
                    os.environ["PROJECT_ID"],
                    os.environ.get("BQ_DATASET", "nbo_7eleven_mvp"),
                    os.environ.get("BQ_LOCATION", "asia-south1"),
                ).log_event(ev.model_dump())
                bq_logged = True
            except Exception as exc:
                print(f"[WARN] BigQuery feedback insert deferred: {exc}", flush=True)
        return {"status": "ok", "event_id": ev.event_id, "duplicate_event": False, "bq_logged": bq_logged}
    return {"status": "ok", "event_id": ev.event_id, "duplicate_event": True}
