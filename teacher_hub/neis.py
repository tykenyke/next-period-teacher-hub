"""나이스 공개자료만 사용한다. 교직원 로그인, 학생, 성적, 출결은 접근하지 않는다."""
from __future__ import annotations

import calendar
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import Future
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "data" / "schools.json"
LEVELS = {"elementary": "초등학교", "middle": "중학교", "high": "고등학교"}
TIMETABLE = {"elementary": "elsTimetable", "middle": "misTimetable", "high": "hisTimetable"}
MAX_GRADE = {"elementary": 6, "middle": 3, "high": 3}
KST = timezone(timedelta(hours=9))
OFFICES = dict(zip("B C D E F G H I J K M N P Q R S T".split(),
                   "서울 부산 대구 인천 광주 대전 울산 세종 경기 강원 충북 충남 전북 전남 경북 경남 제주".split()))
OFFICES = {k + "10": v for k, v in OFFICES.items()}
FLAGS = ("ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN")
ALL_FLAGS = FLAGS + ("FR_GRADE_EVENT_YN", "FIV_GRADE_EVENT_YN", "SIX_GRADE_EVENT_YN")
ENDPOINTS = ("schoolInfo", "classInfo", "SchoolSchedule", *TIMETABLE.values(), "mealServiceDietInfo")


def sources_for(level="middle"):
    return ("classInfo", "SchoolSchedule", TIMETABLE[level])


def registry_file(level):
    if level not in LEVELS:
        raise ValueError("초등학교, 중학교, 고등학교 중에서 선택하세요.")
    return REGISTRY if level == "middle" else REGISTRY.with_name(f"{level}_schools.json")


LOCK = threading.RLock()
_CACHE = {}
_IN_FLIGHT = {}


def config():
    vals = {}
    for path in (ROOT.parent / ".env", ROOT / ".env"):
        if path.is_file():
            from dotenv import dotenv_values
            vals.update(dotenv_values(path, encoding="utf-8-sig", interpolate=False))
    return {k: str(os.getenv(k) or vals.get(k) or "").strip()
            for k in ("NEIS_API_KEY", "OPENAI_API_KEY", "OPENAI_MODEL")}


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


def academic(d: date) -> str:
    return str(d.year - (d.month < 3))


class NeisError(Exception):
    """인증키나 호출 URL이 오류 문구로 출력되지 않게 한다."""


def _page(name, params, page):
    if sys.platform == "emscripten":
        from js import publicSchoolPage
        try:
            reply = json.loads(publicSchoolPage(name, json.dumps(params), page))
            if "error" in reply:
                code = reply["error"]
                raise NeisError(code if code in ("busy","upstream","unavailable","network","format") else "api")
            return reply["total"], reply["rows"]
        except (ValueError, KeyError, TypeError):
            raise NeisError("network") from None
    key = config()["NEIS_API_KEY"]
    if not key:
        raise NeisError("no_key")
    if name not in ENDPOINTS:
        raise NeisError("endpoint")
    query = urlencode({**params, "KEY": key, "Type": "json", "pIndex": page, "pSize": 1000})
    for attempt in range(2):
        try:
            with urlopen("https://open.neis.go.kr/hub/" + name + "?" + query, timeout=12) as r:
                doc = json.load(r)
            break
        except HTTPError as exc:
            if exc.code == 429:
                raise NeisError("busy") from None
            if exc.code < 500 or attempt:
                raise NeisError("upstream" if exc.code >= 500 else "api") from None
            time.sleep(0.4)
        except (TimeoutError, OSError, ValueError):
            if attempt:
                raise NeisError("network") from None
            time.sleep(0.4)
    try:
        if "RESULT" in doc:
            code = doc["RESULT"]["CODE"]
            if code == "INFO-200":
                return 0, []
            if code == "ERROR-335":
                raise NeisError("busy")
            raise NeisError("api")
        pieces = doc[name]
        head = next(x["head"] for x in pieces if "head" in x)
        total = int(next(x["list_total_count"] for x in head if "list_total_count" in x))
        rows = next(x["row"] for x in pieces if "row" in x)
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise NeisError("format")
        return total, rows
    except (StopIteration, TypeError, KeyError, ValueError):
        raise NeisError("format") from None


def fetch(name, **params):
    total, rows = _page(name, params, 1)
    if total > 40000:
        raise NeisError("range")
    for index in range(2, (total + 999) // 1000 + 1):
        expected, page = _page(name, params, index)
        if total != expected:
            raise NeisError("partial")
        rows.extend(page)
    if total != len(rows):
        raise NeisError("partial")
    for key in ("SD_SCHUL_CODE", "ATPT_OFCDC_SC_CODE", "SCHUL_KND_SC_NM", "AY", "GRADE"):
        if key in params and any(str(r.get(key)) != str(params[key]) for r in rows):
            raise NeisError("mismatch")
    for prefix, column in (("AA", "AA_YMD"), ("TI", "ALL_TI_YMD"), ("MLSV", "MLSV_YMD")):
        if prefix + "_FROM_YMD" in params and any(
                not params[prefix + "_FROM_YMD"] <= str(r.get(column)) <= params[prefix + "_TO_YMD"]
                for r in rows):
            raise NeisError("mismatch")
    return rows


def refresh_registry(level="middle"):
    destination = registry_file(level)
    raw = fetch("schoolInfo", SCHUL_KND_SC_NM=LEVELS[level])
    distance = fetch("schoolInfo", SCHUL_KND_SC_NM="방송통신"+LEVELS[level]) if level in {"middle","high"} else []
    schools = []
    for r in raw + distance:
        office, code = r["ATPT_OFCDC_SC_CODE"], str(r["SD_SCHUL_CODE"] or "").strip()
        if office not in OFFICES or not re.fullmatch(r"[a-zA-Z0-9]{7}", code):
            continue
        schools.append(dict(id=office + "-" + code, office=office, code=code,
                            region=OFFICES.get(office, r["ATPT_OFCDC_SC_NM"]),
                            kind=r["SCHUL_KND_SC_NM"], name=r["SCHUL_NM"].strip(),
                            address=(r.get("ORG_RDNMA") or "").strip()))
    if len(set(x["id"] for x in schools)) != len(schools) or not set(OFFICES) <= {s["office"] for s in schools}:
        raise NeisError("partial")
    data = dict(level=level, fetched=now(), source="schoolInfo", raw=len(raw), distance=len(distance), schools=schools)
    with LOCK:
        destination.parent.mkdir(exist_ok=True)
        tmp = destination.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(destination)
        registry.cache_clear()
        school_index.cache_clear()
        _CACHE.clear()
    return data


@lru_cache(maxsize=4)
def registry(level="middle"):
    path = registry_file(level)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc["schools"], list) or doc.get("level", "middle") != level:
            raise ValueError
        return doc
    except (OSError, KeyError, TypeError, ValueError):
        return {"level": level, "fetched": None, "schools": []}


@lru_cache(maxsize=4)
def school_index(level="middle"):
    return {s["id"]: s for s in registry(level)["schools"]}


def checked_school(level, school_id, grade):
    if level not in LEVELS or not 1 <= grade <= MAX_GRADE[level]:
        raise ValueError("선택한 학교급에 맞는 학년을 입력하세요.")
    school = school_index(level).get(school_id)
    if not school:
        raise ValueError("학교급과 학교를 다시 선택하거나 직접 입력으로 전환하세요.")
    return school


def clean_class(v):
    return str(v or "").strip()


def department(row):
    return " ".join(str(row.get(k) or "").strip() for k in ("DDDEP_NM", "DGHT_CRSE_SC_NM")).strip()


def class_labeler(level, rows):
    """동일 반 번호가 여러 학과에 속할 때만 학과까지 붙여 식별한다."""
    groups = {}
    if level == "high":
        for row in rows:
            room = clean_class(row.get("CLASS_NM"))
            if room and row.get("DDDEP_NM"):
                groups.setdefault(room, set()).add(department(row))

    def label(row):
        name = clean_class(row.get("CLASS_NM"))
        if len(groups.get(name, ())) > 1:
            return f"{department(row)} {name}" if row.get("DDDEP_NM") else ""
        return name
    return label


def iso(v):
    return datetime.strptime(str(v), "%Y%m%d").date().isoformat()


def _call(name, query):
    try:
        rows = fetch(name, **query)
        return rows, "ok" if rows else "empty"
    except NeisError as e:
        return [], str(e)


def range_call(name, base, prefix, start, end):
    """31일 이하의 겹치지 않는 조회로 나눈다. 제한·장애 시 남은 기간을 결측으로 남긴다."""
    if not 0 <= (end-start).days < 366:
        raise ValueError("한 번에 1~366일까지 조회할 수 있습니다.")
    rows, cursor = [], start
    while cursor <= end:
        last = min(end, cursor + timedelta(days=30))
        query = {**base, prefix+"_FROM_YMD":cursor.strftime("%Y%m%d"), prefix+"_TO_YMD":last.strftime("%Y%m%d")}
        batch, status = _call(name, query)
        if status not in ("ok", "empty"):
            missing = dict(start=cursor.isoformat(), end=end.isoformat(), reason=status)
            return rows, "partial" if cursor > start else status, missing
        rows.extend(batch)
        cursor = last + timedelta(days=1)
    return rows, "ok" if rows else "empty", None


def _events(rows, grade, level, excluded=None):
    events, bad, seen = [], 0, set()
    for r in rows:
        try:
            title = str(r.get("EVENT_NM") or "").strip()
            if not title:
                raise ValueError
            flags = [str(r.get(k) or "").strip().upper() for k in ALL_FLAGS[:MAX_GRADE[level]]]
            grades = [i + 1 for i, flag in enumerate(flags) if flag == "Y"]
            # 모두 N이거나, 해당 학년 값이 비어 있으면 자료만으로 대상에서 제외할 수 없다.
            applies = ("yes" if grade in grades else
                       "no" if grades and flags[grade - 1] == "N" else "unknown")
            event = dict(day=iso(r["AA_YMD"]), title=title, grades=grades, applies=applies,
                         kind=str(r.get("SBTR_DD_SC_NM") or ""), source="NEIS",
                         note=str(r.get("EVENT_CNTNT") or "").strip())
            key = event["day"], title, tuple(flags), event["kind"], event["note"]
            if key not in seen:
                events.append(event)
                seen.add(key)
        except (KeyError, TypeError, ValueError):
            bad += 1
            if excluded is not None:
                excluded.append(dict(day=_safe_day(r.get("AA_YMD")), room="", period=None,
                                     reason="학사일정 날짜 또는 행사명 누락", impact="행사와 겹친 시간표를 확인하기 어렵습니다."))
    return sorted(events, key=lambda e: (e["day"], e["title"])), bad


def _safe_day(raw):
    try:
        return iso(raw)
    except (ValueError, TypeError):
        return ""


def _cached(key, fresh, factory):
    """캐시는 나이스 공개 응답에 한정한다. 같은 조회가 동시에 들어오면 한 번만 실행한다."""
    with LOCK:
        prev = _CACHE.get(key)
        if not fresh and prev and time.monotonic() - prev[0] < (60 if prev[1].get("archived") else 600):
            return prev[1]
        pending = _IN_FLIGHT.get(key)
        if pending is None:
            request = _IN_FLIGHT[key] = Future()
    if pending is not None:
        return pending.result()
    try:
        doc = factory()
        statuses = {x["status"] for x in doc["sources"].values()}
        if statuses <= {"ok", "empty", "archive"}:
            with LOCK:
                while len(_CACHE) >= 48:
                    _CACHE.pop(next(iter(_CACHE)))
                _CACHE[key] = (time.monotonic(), doc)
        elif (key[0] == "month" and prev and time.monotonic() - prev[0] < 86400
              and statuses <= {"network", "busy", "upstream", "unavailable", "api"}
              and prev[1]["events"]):
            # Only the exact school, grade and month may be reused. An empty
            # successful response above replaces even a previously full month.
            old = prev[1]
            meta = {**old["sources"]["SchoolSchedule"], "status":"stale",
                    "retry_status":doc["sources"]["SchoolSchedule"]["status"]}
            doc = {**old, "stale":True, "failed_at":doc["fetched"],
                   "sources":{"SchoolSchedule":meta}}
            with LOCK:
                _CACHE[key] = (prev[0], doc)
        elif (key[0] == "window" and prev and time.monotonic() - prev[0] < 86400
              and statuses <= {"network", "busy", "upstream", "api", "unavailable", "ok", "empty"}
              and doc["sources"][TIMETABLE[doc["level"]]]["status"] not in ("ok", "empty")):
            # 빈 목록(정상 응답)을 과거 일정으로 대체하지 않고, 서로 다른 시점의 자료를 섞지 않는다.
            old = prev[1]
            doc = {**old, "stale":True, "failed_at":doc["fetched"],
                   "sources": {api:{**v, "status":"stale", "retry_status":doc["sources"][api]["status"]}
                               for api,v in old["sources"].items()}}
            with LOCK:
                _CACHE[key] = (prev[0], doc)
        request.set_result(doc)
        return doc
    except Exception as exc:
        request.set_exception(exc)
        raise
    finally:
        with LOCK:
            _IN_FLIGHT.pop(key, None)


FAILURES = {"network", "busy", "upstream", "unavailable", "api"}


def backup(level, school_id, year):
    """Only use reviewed public fields scoped to a registered school and academic year."""
    if school_id not in school_index(level) or not re.fullmatch(r"\d{4}", str(year)):
        return None
    path = ROOT / "data" / "calendars" / f"{school_id}-{year}.json"
    try:
        saved = json.loads(path.read_text(encoding="utf8"))
        if (saved["source"] == "SchoolSchedule" and saved["level"] == level
                and saved["school_id"] == school_id and saved["year"] == int(year)):
            return saved
    except (OSError, KeyError, ValueError, TypeError):
        pass
    return None


def backup_rows(saved, table, grade, start, end):
    if not saved:
        return []
    if table in ("timetable", "meals") and not (
            saved.get("start") and saved["start"] <= start.isoformat() <= end.isoformat() <= saved["end"]):
        return []
    part = saved if table == "SchoolSchedule" else saved.get(table)
    if not part:
        return []
    date_key = {"SchoolSchedule":"AA_YMD","timetable":"ALL_TI_YMD","meals":"MLSV_YMD"}.get(table)
    records = []
    for values in part["rows"]:
        row = dict(zip(part["fields"], values, strict=True))
        if table in ("classInfo","timetable") and str(row["GRADE"]) != str(grade):
            continue
        if not date_key or start.strftime("%Y%m%d") <= row[date_key] <= end.strftime("%Y%m%d"):
            records.append(row)
    return records


def _calendar_backup(doc):
    """Read a reviewed public snapshot only for the calendar. Never feed it to deadline checks."""
    month, school_id = doc["month"], doc["school"]["id"]
    year = int(academic(date.fromisoformat(month+"-01")))
    try:
        saved = backup(doc["level"], school_id, year)
        start = date.fromisoformat(month+"-01")
        rows = backup_rows(saved,"SchoolSchedule",doc["grade"],start,
                           start.replace(day=calendar.monthrange(start.year,start.month)[1]))
        events, bad = _events(rows, doc["grade"], doc["level"])
        if not events or bad:
            return doc
        for event in events:
            event["source"] = "NEIS 보관본"
        meta = dict(status="archive", rows=len(rows), invalid=0, duplicates=len(rows)-len(events),
                    loaded=max(str(r.get("LOAD_DTM") or "") for r in rows),
                    retry_status=doc["sources"]["SchoolSchedule"]["status"])
        return {**doc, "failed_at":doc["fetched"], "fetched":saved["fetched"],
                "events":events, "sources":{"SchoolSchedule":meta}}
    except (OSError, KeyError, ValueError, TypeError):
        return doc


def month_schedule(level, school_id, grade, month, fresh=False):
    """달력은 업무 조회 기간과 독립적이다. 매달 학사일정만 한 번 조회한다."""
    school = checked_school(level, school_id, grade)
    start = date.fromisoformat(month + "-01")
    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])

    def read():
        rows, status = _call("SchoolSchedule", {
            "ATPT_OFCDC_SC_CODE": school["office"], "SD_SCHUL_CODE": school["code"],
            "AA_FROM_YMD": start.strftime("%Y%m%d"), "AA_TO_YMD": end.strftime("%Y%m%d")})
        excluded = []
        events, bad = _events(rows, grade, level, excluded)
        meta = dict(status=status, rows=len(rows), invalid=bad,
                    duplicates=len(rows)-bad-len(events),
                    loaded=max((str(x.get("LOAD_DTM") or "") for x in rows), default=""))
        return dict(level=level, school=school, grade=grade, month=month, events=events,
                    fetched=now(), excluded=excluded, sources={"SchoolSchedule": meta})

    key = ("month", level, school_id, grade, month)
    result = _cached(key, fresh, read)
    if result["sources"]["SchoolSchedule"]["status"] in FAILURES:
        with LOCK:
            previous = _CACHE.get(key)
        if not previous or time.monotonic() - previous[0] >= 86400:
            return _calendar_backup(result)
    return result


def _window(school, grade, start, end, level="middle", allow_backup=False):
    timetable = TIMETABLE[level]
    base = {"ATPT_OFCDC_SC_CODE": school["office"], "SD_SCHUL_CODE": school["code"]}
    jobs = {"classInfo": lambda: (*_call("classInfo", dict(**base, AY=academic(start), GRADE=str(grade))), None),
            "SchoolSchedule": lambda: range_call("SchoolSchedule", base, "AA", start, end),
            timetable: lambda: range_call(timetable, dict(**base, GRADE=str(grade)), "TI", start, end)}
    if sys.platform == "emscripten":
        # The browser worker already runs separately from the UI.
        data = {api: job() for api, job in jobs.items()}
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            fut = {api: pool.submit(job) for api, job in jobs.items()}
            data = {api: f.result() for api, f in fut.items()}
    archived = {}
    if allow_backup and any(v[1] in FAILURES or v[1]=="partial" for v in data.values()):
        saved = backup(level,school["id"],academic(start))
        for api, (original,status,missing) in data.items():
            if status not in FAILURES and not (status=="partial" and missing and missing["reason"] in FAILURES):
                continue
            first_missing = date.fromisoformat(missing["start"]) if missing else start
            rows = backup_rows(saved,"timetable" if api==timetable else api,grade,first_missing,end)
            if rows:
                data[api] = (original+rows,"archive",None)
                archived[api] = (saved["fetched"],first_missing.isoformat())
    class_label = class_labeler(level, data["classInfo"][0] + data[timetable][0])
    unassigned, excluded, seen = [], [], set()
    classes = {class_label(r) for r in data["classInfo"][0]}
    declared = sorted(classes - {""})
    lessons, invalid = [], {timetable: 0, "classInfo":sum(not class_label(r) for r in data["classInfo"][0])}
    duplicates = {timetable:0}
    for r in data[timetable][0]:
        room, subject = class_label(r), str(r.get("ITRT_CNTNT") or "").strip()
        day, code = _safe_day(r.get("ALL_TI_YMD")), clean_class(r.get("PERIO"))
        period = int(code) if re.fullmatch(r"[0-9]{1,2}",code) else 0
        if level == "high" and not room and day and subject and 1 <= period <= 30:
            unassigned.append(dict(day=day, period=period, subject=subject,
                                   location=clean_class(r.get("CLRM_NM")) or "미정", course=department(r)))
            continue
        missing = [name for name, valid in (("날짜",day),("학급",room),("교시",1 <= period <= 30),
                                            ("수업 과목",subject)) if not valid]
        if missing:
            invalid[timetable] += 1
            excluded.append(dict(day=day, room=room, period=period or None,
                                 reason="·".join(missing)+" 정보가 없거나 올바르지 않아요.",
                                 impact="반별 수업 기회와 공문 회수일 계산에서 제외했어요. 실제 수업을 확인한 뒤 보완하세요."))
            continue
        key = day,room,period,subject,department(r)
        if key in seen:
            duplicates[timetable] += 1
            continue
        seen.add(key)
        lessons.append(dict(day=day, room=room, period=period, subject=subject,
                            course=str(r.get("DGHT_CRSE_SC_NM") or ""), source="NEIS"))
        classes.add(room)
    events, invalid["SchoolSchedule"] = _events(data["SchoolSchedule"][0], grade, level, excluded)
    duplicates["SchoolSchedule"] = len(data["SchoolSchedule"][0])-len(events)-invalid["SchoolSchedule"]
    sources = {name: {"status": code, "rows": len(rows), "invalid": invalid.get(name, 0),
                      "duplicates":duplicates.get(name,0), "missing":missing,
                      "loaded": max((str(x.get("LOAD_DTM") or "") for x in rows), default="")}
               for name, (rows, code, missing) in data.items()}
    for api, (timestamp, first_missing) in archived.items():
        sources[api]["archived_at"] = timestamp
        sources[api]["archived_from"] = first_missing
        for item in {timetable:lessons, "SchoolSchedule":events}.get(api, []):
            if item["day"] >= first_missing:
                item["source"] = "NEIS 보관본"
    # 학교마다 2학기 시작일이 다르므로 공개 시간표에서 확인되는 경계를 사용한다.
    terms = {}
    for row in data[timetable][0]:
        sem, day = str(row.get("SEM")), _safe_day(row.get("ALL_TI_YMD"))
        if sem in ("1","2") and day and row.get("ITRT_CNTNT"):
            dates = terms.setdefault(sem,dict(first=day,last=day))
            dates.update(first=min(day,dates["first"]),last=max(day,dates["last"]))
    return dict(level=level, school=school, grade=grade, start=start.isoformat(), end=end.isoformat(),
                lessons=lessons, events=events, classes=sorted(classes - {""}), declared=declared,
                year=academic(start), semesters=sorted(terms), terms=terms, excluded=excluded,
                sources=sources, fetched=now(), mode="neis", archived=bool(archived),
                **({"unassigned":unassigned} if level=="high" else {}))


def window(school_id, grade, start: date, end: date, fresh=False, level="middle", allow_backup=False):
    if not 0 <= (end - start).days < 366:
        raise ValueError("1~366일의 조회 기간을 선택하세요.")
    if academic(start) != academic(end):
        raise ValueError("학년과 반이 바뀌는 3월 1일을 기준으로 학년도를 나누어 조회하세요.")
    school = checked_school(level, school_id, grade)
    key = ("window", level, school_id, grade, start, end, allow_backup)
    return _cached(key, fresh, lambda: _window(school, grade, start, end, level, allow_backup))


if __name__ == "__main__":
    from collections import Counter
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", choices=LEVELS, default="middle")
    try:
        current = refresh_registry(parser.parse_args().level)
    except NeisError as err:
        raise SystemExit(f"학교 목록 갱신 실패 ({err}). 이전 목록을 유지합니다.") from None
    rows = current["schools"]
    print(current["fetched"], len(rows), len(set(x["name"] for x in rows)))
    print(Counter(x["region"] for x in rows))
