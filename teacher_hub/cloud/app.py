"""Run from the repository root with streamlit run teacher_hub/cloud/app.py."""
from importlib import reload
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import streamlit as st
from streamlit.components.v1 import declare_component
from streamlit.errors import StreamlitSecretNotFoundError

HUB = str(Path(__file__).resolve().parents[1])
if HUB not in sys.path:
    sys.path.insert(0, HUB)

import neis
from cloud import assets as browser_assets
from cloud import ai, lookup
from cloud.neis_direct import open_json, open_primary


@st.cache_resource(show_spinner="다음 교시를 준비하고 있습니다…")
def browser_files(asset_version: tuple[int, ...]):
    output = TemporaryDirectory(prefix="next-period-")
    # A running Streamlit server may still hold an older version of the styles.
    reload(browser_assets).prepare(Path(output.name))
    return output


def availability(site_enabled):
    env = neis.config()
    return bool(env.get("NEIS_API_KEY")), bool(ai.active_model(env, site_enabled=site_enabled))


st.set_page_config(page_title="다음 교시 · 나이스", page_icon="📚", layout="wide")
try:
    # Streamlit exposes top-level secrets to Python through os.environ.
    secret_configured = bool(st.secrets.get("NEIS_API_KEY"))
except StreamlitSecretNotFoundError:
    secret_configured = False
# Some Cloud updates rerun the entry point with the previous module still loaded.
if not hasattr(neis, "direct_json"):
    neis = reload(neis)
if not hasattr(ai, "active_model"):
    ai = reload(ai)
if "site_enabled" not in (lookup.answer.__kwdefaults__ or {}):
    lookup = reload(lookup)
if not hasattr(ai.exams, "EXAM_LENGTHS"):
    _ = reload(ai.exams)
# Clear any relay retained by a previous Cloud deployment in this process.
neis.live_relay = None
neis.direct_json = open_json if secret_configured else None
neis.direct_open = open_primary if secret_configured else None
configured, ai_configured = availability(secret_configured)
if not configured:
    st.warning("나이스 연결 전입니다. 운영자가 Streamlit Secrets에 NEIS_API_KEY를 설정해야 학교를 조회할 수 있습니다.")

try:
    # Include the scroll styles and component scripts in Streamlit's cache key.
    cloud = Path(__file__).parent
    assets = browser_files(tuple((cloud / name).stat().st_mtime_ns
                                 for name in ("assets.py", "channel.js", "worker.js",
                                              "../web/app.js", "../web/studio.js", "../web/support.js",
                                              "../web/worksheet.js", "../services.py", "../worksheets.py",
                                              "../exams.py", "../neis.py", "../language.py")))
except Exception:
    st.error("수업 도구 파일을 준비하지 못했습니다. 네트워크 연결을 확인하고 다시 시도하세요.")
    if st.button("다시 준비하기"):
        st.rerun()
    st.stop()

hub = declare_component("next_period", path=assets.name)
st.html("""<style>
header[data-testid="stHeader"] { display: none; }
.stMainBlockContainer { padding: 0; max-width: none; }
[data-testid="stMainBlockContainer"] { padding: 0; max-width: none; }
[data-testid="stVerticalBlock"] { gap: 0; }
iframe[title$="next_period"] { height: 100dvh !important; width: 100%; display: block; }
</style>""")
params = {k: st.query_params[k][:64] for k in ("level","page","school","grade","room","from","to","case")
          if k in st.query_params}
previous = st.session_state.get("response")
message = hub(key="next-period", params=params, configured=configured, aiConfigured=ai_configured,
              response=previous, default=None)
if lookup.is_new_request(message, previous):
    st.session_state.response = lookup.answer(message, seen=st.session_state.setdefault("draft_ids", set()),
                                              site_enabled=secret_configured)
    st.rerun()
