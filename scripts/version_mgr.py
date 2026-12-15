#!/usr/bin/env python3
"""
Zero-Dependency Version Snapshot & Rollback Manager for Hong Kong Field Flora
==============================================================================
Commands:
    python scripts/version_mgr.py snapshot <tag> "<description>"
    python scripts/version_mgr.py list
    python scripts/version_mgr.py restore <tag>

Snapshots include app/, scripts/, start.bat, rollback.bat, README.md, CHANGELOG.md
(excluding read-only FOHK/ & FOSZ/ source CSVs and versions/ itself).
"""
from __future__ import annotations

import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS_DIR = ROOT / "versions"
HISTORY_FILE = VERSIONS_DIR / "history.json"

INCLUDE_DIRS = ["app", "scripts"]
INCLUDE_FILES = ["start.bat", "rollback.bat", "README.md", "CHANGELOG.md"]


def load_history() -> list[dict]:
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return []


def save_history(entries: list[dict]) -> None:
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


def collect_files() -> list[Path]:
    files: list[Path] = []
    for d in INCLUDE_DIRS:
        dp = ROOT / d
        if dp.exists():
            for p in sorted(dp.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    files.append(p)
    for fn in INCLUDE_FILES:
        fp = ROOT / fn
        if fp.exists() and fp.is_file():
            files.append(fp)
    return files


def cmd_snapshot(tag: str, note: str) -> None:
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = VERSIONS_DIR / f"{tag}.zip"
    files = collect_files()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in files:
            rel = fp.relative_to(ROOT).as_posix()
            zf.write(fp, arcname=rel)

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    hist = [h for h in load_history() if h.get("tag") != tag]
    hist.append({
        "tag": tag,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": note,
        "fileCount": len(files),
        "zipFile": zip_path.name,
        "sizeMB": round(size_mb, 2),
    })
    save_history(hist)
    print(f"Snapshot saved: versions/{zip_path.name} ({len(files)} files, {size_mb:.2f} MB)")


def cmd_list() -> None:
    hist = load_history()
    if not hist:
        print("No saved snapshots yet.")
        return
    print("=" * 68)
    print("  Saved Versions (Hong Kong Field Flora)")
    print("=" * 68)
    for h in hist:
        print(f"  {h['tag']:14s} | {h['timestamp']} | {h['sizeMB']:5.2f} MB | {h['note']}")
    print("=" * 68)


def cmd_restore(tag: str) -> None:
    zip_path = VERSIONS_DIR / f"{tag}.zip"
    if not zip_path.exists():
        print(f"ERROR: Snapshot versions/{tag}.zip not found!")
        cmd_list()
        sys.exit(1)

    # Safety net: always snapshot current state before restoring
    auto_tag = f"auto_before_restore_{time.strftime('%Y%m%d_%H%M%S')}"
    print(f"[1/3] Creating safety backup of current state -> {auto_tag}...")
    cmd_snapshot(auto_tag, f"Auto safety backup before restoring {tag}")

    # Clean current app/ before extracting so deleted files don't linger
    print(f"[2/3] Clearing current app/ directory...")
    app_dir = ROOT / "app"
    if app_dir.exists():
        shutil.rmtree(app_dir)

    print(f"[3/3] Extracting versions/{tag}.zip ...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(ROOT)

    print(f"SUCCESS: Restored project to {tag}! (Restart start.bat and hard-refresh browser Ctrl+F5)")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: version_mgr.py <snapshot|list|restore> [args...]")
        sys.exit(1)
    cmd = sys.argv[1].lower()
    if cmd == "list":
        cmd_list()
    elif cmd == "snapshot":
        if len(sys.argv) < 3:
            print("Usage: version_mgr.py snapshot <tag> [note]")
            sys.exit(1)
        tag = sys.argv[2]
        note = sys.argv[3] if len(sys.argv) >= 4 else ""
        cmd_snapshot(tag, note)
    elif cmd == "restore":
        if len(sys.argv) < 3:
            print("Usage: version_mgr.py restore <tag>")
            sys.exit(1)
        cmd_restore(sys.argv[2])
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
