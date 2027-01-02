"""Exercise the Streamlit boundary without a real credential or network access."""
import json
import socket
import ssl
from urllib.error import URLError
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import neis
from cloud import assets, lookup
from public_site import bridge

REAL_PAGE = neis._page


class StreamlitLookupTests(unittest.TestCase):
    def setUp(self):
        self.query = dict(level="middle", school_id="T10-9296185", grade=2,
                          start="2026-11-09", end="2026-11-15", include_meals=True)
        self.enterContext(patch.object(neis, "_CACHE", {}))
        self.page = self.enterContext(patch.object(neis, "_page", side_effect=self.source))

    @staticmethod
    def source(name, params, index):
        rows = {
            "classInfo": dict(CLASS_NM="1"),
            "SchoolSchedule": dict(AA_YMD="20261109", EVENT_NM="독서 행사"),
            "mealServiceDietInfo": dict(MLSV_YMD="20261109", MMEAL_SC_CODE="2", DDISH_NM="쌀밥"),
        }
        item = rows.get(name, dict(ALL_TI_YMD="20261109", CLASS_NM="1", PERIO="2", ITRT_CNTNT="수학"))
        return 1, [{**params, **item}]

    def test_all_school_levels_use_direct_queries(self):
        for level, school, grade, api in (
            ("elementary", "H10-7491219", 6, "elsTimetable"),
            ("middle", "T10-9296185", 2, "misTimetable"),
            ("high", "G10-7430031", 2, "hisTimetable"),
        ):
            with self.subTest(level=level):
                self.page.reset_mock()
                request = dict(self.query, level=level, school_id=school, grade=grade)
                data = lookup.lookup("context", request)
                self.assertCountEqual([c.args[0] for c in self.page.call_args_list],
                                      ["SchoolSchedule", "classInfo", api, "mealServiceDietInfo"])
                self.assertEqual((data["school"]["id"], data["grade"]), (school, grade))
                self.assertEqual(data["lessons"][0]["subject"], "수학")
                self.assertEqual(data["meals"][0]["dishes"], ["쌀밥"])
                self.assertTrue(all(s["status"] == "ok" for s in data["sources"].values()))

    def test_requery_failure_never_substitutes_success_or_empty(self):
        original = lookup.lookup("context", self.query)
        self.page.side_effect = neis.NeisError("network")
        failed = lookup.lookup("context", self.query)
        self.assertEqual(self.page.call_count, 8)
        for field in ("events", "meals", "lessons", "classes"):
            self.assertTrue(original[field])
            self.assertFalse(failed[field])
        self.assertEqual({s["status"] for s in failed["sources"].values()}, {"network"})
        self.page.side_effect = None
        self.page.return_value = (0, [])
        empty = lookup.lookup("context", self.query)
        self.assertEqual({s["status"] for s in empty["sources"].values()}, {"empty"})

    def test_network_diagnostics_preserve_failures_and_exclude_private_details(self):
        private = "test-only-secret"
        self.page.side_effect = REAL_PAGE
        for cause, diagnostic in (
            (socket.gaierror(private), "DNS"), (TimeoutError(private), "TIMEOUT"),
            (ssl.SSLCertVerificationError(private), "TLS_VERIFY"), (ssl.SSLError(private), "TLS"),
            (ValueError(private), "NON_JSON"), (ConnectionResetError(private), "RESET"),
            (ConnectionRefusedError(private), "REFUSED"), (OSError(private), "CONNECTION"),
        ):
            error = cause if isinstance(cause, ValueError) else URLError(cause)
            with self.subTest(diagnostic=diagnostic), patch.object(neis, "config", return_value={"NEIS_API_KEY": private}), \
                    patch.object(neis, "urlopen", side_effect=error) as request, patch.object(neis.time, "sleep"):
                result = lookup.lookup("context", self.query)
                self.assertEqual(request.call_count, 8)
                encoded = json.dumps(result)
                self.assertNotIn(private, encoded)
                self.assertNotIn("open.neis.go.kr", encoded)
                reply = json.loads(bridge.respond("context", json.dumps(dict(self.query, mode="neis")), encoded))
                for source in reply["result"]["sources"].values():
                    self.assertEqual((source["status"], source["diagnostic"]), ("network", diagnostic))

    def test_mismatch_rejected_at_source_and_browser(self):
        valid = lookup.lookup("context", self.query)
        self.page.side_effect = lambda name, q, i: (1, [dict(q, SD_SCHUL_CODE="0000000")])
        other = lookup.lookup("context", self.query)
        self.assertEqual({s["status"] for s in other["sources"].values()}, {"mismatch"})
        for change in (dict(school_id="C10-7171010"), dict(grade=3), dict(end="2026-11-10")):
            body = dict(self.query, mode="neis", **change)
            for action in ("run", "context"):
                result = json.loads(bridge.respond(action, json.dumps(body), json.dumps(valid)))
                self.assertIn("error", result)
        self.assertEqual(self.page.call_count, 8)

    def test_roster_and_calendar_query_again_each_time(self):
        fields = {k: self.query[k] for k in ("level", "school_id", "grade")}
        for _ in range(2):
            roster = lookup.lookup("roster", dict(fields, start=self.query["start"]))
            self.assertEqual(roster["classes"], ["1"])
            month = lookup.lookup("calendar", dict(fields, month="2026-11"))
            self.assertEqual(month["events"][0]["title"], "독서 행사")
        self.assertEqual(self.page.call_count, 4)

    def test_meals_requested_separately_for_notices(self):
        request = dict(self.query, include_meals=False)
        school = lookup.lookup("context", request)
        self.assertNotIn("mealServiceDietInfo", school["sources"])
        self.assertEqual(self.page.call_count, 3)
        meal = lookup.lookup("meal", request)
        self.assertEqual(meal["status"], "ok")
        self.assertEqual(self.page.call_args.args[0], "mealServiceDietInfo")
        self.assertEqual(self.page.call_args.args[1]["MLSV_FROM_YMD"], "20261109")
        self.assertEqual(self.page.call_args.args[1]["MLSV_TO_YMD"], "20261115")

    def test_private_content_and_invalid_queries_are_rejected(self):
        private = "do-not-echo-this-document"
        for action, payload in (
            ("pdf", private), ("run", dict(text=private)), ("info", dict(level="high", text=private)),
            ("context", dict(self.query, manual_lessons=private)),
            ("meal", dict(self.query, text=private)), ("context", dict(self.query, grade=6)),
            ("context", dict(self.query, level="elementary")),
            ("context", dict(self.query, start="2026-02-28", end="2026-03-02")),
            ("context", dict(self.query, end="2026-11-01")),
        ):
            response = lookup.answer(dict(id="req-1", action=action, payload=payload))
            self.assertEqual(set(response), {"id", "error"})
            self.assertNotIn(private, response["error"])
        self.page.assert_not_called()

    def test_secrets_not_returned_in_profile_or_transport_errors(self):
        token = "test-only-secret"
        with patch.object(neis, "config", return_value={"NEIS_API_KEY": token}):
            profile = lookup.lookup("info", {"level": "middle"})
            self.assertEqual(profile["available"], {"neis": True, "ai": False})
            self.assertNotIn(token, json.dumps(profile))
        for error in (OSError("url?KEY=" + token), neis.NeisError(token), ValueError(token)):
            with patch.object(neis, "window", side_effect=error):
                result = lookup.answer(dict(id="req-1", action="context",
                                            payload=dict(self.query, include_meals=False)))
                self.assertIn("error", result)
                self.assertNotIn(token, result["error"])

    def test_reruns_do_not_repeat_requests(self):
        previous = {"id": "first"}
        for message in (None, {}, {"id": "first"}, {"id": "x"*73}, {"id": "x/y"}):
            self.assertFalse(lookup.is_new_request(message, previous))
        self.assertTrue(lookup.is_new_request({"id": "second"}, previous))

    def test_component_packages_browser_files_only(self):
        def install_runtime(cache, destination):
            (destination / "python_stdlib.zip").write_bytes(b"PK-test")

        with TemporaryDirectory() as folder, patch.object(assets, "install_runtime", install_runtime):
            root = Path(folder)
            assets.prepare(root)
            index = (root / "index.html").read_text(encoding="utf-8")
            self.assertLess(index.index("./channel.js"), index.index("./app.js"))
            self.assertNotIn('src="/web/', index)
            self.assertEqual({p.name for p in root.iterdir()},
                             {*assets.WEB, "channel.js", "worker.js", "runtime", "hub.bin"})
            self.assertFalse(list(root.rglob("*.zip")))
            self.assertEqual((root / "runtime/python_stdlib.bin").read_bytes(), b"PK-test")
            worker = (root / "worker.js").read_text(encoding="utf-8")
            self.assertIn('fetch("./hub.bin")', worker)
            self.assertIn('stdLibURL=indexURL+"python_stdlib.bin"', worker)
            self.assertIn("loadPyodide({indexURL,stdLibURL", worker)
            with ZipFile(root / "hub.bin") as bundle:
                self.assertIn("bridge.py", bundle.namelist())
                self.assertTrue(all("/" not in name and name.endswith(".py")
                                    for name in bundle.namelist()))


if __name__ == "__main__":
    unittest.main()
