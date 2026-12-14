# Architecture

Historical POS/customer/product/offer data -> BigQuery raw/curated -> versioned offline feature histories -> point-in-time training -> LightGBM and XGBoost -> evaluation/champion selection -> Vertex AI Model Registry/Endpoint.

At login: candidate provider -> Bigtable online customer/session/offer features -> hard eligibility rules -> champion model scoring -> ranking -> decision -> Bigtable recommendation store -> FastAPI/UI. Feedback events are logged to BigQuery and later transported by Pub/Sub/Dataflow.

The application depends on ports, not GCP clients. New providers, rankers, rules and event transports are additive.
