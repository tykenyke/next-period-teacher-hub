"""학급 조회와 분리된 학습지. 문제만 학생용 지면에 놓고 해설은 따로 보관한다."""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from language import Unavailable, WorksheetItem, has_sensitive, resolve
from school import Level

TIERS = ("기초", "표준", "심화")
MAX_PER_PAGE = 6


class WorksheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    level: Level
    grade: int = Field(ge=1, le=6)
    subject: str = Field(min_length=1, max_length=24)
    unit: str = Field(min_length=1, max_length=60)
    content: str = Field(min_length=1, max_length=1200)
    difficulty: Literal["기초", "표준", "심화", "혼합"]
    pages: int = Field(ge=1, le=10)
    count: int = Field(ge=1, le=40)
    ai: bool = False

    @model_validator(mode="after")
    def check(self):
        if self.level == "middle" and self.grade > 3:
            raise ValueError("중학교는 1~3학년 중에서 선택하세요.")
        if not self.pages <= self.count <= self.pages * MAX_PER_PAGE:
            raise ValueError("한 쪽에 1~6문제씩 들어가도록 쪽수와 문제 수를 조정하세요.")
        if not self.topics:
            raise ValueError("주요 내용을 한 가지 이상 적어 주세요.")
        return self

    @property
    def topics(self):
        return list(dict.fromkeys(s.strip() for s in re.split(r"[,\n，]+", self.content) if s.strip()))

    @property
    def tiers(self):
        if self.difficulty != "혼합":
            return [self.difficulty] * self.count
        if self.count == 1:
            return ["표준"]
        return [TIERS[round(2 * i / (self.count - 1))] for i in range(self.count)]


def item(question, answer, explanation):
    return WorksheetItem(question=question, answer=str(answer), explanation=explanation)


def fraction_product(i, tier, topic):
    """정확한 유리수 연산으로 몫·곱과 약분된 답을 만든다."""
    divide = "나눗셈" in topic
    if divide == ("곱셈" in topic):
        divide = i % 4 >= 2
    a = Fraction(1 + i % 4, (1 + i % 4) * (1 + i // 4) + 1)
    b = Fraction(1 + (2*i) % 5, 3 + (2*i) % 5 + i // 5)
    if i % 4 in (1, 2) and tier != 2:
        b = Fraction(2 + i % 3)
    if tier == 2:
        a += 1
    op = "÷" if divide else "×"
    factor = 1 / b if divide else b
    answer = a * factor
    proof = (f"나누는 수를 뒤집어 곱합니다. " if divide else "분자끼리, 분모끼리 곱합니다. ")
    proof += f"{a} × {factor} = {answer}"
    if tier == 2:
        return item(f"□에 알맞은 수와 풀이 과정을 쓰세요.  □ {op} {b} = {answer}", a,
                    f"반대로 계산합니다. {answer} {'×' if divide else '÷'} {b} = {a}")
    if tier == 1 and divide:
        prompt = f"길이가 {a} m인 끈을 {b} m씩 나누면 몇 묶음에 해당하나요? 분수로 나타내도 됩니다."
    elif tier == 1:
        prompt = f"한 병에 {a} L씩 담습니다. {b}병에 담기는 양은 몇 L인가요?"
    else:
        prompt = f"다음 식의 값을 구하세요.  {a} {op} {b}"
    return item(prompt, answer, proof)


def fractions(i, tier, topic):
    """분모가 같은 진분수. 합은 1보다 작고 차는 항상 양수이다."""
    minus = "뺄셈" in topic and "덧셈" not in topic
    if ("뺄셈" in topic) == ("덧셈" in topic):
        minus = i % 2 == 1
    d = (5, 8, 10)[tier] + i // 3
    a = 1 + i % 3
    b = 1 + (i // 3) % (d - a - 1)
    total = a + b
    left, right = (total, a) if minus else (a, total)
    op = "-" if minus else "+"
    expression = f"{left}/{d} {op} {b}/{d}"
    action = "에서" if minus else "에"
    why = f"크기가 1/{d}인 조각 {left}개{action} {b}개를 {'빼면' if minus else '더하면'} {right}개가 됩니다."
    if "뺄셈" in topic and "덧셈" in topic:
        return item(f"다음 식의 값을 구하고 분모가 그대로인 까닭을 쓰세요.  {a}/{d} + {b}/{d} - 1/{d}",
                    f"{total-1}/{d}", f"한 조각의 크기는 모두 같습니다. 분자만 계산하면 {a} + {b} - 1 = {total-1}입니다.")
    if tier == 0:
        return item(f"{expression}의 값을 구하세요.", f"{right}/{d}", why)
    if tier == 1:
        situation = (f"길이가 {left}/{d} m인 리본에서 {b}/{d} m만큼 잘랐습니다. 남은 길이는 몇 m인가요?" if minus else
                     f"병에 물이 {left}/{d} L 있습니다. {b}/{d} L 더 부으면 모두 몇 L인가요?")
        return item(situation, f"{right}/{d} {'m' if minus else 'L'}", f"{expression} = {right}/{d}. {why}")
    return item(f"{left}/{d} {op} □/{d} = {right}/{d}입니다. □에 들어갈 수를 구하고 이유를 쓰세요.",
                b, f"같은 분모는 그대로 두고 분자만 계산합니다. {left} {op} □ = {right}이므로 □ = {b}입니다.")


def linear(i, tier, topic):
    a = 2 + i % 8
    b = 1 + (i * 3) % 5
    if tier and i % 2:
        a = -a
    if tier == 2 or (tier and i % 3 == 0):
        b = -b
    sign = "+" if b > 0 else "-"
    expr = f"y = {a}x {sign} {abs(b)}"
    x = 2 + i % 4
    y = a * x + b
    if "·" in topic:
        goals = []
        if "기울기" in topic:
            goals.append(("기울기", a))
        if "절편" in topic:
            goals.append(("y절편", b))
        if "함숫값" in topic or "함수값" in topic:
            goals.append((f"x = {x}일 때의 함숫값", y))
        if len(goals) > 1:
            labels = ", ".join(k for k, _ in goals)
            answers = ", ".join(str(v) for _, v in goals)
            return item(f"일차함수 {expr}에 대하여 다음을 차례대로 구하세요.  {labels}",
                        answers, f"x의 계수는 {a}, 상수항은 {b}입니다. x = {x}일 때 y = {y}입니다.")
    if "기울기" in topic:
        if tier == 0:
            return item(f"일차함수 {expr}의 기울기를 쓰세요.", a, f"x의 계수가 기울기이므로 답은 {a}입니다.")
        if tier == 1:
            return item(f"점 (0, {b})와 ({x}, {y})를 지나는 직선의 기울기를 구하세요.", a,
                        f"기울기는 y의 증가량을 x의 증가량으로 나눈 값입니다. {a*x} ÷ {x} = {a}")
        return item(f"({x}, {y}), ({x+2}, {y+2*a})를 지나는 직선의 기울기와 식을 차례로 구하세요.",
                    f"{a}, {expr}", f"기울기는 {2*a} ÷ 2 = {a}입니다. 첫 점을 대입하면 y절편은 {b}입니다.")
    if "절편" in topic:
        if tier == 0:
            return item(f"일차함수 {expr}의 y절편을 쓰세요.", b, f"x = 0일 때 y = {b}입니다.")
        if tier == 1:
            return item(f"일차함수 y = {a}x + b의 그래프가 점 ({x}, {y})를 지날 때 y절편을 구하세요.", b,
                        f"점의 좌표를 대입하면 {y} = {a*x} + b이므로 b = {b}입니다.")
        return item(f"직선 ℓ은 점 ({x}, {y})를 지납니다. ℓ의 기울기와 {expr}의 기울기의 합이 0일 때 ℓ의 y절편을 구하세요.",
                    y + a*x, f"새 기울기는 {-a}입니다. {y} = {-a*x} + b이므로 b = {y+a*x}입니다.")
    if tier == 0:
        return item(f"일차함수 {expr}에서 x = {x}일 때 y의 값을 구하세요.", y, f"x에 {x} 대입 → {a} × {x} + {b} = {y}")
    if tier == 1:
        return item(f"일차함수 {expr}에서 y = {y}일 때 x의 값을 구하세요.", x, f"상수항을 이항하면 {a}x = {a*x}입니다. 따라서 x = {x}입니다.")
    return item(f"일차함수 {expr}에서 x가 {x}에서 {x+3}으로 변할 때 함숫값의 변화량을 두 방법으로 구하세요.",
                3*a, f"두 함숫값의 차는 {y+3*a} - ({y}) = {3*a}입니다. 기울기에 3을 곱해도 같습니다.")


# 교사가 입력한 개념에서 답을 임의로 추론하지 않는 서술형 문항과 채점 기준.
PROMPTS = (
    (("배운 뜻을 쉬운 말로 한 문장으로 쓰세요.", "핵심 특징을 자기 말로 정확히 썼는지 확인하세요."),
     ("떠오르는 예를 하나 적고 어떤 점이 닮았는지 쓰세요.", "예와 핵심 내용의 연결이 맞는지 확인하세요."),
     ("그림이나 기호로 나타내고 중요한 부분에 이름을 붙이세요.", "그림과 붙인 이름이 배운 내용에 맞는지 확인하세요."),
     ("가장 중요한 낱말 두 개를 골라 뜻을 쓰세요.", "두 낱말의 뜻이 단원에서 쓰인 뜻과 맞아야 합니다."),
     ("친구에게 낼 짧은 퀴즈 하나와 답을 적으세요.", "질문과 답이 서로 맞고 핵심 내용을 다뤘는지 확인하세요.")),
    (("생활 속 예를 들고 이 내용과 어떻게 이어지는지 설명하세요.", "주어진 예에 배운 내용을 적용한 과정이 드러나야 합니다."),
     ("알맞은 예와 알맞지 않은 예를 하나씩 적고 구별한 기준을 쓰세요.", "두 예가 같은 기준으로 구분되는지 확인하세요."),
     ("처음 배우는 친구를 위해 핵심을 두 단계로 나누어 설명하세요.", "순서가 자연스럽고 핵심 내용이 빠지지 않아야 합니다."),
     ("헷갈리기 쉬운 부분 한 가지를 고르고 확인하는 방법을 쓰세요.", "어려운 점과 확인 방법이 구체적으로 연결되어야 합니다."),
     ("관련된 다른 개념을 하나 고르고 공통점과 차이점을 쓰세요.", "비교 기준이 같고 공통점과 차이점이 모두 있어야 합니다.")),
    (("조건 한 가지가 바뀌면 결과가 어떻게 달라질지 근거를 들어 예측하세요.", "바꾼 조건과 결과 사이에 타당한 근거가 있어야 합니다."),
     ("틀리기 쉬운 설명을 하나 만들고 반례를 들어 바로잡으세요.", "반례가 잘못된 설명을 반박하고 수정한 설명은 정확해야 합니다."),
     ("같은 내용을 서로 다른 두 방법으로 설명하고 장단점을 비교하세요.", "핵심은 같되 방법에 따라 무엇이 달라지는지 확인하세요."),
     ("스스로 탐구 질문을 만들고 답을 확인하기 위한 자료와 절차를 쓰세요.", "질문에 맞는 자료와 실행 가능한 확인 절차가 필요합니다."),
     ("한 가지 주장을 세우고 근거 두 가지와 주장의 한계를 제시하세요.", "근거가 서로 다르고 결론이 성립하는 범위를 밝혀야 합니다.")),
)
YOUNG = (
    ("떠오르는 것을 하나 그려 보세요.", "생각나는 낱말을 말풍선에 써 보세요.", "배운 것을 짧게 한 줄로 써 보세요."),
    ("우리 반에서 볼 수 있는 예를 그리고 그 까닭을 쓰세요.", "친구에게 알려 줄 예를 하나 찾아보세요.", "닮은 것과 다른 것을 하나씩 찾아보세요."),
    ("친구가 틀리기 쉬운 점을 하나 찾아 바르게 고쳐 보세요.", "두 가지 예를 들고 무엇이 다른지 써 보세요.", "나만의 문제를 만들고 답을 어떻게 찾았는지 써 보세요."),
)


def practice(p, i, tier, topic, turn):
    term, sep, meaning = topic.replace("：", ":").partition(":")
    term, meaning = term.strip(), meaning.strip()
    if sep and term and meaning and len(term) <= 35 and len(meaning) <= 70:
        if turn == 0:
            if tier == 0:
                return item(f"다음 설명에 알맞은 말은 무엇인가요?  {meaning}", term, f"핵심 뜻은 ‘{meaning}’입니다.")
            instruction = "뜻을 쓰세요." if tier == 1 else "뜻을 쓰고 적절한 예를 들어 설명하세요."
            return item(f"‘{term}’의 {instruction}", meaning, "핵심 뜻과 맞는지 확인하고 자기 말로 설명한 답도 인정합니다.")
        topic = term
    clean = re.sub(r"\s", "", topic)
    if "수학" in p.subject:
        if "분수" in p.unit and any(k in clean + p.unit for k in ("곱셈", "나눗셈", "곱하기", "나누기", "×", "÷")):
            if not re.search("곱|나눗|나누|×|÷", topic):
                topic = p.unit
            return fraction_product(i, tier, topic.replace("곱하기","곱셈").replace("나누기","나눗셈")
                                   .replace("×","곱셈").replace("÷","나눗셈"))
        operations = {"덧셈", "뺄셈", "분모가같은분수의덧셈", "분모가같은분수의뺄셈",
                      "분모가같은분수의덧셈과뺄셈", "동분모분수의덧셈", "동분모분수의뺄셈"}
        if "분수" in p.unit and "다른" not in p.unit and set(clean.split("·")) <= operations:
            return fractions(i, tier, topic)
        goals = {"기울기", "y절편", "함숫값", "함수값", "일차함수의기울기", "일차함수의y절편"}
        if "일차함수" in p.unit and set(clean.split("·")) <= goals:
            return linear(i, tier, topic)
    young = p.level == "elementary" and p.grade <= 2
    bank = YOUNG[tier] if young else PROMPTS[tier]
    scene = ("", "짝 활동", "수업 마무리", "학급 게시판", "동생에게 설명하기", "모둠 발표", "복습 카드",
             "생각 공책", "학급 퀴즈", "배움 일기", "전시회", "친구의 질문", "발표 자료", "도전 과제")
    slot = turn // len(bank)
    context = scene[slot] + " · " if slot else ""
    prompt, rubric = ((bank[turn % len(bank)], "배운 내용과 맞는 예, 그림 또는 자기 말로 표현했는지 확인하세요.")
                      if young else bank[turn % len(bank)])
    return item(f"{context}‘{topic}’  {prompt}", "열린 답", rubric)


def local_items(p):
    topics = p.topics
    if len(topics) > p.count:
        # 문항보다 주제가 많으면 개념을 함께 묻되 교사가 넣은 뜻은 문제에 노출하지 않는다.
        topics = [" · ".join(re.split("[:：]", t)[0] for t in topics[i::p.count]) for i in range(p.count)]
    if any(len(t) > 90 for t in topics):
        raise ValueError("기본 학습지는 한 문제에 담을 주요 내용을 90자 이내로 나누거나 문제 수를 늘려 주세요.")
    return [practice(p, i, TIERS.index(tier), topics[i % len(topics)], i // len(topics))
            for i, tier in enumerate(p.tiers)]


def organize(p, questions):
    size, remainder = divmod(p.count, p.pages)
    sheets = []
    for i in range(p.pages):
        start = i * size + min(i, remainder)
        sheets.append(questions[start:start + size + (i < remainder)])
    return dict(ai="ok" if p.ai else "local", sheets=sheets,
                settings=p.model_dump(exclude={"content", "ai"}))


def ask_ai(service, context, p, backend):
    try:
        return resolve(service, context, backend=backend, level=p.level).questions
    except Unavailable as err:
        msg = {"sensitive": "개인정보를 지워 주세요.", "missing": "OpenAI 키가 필요합니다.",
               "quota": "OpenAI 이용 한도나 요청 빈도를 확인하세요.", "auth": "OpenAI 키를 확인하세요.",
               "model": "설정된 AI 모델을 확인하세요.", "incomplete": "AI가 답변을 끝내지 못했습니다."}
        raise ValueError(msg.get(str(err), "AI 문항을 확인할 수 없습니다.") + " 기본 만들기도 이용할 수 있습니다.") from None


def generate(p: WorksheetRequest, *, backend=None):
    if has_sensitive("\n".join([p.unit, p.subject, p.content])):
        raise ValueError("연락처, 학번, 이름 등 개인정보를 지우고 다시 시도하세요.")
    if p.ai:
        context = {"학년": p.grade, "과목": p.subject, "단원": p.unit, "주요 내용": p.content,
                   "학생용 쪽수": p.pages, "전체 문제 수": p.count, "문항별 난이도": p.tiers}
        items = ask_ai("worksheet", context, p, backend)
    else:
        items = local_items(p)
    questions, seen = [], set()
    if len(items) != p.count:
        raise ValueError("만들어진 문제 수가 다릅니다. 다시 만들거나 문제 수를 줄여 보세요.")
    tiers = p.tiers
    for i, q in enumerate(items):
        fields = {k: " ".join(v.split()) for k, v in q.model_dump().items()}
        key = re.sub(r"^\s*\d+[.)]\s+", "", fields["question"]).replace(" ", "")
        if not key or key in seen or any(not s or len(s) > n for s, n in zip(fields.values(), (160, 90, 130))):
            raise ValueError(f"{i+1}번 문항이 중복되었거나 인쇄 분량에 맞지 않습니다. 주요 내용을 더 구체적으로 나누어 다시 만들어 주세요.")
        seen.add(key)
        questions.append(dict(number=i + 1, difficulty=tiers[i], **fields))
    return organize(p, questions)
