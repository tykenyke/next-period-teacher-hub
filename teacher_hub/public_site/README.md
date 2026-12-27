# 다음 교시 공개 버전

[공개 앱](https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/)은 Sites에서 실행된다. 배포된 버전은 로컬 서버나 GitHub의 새 커밋과 독립적으로 동작한다.

- 서버는 첫 화면과 정적 파일을 제공하고, 학교 기본 정보·학급·학사일정·시간표·급식 조건만 받아 나이스에 조회한다. 서버의 비밀 환경 변수 `NEIS_API_KEY`를 사용한다. 서버는 공개 조회 결과를 잠시 재사용하며, 한 요청은 31일 이내로 제한한다. 같은 학년도에서 최대 366일까지 선택하면 앱이 기간을 나누어 조회한다.
- 문서와 PDF, 시험지 편집 내용은 각 탭의 브라우저 안에서 처리한다. Pyodide가 같은 Python 계산 모듈을 불러온다. PDF 모듈은 PDF를 처음 열 때만 내려받는다. 기기 저장을 선택한 문서와 개인 일정은 같은 브라우저의 저장 공간에 남는다. 공용 PC에서는 작업 전 저장·화면 설정을 확인한다.
- AI는 소유자 전용이다. 첫 화면에서 **AI 로그인**을 누르고 사이트 소유자의 ChatGPT 계정으로 로그인한 뒤 작업한다. 공용 기기에서는 사용 후 **AI 로그아웃**을 누른다. 기본 기능에는 로그인이 필요 없다.
- 공개 서버에서 Sites가 인증한 계정을 확인한다. `AI_OWNER_EMAIL`과 `OPENAI_API_KEY`는 Sites의 비밀 환경 변수로만 설정한다. 로그인 정보가 없거나 다른 계정이면 AI 요청을 차단한다. 사용자가 전송 전 검토를 마치고 실행하면 필요한 입력을 OpenAI로 전송한다. 모델, 지시문과 출력 규격은 서버에서 결정한다. 문서에 포함된 개인 정보는 먼저 지운다.
- ChatGPT 로그인은 접근 권한 확인용이다. 공개 AI 요금은 소유자의 OpenAI API 계정에 적용된다. 로컬 앱은 기존 LangChain과 OpenAI를 사용한다.

## 빌드와 재배포

1. 저장소 바깥에 전용 Sites 작업 폴더를 준비한다. 새로 배포할 때는 Sites에서 발급받은 프로젝트 ID를 해당 폴더의 `.openai/hosting.json`에 등록한다. 이미 배포한 앱을 갱신할 때는 기존 Sites 저장소를 사용한다.
2. Python 환경에 `teacher_hub/requirements.txt`의 의존성을 설치하고 프로젝트 루트에서 `python teacher_hub/public_site/build.py ../next-period-public`을 실행한다. 지정한 소스와 공개 학교 목록만 복사하고, 버전과 체크섬을 고정한 Pyodide 패키지로 배포 파일을 만든다. 전용 폴더에서도 `python build.py`로 같은 결과를 빌드할 수 있다.
3. 로컬 검증에는 Node 24에서 `node --env-file=.env teacher_hub/public_site/preview.mjs ../next-period-public`을 실행한다. 미리보기 주소는 `http://127.0.0.1:8796`이다.
4. Chrome과 playwright-core를 사용할 수 있는 환경에서 `node teacher_hub/public_site/test_public.cjs`로 학교급별 메뉴, 모의 AI 응답, PDF를 점검한다. `--live`는 나이스 조회를 추가하며 `HUB_URL`로 검사 대상을 선택한다. AI 요청은 모의 응답으로 대체한다.
5. `node teacher_hub/public_site/test_owner.mjs ../next-period-public`로 빌드된 서버의 접근 제어를 모의 검증한다. 실제 GPT 호출이 필요한 경우에만 Node에 `--env-file=.env`를 추가하고 스크립트 끝에 `--live`를 붙인다. 이 경우 예시 수업안 1건을 요청하며 요금이 발생할 수 있다.
6. Sites 작업 폴더에서 소스와 빌드 결과를 함께 패키징하고 기존 사이트에 새 버전을 발행한다. 배포 후에는 로그인하지 않은 환경에서 학교급을 선택하고 공개 학사일정과 AI 로그인 안내를 확인한다. 로컬 `.env`와 개인 API 키를 소스나 배포 파일에 넣지 않는다.
