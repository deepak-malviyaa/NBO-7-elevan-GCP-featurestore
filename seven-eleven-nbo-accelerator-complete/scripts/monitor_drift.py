"""Feature Freshness & PSI Drift Monitor comparing reference training features vs recent slice."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from nbo.training.common import FEATURES


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    quantiles = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    if len(quantiles) < 3:
        return 0.0
    e_pct = np.histogram(expected, bins=quantiles)[0] / max(1, len(expected))
    a_pct = np.histogram(actual, bins=quantiles)[0] / max(1, len(actual))
    e_pct = np.clip(e_pct, 1e-4, None)
    a_pct = np.clip(a_pct, 1e-4, None)
    return round(float(np.sum((a_pct - e_pct) * np.log(a_pct / e_pct))), 4)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=".generated/point_in_time_training_set.parquet")
    args = ap.parse_args()
    df = pd.read_parquet(Path(args.input)).sort_values("exposed_at")
    split = int(len(df) * 0.8)
    ref, cur = df.iloc[:split], df.iloc[split:]
    report = {col: psi(ref[col].to_numpy(dtype=float), cur[col].to_numpy(dtype=float)) for col in FEATURES}
    alerts = {k: v for k, v in report.items() if v >= 0.20}
    print(json.dumps({"psi_by_feature": report, "drift_alerts": alerts}, indent=2))


if __name__ == "__main__":
    main()
