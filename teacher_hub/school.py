"""학급의 공개 시간표·학사일정과 교사가 보완한 행을 분리한다."""
from collections import defaultdict
from datetime import date, timedelta
from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

import neis

SERVICES = {"plan": "반별 진도 조정", "concept": "오개념 재수업", "memo": "공문 마감 관리",
            "notice": "가정통신문 점검", "week": "주간 안내장"}
DAYS = "월화수목금토일"
DEMO_START = date(2026, 4, 13)
DEMO_END = date(2026, 4, 24)
HIGH_IMPACT = re.compile(r"지필|고사|(?:차|회|중간|기말)시험|수련|수학여행|현장체험|체험학습|체육대회|체육한마당|스포츠데이|단축수업|개교기념일|졸업식|방학식|종업식|재량휴업|(?:중간|기말)평가")
CLOSED = re.compile(r"휴업|공휴일|휴교|개교기념휴일|대체휴일|휴무일|방학중")
STATUS = {"ok":"조회됨", "empty":"등록 내역 없음", "demo":"예시", "manual":"직접 입력",
          "no_key":"키 미설정", "network":"연결 실패", "api":"호출 오류", "mismatch":"응답 불일치",
          "partial":"누락 감지", "range":"조회량 초과", "format":"형식 확인 필요"}


Level = Literal["elementary", "middle", "high"]


class CalendarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    level: Level = "middle"
    school_id: str = Field(min_length=1, max_length=25)
    grade: int = Field(ge=1, le=6)
    month: str = Field(pattern=r"^(?:19|20|21)\d{2}-(?:0[1-9]|1[0-2])$")


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    level: Level = "middle"
    mode: Literal["neis", "manual", "demo"] = "demo"
    school_id: str = Field(default="", max_length=25)
    custom_name: str = Field(default="", max_length=80)
    grade: int = Field(2, ge=1, le=6)
    room: str = Field("1", min_length=1, max_length=40)
    start: date = DEMO_START
    end: date = DEMO_END
    manual_lessons: str = Field("", max_length=75000)
    manual_events: str = Field("", max_length=20000)

    @model_validator(mode="after")
    def check(self):
        if not 0 <= (self.end - self.start).days <= 30:
            raise ValueError("조회 기간은 1~31일입니다.")
        if self.grade > neis.MAX_GRADE[self.level]:
            raise ValueError(f"{neis.LEVELS[self.level]}는 1~3학년만 선택할 수 있습니다.")
        if self.mode == "demo":
            demo_grade = 4 if self.level == "elementary" else 2
            if "grade" not in self.model_fields_set:
                self.grade = demo_grade
            if self.start != DEMO_START or self.end != DEMO_END or self.grade != demo_grade:
                raise ValueError(f"예시는 2026.4.13~4.24, {demo_grade}학년으로 설정되어 있습니다.")
        return self


class Task(Form):
    service: Literal["plan", "concept", "memo", "notice", "week"] = "plan"
    subject: str = Field("수학", min_length=1, max_length=80)
    scope: list[str] = Field(default_factory=list, max_length=150)
    topic: str = Field("", max_length=1000)
    text: str = Field("", max_length=12000)
    required: int = Field(4, ge=1, le=50)
    anchor: date | None = None
    ai: bool = False


def daterange(start, end):
    for index in range((end - start).days + 1):
        yield start + timedelta(days=index)


def dayname(s):
    d = date.fromisoformat(s) if isinstance(s, str) else s
    return f"{d.month}/{d.day}({DAYS[d.weekday()]})"


def roomname(room):
    return room if room.endswith("반") else room + "반"


def roomkey(room):
    return (0, int(room), room) if room.isdecimal() else (1, 0, room)


def _blank(p):
    demo = p.mode == "demo"
    name = "예시" + neis.LEVELS[p.level] if demo else p.custom_name or "직접 입력 학교"
    return dict(level=p.level, mode=p.mode, grade=p.grade, start=p.start.isoformat(), end=p.end.isoformat(),
                school=dict(id="", office="", code="", name=name, address="", region="", kind=neis.LEVELS[p.level]),
                classes=[p.room], declared=[], lessons=[], events=[],
                sources={api: dict(status=p.mode, rows=0, loaded="", invalid=0) for api in neis.sources_for(p.level)},
                fetched=None)


def _demo(p):
    doc = _blank(p)
    elementary = p.level == "elementary"
    high = p.level == "high"
    doc["declared"] = doc["classes"] = ["1", "2", "3"]
    scheduled = {"1": {13: 2, 14: 4, 16: 2, 17: 3, 20: 5, 22: 1, 23: 3},
                 "2": {13: 4, 15: 2, 17: 1, 21: 4, 22: 5, 23: 2},
                 "3": {14: 3, 15: 6, 17: 4, 20: 1, 21: 2, 22: 5, 23: 4}}
    for d in daterange(p.start, p.end):
        if d.weekday() > 4:
            continue
        for room, days in scheduled.items():
            base = (["국어", "영어", "과학", "사회", "체육", "미술", "음악"] if elementary else
                    ["문학", "영어Ⅰ", "물리학", "세계사", "체육", "미술", "정보"] if high else
                    ["국어", "영어", "과학", "역사", "체육", "미술", "기술·가정"])
            a = (int(room) + d.day) % 7
            length = 7 if high else 5 if elementary and d.weekday() in (0, 3, 4) else 6
            for n, subj in enumerate((base[a:] + base[:a])[:length], 1):
                if n == days.get(d.day):
                    subj = "대수" if high else "수학"
                if d.day == 24:
                    subj = "지필평가" if high else "체육한마당" if elementary else "진로체험"
                doc["lessons"].append(dict(day=d.isoformat(), room=room, period=n, subject=subj,
                                           source="예시", course="주간"))
    events = ([(14, "독서 나눔", [3, 4]), (16, "현장체험학습", [4]),
               (17, "수학여행", [6]), (21, "과학의 날", [1, 2, 3, 4, 5, 6]), (24, "체육한마당", [4, 5, 6])]
              if elementary else
              [(14, "선택과목 설명회", [1,2]), (16, "진로 탐구 발표회", [2]),
               (17, "대입 설명회", [3]), (21, "동아리 활동", [1,2,3]), (24, "1학기 중간 지필평가", [1,2,3])]
              if high else
              [(14, "과학 탐구 발표회", [2]), (16, "현장체험학습", [2]),
               (17, "진로 설명회", [3]), (21, "동아리 활동", [1, 2, 3]), (24, "진로체험학습", [2])])
    for day, title, grades in events:
        doc["events"].append(dict(day=f"2026-04-{day}", title=title, grades=grades,
                                  applies="yes" if p.grade in grades else "no", kind="", source="예시"))
    for api, col in zip(neis.sources_for(p.level), ("classes","events","lessons")):
        doc["sources"][api]["rows"] = len(doc[col])
    return doc


def _manual(text, n, p, kind):
    for index, code in enumerate(text.splitlines(), 1):
        if not code.strip():
            continue
        values = [x.strip() for x in re.split(r"\t|\|", code)]
        where = f"{kind} {index}행"
        if len(values) != n or not all(values):
            raise ValueError(f"{where}의 열 {n}개를 | 또는 탭으로 구분해 주세요.")
        weekly = re.fullmatch(r"([월화수목금토일])(?:요일)?", values[0])
        if weekly and kind == "시간표":
            days = [d for d in daterange(p.start,p.end) if DAYS[d.weekday()] == weekly[1]]
            if not days:
                raise ValueError(f"{where}의 요일이 조회 기간 안에 없습니다.")
            for day in days:
                yield where, day.isoformat(), *values[1:], True
            continue
        try:
            day = date.fromisoformat(values[0])
        except ValueError:
            raise ValueError(f"{where} 날짜를 YYYY-MM-DD 형식으로 적어 주세요.") from None
        if not p.start <= day <= p.end:
            raise ValueError(f"{where} 날짜가 조회 기간 밖에 있습니다.")
        if kind == "시간표":
            yield where, day.isoformat(), *values[1:], False
        else:
            yield where, day.isoformat(), *values[1:]


def build(p, fresh=False, public=None):
    if p.mode == "neis":
        doc = public if public is not None else neis.window(p.school_id, p.grade, p.start, p.end, fresh, level=p.level)
    else:
        doc = _demo(p) if p.mode == "demo" else _blank(p)
    classes = set(doc["classes"])
    overrides, weekly = {}, {}
    public_days = {(r["day"], r["room"]) for r in doc["lessons"]}
    for where, day, room, period, subject, repeat in _manual(p.manual_lessons, 4, p, "시간표"):
        if len(room) > 40 or len(subject) > 80 or not period.isdecimal() or not 1 <= int(period) <= 30:
            raise ValueError(f"{where}의 반·과목이나 교시(1~30)를 확인하세요.")
        key = (day, room, int(period))
        if repeat and (day,room) in public_days:
            continue
        group = weekly if repeat else overrides
        if key in group and group[key]["subject"] != subject:
            raise ValueError(f"{where}에 직접 입력한 같은 반·교시가 중복됩니다.")
        group[key] = dict(day=day, room=room, period=int(period), subject=subject,
                          source="교사 · 반복" if repeat else "교사", course="")
        classes.add(room)
    overrides = {**weekly, **overrides}
    slots = defaultdict(set)
    for row in doc["lessons"]:
        key = (row["day"], row["room"], row["period"])
        slots[key].add((row["subject"], row["course"], row["source"]))
    events = list(doc["events"])
    maximum = neis.MAX_GRADE[p.level]
    for where, day, title, target in _manual(p.manual_events, 3, p, "학사일정"):
        if target == "전체":
            grades = list(range(1, maximum + 1))
        elif target == "미정":
            grades = []
        elif re.fullmatch(rf"[1-{maximum}](?:\s*,\s*[1-{maximum}])*", target):
            grades = sorted({int(x) for x in target.split(",")})
        else:
            raise ValueError(f"{where}의 학년은 1~{maximum}, 전체 또는 미정으로 표시하세요.")
        events.append(dict(day=day, title=title, grades=grades, source="교사", kind="",
                           applies=("yes" if p.grade in grades else "no" if grades else "unknown")))
    events.sort(key=lambda e: (e["day"], e["title"]))
    warnings = []
    repetitions = sum(r["source"] == "교사 · 반복" for r in overrides.values())
    if repetitions:
        warnings.append(f"요일별 기본 시간표를 {repetitions}교시에 적용했습니다. 휴업·변경 여부를 확인하세요.")
    if p.mode == "neis":
        if doc.get("unassigned"):
            warnings.append(f"학급이 지정되지 않은 강의실 수업 {len(doc['unassigned'])}건은 반별 시수에서 제외했습니다. 시간표·일정 보기에서 확인하세요.")
        for api, meta in doc["sources"].items():
            if meta["status"] != "ok":
                label = {"SchoolSchedule":"학사일정","classInfo":"학급 정보",neis.TIMETABLE[p.level]:"시간표"}[api]
                warnings.append(label + " · " + STATUS.get(meta["status"], "확인 필요"))
            if meta["invalid"]:
                warnings.append(f"{api}에서 형식이 불완전한 {meta['invalid']}건을 제외했습니다.")
    if not classes:
        classes.add(p.room)
    holds = defaultdict(set)
    for e in events:
        if e["applies"] == "no":
            continue
        cat = (e["kind"] + e["title"]).replace(" ", "")
        if CLOSED.search(cat) or HIGH_IMPACT.search(cat):
            holds[e["day"]].add(e["title"] + ("(학년 미정)" if e["applies"] == "unknown" else ""))
    lessons, corrected = [], 0
    for key in sorted(set(slots) | set(overrides)):
        day, room, period = key
        original = slots.get(key, set())
        issues = sorted(holds.get(day, ()))
        if key in overrides:
            new = overrides[key].copy()
            if original:
                corrected += 1
                new["replaces"] = sorted({x[0] for x in original})
        else:
            subjects = sorted(set(x[0] for x in original))
            if len(original) > 1:
                issues.append("동일 교시의 과목 또는 과정 중복")
            new = dict(day=day, room=room, period=period, subject=" / ".join(subjects),
                       source=next(iter(original))[2], course=" / ".join(sorted({x[1] for x in original})))
        if (CLOSED.search(new["subject"]) or HIGH_IMPACT.search(new["subject"])) and new["subject"] not in issues:
            issues.append(new["subject"])
        new["hold"] = issues
        lessons.append(new)
    if corrected:
        warnings.append(f"교사가 보완한 {corrected}개 교시를 원본보다 우선했습니다.")
    return {**doc, "classes": sorted(classes, key=roomkey), "events": events,
            "lessons": lessons, "warnings": warnings,
            "manual": dict(lessons=len(overrides), events=len(events) - len(doc["events"]), weekly=repetitions),
            "subjects": sorted({r["subject"] for r in lessons if " / " not in r["subject"]
                                and not CLOSED.search(r["subject"]) and not HIGH_IMPACT.search(r["subject"])})}
