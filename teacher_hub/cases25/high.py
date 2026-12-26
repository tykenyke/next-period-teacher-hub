"""고등학교 사례집. 저장된 설정과 현재의 공개 시간표·일정으로 다시 실행한다."""
from collections import Counter
from datetime import date
import json

from publish import WEB, LINKS, SOURCE, page, inp
import neis
from school import Form, Task, build, dayname, roomname
from services import run, days_for
from worksheets import WorksheetRequest, generate

TITLES = dict(plan="반별 진도 조정", worksheet="학습지 만들기", memo="공문 마감 관리",
              notice="가정통신문 교차검사", week="학부모 주간 안내장")
SOURCES = {k: v for k, v in LINKS.items() if k != "중학교시간표"}
SOURCES["고등학교시간표"] = SOURCE + "18620200826103326268120&infSeq=2"


def prepare(num, p, raw):
    service, room, grade = p["service"], p["room"], p["grade"]
    form = Form(**{k: v for k, v in p.items() if k in Form.model_fields})
    d = build(form, public=raw)
    school = d["school"]
    checks = []

    def verify(ok, label):
        if not ok:
            raise ValueError(f"{num} {label}")
        checks.append(label)

    verify(school == neis.school_index("high")[p["school_id"]] and grade == raw["grade"], "학교·학년 확인")
    verify(room in d["classes"] and all(p["start"] <= r["day"] <= p["end"] for r in d["lessons"]),
           "학급과 조회 기간 확인")
    verify(all(r["room"] for r in d["lessons"]), "학급이 미지정된 강의실 수업은 반별 시수에서 제외")
    events = [e for e in d["events"] if "토요휴업" not in e["title"]]
    description = "시간표와 일정은 나이스 공개 자료입니다. 교사 입력은 시연용이며 학교의 공지나 오류 사례가 아닙니다."
    if service == "worksheet":
        request = WorksheetRequest(**{k: v for k, v in p.items() if k in WorksheetRequest.model_fields})
        qs = [q for group in generate(request)["sheets"] for q in group]
        slots = [r for r in d["lessons"] if r["room"] == room and r["subject"] == p["subject"] and not r["hold"]]
        verify(len(qs) == request.count and bool(slots), "요청한 문항 수와 해당 교과의 수업 후보 확인")
        title = p["subject"] + " · " + p["unit"]
        text = f'{title}\n{p["content"]}\n{p["difficulty"]} · {p["count"]}문제'
        table = [[str(q["number"]), q["difficulty"], q["question"]] for q in qs]
        result = dict(plain="\n".join(f'{n}. {question}' for n, _, question in table), letter="",
                      warnings=d["warnings"], caption="단원과 난이도는 시연을 위해 지정했습니다.")
        mini = [["교과", p["subject"]], ["문항", str(p["count"])+"개"], ["수업 후보", str(len(slots))+"교시"]]
        summary = f'{dayname(slots[0]["day"])} {slots[0]["period"]}교시에 활용할 학습지를 준비합니다.'
        signal = " · ".join(f'{dayname(r["day"])} {r["period"]}교시' for r in slots[:5])
        action = "실제 수업 진도와 맞는지 보고 문제와 정답·해설을 따로 인쇄하세요."
        advice = "첫 문제를 함께 해결하고 마지막 문제의 접근 방법을 친구와 비교하게 합니다."
    else:
        result = run(Task(**p), public=raw)
        verify(result["ai"] == "local" and result["plain"], "유료 API 없이 로컬 계산 결과 확인")
        mini, text = result["stats"], inp(p)
        rows = {s["label"]: [[r["label"], r["tag"], r["body"]] for r in s["items"]] for s in result["sections"]}
        if service == "plan":
            table = rows["반별 수업 후보"]
            title = p["subject"] + " · 반별 수업 진도 맞추기"
            summary = f'목표 {p["required"]}차시와 각 반에서 가능한 수업 횟수를 비교합니다.'
            signal = " · ".join(a+" "+b for a, b, _ in table[:6])
            action = "공통으로 진행할 내용과 시간이 더 있는 반의 추가 활동을 나누세요."
            advice = "선택과목별 이동 수업과 학급 단위 수업을 구분해 계획하세요."
        elif service == "memo":
            days = [x for x in days_for(d, room) if x < p["anchor"]]
            verify(len(days) >= 2, "마감 전 안내 및 취합일 확인")
            table = [[label, dayname(day), " · ".join(r["subject"] for r in d["lessons"]
                      if r["room"] == room and r["day"] == day) or "수업 미확인"]
                     for label, day in zip(("안내", "취합", "마감"), (*days[-2:], p["anchor"]))]
            title = p["text"].split(" 제출")[0] + " 회수 일정"
            summary = f'{dayname(p["anchor"])} 마감이라면 {table[0][1]}에 안내하고 {table[1][1]}에 취합할 수 있습니다.'
            signal = f'해당 반의 마감 전 수업 후보일은 {len(days)}일입니다.'
            action = "최종 제출 경로와 정확한 마감 시각을 원문에서 확인하세요."
            advice = "회수일 당일 결석 학생의 보완 제출 방법을 미리 정하세요."
        elif service == "notice":
            table = rows["날짜별 대조 결과"]
            title = p["text"].split("교시에 ")[-1].split(" 진행")[0][:-1] + " 일정 대조"
            summary = "수업을 계획한 날의 공개 일정과 해당 교시 시간표를 함께 확인합니다."
            signal = " · ".join(f"{a} → {b}" for a,b,_ in table)
            action = "겹치는 일정의 대상과 시간을 확인한 뒤 배포 문구를 결정하세요."
            advice = "정기시험, 수업 교환, 학년별 행사에 따른 변경을 학교 최종 공지와 대조하세요."
        else:
            table = rows["요일별 근거"]
            title = p["text"].split(" 준비")[0] + " 주간 안내"
            text = f'{grade}학년 {roomname(room)} · {dayname(p["anchor"])} 시작\n{p["text"]}'
            summary = "담임 메모와 이번 주 학급별 수업·행사를 안내문 한 장으로 정리합니다."
            signal = table[0][0] + " · " + table[0][2]
            action = "다른 학년 행사와 수강생만 참여하는 활동을 구분해 주세요."
            advice = "요일별 근거를 펼쳐 수업이 비어 있는 날의 일정을 보완하세요."
        verify(bool(table), "교시 또는 날짜별 근거 확인")
    return dict(id=num, task=p, school=school, title=title, label=f"{grade}학년 {roomname(room)}",
                serviceName=TITLES[service], events=events, summary=summary, mini=mini, signal=signal,
                caption=result["caption"], action=action, excerpt=advice, inputText=text,
                check="공개 시간표에는 개인별 수강 정보가 없습니다. 최종 수업은 학교에서 확인하세요.",
                description=description, sources=d["sources"], source=[["고등학교시간표", SOURCES["고등학교시간표"]]],
                slots=len(d["lessons"]), output=result, checks=checks, table=table, model="로컬 실행",
                generated=neis.now(), fetched=d["fetched"], extra=" ".join(result["warnings"]))


def publish(tasks, docs):
    cases = [prepare(num, p, docs[p["school_id"]]) for num, p in tasks.items()]
    if (len({c["school"]["id"] for c in cases}) != 25 or
            {c["school"]["office"] for c in cases} != set(neis.OFFICES) or
            Counter(p["service"] for p in tasks.values()) != Counter({k: 5 for k in TITLES})):
        raise ValueError("학교·지역·기능별 표본을 확인하세요.")
    checks = sum(len(c["checks"]) for c in cases)
    total = sum(c["sources"]["hisTimetable"]["rows"] for c in cases)
    data = dict(school_type="고등학교", titles=TITLES, cases=cases, sources=SOURCES,
                summary=f"고등학교 시간표 {total:,}행을 조회하고 {checks}개 조건을 확인했습니다.",
                guidance="실제 학교 공문이나 가정통신문이 아닌 가상의 교사 입력과 공개 일정의 대조 예시입니다. 개인별 수강 내역은 조회하지 않습니다.",
                note="공개 시간표와 학사일정을 활용한 로컬 시연입니다. 학교의 실제 업무 처리 결과나 도입 여부는 알 수 없습니다.",
                collected=cases[0]["fetched"][:10])
    (WEB/"high25.html").write_text(page(data, True), encoding="utf8")
    print(data["summary"])


if __name__ == "__main__":
    tasks = json.loads((WEB/"high-presets.json").read_text(encoding="utf8"))
    docs = {p["school_id"]: neis.window(p["school_id"], p["grade"], date.fromisoformat(p["start"]),
                                        date.fromisoformat(p["end"]), level="high") for p in tasks.values()}
    publish(tasks, docs)
