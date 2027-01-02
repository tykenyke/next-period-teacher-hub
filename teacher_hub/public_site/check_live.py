"""Compare all published NEIS fields on the deployed site with direct API calls.

No archive or cached school data can satisfy this check. Only test counts are saved.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import neis
from public_site.neis_link import FIELDS

HOST="https://next-period-teacher-hub.deep-spool-1861.chatgpt.site"
SCHOOLS="""B10-7132117 C10-7171010 D10-7240054 E10-7351009 F10-7402281 G10-7430031
H10-7491219 I10-9300227 J10-7531270 K10-7832045 M10-8011010 N10-8140036
P10-8362058 Q10-8632003 R10-8750627 S10-9131005 T10-9296185 B10-7010958""".split()


def canonical(rows):
    return Counter(json.dumps({k:v for k,v in r.items() if k in FIELDS},sort_keys=True) for r in rows)


def compare(name,params):
    direct=neis.fetch(name,**params)
    rows=[]
    routes=[]
    for page in range(1,max(1,(len(direct)+999)//1000)+1):
        url=HOST+"/api/neis/"+name+"?"+urlencode({**params,"page":page})
        with urlopen(url,timeout=27) as response:
            if response.headers.get("X-NEIS-Source")!="live" or not response.headers.get("X-NEIS-Fetched"):
                raise ValueError("Unverified source")
            if "no-store" not in response.headers.get("Cache-Control",""):
                raise ValueError("Unexpected cache")
            routes.append("link" if response.headers.get("Server-Timing","").startswith("link;") else "direct")
            data=json.load(response)
        if data["total"]!=len(direct):
            raise ValueError("Row count mismatch")
        rows.extend(data["rows"])
    if canonical(rows)!=canonical(direct):
        raise ValueError("Values differ")
    return len(rows),routes


def inspect(school_id,level,grade,first,last):
    school=neis.checked_school(level,school_id,grade)
    base=dict(ATPT_OFCDC_SC_CODE=school["office"],SD_SCHUL_CODE=school["code"])
    work=[("classInfo",dict(base,AY=neis.academic(first),GRADE=str(grade)))]
    cursor=first
    while cursor<=last:
        end=min(cursor+timedelta(days=30),last)
        for api,prefix in [("SchoolSchedule","AA"),(neis.TIMETABLE[level],"TI"),("mealServiceDietInfo","MLSV")]:
            params={**base,prefix+"_FROM_YMD":cursor.strftime("%Y%m%d"),prefix+"_TO_YMD":end.strftime("%Y%m%d")}
            if prefix=="TI":
                params["GRADE"]=str(grade)
            work.append((api,params))
        cursor=end+timedelta(days=1)
    counts,routes=Counter(),Counter()
    started=time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        results=[pool.submit(compare,*w) for w in work]
        for (api,_),res in zip(work,results):
            total,via=res.result()
            counts[api]+=total
            routes.update(via)
    return dict(id=school_id,school=school["name"],region=school["region"],level=level,grade=grade,
                start=first.isoformat(),end=last.isoformat(),matched=dict(counts),pages=dict(routes),
                elapsed_seconds=round(time.monotonic()-started,2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path)
    parser.add_argument("--extended",action="store_true")
    args=parser.parse_args()
    cases=[(sid,("elementary","middle","high")[i%3],6 if i%3==0 else 2,
            date(2026,11,9),date(2026,11,15)) for i,sid in enumerate(SCHOOLS)]
    if args.extended:
        cases.append((SCHOOLS[0],"elementary",6,date(2026,12,1),date(2027,1,15)))
    report={"host":HOST,"started":neis.now(),"checks":[]}
    failures=[]
    for case in cases:
        try:
            record=inspect(*case)
            report["checks"].append(record)
            print(record["school"],*record["matched"].values(),record["pages"],flush=True)
        except Exception as exc:
            failures.append((case[0],type(exc).__name__))
            print("FAILED",case[0],type(exc).__name__,flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} checks failed")
    report["finished"]=neis.now()
    if args.report:
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(len(cases),"comparisons verified")
