"""학급 조회와 분리된 학습지. 문제만 학생용 지면에 놓고 해설은 따로 보관한다."""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from language import DIFFICULTY, Unavailable, WorksheetItem, has_sensitive, resolve
from school import Level

TIERS = tuple(DIFFICULTY)
AI_BATCH = 16


class WorksheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    level: Level
    grade: int = Field(ge=1, le=6)
    subject: str = Field(min_length=1, max_length=24)
    unit: str = Field(min_length=1, max_length=60)
    content: str = Field(min_length=1, max_length=1200)
    difficulty: Literal["기초", "표준", "심화", "복합 응용", "고난도", "최상위", "경시 수준", "혼합"]
    pages: int = Field(ge=1)
    count: int = Field(ge=1)
    ai: bool = False

    @model_validator(mode="after")
    def check(self):
        if self.level != "elementary" and self.grade > 3:
            raise ValueError("중·고등학교는 1~3학년 중에서 선택하세요.")
        if self.count < self.pages:
            raise ValueError("각 쪽에 한 문제 이상 배치하려면 쪽수를 문제 수 이하로 설정하세요.")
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
        return [TIERS[round((len(TIERS)-1) * i / (self.count - 1))] for i in range(self.count)]


def item(question, answer, explanation):
    return WorksheetItem(question=question, answer=str(answer), explanation=explanation)


def fraction_product(i, tier, topic):
    """정확한 유리수 연산으로 몫·곱과 약분된 답을 만든다."""
    divide = "나눗셈" in topic
    if divide == ("곱셈" in topic):
        divide = i % 4 >= 2
    a = Fraction(1 + i % 4, (1 + i % 4) * (1 + i // 4) + 1)
    b = Fraction(1 + (2*i) % 5, 3 + (2*i) % 5 + i // 5)
    if tier >= 3:
        factor = 1 / b if divide else b
        op = "÷" if divide else "×"
        reverse = "×" if divide else "÷"
        if tier == 3:
            return item(f"다음 식을 계산하세요. ({a} {op} {b}) {op} 2",
                        a * factor * (Fraction(1, 2) if divide else 2),
                        f"먼저 {a} {op} {b} = {a*factor}입니다. 이 값에 다시 {op} 2를 적용합니다.")
        if tier == 4:
            return item(f"(□ {op} {b}) {op} {b} = {a*factor**2}입니다. □를 구하세요.", a,
                        f"결과에서 {reverse} {b}를 두 번 적용하면 {a*factor}, {a} 순으로 돌아옵니다.")
        if tier == 5:
            return item(f"어떤 수에 {op} {b}를 해야 하는데 실수로 {reverse} {b}를 하여 {a/factor}가 되었습니다. 바른 결과는?",
                        a*factor, f"원래 수는 {a/factor} {op} {b} = {a}입니다. {a} {op} {b} = {a*factor}입니다.")
        return item(f"{a}에서 시작해 한 번에 × {b} 또는 ÷ {b}를 합니다. 두 연산을 각각 한 번 이상 써서 총 5번 계산할 때 가장 큰 값은?",
                    a / b**3, f"{b}는 1보다 작아 나눗셈을 최대 4번 써야 합니다. 한 쌍은 서로 상쇄되어 {a}를 {b}로 세 번 나눈 값입니다.")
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
    if tier >= 3:
        d, a, b = 13 + i, 2 + i % 3, 1 + i % 4
        if tier == 3:
            left = a + 2*b if minus else a
            return item(f"{left}/{d} {'-' if minus else '+'} {b}/{d} {'-' if minus else '+'} {b}/{d}의 값을 구하세요.",
                        f"{a if minus else a+2*b}/{d}", f"크기가 1/{d}인 조각 {b}개를 두 번 {'뺍니다' if minus else '더합니다'}.")
        if tier == 4:
            return item(f"□/{d} + {b}/{d} - {a}/{d} = {b+1}/{d}입니다. □는 얼마인가요?",
                        a+1, f"마지막 결과에서 거꾸로 더하고 빼면 {b+1} + {a} - {b} = {a+1}입니다.")
        if tier == 5:
            return item(f"서로 다른 두 진분수의 분모는 모두 {d}이고 합은 {d-1}/{d}입니다. 가능한 분자 중 큰 쪽의 최솟값은?",
                        (d-1)//2+1, f"분자의 합은 {d-1}입니다. 큰 수는 합의 절반을 넘는 가장 작은 자연수일 때 최소입니다.")
        return item(f"분모가 {d}인 두 진분수의 합이 1보다 작습니다. 두 분자가 모두 홀수이고 서로 다를 때 가능한 가장 큰 합은?",
                    f"{2*((d-1)//2)}/{d}", f"분자의 합은 {d} 미만의 짝수입니다. 가장 큰 짝수 {2*((d-1)//2)}를 1과 {2*((d-1)//2)-1}로 나눌 수 있습니다.")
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
    b = 1 + (i * 3) % 5 + 5 * (i // 40)
    if tier == 3:
        return item(f"기울기가 {a}이고 점 (2, {2*a+b})를 지나는 직선에서 x = 5일 때 y의 값을 구하세요.",
                    5*a+b, f"x가 3 증가하므로 y는 {3*a} 증가합니다. {2*a+b} + {3*a} = {5*a+b}입니다.")
    if tier == 4:
        return item(f"일차함수 f에서 f(2) = {2*a+b}, f(5) = {5*a+b}입니다. f(x) = {8*a+b}를 만족하는 x는?",
                    8, f"기울기는 {3*a} ÷ 3 = {a}이고 y절편은 {b}입니다. {a}x + {b} = {8*a+b}를 풉니다.")
    if tier == 5:
        return item(f"직선 y = {a}x + {b}와 y = -x + {3*(a+1)+b} 중 각 x에서 더 작은 y를 고릅니다. 그 값의 최댓값은?",
                    3*a+b, f"두 직선은 x = 3에서 만납니다. 이 점 왼쪽에서는 작은 값이 증가하고 오른쪽에서는 감소합니다.")
    if tier == 6:
        return item(f"일차함수 f에 대해 f(f(x)) = {a*a}x + {(a+1)*b}입니다. 가능한 모든 f(0)의 합을 구하세요.",
                    Fraction(-2*b,a-1), f"기울기의 제곱은 {a*a}이고 (기울기 + 1) × 절편 = {(a+1)*b}입니다. 두 절편은 {b}와 {Fraction(-(a+1)*b,a-1)}입니다.")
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


def sequence(i, tier):
    a, d, n = 1 + i, 2 + i % 7, 5 + i % 6
    last = a + (n - 1)*d
    total = n*(a + last)//2
    if tier == 0:
        return item(f"첫째항이 {a}, 공차가 {d}인 등차수열의 제{n}항을 구하세요.", last,
                    f"첫째항에 공차를 {n-1}번 더하면 {last}입니다.")
    if tier == 1:
        return item(f"등차수열 {a}, {a+d}, {a+2*d}, …의 첫 {n}개 항의 합을 구하세요.", total,
                    f"제{n}항은 {last}이고 합은 {n} × ({a} + {last}) ÷ 2입니다.")
    if tier == 2:
        return item(f"등차수열의 제2항은 {a+d}, 제{n}항은 {last}입니다. 첫째항은?", a,
                    f"두 항의 차를 {n-2}로 나누면 공차 {d}입니다. 제2항에서 공차를 뺍니다.")
    if tier == 3:
        return item(f"등차수열의 제2항은 {a+d}, 제4항은 {a+3*d}입니다. 첫 {n}개 항의 합은?", total,
                    f"공차가 {d}이므로 첫째항은 {a}, 제{n}항은 {last}입니다. 양 끝 항의 평균에 항 수를 곱합니다.")
    if tier == 4:
        return item(f"첫째항 {a}, 공차 {d}인 등차수열의 첫 k개 항의 합이 {total}입니다. 자연수 k는?", n,
                    f"k × (2 × {a} + (k - 1) × {d}) = {2*total}입니다. 합은 증가하므로 k = {n}만 가능합니다.")
    if tier == 5:
        return item(f"첫째항이 {2*a+1}이고 공차가 -2인 등차수열에서 첫 k개 항의 합이 가질 수 있는 최댓값은? (k는 자연수)",
                    (a+1)**2, f"양수인 {a+1}개 항까지 더한 뒤에는 합이 감소합니다. 홀수의 합은 {a+1}의 제곱입니다.")
    return item(f"공차가 0이 아닌 등차수열의 첫 k항의 합을 S(k)라 합니다. S({a}) = S({a+2*n})일 때 S(m) = 0인 자연수 m은?",
                2*a+2*n, f"두 부분합 사이의 항들의 합이 0입니다. 등차수열의 대칭으로 제1항부터 제{2*a+2*n}항까지 짝지은 합도 0입니다.")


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


EXTENSIONS = (
    ("글과 도표에서 단서를 하나씩 찾는 문제를 만들고 두 단서가 모두 필요한 이유를 쓰세요.",
     "앞서 배운 원리와 연결되는 사례를 찾아 공통점과 각각의 역할을 설명하세요.",
     "두 조건을 동시에 만족하는 예를 만들고 한 조건을 없애면 무엇이 달라지는지 쓰세요.",
     "개념도를 그리고 서로 다른 두 개념을 잇는 화살표의 의미를 예를 들어 설명하세요."),
    ("같은 결과에 도달할 수 있는 원인을 두 가지 제시하고 어느 쪽인지 확인할 방법을 쓰세요.",
     "친구가 결론만 적어 둔 상황을 가정해 빠진 전제와 중간 단계를 역순으로 복원하세요.",
     "잘못된 결과가 나온 예를 만들고 거꾸로 검토해 오류가 처음 생긴 곳을 찾으세요.",
     "결과를 미리 정한 뒤 그 결과를 바꾸는 최소한의 조건과 검증 방법을 제시하세요."),
    ("서로 어긋나는 두 가설을 만들고 둘 중 하나만 성립하는 사례로 판별하세요.",
     "처음에는 타당해 보이나 극단적인 조건에서는 틀리는 주장을 만들고 반례를 설명하세요.",
     "두 해결책의 우열이 바뀌는 조건을 제시하고 양쪽에서 각각의 근거를 비교하세요.",
     "충분한 근거가 없는 두 주장을 만들고 검증 자료를 하나만 쓸 때 어떤 자료를 선택할지 논증하세요."),
    ("두 가지 사례에서 공통 원리를 도출하고 세 번째 사례에도 적용할 수 있는 조건을 논증하세요.",
     "가장 적은 정보로 판단할 수 있는 기준을 설계하고 하나라도 빼면 실패하는 예를 보이세요.",
     "여러 해법 중 가장 효율적인 방법을 정하고 더 나은 방법이 없다고 판단한 근거와 한계를 쓰세요.",
     "정반대 현상을 설명할 수 있는 공통 규칙과 그 규칙을 반박할 수 있는 관찰을 제안하세요."),
)


def practice(p, i, tier, topic, turn):
    term, sep, meaning = topic.replace("：", ":").partition(":")
    term, meaning = term.strip(), meaning.strip()
    if sep and term and meaning and len(term) <= 35 and len(meaning) <= 70:
        if turn == 0 and tier < 3:
            if tier == 0:
                return item(f"다음 설명에 알맞은 말은 무엇인가요?  {meaning}", term, f"핵심 뜻은 ‘{meaning}’입니다.")
            instruction = "뜻을 쓰세요." if tier == 1 else "뜻을 쓰고 적절한 예를 들어 설명하세요."
            return item(f"‘{term}’의 {instruction}", meaning, "핵심 뜻과 맞는지 확인하고 자기 말로 설명한 답도 인정합니다.")
        topic = term
    clean = re.sub(r"\s", "", topic)
    if "수학" in p.subject or p.subject == "대수":
        if "등차수열" in p.unit:
            return sequence(i, tier)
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
    if tier >= 3:
        challenges = (
            ("다른 단원의 개념 하나와 연결해 생활 속 문제를 해결하고 두 개념의 역할을 쓰세요.", "두 개념을 모두 적용하고 각각의 역할을 밝혔는지 확인하세요."),
            ("결과를 하나 정하고 그 결과에 필요한 조건을 거꾸로 찾아 하나씩 검증하세요.", "추론한 조건이 결과를 설명하는지 검증해야 합니다."),
            ("같은 자료를 다르게 해석한 두 주장을 세우고 반례를 통해 더 타당한 쪽을 고르세요.", "두 주장을 같은 기준으로 평가하고 반례가 성립하는지 확인하세요."),
            ("규칙을 일반화한 뒤 예외가 되는 사례를 찾고, 예외까지 설명하는 새 규칙을 제안하세요.", "일반화의 근거, 예외, 수정한 규칙의 적용 범위를 평가하세요."),
        )
        simple = ("두 가지 방법을 섞어 새 예를 만들고 설명하세요.", "결과를 먼저 그리고 어떻게 그렇게 됐는지 거꾸로 설명하세요.",
                  "두 친구가 다르게 생각한 예를 만들고 누가 맞는지 확인하세요.", "나만의 규칙을 정하고 맞지 않는 예를 찾아 규칙을 고쳐 보세요.")
        prompt, rubric = challenges[tier-3]
        bank = [(simple[tier-3] if young else prompt, rubric)]
        if not young:
            bank.extend((v, "요구한 조건을 모두 반영하고 구체적인 예와 타당한 근거를 제시했는지 확인하세요.") for v in EXTENSIONS[tier-3])
        young = False
    else:
        bank = YOUNG[tier] if young else PROMPTS[tier]
    scene = ("", "짝 활동", "수업 마무리", "학급 게시판", "동생에게 설명하기", "모둠 발표", "복습 카드",
             "생각 공책", "학급 퀴즈", "배움 일기", "전시회", "친구의 질문", "발표 자료", "도전 과제")
    slot = turn // len(bank)
    cycle, scene_id = divmod(slot, len(scene))
    context = (f"사례 {cycle+1} · " if cycle else "") + (scene[scene_id] + " · " if scene_id else "")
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
        plan = "문항 계획" if service == "exam" else "문항별 난이도"
        items = []
        for start in range(0, p.count, AI_BATCH):
            batch = context[plan][start:start + AI_BATCH]
            query = {**context, plan: batch, "전체 문제 수": len(batch)}
            if p.count > AI_BATCH:
                query.update({"전체 출제량": p.count, "시작 번호": start+1,
                              "직전 문제": [q.question for q in items[-AI_BATCH:]]})
            draft = resolve(service, query, backend=backend, level=p.level)
            if len(draft.questions) != len(batch):
                raise ValueError(f"{start+1}번부터의 생성 문항 수가 요청과 다릅니다. 다시 출제하세요.")
            items.extend(draft.questions)
        return items
    except Unavailable as err:
        msg = {"sensitive": "개인정보를 지워 주세요.", "missing": "OpenAI 키가 필요합니다.",
               "quota": "OpenAI 이용 한도나 요청 빈도를 확인하세요.", "auth": "OpenAI 키를 확인하세요.",
               "signin": "AI 로그인이 필요합니다.", "denied": "사이트 소유자만 AI 기능을 사용할 수 있습니다.",
               "unavailable": "현재 AI 연결을 사용할 수 없습니다.",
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
