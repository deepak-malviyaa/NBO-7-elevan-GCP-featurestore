from google.cloud import aiplatform
from nbo.features.contracts import align_feature_row


class VertexEndpointRanker:
    def __init__(self, project: str, region: str, endpoint_id: str, name: str = "champion", version: str = "1.0.0"):
        aiplatform.init(project=project, location=region)
        self.endpoint = aiplatform.Endpoint(endpoint_id)
        self.name = name
        self.version = version

    def score(self, rows: list[dict]) -> list[float]:
        instances = [r.get("feature_vector") or align_feature_row(r) for r in rows]
        preds = self.endpoint.predict(instances=instances).predictions
        return [float(x["score"] if isinstance(x, dict) else x) for x in preds]
