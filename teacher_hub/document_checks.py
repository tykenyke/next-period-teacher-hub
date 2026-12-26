"""공문·가정통신문의 근거가 되는 원문 위치와 보수적인 규칙 검사. 외부 서비스 호출 없음."""
from __future__ import annotations

from datetime import datetime
import re

import neis
from language import SENSITIVE
from school import CLOSED, dayname

# 신청·동의 등 행사 전에 끝나야 하는 일에 한해 선후 관계를 확정한다.
DEADLINE = re.compile(r"제출|신청|마감|접수|회신|회수|기한|동의서|요청서|응답|등록\s*기간")
ACTIVITY = re.compile(r"행사|일시|실시|체험|견학|학습일|실습일|캠프|수련|소풍|대회|참관|간담회|설명회|참여일|운동회|수학여행|공연|출장|방문|축제|일정|평가일|고사일")
PRIOR = re.compile(r"동의서|사전|신청|참가|참여|접수|준비물|등록|회신|제출\s*기한")
FOLLOWUP = re.compile(r"사후|결과|정산|설문|후기|체험\s*보고서|활동\s*보고서|소감|영수증|사진|실적|증빙|만족도")
CHANGE = re.compile(r"정정|변경|연장|수정|최종\s*(?:마감|기한|제출|일자|접수)")
OLD = re.compile(r"종전|기존|당초|변경\s*전|정정\s*전|연장\s*전")
BEGIN = re.compile(r"시작|개시|오픈")
END = re.compile(r"종료|마감|닫힘|기한")
RANGE = re.compile(r"^\s*(?:~|∼|～|부터|–|—|-)\s*$")
INTERRUPTION = re.compile(r"취소|미정|예시|잠정|협의\s*중|추후\s*안내")
PRIVATE = re.compile(
    r"(?:학생|학부모|보호자)\s*(?:이름|성명|명단)\s*[:：]?\s*[가-힣]{2,5}(?![가-힣])|"
    r"(?<![가-힣])(?!(?:전체|재학|참여|참가|모든|희망|해당|우리|대상)\s*학생)"
    r"[김이박최정강조윤장임한오서신권황안송전고문손양명차유류남우배백허노지홍심나진주][가-힣]{1,3}\s+학생(?=의|은|이|에게|[ ,.!\n]|$)|"
    r"(?:[1-6]학년\s*)?[0-9]{1,2}반\s*[0-9]{1,2}번(?:\s*[가-힣]{2,4})?|"
    r"(?:집\s*주소|거주지|자택|주소)\s*[:：]\s*[^\n,]{3,80}|"
    r"[가-힣\d]{2,24}(?:대로|로|길)\s*\d+(?:-\d+)?(?:\s+\d+동\s*\d+호)?|"
    r"(?:생년월일|주민등록번호|보호자\s*연락처)\s*[:：]?\s*\d[\d .-]{5,18}"
)

# 오해할 여지가 있는 표현은 자동 변경하지 않는다. 고칠 수 있는 것은 명확한 맞춤법만이다.
EDIT_RULES = [
    (r"되었읍니다", "되었습니다", "맞춤법", "종결 어미를 ‘습니다’로 적어요."),
    (r"됬습니다", "됐습니다", "맞춤법", "‘되었습니다’의 준말은 ‘됐습니다’입니다."),
    (r"되요(?=[.!?\s]|$)", "돼요", "맞춤법", "‘되어요’의 준말은 ‘돼요’입니다."),
    (r"할수있", "할 수 있", "띄어쓰기", "의존 명사 ‘수’를 띄어 씁니다."),
    (r"할수없", "할 수 없", "띄어쓰기", "의존 명사 ‘수’를 띄어 씁니다."),
    (r"몇일", "며칠", "맞춤법", "날짜나 날의 수를 뜻할 때는 ‘며칠’입니다."),
    (r"가정\s+통신문", "가정통신문", "띄어쓰기", "한 단어로 붙여 씁니다."),
    (r"반듯이(?=\s*(?:신청|제출|지참|참여|회신|참석))", "반드시", "맞춤법", "‘꼭’을 뜻할 때에는 ‘반드시’입니다."),
    (r"금일|명일|익일|금번|차주|지참|불참시|유선으로", "", "쉬운 표현",
     "오늘·내일·다음 날·이번·다음 주·가져오기 등 쉬운 말이나 실제 날짜를 써 주세요."),
    (r"협조하여\s*주시기\s*바랍니다|협조\s*요망|제출\s*바람|바랍니다\s*바랍니다", "", "문장 다듬기",
     "누가 무엇을 언제까지 해야 하는지 ‘○일까지 제출해 주세요’처럼 간단히 적어 주세요."),
    (r"([가-힣]{2,30})[ \t]+\1(?=$|[ .,\n])", "", "반복 표현", "같은 낱말이 이어집니다. 한 번만 써도 되는지 확인하세요.")
]
CLOCK = r"(?<!\d)(?:(?:오전|오후)\s*)?\d{1,2}(?:\s*:\s*\d{1,2}|시(?:\s*\d{1,2}분)?)"
TIME_RANGE = re.compile(rf"(?P<start>{CLOCK})\s*(?:~|∼|～|부터|–|-|[,\s/]+종료\s*[:：]?)\s*(?P<end>{CLOCK})")
LABELS = {"bad":"수정 필요", "warn":"확인 필요", "good":"대조 완료"}


def today():
    return datetime.now(neis.KST).date()


def sensitive(text):
    return bool(SENSITIVE.search(text) or PRIVATE.search(text))


def date_source(text):
    """연락처·주소 일부가 날짜로 오인되지 않도록 줄과 문자 위치를 유지한다."""
    for pattern in (SENSITIVE, PRIVATE):
        text = pattern.sub(lambda m:re.sub(r"[^\n]", " ", m[0]), text)
    return text


def classify(items, text):
    """각 표기의 근처 어휘로 분류한다. 분명하지 않은 날짜를 자동 마감일로 지정하지 않는다."""
    info = []
    for i, hit in enumerate(items):
        start, end = hit["start"], hit["end"]
        prev = items[i-1] if i else None
        nxt = items[i+1] if i+1 < len(items) else None
        left = text[prev["end"] if prev else 0:start]
        right = text[end:nxt["start"] if nxt else len(text)]
        before = re.split(r"\n|[,，;；]|(?<=[다요][.!?])\s+",left)[-1].strip()
        after = re.split(r"\n|[,，;；]|(?<=[다요][.!?])\s+",right)[0].strip()
        old = bool(OLD.search(before))
        prefix = (DEADLINE.search(before) or ACTIVITY.search(before) or OLD.search(before)
                  or CHANGE.search(before) or BEGIN.search(before) or END.search(before))
        # “행사일 4/16 참가 동의서 제출 기한 4/20”에서 뒤 날짜의 표제를 앞 날짜에 붙이지 않는다.
        label = before if prefix and nxt and not re.search(r"[,，;；\n]",right) else before+" "+after
        role = "확인 필요"
        span = prev and (RANGE.fullmatch(left) or re.match(r"^\s*[~∼～–]",hit["raw"]))
        if span:
            role = info[-1]["role"]
            if role in ("기한","시작"):
                info[-1]["role"] = "시작"
                role = "기한"
        elif DEADLINE.search(label):
            role = "시작" if BEGIN.search(label) and not END.search(label) else "기한"
        elif ACTIVITY.search(label):
            role = "행사"
        elif END.search(label) and info and info[-1]["role"]=="시작":
            role = "기한"
        # 단순히 "변경"이 등장할 때는 별개 업무일 가능성이 있어 이전 기한 근거를 함께 본다.
        revised = (CHANGE.search(before) and not old) or re.search(r"(?:로|까지|으로)\s*(?:정정|변경|연장)",after)
        if prev and info[-1]["role"] in ("기한","변경 전","변경 후") and role != "행사":
            if revised or re.search(r"(?:→|->)",left):
                info[-1]["role"], role = "변경 전", "변경 후"
        if old and role == "기한":
            role = "변경 전"
        if INTERRUPTION.search(label):
            role = "확인 필요"
        info.append({"role":role,"label":label.strip(),"span":bool(span)})
    return info


def deadlines(items, info):
    ref = today()
    return [dict(day=h["date"].isoformat() if h["date"] else None,
                 raw=h["raw"],line=h["line"],role=c["role"],
                 days=(h["date"]-ref).days if h["date"] else None)
            for h,c in zip(items,info)]


def due(days):
    return "오늘 마감" if days==0 else (f"D-{days}" if days>0 else f"{-days}일 지남")


def issue(hit, level, label, reason, replacement=""):
    return dict(start=hit["start"],raw=hit["raw"],level=level,label=label,
                reason=reason,replacement=replacement)


def _minutes(raw, hint=""):
    tokens = [int(x) for x in re.findall(r"\d+",raw)]
    h,m = tokens[0], (tokens[1] if len(tokens)>1 else 0)
    half = "오전" if "오전" in raw else "오후" if "오후" in raw else hint
    if half and 1 <= h <= 12:
        h = h%12 + 12*(half=="오후")
    elif half or h > 23:
        return None
    return h*60+m if m < 60 else None


def wording(text):
    result = []
    for pattern in (SENSITIVE, PRIVATE):
        for m in pattern.finditer(text):
            result.append(issue(dict(start=m.start(),raw=m[0]), "warn","개인정보 포함 가능성",
                                "공유하거나 AI를 사용하기 전에 이름·식별번호·주소·연락처를 확인해 주세요.","[가림]"))
    for pattern, replacement, title, why in EDIT_RULES:
        for m in re.finditer(pattern,text):
            result.append(issue(dict(start=m.start(),raw=m[0]),"warn",title,why,replacement))
    for hit in TIME_RANGE.finditer(text):
        start, end = hit["start"], hit["end"]
        hint = "오후" if "오후" in start else "오전" if "오전" in start else ""
        a,b = _minutes(start),_minutes(end,hint)
        ref = dict(start=hit.start(),raw=hit[0])
        if None in (a,b):
            result.append(issue(ref,"bad","시각 표기 오류","시와 분, 오전·오후를 확인하세요."))
        elif a>b:
            result.append(issue(ref,"bad","시작·종료 시각 역전","시작 시각이 종료 시각보다 늦어요. 다음 날 종료라면 날짜도 표시해 주세요."))
    if not re.search(r"준비물|지참|준비해|가져|준비할",text):
        m = re.search(r"현장체험학습|소풍|수학여행|체육대회|수련회",text)
        if m:
            result.append(issue(dict(start=m.start(),raw=m[0]),"warn","준비물 안내 확인",
                                "가정에서 준비할 물품이 있는지 확인하세요. 준비물이 없으면 ‘없음’으로 표시할 수 있습니다."))
    return result


def logic(items, info):
    result = []
    events, submissions = [], []
    first = None
    for hit,c in zip(items,info):
        when, role = hit["date"],c["role"]
        if not when:
            continue
        if role=="시작":
            first=hit
        elif role in ("기한","변경 후"):
            if first and first["date"] > when:
                result.append(issue(hit,"bad","신청 시작일·종료일 역전",
                    f"신청 시작일 {dayname(first['date'])}이 종료일 {dayname(when)}보다 늦습니다. 두 날짜를 확인하세요."))
            first=None
            if when<today():
                result.append(issue(hit,"warn","제출 기한 경과",
                    f"{dayname(when)}은 오늘({today().isoformat()})보다 앞선 날짜입니다. 발송 시점과 기한을 확인하세요."))
            submissions.append((hit,c))
        elif role=="행사":
            events.append((hit,c))
    unique = {x["date"] for x,v in events if not v["span"]}
    if len(unique)==1:
        activity = next(iter(unique))
        for hit,c in submissions:
            if hit["date"]>activity and not FOLLOWUP.search(c["label"]):
                required = PRIOR.search(c["label"])
                result.append(issue(hit,"bad" if required else "warn","행사 이후 제출 기한",
                       f"행사일 {dayname(activity)}보다 제출 기한 {dayname(hit['date'])}이 {(hit['date']-activity).days}일 늦습니다. "
                       "사전 신청·동의라면 기한을 행사 전으로 수정하세요."))
    if len(unique)>1:
        repeated={}
        for hit,c in events:
            name = re.search(r"행사일|현장체험학습|체육대회|수학여행|설명회",c["label"])
            if not name or c["span"] or CHANGE.search(c["label"]):
                continue
            prev = repeated.setdefault(name[0],hit["date"])
            if prev!=hit["date"]:
                result.append(issue(hit,"warn","서로 다른 행사 날짜",
                    f"‘{name[0]}’에 {dayname(prev)}, {dayname(hit['date'])} 두 날짜가 있어요. 회차·학년 또는 최종 일자를 명확히 적어 주세요."))
    return result


def overlaps(hit, events, day_lessons, line):
    """일정이 겹친다는 이유만으로 휴업 또는 수업 취소를 단정하지 않는다."""
    result = []
    for event in events:
        name = event["title"]
        if CLOSED.search(event["kind"]+name):
            if not CLOSED.search(line):
                result.append(issue(hit,"warn","휴업일과 행사 겹침",
                    f"같은 날짜에 ‘{name}’이 있습니다. 실제 진행 여부와 참가 대상을 확인하세요."))
        elif len(name.strip())>=2 and re.sub(r"\s+","",name) not in re.sub(r"\s+","",line):
            result.append(issue(hit,"warn","같은 날 다른 행사",
                f"‘{name}’도 등록된 날입니다. 시간과 참가 대상이 겹치는지 확인하세요."))
    periods = {int(x) for x in re.findall(r"(?<!\d)(\d{1,2})\s*교시",line)}
    for a,b in re.findall(r"(\d{1,2})\s*(?:교시)?\s*[~∼～–]\s*(\d{1,2})\s*교시",line):
        periods.update(range(int(a),min(30,int(b))+1))
    for lesson in day_lessons:
        if lesson["period"] in periods and lesson["subject"] not in line:
            result.append(issue(hit,"warn","시간표 교시 충돌 가능성",
                f"{lesson['period']}교시에 {lesson['subject']} 수업이 등록돼 있습니다. 수업 변경 여부를 확인하세요."))
    return result

