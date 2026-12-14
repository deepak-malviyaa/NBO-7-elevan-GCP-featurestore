from __future__ import annotations

import asyncio
import functions_framework
from nbo.api.main import app as fastapi_app


@functions_framework.http
def nbo_decision_fn(request):
    environ = request.environ
    body = request.get_data()
    headers = [
        (k.lower().encode("latin1"), v.encode("latin1"))
        for k, v in request.headers.items()
    ]
    path = environ.get("PATH_INFO") or "/"
    raw_uri = environ.get("RAW_URI") or path
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": environ.get("SERVER_PROTOCOL", "HTTP/1.1").split("/")[-1],
        "method": request.method,
        "scheme": environ.get("wsgi.url_scheme", "https"),
        "path": path,
        "raw_path": raw_uri.encode("latin1"),
        "query_string": environ.get("QUERY_STRING", "").encode("latin1"),
        "headers": headers,
        "server": (environ.get("SERVER_NAME", "localhost"), int(environ.get("SERVER_PORT", 8080))),
    }

    resp_status = 500
    resp_headers: list[tuple[str, str]] = []
    resp_chunks: list[bytes] = []
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal resp_status, resp_headers
        if message["type"] == "http.response.start":
            resp_status = message["status"]
            resp_headers = [
                (k.decode("latin1"), v.decode("latin1"))
                for k, v in message.get("headers", [])
            ]
        elif message["type"] == "http.response.body":
            resp_chunks.append(message.get("body", b""))

    asyncio.run(fastapi_app(scope, receive, send))
    return (b"".join(resp_chunks), resp_status, resp_headers)
