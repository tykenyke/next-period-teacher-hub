"""One anonymous, read-only regression check of the deployed Streamlit app.

Requires Google Chrome and playwright==1.66.1. No local Streamlit server,
teacher account or NEIS credentials are used. A sleeping app is reported
as unavailable without pressing the wake button.
"""
from datetime import datetime, timezone
import re
import sys

from playwright.sync_api import Error, TimeoutError, sync_playwright


START, END = "2026-12-01", "2027-01-15"
URL = ("https://next-period-teacher.streamlit.app/?level=elementary&page=plan"
       f"&school=B10-7132117&grade=6&room=3&from={START}&to={END}")
FIELDS = ("학급", "학사일정", "시간표", "급식")


class CheckFailed(Exception):
    """Only fixed diagnostic labels and validated numeric counts may be printed."""


def require(ok, message):
    if not ok:
        raise CheckFailed(message)


def read_counts(status):
    counts = {}
    for label in FIELDS:
        match = re.search(rf"(?:^|[·\n])\s*{label}\s+(미등록|[0-9,]+건)", status)
        require(match, f"{label} 조회 오류 또는 상태 누락")
        value = match[1]
        counts[label] = None if value == "미등록" else int(value[:-1].replace(",", ""))
    for label in ("학급", "시간표"):
        require(counts[label] is not None, f"{label} 미등록으로 수업 비교 불가")
        require(counts[label] > 0, f"{label} 유효 자료 0건")
    return counts


def compare(ui):
    require(ui.locator("#subject").input_value() == "수학", "교과 선택 불일치")
    require("6학년 수학" in ui.locator("#out .result-title").inner_text(), "수학 결과 제목 불일치")
    stats = ui.locator("#out .stats b").all_inner_texts()
    bars = ui.locator("#out .bar summary > span:last-of-type").all_inner_texts()
    require(all(re.fullmatch(r"\d+차시|미확인", value) for value in bars), "반별 시수 형식 오류")
    known = [int(value[:-2]) for value in bars if value != "미확인"]
    require(len(known) >= 2, "수학 비교 가능 학급 2개 미만")
    expected = [f"{len(known)}/{len(bars)}반", f"{min(known)}차시", f"{max(known)-min(known)}차시"]
    require(stats == expected, "반별 시수와 비교 통계 불일치")
    return f"수학 비교 {expected[0]}, 공통 후보 {expected[1]}, 차이 {expected[2]}"


def inspect(page):
    started = datetime.now(timezone.utc)
    response = page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    require(response and response.ok, "공개 앱 HTTP 응답 실패")
    ui = page.frame_locator('iframe[title="streamlitApp"]').frame_locator('iframe[title$="next_period"]')
    try:
        ui.locator("#alert:visible, #welcomeStatus.failed:visible").first.wait_for(timeout=120000)
    except TimeoutError:
        if page.get_by_text(re.compile("gone to sleep|get this app back up", re.I)).first.is_visible():
            raise CheckFailed("공개 앱 휴면 상태") from None
        raise CheckFailed("공개 앱 업무 화면 로딩 시간 초과") from None
    require(not ui.locator("#welcomeStatus.failed").is_visible(), "학교 자료 준비 실패")
    require(ui.locator("#schoolLabel").inner_text() == "서울인헌초등학교", "학교 불일치")
    require(ui.locator("#classLabel").inner_text() == "6학년 3반", "학년 또는 반 불일치")
    dates = f"{START} – {END}".replace("-", ".")
    require(ui.locator("#dateLabel").inner_text() == dates, "조회 기간 불일치")
    alert = ui.locator("#alert").inner_text()
    counts = read_counts(alert)
    require("보조 경로" not in alert and ui.locator("#alert.neis-ok").is_visible(), "조회 경로 또는 학급 오류")
    source = ui.locator("#sourceLabel")
    require(source.inner_text().startswith("NEIS 조회 "), "실제 나이스 자료 확인 실패")
    try:
        fetched = datetime.fromisoformat((source.get_attribute("title") or "").split(" ")[0])
        require(fetched.tzinfo is not None and started.timestamp() - 60 <= fetched.timestamp()
                <= datetime.now(timezone.utc).timestamp() + 60, "조회 시각이 현재 요청과 다름")
    except ValueError:
        raise CheckFailed("조회 시각 표시 오류") from None
    ui.locator("#out .stats").wait_for(timeout=30000)
    comparison = compare(ui)
    summary = ", ".join(f"{field} {count if count is not None else '미등록'}" for field, count in counts.items())
    return f"서울인헌초 6학년 3반 {START}~{END} | {fetched.isoformat()} | {summary} | {comparison}"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    stage = "Chrome 실행"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            try:
                page = browser.new_page(locale="ko-KR", timezone_id="Asia/Seoul")
                page.set_default_timeout(5000)
                stage = "공개 앱 조회"
                result = inspect(page)
            finally:
                browser.close()
    except CheckFailed as exc:
        print(f"FAIL | {exc}")
        return 1
    except TimeoutError:
        print(f"FAIL | {stage} 시간 초과")
        return 1
    except Error:
        print(f"FAIL | {stage} 브라우저 오류")
        return 1
    except Exception:
        print(f"FAIL | {stage} 검사 오류")
        return 1
    print("PASS |", result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
