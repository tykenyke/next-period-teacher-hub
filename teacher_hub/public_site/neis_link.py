"""Outgoing-only live NEIS connector. No listening port, local file server or cached answers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
from pathlib import Path
import re
import time

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/api/school-link"
NEIS = "https://open.neis.go.kr/hub/"
TIMES = {"elsTimetable", "misTimetable", "hisTimetable"}
FIELDS = set("""ATPT_OFCDC_SC_CODE SD_SCHUL_CODE SCHUL_KND_SC_NM SCHUL_NM ORG_RDNMA AY SEM GRADE
CLASS_NM DDDEP_NM DGHT_CRSE_SC_NM EVENT_NM EVENT_CNTNT SBTR_DD_SC_NM AA_YMD ONE_GRADE_EVENT_YN
TW_GRADE_EVENT_YN THREE_GRADE_EVENT_YN FR_GRADE_EVENT_YN FIV_GRADE_EVENT_YN SIX_GRADE_EVENT_YN
LOAD_DTM ALL_TI_YMD ITRT_CNTNT CLRM_NM PERIO MLSV_YMD MMEAL_SC_CODE MMEAL_SC_NM DDISH_NM""".split())


def valid(name, q):
    if name not in TIMES | {"classInfo", "schoolInfo", "SchoolSchedule", "mealServiceDietInfo"}:
        return False
    if not isinstance(q, dict) or not all(isinstance(v, str) for v in q.values()):
        return False
    if q.get("pSize") != "1000" or q.get("Type") != "json" or not re.fullmatch(r"[1-9]|[1-3]\d|40", q.get("pIndex","")):
        return False
    fields = {"pIndex","pSize","Type"}
    if name == "schoolInfo":
        return (set(q)==fields | {"SCHUL_KND_SC_NM"} and int(q["pIndex"])<=10 and
                q["SCHUL_KND_SC_NM"] in {"초등학교","중학교","고등학교","방송통신중학교","방송통신고등학교"})
    fields.update(("ATPT_OFCDC_SC_CODE","SD_SCHUL_CODE"))
    if not re.fullmatch("[BCDEFGHIJKMNPQRST]10",q.get("ATPT_OFCDC_SC_CODE","")):
        return False
    if not re.fullmatch("[A-Za-z0-9]{7}",q.get("SD_SCHUL_CODE","")):
        return False
    if name in TIMES or name=="classInfo":
        fields.add("GRADE")
        if not re.fullmatch("[1-6]",q.get("GRADE","")):
            return False
    if name=="classInfo":
        return set(q)==fields | {"AY"} and bool(re.fullmatch(r"(19|20|21)\d{2}",q["AY"]))
    prefix = "TI" if name in TIMES else "AA" if name=="SchoolSchedule" else "MLSV"
    dates = [prefix+"_FROM_YMD",prefix+"_TO_YMD"]
    if set(q)!=fields.union(dates) or any(not re.fullmatch(r"(19|20|21)\d{6}",q[k]) for k in dates):
        return False
    try:
        first,last = (datetime.strptime(q[k],"%Y%m%d") for k in dates)
        return 0 <= (last-first).days < 31
    except ValueError:
        return False


def fetch_page(client, key, name, params):
    if not valid(name,params):
        return {"error":"query"}
    response = client.get(NEIS+name,params={**params,"KEY":key},timeout=4.0)
    if response.status_code==429:
        return {"error":"busy"}
    response.raise_for_status()
    doc=response.json()
    code=doc.get("RESULT",{}).get("CODE")
    if code=="INFO-200":
        return {"rows":[],"total":0}
    if code:
        return {"error":"busy" if code=="ERROR-335" else "api"}
    head=next(b["head"] for b in doc[name] if "head" in b)
    total=int(next(h["list_total_count"] for h in head if "list_total_count" in h))
    rows=next(b["row"] for b in doc[name] if "row" in b)
    if not 0 <= total <= 40000 or len(rows)!=max(0,min(1000,total-(int(params["pIndex"])-1)*1000)):
        return {"error":"partial"}
    return {"rows":[{k:v for k,v in r.items() if k in FIELDS} for r in rows],"total":total}


def serve(once=False):
    key=os.getenv("NEIS_API_KEY") or dotenv_values(ROOT/".env",interpolate=False).get("NEIS_API_KEY")
    token=os.getenv("NEIS_LINK_TOKEN") or dotenv_values(ROOT/".env.neis-link",interpolate=False).get("NEIS_LINK_TOKEN")
    if not key or not token:
        raise SystemExit("NEIS_API_KEY and NEIS_LINK_TOKEN are required")
    with httpx.Client(follow_redirects=False,trust_env=False) as client, ThreadPoolExecutor(4) as pool:
        def send(**payload):
            response=client.post(SITE,headers={"Authorization":"Bearer "+token},json=payload,timeout=25)
            if response.status_code==403:
                raise SystemExit("NEIS link authorization failed")
            response.raise_for_status()
            return response.json()

        def answer(job):
            try:
                result=fetch_page(client,key,job["name"],job["params"])
            except (httpx.HTTPError,ValueError,KeyError,StopIteration,TypeError):
                result={"error":"upstream"}
            return send(op="reply",id=job["id"],result=result).get("accepted")

        delay=1
        while True:
            try:
                jobs=send(op="poll")["jobs"]
                if jobs:
                    answered=sum(pool.map(answer,jobs))
                    print(f"Live NEIS replies: {answered}/{len(jobs)}",flush=True)
                delay=1
                if once:
                    return
            except (httpx.HTTPError,ValueError,KeyError,TypeError):
                if once:
                    raise SystemExit("NEIS link unavailable") from None
                time.sleep(delay)
                delay=min(30,delay*2)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--once",action="store_true")
    serve(parser.parse_args().once)
