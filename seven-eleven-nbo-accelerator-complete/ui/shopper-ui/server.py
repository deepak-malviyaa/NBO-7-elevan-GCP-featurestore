from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse
import requests
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from google.auth.transport.requests import Request
from google.oauth2 import id_token

API_URL = os.environ.get("DECISION_API_URL", "http://127.0.0.1:8090").rstrip("/")
app = FastAPI(title="7-Eleven Shopper WebUI BFF")


def _hdrs() -> dict:
    h = {"Content-Type": "application/json"}
    if API_URL.startswith("https://"):
        aud = f"{urlparse(API_URL).scheme}://{urlparse(API_URL).netloc}"
        h["Authorization"] = f"Bearer {id_token.fetch_id_token(Request(), aud)}"
    return h


@app.get("/api/bootstrap")
def bootstrap():
    try:
        r = requests.get(f"{API_URL}/bootstrap", headers=_hdrs(), timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/decide")
def decide(payload: dict):
    try:
        r = requests.post(f"{API_URL}/decide", headers=_hdrs(), json=payload, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/events")
def events(payload: dict):
    try:
        r = requests.post(f"{API_URL}/events", headers=_hdrs(), json=payload, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


dist_dir = Path(__file__).parent / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="static")
