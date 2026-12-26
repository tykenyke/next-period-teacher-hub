"""25개 교사 사례의 오프라인 재현과 선택적 실시간 대조. 원본 저장본은 갱신하지 않는다."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))

import neis
from school import Task, SERVICES, build, dayname
import services

TITLES = {"plan":"반별 진도 조정", "concept":"오개념 재수업", "memo":"공문 마감 관리",
          "notice":"가정통신문 교차검사", "week":"학부모 주간 안내장"}


def digest(v):
    return sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def read_json(name):
    return json.loads((BASE/name).read_text(encoding="utf-8"))


def require(value, info):
    if not value:
        raise ValueError(info)


def load():
    cases = read_json("scenarios.json")
    with gzip.open(BASE/"neis.json.gz","rt",encoding="utf-8") as stream:
        saved=json.load(stream)
    recorded=read_json("model.json")
    require(len(cases)==25 and set(saved)==set(recorded)=={c["id"] for c in cases},"사례 식별자 누락")
    require(len({c["task"]["school_id"] for c in cases})==25,"중복 학교")
    offices=Counter(c["task"]["school_id"].split("-")[0] for c in cases)
    require(set(offices)==set(neis.OFFICES) and max(offices.values())==2,"지역 범위")
    for kind in SERVICES:
        rows=[c["task"] for c in cases if c["task"]["service"]==kind]
        require(len(rows)==len(set(t["school_id"][:3] for t in rows))==5,"기능별 5개 지역 검사")
    return cases,saved,recorded


def replay(c, snap, recording):
    """저장된 구조화 응답을 앱의 원래 체인과 대조 규칙에 다시 넣는다."""
    task=Task(**c["task"])
    raw=snap["window"]
    ident=snap["identity"]
    tag=c["id"]+" "
    require(ident["school_id"]==raw["school"]["id"]==task.school_id and
            ident["kind"]=="중학교" and ident["school"]==raw["school"]["name"],tag+"학교 확인")
    require((raw["grade"],raw["start"],raw["end"])==(task.grade,str(task.start),str(task.end)),tag+"학년·기간")
    require(task.room in raw["declared"] and all(x["status"]=="ok" for x in raw["sources"].values()),tag+"실제 학급과 자료 수집")
    for endpoint,column in [("misTimetable","lessons"),("SchoolSchedule","events")]:
        source=raw["sources"][endpoint]
        require(len(raw[column])+source["invalid"]==source["rows"],tag+endpoint+" 행 수")
        require(all(raw["start"]<=r["day"]<=raw["end"] and r["source"]=="NEIS" for r in raw[column]),tag+"근거 기간")
    require(not task.manual_events and not task.manual_lessons and task.mode=="neis",tag+"교사 덮어쓰기")
    require(recording["input"]==digest(c["task"]),tag+"저장한 요청과 달라짐")
    checked=[]
    def backend(messages):
        data=json.loads(messages[-1]["content"].split("\n",1)[1])
        checked.append(digest(data))
        return json.dumps(recording["response"],ensure_ascii=False)
    res=services.run(task,public=raw,backend=backend)
    require(checked==[recording["context"]],tag+"모델 입력값 일치")
    require(recording["stats"]==res["stats"] and res["ai"]==recording["status"],tag+"실행결과 재현")
    require(res["ai"]=="ok",tag+"AI 결과는 교사 확인 필요")
    doc=build(task,public=raw)
    unique={(r["room"],r["day"],r["period"]) for r in raw["lessons"]}
    require(len(unique)==len(doc["lessons"]),tag+"교시 중복 제거")
    require(set(doc["classes"])==set(raw["declared"]),tag+"학급 일치")
    require(all(r["room"] in doc["classes"] for r in raw["lessons"]),tag+"학급 범위")
    return doc,res


def grade_label(e):
    return "·".join(map(str,e["grades"]))+"학년" if e["grades"] else "대상 미정"


def verified(c,d,r,m):
    """모델 산출물과 별도로 고정해 둔 기대값 및 공개 행에 대한 회귀 검사."""
    t=Task(**c["task"])
    wanted=c["expected"]
    stats=dict(r["stats"])
    blocks={b["label"]:b["items"] for b in r["sections"]}
    own=[x for x in d["lessons"] if x["room"]==t.room]
    active=sorted(set(x["day"] for x in own if not x["hold"]))
    local=[e for e in d["events"] if e["applies"]=="yes" and e["title"]!="토요휴업일"]
    others=[e for e in d["events"] if e["applies"]!="yes"]
    checked=[]
    def test(statement,label):
        require(statement,c["id"]+" "+label)
        checked.append(label)
    def subject(day,k):
        return next((x["subject"] for x in own if x["day"]=="2026-"+day and x["period"]==k),None)
    def events(day):
        return [x["title"] for x in d["events"] if x["day"]=="2026-"+day]
    if t.service=="plan":
        bars=blocks["반별 수업 후보"]
        cnt=[sum(x["subject"]==t.subject and x["room"]==room and not x["hold"] for x in d["lessons"])
             for room in d["classes"]]
        test([x["amount"] for x in bars]==cnt==wanted, "전체 반별 차시 수")
        test(stats["공통 후보"]==f"{min(wanted)}차시" and stats["반별 차이"]==f"{max(wanted)-min(wanted)}차시","공통 진도와 격차")
        test(len(m["response"]["core"])==min(t.required,min(wanted)), "공통 수업안 길이")
        if c["id"]=="P01":
            test(sum(x["subject"]=="수학" for x in d["lessons"])==50 and "학생공연관람" in events("04-16"),"수학 중복 통합 및 행사")
        if c["id"]=="P03":
            test(sum(x["held"] for x in bars)==8 and all(x["period"]==3 and x["day"]=="2026-04-24"
                 for x in d["lessons"] if x["subject"]=="영어" and x["hold"]), "고사일 영어 8교시 보류")
        if c["id"]=="P04":
            test(sum(x["title"]=="수련활동" for x in others)==3,"타 학년 수련활동 제외")
    elif t.service=="concept":
        test(subject(str(t.anchor)[5:],next((x["period"] for x in own if x["day"]==str(t.anchor)
             and x["subject"]==t.subject and not x["hold"]),0))==t.subject,"진단일 교과 시간표")
        first={}
        for x in own:
            if x["day"]>str(t.anchor) and not x["hold"] and x["subject"]==t.subject:
                first.setdefault(x["day"],x["period"])
        slots=list(sorted(first.items()))[:2]
        test([s[5:]+"/"+str(n) for s,n in slots]==wanted and [x["tag"] for x in blocks["후속 수업 후보"]]==
             [dayname(s)+f" {n}교시" for s,n in slots],"다음 두 수업일 및 교시")
        judged=sorted(m["response"]["judgements"],key=lambda j:j["number"])
        test([j["verdict"] for j in judged]==c["verdict"],"공개 답안 2건의 교육적 분류")
        test("교사용 풀이 · 배부 전 분리" in blocks and m["response"]["solution"] not in r["letter"],"학생용과 풀이 분리")
    elif t.service=="memo":
        steps={x["label"]:x["tag"] for x in blocks["학급 안내와 회수 일정"]}
        due,early,late=["2026-"+x for x in wanted]
        test(stats["대상 판독"]=="희망자" and stats["기한 후보"]==dayname(due) and t.anchor is None,"희망자 및 마감 추출")
        test([x for x in active if x<due][-2:]==[early,late],"마감 직전 학급 수업일 두 날")
        test([steps[k] for k in ("마감 후보","사전 안내 후보","취합·누락 확인 후보")]==
             [dayname(x) for x in (due,early,late)],"공식일과 내부 후보 구분")
        test(services.grounded(m["response"]["quote"],t.text),"제출 기한 입력 근거")
        if c["id"]=="M02":
            test("2026-10-05" not in active and "2026-10-02" in active,"대체공휴일 및 타 학년 여행 처리")
        if c["id"]=="M05":
            test("당일 유의" in steps and date.fromisoformat(due).weekday()==6,"일요일 마감 유지")
    elif t.service=="notice":
        rows=blocks["날짜별 대조 결과"]
        test([len(rows),sum(x["tag"]=="달력 오류" for x in rows)]==wanted,"날짜 개수와 요일 오류")
        test(all(x["tag"] in ("달력 오류","원문 확인","일부 일치") for x in rows),"미등록 행사를 오류로 단정하지 않음")
        if c["id"]=="N01":
            roles=[x["role"] for x in m["response"]["mentions"]]
            test(roles=="신청 신청 발표 제출 제출 행사 행사 발표".split(),"신청·발표·제출·심사 구분")
            test(not any("과학토론" in x["title"] for x in d["events"]) and "학급회의" in events("04-21"),"일정 미등록 및 다른 행사")
        if c["id"]=="N02":
            test(subject("04-22",1)=="수학" and subject("04-22",2)=="국어" and
                 all(s in rows[0]["body"] for s in ["1교시 · 수학","2교시 · 국어"]), "촬영 시간의 두 과목")
        if c["id"]=="N03":
            test("달력상 화요일" in rows[2]["body"] and "달력상 수요일" in rows[3]["body"] and
                 "달력 오류" not in [x["tag"] for x in rows[:2]],"요일 혼재 위치")
            test(subject("11-04",5)=="체육" and subject("11-04",6)=="수학" and
                 all(e["grades"]==[3] for e in others) and len(others)==3,"체험 교시 및 3학년 시험 분리")
        if c["id"]=="N04":
            test(all("2차고사(2,3학년)" in events(f"11-{n}") for n in range(24,28))
                 and all(not events(f"12-0{n}") for n in (1,2,3)), "고사 기간과 성적 확인 기간")
            test(subject("11-24",2)=="과학" and subject("11-27",3)=="영어"
                 and len([x for x in own if "11-24"<=x["day"][5:]<="11-27" and x["hold"]])==12, "고사 과목 및 12교시 보류")
        if c["id"]=="N05":
            test(len(others)==3 and all(x["grades"]==[1,2] for x in others) and not local,
                 "3학년에게 1·2학년 기말고사 적용 제외")
            test(all(sum(x["day"][-2:]==k for x in own)==5 for k in ["17","18"]),"양일 각 5개 교시")
    else:
        held=sum(bool(x["hold"]) and date.fromisoformat(x["day"]).weekday()<5 for x in own)
        test([len(active),len(others),held]==wanted,"시간표 확인일·제외 일정·평일 보류")
        test(all(dayname(x["day"]) in r["letter"] and x["title"] in r["letter"] for x in local),
             "학년 행사와 날짜 포함")
        test(all(x["title"] not in r["letter"] for x in others),"다른 학년 일정 미삽입")
        test(all(x["subject"] in r["letter"] for x in own if not x["hold"]),"확인 교과 수록")
        if c["id"]=="W05":
            test(sum(x["subject"]=="동백올림픽" for x in own)==11 and len(local)==2,"행사 2일과 11교시 교차 대조")
    return checked


def run_all(filter_id=None):
    cases,saved,models=load()
    for c in cases:
        k=c["id"]
        if filter_id and k!=filter_id:
            continue
        d,r=replay(c,saved[k],models[k])
        checks=verified(c,d,r,models[k])
        yield c,d,r,models[k],checks


def compare_live(cached,task):
    """NEIS를 다시 호출해 수집 당시와 비교한다. 저장된 내용을 덮어쓰지 않는다."""
    of,code=task.school_id.split("-")
    names=neis.fetch("schoolInfo", ATPT_OFCDC_SC_CODE=of,SD_SCHUL_CODE=code,SCHUL_KND_SC_NM="중학교")
    require(len(names)==1 and names[0]["SCHUL_NM"].strip()==cached["school"]["name"],"학교명 확인 필요")
    new=neis.window(task.school_id,task.grade,task.start,task.end,fresh=True)
    require(all(z["status"] in ("empty","ok") for z in new["sources"].values()),"NEIS 조회 오류")
    diff=[k for k in ["lessons","events","declared"] if Counter(map(digest,new[k]))!=Counter(map(digest,cached[k]))]
    for key,meta in new["sources"].items():
        if meta["rows"]!=cached["sources"][key]["rows"] or meta["invalid"]!=cached["sources"][key]["invalid"]:
            diff.append(key)
    return diff


def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case",help="P01, R02, M03, N04, W05 등 한 사례만 선택",dest="case_id")
    parser.add_argument("--live",action="store_true",help="나이스만 재조회하여 저장 자료와 비교")
    parser.add_argument("--new-ai",action="store_true",help="한 사례만 저장된 나이스 자료로 AI 재호출. 요금이 발생할 수 있음")
    parser.add_argument("--show",action="store_true",help="저장해 둔 실행 결과도 표시")
    args=parser.parse_args()
    if args.new_ai and (not args.case_id or args.live):
        parser.error("--new-ai는 --case와 함께 사용하고 --live와 따로 실행하세요.")
    saved=load()[1]
    if args.case_id and args.case_id not in saved:
        parser.error("존재하지 않는 사례 코드")
    count=checks=changes=0
    for c,d,r,m,checked in run_all(args.case_id):
        k=c["id"]
        count+=1
        checks+=len(checked)
        print(k,d["school"]["region"],d["school"]["name"],r["stats"],"검사",len(checked),"통과")
        if args.show:
            print(r["plain"])
        if args.live:
            diff=compare_live(saved[k]["window"],Task(**c["task"]))
            changes+=bool(diff)
            print("  실시간 대조",diff or "일치")
        if args.new_ai:
            new=services.run(Task(**c["task"]),public=saved[k]["window"])
            print("신규 실행",new["ai"],new["plain"],sep="\n")
            require(new["ai"]=="ok","새 AI 응답 확인 필요")
    print("저장본 검증 완료",count,"건 / 기능별 세부 검사",checks,"개")
    if changes:
        raise SystemExit(f"나이스 자료가 달라진 사례 {changes}건. 저장본은 그대로 보존했습니다.")


if __name__=="__main__":
    cli()
