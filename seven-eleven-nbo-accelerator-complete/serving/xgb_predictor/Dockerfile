FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn[standard]==0.32.1 xgboost-cpu>=2.1.0 numpy>=2.0.0 google-cloud-storage>=2.18.0
COPY serving/xgb_predictor/app.py .
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${AIP_HTTP_PORT:-8080}"]
