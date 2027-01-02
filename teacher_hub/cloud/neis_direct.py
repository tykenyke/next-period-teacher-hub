"""Streamlit server only. Reach the same verified NEIS origin on a resolver failure."""
from http.client import HTTPException, HTTPSConnection
from ipaddress import IPv4Address
import json
from pathlib import Path
import socket
import ssl
from threading import Lock
from time import monotonic
from urllib.request import build_opener, HTTPRedirectHandler

import neis

HOST = "open.neis.go.kr"
ADDRESS = json.loads(Path(__file__).with_name("neis_origin.json").read_text(encoding="utf8"))["ipv4"]
_LOCK = Lock()
_verified_until = 0.0
_LIMIT = 16 * 1024 * 1024


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_primary(url, timeout):
    """Retain normal DNS and TLS for the first attempt. Reject all redirects."""
    return build_opener(_NoRedirect).open(url, timeout=timeout)


def _connect(address):
    if address != ADDRESS or not IPv4Address(address).is_global:
        raise neis.NeisError("endpoint")
    context = ssl.create_default_context()
    conn = HTTPSConnection(HOST, 443, timeout=5, context=context)
    raw = socket.create_connection((address, 443), timeout=5)
    try:
        conn.sock = context.wrap_socket(raw, server_hostname=HOST)
    except BaseException:
        raw.close()
        raise
    return conn


def _request(conn, path):
    # HTTPSConnection never follows redirects. No URL, response or key is logged.
    conn.request("GET", path, headers={"Host": HOST, "Connection": "close", "User-Agent": "NextPeriod/1.0"})
    with conn.getresponse() as response:
        if response.status == 429:
            raise neis.NeisError("busy")
        if response.status != 200:
            raise neis.NeisError("upstream" if 500 <= response.status < 600 else "api")
        if response.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise neis.NeisError("format")
        body = response.read(_LIMIT + 1)
        if len(body) > _LIMIT:
            raise neis.NeisError("range")
        doc = json.loads(body)
        if not isinstance(doc, dict):
            raise neis.NeisError("format")
        return doc


def _probe(conn):
    doc = _request(conn, "/hub/schoolInfo?Type=json&pIndex=1&pSize=10")
    blocks = doc.get("schoolInfo", [])
    if not isinstance(blocks, list) or not all(isinstance(part, dict) for part in blocks):
        raise neis.NeisError("format")
    head = next((part["head"] for part in blocks if "head" in part), [])
    rows = next((part["row"] for part in blocks if "row" in part), [])
    if (not isinstance(head, list) or not any(isinstance(h, dict) and isinstance(h.get("RESULT"), dict)
                                              and h["RESULT"].get("CODE") == "INFO-000" for h in head)
            or not isinstance(rows, list) or not 1 <= len(rows) <= 10
            or not all(isinstance(row, dict) and row.get("ATPT_OFCDC_SC_CODE") and row.get("SD_SCHUL_CODE")
                       and row.get("SCHUL_NM") for row in rows)):
        raise neis.NeisError("mismatch")


def open_json(name, query):
    """Cache only successful keyless origin checks. Each API request verifies TLS afresh."""
    global _verified_until
    if name not in neis.ENDPOINTS or not isinstance(query, str) or any(ch in query for ch in "\r\n#"):
        raise neis.NeisError("endpoint")
    try:
        with _LOCK:
            if monotonic() >= _verified_until:
                check = _connect(ADDRESS)
                try:
                    _probe(check)
                finally:
                    check.close()
                _verified_until = monotonic() + 600
        conn = _connect(ADDRESS)
        try:
            return _request(conn, "/hub/" + name + "?" + query)
        finally:
            conn.close()
    except (OSError, HTTPException) as exc:
        raise neis.NeisError(neis.NetworkStatus(exc)) from None
    except (ValueError, TypeError, RecursionError):
        raise neis.NeisError("format") from None
