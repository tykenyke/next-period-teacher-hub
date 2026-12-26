# 다음 교시

초등학교와 중학교 교사를 위한 수업·학급 업무 도우미입니다. 나이스 교육정보 개방 포털에서 학교별 시간표와 일정을 조회하고, 필요한 업무에서만 LangChain과 OpenAI를 이용해 초안을 만듭니다.

## 시작하기

1. Python 3.11을 설치하고 저장소를 내려받습니다.
2. Windows에서는 [teacher_hub/start.cmd](teacher_hub/start.cmd)를 실행합니다. 첫 실행 때 필요한 패키지를 설치합니다.
3. 브라우저에서 학교급을 선택합니다. 키가 없어도 예시 학급과 기본 학습지로 시작할 수 있습니다.

Windows 이외의 환경에서는 저장소 최상위 폴더에서 다음 명령을 실행합니다.

```sh
cd teacher_hub
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -X utf8 serve.py --open
```

실제 학교 조회나 AI 출제가 필요하면 [설정 예시](teacher_hub/.env.example)를 복사해 `teacher_hub/.env`를 만들고 각자 발급받은 키를 입력하세요. 학교 조회에는 `NEIS_API_KEY`, AI 초안에는 `OPENAI_API_KEY`와 해당 계정에서 사용할 수 있는 `OPENAI_MODEL`이 필요합니다. AI 실행에는 비용이 발생할 수 있습니다. 실제 키와 학생 개인정보를 저장소에 올리지 마세요.

## 주요 기능

| 기능 | 활용 방법 |
| --- | --- |
| 반별 진도 조정 | 시간표와 학교 행사를 대조해 수업 가능 차시를 비교합니다. |
| 학습지 만들기 | 학년·교과·단원·주요 내용·난이도·쪽수·문제 수를 정하고 학생용과 정답지를 따로 출력합니다. |
| 학사일정 달력 | 월간 행사와 날짜별 시간표를 확인합니다. |
| 공문 마감 관리 | 제출일과 학교 일정을 함께 검토합니다. |
| 가정통신문 점검 | 날짜, 대상 학년, 학사일정과 급식 정보에서 확인할 부분을 찾습니다. |
| 주간 안내장 | 학사일정과 교사가 입력한 전달 사항을 모아 안내문을 작성합니다. |

## 프로젝트 자료

- [앱 실행·사용·테스트 안내](teacher_hub/README.md)
- [초등·중등 학습지와 정답 예시](학습지%20예시/)
- [학교별 사례와 검증 방법](teacher_hub/cases25/README.md)
- [가정통신문 비교 자료](teacher_hub/notice_checks/README.md)
- [초기 기능 검토와 실험](TEST/) · [개발 참고 자료](docs/)

앱은 `teacher_hub/requirements.txt` 기준으로 실행합니다. 최상위 `pyproject.toml`은 초기 LangChain 실습 환경에 사용한 설정입니다.
