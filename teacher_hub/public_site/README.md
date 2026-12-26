# 다음 교시 공개 버전

[공개 앱](https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/)은 Sites에서 실행된다. 배포된 버전은 로컬 서버나 GitHub의 새 커밋과 독립적으로 동작한다.

- 서버는 첫 화면과 정적 파일을 제공하고, 학교 기본 정보·학급·학사일정·시간표·급식 조건만 받아 나이스에 조회한다. 서버의 비밀 환경 변수 `NEIS_API_KEY`를 사용한다. 서버는 공개 조회 결과를 잠시 재사용하며, 한 번에 31일까지만 조회한다.
- 문서와 PDF, 시험지 편집 내용은 각 탭의 브라우저 안에서 처리한다. Pyodide가 같은 Python 계산 모듈을 불러온다. PDF 모듈은 PDF를 처음 열 때만 내려받는다.
- AI 실행을 선택하면 개인 키와 필요한 입력이 브라우저에서 OpenAI Responses API로 직접 전송된다. 키를 서버에 등록하지 않는다. 공용 기기에서는 사용 후 AI 연결을 해제하고 탭을 닫는다. 로컬 버전은 기존 LangChain 실행 경로를 유지한다.

## 빌드와 재배포

1. 저장소 바깥에 전용 Sites 작업 폴더를 준비한다. 새로 배포할 때는 Sites에서 발급받은 프로젝트 ID를 해당 폴더의 `.openai/hosting.json`에 등록한다. 이미 배포한 앱을 갱신할 때는 기존 Sites 저장소를 사용한다.
2. 프로젝트 루트에서 `python teacher_hub/public_site/build.py ../next-period-public`을 실행한다. 지정한 소스와 공개 학교 목록만 복사하고, 버전과 체크섬을 고정한 Pyodide 패키지로 배포 파일을 만든다. 전용 폴더에서도 `python build.py`로 같은 결과를 빌드할 수 있다.
3. 로컬 검증에는 Node 24에서 `node --env-file=.env teacher_hub/public_site/preview.mjs ../next-period-public`을 실행한다. 미리보기 주소는 `http://127.0.0.1:8796`이다.
4. Chrome과 playwright-core를 사용할 수 있는 환경에서 `node teacher_hub/public_site/test_public.cjs`로 학교급별 메뉴, 모의 AI 응답, PDF를 점검한다. `--live`는 나이스 조회를 추가하며 `HUB_URL`로 검사 대상을 선택한다. AI 요청은 모의 응답으로 대체한다.
5. Sites 작업 폴더에서 소스와 빌드 결과를 함께 패키징하고 기존 사이트에 새 버전을 발행한다. 배포 후에는 로그인하지 않은 환경에서 학교급을 선택하고 공개 학사일정을 확인한다. 로컬 `.env`와 개인 API 키를 소스나 배포 파일에 넣지 않는다.
