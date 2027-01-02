"""Server-to-server client for the same project's public draft service."""
from http.client import HTTPSConnection
import json
from threading import Lock
from time import monotonic

import language

HOST = "next-period-teacher-hub.deep-spool-1861.chatgpt.site"
ORIGIN = "https://next-period-teacher.streamlit.app"
MODEL = "gpt-6.3-astra"
_lock = Lock()
_ready = False
_until = 0.0


def _request(body=None):
    # Fixed routes only. No session, proxy, credentials, redirects or automatic retries.
    headers = {"X-Teacher-Client": "streamlit", "Origin": ORIGIN, "Accept": "application/json"}
    probe = body is None
    if not probe:
        headers["Content-Type"] = "application/json"
    client = HTTPSConnection(HOST, timeout=4 if probe else 100)
    try:
        if probe:
            client.request("GET", "/api/info", headers=headers)
        else:
            client.request("POST", "/api/draft", body=body, headers=headers)
        with client.getresponse() as response:
            if response.status != 200:
                raise language.Unavailable({400: "input", 413: "input", 429: "quota"}.get(response.status, "unavailable"))
            if response.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise language.Unavailable("error")
            limit = 4096 if probe else 1024 * 1024
            raw = response.read(limit + 1)
            if len(raw) > limit:
                raise language.Unavailable("error")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise language.Unavailable("error")
            return data
    finally:
        client.close()


def ready():
    """Only the readiness bit is shared, never draft inputs or responses."""
    global _ready, _until
    with _lock:
        if monotonic() >= _until:
            try:
                data = _request()
                _ready = data.get("ai") == "ready" and data.get("model") == MODEL
            except Exception:
                _ready = False
            _until = monotonic() + (30 if _ready else 10)
        return _ready


def generate(service, level, context):
    payload = {"service": service, "level": level, "context": context}
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    if len(body) > 128000:
        raise language.Unavailable("input")
    result = _request(body)
    if set(result) != {"text"} or not isinstance(result["text"], str):
        raise language.Unavailable("error")
    return language.SCHEMAS[service].model_validate_json(result["text"], strict=True)
