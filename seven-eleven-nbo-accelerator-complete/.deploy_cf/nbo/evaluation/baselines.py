from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from .ranking import ranking_metrics


def prevalence_baseline(y) -> dict:
    y_arr = np.asarray(y)
    p = np.full(len(y_arr), float(np.mean(y_arr)))
    return {
        "name": "prevalence",
        "pr_auc": float(average_precision_score(y_arr, p)),
        "brier": float(brier_score_loss(y_arr, p)),
    }


def popularity_baseline(train_df: pd.DataFrame, eval_df: pd.DataFrame, label: str = "y_offer_redeemed_7d") -> dict:
    rates = train_df.groupby("offer_id")[label].mean().to_dict()
    default_p = float(train_df[label].mean())
    p = eval_df["offer_id"].map(rates).fillna(default_p).to_numpy(dtype=float)
    y = eval_df[label].to_numpy()
    tmp = eval_df[["customer_id", label]].copy()
    tmp["probability"] = p
    rk = ranking_metrics(tmp, label=label)
    return {
        "name": "popularity",
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else 0.5,
        "brier": float(brier_score_loss(y, p)),
        **rk,
    }


def category_affinity_baseline(eval_df: pd.DataFrame, label: str = "y_offer_redeemed_7d") -> dict:
    p = eval_df["category_affinity_30d"].fillna(0.0).clip(0.0, 1.0).to_numpy(dtype=float)
    y = eval_df[label].to_numpy()
    tmp = eval_df[["customer_id", label]].copy()
    tmp["probability"] = p
    rk = ranking_metrics(tmp, label=label)
    return {
        "name": "category_affinity",
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else 0.5,
        "brier": float(brier_score_loss(y, p)),
        **rk,
    }


def campaign_priority_baseline(eval_df: pd.DataFrame, label: str = "y_offer_redeemed_7d") -> dict:
    mx = max(1.0, float(eval_df["campaign_priority"].max()))
    p = (eval_df["campaign_priority"].fillna(1.0) / mx).clip(0.0, 1.0).to_numpy(dtype=float)
    y = eval_df[label].to_numpy()
    tmp = eval_df[["customer_id", label]].copy()
    tmp["probability"] = p
    rk = ranking_metrics(tmp, label=label)
    return {
        "name": "campaign_priority",
        "pr_auc": float(average_precision_score(y, p)),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else 0.5,
        "brier": float(brier_score_loss(y, p)),
        **rk,
    }
