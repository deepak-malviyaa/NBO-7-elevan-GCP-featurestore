from dataclasses import dataclass
from typing import Any
from nbo.training.common import FEATURES

FEATURE_DEFAULTS: dict[str, float] = {
    "visit_count_30d": 0.0,
    "average_basket_value_30d": 0.0,
    "days_since_last_visit": 999.0,
    "promotion_response_rate_90d": 0.0,
    "category_affinity_30d": 0.0,
    "category_purchase_count_30d": 0.0,
    "discount_value": 0.0,
    "post_discount_margin": 0.0,
    "bundle_flag": 0.0,
    "campaign_priority": 1.0,
    "impressions_7d": 0.0,
    "clicks_30d": 0.0,
    "redemptions_90d": 0.0,
    "quantity_available": 0.0,
}


@dataclass(frozen=True)
class FeatureValue:
    entity_key: str
    feature_name: str
    value: object
    feature_timestamp: str
    definition_version: str


def align_feature_row(raw: dict[str, Any]) -> list[float]:
    """Enforce exact training feature order and default values at serving time."""
    return [float(raw.get(col, FEATURE_DEFAULTS[col]) if raw.get(col) is not None else FEATURE_DEFAULTS[col]) for col in FEATURES]
