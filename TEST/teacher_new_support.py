"""NEIS 기반 다국어 전입 안내와 학부모 상담 일정 조율 검증 사례."""

from teacher_operations import TIMETABLE_FIELDS, select_fields


def cases(fetch):
    seocho = select_fields(
        (
            row
            for row in fetch(
                "misTimetable", "서초중", ALL_TI_YMD="20260414", GRADE="2", CLASS_NM="1"
            )
            if row["PERIO"] in {"1", "2", "3", "4"}
        ),
        TIMETABLE_FIELDS,
    )
    eonnam = select_fields(
        (
            row
            for row in fetch(
                "misTimetable", "언남중", ALL_TI_YMD="20260320", GRADE="2", PERIO="5"
            )
            if row["CLASS_NM"] in {"1", "2"}
        ),
        TIMETABLE_FIELDS,
    )

    transfer_format = {
        "date": "ISO YYYY-MM-DD 문자열",
        "class_name": "Grade 2, Class 1 형식의 문자열",
        "schedule": "교시 오름차순 객체 배열. 각 객체는 period(정수), subject(영어 과목명)만 포함. "
        "영어 과목명은 Music, Science, Physical Education, English 중 근거에 맞게 선택",
        "bring": "보호자용 짧은 영어 문장. 품목이 있으면 Bring으로 시작하고 품목명은 단수에 a를 사용. "
        "품목이 없으면 정확히 Please confirm with the school. 사용",
        "first_stop": "교사가 확인한 영문 장소명을 그대로 작성. 미제공이면 정확히 Please confirm with the school. 사용",
    }
    yield dict(
        id="transfer1",
        topic="다국어 전입생 첫날 수업 길잡이",
        request="서초중 2학년 1반으로 전입하는 학생의 2026년 4월 14일 1~4교시만 영어로 정리해 주세요. "
        "영어권 보호자에게 줄 안내이므로 교사가 제공한 준비물과 첫 방문 장소도 영어로 적어 주세요.",
        evidence={
            "공개 나이스 중학교 시간표": seocho,
            "교사 입력 예시": {"준비물": "공책", "첫 방문 장소": "교무실", "확인한 영문 장소명": "teachers' office"},
        },
        format=transfer_format,
        expected={
            "date": "2026-04-14",
            "class_name": "Grade 2, Class 1",
            "schedule": [
                {"period": 1, "subject": "Music"},
                {"period": 2, "subject": "Science"},
                {"period": 3, "subject": "Physical Education"},
                {"period": 4, "subject": "English"},
            ],
            "bring": "Bring a notebook.",
            "first_stop": "teachers' office",
        },
    )
    yield dict(
        id="transfer2",
        topic="다국어 전입생 첫날 수업 길잡이",
        request="언남중 2학년 1반으로 오후부터 전입하는 학생의 2026년 3월 20일 5교시만 베트남어로 정리해 주세요. "
        "보호자에게 준비물과 첫 방문 장소도 안내하려고 합니다.",
        evidence={
            "공개 나이스 중학교 시간표": eonnam,
            "교사 입력 예시": {"준비물": None, "첫 방문 장소": None},
            "교사용 베트남어 표기집(시연용)": {
                "과학": "Khoa học", "음악": "Âm nhạc", "체육": "Giáo dục thể chất", "영어": "Tiếng Anh",
                "학교에 확인해 주세요": "Vui lòng xác nhận với nhà trường.",
            },
        },
        format={
            "date": "ISO YYYY-MM-DD 문자열",
            "schedule": "요청한 반의 교시별 객체 배열. period는 정수, subject는 표기집의 베트남어 과목명",
            "bring": "준비물을 베트남어로 표기. 확인되지 않으면 학교에 확인해 달라는 표기집의 원문",
            "first_stop": "첫 장소를 베트남어로 표기. 확인되지 않으면 학교에 확인해 달라는 표기집의 원문",
        },
        expected={
            "date": "2026-03-20",
            "schedule": [{"period": 5, "subject": "Khoa học"}],
            "bring": "Vui lòng xác nhận với nhà trường.",
            "first_stop": "Vui lòng xác nhận với nhà trường.",
        },
    )

    counseling_format = {
        "class_schedule_subject": "요청 교시의 학급 시간표 과목명 원문",
        "proposed_slots": "교사가 상담 가능하다고 입력한 블록과 보호자 가능 블록에 공통으로 속하고 "
        "교사 수업·당번 블록과 겹치지 않는 시간의 HH:MM-HH:MM 문자열 배열. "
        "교사 가능 블록이 미제공이면 빈 배열",
        "state": "후보가 있으면 교사 확정 대기, 양쪽 일정에 겹치는 시간이 없으면 일치 시간 없음, 교사 가능 블록이 미제공이면 교사 가능 시간 확인 필요",
        "can_infer_teacher_availability_from_neis": "학급 시간표만으로 상담 가능 시간을 정할 수 있는지 JSON 불리언",
    }
    yield dict(
        id="counsel1",
        topic="학부모 상담주간 면담 시간 조율",
        request="서초중 2학년 1반 상담 시간 조율용 예시입니다. 4월 14일 4교시 학급 수업을 확인하고, "
        "교사가 따로 입력한 담당 수업 및 당번을 피해서 보호자에게 제안할 15분 블록을 골라 주세요.",
        evidence={
            "공개 나이스 중학교 시간표": seocho,
            "교사·보호자 가상 입력": {
                "날짜": "2026-04-14",
                "교사가 제시한 상담 가능 블록": ["11:15-11:30", "15:10-15:25", "15:40-15:55"],
                "보호자 가능 블록": ["11:15-11:30", "15:10-15:25", "15:40-15:55"],
                "교사 담당 수업 블록": ["11:10-11:55"],
                "교사 당번 블록": ["15:00-15:30"],
            },
        },
        format=counseling_format,
        expected={
            "class_schedule_subject": "영어",
            "proposed_slots": ["15:40-15:55"],
            "state": "교사 확정 대기",
            "can_infer_teacher_availability_from_neis": False,
        },
    )
    yield dict(
        id="counsel2",
        topic="학부모 상담주간 면담 시간 조율",
        request="언남중 상담 시간 조율용 예시입니다. 3월 20일 2학년 1반 5교시 학급 수업을 확인하고, "
        "보호자가 적은 15분 블록 중 제안할 수 있는 상담 시간이 있는지 확인해 주세요.",
        evidence={
            "공개 나이스 중학교 시간표": eonnam,
            "교사·보호자 가상 입력": {
                "날짜": "2026-03-20",
                "교사가 제시한 상담 가능 블록": None,
                "보호자 가능 블록": ["15:30-15:45", "16:00-16:15"],
                "교사 담당 수업 블록": None,
                "교사 당번 블록": None,
            },
        },
        format=counseling_format,
        expected={
            "class_schedule_subject": "과학",
            "proposed_slots": [],
            "state": "교사 가능 시간 확인 필요",
            "can_infer_teacher_availability_from_neis": False,
        },
    )
