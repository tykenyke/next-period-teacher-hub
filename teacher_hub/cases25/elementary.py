"""초등학교 25개교의 NEIS 저장본으로 5개 업무를 5개씩 재실행한다. 유료 AI 호출 없음."""
import argparse
from collections import Counter
import json

from publish import BASE, WEB, TITLES, LINKS, SOURCE, page, inp
from school import Task, build, dayname, roomname
from services import run, counts, period, days_for
import sample_elementary
import neis

KINDS = dict(zip("PRMNW", ("plan", "concept", "memo", "notice", "week")))
GUIDE = {
    "plan": ("반별 수업 기회를 비교해 공동으로 다룰 수 있는 범위를 정하세요.",
             "실제 수업 진도와 보강 여부는 교사가 확인합니다."),
    "concept": ("첫 후보일에 다른 풀이를 나란히 놓고 설명한 뒤 다음 수업일에 다시 확인하세요.",
                "익명 답안은 직접 만든 예시입니다. 실제 학생의 응답이나 성취도를 뜻하지 않습니다."),
    "memo": ("교사가 지정한 마감일과 마지막 두 수업일을 따로 표시하세요.",
             "예시 공문의 마감은 가상입니다. 나이스에서 확인하는 값은 해당 반의 수업일입니다."),
    "notice": ("안내문 속 날짜와 대상 학년, 교시를 나이스의 실제 행과 비교하세요.",
               "점검 문장은 시연용입니다. 학교가 실제로 보낸 가정통신문이나 오류 사례로 사용하지 마세요."),
    "week": ("학년과 반을 확인한 뒤 공개 일정과 시간표에서 찾은 내용만 배포용으로 다듬으세요.",
             "예정된 교시를 바탕으로 만든 초안입니다. 당일 변경과 최종 안내를 확인하세요."),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(spec, source):
    num = spec["id"]
    category = KINDS[num[0]]
    first, last = source["start"], source["end"]
    p = dict(level="elementary", service=category, mode="neis", grade=source["grade"],
             room="1", school_id=source["school"]["id"], start=first, end=last)
    for k in ("text", "anchor", "topic", "required"):
        if k in spec:
            p[k] = spec[k]
    if category in ("plan", "concept"):
        p["subject"] = "수학"
    if category in ("concept", "week"):
        p["anchor"] = first
    task = Task(**p)
    d = build(task, public=source)
    result = run(task, public=source)
    sch = d["school"]
    checks = []
    def verify(value, text):
        check(value, num + " " + text)
        checks.append(text)
    verify(neis.school_index("elementary")[p["school_id"]]["name"] == sch["name"] and
           source["school"]["kind"] == "초등학교", "학교 코드, 학교명, 학교급 일치")
    verify(all(first <= row["day"] <= last for row in d["lessons"] + d["events"]),
           "표시된 교시와 일정이 모두 조회 기간 안에 있음")
    verify(all(e["applies"] == "unknown" or ((task.grade in e["grades"]) == (e["applies"] == "yes"))
               for e in d["events"]), "학년별 일정의 포함·제외 기준 확인")
    verify(result["ai"] == "local" and bool(result["plain"]), "외부 생성 호출 없이 앱의 계산 완료")
    stats = result["stats"]
    items = {s["label"]: s["items"] for s in result["sections"]}
    table = []
    if category == "plan":
        groups = counts(d, "수학", d["classes"])
        good = [len(g["good"]) for g in groups if g["known"]]
        verify(stats[1][1] == f"{min(good)}차시", "비교 가능한 반들의 최소 차시 일치")
        verify(stats[2][1] == f"{max(good) - min(good)}차시", "반별 최대·최소 차시 차이 일치")
        table = [[r["label"], r["tag"], r["body"]] for r in items["반별 수업 후보"]]
        summary = f'수학 {task.required}차시가 목표입니다. {len(groups)}개 반 중 {len(good)}개 반의 공통 후보는 {min(good)}차시입니다.'
        signal = " · ".join(row[0] + " " + row[1] for row in table)
    elif category == "concept":
        table = [[r["label"], r["tag"], r["body"]] for r in items["후속 수업 후보"]]
        slots = [x for x in d["lessons"] if x["room"] == task.room and x["subject"] == task.subject
                 and x["day"] > first and not x["hold"]]
        verify(len(slots) > 1 and table[0][1] == period(slots[0]), "진단일 이후 첫 수학 교시 확인")
        again = next(x for x in slots if x["day"] != slots[0]["day"])
        verify(table[1][1] == period(again), "재확인일과 재설명일이 다름")
        summary = f'{table[0][1]}에 다시 설명하고 {table[1][1]}에 이해를 확인할 수 있습니다.'
        signal = f'{dayname(first)} 이후 이 반의 수학 수업 후보는 {len(slots)}교시입니다. 두 후보는 서로 다른 날입니다.'
    elif category == "memo":
        before = [x for x in days_for(d, task.room) if x < p["anchor"]]
        steps = {r["label"]: r["tag"] for r in items["학급 안내와 회수 일정"]}
        verify(len(before) >= 2 and steps["사전 안내 후보"] == dayname(before[-2]), "마감 직전 두 번째 수업일 일치")
        verify(steps["취합·누락 확인 후보"] == dayname(before[-1]), "마감 직전 마지막 수업일 일치")
        for desc, when in zip(["안내", "취합", "교사 지정 마감"], [*before[-2:], p["anchor"]]):
            slots = [x["subject"] for x in d["lessons"] if x["room"] == task.room and x["day"] == when]
            table.append([desc, dayname(when), " · ".join(slots) or "교시 미확인"])
        summary = f'{dayname(p["anchor"])} 마감이라면 {table[0][1]} 안내, {table[1][1]} 회수를 검토하세요.'
        signal = f'선택한 반에 마감 전 수업일이 {len(before)}일 있습니다. 기한은 예시 문서에서 직접 지정했습니다.'
    elif category == "notice":
        table = [[r["label"], r["tag"], r["body"]] for r in items["날짜별 대조 결과"]]
        verify(spec["verify"] in result["plain"], "사례의 핵심 대조 항목 확인")
        verify(stats[1][1] == "0건", "달력의 날짜·요일 오류와 구분")
        summary = {"N01":"현장체험학습 당일과 동의서 마감일은 따로 확인해야 합니다.",
                   "N02":"개교기념일은 확인했지만 1교시의 수업 여부는 확인할 수 없습니다.",
                   "N03":"학급 다모임과 장애이해 교육주간이 같은 날에 등록돼 있습니다.",
                   "N04":"예시 문장의 4학년과 나이스에 등록된 1·2학년이 다릅니다.",
                   "N05":"해당 학년의 스포츠데이주간과 2교시 시간표를 같이 검토하세요."}[num]
        signal = " · ".join(v[0] + " → " + v[1] for v in table)
    else:
        table = [[r["label"], r["tag"] or "표시", r["body"]] for r in items["요일별 근거"]]
        verify(task.anchor.isoformat() == first and task.room + "반" in result["letter"], "선택한 반과 안내 첫날 확인")
        verify(len(table) >= 5 and result["letter"], "요일별 근거와 안내 초안 생성")
        if num == "W01":
            verify("한 학기 한 권 읽기 독서교실" not in result["letter"] and
                   "정보통신윤리교육주간" in result["letter"], "3·4학년 행사 제외, 6학년 행사 포함")
        summary = f'{task.grade}학년 {task.room}반의 {stats[0][1]} 주간 자료에서 수업을 확인한 날은 {stats[1][1]}입니다.'
        signal = "첫날 안내 근거는 다음과 같습니다. " + table[0][2]
    mini = stats if category != "memo" else [["기한 기준", "직접 지정"], *stats[1:]]
    action, note = GUIDE[category]
    schedule = [e for e in d["events"] if e["title"] != "토요휴업일"]
    api = "학사일정" if category == "notice" else "초등학교시간표"
    return dict(id=num, task=p, school=sch, title=spec["title"], label=f'{task.grade}학년' +
                (" 전체 반" if category == "plan" else " " + roomname(task.room)),
                serviceName=TITLES[category], events=schedule, summary=summary, mini=mini,
                signal=signal, caption=result["caption"], action=action, excerpt=spec["suggestion"],
                check=note, inputText=inp(p), description="공개 자료는 나이스에서 조회했습니다. 교사 입력은 시연용입니다.",
                sources=d["sources"], source=[[api, E_LINKS[api]]], fetched=d["fetched"],
                slots=len(d["lessons"]), output=result, checks=checks, table=table,
                model="로컬 실행", generated=d["fetched"], extra=" ".join(result["warnings"]))


E_LINKS = {k: url for k, url in LINKS.items() if k != "중학교시간표"}
E_LINKS["초등학교시간표"] = SOURCE+"15020190408160341416743&infSeq=2"


def generate():
    docs = sample_elementary.load()
    sample_elementary.validate(docs)
    src = {d["school"]["code"]: d for d in docs}
    specs = json.loads((BASE/"elementary_inputs.json").read_text(encoding="utf-8"))
    cases = [prepare(v, src[v["code"]]) for v in specs]
    checks = sum(len(c["checks"]) for c in cases)
    check(len({r["school"]["code"] for r in cases}) == len(cases) == 25, "학교 수 오류")
    check({c["school"]["office"] for c in cases} == set(neis.OFFICES), "교육청 누락")
    check({c["task"]["grade"] for c in cases} == set(range(1,7)), "학년 누락")
    check(Counter(r["task"]["service"] for r in cases) == Counter({k: 5 for k in TITLES}), "기능 수 오류")
    for cat in TITLES:
        check(len({r["school"]["office"] for r in cases if r["task"]["service"] == cat}) == 5, "교육청 중복")
    totals = {k: sum(d["sources"][k]["rows"] for d in cases) for k in neis.sources_for("elementary")}
    summary = (f'학급 {totals["classInfo"]}행, 학사일정 {totals["SchoolSchedule"]}행, '
               f'초등학교 시간표 {totals["elsTimetable"]:,}행을 조회하고 {checks}개 조건을 검증했습니다.')
    data = dict(school_type="초등학교", cases=cases, summary=summary, sources=E_LINKS,
        note="17개 교육청의 초등학교 51곳에서 수집한 공개 자료 중 25곳을 골랐습니다. 실제 학교의 업무 처리나 도입 여부를 조사한 자료는 아닙니다.",
        regionMethod="다섯 기능마다 서로 다른 교육청 다섯 곳의 사례를 배치했습니다. 시간표 없이 행사만 등록된 학교도 포함했습니다.",
        guidance="학습 목표, 익명 응답, 공문과 가정통신문 문구는 시연용으로 만들었습니다. 공개 시간표와 학사일정은 실제 조회 결과입니다. 저장한 결과는 로컬 실행본이며 앱에서 필요한 경우에만 AI 초안을 요청할 수 있습니다.")
    return {"elementary25.html":page(data, True),
            "elementary.html":page(data, False),
            "elementary.json":json.dumps(data, ensure_ascii=False, indent=2),
            "elementary-presets.json":json.dumps({c["id"]: c["task"] for c in cases}, ensure_ascii=False,indent=2)}, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output, summary = generate()
    for filename, text in output.items():
        p = (BASE if filename in ("elementary.html", "elementary.json") else WEB) / filename
        if args.write:
            p.write_text(text, encoding="utf-8")
        else:
            check(p.read_text(encoding="utf-8") == text, filename+" 재실행 결과 차이")
    print("PASS", summary)
