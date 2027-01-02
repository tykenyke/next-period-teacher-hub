"""Read one public NEIS page via the existing live relay. No credentials or user text."""
from datetime import datetime, timezone
from http.client import HTTPSConnection
import json
import re
from urllib.parse import urlencode

import neis


_HOST = "next-period-teacher-hub.deep-spool-1861.chatgpt.site"
_KINDS = {"초등학교", "중학교", "고등학교", "방송통신중학교", "방송통신고등학교"}
_DATES = {"SchoolSchedule": ("AA", "AA_YMD"), "mealServiceDietInfo": ("MLSV", "MLSV_YMD"),
          **{name: ("TI", "ALL_TI_YMD") for name in neis.TIMETABLE.values()}}
_LIMIT = 4 * 1024 * 1024


def _valid(name, q, page):
    if type(page) is not int or not 1 <= page <= 40 or type(name) is not str:
        return False
    if type(q) is not dict or not all(type(k) is str and type(v) is str for k, v in q.items()):
        return False
    if name == "schoolInfo":
        return page <= 10 and set(q) == {"SCHUL_KND_SC_NM"} and q["SCHUL_KND_SC_NM"] in _KINDS
    if not (re.fullmatch("[BCDEFGHIJKMNPQRST]10", q.get("ATPT_OFCDC_SC_CODE", ""))
            and re.fullmatch("[A-Za-z0-9]{7}", q.get("SD_SCHUL_CODE", ""))):
        return False
    keys = {"ATPT_OFCDC_SC_CODE", "SD_SCHUL_CODE"}
    if name == "classInfo" or name in neis.TIMETABLE.values():
        keys.add("GRADE")
        if not re.fullmatch("[1-6]", q.get("GRADE", "")):
            return False
    if name == "classInfo":
        return set(q) == keys | {"AY"} and bool(re.fullmatch("(19|20|21)[0-9]{2}", q["AY"]))
    if name not in _DATES:
        return False
    prefix, _ = _DATES[name]
    first, last = prefix + "_FROM_YMD", prefix + "_TO_YMD"
    if set(q) != keys | {first, last}:
        return False
    if not all(re.fullmatch("(19|20|21)[0-9]{6}", q[k]) for k in (first, last)):
        return False
    try:
        start, end = (datetime.strptime(q[k], "%Y%m%d") for k in (first, last))
    except ValueError:
        return False
    return 0 <= (end - start).days <= 30


def _decode(response, name, params, page):
    if response.status != 200:
        raise neis.NeisError("busy" if response.status == 429 else "upstream")
    headers = response.headers
    directives = {s.strip().lower() for s in headers.get("Cache-Control", "").split(",")}
    if (headers.get("X-NEIS-Source") != "live" or "no-store" not in directives
            or headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json"):
        raise neis.NeisError("format")
    stamp = headers.get("X-NEIS-Fetched", "")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", stamp):
        raise neis.NeisError("format")
    fetched = datetime.fromisoformat(stamp[:-1] + "+00:00")
    # Allow modest clock skew, but never accept an archived response.
    if not -30 <= (datetime.now(timezone.utc) - fetched).total_seconds() <= 90:
        raise neis.NeisError("format")
    body = response.read(_LIMIT + 1)
    if len(body) > _LIMIT:
        raise neis.NeisError("range")
    data = json.loads(body)
    if not isinstance(data, dict) or set(data) != {"total", "rows"}:
        raise neis.NeisError("format")
    total, rows = data["total"], data["rows"]
    if type(total) is not int or not 0 <= total <= 40000 or not isinstance(rows, list):
        raise neis.NeisError("format")
    remaining = total - (page - 1) * 1000
    if (page > 1 and remaining <= 0) or len(rows) != min(1000, remaining):
        raise neis.NeisError("partial")
    for row in rows:
        if not isinstance(row, dict) or any(isinstance(v, (dict, list)) for v in row.values()):
            raise neis.NeisError("format")
        for key in ("ATPT_OFCDC_SC_CODE", "SD_SCHUL_CODE", "SCHUL_KND_SC_NM", "GRADE", "AY"):
            if key in params and str(row.get(key)) != params[key]:
                raise neis.NeisError("mismatch")
        if name in _DATES:
            prefix, column = _DATES[name]
            day = str(row.get(column))
            if not (re.fullmatch("[0-9]{8}", day)
                    and params[prefix + "_FROM_YMD"] <= day <= params[prefix + "_TO_YMD"]):
                raise neis.NeisError("mismatch")
            datetime.strptime(day, "%Y%m%d")
    return total, rows


def read_page(name, params, page):
    """Accept only fixed public fields. HTTPSConnection does not follow redirects."""
    try:
        if type(params) is not dict:
            raise neis.NeisError("endpoint")
        fields = params.copy()
        if not _valid(name, fields, page):
            raise neis.NeisError("endpoint")
        path = "/api/neis/" + name + "?" + urlencode({**fields, "page": page})
        conn = HTTPSConnection(_HOST, timeout=27)
        try:
            conn.request("GET", path)
            with conn.getresponse() as response:
                return _decode(response, name, fields, page)
        finally:
            conn.close()
    except neis.NeisError:
        raise
    except (ValueError, TypeError, RecursionError):
        raise neis.NeisError("format") from None
    except Exception:
        raise neis.NeisError("network") from None
