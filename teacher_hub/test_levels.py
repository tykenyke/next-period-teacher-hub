"""초등/중등 분리와 월별 학사일정, 교사 업무의 로컬 회귀 검사."""
from datetime import date
import json
from unittest import TestCase, main
from unittest.mock import patch
from fastapi.testclient import TestClient

import neis
import sample_elementary
from school import Form, Task, build
from services import grade_targets, run
from serve import app


class Levels(TestCase):
    def setUp(self):
        neis._CACHE.clear()
        self.client = TestClient(app)
        self.headers = {"x-teacher-client":"local"}
        self.elementary = next(iter(neis.school_index("elementary")))
        self.middle = next(iter(neis.school_index("middle")))

    def post(self, which, **data):
        return self.client.post("/api/"+which, json=data, headers=self.headers)

    def test_separate_registries(self):
        for level, max_grade in neis.MAX_GRADE.items():
            data = self.client.get("/api/info?level="+level).json()
            self.assertEqual(data["max_grade"], max_grade)
            self.assertEqual(data["timetable"], neis.TIMETABLE[level])
            items = data["registry"]["schools"]
            self.assertEqual({x["office"] for x in items}, set(neis.OFFICES))
            self.assertEqual(len(items), len({x["id"] for x in items}))
            self.assertTrue(all(x["kind"].endswith(neis.LEVELS[level]) for x in items))

    def test_bad_level(self):
        self.assertEqual(self.client.get("/api/info?level=other").status_code, 422)
        self.assertEqual(self.post("context", mode="manual", grade=4, level="middle").status_code, 422)
        self.assertEqual(self.post("context", mode="manual", grade=7, level="elementary").status_code, 422)
        with patch.object(neis, "_call") as api:
            for sid, level in [(self.elementary,"middle"),(self.middle,"elementary")]:
                self.assertEqual(self.post("context", mode="neis", school_id=sid, level=level).status_code,400)
                self.assertEqual(self.post("calendar", school_id=sid, level=level, grade=2, month="2026-04").status_code,400)
            api.assert_not_called()

    def test_demo(self):
        for lvl, grade, title in [("elementary",4,"독서 나눔"),("middle",2,"과학 탐구 발표회")]:
            d = build(Form(level=lvl))
            self.assertEqual(d["grade"],grade)
            self.assertEqual(d["school"]["name"], "예시"+neis.LEVELS[lvl])
            self.assertEqual(set(d["sources"]), set(neis.sources_for(lvl)))
            self.assertIn(title, run(Task(level=lvl, service="week"))["letter"])

    def test_manual_six_grades(self):
        d=build(Form(level="elementary",mode="manual",grade=6,manual_events=
                     "2026-04-14|모둠 체험|4, 6\n2026-04-15|전교 행사|전체\n2026-04-16|운동회|3,5\n2026-04-17|도서관|미정"))
        self.assertEqual([x["applies"] for x in d["events"]], ["yes","yes","no","unknown"])
        self.assertEqual(d["events"][1]["grades"], [1,2,3,4,5,6])
        with self.assertRaises(ValueError):
            build(Form(mode="manual",manual_events="2026-04-14|음악회|4"))
        self.assertEqual(grade_targets("4~6학년, 1·2학년"), {1,2,4,5,6})
        self.assertEqual(grade_targets("2026학년도 6학년"), {6})
        self.assertEqual(grade_targets("2026학년도 1부"),set())

    def test_sixth_grade_and_empty_flags(self):
        base={"AA_YMD":"20260412","EVENT_NM":"진로 체험","SIX_GRADE_EVENT_YN":"Y",
              "FR_GRADE_EVENT_YN":"N","EVENT_CNTNT":"학교 강당"}
        for g,expect in [(6,"yes"),(4,"no"),(5,"unknown")]:
            with self.subTest(grade=g):
                events, bad=neis._events([base,{"AA_YMD":"잘못된 날짜","EVENT_NM":"기타"}],g,"elementary")
                self.assertEqual(bad,1)
                self.assertEqual(events[0]["applies"],expect)
                self.assertEqual(events[0]["grades"],[6])
                self.assertEqual(events[0]["note"],"학교 강당")
        self.assertEqual(neis._events([base],2,"middle")[0][0]["grades"],[])
        all_n={**base,**{flag:"N" for flag in neis.ALL_FLAGS}}
        self.assertEqual(neis._events([all_n],4,"elementary")[0][0]["applies"],"unknown")

    def test_timetable_routing(self):
        for kind,sid,n in [("elementary",self.elementary,6),("middle",self.middle,3)]:
            with patch.object(neis,"_call",return_value=([],"empty")) as fn:
                d=neis.window(sid,n,date(2026,1,20),date(2026,1,31),level=kind)
            calls={args.args[0]:args.args[1] for args in fn.call_args_list}
            self.assertEqual(set(calls),set(neis.sources_for(kind)))
            self.assertEqual(calls["classInfo"]["AY"],"2025")
            self.assertEqual(calls[neis.TIMETABLE[kind]]["GRADE"],str(n))
            self.assertEqual(d["level"],kind)

    def test_calendar_leap_month_cache_and_force(self):
        row={"AA_YMD":"20280229","EVENT_NM":"봄 준비","FIV_GRADE_EVENT_YN":"Y",
             "SIX_GRADE_EVENT_YN":"N","LOAD_DTM":"20271202"}
        args=dict(level="elementary",school_id=self.elementary,grade=5,month="2028-02")
        with patch.object(neis,"_call",return_value=([row],"ok")) as fn:
            res=self.post("calendar",**args)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json()["events"][0]["applies"],"yes")
            self.assertEqual(fn.call_args.args[0],"SchoolSchedule")
            self.assertEqual(fn.call_args.args[1]["AA_TO_YMD"],"20280229")
            self.post("calendar",**args)
            self.assertEqual(fn.call_count,1)
            self.post("calendar?fresh=true",**args)
            self.assertEqual(fn.call_count,2)
            self.assertEqual(self.post("calendar",**{**args,"grade":6}).json()["events"][0]["applies"],"no")
            self.assertEqual(fn.call_count,3)

    def test_calendar_error_and_empty_distinct(self):
        args=dict(level="middle",school_id=self.middle,grade=1,month="2026-12")
        with patch.object(neis,"_call",side_effect=[([], "network"),([], "empty")]) as fn:
            for expected in ["network","empty"]:
                result=self.post("calendar",**args).json()
                self.assertEqual(result["sources"]["SchoolSchedule"]["status"],expected)
                self.assertEqual(result["events"],[])
            self.assertEqual(fn.call_count,2)
        for bad in ("2026-00","2025-13","2025-1","not-a-date"):
            self.assertEqual(self.post("calendar",**{**args,"month":bad}).status_code,422)

    def test_all_examples(self):
        docs={d["school"]["id"]:d for d in sample_elementary.load()}
        cases=json.loads((neis.ROOT/"web"/"elementary-presets.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases),25)
        for num,p in cases.items():
            with self.subTest(num=num):
                t=Task(**p)
                self.assertEqual(t.level,"elementary")
                r=run(t,public=docs[t.school_id])
                self.assertEqual(r["ai"],"local")
                self.assertGreater(len(r["sections"]),0)
                if num=="N04":self.assertIn("다른 학년",r["plain"])
                if num=="W01":self.assertNotIn("독서교실",r["letter"])

    def test_langchain_all_services_both_levels(self):
        for lvl in ("elementary","middle"):
            for kind in ("plan","concept","memo","notice","week"):
                with self.subTest(lvl=lvl,kind=kind):
                    messages=[]
                    text={"plan":"","concept":"5입니다.","memo":"확인서 제출은 4월 21일까지입니다.",
                          "notice":"현장체험학습은 4월 16일입니다.","week":"책을 준비해 주세요."}[kind]
                    def answer(prompt):
                        messages.append(prompt)
                        data={"plan":dict(core=["함께 세어 보기"],extension="다른 수 찾기",caution="교구 확인"),
                              "concept":dict(judgements=[dict(number=1,verdict="핵심 이해",reason="합을 구함")],
                                    reteach="블록을 세어 봐요.",support="1+1",standard="1+2",stretch="1+3",
                                    check="2+2",solution="2, 3, 4, 4"),
                              "notice":dict(mentions=[dict(number=1,role="행사",title="현장체험학습",
                                                         grade_quote="",quote=text,question="")]),
                              "memo":dict(scope="확인 필요",audience="",deliverable="확인서",deadline_index=1,quote=text,todo=[]),
                              "week":dict(opening="안녕하세요.",focus_ids=[],reminders=[text],closing="감사합니다.")}
                        return json.dumps(data[kind],ensure_ascii=False)
                    p=Task(service=kind,level=lvl,ai=True,required=1,topic="2+3을 계산합니다.",text=text)
                    r=run(p,backend=answer)
                    self.assertEqual(r["ai"],"ok")
                    self.assertEqual(len(messages),1)
                    self.assertIn("한국 "+neis.LEVELS[lvl]+" 교사",messages[0][0]["content"])
                    self.assertNotIn("예시"+neis.LEVELS[lvl],messages[0][1]["content"])


if __name__=="__main__":
    main()
