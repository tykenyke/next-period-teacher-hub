"""학습지 생성 계약과 기존 학급 정보의 분리를 확인한다. 실제 AI를 호출하지 않는다."""
import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from serve import app
from worksheets import WorksheetRequest, generate


def request(**edits):
    values = dict(level="elementary", grade=4, subject="수학", unit="분수의 덧셈과 뺄셈",
                  content="분모가 같은 분수의 덧셈, 분모가 같은 분수의 뺄셈",
                  difficulty="혼합", pages=3, count=10)
    return WorksheetRequest(**{**values, **edits})


def questions(p):
    return [q for sheet in generate(p)["sheets"] for q in sheet]


def mock_item(i):
    return {"question": f"물의 상태 변화 예시 {i}를 설명하세요.", "answer": "증발", "explanation": "액체가 기체로 변합니다."}


class Worksheets(unittest.TestCase):
    def test_sizing_and_difficulty(self):
        for grade in range(1, 7):
            data = generate(request(grade=grade))
            self.assertEqual([len(s) for s in data["sheets"]], [4, 3, 3])
            self.assertEqual(data["settings"]["grade"], grade)
        for level in ("기초", "표준", "심화", "혼합"):
            for count in range(1, 41):
                p = request(level="middle", grade=3, difficulty=level, count=count,
                            pages=(count+5)//6, content="기울기", unit="일차함수")
                items = questions(p)
                self.assertEqual([q["number"] for q in items], list(range(1, count+1)))
                self.assertEqual(len({q["question"] for q in items}), count)
                self.assertEqual([q["difficulty"] for q in items], p.tiers)
                self.assertTrue(all(q["answer"] and q["explanation"] for q in items))

    def test_combined_topics_and_large_sets(self):
        for level in ("기초", "표준", "심화", "혼합"):
            for content in ("기울기", "y절편", "함숫값", "기울기, y절편, 함숫값"):
                p = request(level="middle", grade=2, unit="일차함수", content=content,
                            difficulty=level, pages=7, count=40)
                self.assertEqual(len(questions(p)), 40)
        combined = questions(request(pages=1, count=1))[0]
        self.assertIn("+", combined["question"])
        self.assertIn("-", combined["question"])
        both = questions(request(level="middle", grade=2, pages=1, count=1, unit="일차함수",
                                 content="기울기, y절편, 함숫값"))[0]
        for topic in ("기울기", "y절편", "함숫값"):
            self.assertIn(topic, both["question"])

    def test_invalid_settings(self):
        for edits in ({"grade":0}, {"grade":7}, {"level":"middle", "grade":4}, {"level":"high"},
                      {"count":0}, {"count":True}, {"count":2},
                      {"pages":11}, {"pages":0}, {"unit":"  "}, {"subject":""}, {"content":" , "},
                      {"difficulty":"알 수 없음"}, {"school_id":"원본 학교"}):
            with self.subTest(edits):
                with self.assertRaises(ValidationError):
                    request(**edits)

    def test_local_no_network_and_topic_alignment(self):
        with patch("worksheets.resolve",side_effect=AssertionError("AI 호출 금지")):
            basic = questions(request(difficulty="기초"))
            self.assertIn("1/5 + 1/5", basic[0]["question"])
            self.assertEqual(basic[0]["answer"], "2/5")
            self.assertIn("3/5 - 1/5", basic[1]["question"])
            self.assertEqual(basic[1]["answer"], "2/5")
            advanced = questions(request(difficulty="심화"))
            self.assertIn("□", advanced[0]["question"])
            p = request(subject="과학",unit="물의 상태 변화",content="증발: 물이 수증기로 변하는 현상\n응결",difficulty="기초")
            science = questions(p)
            self.assertEqual(science[0]["answer"], "증발")
            self.assertNotIn("증발", science[0]["question"])
            self.assertIn("응결", science[1]["question"])
            self.assertNotEqual(questions(request(grade=1, content="나누어 보기"))[0]["question"],
                                questions(request(grade=6, content="나누어 보기"))[0]["question"])

    def test_langchain_teacher_settings_only(self):
        p = request(ai=True, grade=6, subject="과학", unit="물의 상태 변화", content="수증기,증발")
        seen = []
        def fake(messages):
            seen.extend(messages)
            return json.dumps({"questions":[mock_item(i) for i in range(10)]}, ensure_ascii=False)
        data = generate(p, backend=fake)
        self.assertEqual(data["ai"], "ok")
        self.assertIn("초등학교", seen[0]["content"])
        model_input = json.loads(seen[-1]["content"].split("\n",1)[1])
        self.assertEqual(model_input, {"학년":6,"과목":"과학","단원":p.unit,"주요 내용":p.content,
                                      "학생용 쪽수":3,"전체 문제 수":10,"문항별 난이도":p.tiers})
        self.assertEqual([len(s) for s in data["sheets"]], [4,3,3])

    def test_reject_bad_or_sensitive_ai(self):
        for items in ([mock_item(1)], [mock_item(1)]*2, [mock_item(1), {**mock_item(2),"answer":" "}],
                      [mock_item(1), {**mock_item(2),"question":"가"*161}],
                      [mock_item(1), {**mock_item(2),"answer":"이름: 가상학생"}]):
            with self.assertRaises(ValueError):
                generate(request(ai=True, pages=1, count=2), backend=lambda _:json.dumps({"questions":items}))
        with self.assertRaisesRegex(ValueError, "개인정보"):
            generate(request(ai=True,unit="연락처 010-1234-5678"), backend=lambda _:self.fail("no network"))

    def test_http_standalone(self):
        client = TestClient(app)
        payload = request().model_dump()
        self.assertEqual(client.post("/api/worksheet", json=payload).status_code, 403)
        with patch("serve.build", side_effect=AssertionError("학교 조회 금지")):
            headers = {"X-Teacher-Client":"local"}
            resp = client.post("/api/worksheet", json=payload, headers=headers)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(len(resp.json()["sheets"]), 3)
            dense = client.post("/api/worksheet", json={**payload,"pages":1},headers=headers)
            self.assertEqual(len(dense.json()["sheets"][0]), payload["count"])
            error = client.post("/api/worksheet", json={**payload,"pages":11},headers=headers)
            self.assertEqual(error.status_code, 422)
            self.assertIn("쪽수", error.json()["error"])
