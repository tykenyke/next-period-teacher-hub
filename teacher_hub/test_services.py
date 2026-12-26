"""python -m unittest -v test_services  · 인터넷이나 유료 모델이 필요 없는 회귀 검사."""
from datetime import date
import json
from unittest import TestCase, main
from unittest.mock import patch

import neis
import pymupdf
from fastapi.testclient import TestClient

from language import resolve, Unavailable
from school import build, Form, Task
from serve import app
from services import run, extract_dates, needs_math_review, weekday_error

def direct(**kw):
    return Task(mode="manual", **kw)


def fake(**fields):
    return lambda _: json.dumps(fields,ensure_ascii=False)


class SchoolTests(TestCase):
    def test_national(self):
        values=list(neis.school_index().values())
        self.assertEqual(len(values),len(neis.registry()["schools"]))
        self.assertEqual(set(x["office"] for x in values),set(neis.OFFICES))
        self.assertIn("방송통신중학교",{x["kind"] for x in values})
        self.assertGreater(len([s for s in values if s["name"]=="삼성중학교"]),1)
        self.assertIn("N10-C035902",neis.school_index())

    def test_academic_year(self):
        self.assertEqual(neis.academic(date(2026,2,28)),"2025")
        self.assertEqual(neis.academic(date(2026,3,1)),"2026")
        with self.assertRaises(ValueError):
            neis.window("N10-C035902",1,date(2026,2,28),date(2026,3,1))

    def test_pages(self):
        with patch.object(neis,"_page",side_effect=[(1001,[{"GRADE":"2"}]*1000),(1001,[{"GRADE":"2"}])]) as call:
            self.assertEqual(len(neis.fetch("misTimetable",GRADE="2")),1001)
            self.assertEqual(call.call_count,2)

    def test_no_mixed_schools_or_partial_responses(self):
        for f in [(1,[{"SD_SCHUL_CODE":"2"}]),(50,[{"SD_SCHUL_CODE":"1"}])]:
            with patch.object(neis,"_page",return_value=f), self.assertRaises(neis.NeisError):
                neis.fetch("misTimetable",SD_SCHUL_CODE="1")

    def test_no_key(self):
        with patch.object(neis,"config",return_value={"NEIS_API_KEY":""}):
            rows,status=neis._call("SchoolSchedule",{})
            self.assertEqual((rows,status),([],"no_key"))

    def test_one_room(self):
        r=run(direct(manual_lessons="월 | 가 | 1 | 수학", room="가"))
        self.assertEqual(r["stats"][2][1],"비교 보류")
        self.assertEqual(r["stats"][1][1],"2차시")

    def test_held_not_double_counted(self):
        d=build(Form())
        d["lessons"] += [d["lessons"][0],dict(d["lessons"][0],subject="새 과목")]
        p=Form(mode="neis")
        combined=build(p,public=d)
        self.assertEqual(len(combined["lessons"]),180)
        self.assertIn("중복",combined["lessons"][0]["hold"][0])

    def test_grade_specific(self):
        p=direct(manual_lessons="2026-04-14|1|1|수학",manual_events="2026-04-14|현장체험학습|3")
        self.assertEqual(run(p)["stats"][1][1],"1차시")
        p.manual_events="2026-04-14|현장체험학습|2"
        self.assertEqual(run(p)["stats"][1][1],"0차시")

    def test_closed_day_in_subject(self):
        d=build(direct(manual_lessons="2026-04-18|가|1|토요휴업일"))
        self.assertTrue(d["lessons"][0]["hold"])
        self.assertNotIn("토요휴업일",d["subjects"])

    def test_missing_rows_not_zero(self):
        p=direct(manual_lessons="2026-04-14|1|1|수학\n2026-04-14|2|2|영어")
        self.assertEqual(run(p)["stats"][0][1],"1/2반")
        self.assertEqual(run(p)["stats"][1][1],"1차시")

    def test_repeat_date_precedence(self):
        p=direct(manual_lessons="월|1|1|수학\n2026-04-13|1|1|과학")
        d=build(p)
        self.assertEqual([x["subject"] for x in d["lessons"]],["과학","수학"])
        self.assertTrue(d["lessons"][1]["source"].endswith("반복"))

    def test_repeat_cannot_replace_registered_day(self):
        p=Form(manual_lessons="월|1|9|수학")
        self.assertFalse(any(x["period"]==9 for x in build(p)["lessons"]))

    def test_manual_correction(self):
        d=build(Form(manual_lessons="2026-04-13\t1\t1\t문학"))
        self.assertEqual(d["lessons"][0]["subject"],"문학")
        self.assertEqual(d["lessons"][0]["replaces"],["국어"])

    def test_invalid_teacher_data(self):
        for text in ["날짜|1|1|과학", "2026-04-30|1|3|수학","월|1|1|수학\n월|1|1|국어","월|1|0|국어"]:
            with self.assertRaises(ValueError):
                build(Form(mode="manual",manual_lessons=text))


class ServiceTests(TestCase):
    def test_example(self):
        self.assertEqual(run(Task())["stats"][2][1],"1차시")
        self.assertIn("현장체험학습",run(Task())["plain"])

    def test_tomorrow_only(self):
        p=direct(service="concept",topic="이유는?",text="모름",
            manual_lessons="월|1|2|수학\n화|1|2|수학\n화|1|3|수학\n목|1|4|수학\n수|2|2|수학")
        result=run(p)
        slots=result["sections"][0]["items"]
        self.assertEqual([s["tag"] for s in slots],["4/14(화) 2교시","4/16(목) 4교시"])

    def test_no_data(self):
        r=run(direct(service="concept",topic="이유는?",text="모름"))
        self.assertIn("일정 미확인",r["plain"])

    def test_notice_weekly_pii_excludes_distribution_file(self):
        r=run(Task(service="week",text="연락 010-0000-0000"))
        self.assertFalse(r["letter"])
        self.assertNotIn("010-0000-0000",r["plain"])

    def test_event_on_same_day(self):
        r=run(Task(service="concept",topic="질문",text="응답"))
        self.assertIn("과학 탐구 발표회",r["plain"])

    def test_other_room_not_silently_selected(self):
        original=build(Form())
        r=run(Task(mode="neis",service="concept",topic="문항",text="응답",room="하늘"),public=original)
        self.assertIn("일정 미확인",r["plain"])
        self.assertIn("다른 반의 시간표를 사용하지 않았습니다",r["plain"])

    def test_math_guard(self):
        p=Task(topic="일차함수",subject="수학")
        self.assertTrue(needs_math_review(p,["기울기가 양수, 음수, 0인 일차함수"]))
        self.assertFalse(needs_math_review(p,["기울기가 0이 아닌 일차함수"]))
        self.assertFalse(needs_math_review(p,["기울기가 0.2인 일차함수"]))

    def test_dates_and_ranges(self):
        items=extract_dates("2026. 3. 30. (월) ~ 4. 10. (금), 4월 13일~17일",date(2026,4,10))
        self.assertEqual([x["date"].day for x in items],[30,10,13,17])
        self.assertFalse(any(map(weekday_error,items)))

    def test_invalid_date_and_wrong_day(self):
        s=run(Task(service="notice",text="2월 30일(월)\n4월 16일(수)"))["plain"]
        self.assertIn("존재하지 않는",s)
        self.assertIn("목요일",s)

    def test_notice_single_neis_date(self):
        text = "3학년 현장체험학습은 2026년 4월 16일에 실시합니다.\n참가 동의서 제출 마감은 2026년 4월 15일입니다."
        sample = build(Form(level="elementary", mode="manual", grade=3))
        sample.update(mode="neis", fetched=neis.now(), classes=["1"], events=[
            dict(day="2026-04-17", title="현장체험학습", grades=[1,2,3,4,5,6], applies="yes", source="NEIS", kind="")])
        ai = fake(mentions=[dict(number=i+1, role=role, title=title, grade_quote="3학년" if not i else "",
                                 quote=text.splitlines()[i], question="")
                            for i,(role,title) in enumerate([("행사","현장체험학습"), ("제출","동의서 제출")])])
        for use_ai in (False,True):
            p = Task(level="elementary", mode="neis", grade=3, service="notice", text=text, ai=use_ai)
            r = run(p, public=sample, backend=ai)
            self.assertEqual(r["ai"], "ok" if use_ai else "local")
            first, deadline = r["sections"][0]["items"]
            self.assertEqual(first["tone"], "bad")
            self.assertEqual(first["tag"], "수정 필요")
            self.assertEqual(first["correction"]["replacement"], "2026년 4월 17일")
            self.assertIn("통신문 4월 16일(목) → 나이스 학사일정 4월 17일(금)",r["plain"])
            self.assertIn("하루 빠릅니다",r["plain"])
            self.assertNotIn("미등록·별칭",r["plain"])
            self.assertNotIn("correction",deadline)
            self.assertEqual(r["stats"][1:], [["수정 필요","1건"],["원문 확인","1건"]])

    def test_notice_preserves_date_format_and_counts_once(self):
        for before, after in [("2026. 04. 16. (수요일)", "2026. 04. 17. (금요일)"),
                              ("04/16(목)","04/17(금)"), ("4월 16일", "4월 17일")]:
            text = f"2학년 현장체험학습은 {before}에 실시합니다. 동의서는 4월 15일까지 제출하세요."
            r = run(direct(service="notice", text=text, manual_events="2026-04-17 | 현장체험학습 | 2"))
            items = r["sections"][0]["items"]
            self.assertEqual(items[0]["correction"]["replacement"], after)
            self.assertEqual(items[0]["correction"]["source"], "교사 입력 일정")
            self.assertEqual(r["stats"][1][1],"1건")
            self.assertNotIn("correction",items[1])

    def test_notice_ambiguous_candidates_are_not_corrections(self):
        event = "2026-04-17 | 현장체험학습 | 2"
        for text, events in [
                ("현장체험학습은 4월 16일입니다.", event+"\n2026-04-21 | 현장체험학습 | 2"),
                ("현장체험학습은 4월 16일입니다.", event.replace("| 2","| 미정")),
                ("현장체험학습은 4월 16일입니다.", event.replace("| 2","| 1")),
                ("3학년 현장체험학습은 4월 16일입니다.", event),
                ("현장체험학습 신청 마감은 4월 16일입니다.", event),
                ("현장체험학습 사전 교육은 4월 16일입니다.", event),
                ("현장체험학습은 4월 16일~17일입니다.", event),
                ("현장체험학습은 4월 17일입니다.", event),
                ("현장체험학습은 5월 16일입니다.", event)]:
            with self.subTest(text=text, events=events):
                r = run(direct(service="notice", text=text, manual_events=events))
                self.assertNotIn("수정 필요",r["plain"])
                self.assertFalse(any("correction" in x for x in r["sections"][0]["items"]))

    def test_no_false_event(self):
        r=run(Task(service="notice",text="4월 22일(수) 과학경진대회"))
        self.assertIn("미등록",r["plain"])
        self.assertEqual(r["stats"][1][1],"0건")

    def test_opt_in(self):
        p=Task(service="memo",text="희망자만 4월 17일 신청",ai=True)
        r=run(p,backend=fake(scope="희망자",audience="희망자만",deadline_index=1,deliverable="",quote=p.text,todo=[]))
        self.assertEqual(r["stats"][0][1],"희망자")
        self.assertIn("전체 학급의 제출 의무로 간주하지 않습니다",r["plain"])

    def test_corrected_deadline(self):
        p=Task(service="memo",text="2학년 담임 제출 4월 17일, 정정 4월 21일",ai=True)
        r=run(p,backend=fake(scope="필수",audience="2학년 담임",deliverable="",deadline_index=2,
                quote="정정 4월 21일",todo=[]))
        self.assertEqual(r["stats"][1][1],"4/21(화)")
        self.assertIn("4/20(월)",r["plain"])

    def test_reject_unsupported_deadline(self):
        p=Task(service="memo",text="전체 학생 행사일 4월 21일",ai=True)
        r=run(p,backend=fake(scope="확인 필요",audience="",deliverable="",deadline_index=2,quote="4월 22일",todo=[]))
        self.assertEqual(r["stats"][1][1],"직접 확인")
        self.assertEqual(r["ai"],"unverified")

    def test_manual_deadline_wins(self):
        p=Task(service="memo",text="제출 기한 4월 21일",anchor=date(2026,4,23))
        self.assertEqual(run(p)["stats"][1][1],"4/23(목)")

    def test_week_other_grade_and_held(self):
        r=run(Task(service="week"))
        self.assertIn("현장체험학습",r["letter"])
        self.assertNotIn("진로 설명회",r["letter"])
        self.assertNotIn("4/20",r["letter"])
        self.assertNotIn("1 국어",next(t for t in r["letter"].splitlines() if "4/16" in t))

    def test_pii_not_sent(self):
        for raw in ["010-0000-0000","학번: 12345","test@example.org"]:
            sent=[]
            ans=run(Task(service="week",text=raw,ai=True),backend=lambda p:sent.append(p))
            self.assertEqual(ans["ai"],"sensitive")
            self.assertFalse(sent)

    def test_ai_incomplete_judgements(self):
        p=Task(service="concept",topic="문제",text="모름",ai=True)
        r=run(p,backend=fake(judgements=[],reteach="",support="",standard="",stretch="",check="",solution=""))
        self.assertEqual(r["ai"],"unverified")
        self.assertFalse(r["letter"])

    def test_no_ai_without_explicit_action(self):
        sent=[]
        run(Task(topic="일차함수"),backend=lambda p: sent.append(p))
        self.assertFalse(sent)


class AppTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app)
        cls.headers={"x-teacher-client":"local"}

    def test_info_no_secrets(self):
        with patch.object(neis,"config",return_value={"NEIS_API_KEY":"TEST_KEY_A","OPENAI_API_KEY":"TEST_KEY_B"}):
            res=self.client.get("/api/info")
        self.assertEqual(res.status_code,200)
        self.assertNotIn("TEST_KEY",res.text)
        self.assertEqual(res.json()["model"],"gpt-6.3-astra")
        self.assertEqual(res.headers["cache-control"],"no-store")

    def test_display_configured_model_only(self):
        keys={"NEIS_API_KEY":"TEST_KEY_A","OPENAI_API_KEY":"TEST_KEY_B"}
        for model, expected in [("gpt-6.2-sol","gpt-6.2-sol"), ("TEST_KEY_B",None), ("sk-invalid",None)]:
            with patch.object(neis,"config",return_value={**keys,"OPENAI_MODEL":model}):
                result=self.client.get("/api/info?include_registry=false")
            self.assertEqual(result.json()["model"],expected)
            self.assertNotIn("TEST_KEY",result.text)

    def test_post_is_local(self):
        self.assertEqual(self.client.post("/api/run",json={}).status_code,403)
        self.assertEqual(self.client.post("/api/run",headers=self.headers,json={}).status_code,200)

    def test_pdf_text(self):
        with pymupdf.open() as pdf:
            page=pdf.new_page()
            page.insert_text((20,50),"2026-04-16")
            data=pdf.tobytes()
        res=self.client.post("/api/pdf",content=data,headers=self.headers)
        self.assertIn("2026-04-16",res.json()["text"])

    def test_invalid_pdf(self):
        self.assertEqual(self.client.post("/api/pdf",content=b"not a pdf",headers=self.headers).status_code,400)

    def test_bad_period(self):
        res=self.client.post("/api/context",headers=self.headers,json={"mode":"manual","end":"2026-08-01"})
        self.assertEqual(res.status_code,422)


if __name__=="__main__":
    main()
