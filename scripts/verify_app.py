#!/usr/bin/env python3
"""End-to-end verification of ES modules, Service Worker assets, and live HTTP serving."""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"


def main() -> None:
    # 1. Static ES Module Import/Export verification
    js_files = list(APP_DIR.rglob("*.js"))
    exports_map = {}
    for f in js_files:
        if f.name == "sw.js":
            continue
        src = f.read_text(encoding="utf-8")
        exps = set(re.findall(r"export\s+(?:async\s+)?(?:function|const|let|var|class)\s+([A-Za-z0-9_$]+)", src))
        for m_re in re.finditer(r"export\s*\{([^}]+)\}", src):
            for part in m_re.group(1).split(","):
                tok = part.strip().split(" as ")[-1].strip()
                if tok:
                    exps.add(tok)
        exports_map[f.resolve()] = exps

    import_rx = re.compile(r"import\s*\{([^}]+)\}\s*from\s*['\"]([^'\"]+)['\"]", re.S)
    for f in js_files:
        if f.name == "sw.js":
            continue
        src = f.read_text(encoding="utf-8")
        for m in import_rx.finditer(src):
            names = [x.strip().split(" as ")[0].strip() for x in m.group(1).split(",") if x.strip()]
            target = (f.parent / m.group(2)).resolve()
            assert target.exists(), f"Missing import file {target} imported by {f}"
            for nm in names:
                assert nm in exports_map[target], f"Missing export {nm} in {target} (imported by {f})"
    print(f"PASS: Verified ES module imports/exports across {len(exports_map)} JS modules!")

    # 2. Verify SW APP_SHELL assets all exist on disk
    sw_text = (APP_DIR / "sw.js").read_text(encoding="utf-8")
    m_shell = re.search(r"const APP_SHELL = \[(.*?)\];", sw_text, re.S)
    assert m_shell, "APP_SHELL not found in sw.js"
    shell_paths = re.findall(r"['\"]([^'\"]+)['\"]", m_shell.group(1))
    for p in shell_paths:
        if p == "./":
            continue
        fp = (APP_DIR / p).resolve()
        assert fp.exists(), f"SW APP_SHELL asset missing on disk: {p}"
    print(f"PASS: All {len(shell_paths)} Service Worker APP_SHELL assets exist on disk!")

    # 3. Start serve.py and HTTP-probe every single endpoint
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "serve.py"), "--port", "18765", "--no-browser"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1.2)
        meta = json.loads((APP_DIR / "data" / "meta.json").read_text(encoding="utf-8"))
        urls = ["", "index.html", "manifest.webmanifest", "sw.js", "icons/icon.svg", "css/styles.css", "js/app.js"]
        urls += [p.lstrip("./") for p in shell_paths if p != "./"]
        urls += meta["offlineAssets"]
        seen = []
        for u in urls:
            if u not in seen:
                seen.append(u)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for u in seen:
            url = f"http://127.0.0.1:18765/{u}"
            with opener.open(url, timeout=10) as resp:
                assert resp.status == 200, f"HTTP {resp.status} for /{u}"
                ctype = resp.headers.get("Content-Type", "")
                body = resp.read()
                assert len(body) > 10, f"Empty body for /{u}"
                if u.endswith(".js"):
                    assert "javascript" in ctype, f"Bad JS Content-Type {ctype} for /{u}"
                if u.endswith(".json") or u.endswith(".webmanifest"):
                    json.loads(body.decode("utf-8"))
        print(f"PASS: HTTP 200 & valid MIME/UTF-8/JSON verified for all {len(seen)} endpoints!")
    finally:
        proc.terminate()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
