from __future__ import annotations

from typing import Sequence
import pandas as pd
from nbo.domain.models import Candidate, DecisionContext


class LocalCandidateProvider:
    """Generates 5-20 auditable offer candidates using affinity, association & campaign rules."""

    def __init__(self, offers_df: pd.DataFrame, affinity_map: dict[tuple[str, str], float] | None = None):
        self.offers_df = offers_df.copy()
        self.affinity_map = affinity_map or {}

    def get(self, context: DecisionContext, limit: int = 10) -> Sequence[Candidate]:
        scored = []
        for _, row in self.offers_df.iterrows():
            aff = float(self.affinity_map.get((context.customer_id, row["category"]), 0.0))
            prio = float(row.get("campaign_priority", 1)) / 5.0
            base_score = round(0.65 * aff + 0.35 * prio, 4)
            source = "CATEGORY_AFFINITY" if aff >= 0.15 else "CAMPAIGN_PRIORITY"
            attrs = {
                "discount_value": float(row["discount_value"]),
                "post_discount_margin": float(row["post_discount_margin"]),
                "minimum_margin": 5.0,
                "bundle_flag": int(row["bundle_flag"]),
                "campaign_priority": int(row["campaign_priority"]),
                "frequency_cap_7d": int(row.get("frequency_cap_7d", 3)),
                "campaign_active": bool(row.get("campaign_active", True)),
                "category_affinity_30d": aff,
                "candidate_source": source,
            }
            scored.append(
                Candidate(
                    offer_id=str(row["offer_id"]),
                    product_id=str(row["product_id"]),
                    category=str(row["category"]),
                    base_score=base_score,
                    attributes=attrs,
                )
            )
        scored.sort(key=lambda c: c.base_score, reverse=True)
        return scored[:limit]
