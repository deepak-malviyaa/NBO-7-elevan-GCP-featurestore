from __future__ import annotations

import argparse
import json
from pathlib import Path
import joblib
import pandas as pd
import yaml
from nbo.data.generator import generate
from nbo.training.common import FEATURES, chronological_split
from nbo.training.trainers import Result, metrics, save, train_lightgbm, train_xgboost
from nbo.evaluation.baselines import (
    campaign_priority_baseline,
    category_affinity_baseline,
    popularity_baseline,
    prevalence_baseline,
)
from nbo.evaluation.calibration import expected_calibration_error
from nbo.evaluation.champion import select_champion
from nbo.evaluation.ranking import offer_coverage, ranking_metrics, segment_metrics


def _load_training_df(input_dir: str) -> pd.DataFrame:
    p = Path(input_dir)
    pit = p / "point_in_time_training_set.parquet"
    return pd.read_parquet(pit if pit.exists() else p / "training_set.parquet")


def _evaluate_model_full(name: str, model, tr: pd.DataFrame, va: pd.DataFrame, te: pd.DataFrame) -> Result:
    m_va = metrics(model, va)
    p_va = model.predict_proba(va[FEATURES])[:, 1]
    va_tmp = va.copy()
    va_tmp["probability"] = p_va
    m_va["calibration_error"] = round(expected_calibration_error(va["y_offer_redeemed_7d"].to_numpy(), p_va), 4)
    m_va.update(ranking_metrics(va_tmp))
    m_va["offer_coverage"] = offer_coverage(va_tmp)
    m_va["segments"] = segment_metrics(va_tmp)

    m_te = metrics(model, te)
    p_te = model.predict_proba(te[FEATURES])[:, 1]
    te_tmp = te.copy()
    te_tmp["probability"] = p_te
    m_te["calibration_error"] = round(expected_calibration_error(te["y_offer_redeemed_7d"].to_numpy(), p_te), 4)
    m_te.update(ranking_metrics(te_tmp))
    m_te["offer_coverage"] = offer_coverage(te_tmp)
    return Result(name, model, {"validation": m_va, "test": m_te})


def main() -> None:
    p = argparse.ArgumentParser(prog="nbo")
    s = p.add_subparsers(dest="cmd", required=True)

    g = s.add_parser("generate")
    g.add_argument("--config", default="configs/mvp.yaml")
    g.add_argument("--output", default=".generated")

    lb = s.add_parser("load-bq")
    lb.add_argument("--project", required=True)
    lb.add_argument("--dataset", default="nbo_7eleven_mvp")
    lb.add_argument("--location", default="asia-south1")
    lb.add_argument("--input", default=".generated")

    t = s.add_parser("train")
    t.add_argument("--config", default="configs/mvp.yaml")
    t.add_argument("--input", default=".generated")
    t.add_argument("--output", default=".artifacts")

    e = s.add_parser("evaluate")
    e.add_argument("--config", default="configs/mvp.yaml")
    e.add_argument("--input", default=".generated")
    e.add_argument("--artifacts", default=".artifacts")
    e.add_argument("--output", default=".reports")

    a = p.parse_args()

    if a.cmd == "generate":
        print(json.dumps(generate(a.config, a.output), indent=2))

    elif a.cmd == "load-bq":
        from nbo.adapters.gcp.bigquery import BigQueryLoader
        BigQueryLoader(a.project, a.dataset, a.location).load_parquet_dir(a.input)
        print("LOAD_BQ_OK")

    elif a.cmd == "train":
        df = _load_training_df(a.input)
        tr, va, te = chronological_split(df)
        results = [train_lightgbm(df), train_xgboost(df)]
        enriched = []
        for r in results:
            full_r = _evaluate_model_full(r.name, r.model, tr, va, te)
            save(full_r, a.output)
            enriched.append(full_r)
        print(json.dumps({r.name: r.metrics for r in enriched}, indent=2))

    elif a.cmd == "evaluate":
        cfg = yaml.safe_load(Path(a.config).read_text())
        df = _load_training_df(a.input)
        tr, va, te = chronological_split(df)
        baselines = {
            "prevalence": prevalence_baseline(va["y_offer_redeemed_7d"]),
            "popularity": popularity_baseline(tr, va),
            "category_affinity": category_affinity_baseline(va),
            "campaign_priority": campaign_priority_baseline(va),
        }
        loaded = []
        for name in ("lightgbm", "xgboost"):
            m_path = Path(a.artifacts) / name / "model.joblib"
            if m_path.exists():
                loaded.append(_evaluate_model_full(name, joblib.load(m_path), tr, va, te))

        gates = cfg.get("promotion_gates", {})
        try:
            winner, evidence = select_champion(
                loaded,
                baseline_pr_auc=baselines["popularity"]["pr_auc"],
                gates=gates,
                baseline_ndcg5=baselines["category_affinity"]["ndcg_at_5"],
            )
            evidence["status"] = "APPROVED"
        except ValueError as exc:
            # Fallback report even if strict gates fail on noisy synthetic data
            best = max(loaded, key=lambda r: (r.metrics["validation"]["pr_auc"], -r.metrics["validation"]["brier"]))
            evidence = {
                "champion_model": best.name,
                "approval_status": "REJECTED_GATES",
                "reason": str(exc),
                "baselines": baselines,
                "candidates": {r.name: r.metrics for r in loaded},
            }
        else:
            evidence["baselines"] = baselines
            evidence["candidate_metrics"] = {r.name: r.metrics for r in loaded}

        out_dir = Path(a.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "champion_decision.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
