# Gemini validation prompt

Review this codebase as a senior GCP MLOps, feature-store and recommendation-system architect.

The repository is accelerator-first. Do not expect YAML-driven orchestration yet.

Validate:
1. Historical source schema and referential integrity.
2. Exact seven-day target attribution.
3. Point-in-time correctness and leakage prevention.
4. Offline feature group definitions and timestamps.
5. Fair parity between LightGBM and XGBoost.
6. Classification, ranking, calibration, coverage and segment evaluation.
7. Champion gates and champion-only serving.
8. Separation of candidate generation, model scoring and deterministic rules.
9. BigQuery, Bigtable, Vertex AI and Cloud Run boundaries.
10. Serving feature order, defaults, freshness and fallback behavior.
11. Feedback reconciliation and retraining readiness.
12. Security, IAM, cost, rollback, testing and monitoring gaps.

Return blocking issues, risk severity, file-level findings, exact patches and the ordered path to a working MVP. Clearly distinguish executable code from skeletons. Do not treat synthetic metrics as actual 7-Eleven performance.
