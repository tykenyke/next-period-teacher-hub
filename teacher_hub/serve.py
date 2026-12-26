"""다음 교시 · 로컬 웹 앱. 상대 경로로 민감 파일을 정적 제공하지 않는다."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import socket
import threading
import webbrowser

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

import neis
from school import CalendarRequest, Form, Level, Task, build
from services import run
from worksheets import AI_BATCH, DIFFICULTY, WorksheetRequest, generate
from exams import ExamRequest, generate_exam, EXAMPLES, ADD, PRODUCT, SEQUENCE, SUBJECT_STYLES

SITE = neis.ROOT / "web"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.mount("/web", StaticFiles(directory=SITE, check_dir=False), name="web")


def problem(message, status=400):
    return JSONResponse(status_code=status, content={"error": message})


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST":
        if request.headers.get("x-teacher-client") != "local" or request.headers.get("sec-fetch-site") == "cross-site":
            return problem("이 앱의 화면에서 다시 시도하세요.", 403)
        limit = 7_000_000 if request.url.path == "/api/pdf" else 500_000
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or int(length) > limit:
            return problem("입력 크기를 줄여 주세요.", 413)
    try:
        response = await call_next(request)
    except Exception:
        return problem("요청을 처리하지 못했습니다. 입력 자료를 점검한 뒤 다시 시도하세요.", 500)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
        "Referrer-Policy":"no-referrer",
        "Content-Security-Policy":"default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"})
    return response


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    if request.url.path in ("/api/worksheet", "/api/exam"):
        first = exc.errors()[0]
        if first["type"] == "value_error":
            return problem(first["msg"].removeprefix("Value error, "), 422)
        return problem("학년·과목·단원·주요 내용과 난이도를 확인하고 쪽수와 문제 수를 양의 정수로 입력해 주세요.", 422)
    return problem("입력값을 확인하세요. 초등 1~6학년, 중·고등 1~3학년과 날짜 범위, 필수 항목을 확인해 주세요.",422)


@app.exception_handler(ValueError)
async def bad_value(request, exc):
    return problem(str(exc)[:240])


@app.get("/")
def index():
    return FileResponse(SITE/"index.html")


@app.get("/api/info")
def info(level: Level = "middle", include_registry: bool = True):
    reg = neis.registry(level) if include_registry else None
    env = neis.config()
    today = datetime.now(neis.KST).date()
    return dict(available={"neis":bool(env["NEIS_API_KEY"]), "ai":bool(env["OPENAI_API_KEY"])},
                date=today.isoformat(), registry=reg, offices=neis.OFFICES, level=level,
                exam_examples={**EXAMPLES, "덧셈":ADD, "곱셈":PRODUCT, "등차수열":SEQUENCE},
                subject_styles=SUBJECT_STYLES, difficulties=DIFFICULTY, ai_batch=AI_BATCH,
                max_grade=neis.MAX_GRADE[level], timetable=neis.TIMETABLE[level])


@app.post("/api/refresh")
def refresh(level: Level = "middle"):
    try:
        return neis.refresh_registry(level)
    except (neis.NeisError, OSError):
        return problem("나이스에서 목록을 갱신하지 못했습니다. 기존 목록이나 직접 입력을 이용하세요.",503)


@app.post("/api/calendar")
def month(p: CalendarRequest, fresh: bool = False):
    return neis.month_schedule(p.level, p.school_id, p.grade, p.month, fresh=fresh)


@app.post("/api/context")
def context(p: Form, fresh: bool=False):
    return build(p,fresh=fresh)


@app.post("/api/exam")
def exam(p: ExamRequest):
    return generate_exam(p)


@app.post("/api/worksheet")
def worksheet(p: WorksheetRequest):
    return generate(p)


@app.post("/api/run")
def analysis(p: Task):
    return run(p)


@app.post("/api/pdf")
async def extract_pdf(request: Request):
    import pymupdf
    raw = await request.body()
    if not raw.startswith(b"%PDF"):
        return problem("텍스트가 포함된 PDF 파일만 열 수 있습니다.")
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as file:
            if file.needs_pass or len(file) > 30:
                return problem("암호가 없는 30쪽 이내 PDF를 선택하세요.")
            texts = []
            for page in file:
                texts.append(page.get_text("text", sort=True).strip())
                if sum(map(len,texts)) > 12000:
                    return problem("본문이 12,000자를 넘습니다. 해당 부분만 복사해 넣어 주세요.")
            body = "\n".join(texts).strip()
            if not body:
                return problem("스캔 이미지에서는 글자를 찾지 못했습니다. 본문을 직접 입력하세요.")
            return dict(text=body, pages=len(file))
    except Exception:
        return problem("PDF의 텍스트를 열 수 없습니다. 필요한 문장을 복사해 붙여넣으세요.")


def free_port():
    for port in range(8765,8785):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1",port))
                return port
            except OSError:
                continue
    raise SystemExit("사용할 수 있는 포트를 찾지 못했습니다.")


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="로컬 앱을 브라우저로 열기")
    parser.add_argument("--port",type=int)
    args = parser.parse_args()
    chosen = args.port or free_port()
    url = f"http://127.0.0.1:{chosen}/"
    print("다음 교시 · " + url + "\n종료하려면 Ctrl+C", flush=True)
    if args.open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app,host="127.0.0.1",port=chosen,access_log=False,log_level="warning")
