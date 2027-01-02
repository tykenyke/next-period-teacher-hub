"""Package only the browser application, never the repository or server secrets."""
from pathlib import Path
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

from public_site.build import FILES, WEB, install_runtime

ROOT = Path(__file__).resolve().parents[1]

# When a cross-origin host blocks frame access, scroll inside the document.
# Keep the print layout unrestricted and let open dialogs lock the background.
SCROLL_STYLE = """<style>
@media screen {
  html.inner-scroll { height: 100%; overflow: hidden; }
  html.inner-scroll body { height: 100%; }
  html.inner-scroll body:not(:has(dialog[open])) { overflow-y: auto; }
}
</style>"""


def prepare(folder):
    web = ROOT / "web"
    for item in WEB:
        target = folder / item
        if target.suffix not in {".js", ".html", ".css"}:
            shutil.copyfile(web / item, target)
            continue
        # Streamlit mounts a component under /component/<name>/index.html.
        text = (web / item).read_text(encoding="utf-8").replace("/web/", "./")
        if item == "index.html":
            text = text.replace("</head>", SCROLL_STYLE + "\n</head>")
            text = text.replace('<script defer src="./app.js">',
                                '<script defer src="./channel.js"></script>\n<script defer src="./app.js">')
            text = text.replace("나이스 교육정보 개방 포털 연동", "Streamlit · 나이스 실시간 조회")
        target.write_text(text, encoding="utf-8")
    for name in ("channel.js", "worker.js"):
        shutil.copyfile(ROOT / "cloud" / name, folder / name)
    # Community Cloud returns HTTP 500 for .zip component URLs. Keep ZIP
    # contents intact and serve the two archives as binary component assets.
    with ZipFile(folder / "hub.bin", "w", ZIP_DEFLATED) as bundle:
        for item in FILES:
            if item.endswith(".py"):
                bundle.write(ROOT / item, item)
        bundle.write(ROOT / "public_site" / "bridge.py", "bridge.py")
    runtime = folder / "runtime"
    runtime.mkdir()
    install_runtime(runtime, runtime)
    (runtime / "python_stdlib.zip").rename(runtime / "python_stdlib.bin")
