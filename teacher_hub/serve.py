"""다음 교시 · 로컬 웹 앱. 상대 경로로 민감 파일을 정적 제공하지 않는다."""
from __future__ import annotations

import argparse
import socket
import threading
import webbrowser

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.gzip import GZipMiddleware

import neis
from school import RosterRequest, roster, CalendarRequest, Form, Level, Task, build
from services import run
from worksheets import WorksheetRequest, generate
from exams import ExamRequest, generate_exam
from hub_core import profile, pdf_text
from language import DEFAULT_MODEL

SITE = neis.ROOT / "web"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)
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
    env = neis.config()
    model = env.get("OPENAI_MODEL") or DEFAULT_MODEL
    if model.startswith("sk-") or model in (env["OPENAI_API_KEY"], env["NEIS_API_KEY"]):
        model = None
    return profile(level, include_registry, {"neis": bool(env["NEIS_API_KEY"]), "ai": bool(env["OPENAI_API_KEY"])},
                   model)


@app.post("/api/refresh")
def refresh(level: Level = "middle"):
    try:
        return neis.refresh_registry(level)
    except (neis.NeisError, OSError):
        return problem("나이스에서 목록을 갱신하지 못했습니다. 기존 목록이나 직접 입력을 이용하세요.",503)


@app.post("/api/roster")
def room_list(p: RosterRequest, fresh: bool = False):
    return roster(p, fresh=fresh)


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
    return pdf_text(await request.body())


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
