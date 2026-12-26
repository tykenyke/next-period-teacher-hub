"""시험지 문항·배점과 LangChain 응답 검증. 외부 AI를 호출하지 않는다."""
import json
import unittest
from fractions import Fraction
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from exams import ADD, PRODUCT, EXAMPLES, ExamRequest, generate_exam
from serve import app
from worksheets import WorksheetRequest, generate


def settings(subject="수학", **changes):
    unit,content = EXAMPLES[subject]
    return ExamRequest(**{**dict(level="middle",grade=2,subject=subject,unit=unit,content=content,
                                 count=8,choice_count=6,short_count=1,difficulty="혼합",pages=2),**changes})


def all_items(data):
    return [q for sheet in data["sheets"] for q in sheet]


class Assessment(unittest.TestCase):
    def test_subjects_both_levels(self):
        with patch("worksheets.resolve",side_effect=AssertionError("유료 호출 금지")):
            for subject in EXAMPLES:
                for level in ["elementary","middle"]:
                    p = settings(subject,level=level)
                    data=generate_exam(p)
                    self.assertEqual(data["settings"]["style"],subject)
                    self.assertEqual(list(map(len,data["sheets"])),[4,4])
                    qs=all_items(data)
                    self.assertEqual([q["kind"] for q in qs],p.kinds)
                    self.assertEqual(sum(q["points"] for q in qs),100)
                    for i,q in enumerate(qs):
                        self.assertEqual(q["number"],i+1)
                        self.assertTrue(q["answer"] and q["explanation"])
                        self.assertEqual(len(set(q["choices"])),5 if i<6 else 0)
                        if i<6:self.assertIn(q["answer"],list("12345"))
                    if subject=="과학":self.assertTrue(qs[0]["statements"] and "|" in qs[0]["material"])
                    if subject in ("수학","사회"):self.assertTrue(qs[0]["graphic"])
                    if subject in ("국어","영어"):self.assertTrue(all(q["material"] for q in qs))

    def test_fraction_keys_and_distribution(self):
        for unit,content in [PRODUCT, ADD, EXAMPLES["수학"]]:
            for difficulty in ("기초","표준","심화","혼합"):
                p=settings(unit=unit,content=content,difficulty=difficulty,pages=7,count=40,choice_count=39)
                output=generate_exam(p)
                self.assertEqual([len(q) for q in output["sheets"]],[6,6,6,6,6,5,5])
                qs=all_items(output)
                self.assertEqual(sum(q["points"] for q in qs),100)
                if (unit,content)==PRODUCT and difficulty=="기초":
                    for q in qs:
                        x,op,y=q["question"].split()[-3:]
                        answer=q["choices"][int(q["answer"])-1] if q["choices"] else q["answer"]
                        self.assertEqual(Fraction(answer),Fraction(x)*Fraction(y) if op=="×" else Fraction(x)/Fraction(y))
        unit,content=PRODUCT
        form=WorksheetRequest(level="elementary",grade=6,subject="수학",unit=unit,content=content,
                              difficulty="혼합",pages=4,count=20)
        work=all_items(generate(form))
        self.assertIn("1/2 × 1/3",work[0]["question"])
        self.assertEqual(work[0]["answer"],"1/6")
        self.assertTrue(any("÷" in item["question"] for item in work))
        self.assertNotIn("choices",work[0])

    def test_invalid_and_custom(self):
        for bad in [{"count":7,"choice_count":7},{"short_count":-1},{"choice_count":1.2},{"grade":4}]:
            with self.assertRaises(ValidationError):settings(**bad)
        with self.assertRaisesRegex(ValueError,"개인정보"):
            generate_exam(settings(content="이름: 가상학생",ai=True))
        v=settings("영어",unit="Words",content="dog:개\ncat:고양이\nfish:물고기\nbird:새\ncow:소",
                   choice_count=5,short_count=0,count=5)
        q=all_items(generate_exam(v))[0]
        self.assertEqual(q["choices"][int(q["answer"])-1],"dog")

    def test_exam_prompt_and_validation(self):
        p=settings("과학",choice_count=1,short_count=1,count=2,pages=1,ai=True)
        draft=[dict(material="관찰",question="얼음이 물이 되는 변화는?",choices=["응결","융해","기화","승화","응고"],
                    statements=[],answer="2",explanation="고체가 액체로 변한다."),
               dict(material="",question="액체가 고체로 변하는 현상은?",choices=[],statements=[],answer="응고",explanation="물에서 얼음으로 변한다.")]
        sent=[]
        def fake(messages):
            sent.append(json.loads(messages[1]["content"].split("\n",1)[1]))
            return json.dumps({"questions":draft},ensure_ascii=False)
        result=generate_exam(p,backend=fake)
        self.assertEqual(result["ai"],"ok")
        self.assertIn("선택형",sent[0]["문항 계획"][0])
        self.assertNotIn("학교명",sent[0])
        for bad in (dict(answer="6"),dict(choices=["가"]*5),dict(choices=[])):
            old=draft[0]
            draft[0]={**old,**bad}
            with self.assertRaises(ValueError):generate_exam(p,backend=fake)
            draft[0]=old

    def test_exam_endpoint(self):
        client=TestClient(app)
        payload=settings().model_dump()
        self.assertEqual(client.post("/api/exam",json=payload).status_code,403)
        headers={"X-Teacher-Client":"local"}
        self.assertEqual(client.post("/api/exam",json=payload,headers=headers).status_code,200)
        self.assertEqual(client.post("/api/exam",json={**payload,"layout":{"school":"가상학교"}},headers=headers).status_code,422)
