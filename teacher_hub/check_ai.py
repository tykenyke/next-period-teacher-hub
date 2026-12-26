"""공개 시간표와 가상 문서를 이용하는 5개 유료 호출. 실제 학생 자료는 쓰지 않는다."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import json

import neis
from language import DEFAULT_MODEL
from sample_neis import load
from school import Task
from services import run


def tasks():
    return [
        Task(mode="neis", school_id="D10-7281004", service="plan", ai=True, required=6,
             topic="일차함수의 기울기와 그래프를 이해하고 두 점의 좌표로 기울기를 구한다."),
        Task(mode="neis", school_id="D10-7281004", service="concept", ai=True,
             topic="y=2x+3의 기울기는? 판단 기준은 x의 계수 2를 기울기로 구별하는가이다.",
             text="x의 계수이므로 기울기는 2입니다.\n기울기는 y절편과 같으니까 3입니다.\n잘 모르겠어요."),
        Task(mode="neis", school_id="D10-7281004", service="memo", ai=True,
             text="2학년 담임교사는 진로 활동 계획서를 2026년 4월 17일까지 반드시 제출해야 합니다.\n정정: 제출 기한은 2026년 4월 21일로 연장합니다."),
        Task(mode="neis", school_id="D10-7281004", service="notice", ai=True,
             text="2학년 학생공연관람은 2026년 4월 16일(수) 3교시에 진행합니다.\n신청 마감은 2026년 4월 14일(화)입니다."),
        Task(mode="neis", school_id="D10-7281004", service="week", ai=True,
             text="가정에서 공연 관람 예절을 함께 이야기해 주세요."),
    ]


def check(p, result):
    t, s = result["plain"], result["stats"]
    tests = {"AI 구조화 응답":result["ai"] == "ok"}
    if p.service == "plan":
        tests.update({"반별 격차":s[2][1]=="2차시", "공통 6차시":s[1][1]=="6차시",
                      "6개 핵심 활동":any(x["label"]=="AI 공동 수업안" and
                          sum(y["label"].endswith("차시") for y in x["items"])==6 for x in result["sections"])})
    if p.service == "concept":
        tags = [r["tag"] for b in result["sections"] if b["label"].startswith("AI 응답") for r in b["items"]]
        tests.update({"분류 3건":tags==["핵심 이해","오개념 의심","판단 보류"], "다음 수업":"4/15(수) 1교시" in t,
                      "활동지 분리":"4. 다시 확인하기" in result["letter"] and "교사용 풀이" not in result["letter"]})
    if p.service == "memo":
        tests.update({"정정 마감 우선":s[1][1]=="4/21(화)", "직전 수업일":"4/20(월)" in t, "필수":s[0][1]=="필수"})
    if p.service == "notice":
        tests.update({"요일 오류 한 건":s[1][1]=="1건" and "목요일" in t, "신청 분리":"· 신청" in t, "실제 행사":"학생공연관람" in t})
    if p.service == "week":
        tests.update({"학년 행사 포함":"학생공연관람" in result["letter"],"다음 주 제외":"4/20" not in result["letter"],
                      "메모 원문":p.text in result["letter"]})
    return dict(service=p.service,passed=all(tests.values()),checks=tests,output=t)


def main():
    sample = load()
    public = next((d for d in sample["docs"] if d["school"]["id"]=="D10-7281004"), None)
    if not public:
        public = neis.window("D10-7281004",2,date(2026,4,13),date(2026,4,24))
    def once(p):
        return check(p, run(p,public=public))
    with ThreadPoolExecutor(max_workers=2) as pool:
        checks = list(pool.map(once,tasks()))
    report = {"tested":neis.now(), "model":neis.config()["OPENAI_MODEL"] or DEFAULT_MODEL,
              "public_school":public["school"]["id"], "public_at":public["fetched"],
              "notes":"실제 나이스 일정·시간표와 가상 입력. 교사 응답 및 수업 효과 검증은 별도.", "checks":checks}
    (Path(__file__).parent/"data"/"ai_checks.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    for r in checks:
        print(r["service"], r["passed"], r["checks"],flush=True)
    return all(r["passed"] for r in checks)


if __name__=="__main__":
    raise SystemExit(0 if main() else 1)
