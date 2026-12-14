from datetime import datetime, timezone
from nbo.application.candidates import LocalCandidateProvider
from nbo.application.decision_service import AffinityFallbackRanker, DecisionService
from nbo.application.rules import BasketRule, CampaignValidityRule, ConsentRule, FrequencyCapRule, InventoryRule, MarginRule
from nbo.adapters.local import InMemoryDecisionRepo, InMemoryRecommendationStore, LocalFeatureProvider
from nbo.data.generator import generate
from nbo.domain.models import DecisionContext
import pandas as pd


def test_full_decision_and_fallback(tmp_path):
    counts = generate("configs/mvp.yaml", str(tmp_path))
    assert counts["point_in_time_training_set"] > 0
    offers = pd.read_parquet(tmp_path / "offers.parquet")
    fp = LocalFeatureProvider(str(tmp_path))
    rec_store = InMemoryRecommendationStore()
    svc = DecisionService(
        candidates=LocalCandidateProvider(offers),
        offline=fp,
        online=fp,
        ranker=AffinityFallbackRanker(),
        rules=[ConsentRule(), CampaignValidityRule(), InventoryRule(), MarginRule(), FrequencyCapRule(), BasketRule()],
        repository=InMemoryDecisionRepo(),
        recommendations=rec_store,
    )
    # Consented customer
    d1 = svc.decide(DecisionContext("R1", "C00001", "S1", "S001", datetime.now(timezone.utc), max_offers=3))
    assert len(d1.selected) >= 1
    assert rec_store.get("C00001") is not None
    # Opted-out customer
    d2 = svc.decide(DecisionContext("R2", "C00002", "S2", "S001", datetime.now(timezone.utc), max_offers=3))
    assert d2.mode == "SUPPRESSED_NO_CONSENT" and len(d2.selected) == 0
