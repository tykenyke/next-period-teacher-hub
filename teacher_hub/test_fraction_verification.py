"""분수 단원 검산 회귀 검사. 외부 AI 요청 없이 꺼낸 문항과 모의 응답을 검증한다."""
import json
import unittest
from fractions import Fraction

from curriculum import catalogue
from exams import ExamRequest, generate_exam
from worksheets import WorksheetRequest, generate, recalculate, normalized


def settings(unit="분수의 곱셈과 나눗셈", count=15):
    return dict(level="elementary", grade=6, semester=2, subject="수학", unit=unit,
                content=unit, pages=1, count=count, difficulty="혼합")


class FractionVerification(unittest.TestCase):
    def test_sixth_grade_catalogue_numeric_answers(self):
        units=[row for row in catalogue("elementary") if row["grade"]==6 and row["subject"]=="수학"]
        self.assertGreaterEqual(len(units),12)
        for row in units:
            with self.subTest(unit=row["unit"],semester=row["semester"]):
                opts={**settings(row["unit"]),"semester":row["semester"],"content":row["content"]}
                doc=generate_exam(ExamRequest(**opts,choice_count=0,short_count=0))
                for q in doc["sheets"][0]:
                    self.assertTrue(q["verified"],q["question"])

    def test_fifteen_items_mixed_difficulty(self):
        for name in ("분수의 곱셈과 나눗셈","분수의 나눗셈","분수의 덧셈과 뺄셈","분수의 덧셈"):
            with self.subTest(name=name):
                opts = settings(name)
                service = generate(WorksheetRequest(**opts))
                essay = generate_exam(ExamRequest(**opts,choice_count=0,short_count=0))
                mixed = generate_exam(ExamRequest(**opts,choice_count=8,short_count=3))
                for doc in (service,essay,mixed):
                    self.assertEqual(len(doc["sheets"][0]),15)
                    for q in doc["sheets"][0]:
                        self.assertTrue(q["verified"],q["question"])
                        self.assertFalse(q["review"],q["review"])

    def test_korean_arithmetic(self):
        for prompt,expected in [
            ("1/2 × 1/3을 계산해 보세요.",Fraction(1,6)),
            ("3/4 ÷ 1/2의 값은?",Fraction(3,2)),
            ("다음 식을 계산하시오. (−1/3 + 0.5) × 2",Fraction(1,3)),
            ("2 1/3 ÷ 1/6을 계산하세요.",14),
            ("1/3 + 2/3 × 3/4의 값을 구하세요.",Fraction(5,6)),
            ("(□ × 2/5) ÷ 3/4 = 2입니다. □를 구하세요.",Fraction(15,4)),
            (r"\frac{3}{4} \div \frac{2}{5}의 값을 구하시오.",Fraction(15,8)),
            ("한 병에 3/5 L씩 담습니다. 3병에 담기는 양은 몇 L인가요?",Fraction(9,5)),
            ("2/3에서 시작해 한 번에 × 1/2 또는 ÷ 1/2를 합니다. 두 연산을 각각 한 번 이상 써서 총 5번 계산할 때 가장 큰 값은?",Fraction(16,3)),
        ]:
            with self.subTest(prompt=prompt):
                self.assertEqual(recalculate({"question":prompt}),expected)
        self.assertEqual(normalized("2 1/3"),normalized("7/3"))
        self.assertNotEqual(normalized("2 1/3"),normalized("21/3"))

    def test_rejects_wrong_answer_including_selected_choice(self):
        p=ExamRequest(**settings(count=1),choice_count=1,short_count=0,ai=True)
        q=dict(question="1/2 ÷ 2/3을 계산하세요.",choices=["1/3","3/4","4/3","2/5","5/6"],
               answer="1",explanation="역수를 곱합니다.",material="",statements=[])
        def fake(_):
            return json.dumps({"questions":[q]},ensure_ascii=False)
        with self.assertRaisesRegex(ValueError,"별도 계산"):
            generate_exam(p,backend=fake)
        q["answer"]="2"
        self.assertTrue(generate_exam(p,backend=fake)["sheets"][0][0]["verified"])
        q["question"]="1/2 ÷ (2/3 - 2/3)을 계산하세요."
        with self.assertRaisesRegex(ValueError,"계산할 수 없습니다"):
            generate_exam(p,backend=fake)

    def test_no_guessing_from_partial_formula(self):
        p=WorksheetRequest(**settings(count=1),ai=True)
        for prompt in ["1/2 × 2의 값을 반올림해 정수로 구하세요.", "□ ÷ □ = 1", "1/2 + 2의 값의 3배를 구하세요.",
                       "2 × 3을 계산하고 1/2을 더하세요.", "5 ÷ □ = 1", "1/3 + 2/3 = 0"]:
            with self.subTest(prompt=prompt):
                q=dict(question=prompt, answer="1", explanation="조건을 확인하세요.")
                out=generate(p,backend=lambda _:json.dumps({"questions":[q]},ensure_ascii=False))["sheets"][0][0]
                self.assertFalse(out["verified"])
                self.assertTrue(any("검산 범위" in s for s in out["review"]))
