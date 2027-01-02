"""Manually check the public AI review screens in a clean Chrome session.

Requires Google Chrome and playwright==1.66.1. Never submit an AI request.
This is separate from the scheduled NEIS check.
"""
import sys

from playwright.sync_api import sync_playwright

URL = "https://next-period-teacher.streamlit.app/?level=middle&page=plan"
MENUS = ("plan", "worksheet", "exam", "memo", "notice", "week")


def check():
    stage = "start"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            try:
                page = browser.new_page(locale="ko-KR", timezone_id="Asia/Seoul",
                                        viewport={"width": 1440, "height": 1024})
                page.set_default_timeout(12000)
                stage = "load"
                page.goto(URL, wait_until="domcontentloaded", timeout=45000)
                ui = page.frame_locator('iframe[title="streamlitApp"]').frame_locator('iframe[title$="next_period"]')
                ui.locator("#out .stats").wait_for(timeout=120000)
                for menu in MENUS:
                    stage = menu + "-menu"
                    nav = ui.locator(f'#services [data-page="{menu}"]')
                    if menu != "plan":
                        nav.click()
                    if nav.get_attribute("aria-current") != "page":
                        raise ValueError
                    stage = menu + "-availability"
                    run = ui.locator("#aiRun")
                    if not run.is_visible() or not run.is_enabled():
                        raise ValueError
                    stage = menu + "-review"
                    run.click()
                    ui.locator("#modal #confirmAI").wait_for()
                    # Leave via the explicit cancel control. No clicks on confirmation.
                    ui.locator("#modal #noAI").click()
                    ui.locator("#modal").wait_for(state="hidden")
                    print("PASS |", menu, "review")
            finally:
                browser.close()
    except Exception:
        print("FAIL |", stage)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(check())
