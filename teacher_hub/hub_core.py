"""로컬 서버와 공개 웹 앱이 같은 설정과 PDF 추출 규칙을 사용한다."""
from datetime import datetime

import neis
from exams import EXAMPLES, ADD, PRODUCT, SEQUENCE, SUBJECT_STYLES
from language import DEFAULT_MODEL
from curriculum import unit_options
from worksheets import AI_BATCH, DIFFICULTY


def profile(level, include_registry, available, model=DEFAULT_MODEL):
    reg = neis.registry(level) if include_registry else None
    today = datetime.now(neis.KST).date()
    return dict(available=available, model=model, curriculum=unit_options(level),
                date=today.isoformat(), registry=reg, offices=neis.OFFICES, level=level,
                exam_examples={**EXAMPLES, "덧셈":ADD, "곱셈":PRODUCT, "등차수열":SEQUENCE},
                subject_styles=SUBJECT_STYLES, difficulties=DIFFICULTY, ai_batch=AI_BATCH,
                max_grade=neis.MAX_GRADE[level], timetable=neis.TIMETABLE[level])


class PdfProblem(ValueError):
    pass


def pdf_text(raw):
    import pymupdf
    if not raw.startswith(b"%PDF"):
        raise PdfProblem("텍스트가 포함된 PDF 파일만 열 수 있습니다.")
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as file:
            if file.needs_pass or len(file) > 30:
                raise PdfProblem("암호가 없는 30쪽 이내 PDF를 선택하세요.")
            texts = []
            for page in file:
                texts.append(page.get_text("text", sort=True).strip())
                if sum(map(len,texts)) > 12000:
                    raise PdfProblem("본문이 12,000자를 넘습니다. 해당 부분만 복사해 넣어 주세요.")
            body = "\n".join(texts).strip()
            if not body:
                raise PdfProblem("스캔 이미지에서는 글자를 찾지 못했습니다. 본문을 직접 입력하세요.")
            return dict(text=body, pages=len(file))
    except PdfProblem:
        raise
    except Exception:
        raise PdfProblem("PDF의 텍스트를 열 수 없습니다. 필요한 문장을 복사해 붙여넣으세요.")
