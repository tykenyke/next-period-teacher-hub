"""No network, provider account or environment secrets are used."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

import language
import neis
from cloud import ai, ai_site, lookup
from test_cloud_ai import ANSWERS, KEYS, PLAN, payloads


def connection(data, status=200, mime="application/json"):
    conn = MagicMock(spec=HTTPSConnection)
    reply = conn.getresponse.return_value.__enter__.return_value
    reply.status = status
    reply.headers = {"Content-Type": mime, "Location": "https://example.invalid/"}
    reply.read.return_value = json.dumps(data, ensure_ascii=False).encode()
    return conn


READY = {"ai": "ready", "model": "gpt-6.3-astra"}
SUCCESS = {"text": json.dumps(ANSWERS["plan"])}


class SiteIntegration(TestCase):
    def setUp(self):
        self.env = dict(KEYS, OPENAI_API_KEY="")
        self.enterContext(patch.object(neis, "config", return_value=self.env))
        self.enterContext(patch.object(ai_site, "_until", 0))
        self.enterContext(patch.object(ai_site, "_ready", False))
        self.connect = self.enterContext(patch.object(ai_site, "HTTPSConnection"))
        self.local = self.enterContext(patch.object(language, "resolve"))

    def test_server_contract_all_seven_drafts(self):
        probe = connection(READY)
        samples = list(payloads())
        calls = [connection({"text": json.dumps(ANSWERS[p["service"]])}) for p in samples]
        self.connect.side_effect = [probe, *calls]
        info = lookup.lookup("info", {"level": "middle"}, site_enabled=True)
        self.assertTrue(info["available"]["ai"])
        self.assertEqual(info["model"], READY["model"])
        self.assertEqual(probe.request.call_args.args, ("GET", "/api/info"))
        self.assertNotIn("body", probe.request.call_args.kwargs)
        for p, conn in zip(samples, calls):
            reply = ai.draft(p, site_enabled=True)
            self.assertEqual(json.loads(reply["text"]), ANSWERS[p["service"]])
            self.assertEqual(conn.request.call_args.args, ("POST", "/api/draft"))
            fields = conn.request.call_args.kwargs
            self.assertEqual(json.loads(fields["body"]), p)
            self.assertNotIn(KEYS["NEIS_API_KEY"], str(fields))
        for conn in [probe, *calls]:
            headers = conn.request.call_args.kwargs["headers"]
            self.assertEqual(headers["Origin"], "https://next-period-teacher.streamlit.app")
            self.assertEqual(headers["X-Teacher-Client"], "streamlit")
            self.assertTrue(set(headers) <= {"Origin", "X-Teacher-Client", "Accept", "Content-Type"})
            conn.request.assert_called_once()
            conn.close.assert_called_once()
        self.assertEqual(self.connect.call_count, 8)
        self.assertTrue(all(c.args == ("next-period-teacher-hub.deep-spool-1861.chatgpt.site",)
                            for c in self.connect.call_args_list))
        self.local.assert_not_called()

    def test_disabled_by_default_and_cannot_be_enabled_by_payload(self):
        self.assertEqual(ai.draft(PLAN), {"error": "unavailable"})
        self.assertEqual(ai.draft(dict(PLAN, site_enabled=True)), {"error": "input"})
        self.env["NEIS_API_KEY"] = ""
        self.assertEqual(ai.draft(PLAN, site_enabled=True), {"error": "unavailable"})
        self.connect.assert_not_called()

    def test_local_key_has_priority_even_when_rejected(self):
        self.env.update(KEYS)
        self.local.return_value = language.Plan(**ANSWERS["plan"])
        self.assertIn("text", ai.draft(PLAN, site_enabled=True))
        self.local.side_effect = language.Unavailable("auth")
        self.assertEqual(ai.draft(PLAN, site_enabled=True), {"error": "unavailable"})
        self.env["OPENAI_MODEL"] = KEYS["OPENAI_API_KEY"]
        self.assertEqual(ai.draft(PLAN, site_enabled=True), {"error": "unavailable"})
        self.connect.assert_not_called()
        self.assertEqual(self.local.call_count, 2)

    def test_unready_wrong_model_non_json_and_redirect_never_submit(self):
        for probe in (connection(dict(READY, ai="signin")), connection(dict(READY, model="other")),
                      connection(READY, 302), connection(READY, mime="text/html"), connection(READY, 403)):
            ai_site._until = 0
            self.connect.return_value = probe
            self.assertEqual(ai.draft(PLAN, site_enabled=True), {"error": "unavailable"})
            probe.request.assert_called_once()
            self.assertEqual(probe.request.call_args.args[0], "GET")

    def test_health_cache_expires_without_caching_user_data(self):
        self.connect.side_effect = [connection(READY), connection({}), connection(READY)]
        with patch.object(ai_site, "monotonic", return_value=1) as clock:
            self.assertTrue(ai_site.ready())
            clock.return_value = 29
            self.assertTrue(ai_site.ready())
            clock.return_value = 32
            self.assertFalse(ai_site.ready())
            clock.return_value = 43
            self.assertTrue(ai_site.ready())
        self.assertEqual(self.connect.call_count, 3)

    def test_private_or_unstructured_fields_never_leave(self):
        for field, value in (("school_id", "B10-7132117"), ("file", "pdf"), ("prompt", "other"),
                             ("목표", "Bearer dummy.secret"), ("목표", KEYS["NEIS_API_KEY"]),
                             ("목표", "010-1234-5678"), ("목표", "학교 코드 B10-7132117")):
            payload = dict(PLAN, context={**PLAN["context"], field: value})
            self.assertIn(ai.draft(payload, site_enabled=True)["error"], ("input", "sensitive"))
        self.connect.assert_not_called()

    def test_bad_replies_and_redirects_fail_closed_without_retry(self):
        for call in (connection(SUCCESS, 302), connection(SUCCESS, 429), connection(SUCCESS, 500),
                     connection({"text": "{}"}), connection({"text": "bad"}),
                     connection({**SUCCESS, "extra": "data"}),
                     connection({"text": json.dumps(dict(ANSWERS["plan"], caution=KEYS["NEIS_API_KEY"]))})):
            ai_site._until = 0
            self.connect.side_effect = [connection(READY), call]
            result = ai.draft(PLAN, site_enabled=True)
            self.assertIn("error", result)
            self.assertNotIn(KEYS["NEIS_API_KEY"], str(result))
            call.request.assert_called_once()
        self.local.assert_not_called()

    def test_same_draft_id_is_billed_once(self):
        request = {"action": "draft", "id": "one-draft", "payload": PLAN}
        self.connect.side_effect = [connection(READY), connection(SUCCESS)]
        seen = set()
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: lookup.answer(request, seen=seen, site_enabled=True), range(8)))
        self.assertEqual(sum("text" in r["result"] for r in results), 1)
        self.assertEqual(self.connect.call_count, 2)
