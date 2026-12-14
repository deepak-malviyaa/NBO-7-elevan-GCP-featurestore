from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import ndcg_score


def ranking_metrics(
    df: pd.DataFrame,
    probability: str = "probability",
    group: str = "customer_id",
    label: str = "y_offer_redeemed_7d",
    k: int = 5,
) -> dict[str, float]:
    ndcgs, prec1, rec5 = [], [], []
    for _, g in df.groupby(group):
        if len(g) < 2:
            continue
        y = g[label].to_numpy()
        p = g[probability].to_numpy()
        if y.sum() > 0:
            ndcgs.append(float(ndcg_score([y], [p], k=min(k, len(g)))))
            order = np.argsort(-p)
            prec1.append(float(y[order[0]]))
            rec5.append(float(y[order[: min(k, len(g))]].sum() / y.sum()))
        else:
            prec1.append(0.0)
    return {
        "ndcg_at_5": round(float(np.mean(ndcgs)) if ndcgs else 0.0, 4),
        "precision_at_1": round(float(np.mean(prec1)) if prec1 else 0.0, 4),
        "recall_at_5": round(float(np.mean(rec5)) if rec5 else 0.0, 4),
        "top_1_accuracy": round(float(np.mean(prec1)) if prec1 else 0.0, 4),
    }


def offer_coverage(df: pd.DataFrame, probability: str = "probability", k: int = 3) -> float:
    total_offers = max(1, int(df["offer_id"].nunique()))
    top_offers = set()
    for _, g in df.groupby("customer_id"):
        top_offers.update(g.sort_values(probability, ascending=False).head(k)["offer_id"].tolist())
    return round(len(top_offers) / total_offers, 4)


def segment_metrics(
    df: pd.DataFrame,
    probability: str = "probability",
    label: str = "y_offer_redeemed_7d",
    slice_cols: tuple[str, ...] = ("cold_customer", "loyalty_tier", "category", "store_id"),
) -> dict[str, dict[str, float]]:
    from sklearn.metrics import average_precision_score

    out: dict[str, dict[str, float]] = {}
    for col in slice_cols:
        if col not in df.columns:
            continue
        col_res = {}
        for val, g in df.groupby(col):
            if len(g) < 20 or g[label].nunique() < 2:
                continue
            col_res[str(val)] = round(float(average_precision_score(g[label], g[probability])), 4)
        out[col] = col_res
    return out
