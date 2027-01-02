"""교육과정 연결 및 검산 회귀 테스트. 정답 재계산은 학생에게 표시되는 문제만 사용한다."""
from fractions import Fraction
from itertools import accumulate
import json
import math
import re
import unittest

from curriculum import catalogue, edition, matching, unit_options
from exams import ADD, PRODUCT, ExamRequest, generate_exam
from worksheets import TIERS, WorksheetRequest, generate, normalized


def request(**changes):
    args = dict(level="elementary", grade=4, semester=1, academic_year=2026, subject="수학",
                unit="각도", content="예각, 직각, 둔각, 각도기, 삼각형의 세 각", difficulty="혼합", pages=1, count=8)
    return WorksheetRequest(**{**args, **changes})


def questions(data):
    return [q for page in data["sheets"] for q in page]


def fake(*items):
    return lambda _: json.dumps({"questions":list(items)},ensure_ascii=False)


class CurriculumTests(unittest.TestCase):
    def test_picker_includes_each_year_and_semester(self):
        from hub_core import profile
        for level, last in [("elementary", 6), ("middle", 3), ("high", 3)]:
            rows = profile(level, False, {})["curriculum"]
            keys = [(r["subject"], r["grade"], r["semester"], r["unit"]) for r in rows]
            self.assertEqual(len(keys), len(set(keys)))
            self.assertTrue(all(r["content"] and r["goal"] for r in rows))
            for grade in range(1, last+1):
                for term in (1, 2):
                    units = [name for subject,g,s,name in keys if subject=="수학" and g==grade and s==term]
                    self.assertGreaterEqual(len(units), 4, (level, grade, term))
        options = unit_options("elementary")
        self.assertTrue(any(not r["local"] and r["unit"]=="막대그래프" for r in options))
        for name in ("분수의 나눗셈", "소수의 나눗셈"):
            for sem in (1,2):
                row = matching(request(grade=6, unit=name, semester=sem))
                self.assertEqual(row["semester"], sem)
                self.assertEqual("자연수" in row["content"], sem==1)

    def test_sixth_grade_second_term_works_without_ai(self):
        rows = [r for r in unit_options("elementary") if r["subject"]=="수학" and r["grade"]==6 and r["semester"]==2]
        self.assertEqual([r["unit"] for r in rows], [
            "분수의 나눗셈", "소수의 나눗셈", "공간과 입체", "비례식과 비례배분",
            "원의 둘레와 넓이", "원기둥, 원뿔, 구", "분수의 곱셈과 나눗셈"])
        for row in rows:
            self.assertTrue(row["local"])
            p=request(grade=6,semester=2,unit=row["unit"],content=row["content"],count=15)
            ws=questions(generate(p))
            exam=questions(generate_exam(ExamRequest(**p.model_dump(),choice_count=15,short_count=0)))
            self.assertEqual(len(ws),15)
            self.assertEqual(len(exam),15)
            for exercise,test in zip(ws,exam):
                self.assertEqual(exercise["answer"],test["choices"][int(test["answer"])-1])

    def test_rollout(self):
        for level in ("elementary","middle","high"):
            years = (2024,2024,2025,2025,2026,2026) if level=="elementary" else (2025,2026,2027)
            for grade,year in enumerate(years,1):
                self.assertEqual(edition(level,grade,year-1),"2015 개정")
                self.assertEqual(edition(level,grade,year),"2022 개정")
        guide = generate(request())["curriculum"]
        self.assertIn("[4수03-24]", guide["standard"])
        self.assertIn("각도기",guide["goal"])
        self.assertNotIn("[4수",generate(request(academic_year=2024))["curriculum"]["standard"])
        self.assertTrue(generate(request(grade=3))["warnings"])
        self.assertFalse(generate(request(grade=3,allow_advanced=True))["warnings"])

    def test_catalogue_mixed(self):
        for level in ("elementary","middle","high"):
            for entry in catalogue(level):
                with self.subTest(level=level,unit=entry["unit"],grade=entry["grade"]):
                    p = request(level=level,count=10,pages=2,**{k:v for k,v in entry.items() if k in WorksheetRequest.model_fields})
                    sheet = questions(generate(p))
                    exam = questions(generate_exam(ExamRequest(**p.model_dump(),choice_count=5,short_count=3)))
                    for group in (sheet,exam):
                        self.assertEqual(len(group),10)
                        self.assertTrue(all(q["objective"] and q["rubric"] and q["explanation"] for q in group))
                    for q in exam[:5]:
                        self.assertEqual(len({normalized(c) for c in q["choices"]}),5)

    def test_angle_examples_and_custom_tiers(self):
        cases = (("기초","35°, 90°, 120°","35°"),("기본","직각보다 25°","115°"),
                 ("응용","45°, 65°","70°"),("심화","40°","70°"))
        for difficulty, prompt, answer in cases:
            q = questions(generate(request(count=1,difficulty=difficulty)))[0]
            self.assertIn(prompt,q["question"])
            self.assertEqual(q["answer"],answer)
            self.assertTrue(q["verified"])
        plan=list(reversed(TIERS))
        data=generate(request(tier_plan=plan,difficulty="사용자 맞춤 혼합"))
        self.assertEqual([q["difficulty"] for q in questions(data)],plan)
        self.assertEqual(request(difficulty="복합 응용").tiers,["응용"]*8)
        self.assertNotEqual(questions(data)[0]["question"],questions(generate(request(variation=4,tier_plan=plan)))[0]["question"])
        for invalid in (["기초"],["불명"]*8):
            with self.assertRaises(ValueError):
                request(tier_plan=invalid)
        with self.assertRaisesRegex(ValueError,"지원하지 않습니다"):
            generate(request(unit="없는단원"))

    def test_malformed_and_ambiguous(self):
        p=request(ai=True,count=1)
        q=dict(question="직각보다 25° 큰 각은 몇 도인가요?", answer="90°", explanation="직각은 90°입니다.")
        with self.assertRaisesRegex(ValueError,"별도 계산"):
            generate(p,backend=fake(q))
        for prompt in ("1/0 + 1", "3 ÷ 0", r"\frac{7}{0}"):
            with self.assertRaisesRegex(ValueError,"0으로"):
                generate(p,backend=fake(dict(q,question=prompt)))
        q.update(question="다음 그림의 넓이는 몇 cm인가요? 반올림하세요.", answer="2 m")
        out=questions(generate(p,backend=fake(q)))[0]
        self.assertFalse(out["verified"])
        self.assertTrue(any("단위" in s for s in out["review"]))
        self.assertTrue(any("자리" in s for s in out["review"]))
        self.assertTrue(any("자료" in s for s in out["review"]))
        exam=ExamRequest(**p.model_dump(),choice_count=1,short_count=0)
        for a,b in [("2/4","1/2"),("0.5","50%"),("1/2",r"\frac{2}{4}"),("−0","0"),
                    ("50 cm","0.5 m"),("A  B","A B"),("−3","-3")]:
            with self.subTest(a=a,b=b), self.assertRaisesRegex(ValueError,"선택지"):
                generate_exam(exam,backend=fake(dict(q,choices=[a,b,"3","4","5"],answer="1",material="",statements=[])))

    def test_age_vocabulary_and_specialized_grading(self):
        fixtures = (
            ("elementary",1,"국어","마음 읽기","눈물이", "슬퍼요"),
            ("elementary",2,"수학","곱셈구구","상자", "1"),
            ("elementary",4,"과학","물의 상태 변화","수건", "증발"),
            ("elementary",6,"실과","자원 관리","주머니","5 cm"),
            ("middle",1,"수학","정수와 유리수","평균", "-8"),
            ("middle",2,"수학","일차부등식","정수", "-3"),
            ("middle",2,"과학","물질의 구성","산소", "6"),
            ("middle",2,"과학","물질의 특성","밀도", "1"),
            ("middle",3,"수학","이차방정식","두 자연수", "2"),
            ("middle",3,"역사","사료 읽기","회고록", "기록 시점"),
            ("high",1,"공통수학1","이차방정식","α²", "13"),
            ("high",1,"공통수학2","직선의 방정식","거리", "11/5"),
            ("high",1,"통합과학1","물질의 규칙성","3주기", "11"),
            ("high",2,"대수","삼각함수","해의 개수", "2"),
            ("high",2,"미적분Ⅰ","다항함수의 미분","접선","-32"),
            ("high",3,"미적분Ⅱ","수열의 극한","극한", "3"),
            ("high",3,"확률과 통계","확률","적어도", "1"),
            ("high",3,"기하","평면벡터","수직", "2"),
        )
        for level,grade,subject,unit,term,answer in fixtures:
            with self.subTest(subject=subject,unit=unit):
                p=request(level=level,grade=grade,subject=subject,unit=unit,content=unit,count=1,difficulty="고난도")
                q=questions(generate_exam(ExamRequest(**p.model_dump(),choice_count=0,short_count=0)))[0]
                self.assertIn(term,q["question"])
                if re.fullmatch(r"-?\d+(?:/\d+)?",answer):
                    self.assertEqual(q["answer"],answer)
                else:
                    self.assertIn(answer,q["answer"])
                self.assertEqual(q["kind"],"서술형")
                self.assertTrue(q["explanation"] and q["objective"])
                self.assertEqual(sum(map(int,re.findall(r"(\d+)%",q["rubric"]))),100)
                if level=="elementary":
                    self.assertNotRegex(q["question"],"이차방정식|미분|전제|우열|최적해|시적 화자")

    def test_all_tiers_default_size(self):
        for level in ("elementary","middle","high"):
            used=set()
            for row in catalogue(level):
                key=(row["subject"],row["unit"],row["content"])
                if key in used:
                    continue
                used.add(key)
                for tier in TIERS:
                    with self.subTest(level=level,key=key,tier=tier):
                        p=request(level=level,difficulty=tier,count=20,**{k:v for k,v in row.items() if k in WorksheetRequest.model_fields})
                        self.assertEqual(len(questions(generate(p))),20)
                        exam=questions(generate_exam(ExamRequest(**p.model_dump(),choice_count=15,short_count=3)))
                        self.assertEqual(sum(q["points"] for q in exam),100)
                        self.assertEqual(len(exam),20)


    def test_ai_scope(self):
        seen=[]
        def mock(messages):
            seen.append(json.loads(messages[1]["content"].split("\n",1)[1]))
            return fake(dict(question="직각보다 25° 큰 각은 몇 도인가요?",answer="115°",explanation="90° + 25° = 115°"))(None)
        result=generate(request(count=1,ai=True,variation=4),backend=mock)
        self.assertTrue(questions(result)[0]["verified"])
        self.assertIn("[4수03-02]",seen[0]["출제 범위"]["standard"])
        self.assertFalse(seen[0]["출제 범위"]["선행학습 허용"])


class IndependentMathTests(unittest.TestCase):
    """공식 해답, 출제 함수의 내부 수치, 앱의 검산 함수를 정답 기준으로 사용하지 않는다."""
    def setUp(self):
        self.stems=set()

    def check(self,q,expected):
        self.assertNotIn(q["question"],self.stems)
        self.stems.add(q["question"])
        value = q["choices"][int(q["answer"])-1] if q.get("choices") else q["answer"]
        self.assertEqual(Fraction(value.removesuffix("°")),expected,q["question"])

    def test_angles_640(self):
        for level,tier in enumerate(TIERS):
            p = request(count=80,difficulty=tier)
            for i,q in enumerate(questions(generate(p))):
                k=i%4
                v=[int(x) for x in re.findall(r"(\d+)°",q["question"])]
                x=v[0]
                if level==0:
                    expected = (min(v) if k==0 else max(v) if k==1 else 180-v[2] if k==2 else x-90)
                elif level==1:
                    expected = (90+x if k==0 else 180-v[1] if k==1 else 90-x if k==2 else sum(v))
                elif level==2:
                    expected = (180-sum(v) if k<2 else sum(v)-2*v[1] if k==2 else abs(2*x-90))
                elif level==3:
                    expected = (180-sum(v) if k!=2 else max(v)-min(v))
                elif level==4:
                    expected = ((180-x)//2 if k<2 else abs(2*x-90) if k==2 else (360-sum(v))//2)
                elif level==5:
                    expected = ((180-x+v[1])//2 if k==0 else (360-sum(v))//2 if k==1 else v[1]-v[2] if k==2 else (360-x)//3)
                elif level==6:
                    expected = (60 if k%2==0 else 90) + (-x if k<2 else x)
                else:
                    expected = ((180-x)//2+1 if k<2 else (179-x)//2)
                self.assertTrue(q["verified"],q)
                self.check(q,expected)
        self.assertEqual(len(self.stems),640)

    def test_sequences_560(self):
        for level,tier in enumerate(TIERS):
            p = request(level="high",grade=2,subject="대수",unit="등차수열",content="일반항, 공차, 수열의 합",count=70,difficulty=tier)
            for q in questions(generate(p)):
                v=list(map(int,re.findall(r"-?\d+",q["question"])))
                if level==0:
                    a,d,n=v
                    expected = list(range(a,a+d*n,d))[-1]
                elif level==1:
                    a,b,c=v
                    expected = c-b
                elif level==2:
                    a,b,c,n=v
                    expected = sum(range(a,a+n*(c-b),c-b))
                elif level==3:
                    _,a,n,b=v
                    expected = a-(b-a)//(n-2)
                elif level==4:
                    _,a,_,b,n=v
                    d=(b-a)//2
                    expected = sum(range(a-d,a-d+d*n,d))
                elif level==5:
                    a,d,target=v
                    expected = list(accumulate(range(a,a+30*d,d))).index(target)+1
                elif level==6:
                    a,d=v
                    expected = max(accumulate(range(a,-10,d)))
                else:
                    _,a,b,_ = v
                    # 공차 2인 실제 수열을 구성하여 부분합이 0이 되는 위치를 찾는다.
                    sums=list(accumulate(range(1-a-b,500,2)))
                    self.assertEqual(sums[a-1],sums[b-1])
                    expected=sums.index(0)+1
                self.check(q,expected)
        self.assertEqual(len(self.stems),560)

    def test_fraction_exam_242(self):
        for grade,(unit,content) in ((4,ADD),(6,PRODUCT)):
            p=request(grade=grade,unit=unit,content=content,count=121,difficulty="기초")
            data=generate_exam(ExamRequest(**p.model_dump(),choice_count=121,short_count=0))
            for q in questions(data):
                x,op,y=re.search(r"(\d+(?:/\d+)?) ([+×÷-]) (\d+(?:/\d+)?)",q["question"]).groups()
                a,b=Fraction(x),Fraction(y)
                expected={"+":a+b,"-":a-b,"×":a*b,"÷":a/b}[op]
                self.assertEqual(sum(Fraction(v)==expected for v in q["choices"]),1)
                self.check(q,expected)
        self.assertEqual(len(self.stems),242)

    def test_middle_high_200(self):
        for unit in ("일차방정식","이차방정식","일차함수","확률","삼각함수","다항함수의 미분","평면벡터","수열의 극한"):
            high = unit in {"삼각함수","다항함수의 미분","평면벡터","수열의 극한"}
            p=request(level="high" if high else "middle",grade=3,unit=unit,content="함숫값",count=25,difficulty="기초")
            for q in questions(generate(p)):
                v=list(map(int,re.findall(r"-?\d+",q["question"])))
                if unit=="일차방정식":
                    a,b,c=v
                    expected=next(n for n in range(-50,50) if n*a+b==c)
                elif unit=="이차방정식":
                    a,b,_=v
                    expected=next(n for n in range(1,100) if n*n+a*n==b)
                elif unit=="일차함수":
                    a,b,x=v
                    expected=sum([a]*x)+b
                elif unit=="확률":
                    expected=Fraction(v[0],sum(v))
                elif unit=="삼각함수":
                    expected=round(math.sin(v[0]*math.pi/v[1]))
                elif unit=="다항함수의 미분":
                    a,b,x=v
                    f=lambda n:a*n*n+b*n
                    expected=Fraction(f(x+1)-f(x-1),2)
                elif unit=="평면벡터":
                    a,b,c,d=v
                    expected=a*c+b*d
                else:
                    a,b,c=v
                    self.assertLess(abs(b),c)
                    expected=round(a+(b/c)**100)
                self.check(q,expected)
        self.assertEqual(len(self.stems),200)


if __name__ == "__main__":
    unittest.main()
