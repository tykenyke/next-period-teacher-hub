"""고등학교 통합, 난이도, 대량 출제를 실제 유료 호출 없이 검사한다."""
from collections import Counter
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from pydantic import ValidationError
import neis
from exams import ADD, EXAMPLES, PRODUCT, SEQUENCE, ExamRequest, generate_exam, subject_style
from school import Form, Task, build
from services import run
from worksheets import AI_BATCH, TIERS, WorksheetRequest, generate


def settings(**changes):
    return dict(dict(level="high", grade=2, subject="대수", unit=SEQUENCE[0], content=SEQUENCE[1],
                     difficulty="혼합", pages=1, count=121), **changes)


def flatten(data):
    return [q for group in data["sheets"] for q in group]


class HighSchoolTests(unittest.TestCase):
    def test_school_selection(self):
        registry = neis.school_index("high")
        self.assertEqual({s["office"] for s in registry.values()}, set(neis.OFFICES))
        self.assertTrue(all(s["kind"].endswith("고등학교") for s in registry.values()))
        self.assertEqual(neis.sources_for("high")[-1], "hisTimetable")
        self.assertNotIn("B10-7010083", neis.school_index("middle"))
        for grade in (1, 2, 3):
            self.assertEqual(WorksheetRequest(**settings(grade=grade)).grade, grade)
        with self.assertRaises(ValidationError):
            WorksheetRequest(**settings(grade=4))
        with self.assertRaises(ValidationError):
            Form(level="high", mode="manual", grade=4)

    def test_high_school_demo(self):
        d = build(Form(level="high"))
        self.assertIn("대수", d["subjects"])
        self.assertEqual(max(x["period"] for x in d["lessons"]), 7)
        self.assertTrue(any(x["applies"] == "no" for x in d["events"]))
        for service in ["plan", "week", "notice", "memo"]:
            task = Task(level="high", service=service, subject="대수", text="2026년 4월 16일에 진로 탐구 발표회가 열립니다.")
            self.assertTrue(run(task)["plain"])

    def test_department_and_room_only(self):
        def fake(endpoint, params):
            self.assertEqual(params["SD_SCHUL_CODE"], "7010083")
            if endpoint == "SchoolSchedule":
                return [], "empty"
            self.assertEqual(params["GRADE"], "2")
            rows = [dict(DDDEP_NM=name, CLASS_NM="1", ALL_TI_YMD="20260413", PERIO="2",
                         ITRT_CNTNT="대수") for name in ("경영과", "디자인과")]
            if endpoint == "hisTimetable":
                rows.append(dict(CLASS_NM=None, CLRM_NM="영어실", ALL_TI_YMD="20260413",
                                 PERIO="3", ITRT_CNTNT="영어Ⅰ"))
            return rows, "ok"

        with patch.object(neis, "_call", side_effect=fake):
            doc = neis._window(neis.school_index("high")["B10-7010083"], 2,
                               date(2026, 4, 13), date(2026, 4, 17), "high")
        self.assertEqual(doc["classes"], ["경영과 1", "디자인과 1"])
        self.assertEqual(len(doc["lessons"]), 2)
        self.assertEqual(doc["unassigned"][0]["location"], "영어실")
        self.assertEqual(doc["sources"]["hisTimetable"]["invalid"], 0)

    def test_casebook(self):
        path = Path(__file__).parent / "web"
        cases = json.loads((path / "high-presets.json").read_text(encoding="utf8"))
        book = (path / "high25.html").read_text(encoding="utf8")
        self.assertEqual(len({c["school_id"] for c in cases.values()}), 25)
        self.assertEqual({c["school_id"].split("-")[0] for c in cases.values()}, set(neis.OFFICES))
        self.assertEqual(Counter(c["service"] for c in cases.values()),
                         Counter(dict(plan=5, worksheet=5, notice=5, memo=5, week=5)))
        for key, task in cases.items():
            self.assertIn(task["school_id"], neis.school_index("high"))
            self.assertIn("level=high&amp;case="+key, book)
            if task["service"] == "worksheet":
                generate(WorksheetRequest(**{k:v for k,v in task.items() if k in WorksheetRequest.model_fields}))
            else:
                Task(**task)


class LargePaperTests(unittest.TestCase):
    def test_subjects_and_points(self):
        self.assertEqual([subject_style(x) for x in ("미적분Ⅰ","문학","세계사","물리학Ⅱ")],
                         ["수학","국어","사회","과학"])
        for subject, (unit, content) in [*EXAMPLES.items(), ("대수", SEQUENCE), ("수학", ADD), ("수학", PRODUCT)]:
            for tier in (*TIERS, "혼합"):
                with self.subTest(unit=unit, difficulty=tier):
                    p = ExamRequest(**settings(subject=subject, unit=unit, content=content, difficulty=tier),
                                    choice_count=70, short_count=50)
                    items = flatten(generate_exam(p))
                    self.assertEqual([q["number"] for q in items], list(range(1,122)))
                    self.assertEqual([q["kind"] for q in items], p.kinds)
                    self.assertEqual([q["difficulty"] for q in items], p.tiers)
                    self.assertTrue(all(q["points"] > 0 for q in items))
                    self.assertEqual(sum(Decimal(str(q["points"])) for q in items), 100)

    def test_no_fixed_count_or_page_limits(self):
        for level in neis.LEVELS:
            for subject, unit, content in [("대수",*SEQUENCE), ("국어","문학 감상","시적 화자")]:
                for count, pages in [(41,1), (302,11), (1001,20)]:
                    p = WorksheetRequest(**settings(level=level, subject=subject, unit=unit,
                                                   content=content, count=count, pages=pages))
                    data = generate(p)
                    self.assertEqual(len(data["sheets"]), pages)
                    self.assertEqual(len(flatten(data)), count)
                    self.assertEqual(set(p.tiers), set(TIERS))

    def test_vocabulary_reuse(self):
        p = ExamRequest(**settings(subject="영어",unit="낱말",content="dog:개,cat:고양이,fox:여우,ant:개미,bird:새"),
                        choice_count=90,short_count=25)
        for tier in (*TIERS,"혼합"):
            items = flatten(generate_exam(p.model_copy(update={"difficulty":tier})))
            self.assertEqual(len(items),121)
            self.assertTrue(all(len(set(q["choices"]))==5 for q in items[:90]))

    def test_progression_and_sequence_keys(self):
        first = [flatten(generate(WorksheetRequest(**settings(difficulty=t,count=1))))[0] for t in TIERS]
        self.assertEqual(len({q["question"] for q in first}), 8)
        self.assertEqual([q["answer"] for q in first], ["9","2","25","1","25","5","4","12"])

    def test_batched_ai_plan(self):
        for exam in [False, True]:
            seen = []
            def fake(messages):
                self.assertIn("고등학교", messages[0]["content"])
                self.assertIn("경시 수준", messages[0]["content"])
                query = json.loads(messages[1]["content"].split("\n",1)[1])
                start, n = query["시작 번호"], query["전체 문제 수"]
                self.assertLessEqual(n, AI_BATCH)
                seen.extend(query["문항 계획" if exam else "문항별 난이도"])
                output = []
                for i in range(start,start+n):
                    row = dict(question=f"제{i}항을 구하세요.", answer="1", explanation="일반항을 대입합니다.")
                    if exam:
                        row.update(material="", statements=[], choices=list("12345") if i<=21 else [])
                    output.append(row)
                return json.dumps({"questions":output},ensure_ascii=False)
            if exam:
                p = ExamRequest(**settings(ai=True,count=45), choice_count=21,short_count=18)
                result = generate_exam(p,backend=fake)
                self.assertEqual(seen, [f"{i+1}번 {k} {t}" for i,(k,t) in enumerate(zip(p.kinds,p.tiers))])
            else:
                p = WorksheetRequest(**settings(ai=True,count=45))
                result = generate(p,backend=fake)
                self.assertEqual(seen,p.tiers)
            self.assertEqual(len(flatten(result)),45)


if __name__ == "__main__":
    unittest.main()
