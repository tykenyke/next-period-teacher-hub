"""Offline contract checks for the optional public NEIS relay."""
from datetime import datetime, timedelta, timezone
import json
from unittest import TestCase, main
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import neis
from cloud import neis_fallback as relay


BASE = {"ATPT_OFCDC_SC_CODE": "B10", "SD_SCHUL_CODE": "7132117"}
CLASS = dict(BASE, GRADE="6", AY="2026")
MEALS = dict(BASE, MLSV_FROM_YMD="20261201", MLSV_TO_YMD="20261231")
MEAL = dict(BASE, MLSV_YMD="20261203", MMEAL_SC_CODE="2", MMEAL_SC_NM="중식",
            DDISH_NM="쌀밥<br/>국 (1.5.6.)", LOAD_DTM="20261202110000")


class DirectFirst(TestCase):
    def setUp(self):
        self.relay = self.enterContext(patch.object(neis, "live_relay", return_value=(1, [MEAL])))
        self.direct = self.enterContext(patch.object(neis, "urlopen"))
        self.enterContext(patch.object(neis, "config", return_value={"NEIS_API_KEY": "private"}))

    def test_timeout_and_5xx_use_fresh_page_without_secret(self):
        for exc, reason in [(URLError(TimeoutError()), "TIMEOUT"),
                            (HTTPError("", 502, "", {}, None), "HTTP_5XX")]:
            self.direct.side_effect = exc
            self.relay.reset_mock()
            rows = neis.fetch("mealServiceDietInfo", **MEALS)
            self.assertEqual(rows, [MEAL])
            self.assertEqual(rows.reason, reason)
            self.relay.assert_called_once_with("mealServiceDietInfo", MEALS, 1)
            self.assertEqual(self.direct.call_args.kwargs["timeout"], 5)

    def test_no_retry_on_credentials_limits_invalid_data_or_empty(self):
        for exc in [HTTPError("", code, "", {}, None) for code in (401, 403, 429)] + [ValueError("invalid")]:
            self.direct.side_effect = exc
            with self.assertRaises(neis.NeisError):
                neis.fetch("mealServiceDietInfo", **MEALS)
        for reason in ("api", "no_key", "busy", "partial", "format", "mismatch"):
            with patch.object(neis, "_page", side_effect=neis.NeisError(reason)), self.assertRaises(neis.NeisError):
                neis.fetch("mealServiceDietInfo", **MEALS)
        with patch.object(neis, "_page", return_value=(0, [])):
            self.assertEqual(neis.fetch("mealServiceDietInfo", **MEALS), [])
        with patch.object(neis, "_page", return_value=(1, [dict(MEAL, SD_SCHUL_CODE="7132118")])), \
                self.assertRaisesRegex(neis.NeisError, "mismatch"):
            neis.fetch("mealServiceDietInfo", **MEALS)
        self.relay.assert_not_called()

    def test_direct_failure_retained_if_relay_fails(self):
        self.direct.side_effect = URLError(TimeoutError())
        self.relay.side_effect = neis.NeisError("upstream")
        rows, status = neis._call("mealServiceDietInfo", MEALS)
        self.assertEqual((rows, status, status.diagnostic), ([], "network", "TIMEOUT"))

    def test_restart_at_page_one_after_interrupted_direct_query(self):
        with patch.object(neis, "_page", side_effect=[(1001, [MEAL]*1000), neis.NeisError("network")]):
            rows = neis.fetch("mealServiceDietInfo", **MEALS)
        self.relay.assert_called_once_with("mealServiceDietInfo", MEALS, 1)
        self.assertEqual(rows, [MEAL])


class Relay(TestCase):
    def setUp(self):
        mock = patch.object(relay, "HTTPSConnection")
        self.connect = mock.start()
        self.addCleanup(mock.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.headers = {"X-NEIS-Source": "live", "Cache-Control": "private, no-store",
                                 "X-NEIS-Fetched": self.stamp(), "Content-Type": "application/json; charset=utf-8"}
        self.body(1, [MEAL])

    @staticmethod
    def stamp(seconds=0):
        return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")

    def body(self, total, rows):
        self.response.read.return_value = json.dumps({"total": total, "rows": rows}).encode()

    def meals(self, page=1):
        return relay.read_page("mealServiceDietInfo", MEALS, page)

    def test_public_fields_only_and_dishes_preserved(self):
        self.assertEqual(self.meals(), (1, [MEAL]))
        self.connect.assert_called_once_with("next-period-teacher-hub.deep-spool-1861.chatgpt.site", timeout=27)
        method, path = self.conn.request.call_args.args
        self.assertEqual(method, "GET")
        self.assertEqual(self.conn.request.call_args.kwargs, {})
        self.assertEqual(urlsplit(path).path, "/api/neis/mealServiceDietInfo")
        self.assertEqual(parse_qs(urlsplit(path).query), {k: [v] for k, v in dict(MEALS, page="1").items()})
        self.conn.close.assert_called_once()

    def test_endpoints(self):
        self.body(0, [])
        for name, query in [("classInfo", CLASS), ("schoolInfo", {"SCHUL_KND_SC_NM": "초등학교"}),
                            ("SchoolSchedule", dict(BASE, AA_FROM_YMD="20261201", AA_TO_YMD="20261231"))]:
            self.assertEqual(relay.read_page(name, query, 1), (0, []))
        for name in neis.TIMETABLE.values():
            q = dict(BASE, TI_FROM_YMD="20261201", TI_TO_YMD="20261231", GRADE="3")
            row = dict(BASE, GRADE="3", ALL_TI_YMD="20261201", CLASS_NM="3", PERIO="1", ITRT_CNTNT="수학")
            self.body(1001, [row])
            self.assertEqual(relay.read_page(name, q, 2), (1001, [row]))

    def test_no_unknown_parameters_or_routes_leave_process(self):
        for key in ("KEY", "text", "url", "room", "page", "Authorization", "pIndex"):
            with self.assertRaises(neis.NeisError):
                relay.read_page("classInfo", dict(CLASS, **{key: "private"}), 1)
        for route, params, page in [
            ("classInfo/../../", CLASS, 1), ("classInfo", dict(CLASS, GRADE="3&x"), 1),
            ("classInfo", dict(CLASS, AY="2026\n"), 1), ("classInfo", dict(CLASS, SD_SCHUL_CODE="invalid!"), 1),
            ("classInfo", dict(CLASS, ATPT_OFCDC_SC_CODE="A10"), 1), ("classInfo", BASE, 1),
            ("schoolInfo", {"SCHUL_KND_SC_NM": "비공개"}, 1), ("schoolInfo", {"SCHUL_KND_SC_NM": "고등학교"}, 11),
            ("mealServiceDietInfo", dict(MEALS, MLSV_TO_YMD="20270101"), 1),
            ("mealServiceDietInfo", dict(MEALS, MLSV_FROM_YMD="20261131"), 1),
            ("mealServiceDietInfo", dict(MEALS, MLSV_FROM_YMD="20270101"), 1),
            ("SchoolSchedule", MEALS, 1), ("misTimetable", CLASS, 1),
        ]:
            with self.assertRaises(neis.NeisError):
                relay.read_page(route, params, page)
        for page in (True, 0, 41, "1"):
            with self.assertRaises(neis.NeisError):
                self.meals(page)
        self.connect.assert_not_called()

    def test_fresh_live_response_required(self):
        for key, value in [("X-NEIS-Source", "stored"), ("Cache-Control", "private"),
                           ("Content-Type", "text/html"), ("X-NEIS-Fetched", ""),
                           ("X-NEIS-Fetched", self.stamp(-120)), ("X-NEIS-Fetched", self.stamp(60))]:
            with patch.dict(self.response.headers, {key: value}), self.assertRaises(neis.NeisError):
                self.meals()

    def test_reject_partial_or_wrong_data(self):
        for total, rows in [(True, [MEAL]), (40001, []), (1, []), (0, [MEAL]), (1, [None]),
                            (1, [dict(MEAL, MLSV_YMD="20270101")]), (1, [dict(MEAL, DDISH_NM=[])]),
                            (1, [dict(MEAL, SD_SCHUL_CODE="7132118")])]:
            self.body(total, rows)
            with self.assertRaises(neis.NeisError):
                self.meals()
        self.body(0, [])
        with self.assertRaises(neis.NeisError):
            self.meals(2)
        self.body(1, [dict(CLASS, GRADE="5")])
        with self.assertRaises(neis.NeisError):
            relay.read_page("classInfo", CLASS, 1)
        for body in (b'broken', b'{}', b'x' * (relay._LIMIT + 1)):
            self.response.read.return_value = body
            with self.assertRaises(neis.NeisError):
                self.meals()

    def test_no_redirect_or_exception_details(self):
        self.response.status = 302
        self.response.headers["Location"] = "https://example.invalid/"
        with self.assertRaisesRegex(neis.NeisError, "^upstream$"):
            self.meals()
        self.conn.request.assert_called_once()
        self.response.status = 429
        with self.assertRaisesRegex(neis.NeisError, "^busy$"):
            self.meals()
        self.conn.request.side_effect = OSError("private")
        with self.assertRaisesRegex(neis.NeisError, "^network$"):
            self.meals()


if __name__ == "__main__":
    main()
