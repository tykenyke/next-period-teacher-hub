"""다섯 서비스. 후보 계산은 결정 규칙으로 하고 언어 모델에는 제한된 근거만 보낸다."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
import re

import meals
import neis
import document_checks as checks
from language import Unavailable, resolve
from school import CLOSED, DAYS, HIGH_IMPACT, SERVICES, Task, build, daterange, dayname, roomkey, roomname

AI_MESSAGES = {
    "signin": "AI 로그인이 필요합니다. 기본 결과는 그대로 사용할 수 있습니다.",
    "denied": "사이트 소유자만 AI 기능을 사용할 수 있습니다.",
    "unavailable": "현재 AI 연결을 사용할 수 없어 기본 결과를 표시합니다.",
    "sensitive": "연락처·식별정보로 보이는 문자열이 있어 AI로 보내지 않았습니다. 이름 등도 직접 지우고 다시 시도하세요.",
    "missing": "OpenAI 키가 없어 로컬 점검만 실행했습니다.",
    "auth": "OpenAI 키를 확인하세요. 로컬 결과는 그대로 사용할 수 있습니다.",
    "model": "모델이나 출력 형식을 확인하세요. 로컬 결과를 표시합니다.",
    "quota": "AI 이용 한도 또는 요청 간격을 확인하세요. 로컬 결과를 표시합니다.",
    "redacted": "AI 응답에 식별정보로 보이는 표현이 있어 결과에서 제외했습니다.",
    "unverified": "AI 응답의 일부를 원문이나 지정한 형식과 대조할 수 없어 해당 제안을 보류했습니다.",
    "error": "AI 응답을 확인할 수 없어 로컬 결과를 표시합니다. 잠시 뒤 다시 시도하세요.",
}


def row(label, body="", tag="", tone="normal", **extra):
    return dict(label=str(label), body=str(body), tag=str(tag), tone=tone, **extra)


def section(label, items, kind="list"):
    return dict(label=label, items=items, kind=kind)


def clip_space(t):
    return re.sub(r"\s+", "", t or "")


def grounded(fragment, text):
    return bool(clip_space(fragment)) and clip_space(fragment) in clip_space(text)


def period(r):
    return f"{dayname(r['day'])} {r['period']}교시"


def stamp(r):
    return period(r) + f" · {r['source']}"


def days_for(d, room):
    return sorted({r["day"] for r in d["lessons"] if r["room"] == room and not r["hold"]})


def _subject(r, subject):
    # 교과명은 학교 원문을 그대로 선택한다. '수학여행'은 '수학'과 일치하지 않는다.
    return subject in r["subject"].split(" / ")


def needs_math_review(p, texts):
    """빈번한 한 가지 혼동에 대해서만 보수적으로 보류한다. 범용 수학 채점기가 아니다."""
    if "수학" not in p.subject or "일차함수" not in p.topic:
        return False
    pattern = r"(?:기울기[^.?!]{0,22}?(?<!\d)(?:0|영)(?!\d|\.\d)|(?:a|기울기)[=＝]0(?!\d|\.\d))"
    for t in texts:
        normalized = re.sub(r"(?:0|영)(?:이아닌|이아니라|일수없|이될수없|과다른|이아님|이아니다|은제외|을제외)", "NONZERO", clip_space(t))
        if re.search(pattern, normalized):
            return True
    return False


class Result:
    def __init__(self, p, d, backend=None, *, live=False):
        self.p, self.d, self.backend = p, d, backend
        self.live = live
        self.title, self.caption, self.stats, self.sections = SERVICES[p.service], "", [], []
        self.warnings = list(d["warnings"])
        self.ai = "local"
        self.letter = ""
        self.extra = {}

    def ask(self, **data):
        if not self.p.ai:
            return None
        # 일정 보완란 등에서 합쳐진 문구도 전송 직전에 다시 확인한다.
        if checks.sensitive(str(data)):
            self.ai = "sensitive"
            self.warnings.append(AI_MESSAGES["sensitive"])
            return None
        try:
            ans = resolve(self.p.service, data, backend=self.backend, level=self.p.level)
            self.ai = "ok"
            return ans
        except Unavailable as exc:
            self.ai = str(exc)
            self.warnings.append(AI_MESSAGES.get(self.ai, AI_MESSAGES["error"]))
            return None

    def uncertain(self):
        self.ai = "unverified"
        if AI_MESSAGES["unverified"] not in self.warnings:
            self.warnings.append(AI_MESSAGES["unverified"])

    def result(self):
        p, d = self.p, self.d
        heading = f"{d['school']['name']} · {p.grade}학년"
        if p.service != "plan":
            heading += " " + roomname(p.room)
        heading += f" · {p.start.isoformat()} ~ {p.end.isoformat()}"
        copy = [self.title, heading, self.caption]
        copy.extend(f"• {s[0]}  {s[1]}" for s in self.stats)
        for block in self.sections:
            copy.extend(["", f"[{block['label']}]"])
            for item in block["items"]:
                copy.append(" · ".join(x for x in [item["label"], item["tag"], item["body"]] if x))
        if self.warnings:
            copy.extend(["", "확인 사항", *self.warnings])
        copy.extend(["", "출처  " + source_text(d), "교사 검토용 초안. 학교의 최종 안내와 변경 사항을 확인하세요."])
        return dict(title=self.title, caption=self.caption, stats=self.stats, sections=self.sections,
                    warnings=self.warnings, ai=self.ai, plain="\n".join(copy), letter=self.letter,
                    source=source_text(d), **self.extra)


def source_text(d):
    if d["mode"] == "demo":
        base = "설명용 가상 자료"
    elif d["mode"] == "manual":
        base = "교사 직접 입력"
    else:
        dates = [v["archived_at"] for v in d["sources"].values() if v.get("archived_at")]
        base = ("나이스 보관본 포함 " if dates else "나이스 공개자료 ") + d["school"]["id"] + " · " + min(dates,default=d["fetched"])[:16].replace("T", " ")
    if (d["manual"]["lessons"] or d["manual"]["events"]) and d["mode"] != "manual":
        base += " + 교사 보완"
    if d.get("meal_source"):
        base += " + " + d["meal_source"]
    return base


def counts(d, subject, rooms):
    grouped = defaultdict(list)
    for r in d["lessons"]:
        if r["room"] in rooms and _subject(r, subject):
            grouped[r["room"]].append(r)
    result = []
    for c in sorted(rooms, key=roomkey):
        actual = grouped[c]
        good = [r for r in actual if not r["hold"]]
        held = [r for r in actual if r["hold"]]
        result.append(dict(room=c, good=good, held=held, known=bool(actual)))
    return result


def plan(out):
    p, d = out.p, out.d
    rooms = set(p.scope) if p.scope else set(d["classes"])
    if not rooms <= set(d["classes"]):
        raise ValueError("선택한 비교 학급이 바뀌었습니다. 학급을 다시 선택하세요.")
    seq = counts(d, p.subject, rooms)
    known = [len(c["good"]) for c in seq if c["known"]]
    missing = len(seq) - len(known)
    common, most = (min(known), max(known)) if known else (0, 0)
    gap = most - common
    out.title = f"{p.grade}학년 {p.subject} · 반별 수업 기회"
    out.caption = ("등록된 교시로 계산한 후보입니다. 실제 이수 진도는 교사가 확인해야 합니다."
                   if known else "해당 과목 교시가 없습니다. 과목명을 확인하거나 시간표를 입력하세요.")
    out.stats = [["비교 가능", f"{len(known)}/{len(seq)}반"], ["공통 후보", f"{common}차시" if known else "미확인"],
                 ["반별 차이", f"{gap}차시" if len(known) >= 2 else "비교 보류"]]
    schedule = d["sources"].get(neis.TIMETABLE[p.level],{})
    unavailable = schedule.get("status") in neis.FAILURES
    if schedule.get("missing") and not unavailable:
        out.caption = ("시간표를 확인한 날짜만 계산했습니다. 누락된 기간을 조회하면 차시가 달라질 수 있습니다."
                       if known else "조회된 기간에 해당 과목 교시가 없습니다. 누락된 기간을 다시 조회하세요.")
    if unavailable and not known:
        out.caption="시간표를 불러오지 못해 시수 계산을 보류했습니다. 학교 자료를 다시 조회하거나 직접 보완하세요."
    if missing and not unavailable:
        names=", ".join(roomname(c["room"]) for c in seq if not c["known"]) if missing<=6 else f"{missing}개 반"
        out.warnings.append(f"{names} · 이 기간에 {p.subject} 교시를 확인할 수 없어 비교에서 제외했습니다. 0차시로 간주하지 않습니다.")
    if len(known) == 1:
        out.warnings.append("한 반의 수업 후보만 계산했습니다. 다른 반과의 격차는 판단하지 않습니다.")
    if known and common < p.required:
        out.warnings.append(f"목표 {p.required}차시 중 최소 {p.required-common}차시의 추가 확보 또는 범위 조정을 검토하세요.")
    bars, holds = [], []
    for c in seq:
        n, k = len(c["good"]), len(c["held"])
        lines = " · ".join(period(r) + ("(직접)" if r["source"] == "교사" else "(요일 반복)" if r["source"] == "교사 · 반복" else "") for r in c["good"])
        label = f"{n}차시" if c["known"] else "미확인"
        bars.append(row(roomname(c["room"]), lines or "수업 후보 없음", label,
                        "muted" if not c["known"] else "warn" if n < p.required else "good",
                        amount=n, max=max(most, p.required), goal=p.required, held=k))
        holds.extend(row(roomname(c["room"]) + " " + stamp(r), ", ".join(r["hold"]), "보류", "warn")
                     for r in c["held"])
    out.sections.append(section("반별 수업 후보", bars, "bars"))
    if holds:
        out.sections.append(section("일정·과목 확인이 필요한 교시", holds))
    if not known or not common:
        out.warnings.append("공통 수업 후보를 확보한 뒤 차시별 수업안을 만들 수 있습니다.")
        return
    limit = min(p.required, common, 10)
    if min(p.required, common) > 10:
        out.warnings.append("한 번에 최대 10차시의 초안을 만들며 전체 교시 수는 그대로 표시합니다.")
    ai = None
    if p.topic:
        ai = out.ask(학년=p.grade, 과목=p.subject, 목표=p.topic, 후보시수=known, **{"공통안 개수": limit})
    elif p.ai:
        out.warnings.append("학습 목표를 적어야 AI 수업안을 만들 수 있습니다.")
    if ai and (len(ai.core) != limit or not all(s.strip() for s in ai.core)):
        out.uncertain()
        ai = None
    if ai and needs_math_review(p, [*ai.core,ai.extension,ai.caution]):
        out.uncertain()
        out.warnings.append("일차함수에서 기울기 0의 취급을 확인해야 해 AI 초안을 보류했습니다. y=ax+b에서 a≠0입니다.")
        ai = None
    if ai:
        details = [row(f"{i+1}차시", text) for i, text in enumerate(ai.core)]
        if most > limit:
            details.append(row("추가 교시 활용", ai.extension))
        details.append(row("교사 확인", ai.caution))
        out.sections.append(section("AI 공동 수업안", details))
    else:
        details = [row("공통 활동", f"확인된 반을 기준으로 첫 {limit}차시까지 같은 학습 목표를 다룰 수 있습니다.")]
        if most > limit:
            details.append(row("여유 교시", "평가 범위를 늘리기 전에 보충 설명이나 연습 시간을 배정해 보세요."))
        out.sections.append(section("수업 조정 제안", details))


def concept(out):
    p, d = out.p, out.d
    anchor = p.anchor or p.start
    if not p.start <= anchor <= p.end:
        raise ValueError("진단일이 조회 범위 안에 있어야 합니다.")
    responses = [s.strip() for s in p.text.splitlines() if s.strip()]
    if not p.topic or not responses:
        raise ValueError("문항·판단 기준과 익명 응답을 한 줄에 하나씩 적어 주세요.")
    if len(responses) > 35 or len(p.text) > 5500:
        raise ValueError("한 번에 익명 응답 35줄, 총 5,500자까지 분석할 수 있습니다.")
    eligible = [r for r in d["lessons"] if r["room"] == p.room and _subject(r, p.subject)
                and r["day"] > anchor.isoformat()]
    good = [r for r in eligible if not r["hold"]]
    selected = good[:1] + [r for r in good[1:] if r["day"] != good[0]["day"]][:1]
    out.title = f"{p.subject} · 다음 수업에서 확인할 내용"
    out.caption = f"{dayname(anchor)} 진단 다음 날부터 같은 반·과목의 서로 다른 수업일을 찾았습니다."
    out.stats = [["익명 응답", f"{len(responses)}개"], ["수업 후보", f"{len(good)}교시"],
                 ["보류 교시", f"{len(eligible)-len(good)}개"]]
    slots = []
    for i, label in enumerate(["재설명", "다시 확인"]):
        if i < len(selected):
            r = selected[i]
            together = [e["title"] for e in d["events"] if e["day"]==r["day"] and e["applies"]!="no"]
            note = "\n같은 날 " + " · ".join(together) + " 일정의 시간을 확인하세요." if together else ""
            slots.append(row(label, f"{roomname(p.room)} {p.subject} · {r['source']}" + note,
                             period(r), "warn" if together else "good"))
        else:
            slots.append(row(label, "시간표를 보완하거나 조회 기간을 늘려 주세요.", "일정 미확인", "warn"))
    out.sections.append(section("후속 수업 후보", slots))
    held = [row(stamp(r), ", ".join(r["hold"]), "보류", "warn") for r in eligible if r["hold"]]
    if held:
        out.sections.append(section("보류 근거", held))
    ans = out.ask(학년=p.grade, 과목=p.subject, 기준=p.topic, 확보한수업일수=len(selected),
                  응답=[{"number":i,"답":s} for i,s in enumerate(responses,1)])
    if ans and needs_math_review(p, [ans.reteach,ans.support,ans.standard,ans.stretch,ans.check,ans.solution]):
        out.uncertain()
        out.warnings.append("기울기 0의 취급을 확인한 뒤 활동지를 만드세요. 일차함수 y=ax+b에서 a≠0입니다.")
        ans = None
    if ans:
        nums = [j.number for j in ans.judgements]
        if sorted(nums) != list(range(1,len(responses)+1)):
            out.uncertain()
        else:
            stats = Counter(j.verdict for j in ans.judgements)
            ordered = sorted(ans.judgements, key=lambda j:j.number)
            out.sections.append(section("AI 응답 분류 · " + " / ".join(f"{x} {stats[x]}" for x in
                                      ("핵심 이해","오개념 의심","판단 보류")),
                [row(f"응답 {j.number}", j.reason, j.verdict,
                     {"핵심 이해":"good","오개념 의심":"warn","판단 보류":"muted"}[j.verdict]) for j in ordered]))
            out.sections.append(section("AI 수준별 미니 활동지", [
                row("재설명", ans.reteach), row("도움 문제", ans.support), row("기본 문제", ans.standard),
                row("도전 문제", ans.stretch), row("재확인", ans.check)]))
            out.sections.append(section("교사용 풀이 · 배부 전 분리", [row("답과 근거", ans.solution)]))
            out.letter = "\n\n".join([f"{p.grade}학년 {p.subject} · 연습 활동지",
                        "1. 도움 문제\n" + ans.support, "2. 기본 문제\n" + ans.standard, "3. 도전 문제\n" + ans.stretch,
                        "4. 다시 확인하기\n" + ans.check])
            return
    out.sections.append(section("교사용 검토지", [
        row("학습 목표와 판단 기준", p.topic),
        row("확인할 내용", "핵심 개념이 드러난 답, 명시적으로 오해한 답, 단서가 부족한 답을 나누어 확인하세요."),
        row("다음 수업", "익명 예시를 하나 골라 이유를 다시 묻고, 조건을 바꾼 문제로 이해도를 확인하세요.")]))


DATE_RX = re.compile(
    r"(?<!\d)(?:(?P<year>(?:19|20|21)\d\d)[ \t]*(?:년|[./-])[ \t]*)?"
    r"(?P<month>\d{1,2})[ \t]*(?:월|[./-])[ \t]*(?P<day>\d{1,2})(?!\d)"
    r"(?:[ \t]*(?:일|\.))?(?:[ \t]*[（(][ \t]*(?P<dow>[월화수목금토일])(?:요일)?[ \t]*[）)])?")
SHORT_END = re.compile(r"^[ \t]*(?:~|∼|～|부터|–)[ \t]*(?P<day>\d{1,2})(?![\d./월-])"
                       r"(?:일|\.)?(?:[ \t]*[（(](?P<dow>[월화수목금토일])(?:요일)?[）)])?")
GRADE_RX = re.compile(r"(?<!\d)([1-6](?:\s*[,·~∼～와과]\s*[1-6])*)\s*학년")
DEADLINE = re.compile(r"제출|신청|마감|접수|회신|회수|기한|제출일|제출기일|신청기일")


def extract_dates(text, ref):
    items = []
    def put(hit, year, month, offset=0):
        s = hit.start() + offset
        e = hit.end() + offset
        try:
            d = date(year, month, int(hit["day"]))
        except ValueError:
            d = None
        items.append(dict(number=len(items)+1, raw=hit[0].strip(), dow=hit["dow"], date=d,
                          line=text[text.rfind("\n",0,s)+1:text.find("\n",e) if "\n" in text[e:] else len(text)].strip(),
                          implicit=not hit.groupdict().get("year"), start=s, end=e))
    for hit in DATE_RX.finditer(text):
        month = int(hit["month"])
        # 문서에 연도가 없을 때만 조회 시작일에 가장 가까운 달의 연도를 사용한다.
        year = int(hit["year"]) if hit["year"] else ref.year + int(ref.month - month > 6) - int(month - ref.month > 6)
        put(hit, year, month)
        end = SHORT_END.match(text[hit.end():])
        if end:
            put(end, year, month, hit.end())
    return items


def marks(items):
    return [{"number":x["number"],"표기":x["raw"]} for x in items]


def check_dates(out, items):
    if not items:
        out.warnings.append("연·월·일 또는 월·일 표기를 찾지 못했습니다. 날짜를 직접 확인하세요.")
    if any(x["implicit"] for x in items):
        out.warnings.append("연도 없는 날짜는 조회 시작일과 가까운 연도로 해석했습니다. 연도를 확인하세요.")
    if any(x["date"] and not out.p.start <= x["date"] <= out.p.end for x in items):
        out.warnings.append("기간 밖 날짜가 있습니다. 해당 날짜를 포함하도록 학교 조회 기간을 변경하세요.")
    if len(items) > 60:
        raise ValueError("한 번에 날짜가 60개 이하인 문서로 나눠 주세요.")


def weekday_error(x):
    d = x["date"]
    if d is None:
        return "존재하지 않는 날짜입니다."
    if x["dow"] and x["dow"] != DAYS[d.weekday()]:
        return f"원문 {x['dow']}요일 → 달력상 {DAYS[d.weekday()]}요일. 실제 행사일을 확인하세요."
    return ""


def _event_rows(d, day):
    return [e for e in d["events"] if e["day"] == day]


def _event_tag(e):
    grade = "·".join(str(i) for i in e["grades"]) + "학년" if e["grades"] else "학년 미정"
    return f"{e['title']}({grade}, {e['source']})"


def memo(out):
    p, d = out.p, out.d
    if not p.text:
        raise ValueError("공문 내용을 붙여넣어 주세요.")
    safe = checks.date_source(p.text)
    items = extract_dates(safe, p.start)
    check_dates(out, items)
    info = checks.classify(items,safe)
    dates = checks.deadlines(items,info)
    out.extra["deadlines"] = dates
    ai = out.ask(선택학년=p.grade, 선택반=p.room, 공문=p.text, 날짜목록=marks(items))
    scope, candidate, basis = "확인 필요", None, ""
    detail = []
    if ai:
        scope = ai.scope
        for label, quote in (("대상 원문", ai.audience), ("제출물 원문", ai.deliverable)):
            if grounded(quote, p.text):
                detail.append(row(label, quote))
            elif quote:
                out.uncertain()
        if not grounded(ai.audience,p.text) and scope not in ("확인 필요",):
            scope = "확인 필요"
            out.uncertain()
        if 0 < ai.deadline_index <= len(items):
            x = items[ai.deadline_index - 1]
            if grounded(ai.quote,p.text) and grounded(x["raw"],ai.quote) and x["date"]:
                candidate, basis = x["date"], "AI 추출 · 원문 포함 확인"
                detail.append(row("기한 원문", ai.quote))
            else:
                out.uncertain()
        elif ai.deadline_index:
            out.uncertain()
    choices = [x for x in dates if x["role"] in ("기한","변경 후") and x["day"]]
    unique = {x["day"] for x in choices}
    if len(unique) == 1:
        latest = date.fromisoformat(choices[0]["day"])
        if candidate and candidate != latest:
            out.uncertain()
        candidate = latest
        basis = "원문 변경 후 기한 · 확인 필요" if choices[0]["role"]=="변경 후" else "원문 기한 후보 · 확인 필요"
    elif len(unique) > 1 and not p.anchor:
        candidate = None
        out.warnings.append("제출 기한 후보가 여러 개입니다. 원문 근거를 검토하고 관리할 마감일을 직접 선택하세요.")
    elif candidate and not choices:
        candidate = None
        out.uncertain()
    if not p.anchor and any(
            (c["role"] in ("기한","변경 후","시작") and weekday_error(h))
            for h,c in zip(items,dates)):
        candidate = None
        out.warnings.append("기한 표기의 날짜나 요일이 맞지 않아 역산을 보류했습니다. 정정된 원문에서 확인한 날짜를 직접 선택하세요.")
    if not p.anchor and any(x["label"]=="신청 시작일·종료일 역전" for x in checks.logic(items,info)):
        candidate = None
        out.warnings.append("신청 기간의 시작일이 종료일보다 늦습니다. 공식 기한을 확인한 뒤 입력하세요.")
    if not ai:
        target = grade_targets(p.text)
        if re.search(r"희망자|희망하는|자율\s*신청|선택\s*신청",p.text):
            scope = "희망자"
        elif target and p.grade not in target:
            out.warnings.append("명시된 학년과 선택한 학년이 다릅니다. 제출 대상 원문을 확인하세요.")
        elif re.search(r"전원\s*(?:제출|필수)|필수\s*제출|반드시\s*제출",p.text):
            scope = "필수"
    if p.anchor:
        candidate, basis = p.anchor, "교사 지정"
    if scope == "대상 외":
        candidate = None
        out.warnings.append("AI가 선택 학급을 대상 외로 분류해 역산을 보류했습니다. 원문을 먼저 확인하세요.")
    if scope == "희망자":
        out.warnings.append("희망자 조건을 확인하세요. 전체 학급의 제출 의무로 간주하지 않습니다.")
    if candidate and not p.start <= candidate <= p.end:
        out.warnings.append("기한이 조회 범위에 없어 역산하지 않았습니다.")
    actual = bool(candidate and p.start <= candidate <= p.end)
    out.extra["deadline"] = candidate.isoformat() if candidate else None
    before = ([s for s in days_for(d,p.room) if s < candidate.isoformat()] if actual else [])
    out.title = "공문에서 확인할 일"
    out.caption = "공식 마감은 원문을 따릅니다. 그 전의 학급 수업일만 안내·회수 후보로 사용합니다."
    out.stats = [["대상 판독", scope], ["기한 후보",dayname(candidate) if candidate else "직접 확인"],
                 ["마감 전 수업일",f"{len(before)}일" if actual else "보류"]]
    for x,c in zip(items,dates):
        tag = weekday_error(x) or c["role"]
        if c["role"] in ("기한","변경 후") and c["days"] is not None:
            tag += " · " + checks.due(c["days"])
        detail.append(row(f"원문 {x['number']} · {x['raw']}",c["line"],tag,
                          "warn" if weekday_error(x) or c["role"] in ("변경 전","확인 필요") else "normal"))
    if detail:
        out.sections.append(section("원문 대조",detail))
    steps = []
    if candidate:
        left = (candidate-checks.today()).days
        steps.append(row("마감 후보", f"{candidate.isoformat()} · {basis}", dayname(candidate)+" · "+checks.due(left),
                         "bad" if left<=1 else "warn"))
        if left <= 3:
            out.warnings.append("마감일이 지났습니다. 연장 공지나 처리 여부를 확인하세요." if left<0 else
                                f"마감 임박 · {checks.due(left)}입니다. 누락한 신청이나 제출물이 있는지 확인하세요.")
        if actual and left>=0:
            days_left = sum(t >= checks.today().isoformat() for t in before)
            steps.append(row("마감 전 남은 수업일","오늘부터 마감 직전까지 공개 시간표와 보완 자료 기준입니다.",
                             f"{days_left}일","warn" if days_left<2 else "normal"))
        if actual:
            aday = [e for e in _event_rows(d,candidate.isoformat()) if e["applies"] != "no"]
            if aday:
                steps.append(row("당일 일정", " · ".join(_event_tag(e) for e in aday), "일정 확인", "warn"))
            if candidate.weekday() >= 5 or candidate.isoformat() not in days_for(d,p.room):
                steps.append(row("당일 유의", "주말 또는 학급 시간표 미확인일입니다. 공식 마감일과 실제 제출 경로를 따로 확인하세요.", "확인", "warn"))
    if len(before) >= 2:
        steps.append(row("사전 안내 후보", "학급이 수업하는 날 중 마감 직전 두 번째 날", dayname(before[-2]),"good"))
    if before:
        steps.append(row("취합·누락 확인 후보", "조회 범위에서 마감 전 마지막 학급 수업일", dayname(before[-1]),"good"))
    elif scope != "대상 외":
        steps.append(row("역산 보류", "마감일을 직접 지정하고 이보다 앞선 학급 수업일이 있는지 확인하세요.", "확인", "warn"))
    if steps:
        out.sections.append(section("학급 안내와 회수 일정",steps))
    out.extra.update(announce=before[-2] if len(before)>1 else None, collect=before[-1] if before else None)
    if ai and ai.todo and scope != "대상 외":
        out.sections.append(section("AI 확인 목록", [row(str(i), t) for i,t in enumerate(ai.todo[:3],1)]))


def grade_targets(t):
    targets = set()
    for match in GRADE_RX.findall(t):
        ds = [int(y) for y in re.findall(r"[1-6]",match)]
        if re.search("[~∼～]",match):
            targets.update(range(min(ds),max(ds)+1))
        else:
            targets.update(ds)
    return targets


def check_meals(out, entries):
    p = out.p
    wanted = meals.targets(entries, p.start, p.end, p.text)
    if not wanted:
        return
    if p.mode != "neis":
        out.warnings.append("급식은 학교 연결 후 점검할 수 있습니다. 날짜와 급식 문구를 같은 줄에 적으세요.")
        return
    data = meals.read(p, wanted) if out.live else out.d.get("meal_snapshot")
    if not data:
        return
    if data["status"] not in ("ok", "empty"):
        out.warnings.append("나이스 급식 조회에 실패했습니다. 잠시 뒤 다시 시도하거나 학교 식단표를 확인하세요.")
        return
    findings = [row(label, body, tag, "warn" if tag in ("확인 필요", "표기 차이", "자료 없음") else "normal")
                for label, body, tag in meals.compare(wanted, data)]
    out.title = "발송 전 급식·일정 대조"
    differences = sum(f["tag"] in ("표기 차이", "확인 필요") for f in findings)
    missing = sum(f["tag"] == "자료 없음" for f in findings)
    out.sections.insert(0, section(f"급식 {len(findings)}건 · 차이 {differences}건 · 자료 없음 {missing}건", findings))
    stamp = data["fetched"][:16].replace("T", " ")
    out.d["meal_source"] = f"급식식단정보(mealServiceDietInfo) · {stamp}"
    out.caption = ("급식은 같은 줄에 적은 날짜와 기간을 대조합니다. 끼니를 생략하면 중식 기준입니다. "
                   "식단 등록 여부와 실제 제공 여부는 다를 수 있습니다. 일반 일정은 시작일과 종료일을 점검합니다.")


def _notice_sentence(x, text):
    """한 줄에 행사와 기한이 별도 문장으로 있으면 각자의 날짜로 대조한다."""
    line = x["line"]
    if len(DATE_RX.findall(line)) < 2:
        return line
    start = text.rfind("\n", 0, x["start"]) + 1
    boundary = r"(?<=[다요][.!?])\s+"
    left = re.split(boundary, text[start:x["start"]])[-1]
    right = re.split(boundary, text[x["start"]:].split("\n", 1)[0], maxsplit=1)[0]
    return (left + right).strip()


def _replace_date(hit, day):
    """연월일 구분자와 요일 표기 형식을 보존한다."""
    raw = hit[0]
    for name, value in (("dow", DAYS[day.weekday()]), ("day", day.day),
                        ("month", day.month), ("year", day.year)):
        if hit[name]:
            a, b = hit.span(name)
            raw = raw[:a] + str(value).zfill(b-a) + raw[b:]
    return raw


def _event_correction(p, x, line, candidates, role):
    # 제시한 학년의 행사일이 단 하나일 때만 원문을 고칠 수 있게 한다.
    hit = DATE_RX.fullmatch(x["raw"])
    if not hit or role not in ("일정", "행사") or DEADLINE.search(line):
        return None
    if (len(extract_dates(line, p.start)) != 1 or
            re.search(r"사전\s*(교육|답사|안내)|준비물|연습|예비일|취소|연기|변경|정정|예정일\s*미정", line)):
        return None
    keys = {(e["day"], clip_space(e["title"])) for e in candidates}
    if len(keys) != 1 or not all(e["applies"] == "yes" for e in candidates):
        return None
    event = candidates[0]
    title = event["title"]
    # 짧은 행사명이 다른 말의 일부로 등장하면 참고 후보로만 표시한다.
    pattern = r"\s*".join(map(re.escape, clip_space(title)))
    if not re.search(r"(?<![가-힣a-zA-Z])" + pattern +
                     r"(?=$|[\s:,.()\[\]·-]|은|는|이|가|을|를|의|에|일정|일시|입니다)", line):
        return None
    old, new = x["date"], date.fromisoformat(event["day"])
    source = {"NEIS": "나이스 학사일정", "예시": "예시 학사일정", "교사": "교사 입력 일정"}[event["source"]]
    gap = abs((new-old).days)
    distance = "하루" if gap == 1 else f"{gap}일"
    direction = "빠릅니다" if old < new else "늦습니다"

    def label(day):
        year = f"{day.year}년 " if old.year != new.year else ""
        return f"{year}{day.month}월 {day.day}일({DAYS[day.weekday()]})"

    return dict(event=title, source=source, before=label(old), after=label(new),
                reason=f"통신문의 {p.grade}학년 {title} 날짜가 {source}보다 {distance} {direction}.",
                action=f"발송 전에 행사일을 {new.month}월 {new.day}일로 수정하세요.",
                raw=x["raw"], start=x["start"], replacement=_replace_date(hit, new))


def notice(out):
    p,d = out.p,out.d
    if not p.text:
        raise ValueError("가정통신문의 점검할 본문을 붙여넣어 주세요.")
    masked = meals.date_text(checks.date_source(p.text))
    entries = extract_dates(masked, p.start)
    check_dates(out, entries)
    info = checks.classify(entries,masked)
    important = checks.logic(entries,info) + checks.wording(p.text)
    for m in GRADE_RX.finditer(masked):
        line = masked[masked.rfind("\n",0,m.start())+1:].split("\n",1)[0]
        if not DATE_RX.search(line) and p.grade not in grade_targets(line):
            important.append(checks.issue({"start":m.start(),"raw":m[0]},"warn","대상 학년 확인",
                f"선택한 {p.grade}학년이 이 줄의 대상에 포함되지 않습니다."))
    issues = []
    ai = out.ask(선택학년=p.grade, 가정통신문=p.text, 날짜목록=marks(entries)) if entries else None
    verified = {}
    if ai:
        for part in ai.mentions:
            if not 0 < part.number <= len(entries) or part.number in verified:
                out.uncertain()
                continue
            anchor = entries[part.number-1]
            if not (grounded(part.quote,p.text) and grounded(anchor["raw"],part.quote)):
                out.uncertain()
                continue
            verified[part.number] = part
        if len(verified) != len(entries):
            out.uncertain()
    rows, questions = [], []
    errors = reviews = conflicts = 0
    for x,meaning in zip(entries,info):
        day, line, part = x["date"], _notice_sentence(x, masked), verified.get(x["number"])
        correction = None
        role = part.role if part else ("기한 관련" if meaning["role"] in ("시작","기한","변경 후","변경 전")
                                       or meaning["role"]!="행사" and DEADLINE.search(line) else "일정")
        notes = []
        problem = weekday_error(x)
        if problem:
            errors += 1
            notes.append(problem)
        if part and part.question:
            questions.append(row(f"표기 {x['number']}", part.question))
        target = grade_targets(part.grade_quote if part and grounded(part.grade_quote,p.text) else line)
        if target and p.grade not in target:
            notes.append(f"명시 학년과 현재 {p.grade}학년이 다릅니다. 대상과 선택 학년을 확인하세요.")
        match = False
        if day and p.start <= day <= p.end:
            data = _event_rows(d, day.isoformat())
            current = [e for e in data if e["applies"] != "no"]
            titles = [e for e in data if len(clip_space(e["title"])) >= 2 and
                      clip_space(e["title"]) in clip_space(line)]
            if role in ("신청","제출","기한 관련"):
                notes.append("신청·제출 기한은 공지 원문으로 확인하세요. 행사 일치 판정에서 제외합니다.")
            else:
                if (meaning["role"] == "행사" or titles or part and role == "행사") and not meals.MEAL_WORD.search(line):
                    lessons = [r for r in d["lessons"] if r["day"]==day.isoformat() and r["room"]==p.room]
                    important.extend(checks.overlaps(x,current,lessons,line))
                if titles:
                    match = any(e["applies"] == "yes" for e in titles)
                    if all(e["applies"] == "no" for e in titles):
                        notes.append("같은 이름의 행사가 다른 학년으로 표시돼 있습니다.")
                    if match:
                        notes.append("동일한 행사명과 해당 학년 표기를 찾았습니다. 시각·장소는 별도 확인하세요.")
                same = []
                if not titles:
                    same = [e for e in d["events"] if e["day"] != day.isoformat() and e["applies"] != "no"
                            and len(clip_space(e["title"])) >= 3 and clip_space(e["title"]) in clip_space(line)]
                    if same and target <= {p.grade} and grade_targets(line) <= {p.grade} and not d.get("stale"):
                        correction = _event_correction(p, x, line, same, role)
                if not match and not correction:
                    notes.append("일치하는 공개 일정이 확인되지 않습니다. 미등록·별칭일 수 있습니다.")
                    if same:
                        days = list(dict.fromkeys(dayname(e["day"]) for e in same if e["applies"] == "yes"))
                        if days:
                            notes.append("같은 행사명 후보 " + ", ".join(days[:4]))
            context = current + [e for e in titles if e["applies"] == "no"]
            if context:
                notes.append("당일 자료 · " + " / ".join(_event_tag(e) for e in context))
            periods = sorted(set(int(v) for v in re.findall(r"(?<!\d)(\d{1,2})\s*교시",line)))
            for num in periods:
                found = [r for r in d["lessons"] if r["day"] == day.isoformat() and r["room"] == p.room and r["period"] == num]
                if found:
                    r = found[0]
                    notes.append(f"{num}교시 · {r['subject']}({r['source']})" + (" · " + ", ".join(r["hold"]) if r["hold"] else ""))
                else:
                    notes.append(f"{num}교시 시간표 미확인")
        elif day:
            notes.append("학교 자료 조회 기간 밖입니다.")
        if correction:
            conflicts += 1
            # 한 표기에 날짜·요일 오류가 겹쳐도 수정할 곳은 한 곳이다.
            if not problem:
                errors += 1
            c = correction
            title = f"{x['number']}. {c['event']} 날짜 오류"
            body = [f"통신문 {c['before']} → {c['source']} {c['after']}", c["reason"], c["action"], *notes]
            rows.append(row(title, "\n".join(body), "수정 필요", "bad", correction=c, details=notes))
            issues.append(checks.issue(x,"bad",title,c["reason"]+" "+c["action"], c["replacement"]))
            continue
        flag = "달력 오류" if problem else "일부 일치" if match and (not target or p.grade in target) else "원문 확인"
        if flag == "원문 확인":
            reviews += 1
        title = f"{x['number']}. {x['raw']} · {role}"
        if part and grounded(part.title,p.text):
            title += " · " + part.title
        rows.append(row(title, "\n".join(notes), flag, "bad" if problem else "good" if flag == "일부 일치" else "warn"))
        replacement = ""
        if problem and day and x["dow"]:
            replacement = x["raw"][:x["raw"].rfind(x["dow"])] + DAYS[day.weekday()] + x["raw"][x["raw"].rfind(x["dow"])+1:]
        issues.append(checks.issue(x,rows[-1]["tone"],title,"\n".join(notes),replacement))
    out.title = "발송 전 날짜·학년 대조"
    out.caption = "일정이 보이지 않아도 오류로 단정하지 않습니다. 기간 표기는 시작일과 종료일을 점검합니다."
    out.stats = [["표기된 날짜", f"{len(entries)}건"], ["달력 오류",f"{errors}건"], ["원문 확인",f"{reviews}건"]]
    if rows:
        out.sections.append(section("날짜별 대조 결과",rows))
    check_meals(out, entries)
    if conflicts:
        out.title = f"발송 전 수정 필요 · 행사일 오류 {conflicts}건"
        out.caption = "학교의 최신 변경 공지를 확인하고, 잘못 적힌 행사일을 바로잡은 뒤 발송하세요."
        out.stats[1] = ["수정 필요", f"{errors}건"]
    if questions:
        out.sections.append(section("AI가 남긴 확인 질문",questions))
    if important:
        important.sort(key=lambda v: (v["level"] != "bad",v["start"]))
        out.sections.append(section("문서 흐름과 표현 점검",
            [row(v["label"],v["reason"]+(" 제안 · "+v["replacement"] if v["replacement"] else ""),
                 checks.LABELS[v["level"]],v["level"]) for v in important]))
        new_errors = sum(i["level"]=="bad" for i in important)
        if new_errors:
            out.title = f"발송 전 수정 필요 · 오류 {errors+new_errors}건"
            out.stats[1] = ["수정 필요", f"{errors+new_errors}건"]
            out.caption = "날짜·시각과 신청 기간을 원문에서 확인하고, 발송 전에 수정하세요."
    out.extra["issues"] = [*important,*issues]
    out.extra["checks"] = {k:sum(v["level"]==k for v in out.extra["issues"]) for k in checks.LABELS}


def _week_text(out, text, label, start, end):
    """날짜가 범위 밖인 한 줄은 배포용 초안, AI 입력 모두에서 제외한다."""
    accepted = []
    for line in text.splitlines():
        if not line.strip():
            continue
        dates = extract_dates(meals.date_text(checks.date_source(line)),start)
        rejected = False
        for x in dates:
            when = x["date"]
            if not when or not (start<=when<=end) or weekday_error(x):
                out.extra["outside"].append(dict(line=line, raw=x["raw"],
                    day=when.isoformat() if when else None, field=label,
                    reason=weekday_error(x) or "안내 기간 밖 날짜"))
                rejected = True
        if not rejected:
            accepted.append(line)
    return "\n".join(accepted)


def week(out):
    p,d = out.p,out.d
    start = p.anchor or p.start
    if not p.start <= start <= p.end:
        raise ValueError("안내 시작일이 조회 범위 안에 있어야 합니다.")
    end = min(start + timedelta(days=6), p.end)
    out.extra.update(outside=[],week_start=start.isoformat(),week_end=end.isoformat())
    components = [(label,_week_text(out, source, label, start,end)) for label, source in (
        ("준비물",p.supplies),("숙제·과제",p.homework),("평가 일정",p.assessment),("담임 전달 사항",p.text))]
    notes = [label+"\n"+body for label,body in components if body]
    valid = "\n".join(notes)
    if out.extra["outside"]:
        out.warnings.append("안내 기간 밖 날짜나 잘못된 날짜·요일이 있는 줄은 배포용 초안과 AI 입력에서 제외했어요. "
                            "전달 사항을 수정하고 다시 확인하세요.")
        out.sections.append(section("배포 전 확인 · 제외된 날짜",
            [row(x["field"],x["raw"]+" · "+x["reason"],"확인 필요","warn") for x in out.extra["outside"]]))
    if p.include_meals and p.mode!="neis" and not d.get("meals"):
        out.warnings.append("학교에 연결해야 나이스 급식을 안내장에 포함할 수 있습니다.")
    lines, draft, subject_days, focus_data = [], [], 0, []
    skipped = 0
    for day in daterange(start,end):
        raw = _event_rows(d, day.isoformat())
        targets = [e for e in raw if e["applies"] == "yes" and
                   not any(not x["date"] or not start<=x["date"]<=end for x in extract_dates(e["title"],start))]
        skipped += len(raw) - len(targets)
        schedule = [r for r in d["lessons"] if r["room"] == p.room and r["day"] == day.isoformat()]
        active = [r for r in schedule if not r["hold"]]
        held = [r for r in schedule if r["hold"]]
        if active:
            subject_days += 1
        summaries = []
        for e in targets:
            if not CLOSED.search(e["title"]):
                focus_data.append({"id":len(focus_data)+1, "day":dayname(day), "title":e["title"]})
            summaries.append(e["title"])
        summary = " · ".join(dict.fromkeys(summaries))
        lessons = " · ".join(f"{r['period']}교시 {r['subject']}" for r in active)
        menus = [m["meal"]+" · "+", ".join(m["dishes"]) for m in d.get("meals",[])
                 if p.include_meals and m["day"]==day.isoformat()]
        menu = " / ".join(menus)
        note = " / ".join(x for x in [summary,lessons,menu] if x)
        if note:
            if p.week_style=="간략형":
                brief = ", ".join(dict.fromkeys(r["subject"] for r in active))
                draft.append(dayname(day)+"  "+" / ".join(x for x in (summary,brief,menu) if x))
            elif p.week_style=="상세형":
                detail = [label+"  "+value for label,value in (("행사",summary),("수업",lessons),("급식",menu)) if value]
                draft.append(dayname(day)+"\n"+"\n".join(detail))
            else:
                draft.append(dayname(day) + "  " + note)
        if note or schedule or day.weekday() < 5:
            lines.append(row(dayname(day), note or "공개 자료에서 확인되지 않음",
                             f"{len(held)}교시 보류" if held else "자료 없음" if not note else "",
                             "warn" if held or not note else "normal"))
    if end != start + timedelta(days=6):
        out.warnings.append("조회 종료일까지 일부 기간만 표시합니다.")
    if skipped:
        out.warnings.append(f"다른 학년 또는 대상 학년이 불분명한 일정 {skipped}건을 안내문에서 뺐습니다.")
    out.title = f"{roomname(p.room)} · 가정에 전할 한 주"
    out.caption = "대상 학년이 확인된 행사와 수업 후보만 표시합니다. 하교 시각과 준비물은 추정하지 않습니다."
    out.stats = [["안내 기간", f"{start.month}/{start.day}~{end.month}/{end.day}"],
                 ["수업 확인일", f"{subject_days}일"],["행사 후보",f"{len(focus_data)}건"]]
    if lines:
        out.sections.append(section("요일별 근거",lines))
    if not draft and not valid:
        out.warnings.append("해당 기간에 안내할 자료가 없습니다. 시간표·일정 또는 전달 메모를 보완하세요.")
        return
    ans = out.ask(학년=p.grade,행사=focus_data,교사메모=valid) if p.ai else None
    introduction = "안녕하세요. 이번 주 학급 일정과 확인하실 내용을 안내드립니다."
    closing = "일정이 바뀌면 학교의 최종 안내를 확인해 주세요."
    important = []
    if ans:
        if not re.search(r"\d",ans.opening+ans.closing) and ans.opening.strip() and ans.closing.strip():
            introduction, closing = ans.opening, ans.closing
        else:
            out.uncertain()
        for num in dict.fromkeys(ans.focus_ids[:3]):
            if 1 <= num <= len(focus_data):
                item = focus_data[num-1]
                important.append(item["day"] + " " + item["title"])
            else:
                out.uncertain()
    body = [f"[{p.grade}학년 {roomname(p.room)}] {dayname(start)} ~ {dayname(end)}",introduction]
    if important:
        body.append("주요 일정\n" + "\n".join(important))
    if draft:
        body.append("확인된 일정과 교시\n" + "\n".join(draft))
    body.extend(notes)
    body.append(closing)
    out.letter = "\n\n".join(body)
    out.sections.append(section("가정 배포용 초안",[row("",out.letter)],"letter"))
    if ans and valid and ans.reminders:
        suggestions = [_week_text(out,m,"AI 문장 제안",start,end) for m in ans.reminders if not checks.sensitive(m)]
        if any(suggestions):
            out.sections.append(section("AI 문장 제안 · 전달 사항 원문과 대조 후 사용", [row("",m) for m in suggestions if m]))
        if suggestions != ans.reminders:
            out.uncertain()


def run(p: Task, public=None, backend=None):
    d = build(p,public=public)
    out = Result(p,d,backend,live=public is None)
    if p.mode=="neis" and p.room not in d["classes"] and p.service!="plan":
        out.warnings.append("선택한 반을 확인하지 못해 다른 반의 시간표를 사용하지 않았습니다.")
    before = p.ai
    if p.ai and checks.sensitive("\n".join((p.topic,p.text,p.subject,p.room,p.supplies,p.homework,p.assessment))):
        out.p = p.model_copy(update={"ai":False})
        out.ai = "sensitive"
        out.warnings.append(AI_MESSAGES["sensitive"])
    {"plan":plan,"concept":concept,"memo":memo,"notice":notice,"week":week}[p.service](out)
    if before and out.ai=="local":
        out.ai = "skipped"
    if out.letter and (checks.sensitive(out.letter) or p.service=="week" and
                       checks.sensitive("\n".join((p.text,p.supplies,p.homework,p.assessment)))):
        out.letter = ""
        out.sections = [b for b in out.sections if b["kind"]!="letter"]
        out.warnings.append("개인정보로 보이는 문구가 있어 배포용 출력을 보류했습니다. 입력을 확인하세요.")
    return out.result()
