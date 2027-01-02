"""학급 조회와 분리된 학습지. 문제만 학생용 지면에 놓고 해설은 따로 보관한다."""
from __future__ import annotations

import re
from math import gcd, lcm
from datetime import date
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from language import DIFFICULTY, Unavailable, WorksheetItem, has_sensitive, resolve
from curriculum import guidance, sixth_math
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
    difficulty: Literal["기초", "기본", "표준", "응용", "심화", "복합 응용", "고난도", "최상위", "경시 수준", "혼합", "사용자 맞춤 혼합"]
    semester: Literal[1, 2] | None = None
    academic_year: int = Field(default_factory=lambda: date.today().year - (date.today().month < 3), ge=1900, le=2199)
    allow_advanced: bool = False
    tier_plan: list[str] = Field(default_factory=list)
    variation: int = Field(default=0, ge=0, le=2147483647)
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
        if self.tier_plan and (len(self.tier_plan) != self.count or any(t not in TIERS for t in self.tier_plan)):
            raise ValueError("맞춤 난이도는 문항별로 한 단계씩 선택하세요.")
        if self.difficulty == "복합 응용":
            self.difficulty = "응용"
        return self

    @property
    def topics(self):
        return list(dict.fromkeys(s.strip() for s in re.split(r"[,\n，]+", self.content) if s.strip()))

    @property
    def tiers(self):
        if self.tier_plan:
            return self.tier_plan
        if self.difficulty not in ("혼합", "사용자 맞춤 혼합"):
            return [self.difficulty] * self.count
        if self.count == 1:
            return ["표준"]
        return [TIERS[round((len(TIERS)-1) * i / (self.count - 1))] for i in range(self.count)]


def item(question, answer, explanation):
    return WorksheetItem(question=question, answer=str(answer), explanation=explanation)


def angles(i, tier):
    """직각 비교, 눈금, 두 각, 도형을 순환한다. 각도 계산은 모두 양의 정수로 닫힌다."""
    n, k = divmod(i, 4)
    a = 35 + (n*7) % 54
    b = 120 + (n*11) % 57
    delta = 25 + (n*3) % 61
    m = 45 + (n*3) % 36
    j = 65 + (n*7) % 31
    small = 20 + n % 60
    if tier == 0:
        if k in (0, 1):
            values = (a, 90, b) if not k else (b, a, 90)
            return item(f"{values[0]}°, {values[1]}°, {values[2]}° 중 {'둔각' if k else '예각'}을 찾으세요.",
                        f"{b if k else a}°", "둔각은 90°보다 크고 180°보다 작아요." if k else "예각은 0°보다 크고 90°보다 작아요.")
        if k == 2:
            return item(f"각도기의 한 변을 안쪽 0°에 맞췄어요. 다른 변이 안쪽 {a}°, 바깥쪽 {180-a}°를 지나요. 몇 도인가요?",
                        f"{a}°", "0°에 맞춘 쪽과 같은 안쪽 눈금을 읽어요.")
        return item(f"{b}°를 직각으로 줄이려면 몇 도를 줄여야 하나요?", f"{b-90}°", f"직각은 90°예요. {b}° - 90° = {b-90}°")
    if tier == 1:
        if k == 0:
            return item(f"직각보다 {delta}° 큰 각은 몇 도인가요?", f"{90+delta}°", f"90° + {delta}° = {90+delta}°")
        if k == 1:
            return item(f"각도기의 바깥쪽 0°에서 시작해 안쪽 {a}° 눈금까지 벌렸어요. 바깥쪽의 각도는?",
                        f"{180-a}°", f"두 눈금의 합은 180°이므로 180° - {a}° = {180-a}°")
        if k == 2:
            return item(f"직각보다 {small}° 작은 각은 몇 도인가요?", f"{90-small}°", f"90° - {small}° = {90-small}°")
        return item(f"작은 부채를 {a}° 펼친 뒤 {small}° 더 펼쳤어요. 몇 도가 되었나요?", f"{a+small}°", f"{a}° + {small}° = {a+small}°")
    if tier == 2:
        if k == 0:
            return item(f"삼각형의 두 각이 90°, {a}°입니다. 남은 각은 몇 도인가요?", f"{90-a}°", f"180° - 90° - {a}° = {90-a}°")
        if k == 1:
            return item(f"일직선을 이루는 두 각 중 한 각이 {b}°입니다. 다른 각은 몇 도인가요?", f"{180-b}°", f"180° - {b}° = {180-b}°")
        if k == 2:
            return item(f"부채가 {b}° 펼쳐져 있습니다. {m}° 접고 {small//2}° 더 펼치면 몇 도인가요?",f"{b-m+small//2}°",
                        f"{b}° - {m}° + {small//2}° = {b-m+small//2}°")
        return item(f"직각을 {small}°와 나머지 각으로 나눴습니다. 두 각의 차이는 몇 도인가요?",
                    f"{abs(90-2*small)}°", f"다른 각은 {90-small}°입니다. 큰 각에서 작은 각을 뺍니다.")
    if tier == 3:
        if k in (0,1):
            return item(f"삼각형의 두 각이 {m if not k else j}°, {j if not k else small}°일 때 나머지 각의 크기는?",
                        f"{180-(m if not k else small)-j}°", f"삼각형의 세 각을 더하면 180°입니다. 두 각의 합 {(m if not k else small)+j}°를 뺍니다.")
        if k == 2:
            return item(f"각도기 안쪽 눈금이 {a}°와 {b}°인 두 선 사이의 작은 각은 몇 도인가요?",f"{b-a}°",f"같은 눈금에서 {b}° - {a}° = {b-a}°")
        return item(f"사각형의 두 각은 직각이고 세 번째 각은 {small}°입니다. 네 번째 각은 몇 도인가요?",f"{180-small}°",
                    f"네 각의 합에서 빼요. 360° - 180° - {small}° = {180-small}°")
    if tier == 4:
        if k == 0:
            return item(f"삼각형에서 두 각의 크기가 같고 나머지 각이 {2*small}°입니다. 같은 두 각은 각각 몇 도인가요?",
                        f"{90-small}°",f"180°에서 {2*small}°를 빼고 2로 나누면 {90-small}°입니다.")
        if k == 1:
            return item(f"한 직선 위의 각을 {2*a}°와 크기가 같은 두 각으로 나눴습니다. 같은 각 하나는 몇 도인가요?",
                        f"{90-a}°",f"(180° - {2*a}°) ÷ 2 = {90-a}°")
        if k == 2:
            return item(f"삼각형의 똑같은 두 각이 각각 {small}°입니다. 남은 각은 직각과 몇 도 차이가 날까요?",
                        f"{abs(90-2*small)}°",f"남은 각은 {180-2*small}°입니다. 90°와의 차이를 구합니다.")
        return item(f"사각형의 두 각이 {m}°와 {180-m}°이고 나머지 두 각은 서로 {2*small}° 차이가 납니다. 작은 쪽은?",
                    f"{90-small}°", f"남은 두 각의 합은 180°입니다. 차 {2*small}°를 빼고 반으로 나눕니다.")
    if tier == 5:
        gap = 2 + (n*2) % 42
        pair = 106 + 2*(n % 28)
        first = (pair-gap)//2
        if k == 0:
            return item(f"삼각형의 한 각은 {180-pair}°입니다. 나머지 두 각 중 한 각은 다른 각보다 {gap}° 큽니다. 그 두 각 중 큰 각은?",
                        f"{first+gap}°", f"두 각의 합은 {pair}°입니다. ({pair}° + {gap}°) ÷ 2 = {first+gap}°")
        if k == 1:
            return item(f"사각형의 두 각은 90°와 {180-pair+90}°이고, 나머지 두 각은 {gap}° 차이 납니다. 그중 작은 각은?",
                        f"{first}°", f"(360° - 90° - {270-pair}° - {gap}°) ÷ 2 = {first}°")
        if k == 2:
            return item(f"삼각형의 한 각을 안쪽 0°부터 재면서 바깥쪽 눈금 {b}°를 읽었습니다. 다른 각은 {m}°입니다. 마지막 각은?",
                        f"{b-m}°",f"바른 눈금은 {180-b}°입니다. 180° - {180-b}° - {m}° = {b-m}°")
        size = 62 + n % 55
        return item(f"사각형의 한 각은 {360-3*size}°입니다. 다른 세 각은 크기가 같습니다. 같은 각 하나의 크기는?",
                    f"{size}°",f"한 각을 뺀 {3*size}°를 3으로 나누어요.")
    if tier == 6:
        # 세 각은 x, x+d, x+2d. 사각형에서는 90°가 하나 더 있다.
        gap = 3 + (n*5+k) % 49
        if k % 2 == 0:
            return item(f"삼각형의 각을 작은 것부터 놓으니 {gap}°씩 커집니다. {'가장 큰' if k else '가장 작은'} 각은?",
                        f"{60+gap if k else 60-gap}°",f"가운데 각을 세 번 더하면 180°이므로 60°입니다. {gap}° 차이를 적용합니다.")
        return item(f"사각형에서 한 각은 직각입니다. 남은 세 각은 작은 것부터 {gap}°씩 커집니다. {'가장 큰' if k==3 else '가장 작은'} 각은?",
                    f"{90+gap if k==3 else 90-gap}°", f"세 각의 합은 270°이고 가운데 각은 90°입니다. {gap}° 차이를 적용합니다.")
    # 두 각이 서로 다른 정수일 때 큰 각의 최솟값이나 작은 각의 최댓값을 구한다.
    third = 26+(n*2+k)%120
    pair = 180-third
    lower = (pair-1)//2
    want_min = k < 2
    return item(f"삼각형의 한 각은 {third}°입니다. 나머지 두 각은 서로 다르고 각각 1°의 몇 배입니다. "
                + ("그중 큰 각이 될 수 있는 가장 작은 값은?" if want_min else "그중 작은 각이 될 수 있는 가장 큰 값은?"),
                f"{pair-lower if want_min else lower}°",
                f"합이 {pair}°인 서로 다른 두 자연수가 가장 가까울 때는 {lower}°와 {pair-lower}°입니다.")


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
        return item(f"등차수열 {a}, {a+d}, {a+2*d}, …에서 공차는 얼마인가요?", d,
                    f"이웃한 항의 차는 {a+d} - {a} = {d}입니다.")
    tier -= 1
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


def math_by_unit(p, i, tier, topic):
    """정수, 유리수 및 좌표 연산은 문자열 보간 전에 정확하게 계산한다."""
    name = re.sub(r"\s", "", p.unit)
    if p.level == "elementary" and p.grade == 6:
        if sixth := sixth_math(p, i, tier, item):
            return sixth
    if name in {"기본도형","맞꼭지각"}:
        a = 15 + 7*i % 123
        return (item(f"두 직선이 한 점에서 만납니다. 한 각의 크기가 {a}°일 때 맞꼭지각의 크기는?", f"{a}°", "맞꼭지각의 크기는 서로 같습니다.")
                if tier < 2 else item(f"두 직선이 만난 점에서 크기가 {a}°인 각과 이웃한 각 중 하나의 크기는?", f"{180-a}°", f"180° - {a}° = {180-a}°"))
    if ("각도" in name or name in {"각","각의크기","삼각형의내각","삼각형의세각","예각과둔각"}) and "삼각함수" not in name:
        return angles(i, tier)
    if "등차수열" in name:
        return sequence(i, tier)
    if "분수" in name:
        if p.level == "elementary" and p.grade <= 2 and not p.allow_advanced:
            a, b = 1+i%3, 1+i//3
            d = a+b+2
            return item(f"색종이 한 장을 똑같이 {d}조각으로 잘랐어요. {a}조각에 이어 {b}조각을 더 칠했어요. 칠한 조각은 모두 몇 개인가요?",
                        a+b, f"{a} + {b} = {a+b}조각이에요.")
        if "다른" in name+topic and any(s in name+topic for s in ("덧셈","뺄셈","더하기","빼기")):
            a = Fraction(1+(i%4), 5+i//4)
            b = Fraction(1, a.denominator+1)
            subtract = "뺄셈" in topic and "덧셈" not in topic
            op = "-" if subtract else "+"
            result = a-b if subtract else a+b
            d = lcm(a.denominator,b.denominator)
            if tier >= 4:
                return item(f"{a} {op} □ = {result}입니다. □에 들어갈 분수는?", b,
                            f"분모를 {d}로 맞추면 {result} - {a} = {b}입니다." if not subtract else
                            f"분모를 {d}로 맞추면 {a} - {result} = {b}입니다.")
            return item(f"{a} {op} {b}의 값을 기약분수로 나타내세요.", result, f"분모를 {d}로 맞추어 계산합니다. {a} {op} {b} = {result}")
        if re.search("곱|나눗|나누|×|÷", topic + name):
            chosen = topic if re.search("곱|나눗|나누|×|÷", topic) else name
            return fraction_product(i, (0,0,1,2,3,4,5,6)[tier],
                                    chosen.replace("곱하기","곱셈").replace("나누기","나눗셈").replace("×","곱셈").replace("÷","나눗셈"))
        if ("덧셈" in name or "뺄셈" in name or "같은" in topic) and "다른" not in name+topic:
            return fractions(i, (0,0,1,1,2,4,5,6)[tier], topic if "셈" in topic else name)
    if name == "직선의방정식":
        a,b = 2 + i%7, 1 + i//7
        if tier<2:
            return item(f"직선 y = {a}x + {b}와 평행하고 점 (0, {-b})를 지나는 직선의 기울기는?", a,
                        "평행한 두 직선은 기울기가 같고 y절편은 서로 다릅니다.")
        if tier<4:
            return item(f"직선 y = {a}x + {b}에 수직인 직선의 기울기는?", Fraction(-1,a),
                        f"두 기울기의 곱이 -1이므로 -1을 {a}로 나눕니다.")
        if tier<6:
            return item(f"점 ({a}, {b})와 직선 3x + 4y + {i+1} = 0 사이의 거리는?",Fraction(3*a+4*b+i+1,5),
                        f"좌표를 대입한 값 {3*a+4*b+i+1}의 절댓값을 √(3² + 4²) = 5로 나눕니다.")
        return item(f"점 ({a}, {b})와 직선 3x + 4y + k = 0 사이의 거리가 {i+1}일 때 가능한 k 중 큰 값은?",5*(i+1)-3*a-4*b,
                    f"|{3*a+4*b} + k| = {5*(i+1)}에서 절댓값 안이 양수인 경우를 택합니다.")
    if "일차함수" in name:
        if tier == 7 and p.level == "middle":
            # 합성함수·이차식 전개를 묻지 않고 직선 위 정수점의 개수를 구한다.
            a,b,n = 2 + i%7, 1+i//7, 3+i%9
            bound = a*n+b+1
            return item(f"직선 y = {a}x + {b} 위에서 x와 y는 모두 양의 정수이고 y < {bound}입니다. 가능한 점은 몇 개인가요?", n,
                        f"1부터 {n}까지의 x만 가능합니다. x = {n+1}이면 y = {a*(n+1)+b}입니다.")
        return linear(i, (0,0,1,2,3,4,5,6)[tier], topic)
    a, b = 2+i%7, 1+(i//7)%8
    if name in {"덧셈과뺄셈","덧셈","뺄셈","모으기와가르기"}:
        if p.grade == 1:
            pairs = [(x,y) for y in range(1,9) for x in range(1,10-y)]
            a,b = pairs[(i//2)%len(pairs)]
            if name in {"덧셈","뺄셈"}:
                a,b = pairs[i%len(pairs)]
        elif tier >= 2:
            a += 10 + 10 * (i%5)
            b += 10
        minus = name=="뺄셈" or (name!="덧셈" and i%2)
        before, after = (a+b,a) if minus else (a,a+b)
        sign = "-" if minus else "+"
        if tier < 2:
            return item(f"{before} {sign} {b} = □입니다. □에 알맞은 수는?", after, f"{before} {sign} {b} = {after}")
        if tier < 4:
            return item(f"구슬이 {before}개 있어요. {b}개를 {'주었' if minus else '받았'}어요. 이제 몇 개인가요?", after, f"{before} {sign} {b} = {after}")
        return item(f"구슬이 {before}개 있었어요. 몇 개를 {'주고' if minus else '받고'} 나니 {after}개가 되었어요. 몇 개를 {'주었' if minus else '받았'}나요?", b,
                    f"{before} {sign} {b} = {after}이므로 {b}개예요.")
    if name=="두자리수":
        if tier < 3:
            return item(f"10개씩 {a}묶음과 낱개 {b}개가 있어요. 모두 몇 개인가요?", 10*a+b, f"{10*a}에 {b}를 더해요.")
        return item(f"{10*a+b}에서 십의 자리와 일의 자리 숫자를 서로 바꾼 수는?",10*b+a,f"십의 자리가 {b}, 일의 자리가 {a}가 돼요.")
    if name=="길이재기":
        n=10+i%79
        if tier < 3:
            return item(f"줄의 길이는 {a} m {n} cm입니다. 몇 cm인가요?", 100*a+n, f"1 m는 100 cm이므로 {100*a} + {n} = {100*a+n}입니다.")
        return item(f"{a} m {n} cm인 줄을 {b} cm 잘랐어요. 몇 cm가 남나요?", 100*a+n-b, f"{100*a+n} - {b} = {100*a+n-b}입니다.")
    if name in {"곱셈구구","곱셈","나눗셈"}:
        if name=="곱셈":
            a += 10 + 10*(i%8)
        if name=="나눗셈":
            return item(f"사탕 {a*b}개를 {a}명에게 똑같이 나누어 주면 한 명은 몇 개를 받나요?", b, f"{a} × {b} = {a*b}입니다.")
        if tier >= 4:
            return item(f"{a}개씩 담은 상자가 몇 개 있어요. 낱개 {b}개를 더해 {a*b+b}개라면 상자는 몇 개인가요?", b, f"{a*b+b}개에서 낱개를 빼면 {a*b}개예요. {a} × {b} = {a*b}")
        return item(f"한 봉지에 {a}개씩 {b}봉지면 모두 몇 개인가요?",a*b,f"{a} × {b} = {a*b}")
    if name=="약수와배수":
        x,y = 2*a, (a+b)*2
        if ("최소공배수" in topic or ("최대공약수" not in topic and i%2)):
            return item(f"{x}분과 {y}분마다 울리는 두 종이 지금 함께 울렸습니다. 다음에 함께 울리기까지 몇 분이 걸리나요?",lcm(x,y),f"{x}와 {y}의 최소공배수는 {lcm(x,y)}입니다.")
        return item(f"빨간 공 {x}개와 파란 공 {y}개를 남김없이 똑같이 나눠 주려고 합니다. 최대 몇 명에게 나눌 수 있나요?",gcd(x,y),f"두 수의 최대공약수는 {gcd(x,y)}입니다.")
    if name in {"비와비율","백분율"}:
        x,y = a*(b+1), 10*(b+1)
        if tier < 4:
            return item(f"구슬 {y}개 중 {x}개가 노란색입니다. 노란색 구슬은 전체의 몇 %인가요?",a*10,f"{x} ÷ {y} × 100 = {a*10}입니다.")
        return item(f"전체 구슬의 {a*10}%인 노란 구슬이 {x}개입니다. 전체 구슬은 몇 개인가요?", y,f"{x} ÷ {a}/10 = {y}입니다.")
    if name in {"정수와유리수","정수"}:
        x, y = i%13-6, 1+i//13
        if tier>=5:
            return item(f"두 지점의 기온 차이는 {2*a}℃이고 평균 기온은 {x}℃입니다. 더 추운 지점은 몇 ℃인가요?",
                        x-a, f"평균 {x}℃에서 기온 차이의 절반인 {a}℃를 뺍니다.")
        if tier>=3:
            return item(f"새벽 기온에서 {y}℃ 내려갔다가 {a}℃ 올라 지금 {x}℃입니다. 새벽에는 몇 ℃였나요?",x-a+y,
                        f"오른 만큼 빼고 내린 만큼 더합니다. {x} - {a} + {y} = {x-a+y}")
        return item(f"아침 기온은 {x}℃입니다. {y}℃ 내려갔다가 {a}℃ 오르면 몇 ℃인가요?", x-y+a, f"{x} - {y} + {a} = {x-y+a}")
    if name in {"일차방정식","일차부등식"}:
        x = i//7 - 4
        c = a*x+b
        if name=="일차방정식":
            if tier>=5:
                return item(f"방정식 {a}x + k = {c}와 {a+1}x - {b} = {(a+1)*x-b}의 해가 같습니다. k의 값은?",b,
                            f"두 번째 방정식에서 x = {x}입니다. 첫 번째 식에 대입하면 k = {b}입니다.")
            if tier>=2:
                return item(f"방정식 {a+1}(x + {b}) = x + {c+a*b}의 해를 구하세요.",x,
                            f"괄호를 풀고 이항하면 {a}x = {a*x}입니다.")
            return item(f"방정식 {a}x + {b} = {c}의 해를 구하세요.", x, f"양변에서 {b}를 뺀 뒤 {a}로 나눕니다. x = {x}")
        if tier>=4:
            return item(f"부등식 -{a}x + {b} < {b-a*x}을 만족하는 정수 x 중 가장 작은 값은?",x+1,
                        f"양변을 음수로 나누면 부등호 방향이 바뀌므로 x > {x}입니다.")
        if i%2:
            return item(f"부등식 {a}x + {b} < {c}을 만족하는 정수 x의 최댓값은?",x-1,f"x < {x}이고 경계는 포함되지 않습니다.")
        return item(f"부등식 {a}x + {b} ≤ {c}을 만족하는 정수 x의 최댓값은?",x,f"x ≤ {x}이고 경계를 포함합니다.")
    if name=="식의계산":
        x = Fraction(1,a)+Fraction(1,b+1)
        if tier>=4:
            return item(f"다항식 (1/{a})x + kx - {i+1}에서 x의 계수가 {x}입니다. k의 값은?",
                        Fraction(1,b+1),f"계수의 합에서 1/{a}을 빼면 {x} - 1/{a} = {Fraction(1,b+1)}입니다.")
        return item(f"x의 계수를 구하세요. (1/{a})x + (1/{b+1})x",x,f"동류항의 계수끼리 더하면 1/{a} + 1/{b+1} = {x}입니다.")
    if name=="대푯값":
        high=20+i
        vals=(a-1,a,a+1,a+2,high)
        if tier>=4:
            return item(f"다섯 값 {', '.join(map(str,vals))}에서 가장 큰 값만 {high+b*5}로 바꿉니다. 평균의 증가량에서 중앙값의 증가량을 뺀 값은?",b,
                        f"합이 {5*b}만큼 늘어 평균은 {b} 커집니다. 가운데 값은 바뀌지 않습니다.")
        if i%2:
            return item(f"다섯 값 {', '.join(map(str,vals))}의 중앙값은?",a+1,f"작은 값부터 세 번째인 {a+1}입니다.")
        return item(f"다섯 값 {', '.join(map(str,vals))}의 평균을 분수 또는 정수로 구하세요.",Fraction(sum(vals),5),f"다섯 값의 합 {sum(vals)}를 5로 나눕니다.")
    if name=="확률":
        if p.level=="high" and tier>=3:
            return item(f"빨간 공 {a}개, 파란 공 {b}개에서 무작위로 동시에 두 개를 뽑습니다. 빨간 공이 적어도 한 개일 확률은?",
                        1-Fraction(b*(b-1),(a+b)*(a+b-1)),
                        f"여사건인 두 공이 모두 파랑일 확률 {b} × {b-1} ÷ ({a+b} × {a+b-1})을 1에서 뺍니다.")
        if tier>=4:
            return item(f"빨간 공 {a}개와 파란 공 몇 개를 섞어 무작위로 하나를 뽑습니다. 빨간 공일 확률이 {Fraction(a,a+b)}이면 파란 공은 몇 개인가요?",
                        b,f"빨간 공 수를 확률로 나누면 전체는 {a+b}개입니다. 여기서 {a}개를 뺍니다.")
        return item(f"빨간 공 {a}개, 파란 공 {b}개가 있습니다. 각 공이 뽑힐 가능성이 같을 때 한 개를 뽑아 빨강일 확률은?",Fraction(a,a+b),f"전체 {a+b}가지 중 {a}가지입니다.")
    if name=="이차방정식":
        if p.level=="high" and tier>=4:
            return item(f"이차방정식 x² + {b}x - {a*(a+b)} = 0의 두 근을 α, β라 합니다. α² + β²은?",b*b+2*a*(a+b),
                        f"두 근의 합은 {-b}이고 곱은 {-a*(a+b)}입니다. (α + β)² - 2αβ를 계산합니다.")
        if p.level=="high":
            return item(f"이차방정식 x² + {b}x - {a*(a+b)} = 0의 두 근이 각각 {a}, t입니다. t의 값은?",-a-b,
                        f"두 근의 합이 {-b}이므로 {a} + t = {-b}입니다.")
        if tier>=4:
            return item(f"두 자연수의 차가 {b}이고 곱이 {a*(a+b)}입니다. 작은 수는?",a,
                        f"작은 수 x에 대해 x(x + {b}) = {a*(a+b)}입니다. 인수분해하면 두 근 {a}, {-a-b} 중 양수를 택합니다.")
        return item(f"이차방정식 x² + {b}x - {a*(a+b)} = 0의 양의 근은?", a,f"(x - {a})(x + {a+b}) = 0에서 양의 근은 {a}입니다.")
    if name=="삼각함수":
        residue = (1, 3, 2, 0)[i%4]
        value = (0, 1, 0, -1)[residue]
        if tier>=5:
            return item(f"0 ≤ x < {2*(i+1)}π에서 sin x = 0인 서로 다른 해의 개수는?",2*(i+1),
                        f"해는 π의 정수배입니다. 0은 포함하고 {2*(i+1)}π는 제외합니다.")
        if tier>=2:
            return item(f"함수 f(x) = {a}sin x + {b}에서 f({4*(i+1)+residue}π/2)의 값은?",a*value+b,
                        f"2π마다 같은 값을 가지므로 사인값은 {value}입니다. {a} × ({value}) + {b}를 계산합니다.")
        return item(f"sin({4*(i+1)+residue}π/2)의 값을 구하세요.",value,
                    f"주기가 2π이므로 {i+1}주기를 빼면 sin({residue}π/2) = {value}입니다.")
    if name in {"미분","다항함수의미분","미분계수"}:
        x = i%9-4
        if tier>=5:
            return item(f"곡선 y = {a}x² + {b}x에서 기울기가 {2*a*x+b}인 접선의 y절편은?",-a*x*x,
                        f"도함수의 값이 {2*a*x+b}일 때 x = {x}입니다. 접점의 y좌표 {a*x*x+b*x}에서 기울기와 x좌표의 곱을 뺍니다.")
        if tier>=2:
            return item(f"곡선 y = {a}x² + {b}x에서 접선의 기울기가 {2*a*x+b}인 점의 x좌표는?",x,
                        f"도함수를 이용해 {2*a}x + {b} = {2*a*x+b}를 풉니다.")
        return item(f"f(x) = {a}x² + {b}x에서 f′({x})를 구하세요.",2*a*x+b,f"도함수 f′(x) = {2*a}x + {b}에 x = {x}를 대입합니다.")
    if name in {"수열의극한","등비수열의극한"}:
        sign = -1 if i%2 else 1
        if tier>=4:
            return item(f"수열 k + ({sign}/{b+1})ⁿ - {a}의 극한이 {i+1}일 때 실수 k의 값은?",i+1+a,
                        f"거듭제곱 부분이 0으로 수렴합니다. k - {a} = {i+1}을 풉니다.")
        return item(f"n이 한없이 커질 때 {a} + ({sign}/{b+1})ⁿ 의 극한값은?",a,f"공비의 절댓값이 1보다 작아 거듭제곱이 0으로 수렴합니다.")
    if name in {"벡터","평면벡터"}:
        if tier>=4:
            return item(f"두 평면벡터 ({a}, {b}), ({-b*(i+1)}, k)가 서로 수직입니다. 실수 k의 값은?",a*(i+1),
                        f"내적이 0이므로 {-a*b*(i+1)} + {b}k = 0입니다.")
        return item(f"두 평면벡터 ({a}, {b}), ({-b}, {i+1})의 내적은?", -a*b+b*(i+1),f"대응하는 성분끼리 곱해 더하면 {a} × ({-b}) + {b} × {i+1}입니다.")


def contextual(p, i, tier):
    """자료가 있는 과목별 활동. 교사 입력에서 정답을 추측하지 않는다."""
    unit = p.unit.replace(" ", "")
    a, b = 2 + i % 7, 3 + i//7
    if unit in {"물의상태변화","물의상태"}:
        situations = (
            ("젖은 수건이 말랐습니다.", "증발", "수건에 있던 물이 수증기가 되어 공기 중으로 이동합니다."),
            ("차가운 컵 바깥에 물방울이 맺혔습니다.", "응결", "공기 중 수증기가 차가운 컵에서 물로 변합니다."),
            ("연못의 물이 추위에 얼음이 되었습니다.", "얼기", "액체인 물이 고체인 얼음으로 변합니다."),
            ("접시 위의 얼음이 물이 되었습니다.", "녹기", "고체인 얼음이 액체인 물로 변합니다."),
            ("비가 그친 뒤 물웅덩이가 차츰 말랐습니다.", "증발", "물 표면에서 물이 수증기로 변합니다."),
            ("따뜻한 숨을 내쉬자 안경에 물방울이 생겼습니다.", "응결", "숨 속 수증기가 차가운 안경에서 물로 변합니다."),
            ("냉동실에 넣은 물이 단단한 얼음이 되었습니다.", "얼기", "온도가 낮아져 액체가 고체로 변합니다."),
            ("따뜻한 손 위에서 눈이 물로 변했습니다.", "녹기", "고체인 눈이 열을 받아 액체로 변합니다."),
            ("바닥에 뿌린 물이 서서히 말랐습니다.", "증발", "액체가 기체로 변합니다."),
            ("아침 풀잎에 이슬이 맺혔습니다.", "응결", "공기 중의 수증기가 작은 물방울이 되었습니다."),
            ("밤사이 물통의 물이 얼음으로 변했습니다.", "얼기", "물이 차가워져 고체가 됩니다."),
            ("주스에 넣은 얼음이 작아져 물이 됐습니다.", "녹기", "고체가 녹아 액체가 됩니다."),
        )
        scene, correct, why = situations[i%len(situations)]
        if tier >= 3 or i >= len(situations):
            s2, c2, _ = situations[(i + 1 + i//len(situations))%len(situations)]
            return item(f"㉠ {scene} ㉡ {s2} 두 현상의 이름을 차례로 쓰고 ㉠의 변화를 설명하세요.", f"{correct}, {c2}",why)
        if i == 1:
            return item("응결이 일어날 때 수증기는 무엇으로 바뀌나요?", "물", why)
        return item(f"{scene} 이 상태 변화의 이름은?",correct,why)
    if unit=="물질의구성":
        if tier>=4:
            return item(f"이산화 탄소 분자 {a}개와 물 분자 {i+2}개가 있습니다. CO₂와 H₂O에 포함된 산소 원자의 총개수는?",
                        2*a+i+2,f"CO₂ 한 개에 2개, H₂O 한 개에 1개이므로 {2*a} + {i+2}입니다.")
        return item(f"물 분자 {i+2}개에는 수소 원자가 모두 몇 개 있나요? 물의 화학식은 H₂O입니다.",2*(i+2), f"분자 한 개에는 수소 원자 두 개가 있으므로 2 × {i+2}개입니다.")
    if unit=="물질의특성":
        mass = (i+1)*3
        if tier>=4:
            return item(f"물의 밀도는 1 g/cm³입니다. 부피 {mass+a} cm³, 질량 {mass} g인 밀폐 용기가 뜨려면 추가 질량은 최대 몇 g인가요? 1 g 단위로 넣으며 밀도가 같으면 제외합니다.",
                        a-1,f"총질량이 {mass+a} g보다 작아야 하므로 {a} g 미만을 추가합니다.")
        return item(f"질량 {mass} g, 부피 {mass+a} cm³인 물체의 밀도는 몇 g/cm³인가요? 분수로 쓰세요.",Fraction(mass,mass+a),
                    f"질량을 부피로 나누면 {mass}/{mass+a}입니다. 물의 밀도 1 g/cm³보다 작습니다.")
    if unit in {"문학감상","마음읽기","글을읽고내용파악하기"}:
        who=("동생","친구","언니","할머니","형","이웃","선생님","누나")[i%8]
        place=("정류장","운동장","교문","골목길","바닷가","놀이터","정자","언덕","꽃밭","마당","시장","나루터","길모퉁이")[i//8%13]
        nature=("봄비","바람","함박눈","노을","첫눈","달빛","단풍","별빛","햇살","안개")[i//104%10]
        if p.level=="elementary" and p.grade < 3:
            return item(f"‘{nature} 속 {place}에서 {who}에게 손을 흔들며 헤어졌다. 눈물이 났다.’ 나는 어떤 마음일까요?", "헤어져서 슬퍼요.", "눈물이 났다는 말을 단서로 찾아요.")
        line = f"‘{nature} 속 {place}, {who}의 웃음소리를 다시 듣고 싶어 나는 한참을 서 있었다.’"
        questions = (("말하는 이는 누구인가요?", "‘나’", "‘나는’에서 직접 말하는 이를 찾습니다."),
                     ("말하는 이가 그리워하는 사람은 누구인가요?",who,"다시 듣고 싶다는 웃음소리의 주인을 찾습니다."),
                     ("말하는 이의 마음을 쓰세요.", "보고 싶은 그리움", "‘다시 듣고 싶어’가 그리움을 드러냅니다."),
                     ("장소와 그곳에 머문 까닭을 쓰세요.",f"{place}, {who}의 웃음을 다시 듣고 싶어서","장소와 인물의 바람을 함께 설명합니다."),
                     ("‘한참을’이 말하는 이의 마음을 어떻게 드러내나요?", "오래 머무는 행동으로 그리움을 보여 줍니다.", "시간을 나타내는 말과 감정을 연결합니다."),
                     ("‘서 있었다’를 ‘지나쳤다’로 바꾸면 어떤 차이가 생길까요?", "그리움에 오래 머무는 모습이 약해집니다.", "머무름과 이동을 비교한 근거를 인정합니다."),
                     ("‘나는 무관심하다’는 해석을 표현 두 곳을 들어 반박하세요.", "‘다시 듣고 싶어’와 ‘한참을’에서 기다리는 마음이 드러납니다.", "바람과 행동을 모두 근거로 들어 해석합니다."),
                     ("대상의 이름 없이 그리움을 드러낼 다음 한 행을 쓰고 표현 의도를 설명하세요.", "내 발끝이 그 자리에서 뿌리를 내린다.", "기다림을 뿌리로 나타냈습니다. 앞 행의 상황과 일치하는 다른 표현도 인정합니다."))
        ask,answer,guide = questions[tier]
        return item(line+" "+ask,answer,guide)
    if unit in {"설득하는글읽기","주장과반론"}:
        total = 20+i
        return item(f"동아리원 {total}명 중 {total-2}명이 찬성해 ‘전교생이 원한다’고 주장했다. 근거의 문제와 보완 방법을 쓰세요.",
                    "동아리만 조사했으므로 여러 학년과 학급의 의견을 더 조사한다.", "전체 대상과 조사 대상의 차이, 보완 방법을 각각 확인합니다.")
    if unit == "물질의규칙성":
        number = 3 + i%18
        symbol = "Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca".split()[number-3]
        outer = 1 + (number-3)%8
        if tier>=4 or i>=18:
            period = 3 if i<18 else 2
            shells = 10 if period==3 else 2
            return item(f"원자 번호 {number}인 {symbol}과 같은 족에 속하는 {period}주기 원소의 원자 번호는? 자기 자신도 포함합니다.",
                        shells+outer,f"{period}주기에서 바깥 전자가 {outer}개인 원소를 찾습니다. 원자 번호는 {outer+shells}입니다.")
        return item(f"원자 번호 {number}인 중성 원자 {symbol}의 가장 바깥 전자 껍질에는 전자가 몇 개 있나요?",outer,
                    f"전자 {number}개를 껍질별로 배치하면 가장 바깥에 {outer}개가 남습니다.")
    if unit=="합리적선택":
        return item(f"같은 비용인 활동 중 하나만 할 수 있다. 독서의 편익은 {i+10}점, 산책은 {i+8}점, 영화는 {i+5}점이다. 독서를 선택할 때 포기한 최대 편익은?",
                    f"{i+8}점", "선택하지 않은 대안 중 편익이 가장 큰 산책의 가치입니다.")
    if unit=="사료읽기":
        purpose = ("축제를 연 목적","당일 발생한 사건","참가자가 느낀 감정")[i%3]
        if tier>=4:
            return item(f"가상의 기록이다. 갑은 주최 측의 행사 당일 공지, 을은 {i+1}년 뒤 작성한 참가자의 회고록이다. {purpose}을 조사할 때 두 자료를 어떻게 비교할까?",
                        "작성자의 입장과 기록 시점을 나누어 두 기록을 비교하고 다른 당일 자료와 대조한다.",
                        "작성자의 역할, 기록 시점, 다른 자료를 통한 검증에 근거한 설명을 인정합니다.")
        return item(f"가상 기록 두 편이 있다. 갑은 행사 당일 참가자의 일기, 을은 {i+1}년 뒤 주최 측의 홍보 글이다. 행사 당시 개인의 느낌을 알아보기에 더 직접적인 자료는?",
                    "갑", "당일 참가자가 직접 쓴 글입니다. 한 사람의 경험이 전체를 대표하지는 않습니다.")
    if unit=="공정한약속":
        return item(f"친구 {a}명이 {a*b}분 동안 악기 한 개를 함께 씁니다. 모두 같은 시간씩 쓰려면 어떻게 나누면 좋을까요?",
                    f"한 사람에 {b}분씩 순서를 정해 사용해요.", "사용 기회와 시간을 모두 고르게 나눈 방법인지 봅니다.")
    if unit=="순차와반복":
        return item(f"x를 {b}로 정한 뒤 ‘x에 {a} 더하기’를 {i+2}번 반복합니다. 마지막 x의 값은?",b+a*(i+2), f"{b} + {a} × {i+2} = {b+a*(i+2)}")
    if unit=="자원관리":
        left = a+3
        return item(f"천 {a*b*10+left} cm가 있습니다. 주머니 {b}개를 만들 때 하나마다 {a*10} cm씩 씁니다. 남은 길이와 활용 방법 한 가지를 쓰세요.",
                    f"{left} cm, 고리 장식으로 사용해요.", f"{a*b*10+left} - {b*a*10} = {left}입니다. 남은 길이로 가능한 활용 방법이어야 합니다.")
    if unit=="소비생활":
        return item(f"예산이 {a*1000}원입니다. {b*100}원짜리 간식을 {a}개 사면 예산에 비해 얼마가 남거나 모자라나요?",
                    f"{abs((10-b)*a*100)}원 "+("남음" if b<10 else "부족" if b>10 else "차이"),"예산에서 수량과 단가를 곱한 값을 뺍니다.")
    if unit=="박자와리듬":
        return item(f"4분의 4박자 악보 {i+2}마디를 4분음표로만 채우면 모두 몇 개가 필요한가요?",4*(i+2), f"한 마디에 네 개이므로 4 × {i+2}개입니다.")
    if unit=="색과표현":
        low, high = 1+(i//7)%4, 10-(i//7)%4
        return item(f"명도가 1에서 10까지인 색이 있어요. 명도 {a} 배경에서 명도 {low}과 명도 {high} 중 어느 쪽의 차이가 더 큰가요?", high if a<=5 else low, f"명도 차이 {abs(a-low)}와 {abs(high-a)}를 비교합니다.")
    if unit=="협동경기":
        return item(f"{a}명이 한 팀이 되어 공을 모두 {a*b}번 던집니다. 기회를 고르게 나누는 방법을 정하세요.",f"한 명이 {b}번씩 돌아가며 던집니다.", "참여 횟수와 순서 모두를 고려해야 합니다.")
    if unit=="EverydayEnglish":
        mins = 5 + (b-2)%10*5
        return item(f"‘Meet me at the library at {a}:00. Come {mins} minutes early.’ 몇 시 몇 분까지 와야 하나요?",f"{a-1}시 {60-mins}분",f"약속 시각에서 {mins}분을 뺍니다.")
    if unit=="우리지역의인구변화":
        return item(f"가상 마을의 인구가 {1000+i}명에서 {1000+i+a}명으로 바뀌었습니다. 인구는 몇 명 늘었나요?",a,f"{1000+i+a} - {1000+i} = {a}")
    if unit=="식물의자람과환경":
        if i%2:
            return item(f"같은 모종의 자람을 비교합니다. 햇빛과 온도는 같고 물을 하루 {a*10} mL, {(a+b)*10} mL씩 주었습니다. 달리한 조건은?", "물의 양","두 모종에 준 물의 양만 다르게 했습니다.")
        return item(f"같은 모종의 자람을 비교합니다. 물과 온도는 같고 햇빛을 하루 {a}시간, {a+1+b%5}시간씩 받게 했습니다. 달리한 조건은?", "햇빛을 받는 시간","두 모종이 햇빛을 받는 시간만 다르게 했습니다.")


def practice(p, i, tier, topic, turn):
    term, sep, meaning = topic.replace("：", ":").partition(":")
    term, meaning = term.strip(), meaning.strip()
    if sep and term and meaning and len(term) <= 35 and len(meaning) <= 70:
        if turn == 0:
            return item(f"다음 설명에 알맞은 말은 무엇인가요?  {meaning}", term, f"핵심 뜻은 ‘{meaning}’입니다.")
        if turn==1 and p.unit != "물의 상태 변화":
            return item(f"‘{term}’의 뜻을 쓰세요.",meaning, "선생님이 제시한 뜻을 기준으로 같은 의미의 표현도 인정합니다.")
    if "수학" in p.subject or p.subject in {"대수","미적분","미적분Ⅰ","미적분Ⅱ","확률과 통계","기하"}:
        q = math_by_unit(p, i, tier, topic)
        if q:
            return q
    q = contextual(p, i, tier)
    if q:
        return q
    raise ValueError(f"‘{p.unit}’은 기본 학습지에서 아직 지원하지 않습니다. 단원 예시를 선택하거나 ‘용어:뜻’을 문항 수만큼 입력하세요. 직접 출제와 AI도 이용할 수 있습니다.")


def local_items(p):
    topics = p.topics
    if len(topics) > p.count:
        # 문항보다 주제가 많으면 개념을 함께 묻되 교사가 넣은 뜻은 문제에 노출하지 않는다.
        topics = [" · ".join(re.split("[:：]", t)[0] for t in topics[i::p.count]) for i in range(p.count)]
    if any(len(t) > 90 for t in topics):
        raise ValueError("기본 학습지는 한 문제에 담을 주요 내용을 90자 이내로 나누거나 문제 수를 늘려 주세요.")
    return [practice(p, i+p.variation, TIERS.index(tier), topics[i % len(topics)], i // len(topics))
            for i, tier in enumerate(p.tiers)]


# 수식 입력은 코드로 실행하지 않는다. 알려진 발문과 정확한 유리수만 재계산한다.
_NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:/[+-]?\d+)?"
_UNITS = {"%": ("", Fraction(1,100)), "m": ("cm",100), "km": ("cm",100000),
          "mm": ("cm",Fraction(1,10)), "L": ("mL",1000), "kg": ("g",1000), "도": ("°",1)}


def normalized(value):
    """0.5, 1/2, 50% 및 길이·부피·질량의 같은 값은 같은 보기로 센다."""
    raw = plain_math(value)
    text = re.sub(r"\s+", "", raw)
    if re.search(r"\d\s+\d", raw):
        return raw
    m = re.fullmatch(f"({_NUMBER})([°%℃a-zA-Z가-힣]*)",text)
    if not m:
        return text
    top, _, bottom = m[1].partition("/")
    if bottom and not int(bottom):
        raise ValueError("분모가 0인 보기나 답은 사용할 수 없습니다.")
    unit, scale = _UNITS.get(m[2], (m[2],1))
    return (Fraction(top)/int(bottom or 1)*scale, unit)


def angle_key(prompt):
    """출제 변수를 공유하지 않고 학생에게 보이는 수치와 각의 성질로 다시 푼다."""
    v = [int(x) for x in re.findall(r"(\d+)°",prompt)]
    if not v:
        return
    x = v[0]
    if "중 예각" in prompt or "중 둔각" in prompt:
        eligible = [a for a in v if (0<a<90 if "예각" in prompt else 90<a<180)]
        return eligible[0] if len(eligible)==1 else None
    if "안쪽 0°에 맞췄어요" in prompt and len(v)==3 and v[1]+v[2]==180:
        return v[1]
    if "직각으로 줄이려면" in prompt:
        return x-90
    if "직각보다" in prompt:
        return 90+x if "큰" in prompt else 90-x
    if "바깥쪽 0°에서" in prompt:
        return 180-v[-1]
    if "부채" in prompt and len(v)==2:
        return sum(v)
    if "부채" in prompt and len(v)==3:
        return x+v[2]-v[1]
    if "삼각형의 두 각" in prompt and len(v)==2:
        return 180-sum(v)
    if "일직선을 이루는" in prompt:
        return 180-x
    if "직각을" in prompt and "나눴" in prompt:
        return abs((90-x)-x)
    if "안쪽 눈금" in prompt and len(v)==2:
        return abs(v[1]-x)
    if "두 각은 직각" in prompt:
        return 360-2*90-x
    if "두 각의 크기가 같" in prompt or "직선 위의 각" in prompt:
        return Fraction(180-x,2)
    if "똑같은 두 각" in prompt:
        return abs((180-x-x)-90)
    if "차이" in prompt or "다른 각보다" in prompt:
        # 작은 각 후보를 모두 대입하고 유일한 해인지 확인한다.
        pair = (360 if "사각형" in prompt else 180) - sum(v[:-1])
        pairs = [(a,pair-a) for a in range(1,180) if a<pair-a<180 and pair-2*a==v[-1]]
        if len(pairs)==1:
            return pairs[0][int("큰 각은" in prompt)]
    if "바깥쪽 눈금" in prompt and len(v)==3:
        return 180-(180-v[1])-v[2]
    if "다른 세 각" in prompt:
        return Fraction(360-x,3)
    if "씩 커집니다" in prompt:
        total = 270 if "사각형" in prompt else 180
        triple = next(((a,a+x,a+2*x) for a in range(1,180) if 3*a+3*x==total),None)
        if triple:
            return max(triple) if "가장 큰" in prompt else min(triple)
    if "각각 1°의 몇 배" in prompt:
        pairs = [(a,180-x-a) for a in range(1,180-x) if a<180-x-a]
        if pairs:
            return min(b for _,b in pairs) if "큰 각이 될" in prompt else max(a for a,_ in pairs)
    if "맞꼭지각의 크기" in prompt:
        return x
    if "이웃한 각" in prompt:
        return 180-x



def plain_math(text):
    """조판기가 실제로 지원하는 간단한 식만 수치로 바꾼다."""
    text = text.strip().translate(str.maketrans("−⁄∕", "-//"))
    text = re.sub(r"\\[()\[\]]", "", text)
    text = re.sub(r"\$([^$\n]*[\\/][^$\n]*)\$", r"\1",text)
    text = re.sub(r"(?<!\d)\\(?:d|t)?frac\s*\{([+-]?\d+)\}\s*\{([+-]?\d+)\}",r"\1/\2",text)
    text = re.sub(r"\\(?:times|cdot)\b","×",text).replace(r"\div","÷")
    def mixed(m):
        whole,top,bottom = map(int,m.groups())
        if 0<top<bottom:
            return str(Fraction(whole*bottom+top,bottom))
        return m[0]
    text = re.sub(r"(?<![\d./])(\d+)(?:와\s*|과\s*|\s+)(\d+)/(\d+)(?![\d./])",mixed,text)
    return re.sub(r"(?<=\d)\s*/\s*(?=[+-]?\d)", "/", text)


def arithmetic_key(prompt):
    """한 개의 □까지 허용하는 사칙연산을 (계수, 상수) 쌍으로 계산한다."""
    text = re.sub(r"^(?:다음(?:\s*식)?(?:을|의 값을)?\s*(?:계산|구)(?:해 보세요|하세요|하시오|하여라)|"
                  r"다음 식의 값을 구하고 분모가 그대로인 까닭을 쓰세요|"
                  r"□에 알맞은 수(?:와 풀이 과정을 쓰세요|를 구하세요))[.:：]?\s*", "", prompt)
    text = re.sub(r"(?:의\s*값(?:은|을\s*구(?:하세요|하시오|하여라|해 보세요))|"
                  r"[을를]\s*계산(?:하세요|하시오|하여라|해 보세요)|"
                  r"입니다\.\s*□(?:를 구하세요|는 얼마인가요|에 들어갈 수를 구(?:하세요|하고 이유를 쓰세요))|"
                  r"\s*=\s*\??)[.?]?$", "", text).strip().rstrip("?").strip()
    if (not re.fullmatch(r"[\d.□()+×*÷/=\s-]+",text) or text.count("□")>1
            or text.count("=")!=text.count("□") or not re.search(r"[+×*÷=-]",text)):
        return
    # 숫자 사이의 공백을 제거하지 않는다. 1 1/2를 11/2로 읽는 것을 방지한다.
    tokens = re.findall(r"(?:\d+(?:\.\d+)?|\.\d+|□)(?:/[+-]?\d+)?|\S",text)
    if len(tokens)>80:
        return
    tokens.append("")
    pos=0

    def parse(priority=0):
        nonlocal pos
        token = tokens[pos]
        pos += 1
        if token == "(":
            a,b = parse()
            if tokens[pos] != ")":
                raise SyntaxError
            pos += 1
        elif token in ("+","-"):
            a,b = parse(3)
            if token == "-":
                a,b = -a,-b
        elif token.startswith("□"):
            a,b = Fraction(1,int(token[2:] or 1)),Fraction(0)
        elif re.fullmatch(_NUMBER,token):
            top,_,bottom = token.partition("/")
            a,b = Fraction(0),Fraction(top)/int(bottom or 1)
        else:
            raise SyntaxError
        precedence = {"+":1,"-":1,"×":2,"*":2,"÷":2}
        while precedence.get(tokens[pos],0)>priority:
            op = tokens[pos]
            pos += 1
            c,d = parse(precedence[op])
            if op == "+":
                a,b = a+c,b+d
            elif op == "-":
                a,b = a-c,b-d
            elif op == "÷":
                if c:  # 미지수가 나누는 수이면 일차식이 아니다.
                    raise SyntaxError
                a,b = a/d,b/d
            else:
                a,b = a*d+b*c,b*d
        return a,b

    try:
        a,b = parse()
        if not tokens[pos] and "□" not in text:
            return b
        if tokens[pos]=="=":
            pos += 1
            c,d = parse()
            if not tokens[pos] and a!=c:
                return (d-b)/(a-c)
    except SyntaxError:
        return


def fraction_story_key(text):
    """분수 단원의 발문 전체가 일치할 때에만 문제의 수와 관계로 독립 검산한다."""
    n = r"(\d+(?:/\d+)?)"
    m = re.fullmatch(rf"길이가 {n} m인 끈을 {n} m씩 나누면 몇 묶음에 해당하나요\? 분수로 나타내도 됩니다\.",text)
    if m:
        return Fraction(m[1])/Fraction(m[2])
    m = re.fullmatch(rf"한 병에 {n} L씩 담습니다\. {n}병에 담기는 양은 몇 L인가요\?",text)
    if m:
        return Fraction(m[1])*Fraction(m[2])
    m = re.fullmatch(rf"길이가 {n} m인 리본에서 {n} m만큼 잘랐습니다\. 남은 길이는 몇 m인가요\?",text)
    if m:
        return Fraction(m[1])-Fraction(m[2])
    m = re.fullmatch(rf"병에 물이 {n} L 있습니다\. {n} L 더 부으면 모두 몇 L인가요\?",text)
    if m:
        return Fraction(m[1])+Fraction(m[2])
    m = re.fullmatch(rf"어떤 수에 ([×÷]) {n}를 해야 하는데 실수로 ([×÷]) {n}를 하여 {n}가 되었습니다\. 바른 결과는\?",text)
    if m:
        old = Fraction(m[5])
        x = old/Fraction(m[4]) if m[3]=="×" else old*Fraction(m[4])
        return x*Fraction(m[2]) if m[1]=="×" else x/Fraction(m[2])
    m = re.fullmatch(rf"{n}에서 시작해 한 번에 × {n} 또는 ÷ {n}를 합니다\. 두 연산을 각각 한 번 이상 써서 총 5번 계산할 때 가장 큰 값은\?",text)
    if m:
        a,b,c = map(Fraction,m.groups())
        return max(a*b**k/c**(5-k) for k in range(1,5))
    m = re.fullmatch(r"서로 다른 두 진분수의 분모는 모두 (\d+)이고 합은 (\d+)/(\d+)입니다\. 가능한 분자 중 큰 쪽의 최솟값은\?",text)
    if m:
        d,s,t = map(int,m.groups())
        if d==t and 3<=s<=2*d-3:
            return s//2+1
    m = re.fullmatch(r"분모가 (\d+)인 두 진분수의 합이 1보다 작습니다\. 두 분자가 모두 홀수이고 서로 다를 때 가능한 가장 큰 합은\?",text)
    if m and int(m[1])>=5:
        d = int(m[1])
        return Fraction(d-1 if d%2 else d-2,d)



# 초등 6학년의 수치형 발문. 출제 순번이나 난이도 대신 문제에 적힌 값을 다시 읽는다.
_SIXTH_RULES = (
    (r"각뿔의 모서리가 (\d+)개입니다\. 밑면이 같은 각기둥의 모서리는 몇 개인가요\?",lambda e:e*3/2),
    (r"밑면의 변이 (\d+)개인 각기둥의 꼭짓점은 모두 몇 개인가요\?",lambda n:2*n),
    (r"학생 (\d+)명의 희망 활동을 띠그래프로 나타냈습니다\. 독서가 (\d+)%라면 독서를 고른 학생은 몇 명인가요\?",lambda n,p:n*p/100),
    (r"구슬 (\d+)개 중 (\d+)개가 노란색입니다\. 노란색 구슬은 전체의 몇 %인가요\?",lambda n,k:100*k/n),
    (r"전체 구슬의 (\d+)%인 노란 구슬이 (\d+)개입니다\. 전체 구슬은 몇 개인가요\?",lambda p,k:100*k/p),
    (r"가로 (\d+) cm, 세로 (\d+) cm, 높이 (\d+) cm인 직육면체의 겉넓이는 몇 cm²인가요\?",lambda a,b,h:2*a*b+2*h*(a+b)),
    (r"가로 (\d+) cm, 세로 (\d+) cm, 높이 (\d+) cm인 직육면체의 부피는 몇 cm³인가요\?",lambda a,b,h:a*b*h),
    (r"위에서 본 (\d+)칸 중 (\d+)칸에는 쌓기나무를 (\d+)층씩, 나머지에는 1층씩 쌓았습니다\. 모두 몇 개인가요\?",lambda n,k,h:n+k*(h-1)),
    (r"쌓기나무를 바닥부터 차례로 (\d+)개, (\d+)개, (\d+)개씩 총 세 층으로 쌓았습니다\. 모두 몇 개인가요\?",lambda a,b,c:a+b+c),
    (r"구슬 (\d+)개를 지민이와 수현이가 (\d+) 대 (\d+)로 나눕니다\. 지민이는 몇 개를 받나요\?",lambda n,a,b:n*a/(a+b)),
    (r"비례식 (\d+) : (\d+) = □ : (\d+)에서 □는 얼마인가요\?",lambda a,b,d:a*d/b),
    (r"반지름이 (\d+) cm인 원의 넓이는 몇 cm²인가요\? \(원주율 (\d+(?:\.\d+)?)\)",lambda r,pi:r*r*pi),
    (r"반지름이 (\d+) cm인 원의 둘레는 몇 cm인가요\? \(원주율 (\d+(?:\.\d+)?)\)",lambda r,pi:r*2*pi),
    (r"원기둥의 밑면 반지름은 (\d+) cm입니다\. 전개도에서 옆면의 가로가 밑면의 둘레와 같다면 가로는 몇 cm인가요\? \(원주율 (\d+)\)",lambda r,pi:r*2*pi),
    (r"원뿔 밑면의 둘레가 (\d+) cm라면 밑면의 반지름은 몇 cm인가요\? \(원주율 (\d+)\)",lambda c,pi:c/(2*pi)),
    (r"구의 중심을 지나는 평면으로 자른 단면의 지름은 (\d+) cm입니다\. 구의 반지름은 몇 cm인가요\?",lambda d:d/2),
)


def sixth_numeric_key(text):
    for pattern, solve in _SIXTH_RULES:
        m = re.fullmatch(pattern,text)
        if m:
            return solve(*map(Fraction,m.groups()))


def recalculate(q):
    text = plain_math(q["question"]).removesuffix(" 풀이 과정을 함께 쓰세요.")
    graphic = q.get("graphic")
    if graphic and graphic["type"]=="line" and "기울기" in text:
        return graphic["a"]
    if "°" in text:
        return angle_key(text)
    for solver in (arithmetic_key, fraction_story_key, sixth_numeric_key):
        key = solver(text)
        if key is not None:
            return key
    m = re.match(r"^첫째항이 (\d+), 공차가 (\d+)인 등차수열의 제(\d+)항",text)
    if m:
        start, step, n = map(int,m.groups())
        return start+(n-1)*step
    m = re.match(r"^등차수열 (\d+), (\d+), (\d+), …의 첫 (\d+)개 항의 합",text)
    if m:
        a,b,c,n = map(int,m.groups())
        if b-a==c-b:
            return sum(a+(b-a)*k for k in range(n))
    m = re.match(r"^방정식 (\d+)x \+ (\d+) = (-?\d+)의 해",text)
    if m:
        a,b,c = map(int,m.groups())
        return Fraction(c-b,a)
    m = re.match(r"^일차함수 y = (-?\d+)x ([+-]) (\d+)에서 x = (-?\d+)일 때 y",text)
    if m:
        return int(m[1])*int(m[4])+int(m[2]+m[3])
    m = re.match(r"^이차방정식 x² \+ (\d+)x - (\d+) = 0의 양의 근",text)
    if m:
        b,c = map(int,m.groups())
        return next((x for x in range(1,min(c+1,10000)) if x*(x+b)==c),None)


def review_question(p, q, guide):
    issues = []
    options = q.get("choices",[])
    value = options[int(q["answer"])-1] if options else q["answer"]
    number = q["number"]
    text = q["question"]
    prompt = text+q.get("material","")
    math = "수학" in p.subject or p.subject in {"대수","미적분","미적분Ⅰ","미적분Ⅱ","기하","확률과 통계"}
    q["verified"] = False
    if math:
        joined = " ".join(plain_math(s) for s in [prompt,value,*options,q["explanation"]])
        if re.search(r"(?:\d\s*/|÷)\s*[+-]?0+(?:\.0+)?(?![\d.])|\\(?:d|t)?frac\{[^{}]*\}\{0+\}",joined):
            raise ValueError(f"{number}번에 0으로 나누는 식이 있습니다. 수치와 분모를 바꿔 다시 출제하세요.")
        if any(joined.count(a)!=joined.count(b) for a,b in (("(",")"),("{","}"),("[","]"))) or "$" in joined or "\\" in joined:
            issues.append("괄호, 분수선, 수식 기호가 정확히 표시되는지 확인하세요.")
        if "반올림" in prompt and not re.search(r"자리|째|단위|정수",prompt):
            issues.append("반올림하는 자리를 지정하세요.")
        asked = re.search(r"몇\s*(cm|km|mm|mL|m|L|kg|g|도|℃|%)",text)
        ans = normalized(value)
        if asked and isinstance(ans,tuple) and ans[1] and not value.endswith((asked[1],"°" if asked[1]=="도" else asked[1])):
            issues.append("문제에서 요청한 단위와 답의 단위를 맞추세요.")
        try:
            key = recalculate(q)
        except (ZeroDivisionError, ValueError) as err:
            raise ValueError(f"{number}번의 수식이나 분모를 계산할 수 없습니다.") from err
        expected_unit = asked[1] if asked else ("°" if "°" in text else "")
        unit,scale = _UNITS.get(expected_unit,(expected_unit,1))
        if key is not None and isinstance(ans,tuple) and ans[1] in ("",unit):
            if ans[0]!=key*(scale if ans[1] or value.endswith("%") else 1):
                raise ValueError(f"{number}번의 정답이 별도 계산 결과와 다릅니다. 조건과 정답을 수정하거나 다시 출제하세요.")
            q["verified"] = True
        elif p.ai or q.get("kind")=="서술형":
            issues.append("자동 검산 범위 밖입니다. 조건과 풀이, 정답을 직접 확인하세요.")
        if p.ai and "각도" in p.unit and not re.search("°|도씩|몇 도|직각|예각|둔각|각도기|삼각형|사각형",text):
            issues.append("각도 단원에 맞는 수치와 조건을 제시하세요.")
    if p.ai and not q["verified"] and not math:
        issues.append("제시 자료와 모범 답안, 해설의 근거를 확인하세요.")
    if p.ai and any(word in text for word in ("다음 표","아래 표","다음 그림","아래 그림","다음 글","아래 글")) and not (q.get("material") or q.get("graphic")):
        issues.append("발문이 가리키는 그림이나 자료가 빠졌는지 확인하세요.")
    if p.ai and p.level=="elementary" and not p.allow_advanced and re.search("미분|로그함수|이차방정식|삼각함수|연립방정식|합성함수", prompt):
        issues.append("초등학교 범위를 벗어나는 용어를 확인하세요.")
    if options:
        rubric = "정답 하나를 고르면 만점입니다. 여러 개를 고르거나 다른 답을 고르면 0점입니다."
    elif q.get("kind")=="단답형":
        rubric = "정답과 같은 값을 인정합니다. 요구한 단위나 형식을 빠뜨리면 배점의 절반을 인정합니다."
    elif math:
        rubric = "풀이를 요구한 경우 조건에 맞는 식 40%, 계산 과정 40%, 답과 단위 20%를 각각 인정합니다. 답만 묻는 경우 같은 값이면 만점입니다."
    else:
        rubric = "자료에 맞는 핵심 내용 60%, 근거와 설명 40%를 각각 인정합니다. 짧은 답만 묻는 경우 뜻이 같으면 만점입니다."
    q.update(review=issues, rubric=rubric, objective=guide["goal"])


def organize(p, questions):
    guide = guidance(p)
    warnings = list(guide.pop("warnings"))
    examples = {}
    for q in questions:
        review_question(p,q,guide)
        if p.ai and not (q["verified"] and q["review"]==[] and arithmetic_key(plain_math(q["question"])) is not None):
            signature = re.sub(r"[\s.,?!]+", "", re.sub(r"\d+(?:\.\d+)?", "#", q["question"]+q.get("material","")))
            if signature in examples:
                q["review"].append(f"{examples[signature]}번과 문항 구조가 비슷합니다. 수치 외에 풀이 방법도 다른지 확인하세요.")
            else:
                examples[signature] = q["number"]
    pending = sum(bool(q["review"]) for q in questions)
    if pending:
        warnings.append(f"교사 확인이 필요한 문항이 {pending}개 있습니다. 배포하기 전에 정답과 자료를 검토하세요.")
    size, remainder = divmod(p.count, p.pages)
    sheets = []
    for i in range(p.pages):
        start = i * size + min(i, remainder)
        sheets.append(questions[start:start + size + (i < remainder)])
    return dict(ai="ok" if p.ai else "local", sheets=sheets, warnings=warnings, curriculum=guide,
                settings=p.model_dump(exclude={"content", "ai"}))


def ask_ai(service, context, p, backend):
    try:
        if p.model_fields_set.intersection({"semester","academic_year","allow_advanced","tier_plan"}) or p.variation:
            context = {**context, "출제 범위": {"학년도":p.academic_year, "학기":p.semester,
                       "선행학습 허용":p.allow_advanced, "변형 번호":p.variation, **guidance(p)}}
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
