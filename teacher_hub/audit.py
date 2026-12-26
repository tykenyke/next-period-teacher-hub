"""고정한 85교 원자료에서 계산한다. 전국 등록률이나 수업 손실로 해석하지 않는다."""
from collections import Counter
from datetime import date
import json

import neis
from sample_neis import load, select, ROOT
from school import Form, Task, build, CLOSED
from services import counts, days_for, run


def inspect(public):
    doc = build(Form(mode="neis",school_id=public["school"]["id"]), public=public)
    rows = counts(doc,"수학",set(doc["declared"]))
    known = [v for v in rows if v["known"]]
    sizes = [len(v["good"]) for v in known]
    raw = [len(v["good"])+len(v["held"]) for v in known]
    def diff(nums):
        return max(nums)-min(nums) if len(nums)>1 else None
    events = doc["events"]
    id_ = doc["school"]["id"]
    def run_sample(service,**extra):
        return run(Task(mode="neis",school_id=id_,room=room,service=service,**extra),public=public)
    room = min(doc["classes"],key=lambda c:(len(c),c))
    fallback = ""
    if not doc["lessons"]:
        fallback = f"2026-04-15|{room}|2|수학\n2026-04-20|{room}|4|수학\n2026-04-23|{room}|4|수학"
    v = {"manual_lessons":fallback}
    results = [
        run_sample("plan", **v),
        run_sample("concept",topic="수학 개념",text="잘 모르겠습니다.",**v),
        run_sample("memo",text="회수 기간은 2026년 4월 21일까지입니다.",anchor=date(2026,4,21),**v),
        run_sample("notice",text="2학년의 가상 행사일은 2026년 4월 16일(수)입니다.",**v),
        run_sample("week",text="가상 안내 예시",**v),
    ]
    checks = [
        results[0]["stats"][0][1].endswith("반") and len(results[0]["sections"])>0,
        results[1]["stats"][0][1]=="1개" and "재설명" in results[1]["plain"],
        results[2]["stats"][1][1]=="4/21(화)",
        results[3]["stats"][1][1]=="1건" and "목요일" in results[3]["plain"],
        "가상 안내 예시" in results[4]["letter"] and "4/20" not in results[4]["letter"],
    ]
    return dict(school=doc["school"]["name"], region=doc["school"]["region"], id=id_,
        sources={name:d["status"] for name,d in doc["sources"].items()},
        classes=len(doc["declared"]),timetable_rows=len(public["lessons"]),distinct_periods=len(doc["lessons"]),
        same_rows_merged=len(public["lessons"])-len(doc["lessons"]),events=len(events),
        saturday_rows=sum(r["subject"]=="토요휴업일" for r in doc["lessons"]),
        grade_specific=any(0<len(e["grades"])<3 for e in events),
        actual_grade_events=sum(e["applies"]=="yes" and not CLOSED.search(e["title"]) for e in events),
        rooms_with_math=len(known), math_counts=raw, math_spread=diff(raw), candidate_spread=diff(sizes),
        first_room=room,first_room_follow_up=any(x["room"]==room and x["subject"]=="수학" and not x["hold"]
            and x["day"]>"2026-04-13" for x in doc["lessons"]),
        first_room_before_due=sum(day<"2026-04-21" for day in days_for(doc,room)),
        manual_demo=bool(fallback), local_checks=checks)


def main():
    s=load()
    schools=neis.registry()["schools"]
    conditions=Counter(x["name"] for x in schools)
    rows=[inspect(doc) for doc in s["docs"]]
    ids=[row["id"] for row in rows]
    comparable=[x for x in rows if x["math_spread"] is not None]
    complete=[x for x in comparable if x["rooms_with_math"]==x["classes"]]
    assert len(ids)==len(set(ids))==85
    counts_by_api = {a:dict(Counter(x["sources"][a] for x in rows)) for a in neis.sources_for()}
    office_detail={}
    for code,office in neis.OFFICES.items():
        subset=[x for x in rows if x["region"]==office]
        assert len(subset)==5
        office_detail[office]={
            "registry":sum(x["office"]==code for x in schools),
            **{api:sum(x["sources"][api]=="ok" for x in subset) for api in neis.sources_for()}}
    report=dict(fetched=s["fetched"],seed=s["seed"],school_info_time=neis.registry()["fetched"],
                ids_match_current_snapshot=list(select())==ids,
                registry=dict(total=len(schools),kinds=dict(Counter(x["kind"] for x in schools)),
                              names_shared=sum(v>1 for v in conditions.values()),
                              records_with_shared_names=sum(v for v in conditions.values() if v>1)),
                sample_size=len(rows),api=counts_by_api,by_region=office_detail,
                comparable_math=len(comparable),math_difference=sum(x["math_spread"]>0 for x in comparable),
                complete_math=len(complete), complete_difference=sum(x["math_spread"]>0 for x in complete),
                difference_after_holds=sum(x["candidate_spread"]>0 for x in comparable),
                grade_specific=sum(x["grade_specific"] for x in rows),
                grade_2_event_schools=sum(x["actual_grade_events"]>0 for x in rows),
                first_room_follow_up=sum(x["first_room_follow_up"] for x in rows),
                first_room_two_days=sum(x["first_room_before_due"]>=2 for x in rows),
                local_cases_passed=sum(sum(x["local_checks"]) for x in rows), local_cases_total=5*len(rows),
                **{k:sum(x[k] for x in rows) for k in ("classes","timetable_rows","distinct_periods",
                                                      "same_rows_merged","saturday_rows","events","manual_demo")})
    path=ROOT/"data"/"coverage.json"
    path.write_text(json.dumps({**report,"examples":rows},indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="by_region"},ensure_ascii=False,indent=2))
    if report["local_cases_passed"]!=report["local_cases_total"]:
        raise SystemExit("검증 실패")


if __name__=="__main__":
    main()
