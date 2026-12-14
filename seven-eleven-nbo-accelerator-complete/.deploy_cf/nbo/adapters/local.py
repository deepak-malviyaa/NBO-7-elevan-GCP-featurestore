from __future__ import annotations

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from nbo.domain.models import Decision, DecisionContext
from nbo.features.contracts import align_feature_row


class LocalFeatureProvider:
    def __init__(self, data_dir: str):
        p = Path(data_dir)
        self.customers = pd.read_parquet(p / "customers.parquet").set_index("customer_id").to_dict("index")
        self.inventory = pd.read_parquet(p / "inventory_latest.parquet")
        self.inv_by_store = {
            sid: grp.set_index("product_id")["quantity_available"].to_dict()
            for sid, grp in self.inventory.groupby("store_id")
        }
        self.sessions: dict[str, dict] = {}

    def get(self, context: DecisionContext, candidates=None) -> dict:
        c = self.customers.get(context.customer_id, {"marketing_consent": True, "loyalty_tier": "BRONZE"})
        s = self.sessions.get(context.session_id, {})
        return {
            "marketing_consent": bool(c.get("marketing_consent", True)),
            "loyalty_tier": str(c.get("loyalty_tier", "BRONZE")),
            "inventory": self.inv_by_store.get(context.store_id, {}),
            "impressions_7d": {},
            "feature_version": "retail-nbo-features-v1",
            "basket_item_count": int(s.get("basket_item_count", 0)),
            "current_basket_value": float(s.get("current_basket_value", 0.0)),
            "basket_has_coffee": int(s.get("basket_has_coffee", 0)),
        }

    def record_basket_event(self, session_id: str, category: str | None, unit_price: float) -> None:
        s = self.sessions.setdefault(session_id, {"basket_item_count": 0, "current_basket_value": 0.0, "basket_has_coffee": 0, "basket_categories": []})
        s["basket_item_count"] += 1
        s["current_basket_value"] += float(unit_price)
        if (category or "").upper() == "COFFEE":
            s["basket_has_coffee"] = 1
        if category and category.upper() not in s["basket_categories"]:
            s["basket_categories"].append(category.upper())


class LocalJoblibRanker:
    def __init__(self, artifacts_dir: str, model_name: str = "lightgbm"):
        model_dir = Path(artifacts_dir) / model_name
        self.model = joblib.load(model_dir / "model.joblib")
        self.name = model_name
        self.version = "1.0.0"

    def score(self, rows: list[dict]) -> list[float]:
        X = np.array([r.get("feature_vector") or align_feature_row(r) for r in rows], dtype=float)
        return [float(x) for x in self.model.predict_proba(X)[:, 1].tolist()]


class InMemoryDecisionRepo:
    def __init__(self):
        self.decisions: list[Decision] = []

    def save(self, decision: Decision) -> None:
        self.decisions.append(decision)


class InMemoryRecommendationStore:
    def __init__(self):
        self.store: dict[str, dict] = {}

    def put(self, context: DecisionContext, decision: Decision) -> None:
        self.store[context.customer_id] = {
            "customer_id": decision.customer_id,
            "model_name": decision.model_name,
            "model_version": decision.model_version,
            "feature_version": decision.feature_version,
            "mode": decision.mode,
            "offers": [
                {"offer_id": o.offer_id, "score": o.score, "rank": o.rank, "reason_code": o.reason_code}
                for o in decision.selected
            ],
        }

    def get(self, customer_id: str) -> dict | None:
        return self.store.get(customer_id)
