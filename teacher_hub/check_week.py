"""동일 학교·2학년의 이번 주와 다음 주 자료 등록 여부를 비교한다. 실행일에 따라 달라진다."""
from datetime import datetime,timedelta
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import time
import neis
from sample_neis import load


def compare():
    now=datetime.now(neis.KST)
    monday=now.date()-timedelta(days=now.weekday())
    next_monday=monday+timedelta(days=7)
    def probe(id_):
        office,code=id_.split("-")
        query={"ATPT_OFCDC_SC_CODE":office,"SD_SCHUL_CODE":code}
        data={"school":id_}
        for label,start in (("current",monday),("next",next_monday)):
            end=start+timedelta(days=4)
            timetable,status=neis._call("misTimetable",dict(query,GRADE="2",
                TI_FROM_YMD=start.strftime("%Y%m%d"), TI_TO_YMD=end.strftime("%Y%m%d")))
            data[label]=dict(status=status,rows=len(timetable),
                             days=len({r["ALL_TI_YMD"] for r in timetable}),
                             math=any(r.get("ITRT_CNTNT")=="수학" for r in timetable))
            time.sleep(.25)
        ev,status=neis._call("SchoolSchedule",dict(query,AA_FROM_YMD=next_monday.strftime("%Y%m%d"),
                                                    AA_TO_YMD=(next_monday+timedelta(days=4)).strftime("%Y%m%d")))
        data["events"]=dict(status=status,rows=len(ev))
        time.sleep(.25)
        return data
    sample=load()
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=[]
        for r in pool.map(probe,[d["school"]["id"] for d in sample["docs"]]):
            rows.append(r)
            if len(rows)%10==0:
                print(len(rows),"학교 조회",flush=True)
    summary=dict(checked=neis.now(),week=monday.isoformat(),next_week=next_monday.isoformat(),
                 current_math=sum(r["current"]["math"] for r in rows),next_math=sum(r["next"]["math"] for r in rows),
                 **{k:dict(Counter(r[k]["status"] for r in rows)) for k in ("current","next","events")})
    print(summary)
    (neis.ROOT/"data"/"next_week.json").write_text(json.dumps({**summary,"items":rows},indent=2,ensure_ascii=False),encoding="utf8")


if __name__=="__main__":
    if not neis.config()["NEIS_API_KEY"]:
        raise SystemExit("나이스 키가 필요합니다.")
    compare()
