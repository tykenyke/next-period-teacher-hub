# 다음 교시 · Streamlit에서 나이스 조회하기

Streamlit 서버가 나이스에 직접 연결합니다. Streamlit Secrets에 키를 설정하면 직접 연결 실패나 나이스 서버 오류(5xx) 때만 [기존 공개 앱](https://next-period-teacher-hub.deep-spool-1861.chatgpt.site/)을 통해 공개 학교 자료를 실시간으로 다시 조회합니다. 키와 작성 문서는 보조 경로로 보내지 않습니다. 인증 오류, 요청 한도 초과, 빈 응답과 자료 불일치 때는 보조 경로를 쓰지 않습니다. 보조 경로가 국내 연결 프로그램을 이용할 때는 해당 PC도 켜져 있어야 합니다. 로컬에서만 실행한 경우에는 앱을 실행한 PC를 켜 두어야 합니다.

## Community Cloud 배포

1. [Streamlit Community Cloud](https://share.streamlit.io/)에 로그인해 **Create app**에서 GitHub 배포를 선택합니다.
2. **Paste GitHub URL**에 [실행 파일 주소](https://github.com/tykenyke/next-period-teacher-hub/blob/main/teacher_hub/cloud/app.py)를 넣습니다. 저장소가 `tykenyke/next-period-teacher-hub`, 브랜치가 `main`, 실행 파일이 `teacher_hub/cloud/app.py`인지 확인합니다.
3. **Advanced settings**에서 Python 3.12 또는 3.11을 선택합니다. **Secrets**에 다음 한 줄의 따옴표 안을 실제 발급 키로 바꿔 입력합니다.

   ```toml
   NEIS_API_KEY = "발급받은 나이스 키"
   ```

4. **Save** 후 **Deploy**를 누릅니다. 생성된 앱 주소를 열고 아래 학교 조회를 확인합니다. 실행 파일 옆의 [requirements.txt](requirements.txt)가 설치 대상입니다. [공식 배포 절차](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [설치 파일 선택 순서](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

방문자는 키를 입력하지 않습니다. 키 변경은 앱의 **Settings → Secrets**에서 처리합니다. 실제 키, `.env`, `.streamlit/secrets.toml`은 GitHub에 올리지 마세요. [Streamlit 비밀 설정 안내](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## 로컬 실행

저장소 최상위의 `.env`에 `NEIS_API_KEY`가 있으면 그대로 사용합니다. Python 3.11 또는 3.12 가상환경에서 저장소 최상위 폴더를 기준으로 실행합니다.

```sh
python -m pip install -r teacher_hub/cloud/requirements.txt
python -m streamlit run teacher_hub/cloud/app.py
```

기본 주소는 [http://localhost:8501](http://localhost:8501)입니다. 처음 실행할 때 서버는 jsDelivr에서 Pyodide 실행 파일을 받아 무결성을 확인합니다. 계산과 문서·PDF 처리는 브라우저에서 진행합니다. AI는 Streamlit에서 꺼져 있으며, 기존 공개 앱에서는 소유자가 로그인한 뒤 사용할 수 있습니다.

## 실시간 조회 확인

1. **우리 학교 검색**에서 학교급을 고른 뒤 학교명과 주소를 확인합니다. 학교가 검색되지 않으면 **목록 갱신**을 누릅니다. 검색용 학교 목록과 실제 수업 자료는 별도로 관리됩니다.
2. 제주 노형중학교 2학년 1반, 2026년 11월 1일~30일을 선택하고 급식을 포함해 조회합니다. **반별 진도 조정**에서 학급·학사일정·시간표·급식 건수를 확인합니다. **학교 자료 다시 조회**를 눌러 조회 시각이 바뀌는지 확인합니다.
3. 울산 고헌초등학교 6학년과 대전고등학교 2학년은 2026년 11월 9일~15일로 조회합니다. **학사일정 달력**에서 해당 월의 일정도 확인합니다.

조회 기간은 같은 학년도 안에서 최대 366일입니다. 31일씩 나눠 요청하고 한 응답이 1,000건을 넘으면 다음 페이지를 읽습니다. 학교 자료를 명시적으로 다시 조회하면 나이스에 새 요청을 보냅니다. 수업 계산에는 해당 탭에서 조회한 자료를 사용합니다.

학교가 공개하지 않은 자료는 미등록으로 표시합니다. 통신 실패나 누락 구간은 계산에서 제외하며 보관본으로 채우지 않습니다. 배포 후에는 클라우드에서 나이스에 연결되는지 꼭 확인하세요. 로컬 조회가 성공해도 클라우드의 네트워크나 API 사용 한도에 따라 결과가 달라질 수 있습니다.

개발자는 Node.js와 Chrome, `playwright-core`를 준비하고 저장소 최상위에서 `node teacher_hub/cloud/test_live.cjs`로 17개 시도교육청의 학교 18곳과 장기간 조회를 검사할 수 있습니다. 기본 대상은 로컬 8501 포트입니다. 배포본을 검사할 때는 `HUB_URL`에 공개 앱 주소를 설정합니다. Chrome 설치 경로가 기본 Windows 경로와 다르면 `CHROME_PATH`에 실행 파일 경로를 지정하세요. 이 검사는 실제 나이스 사용량에 포함됩니다.
