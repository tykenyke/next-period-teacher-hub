"""Run 14 live NEIS/OpenAI scenarios for the seven additional teacher app features."""

import argparse
import sys
from collections import Counter
from pathlib import Path

from check_teacher_projects import HERE, SCHOOLS, execute


SAFETY_TERMS = ("안전교육", "안전 교육", "대피훈련", "소방훈련", "지진대피", "재난대응")


def fact_types(fields):
    text = {"type": "string"}
    integer = {"type": "integer"}
    period = {"type": "object", "properties": {"period": integer, "subject": text},
              "required": ["period", "subject"], "additionalProperties": False}
    integer_fields = {"확인된_주간_건수", "과학_편성_교시수", "수학_편성_교시수", "전체_편성_교시수",
                      "regular_class_day_count", "일정_후보_수", "기록_확인_차시"}
    list_fields = {"과학_확인된_보충자료", "conflicting_booking_ids", "regular_class_day_candidates",
                   "student_event_review_days", "discretionary_closure_days", "calendar_public_holiday_days",
                   "weekend_days", "unknown_weekdays", "proposed_slots", "기록_확인_필요일"}
    shapes = dict.fromkeys(integer_fields, integer)
    shapes.update(dict.fromkeys(list_fields, {"type": "array", "items": text}))
    shapes.update({
        "집중일_과목별_배정교시": {"type": "array", "items": integer},
        "과학_편성_교시": {"type": "array", "items": {"type": "string", "pattern": "^[0-9]{8}-[0-9]+$"}},
        "schedule": {"type": "array", "items": period},
        "can_infer_teacher_availability_from_neis": {"type": "boolean"},
    })
    choices = {
        "approval_status": ["승인 확인", "불승인 확인", "학교 확인 필요"],
        "주간_집중": ["집중", "기준 미만", "확인 필요"],
        "verdict": ["이중예약 확인", "충돌 없음", "확인 필요"],
        "state": ["교사 확정 대기", "일치 시간 없음", "교사 가능 시간 확인 필요"],
    }
    shapes.update({field: {"type": "string", "enum": values} for field, values in choices.items()})
    return {field: shapes.get(field, text) for field in fields}


def safety_cases(fetch):
    counts = {}
    target_events = []
    for school in SCHOOLS:
        records = fetch("SchoolSchedule", school, AA_FROM_YMD="20260301", AA_TO_YMD="20261211")
        matches = []
        for row in records:
            description = f"{row['EVENT_NM']} {row['EVENT_CNTNT'] or ''}"
            if any(term in description for term in SAFETY_TERMS):
                matches.append({"날짜": row["AA_YMD"], "행사": row["EVENT_NM"], "공개 설명": row["EVENT_CNTNT"]})
        counts[school] = {"조회한 일정 행": len(records), "검색어가 있는 행": len(matches)}
        if school == "언남중":
            target_events = matches

    base = {
        "대상": "서울 언남중 2학년 1반",
        "기간": ["20260301", "20261211"],
        "이 학교의 안전 관련 일정 후보": target_events,
        "후보 선정 방식": "행사명 또는 내용에 지정한 검색어가 있는 행",
        "검색어": SAFETY_TERMS,
        "배경 통계(학교별 공개 표기 수, 실제 실시 횟수와 구분)": counts,
    }
    sample_log = {"날짜": "20260313", "학년반": "2-1", "업무": "안전교육",
                  "상태": "실시 기록 확인", "교육 영역": "생활안전", "교사 기록 차시": 1}
    for case_id, logs, evidenced, pending in [
        ("safety_log", [sample_log], 1, ["20260721"]),
        ("safety_calendar", [], 0, ["20260313", "20260721"]),
    ]:
        yield dict(
            id=case_id, topic="안전교육 실적 제출 전 증빙 점검",
            request="언남중 2학년 1반 안전교육 담당입니다. 이 학교의 일정 후보를 학급 실시 기록과 대조해 "
                    "확인된 차시와 실시 기록을 더 찾아야 할 후보 날짜를 정리해 주세요. "
                    "공개 일정에 잡힌 행사만으로 실시 실적을 산정하지 않습니다.",
            evidence={**base, "교사 제공 실시 기록(가상 예시)": logs},
            format={"일정_후보_수": "대상 학교의 후보 개수(정수)", "기록_확인_차시": "이 학급 교사 기록에서 확인된 차시의 합(정수)",
                    "기록_확인_필요일": "근거가 누락된 후보의 8자리 날짜 문자열 배열, 오름차순"},
            expected={"일정_후보_수": 2, "기록_확인_차시": evidenced, "기록_확인_필요일": pending},
        )


def all_cases(fetch):
    from teacher_new_learning import cases as learning_cases
    from teacher_new_school import cases as school_cases
    from teacher_new_support import cases as support_cases

    items = []
    for factory in (learning_cases, school_cases, support_cases, safety_cases):
        items.extend(factory(fetch))
    counts = Counter(item["topic"] for item in items)
    if len(counts) != 7 or set(counts.values()) != {2}:
        raise ValueError("각 기능당 테스트 두 건이 필요합니다.")
    for item in items:
        item["facts_schema"] = fact_types(item["format"])
    return items


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="gpt-6-sol")
    parser.add_argument("--report", type=Path, default=HERE / "teacher_app_feature_results.json")
    try:
        sys.exit(0 if execute(parser.parse_args(), all_cases) else 1)
    except Exception as exc:
        sys.exit(f"실행 실패: {type(exc).__name__} (HTTP {getattr(exc, 'code', None)})")
