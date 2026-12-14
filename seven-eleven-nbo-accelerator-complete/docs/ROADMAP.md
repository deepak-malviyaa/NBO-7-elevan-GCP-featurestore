# Roadmap
1. Generate and validate synthetic retail data.
2. Load masters, transactions, exposures and outcomes into BigQuery.
3. Build weekly versioned offline feature histories.
4. Create point-in-time `y_offer_redeemed_7d` training data and leakage tests.
5. Train popularity/category baselines, LightGBM and XGBoost.
6. Evaluate PR-AUC, ROC-AUC, log loss, Brier, calibration, NDCG@5, segment performance and coverage.
7. Select champion through promotion gates; register both challengers.
8. Materialize approved latest features to Bigtable.
9. Implement candidate generation and deterministic guardrails.
10. Deploy champion to Vertex AI and FastAPI to Cloud Run.
11. Connect shopper UI and recommendation store.
12. Add Pub/Sub/Dataflow, feedback reconciliation, freshness, drift and retraining.
