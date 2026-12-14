# Build order

## Milestone 1: Offline ML path
1. Generate historical customers, stores, products, offers, transactions, inventory, exposures and outcomes.
2. Load sources into BigQuery.
3. Build customer, customer-category, offer, customer-offer and store-product feature histories.
4. Construct `y_offer_redeemed_7d`.
5. Create the point-in-time training table with `feature_timestamp <= exposed_at`.
6. Train popularity, category-affinity and campaign-priority baselines.
7. Train LightGBM and XGBoost on identical data.
8. Evaluate classification, ranking, calibration, coverage and segment metrics.
9. Select an approved champion and produce machine-readable evidence.

## Milestone 2: Registry and serving
10. Register both challengers in Vertex AI Model Registry.
11. Build framework-specific prediction containers.
12. Deploy only the champion to a Vertex AI Endpoint.
13. Run health, contract, latency and numerical smoke tests.

## Milestone 3: Online decisioning
14. Generate 5-20 eligible candidates using affinity, association, campaign and eligibility logic.
15. Materialize approved latest features to Bigtable.
16. Retrieve live customer, offer, customer-offer, inventory and session features.
17. Apply consent, validity, frequency, inventory, margin and basket rules.
18. Score candidates, rank by redemption probability and return Top-1 or Top-K.
19. Store recommendation evidence.

## Milestone 4: Application and feedback
20. Wire FastAPI decision, event, feedback and recommendation routes.
21. Deploy FastAPI to Cloud Run.
22. Connect the existing grocery shopper WebUI.
23. Log impressions, clicks, dismissals, saves, redemptions and purchases.
24. Reconcile outcomes for the next training cycle.

## Milestone 5: Operations
25. Add scheduling, feature freshness, drift, endpoint, API and business monitoring.
26. Add Pub/Sub/Dataflow for real-time events when the synchronous MVP is stable.
27. Only then add YAML-driven orchestration and Vertex AI Pipelines.
