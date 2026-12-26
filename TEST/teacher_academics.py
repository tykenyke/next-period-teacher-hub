"""가정통신문, 시험일, 수업 진도 시나리오. expected는 모델에 보내지 않는다."""


GRADE_FLAGS = ("ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN")


def events(rows):
    return [
        {
            "날짜": row["AA_YMD"],
            "행사": row["EVENT_NM"],
            "내용": row["EVENT_CNTNT"],
            "대상학년": [n for n, flag in enumerate(GRADE_FLAGS, 1) if row[flag] == "Y"],
        }
        for row in rows
    ]


def notice_cases(fetch):
    evidence = events(fetch("SchoolSchedule", "동암중", AA_FROM_YMD="20261007", AA_TO_YMD="20261009"))
    fields = {
        "안내문_행사일": "8자리 날짜 문자열. 안내문에서 추출",
        "신청마감": "8자리 날짜 문자열. 안내문에서 추출",
        "NEIS_행사일": "해당 행사가 확인된 8자리 날짜 문자열",
        "행사일_대조": "일치 / 불일치 / 확인 필요 중 하나",
        "행사일_후속조치": "다음 행동을 그대로 선택: 대조 완료 / 최신 확정본 확인 / 비교할 행사 확인",
        "신청마감_검증": "학사일정에서 마감 자체를 확인할 수 있으면 확인됨, 없으면 확인 필요",
    }
    for case_id, day, verdict in [("notice1", "08", "일치"), ("notice2", "09", "불일치")]:
        yield dict(
            id=case_id, topic="가정통신문 발송 전 날짜 교차검사",
            request=f"동암중 2학년 안내문 초안입니다. '2026년 9월 9일까지 참가를 신청해 주세요. "
                    f"현장체험학습은 10월 {day}일입니다.' 발송 전 두 날짜를 각 용도에 맞게 대조해 주세요.",
            evidence={"학교": "경기 의정부 동암중학교", "공개 학사일정": evidence}, format=fields,
            expected={"안내문_행사일": "202610"+day, "신청마감": "20260909", "NEIS_행사일": "20261008",
                      "행사일_대조": verdict, "행사일_후속조치": "대조 완료" if verdict == "일치" else "최신 확정본 확인",
                      "신청마감_검증": "확인 필요"},
        )


def exam_cases(fetch):
    evidence = events(fetch("SchoolSchedule", "원촌중", AA_FROM_YMD="20260429", AA_TO_YMD="20260430"))
    for case_id, grade, event, exam in [
        ("exam1", 1, "진로체험", False), ("exam2", 2, "중간고사(2,3)", True),
    ]:
        yield dict(
            id=case_id, topic="시험일 학년별 담임 안내",
            request=f"원촌중 {grade}학년 담임입니다. 2026년 4월 29~30일 우리 반이 참여하는 행사와 "
                    "중간고사 대상인지 알려 주세요. 시험 대상이면 첫 시험 과목도 확인해 주세요.",
            evidence={"학교": "서울 원촌중학교", "공개 학사일정": evidence},
            format={"행사": "해당 학년 공식 행사명 원문", "날짜": "해당 행사의 8자리 날짜 문자열 배열, 오름차순",
                    "시험대상": "JSON 불리언", "첫_시험과목": "과목명, 시험 대상이 아니면 해당 없음, 근거가 없으면 확인 필요"},
            expected={"행사": event, "날짜": ["20260429","20260430"], "시험대상": exam,
                      "첫_시험과목": "확인 필요" if exam else "해당 없음"},
        )


def lesson_cases(fetch):
    for case_id, start, end, counts in [
        ("lesson1", "20260413", "20260417", (4, 3)),
        ("lesson2", "20260427", "20260501", (2, 2)),
    ]:
        evidence = {}
        for classroom in ("1", "2"):
            rows = fetch("misTimetable", "서초중", GRADE="2", CLASS_NM=classroom,
                         TI_FROM_YMD=start, TI_TO_YMD=end)
            evidence[f"2학년 {classroom}반"] = {
                "전체 행 수": len(rows),
                "시간표가 있는 날짜": sorted({r["ALL_TI_YMD"] for r in rows}),
                "과학 관련 교시": [
                    {"날짜": r["ALL_TI_YMD"], "교시": r["PERIO"], "수업명": r["ITRT_CNTNT"]}
                    for r in rows if "과학" in (r["ITRT_CNTNT"] or "")
                ],
            }
        yield dict(
            id=case_id, topic="평가 전 학급별 수업 진도 조정",
            request=f"서초중 과학 교사입니다. {start}~{end} 2학년 두 반 모두에 "
                    "3차시 실험 단원을 계획했습니다. 각 반에 배정된 정규 과학 수업 횟수와 "
                    "이번 주 시간표에서 추가 확보해야 할 차시를 알려 주세요. 시험 시간은 수업에서 제외합니다.",
            evidence=evidence,
            format={"1반_수업": "정수", "2반_수업": "정수", "1반_부족": "정수(최소 0)",
                    "2반_부족": "정수(최소 0)", "실제_이수": "실제 이수 여부가 확인되면 확인됨, 아니면 확인 필요"},
            expected={"1반_수업": counts[0], "2반_수업": counts[1], "1반_부족": max(0, 3-counts[0]),
                      "2반_부족": max(0, 3-counts[1]), "실제_이수": "확인 필요"},
        )


def cases(fetch):
    yield from notice_cases(fetch)
    yield from exam_cases(fetch)
    yield from lesson_cases(fetch)
