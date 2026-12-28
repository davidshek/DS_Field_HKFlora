#!/usr/bin/env python3
"""
《香港觀賞樹木彙編》第 1–3 冊 Local Windows OCR & Structured Taxon Parser
===========================================================================
Read-only inputs:
  - Reference/香港觀賞樹木彙編1.pdf  (424 pages; 99 sharp pages)
  - Reference/香港觀賞樹木彙編2.pdf  (540 pages; 82 sharp pages)
  - Reference/香港觀賞樹木彙編3.pdf  (556 pages; 553 sharp pages)

Pipeline:
  1. Extracts exact full-res JPEG Image XObject streams from each PDF.
  2. Skips publisher-blurred preview pages (zero fabrication!).
  3. Runs local Windows WinRT OCR (`zh-Hant-HK` + `en-US`) on every sharp page and caches
     to `.gitignore`'d `Reference/.hktrees_ocr_cache.json`.
  4. Directly classifies every sharp body page (Family Intro / Genus Intro / Species Start /
     Species Continuation) and cross-verifies Latin scientific names & Chinese names against
     each volume's crisp back-of-book `學名索引` & `中文名索引` + front `目錄`.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageStat

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "Reference"
CACHE_PATH = REF_DIR / ".hktrees_ocr_cache.json"

PDF_VOLUMES = [
    (1, "香港觀賞樹木彙編1.pdf"),
    (2, "香港觀賞樹木彙編2.pdf"),
    (3, "香港觀賞樹木彙編3.pdf"),
]

SHARPNESS_THRESHOLD = 18.0

PS_OCR_SCRIPT = r"""
param(
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [Parameter(Mandatory=$true)][string]$OutJsonPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime] | Out-Null

$engZh = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hant-HK'))
$engEn = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))

function Extract-Lines($ocrRes) {
    $arr = New-Object System.Collections.ArrayList
    foreach ($ln in $ocrRes.Lines) {
        $words = @($ln.Words)
        if ($words.Count -eq 0) { continue }
        $r0 = $words[0].BoundingRect
        $rN = $words[$words.Count - 1].BoundingRect
        $x = [int][math]::Round($r0.X)
        $y = [int][math]::Round($r0.Y)
        $w = [int][math]::Round(($rN.X + $rN.Width) - $r0.X)
        $h = [int][math]::Round($r0.Height)
        [void]$arr.Add([ordered]@{ t = $ln.Text; x = $x; y = $y; w = $w; h = $h })
    }
    return $arr
}

$items = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$results = New-Object System.Collections.ArrayList
$total = $items.Count
$done = 0

foreach ($it in $items) {
    $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($it.path)) ([Windows.Storage.StorageFile])
    $stream = Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

    $resZh = Await ($engZh.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $resEn = Await ($engEn.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])

    [void]$results.Add([ordered]@{
        vol = $it.vol
        pdfPage = $it.pdfPage
        zh = (Extract-Lines $resZh)
        en = (Extract-Lines $resEn)
    })

    $bmp.Dispose()
    $stream.Dispose()
    $done++
    if ($done % 50 -eq 0 -or $done -eq $total) {
        Write-Output ("OCR progress: {0}/{1}" -f $done, $total)
    }
}

$json = $results | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
"""


def extract_pdf_jpeg_streams(pdf_path: Path) -> list[bytes]:
    raw = pdf_path.read_bytes()
    streams: list[bytes] = []
    for m in re.finditer(rb"(\d+)\s+0\s+obj\s*<<(.*?)>>\s*stream\r?\n", raw, re.S):
        hdr = m.group(2)
        if b"/Subtype/Image" not in hdr and b"/Subtype /Image" not in hdr:
            continue
        lm = re.search(rb"/Length\s+(\d+)", hdr)
        if not lm:
            continue
        ln = int(lm.group(1))
        s = m.end()
        streams.append(raw[s:s + ln])
    return streams


def is_sharp_page(jpg_bytes: bytes) -> bool:
    im = Image.open(io.BytesIO(jpg_bytes)).convert("L")
    std = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).stddev[0]
    return std > SHARPNESS_THRESHOLD


def build_or_load_ocr_cache(ref_dir: Path = REF_DIR, force: bool = False) -> dict[str, Any]:
    cache_file = ref_dir / ".hktrees_ocr_cache.json"
    existing: dict[str, Any] = {"volumes": {}}
    if cache_file.exists() and not force:
        try:
            existing = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            existing = {"volumes": {}}

    vols_to_run = []
    for vol, fname in PDF_VOLUMES:
        p = ref_dir / fname
        if not p.exists():
            continue
        st = p.stat()
        sig = f"{st.st_size}:{int(st.st_mtime)}"
        prev = existing.get("volumes", {}).get(str(vol))
        if prev and prev.get("sig") == sig and prev.get("pages"):
            continue
        vols_to_run.append((vol, p, sig))

    if not vols_to_run:
        return existing

    tmp_dir = Path(tempfile.mkdtemp(prefix="hktrees_ocr_"))
    try:
        manifest = []
        vol_meta = {}
        t0 = time.time()
        for vol, pdf_path, sig in vols_to_run:
            print(f"  [HKTrees] Scanning Vol {vol} ({pdf_path.name}) for sharp pages...", flush=True)
            streams = extract_pdf_jpeg_streams(pdf_path)
            sharp_pages = []
            for idx, b in enumerate(streams, start=1):
                if is_sharp_page(b):
                    jpg_path = tmp_dir / f"v{vol}_p{idx:04d}.jpg"
                    jpg_path.write_bytes(b)
                    manifest.append({"vol": vol, "pdfPage": idx, "path": str(jpg_path)})
                    sharp_pages.append(idx)
            vol_meta[str(vol)] = {
                "file": pdf_path.name,
                "sig": sig,
                "totalPages": len(streams),
                "sharpPages": len(sharp_pages),
                "blurredPages": len(streams) - len(sharp_pages),
            }
            print(f"    Vol {vol}: {len(sharp_pages)} sharp / {len(streams)} total", flush=True)

        if manifest:
            ps_file = tmp_dir / "run_ocr.ps1"
            ps_file.write_text(PS_OCR_SCRIPT, encoding="utf-8")
            man_file = tmp_dir / "manifest.json"
            man_file.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            out_file = tmp_dir / "ocr_out.json"

            print(f"  [HKTrees] Running local Windows zh-Hant-HK + en-US OCR on {len(manifest)} sharp pages...", flush=True)
            proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy", "Bypass",
                    "-File", str(ps_file),
                    "-ManifestPath", str(man_file),
                    "-OutJsonPath", str(out_file),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )
            if proc.stdout.strip():
                for line in proc.stdout.strip().splitlines():
                    print(f"    {line}", flush=True)

            raw_results = json.loads(out_file.read_text(encoding="utf-8"))
            by_vol: dict[str, dict[str, Any]] = {}
            for rec in raw_results:
                vk = str(rec["vol"])
                by_vol.setdefault(vk, {})[str(rec["pdfPage"])] = {
                    "zh": rec["zh"],
                    "en": rec["en"],
                }
            for vk, meta in vol_meta.items():
                existing.setdefault("volumes", {})[vk] = {
                    **meta,
                    "pages": by_vol.get(vk, {}),
                }
            cache_file.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
            print(f"  [HKTrees] OCR cache saved to {cache_file.name} in {time.time() - t0:.1f}s!", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return existing


# ---------------- Text Cleanup & Layout-Driven Parser ----------------
CJK_CHAR = r"\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"
CJK_PUNCT = r"，。；：、（）「」『』《》？！—·"
_RE_CJK_SPACE = re.compile(rf"(?<=[{CJK_CHAR}{CJK_PUNCT}])\s+(?=[{CJK_CHAR}{CJK_PUNCT}])")
_RE_NUM_UNIT_SPACE = re.compile(r"(\d)\s*(cm|mm|m)\b")

# Verified minor WinRT OCR substitutions on this book's font
ZH_OCR_FIXES = [
    ("橄爦科", "橄欖科"),
    ("金娘科", "桃金娘科"),
    ("桃桃金娘科", "桃金娘科"),
    ("番荔科", "番荔枝科"),
    ("旅亼蕉科", "旅人蕉科"),
    ("辣朩科", "辣木科"),
    ("朩蘭科", "木蘭科"),
    ("朩", "木"),
    ("夾竹祧科", "夾竹桃科"),
    ("鵑花科", "杜鵑花科"),
    ("杜杜鵑花科", "杜鵑花科"),
    ("蒲屬", "蒲桃屬"),
    ("蒲桃桃屬", "蒲桃屬"),
    ("樹朩", "樹木"),
    ("禃物", "植物"),
    ("槠圓形", "橢圓形"),
    ("長約1 ;", "長約 1mm；"),
    ("長約1;", "長約 1mm；"),
]

FAM_ZH_TO_SCI = {
    "蘇鐵科": "Cycadaceae",
    "木蘭科": "Magnoliaceae",
    "天門冬科": "Asparagaceae",
    "芭蕉科": "Musaceae",
    "楓香科": "Altingiaceae",
    "薔薇科": "Rosaceae",
    "桃金娘科": "Myrtaceae",
    "橄欖科": "Burseraceae",
    "漆樹科": "Anacardiaceae",
    "無患子科": "Sapindaceae",
    "芸香科": "Rutaceae",
    "楝科": "Meliaceae",
    "錦葵科": "Malvaceae",
    "杜鵑花科": "Ericaceae",
    "茜草科": "Rubiaceae",
    "夾竹桃科": "Apocynaceae",
    "紫葳科": "Bignoniaceae",
    "棕櫚科": "Arecaceae",
    "樟科": "Lauraceae",
    "桑科": "Moraceae",
    "豆科": "Fabaceae",
    "大戟科": "Euphorbiaceae",
    "唇形科": "Lamiaceae",
}
FAM_SCI_TO_ZH = {v.lower(): k for k, v in FAM_ZH_TO_SCI.items()}

GEN_ZH_TO_SCI = {
    "羊蹄甲屬": "Bauhinia",
    "蒲桃屬": "Syzygium",
    "柑橘屬": "Citrus",
    "牡荊屬": "Vitex",
    "刺葵屬": "Phoenix",
    "蒲葵屬": "Livistona",
    "榕屬": "Ficus",
    "玉蘭屬": "Magnolia",
    "桉屬": "Eucalyptus",
}


def _as_lines(v: Any) -> list[dict[str, Any]]:
    if isinstance(v, list):
        return [x for x in v if isinstance(x, dict) and "y" in x and "t" in x]
    if isinstance(v, dict) and "y" in v and "t" in v:
        return [v]
    return []


def clean_zh_line(s: str) -> str:
    s = s.strip()
    s = _RE_CJK_SPACE.sub("", s)
    s = _RE_CJK_SPACE.sub("", s)
    s = re.sub(rf"(?<=[{CJK_CHAR}])\s*,\s*", "，", s)
    s = re.sub(rf"(?<=[{CJK_CHAR}])\s*;\s*", "；", s)
    s = re.sub(rf"(?<=[{CJK_CHAR}])\s*:\s*", "：", s)
    s = re.sub(rf"(?<=[{CJK_CHAR}\d])\s*\.\s*(?=[{CJK_CHAR}]|$)", "。", s)
    s = re.sub(r"\s{2,}", " ", s)
    s = _RE_NUM_UNIT_SPACE.sub(r"\1\2", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*(?:「「和|「「|「|r)\b", r"\1-\2mm", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*lm\b", r"\1m", s)
    for a, b in ZH_OCR_FIXES:
        s = s.replace(a, b)
    return s.strip()


def norm_latin_key(s: str) -> str:
    s = (s or "").strip()
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("×", "x ").replace("’", "'").replace("‘", "'")
    s = re.sub(r"\s+", " ", s)
    # Remove cultivar single-quoted suffixes for binomial matching
    s_no_cv = re.sub(r"'[^']+'", "", s).strip()
    tokens = s_no_cv.split()
    if len(tokens) < 2:
        return s_no_cv.lower()
    out = [tokens[0], tokens[1]]
    start_i = 2
    if tokens[1].lower() == "x" and len(tokens) >= 3:
        out = [tokens[0], "x", tokens[2]]
        start_i = 3
    for i in range(start_i, len(tokens) - 1):
        t = tokens[i].lower().rstrip(".")
        if t in ("var", "subsp", "ssp", "f", "fo"):
            rk = {"var": "var.", "subsp": "subsp.", "ssp": "subsp.", "f": "f.", "fo": "f."}[t]
            ep = tokens[i + 1].rstrip(",.;")
            if re.match(r"^[a-z\-]+$", ep):
                out.extend([rk, ep])
            break
    return " ".join(out).lower()


def _detect_book_page(page_data: dict[str, Any]) -> int | None:
    for src in ("en", "zh"):
        for ln in page_data.get(src, []):
            if ln["y"] >= 1370:
                t = re.sub(r"\s+", "", ln["t"])
                if re.fullmatch(r"\d{1,3}", t):
                    v = int(t)
                    if 1 <= v <= 600:
                        return v
    return None


def _detect_page_offset(pages_map: dict[str, Any]) -> int:
    diffs = []
    for p_str, pdata in pages_map.items():
        pno = int(p_str)
        if pno < 20:
            continue
        bp = _detect_book_page(pdata)
        if bp is not None and -5 <= (pno - bp) <= 10:
            diffs.append(pno - bp)
    if not diffs:
        return 2
    diffs.sort()
    return diffs[len(diffs) // 2]


def _extract_back_indexes(pages_map: dict[str, Any], total_pages: int) -> tuple[dict[int, list[str]], dict[int, list[str]], int]:
    """
    Parse back-of-book `學名索引` and `中文名索引`.
    Returns: (sci_by_bp, zh_by_bp, back_matter_start_pdf_page)
    """
    sci_by_bp: dict[int, list[str]] = {}
    zh_by_bp: dict[int, list[str]] = {}
    mode = ""
    back_start = total_pages - 12

    for pno in range(max(1, total_pages - 35), total_pages + 1):
        pdata = pages_map.get(str(pno))
        if not pdata:
            continue
        zh_all = " ".join(clean_zh_line(ln["t"]) for ln in pdata.get("zh", []))
        if "參考資料" in zh_all and back_start > pno:
            back_start = pno
        if "學名索引" in zh_all:
            mode = "sci"
            back_start = min(back_start, pno)
        elif "中文名索引" in zh_all:
            mode = "zh"
            back_start = min(back_start, pno)

        if mode == "sci":
            en_lines = pdata.get("en", [])
            for col_min, col_max in ((50, 500), (500, 1020)):
                col_lines = [ln for ln in en_lines if col_min <= ln["x"] < col_max and 100 < ln["y"] < 1400]
                col_lines.sort(key=lambda z: (z["y"], z["x"]))
                rows: list[list[dict]] = []
                for ln in col_lines:
                    if rows and abs(ln["y"] - rows[-1][0]["y"]) <= 14:
                        rows[-1].append(ln)
                    else:
                        rows.append([ln])
                pending_name = ""
                for grp in rows:
                    grp.sort(key=lambda z: z["x"])
                    txt = " ".join(g["t"].strip() for g in grp).strip()
                    if re.fullmatch(r"[A-Z]", txt):
                        pending_name = ""
                        continue
                    m = re.match(r"^([A-Z][A-Za-z\.\-\s'’‘×]+?)\s+(\d{2,3})$", txt)
                    if m:
                        nm = re.sub(r"\s+", " ", m.group(1)).strip()
                        bp = int(m.group(2))
                        if len(nm.split()) >= 2:
                            sci_by_bp.setdefault(bp, []).append(nm)
                        pending_name = ""
                    else:
                        m2 = re.match(r"^(.+?)\s+(\d{2,3})$", txt)
                        if m2 and pending_name:
                            nm = re.sub(r"\s+", " ", f"{pending_name} {m2.group(1)}").strip()
                            bp = int(m2.group(2))
                            if re.match(r"^[A-Z][a-z]+", nm) and len(nm.split()) >= 2:
                                sci_by_bp.setdefault(bp, []).append(nm)
                            pending_name = ""
                        elif re.match(r"^[A-Z][a-z]{2,}\s+[a-z]", txt):
                            pending_name = txt
                        else:
                            pending_name = ""
        elif mode == "zh":
            zh_lines = pdata.get("zh", [])
            for col_min, col_max in ((50, 365), (365, 675), (675, 1020)):
                col_lines = [ln for ln in zh_lines if col_min <= ln["x"] < col_max and 100 < ln["y"] < 1400]
                col_lines.sort(key=lambda z: (z["y"], z["x"]))
                rows: list[list[dict]] = []
                for ln in col_lines:
                    if rows and abs(ln["y"] - rows[-1][0]["y"]) <= 14:
                        rows[-1].append(ln)
                    else:
                        rows.append([ln])
                for grp in rows:
                    grp.sort(key=lambda z: z["x"])
                    txt = clean_zh_line(" ".join(g["t"].strip() for g in grp))
                    m = re.match(r"^([\u4e00-\u9fff「」『』（）\(\)·\-]{2,14}?)\s*(\d{2,3})$", txt)
                    if m:
                        nm = m.group(1).strip()
                        bp = int(m.group(2))
                        if bp >= 25 and not nm.endswith("劃"):
                            zh_by_bp.setdefault(bp, []).append(nm)

    return sci_by_bp, zh_by_bp, back_start


def _extract_toc_guides(pages_map: dict[str, Any]) -> tuple[dict[int, tuple[str, str]], dict[int, str], dict[int, str]]:
    """
    Scan TOC pages (pdfPage 4..7) specifically to collect:
      - fam_toc: {bookPage: (famZh, famSci)}
      - gen_toc: {bookPage: genZh}
      - sp_toc : {bookPage: spZh}
    """
    fam_toc: dict[int, tuple[str, str]] = {}
    gen_toc: dict[int, str] = {}
    sp_toc: dict[int, str] = {}

    for pno in range(4, 8):
        pdata = pages_map.get(str(pno))
        if not pdata:
            continue
        zh_lines = [ln for ln in pdata.get("zh", []) if 70 < ln["y"] < 1380]
        en_lines = [ln for ln in pdata.get("en", []) if 70 < ln["y"] < 1380]
        # Verify this page actually looks like TOC (has >= 6 page numbers)
        num_hits = sum(1 for ln in zh_lines + en_lines if re.search(r"\b\d{2,3}\b", ln["t"]))
        if num_hits < 6:
            continue

        for col_min, col_max in ((60, 365), (365, 675), (675, 1020)):
            cz = [ln for ln in zh_lines if col_min <= ln["x"] < col_max]
            ce = [ln for ln in en_lines if col_min <= ln["x"] < col_max]

            zrows: list[list[dict]] = []
            for ln in sorted(cz, key=lambda z: (z["y"], z["x"])):
                if zrows and abs(ln["y"] - zrows[-1][0]["y"]) <= 14:
                    zrows[-1].append(ln)
                else:
                    zrows.append([ln])

            fam_en_by_y: list[tuple[int, str, int | None]] = []
            for ln in sorted(ce, key=lambda z: (z["y"], z["x"])):
                m_f = re.search(r"\b([A-Z][a-z]+aceae)\b(?:\s*(\d{2,3}))?", ln["t"])
                if m_f:
                    fam_en_by_y.append((ln["y"], m_f.group(1), int(m_f.group(2)) if m_f.group(2) else None))

            pending_fam = None
            pending_gen = None
            for grp in zrows:
                grp.sort(key=lambda z: z["x"])
                y0 = grp[0]["y"]
                txt = clean_zh_line(" ".join(g["t"].strip() for g in grp))
                if not txt or any(w in txt for w in ("目錄", "參考資料", "學名索引", "中文名索引")):
                    pending_fam = None
                    pending_gen = None
                    continue

                # Family
                m_f = re.match(r"^([\u4e00-\u9fff]{2,8}科)(?:\s*([A-Za-z]+aceae))?\s*(\d{2,3})?$", txt)
                if m_f and "簡介" not in txt:
                    fzh, fsci, bp = m_f.group(1), m_f.group(2) or "", (int(m_f.group(3)) if m_f.group(3) else None)
                    for fy, lsci, lbp in fam_en_by_y:
                        if -8 <= (fy - y0) <= 48:
                            fsci = lsci
                            if bp is None and lbp is not None:
                                bp = lbp
                            break
                    if bp is not None and bp >= 25:
                        fam_toc[bp] = (fzh, fsci)
                        pending_fam = None
                    else:
                        pending_fam = (fzh, fsci, y0)
                    continue
                if pending_fam and abs(y0 - pending_fam[2]) <= 48:
                    m_p = re.search(r"(\d{2,3})\s*$", txt)
                    if m_p:
                        fzh, fsci, _ = pending_fam
                        if not fsci:
                            for fy, lsci, _ in fam_en_by_y:
                                if abs(fy - y0) <= 22:
                                    fsci = lsci
                                    break
                        bp = int(m_p.group(1))
                        if bp >= 25:
                            fam_toc[bp] = (fzh, fsci)
                        pending_fam = None
                        continue

                # Genus intro (`柑橘屬 - 簡介 162` or `柑橘屬簡介 162` or split across 2 lines)
                m_g1 = re.match(r"^([\u4e00-\u9fff]{2,8}屬)\s*[-–—\.\s]*簡介\s*(\d{2,3})$", txt)
                if m_g1:
                    gen_toc[int(m_g1.group(2))] = m_g1.group(1)
                    pending_gen = None
                    continue
                m_gh = re.match(r"^([\u4e00-\u9fff]{2,8}屬)$", txt)
                if m_gh:
                    pending_gen = (m_gh.group(1), y0)
                    continue
                if pending_gen and abs(y0 - pending_gen[1]) <= 45:
                    m_g2 = re.match(r"^[-–—\.\s]*簡介\s*(\d{2,3})$", txt)
                    if m_g2:
                        gen_toc[int(m_g2.group(1))] = pending_gen[0]
                        pending_gen = None
                        continue

                # Species
                m_sp = re.match(r"^([\u4e00-\u9fff「」『』（）\(\)·\-]{2,14}?)\s*(\d{2,3})$", txt)
                if m_sp:
                    sp_zh = m_sp.group(1).strip()
                    bp = int(m_sp.group(2))
                    if bp >= 25 and not sp_zh.endswith("科") and "簡介" not in sp_zh and not sp_zh.endswith("屬"):
                        sp_toc.setdefault(bp, sp_zh)
                        pending_fam = None
                        pending_gen = None

    return fam_toc, gen_toc, sp_toc


def _is_species_start_page(pdata: dict[str, Any], bp: int, sci_by_bp: dict[int, list[str]]) -> tuple[bool, str, str]:
    """
    Detect if a sharp page is a Species Start Page (handles BOTH even-page left-title/right-box
    AND odd-page left-box/right-title mirrored spreads!).
    Returns: (is_start, sci_name, zh_title)
    """
    zh_lines = pdata.get("zh", [])
    en_lines = pdata.get("en", [])

    # Check top band (y <= 390) for metadata box on EITHER left or right side
    top_text = " ".join(clean_zh_line(ln["t"]) for ln in zh_lines if ln["y"] <= 390)
    has_meta_box = any(w in top_text for w in ("科名", "習性", "原生種", "常綠", "落葉", "半落葉", "喬木", "灌木", "常見程度"))

    # Check top band (70 <= y <= 255) for Latin scientific name on EITHER left or right side
    sci_hdr = ""
    for ln in sorted(en_lines, key=lambda z: (z["y"], z["x"])):
        if 70 <= ln["y"] <= 255:
            t = ln["t"].strip()
            if re.match(r"^[A-Z][a-z]{2,}\s+[a-z×]", t) and not t.startswith(("Trees ", "Ornamental ", "The ", "This ")):
                sci_hdr = re.sub(r"\s+", " ", t)
                break

    cands = sci_by_bp.get(bp, [])
    if not has_meta_box and not (sci_hdr and cands):
        return False, "", ""

    sci_final = ""
    if cands:
        if sci_hdr and any(sci_hdr.split()[0].lower() == c.split()[0].lower() for c in cands):
            sci_final = sci_hdr
        else:
            sci_final = cands[0]
    elif sci_hdr:
        sci_final = sci_hdr

    if not sci_final or len(sci_final.split()) < 2:
        return False, "", ""

    # Chinese species title in top band (y <= 165): reject family names ending in 科 and metadata labels
    zh_title = ""
    for ln in sorted(zh_lines, key=lambda z: (z["y"], z["x"])):
        if ln["y"] <= 165:
            t = clean_zh_line(ln["t"])
            t = re.sub(r"^[\:\.\-\*\|·\s乛丨丶丿「『]+|[\*\'\s」』]+$", "", t).strip()
            if (
                t
                and 2 <= len(t) <= 14
                and not t.endswith("科")
                and not any(w in t for w in ("園林樹木", "植林樹木", "行道樹", "果樹", "科名", "習性", "分佈", "原生種", "常見程度", "喬木", "灌木", "草本", "棕櫚", "月份", "科習", "名性", "見程度"))
                and re.search(rf"[{CJK_CHAR}]{{2,}}", t)
            ):
                zh_title = t
                break

    return True, sci_final, zh_title


def _is_family_or_genus_intro(
    pdata: dict[str, Any],
    bp: int,
    fam_toc: dict[int, tuple[str, str]],
    gen_toc: dict[int, str],
) -> tuple[str, str, str]:
    """Returns ('family'|'genus'|'', zh_title, sci_name)."""
    if bp in fam_toc:
        fzh, fsci = fam_toc[bp]
        return "family", fzh, fsci
    if bp in gen_toc:
        gzh = gen_toc[bp]
        gsci = ""
        for ln in pdata.get("en", []):
            if ln["x"] < 240:
                m = re.search(r"\b([A-Z][a-z]{2,})\b", ln["t"])
                if m and m.group(1) not in ("The", "And", "For"):
                    gsci = m.group(1)
                    break
        return "genus", gzh, gsci

    # Fallback visual check for Family Intro (left banner + *aceae + `包含約` / `分佈於`)
    zh_all = " ".join(clean_zh_line(ln["t"]) for ln in pdata.get("zh", []))
    if ("包含約" in zh_all or "廣佈於全球" in zh_all) and "科名" not in zh_all[:80]:
        for ln in pdata.get("en", []):
            m = re.search(r"\b([A-Z][a-z]+aceae)\b", ln["t"])
            if m:
                mfz = re.search(r"([\u4e00-\u9fff]{2,7}科)包含", zh_all)
                return "family", (mfz.group(1) if mfz else ""), m.group(1)
    if re.search(r"屬.{0,12}包含\s*\d+", zh_all) and "科名" not in zh_all[:80]:
        mgz = re.search(r"([\u4e00-\u9fff]{1,6}(?:（[^）]+）)?屬)", zh_all)
        gsci = ""
        for ln in pdata.get("en", []):
            m = re.search(r"\b([A-Z][a-z]{3,})\s+L\.?\b", ln["t"])
            if m:
                gsci = m.group(1)
                break
        if mgz:
            return "genus", re.sub(r"（[^）]+）", "", mgz.group(1)), gsci
    return "", "", ""


def _clean_locations(pages_list: list[dict[str, Any]]) -> list[str]:
    """Extract clean short Hong Kong viewing locations from photo overlay captions."""
    hk_loc_rx = re.compile(
        r"^[^\u4e00-\u9fff]{0,3}([\u4e00-\u9fff]{2,11}(?:公園|花園|植物園|動植物公園|農場|水塘|郊野公園|自然教育徑|廣場|海濱長廊|海濱公園|海濱|村|山|谷|灣|島|湖|道|街|路|邨|大學|書院|碼頭|濕地公園|步道|營地))$"
    )
    bad_words = ("華南植物園", "中國", "澳洲", "南美", "熱帶", "太平洋", "琉球", "馬來", "印度", "非洲", "美洲", "樹木", "行道", "市民", "見於", "原產", "分佈", "生長")
    locs: list[str] = []
    for pdata in pages_list:
        for ln in pdata.get("zh", []):
            if ln["x"] < 75 or ln["x"] > 900 or ln["y"] > 1360:
                continue
            t = clean_zh_line(ln["t"])
            if len(t) > 15 or any(b in t for b in bad_words):
                continue
            m = hk_loc_rx.match(t)
            if m:
                loc = m.group(1)
                if loc not in locs:
                    locs.append(loc)
    return locs[:6]


def _build_species_record(
    vol: int,
    start_bp: int,
    end_bp: int,
    page_objs: list[dict[str, Any]],
    sci_final: str,
    zh_title: str,
    cur_fam_zh: str,
    cur_fam_sci: str,
) -> dict[str, Any] | None:
    p1 = page_objs[0]
    zh_lines_p1 = sorted(p1.get("zh", []), key=lambda z: (z["y"], z["x"]))
    habit = ""
    dist = ""
    native = ""
    fam_zh = cur_fam_zh

    meta_vals = []
    # Find which horizontal half holds the metadata box (科名/習性/原生種) on p1 (handles both even & odd spreads!)
    left_meta = sum(1 for ln in zh_lines_p1 if ln["x"] < 480 and 60 <= ln["y"] <= 390 and any(w in clean_zh_line(ln["t"]) for w in ("科名", "習性", "分佈", "原生種")))
    right_meta = sum(1 for ln in zh_lines_p1 if ln["x"] >= 560 and 60 <= ln["y"] <= 390 and any(w in clean_zh_line(ln["t"]) for w in ("科名", "習性", "分佈", "原生種")))
    box_is_left = left_meta > right_meta
    for ln in zh_lines_p1:
        in_box = (ln["x"] <= 460) if box_is_left else (ln["x"] >= 630)
        if in_box and 60 <= ln["y"] <= 390:
            t = clean_zh_line(ln["t"])
            t = re.sub(r"^[A-Za-z0-9\-\.\=\+\*±—_\|·:\s]+", "", t).strip()
            if not t or t in ("科名", "習性", "分佈", "原生種", "月份", "花期", "果期", "常見程度", "科習分", "名性佈", "見程度"):
                continue
            if re.fullmatch(r"[\d\s:：\*\|]+", t):
                continue
            meta_vals.append((ln["y"], t))

    for y, val in meta_vals:
        if val.endswith("科") and len(val) <= 8:
            fam_zh = val
        elif len(val) <= 16 and any(w in val for w in ("喬木", "灌木", "棕櫚", "竹", "藤", "草本", "常綠", "落葉", "半落葉")) and not habit:
            habit = val
        elif val in ("是", "否") and not native:
            native = val
        elif not dist and 2 <= len(val) <= 28 and not any(w in val for w in ("作者", "暫擬", "月份", "花期", "果期", "常見", "樹皮", "葉")):
            if y > 130:
                dist = val
    if not cur_fam_sci and fam_zh in FAM_ZH_TO_SCI:
        cur_fam_sci = FAM_ZH_TO_SCI[fam_zh]

    locations = _clean_locations(page_objs)

    para_lines: list[str] = []
    for idx_p, pdata in enumerate(page_objs):
        is_first = idx_p == 0
        for ln in sorted(pdata.get("zh", []), key=lambda z: (z["y"], z["x"])):
            if ln["x"] > 930 or ln["y"] > 1365 or ln["x"] < 80:
                continue
            if is_first and ln["y"] < 385:
                continue
            if is_first and ln["x"] < 460 and ln["y"] > 1310:
                continue
            t = clean_zh_line(ln["t"])
            if not t or len(t) <= 3:
                continue
            if t in ("葉面", "葉背", "歸化趨勢", "歸化", "趨勢", "園林樹木", "植林樹木", "行道樹", "果樹"):
                continue
            if re.fullmatch(r"[\d\s\.\-\*\|]+", t) or t in locations:
                continue
            if len(t) <= 6 and not re.search(r"[，。；：]", t):
                continue
            para_lines.append(t)

    merged_paras: list[str] = []
    buf = ""
    morph_starter = re.compile(
        r"^(?:樹皮|樹幹|單葉|複葉|羽狀複葉|掌狀複葉|葉片|葉互生|葉對生|花序|花單朵|花兩性|花單性|總狀花序|圓錐花序|聚傘花序|頭狀花序|穗狀花序|果實|漿果|核果|蒴果|莢果|瘦果|翅果|蓇葖果|堅果|本種|原產)"
    )
    for line in para_lines:
        if buf and (morph_starter.match(line) or (buf.endswith(("。", "！", "？")) and len(buf) > 45)):
            merged_paras.append(buf)
            buf = line
        else:
            buf = (buf + line) if buf else line
    if buf:
        merged_paras.append(buf)

    morph_snippets = [p for p in merged_paras if morph_starter.match(p) and not p.startswith(("本種", "原產"))]
    desc_full = "\n".join(merged_paras).strip()
    if len(desc_full) < 25:
        return None

    page_label = f"{start_bp}" if start_bp == end_bp else f"{start_bp}–{end_bp}"
    return {
        "zh": zh_title,
        "sci": sci_final,
        "normKey": norm_latin_key(sci_final),
        "famZh": fam_zh,
        "famSci": cur_fam_sci,
        "vol": vol,
        "pages": page_label,
        "habit": habit,
        "dist": dist,
        "native": native,
        "locations": locations,
        "morph": morph_snippets[:6],
        "desc": desc_full,
    }


def _build_intro_record(
    kind: str,
    vol: int,
    start_bp: int,
    end_bp: int,
    page_objs: list[dict[str, Any]],
    zh_title: str,
    sci_name: str,
) -> dict[str, Any] | None:
    para_lines: list[str] = []
    for idx_p, pdata in enumerate(page_objs[:3]):
        for ln in sorted(pdata.get("zh", []), key=lambda z: (z["y"], z["x"])):
            if ln["y"] > 1365 or ln["x"] > 940:
                continue
            if idx_p == 0 and ln["x"] < 155:
                continue
            t = clean_zh_line(ln["t"])
            if not t or len(t) <= 4 or re.fullmatch(r"[\d\s\.\-\*\|]+", t):
                continue
            para_lines.append(t)

    merged: list[str] = []
    buf = ""
    for line in para_lines:
        if buf and buf.endswith(("。", "！", "？")) and len(buf) > 50:
            merged.append(buf)
            buf = line
        else:
            buf = (buf + line) if buf else line
    if buf:
        merged.append(buf)

    if merged and zh_title and len(zh_title) >= 2:
        if merged[0].startswith(zh_title[1:]):
            merged[0] = zh_title[0] + merged[0]
        elif zh_title.endswith("屬") and merged[0].startswith(zh_title[1:-1]):
            merged[0] = zh_title[0] + merged[0]

    desc = "\n".join(merged).strip()
    if len(desc) < 40:
        return None

    page_label = f"{start_bp}" if start_bp == end_bp else f"{start_bp}–{end_bp}"
    return {
        "kind": kind,
        "zh": zh_title,
        "sci": sci_name,
        "vol": vol,
        "pages": page_label,
        "desc": desc,
    }


def parse_hk_trees(ref_dir: Path = REF_DIR, force_ocr: bool = False) -> dict[str, Any]:
    cache = build_or_load_ocr_cache(ref_dir, force=force_ocr)
    families_out: dict[str, dict[str, Any]] = {}
    genera_out: dict[str, dict[str, Any]] = {}
    species_out: list[dict[str, Any]] = []
    seen_sp_keys: set[tuple[int, str]] = set()
    vol_stats: dict[str, Any] = {}

    for vol, fname in PDF_VOLUMES:
        vdata = cache.get("volumes", {}).get(str(vol))
        if not vdata or not vdata.get("pages"):
            continue
        pages_map = {
            k: {"zh": _as_lines(v.get("zh")), "en": _as_lines(v.get("en"))}
            for k, v in vdata["pages"].items()
        }
        total_pages = vdata.get("totalPages", 500)
        offset = _detect_page_offset(pages_map)
        sci_by_bp, zh_by_bp, back_start = _extract_back_indexes(pages_map, total_pages)
        fam_toc, gen_toc, sp_toc = _extract_toc_guides(pages_map)

        # Build sorted list of sharp body pages (skip front intro essays < bookPage 28 & back matter >= back_start)
        body_pdf_pages = sorted(p for p in (int(k) for k in pages_map.keys()) if 28 + offset <= p < back_start)

        # Track family context from TOC sorted by bookPage
        fam_toc_sorted = sorted(fam_toc.items())

        def family_at(bp: int) -> tuple[str, str]:
            fzh, fsci = "", ""
            for fbp, (z, s) in fam_toc_sorted:
                if fbp <= bp:
                    fzh, fsci = z, s
                else:
                    break
            return fzh, fsci

        # Segment contiguous sharp body pages into blocks!
        blocks: list[dict[str, Any]] = []
        cur_blk: dict[str, Any] | None = None

        for pno in body_pdf_pages:
            pdata = pages_map[str(pno)]
            bp = _detect_book_page(pdata)
            if bp is None:
                bp = pno - offset

            # Break continuation if there was a blurred-page gap!
            if cur_blk and pno > cur_blk["lastPdf"] + 1:
                blocks.append(cur_blk)
                cur_blk = None

            # Check explicit TOC Family/Genus intro pages BEFORE species start (prevents family intro example boxes like 紅毛丹/鵝掌楸 from hijacking the family intro!)
            if (bp in fam_toc or bp in gen_toc) and bp not in sp_toc:
                intro_kind, izh, isci = _is_family_or_genus_intro(pdata, bp, fam_toc, gen_toc)
                if intro_kind:
                    if cur_blk:
                        blocks.append(cur_blk)
                    cur_blk = {
                        "kind": intro_kind,
                        "startBp": bp,
                        "endBp": bp,
                        "lastPdf": pno,
                        "pages": [pdata],
                        "sci": isci,
                        "zh": izh,
                    }
                    continue

            is_sp, sci_sp, zh_sp = _is_species_start_page(pdata, bp, sci_by_bp)
            if is_sp:
                if cur_blk:
                    blocks.append(cur_blk)
                # Always prefer clean TOC / back-index Chinese name if available!
                if bp in sp_toc:
                    zh_sp = sp_toc[bp]
                elif bp in zh_by_bp and (not zh_sp or len(zh_sp) > 10):
                    zh_sp = zh_by_bp[bp][0]
                zh_sp = re.sub(r"^[乛丨丶丿\:\.\-\*\|·\s]+|[\*\'\s]+$", "", zh_sp or "").strip()
                fzh, fsci = family_at(bp)
                cur_blk = {
                    "kind": "species",
                    "startBp": bp,
                    "endBp": bp,
                    "lastPdf": pno,
                    "pages": [pdata],
                    "sci": sci_sp,
                    "zh": zh_sp,
                    "famZh": fzh,
                    "famSci": fsci,
                }
                continue

            intro_kind, izh, isci = _is_family_or_genus_intro(pdata, bp, fam_toc, gen_toc)
            if intro_kind:
                if cur_blk:
                    blocks.append(cur_blk)
                cur_blk = {
                    "kind": intro_kind,
                    "startBp": bp,
                    "endBp": bp,
                    "lastPdf": pno,
                    "pages": [pdata],
                    "sci": isci,
                    "zh": izh,
                }
                continue

            # Otherwise continuation of current block (max 4 pages per species/intro)
            if cur_blk and len(cur_blk["pages"]) < 4:
                cur_blk["pages"].append(pdata)
                cur_blk["endBp"] = bp
                cur_blk["lastPdf"] = pno

        if cur_blk:
            blocks.append(cur_blk)

        v_fams = 0
        v_gens = 0
        v_sps = 0
        for blk in blocks:
            if blk["kind"] == "species":
                rec = _build_species_record(
                    vol, blk["startBp"], blk["endBp"], blk["pages"],
                    blk["sci"], blk["zh"], blk["famZh"], blk["famSci"]
                )
                if rec:
                    dk = (vol, rec["normKey"])
                    if dk not in seen_sp_keys:
                        seen_sp_keys.add(dk)
                        species_out.append(rec)
                        v_sps += 1
            elif blk["kind"] == "family":
                rec = _build_intro_record("family", vol, blk["startBp"], blk["endBp"], blk["pages"], blk["zh"], blk["sci"])
                if rec and (rec["sci"] or rec["zh"]):
                    # Normalize canonical family name & skip continuation sub-pages like `廣義的錦葵科`
                    if rec["zh"] == "廣義的錦葵科" or rec["sci"].lower() == "bombacaceae":
                        if "malvaceae" in families_out:
                            families_out["malvaceae"]["desc"] += "\n" + rec["desc"]
                        continue
                    if rec["zh"] in FAM_ZH_TO_SCI:
                        rec["sci"] = FAM_ZH_TO_SCI[rec["zh"]]
                    elif rec["sci"].lower() in FAM_SCI_TO_ZH and not rec["zh"]:
                        rec["zh"] = FAM_SCI_TO_ZH[rec["sci"].lower()]
                    if rec["sci"] and rec["sci"].lower().endswith("aceae") and len(rec["sci"]) >= 7:
                        key = rec["sci"].lower()
                        if key in families_out:
                            families_out[key]["desc"] += "\n" + rec["desc"]
                        else:
                            families_out[key] = rec
                            v_fams += 1
            elif blk["kind"] == "genus":
                rec = _build_intro_record("genus", vol, blk["startBp"], blk["endBp"], blk["pages"], blk["zh"], blk["sci"])
                if rec and rec["zh"] and rec["zh"] != "本屬" and len(rec["desc"]) >= 120:
                    if rec["zh"] in GEN_ZH_TO_SCI:
                        rec["sci"] = GEN_ZH_TO_SCI[rec["zh"]]
                    key = (rec["sci"] or rec["zh"]).lower()
                    genera_out[key] = rec
                    v_gens += 1

        vol_stats[f"vol{vol}"] = {
            "totalPages": total_pages,
            "sharpPages": vdata.get("sharpPages", 0),
            "blurredPages": vdata.get("blurredPages", 0),
            "parsedFamilies": v_fams,
            "parsedGenera": v_gens,
            "parsedSpecies": v_sps,
        }

    return {
        "families": families_out,
        "genera": genera_out,
        "species": species_out,
        "stats": {
            "families": len(families_out),
            "genera": len(genera_out),
            "species": len(species_out),
            "volumes": vol_stats,
        },
    }


if __name__ == "__main__":
    data = parse_hk_trees(REF_DIR)
    print("\n=== HK Ornamental Trees (Vol 1-3) Parse Summary ===")
    print(json.dumps(data["stats"], ensure_ascii=False, indent=2))
    print("\nFamilies:", [(k, v["zh"], f"Vol {v['vol']} p.{v['pages']}", len(v["desc"])) for k, v in data["families"].items()])
    print("\nGenera:", [(k, v["zh"], f"Vol {v['vol']} p.{v['pages']}", len(v["desc"])) for k, v in data["genera"].items()])
    print("\nSample Species (first 15):")
    for s in data["species"][:15]:
        print(f"  Vol{s['vol']} p.{s['pages']:7s} | {s['zh']:8s} | {s['sci']:38s} | {s['famZh']} | {s['habit']} | locs={s['locations']}")
