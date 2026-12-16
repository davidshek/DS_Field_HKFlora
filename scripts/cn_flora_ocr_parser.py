#!/usr/bin/env python3
"""
Three Chinese Vascular Plant Authorities — 4-Worker Parallel Local OCR & Structured Parser
==========================================================================================
Read-only inputs in Reference/:
  1. 中国维管植物生命之树.pdf   (1,041 pages) -> Reference/.cn_ocr_tree.json
  2. 中国维管植物科属词典.pdf   (703 pages)   -> Reference/.cn_ocr_dict.json
  3. 中国维管植物科属志.pdf     (2,475 pages) -> Reference/.cn_ocr_flora.json

Uses Windows built-in WinRT (`Windows.Data.Pdf.PdfDocument` + `Windows.Media.Ocr.OcrEngine`
with `zh-Hant-HK` + `en-US` in-memory streams across 4 parallel workers) — zero external deps!
Once cached on disk in `.gitignore`'d Reference/.cn_ocr_*.json, parsing takes ~2 seconds.
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "Reference"

BOOKS = [
    {
        "key": "tree",
        "title": "中國維管植物生命之樹",
        "file": "中国维管植物生命之树.pdf",
        "cache": ".cn_ocr_tree.json",
        "scale": 1.15,
    },
    {
        "key": "dict",
        "title": "中國維管植物科屬詞典",
        "file": "中国维管植物科属词典.pdf",
        "cache": ".cn_ocr_dict.json",
        "scale": 1.5,
    },
    {
        "key": "flora",
        "title": "中國維管植物科屬誌",
        "file": "中国维管植物科属志.pdf",
        "cache": ".cn_ocr_flora.json",
        "scale": 1.15,
    },
]

PS_WORKER_SCRIPT = r"""
param(
    [Parameter(Mandatory=$true)][string]$PdfPath,
    [Parameter(Mandatory=$true)][int]$StartPage,
    [Parameter(Mandatory=$true)][int]$EndPage,
    [Parameter(Mandatory=$true)][double]$Scale,
    [Parameter(Mandatory=$true)][string]$OutJsonPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
function AwaitAction($WinRtTask) {
    $netTask = $asTaskAction.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
}

[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfPageRenderOptions, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime] | Out-Null

$sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($PdfPath)) ([Windows.Storage.StorageFile])
$doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($sf)) ([Windows.Data.Pdf.PdfDocument])
$engZh = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hant-HK'))
$engEn = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))

function Extract-Lines($ocrRes) {
    $arr = New-Object System.Collections.ArrayList
    foreach ($ln in $ocrRes.Lines) {
        $words = @($ln.Words)
        if ($words.Count -eq 0) { continue }
        $r0 = $words[0].BoundingRect
        $rN = $words[$words.Count - 1].BoundingRect
        [void]$arr.Add(@(
            $ln.Text,
            [int][math]::Round($r0.X),
            [int][math]::Round($r0.Y),
            [int][math]::Round(($rN.X + $rN.Width) - $r0.X),
            [int][math]::Round($r0.Height)
        ))
    }
    return ,$arr
}

$maxIdx = [int]$doc.PageCount - 1
$eIdx = [math]::Min($EndPage, $maxIdx)
$outMap = @{}

for ($p = $StartPage; $p -le $eIdx; $p++) {
    $page = $doc.GetPage([uint32]$p)
    $w = [uint32][math]::Min(2400, [math]::Max(900, [math]::Round($page.Size.Width * $Scale)))
    $opts = [Windows.Data.Pdf.PdfPageRenderOptions]::new()
    $opts.DestinationWidth = $w
    $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    try {
        AwaitAction ($page.RenderToStreamAsync($stream, $opts))
        $stream.Seek(0)
        $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $resZh = Await ($engZh.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $resEn = Await ($engEn.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $outMap[[string]($p + 1)] = @{
            w = [int]$bmp.PixelWidth
            h = [int]$bmp.PixelHeight
            zh = (Extract-Lines $resZh)
            en = (Extract-Lines $resEn)
        }
        $bmp.Dispose()
    } catch {
        $outMap[[string]($p + 1)] = @{ w = 0; h = 0; zh = @(); en = @(); err = $_.Exception.Message }
    } finally {
        $stream.Dispose()
        $page.Dispose()
    }
}

$json = $outMap | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
"""

PS_PAGECOUNT_SCRIPT = r"""
param([Parameter(Mandatory=$true)][string]$PdfPath)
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
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
$sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($PdfPath)) ([Windows.Storage.StorageFile])
$doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($sf)) ([Windows.Data.Pdf.PdfDocument])
Write-Output $doc.PageCount
"""


def _get_pdf_page_count(pdf_path: Path, ps_dir: Path) -> int:
    ps = ps_dir / "pagecount.ps1"
    if not ps.exists():
        ps.write_text(PS_PAGECOUNT_SCRIPT, encoding="utf-8")
    out = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-PdfPath", str(pdf_path)],
        text=True,
        encoding="utf-8",
    ).strip()
    return int(out.splitlines()[-1].strip())


def _normalize_lines(raw_lines: Any) -> list[list[Any]]:
    if not raw_lines:
        return []
    # PowerShell ConvertTo-Json collapses 1-element nested array to flat [text, x, y, w, h]
    if isinstance(raw_lines, list) and len(raw_lines) == 5 and isinstance(raw_lines[0], str):
        return [raw_lines]
    if isinstance(raw_lines, list):
        return [ln for ln in raw_lines if isinstance(ln, list) and len(ln) >= 5 and isinstance(ln[0], str)]
    return []


def build_or_load_book_ocr(book: dict[str, Any], ref_dir: Path = REF_DIR, workers: int = 4, chunk_size: int = 80) -> dict[str, Any]:
    pdf_path = ref_dir / book["file"]
    cache_path = ref_dir / book["cache"]
    if not pdf_path.exists():
        return {"pages": {}, "totalPages": 0}

    st = pdf_path.stat()
    sig = f"{st.st_size}:{int(st.st_mtime)}:{book['scale']}"

    if cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("sig") == sig and len(cached.get("pages", {})) >= cached.get("totalPages", 1) - 2:
                return cached
        except Exception:
            pass

    tmp_dir = Path(tempfile.mkdtemp(prefix=f"cn_ocr_{book['key']}_"))
    try:
        total_pages = _get_pdf_page_count(pdf_path, tmp_dir)
        ps_worker = tmp_dir / "worker.ps1"
        ps_worker.write_text(PS_WORKER_SCRIPT, encoding="utf-8")

        # Load partial progress if resumable cache exists
        pages_acc: dict[str, Any] = {}
        if cache_path.exists():
            try:
                prev = json.loads(cache_path.read_text(encoding="utf-8"))
                if prev.get("sig") == sig and isinstance(prev.get("pages"), dict):
                    pages_acc = prev["pages"]
            except Exception:
                pass

        # Build missing page chunks
        missing_chunks: list[tuple[int, int]] = []
        for s in range(0, total_pages, chunk_size):
            e = min(total_pages - 1, s + chunk_size - 1)
            if any(str(p + 1) not in pages_acc for p in range(s, e + 1)):
                missing_chunks.append((s, e))

        if missing_chunks:
            t0 = time.time()
            print(
                f"  [CN-OCR:{book['key']}] {book['file']} ({total_pages} pp, scale={book['scale']}x) — "
                f"{len(missing_chunks)} chunks across {workers} parallel workers...",
                flush=True,
            )

            def _run_chunk(idx_c: int, s: int, e: int) -> dict[str, Any]:
                out_json = tmp_dir / f"chunk_{idx_c:04d}.json"
                subprocess.run(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-ExecutionPolicy", "Bypass",
                        "-File", str(ps_worker),
                        "-PdfPath", str(pdf_path),
                        "-StartPage", str(s),
                        "-EndPage", str(e),
                        "-Scale", str(book["scale"]),
                        "-OutJsonPath", str(out_json),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                return json.loads(out_json.read_text(encoding="utf-8"))

            done_chunks = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(_run_chunk, i, s, e): (s, e) for i, (s, e) in enumerate(missing_chunks)}
                for fut in concurrent.futures.as_completed(futs):
                    chunk_data = fut.result()
                    for k, v in chunk_data.items():
                        pages_acc[k] = {
                            "w": v.get("w", 0),
                            "h": v.get("h", 0),
                            "zh": _normalize_lines(v.get("zh")),
                            "en": _normalize_lines(v.get("en")),
                        }
                    done_chunks += 1
                    # Checkpoint to disk every 4 chunks so work is never lost!
                    if done_chunks % 4 == 0 or done_chunks == len(missing_chunks):
                        cache_obj = {
                            "key": book["key"],
                            "file": book["file"],
                            "sig": sig,
                            "totalPages": total_pages,
                            "pages": pages_acc,
                        }
                        cache_path.write_text(json.dumps(cache_obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                        print(
                            f"    [{book['key']}] {len(pages_acc)}/{total_pages} pages cached ({time.time() - t0:.1f}s)",
                            flush=True,
                        )

        return {
            "key": book["key"],
            "file": book["file"],
            "sig": sig,
            "totalPages": total_pages,
            "pages": pages_acc,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def ensure_all_ocr_caches(ref_dir: Path = REF_DIR, workers: int = 4) -> dict[str, dict[str, Any]]:
    out = {}
    for b in BOOKS:
        out[b["key"]] = build_or_load_book_ocr(b, ref_dir=ref_dir, workers=workers)
    return out


# ===========================================================================
# Structured Parsers for All 3 Books (runs in ~4s from .cn_ocr_*.json cache)
# ===========================================================================
CJK_CH = r"\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"
CJK_P = r"，。；：、（）「」『』《》？！—·～~"
_RE_SP_CJK = re.compile(rf"(?<=[{CJK_CH}{CJK_P}])\s+(?=[{CJK_CH}{CJK_P}])")

CN_OCR_FIXES = [
    ("染色亻本", "染色体"),
    ("腺亻本", "腺体"),
    ("叶绿亻本", "叶绿体"),
    ("线粒亻本", "线粒体"),
    ("配子亻本", "配子体"),
    ("孢子亻本", "孢子体"),
    ("植亻本", "植体"),
    ("种了", "种子"),
    ("叶了", "叶子"),
    ("归人", "归入"),
    ("引 人", "引入"),
    ("引人", "引入"),
    ("显 不", "显示"),
    ("显不", "显示"),
    ("吐互生", "叶互生"),
    ("吐对生", "叶对生"),
    ("吐轮生", "叶轮生"),
    ("吐片", "叶片"),
    ("吐柄", "叶柄"),
    ("吐脉", "叶脉"),
    ("吐缘", "叶缘"),
    ("百咅阝科", "百部科"),
    ("亻申长", "伸长"),
    ("楧走", "横走"),
    ("楧脉", "横脉"),
    ("彑生", "互生"),
    ("个缘", "全缘"),
    ("雌雄回株", "雌雄同株"),
    ("分技", "分枝"),
    ("朩", "木"),
    ("禃", "植"),
    ("丨", " "),
]


def _clean_cn(s: str) -> str:
    s = (s or "").strip()
    s = _RE_SP_CJK.sub("", s)
    s = _RE_SP_CJK.sub("", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*,\s*", "，", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*;\s*", "；", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*:\s*", "：", s)
    s = re.sub(rf"(?<=[{CJK_CH}\d])\s*\.\s*(?=[{CJK_CH}]|$)", "。", s)
    s = re.sub(r"\s{2,}", " ", s)
    for a, b in CN_OCR_FIXES:
        s = s.replace(a, b)
    # Remove stray OCR bracket citation junk like 卩一3亅 or 囝
    s = re.sub(r"[卩亅囝]", "", s)
    return s.strip()


def _match_en_at_y(en_lines: list[list[Any]], y: int, x_min: int, x_max: int, tol: int = 24) -> list[str]:
    hits = []
    for t, ex, ey, ew, eh in en_lines:
        if x_min <= ex < x_max and abs(ey - y) <= tol:
            hits.append((abs(ey - y), ex, t.strip()))
    hits.sort()
    return [h[2] for h in hits]


def _clean_latin_word(w: str) -> str:
    w = re.sub(r"[^A-Za-z\-]", "", (w or "").strip())
    if len(w) >= 3 and w[0].isupper() and w[1:].islower():
        return w
    return ""


# ---------------- Book 1: 中国维管植物生命之树 (1,041 pages) ----------------
def parse_tree_book(cache: dict[str, Any]) -> dict[str, Any]:
    pages = cache.get("pages", {})
    total = cache.get("totalPages", len(pages))

    families: dict[str, dict[str, Any]] = {}
    genera: dict[str, dict[str, Any]] = {}

    cur_fam_key = ""
    cur_fam_sci = ""
    cur_fam_zh = ""
    cur_mode = ""  # 'family' | 'genus'
    cur_gen_key = ""

    def flush_append(target_dict: dict, key: str, line: str):
        if not key or key not in target_dict or not line:
            return
        target_dict[key]["_lines"].append(line)

    # Body chapters (Ch.8 Lycophytes -> Ferns -> Gymnosperms -> Angiosperms) start at exact pdfPage 83!
    for pno in range(83, total + 1):
        pg = pages.get(str(pno))
        if not pg or not pg.get("w"):
            continue
        pw = pg["w"]
        ph = pg["h"]
        mid_x = pw * 0.49
        zh_all = [ln for ln in pg.get("zh", []) if 225 < ln[2] < ph - 80]
        en_all = [ln for ln in pg.get("en", []) if 225 < ln[2] < ph - 80]

        # Stop when reaching back index (学名索引 / 中文名索引 / 参考文献)
        top_txt = " ".join(_clean_cn(ln[0]) for ln in pg.get("zh", []) if ln[2] < 320)
        if pno > 880 and any(w in top_txt for w in ("学名索引", "中文名索引", "参考文献", "拉丁名索引")):
            break

        # Detect printed page number from header
        book_p = pno - 14
        for ln in pg.get("en", []):
            if ln[2] < 230:
                m_p = re.search(r"\b(\d{1,3})\b", ln[0])
                if m_p:
                    v = int(m_p.group(1))
                    if 1 <= v <= 1050:
                        book_p = v
                        break

        # Separate full-width items (Family headers & full-width family intro paragraphs) vs 2-column genus content!
        # Wait: a page may have a Family header halfway down (splitting upper 2-col genera of previous family from new family!).
        # So first locate any Family Header Y positions on this page!
        fam_hdrs: list[tuple[int, str, str]] = []  # (y, fam_sci, fam_zh)
        for et, ex, ey, ew, eh in en_all:
            if ex > pw * 0.65:
                continue
            m_f = re.search(r"\b([A-Z][a-z]{1,}aceae)\b", et)
            if not m_f:
                continue
            fsci = m_f.group(1)
            # Confirm nearby ZH line has `科` (and isn't just prose mentioning another family)
            z_near = [ln for ln in zh_all if abs(ln[2] - ey) <= 32 and ln[1] < pw * 0.55]
            z_join = " ".join(_clean_cn(z[0]) for z in z_near)
            if "科" in z_join and len(z_join) <= 45 and not any(w in z_join for w in ("归入", "相比", "置于", "属于", "作为", "分为", "单属科")):
                # Extract clean Chinese family name
                mfz = re.search(rf"([{CJK_CH}]{{1,6}}科)", z_join)
                fzh = mfz.group(1) if mfz else ""
                if not any(abs(ey - y0) <= 35 for y0, _, _ in fam_hdrs):
                    fam_hdrs.append((ey, fsci, fzh))
        fam_hdrs.sort()

        # Partition page vertically by family headers into horizontal bands:
        # [band_y_start .. band_y_end), processing left col then right col inside each band!
        bands: list[tuple[int, int, tuple[str, str] | None]] = []
        y_prev = 225
        for fy, fsci, fzh in fam_hdrs:
            if fy > y_prev + 25:
                bands.append((y_prev, fy - 12, None))
            bands.append((fy - 12, fy + 40, (fsci, fzh)))
            y_prev = fy + 40
        bands.append((y_prev, ph - 80, None))

        for y0, y1, f_start in bands:
            if f_start is not None:
                fsci, fzh = f_start
                fk = fsci.lower()
                cur_fam_key = fk
                cur_fam_sci = fsci
                cur_fam_zh = fzh
                cur_mode = "family"
                cur_gen_key = ""
                if fk not in families:
                    families[fk] = {"sci": fsci, "zh": fzh, "page": book_p, "_lines": []}
                elif fzh and not families[fk]["zh"]:
                    families[fk]["zh"] = fzh
                continue

            band_zh = [ln for ln in zh_all if y0 <= ln[2] < y1]
            band_en = [ln for ln in en_all if y0 <= ln[2] < y1]
            if not band_zh:
                continue

            # Identify full-width lines (width > 0.52 * pw) vs left/right column lines
            full_w = [ln for ln in band_zh if ln[3] > pw * 0.50 and ln[1] < pw * 0.25]
            col_zh = [ln for ln in band_zh if ln not in full_w]

            # Process full-width family intro lines first (always above the 2-col genera in this band!)
            for t, x, y, w, h in sorted(full_w, key=lambda z: z[2]):
                ct = _clean_cn(t)
                if cur_fam_key and len(ct) >= 6:
                    flush_append(families, cur_fam_key, ct)

            # Process Left Column then Right Column!
            for c_min, c_max in ((0, mid_x), (mid_x, pw)):
                c_lines = sorted([ln for ln in col_zh if c_min <= ln[1] < c_max], key=lambda z: z[2])
                for t, x, y, w, h in c_lines:
                    ct = _clean_cn(t)
                    if not ct or len(ct) < 2:
                        continue
                    # Check if this line is a numbered Genus heading (`1. Croomia Torr.` in EN at same col & y!)
                    en_hits = _match_en_at_y(band_en, y, int(c_min), int(c_max), tol=20)
                    gen_match = None
                    for eh_txt in en_hits:
                        mg = re.match(r"^(?:\d+\s*[\.·、]?\s*)?([A-Z][a-z]{2,})(?:\s+(?:[A-Z\(]|ex\s|et\s|&)|\s*$)", eh_txt)
                        if mg and not eh_txt.lower().endswith("aceae"):
                            # Must also have `属` in ZH line (prevents photo species captions like `Gossypium hirsutum L.`!)
                            if "属" in ct and len(ct) <= 36:
                                gen_match = _clean_latin_word(mg.group(1))
                                break
                    if gen_match:
                        gk = gen_match.lower()
                        mgz = re.search(rf"([{CJK_CH}]{{1,8}}属)", ct)
                        gzh = mgz.group(1) if mgz else ""
                        cur_mode = "genus"
                        cur_gen_key = gk
                        if gk not in genera:
                            genera[gk] = {
                                "sci": gen_match,
                                "zh": gzh,
                                "famSci": cur_fam_sci,
                                "page": book_p,
                                "_lines": [],
                            }
                        elif gzh and not genera[gk]["zh"]:
                            genera[gk]["zh"] = gzh
                        continue

                    # Skip photo species captions (`红姜花 Hedychium coccineum Sm.`)
                    is_caption = False
                    for eh_txt in en_hits:
                        if re.match(r"^[A-Z][a-z]{2,}\s+[a-z]{3,}", eh_txt) and len(ct) < 28:
                            is_caption = True
                            break
                    if is_caption:
                        continue

                    # Skip short non-Chinese noise
                    if len(re.findall(rf"[{CJK_CH}]", ct)) < 3:
                        continue

                    if cur_mode == "genus" and cur_gen_key:
                        flush_append(genera, cur_gen_key, ct)
                    elif cur_fam_key:
                        flush_append(families, cur_fam_key, ct)

    def finalize_map(raw_map: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        out = {}
        for k, v in raw_map.items():
            paras = []
            buf = ""
            for ln in v.pop("_lines", []):
                if buf and (buf.endswith(("。", "！", "？")) and (ln.startswith(("约", "中国", "全球", "多年生", "一年生", "乔木", "灌木", "草本")) or re.match(r"^\d+[\s~～\-]*\d*\s*种", ln))):
                    paras.append(buf)
                    buf = ln
                else:
                    buf = (buf + ln) if buf else ln
            if buf:
                paras.append(buf)
            desc = "\n".join(paras).strip()
            if len(desc) >= 18:
                v["desc"] = desc
                out[k] = v
        return out

    return {"families": finalize_map(families), "genera": finalize_map(genera)}


# ---------------- Book 2: 中国维管植物科属词典 (703 pages, A-Z 2-col hanging indent) ----------------
def parse_dict_book(cache: dict[str, Any]) -> dict[str, Any]:
    pages = cache.get("pages", {})
    total = cache.get("totalPages", len(pages))

    families: dict[str, dict[str, Any]] = {}
    genera: dict[str, dict[str, Any]] = {}

    cur_kind = ""  # 'family' | 'genus'
    cur_key = ""

    # Dictionary A-Z entries run strictly from pdfPage 17 (A) to pdfPage 586 (Z); >=587 is Appendix 1 checklist!
    for pno in range(17, min(total, 586) + 1):
        pg = pages.get(str(pno))
        if not pg or not pg.get("w"):
            continue
        pw = pg["w"]
        ph = pg["h"]
        mid_x = pw * 0.495

        # Stop at back index (中文名索引 / 附录)
        hdr_zh = " ".join(_clean_cn(ln[0]) for ln in pg.get("zh", []) if ln[2] < 240)
        if pno > 620 and any(w in hdr_zh for w in ("中文名索引", "科属索引", "附录")):
            break

        book_p = pno - 16
        for ln in pg.get("en", []):
            if ln[2] < 235:
                m_p = re.search(r"\b(\d{1,3})\b", ln[0])
                if m_p:
                    v = int(m_p.group(1))
                    if 1 <= v <= 700:
                        book_p = v
                        break

        zh_body = [ln for ln in pg.get("zh", []) if 235 < ln[2] < ph - 120]
        en_body = [ln for ln in pg.get("en", []) if 235 < ln[2] < ph - 120]

        # Left column then Right column!
        for c_min, c_max in ((0, mid_x), (mid_x, pw)):
            c_zh = sorted([ln for ln in zh_body if c_min <= ln[1] < c_max], key=lambda z: z[2])
            if not c_zh:
                continue
            # Estimate normal body left margin of this column (75th percentile of x)
            xs = sorted(ln[1] for ln in c_zh)
            body_x = xs[int(len(xs) * 0.65)]

            for t, x, y, w, h in c_zh:
                ct = _clean_cn(t)
                if not ct:
                    continue

                # Outdented line (hanging indent: x <= body_x - 16) -> candidate new A-Z Family or Genus entry!
                is_outdent = (x <= body_x - 16)
                if is_outdent:
                    en_hits = _match_en_at_y(en_body, y, int(c_min), int(c_max), tol=26)
                    head_en = en_hits[0] if en_hits else ""
                    # Also check ZH line itself in case Latin word was kept cleanly in ZH (like `Calophyllaceae`)
                    cand_str = head_en if re.match(r"^[A-Z][a-z]{2,}", head_en) else ct
                    m_hw = re.match(r"^([A-Z][a-z]{2,})\b", cand_str)
                    if m_hw:
                        hw = m_hw.group(1)
                        hw_low = hw.lower()
                        # Distinguish Family (*aceae) vs Genus
                        is_fam = hw_low.endswith("aceae") or (hw_low in ("gramineae", "compositae", "leguminosae", "cruciferae", "umbelliferae", "labiatae", "palmae", "guttiferae"))
                        if is_fam and ("科" in ct or "亚纲" in ct or "目" in ct):
                            mfz = re.search(rf"([{CJK_CH}]{{1,6}}科)", ct)
                            fzh = mfz.group(1) if mfz else ""
                            if any(bad in fzh for bad in ("分为", "单属", "归入", "植物")):
                                fzh = ""
                            cur_kind = "family"
                            cur_key = hw_low
                            # Strip noisy leading Latin from ZH text and prepend clean headword
                            body_after = re.sub(r"^[A-Za-z\.\s,，&'\"/勿心]+(?=[" + CJK_CH + r"])", "", ct)
                            families[hw_low] = {
                                "sci": hw,
                                "zh": fzh,
                                "page": book_p,
                                "_lines": [body_after or ct],
                            }
                            continue
                        elif not is_fam and ("属" in ct or re.search(r"[A-Z][a-z]+aceae", head_en + " " + ct)):
                            mgz = re.search(rf"([{CJK_CH}]{{1,8}}属)", ct)
                            gzh = mgz.group(1) if mgz else ""
                            mf_ref = re.search(r"\b([A-Z][a-z]{1,}aceae)\b", head_en + " " + ct)
                            f_ref = mf_ref.group(1) if mf_ref else ""
                            cur_kind = "genus"
                            cur_key = hw_low
                            body_after = re.sub(r"^[A-Za-z\.\s,，&'\"/勿心]+(?=[" + CJK_CH + r"])", "", ct)
                            genera[hw_low] = {
                                "sci": hw,
                                "zh": gzh,
                                "famSci": f_ref,
                                "page": book_p,
                                "_lines": [body_after or ct],
                            }
                            continue

                # Append to current entry
                if cur_kind == "family" and cur_key in families:
                    families[cur_key]["_lines"].append(ct)
                elif cur_kind == "genus" and cur_key in genera:
                    genera[cur_key]["_lines"].append(ct)

    def finalize_dict(raw_map: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        out = {}
        for k, v in raw_map.items():
            desc = "".join(v.pop("_lines", [])).strip()
            # Re-insert space around embedded Latin/numbers cleanly
            desc = re.sub(r"([。；])(?=\s*(?:染色体|花粉粒|分布于|约?\d+[/／]\d+))", r"\1 ", desc)
            if len(desc) >= 20:
                v["desc"] = desc
                out[k] = v
        return out

    return {"families": finalize_dict(families), "genera": finalize_dict(genera)}


# ---------------- Book 3: 中国维管植物科属志 (2,475 pages, single-col + 分属检索表) ----------------
def parse_flora_book(cache: dict[str, Any]) -> dict[str, Any]:
    pages = cache.get("pages", {})
    total = cache.get("totalPages", len(pages))

    families: dict[str, dict[str, Any]] = {}
    genera: dict[str, dict[str, Any]] = {}

    cur_fam_key = ""
    cur_fam_sci = ""
    cur_mode = ""  # 'family' | 'key' | 'genus' | 'refs'
    cur_gen_key = ""
    key_base_x = 180

    # Body starts after front preface & TOC (pdfPage >= 28; ignore TOC/intro mentions before p.45 without `特征描述`)
    for pno in range(28, total + 1):
        pg = pages.get(str(pno))
        if not pg or not pg.get("w"):
            continue
        pw = pg["w"]
        ph = pg["h"]
        zh_lines = sorted([ln for ln in pg.get("zh", []) if 215 < ln[2] < ph - 90], key=lambda z: (z[2], z[1]))
        en_lines = [ln for ln in pg.get("en", []) if 215 < ln[2] < ph - 90]
        if not zh_lines:
            continue

        # Detect book page from running header (y < 210)
        book_p = pno
        for et, ex, ey, ew, eh in pg.get("en", []):
            if ey < 210:
                m_p = re.search(r"\b(\d{1,4})\b", et)
                if m_p:
                    v = int(m_p.group(1))
                    if 1 <= v <= 2600:
                        book_p = v
                        break

        # Skip TOC / Index / Preface pages
        hdr_txt = " ".join(_clean_cn(ln[0]) for ln in pg.get("zh", []) if ln[2] < 220)
        if any(w in hdr_txt for w in ("目录", "学名索引", "中文名索引", "总序", "前言", "编写说明")):
            continue

        # Group ZH lines on the same horizontal row (tol 15px) — critical for 分属检索表 left+right target pairing!
        rows: list[list[list[Any]]] = []
        for ln in zh_lines:
            if rows and abs(ln[2] - rows[-1][0][2]) <= 15:
                rows[-1].append(ln)
            else:
                rows.append([ln])

        for grp in rows:
            grp.sort(key=lambda z: z[1])
            x0 = grp[0][1]
            y0 = grp[0][2]
            h0 = grp[0][4]
            row_zh = _clean_cn(" ".join(g[0] for g in grp))
            if not row_zh:
                continue

            # 1. Check Family Heading (centered/large `*aceae ... 科`, e.g., `Acoraceae Martinov (1820) 菖蒲科`)
            en_row = _match_en_at_y(en_lines, y0, 0, pw, tol=22)
            en_join = " ".join(en_row)
            m_fam_en = re.match(r"^(?:\d+\s*[\.·]?\s*)?([A-Z][a-z]{1,}aceae)\b", en_join)
            if m_fam_en and x0 >= 140 and ("科" in row_zh) and len(row_zh) <= 70 and not row_zh.startswith(("特征描述", "分布概况", "系统学评述")) and not ("属" in row_zh and "分属" not in row_zh):
                # Must look like a centered/section heading with author/year or near top of page (avoids inline prose mentions!)
                if x0 < 230 and not re.search(r"\(\d{4}\)", en_join):
                    continue
                fsci = m_fam_en.group(1)
                fk = fsci.lower()
                mfz = re.search(rf"([{CJK_CH}]{{1,6}}科)", row_zh)
                fzh = mfz.group(1) if mfz else ""
                cur_fam_key = fk
                cur_fam_sci = fsci
                cur_mode = "family"
                cur_gen_key = ""
                # Only overwrite if previous match had no `特征描述` (prevents TOC/overview overwriting real family chapter!)
                prev_f = families.get(fk)
                if not prev_f or not any("特征描述" in x for x in prev_f.get("_lines", [])):
                    families[fk] = {
                        "sci": fsci,
                        "zh": fzh,
                        "page": book_p,
                        "_lines": [],
                        "_keyLines": [],
                    }
                continue

            # 2. Check Section Heading: `分属检索表`
            if re.fullmatch(r"分属检索表", row_zh) or (cur_fam_key and "分属检索表" in row_zh and len(row_zh) <= 16):
                cur_mode = "key"
                key_base_x = 180
                continue

            # 3. Check `参考文献` (stop capturing prose into last genus until next Family/Genus!)
            if re.fullmatch(r"参考文献", row_zh) or (len(row_zh) <= 10 and "参考文献" in row_zh):
                cur_mode = "refs"
                continue

            # 4. Check Genus Heading (`1. Acorus Linnaeus`, `2. Alocasia (Schott) G Don`, `3. Sarcandra Gardner`)
            # Must be left-aligned (`x0 < 260`), have `^\d+\.\s*([A-Z][a-z]{2,})` in EN, and NOT be a key couplet line!
            m_gen_en = re.match(r"^(\d+)\.\s*([A-Z][a-z]{2,})\b(?:\s+[A-Z\(])?", en_join)
            if m_gen_en and x0 < 260 and ("属" in row_zh) and ("……" not in row_zh) and ("…" not in row_zh) and len(row_zh) <= 60:
                # Extra guard while in key mode: a real genus heading starts genus #1 right after key ends (e.g. `1. Aglaonema Schott` + Chinese genus name, without key characters like `；` or `，`)
                if cur_mode != "key" or (not any(p in row_zh for p in ("，", "；", "、")) and int(m_gen_en.group(1)) == 1):
                    gsci = _clean_latin_word(m_gen_en.group(2))
                    if gsci and not gsci.lower().endswith("aceae"):
                        gk = gsci.lower()
                        mgz = re.search(rf"([{CJK_CH}]{{1,8}}属)", row_zh)
                        gzh = mgz.group(1) if mgz else ""
                        cur_mode = "genus"
                        cur_gen_key = gk
                        if gk not in genera:
                            genera[gk] = {
                                "sci": gsci,
                                "zh": gzh,
                                "famSci": cur_fam_sci,
                                "page": book_p,
                                "_lines": [],
                            }
                        continue

            if cur_mode == "refs":
                continue

            # 5. Inside `分属检索表` -> build clean indented key line with Latin genus name merged from EN!
            if cur_mode == "key" and cur_fam_key:
                # Track minimum x as base indent
                if x0 < key_base_x and x0 >= 120:
                    key_base_x = x0
                depth = max(0, min(10, int((x0 - key_base_x) // 36)))
                # Clean dots & extract right-side English genus target if present
                right_en = ""
                for et, ex, ey, ew, eh in en_lines:
                    if ex >= pw * 0.55 and abs(ey - y0) <= 18:
                        m_rg = re.search(r"\b([A-Z][a-z]{2,})\b", et)
                        if m_rg and not m_rg.group(1).lower().endswith("aceae"):
                            right_en = m_rg.group(1)
                            break
                # Tidy key line text
                clean_kl = re.sub(r"[·•…\.]{3,}", " …… ", row_zh)
                clean_kl = re.sub(r"\s*[\"“”']+\s*$", "", clean_kl).strip()
                if right_en and right_en not in clean_kl:
                    clean_kl = f"{clean_kl} {right_en}"
                if len(clean_kl) >= 4:
                    families[cur_fam_key]["_keyLines"].append(("  " * depth) + clean_kl)
                continue

            # 6. Skip pure Latin nomenclature/type citation lines directly under Genus heading (e.g. `Alocasia (Schott) G. Don (1839: 631)...`)
            zh_ch_cnt = len(re.findall(rf"[{CJK_CH}]", row_zh))
            if zh_ch_cnt < 4 and ("Type:" in en_join or "nom. cons." in en_join or re.search(r"\(\d{4}\s*:", en_join)):
                continue
            if zh_ch_cnt < 3 and not row_zh.startswith("DNA"):
                continue

            if cur_mode == "genus" and cur_gen_key in genera:
                genera[cur_gen_key]["_lines"].append(row_zh)
            elif cur_mode == "family" and cur_fam_key in families:
                families[cur_fam_key]["_lines"].append(row_zh)

    def finalize_flora(raw_map: dict[str, dict[str, Any]], has_key: bool = False) -> dict[str, dict[str, Any]]:
        out = {}
        sec_starters = ("特征描述", "分布概况", "系统学评述", "DNA条形码", "DNA 条形码", "经济价值", "形态特征")
        for k, v in raw_map.items():
            paras = []
            buf = ""
            for ln in v.pop("_lines", []):
                # Keep `特征描述：`, `分布概况：`, `系统学评述：`, `DNA条形码研究：` as distinct clean paragraphs!
                if buf and ln.startswith(sec_starters):
                    paras.append(buf)
                    buf = ln
                else:
                    buf = (buf + ln) if buf else ln
            if buf:
                paras.append(buf)
            desc = "\n".join(paras).strip()
            # Trim any stray wrapped Latin type-citation line appearing before `特征描述：`
            idx_fd = desc.find("特征描述：")
            if 0 < idx_fd < 180:
                desc = desc[idx_fd:]
            k_lines = v.pop("_keyLines", []) if has_key else []
            key_text = "\n".join(k_lines).strip() if k_lines else ""
            if len(desc) >= 20 or len(key_text) >= 40:
                v["desc"] = desc
                if has_key and key_text:
                    v["keyText"] = key_text
                out[k] = v
        return out

    return {
        "families": finalize_flora(families, has_key=True),
        "genera": finalize_flora(genera, has_key=False),
    }


def parse_all_cn_flora(ref_dir: Path = REF_DIR, workers: int = 4) -> dict[str, Any]:
    caches = ensure_all_ocr_caches(ref_dir, workers=workers)
    tree_res = parse_tree_book(caches["tree"])
    dict_res = parse_dict_book(caches["dict"])
    flora_res = parse_flora_book(caches["flora"])
    return {
        "tree": tree_res,
        "dict": dict_res,
        "flora": flora_res,
        "stats": {
            "treeFamilies": len(tree_res["families"]),
            "treeGenera": len(tree_res["genera"]),
            "dictFamilies": len(dict_res["families"]),
            "dictGenera": len(dict_res["genera"]),
            "floraFamilies": len(flora_res["families"]),
            "floraGenera": len(flora_res["genera"]),
            "floraKeys": sum(1 for f in flora_res["families"].values() if f.get("keyText")),
        },
    }


if __name__ == "__main__":
    t_all = time.time()
    res = parse_all_cn_flora(REF_DIR, workers=4)
    print(f"\n=== 3 Chinese Vascular Plant Authorities Parsed in {time.time() - t_all:.1f}s ===")
    print(json.dumps(res["stats"], ensure_ascii=False, indent=2))
    for bkey in ("tree", "dict", "flora"):
        fams = res[bkey]["families"]
        gens = res[bkey]["genera"]
        print(f"\n--- Sample [{bkey}] ---")
        for fk in ("araceae", "sapindaceae", "calycanthaceae", "stemonaceae", "moraceae"):
            if fk in fams:
                f = fams[fk]
                print(f"  FAM {f['sci']} ({f['zh']}) p.{f['page']}: {f['desc'][:110]}..." + (f" [KEY={len(f.get('keyText',''))} chars]" if f.get('keyText') else ""))
        for gk in ("ficus", "alocasia", "stemona", "calycanthus", "sarcandra"):
            if gk in gens:
                g = gens[gk]
                print(f"  GEN {g['sci']} ({g['zh']}) p.{g['page']}: {g['desc'][:110]}...")

