from __future__ import annotations

from nbo.domain.models import Decision, ScoredOffer
from nbo.features.contracts import align_feature_row


class AffinityFallbackRanker:
    name = "affinity_baseline"
    version = "fallback-v1"

    def score(self, rows: list[dict]) -> list[float]:
        return [float(r.get("base_score", 0.0)) for r in rows]


class DecisionService:
    def __init__(
        self,
        candidates,
        offline,
        online,
        ranker,
        rules,
        repository,
        recommendations,
        candidate_limit: int = 10,
        fallback_ranker=None,
    ):
        self.candidates = candidates
        self.offline = offline
        self.online = online
        self.ranker = ranker
        self.rules = rules
        self.repository = repository
        self.recommendations = recommendations
        self.candidate_limit = candidate_limit
        self.fallback_ranker = fallback_ranker or AffinityFallbackRanker()

    def decide(self, ctx):
        candidates = list(self.candidates.get(ctx, self.candidate_limit))
        features = {**self.offline.get(ctx, candidates), **self.online.get(ctx)}
        eligible, suppressed = [], []

        for candidate in candidates:
            reason = None
            for rule in self.rules:
                r = rule.evaluate(ctx, candidate, features)
                if not r.allowed:
                    reason = r.reason_code
                    break
            if reason:
                suppressed.append((candidate.offer_id, reason))
            else:
                eligible.append(candidate)

        rows = []
        cat_affs = features.get("category_affinities", {})
        cat_cnts = features.get("category_counts", {})
        for c in eligible:
            inv_qty = features.get("inventory", {}).get(c.product_id, 0)
            imp_7d = features.get("impressions_7d", {}).get(c.offer_id, 0)
            merged = {
                **features,
                **c.attributes,
                "offer_id": c.offer_id,
                "category": c.category,
                "base_score": c.base_score,
                "category_affinity_30d": float(cat_affs.get(c.category, c.attributes.get("category_affinity_30d", 0.0))),
                "category_purchase_count_30d": int(cat_cnts.get(c.category, 0)),
                "quantity_available": inv_qty,
                "impressions_7d": imp_7d,
            }
            merged["feature_vector"] = align_feature_row(merged)
            rows.append(merged)

        mode = "FULL_REALTIME"
        active_ranker = self.ranker
        if not rows:
            scores = []
            if not features.get("marketing_consent", False):
                mode = "SUPPRESSED_NO_CONSENT"
        else:
            try:
                scores = self.ranker.score(rows)
            except Exception:
                mode = "FALLBACK_BASELINE"
                active_ranker = self.fallback_ranker
                scores = self.fallback_ranker.score(rows)

        ordered = sorted(zip(eligible, scores), key=lambda x: x[1], reverse=True)
        selected = tuple(
            ScoredOffer(c.offer_id, round(float(s), 4), i + 1, "MODEL_SCORE")
            for i, (c, s) in enumerate(ordered[: ctx.max_offers])
        )
        decision = Decision(
            ctx.request_id,
            ctx.customer_id,
            selected,
            tuple(suppressed),
            active_ranker.name,
            active_ranker.version,
            features.get("feature_version", "retail-nbo-features-v1"),
            mode,
        )
        self.repository.save(decision)
        self.recommendations.put(ctx, decision)
        return decision
