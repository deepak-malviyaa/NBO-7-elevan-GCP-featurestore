from __future__ import annotations

from datetime import datetime, timezone
from google.cloud import bigquery


class BigQueryFeedbackLogger:
    def __init__(self, project: str, dataset: str, location: str = "asia-south1"):
        self.client = bigquery.Client(project=project, location=location)
        self.table_id = f"{project}.{dataset}.feedback_events"
        self.decision_table_id = f"{project}.{dataset}.decision_log"

    def ensure_tables(self) -> None:
        self.client.query(f"""
            CREATE TABLE IF NOT EXISTS `{self.table_id}` (
              event_id STRING, event_version STRING, event_type STRING,
              event_time TIMESTAMP, received_at TIMESTAMP,
              customer_id STRING, session_id STRING, store_id STRING,
              product_id STRING, offer_id STRING, category STRING,
              quantity INT64, unit_price FLOAT64
            )
        """).result()

    def log_event(self, payload: dict) -> None:
        row = {
            **payload,
            "event_time": payload["event_time"].isoformat() if hasattr(payload["event_time"], "isoformat") else str(payload["event_time"]),
            "received_at": datetime.now(timezone.utc).isoformat(),
        }
        self.client.insert_rows_json(self.table_id, [row])
