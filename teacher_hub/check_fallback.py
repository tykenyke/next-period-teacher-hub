"""전국 색인 각 코드에 대해 NEIS 자료가 아예 없을 때의 입력 경로를 모의 검증한다."""
from collections import Counter
from datetime import date
import json
from unittest.mock import patch

import neis
from school import Task, SERVICES
from services import run


def blank(school,grade,start,end,level="middle"):
    return dict(level=level,school=school,grade=grade,start=start.isoformat(),end=end.isoformat(),
        mode="neis",classes=[],declared=[],events=[],lessons=[],fetched=neis.now(),
        sources={api:{"status":"empty","rows":0,"invalid":0,"loaded":""} for api in neis.sources_for(level)})


def check_level(level):
    records=neis.registry(level)["schools"]
    assert len(neis.school_index(level))==len(records)>0
    neis._CACHE.clear()
    totals=Counter()
    with patch.object(neis,"_window",side_effect=blank):
        for i,sch in enumerate(records):
            grade=1+i%neis.MAX_GRADE[level]
            room=("1","나","하늘")[i%3]
            tasks = dict(plan={}, concept={"topic":"근거를 말하세요.","text":"잘 모르겠어요."},
                         memo={"text":"자료 회수 2026.4.21.","anchor":date(2026,4,21)},
                         notice={"text":"진로체험은 2026.4.16.(수)에 합니다."},week={"text":"가상 전달사항"})
            base=dict(level=level,grade=grade,room=room,mode="neis",school_id=sch["id"],
                      manual_lessons=f"월 | {room} | 3 | 수학\n수 | {room} | 2 | 수학",
                      manual_events=f"2026-04-16 | 진로체험 | {grade}")
            out={s:run(Task(service=s,**opts,**base)) for s,opts in tasks.items()}
            assert all(sch["id"] in r["source"] and "교사 보완" in r["source"] for r in out.values())
            assert out["plan"]["stats"][1][1]=="4차시"
            assert "4/15(수) 2교시" in out["concept"]["plain"]
            assert "4/20(월)" in out["memo"]["plain"]
            assert "목요일" in out["notice"]["plain"]
            assert "진로체험" in out["week"]["letter"] and "수학" in out["week"]["letter"]
            totals[grade]+=1
    report=dict(level=level,checked=neis.now(),scope="학교별 학년 하나, 모의 빈 응답과 교사 입력. 실제 전국 API 커버리지와 별개.",
                selected=len(records),grade_cases=dict(totals),services=list(SERVICES),passed=len(records)*len(SERVICES))
    print(report)
    filename = "elementary_fallback.json" if level=="elementary" else "fallback.json"
    (neis.ROOT/"data"/filename).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    for level in neis.LEVELS:
        check_level(level)
