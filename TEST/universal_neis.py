"""Sample one middle-school class per education office, with no school names in the code."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from check_seocho_science_schedule import read_neis


SAMPLE_OFFICES = {
    "서울": "B10", "부산": "C10", "대구": "D10", "인천": "E10", "광주": "F10", "대전": "G10",
    "울산": "H10", "세종": "I10", "경기": "J10", "강원": "K10", "충북": "M10", "충남": "N10",
    "전북": "P10", "전남": "Q10", "경북": "R10", "경남": "S10", "제주": "T10",
}
DAY = "20260414"
START = "20260413"
END = "20260417"


def _query(key, endpoint, **params):
    if not key:
        return [], "disabled"
    try:
        rows = read_neis(endpoint, key, **params)
        if any(row.get(k) != v for row in rows for k, v in params.items()
               if k in ("ATPT_OFCDC_SC_CODE", "SD_SCHUL_CODE", "ALL_TI_YMD")):
            return [], "error"
        return rows, "ok" if rows else "no_data"
    except (OSError, ValueError, KeyError, StopIteration, TypeError, AttributeError):
        # Suppress request URLs, which can contain the NEIS key.
        return [], "error"


def _first_class(rows):
    # Keep each grade and class separate. A period with different subjects is ambiguous.
    groups = defaultdict(lambda: defaultdict(set))
    for row in rows:
        subject = (row.get("ITRT_CNTNT") or "").strip()
        period = str(row.get("PERIO") or "")
        grade, classroom = row.get("GRADE"), row.get("CLASS_NM")
        if not (grade and classroom and subject and period.isdecimal()):
            continue
        course = row.get("SCHUL_CRSE_SC_NM") or row.get("DDDEP_NM") or ""
        group = (course, row.get("DGHT_CRSE_SC_NM"), str(grade), str(classroom))
        groups[group][int(period)].add(subject)
    for (course, _, grade, classroom), periods in groups.items():
        if any(len(subjects) != 1 for subjects in periods.values()):
            continue
        lessons = [{"period": n, "subject": next(iter(subjects))} for n, subjects in sorted(periods.items())]
        return dict(course=course, grade=grade, classroom=classroom, lessons=lessons)
    return {}


def _sample(key, office):
    kind = "중학교"
    api = "misTimetable"
    schools, status = _query(key, "schoolInfo", ATPT_OFCDC_SC_CODE=office, SCHUL_KND_SC_NM=kind)
    result = dict(school=None, office=office, code=None, calendar=[], lessons=[], grade=None,
                  classroom=None, course=None, day=DAY, timetable_api=api, status=status,
                  calendar_status="skipped", attempted=0)
    candidates = [s for s in schools if s.get("SCHUL_KND_SC_NM") == kind and s.get("SD_SCHUL_CODE")]
    if not candidates:
        if schools:
            result["status"] = "no_data"
        return result
    for school in candidates[:5]:
        result.update(school=school["SCHUL_NM"], code=school["SD_SCHUL_CODE"])
        result["attempted"] += 1
        params = dict(ATPT_OFCDC_SC_CODE=office, SD_SCHUL_CODE=result["code"])
        rows, status = _query(key, api, **params, ALL_TI_YMD=DAY)
        chosen = _first_class(rows)
        result["status"] = "unresolved" if rows and not chosen else status
        if chosen:
            result.update(chosen)
            break
        if status == "error":
            break

    calendar, status = _query(key, "SchoolSchedule", **params, AA_FROM_YMD=START, AA_TO_YMD=END)
    result["calendar_status"] = status
    result["calendar"] = [
        {"date": row["AA_YMD"], "title": row["EVENT_NM"]}
        for row in calendar if START <= row["AA_YMD"] <= END
    ]
    return result


def sample_contexts(key):
    """Try up to five schools per office, retaining the first unambiguous class."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {region: pool.submit(_sample, key, office) for region, office in SAMPLE_OFFICES.items()}
        return {region: job.result() for region, job in jobs.items()}


def next_math(key, context):
    """Find a candidate for a short follow-up after the 14 April concept check."""
    if context["status"] != "ok":
        return {"status": "no_class", "slot": None}
    rows, status = _query(key, "misTimetable", ATPT_OFCDC_SC_CODE=context["office"],
                          SD_SCHUL_CODE=context["code"], GRADE=context["grade"], CLASS_NM=context["classroom"],
                          TI_FROM_YMD="20260415", TI_TO_YMD="20260421")
    candidates = sorted({
        (row["ALL_TI_YMD"], int(row["PERIO"])) for row in rows
        if row["GRADE"] == context["grade"] and row["CLASS_NM"] == context["classroom"]
        and "20260415" <= row["ALL_TI_YMD"] <= "20260421" and row.get("ITRT_CNTNT") == "수학"
        and str(row["PERIO"]).isdecimal()
    })
    if not candidates:
        return {"status": "no_match" if status == "ok" else status, "slot": None}
    day, period = candidates[0]
    check, check_status = _query(key, "misTimetable", ATPT_OFCDC_SC_CODE=context["office"],
                                 SD_SCHUL_CODE=context["code"], GRADE=context["grade"],
                                 CLASS_NM=context["classroom"], ALL_TI_YMD=day, PERIO=str(period))
    confirmed = check_status == "ok" and all(
        row["ITRT_CNTNT"] == "수학" and row["GRADE"] == context["grade"]
        and row["CLASS_NM"] == context["classroom"] and int(row["PERIO"]) == period for row in check
    )
    return {"status": "verified" if confirmed else "review", "slot": [day, period] if confirmed else None,
            "candidates": candidates}
