from __future__ import annotations


def select_champion(
    results: list,
    baseline_pr_auc: float,
    gates: dict,
    baseline_ndcg5: float = 0.0,
    current_champion_brier: float | None = None,
    baseline_segments: dict | None = None,
) -> tuple[object, dict]:
    """Evaluate all promotion gates and return (champion_result, evidence_report)."""
    min_pr_lift = float(gates.get("minimum_pr_auc_improvement", 0.05))
    min_ndcg_lift = float(gates.get("minimum_ndcg5_improvement", 0.03))
    min_cov = float(gates.get("minimum_offer_coverage", 0.50))
    max_ece = float(gates.get("maximum_calibration_error", 0.10))
    max_seg_decline = float(gates.get("maximum_segment_decline", 0.10))

    evaluations = []
    eligible = []

    for r in results:
        m = r.metrics["validation"]
        pr_lift = m["pr_auc"] - baseline_pr_auc
        ndcg_lift = m.get("ndcg_at_5", 0.0) - baseline_ndcg5
        cov = m.get("offer_coverage", 1.0)
        ece = m.get("calibration_error", 0.0)
        brier = m["brier"]

        seg_ok = True
        worst_decline = 0.0
        if baseline_segments and "segments" in m:
            for col, base_slices in baseline_segments.items():
                mod_slices = m["segments"].get(col, {})
                for k, base_val in base_slices.items():
                    if k in mod_slices:
                        decline = base_val - mod_slices[k]
                        worst_decline = max(worst_decline, decline)
                        if decline > max_seg_decline:
                            seg_ok = False

        checks = {
            "pr_auc_gate": pr_lift >= min_pr_lift,
            "ndcg5_gate": (ndcg_lift >= min_ndcg_lift) if baseline_ndcg5 > 0 else True,
            "brier_gate": True if current_champion_brier is None else (brier <= current_champion_brier),
            "coverage_gate": cov >= min_cov,
            "calibration_gate": ece <= max_ece,
            "segment_gate": seg_ok,
        }
        passed = all(checks.values())
        evaluations.append({
            "model_name": r.name,
            "passed": passed,
            "checks": checks,
            "pr_auc": m["pr_auc"],
            "ndcg_at_5": m.get("ndcg_at_5", 0.0),
            "brier": brier,
            "calibration_error": ece,
            "offer_coverage": cov,
            "worst_segment_decline": round(worst_decline, 4),
        })
        if passed:
            eligible.append(r)

    if not eligible:
        raise ValueError(f"No model passed promotion gates: {evaluations}")

    winner = sorted(
        eligible,
        key=lambda x: (
            x.metrics["validation"].get("ndcg_at_5", 0.0),
            x.metrics["validation"]["pr_auc"],
            -x.metrics["validation"]["brier"],
        ),
        reverse=True,
    )[0]

    evidence = {
        "champion_model": winner.name,
        "approval_status": "CHAMPION",
        "baseline_pr_auc": baseline_pr_auc,
        "baseline_ndcg5": baseline_ndcg5,
        "gates": gates,
        "candidates": evaluations,
    }
    return winner, evidence
