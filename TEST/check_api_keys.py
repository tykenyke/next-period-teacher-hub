import json
import re
from datetime import date
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import dotenv_values
from openai import APIConnectionError, APIStatusError, OpenAI


def check_openai(key):
    model = "gpt-6-sol"
    question = "API 키는 무엇이고, 어떻게 안전하게 보관해야 하나요? 한국어로 두 문장으로 설명해 주세요."
    with OpenAI(
        api_key=key, base_url="https://api.openai.com/v1", timeout=30, max_retries=0
    ) as client:
        response = client.responses.create(
            model=model,
            input=question,
            reasoning={"effort": "none"},
            max_output_tokens=200,
            store=False,
        )

    answer = response.output_text.strip()
    if not answer:
        return False, f"{model}에서 텍스트 답변을 받지 못했습니다."
    return True, f"{model}\n질문: {question}\n답변: {answer}"


def check_neis(key):
    meal_date = date(2026, 12, 4)
    heading = f"서울인헌초등학교 {meal_date} 급식"
    params = urlencode({
        "KEY": key,
        "Type": "json",
        "pIndex": 1,
        "pSize": 10,
        "ATPT_OFCDC_SC_CODE": "B10",
        "SD_SCHUL_CODE": "7132117",
        "MLSV_YMD": meal_date.strftime("%Y%m%d"),
    })
    url = f"https://open.neis.go.kr/hub/mealServiceDietInfo?{params}"
    with urlopen(url, timeout=10) as response:
        data = json.load(response)

    if "RESULT" in data:
        code = data["RESULT"]["CODE"]
        if code == "INFO-200":
            return True, f"{heading}\n등록된 메뉴가 없습니다."
        if code == "ERROR-290":
            return False, "인증키 오류 (ERROR-290)"
        return False, "급식식단 조회 실패"

    sections = data["mealServiceDietInfo"]
    rows = next(section["row"] for section in sections if "row" in section)
    lines = [heading]
    for meal in rows:
        lines.append(f"[{meal['MMEAL_SC_NM']}]")
        dishes = re.split(r"<br\s*/?>", unescape(meal["DDISH_NM"]), flags=re.IGNORECASE)
        lines.extend(f"- {dish.strip()}" for dish in dishes if dish.strip())
    return True, "\n".join(lines)


def report(name, key_name, check, env):
    key = (env.get(key_name) or "").strip()
    if not key:
        print(f"{name} 실패 - .env에 {key_name} 값이 없습니다.")
        return False

    try:
        ok, detail = check(key)
    except APIStatusError as error:
        ok, detail = False, f"HTTP {error.status_code}"
    except HTTPError as error:
        ok, detail = False, f"HTTP {error.code}"
    except (APIConnectionError, URLError, OSError):
        ok, detail = False, "연결 실패 또는 응답 시간 초과"
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
        ok, detail = False, "요청 또는 응답 형식 오류"

    status = "성공" if ok else "실패"
    print(f"{name} {status} - {detail}")
    return ok


if __name__ == "__main__":
    env = dotenv_values(Path(__file__).resolve().parents[1] / ".env", encoding="utf-8-sig")
    openai_ok = report("OpenAI", "OPENAI_API_KEY", check_openai, env)
    neis_ok = report("NEIS", "NEIS_API_KEY", check_neis, env)
    raise SystemExit(0 if openai_ok and neis_ok else 1)
