"""날짜·학교·끼니·학급별 나이스 응답을 검증한다. 키 없이 실행할 수 있다."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
SOURCE = ROOT / "evidence.json"
SNAPSHOT = ROOT / "responses.json"
NAMES = {"meal": "mealServiceDietInfo", "school": "SchoolSchedule", "lesson": "misTimetable"}
DAY = {"meal": "MLSV_YMD", "school": "AA_YMD", "lesson": "ALL_TI_YMD"}
FIELDS = {"meal": ["MMEAL_SC_CODE", "MMEAL_SC_NM", "DDISH_NM", "CAL_INFO"],
          "school": ["EVENT_NM", "ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN"],
          "lesson": ["GRADE", "CLASS_NM", "PERIO", "ITRT_CNTNT"]}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(cond, reason):
    if not cond:
        raise ValueError(reason)


def query(case, rule):
    office, code = case["school_id"].split("-")
    kind = rule["kind"]
    args = dict(ATPT_OFCDC_SC_CODE=office, SD_SCHUL_CODE=code)
    args[DAY[kind]] = rule["day"]
    if kind == "meal":
        args["MMEAL_SC_CODE"] = rule["meal"]
    if kind == "lesson":
        args.update(GRADE=rule["grade"], CLASS_NM=rule["room"], PERIO=rule["period"])
    endpoint = NAMES[kind]
    url = f"https://open.neis.go.kr/hub/{endpoint}?" + urlencode({"Type": "json", **args})
    return url, args


def download(url, ref=None):
    require(url.startswith("https://"), "HTTPS 공개 주소만 사용합니다.")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36"}
    if ref:
        headers["Referer"] = ref
    for attempt in range(2):
        try:
            with urlopen(Request(url, headers=headers), timeout=15) as f:
                body = f.read(16_000_001)
                require(len(body) <= 16_000_000, "파일 크기를 확인하세요.")
                return body
        except OSError:
            if attempt:
                raise
            time.sleep(1)


def collect(case, rule):
    url, params = query(case, rule)
    kind = rule["kind"]
    payload = json.loads(download(url))
    if "RESULT" in payload:
        code = payload["RESULT"]["CODE"]
        require(code == "INFO-200", f"API 오류 {code}")
        raw = []
    else:
        block = payload[NAMES[kind]]
        head = next(s["head"] for s in block if "head" in s)
        code = next(s["RESULT"]["CODE"] for s in head if "RESULT" in s)
        raw = next(s["row"] for s in block if "row" in s)
        require(code == "INFO-000" and raw, "응답 상태 또는 행 수 확인 필요")
    keys = [*params, "SCHUL_NM", *FIELDS[kind], "LOAD_DTM"]
    return dict(url=url, code=code, rows=[{k:r.get(k) for k in keys} for r in raw])


def check(case, rule, result):
    url, params = query(case, rule)
    require(result["url"] == url, "조회 URL이 다릅니다.")
    rows = result["rows"]
    if rule.get("empty"):
        require(not rows and result["code"] == "INFO-200", "현재 등록 내역을 재검토하세요.")
        return
    require(rows and result["code"] == "INFO-000", "등록된 기록을 확인할 수 없습니다.")
    for r in rows:
        require(all(str(r[k]) == v for k, v in params.items()), "학교, 날짜, 끼니 또는 교시 식별자가 다릅니다.")
        require(str(r["SCHUL_NM"]).strip() == case["name"], "학교명이 다릅니다.")
    field = {"meal": "DDISH_NM", "lesson": "ITRT_CNTNT", "school": "EVENT_NM"}[rule["kind"]]
    values = [re.sub(r"\s+", "", str(r[field] or "")) for r in rows]
    require(all(values), "대조할 값이 비어 있습니다.")
    for token in rule["includes"]:
        require(any(token in s for s in values), f"기대 표기 미확인 · {token}")
    for token in rule.get("excludes", []):
        require(all(token not in s for s in values), f"재확인 필요 · {token}")
    if rule["kind"] == "lesson":
        require(len(rows) == 1 and values[0] == rule["includes"][0], "과목명 재확인 필요")


def requests(doc):
    for case in doc["cases"]:
        for i, constraint in enumerate(case["checks"], 1):
            yield f'{case["id"]}-{i}', case, constraint


def verify(doc, snapshot):
    ids = set()
    for case in doc["cases"]:
        tag = case["id"]
        require(tag not in ids and case["checks"], "중복 사례 또는 대조 조건 누락")
        ids.add(tag)
        require(case["sources"] and all(s[1] in doc["documents"] for s in case["sources"]), "학교 근거 누락")
    expected = set()
    for key, case, rule in requests(doc):
        expected.add(key)
        try:
            check(case, rule, snapshot["data"][key])
        except (KeyError, ValueError) as ex:
            raise ValueError(f"{key} · {case['name']} · {ex}") from ex
    require(set(snapshot["data"]) == expected, "검증 항목 수 불일치")
    return len(expected)


def fetch_all(doc):
    def get(q):
        key, case, rule = q
        try:
            return key, collect(case, rule)
        except Exception as exc:
            raise RuntimeError(f"{key} {case['name']} 조회를 완료하지 못했습니다. {type(exc).__name__}") from exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = dict(pool.map(get, requests(doc)))
    return {"fetched": datetime.now(KST).isoformat(timespec="seconds"), "data": values}


def originals(doc):
    # 조회수와 화면 구성이 수시로 바뀌는 게시판 HTML은 파일 해시 검사에서 제외한다.
    count = 0
    for name, src in doc["documents"].items():
        if "sha256" not in src:
            continue
        data = download(src["url"], src.get("ref"))
        require(hashlib.sha256(data).hexdigest() == src["sha256"], f"{name} 첨부 원문 변경 또는 접근 제한")
        count += 1
        time.sleep(.5)
    print(f"학교 첨부 원본 {count}개 파일 지문 일치")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="공개 API로 재검증하며 기존 기록은 보존")
    parser.add_argument("--files", action="store_true", help="학교 첨부 파일 원문을 재조회해 SHA-256 비교")
    parser.add_argument("--capture", type=Path, help="새 검증 내역을 지정한 새 파일에만 저장")
    opts = parser.parse_args()
    doc = read(SOURCE)
    live = opts.live or opts.capture is not None
    snapshot = fetch_all(doc) if live else read(SNAPSHOT)
    n = verify(doc, snapshot)
    print("나이스", "실시간" if live else "저장본", snapshot["fetched"], f"{n}개 조건 통과")
    if opts.files:
        originals(doc)
    if opts.capture:
        with opts.capture.open("x", encoding="utf-8") as out:
            json.dump(snapshot, out, ensure_ascii=False, indent=2)
            out.write("\n")


if __name__ == "__main__":
    main()
