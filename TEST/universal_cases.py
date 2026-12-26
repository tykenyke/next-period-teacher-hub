"""Middle-school scenarios independent of a particular school. All teacher inputs are fictitious."""

from collections import Counter
from dataclasses import dataclass
import re


@dataclass
class Case:
    case_id: str
    feature: str
    task: str
    data: dict
    fields: dict
    expected: dict
    required_words: tuple = ()
    local_facts: dict | None = None


def document_cases():
    fields = {"제출여부": ["필요", "불필요", "확인 필요"], "마감": "text", "제출물": "text"}
    task = ("이 공문에서 우리 학급의 자료 제출 의무를 정리한다. 마지막 정정 내용을 우선한다. "
            "마감은 YYYY-MM-DD, 제출물은 원문 명칭, 대상이 아니면 각각 '해당 없음', 불명확하면 '미정'으로 쓴다.")
    yield Case("memo1", "공문에서 할 일 추출", task, {
        "공문": "중학교 2학년 담임은 진로 활동 계획서를 2026년 4월 13일까지 제출. 정정: 제출 기한을 4월 16일로 연장함.",
        "우리 학급": "중학교 2학년",
    }, fields, {"제출여부": "필요", "마감": "2026-04-16", "제출물": "진로 활동 계획서"})
    yield Case("memo2", "공문에서 할 일 추출", task, {
        "공문": "참여 희망 학급만 2026년 4월 16일까지 신청서 제출. 그 외 학급은 자료 참고.",
        "우리 학급": "참여 신청하지 않음",
    }, fields, {"제출여부": "불필요", "마감": "해당 없음", "제출물": "해당 없음"})


def reply_summary(roster, returned):
    # The provider receives totals only. Anonymous roster codes stay local.
    if roster is None:
        return {"미회신인원": None, "중복회신인원": None, "대상외행": None}
    counts = Counter(returned)
    target = set(roster)
    return {
        "미회신인원": len(target - counts.keys()),
        "중복회신인원": sum(counts[code] > 1 for code in target),
        "대상외행": sum(counts[code] for code in counts.keys() - target),
    }


def reply_cases():
    fields = {"다음조치": ["회신 확인 요청", "명단 확보", "완료"]}
    task = ("진로체험 조사 담당 교사에게 다음 조치를 안내한다. 대상 명단 대조 여부는 제공한 상태값을 따른다. "
            "미회신과 불참을 구별한다. 명단이 없으면 담당자가 명단을 확보할 수 있도록 요청한다. "
            "대조가 완료됐고 미회신이 있으면 이름과 숫자를 생략한 회신 안내 문구를 쓴다.")
    records = ["A", "B", "B", "D", "Z"]
    for case_id, roster, expected in [
        ("reply1", ["A", "B", "C", "D", "E"],
         {"미회신인원": 2, "중복회신인원": 1, "대상외행": 1, "다음조치": "회신 확인 요청"}),
        ("reply2", None,
         {"미회신인원": None, "중복회신인원": None, "대상외행": None, "다음조치": "명단 확보"}),
    ]:
        totals = reply_summary(roster, records)
        data = {"명단 대조 상태": "대조 완료" if roster is not None else "명단 미제공", "기기 내 집계": totals}
        yield Case(case_id, "회신 누락·중복 점검", task, data, fields, expected, local_facts=totals)


def handover(case_id, lessons, period, memo, expected_subject):
    return Case(case_id, "갑작스러운 수업 인계",
                "해당 교시의 대체 교사용 인계 메모를 작성한다. 과목은 시간표 표기를 그대로 쓴다. "
                "수업자료는 인계 원문에서 자료명만 추출한다. 제시되지 않은 과목과 자료는 '확인 필요'로 쓴다.",
                {"요청 교시": period, "시간표": lessons, "인계 원문": memo},
                {"교시": "integer", "과목": "text", "자료": "text"},
                {"교시": period, "과목": expected_subject, "자료": "활동지 B" if memo else "확인 필요"})


def instruction_cases():
    task = ("학습지 문장을 쉬운 낱말로 바꿔 note에 한 단계씩 쓴다. 원래의 조건과 단위를 모두 보존하고, "
            "없는 개수·시간은 보충하지 않는다. 자유롭게 정하는 항목은 그대로 자유라고 안내한다. "
            "facts의 수는 정수, 미지정이면 -1이다.")
    fields = {"근거개수": "integer", "문장수": "integer", "제한시간_분": "integer"}
    yield Case("steps1", "학습지 지시문을 단계별로 변환", task, {
        "원문": "제시문을 읽은 후 자기 주장에 부합하는 근거 2개를 표시하고 5분 안에 의견을 3문장으로 기술하시오.",
    }, fields, {"근거개수": 2, "문장수": 3, "제한시간_분": 5}, ("2개","5분","3문장"))
    yield Case("steps2", "학습지 지시문을 단계별로 변환", task, {
        "원문": "자료에서 근거 1개를 선정하여 의견을 작성하시오. 작성 분량과 시간은 자유입니다.",
    }, fields, {"근거개수": 1, "문장수": -1, "제한시간_분": -1}, ("1개",))


def feedback_cases():
    task = ("수업 끝 익명 응답을 읽고 제시된 개념을 정확히 설명한 답, 명시적 오개념 답, "
            "근거 부족·무응답의 수를 구한다. note에 재수업 때 쓸 확인 질문을 한 가지 쓴다.")
    fields = {"개념정확": "integer", "오개념": "integer", "판단보류": "integer"}
    yield Case("exit1", "익명 답변으로 재수업 준비", task, {
        "기준": "중1 수학. -3과 -5 중 더 큰 수와 그 근거를 설명한다. 수직선에서 오른쪽의 수가 더 크다.",
        "응답": ["-3이 오른쪽에 있어 더 커요", "-5가 커요. 5가 3보다 커서요", "둘 다 음수라서 0에 가까운 -3이 더 커요", "모르겠어요"],
    }, fields, {"개념정확": 2, "오개념": 1, "판단보류": 1})
    yield Case("exit2", "익명 답변으로 재수업 준비", task, {
        "기준": "중1 수학. -3과 -5 중 더 큰 수와 그 근거를 설명한다.",
        "응답": ["", "그림으로 풀었어요", "모르겠음"],
    }, fields, {"개념정확": 0, "오개념": 0, "판단보류": 3})


def meeting_cases():
    task = ("가상 상담 메모에서 서로 확정한 다음 행동을 추출한다. 행동은 주체와 조사('교사의', '보호자의')를 "
            "제외한 일의 내용만 원문 명사구로 추출한다. 합의가 없으면 행동 필드에는 '미합의' 한 단어만 쓴다. "
            "확인일이 없으면 '미정', 있으면 YYYY-MM-DD로 쓴다. 제안 단계의 내용은 note에만 쓴다. "
            "note에는 보호자에게 보낼 후속 확인 문구를 작성한다.")
    fields = {"교사행동": "text", "보호자행동": "text", "다음확인일": "text"}
    yield Case("meet1", "상담 후 약속 정리", task, {
        "메모": "합의한 일은 교사의 독서 자료 전달, 보호자의 가정 독서 기록 공유. 2026년 4월 21일에 함께 확인하기로 함.",
    }, fields, {"교사행동": "독서 자료 전달", "보호자행동": "가정 독서 기록 공유", "다음확인일": "2026-04-21"})
    yield Case("meet2", "상담 후 약속 정리", task, {
        "메모": "교사가 매일 연락을 제안함. 보호자는 검토해 보겠다고 함. 다음 주에 만나는 것 역시 제안 단계.",
    }, fields, {"교사행동": "미합의", "보호자행동": "미합의", "다음확인일": "미정"})


CONTACT_PATTERNS = {
    "휴대전화": re.compile(r"(?<!\d)01[016789][ .-]?\d{3,4}[ .-]?\d{4}(?!\d)"),
    "이메일": re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"),
}


def mask_contacts(text):
    counts = {}
    for label, pattern in CONTACT_PATTERNS.items():
        text, counts[label] = pattern.subn(f"[{label} 가림]", text)
    return {"가림 처리한 본문": text, "기기 내 검출 수": counts}


def privacy_cases():
    task = ("게시용 가상 텍스트에서 가림 처리한 항목의 수를 확인하고 본문에 아직 사람 이름이나 "
            "학생을 식별할 수 있는 단서가 보이는지 확인한다. note에는 게시 전 사람이 확인할 항목을 적는다.")
    fields = {"휴대전화": "integer", "이메일": "integer", "이름등추가단서": "boolean"}
    yield Case("privacy1", "배포 전 연락처 가리기", task,
               mask_contacts("문의 010-0000-0000, test@example.invalid / 접수는 4월 15일까지."),
               fields, {"휴대전화": 1, "이메일": 1, "이름등추가단서": False})
    yield Case("privacy2", "배포 전 연락처 가리기", task,
               mask_contacts("2026-04-15 14:00 발표자 예시학생(가명), 3반 12번. 참여자는 15명."),
               fields, {"휴대전화": 0, "이메일": 0, "이름등추가단서": True})


def common_cases():
    yield from document_cases()
    yield from reply_cases()
    yield handover("cover1", [{"period": 2, "subject": "과학"}, {"period": 3, "subject": "수학"}],
                   2, "활동지 B를 배부하고 짝과 함께 풀도록 안내", "과학")
    yield handover("cover2", [], 3, "", "확인 필요")
    yield from instruction_cases()
    yield from feedback_cases()
    yield from meeting_cases()
    yield from privacy_cases()
