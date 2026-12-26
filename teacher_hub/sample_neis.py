"""17개 교육청별 5교 고정 표본을 교체 없이 조회한다. API 키는 보관하지 않는다."""
from datetime import date
import gzip
import json
import random
import time

from neis import ROOT, OFFICES, registry, window, now, config

DATA = ROOT / "data" / "sample.json.gz"
SEED = 20261219


def select():
    schools = registry()["schools"]
    for office in OFFICES:
        ids = sorted(s["id"] for s in schools if s["office"] == office and s["kind"] == "중학교")
        yield from random.Random(str(SEED) + "-" + office).sample(ids, 5)


def download():
    if not config()["NEIS_API_KEY"]:
        raise SystemExit("NEIS_API_KEY를 설정하세요.")
    docs = []
    for sid in select():
        doc = window(sid, 2, date(2026, 4, 13), date(2026, 4, 24), fresh=True)
        docs.append(doc)
        if len(docs) % 5 == 0:
            print(len(docs), doc["school"]["region"],
                  [d["sources"]["misTimetable"]["status"] for d in docs[-5:]], flush=True)
        if len(docs) >= 4 and all(all(s["status"] in ("api", "network") for s in d["sources"].values()) for d in docs[-4:]):
            raise SystemExit("연속 조회 오류. 표본을 저장하지 않았습니다.")
        time.sleep(.28)
    with gzip.open(DATA, "wt", encoding="utf-8") as f:
        json.dump(dict(fetched=now(), seed=SEED, docs=docs), f, ensure_ascii=False)


def load():
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    download()
