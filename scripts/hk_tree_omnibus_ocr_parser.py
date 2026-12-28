#!/usr/bin/env python3
"""
香港市政局《香港樹木彙編》（杜羅華 S. L. Thrower 著，Urban Council Hong Kong Trees Omnibus）
Left/Right Spread-Splitting 4-Worker Local Windows WinRT OCR & Bark-Focused Parser
==================================================================================
Reads `Reference/香港樹木彙編.pdf` (220 landscape double-page spreads ≈ 440 book pp.)
strictly read-only, splits each spread into Left and Right half-pages in RAM,
runs 4-worker parallel WinRT `zh-Hant-HK` + `en-US` OCR, and permanently caches all
half-pages in gitignored `Reference/.hktree_omnibus_ocr_cache.json`.

Extracts:
  1. ~340 Hong Kong tree species accounts (Acacia -> Zanthoxylum):
     - Dedicated verbatim `bark` field (樹皮顏色、質地、裂紋、剝落、皮孔、皮刺、氣味)
     - Structured full paragraphs (habit, leaf, flower, fruit, HK distribution/history)
     - Native vs cultivated (`*` prefix in book), family Zh, book page number
  2. Bark Identification Guide essay (PDF pp. 5–6) & Chinese Tree/Bark Glossary (PDF pp. 26–30)
     -> packaged as a Botany Course bonus unit (`part_hk_bark_guide`).
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "香港樹木彙編.pdf"
CACHE_PATH = REF_DIR / ".hktree_omnibus_ocr_cache.json"

# Spread ranges to OCR:
#   pp. 5-6   : Bark introduction essay (軟木質皮層與樹皮辨識原理)
#   pp. 26-30 : Chinese tree & bark morphology glossary (中文樹木與樹皮形態術語詞表)
#   pp. 31-214: All ~340-360 HK Tree species pages (A -> Z, 2 species per spread!)
OCR_RANGES = [(5, 6), (26, 30), (31, 214)]

PS_SPREAD_WORKER = r"""
param(
    [string]$PdfPath,
    [int]$StartPage,
    [int]$EndPage,
    [int]$RenderWidth = 2800,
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
        $minX = 999999; $minY = 999999
        foreach ($w in $ln.Words) {
            if ($w.BoundingRect.X -lt $minX) { $minX = $w.BoundingRect.X }
            if ($w.BoundingRect.Y -lt $minY) { $minY = $w.BoundingRect.Y }
        }
        [void]$out.Add(@($ln.Text, [int]$minX, [int]$minY))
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
$engZh = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hant-HK'))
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
    $yTop = [int]($H * 0.02)
    $cropH = [int]($H * 0.95)
    $halfW = [int]($W * 0.48)

    # Left half (x=0.03..0.51) and Right half (x=0.50..0.98)
    $rectL = New-Object System.Drawing.Rectangle ([int]($W * 0.03)), $yTop, $halfW, $cropH
    $rectR = New-Object System.Drawing.Rectangle ([int]($W * 0.50)), $yTop, ([Math]::Min($halfW, $W - [int]($W * 0.50))), $cropH

    $bmpL = $full.Clone($rectL, $full.PixelFormat)
    $sbL = BmpToSoftBmp $bmpL
    $zhL = LinesFromOcr (Await ($engZh.RecognizeAsync($sbL)) ([Windows.Media.Ocr.OcrResult]))
    $enL = LinesFromOcr (Await ($engEn.RecognizeAsync($sbL)) ([Windows.Media.Ocr.OcrResult]))
    $sbL.Dispose(); $bmpL.Dispose()

    $bmpR = $full.Clone($rectR, $full.PixelFormat)
    $sbR = BmpToSoftBmp $bmpR
    $zhR = LinesFromOcr (Await ($engZh.RecognizeAsync($sbR)) ([Windows.Media.Ocr.OcrResult]))
    $enR = LinesFromOcr (Await ($engEn.RecognizeAsync($sbR)) ([Windows.Media.Ocr.OcrResult]))
    $sbR.Dispose(); $bmpR.Dispose()

    $full.Dispose()
    $stream.Dispose()
    $page.Dispose()

    $result[[string]$p] = @{
        w = $halfW
        h = $cropH
        L = @{ zh = $zhL; en = $enL }
        R = @{ zh = $zhR; en = $enR }
    }
}
$json = $result | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
"""


def _ensure_ocr_cache(pdf_path: Path, workers: int = 4) -> dict[str, Any]:
    cache: dict[str, Any] = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    needed: list[int] = []
    for s, e in OCR_RANGES:
        for p in range(s, e + 1):
            if str(p) not in cache:
                needed.append(p)

    if not needed:
        return cache

    t0 = time.time()
    print(f"  [HKTreeOmnibus] Running {workers}-worker spread-splitting WinRT OCR on {len(needed)} spreads...")

    chunks: list[tuple[int, int]] = []
    chunk_size = 12
    cur_s = cur_e = needed[0]
    for p in needed[1:]:
        if p == cur_e + 1 and (cur_e - cur_s + 1) < chunk_size:
            cur_e = p
        else:
            chunks.append((cur_s, cur_e))
            cur_s = cur_e = p
    chunks.append((cur_s, cur_e))

    with tempfile.TemporaryDirectory() as td:
        ps1 = Path(td) / "omnibus_worker.ps1"
        ps1.write_text(PS_SPREAD_WORKER, encoding="utf-8")

        def _run_chunk(idx: int, s: int, e: int) -> dict[str, Any]:
            out_j = Path(td) / f"c_{idx}.json"
            cmd = [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(ps1),
                "-PdfPath", str(pdf_path.resolve()),
                "-StartPage", str(s),
                "-EndPage", str(e),
                "-RenderWidth", "2800",
                "-OutJsonPath", str(out_j),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if res.returncode != 0:
                raise RuntimeError(f"Omnibus OCR chunk {s}-{e} failed: {res.stderr[:300]}")
            return json.loads(out_j.read_text(encoding="utf-8"))

        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_run_chunk, i, s, e): (s, e) for i, (s, e) in enumerate(chunks)}
            for fut in concurrent.futures.as_completed(futs):
                s, e = futs[fut]
                part = fut.result()
                for k, v in part.items():
                    cache[str(k)] = v
                done += (e - s + 1)
                if done % 36 < chunk_size or done == len(needed):
                    print(f"    [HKTreeOmnibus] OCR progress: {done}/{len(needed)} spreads ({time.time()-t0:.1f}s)")
                    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"  [HKTreeOmnibus] OCR complete & cached ({len(cache)} spreads) in {time.time()-t0:.1f}s!")
    return cache


def _norm_ocr_lines(raw: Any) -> list[tuple[float, float, str]]:
    if not isinstance(raw, list):
        return []
    if len(raw) == 3 and isinstance(raw[0], str):
        raw = [raw]
    out: list[tuple[float, float, str]] = []
    for item in raw:
        if isinstance(item, list) and len(item) >= 3:
            txt = str(item[0]).strip()
            if txt:
                out.append((float(item[1]), float(item[2]), txt))
    return out


def _clean_zh(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\uf000-\uf8ff\ufffd]", "", s)
    # Remove WinRT spaces between CJK characters & both fullwidth/ASCII punctuation
    s = re.sub(r"(?<=[\u4e00-\u9fff，。、；：！？（）()「」『』《》—·,])\s+(?=[\u4e00-\u9fff，。、；：！？（）()「」『』《》—·,\d])", "", s)
    s = re.sub(r"(?<=\d)\s+(?=[\u4e00-\u9fff厘毫公分米])", "", s)
    s = s.replace("樹榦", "樹幹").replace("主榦", "主幹").replace(" , ", "，").replace(" . ", "。")
    s = re.sub(r"(?<=[\u4e00-\u9fff]),(?=[\u4e00-\u9fff])", "，", s)
    s = re.sub(r"(\d)\s*·\s*(\d)", r"\1.\2", s)
    s = re.sub(r"(\d)\s*一\s*(\d)", r"\1-\2", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _group_lines_to_paras(lines: list[tuple[float, float, str]], crop_h: float) -> list[str]:
    if not lines:
        return []
    line_bin = max(16.0, crop_h * 0.008)
    y_merge = max(24.0, crop_h * 0.011)
    ordered = sorted(lines, key=lambda t: (round(t[1] / line_bin), t[0]))
    merged: list[tuple[float, float, str]] = []
    for x, y, txt in ordered:
        if merged and abs(merged[-1][1] - y) <= y_merge:
            px, py, ptxt = merged[-1]
            merged[-1] = (px, py, (ptxt + " " + txt).strip())
        else:
            merged.append((x, y, txt))

    # Median line height (scaled to crop_h, e.g. crop_h=3760 -> med_dy~75px)
    min_dy = crop_h * 0.010
    max_dy = crop_h * 0.045
    dys = [merged[i][1] - merged[i - 1][1] for i in range(1, len(merged)) if min_dy <= merged[i][1] - merged[i - 1][1] <= max_dy]
    med_dy = sorted(dys)[len(dys) // 2] if dys else (crop_h * 0.022)
    xs = [x for x, _, txt in merged if len(txt) >= 12]
    left_x = sorted(xs)[max(0, int(len(xs) * 0.2))] if xs else merged[0][0]
    indent_thresh = max(45.0, crop_h * 0.018)

    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if not buf:
            return
        t = _clean_zh("".join(buf))
        if t:
            paras.append(t)
        buf.clear()

    prev_y = None
    for x, y, txt in merged:
        # Skip bottom page number (`118`, `119`)
        if y > crop_h * 0.91 and re.fullmatch(r"\d{1,3}", txt.strip()):
            continue
        if prev_y is not None:
            dy = y - prev_y
            if dy > med_dy * 1.48 or ((x - left_x) > indent_thresh and len(txt) >= 6):
                flush()
        buf.append(txt)
        prev_y = y
    flush()
    return paras


_BARK_SENT_RE = re.compile(
    r"(樹皮|外皮|內皮|皮層|皮孔|皮刺|剝落|剝脫|龜裂|縱裂|鱗片狀剝|片狀剝|條狀剝|平滑.*樹幹|光滑.*樹幹|樹幹.*光滑|樹幹.*粗糙|樹幹.*灰|樹幹.*褐|樹幹.*裂|樹幹.*刺|樹幹.*乳汁|樹幹.*氣根|板根|支柱根)"
)
_BARK_CORE_RE = re.compile(r"(樹皮|外皮|皮層|皮孔|剝落|剝脫|龜裂|縱裂|板根)")


def extract_bark_verbatim(paras: list[str]) -> str:
    """Extract ONLY exact verbatim bark/trunk sentences from the book paragraphs (zero fabrication)."""
    primary: list[str] = []
    secondary: list[str] = []
    for p in paras:
        # Split by Chinese sentence punctuation while keeping punctuation
        sents = re.split(r"(?<=[。！？；])", p)
        for s in sents:
            sc = s.strip()
            if len(sc) < 5:
                continue
            if _BARK_CORE_RE.search(sc):
                if sc not in primary:
                    primary.append(sc)
            elif _BARK_SENT_RE.search(sc):
                if sc not in secondary:
                    secondary.append(sc)
    hits = primary if primary else secondary
    return "".join(hits).strip()


def _norm_bi(sci: str) -> str:
    s = (sci or "").lower().replace("-", "").replace("ii", "i")
    parts = re.findall(r"[a-z]+", s)
    return f"{parts[0]} {parts[1]}" if len(parts) >= 2 else ""


def _norm_bi_loose(sci: str) -> str:
    b = _norm_bi(sci)
    return re.sub(r"([a-z])\1+", r"\1", b) if b else ""


def _parse_half_species(half: dict[str, Any], crop_h: float, book_p: int) -> dict[str, Any] | None:
    zh_lines = _norm_ocr_lines(half.get("zh"))
    en_lines = _norm_ocr_lines(half.get("en"))
    if len(zh_lines) < 3:
        return None

    # Merge same-line title fragments first (e.g. ['台 灣 相', y=1318] + ['( 含 羞 草 科 )', y=1336])
    y_merge = max(24.0, crop_h * 0.011)
    zh_sorted_raw = sorted(zh_lines, key=lambda t: (round(t[1] / max(16.0, crop_h * 0.008)), t[0]))
    zh_ordered: list[tuple[float, float, str]] = []
    for x, y, txt in zh_sorted_raw:
        if zh_ordered and abs(zh_ordered[-1][1] - y) <= y_merge:
            px, py, ptxt = zh_ordered[-1]
            zh_ordered[-1] = (px, py, (ptxt + " " + txt).strip())
        else:
            zh_ordered.append((x, y, txt))

    title_idx = -1
    zh_name = ""
    fam_zh = ""
    title_y = 0.0
    for i, (x, y, txt) in enumerate(zh_ordered):
        c = _clean_zh(txt)
        m = re.match(r"^([\u4e00-\u9fff·、（）()\s]{1,22}?)\s*[（(]([\u4e00-\u9fff]{1,10}[科枓])[）)]?", c)
        if m and y < crop_h * 0.72:
            zh_name = m.group(1).strip(" （()）")
            fam_zh = m.group(2).replace("枓", "科").strip()
            title_y = y
            title_idx = i
            break

    if title_idx < 0:
        return None

    # Find Latin scientific name line from en_lines closest below title_y (within +120px)
    sci_raw = ""
    is_exotic = False
    sci_y = title_y
    best_dist = 9999.0
    for x, y, txt in en_lines:
        if (title_y - 10) <= y <= (title_y + max(110, crop_h * 0.085)):
            cleaned_en = txt.strip()
            m_lat = re.search(r"(\*?\s*[A-Z][a-zA-Z]{2,22}\s+[a-z][a-z\-]{2,24}(?:\s+(?:var\.|subsp\.|ssp\.)\s+[a-z\-]+)?(?:\s+[A-Za-z.&()'\- ]{1,30})?)", cleaned_en)
            if m_lat:
                d = abs(y - title_y)
                if d < best_dist:
                    best_dist = d
                    sci_raw = m_lat.group(1).strip()
                    sci_y = y
    if not sci_raw:
        # Fallback to zh_ordered line immediately below title_idx
        for x, y, txt in zh_ordered[title_idx + 1: title_idx + 4]:
            if y <= title_y + max(110, crop_h * 0.085):
                m_lat = re.search(r"(\*?\s*[A-Z][a-zA-Z]{2,22}\s+[a-z][a-z\-]{2,24}.*)", txt.strip())
                if m_lat:
                    sci_raw = m_lat.group(1).strip()
                    sci_y = y
                    break

    if not sci_raw:
        return None

    if sci_raw.startswith("*"):
        is_exotic = True
        sci_raw = sci_raw.lstrip("* ").strip()

    # Clean common OCR confusions in Latin genus/epithet (`GIyptostrobus` -> `Glyptostrobus`, `CameIIia` -> `Camellia`)
    sci_raw = re.sub(r"(?<=[A-Za-z])I(?=[a-z])", "l", sci_raw)
    sci_raw = re.sub(r"(?<=[a-z])1(?=[a-z])", "l", sci_raw)
    sci_raw = re.sub(r"\s{2,}", " ", sci_raw).strip(" .,")
    bi_m = re.match(r"^([A-Z][a-z]{2,22})\s+([a-z][a-z\-]{2,24})", sci_raw)
    if not bi_m:
        return None
    sci_short = f"{bi_m.group(1)} {bi_m.group(2)}"

    # Body lines: strictly below sci_y + y_gap (excludes any photo-overlay noise above!)
    body_lines = [(x, y, txt) for x, y, txt in zh_lines if y > sci_y + max(25.0, crop_h * 0.012)]
    paras = _group_lines_to_paras(body_lines, crop_h)
    # Remove trailing "整株樹插圖在第XX頁。" pure cross-reference lines
    paras = [p for p in paras if not re.fullmatch(r"整株樹插圖在第\d+頁[。.]?", p)]
    if not paras:
        return None

    bark_txt = extract_bark_verbatim(paras)
    return {
        "zh": zh_name,
        "famZh": fam_zh,
        "sci": sci_raw,
        "sciShort": sci_short,
        "exotic": is_exotic,
        "p": book_p,
        "bark": bark_txt,
        "paras": paras,
    }


def _extract_bark_intro_and_glossary(cache: dict[str, Any]) -> dict[str, Any]:
    """Extract the Bark Identification Guide (PDF pp. 5-6) & Chinese Tree Glossary (PDF pp. 26-30)."""
    # 1. Bark Guide Essay (PDF pp. 5-6)
    bark_paras: list[str] = []
    for pno in (5, 6):
        sp = cache.get(str(pno))
        if not sp:
            continue
        ch = float(sp.get("h") or 1600)
        for side in ("L", "R"):
            lines = _norm_ocr_lines(sp.get(side, {}).get("zh"))
            # Skip pages with < 5 CJK chars (photo/blank pages)
            joined_all = "".join(t[2] for t in lines)
            if len(re.findall(r"[\u4e00-\u9fff]", joined_all)) < 30:
                continue
            ps = _group_lines_to_paras(lines, ch)
            bark_paras.extend(ps)

    # 2. Chinese Tree & Bark Morphology Glossary (PDF pp. 26-30)
    gloss_paras: list[str] = []
    for pno in range(26, 31):
        sp = cache.get(str(pno))
        if not sp:
            continue
        ch = float(sp.get("h") or 1600)
        for side in ("L", "R"):
            lines = _norm_ocr_lines(sp.get(side, {}).get("zh"))
            if len(re.findall(r"[\u4e00-\u9fff]", "".join(t[2] for t in lines))) < 25:
                continue
            # Pair left term column vs right definition column cleanly by y
            ordered = sorted(lines, key=lambda t: (round(t[1] / 14.0), t[0]))
            merged = []
            for x, y, txt in ordered:
                if y > ch * 0.91 and re.fullmatch(r"\d{1,3}", txt.strip()):
                    continue
                if merged and abs(merged[-1][1] - y) <= 18:
                    merged[-1] = (merged[-1][0], merged[-1][1], merged[-1][2] + " " + txt)
                else:
                    merged.append((x, y, txt))
            for _, _, t in merged:
                ct = _clean_zh(t)
                if len(ct) >= 4:
                    gloss_paras.append(ct)

    sections = []
    if bark_paras:
        bark_body = "\n\n".join(bark_paras)
        sections.append({
            "id": "hktree_bark_guide",
            "t": "🪵 樹皮辨識原理與野外觀察要點（軟木質皮層、剝落類型與樹幹特徵）",
            "p": 3,
            "wc": len(bark_body),
            "min": max(2, round(len(bark_body) / 350)),
            "d": bark_body,
        })
    if gloss_paras:
        gloss_body = "\n".join(gloss_paras)
        sections.append({
            "id": "hktree_zh_glossary",
            "t": "📖 香港樹木與樹皮中文形態術語詞表（眼印、環狀隆紋、托葉、核果等）",
            "p": 50,
            "wc": len(gloss_body),
            "min": max(3, round(len(gloss_body) / 400)),
            "d": gloss_body,
        })

    return {
        "id": "part_hk_bark_guide",
        "t": "香港樹木彙編 · 🪵 樹皮辨識專題與中文樹木術語（市政局 · 杜羅華）",
        "src": "香港市政局《香港樹木彙編》（杜羅華 S. L. Thrower 著）",
        "chapters": [
            {
                "id": "ch_hk_bark_guide",
                "num": 0,
                "t": "野外看樹皮認樹實戰導論與中文形態詞表",
                "p": 3,
                "sections": sections,
            }
        ],
    }


def parse_hk_tree_omnibus(
    families: list[dict[str, Any]],
    genera: list[dict[str, Any]],
    species: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    cache = _ensure_ocr_cache(pdf_path, workers=4)

    # Build HK target lookups
    fam_by_zh: dict[str, str] = {}
    for f in families:
        for zf in (f.get("zhHK"), f.get("zhSZ")):
            if zf:
                fam_by_zh[zf.strip()] = f["id"]

    gen_by_low: dict[str, tuple[str, str]] = {}
    for g in genera:
        sci = (g.get("sci") or "").strip().lower()
        if sci:
            gen_by_low[sci] = (g["id"], g.get("familyId") or g.get("fid") or "")

    sp_by_bi: dict[str, str] = {}
    sp_by_bi_loose: dict[str, str] = {}
    sp_by_zh: dict[str, str] = {}
    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        sid = s["id"]
        sc = s.get("sciShort") or s.get("sci") or ""
        bi = _norm_bi(sc)
        if bi:
            sp_by_bi.setdefault(bi, sid)
            sp_by_bi_loose.setdefault(_norm_bi_loose(sc), sid)
        for zfield in (s.get("zhHK"), s.get("zhSZ")):
            if zfield:
                for tok in re.split(r"[、,，/（）()]+", zfield):
                    tk = tok.strip()
                    if len(tk) >= 2:
                        sp_by_zh.setdefault(tk, sid)
    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        sid = s["id"]
        for syn in (s.get("synonyms") or s.get("syns") or []):
            bi = _norm_bi(str(syn))
            if bi:
                sp_by_bi.setdefault(bi, sid)
                sp_by_bi_loose.setdefault(_norm_bi_loose(str(syn)), sid)

    # Parse all species half-pages (PDF spreads 31..214)
    raw_entries: list[dict[str, Any]] = []
    for pno in range(31, 215):
        sp = cache.get(str(pno))
        if not sp:
            continue
        ch = float(sp.get("h") or 1600)
        for side_i, side in enumerate(("L", "R")):
            book_p = (pno - 1) * 2 + side_i
            rec = _parse_half_species(sp.get(side, {}), ch, book_p)
            if rec:
                raw_entries.append(rec)

    matched_overlay: dict[str, dict[str, Any]] = {}
    new_sp_index: list[dict[str, Any]] = []
    new_sp_detail: dict[str, dict[str, Any]] = {}
    bark_count = 0

    for rec in raw_entries:
        sid = (
            sp_by_bi.get(_norm_bi(rec["sciShort"]))
            or sp_by_bi_loose.get(_norm_bi_loose(rec["sciShort"]))
            or sp_by_zh.get(rec["zh"])
        )
        if rec["bark"]:
            bark_count += 1
        omni_obj = {
            "zh": rec["zh"],
            "famZh": rec["famZh"],
            "sci": rec["sci"],
            "p": rec["p"],
            "exotic": 1 if rec["exotic"] else 0,
            "bark": rec["bark"],
            "paras": rec["paras"],
        }

        if sid:
            if sid not in matched_overlay:
                matched_overlay[sid] = omni_obj
        else:
            # Build encrypted detail entry for unlisted HK cultivated/native tree species (so zero trees missed!)
            slug = re.sub(r"[^a-z0-9]+", "_", rec["sciShort"].lower()).strip("_")
            nsid = f"S_OMNI_{slug}"
            if nsid in new_sp_detail:
                continue
            g_low = rec["sciShort"].split()[0].lower()
            gid, fid = gen_by_low.get(g_low, ("", ""))
            if not fid and rec["famZh"]:
                fid = fam_by_zh.get(rec["famZh"], "")
            new_sp_index.append({
                "id": nsid,
                "hk": 1,
                "fid": fid,
                "gid": gid,
                "sci": rec["sci"],
                "sShort": rec["sciShort"],
                "zhHK": rec["zh"],
                "zhSZ": "",
                "en": "",
                "pt": "喬木",
                "nat": "栽培" if rec["exotic"] else "原生",
                "fern": 0,
                "img": 0,
                "cap96": 0,
                "cap586": 0,
                "src": "hkomni",
                "fl": [],
                "fr": [],
                "tr": ["habit_tree"],
                "io": {},
                "c": -1,
            })
            new_sp_detail[nsid] = {
                "id": nsid,
                "isHK": True,
                "familyId": fid,
                "genusId": gid,
                "sci": rec["sci"],
                "sciShort": rec["sciShort"],
                "zhHK": rec["zh"],
                "zhSZ": "",
                "en": "",
                "plantType": "喬木",
                "isFern": False,
                "native": "栽培" if rec["exotic"] else "原生",
                "src": "hkomni",
                "fohk": None,
                "fosz": None,
                "synonyms": [],
                "traits": ["habit_tree"],
                "traitSnippets": {},
                "indOrgans": {},
                "quickId": {"growthForm": ["Tree 喬木"]},
                "hkOmnibus": omni_obj,
            }
            matched_overlay[nsid] = omni_obj

    bark_intro_part = _extract_bark_intro_and_glossary(cache)

    elapsed = time.time() - t0
    stats = {
        "totalTrees": len(raw_entries),
        "matchedExisting": len(matched_overlay) - len(new_sp_index),
        "newSpecies": len(new_sp_index),
        "withBarkDesc": bark_count,
        "introSections": len(bark_intro_part["chapters"][0]["sections"]),
        "parseSeconds": round(elapsed, 2),
    }
    print(
        f"[hk_tree_omnibus_ocr_parser] Parsed HK Tree Omnibus in {elapsed:.2f}s: "
        f"{stats['totalTrees']} trees ({stats['matchedExisting']} matched + {stats['newSpecies']} new), "
        f"Bark desc={stats['withBarkDesc']}/{stats['totalTrees']}, Intro={stats['introSections']} secs"
    )
    return {
        "source": "香港市政局《香港樹木彙編》（杜羅華 S. L. Thrower 著）",
        "stats": stats,
        "speciesOverlay": matched_overlay,
        "newSpeciesIndex": new_sp_index,
        "newSpeciesDetail": new_sp_detail,
        "introPart": bark_intro_part,
    }


if __name__ == "__main__":
    data_dir = ROOT_DIR / "app" / "data"
    fams = list(json.loads((data_dir / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((data_dir / "genera.json").read_text(encoding="utf-8")).values())
    sps = []
    for p in sorted((data_dir / "species_chunks").glob("sp_*.json")):
        sps.extend(json.loads(p.read_text(encoding="utf-8")).values())
    res = parse_hk_tree_omnibus(fams, gens, sps)
    for sid, rec in list(res["speciesOverlay"].items())[:5]:
        print("Sample Omnibus:", sid, rec["zh"], rec["sci"], "p.", rec["p"], "| BARK:", rec["bark"][:90])
