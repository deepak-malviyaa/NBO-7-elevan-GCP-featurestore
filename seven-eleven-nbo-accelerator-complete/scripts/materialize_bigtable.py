"""Materialize latest approved offline features (profile + category affinity) -> Cloud Bigtable."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from google.cloud import bigquery, bigtable

PROJECT_ID = os.environ["PROJECT_ID"]
DATASET = os.environ.get("BQ_DATASET", "nbo_7eleven_mvp")
LOCATION = os.environ.get("BQ_LOCATION", "asia-south1")
BT_INST = os.environ.get("BIGTABLE_INSTANCE", "nbo-7eleven-mvp")


def main() -> None:
    bq = bigquery.Client(project=PROJECT_ID, location=LOCATION)
    bt = bigtable.Client(project=PROJECT_ID, admin=False).instance(BT_INST)
    cust_tbl = bt.table("customer-features")

    # Fetch latest category affinities per customer
    aff_sql = f"""
      SELECT customer_id, category, category_affinity_30d, category_purchase_count_30d
      FROM `{PROJECT_ID}.{DATASET}.customer_category_feature_history`
      QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id, category ORDER BY feature_timestamp DESC) = 1
    """
    aff_by_cust: dict[str, list[tuple[str, float, int]]] = {}
    for r in bq.query(aff_sql).result():
        aff_by_cust.setdefault(r["customer_id"], []).append(
            (str(r["category"]), float(r["category_affinity_30d"] or 0.0), int(r["category_purchase_count_30d"] or 0))
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    prof_sql = f"""
      SELECT c.customer_id, c.marketing_consent, c.loyalty_tier,
             h.visit_count_30d, h.average_basket_value_30d, h.days_since_last_visit, h.promotion_response_rate_90d
      FROM `{PROJECT_ID}.{DATASET}.customers` c
      LEFT JOIN (
        SELECT * FROM `{PROJECT_ID}.{DATASET}.customer_feature_history`
        QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY feature_timestamp DESC) = 1
      ) h USING (customer_id)
    """
    batch, total = [], 0
    for r in bq.query(prof_sql).result():
        cid = r["customer_id"]
        row = cust_tbl.direct_row(f"customer#{cid}".encode())
        for col in (
            "marketing_consent", "loyalty_tier", "visit_count_30d",
            "average_basket_value_30d", "days_since_last_visit", "promotion_response_rate_90d",
        ):
            if r[col] is not None:
                row.set_cell("profile", col.encode(), str(r[col]).encode())
        for cat, aff_val, cnt_val in aff_by_cust.get(cid, []):
            row.set_cell("affinity", cat.encode(), f"{aff_val:.4f}".encode())
            row.set_cell("affinity", f"{cat}_count".encode(), str(cnt_val).encode())
        row.set_cell("meta", b"materialized_at", now_iso.encode())
        row.set_cell("meta", b"feature_version", b"retail-nbo-features-v1")
        batch.append(row)
        total += 1
        if len(batch) >= 250:
            cust_tbl.mutate_rows(batch)
            batch.clear()
    if batch:
        cust_tbl.mutate_rows(batch)
    print(f"MATERIALIZED_BIGTABLE_OK: {total:,} customers (profile + affinity) synced to {BT_INST}")


if __name__ == "__main__":
    main()
