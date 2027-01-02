"""급식 문장이 있는 가정통신문만 나이스 공개 식단과 대조한다."""
from __future__ import annotations

import html
import re
from collections import defaultdict
from datetime import date, timedelta

import neis

NAMES = {"1": "조식", "2": "중식", "3": "석식"}
MEALS = {"조식": "1", "아침급식": "1", "아침식사": "1", "중식": "2", "점심": "2",
         "석식": "3", "저녁급식": "3", "저녁식사": "3"}
MEAL_WORD = re.compile(r"급식|식단|조식|중식|석식|점심|(?:아침|저녁)\s*식사")
SKIP = re.compile(r"미급식|(?:급식|조식|중식|석식|점심)(?:을|은|이)?(?:미실시|미제공|없이|없음|없습니다|(?:실시|제공)?하지않|중단|취소)")
COMPONENT = re.compile(r"(?:메뉴|식단|반찬)\s*(?:[:：=]\s*([^,，/。\n·()]+)|[“「‘\"']([^”」’\"']+)[”」’\"'])")


# 식단표의 숫자 목록을 날짜로 읽지 않도록 원문 길이와 줄바꿈을 보존한다.
FOOD_NUMBERS = re.compile(r"\([ \t]*\d{1,2}(?:[ \t]*\.[ \t]*\d{1,2}){1,}[.]?[ \t]*\)")
MEAL_PAPERWORK = re.compile(r"급식비|급식\s*(?:신청|설문|수요|만족도|동의서|납부)")


def date_text(text):
    def mask(m):
        # '급식(10.6)'처럼 날짜 하나만 괄호에 적은 문장은 유지한다.
        prefix = m.string[:m.start()]
        if m[0].count(".") < 2 and not (COMPONENT.search(prefix) and re.search(r"\d(?:월|[./-])", prefix)):
            return m[0]
        return " " * len(m[0])
    return "\n".join(FOOD_NUMBERS.sub(mask, line) if MEAL_WORD.search(line) else line
                     for line in text.split("\n"))


def targets(entries, start, end, text):
    """한 줄에 명시한 날짜와 끼니만 연결한다. 물결표로 이어진 구간도 확인한다."""
    wanted = {}
    prev = None
    for x in entries:
        day, line = x["date"], x["line"]
        if not day or not MEAL_WORD.search(MEAL_PAPERWORK.sub("", line)):
            prev = None
            continue
        compact = re.sub(r"\s+", "", line)
        codes = {code for word, code in MEALS.items() if word in compact}
        first = day
        if prev and prev["line"] == line and prev["date"] <= day:
            sep = text[prev["end"]:x["start"]]
            # 축약형 '1~6일'의 두 번째 표기에는 연결 기호가 포함된다.
            short = re.match(r"(?:~|∼|～|부터|–)", x["raw"])
            if short:
                sep += short[0]
            if re.fullmatch(r"[ \t]*(?:~|∼|～|부터|–)[ \t]*", sep):
                first = prev["date"]
        prev = x
        # 끼니가 여러 개인 줄은 개별 메뉴나 미실시 문구를 특정 끼니에 연결하지 않는다.
        names = list(COMPONENT.finditer(line))
        dish = next(filter(None, names[0].groups())).strip() if len(names) == 1 else ""
        single = len(codes) <= 1 and len(names) <= 1
        check = (not codes, bool(single and SKIP.search(compact)), dish if single else "")
        cursor = max(first, start)
        while cursor <= min(day, end):
            for code in sorted(codes or {"2"}):
                key = (cursor.isoformat(), code)
                # 같은 날짜·끼니에 서로 다른 안내가 있으면 직접 대조하도록 한다.
                if key in wanted and wanted[key] != check:
                    wanted[key] = (wanted[key][0] and check[0], False, "")
                else:
                    wanted[key] = check
            cursor += timedelta(days=1)
    return wanted


def dishes(value):
    clean = html.unescape(str(value or ""))
    for item in re.split(r"<br\s*/?>|[\r\n]+", clean, flags=re.I):
        food = re.sub(r"\s*\([\d.\s,]+\)", "", item).strip()
        if food:
            yield food


def read(p, wanted):
    """교사 문장은 전송하지 않는다. 같은 학교의 해당 기간을 한 번에 조회한다."""
    school = neis.checked_school(p.level, p.school_id, p.grade)
    days = sorted(day.replace("-", "") for day, _ in wanted)
    query = {"ATPT_OFCDC_SC_CODE": school["office"], "SD_SCHUL_CODE": school["code"]}
    first, last = (date.fromisoformat(neis.iso(day)) for day in (days[0], days[-1]))
    rows,status,_ = neis.range_call("mealServiceDietInfo",query,"MLSV",first,last)
    if status not in ("ok","empty"):
        return {"status": "failed", "rows": [], "fetched": neis.now()}
    return {"status": "ok" if rows else "empty", "rows": rows, "fetched": neis.now()}


def overview(p, fresh=False, allow_backup=False):
    """학급 자료와 분리한 학교 단위 급식 캐시. 날짜와 끼니가 없는 항목은 제공하지 않는다."""
    school = neis.checked_school(p.level, p.school_id, p.grade)
    name = "mealServiceDietInfo"
    def load():
        query = {"ATPT_OFCDC_SC_CODE": school["office"], "SD_SCHUL_CODE": school["code"]}
        rows,status,missing = neis.range_call(name,query,"MLSV",p.start,p.end)
        if allow_backup and (status in neis.FAILURES or
                             (status=="partial" and missing and missing["reason"] in neis.FAILURES)):
            saved=neis.backup(p.level,p.school_id,neis.academic(p.start))
            first_missing=date.fromisoformat(missing["start"]) if missing else p.start
            extra=neis.backup_rows(saved,"meals",p.grade,first_missing,p.end)
            if extra:
                rows=rows+extra
                status,missing="archive",None
        grouped,invalid = defaultdict(list),0
        for r in rows:
            try:
                key = neis.iso(r["MLSV_YMD"]), NAMES[str(r["MMEAL_SC_CODE"])]
                items = list(dishes(r.get("DDISH_NM")))
                if not items:
                    raise ValueError
                grouped[key].extend(items)
            except (KeyError,ValueError,TypeError):
                invalid += 1
        meta = {"status":status, "rows":len(rows), "invalid":invalid, "missing":missing,
                "loaded":max((str(r.get("LOAD_DTM") or "") for r in rows), default=""),
                "fetched":neis.now()}
        if status=="archive":
            meta["archived_at"]=saved["fetched"]
        return {"archived":status=="archive","meals":[{"day":day, "meal":meal, "dishes":list(dict.fromkeys(dishes_))}
                         for (day,meal),dishes_ in sorted(grouped.items())], "sources":{name:meta}}
    return neis._cached(("meals",p.level,p.school_id,p.start,p.end,allow_backup), fresh, load)


def normalize(s):
    return re.sub(r"[^가-힣a-zA-Z0-9]", "", s).lower()


def compare(wanted, data):
    menus = defaultdict(list)
    for item in data["rows"]:
        try:
            day = neis.iso(item["MLSV_YMD"])
        except (KeyError, TypeError, ValueError):
            continue
        key = day, str(item.get("MMEAL_SC_CODE") or "")
        menus[key].extend(dishes(item.get("DDISH_NM")))
    for (day, code), (implicit, skip, dish) in sorted(wanted.items()):
        label = f"{day} · {NAMES[code]}" + (" 기준" if implicit else "")
        menu = menus.get((day, code), [])
        if not menu:
            yield label, "해당 끼니의 공개 식단이 없습니다. 급식 실시 여부는 학교의 최종 안내를 확인하세요.", "자료 없음"
            continue
        summary = " · ".join(menu)
        if skip:
            yield label, "미실시로 읽히는 문장에 나이스 식단이 등록돼 있습니다. 변경 공지를 확인하세요.\n" + summary, "확인 필요"
        elif dish and len(normalize(dish)) >= 2:
            present = any(normalize(dish) in normalize(s) for s in menu)
            desc = (f"‘{dish}’ 표기를 찾았습니다." if present else
                    f"‘{dish}’ 표기를 찾지 못했습니다. 메뉴의 다른 표기와 수정 공지를 확인하세요.")
            if not present:
                alternatives = [other for other, meal in sorted(wanted) if other != day and meal == code
                                and any(normalize(dish) in normalize(s) for s in menus.get((other, code), []))]
                if alternatives:
                    desc += " 같은 표기가 있는 날짜 " + ", ".join(alternatives[:4])
            yield label, desc + "\n" + summary, "표기 확인" if present else "표기 차이"
        else:
            yield label, summary, "식단 등록"
