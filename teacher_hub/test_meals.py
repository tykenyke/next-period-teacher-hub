"""급식 점검과 날짜 범위, 자료 없음, 호출 실패를 오프라인으로 구분한다."""
import unittest
from datetime import date
from unittest.mock import patch

import meals
import neis
import services
from school import Task


def select(text, start=date(2026, 10, 1), end=date(2026, 10, 31)):
    return meals.targets(services.extract_dates(text, start), start, end, text)


def menu(code="1", dish="친환경쌀밥 <br/>얼큰한김치어묵국 (1.5.6.9)", day="20261006"):
    return {"MLSV_YMD": day, "MMEAL_SC_CODE": code, "DDISH_NM": dish}


class TestMeals(unittest.TestCase):
    def test_dates_are_local_to_a_line(self):
        items = select("10월 5일 신청 마감\n10월 6일 조식 메뉴: 닭야채죽\n10월 7일 체험학습\n10월 26일 석식")
        self.assertEqual(list(items), [("2026-10-06", "1"), ("2026-10-26", "3")])
        self.assertEqual(items["2026-10-06", "1"], (False, False, "닭야채죽"))
        self.assertEqual(select("10월 6일 소풍\n급식 취소"), {})

    def test_meal_codes_and_administrative_deadlines(self):
        v = "10월 6일 조식 메뉴: 토스트(1.2.5.6)\n10월 7일 중식 메뉴: 우유(1.2)"
        masked = meals.date_text(v)
        self.assertEqual(len(masked), len(v))
        self.assertEqual(meals.date_text("중식(4.15)"),"중식(4.15)")
        self.assertEqual(len(services.extract_dates(masked, date(2026, 10, 1))), 2)
        self.assertEqual(select("10월 1일 급식비 납부 마감\n10월 2일 급식 신청 기한"), {})
        self.assertTrue(select("10월 3일 급식 실시하지 않고 하교")["2026-10-03", "2"][1])

    def test_swapped_menu_can_suggest_another_date(self):
        v = "10월 6일 중식 메뉴: 홍시\n10월 7일 중식 메뉴: 매실차"
        rows = [menu("2","매실차"), menu("2","홍시","20261007"), menu("1","홍시","20261008")]
        a, b = meals.compare(select(v), {"rows":rows})
        self.assertIn("2026-10-07", a[1])
        self.assertNotIn("2026-10-08", a[1])
        self.assertIn("2026-10-06", b[1])
        self.assertEqual(a[-1], "표기 차이")

    def test_period_keeps_middle_day_and_meal(self):
        items = select("2026년 6월 30일(화) ~ 7월 2일(목) 급식 실시",
                       date(2026, 6, 30), date(2026, 7, 2))
        self.assertEqual(list(items), [(f"2026-{s}", "2") for s in ("06-30", "07-01", "07-02")])
        self.assertTrue(all(i[0] for i in items.values()))
        self.assertEqual(len(select("10월 1~6일 조식 및 석식")), 12)
        self.assertFalse(select("2월 30일 급식 미실시"))
        self.assertEqual(len(select("9월 29일 ~ 10월 2일 급식")), 2)

    def test_blank_or_different_meal_is_inconclusive(self):
        wanted = select("10.6. 조식 메뉴: 건강한닭야채죽")
        for rows in [[], [menu("2")], [menu("1", day="20261007")], [menu(dish=" ")]]:
            result = list(meals.compare(wanted, {"rows": rows}))[0]
            self.assertEqual(result[2], "자료 없음")
            self.assertIn("학교의 최종 안내", result[1])

    def test_positive_row_with_different_menu(self):
        for dish, tag in [("건강한닭야채죽","표기 차이"), ("김치 어묵국","표기 확인")]:
            wanted = select("10월 6일 조식 메뉴: " + dish)
            label, text, verdict = next(meals.compare(wanted, {"rows": [menu()]}))
            self.assertIn("조식", label)
            self.assertNotIn("<br", text)
            self.assertIn("얼큰한김치어묵국", text)
            self.assertEqual(verdict, tag)

    def test_negative_phrase_needs_review(self):
        for phrase in ("급식 미실시", "중식 없이 하교", "미급식", "급식이 없습니다"):
            result = list(meals.compare(select("10.6. "+phrase), {"rows":[menu("2")]}))
            self.assertEqual(result[0][-1], "확인 필요")
        both = select("10월 6일 조식 실시, 석식 미실시")
        self.assertFalse(any(x[1] for x in both.values()))

    def test_neis_query_is_minimal_on_both_levels(self):
        for level, grade in [("middle", 3), ("elementary", 6)]:
            s = neis.registry(level)["schools"][0]
            p = Task(mode="neis", school_id=s["id"], level=level, grade=grade, service="notice",
                     start="2026-10-01", end="2026-10-31", text="10월 6일 조식 메뉴: 교사용입력")
            with patch("neis.fetch", return_value=[menu()]) as fetch:
                result = meals.read(p, select(p.text))
            self.assertEqual(result["status"], "ok")
            fetch.assert_called_once_with("mealServiceDietInfo", ATPT_OFCDC_SC_CODE=s["office"],
                                          SD_SCHUL_CODE=s["code"], MLSV_FROM_YMD="20261006",
                                          MLSV_TO_YMD="20261006")
            self.assertNotIn("교사용입력", str(fetch.call_args))

    def test_neis_outage_does_not_mean_empty(self):
        p = Task(mode="neis", school_id="S10-9221031", service="notice", start="2026-10-01",
                 end="2026-10-31", text="10월 6일 조식 메뉴: 건강한닭야채죽")
        with patch("neis.fetch", side_effect=neis.NeisError("network")):
            self.assertEqual(meals.read(p, select(p.text))["status"], "failed")
            result = services.run(p)
        self.assertIn("급식 조회에 실패", result["plain"])
        self.assertNotIn("해당 끼니의 공개 식단이 없습니다", result["plain"])

    def test_demo_never_uses_live_meals(self):
        with patch("meals.read") as read:
            result = services.run(Task(service="notice", text="4월 15일 급식 미실시"))
            self.assertIn("급식은 학교 연결", result["plain"])
            read.assert_not_called()

    def test_snapshot_replay_is_offline(self):
        p = Task(mode="neis", school_id="S10-9221031", service="notice", grade=1, start="2026-10-01",
                 end="2026-10-31", text="10월 6일 조식 메뉴: 건강한닭야채죽")
        with patch("neis.fetch", return_value=[]):
            d = neis.window(p.school_id, 1, p.start, p.end, fresh=True)
        try:
            with patch("meals.read") as read:
                self.assertNotIn("mealServiceDietInfo", services.run(p, public=d)["source"])
                snap = {"status":"ok","rows":[menu()],"fetched":"2026-12-19T10:55:00+09:00"}
                result = services.run(p, public={**d, "meal_snapshot": snap})
                read.assert_not_called()
            self.assertIn("표기 차이", result["plain"])
            self.assertIn("mealServiceDietInfo", result["source"])
            self.assertNotIn("meal_source", d)
        finally:
            neis._CACHE.clear()


if __name__ == "__main__":
    unittest.main()
