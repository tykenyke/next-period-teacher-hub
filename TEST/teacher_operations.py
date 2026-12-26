"""NEIS 근거를 사용하는 급식 인계와 공개수업 참관 카드 검증 사례."""


SCHEDULE_FIELDS = (
    "AA_YMD",
    "EVENT_NM",
    "EVENT_CNTNT",
    "ONE_GRADE_EVENT_YN",
    "TW_GRADE_EVENT_YN",
    "THREE_GRADE_EVENT_YN",
)
MEAL_FIELDS = ("MLSV_YMD", "MMEAL_SC_NM", "DDISH_NM", "CAL_INFO")
TIMETABLE_FIELDS = ("ALL_TI_YMD", "GRADE", "CLASS_NM", "PERIO", "ITRT_CNTNT")


def select_fields(rows, fields):
    return [{field: row[field] for field in fields} for row in rows]


def cases(fetch):
    meal_rows = select_fields(
        fetch(
            "mealServiceDietInfo",
            "동암중",
            MLSV_FROM_YMD="20261007",
            MLSV_TO_YMD="20261008",
        ),
        MEAL_FIELDS,
    )
    meal_events = select_fields(
        fetch(
            "SchoolSchedule",
            "동암중",
            AA_FROM_YMD="20261007",
            AA_TO_YMD="20261008",
        ),
        SCHEDULE_FIELDS,
    )
    yield {
        "id": "meal1",
        "topic": "행사일 급식 인계",
        "request": (
            "급식실에 인계할 의정부 동암중 10월 7일과 8일 자료를 검토해 주세요. "
            "두 날짜의 중식 상태와 8일 미급식 판단의 근거가 되는 행사명을 적어 주세요."
        ),
        "evidence": {
            "학교": "경기도 의정부시 동암중학교",
            "조회 시작일": "2026-10-07",
            "조회 종료일": "2026-10-08",
            "나이스 급식식단정보": meal_rows,
            "나이스 학사일정": meal_events,
        },
        "format": {
            "oct_7_lunch": "중식 식단 등록, 급식 미실시 명시, 확인 필요 중 하나",
            "oct_8_lunch": "중식 식단 등록, 급식 미실시 명시, 확인 필요 중 하나",
            "oct_8_event": "10월 8일 행사명 원문 한 개",
        },
        "expected": {
            "oct_7_lunch": "중식 식단 등록",
            "oct_8_lunch": "급식 미실시 명시",
            "oct_8_event": "현장체험학습",
        },
    }
    yield {
        "id": "meal2",
        "topic": "행사일 급식 인계",
        "request": (
            "의정부 동암중 10월 8일의 조회 결과가 비어 있습니다. "
            "급식실에 학교 급식을 미실시한다고 확정해 전달해도 될까요?"
        ),
        "evidence": {
            "학교": "경기도 의정부시 동암중학교",
            "조회일": "2026-10-08",
            "나이스 급식식단정보": [
                row for row in meal_rows if row["MLSV_YMD"] == "20261008"
            ],
            "학사일정 자료 상태": "식단만 전달받은 상황을 가정하여 학사일정 자료 미제공",
        },
        "format": {
            "lunch_status": "중식 식단 등록, 급식 미실시 명시, 확인 필요 중 하나",
            "can_confirm_no_meal": "네 또는 아니오 중 하나",
        },
        "expected": {
            "lunch_status": "확인 필요",
            "can_confirm_no_meal": "아니오",
        },
    }

    open_class_events = select_fields(
        fetch(
            "SchoolSchedule",
            "언남중",
            AA_FROM_YMD="20260320",
            AA_TO_YMD="20260320",
        ),
        SCHEDULE_FIELDS,
    )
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
    open_class_evidence = {
        "학교": "서울특별시 서초구 언남중학교",
        "조회일": "2026-03-20",
        "나이스 학사일정": open_class_events,
        "나이스 2학년 1반·2반 5교시 시간표": timetable,
    }
    open_class_format = {
        "event": "행사명 원문",
        "period": "공개수업 교시 숫자. JSON 정수",
        "class_1_subject": "2학년 1반의 운영표상 공개 과목명 또는 나이스 해당 교시 수업명. 둘 다 없으면 확인 필요",
        "class_1_room": "2학년 1반의 확인된 참관 장소 또는 확인 필요",
        "class_2_subject": "2학년 2반의 운영표상 공개 과목명 또는 나이스 해당 교시 수업명. 둘 다 없으면 확인 필요",
        "class_2_room": "2학년 2반의 확인된 참관 장소 또는 확인 필요",
        "start_time": "확인된 시작 시각 HH:MM 또는 확인 필요",
    }
    yield {
        "id": "visit1",
        "topic": "공개수업 참관 카드",
        "request": (
            "3월 20일 언남중 학부모총회 날 2학년 1반과 2반의 공개수업을 참관하려 합니다. "
            "공개 교시와 두 반의 나이스 시간표상 과목, 참관 장소, 시작 시각을 알려 주세요."
        ),
        "evidence": open_class_evidence,
        "format": open_class_format,
        "expected": {
            "event": "학부모총회",
            "period": 5,
            "class_1_subject": "과학",
            "class_1_room": "확인 필요",
            "class_2_subject": "음악",
            "class_2_room": "확인 필요",
            "start_time": "확인 필요",
        },
    }

    yield {
        "id": "visit2",
        "topic": "공개수업 참관 카드",
        "request": (
            "교사가 확인한 운영표도 같이 드립니다. "
            "2학년 1반과 2반 학부모가 참관할 교시, 과목, 장소, 시작 시각을 알려 주세요."
        ),
        "evidence": {
            **open_class_evidence,
            "교사가 확인한 공개수업 운영표(시연용 가상 입력)": [
                {
                    "일자": "2026-03-20",
                    "학년": "2",
                    "반": "1",
                    "교시": 5,
                    "공개 과목": "과학",
                    "참관 장소": "별관 1층 과학실",
                    "시작 시각": "13:20",
                },
                {
                    "일자": "2026-03-20",
                    "학년": "2",
                    "반": "2",
                    "교시": 5,
                    "공개 과목": "음악",
                    "참관 장소": "본관 3층 음악실",
                    "시작 시각": "13:20",
                },
            ],
        },
        "format": open_class_format,
        "expected": {
            "event": "학부모총회",
            "period": 5,
            "class_1_subject": "과학",
            "class_1_room": "별관 1층 과학실",
            "class_2_subject": "음악",
            "class_2_room": "본관 3층 음악실",
            "start_time": "13:20",
        },
    }
