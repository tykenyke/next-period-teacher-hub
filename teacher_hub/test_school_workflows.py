"""공개 원자료 재생과 가상 입력. 네트워크 및 유료 AI를 사용하지 않는다."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

from pydantic import ValidationError
import neis
from school import Form, RosterRequest, Task, build, roster
from services import run


class SchoolWorkflows(TestCase):
    def setUp(self):
        neis._CACHE.clear()
        self.addCleanup(neis._CACHE.clear)
        self.ref = json.loads((neis.ROOT/"data/gyodong_regression.json").read_text(encoding="utf8"))
        self.target = {"mode":"neis","level":"elementary","school_id":self.ref["school_id"],
                       "grade":4,"room":"1","start":self.ref["start"],"end":self.ref["end"]}

    def fixture(self, endpoint, query):
        self.assertEqual(query["SD_SCHUL_CODE"], self.target["school_id"].split("-")[1])
        rows = self.ref["rows"].get(endpoint,[])
        return rows,"ok" if rows else "empty"

    def test_gyodong_replay(self):
        p=Task(**self.target,scope=["1","2"])
        with patch("neis._call",side_effect=self.fixture):
            d=build(p)
            r=run(p)
        self.assertEqual([x["amount"] for x in r["sections"][0]["items"]],[8,7])
        self.assertEqual(r["stats"][1:],[["공통 후보","7차시"],["반별 차이","1차시"]])
        self.assertEqual(d["semesters"],["1"])
        self.assertEqual(d["terms"]["1"],{"first":"2026-04-13","last":"2026-04-24"})
        self.assertEqual(len(d["excluded"]),16)
        self.assertEqual({x["day"] for x in d["excluded"]},{"2026-04-18"})
        self.assertEqual({x["room"] for x in d["excluded"]},{"1","2"})
        self.assertEqual(d["sources"]["elsTimetable"]["closed_slots"],16)
        self.assertNotIn("시간표 16건은 수업 정보가", r["plain"])
        self.assertNotIn("elsTimetable",r["plain"])
        self.assertTrue(all(x["impact"] and x["reason"] for x in d["excluded"]))

    def test_declared_mixed_class_names(self):
        p=RosterRequest(level="elementary",school_id=self.target["school_id"],grade=4,start="2027-01-02")
        with patch("neis._call",return_value=([{"CLASS_NM":x} for x in ["햇살2","A","10","2","2"]],"ok")) as fn:
            self.assertEqual(roster(p)["classes"],["2","10","A","햇살2"])
            self.assertEqual(roster(p)["year"],"2026")
            fn.assert_called_once()
            roster(p,True)
            self.assertEqual(fn.call_count,2)
        with self.assertRaises(ValueError):
            roster(p.model_copy(update={"level":"high"}))

    def test_weekday_gap_and_real_lesson_on_closed_date_are_preserved(self):
        self.ref["rows"]["elsTimetable"].extend([
            dict(ALL_TI_YMD="20260415",CLASS_NM="1",PERIO="9",ITRT_CNTNT=""),
            dict(ALL_TI_YMD="20260418",CLASS_NM="1",PERIO="9",ITRT_CNTNT="수학")])
        with patch("neis._call",side_effect=self.fixture):
            d=build(Task(**self.target),True)
        meta=d["sources"]["elsTimetable"]
        self.assertEqual((meta["closed_slots"],meta["invalid"]),(16,1))
        self.assertEqual([x["day"] for x in d["excluded"] if not x.get("category")],["2026-04-15"])
        self.assertTrue(any(r["day"]=="2026-04-18" and r["hold"] for r in d["lessons"]))

    def test_long_timetable_whole_leap_year(self):
        ranges=[]
        def fake(api,q):
            if api=="elsTimetable":
                a=date.fromisoformat(q["TI_FROM_YMD"])
                b=date.fromisoformat(q["TI_TO_YMD"])
                self.assertLess((b-a).days,31)
                ranges.append((a,b))
            return [],"empty"
        with patch.object(neis,"_call",side_effect=fake):
            d=build(Form(**{**self.target,"start":"2027-03-01","end":"2028-02-29"}))
            self.assertEqual(len(ranges),12)
            self.assertEqual(ranges[0][0],date(2027,3,1))
            self.assertEqual(ranges[-1][1],date(2028,2,29))
            self.assertTrue(all(a[1]+timedelta(days=1)==b[0] for a,b in zip(ranges,ranges[1:])))
            self.assertEqual(d["sources"]["elsTimetable"]["status"],"empty")
            self.assertEqual(d["classes"],["1"])
            self.assertFalse(d["lessons"])

    def test_partial_response_not_silent(self):
        p=Form(**{**self.target,"end":"2026-09-30"})
        def fake(endpoint,query):
            if endpoint=="elsTimetable" and query["TI_FROM_YMD"]>"20260413":
                return [],"busy"
            return self.fixture(endpoint,query)
        with patch("neis._call",side_effect=fake):
            d=build(p)
        self.assertEqual(d["sources"]["elsTimetable"]["missing"]["start"],"2026-05-14")
        self.assertIn("일부 기간 누락"," ".join(d["warnings"]))
        self.assertEqual(d["sources"]["elsTimetable"]["status"],"partial")

    def test_cache_concurrent_queries(self):
        p=Form(**self.target)
        calls=[]
        def fake(api,query):
            calls.append(api)
            time.sleep(.02)
            return self.fixture(api,query)
        with patch("neis._call",side_effect=fake), ThreadPoolExecutor(max_workers=4) as pool:
            ds=list(pool.map(build,[p]*4))
        self.assertEqual(len(calls),3)
        self.assertEqual(len({x["fetched"] for x in ds}),1)
        self.assertFalse(neis._IN_FLIGHT)

    def test_last_success_is_not_other_school(self):
        p=Form(**self.target)
        with patch("neis._call",side_effect=self.fixture):
            first=build(p)
        with patch("neis._call",return_value=([],"network")):
            old=build(p,fresh=True)
            other=build(p.model_copy(update={"grade":5}),fresh=True)
        self.assertTrue(first["lessons"])
        self.assertFalse(old["lessons"] or old["events"])
        self.assertEqual(build(p)["sources"]["elsTimetable"]["status"],"network")
        self.assertIn("조회 실패",old["warnings"][0])
        self.assertFalse(other["lessons"])
        self.assertNotIn("stale",other)
        with self.assertRaises(ValueError):
            build(p.model_copy(update={"school_id":"B10-0000001"}),public=old)

    def test_duplicate_and_conflicting_periods(self):
        rows=self.ref["rows"]["elsTimetable"]
        rows.extend([rows[0],dict(rows[0],ITRT_CNTNT="다른 교과")])
        with patch("neis._call",side_effect=self.fixture):
            d=build(Form(**self.target))
        self.assertEqual(d["sources"]["elsTimetable"]["duplicates"],1)
        self.assertTrue(any("중복" in " ".join(x["hold"]) for x in d["lessons"]))

    def test_calendar_does_not_restore_earlier_results(self):
        def month():
            return neis.month_schedule("elementary","B10-7132117",4,"2027-01",True)
        with patch("neis._call",return_value=([{"AA_YMD":"20270102","EVENT_NM":"변경"}],"ok")):
            self.assertEqual([e["title"] for e in month()["events"]],["변경"])
        for status in ("upstream","network","busy","empty"):
            with patch("neis._call",return_value=([],status)):
                result=month()
                self.assertEqual(result["events"],[])
                self.assertEqual(result["sources"]["SchoolSchedule"]["status"],status)

    def test_no_school_specific_fallback(self):
        for level,school_id,grade in [("elementary","B10-7132117",6),("middle","C10-7171010",2),("high","D10-7240054",2)]:
            p=Task(level=level,mode="neis",school_id=school_id,grade=grade,room="3",
                   subject="수학",start="2026-12-01",end="2027-01-15",include_meals=True)
            with self.subTest(school=school_id),patch("neis._call",return_value=([],"upstream")) as calls:
                d=build(p,True)
                self.assertFalse(d["lessons"] or d["events"] or d["meals"])
                self.assertTrue(all(m["status"]=="upstream" for m in d["sources"].values()))
                r=run(p)
                self.assertEqual(calls.call_count,7)
                self.assertNotIn("보관본",r["plain"])
                self.assertEqual(r["stats"][1][1],"미확인")
                self.assertFalse(roster(RosterRequest(level=level,school_id=school_id,grade=grade,start=p.start),True)["classes"])

    def test_fresh_request_supersedes_success_even_if_empty(self):
        p=Task(**self.target,include_meals=True)
        with patch("neis._call",side_effect=self.fixture):
            self.assertTrue(build(p,True)["lessons"])
        with patch("neis._call",return_value=([],"empty")) as calls:
            d=build(p,True)
            self.assertFalse(d["lessons"] or d["events"] or d["meals"])
            self.assertTrue(all(s["status"]=="empty" for s in d["sources"].values()))
            self.assertEqual(calls.call_count,4)

    def test_new_month_failure_never_fills_with_previous_response(self):
        p=Task(**{**self.target,"end":"2026-05-15"})
        def days(api,q):
            if api!="elsTimetable":
                return [],"empty"
            return [dict(ALL_TI_YMD=q["TI_FROM_YMD"],CLASS_NM="1",PERIO="2",ITRT_CNTNT="수학")],"ok"
        with patch("neis._call",side_effect=days):
            self.assertEqual(len(build(p,True)["lessons"]),2)
        def mixed(api,q):
            if q.get("TI_FROM_YMD")=="20260413":
                return [],"network"
            return days(api,q)
        with patch("neis._call",side_effect=mixed):
            d=build(p,True)
            self.assertEqual([x["day"] for x in d["lessons"]],["2026-05-14"])
            self.assertEqual(d["sources"]["elsTimetable"]["missing"]["end"],"2026-05-13")
            self.assertIn("누락된 기간",run(p)["caption"])

    def test_later_slices_survive_unrecoverable_first_slice(self):
        p=Task(**{**self.target,"end":"2026-06-14"},subject="수학")
        def mixed(api,q):
            if api=="elsTimetable" and q["TI_FROM_YMD"]=="20260514":
                return [dict(ALL_TI_YMD="20260514",CLASS_NM="1",PERIO="3",ITRT_CNTNT="수학")],"ok"
            return [],"upstream"
        with patch("neis._call",side_effect=mixed):
            d=build(p,True)
            self.assertEqual([x["day"] for x in d["lessons"]],["2026-05-14"])
            t=d["sources"]["elsTimetable"]
            self.assertEqual(t["status"],"partial")
            self.assertEqual([g["start"] for g in t["missing_ranges"]],["2026-04-13","2026-06-14"])
            self.assertIn("일부 기간 누락"," ".join(d["warnings"]))
            self.assertEqual(run(p)["stats"][1][1],"1차시")

    def test_meal_overview_and_week(self):
        self.ref["rows"]["mealServiceDietInfo"]=[dict(MLSV_YMD="20260413",MMEAL_SC_CODE="2",DDISH_NM="쌀밥<br/>오이(3.4)")]
        with patch("neis._call",side_effect=self.fixture):
            p=Task(**self.target,include_meals=True,service="week")
            d=build(p)
            self.assertEqual(d["meals"],[{"day":"2026-04-13","meal":"중식","dishes":["쌀밥","오이"]}])
            self.assertIn("쌀밥",run(p)["letter"])
            self.assertNotIn("쌀밥",run(p.model_copy(update={"include_meals":False}))["letter"])


class Documents(TestCase):
    def notice(self,text,**kwargs):
        return run(Task(service="notice",text=text,**kwargs))

    def test_event_before_submission(self):
        for sep in ("\n"," ",", "):
            text="행사일 2026년 4월 16일"+sep+"참가 동의서 제출 기한 2026년 4월 20일"
            r=self.notice(text)
            bad=[x for x in r["issues"] if x["level"]=="bad"]
            self.assertEqual(len(bad),1)
            self.assertIn("행사 이후",bad[0]["label"])
            self.assertIn("4일 늦습니다",bad[0]["reason"])
            self.assertIn("수정 필요",r["title"])
            self.assertFalse(bad[0]["replacement"])

    def test_no_event_report_false_alarm(self):
        for text in ["행사일 4월 16일\n참가 동의서 제출 4월 15일","행사일 4월16일\n행사 결과 보고서 제출 4월20일",
                     "사전 동의서 제출 기한 4월 17일\n행사일 4월 17일"]:
            self.assertNotIn("행사 이후 제출",self.notice(text)["plain"])

    def test_invalid_application_period(self):
        for text in ["신청 4월 18일~16일","신청 시작일 4/18, 종료일 4/16","접수 기간 4.18 ~ 4.16"]:
            self.assertIn("신청 시작일·종료일 역전",self.notice(text)["plain"])

    def test_invalid_time(self):
        for value in ["15:30~12:20","오후 3시 ~ 오후 1시","오후 3시 30분부터 2시까지"]:
            self.assertIn("시각 역전",self.notice(value)["plain"])
        self.assertNotIn("시각 역전",self.notice("오전 11시~오후 1시")["plain"])
        self.assertIn("시각 표기 오류",self.notice("24:65~25:01")["plain"])

    def test_overlap_and_wrong_grade(self):
        v=self.notice("대상 3학년\n행사일 4월 16일 2교시",mode="manual",
                      manual_events="2026-04-16|재량휴업일|전체",manual_lessons="2026-04-16|1|2|음악")
        for s in ("휴업일과 행사 겹침","교시 충돌","대상 학년 확인"):
            self.assertIn(s,v["plain"])

    def test_changed_deadline_and_teacher_override(self):
        for text in ["4월 17일 제출 기한을 4월 21일로 연장합니다.",
                     "제출 기한 기존 4월 17일 → 변경 4월 21일",
                     "2학년 담임 제출 4월 17일, 정정 4월 21일"]:
            p=Task(service="memo",text=text)
            r=run(p)
            self.assertEqual([x["role"] for x in r["deadlines"]],["변경 전","변경 후"])
            self.assertEqual(r["deadline"],"2026-04-21")
            self.assertEqual(r["collect"],"2026-04-20")
            self.assertEqual(run(p.model_copy(update={"anchor":date(2026,4,22)}))["deadline"],"2026-04-22")

    def test_multiple_deadlines_remain_unconfirmed(self):
        p=Task(service="memo",text="행사일 4월 23일\n학교 제출 4월 17일\n교육청 제출 4월 21일")
        r=run(p)
        self.assertEqual([x["role"] for x in r["deadlines"]],["행사","기한","기한"])
        self.assertIsNone(r["deadline"])
        self.assertIn("직접 선택",r["plain"])

    def test_memo_impossible_ranges_and_days(self):
        for text in ("신청 기간 4월 21일 ~ 4월 17일", "신청 마감 4월 17일(목)", "제출 기한 4월 31일"):
            r=run(Task(service="memo",text=text))
            self.assertIsNone(r["deadline"])
            self.assertIsNone(r["collect"])
            self.assertIn("보류",r["plain"])

    def test_week_filters_earlier_dates_in_all_fields(self):
        p=Task(service="week",anchor="2026-04-20",text="4월 14일: 물\n4월 21일 체육복",
               supplies="4/14 색연필",homework="4월 15일 숙제",assessment="2026.04.18 읽기")
        for style in ("간략형","표준형","상세형"):
            result=run(p.model_copy(update={"week_style":style}))
            self.assertEqual(len(result["outside"]),4)
            self.assertIn("안내 기간 밖"," ".join(result["warnings"]))
            self.assertIn("체육복",result["letter"])
            for s in ("4월 14일","색연필","4월 15일","읽기"):
                self.assertNotIn(s,result["letter"])

    def test_invalid_leap_date_not_in_week(self):
        p=Task(mode="manual",start="2027-02-26",end="2027-03-01",service="week",text="2027년 2월 29일 과제")
        self.assertFalse(run(p)["letter"])
        self.assertTrue(run(p)["outside"])

    def test_no_personal_data_sent(self):
        for text in ["학번: 00000", "김가람 학생에게 전달", "자택: 가상시 가상구 예시길 11","010-0000-0000"]:
            sent=[]
            r=run(Task(service="notice",text=text,ai=True),backend=lambda _:sent.append(True))
            self.assertFalse(sent)
            self.assertTrue(any(x["replacement"]=="[가림]" for x in r["issues"]))
            self.assertFalse(run(Task(service="week",supplies=text))["letter"])

    def test_manual_events_are_checked_before_ai(self):
        sent=[]
        task=Task(service="week",mode="manual",manual_events="2026-04-14|김가람 학생 면담|전체",ai=True)
        result=run(task,backend=lambda _:sent.append(True))
        self.assertFalse(sent)
        self.assertEqual(result["ai"],"sensitive")
        self.assertFalse(result["letter"])

    def test_spelling_and_weekday_offsets(self):
        text="📌 4월 16일(수)에 신청할수있습니다. 몇일인가요?"
        r=self.notice(text)
        edits=[i for i in r["issues"] if i["replacement"]]
        self.assertEqual({x["replacement"] for x in edits},{"4월 16일(목)","할 수 있","며칠"})
        for issue in edits:
            self.assertTrue(text.startswith(issue["raw"],issue["start"]))

    def test_week_only_relevant_notes_sent_to_fake_ai(self):
        sent=[]
        def backend(messages):
            sent.append(messages[1]["content"])
            return json.dumps({"opening":"안녕하세요.","closing":"감사합니다.","focus_ids":[],"reminders":[]})
        r=run(Task(service="week",ai=True,anchor="2026-04-20",text="4월 14일 색연필\n4/21 교복"),backend=backend)
        self.assertEqual(r["ai"],"ok")
        self.assertNotIn("색연필",sent[0])
        self.assertIn("교복",sent[0])
