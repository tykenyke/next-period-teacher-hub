"""시험 문항 생성과 검증. 학교명·시험명 등 인쇄용 정보는 브라우저에만 둔다."""
from __future__ import annotations

from fractions import Fraction
import random
import re

from pydantic import Field, model_validator

from language import ExamItem, has_sensitive
from worksheets import TIERS, WorksheetRequest, ask_ai, local_items, organize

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


def subject_style(subject):
    for key in EXAMPLES:
        if key in subject:
            return key
    return "사회" if subject in ("역사", "지리", "한국사") else "일반"


class ExamRequest(WorksheetRequest):
    choice_count: int = Field(ge=0, le=40)
    short_count: int = Field(ge=0, le=40)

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
        a, b = int(base.answer), 1 + (3*i) % 5
        if tier == 1 and i%3 == 0:
            b = -b
        q = make("다음 그래프에서 직선의 기울기를 구하시오.", a,
                 f"x가 1 증가할 때 y는 {a}만큼 변한다.")
        return q, numeric_choices(a), {"type":"line","a":a,"b":b}
    answer = base.answer.split()[0]
    if re.fullmatch(r"-?\d+(?:/\d+)?", answer):
        unit = base.answer[len(answer):]
        wrong = [c + unit for c in numeric_choices(answer)]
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


def reading(style, i, tier, kind):
    bank = READINGS[style]
    passage, prompt, correct, wrong, why = bank[i % len(bank)]
    if i >= len(bank):
        raise ValueError("기본 읽기 예시는 과목별 8문항입니다. 더 많은 문항이나 다른 단원은 AI 출제 또는 직접 출제를 이용하세요.")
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
    if tier == 0:
        q = make("2025년 인구는 몇 명인가?", last*100,f"{last} × 100 = {last*100} (명)이다.",title)
        wrong = [first*100, (first+2)*100, last, last*10]
    else:
        prompt = "2023년과 2025년의 인구 차이는 몇 명인가?"
        if kind=="서술형":
            prompt += " 인구가 늘었는지 줄었는지도 함께 설명하시오."
        q = make(prompt,diff*100,f"두 값의 차에 100을 곱한다. {diff*100}명이 {'증가' if last>first else '감소'}했다.",title)
        wrong = [diff, diff*10, (diff+2)*100,(diff-2)*100]
    return q,wrong,{"type":"bars","values":nums,"labels":years}


def local_exam(p, style):
    base = local_items(p)
    samples = EXAMPLES.get(style)
    is_sample = samples and (p.unit,p.content)==samples
    data = []
    glossary = dict((a.strip(), b.strip()) for t in p.topics if ":" in t for a,b in [t.split(":",1)] if a.strip() and b.strip())
    for i,(kind,difficulty) in enumerate(zip(p.kinds,p.tiers)):
        tier = TIERS.index(difficulty)
        graphic, wrong = None, []
        if style == "수학" and base[i].answer!="열린 답" and not glossary:
            q,wrong,graphic = math_item(p,i,tier,base[i],kind)
        elif is_sample and style in READINGS:
            q,wrong,graphic = reading(style,i,tier,kind)
        elif is_sample and style == "과학":
            q,wrong,graphic = experiment(i,tier,kind)
        elif is_sample and style == "사회":
            q,wrong,graphic = population(i,tier,kind)
        elif i < len(glossary) and len(glossary)==len(p.topics) and (kind!="선택형" or len(glossary)>=5):
            term,meaning = list(glossary.items())[i]
            q = make("다음 설명에 해당하는 용어는?",term,f"‘{term}’의 뜻을 확인한다.",meaning)
            wrong = list(glossary)
        elif kind == "서술형":
            q = make(**base[i].model_dump())
        else:
            raise ValueError("이 범위는 AI 또는 직접 출제를 이용하세요. 기본 출제는 과목 예시, 용어와 뜻 5쌍 이상, 또는 전체 서술형을 지원합니다.")
        if kind == "선택형":
            choose(q, wrong, i)
        data.append((q,graphic))
    return data


def generate_exam(p: ExamRequest, *, backend=None):
    if has_sensitive("\n".join([p.unit, p.subject, p.content])):
        raise ValueError("개인정보를 지우고 다시 시도하세요.")
    style = subject_style(p.subject)
    tiers,kinds = p.tiers,p.kinds
    if p.ai:
        context = {"학년":p.grade,"과목":p.subject,"단원":p.unit,"주요 내용":p.content,
                   "교과 지침":GUIDES[style],"전체 문제 수":p.count,
                   "문항 계획":[f"{i+1}번 {k} {t}" for i,(k,t) in enumerate(zip(kinds,tiers))],
                   "분량":"한 문항당 문제 90자, 자료 160자, 선택지 각각 22자 이내. 보기 최대 3줄. 해설 100자 이내."}
        if p.count <= p.pages*4:
            context["분량"] = "한 문항당 문제 110자, 자료 280자, 선택지 각각 35자 이내. 보기 최대 3줄. 해설 120자 이내."
        data = [(q,None) for q in ask_ai("exam",context,p,backend)]
    else:
        data = local_exam(p,style)
    if len(data)!=p.count:
        raise ValueError("문제 수가 설정과 다릅니다. 다시 출제하세요.")
    questions,seen = [],set()
    for i,(q,graphic) in enumerate(data):
        q.question = q.question.strip()
        q.answer = q.answer.strip()
        q.choices = [s.strip() for s in q.choices]
        q.statements = [s.strip() for s in q.statements if s.strip()]
        if kinds[i] == "선택형":
            if (len(q.choices)!=5 or len(set(q.choices))!=5 or not all(q.choices)
                    or q.answer not in list("12345")):
                raise ValueError(f"{i+1}번의 선택지 또는 정답 번호를 확인할 수 없습니다. 다시 출제하세요.")
        elif q.choices:
            raise ValueError(f"{i+1}번이 요청한 문항 유형과 다릅니다. 다시 출제하세요.")
        sig = re.sub(r"\s+", "", q.question+q.material+str(graphic))
        if (sig in seen or not q.question or not q.answer or not q.explanation.strip()
                or len(q.question)>240 or len(q.material)>1200 or len(q.statements)>5
                or max(map(len, q.choices+q.statements+[q.answer,q.explanation]))>320):
            raise ValueError(f"{i+1}번이 중복되었거나 인쇄 분량을 벗어납니다. 출제 범위를 더 구체적으로 설정하세요.")
        seen.add(sig)
        points = 100//p.count + int(i >= p.count-100%p.count)
        questions.append(dict(**q.model_dump(),number=i+1,points=points,kind=kinds[i],difficulty=tiers[i],graphic=graphic))
    result = organize(p,questions)
    result["settings"]["style"] = style
    return result
