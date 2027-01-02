"""Build a sanitized standalone checkout or rebuild it with python build.py."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import sys
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

APP = Path(__file__).resolve().parent
FILES = ("neis.py", "school.py", "curriculum.py", "document_checks.py", "language.py", "services.py", "meals.py", "worksheets.py",
         "exams.py", "hub_core.py", "data/schools.json", "data/elementary_schools.json",
         "data/high_schools.json")
WEB = """vault.js desk.js progress.js progress.css studio.js support.js workspace.css paper-tools.js paper-export.js paper-tools.css paper-hwpx.json paper-hwpx-LICENSE.txt index.html app.css app.js calendar.css calendar.js case-presets.json cases25.html cases25.js
elementary-presets.json elementary.svg elementary25.html exam.css exam.js high-presets.json
high.svg high25.html levels.css mark.svg math-text.js middle.svg notice-checks.html notice-presets.json
Pretendard-LICENSE.txt PretendardVariable.woff2 worksheet.css worksheet.js""".split()
RUNTIME = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/"
HASHES = {
    "pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac",
    "pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72",
    "pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91",
    "pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480",
    "python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b",
}


def stage(dst):
    if not (dst/".openai/hosting.json").is_file() or dst.is_relative_to(APP.parent):
        raise SystemExit("Use a separate registered site directory.")
    dst.joinpath(".gitignore").write_text("dist/\n.vendor/\n.env*\n__pycache__/\n", encoding="utf8")
    for f in ("build.py", "bridge.py", "engine.js", "client.js", "server.mjs", "live-link.mjs", "public.css"):
        shutil.copyfile(APP/f, dst/f)
    shutil.copytree(APP/"drizzle",dst/"drizzle",dirs_exist_ok=True)
    manifest = dst/".openai/hosting.json"
    hosting = json.loads(manifest.read_text(encoding="utf8"))
    if hosting.get("d1") not in (None,"DB"):
        raise ValueError("Unexpected database binding")
    hosting["d1"] = "DB"
    manifest.write_text(json.dumps(hosting,indent=2)+"\n",encoding="utf8")
    for f in [*FILES, *("web/"+w for w in WEB)]:
        target = dst/"hub"/f
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(APP.parent/f, target)


def build(root):
    dist, cache = root/"dist", root/".vendor"
    client, server = dist/"client", dist/"server"
    for folder in (client/"web", client/"runtime", server, cache, dist/".openai"):
        folder.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(root/".openai/hosting.json", dist/".openai/hosting.json")
    shutil.copytree(root/"drizzle",dist/"drizzle",dirs_exist_ok=True)
    hub = root/"hub"
    with ZipFile(client/"hub.zip", "w", ZIP_DEFLATED) as bundle:
        for f in FILES:
            bundle.write(hub/f, f)
        bundle.write(root/"bridge.py", "bridge.py")
    for w in WEB:
        if w != "index.html":
            shutil.copyfile(hub/"web"/w, client/"web"/w)
    for f in ("engine.js", "client.js", "public.css"):
        shutil.copyfile(root/f, client/f)
    html = (hub/"web/index.html").read_text(encoding="utf8")
    html = html.replace("</head>", '<link rel="stylesheet" href="/public.css">\n</head>')
    html = html.replace('<script defer src="/web/app.js">', '<script defer src="/client.js"></script>\n<script defer src="/web/app.js">')
    code = (root/"live-link.mjs").read_text(encoding="utf8")+"\n"+(root/"server.mjs").read_text(encoding="utf8")
    # Keep the model's system messages, typed responses and limits under server control.
    sys.path.insert(0, str(hub))
    from language import DEFAULT_MODEL, system_rules, SCHEMAS, REQUEST
    from worksheets import AI_BATCH
    config = {"model": DEFAULT_MODEL,
              "rules": {level: system_rules(level) for level in ("elementary","middle","high")},
              "jobs": {job: {"prompt": REQUEST[job], "schema": schema.model_json_schema()}
                       for job, schema in SCHEMAS.items()}, "batch": AI_BATCH}
    code = code.replace("__AI_CONTRACT__", json.dumps(config, ensure_ascii=False))
    (server/"index.js").write_text(code.replace("__HUB_PAGE__", json.dumps(html,ensure_ascii=False)),encoding="utf8")

    assets = install_runtime(cache, client/"runtime")
    allowed = set("web/"+w for w in WEB if w != "index.html")
    allowed.update("runtime/"+w for w in assets)
    allowed.update(["hub.zip", "client.js", "engine.js", "public.css"])
    actual = {p.relative_to(client).as_posix() for p in client.rglob("*") if p.is_file()}
    if actual != allowed:
        raise ValueError("Unexpected asset list. Use a fresh output directory.")
    print("Built", len(allowed), "assets and one Worker")


def install_runtime(cache, destination):
    """Install the same checksum-verified browser runtime on both hosts."""
    def download(item):
        name, expected = item
        path = cache/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            with urlopen(RUNTIME+name, timeout=90) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Package checksum mismatch: "+name)
            path.write_bytes(data)
        if cache != destination:
            shutil.copyfile(path, destination/name)

    download(("pyodide-lock.json", HASHES["pyodide-lock.json"]))
    packages = json.loads((cache/"pyodide-lock.json").read_bytes())["packages"]
    assets = HASHES.copy()
    for name in ("pydantic", "pydantic-core", "pymupdf", "typing-extensions", "typing-inspection", "annotated-types"):
        package = packages[name]
        assets[package["file_name"]] = package["sha256"]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(download, assets.items()))
    return assets


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dest = Path(sys.argv[1]).resolve()
        stage(dest)
    else:
        dest = APP
    build(dest)
