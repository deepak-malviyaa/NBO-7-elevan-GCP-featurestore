FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml .
COPY src ./src
COPY configs ./configs
COPY metadata ./metadata
RUN pip install --no-cache-dir ".[all]"
CMD ["sh", "-c", "uvicorn nbo.api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
