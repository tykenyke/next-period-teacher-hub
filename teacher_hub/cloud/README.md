# 다음 교시 · Streamlit에서 나이스와 GPT 사용하기

## 교사가 GPT를 사용하는 방법

방문자는 로그인하거나 API 키를 입력할 필요가 없습니다. 학교를 선택하거나 예시 학급을 연 뒤 **반별 진도 조정**, **학습지 만들기**, **시험지 만들기**, **공문 마감 관리**, **가정통신문 점검**, **주간 안내장**에서 AI 버튼을 누릅니다. 검토 화면에서 전송할 내용을 확인합니다. **돌아가기**를 누르면 보내지 않습니다.

학생 이름, 연락처, 개별 성적, 비공개 공문 등은 먼저 지우세요. 자동 검사에서 놓치는 정보가 있을 수 있습니다. AI 실행을 확정하면 해당 기능에 필요한 입력과 참고 자료가 Streamlit 서버를 거쳐 OpenAI로 전송됩니다. PDF 파일 자체는 브라우저에서 읽지만 추출한 본문을 AI 입력에 두면 그 내용도 전송됩니다. 결과는 수업에 쓰기 전에 교사가 확인하세요.

운영자의 OpenAI 계정에 사용료가 청구됩니다. 학습지·시험지는 16문항씩 나누어 요청하므로 한 번에 여러 건이 청구될 수 있습니다. 같은 세션에서 같은 요청 ID의 재실행은 차단하지만, 다시 실행하거나 다른 탭에서 새로 요청하면 추가 비용이 생길 수 있습니다. 이미 전송한 요청은 화면에서 중단해도 비용이 발생할 수 있습니다.

### GPT 연결과 비용 관리

Streamlit 서버에 자체 OpenAI 키가 있으면 해당 키를 사용해 OpenAI에 직접 요청합니다. 자체 키가 없고 Streamlit Secrets에 나이스 키를 설정한 경우에는 [다음 교시 Sites 서버](https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/)의 GPT 연결 상태와 모델을 확인합니다. 준비가 되어 있으면 업무 종류, 학교급, 검토한 입력과 참고 자료를 담은 `context`를 이 서버에서 받아 `gpt-6.3-astra`로 처리합니다. 두 서버 간에 API 키나 로그인 쿠키를 주고받지 않습니다. 전송 전에 학생 정보와 비공개 자료를 꼭 삭제하세요.

운영자는 사용 중인 키의 사용량을 확인하세요. Sites를 거치는 요청은 기존 공개 사이트와 같은 한도를 사용하며, 이 한도가 총비용을 제한하지는 않습니다. Streamlit 키만 제거하면 Sites 연결이 활성화될 수 있습니다. 두 앱에서 GPT 사용을 완전히 중지하려면 양쪽의 OpenAI 키 설정을 확인하고 비활성화하세요. 나이스 키는 유지하세요.

## 나이스 연결

Streamlit 서버가 매번 나이스 공식 도메인으로 직접 조회합니다. Streamlit Secrets에 키를 설정한 배포에서는 도메인 이름을 찾지 못했을 때만 검증된 국내 공식 서버 주소로 직접 연결합니다. 화면의 ‘나이스 공식 서버 직접 조회 완료 (PC 중계 없음)’는 이 방식으로 조회하고 모든 자료가 정상 응답했을 때 표시됩니다. 공개되지 않은 항목은 미등록으로 표시합니다.

### 서버 주소 관리

2027년 1월 2일 국내 DNS에서 확인한 공식 호스트의 공개 IPv4 주소를 서버 전용 [neis_origin.json](neis_origin.json)에 기록했습니다. KRNIC 등록 국가, 기본 TLS 인증서 검증, 키 없는 학교 정보 조회가 모두 정상인 것을 확인했습니다. 매 연결은 항상 443 포트와 `open.neis.go.kr`의 SNI·Host를 사용하며 리디렉션을 거부합니다. 주소를 사용할 때 첫 요청 전과 이후 10분이 지난 첫 요청에 키 없이 학교 정보 응답을 다시 검사합니다. 성공한 검사 시각만 유지하고 검사 응답은 재사용하지 않습니다.

주소 변경 시 국내 DNS에서 공식 도메인의 새 A 레코드를 다시 확인하고 등록 국가, 인증서 신뢰 체인과 도메인 일치, 키 없는 `/hub/schoolInfo?Type=json&pIndex=1&pSize=10`의 정상 JSON 응답을 검사합니다. 검증된 주소와 확인일을 함께 수정해 다시 배포하고 앱을 재시작합니다. 일반 DNS가 정상화되면 새 조회는 자동으로 기본 연결을 사용합니다.

Streamlit 배포본의 나이스 조회는 Sites나 PC 연결 프로그램을 거치지 않습니다. PC가 꺼져 있어도 공식 서버에 직접 연결합니다. 인증서 검증 실패, 인증 오류, 요청 한도 초과 또는 연결 장애가 발생하면 해당 자료의 조회 실패를 표시하고 계산에서 제외합니다. 기존 공개 앱과 PC 연결 프로그램은 별도로 유지됩니다.

## 공개 앱 정기 점검

[점검 기록](https://github.com/tykenyke/next-period-teacher-hub/actions/workflows/public-streamlit.yml)에서 최근 실행 시각과 결과를 확인합니다. 한국 시각 2027년 1월 2일부터 2월 7일 일요일까지 매일 01:23, 05:23, 09:23, 13:23, 17:23, 21:23에 예약합니다. 점검 설정이나 검사 코드가 `main`에 반영돼도 기간 안에는 한 번 실행합니다.

GitHub의 Chrome이 [공개 앱](https://next-period-teacher.streamlit.app/)을 로그인 없이 열어 서울인헌초 나이스 조회와 반별 비교 계산을 확인합니다. 이 작업은 PC에 의존하지 않습니다. [공개 저장소용 무료 표준 실행 환경](https://docs.github.com/en/billing/concepts/product-billing/github-actions)에서 저장소 읽기 권한만 사용하며, 별도 API 키나 사용자 문서는 넣지 않습니다. 실제 학교 조회에는 앱의 나이스 호출 한도가 적용됩니다.

[Streamlit 휴면 정책](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app#app-hibernation)에 따르면 12시간 동안 트래픽이 없으면 앱이 휴면 상태로 전환됩니다. [GitHub 예약 실행](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)은 지연되거나 누락될 수 있어 상시 가동을 보장하지 않습니다. 점검은 휴면 해제 버튼을 누르지 않습니다. 실패하면 기록에서 해당 실행을 열어 오류를 확인하고, 휴면 화면이면 앱에서 **Yes, get this app back up!**을 선택한 뒤 다시 확인합니다.

예약 점검을 중지하려면 점검 기록의 **… → Disable workflow**를 선택합니다. 2월 8일 0시부터는 예약 이벤트가 발생해도 날짜 확인에서 멈추며 자동으로 앱에 접속하지 않습니다. 수동 확인은 **Run workflow**에서 `main`을 선택합니다.

## Community Cloud 배포

1. [Streamlit Community Cloud](https://share.streamlit.io/)에 로그인해 **Create app**에서 GitHub 배포를 선택합니다.
2. **Paste GitHub URL**에 [실행 파일 주소](https://github.com/tykenyke/next-period-teacher-hub/blob/main/teacher_hub/cloud/app.py)를 넣습니다. 저장소가 `tykenyke/next-period-teacher-hub`, 브랜치가 `main`, 실행 파일이 `teacher_hub/cloud/app.py`인지 확인합니다.
3. **Advanced settings**에서 Python 3.12 또는 3.11을 선택합니다. **Secrets**에 나이스 키를 입력합니다. OpenAI에 직접 연결할 때만 아래 OpenAI 항목을 추가합니다. Sites 연결을 사용할 때는 두 OpenAI 항목을 생략하세요. 기존 앱에서는 다른 설정을 보존한 채 필요한 항목만 추가합니다.

   ```toml
   NEIS_API_KEY = "발급받은 나이스 키"
   OPENAI_API_KEY = "운영자의 OpenAI 키"
   OPENAI_MODEL = "gpt-6.3-astra"
   ```

4. **Save** 후 **Deploy**를 누릅니다. 생성된 앱 주소를 열고 아래 학교 조회를 확인합니다. 실행 파일 옆의 [requirements.txt](requirements.txt)가 설치 대상입니다. [공식 배포 절차](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [설치 파일 선택 순서](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

방문자는 키를 입력하지 않습니다. 키 변경은 앱의 **Settings → Secrets**에서 처리합니다. 실제 키, `.env`, `.streamlit/secrets.toml`은 GitHub에 올리지 마세요. [Streamlit 비밀 설정 안내](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## 로컬 실행

저장소 최상위의 `.env`에 있는 `NEIS_API_KEY`, `OPENAI_API_KEY`, `OPENAI_MODEL`을 사용할 수 있습니다. Python 3.11 또는 3.12 가상환경에서 저장소 최상위 폴더를 기준으로 실행합니다.

```sh
python -m pip install -r teacher_hub/cloud/requirements.txt
python -m streamlit run teacher_hub/cloud/app.py
```

기본 주소는 [http://localhost:8501](http://localhost:8501)입니다. 처음 실행할 때 서버는 jsDelivr에서 Pyodide 실행 파일을 받아 무결성을 확인합니다. 기본 계산과 문서·PDF 처리는 브라우저에서 진행합니다. OpenAI 키가 없으면 AI 기능을 제외한 기본 기능을 사용할 수 있습니다.

## 유료 호출 없이 AI 연결 확인

* `teacher_hub`에서 `python -m unittest test_cloud_ai test_cloud_ai_site test_streamlit`을 실행하면 가상 응답으로 AI 입력 검증, 중복 요청 차단, 키 보호와 나이스 조회를 확인합니다.
* Chrome과 `playwright==1.66.1`이 설치된 환경에서 저장소 최상위의 `python teacher_hub/cloud/check_public_ai.py`를 수동으로 실행합니다. 공개 앱에 로그인하지 않고 여섯 메뉴의 전송 검토 화면까지 열고 돌아옵니다. OpenAI 응답 자체는 확인하지 않습니다.
* 예약된 나이스 점검에는 AI 생성 요청을 포함하지 않습니다.

## 실시간 조회 확인

1. **우리 학교 검색**에서 학교급을 고른 뒤 학교명과 주소를 확인합니다. 학교가 검색되지 않으면 **목록 갱신**을 누릅니다. 검색용 학교 목록과 실제 수업 자료는 별도로 관리됩니다.
2. 제주 노형중학교 2학년 1반, 2026년 11월 1일~30일을 선택하고 급식을 포함해 조회합니다. **반별 진도 조정**에서 학급·학사일정·시간표·급식 건수를 확인합니다. **학교 자료 다시 조회**를 눌러 조회 시각이 바뀌는지 확인합니다.
3. 울산 고헌초등학교 6학년과 대전고등학교 2학년은 2026년 11월 9일~15일로 조회합니다. **학사일정 달력**에서 해당 월의 일정도 확인합니다.

조회 기간은 같은 학년도 안에서 최대 366일입니다. 31일씩 나눠 요청하고 한 응답이 1,000건을 넘으면 다음 페이지를 읽습니다. 학교 자료를 명시적으로 다시 조회하면 나이스에 새 요청을 보냅니다. 수업 계산에는 해당 탭에서 조회한 자료를 사용합니다.

학교가 공개하지 않은 자료는 미등록으로 표시합니다. 통신 실패나 누락 구간은 계산에서 제외하며 보관본으로 채우지 않습니다. 배포 후에는 클라우드에서 나이스에 연결되는지 꼭 확인하세요. 로컬 조회가 성공해도 클라우드의 네트워크나 API 사용 한도에 따라 결과가 달라질 수 있습니다.

개발자는 Node.js와 Chrome, `playwright-core`를 준비하고 저장소 최상위에서 `node teacher_hub/cloud/test_live.cjs`로 17개 시도교육청의 학교 18곳과 장기간 조회를 검사할 수 있습니다. 기본 대상은 로컬 8501 포트입니다. 배포본을 검사할 때는 `HUB_URL`에 공개 앱 주소를 설정합니다. Chrome 설치 경로가 기본 Windows 경로와 다르면 `CHROME_PATH`에 실행 파일 경로를 지정하세요. 이 검사는 실제 나이스 사용량에 포함됩니다.
