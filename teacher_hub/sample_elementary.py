"""초등학교 17개 교육청 고정 표본. 기본 실행은 저장본을 확인하고 --live일 때만 다시 조회한다."""
from collections import Counter
from datetime import date
import argparse
import gzip
import json
import random
import time

import neis

FILE = neis.ROOT / "data" / "elementary_sample.json.gz"
PERIODS = (("04-13", "04-24"), ("10-19", "10-30"), ("11-02", "11-13"))


def select():
    schools = neis.registry("elementary")["schools"]
    for i, office in enumerate(neis.OFFICES):
        ids = sorted(s["id"] for s in schools if s["office"] == office
                     and not any(word in s["name"] for word in ("분교", "개교예정", "(폐", "(휴")))
        for j, sid in enumerate(random.Random("elem-2026-" + office).sample(ids, 3)):
            start, end = PERIODS[j]
            yield sid, (i + j * 2) % 6 + 1, "2026-" + start, "2026-" + end


def validate(docs):
    keys = {(d["school"]["id"], d["grade"], d["start"], d["end"]) for d in docs}
    if len(docs) != 51 or len(keys) != 51 or {d["school"]["office"] for d in docs} != set(neis.OFFICES):
        raise ValueError("17개 교육청의 표본 수를 확인하세요.")
    for d in docs:
        if d["level"] != "elementary" or d["school"]["kind"] != "초등학교":
            raise ValueError("학교급 불일치")
        for api in neis.sources_for("elementary"):
            if d["sources"][api]["status"] not in ("ok", "empty"):
                raise ValueError("완료되지 않은 API 조회가 있습니다.")
        if any(not d["start"] <= row["day"] <= d["end"] for row in d["lessons"] + d["events"]):
            raise ValueError("조회 범위 밖 응답이 있습니다.")
    return {api: dict(Counter(d["sources"][api]["status"] for d in docs))
            for api in neis.sources_for("elementary")}


def collect():
    if not neis.config()["NEIS_API_KEY"]:
        raise SystemExit("NEIS_API_KEY가 필요합니다.")
    docs = []
    for sid, grade, start, end in select():
        doc = neis.window(sid, grade, date.fromisoformat(start), date.fromisoformat(end),
                          level="elementary", fresh=True)
        docs.append(doc)
        time.sleep(.35)
    return docs


def write(docs):
    validate(docs)
    tmp = FILE.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump({"fetched": max(d["fetched"] for d in docs), "docs": docs}, f,
                  ensure_ascii=False, separators=(",", ":"))
    tmp.replace(FILE)


def load():
    with gzip.open(FILE, "rt", encoding="utf-8") as f:
        return json.load(f)["docs"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="새로 조회하여 저장본과 비교")
    args = parser.parse_args()
    saved = load()
    print("저장본", validate(saved))
    if args.live:
        current = collect()
        print("실시간", validate(current))
        old = {d["school"]["id"]: d for d in saved}
        for d in current:
            prev = old.get(d["school"]["id"], {})
            if any(prev.get(col) != d[col] for col in ("lessons", "events", "classes")):
                print(d["school"]["id"], "저장본과 차이 있음")
