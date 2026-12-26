"""TALIS 2024 한국 중학교 교사의 AI 활용, 수업 활동, 업무 부담 재집계.

OECD https://webfs.oecd.org/talis/index.html → TALIS 2024 → Stata → Teachers
압축 파일에서 btgintt4.dta(ISCED 2)만 풀고 실행한다. 원자료는 배포하지 않는다.
    python -m pip install pandas numpy
    python analyze_middle_school_demand.py btgintt4.dta
선택 인수 --out 결과.md 를 주면 표를 UTF-8 마크다운으로 저장한다.

참고: https://one.oecd.org/document/EDU/TALIS/GB%282025%299/en/pdf#page=63
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


WEIGHTS = ["TCHWGT"] + [f"TRWGT{i}" for i in range(1, 101)]
QUESTIONS = "36 37E 37F 37G 53F 55C 55E 77D 77E 77J 35I 16F".split()


def load_korea(path):
    columns = ["CNTRY", "IDSCHOOL", "T4TEMPWH", *WEIGHTS]
    columns += ["TT4G" + q for q in QUESTIONS]
    with pd.read_stata(path, columns=columns, chunksize=25000,
                       convert_categoricals=False) as reader:
        df = pd.concat([x.loc[x.CNTRY.eq("KOR")].copy() for x in reader],
                       ignore_index=True)
    if len(df) != 3098 or df.IDSCHOOL.nunique() != 169:
        raise ValueError("OECD 2024 중학교 표본(169개교, 3,098명)과 다릅니다. 파일 및 버전을 확인하세요.")
    return df


def weighted_result(weights, valid, outcome, percent=True):
    """최종 가중치와 Fay BRR 100개 반복가중치로 점추정치 및 표준오차 산출."""
    mask = valid.to_numpy(dtype=bool)
    w = weights[mask]
    y = outcome.to_numpy(dtype=float)[mask]
    if not np.isfinite(w).all() or not np.isfinite(y).all() or np.any(w.sum(axis=0) <= 0):
        raise ValueError("유효응답 또는 가중치 오류")
    estimates = (w.T @ y) / w.sum(axis=0)
    if percent:
        estimates *= 100.0
    value = estimates[0]
    se = np.sqrt(np.mean((estimates[1:] - value) ** 2)) / (1 - 0.5)
    return {"n": len(y), "yes": int(y.sum()) if percent else None,
            "value": float(value), "se": float(se),
            "low": float(value - 1.96 * se), "high": float(value + 1.96 * se)}


def summarize(df):
    weights = df[WEIGHTS].to_numpy(dtype=float)
    result = []

    def put(code, label, base, valid, outcome, percent=True):
        result.append(dict(code=code, label=label, base=base,
                           **weighted_result(weights, valid, outcome, percent)))

    user, nonuser = df.TT4G36.eq(1), df.TT4G36.eq(2)
    put("36", "최근 12개월간 수업·학생 학습 지원에 AI 사용",
        "유효응답", user | nonuser, user)

    def ai_item(code, label, complete, used):
        # 36번에서 ‘아니요’로 답한 사람은 37번으로 가지 않는다.
        # AI 사용자 중 해당 용도를 무응답으로 둔 사람은 양쪽 분모에서 제외한다.
        put(code, label, "미사용자 포함", nonuser | (user & complete), user & used)
        put(code, label, "AI 사용자만", user & complete, user & used)

    for q, name in [
        ("37E", "학생에게 맞게 수업 자료 난이도 자동 조절"),
        ("37G", "학생 참여 또는 수행·성취 자료 검토"),
        ("37F", "학생 피드백 또는 학부모·보호자 소통 문구 작성"),
    ]:
        x = df["TT4G" + q]
        ai_item(q, name, x.isin([1, 2]), x.eq(1))

    e, g = df.TT4G37E, df.TT4G37G
    complete = e.isin([1, 2]) & g.isin([1, 2])
    ai_item("37E·G", "난이도 조절과 자료 검토 중 하나 이상", complete, e.eq(1) | g.eq(1))
    ai_item("37E·G", "난이도 조절과 자료 검토 모두", complete, e.eq(1) & g.eq(1))

    for q, label in [
        ("53F", "평가로 배운 내용의 습득 여부 확인"),
        ("55C", "학생이 이해하기 어려워할 때 설명 방식 변경"),
        ("55E", "이해도 확인을 위해 다양한 난이도로 질문"),
        ("77D", "과도한 행정업무로 인한 스트레스"),
        ("77E", "결근 교사로 인한 추가 업무 스트레스"),
        ("77J", "학부모·보호자의 우려에 대응하는 스트레스"),
    ]:
        x = df["TT4G" + q]
        base = "상당히·매우" if q.startswith("77") else "자주·항상"
        put(q, label, base, x.isin([1, 2, 3, 4]), x.isin([3, 4]))

    x = df.TT4G35I
    put("35I", "AI가 학생 데이터의 개인정보 보호·보안을 위협한다는 인식",
        "동의·매우 동의", x.isin([1, 2, 3, 4, 5]), x.isin([3, 4]))
    h = df.TT4G16F
    put("16F", "최근 온전한 한 주의 일반 행정업무 시간", "전일제 교사",
        df.T4TEMPWH.eq(1) & h.notna(), h, percent=False)
    return result


def report(rows):
    lines = [
        "# 한국 중학교 교사의 AI 활용과 업무 부담",
        "",
        "OECD TALIS 2024 한국 중학교 공개 표본은 169개교 교사 3,098명이다. "
        "이 표는 교사가 보고한 경험과 인식을 보여 준다. 제안한 앱의 이용 의향이나 시간 절감 효과는 조사하지 않았다.",
        "",
        "| 문항 | 조사 내용 | 기준 | 해당 인원 | 유효응답 | 가중 추정치 | 95% 신뢰구간 |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        unit = "%" if r["yes"] is not None else "시간"
        count = f"{r['yes']:,}" if r["yes"] is not None else "—"
        lines.append(f"| {r['code']} | {r['label']} | {r['base']} | {count} | {r['n']:,} | "
                     f"{r['value']:.1f}{unit} | {r['low']:.1f}–{r['high']:.1f}{unit} |")
    lines += [
        "", "## 해석하는 방법", "",
        "- 인원은 실제 응답자 수다. 비율과 평균은 교사 가중치 TCHWGT로 추정해 단순 인원 비율과 다를 수 있다.",
        "- OECD 설문은 문항을 나눠 제시한다. 문항별 무응답도 제외하므로 유효응답 수가 다르다.",
        "- 37번은 36번에서 수업이나 학생 학습 지원에 AI를 사용했다고 답한 교사에게만 제시됐다. "
        "‘미사용자 포함’ 추정치는 36번의 미사용자를 해당 용도 미사용으로 간주해 따로 계산했다.",
        "- 37E·G는 두 문항 모두에 유효하게 응답한 AI 사용자만 포함한 뒤 기준에 따라 미사용자를 추가했다. "
        "두 용도를 같은 수업에 썼는지, 한 앱으로 처리하기를 원하는지는 알 수 없다.",
        "- 37G는 오개념 판별보다 넓은 활동이다. 37F는 학생 피드백과 보호자 소통을 한 문항에 묶었다. "
        "53·55번은 조사에서 지정한 특정 학급의 수업에 대한 응답이다.",
        "- 35I의 분모에는 ‘모르겠다’ 응답을 포함했다. 77번의 분모는 업무별 유효응답자이며 해당 업무 경험자로 한정하지 않았다.",
        "- 근사 95% 신뢰구간은 OECD의 반복가중치 TRWGT1–100과 Fay 방식 BRR(계수 0.5)로 구한 표준오차를 사용했다. "
        "조사 시점 이후의 변화와 자기보고 오차는 반영하지 않는다. OECD의 한국 중학교 교사 표본 참여 평가는 Fair다.",
        "", "## 근거 자료", "",
        "- [OECD 공개 원자료](https://webfs.oecd.org/talis/index.html)에서 2024 Teachers Stata 파일의 btgintt4.dta, CNTRY=KOR를 분석했다.",
        "- [교사 설문지](https://www.oecd.org/content/dam/oecd/en/about/programmes/edu/talis/talis2024questionnaires/TALIS2024TeacherQuestionnaireISCED1-2-3.pdf#page=22)에서 번호와 응답 범주를 확인할 수 있다.",
        "- [표본 및 참여율](https://www.oecd.org/en/publications/results-from-talis-2024_90df6235-en/full-report/technical-notes-on-sampling-participation-rates-and-adjudication_1067298b.html)과 [사용자 지침](https://one.oecd.org/document/EDU/TALIS/GB%282025%299/en/pdf#page=63)을 참고했다.",
        "- [OECD 한국 요약](https://www.oecd.org/en/publications/results-from-talis-2024-country-notes_e127f9e2-en/korea_3d2c0051-en.html)에서 업무 부담과 전일제 행정 시간을 대조했다.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stata", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    content = report(summarize(load_korea(args.stata)))
    if args.out:
        if args.out.suffix.lower() != ".md":
            cli.error("--out에는 마크다운(.md) 파일 경로를 사용하세요.")
        args.out.write_text(content, encoding="utf-8")
    else:
        print(content)
