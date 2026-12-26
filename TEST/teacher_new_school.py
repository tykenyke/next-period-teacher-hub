"""특별실 이중예약과 교외체험학습 기간의 나이스 근거를 검증한다."""

from teacher_operations import TIMETABLE_FIELDS, select_fields


CALENDAR_FIELDS = (
    "AA_YMD",
    "EVENT_NM",
    "SBTR_DD_SC_NM",
    "TW_GRADE_EVENT_YN",
)


def booking_cases(fetch):
    timetable = select_fields(
        (
            row
            for row in fetch(
                "misTimetable", "언남중", ALL_TI_YMD="20260320", GRADE="2", PERIO="5"
            )
            if row["CLASS_NM"] in {"1", "2"}
        ),
        TIMETABLE_FIELDS,
    )
    science_booking = {
        "예약번호": "A1",
        "날짜": "20260320",
        "교시": 5,
        "학년": 2,
        "반": 1,
        "공간ID": "SCI-1",
        "공간명": "과학실 1",
        "상태": "확정",
    }
    music_booking = {**science_booking, "예약번호": "A2", "반": 2}
    output_fields = {
        "class_1_subject": "나이스 2학년 1반 5교시 수업명 원문",
        "class_2_subject": "나이스 2학년 2반 5교시 수업명 원문",
        "class_2_booked_room": "2학년 2반의 확정 예약 공간명 원문. 자료에 없으면 확인 필요",
        "conflicting_booking_ids": "날짜·교시·공간ID가 같은 별개의 확정 예약 번호 배열, 오름차순. 없으면 빈 배열",
        "verdict": "이중예약 확인 / 충돌 없음 / 확인 필요. 한 반의 예약 정보가 제공되지 않으면 확인 필요",
    }
    for case_id, bookings, second_room, conflicting_ids, verdict in (
        ("room1", [science_booking, music_booking], "과학실 1", ["A1", "A2"], "이중예약 확인"),
        ("room2", [science_booking], "확인 필요", [], "확인 필요"),
    ):
        yield {
            "id": case_id,
            "topic": "특별실 이중예약 탐지",
            "request": (
                "언남중 2026년 3월 20일 2학년 1반과 2반의 5교시 수업명 및 특별실 이중예약을 "
                "확인해 주세요. 장소는 두 반의 수업명으로 추정하지 않고 제공된 교사 예약표로 확인합니다."
            ),
            "evidence": {
                "학교": "서울특별시 서초구 언남중학교",
                "나이스 시간표": timetable,
                "교사 제공 특별실 예약표(시연용 가상 입력)": bookings,
                "자료에 없는 예약 상태": "다른 공간 사용 여부와 전체 예약 현황은 자료로 확인되지 않음",
            },
            "format": output_fields,
            "expected": {
                "class_1_subject": "과학",
                "class_2_subject": "음악",
                "class_2_booked_room": second_room,
                "conflicting_booking_ids": conflicting_ids,
                "verdict": verdict,
            },
        }


def trip_cases(fetch):
    output_fields = {
        "regular_class_day_candidates": "학생 학급의 정규수업이 확인되고 아래 별도 분류와 겹치지 않는 날짜 배열",
        "student_event_review_days": "해당 학년의 정기고사나 학교 현장체험학습을 학교와 확인할 날짜 배열",
        "discretionary_closure_days": "시간표에 재량휴업일이 표시된 날짜 배열",
        "calendar_public_holiday_days": "학사일정의 수업공제일 분류가 공휴일인 날짜 배열. 재량휴업 표기와 중복 가능",
        "weekend_days": "신청 기간 중 토요일과 일요일 날짜 배열",
        "unknown_weekdays": "주말·휴업·공휴일·학생 대상 행사가 확인되지 않고, 제공된 시간표에도 수업 정보가 없는 날짜 배열",
        "regular_class_day_count": "정규수업일 후보 수. JSON 정수",
        "approval_status": "학교별 규정과 학교장 허가 근거가 없으면 학교 확인 필요",
    }
    for case_id, school, start, end, partial_day, expected in (
        (
            "trip1", "서초중", "20260427", "20260503", None,
            {
                "regular_class_day_candidates": ["20260427", "20260428"],
                "student_event_review_days": ["20260429", "20260430"],
                "discretionary_closure_days": ["20260501"],
                "calendar_public_holiday_days": ["20260501"],
                "weekend_days": ["20260502", "20260503"],
                "unknown_weekdays": [],
                "regular_class_day_count": 2,
                "approval_status": "학교 확인 필요",
            },
        ),
        (
            "trip2", "동암중", "20261006", "20261011", "20261007",
            {
                "regular_class_day_candidates": ["20261006"],
                "student_event_review_days": ["20261008"],
                "discretionary_closure_days": [],
                "calendar_public_holiday_days": ["20261009"],
                "weekend_days": ["20261010", "20261011"],
                "unknown_weekdays": ["20261007"],
                "regular_class_day_count": 1,
                "approval_status": "학교 확인 필요",
            },
        ),
    ):
        schedule = select_fields(
            fetch("SchoolSchedule", school, AA_FROM_YMD=start, AA_TO_YMD=end), CALENDAR_FIELDS
        )
        timetable = fetch(
            "misTimetable", school, GRADE="2", CLASS_NM="1", TI_FROM_YMD=start, TI_TO_YMD=end
        )
        evidence = {
            "학교": f"{school}학교 2학년 1반",
            "신청 기간": {"시작일": start, "종료일": end},
            "나이스 학사일정": schedule,
            "제공된 나이스 시간표": select_fields(
                (row for row in timetable if row["ALL_TI_YMD"] != partial_day), TIMETABLE_FIELDS
            ),
        }
        if partial_day:
            evidence["시간표 제공 범위"] = (
                f"{partial_day}의 학교 시간표 행을 전달받지 못한 상황으로 설정한 시연용 입력입니다."
            )
        yield {
            "id": case_id,
            "topic": "교외체험학습 신청 기간 수업일 후보 계산",
            "request": (
                f"{school} 2학년 1반이 {start}~{end} 교외체험학습을 신청하려고 합니다. "
                "시작일과 종료일을 포함해 정규수업일 후보, 학교와 확인할 학생 대상 행사·시험일, "
                "재량휴업 표기, 공휴일 표기, 주말, 확인이 필요한 평일을 구분해 주세요. "
                "날짜는 모두 8자리 문자열 배열로 오름차순 정렬하고, 해당 날짜가 없으면 빈 배열로 씁니다. "
                "승인과 공식 출석인정 일수는 학교가 확인합니다."
            ),
            "evidence": evidence,
            "format": output_fields,
            "expected": expected,
        }


def cases(fetch):
    yield from booking_cases(fetch)
    yield from trip_cases(fetch)
