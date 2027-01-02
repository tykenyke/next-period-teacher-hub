"""브라우저 안에서만 실행하는 로컬 API. 교사가 쓴 문서와 PDF는 이 탭에서 처리한다."""
import json
from urllib.parse import urlsplit, parse_qs

from pydantic import ValidationError

import neis
from school import RosterRequest, roster, CalendarRequest, Form, Task, build
from services import run
from worksheets import WorksheetRequest, generate
from exams import ExamRequest, generate_exam
from hub_core import profile, pdf_text


def dispatch(url, payload, public=None):
    route = urlsplit(url)
    query = parse_qs(route.query)
    level = query.get("level", ["middle"])[0]
    fresh = query.get("fresh") == ["true"]
    if route.path == "info":
        return profile(level, True, {"neis": True, "ai": True})
    if route.path == "refresh":
        return neis.refresh_registry(level)
    if route.path == "roster":
        return roster(RosterRequest.model_validate(payload), fresh=fresh)
    if route.path == "calendar":
        p = CalendarRequest.model_validate(payload)
        return neis.month_schedule(p.level, p.school_id, p.grade, p.month, fresh)
    if route.path == "context":
        # A context request is a new lookup. The following calculation shares
        # this response, never a previous successful result after a failure.
        return build(Form.model_validate(payload), fresh=True, public=public)
    if route.path == "exam":
        return generate_exam(ExamRequest.model_validate(payload))
    if route.path == "worksheet":
        return generate(WorksheetRequest.model_validate(payload))
    if route.path == "run":
        return run(Task.model_validate(payload), public=public)
    if route.path == "pdf":
        return pdf_text(payload)
    raise ValueError("지원하지 않는 작업입니다.")


def respond(url, payload, public_json=None):
    try:
        data = bytes(payload.to_py()) if url == "pdf" else json.loads(payload)
        public = json.loads(public_json) if public_json else None
        return json.dumps({"result": dispatch(url, data, public)}, ensure_ascii=False)
    except ValidationError as exc:
        first = exc.errors()[0]
        error = (first["msg"].removeprefix("Value error, ") if first["type"] == "value_error"
                 else "학교급·학년, 날짜 범위와 입력 항목을 확인하세요.")
    except (neis.NeisError, OSError):
        error = "나이스에서 목록을 갱신하지 못했습니다. 기존 목록이나 직접 입력을 이용하세요."
    except ValueError as exc:
        error = str(exc)[:240]
    return json.dumps({"error": error}, ensure_ascii=False)
