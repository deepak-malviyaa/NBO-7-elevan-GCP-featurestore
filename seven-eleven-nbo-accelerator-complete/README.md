# Seven-Eleven-Style NBO Accelerator, Accelerator-First MVP

This repository focuses first on implementing the complete NBO accelerator components. Configuration-driven orchestration is intentionally deferred until the components work end to end.

## MVP flow

```text
Historical retail sources
-> BigQuery offline feature histories
-> point-in-time customer-offer training table
-> y_offer_redeemed_7d
-> LightGBM + XGBoost challengers
-> evaluation and champion selection
-> Vertex AI Model Registry + Endpoint
-> candidate generation
-> Bigtable online features
-> ranking and NBO decision engine
-> recommendation store
-> FastAPI on Cloud Run
-> grocery shopper UI
-> interaction and redemption feedback
```

## Models

- LightGBM binary classifier
- XGBoost binary classifier
- Same point-in-time table, features, chronological split, sample weights and evaluation records
- Both models can be registered; only the approved champion is deployed

## Target

`y_offer_redeemed_7d = 1` only when a specific exposed offer is redeemed within seven days of exposure.

## Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev,models,gcp,api]'
pytest -q
nbo generate --config configs/mvp.yaml --output .generated
```

Follow `docs/BUILD_ORDER.md` one accelerator at a time.
