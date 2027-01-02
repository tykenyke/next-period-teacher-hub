"""Offline Streamlit draft contract tests. Never read real keys or call OpenAI."""
from copy import deepcopy
import json
from unittest import TestCase, main
from unittest.mock import patch

import exams
import language
import neis
import services
import worksheets
from cloud import ai, lookup
from school import Task


SECRET = "mock-credential-for-unit-tests"
KEYS = {"NEIS_API_KEY": "mock-neis", "OPENAI_API_KEY": SECRET, "OPENAI_MODEL": language.DEFAULT_MODEL}
PLAN = {"level": "middle", "service": "plan",
        "context": {"학년": 2, "과목": "수학", "목표": "기울기를 구한다.", "후보시수": [2, 1], "공통안 개수": 1}}
QUESTION = {"question": "1+1의 값은?", "answer": "2", "explanation": "1에 1을 더한다."}
ANSWERS = {
    "plan": dict(core=["두 점의 좌표를 읽는다."], extension="그림", caution="좌표축 확인"),
    "concept": dict(judgements=[], reteach="복습", support="기초", standard="보통", stretch="심화",
                    check="점검", solution="해설"),
    "memo": dict(scope="확인 필요", audience="담임", deliverable="계획서", deadline_index=1,
                 quote="계획서", todo=["제출"]),
    "notice": dict(mentions=[]),
    "week": dict(opening="안녕하세요.", focus_ids=[], reminders=[], closing="감사합니다."),
    "worksheet": dict(questions=[QUESTION]),
    "exam": dict(questions=[dict(QUESTION, material="", statements=[], choices=[])]),
}


def payloads():
    """Capture what the real browser-side Python services submit before provider I/O."""
    class Captured(Exception):
        pass

    example = "2026년 4월 16일에 체험학습 계획서를 제출합니다."
    for service in ANSWERS:
        with patch.object(services, "resolve", side_effect=Captured) as task_call, \
                patch.object(worksheets, "resolve", side_effect=Captured) as paper_call:
            try:
                fields = dict(level="middle", grade=2, subject="수학", unit="일차함수", content="기울기",
                              pages=1, count=1, difficulty="기본", ai=True, academic_year=2026, semester=1)
                if service == "worksheet":
                    worksheets.generate(worksheets.WorksheetRequest(**fields))
                elif service == "exam":
                    exams.generate_exam(exams.ExamRequest(**fields, short_count=1, choice_count=0))
                else:
                    services.run(Task(service=service, topic="기울기를 구한다.", text=example, ai=True, required=1))
            except Captured:
                pass
            call = (task_call if task_call.called else paper_call).call_args
            if not call or call.args[0] != service:
                raise AssertionError(service)
            yield {"service": service, "context": call.args[1], "level": call.kwargs["level"]}


class CloudDrafts(TestCase):
    def setUp(self):
        self.config = self.enterContext(patch.object(neis, "config", return_value=KEYS.copy()))
        self.enterContext(patch.object(language, "config", self.config))
        self.resolve = self.enterContext(patch.object(language, "resolve"))
        self.resolve.return_value = language.Plan(**ANSWERS["plan"])

    def test_all_menu_contexts_round_trip_without_identity_or_keys(self):
        for payload in payloads():
            service = payload["service"]
            with self.subTest(service=service):
                self.resolve.reset_mock()
                expected = language.SCHEMAS[service].model_validate(ANSWERS[service])
                self.resolve.return_value = expected
                reply = lookup.answer({"action": "draft", "id": service, "payload": payload}, seen=set())
                self.assertEqual(reply["id"], service)
                self.assertEqual(set(reply["result"]), {"text"})
                self.assertEqual(json.loads(reply["result"]["text"]), expected.model_dump())
                self.assertNotIn(SECRET, str(reply))
                self.resolve.assert_called_once()

    def test_public_profile_has_only_availability_and_model(self):
        for key in (SECRET, ""):
            self.config.return_value["OPENAI_API_KEY"] = key
            info = lookup.lookup("info", {"level": "elementary"})
            self.assertIs(info["available"]["ai"], bool(key))
            self.assertTrue(info["available"]["neis"])
            self.assertNotIn(SECRET, str(info))
            self.assertNotIn(KEYS["NEIS_API_KEY"], str(info))
        self.assertEqual(ai.draft(PLAN), {"error": "unavailable"})
        self.resolve.assert_not_called()

    def test_duplicate_ids_cannot_trigger_second_charge(self):
        seen = set()
        message = {"id": "draft-1", "action": "draft", "payload": PLAN}
        self.assertIn("text", lookup.answer(message, seen=seen)["result"])
        self.assertFalse(lookup.is_new_request(message, {"id": "draft-1"}))
        self.assertEqual(lookup.answer(message, seen=seen)["result"], {"error": "duplicate"})
        self.resolve.assert_called_once()

    def test_failed_attempt_cannot_be_replayed(self):
        self.resolve.side_effect = language.Unavailable("quota")
        seen = set()
        message = {"id": "draft-2", "action": "draft", "payload": PLAN}
        self.assertEqual(lookup.answer(message, seen=seen)["result"], {"error": "quota"})
        self.assertEqual(lookup.answer(message, seen=seen)["result"], {"error": "duplicate"})
        self.resolve.assert_called_once()

    def test_client_overrides_and_invalid_inputs_fail_before_provider(self):
        for payload in (None, {}, dict(PLAN, model="other"), dict(PLAN, level="other"),
                        dict(PLAN, service="unknown"), dict(PLAN, context={}),
                        *(dict(PLAN, context={**PLAN["context"], field: value}) for field, value in [
                            ("학년", 6), ("후보시수", []), ("공통안 개수", 2), ("목표", "a"*128001),
                            ("system", "override"), ("api_key", SECRET)])):
            with self.subTest(kind=type(payload).__name__):
                self.assertEqual(ai.draft(payload), {"error": "input"})
        self.resolve.assert_not_called()

    def test_sensitive_input_and_provider_errors_are_not_echoed(self):
        payload = deepcopy(PLAN)
        payload["context"]["목표"] = "담당자 연락처 010-1234-5678"
        self.assertEqual(ai.draft(payload), {"error": "sensitive"})
        self.resolve.assert_not_called()
        for reason, code in [("auth", "unavailable"), ("missing", "unavailable"), ("quota", "quota"),
                             ("redacted", "redacted"), (SECRET, "error")]:
            self.resolve.side_effect = language.Unavailable(reason)
            self.assertEqual(ai.draft(PLAN), {"error": code})
        self.resolve.side_effect = RuntimeError(SECRET)
        self.assertEqual(ai.draft(PLAN), {"error": "error"})

    def test_overlarge_paper_batch_rejected(self):
        for payload in payloads():
            if payload["service"] not in ("worksheet", "exam"):
                continue
            ctx = payload["context"]
            field = "문항 계획" if payload["service"] == "exam" else "문항별 난이도"
            ctx["전체 문제 수"] = worksheets.AI_BATCH + 1
            ctx[field] *= ctx["전체 문제 수"]
            self.assertEqual(ai.draft(payload), {"error": "input"})
        self.resolve.assert_not_called()

    def test_secret_in_output_or_model_cannot_reach_browser(self):
        for token in (SECRET, KEYS["NEIS_API_KEY"]):
            self.resolve.return_value = language.Plan(**dict(ANSWERS["plan"], caution=token))
            self.assertEqual(ai.draft(PLAN), {"error": "redacted"})
            self.assertIsNone(ai.public_model(dict(KEYS, OPENAI_MODEL=token)))

    def test_unexpected_identity_and_invalid_id_rejected_without_billing(self):
        message = {"action": "draft", "payload": PLAN, "id": "valid-id"}
        for bad in (dict(message, username="visitor"), dict(message, id="bad id"), dict(message, id="")):
            self.assertEqual(lookup.answer(bad, seen=set())["result"], {"error": "input"})
        self.resolve.assert_not_called()


if __name__ == "__main__":
    main()
