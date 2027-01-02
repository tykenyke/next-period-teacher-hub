"""시험 문항 생성과 검증. 학교명·시험명 등 인쇄용 정보는 브라우저에만 둔다."""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import random
import re

from pydantic import Field, model_validator

from language import ExamItem, has_sensitive
from worksheets import TIERS, WorksheetRequest, ask_ai, local_items, normalized, organize

# 단원 예시와 실제 기본 출제의 범위를 일치시킨다.
EXAMPLES = {
    "국어": ("글을 읽고 내용 파악하기", "인물의 마음, 사건의 원인, 중심 내용"),
    "영어": ("Everyday English", "대화의 목적, 장소와 시간, 안내문 읽기"),
    "과학": ("식물의 자람과 환경", "생장 조건, 변인 통제, 실험 결과 해석"),
    "사회": ("우리 지역의 인구 변화", "인구 자료 비교, 인구 증감, 그래프 읽기"),
    "수학": ("일차함수", "기울기, y절편, 함숫값"),
}
ADD = ("분수의 덧셈과 뺄셈", "분모가 같은 분수의 덧셈, 분모가 같은 분수의 뺄셈")
PRODUCT = ("분수의 곱셈과 나눗셈", "분수의 곱셈, 분수의 나눗셈")
GUIDES = {
    "국어": "독립적인 창작 지문이나 대화를 material에 넣고 읽기·문법·표현 문제를 낸다.",
    "영어": "영어 지문이나 대화를 material에 넣고 우리말로 묻는다. 음원이 필요한 문제는 제외한다.",
    "수학": "계산과 풀이를 검산한다. 필요한 수식과 도형 조건은 빠짐없이 제시한다.",
    "과학": "실험 조건과 관찰 기록을 제시한다. 가능하면 표 또는 ㄱ, ㄴ, ㄷ 보기 문항을 구성한다.",
    "사회": "자료를 읽고 판단하는 문제를 낸다. 가상 통계는 가상 자료로 표시한다. 사료를 지어내지 않는다.",
    "일반": "교과 특성에 맞는 제시 자료와 성취 목표에 맞춰 출제한다.",
}


SUBJECT_STYLES = {
    "수학": ["대수", "미적분", "미적분Ⅰ", "미적분Ⅱ", "기하", "확률과 통계", "공통수학1", "공통수학2"],
    "국어": ["문학", "독서", "화법과 작문", "언어와 매체"],
    "사회": ["역사", "한국사", "세계사", "지리", "경제", "정치와 법", "생활과 윤리"],
    "과학": ["물리", "화학", "생명과학", "지구과학"],
}
SEQUENCE = ("등차수열", "일반항, 공차, 수열의 합")


def subject_style(subject):
    for key in EXAMPLES:
        if key in subject:
            return key
    for style, names in SUBJECT_STYLES.items():
        if any(subject.startswith(name) for name in names):
            return style
    return "일반"


class ExamRequest(WorksheetRequest):
    choice_count: int = Field(ge=0)
    short_count: int = Field(ge=0)

    @model_validator(mode="after")
    def check_types(self):
        if self.choice_count + self.short_count > self.count:
            raise ValueError("선택형과 단답형의 합은 전체 문제 수를 넘을 수 없습니다.")
        return self

    @property
    def kinds(self):
        return (["선택형"] * self.choice_count + ["단답형"] * self.short_count +
                ["서술형"] * (self.count - self.choice_count - self.short_count))


def make(question, answer, explanation, material="", statements=()):
    return ExamItem(question=question, answer=str(answer), explanation=explanation,
                    material=material, statements=list(statements), choices=[])


def numeric_choices(value):
    v = Fraction(value)
    step = Fraction(1, v.denominator)
    return [str(v + k*step) for k in (1, -1, 2, 3, 4, 5) if v + k*step >= 0 or v < 0][:4]


def choose(q, wrong, i):
    others = list(dict.fromkeys(str(x) for x in wrong if str(x) != q.answer))
    if len(others) < 4:
        raise ValueError("서로 다른 오답 네 개가 필요합니다. 단답형 또는 서술형으로 바꿔 주세요.")
    choices = [q.answer, *others[:4]]
    random.Random(181 + i).shuffle(choices)
    q.choices = choices
    q.explanation = f"{q.answer} — {q.explanation}"
    q.answer = str(choices.index(q.answer)+1)


def math_item(p, i, tier, base, kind):
    if "일차함수" in p.unit and "기울기" in base.question and "," not in base.answer and tier < 2 and i % 2 == 0:
        a, b = int(base.answer), 1 + (3*i) % 5 + 5 * (i // 40)
        if tier == 1 and i%3 == 0:
            b = -b
        q = make("다음 그래프에서 직선의 기울기를 구하시오.", a,
                 f"x가 1 증가할 때 y는 {a}만큼 변한다.")
        return q, numeric_choices(a), {"type":"line","a":a,"b":b}
    answer = base.answer.split()[0].removesuffix("°")
    if re.fullmatch(r"-?\d+(?:/\d+)?", answer):
        unit = base.answer[len(answer):]
        wrong = [c + unit for c in numeric_choices(answer)]
    elif re.fullmatch(r"\d+\.\d+", answer):
        value = Decimal(answer)
        step = Decimal(1).scaleb(value.as_tuple().exponent)
        wrong = [str(value + k*step) + base.answer[len(answer):]
                 for k in (1, -1, 2, -2, 3, 4) if value+k*step >= 0]
    elif re.fullmatch(r"-?\d+(?:, -?\d+)+", base.answer):
        first, rest = base.answer.split(",", 1)
        wrong = [f"{n},{rest}" for n in numeric_choices(first)]
    elif ", y =" in base.answer:
        slope, rest = base.answer.split(", y =")
        wrong = [f"{a}, y = {a}x {rest.split('x',1)[1].strip()}" for a in numeric_choices(slope)]
    else:
        raise ValueError("이 수학 주제는 AI 출제 또는 서술형으로 이용해 주세요.")
    prompt = base.question
    if kind != "서술형":
        prompt = (prompt.replace("알맞은 수와 풀이 과정을 쓰세요.", "알맞은 수를 구하세요.")
                        .replace("수를 구하고 이유를 쓰세요.", "수를 구하세요.")
                        .replace("구하고 분모가 그대로인 까닭을 쓰세요.", "구하세요.")
                        .replace("두 방법으로 구하세요.", "구하세요."))
    elif not any(word in prompt for word in ("이유", "풀이", "까닭", "방법")):
        prompt += " 풀이 과정을 함께 쓰세요."
    q = make(prompt, base.answer, base.explanation)
    return q, wrong, None


# 모든 지문은 이 앱에서 사용할 수 있도록 작성한 짧은 예시다.
READINGS = {
    "국어": [
        ("운동장 끝에서 작은 새가 자꾸 넘어졌다. 유나는 뛰어가려다 걸음을 멈추었다. 새가 놀랄까 봐 멀리서 선생님을 불렀다.",
         "유나가 걸음을 멈춘 까닭은?", "새가 놀랄까 봐", "길을 잃어서|비가 내려서|친구를 만나서|운동장이 좁아서", "마지막 문장에 유나가 조심한 이유가 나타난다."),
        ("아버지가 고쳐 주신 낡은 시계가 다시 째깍였다. 나는 두 손으로 시계를 꼭 쥐었다. 입꼬리가 저절로 올라갔다.",
         "글쓴이의 마음으로 가장 알맞은 것은?", "기쁨", "걱정|부끄러움|두려움|서운함", "입꼬리가 올라가는 행동에서 기쁜 마음을 알 수 있다."),
        ("민서  우리 반 책장을 더 자주 이용하게 하려면 어떻게 할까?\n도윤  매주 한 명씩 재미있게 읽은 책을 소개하자. 친구의 추천을 들으면 읽고 싶은 책이 생길 거야.",
         "도윤이 제안한 방법은?", "매주 책을 소개한다.", "책장을 복도로 옮긴다.|새 책을 산다.|책을 반납한다.|독서 시간을 줄인다.", "도윤의 첫 문장에 제안이 드러난다."),
        ("나무가 많은 골목은 여름에도 시원하다. 잎이 햇빛을 가리고, 잎에서 물이 수증기로 바뀌며 주변의 열을 가져가기 때문이다.",
         "이 글의 중심 내용은?", "나무가 골목을 시원하게 하는 까닭", "골목길의 역사|나뭇잎의 색깔|나무의 나이|계절에 따라 달라지는 옷차림", "두 번째 문장이 첫 문장의 현상을 설명한다."),
        ("어제는 한 줄도 못 넘기던 줄넘기를 오늘은 세 번이나 해냈다. 내일은 다섯 번에 도전할 생각이다.",
         "글쓴이가 다음 날 하려는 일은?", "줄넘기 다섯 번 하기", "줄넘기 세 번 하기|줄넘기 사기|친구와 달리기|한 줄 일기 쓰기", "마지막 문장에 다음 목표가 명시되어 있다."),
        ("점심시간이 끝나자 복도에 우산 하나가 남았다. 주인을 찾는 쪽지를 붙인 지 얼마 지나지 않아, 젖은 신발을 신은 아이가 반갑게 우산을 안았다.",
         "쪽지를 붙인 목적은?", "우산 주인을 찾으려고", "신발을 말리려고|비를 피하려고|우산을 팔려고|친구를 놀리려고", "‘주인을 찾는 쪽지’에서 목적을 알 수 있다."),
        ("나는 발표 순서를 기다리며 손바닥에 맺힌 땀을 닦았다. 첫 문장을 세 번이나 속으로 되뇌었다.",
         "발표를 앞둔 ‘나’의 마음은?", "긴장감", "따분함|분노|뿌듯함|그리움", "땀을 닦고 첫 문장을 반복하는 행동이 단서이다."),
        ("하루 동안 버린 종이컵을 모아 보니 큰 상자가 가득 찼다. 다음 날부터 우리 반은 물을 마실 때 각자 컵을 가져오기로 했다.",
         "우리 반이 컵을 가져오기로 한 이유는?", "종이컵 쓰레기를 줄이려고", "물을 아끼려고|컵을 꾸미려고|상자를 만들려고|컵의 크기를 비교하려고", "버린 종이컵이 상자를 가득 채운 일이 결정의 계기가 됐다."),
    ],
    "영어": [
        ("A: What time is the school play?\nB: It starts at three. Let's meet at two thirty.",
         "두 사람이 만나기로 한 시각은?", "2:30", "2:00|3:00|3:30|4:00", "meet at two thirty는 두 시 삼십 분에 만나자는 뜻이다."),
        ("Please return your books here. Keep your voice down while others read.",
         "안내문이 붙어 있을 장소로 알맞은 곳은?", "도서관", "운동장|수영장|꽃집|버스 정류장", "책을 반납하고 다른 사람들이 독서하는 곳이다."),
        ("A: I left my umbrella at home.\nB: You can share mine. We live on the same street.",
         "B가 제안한 일은?", "우산을 함께 쓴다.", "택시를 탄다.|우산을 산다.|집에서 기다린다.|거리를 청소한다.", "share mine은 자신의 우산을 함께 쓰자는 뜻이다."),
        ("Art Club | Day | Room\nPainting | Monday | 201\nDrawing | Friday | 105",
         "금요일 활동 장소는?", "Room 105", "Room 201|Room 101|Room 210|Room 205", "Friday 행의 Room 열을 확인한다."),
        ("I have four legs and a long tail. I say meow when I want food.",
         "글에서 설명한 동물은?", "a cat", "a horse|a bird|a fish|a cow", "meow는 고양이 울음소리이다."),
        ("A: May I borrow your pencil?\nB: Sure. Here you are.",
         "A가 빌리려는 물건은?", "a pencil", "a pen|a notebook|a ruler|a bag", "borrow 뒤에 빌리려는 물건이 나온다."),
        ("The game is now on Sunday, not Saturday. Heavy rain is expected on Saturday.",
         "경기가 열리는 요일은?", "Sunday", "Saturday|Friday|Monday|Thursday", "now on Sunday는 경기일이 일요일로 바뀌었다는 뜻이다."),
        ("Bring a clean bottle to class tomorrow. We will turn old bottles into small flower pots.",
         "내일 병으로 만들 물건은?", "화분", "컵|액자|꽃병|필통", "turn A into B는 A를 B로 바꾸는 뜻이다. 결과물은 flower pots이다."),
    ],
}


def inference(style, i, tier, kind):
    """행사 안내문에서 일정 변경, 예외 및 참가 조건을 결합해 판단한다."""
    english = style == "영어"
    activity = (("과학 전시회","Science Fair"), ("토론회","Debate"), ("글쓰기 교실","Writing Class"),
                ("독서 모임","Book Club"), ("영화제","Film Festival"))[i % 5][english]
    room = (i // 5 + 1) * 100 + 1 + i % 5
    h = 9 + i % 7
    start = h*60 + 10 * (i % 4)
    end = start + 45 + i % 3 * 5
    early, delay, walk = 10 + i % 4, 5 + i % 5, 6 + i % 6
    def clock(t):
        return f"{t//60:02d}:{t%60:02d}"
    passage = (f"{activity} | Room {room}\nDoors open at {clock(start)}. The event ends at {clock(end)}."
               if english else f"{activity} 안내 · {room}호\n입장 시작은 {clock(start)}, 종료는 {clock(end)}입니다.")
    prompt, answer, why = "입장이 시작되는 시각은?", start, "공지의 입장 시작 시각을 확인한다."
    if tier == 1:
        prompt, answer, why = "행사가 끝나는 시각은?", end, "입장 시각과 종료 시각을 구분한다."
    if tier >= 2:
        passage += (f" Volunteers must arrive {early} minutes before doors open." if english else
                    f" 도우미는 입장 시작 {early}분 전까지 도착해야 합니다.")
        prompt, answer, why = "도우미가 늦지 않게 도착할 수 있는 마지막 시각은?", start-early, f"입장 시각에서 {early}분을 뺀다."
    if tier >= 3:
        passage += (f" Update: Doors will open {delay} minutes later. The same lead time applies." if english else
                    f" 정정 공지입니다. 입장 시작만 {delay}분 늦추며 도우미의 사전 도착 규정은 유지합니다.")
        answer += delay
        why = f"입장 시각에 {delay}분을 더하고 {early}분을 뺀다."
    if tier >= 4:
        passage += (f" Allow {walk} minutes to walk from the gate." if english else f" 정문에서 행사장까지는 도보 {walk}분입니다.")
        prompt = "도우미가 정문에서 출발할 수 있는 가장 늦은 시각은?"
        answer -= walk
        why += f" 이동 시간 {walk}분도 뺀다."
    if tier >= 5:
        passage += (" The gate admits visitors only at ten-minute intervals starting at 08:00." if english else
                    " 정문은 08시부터 10분 간격으로만 통과할 수 있습니다.")
        answer -= answer % 10
        why += " 직전 또는 같은 시각의 정문 통과 시간으로 맞춘다."
    if tier == 6:
        passage += (" Access is suspended on the hour and half hour." if english else " 단, 정각과 매시 30분에는 출입을 중단합니다.")
        if answer % 30 == 0:
            answer -= 10
        why += " 출입 중단 시각은 제외한다."
    if kind == "서술형":
        prompt += " 안내문에서 근거를 찾아 설명하시오."
    return make(prompt, clock(answer), why, passage), [clock(answer+k) for k in (-20,-10,10,20)], None


def reading(style, i, tier, kind, high=False):
    bank = READINGS[style]
    passage, prompt, correct, wrong, why = bank[i % len(bank)]
    if i >= len(bank) or tier >= 3 or high:
        return inference(style, i, tier, kind)
    if kind == "서술형":
        prompt += " 글에서 근거를 찾아 함께 설명하시오."
    elif tier == 2 and kind == "선택형":
        prompt = "글의 내용에 근거하여 답하시오. " + prompt
    return make(prompt, correct, why, passage), wrong.split("|"), None


def experiment(i, tier, kind):
    height = 3 + i // 2
    delta = 2 + i % 5
    large = height + delta
    a, b = (large, height) if i % 2 else (height, large)
    factor, low, high = ("하루 빛을 비춘 시간", "2시간", "6시간") if i%2==0 else ("하루에 준 물의 양", "30 mL", "10 mL")
    material = (f"같은 품종의 모종을 두 집단으로 나누어 {factor}만 달리했다. 일주일 뒤의 평균 생장량은 다음과 같다.\n"
                f"집단 | {factor} | 생장량\n(가) | {low} | {a} cm\n(나) | {high} | {b} cm")
    if tier >= 3:
        size = 3 + i % 6
        material += f"\n(가)는 {size}개체, (나)는 {2*size}개체를 관찰했다."
        total = (a + 2*b)*size
        if tier == 3:
            prompt, value, why = "두 집단 전체의 생장량 합은 몇 cm인가?", total, f"{a} × {size} + {b} × {2*size} = {total}"
        elif tier == 4:
            material = material.replace(f"(나)는 {2*size}개체", "(나)는 일부 개체")
            prompt, value, why = f"전체 생장량의 합이 {total} cm일 때 (나)의 개체 수는?", 2*size, f"({total} - {a*size}) ÷ {b} = {2*size}"
        elif tier == 5:
            prompt = "생장량 0 cm인 개체 하나를 어느 한 집단에 추가할 때, 추가된 집단의 평균 감소량 중 큰 값은 몇 cm인가? 분수로 답하시오."
            value = max(Fraction(a, size+1), Fraction(b, 2*size+1))
            why = f"평균 감소량 두 값 {a}/{size+1}, {b}/{2*size+1} 중 큰 쪽을 고른다."
        else:
            prompt = "전체 평균을 계산할 때 생장량이 0인 개체를 더 포함한다. 평균이 1 cm 이상이 되도록 추가할 수 있는 최대 개체 수는?"
            value, why = total - 3*size, f"생장량 합 {total}은 일정하다. 전체 개체 수가 {total} 이하여야 하므로 기존 {3*size}를 뺀다."
        return make(prompt + (" 계산 과정을 쓰시오." if kind=="서술형" else ""), value, why, material), numeric_choices(value), None
    if i%4==0 and kind=="선택형":
        q = make("실험에 대한 설명으로 옳은 것만을 보기에서 고른 것은?", "ㄱ, ㄴ",
                 f"{factor}만 바꾸었고 (나)가 {delta} cm 더 자랐다.",material,
                 [f"달리한 조건은 {factor}이다.",f"(나)가 (가)보다 {delta} cm 더 자랐다.","두 집단의 모종 품종은 달랐다."])
        return q, ["ㄱ","ㄷ","ㄱ, ㄷ","ㄴ, ㄷ"], None
    if i%4 == 1:
        return make("이 실험에서 달리한 조건은?",factor,"표에서 생장량은 관찰한 결과이다.",material), ["모종의 품종","관찰 기간","모종의 수","화분의 재질"], None
    question = "두 집단의 평균 생장량 차이는 몇 cm인가?" if tier==0 else "평균 생장량이 더 큰 집단은 작은 집단보다 몇 cm 더 자랐는가?"
    if kind=="서술형":
        question += " 비교한 두 값과 계산 과정을 제시하시오."
    q = make(question, delta, f"평균 생장량의 차는 {large} - {height} = {delta} (cm)이다.", material)
    return q,numeric_choices(delta),None


def population(i, tier, kind):
    first = 30 + 2*i
    diff = 5 + (i*3)%17
    last = first+diff if i%2==0 else first-diff
    nums = [first, first+2, last]
    years = ["2023년","2024년","2025년"]
    title = f"가상 지역 {chr(65+i%26)}의 연도별 인구 (단위: 백 명)"
    if tier >= 3:
        if tier == 3:
            prompt, val, why = "세 해의 최다 인구와 최소 인구 차이는 몇 명인가?", (max(nums)-min(nums))*100, "최댓값과 최솟값의 차에 100을 곱한다."
        elif tier == 4:
            prompt = "2025년 인구가 2024년보다 100명 많아지려면 실제 값에서 몇 명을 더하거나 빼야 하는가? 차이의 크기를 구하시오."
            val, why = abs(first+3-last)*100, f"목표 인구 {(first+3)*100}명과 실제 인구 {last*100}명의 차이다."
        elif tier == 5:
            prompt = "세 해 중 한 해를 제외하고 두 해의 평균 인구를 구한다. 가능한 가장 큰 평균은 몇 명인가?"
            val, why = (sum(nums)-min(nums))*50, "가장 작은 해를 뺀 두 값의 합에 100을 곱하고 2로 나눈다."
        else:
            prompt = "2026년을 포함한 네 해의 평균 인구가 이전 세 해의 최댓값보다 커지려면 2026년 인구는 최소 몇 명이어야 하는가? 한 명 단위로 구하시오."
            val, why = (4*max(nums)-sum(nums))*100+1, "기존 최댓값의 4배에서 세 해 인구 합을 뺀 뒤 1명을 더한다."
        q = make(prompt + (" 근거를 쓰시오." if kind=="서술형" else ""), val, why, title)
        wrong = numeric_choices(val)
    elif tier == 0:
        q = make("2025년 인구는 몇 명인가?", last*100,f"{last} × 100 = {last*100} (명)이다.",title)
        wrong = [first*100, (first+2)*100, last, last*10]
    else:
        prompt = "2023년과 2025년의 인구 차이는 몇 명인가?"
        if kind=="서술형":
            prompt += " 인구가 늘었는지 줄었는지도 함께 설명하시오."
        q = make(prompt,diff*100,f"두 값의 차에 100을 곱한다. {diff*100}명이 {'증가' if last>first else '감소'}했다.",title)
        wrong = [diff, diff*10, (diff+2)*100,(diff-2)*100]
    return q,wrong,{"type":"bars","values":nums,"labels":years}


def glossary_item(glossary, i, tier, kind):
    """교사가 제공한 뜻을 유지하고 역방향 질문과 짝 검토를 번갈아 출제한다."""
    keys = list(glossary)
    turn, index = divmod(i, len(keys))
    term = keys[index]
    meaning = glossary[term]
    if turn == 0 and tier < 3:
        return make("다음 설명에 해당하는 용어는?", term, f"‘{term}’의 뜻을 확인한다.", meaning), keys
    if turn == 1 and len(set(glossary.values())) == len(keys):
        return make(f"‘{term}’의 뜻은?", meaning, f"‘{term}’의 정의와 일치해야 한다."), list(glossary.values())
    other = [key for key in keys if key != term and glossary[key] != meaning]
    if len(other) < 4:
        return make(f"복습 {turn+1}회 · 다음 설명의 용어를 쓰시오.", term, meaning, meaning), keys
    random.Random(271+i).shuffle(other)
    cards = [term, *other[:4]]
    random.Random(93+i).shuffle(cards)
    correct = (turn + tier) % 2 == 0
    rows = []
    for pos, key in enumerate(cards):
        match = (key == term) == correct
        choices = cards[pos+1:] + cards[:pos]
        value = glossary[key] if match else next(glossary[x] for x in choices if glossary[x] != glossary[key])
        rows.append(f"{key} | {value}")
    prompt = f"자료 {turn+1}에서 뜻이 {'바르게' if correct else '잘못'} 연결된 용어는?"
    return make(prompt, term, f"‘{term}’의 정확한 뜻은 ‘{meaning}’이다.", "용어 | 뜻\n"+"\n".join(rows)), cards


def contextual_choice(p, base, i):
    """선택형 문항은 발문과 보기를 함께 조정해 하나의 기준으로 고르게 한다."""
    q = make(**base.model_dump())
    unit = p.unit.replace(" ", "")
    if unit == "물의상태변화":
        changes = ["얼기", "녹기", "응결", "증발", "승화"]
        if q.answer == "물":
            return q, ["얼음", "산소", "소금", "설탕"]
        if ", " in q.answer:
            q.question = q.question.replace("쓰고 ㉠의 변화를 설명하세요.", "고르세요.")
            first, last = q.answer.split(", ")
            return q, [f"{first}, {x}" for x in changes if x!=last]
        return q, changes
    if unit in {"마음읽기", "문학감상"}:
        if "헤어졌다" in q.question:
            return q, ["새 선물이 기뻐요.", "장난에 화가 나요.", "시험이 걱정돼요.", "놀이가 즐거워요."]
        q.material = q.question.split("’ ",1)[0] + "’"
        q.question = "말하는 이의 마음을 뒷받침하는 표현과 해석으로 알맞은 것은?"
        q.answer = "‘다시 듣고 싶어’에서 그리움이 드러난다."
        q.explanation = "웃음소리를 다시 듣고 싶다는 바람으로 그 자리를 떠나지 못한다."
        return q, ["‘한참을’에서 바쁘게 달려가는 모습이 드러난다.", "‘웃음소리’에서 상대를 두려워하는 마음이 드러난다.",
                   "‘다시’에서 상대를 잊고자 하는 결심이 드러난다.", "‘서 있었다’에서 목적지에 도착한 기쁨이 드러난다."]
    if unit in {"공정한약속","협동경기"}:
        rounds = 3 + i//7
        minutes = unit == "공정한약속"
        q.question = q.question.replace("어떻게 나누면 좋을까요?", "한 사람당 몇 분인가요?").replace("기회를 고르게 나누는 방법을 정하세요.", "기회가 같을 때 한 명은 몇 번 던지나요?")
        q.answer = str(rounds) + ("분" if minutes else "번")
        q.explanation = f"전체를 {2+i%7}명에게 똑같이 나누면 한 사람당 {q.answer}입니다."
    elif unit=="자원관리":
        q.question = q.question.replace("남은 길이와 활용 방법 한 가지를 쓰세요.", "남은 길이는 몇 cm인가요?")
        q.answer = q.answer.split()[0]
    elif unit in {"설득하는글읽기","주장과반론"}:
        q.question = q.question.replace("근거의 문제와 보완 방법을 쓰세요.", "주장을 검토하는 데 가장 필요한 조치는?")
        return q, ["동아리원에게만 같은 질문을 반복한다.", "찬성한 학생의 의견만 모은다.", "주장을 더 큰 글씨로 쓴다.", "동아리원 수만 전교생 수로 바꾼다."]
    elif unit=="사료읽기":
        if "회고록" in q.question:
            q.question = q.question.replace("두 자료를 어떻게 비교할까?", "알맞은 조사 방법은?")
            return q, ["회고록은 개인 기록이므로 제외한다.", "홍보 목적을 고려하지 않고 공식 기록만 쓴다.", "시간이 지나 작성된 자료를 항상 우선한다.", "두 글에서 서로 다른 내용은 모두 지운다."]
        q.question = q.question.replace("더 직접적인 자료는?", "더 직접적인 자료와 그 근거는?")
        q.answer = "갑, 참가자가 당일 쓴 글이다."
        return q, ["갑, 주최 측의 공식 입장이다.", "을, 행사 당일의 기록이다.", "을, 참가자가 직접 쓴 일기다.", "을, 홍보 글은 모든 의견을 대표한다."]
    elif unit=="소비생활":
        amt = int(q.answer.split("원")[0])
        q.question = q.question.replace("얼마가 남거나 모자라나요?", "지출과 예산의 차이는 몇 원인가요?")
        q.answer = str(amt)
        return q, [str(amt+k*100) for k in range(1,5)]
    elif unit=="색과표현":
        q.question = q.question.replace("어느 쪽의 차이가 더 큰가요?", "대비가 더 큰 색으로 바꿀 때 배경과의 명도 차이는 얼마인가요?")
        q.answer = str(abs((2+i%7)-int(q.answer)))
    match = re.fullmatch(r"(-?\d+(?:/\d+)?)(점|분|번)?", q.answer)
    if match:
        return q, [str(c)+(match[2] or "") for c in numeric_choices(match[1])]
    raise ValueError("이 단원의 선택형은 용어와 뜻 5쌍 이상 또는 AI 출제를 이용하세요. 기본 출제는 단답형과 서술형을 지원합니다.")


def local_exam(p, style):
    samples = EXAMPLES.get(style)
    is_sample = samples and (p.unit,p.content)==samples
    data = []
    glossary = dict((a.strip(), b.strip()) for t in p.topics if ":" in t for a,b in [t.split(":",1)] if a.strip() and b.strip())
    complete_glossary = bool(glossary) and len(glossary) == len(p.topics)
    base = [] if (is_sample and style!="수학") or complete_glossary else local_items(p)
    for pos,(kind,difficulty) in enumerate(zip(p.kinds,p.tiers)):
        i = pos + p.variation
        tier = (0,0,1,2,3,4,5,6)[TIERS.index(difficulty)]
        graphic, wrong = None, []
        if style == "수학" and base and not glossary:
            q,wrong,graphic = math_item(p,i,tier,base[pos],kind)
        elif is_sample and style in READINGS:
            q,wrong,graphic = reading(style,i,tier,kind,p.level=="high")
        elif is_sample and style == "과학":
            q,wrong,graphic = experiment(i,tier,kind)
        elif is_sample and style == "사회":
            q,wrong,graphic = population(i,tier,kind)
        elif complete_glossary and (kind!="선택형" or len(glossary)>=5):
            q, wrong = glossary_item(glossary, i, tier, kind)
        elif base and kind != "선택형":
            q = make(**base[pos].model_dump())
        elif base:
            q,wrong = contextual_choice(p,base[pos],i)
        else:
            raise ValueError("이 범위는 AI 또는 직접 출제를 이용하세요. 기본 출제는 과목 예시, 용어와 뜻 5쌍 이상, 또는 전체 서술형을 지원합니다.")
        if kind == "선택형":
            choose(q, wrong, i)
        data.append((q,graphic))
    return data


EXAM_LENGTHS = (
    "한 문항당 문제 90자, 자료 160자, 선택지 각각 22자 이내. 보기 최대 3줄. 해설 100자 이내.",
    "한 문항당 문제 110자, 자료 280자, 선택지 각각 35자 이내. 보기 최대 3줄. 해설 120자 이내.",
)


def generate_exam(p: ExamRequest, *, backend=None):
    if has_sensitive("\n".join([p.unit, p.subject, p.content])):
        raise ValueError("개인정보를 지우고 다시 시도하세요.")
    style = subject_style(p.subject)
    tiers,kinds = p.tiers,p.kinds
    if p.ai:
        context = {"학년":p.grade,"과목":p.subject,"단원":p.unit,"주요 내용":p.content,
                   "교과 지침":GUIDES[style],"전체 문제 수":p.count,
                   "문항 계획":[f"{i+1}번 {k} {t}" for i,(k,t) in enumerate(zip(kinds,tiers))],
                   "분량":EXAM_LENGTHS[1] if p.count <= p.pages*4 else EXAM_LENGTHS[0]}
        data = [(q,None) for q in ask_ai("exam",context,p,backend)]
    else:
        data = local_exam(p,style)
    if len(data)!=p.count:
        raise ValueError("문제 수가 설정과 다릅니다. 다시 출제하세요.")
    questions,seen = [],set()
    # 100문항을 넘으면 소수점 자릿수를 늘려 모든 문항에 양수 배점을 준다.
    scale = 1
    while 100 * scale < p.count:
        scale *= 10
    score, extra = divmod(100 * scale, p.count)
    for i,(q,graphic) in enumerate(data):
        q.question = q.question.strip()
        q.answer = q.answer.strip()
        q.choices = [s.strip() for s in q.choices]
        q.statements = [s.strip() for s in q.statements if s.strip()]
        if kinds[i] == "선택형":
            if (len(q.choices)!=5 or len({normalized(x) for x in q.choices})!=5 or not all(q.choices)
                    or q.answer not in list("12345")):
                raise ValueError(f"{i+1}번의 선택지 또는 정답 번호를 확인할 수 없습니다. 다시 출제하세요.")
        elif q.choices:
            raise ValueError(f"{i+1}번이 요청한 문항 유형과 다릅니다. 다시 출제하세요.")
        sig = re.sub(r"\s+", "", re.sub(r"^\s*\d+[.)]\s+", "", q.question)+q.material+str(graphic))
        if (sig in seen or not q.question or not q.answer or not q.explanation.strip()
                or len(q.question)>240 or len(q.material)>1200 or len(q.statements)>5
                or max(map(len, q.choices+q.statements+[q.answer,q.explanation]))>320):
            raise ValueError(f"{i+1}번이 중복되었거나 인쇄 분량을 벗어납니다. 출제 범위를 더 구체적으로 설정하세요.")
        seen.add(sig)
        points = score + int(i >= p.count-extra)
        if scale > 1:
            points /= scale
        questions.append(dict(**q.model_dump(),number=i+1,points=points,kind=kinds[i],difficulty=tiers[i],graphic=graphic))
    result = organize(p,questions)
    result["settings"]["style"] = style
    return result
