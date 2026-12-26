"""검증을 통과한 공개 근거로 웹 보고서와 앱 재현용 입력을 만든다."""
from __future__ import annotations

import argparse
import json
from html import escape as h
import re

from verify import ROOT, SNAPSHOT, SOURCE, read, verify

WEB = ROOT.parent / "web"


def link(url, label):
    return f'<a href="{h(url)}" target="_blank" rel="noopener noreferrer">{h(label)}</a>'


def readout(rule, result):
    ymd = rule["day"]
    title = f"{int(ymd[4:6])}/{int(ymd[-2:])} "
    kind = rule["kind"]
    if kind == "meal":
        title += {"1": "조식", "2": "중식", "3": "석식"}[rule["meal"]]
        field, name = "DDISH_NM", "mealServiceDietInfo"
    elif kind == "lesson":
        title += f'{rule["grade"]}학년 {rule["room"]}반 {rule["period"]}교시'
        field, name = "ITRT_CNTNT", "misTimetable"
    else:
        title += "학사일정"
        field, name = "EVENT_NM", "SchoolSchedule"
    values = []
    for r in result["rows"]:
        value = re.sub(r"\s*<br\s*/?>\s*", " · ", r[field], flags=re.I)
        values.append(h(value))
    raw = " / ".join(values) or "INFO-200 · 해당 조건으로 조회된 행이 없습니다."
    return (f'<div class="call"><div>{link(result["url"], title+" ↗")}<small>{name}</small></div>'
            f'<div>{raw}</div></div>')


def article(case, doc, snap):
    tag = case["id"]
    refs = " ".join(link(doc["documents"][key]["url"], title) for title, key in case["sources"])
    details = "".join(readout(rule, snap["data"][f"{tag}-{index}"])
                      for index, rule in enumerate(case["checks"], 1))
    api_refs = []
    for index, rule in enumerate(case["checks"], 1):
        day = rule["day"]
        prefix = {"meal": "식단", "school": "학사", "lesson": rule.get("grade", "")+"-"+rule.get("room", "")+" "+rule.get("period", "")+"교시"}
        stamp = "" if rule["kind"] == "lesson" else f" {int(day[4:6])}/{int(day[6:])}"
        api_refs.append(link(snap["data"][f"{tag}-{index}"]["url"], prefix[rule["kind"]]+stamp))
    label = {"correction":"학교 정정", "related":"학교 정정", "supplement":"학교 정정", "change":"학교 변경", "counter":"학교 정정"}[case["group"]]
    return f"""<article id="{tag}" class="{case['group']}">
<div class="toprow"><span><span class="id">{tag}</span>{h(case['region'])} · {h(case['name'])}</span>
<span>{h(case['date'])}</span></div>
<h3>{h(case['title'])}</h3><p class="where">{h(case['where'])}</p>
<div class="cols">
<div><b>최초 안내　{case['published'][5:].replace('-', '/')}</b><p>{h(case['prior'])}</p></div>
<div><b>나이스 공개 자료</b><p>{h(case['neis'])}</p></div>
<div><b>{label}　{case['corrected'][5:].replace('-', '/')}</b><p>{h(case['replacement'])}</p></div></div>
<p class="review"><b>판단 근거</b> <span>{h(case['inference'])}</span></p>
<div class="tools"><div class="refs">{refs}</div>
<a class="go" href="/?level=middle&amp;case={tag}" target="_blank" rel="noopener">앱에서 다시 점검 →</a></div>
<div class="print-links">나이스　{"　".join(api_refs)}</div>
<details><summary>나이스 조회 결과와 원본 링크 {len(case["checks"])}건</summary>
<p class="small">학교 코드 {h(case['school_id'])} · 아래 날짜를 누르면 키 없이 현재 응답을 열 수 있습니다. 저장한 내용과 다를 수 있습니다.</p>{details}</details></article>"""


def render():
    doc, snap = read(SOURCE), read(SNAPSHOT)
    n = verify(doc, snap)
    cases = doc["cases"]
    date = snap["fetched"][:16].replace("T", " ")
    files = sum("sha256" in item for item in doc["documents"].values())
    styles = (ROOT / "style.css").read_text(encoding="utf-8")
    groups = [
        ("correction", "학교별 정정 내역", "학교 5곳에서 한 건씩 선정"),
        ("related", "같은 통신문에서 확인한 추가 항목", "대표 사례 수에서 제외"),
        ("supplement", "급식 안내장의 입력 오류", "가정통신문과 별도로 공개된 자료"),
        ("change", "시간표가 나중에 바뀐 경우", "최초 입력 오류로 볼 수 없는 사례"),
        ("counter", "나이스와 최초 문서가 일치한 경우", "누락될 수 있는 정정 사례"),
    ]
    sections, nav = [], []
    for group, head, note in groups:
        selected = [case for case in cases if case["group"] == group]
        if group == "correction":
            if len({item["school_id"] for item in selected}) != 5 or len(selected) != 5:
                raise ValueError("대표 사례가 서로 다른 5개 학교인지 확인하세요.")
            for case in selected:
                nav.append(f'<a href="#{case["id"]}">{case["id"][1:]}　{h(case["name"])}</a>')
        else:
            nav.append(f'<a href="#{selected[0]["id"]}">{h({"change":"시간표 변경","related":"추가 정정","supplement":"별도 급식 안내","counter":"반례"}[group])}</a>')
        sections.append(f'<div class="heading"><h2>{head}</h2><span>{note}</span></div>')
        sections.extend(article(case, doc, snap) for case in selected)
    page = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>가정통신문 원문 대조 · 다음 교시</title>
<link rel="icon" href="mark.svg"><style>{styles}</style></head>
<body id="top"><header><a class="brand" href="/?level=middle"><img alt="" src="mark.svg">다음 교시</a>
<button onclick="window.print()">검증 자료 인쇄</button></header>
<main><section class="intro"><p class="over">다음 교시　/　가정통신문 점검　/　중학교 공개 자료</p>
<h1>날짜가 맞아도 급식 안내가 다를 수 있어요</h1>
<p>경기·대전·경남의 중학교 5곳에서 가정통신문 원본과 나이스 자료를 대조하고 학교가 직접 공개한 정정 내용을 확인했습니다. 실제 시간표 변경과 나이스에 정정이 반영되지 않은 사례도 따로 정리했습니다.</p>
<nav aria-label="사례 바로가기">{"".join(nav)}</nav></section>
<div class="guide"><b>나이스는 확인할 지점을 찾는 데 사용합니다.</b>
<p>조회 결과가 0건이어도 미급식으로 단정할 수 없습니다. 식단이 있더라도 학교가 나중에 바꿨을 수 있습니다.
아래는 {date} 한국 시각에 대조한 기록입니다. 첫 배포 당시의 API 응답이나 실제 배식까지 확인한 자료는 아닙니다.</p></div>
{"".join(sections)}
</main><footer><b>검증 방법과 한계</b>
<p>원문을 직접 읽고 학교 코드와 날짜를 맞췄습니다. 학교 공지로도 확인할 수 있는 사례로, 나이스만을 사용해야 발견할 수 있다는 뜻은 아닙니다. 급식은 끼니 코드, 시간표는 학년·반·교시까지 비교했습니다. {files}개 첨부 파일의 SHA-256과 나이스의 {n}개 조회 조건을 따로 보관합니다. 표시한 음식명은 검색을 위한 표기이며 급식 성분 판정에 사용할 수 없습니다.</p>
<p>각 카드에서 최초 게시물과 정정 공지를 확인할 수 있습니다. 학교 사이트에서 파일 링크가 바로 열리지 않으면 게시물의 첨부파일을 사용하세요. 확인된 학교 사례를 모았으므로 전국 오류율이나 특정 학교의 신뢰도를 추정할 수 없습니다.</p>
<p class="app-help">앱에는 원문에서 대조할 항목만 요약해 넣습니다. 급식은 학교 단위 자료이므로 앱에서 선택한 학년과 1반은 화면 조회용입니다. 교사명과 연락처는 옮기지 않았습니다. 재점검은 나이스 키가 있을 때만 실행하며 GPT를 자동 호출하지 않습니다.</p>
<p class="nav-end"><a href="#top">맨 위로 ↑</a>　<a href="/">학교급 선택</a></p></footer>
<script>if(location.protocol==="file:")document.querySelectorAll('.go,header a,footer a[href="/"]').forEach(a=>a.style.display='none');</script>
</body></html>"""
    tasks = {c["id"]: {**c["preset"], "school_id": c["school_id"]} for c in cases}
    return {"notice-checks.html": page, "notice-presets.json": json.dumps(tasks, ensure_ascii=False, indent=2)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    for name, text in render().items():
        path = WEB / name
        if opts.write:
            path.write_text(text, encoding="utf-8")
        elif text != path.read_text(encoding="utf-8"):
            raise SystemExit(f"저장본과 재현 결과 불일치 · {name}")
    print("통신문 대조표와 앱 입력 9건 확인")
