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
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode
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
                raise NeisError("api")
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
        except (TimeoutError, OSError, ValueError):
            if attempt:
                raise NeisError("network") from None
            time.sleep(0.4)
    try:
        if "RESULT" in doc:
            code = doc["RESULT"]["CODE"]
            if code == "INFO-200":
                return 0, []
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


def iso(v):
    return datetime.strptime(str(v), "%Y%m%d").date().isoformat()


def _call(name, query):
    try:
        rows = fetch(name, **query)
        return rows, "ok" if rows else "empty"
    except NeisError as e:
        return [], str(e)


def _events(rows, grade, level):
    events, bad = [], 0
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
            events.append(dict(day=iso(r["AA_YMD"]), title=title, grades=grades, applies=applies,
                               kind=str(r.get("SBTR_DD_SC_NM") or ""), source="NEIS",
                               note=str(r.get("EVENT_CNTNT") or "").strip()))
        except (KeyError, TypeError, ValueError):
            bad += 1
    return sorted(events, key=lambda e: (e["day"], e["title"])), bad


def _cached(key, fresh, factory):
    with LOCK:
        prev = _CACHE.get(key)
        if not fresh and prev and time.monotonic() - prev[0] < 600:
            return prev[1]
    doc = factory()
    if all(x["status"] in ("ok", "empty") for x in doc["sources"].values()):
        with LOCK:
            while len(_CACHE) >= 64:
                _CACHE.pop(next(iter(_CACHE)))
            _CACHE[key] = (time.monotonic(), doc)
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
        events, bad = _events(rows, grade, level)
        meta = dict(status=status, rows=len(rows), invalid=bad,
                    loaded=max((str(x.get("LOAD_DTM") or "") for x in rows), default=""))
        return dict(level=level, school=school, grade=grade, month=month, events=events,
                    fetched=now(), sources={"SchoolSchedule": meta})

    return _cached(("month", level, school_id, grade, month), fresh, read)


def _window(school, grade, start, end, level="middle"):
    timetable = TIMETABLE[level]
    base = {"ATPT_OFCDC_SC_CODE": school["office"], "SD_SCHUL_CODE": school["code"]}
    dates = tuple(d.strftime("%Y%m%d") for d in (start, end))
    jobs = {"classInfo": dict(**base, AY=academic(start), GRADE=str(grade)),
            "SchoolSchedule": dict(**base, AA_FROM_YMD=dates[0], AA_TO_YMD=dates[1]),
            timetable: dict(**base, GRADE=str(grade), TI_FROM_YMD=dates[0], TI_TO_YMD=dates[1])}
    if sys.platform == "emscripten":
        # The browser worker already runs separately from the UI.
        data = {api: _call(api, fields) for api, fields in jobs.items()}
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            fut = {api: pool.submit(_call, api, fields) for api, fields in jobs.items()}
            data = {api: f.result() for api, f in fut.items()}
    # 같은 반 번호를 여러 학과가 공유할 때 학과까지 포함해 구분한다.
    def department(row):
        return " ".join(str(row.get(k) or "").strip() for k in ("DDDEP_NM", "DGHT_CRSE_SC_NM")).strip()

    groups = {}
    if level == "high":
        for row in data["classInfo"][0] + data[timetable][0]:
            base_room = clean_class(row.get("CLASS_NM"))
            if base_room and row.get("DDDEP_NM"):
                groups.setdefault(base_room, set()).add(department(row))

    def class_label(row):
        label = clean_class(row.get("CLASS_NM"))
        if len(groups.get(label, ())) > 1:
            return f"{department(row)} {label}" if row.get("DDDEP_NM") else ""
        return label

    unassigned = []
    classes = {class_label(r) for r in data["classInfo"][0]}
    declared = sorted(classes - {""})
    lessons, invalid = [], {timetable: 0}
    for r in data[timetable][0]:
        room, subject = class_label(r), str(r.get("ITRT_CNTNT") or "").strip()
        try:
            period = int(r.get("PERIO") or 0)
            if level == "high" and not room and subject and 1 <= period <= 30:
                unassigned.append(dict(day=iso(r["ALL_TI_YMD"]), period=period, subject=subject,
                                       location=clean_class(r.get("CLRM_NM")) or "미정", course=department(r)))
                continue
            if not (room and subject and 1 <= period <= 30):
                raise ValueError
            lessons.append(dict(day=iso(r["ALL_TI_YMD"]), room=room, period=period, subject=subject,
                                course=str(r.get("DGHT_CRSE_SC_NM") or ""), source="NEIS"))
            classes.add(room)
        except (KeyError, TypeError, ValueError):
            invalid[timetable] += 1
    events, invalid["SchoolSchedule"] = _events(data["SchoolSchedule"][0], grade, level)
    sources = {name: {"status": code, "rows": len(rows), "invalid": invalid.get(name, 0),
                      "loaded": max((str(x.get("LOAD_DTM") or "") for x in rows), default="")}
               for name, (rows, code) in data.items()}
    return dict(level=level, school=school, grade=grade, start=start.isoformat(), end=end.isoformat(),
                lessons=lessons, events=events, classes=sorted(classes - {""}), declared=declared,
                sources=sources, fetched=now(), mode="neis", **({"unassigned":unassigned} if level=="high" else {}))


def window(school_id, grade, start: date, end: date, fresh=False, level="middle"):
    if not 0 <= (end - start).days <= 30:
        raise ValueError("1~31일의 조회 기간을 선택하세요.")
    if academic(start) != academic(end):
        raise ValueError("학년과 반이 바뀌는 3월 1일을 기준으로 학년도를 나누어 조회하세요.")
    school = checked_school(level, school_id, grade)
    key = ("window", level, school_id, grade, start, end)
    return _cached(key, fresh, lambda: _window(school, grade, start, end, level))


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
