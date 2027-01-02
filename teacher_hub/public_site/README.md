# 다음 교시 공개 버전

[공개 앱](https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/)은 Sites에서 실행된다. 배포된 버전은 로컬 서버나 GitHub의 새 커밋과 독립적으로 동작한다.

- 학교 목록은 나이스 학교기본정보에서 유효한 학교 코드가 있는 항목으로 구성한다. **목록 갱신**으로 현재 목록을 다시 확인할 수 있다.
- 학급·일정·시간표·급식을 조회할 때마다 새 요청을 보낸다. 기간은 같은 학년도 안에서 최장 366일까지이고, 31일 이하로 나눠 한 번에 네 요청까지 실행한다. 한 요청의 응답이 1,000건을 넘으면 다음 페이지를 이어서 가져온다.
- 명시적인 재조회는 항상 나이스에 요청한다. 같은 요청 직후의 시수 계산에서는 최대 60초간 그 응답을 공유한다. 요청에 실패한 구간에는 이전 응답을 대입하지 않는다. 월간 일정도 같은 원칙을 따른다.
- 문서와 PDF, 시험지 편집 내용은 각 탭의 브라우저 안에서 처리한다. Pyodide가 같은 Python 계산 모듈을 불러온다. PDF 모듈은 PDF를 처음 열 때만 내려받는다. 기기 저장을 선택한 문서와 개인 일정은 같은 브라우저의 저장 공간에 남는다. 공용 PC에서는 작업 전 저장·화면 설정을 확인한다.
- 모든 방문자가 별도 로그인이나 개인 키 입력 없이 GPT를 사용할 수 있다. **AI** 버튼을 누르고 전송할 내용을 확인한다. **돌아가기**를 누르면 요청을 보내지 않는다. 실행을 확정하면 해당 작업에 필요한 입력과 참고 자료를 OpenAI에 보낸다. 학생 이름, 연락처, 성적, 비공개 문서는 먼저 제거한다. PDF에서 추출한 본문도 검토한다.
- 운영자가 Sites 비밀 환경 변수에 등록한 `OPENAI_API_KEY`를 사용한다. 키가 없으면 GPT가 꺼지고 기본 기능은 계속 사용할 수 있다. 기존 `AI_OWNER_EMAIL` 값은 읽지 않는다. 서버에서 지원할 업무, 모델, 지시문과 출력 규격을 결정한다.
- 운영자의 OpenAI 계정에 요금이 청구된다. 서버 실행 단위별로 동시에 3건, 1분에 최대 90건까지 처리한다. 학습지와 시험지는 16문항 단위로 나눠 여러 번 요청할 수 있다. 출처 확인과 요청 제한만으로 자동 호출을 모두 막거나 총비용 상한을 보장할 수 없다. 사용량을 확인하고 필요한 경우 해당 사이트의 OpenAI 키를 제거해 GPT를 중지한다.

## Streamlit 앱과 함께 사용하는 GPT 서버

[다음 교시 Streamlit 앱](https://next-period-teacher.streamlit.app/)이 자체 OpenAI 키 없이 운영되는 경우에도 기존 Sites 서버의 GPT 기능을 사용할 수 있다. 교사가 전송을 확정한 업무 종류, 학교급, 검토 대상 입력과 참고 자료가 Streamlit에서 이 서버를 거쳐 OpenAI로 전달된다. 두 앱은 Sites의 GPT 사용료와 요청 한도를 공유한다. Sites 키를 제거하면 이 경로의 GPT도 중지된다. Streamlit이 자체 OpenAI 키를 사용하는 경우에는 별도로 관리한다.

서버는 사이트 내 요청과 지정된 Streamlit 요청을 구분한다. Streamlit 요청은 `Origin`이 `https://next-period-teacher.streamlit.app`이고 `X-Teacher-Client`가 `streamlit`이며 `Sec-Fetch-Site`가 없는 경우에만 허용한다. 브라우저에 교차 출처 접근을 허용하지 않는다. 요청 헤더는 외부 프로그램이 재현할 수 있어 사용자 신원을 보증하지 않는다. 모델·주소·출력 형식은 서버에서 정하며, 두 경로 모두 민감정보와 요청 크기, 동시 처리 수, 요청 빈도를 점검한다.

## 빌드와 재배포

1. 저장소 바깥에 전용 Sites 작업 폴더를 준비한다. 새로 배포할 때는 Sites에서 발급받은 프로젝트 ID를 해당 폴더의 `.openai/hosting.json`에 등록한다. 이미 배포한 앱을 갱신할 때는 기존 Sites 저장소를 사용한다.
2. Python 환경에 `teacher_hub/requirements.txt`의 의존성을 설치하고 프로젝트 루트에서 `python teacher_hub/public_site/build.py ../next-period-public`을 실행한다. 지정한 소스와 공개 학교 목록만 복사하고, 버전과 체크섬을 고정한 Pyodide 패키지로 배포 파일을 만든다. 전용 폴더에서도 `python build.py`로 같은 결과를 빌드할 수 있다.
3. 로컬 검증에는 Node 24에서 `node --env-file=.env teacher_hub/public_site/preview.mjs ../next-period-public`을 실행한다. 미리보기 주소는 `http://127.0.0.1:8796`이다.
4. Chrome과 playwright-core를 사용할 수 있는 환경에서 `node teacher_hub/public_site/test_public.cjs`로 학교급별 메뉴, 모의 AI 응답, PDF를 점검한다. `--live`는 나이스 조회를 추가하며 `HUB_URL`로 검사 대상을 선택한다. AI 요청은 모의 응답으로 대체한다.
5. `node teacher_hub/public_site/test_owner.mjs ../next-period-public`로 로그인 여부와 무관한 접근, 다른 출처 차단, 동시 요청·속도 제한 및 키 보호를 모의 검증한다. `--live`를 붙이면 환경 변수의 키로 예시 수업안 1건을 실제 요청하며 요금이 발생할 수 있다.
6. Sites 작업 폴더에서 소스와 빌드 결과를 함께 패키징하고 기존 사이트에 새 버전을 발행한다. 배포 후에는 로그인하지 않은 환경에서 학교급을 선택하고 공개 학사일정과 AI 검토 화면을 확인한다. 로컬 `.env`와 개인 API 키를 소스나 배포 파일에 넣지 않는다.

Chrome과 `playwright==1.66.1`이 있는 환경에서 `python teacher_hub/cloud/check_public_ai.py --sites`를 실행하면 여섯 메뉴의 AI 검토 화면을 확인하고 실행 전에 돌아간다. 실제 GPT 요청은 보내지 않는다.

## 실시간 연결 운영

공개 사이트가 나이스 주소를 찾는 도중 HTTP 530 오류가 반복되어 국내에서 실행하는 별도 연결 프로그램을 추가했다. 사이트는 연결 프로그램이 동작 중이면 그 경로를 먼저 사용한다. 연결 프로그램이 없거나 제한 시간 내에 답하지 못하면 기존 서버가 직접 나이스를 호출한다. 두 경로에서 모두 실패하면 해당 기간과 항목이 표시된다. 정상 응답에 등록 내역이 없는 경우는 별도로 표시한다.

- **실행 환경**은 나이스와 공개 사이트에 HTTPS로 접속 가능한 컴퓨터 또는 상시 서버다. Windows에서는 프로젝트 루트의 `NEIS-live.cmd`로 실행한다. 해당 창을 닫거나 PC를 끄면 이 경로가 중단된다. 자동 시작 설정은 변경하지 않는다.
- **비밀 설정**으로 사이트와 연결 프로그램 양쪽에 동일한 `NEIS_LINK_TOKEN`을 설정한다. 충분히 긴 무작위 값을 사용하고 유출 시 양쪽에서 교체한다. 사이트는 비밀 환경 변수로 관리하고, 프로그램은 환경 변수 또는 프로젝트 루트의 `.env.neis-link`를 읽는다. `NEIS_API_KEY`는 양쪽의 비밀 환경 변수 또는 프로그램이 실행되는 프로젝트 루트의 `.env`에서 읽는다.
- **연결 방식**은 외부로 나가는 HTTPS 요청만 사용한다. 요청할 수 있는 데이터 종류, 학교 코드, 학년, 날짜, 페이지를 서버와 연결 프로그램에서 각각 검사한다. 사용자 입력 문서, 개인 일정, 학습지, AI 요청은 이 경로를 거치지 않는다.
- **일회용 요청**은 D1의 `neis_live` 테이블에서 무작위 요청 번호로 분리한다. 같은 번호로 두 번 응답할 수 없다. 결과를 전달한 후 요청 행을 삭제하며, 중단된 요청은 다음 연결 확인 시 20초를 넘겼으면 지운다. 서버는 응답을 재사용하지 않으며 자료를 확보하지 못한 요청에 과거 자료를 반환하지 않는다. 사용 중인 연결 프로그램은 요청이 없을 때도 주기적으로 사이트에 접속한다.
- **서버 이전**은 `teacher_hub/public_site`에서 `docker build -f Dockerfile.neis -t next-period-neis .`로 이미지를 만들고, 두 환경 변수를 실행 환경에서 주입한 뒤 `docker run -d --restart unless-stopped --name next-period-neis -e NEIS_API_KEY -e NEIS_LINK_TOKEN next-period-neis`로 실행한다. 외부 수신 포트가 필요 없다. 학교 네트워크에서 사용하려면 해당 서버의 접속 정책을 확인한다.

## 검증

- `python teacher_hub/public_site/check_live.py --extended`는 17개 시도 초·중·고 18곳과 46일간의 서울인헌초 사례에서 나이스 직접 요청과 공개 사이트의 자료를 대조한다. 공개하는 필드만 행 단위로 비교하고, 건수와 소요 시간만 기록한다. `--report`로 결과 파일 위치를 지정할 수 있다.
- `node teacher_hub/public_site/test_link.mjs ../next-period-public`과 `node teacher_hub/public_site/test_neis.mjs ../next-period-public`로 연결 인증, 한 번만 전달되는 응답, 서버 직접 연결, 오류 처리를 검사한다.
- `test_school.cjs`와 `test_calendar.cjs`는 연결 실패 상황에서 보관 자료가 나타나지 않는지 검사한다. `--live`를 추가하면 실제 조회를 검사한다. `test_regions.cjs`는 초·중·고 세 학교의 실제 조회와 새로고침을 확인한다. `HUB_URL`에 검사할 사이트의 주소를 설정한다.
