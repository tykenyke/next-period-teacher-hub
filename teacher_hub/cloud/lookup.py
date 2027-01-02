"""Handle public school lookups and explicit, structured teacher draft requests."""
from concurrent.futures import ThreadPoolExecutor
import re
from threading import Lock

from pydantic import BaseModel, ConfigDict, ValidationError

import meals
import neis
from cloud import ai
from hub_core import profile
from school import CalendarRequest, Form, Level, RosterRequest, roster

_RESERVE = Lock()


class Directory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: Level


class InvalidQuery(ValueError):
    """Fixed messages safe to show to the user."""


def lookup(action, payload, *, site_enabled=False):
    if action == "draft":
        return ai.draft(payload, site_enabled=site_enabled)
    if action in ("info", "refresh"):
        level = Directory.model_validate(payload).level
        if action == "info":
            env = neis.config()
            model = ai.active_model(env, site_enabled=site_enabled)
            return profile(level, True, {"neis": bool(env.get("NEIS_API_KEY")), "ai": bool(model)}, model)
        return neis.refresh_registry(level)
    if action == "calendar":
        p = CalendarRequest.model_validate(payload)
        return neis.month_schedule(p.level, p.school_id, p.grade, p.month, fresh=True)
    if action == "roster":
        return roster(RosterRequest.model_validate(payload), fresh=True)
    if action not in ("context", "meal") or not isinstance(payload, dict) or set(payload) != {
            "level", "school_id", "grade", "start", "end", "include_meals"}:
        raise InvalidQuery("지원하지 않는 요청입니다.")
    p = Form.model_validate(dict(mode="neis", **payload))
    neis.checked_school(p.level, p.school_id, p.grade)
    if neis.academic(p.start) != neis.academic(p.end):
        raise InvalidQuery("3월 1일을 기준으로 학년도를 나눠 조회해 주세요.")
    if action == "meal":
        return meals.read(p, [(p.start.isoformat(), ""), (p.end.isoformat(), "")])

    def timetable():
        return neis.window(p.school_id, p.grade, p.start, p.end, fresh=True, level=p.level)

    if p.include_meals:
        with ThreadPoolExecutor(1) as pool:
            food = pool.submit(meals.overview, p, fresh=True)
            school = timetable()
            menu = food.result()
        school = {**school, "meals": menu["meals"], "sources": {**school["sources"], **menu["sources"]}}
    else:
        school = timetable()
    # Only fixed categories cross the browser boundary. Do not modify cached results.
    sources = {}
    for name, meta in school["sources"].items():
        status = meta["status"]
        if status == "network" and hasattr(status, "diagnostic"):
            meta = {**meta, "status": "network", "diagnostic": status.diagnostic}
        sources[name] = meta
    return {**school, "sources": sources}


def answer(message, *, seen=None, site_enabled=False):
    request_id = message["id"]
    if message.get("action") == "draft":
        if not is_new_request(message, None) or set(message) != {"id", "action", "payload"}:
            return {"id": request_id, "result": {"error": "input"}}
        if seen is not None:
            # Reserve before invoking the model. A rerun must never retry a paid call.
            with _RESERVE:
                if request_id in seen:
                    return {"id": request_id, "result": {"error": "duplicate"}}
                seen.add(request_id)
        return {"id": request_id, "result": ai.draft(message["payload"], site_enabled=site_enabled)}
    try:
        return {"id": request_id, "result": lookup(message["action"], message["payload"], site_enabled=site_enabled)}
    except InvalidQuery as exc:
        error = str(exc)
    except (ValidationError, ValueError, KeyError, TypeError):
        error = "학교와 학년, 조회 기간을 확인하세요. 한 번에 366일까지 조회할 수 있습니다."
    except neis.NeisError:
        error = "나이스에서 학교 목록을 갱신하지 못했습니다. 잠시 뒤 다시 시도하세요."
    except Exception:
        # Transport exceptions can contain a credential-bearing upstream URL.
        error = "나이스 연결에 실패했습니다. 잠시 뒤 다시 조회하세요."
    return {"id": request_id, "error": error}


def is_new_request(message, previous):
    return (isinstance(message, dict) and isinstance(message.get("id"), str)
            and re.fullmatch(r"[a-zA-Z0-9-]{1,72}", message["id"])
            and message["id"] != (previous or {}).get("id"))
