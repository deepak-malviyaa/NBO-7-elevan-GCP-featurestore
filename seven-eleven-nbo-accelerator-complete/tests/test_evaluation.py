from nbo.evaluation.champion import select_champion
from nbo.training.trainers import Result


def test_champion_gates():
    r1 = Result("lightgbm", None, {"validation": {"pr_auc": 0.41, "ndcg_at_5": 0.78, "brier": 0.08, "calibration_error": 0.03, "offer_coverage": 0.7}})
    r2 = Result("xgboost", None, {"validation": {"pr_auc": 0.43, "ndcg_at_5": 0.77, "brier": 0.09, "calibration_error": 0.04, "offer_coverage": 0.7}})
    gates = {
        "minimum_pr_auc_improvement": 0.05,
        "minimum_ndcg5_improvement": 0.03,
        "minimum_offer_coverage": 0.50,
        "maximum_calibration_error": 0.10,
    }
    winner, evidence = select_champion([r1, r2], baseline_pr_auc=0.20, gates=gates, baseline_ndcg5=0.60)
    assert winner.name == "lightgbm"
    assert evidence["approval_status"] == "CHAMPION"
