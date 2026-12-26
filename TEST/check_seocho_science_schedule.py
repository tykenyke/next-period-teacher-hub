"""Check Seocho Middle School's 2026 science contest against NEIS."""

import json
import re
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import dotenv_values


SCHOOL_NAME = "서초중학교"
SEOUL_OFFICE = "B10"
ACADEMIC_YEAR_START = "20260301"
ACADEMIC_YEAR_END = "20270228"
PLAN_START = "20260330"
PLAN_END = "20260508"
CONTEST_TERMS = re.compile(r"과학|탐구|토론|논제|우수\s*작품|개요서")


def read_neis(endpoint, key, **filters):
    query = urlencode({"KEY": key, "Type": "json", "pIndex": 1, "pSize": 1000, **filters})
    with urlopen(f"https://open.neis.go.kr/hub/{endpoint}?{query}", timeout=20) as response:
        payload = json.load(response)

    if "RESULT" in payload:
        code = payload["RESULT"]["CODE"]
        if code == "INFO-200":
            return []
        raise ValueError(f"{endpoint} 조회 실패 ({code})")

    sections = payload[endpoint]
    header = next(section["head"] for section in sections if "head" in section)
    rows = next(section["row"] for section in sections if "row" in section)
    total = next(item["list_total_count"] for item in header if "list_total_count" in item)
    if len(rows) != int(total):
        raise ValueError(f"{endpoint} 전체 조회 확인 실패 ({len(rows)}/{total}건)")
    return rows


def print_schedule(rows):
    for row in rows:
        grades = [
            str(grade)
            for grade, field in enumerate(
                ("ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN"), start=1
            )
            if row[field] == "Y"
        ]
        target = ", ".join(grades) or "표기 없음"
        print(f"{row['AA_YMD']} | {row['EVENT_NM']} | 해당 학년 {target} | {row['EVENT_CNTNT'] or '내용 없음'}")


def main():
    env_file = Path(__file__).resolve().parents[1] / ".env"
    key = (dotenv_values(env_file, encoding="utf-8-sig").get("NEIS_API_KEY") or "").strip()
    if not key:
        raise SystemExit("project/.env에서 NEIS_API_KEY를 확인해 주세요.")

    schools = read_neis("schoolInfo", key, ATPT_OFCDC_SC_CODE=SEOUL_OFFICE, SCHUL_NM=SCHOOL_NAME)
    matches = [row for row in schools if row["SCHUL_NM"] == SCHOOL_NAME]
    if len(matches) != 1:
        raise ValueError(f"서울의 {SCHOOL_NAME} 정확 일치 학교 {len(matches)}건")
    school = matches[0]
    school_code = school["SD_SCHUL_CODE"]
    print(f"학교: {school['SCHUL_NM']} / {school['ATPT_OFCDC_SC_NM']} / {school_code}")

    rows = read_neis(
        "SchoolSchedule", key, ATPT_OFCDC_SC_CODE=SEOUL_OFFICE, SD_SCHUL_CODE=school_code,
        AA_FROM_YMD=ACADEMIC_YEAR_START, AA_TO_YMD=ACADEMIC_YEAR_END,
    )
    if not rows:
        raise ValueError("해당 학교의 조회 기간에 학사일정 응답이 없습니다.")
    if any(
        row["ATPT_OFCDC_SC_CODE"] != SEOUL_OFFICE or row["SD_SCHUL_CODE"] != school_code
        or not ACADEMIC_YEAR_START <= row["AA_YMD"] <= ACADEMIC_YEAR_END for row in rows
    ):
        raise ValueError("요청 학교 또는 기간과 다른 학사일정이 응답에 포함되었습니다.")

    rows.sort(key=lambda row: (row["AA_YMD"], row["EVENT_NM"]))
    plan_rows = [row for row in rows if PLAN_START <= row["AA_YMD"] <= PLAN_END]
    by_year = dict(Counter(row["AY"] for row in rows))
    print(f"{ACADEMIC_YEAR_START}–{ACADEMIC_YEAR_END}: {len(rows)}건, 학년도별 {by_year}")
    print(f"\nPDF 일정 기간({PLAN_START}–{PLAN_END})의 NEIS {len(plan_rows)}건")
    print_schedule(plan_rows)
    nearby_events = [row for row in rows if CONTEST_TERMS.search(f"{row['EVENT_NM']} {row['EVENT_CNTNT'] or ''}")]
    print(f"\n전체 조회 기간 중 과학·탐구·토론 등 키워드가 있는 행 {len(nearby_events)}건")
    print_schedule(nearby_events)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f"NEIS HTTP 오류 ({error.code})") from None
    except (URLError, TimeoutError):
        raise SystemExit("NEIS 연결 실패 또는 응답 시간 초과") from None
    except (KeyError, StopIteration, TypeError, json.JSONDecodeError):
        raise SystemExit("NEIS 응답 형식 오류") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
