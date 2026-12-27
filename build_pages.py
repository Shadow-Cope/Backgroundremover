import shutil
import json
from pathlib import Path

root = Path(__file__).resolve().parent
out = root / "docs"
out.mkdir(exist_ok=True)
for name in ("style.css", "logo.png", "app.js"):
    shutil.copy2(root / "static" / name, out / name)
html = (root / "static/index.html").read_text(encoding="utf-8")
html = html.replace('href="/static/', 'href="./').replace('src="/static/', 'src="./')
html = html.replace('<script src="./app.js" defer>', '<script src="./browser.js" defer></script>\n<script src="./app.js" defer>')
html = html.replace('Local processing', 'Browser processing')
(out / "index.html").write_text(html, encoding="utf-8")
app = (out / "app.js").read_text(encoding="utf-8")
start = app.index("    const form = new FormData()")
end = app.index("    if (resultUrl)", start)
app = app[:start] + "    const blob = await window.removeInBrowser(selected, settings(), message => status.textContent = message);\n" + app[end:]
(out / "app.js").write_text(app, encoding="utf-8")
shutil.copy2(root / "pages/browser.js", out / "browser.js")
modeldir = out / "model"
modeldir.mkdir(exist_ok=True)
import json
source = root / "pages/u2net.onnx"
manifest = modeldir / "manifest.json"
if source.exists():
    parts = []
    with source.open("rb") as stream:
        while data := stream.read(8 * 1024 * 1024):
            name = f"part-{len(parts):03}.bin"
            (modeldir / name).write_bytes(data)
            parts.append({"name": name, "size": len(data)})
    manifest.write_text(json.dumps(parts), encoding="utf-8")
elif not manifest.exists():
    raise RuntimeError("Missing browser model parts")
(out / ".nojekyll").touch()
print(f"Built {out} with compact browser model")

# Browser mode currently supports softness only.
import re
page = out / "index.html"
html = page.read_text(encoding="utf-8")
html = re.sub(r'<label for="shift">.*?</label>', '', html, flags=re.S)
html = re.sub(r'<div class="toggles">.*?</div>', '', html, flags=re.S)
html = re.sub(r'<div class="presets".*?</div>', '', html, flags=re.S)
html = html.replace('id="shift" type=', 'id="shift" type=')
html = html.replace('</body>', '<div hidden><input id="shift" value="0"><output id="shift-value"></output><input id="refine" type="checkbox"><input id="clean" type="checkbox"></div></body>')
page.write_text(html, encoding="utf-8")

page.write_text(page.read_text(encoding="utf-8").replace('./browser.js"', './browser.js?v=5"').replace('./app.js"', './app.js?v=5"'), encoding="utf-8")
appfile = out / "app.js"
appfile.write_text(appfile.read_text(encoding="utf-8").replace("error.message || 'Could not connect to the local server.'", "'Browser processing failed: ' + String(error?.message || error)"), encoding="utf-8")
