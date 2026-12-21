#!/usr/bin/env python3
"""
郭城孟《蕨類圖鑑：台灣三百多種蕨類生態圖鑑》(Vol.1, 426 pp.) &
《蕨類圖鑑2：進階珍稀篇》(Vol.2, 386 pp.) — Full 812-Page Parallel WinRT OCR,
Line-Drawing Cropper & Cross-Validated Compiler (v3.16.0, Phase 20)
=============================================================================
Reads both read-only PDFs in `Reference/` plus `Reference/2019全圖鑑索引_蕨類.xlsx`
(787 official Taiwan fern rows with FOT/APG IV families & Taiwan Red List status).

Outputs:
  1. `tw_ferns_payload`   -> encrypted `app/data/vault_tw_ferns.enc` (~450 KB)
     - All ~640+ species accounts (vol, page, zhTW, sci, famZh, famSci, genZh, groupZh,
       redList, eco: {alt, zone, terrain, habitat, habit, freq}, features, habitDesc,
       dist, note, captions, drawingKey)
     - 34 Fern Family overview essays (`familyGuides`)
     - Species overlay for HK-overlapping ferns + new Taiwan-only species index/detail
  2. `tw_drawings_payload` -> encrypted lazy-loaded `app/data/vault_tw_fern_drawings.enc`
     - Crisp 8-color adaptive B&W PNG line drawings (frond silhouette + sori/indusium)
       cropped from top-right of each species page (2-10 KB each, base64 data URLs)
  3. `tw_botany_part`     -> merged into `app/data/vault_botany.enc` as Book #5
     - Introductory guide essays & back-of-book fern morphology glossary (`名詞解釋`)

Caches OCR & cropped drawings permanently in gitignored:
  - `Reference/.tw_ferns_ocr_cache.json`
  - `Reference/.tw_ferns_drawings_cache.json`
so subsequent `build_data.py` runs take <0.4s.
"""
from __future__ import annotations

import base64
import concurrent.futures
import difflib
import io
import json
import re
import subprocess
import tempfile
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image

from latin_etymology_parser import PurePdfReader

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"

PDF_VOL1 = "蕨類圖鑑：台灣三百多種蕨類生態圖鑑.pdf"
PDF_VOL2 = "蕨類圖鑑2：進階珍稀篇.pdf"
TW_EXCEL = "2019全圖鑑索引_蕨類.xlsx"

OCR_CACHE_PATH = REF_DIR / ".tw_ferns_ocr_cache.json"
DRAWINGS_CACHE_PATH = REF_DIR / ".tw_ferns_drawings_cache.json"
OCR_CACHE_VERSION = 1
DRAWINGS_CACHE_VERSION = 4

# OCR ranges (skip covers & final stroke-count indexes):
#   Vol.1 (426 pp.): pp. 4-416 (intro + 34 families + ~340 species + 名詞解釋)
#   Vol.2 (386 pp.): pp. 4-376 (intro + 34 families + ~310 species + 名詞解釋)
VOL_SPECS = [
    {"vol": 1, "pdf": PDF_VOL1, "start": 4, "end": 416, "title": "蕨類圖鑑（基礎常見篇）", "year": "2001"},
    {"vol": 2, "pdf": PDF_VOL2, "start": 4, "end": 376, "title": "蕨類圖鑑2：進階珍稀篇", "year": "2009"},
]

PS_TW_OCR_WORKER = r"""
param(
    [string]$PdfPath,
    [int]$StartPage,
    [int]$EndPage,
    [int]$RenderWidth = 1400,
    [string]$OutJsonPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
[void][Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.DataWriter,Windows.Storage.Streams,ContentType=WindowsRuntime]

$asTaskG = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
Function Await($t, $rt) { $asTaskG.MakeGenericMethod($rt).Invoke($null, @($t)).GetAwaiter().GetResult() }
$asTaskA = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
})[0]
Function AwaitA($t) { $null = $asTaskA.Invoke($null, @($t)).GetAwaiter().GetResult() }

Function LinesFromOcr($ocrRes) {
    $out = New-Object System.Collections.ArrayList
    foreach ($ln in $ocrRes.Lines) {
        if ($ln.Words.Count -eq 0) { continue }
        $minX = 999999; $minY = 999999; $maxX = 0
        foreach ($w in $ln.Words) {
            if ($w.BoundingRect.X -lt $minX) { $minX = $w.BoundingRect.X }
            if ($w.BoundingRect.Y -lt $minY) { $minY = $w.BoundingRect.Y }
            $rx = $w.BoundingRect.X + $w.BoundingRect.Width
            if ($rx -gt $maxX) { $maxX = $rx }
        }
        [void]$out.Add(@($ln.Text, [int]$minX, [int]$minY, [int]$maxX))
    }
    return ,$out
}

Function BmpToSoftBmp($gdibmp) {
    $ms = New-Object System.IO.MemoryStream
    $gdibmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    $bytes = $ms.ToArray()
    $ms.Dispose()
    $ras = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $dw = [Windows.Storage.Streams.DataWriter]::new($ras.GetOutputStreamAt(0))
    $dw.WriteBytes($bytes)
    $null = Await ($dw.StoreAsync()) ([uint32])
    $dw.DetachStream() | Out-Null
    $dw.Dispose()
    $ras.Seek(0)
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $sb = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $ras.Dispose()
    return $sb
}

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($PdfPath)) ([Windows.Storage.StorageFile])
$doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$engZh = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hant-TW'))
if ($null -eq $engZh) {
    $engZh = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hant-HK'))
}
$engEn = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))

$result = @{}
for ($p = $StartPage; $p -le $EndPage; $p++) {
    if ($p -lt 1 -or $p -gt $doc.PageCount) { continue }
    $page = $doc.GetPage([uint32]($p - 1))
    $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $opt = [Windows.Data.Pdf.PdfPageRenderOptions]::new()
    $opt.DestinationWidth = [uint32]$RenderWidth
    AwaitA ($page.RenderToStreamAsync($stream, $opt))
    $stream.Seek(0)
    $net = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
    $full = [System.Drawing.Bitmap]::FromStream($net)
    $W = $full.Width
    $H = $full.Height

    # Full-page Traditional Chinese OCR (captures title, 6-row eco table, left body, continuation notes & captions)
    $sbFull = BmpToSoftBmp $full
    $zhLines = LinesFromOcr (Await ($engZh.RecognizeAsync($sbFull)) ([Windows.Media.Ocr.OcrResult]))
    $sbFull.Dispose()

    # Dedicated English OCR on top-left title box (x=4%..46%, y=2%..17%) for clean italic Latin binomials!
    $tx = [int]($W * 0.04)
    $ty = [int]($H * 0.02)
    $tw = [int]($W * 0.42)
    $th = [int]($H * 0.15)
    $rectTitle = New-Object System.Drawing.Rectangle $tx, $ty, $tw, $th
    $bmpT = $full.Clone($rectTitle, $full.PixelFormat)
    $sbT = BmpToSoftBmp $bmpT
    $enTitle = LinesFromOcr (Await ($engEn.RecognizeAsync($sbT)) ([Windows.Media.Ocr.OcrResult]))
    $sbT.Dispose(); $bmpT.Dispose()

    $full.Dispose()
    $stream.Dispose()
    $page.Dispose()

    $result[[string]$p] = @{
        w = $W
        h = $H
        zh = $zhLines
        enT = $enTitle
    }
}
$json = $result | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.Encoding]::UTF8)
"""


def _run_ocr_batch(pdf_path: Path, start_p: int, end_p: int, ps_file: Path) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_json = Path(tf.name)
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ps_file),
            "-PdfPath",
            str(pdf_path),
            "-StartPage",
            str(start_p),
            "-EndPage",
            str(end_p),
            "-RenderWidth",
            "1400",
            "-OutJsonPath",
            str(out_json),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            raise RuntimeError(f"WinRT OCR failed pp.{start_p}-{end_p}: {proc.stderr[:400]}")
        return json.loads(out_json.read_text(encoding="utf-8-sig"))
    finally:
        out_json.unlink(missing_ok=True)


def ensure_ocr_cache(ref_dir: Path = REF_DIR, workers: int = 5) -> dict[str, Any]:
    cache_path = ref_dir / OCR_CACHE_PATH.name
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("version") == OCR_CACHE_VERSION and c.get("v1") and c.get("v2"):
                return c
        except Exception:
            pass

    t0 = time.time()
    print("  [TW Ferns OCR] Running 5-worker local Windows WinRT OCR on Vol.1 (413 pp.) + Vol.2 (373 pp.)...")
    with tempfile.NamedTemporaryFile(suffix=".ps1", delete=False, mode="w", encoding="utf-8") as psf:
        psf.write(PS_TW_OCR_WORKER)
        ps_path = Path(psf.name)

    out: dict[str, Any] = {"version": OCR_CACHE_VERSION, "v1": {}, "v2": {}}
    try:
        for spec in VOL_SPECS:
            pdf_p = ref_dir / spec["pdf"]
            if not pdf_p.exists():
                print(f"    WARN: missing {pdf_p.name}")
                continue
            vkey = f"v{spec['vol']}"
            s_p, e_p = spec["start"], spec["end"]
            chunk_sz = 36
            jobs = [(a, min(e_p, a + chunk_sz - 1)) for a in range(s_p, e_p + 1, chunk_sz)]
            print(f"    Vol.{spec['vol']} ({spec['pdf']}): {e_p - s_p + 1} pages across {len(jobs)} chunks ({workers} workers)...")
            done = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                fut_map = {ex.submit(_run_ocr_batch, pdf_p, a, b, ps_path): (a, b) for a, b in jobs}
                for fut in concurrent.futures.as_completed(fut_map):
                    a, b = fut_map[fut]
                    part = fut.result()
                    out[vkey].update(part)
                    done += 1
                    print(f"      Vol.{spec['vol']} chunk {done:2d}/{len(jobs)} (pp.{a}-{b}) done [{time.time()-t0:.0f}s]")
    finally:
        ps_path.unlink(missing_ok=True)

    out["ocrSeconds"] = round(time.time() - t0, 1)
    cache_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  [TW Ferns OCR] Cached {len(out['v1'])} + {len(out['v2'])} pages in {out['ocrSeconds']}s -> {cache_path.name}")
    return out


# ---------------------------------------------------------------------------
# Load authoritative 2019全圖鑑索引_蕨類.xlsx (787 Taiwan ferns + Red List!)
# ---------------------------------------------------------------------------
def _norm_bi(sci: str) -> str:
    if not sci:
        return ""
    s = re.sub(r"\([^)]*\)", " ", sci).strip()
    s = re.sub(r"[×x]\s*", "", s)
    toks = re.findall(r"[A-Za-z][A-Za-z\-]*", s)
    if len(toks) >= 4 and toks[2].lower() in ("var", "subsp", "ssp", "f", "fo"):
        return f"{toks[0].lower()} {toks[1].lower()} {toks[2].lower()} {toks[3].lower()}"
    if len(toks) >= 2:
        return f"{toks[0].lower()} {toks[1].lower()}"
    return toks[0].lower() if toks else ""


def _bi2(sci: str) -> str:
    parts = _norm_bi(sci).split()
    return " ".join(parts[:2]) if len(parts) >= 2 else (parts[0] if parts else "")


def _clean_zh_token(s: str) -> str:
    return re.sub(r"[\s·・•\-—()（）\[\]【】「」『』,，.。:：;；]+", "", s or "").strip()


def load_taiwan_fern_excel(ref_dir: Path = REF_DIR) -> dict[str, Any]:
    xl = ref_dir / TW_EXCEL
    by_zh: dict[str, dict[str, str]] = {}
    by_norm: dict[str, dict[str, str]] = {}
    by_bi2: dict[str, dict[str, str]] = {}
    rows_out: list[dict[str, str]] = []
    if not xl.exists():
        return {"rows": rows_out, "byZh": by_zh, "byNorm": by_norm, "byBi2": by_bi2}

    with zipfile.ZipFile(xl) as zf:
        ss: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            ns = {"s": root.tag.split("}")[0].strip("{")}
            for si in root.findall("s:si", ns):
                ss.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
        sh_name = next(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet1"))
        root = ET.fromstring(zf.read(sh_name))
        first = True
        for row in root.iter():
            if not row.tag.endswith("}row"):
                continue
            vals: dict[str, str] = {}
            for c in row:
                if not c.tag.endswith("}c"):
                    continue
                col = re.sub(r"\d+", "", c.attrib.get("r", ""))
                t = c.attrib.get("t", "")
                v_el = next((ch for ch in c if ch.tag.endswith("}v")), None)
                if v_el is not None and v_el.text is not None:
                    vals[col] = (ss[int(v_el.text)] if t == "s" else v_el.text).strip()
            if not vals:
                continue
            if first:
                first = False
                continue
            sci = vals.get("F", "").strip()
            zh = vals.get("G", "").strip()
            if not sci and not zh:
                continue
            rec = {
                "fotFamSci": vals.get("B", "").strip(),
                "fotFamZh": vals.get("C", "").strip(),
                "apgFamSci": vals.get("D", "").strip(),
                "apgFamZh": vals.get("E", "").strip(),
                "sci": sci,
                "zh": zh,
                "redList": vals.get("H", "").strip(),
                "criteria": vals.get("I", "").strip(),
            }
            rows_out.append(rec)
            zk = _clean_zh_token(zh)
            if zk and zk not in by_zh:
                by_zh[zk] = rec
            nk = _norm_bi(sci)
            if nk and nk not in by_norm:
                by_norm[nk] = rec
            b2 = _bi2(sci)
            if b2 and b2 not in by_bi2:
                by_bi2[b2] = rec
    return {"rows": rows_out, "byZh": by_zh, "byNorm": by_norm, "byBi2": by_bi2}


# ---------------------------------------------------------------------------
# Parse OCR'd pages into: (a) Species accounts, (b) Family guides, (c) Intro & Glossary
# ---------------------------------------------------------------------------
def _clean_zh_spaces(txt: str) -> str:
    """Remove WinRT OCR inter-CJK spaces while preserving spaces between Latin words."""
    t = re.sub(r"(?<=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])\s+(?=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])", "", txt)
    t = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[，。、；：！？（）「」『』【】])", "", t)
    t = re.sub(r"(?<=[，。、；：！？（）「」『』【】])\s+(?=[\u4e00-\u9fff])", "", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()


def _parse_species_page(
    vol: int,
    pdf_page: int,
    pg_data: dict[str, Any],
    tw_xl: dict[str, Any],
) -> dict[str, Any] | None:
    W = pg_data.get("w") or 1400
    H = pg_data.get("h") or 2100
    zh_lines = pg_data.get("zh") or []
    en_title = pg_data.get("enT") or []
    is_odd = (pdf_page % 2 == 1)

    # Separate regions cleanly accounting for odd/even page layout:
    #   Vol.1 even: text LEFT (x 0.07..0.41), sidebar FAR-LEFT (x < 0.07)
    #   Vol.1 odd : text RIGHT (x 0.59..0.93), sidebar FAR-RIGHT (x > 0.93)
    #   Vol.2 even: text LEFT (x 0.06..0.38), sidebar FAR-LEFT (x < 0.06)
    #   Vol.2 odd : text FAR-LEFT (x 0.00..0.32), sidebar FAR-RIGHT (x > 0.93)
    #   Top strip (BOTH vols, odd & even): Title LEFT (0.00..0.41), Eco CENTER (0.33..0.64), Drawing RIGHT (0.58..0.995)
    title_zh_lines: list[tuple[int, str]] = []
    eco_lines: list[tuple[float, float, str]] = []
    body_main: list[tuple[int, str]] = []
    body_mid_bot: list[tuple[int, str]] = []
    captions: list[tuple[int, str]] = []
    sidebar_zh: list[tuple[int, str]] = []
    book_page_num = ""

    # Skip NOTE blank pages & family key pages
    full_top_txt = " ".join(_clean_zh_spaces(str(r[0])) for r in zh_lines if isinstance(r, list) and len(r) >= 3 and int(r[2]) / H < 0.25)
    if "屬、群檢索表" in full_top_txt or "屬檢索表" in full_top_txt or full_top_txt.strip() == "NOTE":
        return None

    for row in zh_lines:
        if not isinstance(row, list) or len(row) < 3:
            continue
        raw_t, x, y = str(row[0]).strip(), int(row[1]), int(row[2])
        if not raw_t:
            continue
        nx, ny = x / W, y / H
        clean_t = _clean_zh_spaces(raw_t)

        # Bottom page number
        if ny > 0.91 and re.fullmatch(r"\d{2,3}", clean_t):
            book_page_num = clean_t
            continue

        # Top-left title box (x 0.00..0.405 on odd, 0.05..0.42 on even; y 0.015..0.160)
        t_xmax = 0.365 if is_odd else 0.42
        if nx <= t_xmax and 0.015 <= ny <= 0.160:
            title_zh_lines.append((y, clean_t))
            continue

        # Top-center 6-row ecological badge table
        e_xmin = 0.33 if is_odd else 0.40
        e_xmax = 0.60 if is_odd else 0.65
        if e_xmin <= nx <= e_xmax and 0.015 <= ny <= 0.160:
            eco_lines.append((ny, nx, clean_t))
            continue

        # Vertical sidebar (family / genus tab on outer page edge: x < 0.045 on even, x > 0.94 on odd)
        if (is_odd and nx >= 0.94 and 0.14 <= ny <= 0.62) or (not is_odd and nx < 0.045 and 0.14 <= ny <= 0.62):
            sidebar_zh.append((y, clean_t))
            continue

        # Main text column
        if vol == 1 and is_odd:
            in_main = 0.59 <= nx <= 0.94 and 0.155 <= ny <= 0.935
        elif vol == 2 and is_odd:
            in_main = 0.0 <= nx <= 0.33 and 0.155 <= ny <= 0.935
        else:
            in_main = 0.045 <= nx <= 0.405 and 0.155 <= ny <= 0.935

        if in_main:
            if ny > 0.85 and re.match(r"^[（(][主小左上右下中]", clean_t):
                captions.append((y, clean_t))
            else:
                body_main.append((y, clean_t))
            continue

        # Wide-photo 3-column top continuation (Vol.2 landscape photo pages like p.72: cols at x=0.35..0.67 and 0.67..0.93, y=0.16..0.38)
        if vol == 2 and not is_odd and 0.35 <= nx <= 0.93 and 0.16 <= ny <= 0.38 and len(clean_t) >= 4:
            body_mid_bot.append((int(nx * 10) * 10000 + y, clean_t))
            continue

        # Middle/bottom continuation text & captions (Vol.2 【附註】 overflow + (主)/(小左)/(小右) captions)
        if 0.29 <= nx <= 0.75 and 0.70 <= ny <= 0.94:
            if re.match(r"^[（(][主小左上右下中]", clean_t) or "(主)" in clean_t or "（主）" in clean_t or "(小" in clean_t or "（小" in clean_t:
                captions.append((y, clean_t))
            elif not re.match(r"^\d{6,8}", clean_t) and len(clean_t) >= 4:
                body_mid_bot.append((90000 + y, clean_t))

    body_main_sorted = [t for _, t in sorted(body_main)]
    body_mid_sorted = [t for _, t in sorted(body_mid_bot)]
    body_all = "\n".join(body_main_sorted + body_mid_sorted)

    # Detect species page: has eco lines OR body markers (`特` / `習性` / `分布`) OR valid title + body
    has_eco = len(eco_lines) >= 1
    has_markers = (
        bool(re.search(r"[0oO●•○◆■◎◉@]?\s*(?:特徵|特\s*[：:、4·])", body_all))
        or sum(1 for k in ("特徵", "習性", "分布", "分佈", "孢子囊", "羽狀", "根莖", "葉柄") if k in body_all) >= 2
    )
    if not (has_eco or has_markers):
        return None
    # Reject family opener pages (they have a big -aceae heading or "外觀特徵")
    if ("外觀特" in body_all or "全世界的" in body_all or "全世界約" in body_all) and not re.search(r"[0oO●•○]?\s*特徵", body_all):
        return None
    if re.search(r"\b[A-Z][a-z]{3,}aceae\b", full_top_txt) and not re.search(r"[0oO●•○]?\s*特徵", body_all):
        return None

    # Extract Chinese title & Group from title_zh_lines
    title_zh_lines.sort(key=lambda r: r[0])
    zh_name = ""
    group_zh = ""
    for y, t in title_zh_lines:
        cjk_only = re.sub(r"[A-Za-z0-9.\-()（）\s]+", "", t)
        if not zh_name and len(cjk_only) >= 2 and not re.search(r"[A-Za-z]{4,}", t) and not any(k in cjk_only for k in ("屬", "群", "科")):
            zh_name = re.sub(r"^[·•●\s]+", "", t).strip()
        elif len(cjk_only) >= 2 and ("屬" in cjk_only or "群" in cjk_only):
            group_zh = t.strip()

    # Extract Latin scientific name from dedicated English title box OCR (plus fallback from title_zh_lines!)
    en_sorted = sorted(
        [(int(r[2]), str(r[0]).strip()) for r in en_title if isinstance(r, list) and len(r) >= 3],
        key=lambda x: x[0],
    )
    lat_parts: list[str] = []
    for _, et in en_sorted:
        if re.search(r"[A-Za-z]{3,}", et):
            cleaned_e = re.sub(r"[^A-Za-z0-9.\-()×&\s']", " ", et)
            cleaned_e = re.sub(r"\s+", " ", cleaned_e).strip()
            if cleaned_e and len(re.findall(r"[A-Za-z]{2,}", cleaned_e)) >= 1:
                lat_parts.append(cleaned_e)
    if not lat_parts:
        for _, t in title_zh_lines:
            if re.search(r"[A-Za-z]{4,}", t):
                cleaned_e = re.sub(r"[^A-Za-z0-9.\-()×&\s']", " ", t)
                cleaned_e = re.sub(r"\s+", " ", cleaned_e).strip()
                if cleaned_e:
                    lat_parts.append(cleaned_e)
    raw_sci = " ".join(lat_parts).strip()
    m_lat = re.search(r"([A-Z][a-z]{2,}\s+[a-z×][a-z\-]{1,}.*)", raw_sci)
    ocr_sci = m_lat.group(1).strip() if m_lat else raw_sci

    # Cross-validate against authoritative 2019全圖鑑索引_蕨類.xlsx (787 Taiwan ferns)!
    xl_hit = None
    zk = _clean_zh_token(zh_name)
    if zk and zk in tw_xl["byZh"]:
        xl_hit = tw_xl["byZh"][zk]
    if not xl_hit and ocr_sci:
        nk = _norm_bi(ocr_sci)
        xl_hit = tw_xl["byNorm"].get(nk) or tw_xl["byBi2"].get(_bi2(ocr_sci))
    # Fuzzy 1-char edit on Chinese name
    if not xl_hit and zk and len(zk) >= 3:
        for cand_zk, rec in tw_xl["byZh"].items():
            if len(cand_zk) == len(zk) and sum(1 for a, b in zip(cand_zk, zk) if a != b) == 1:
                xl_hit = rec
                break
    # Fuzzy Latin binomial match against 787 Taiwan ferns (snaps italic OCR noise like 'Cr oman humife' -> 'Crepidomanes humile'!)
    if not xl_hit and ocr_sci and len(ocr_sci) >= 6:
        probe = _bi2(ocr_sci) or ocr_sci.lower()[:28]
        best_r = 0.0
        best_rec = None
        sb_hint = _clean_zh_spaces("".join(t for _, t in sorted(sidebar_zh)))
        for cand_b2, rec in tw_xl["byBi2"].items():
            # Never override a clean non-empty Chinese title with a completely unrelated species!
            if zk and len(zk) >= 2:
                rec_zk = _clean_zh_token(rec.get("zh", ""))
                shared = len(set(zk) & set(rec_zk))
                if shared < min(2, len(zk)):
                    continue
            r = difflib.SequenceMatcher(None, probe, cand_b2).ratio()
            if rec.get("fotFamZh") and rec["fotFamZh"][:2] in sb_hint:
                r += 0.05
            if r > best_r:
                best_r = r
                best_rec = rec
        if best_rec and best_r >= 0.80:
            xl_hit = best_rec

    final_zh = xl_hit["zh"] if xl_hit and xl_hit.get("zh") else zh_name
    final_sci = xl_hit["sci"] if xl_hit and xl_hit.get("sci") else ocr_sci
    if not final_zh and not final_sci:
        return None
    if len(body_main_sorted) < 2 and not xl_hit:
        return None

    # Parse 6-row ecological badge table (supports explicit labels AND fixed Y-band fallback when white-on-green label is skipped!)
    eco: dict[str, str] = {}
    eco_rows_by_y: list[tuple[float, str]] = []
    for ny, nx, t in sorted(eco_lines, key=lambda r: (r[0], r[1])):
        if eco_rows_by_y and abs(ny - eco_rows_by_y[-1][0]) < 0.012:
            eco_rows_by_y[-1] = (eco_rows_by_y[-1][0], f"{eco_rows_by_y[-1][1]} {t}")
        else:
            eco_rows_by_y.append((ny, t))

    ECO_KEYS = [
        ("海拔", "alt"),
        ("生態帶", "zone"),
        ("地形", "terrain"),
        ("棲息地", "habitat"),
        ("習性", "habit"),
        ("頻度", "freq"),
    ]
    # Clean common WinRT OCR artifacts in the eco box borders (e.g. 'L I L 」', '[ 卩 地')
    def _clean_eco_val(v: str) -> str:
        v = re.sub(r"^[L|I\[\]「」『』()（）_·•:：\s]+", "", v)
        v = re.sub(r"[L|I\[\]「」『』_·•\s]+$", "", v)
        v = re.sub(r"\s+", " · ", v.strip())
        # Normalize frequent single-char OCR slips in eco tags
        v = v.replace("畮", "海").replace("山岥", "山坡").replace("牛岩", "著生 岩生")
        return v.strip(" ·")

    for ny, line_t in eco_rows_by_y:
        matched_ek = None
        val = ""
        for lbl, ek in ECO_KEYS:
            if lbl in line_t:
                matched_ek = ek
                val = _clean_eco_val(line_t.split(lbl, 1)[1])
                break
        if not matched_ek:
            # Map by exact fixed Y-band of the 6-row eco table!
            if ny < 0.050:
                matched_ek = "alt"
            elif ny < 0.068:
                matched_ek = "zone"
            elif ny < 0.088:
                matched_ek = "terrain"
            elif ny < 0.106:
                matched_ek = "habitat"
            elif ny < 0.125:
                matched_ek = "habit"
            else:
                matched_ek = "freq"
            val = _clean_eco_val(line_t)
        if matched_ek and val and len(re.findall(r"[\u4e00-\u9fff]", val)) >= 1:
            eco[matched_ek] = val

    # Parse structured sections from body_all: ●特徵 / ●習性 / ●分布 / 【附註】
    # Tolerate WinRT reading grey bullet ● as 0/O/o/@ and colon ： as : / 、 / 4 / space!
    raw_joined = "\n".join(body_main_sorted + body_mid_sorted)
    body_norm = re.sub(r"(?:^|\n)\s*[0oO●•○◆■◎◉@\*]?\s*(?:特徵|特(?=\s*[：:、4]))\s*[：:、4]?\s*", "\n@@特徵@@", raw_joined)
    body_norm = re.sub(r"(?:^|\n)\s*[0oO●•○◆■◎◉@\*]?\s*習性\s*[：:、]?\s*", "\n@@習性@@", body_norm)
    body_norm = re.sub(r"(?:^|\n)\s*[0oO●•○◆■◎◉@\*]?\s*(?:分布|分佈)\s*[：:、+]?\s*", "\n@@分布@@", body_norm)
    body_norm = re.sub(r"(?:^|\n)\s*[【\[\(（]\s*附註\s*[】\]\)）]\s*[：:、]?\s*", "\n@@附註@@", body_norm)

    features = ""
    habit_desc = ""
    dist = ""
    note = ""
    parts_sec = body_norm.split("\n@@")
    for idx_s, sec in enumerate(parts_sec):
        if sec.startswith("特徵@@"):
            features = _clean_zh_spaces(sec[4:].replace("\n", ""))
        elif sec.startswith("習性@@"):
            habit_desc = _clean_zh_spaces(sec[4:].replace("\n", ""))
        elif sec.startswith("分布@@"):
            dist = _clean_zh_spaces(sec[4:].replace("\n", ""))
        elif sec.startswith("附註@@"):
            note = _clean_zh_spaces(sec[4:].replace("\n", ""))
        elif idx_s == 0 and not features:
            lead = _clean_zh_spaces(sec.replace("\n", ""))
            if len(lead) >= 12 and not lead.startswith("【"):
                features = lead

    # Separate trailing photo captions `(主)...` / `(小左)...` if merged into dist or note
    extra_caps = []
    for fld_name in ("dist", "note"):
        val = locals()[fld_name]
        m_cap = re.search(r"([（(]主[）)].*)$", val)
        if m_cap:
            extra_caps.append(m_cap.group(1).strip())
            if fld_name == "dist":
                dist = val[: m_cap.start()].strip()
            else:
                note = val[: m_cap.start()].strip()

    # Fallback if OCR missed all section headers
    if not features and not habit_desc and body_main_sorted:
        features = _clean_zh_spaces("".join(body_main_sorted))

    # Extract sidebar family & genus hints
    sb_txt = _clean_zh_spaces("".join(t for _, t in sorted(sidebar_zh)))
    fam_zh = xl_hit["fotFamZh"] if xl_hit and xl_hit.get("fotFamZh") else ""
    fam_sci = xl_hit["fotFamSci"] if xl_hit and xl_hit.get("fotFamSci") else ""
    apg_fam_sci = xl_hit["apgFamSci"] if xl_hit and xl_hit.get("apgFamSci") else ""
    apg_fam_zh = xl_hit["apgFamZh"] if xl_hit and xl_hit.get("apgFamZh") else ""
    if not fam_zh:
        mf = re.search(r"([\u4e00-\u9fff]{1,6}科)", sb_txt)
        if mf:
            fam_zh = mf.group(1)

    cap_txt = _clean_zh_spaces(" ".join([t for _, t in sorted(captions)] + extra_caps))
    cap_txt = re.sub(r"\b\d{6,8}\s*[·•.]?\s*[\u4e00-\u9fff]{1,8}\b", "", cap_txt).strip()

    return {
        "key": f"twf_v{vol}_p{pdf_page}",
        "vol": vol,
        "pdfPage": pdf_page,
        "page": book_page_num or str(max(1, pdf_page - 2)),
        "zh": final_zh,
        "sci": final_sci,
        "group": group_zh,
        "famZh": fam_zh,
        "famSci": fam_sci,
        "apgFamSci": apg_fam_sci,
        "apgFamZh": apg_fam_zh,
        "redList": (xl_hit["redList"] if xl_hit and xl_hit.get("redList") in ("CR", "EN", "VU", "NT", "RE", "DD") else ""),
        "eco": eco,
        "features": features,
        "habit": habit_desc,
        "dist": dist,
        "note": note,
        "captions": cap_txt[:320],
    }


TW_FAM_ZH_TO_SCI = {
    "石松科": "Lycopodiaceae", "卷柏科": "Selaginellaceae", "水韭科": "Isoetaceae",
    "木賊科": "Equisetaceae", "松葉蕨科": "Psilotaceae", "瓶爾小草科": "Ophioglossaceae",
    "觀音座蓮舅科": "Marattiaceae", "合囊蕨科": "Marattiaceae", "紫萁科": "Osmundaceae",
    "海金沙科": "Schizaeaceae", "莎草蕨科": "Schizaeaceae", "裏白科": "Gleicheniaceae",
    "膜蕨科": "Hymenophyllaceae", "桫欏科": "Cyatheaceae", "蚌殼蕨科": "Dicksoniaceae",
    "稀子蕨科": "Monachosoraceae", "瘤足蕨科": "Plagiogyriaceae", "雙扇蕨科": "Dipteridaceae",
    "燕尾蕨科": "Cheiropleuriaceae", "碗蕨科": "Dennstaedtiaceae", "陵齒蕨科": "Lindsaeaceae",
    "鳳尾蕨科": "Pteridaceae", "書帶蕨科": "Vittariaceae", "鐵線蕨科": "Adiantaceae",
    "水蕨科": "Parkeriaceae", "水龍骨科": "Polypodiaceae", "禾葉蕨科": "Grammitidaceae",
    "金星蕨科": "Thelypteridaceae", "鐵角蕨科": "Aspleniaceae", "烏毛蕨科": "Blechnaceae",
    "骨碎補科": "Davalliaceae", "蓧蕨科": "Oleandraceae", "腎蕨科": "Nephrolepidaceae",
    "鱗毛蕨科": "Dryopteridaceae", "蹄蓋蕨科": "Athyriaceae", "三叉蕨科": "Tectariaceae",
    "蘿蔓藤蕨科": "Lomariopsidaceae", "實蕨科": "Lomariopsidaceae", "舌蕨科": "Elaphoglossaceae",
    "蘋科": "Marsileaceae", "槐葉蘋科": "Salviniaceae", "滿江紅科": "Azollaceae",
}


def _parse_family_opener(vol: int, pdf_page: int, pg_data: dict[str, Any]) -> dict[str, Any] | None:
    """Detect & parse a 34-Family overview opener page (e.g., 碗蕨科 Dennstaedtiaceae)."""
    zh_lines = pg_data.get("zh") or []
    en_title = pg_data.get("enT") or []
    if not zh_lines:
        return None
    W = pg_data.get("w") or 1400
    H = pg_data.get("h") or 2100

    top_zh = []
    body_zh = []
    for row in zh_lines:
        if not isinstance(row, list) or len(row) < 3:
            continue
        t, x, y = _clean_zh_spaces(str(row[0])), int(row[1]), int(row[2])
        if not t:
            continue
        if y / H < 0.24:
            top_zh.append((y, t))
        elif y / H < 0.92:
            body_zh.append((y, x, t))

    top_str = " ".join(t for _, t in sorted(top_zh))
    mf = re.search(r"([\u4e00-\u9fff]{1,6}科)", top_str)
    if not mf:
        return None
    fam_zh = mf.group(1)
    body_text = _clean_zh_spaces("".join(t for _, _, t in sorted(body_zh, key=lambda r: (r[0], r[1]))))

    # Match family Latin name via exact regex OR authoritative Chinese family map (resilient to serif D->l) / O->() OCR!)
    en_top = " ".join(str(r[0]) for r in en_title if isinstance(r, list) and r)
    all_en = en_top + " " + top_str + " " + " ".join(t for _, _, t in body_zh[:12])
    m_lat = re.search(r"\b([A-Z][a-z]{3,}aceae)\b", all_en)
    fam_sci = TW_FAM_ZH_TO_SCI.get(fam_zh) or (m_lat.group(1) if m_lat else "")
    if not fam_sci:
        # Must at least contain 'aceae' or '外觀特' to be a genuine family opener
        if "外觀特" not in (top_str + body_text) and "aceae" not in all_en.lower():
            return None
        fam_sci = fam_zh

    if len(body_text) < 35:
        return None
    return {
        "vol": vol,
        "page": str(max(1, pdf_page - 2)),
        "famZh": fam_zh,
        "famSci": fam_sci,
        "desc": body_text[:1800],
    }


def _extract_intro_and_glossary(ocr_cache: dict[str, Any]) -> dict[str, Any]:
    """Build Botany Classroom Book #5 from Vol.1 & Vol.2 introductory essays & back-of-book 名詞解釋."""
    chapters: list[dict[str, Any]] = []

    def gather_pages(vkey: str, p_start: int, p_end: int) -> str:
        chunks = []
        vmap = ocr_cache.get(vkey) or {}
        for pno in range(p_start, p_end + 1):
            pd = vmap.get(str(pno))
            if not pd:
                continue
            W = pd.get("w") or 1400
            H = pd.get("h") or 2100
            # Separate two columns cleanly (left col < 50%, right col >= 50%)
            left_lns = []
            right_lns = []
            for row in pd.get("zh") or []:
                if not isinstance(row, list) or len(row) < 3:
                    continue
                t, x, y = _clean_zh_spaces(str(row[0])), int(row[1]), int(row[2])
                if not t or (y / H > 0.93 and re.fullmatch(r"\d{1,3}", t)):
                    continue
                if x / W < 0.49:
                    left_lns.append((y, t))
                else:
                    right_lns.append((y, t))
            pg_txt = _clean_zh_spaces("".join(t for _, t in sorted(left_lns)) + "\n" + "".join(t for _, t in sorted(right_lns)))
            if len(pg_txt) >= 50:
                chunks.append(pg_txt)
        return "\n\n".join(chunks)

    intro_v1 = gather_pages("v1", 6, 7)
    intro_v2 = gather_pages("v2", 6, 7)
    gloss_v1 = gather_pages("v1", 408, 415)
    gloss_v2 = gather_pages("v2", 366, 373)

    secs_intro = []
    if len(intro_v1) > 100:
        secs_intro.append({
            "id": "twf_intro_v1",
            "t": "認識台灣蕨類生態與分類系統（《蕨類圖鑑 1》導讀）",
            "p": "4–5",
            "w": len(intro_v1),
            "min": max(2, round(len(intro_v1) / 350)),
            "d": intro_v1,
        })
    if len(intro_v2) > 100:
        secs_intro.append({
            "id": "twf_intro_v2",
            "t": "進階珍稀蕨類的生態指標與辨識心法（《蕨類圖鑑 2》導讀）",
            "p": "4–5",
            "w": len(intro_v2),
            "min": max(2, round(len(intro_v2) / 350)),
            "d": intro_v2,
        })
    if secs_intro:
        chapters.append({"id": "ch_twf_intro", "num": 1, "p": "4–5", "t": "台灣蕨類生態圖鑑導讀與使用法", "sections": secs_intro})

    secs_gloss = []
    if len(gloss_v1) > 120:
        secs_gloss.append({
            "id": "twf_gloss_v1",
            "t": "蕨類形態與構造專有名詞解釋（第 1 冊完整詞表）",
            "p": "406–413",
            "w": len(gloss_v1),
            "min": max(3, round(len(gloss_v1) / 350)),
            "d": gloss_v1,
        })
    if len(gloss_v2) > 120:
        secs_gloss.append({
            "id": "twf_gloss_v2",
            "t": "進階蕨類構造與生態名詞解釋（第 2 冊完整詞表）",
            "p": "364–371",
            "w": len(gloss_v2),
            "min": max(3, round(len(gloss_v2) / 350)),
            "d": gloss_v2,
        })
    if secs_gloss:
        chapters.append({"id": "ch_twf_gloss", "num": 2, "p": "406–413", "t": "郭城孟《蕨類圖鑑》專有名詞解釋", "sections": secs_gloss})

    return {
        "id": "part_tw_ferns_guide",
        "n": 10,
        "t": "台灣蕨類圖鑑導論與專有名詞（郭城孟 1–2 冊）",
        "bookId": "twferns",
        "bookTitle": "台灣《蕨類圖鑑》導論與名詞解釋",
        "bookAuthor": "郭城孟（遠流出版，第 1 冊 2001 · 第 2 冊 2009）",
        "bookIcon": "🇹🇼",
        "chapters": chapters,
    }


# ---------------------------------------------------------------------------
# Crop & compress crisp B&W top-right frond + sori botanical line drawings
# ---------------------------------------------------------------------------
def ensure_drawings_cache(
    species_pages: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> dict[str, str]:
    cache_path = ref_dir / DRAWINGS_CACHE_PATH.name
    needed_keys = {sp["key"] for sp in species_pages}
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("version") == DRAWINGS_CACHE_VERSION and len(c.get("drawings", {})) >= len(needed_keys) * 0.9:
                return c["drawings"]
        except Exception:
            pass

    t0 = time.time()
    print(f"  [TW Ferns Drawings] Cropping {len(species_pages)} crisp B&W frond & sori line drawings...")
    by_vol: dict[int, list[dict[str, Any]]] = {1: [], 2: []}
    for sp in species_pages:
        by_vol[sp["vol"]].append(sp)

    drawings: dict[str, str] = {}
    for vol, pdf_name in [(1, PDF_VOL1), (2, PDF_VOL2)]:
        sp_list = by_vol[vol]
        if not sp_list:
            continue
        pdf_p = ref_dir / pdf_name
        # Vol.1 scans have lighter pencil/grey lines -> softer bg threshold (232) keeps every vein crisp!
        bg_thr = 232 if vol == 1 else 218
        dark_thr = 105 if vol == 1 else 90
        with PurePdfReader(pdf_p) as rdr:
            pids = rdr.get_ordered_pages()
            for sp in sp_list:
                pno = sp["pdfPage"]
                if pno < 1 or pno > len(pids):
                    continue
                try:
                    pb = rdr.get_obj(pids[pno - 1])
                    _, _, xobjs = rdr.resolve_resources(pb)
                    raw_img = None
                    for _, xoid in xobjs.items():
                        xb = rdr.get_obj(xoid)
                        si = xb.find(b"stream")
                        ei = xb.rfind(b"endstream")
                        if si != -1 and ei != -1:
                            raw_img = xb[si + 6 : ei].lstrip(b"\r\n").rstrip(b"\r\n")
                            break
                    if not raw_img:
                        continue
                    im = Image.open(io.BytesIO(raw_img))
                    w, h = im.size
                    # Exact top-right botanical diagram box (shifted left on odd pages; avoids long eco labels on left!)
                    is_odd_p = (pno % 2 == 1)
                    x0_f = 0.602 if is_odd_p else 0.625
                    x1_f = 0.962 if is_odd_p else 0.994
                    crop = im.crop((int(w * x0_f), int(h * 0.018), int(w * x1_f), int(h * 0.168)))
                    g = crop.convert("L")
                    span = max(1, bg_thr - dark_thr)
                    g_clean = g.point(lambda p: 255 if p > bg_thr else (0 if p < dark_thr else int((p - dark_thr) * 255 / span)))
                    # Skip blank crops (e.g., if a page had no drawing)
                    hist = g_clean.histogram()
                    dark_ratio = sum(hist[:200]) / max(1, g_clean.width * g_clean.height)
                    if dark_ratio < 0.004 or dark_ratio > 0.65:
                        continue
                    if g_clean.width > 380:
                        nh = int(g_clean.height * 380 / g_clean.width)
                        g_clean = g_clean.resize((380, nh), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    g_clean.convert("P", palette=Image.Palette.ADAPTIVE, colors=8).save(buf, format="PNG", optimize=True)
                    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                    drawings[sp["key"]] = f"data:image/png;base64,{b64}"
                except Exception:
                    continue

    cache_obj = {"version": DRAWINGS_CACHE_VERSION, "drawings": drawings}
    cache_path.write_text(json.dumps(cache_obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tot_kb = sum(len(v) * 3 // 4 for v in drawings.values()) / 1024
    print(f"  [TW Ferns Drawings] Cropped {len(drawings)}/{len(species_pages)} PNG drawings ({tot_kb:.0f} KB raw PNG) in {time.time()-t0:.1f}s")
    return drawings


# ---------------------------------------------------------------------------
# Main Compiler Entrypoint (called by build_data.py)
# ---------------------------------------------------------------------------
def parse_tw_ferns(
    families_all: list[dict[str, Any]],
    genera_all: list[dict[str, Any]],
    species_all: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
    workers: int = 5,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """
    Returns:
      1) `tw_ferns_payload`   -> `app/data/vault_tw_ferns.enc`
      2) `tw_drawings_payload`-> `app/data/vault_tw_fern_drawings.enc`
      3) `tw_botany_part`     -> merged into `app/data/vault_botany.enc`
    """
    t0 = time.time()
    ocr_cache = ensure_ocr_cache(ref_dir, workers=workers)
    tw_xl = load_taiwan_fern_excel(ref_dir)

    # Parse every OCR'd page into species accounts or family openers
    raw_species: list[dict[str, Any]] = []
    raw_families: dict[str, list[dict[str, Any]]] = {}
    seen_sp_keys: set[str] = set()

    for spec in VOL_SPECS:
        vol = spec["vol"]
        vmap = ocr_cache.get(f"v{vol}") or {}
        # Species + family pages begin around p.29 and end before 名詞解釋 (~p.405 in v1, ~p.363 in v2)
        p_hi = 406 if vol == 1 else 364
        for pno in range(28, p_hi + 1):
            pd = vmap.get(str(pno))
            if not pd:
                continue
            sp = _parse_species_page(vol, pno, pd, tw_xl)
            if sp:
                # Deduplicate identical binomials across Vol.1/Vol.2 (keep richer entry)
                dedup_k = _norm_bi(sp["sci"]) or _clean_zh_token(sp["zh"])
                if dedup_k and dedup_k in seen_sp_keys:
                    continue
                if dedup_k:
                    seen_sp_keys.add(dedup_k)
                raw_species.append(sp)
            else:
                fam_op = _parse_family_opener(vol, pno, pd)
                if fam_op:
                    fk = fam_op["famSci"].lower()
                    raw_families.setdefault(fk, []).append(fam_op)

    # Crop crisp B&W top-right frond + sori botanical line drawings for all parsed species
    drawings_map = ensure_drawings_cache(raw_species, ref_dir)

    # Build fast lookup tables for existing App families, genera & species
    fam_by_sci: dict[str, str] = {}
    fam_by_zh: dict[str, str] = {}
    for f in families_all:
        fid = f["id"]
        fs = re.sub(r"[^a-z]", "", (f.get("sci") or "").lower())
        if fs:
            fam_by_sci[fs] = fid
        for zf in (f.get("zhHK"), f.get("zhSZ")):
            zk = _clean_zh_token(zf)
            if zk and zk not in fam_by_zh:
                fam_by_zh[zk] = fid

    gen_by_sci: dict[str, str] = {}
    for g in genera_all:
        gid = g["id"]
        gs = re.sub(r"[^a-z]", "", (g.get("sci") or "").lower().split()[0]) if g.get("sci") else ""
        if gs and gs not in gen_by_sci:
            gen_by_sci[gs] = gid

    sp_by_norm: dict[str, str] = {}
    sp_by_bi2: dict[str, str] = {}
    sp_by_syn: dict[str, str] = {}
    sp_by_zh: dict[str, str] = {}
    for s in species_all:
        sid = s["id"]
        is_hk = bool(s.get("isHK") or s.get("hk"))
        nk = _norm_bi(s.get("sciShort") or s.get("sShort") or s.get("sci") or "")
        b2 = _bi2(s.get("sciShort") or s.get("sShort") or s.get("sci") or "")
        if nk and (nk not in sp_by_norm or is_hk):
            sp_by_norm[nk] = sid
        if b2 and (b2 not in sp_by_bi2 or is_hk):
            sp_by_bi2[b2] = sid
        for syn in s.get("synonyms") or s.get("syns") or []:
            snk = _norm_bi(syn)
            sb2 = _bi2(syn)
            if snk and snk not in sp_by_syn:
                sp_by_syn[snk] = sid
            if sb2 and sb2 not in sp_by_syn:
                sp_by_syn[sb2] = sid
        for zf in (s.get("zhTW"), s.get("zhHK"), s.get("zhSZ")):
            if not zf:
                continue
            for part in re.split(r"[、,，/；;\s（）()]+", zf):
                zk = _clean_zh_token(part)
                if len(zk) >= 2 and (zk not in sp_by_zh or is_hk):
                    sp_by_zh[zk] = sid

    # Match Family Overviews -> App familyIds
    family_guides: dict[str, dict[str, Any]] = {}
    for fk, entries in raw_families.items():
        # Combine Vol.1 + Vol.2 notes if both present
        fid = fam_by_sci.get(fk) or fam_by_zh.get(_clean_zh_token(entries[0]["famZh"]), "")
        if not fid:
            continue
        best = max(entries, key=lambda e: len(e["desc"]))
        family_guides[fid] = {
            "vol": best["vol"],
            "page": best["page"],
            "famZh": best["famZh"],
            "famSci": best["famSci"],
            "desc": best["desc"],
        }

    # Match Species -> Existing App species (overlay) OR create new Taiwan-only fern entries!
    species_overlay: dict[str, dict[str, Any]] = {}
    new_species_index: list[dict[str, Any]] = []
    new_species_detail: dict[str, dict[str, Any]] = {}
    used_new_ids: set[str] = set()
    matched_hk = 0

    for sp in raw_species:
        nk = _norm_bi(sp["sci"])
        b2 = _bi2(sp["sci"])
        zk = _clean_zh_token(sp["zh"])
        has_drawing = sp["key"] in drawings_map

        card = {
            "vol": sp["vol"],
            "page": sp["page"],
            "zhTW": sp["zh"],
            "sci": sp["sci"],
            "group": sp["group"],
            "famZh": sp["famZh"],
            "famSci": sp["famSci"],
            "redList": sp["redList"],
            "eco": sp["eco"],
            "features": sp["features"],
            "habit": sp["habit"],
            "dist": sp["dist"],
            "note": sp["note"],
            "captions": sp["captions"],
            "drawKey": sp["key"] if has_drawing else "",
        }

        hit_sid = (
            sp_by_norm.get(nk)
            or sp_by_bi2.get(b2)
            or sp_by_syn.get(nk)
            or sp_by_syn.get(b2)
            or (sp_by_zh.get(zk) if len(zk) >= 3 else None)
        )

        if hit_sid and hit_sid not in species_overlay:
            species_overlay[hit_sid] = card
            matched_hk += 1
        else:
            # Create standalone Taiwan-only fern species entry (hk=0, src='twfern')
            slug = re.sub(r"[^a-z0-9]+", "_", (nk or sp["key"]).lower()).strip("_")[:56]
            new_id = f"S_TWF_{slug}"
            if new_id in used_new_ids:
                new_id = f"{new_id}_v{sp['vol']}p{sp['pdfPage']}"
            used_new_ids.add(new_id)

            # Resolve parent family & genus in existing App taxonomy
            f_clean = re.sub(r"[^a-z]", "", (sp["apgFamSci"] or sp["famSci"] or "").lower())
            f_fot_clean = re.sub(r"[^a-z]", "", (sp["famSci"] or "").lower())
            fid = (
                fam_by_sci.get(f_fot_clean)
                or fam_by_sci.get(f_clean)
                or fam_by_zh.get(_clean_zh_token(sp["famZh"]), "")
                or fam_by_zh.get(_clean_zh_token(sp["apgFamZh"]), "")
            )
            gen_tok = re.sub(r"[^a-z]", "", (sp["sci"].split()[0].lower() if sp["sci"] else ""))
            gid = gen_by_sci.get(gen_tok, "")

            sci_short = " ".join(sp["sci"].split()[:2]) if sp["sci"] else sp["zh"]
            new_species_index.append({
                "id": new_id,
                "hk": 0,
                "fid": fid,
                "gid": gid,
                "sci": sp["sci"] or sp["zh"],
                "sShort": sci_short,
                "zhHK": "",
                "zhSZ": "",
                "zhTW": sp["zh"],
                "en": "",
                "pt": "蕨類植物",
                "fern": 1,
                "nat": "",
                "c96": 0,
                "c586": 0,
                "fl": [],
                "fr": [],
                "img": 0,
                "src": "twfern",
                "apg": sp["apgFamSci"] or sp["famSci"] or "",
                "apgZh": sp["apgFamZh"] or sp["famZh"] or "",
                "tr": ["habit_fern"],
                "io": {},
                "syns": [],
                "hasTwFern": 1,
                "twVol": sp["vol"],
                "twRedList": sp["redList"],
            })
            new_species_detail[new_id] = {
                "id": new_id,
                "isHK": False,
                "familyId": fid,
                "genusId": gid,
                "sci": sp["sci"] or sp["zh"],
                "sciShort": sci_short,
                "zhHK": "",
                "zhSZ": "",
                "zhTW": sp["zh"],
                "en": "",
                "plantType": "蕨類植物",
                "isFern": True,
                "native": "台灣蕨類圖鑑收錄（非香港原載）",
                "cap96": False,
                "cap586": False,
                "src": "twfern",
                "fohk": None,
                "fosz": None,
                "traits": ["habit_fern"],
                "traitSnippets": {},
                "indOrgans": {},
                "quickId": {},
                "synonyms": [],
                "twFern": card,
            }

    botany_part = _extract_intro_and_glossary(ocr_cache)

    tw_ferns_payload = {
        "version": "1.0",
        "source": "郭城孟《蕨類圖鑑：台灣三百多種蕨類生態圖鑑》(2001) & 《蕨類圖鑑2：進階珍稀篇》(2009)（遠流出版）",
        "stats": {
            "totalSpecies": len(raw_species),
            "vol1Species": sum(1 for s in raw_species if s["vol"] == 1),
            "vol2Species": sum(1 for s in raw_species if s["vol"] == 2),
            "matchedExisting": matched_hk,
            "newTaiwanSpecies": len(new_species_index),
            "familyGuides": len(family_guides),
            "drawings": len(drawings_map),
            "redListCount": sum(1 for s in raw_species if s["redList"]),
            "parseSeconds": round(time.time() - t0, 2),
        },
        "familyGuides": family_guides,
        "speciesOverlay": species_overlay,
        "newSpeciesIndex": new_species_index,
        "newSpeciesDetail": new_species_detail,
    }

    tw_drawings_payload = {
        "version": "1.0",
        "count": len(drawings_map),
        "drawings": drawings_map,
    }

    return tw_ferns_payload, tw_drawings_payload, botany_part


if __name__ == "__main__":
    import gzip
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    fams = list(json.loads((ROOT_DIR / "app" / "data" / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((ROOT_DIR / "app" / "data" / "genera.json").read_text(encoding="utf-8")).values())
    tf, td, tb = parse_tw_ferns(fams, gens, idx["species"], REF_DIR, workers=5)
    gz_tf = gzip.compress(json.dumps(tf, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    gz_td = gzip.compress(json.dumps(td, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("\n=== Taiwan Fern Guides (Vol.1 & Vol.2) Summary ===")
    for k, v in tf["stats"].items():
        print(f"  {k:20s}: {v}")
    print(f"  Gzipped tw_ferns    : {len(gz_tf)/1024:.1f} KB")
    print(f"  Gzipped drawings    : {len(gz_td)/1024:.1f} KB")
    print(f"  Botany chapters     : {len(tb['chapters'])} ({sum(len(c['sections']) for c in tb['chapters'])} sections)")
    # Spot check 3 parsed species
    for sid, card in list(tf["speciesOverlay"].items())[:3]:
        print(f"  Sample matched [{sid}]: {card['zhTW']} | {card['sci']} | Vol.{card['vol']} p.{card['page']} | eco={card['eco']} | feat={card['features'][:60]}...")
