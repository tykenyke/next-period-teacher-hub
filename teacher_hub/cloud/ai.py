"""Only structured inputs to the seven existing teacher tools reach the model."""
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

import curriculum
import document_checks
import exams
import language
import neis
from cloud import ai_site
from school import Level
from worksheets import AI_BATCH, TIERS


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Draft(Closed):
    level: Level
    service: str
    context: dict


class Plan(Closed):
    학년: PositiveInt
    과목: str = Field(min_length=1, max_length=80)
    목표: str = Field(min_length=1, max_length=1000)
    후보시수: list[PositiveInt] = Field(min_length=1)
    count: PositiveInt = Field(alias="공통안 개수", le=10)


class Response(Closed):
    number: PositiveInt
    답: str = Field(min_length=1)


class Concept(Closed):
    학년: PositiveInt
    과목: str = Field(min_length=1, max_length=80)
    기준: str = Field(min_length=1, max_length=1000)
    확보한수업일수: int = Field(ge=0, le=2)
    응답: list[Response] = Field(min_length=1, max_length=35)


class DateMark(Closed):
    number: PositiveInt
    표기: str = Field(min_length=1)


class Memo(Closed):
    선택학년: PositiveInt
    선택반: str = Field(min_length=1, max_length=40)
    공문: str = Field(min_length=1, max_length=12000)
    날짜목록: list[DateMark]


class Notice(Closed):
    선택학년: PositiveInt
    가정통신문: str = Field(min_length=1, max_length=12000)
    날짜목록: list[DateMark] = Field(min_length=1)


class Event(Closed):
    id: PositiveInt
    day: str = Field(pattern=r"^\d{1,2}/\d{1,2}\([월화수목금토일]\)$")
    title: str


class Week(Closed):
    학년: PositiveInt
    행사: list[Event]
    교사메모: str


class Scope(Closed):
    academic_year: int = Field(alias="학년도", ge=1900, le=2199)
    semester: Literal[1, 2] | None = Field(alias="학기")
    allow_advanced: bool = Field(alias="선행학습 허용")
    variation: int = Field(alias="변형 번호", ge=0, le=2147483647)
    version: str
    goal: str
    standard: str
    prerequisite: str
    warnings: list[str]


class Paper(Closed):
    grade: PositiveInt = Field(alias="학년")
    subject: str = Field(alias="과목", min_length=1, max_length=24)
    unit: str = Field(alias="단원", min_length=1, max_length=60)
    content: str = Field(alias="주요 내용", min_length=1, max_length=1200)
    count: PositiveInt = Field(alias="전체 문제 수", le=AI_BATCH)
    scope: Scope | None = Field(None, alias="출제 범위")
    total: PositiveInt | None = Field(None, alias="전체 출제량")
    start: PositiveInt | None = Field(None, alias="시작 번호")
    previous: list[str] | None = Field(None, alias="직전 문제", max_length=AI_BATCH)


class Worksheet(Paper):
    pages: PositiveInt = Field(alias="학생용 쪽수")
    items: list[str] = Field(alias="문항별 난이도")


class Exam(Paper):
    instructions: str = Field(alias="교과 지침")
    items: list[str] = Field(alias="문항 계획")
    분량: str


INPUTS = dict(plan=Plan, concept=Concept, memo=Memo, notice=Notice, week=Week,
              worksheet=Worksheet, exam=Exam)


def _check_paper(p, level):
    if len(p.items) != p.count:
        raise ValueError
    if {"total", "start", "previous"} & p.model_fields_set:
        if not (p.total and p.start and p.previous is not None and p.total > AI_BATCH
                and (p.start - 1) % AI_BATCH == 0 and p.count == min(AI_BATCH, p.total - p.start + 1)
                and len(p.previous) == min(p.start - 1, AI_BATCH)):
            raise ValueError
    if isinstance(p, Exam):
        if p.instructions != exams.GUIDES[exams.subject_style(p.subject)] or p.분량 not in exams.EXAM_LENGTHS:
            raise ValueError
        for i, item in enumerate(p.items, p.start or 1):
            if item not in {f"{i}번 {kind} {tier}" for kind in ("선택형", "단답형", "서술형") for tier in TIERS}:
                raise ValueError
    elif any(t not in TIERS for t in p.items) or p.pages > (p.total or p.count):
        raise ValueError
    if p.scope:
        # Curriculum instructions are derived from the selected subject and unit.
        from types import SimpleNamespace
        scope = p.scope
        options = SimpleNamespace(level=level, grade=p.grade, subject=p.subject, unit=p.unit, content=p.content,
                                  semester=scope.semester, academic_year=scope.academic_year,
                                  allow_advanced=scope.allow_advanced)
        if any(getattr(scope, k) != v for k, v in curriculum.guidance(options).items()):
            raise ValueError


def _validate(request):
    context = request.context.copy()
    if request.service in ("plan", "concept"):
        # resolve() derives this hint again from the grade-level math topic.
        context.pop("용어 확인", None)
    data = INPUTS[request.service].model_validate(context)
    if context.get("학년", context.get("선택학년")) > neis.MAX_GRADE[request.level]:
        raise ValueError
    if isinstance(data, Plan) and data.count > min(data.후보시수):
        raise ValueError
    if isinstance(data, Concept) and len("\n".join(row.답 for row in data.응답)) > 5500:
        raise ValueError
    if isinstance(data, Paper):
        _check_paper(data, request.level)
    return context


def _secret(text, env):
    return (any(env.get(k) and env[k] in text for k in ("OPENAI_API_KEY", "NEIS_API_KEY"))
            or re.search(r"(?i)\b(?:bearer\s+[A-Za-z0-9._~-]+|(?:[A-Z_]*API_KEY|TOKEN|PASSWORD)\s*[:=])"
                         r"|(?<![A-Za-z0-9])[A-Z]10-[A-Za-z0-9]{7}(?![A-Za-z0-9])", text))


def public_model(env):
    model = env.get("OPENAI_MODEL") or language.DEFAULT_MODEL
    if re.fullmatch(r"[A-Za-z0-9_.:-]+", model) and not model.startswith("sk-") and not _secret(model, env):
        return model
    return None


def active_model(env, *, site_enabled=False):
    if env.get("OPENAI_API_KEY"):
        return public_model(env)
    if site_enabled and env.get("NEIS_API_KEY") and ai_site.ready():
        return ai_site.MODEL
    return None


def draft(payload, *, site_enabled=False):
    try:
        request = Draft.model_validate(payload)
        context = _validate(request)
        text = json.dumps(context, ensure_ascii=False)
        if len(text.encode()) > 128000:
            return {"error": "input"}
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return {"error": "input"}
    try:
        env = neis.config()
        if document_checks.sensitive(text) or _secret(text, env):
            return {"error": "sensitive"}
        if not active_model(env, site_enabled=site_enabled):
            return {"error": "unavailable"}
        if env.get("OPENAI_API_KEY"):
            result = language.resolve(request.service, context, level=request.level)
        else:
            result = ai_site.generate(request.service, request.level, context)
        output = language.SCHEMAS[request.service].model_validate(result).model_dump_json()
        if document_checks.sensitive(output) or _secret(output, env):
            return {"error": "redacted"}
        return {"text": output}
    except language.Unavailable as exc:
        code = str(exc)
        if code in ("auth", "missing"):
            code = "unavailable"
        allowed = {"unavailable", "input", "quota", "model", "incomplete", "sensitive", "redacted"}
        return {"error": code if code in allowed else "error"}
    except Exception:
        return {"error": "error"}
