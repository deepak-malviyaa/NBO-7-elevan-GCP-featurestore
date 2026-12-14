from datetime import datetime, timezone
from google.cloud import bigtable


class BigtableFeatureProvider:
    def __init__(self, project: str, instance: str, table: str):
        self.table = bigtable.Client(project=project, admin=False).instance(instance).table(table)

    def read(self, row_key: str) -> dict[str, str]:
        row = self.table.read_row(row_key.encode())
        if row is None:
            return {}
        return {
            f"{family}:{col.decode()}": cells[0].value.decode()
            for family, cols in row.cells.items()
            for col, cells in cols.items()
        }


class BigtableRecommendationStore:
    def __init__(self, provider: BigtableFeatureProvider):
        self.table = provider.table

    def put(self, ctx, decision) -> None:
        row = self.table.direct_row(f"customer#{ctx.customer_id}".encode())
        for i, x in enumerate(decision.selected, 1):
            row.set_cell("recommendation", f"offer_{i}".encode(), x.offer_id.encode())
            row.set_cell("recommendation", f"score_{i}".encode(), str(x.score).encode())
        row.set_cell("meta", b"request_id", decision.request_id.encode())
        row.set_cell("meta", b"session_id", ctx.session_id.encode())
        row.set_cell("meta", b"model_name", decision.model_name.encode())
        row.set_cell("meta", b"model_version", decision.model_version.encode())
        row.set_cell("meta", b"feature_version", decision.feature_version.encode())
        row.set_cell("meta", b"mode", decision.mode.encode())
        row.set_cell("meta", b"decision_timestamp", datetime.now(timezone.utc).isoformat().encode())
        row.commit()
