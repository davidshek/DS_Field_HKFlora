#!/usr/bin/env python3
"""
《香港中草藥》第 1–8 冊 (*Chinese Medicinal Herbs of Hong Kong*, Vols. 1–8)
Local 4-Worker WinRT Bilingual OCR & Structured Parser
=========================================================================
Uses 4-worker parallel Windows WinRT (zh-Hant-HK + en-US) OCR with left/right
spread splitting (left = bilingual monograph text, right = botanical morphology),
permanently caches all 8 volumes to gitignored `Reference/.hkherbs_ocr_cache.json`,
and parses all ~800 Hong Kong medicinal herbs into structured bilingual records!
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
CACHE_PATH = REF_DIR / ".hkherbs_ocr_cache.json"

HERB_VOLS = [
    {"vol": 1, "file": "香港中草藥第1冊.pdf", "totalPages": 119},
    {"vol": 2, "file": "香港中草藥第2冊.pdf", "totalPages": 119},
    {"vol": 3, "file": "香港中草藥第3冊.pdf", "totalPages": 121},
    {"vol": 4, "file": "香港中草藥第4冊.pdf", "totalPages": 106},
    {"vol": 5, "file": "香港中草藥第5冊.pdf", "totalPages": 156},
    {"vol": 6, "file": "香港中草藥第6冊.pdf", "totalPages": 116},
    {"vol": 7, "file": "香港中草藥第7冊.pdf", "totalPages": 113},
    {"vol": 8, "file": "香港中草藥第8冊.pdf", "totalPages": 115},
]

# Dedicated spread-splitting PowerShell WinRT worker (splits Left monograph half & Right morphology half in RAM!)
PS_HERB_WORKER = r"""
param(
    [string]$PdfPath,
    [int]$StartPage,
    [int]$EndPage,
    [int]$RenderWidth = 3000,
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
[void][Windows.Storage.Streams.DataReader,Windows.Storage.Streams,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.DataWriter,Windows.Storage.Streams,ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
Function Await($WinRtTask, $ResultType) {
    $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask)).GetAwaiter().GetResult()
}
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
})[0]
Function AwaitAction($WinRtTask) {
    $null = $asTaskAction.Invoke($null, @($WinRtTask)).GetAwaiter().GetResult()
}

Function LinesFromOcr($ocrRes) {
    $out = New-Object System.Collections.ArrayList
    foreach ($ln in $ocrRes.Lines) {
        if ($ln.Words.Count -eq 0) { continue }
        $minX = 999999; $minY = 999999; $maxX = 0; $maxY = 0
        foreach ($w in $ln.Words) {
            $r = $w.BoundingRect
            if ($r.X -lt $minX) { $minX = $r.X }
            if ($r.Y -lt $minY) { $minY = $r.Y }
            if (($r.X + $r.Width) -gt $maxX) { $maxX = $r.X + $r.Width }
            if (($r.Y + $r.Height) -gt $maxY) { $maxY = $r.Y + $r.Height }
        }
        [void]$out.Add(@($ln.Text, [int]$minX, [int]$minY, [int]($maxX - $minX), [int]($maxY - $minY)))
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
    AwaitAction ($page.RenderToStreamAsync($stream, $opt))

    $bytes = New-Object byte[] $stream.Size
    $stream.Seek(0)
    $dr = [Windows.Storage.Streams.DataReader]::new($stream.GetInputStreamAt(0))
    $null = Await ($dr.LoadAsync([uint32]$stream.Size)) ([uint32])
    $dr.ReadBytes($bytes)
    $dr.Dispose()
    $stream.Dispose()
    $page.Dispose()

    $ms = New-Object System.IO.MemoryStream(,$bytes)
    $full = [System.Drawing.Bitmap]::FromStream($ms)
    $W = $full.Width; $H = $full.Height

    # Left half (monograph text: Chinese + English) — full margin-to-margin so zoomed scans like Vol.4 never clip!
    $lRect = New-Object System.Drawing.Rectangle(0, [int]($H * 0.03), [int]($W * 0.50), [int]($H * 0.94))
    $lBmp = $full.Clone($lRect, $full.PixelFormat)
    $lSb = BmpToSoftBmp $lBmp
    $lZh = Await ($engZh.RecognizeAsync($lSb)) ([Windows.Media.Ocr.OcrResult])
    $lEn = Await ($engEn.RecognizeAsync($lSb)) ([Windows.Media.Ocr.OcrResult])
    $lBmp.Dispose(); $lSb.Dispose()

    # Right half (botanical morphology caption) — full margin-to-margin!
    $rRect = New-Object System.Drawing.Rectangle([int]($W * 0.50), [int]($H * 0.03), ($W - [int]($W * 0.50)), [int]($H * 0.94))
    $rBmp = $full.Clone($rRect, $full.PixelFormat)
    $rSb = BmpToSoftBmp $rBmp
    $rZh = Await ($engZh.RecognizeAsync($rSb)) ([Windows.Media.Ocr.OcrResult])
    $rBmp.Dispose(); $rSb.Dispose()

    $full.Dispose()
    $ms.Dispose()

    $result["$p"] = @{
        w = $W
        h = $H
        lz = (LinesFromOcr $lZh)
        le = (LinesFromOcr $lEn)
        rz = (LinesFromOcr $rZh)
    }
}

$json = $result | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
"""

CJK_CH = r"\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"
CJK_P = r"，。；：、（）「」『』《》？！—·～~"
_RE_SP_CJK = re.compile(rf"(?<=[{CJK_CH}{CJK_P}])\s+(?=[{CJK_CH}{CJK_P}])")

# Strictly verified 1978 HK Ming lead-typeface OCR glyph fixes (unambiguous TCM/botanical phrases)
HERB_OCR_FIXES = [
    ("冖", "一"),
    ("乛", "一"),
    ("丶", "、"),
    ("法風", "祛風"),
    ("袪虱", "祛風"),
    ("祛虱", "祛風"),
    ("性嗢", "性溫"),
    ("夝溫", "性溫"),
    ("味苫", "味苦"),
    ("跌打歱", "跌打腫"),
    ("跌打偅", "跌打傷"),
    ("關節庙", "關節痛"),
    ("止庙", "止痛"),
    ("消歱", "消腫"),
    ("腫庙", "腫痛"),
    ("風隰", "風濕"),
    ("凊熱", "清熱"),
    ("晒乾", "曬乾"),
    ("洗凈", "洗淨"),
    ("廱瘍", "癰瘍"),
    ("廱瘡", "癰瘡"),
    ("松針", "松針"),
    ("忪針", "松針"),
    ("忪香", "松香"),
    ("忪節", "松節"),
    ("忪花粉", "松花粉"),
    ("忪樹", "松樹"),
    ("伀樹", "松樹"),
    ("忪子仁", "松子仁"),
    ("伀子仁", "松子仁"),
    ("人藥", "入藥"),
    ("藥用全草", "藥用全草"),
    ("水煎服", "水煎服"),
]


def _norm_lines(raw: Any) -> list[list[Any]]:
    if not raw or not isinstance(raw, list):
        return []
    if len(raw) == 5 and isinstance(raw[0], str) and isinstance(raw[1], (int, float)):
        return [raw]
    out = []
    for item in raw:
        if isinstance(item, list) and len(item) >= 5 and isinstance(item[0], str):
            out.append([item[0], int(item[1]), int(item[2]), int(item[3]), int(item[4])])
    return out


def _clean_zh(s: str) -> str:
    s = (s or "").strip()
    s = _RE_SP_CJK.sub("", s)
    s = _RE_SP_CJK.sub("", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*,\s*", "，", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*;\s*", "；", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*:\s*", "：", s)
    for a, b in HERB_OCR_FIXES:
        s = s.replace(a, b)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def _clean_en(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", r"\1\2", s)
    s = re.sub(r"\s+([,.;:!?\)])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def ensure_hkherbs_ocr_cache(ref_dir: Path = REF_DIR, workers: int = 4) -> dict[str, Any]:
    cache_file = ref_dir / ".hkherbs_ocr_cache.json"
    cache: dict[str, Any] = {"volumes": {}}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {"volumes": {}}
    vols = cache.setdefault("volumes", {})

    tmp_dir = Path(tempfile.mkdtemp(prefix="hkherbs_ocr_"))
    try:
        ps1 = tmp_dir / "worker.ps1"
        ps1.write_text(PS_HERB_WORKER, encoding="utf-8")

        for b in HERB_VOLS:
            vkey = str(b["vol"])
            pdf_path = ref_dir / b["file"]
            if not pdf_path.exists():
                print(f"  [HKHerbs Vol.{vkey}] Skipping missing {pdf_path.name}")
                continue
            st = pdf_path.stat()
            sig_ver = "v3" if b["vol"] == 4 else "v2"
            sig = f"{st.st_size}:{int(st.st_mtime)}:{sig_ver}"
            vrec = vols.get(vkey, {})
            pages_acc: dict[str, Any] = vrec.get("pages", {}) if vrec.get("sig") == sig else {}
            total = b["totalPages"]

            # Body spreads always start at >= 5 (pages 1..4 are cover/title/copyright)
            target_pages = list(range(5, total + 1))
            missing = [p for p in target_pages if str(p) not in pages_acc]
            if not missing:
                continue

            chunks: list[tuple[int, int]] = []
            s = prev = missing[0]
            for p in missing[1:]:
                if p == prev + 1 and (p - s + 1) < 10:
                    prev = p
                else:
                    chunks.append((s, prev))
                    s = prev = p
            chunks.append((s, prev))

            print(f"  [HKHerbs Vol.{vkey}] OCR {len(missing)}/{len(target_pages)} spreads across {len(chunks)} chunks ({workers} workers)...", flush=True)
            t0 = time.time()

            def _run_chunk(idx: int, p_s: int, p_e: int) -> dict[str, Any]:
                out_j = tmp_dir / f"v{vkey}_{idx}_{p_s}_{p_e}.json"
                subprocess.run(
                    [
                        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", str(ps1),
                        "-PdfPath", str(pdf_path.resolve()),
                        "-StartPage", str(p_s),
                        "-EndPage", str(p_e),
                        "-RenderWidth", "3000",
                        "-OutJsonPath", str(out_j),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                return json.loads(out_j.read_text(encoding="utf-8"))

            done = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(_run_chunk, i, cs, ce): (cs, ce) for i, (cs, ce) in enumerate(chunks)}
                for fut in concurrent.futures.as_completed(futs):
                    cd = fut.result()
                    cs_r, ce_r = futs[fut]
                    for p_i in range(cs_r, ce_r + 1):
                        v = cd.get(str(p_i), {})
                        pages_acc[str(p_i)] = {
                            "w": v.get("w", 0),
                            "h": v.get("h", 0),
                            "lz": _norm_lines(v.get("lz")),
                            "le": _norm_lines(v.get("le")),
                            "rz": _norm_lines(v.get("rz")),
                        }
                    done += 1
                    if done % 4 == 0 or done == len(chunks):
                        vols[vkey] = {"file": b["file"], "sig": sig, "totalPages": total, "pages": pages_acc}
                        cache_file.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                        print(f"    [HKHerbs Vol.{vkey}] {len(pages_acc)}/{len(target_pages)} spreads cached ({time.time() - t0:.1f}s)", flush=True)

            vols[vkey] = {"file": b["file"], "sig": sig, "totalPages": total, "pages": pages_acc}
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return cache


# Chinese field labels appearing on left column of each herb spread
ZH_FIELD_RE = re.compile(
    r"^(別\s*名|生\s*長\s*環\s*境|採\s*集\s*加\s*工|性\s*味\s*功\s*能|主\s*治\s*用\s*法|方\s*例|附\s*註|備\s*註|成\s*份|化\s*學\s*成\s*份)"
)
ZH_FIELD_KEY = {
    "別名": "aliases",
    "生長環境": "habitat",
    "採集加工": "prep",
    "性味功能": "props",
    "主治用法": "indications",
    "方例": "rx",
    "附註": "notes",
    "備註": "notes",
    "成份": "notes",
    "化學成份": "notes",
}

EN_FIELD_RE = re.compile(
    r"^(Habitat|Preparation|Characteristics|Indications|Prescription|Note|Notes)\b[:.\s]*(.*)",
    re.I,
)
EN_FIELD_KEY = {
    "habitat": "habitat",
    "preparation": "prep",
    "characteristics": "chars",
    "indications": "indications",
    "prescription": "rx",
    "note": "notes",
    "notes": "notes",
}


def _extract_latin_name(le_lines: list[list[Any]], lz_lines: list[list[Any]], crop_h: int) -> tuple[str, str]:
    """Extract clean Latin scientific name (binomial + optional author) and book page number from top of left page."""
    top_cut = int(crop_h * 0.30)
    top_en = sorted([ln for ln in le_lines if ln[2] < top_cut], key=lambda x: (x[2], x[1]))
    top_zh = sorted([ln for ln in lz_lines if ln[2] < top_cut], key=lambda x: (x[2], x[1]))

    book_p = ""
    for ln in top_en + top_zh:
        m = re.match(r"^(\d{1,3})\b", ln[0].strip())
        if m and int(m.group(1)) <= 260:
            book_p = m.group(1)
            break

    # Look for Latin binomial line (`Pinus massoniana Lamb.`, `Selaginella doederleinii Hieron`, `Abrus cantoniensis Hance`)
    lat_re = re.compile(r"\b([A-Z][a-z]{2,22}\s+(?:×\s*)?[a-z][a-z\-]{2,24}(?:\s+(?:var\.|subsp\.|ssp\.|f\.)\s+[a-z\-]+)?)")
    sci_full = ""
    for ln in top_en:
        txt = ln[0].strip()
        if any(k in txt for k in ("Habitat", "Preparation", "Indications", "Index", "Scientific Name")):
            continue
        # Fix common OCR slip `AbrLlS` / `pinus`
        txt_fix = re.sub(r"^\d+\s+", "", txt).strip()
        m = lat_re.search(txt_fix)
        if m:
            # Take from genus start to end of clean Latin+author segment
            cand = txt_fix[m.start():].strip()
            # Drop trailing CJK or OCR noise
            cand = re.split(r"[\u4e00-\u9fff]", cand)[0].strip(" ,.;:•")
            if len(cand) >= 6:
                sci_full = cand
                break

    if not sci_full:
        for ln in top_zh:
            txt_fix = re.sub(r"^\d+\s+", "", ln[0].strip()).strip()
            m = lat_re.search(txt_fix)
            if m:
                cand = re.split(r"[\u4e00-\u9fff]", txt_fix[m.start():])[0].strip(" ,.;:•")
                if len(cand) >= 6:
                    sci_full = cand
                    break

    return sci_full, book_p


def _parse_single_spread(vol: int, pno: int, pg: dict[str, Any]) -> dict[str, Any] | None:
    lz = pg.get("lz") or []
    le = pg.get("le") or []
    rz = pg.get("rz") or []
    if not lz:
        return None

    full_h = int(pg.get("h") or 4241)
    crop_h = int(full_h * 0.82)
    row_tol = max(24, int(crop_h * 0.012))
    title_cut = int(crop_h * 0.26)
    morph_min_y = int(crop_h * 0.20)

    lz_all = " ".join(ln[0] for ln in lz)
    le_all = " ".join(ln[0] for ln in le)

    # Reject non-herb pages (TOC, indexes, prefaces, blank pages)
    has_zh_hdr = bool(re.search(r"生\s*長\s*環\s*境|採\s*集\s*加\s*工|性\s*味\s*功\s*能|主\s*治\s*用\s*法", lz_all))
    has_en_hdr = bool(re.search(r"\b(Habitat|Preparation|Indications)\b", le_all))
    if not (has_zh_hdr or has_en_hdr):
        return None
    if re.search(r"學\s*名\s*索\s*引|Index\s+of\s+Scientific|筆\s*畫\s*索\s*引|目\s*錄", lz_all[:250], re.I):
        return None

    sci_full, book_p = _extract_latin_name(le, lz, crop_h)
    if not sci_full:
        return None

    # Find Y threshold where English section starts (`Habitat` / `Preparation` / `Indications`)
    en_start_y = 99999
    for ln in le:
        if re.match(r"^(Habitat|Preparation|Characteristics|Indications)\b", ln[0].strip(), re.I):
            en_start_y = min(en_start_y, ln[2] - row_tol)

    # Extract Chinese Herb Title from top of left page (above English section)
    zh_lines_sorted = sorted([ln for ln in lz if ln[2] < en_start_y], key=lambda x: (x[2], x[1]))
    # Group lines with nearly identical Y (within row_tol) because left label (`別名`) & right content sit on same Y!
    grouped_zh: list[list[list[Any]]] = []
    for ln in zh_lines_sorted:
        if grouped_zh and abs(ln[2] - grouped_zh[-1][0][2]) <= row_tol:
            grouped_zh[-1].append(ln)
        else:
            grouped_zh.append([ln])
    for g in grouped_zh:
        g.sort(key=lambda x: x[1])

    title_zh = ""
    zh_fields: dict[str, list[str]] = {}
    cur_f = ""
    first_field_y = 99999

    for g in grouped_zh:
        y_row = g[0][2]
        row_txt = " ".join(x[0].strip() for x in g).strip()
        row_clean_lbl = re.sub(r"\s+", "", row_txt)

        # Check if row starts with a Chinese field label (leftmost item OR full joined row)
        left_tok = re.sub(r"\s+", "", g[0][0])
        m_lbl = ZH_FIELD_RE.match(left_tok) or ZH_FIELD_RE.match(row_clean_lbl)
        if m_lbl:
            first_field_y = min(first_field_y, y_row)
            lbl_norm = re.sub(r"\s+", "", m_lbl.group(1))
            cur_f = ZH_FIELD_KEY.get(lbl_norm, "notes")
            # Rest of row after label
            if ZH_FIELD_RE.match(left_tok):
                rest_left = left_tok[m_lbl.end():].lstrip("：: ")
                rest_items = ([rest_left] if rest_left else []) + [x[0].strip() for x in g[1:]]
                rest = " ".join(rest_items).strip()
            else:
                rest = row_clean_lbl[m_lbl.end():].lstrip("：: ")
            zh_fields.setdefault(cur_f, [])
            if rest:
                zh_fields[cur_f].append(rest)
            continue

        if not cur_f:
            # Above first field: look for Chinese herb name (pure CJK 1–10 chars, not book page number, not Latin line)
            if y_row < title_cut and not title_zh:
                cjk_only = "".join(re.findall(rf"[{CJK_CH}]", row_txt))
                if 1 <= len(cjk_only) <= 10 and not re.search(r"^[A-Za-z]{4,}", row_txt.lstrip("0123456789 ")):
                    title_zh = cjk_only
        else:
            zh_fields[cur_f].append(row_txt)

    # Clean Chinese fields
    zh_out: dict[str, str] = {}
    for k, lines_list in zh_fields.items():
        val = _clean_zh("".join(lines_list))
        if val:
            zh_out[k] = val

    # Parse English fields from `le` starting at `en_start_y`
    en_lines_sorted = sorted([ln for ln in le if ln[2] >= en_start_y - 10], key=lambda x: (x[2], x[1]))
    grouped_en: list[list[list[Any]]] = []
    for ln in en_lines_sorted:
        if grouped_en and abs(ln[2] - grouped_en[-1][0][2]) <= row_tol:
            grouped_en[-1].append(ln)
        else:
            grouped_en.append([ln])
    for g in grouped_en:
        g.sort(key=lambda x: x[1])

    en_fields: dict[str, list[str]] = {}
    cur_ef = ""
    for g in grouped_en:
        row_txt = " ".join(x[0].strip() for x in g).strip()
        m_el = EN_FIELD_RE.match(row_txt)
        if m_el:
            cur_ef = EN_FIELD_KEY.get(m_el.group(1).lower(), "notes")
            en_fields.setdefault(cur_ef, [])
            rest = m_el.group(2).strip()
            if rest:
                en_fields[cur_ef].append(rest)
        elif cur_ef:
            en_fields[cur_ef].append(row_txt)

    en_out: dict[str, str] = {}
    for k, lines_list in en_fields.items():
        val = _clean_en(" ".join(lines_list))
        if val:
            en_out[k] = val

    # Right page botanical morphology description (filter out page number at top & tiny photo noise)
    rz_sorted = sorted(
        [ln for ln in rz if ln[2] > morph_min_y and len(re.findall(rf"[{CJK_CH}]", ln[0])) >= 3],
        key=lambda x: (x[2], x[1]),
    )
    morph_zh = _clean_zh("".join(ln[0] for ln in rz_sorted))
    if len(morph_zh) < 12:
        morph_zh = ""

    if not zh_out and not en_out:
        return None

    # Format page range (`12–13` if book_p is even number)
    page_str = ""
    if book_p and book_p.isdigit():
        bp = int(book_p)
        page_str = f"{bp}–{bp + 1}"
    else:
        page_str = f"spread {pno}"

    return {
        "vol": vol,
        "spread": pno,
        "pages": page_str,
        "zh": title_zh,
        "sci": sci_full,
        "zhData": zh_out,
        "enData": en_out,
        "morphZh": morph_zh,
    }


def parse_hk_herbs(ref_dir: Path = REF_DIR, workers: int = 4) -> dict[str, Any]:
    t0 = time.time()
    cache = ensure_hkherbs_ocr_cache(ref_dir, workers=workers)
    vols = cache.get("volumes", {})

    entries: list[dict[str, Any]] = []
    per_vol: dict[str, int] = {}

    for b in HERB_VOLS:
        vnum = b["vol"]
        vdata = vols.get(str(vnum), {})
        pages = vdata.get("pages", {})
        cnt = 0
        for pno in range(5, b["totalPages"] + 1):
            pg = pages.get(str(pno))
            if not pg:
                continue
            rec = _parse_single_spread(vnum, pno, pg)
            if rec:
                entries.append(rec)
                cnt += 1
        per_vol[f"vol{vnum}"] = cnt

    elapsed = time.time() - t0
    return {
        "source": "《香港中草藥》第 1–8 冊（莊兆祥、李甯漢主編 · 香港商務印書館）",
        "disclaimerZh": "免責聲明：本中草藥資料整理自《香港中草藥》第 1–8 冊（莊兆祥、李甯漢主編，香港商務印書館），僅供植物辨識與傳統文獻學習參考，絕不構成醫療建議或處方指引，切勿自行於野外採藥服用。部分中文內文經高對比掃描 OCR 辨識整理，建議配合同頁原書英文對照查核。",
        "disclaimerEn": "Disclaimer: Digitized from Chinese Medicinal Herbs of Hong Kong (Vols. 1–8, Commercial Press HK) for botanical & historical reference only. Do not self-medicate or forage wild herbs.",
        "stats": {
            "total": len(entries),
            "volumes": sum(1 for v in per_vol.values() if v > 0),
            "perVolume": per_vol,
            "withEn": sum(1 for e in entries if e["enData"]),
            "withMorph": sum(1 for e in entries if e["morphZh"]),
            "withRx": sum(1 for e in entries if e["zhData"].get("rx")),
            "parseSeconds": round(elapsed, 2),
        },
        "entries": entries,
    }


if __name__ == "__main__":
    res = parse_hk_herbs(REF_DIR, workers=4)
    print("HK Herbs Stats:", json.dumps(res["stats"], ensure_ascii=False, indent=2))
    for sample in res["entries"][:3] + res["entries"][-2:]:
        print(f"\n=== Vol.{sample['vol']} p.{sample['pages']}: {sample['zh']} ({sample['sci']}) ===")
        print("  ZH keys:", list(sample["zhData"].keys()), "| EN keys:", list(sample["enData"].keys()))
        print("  props:", sample["zhData"].get("props", "")[:100])
        print("  morph:", sample["morphZh"][:100])
        print("  en hab:", sample["enData"].get("habitat", "")[:100])
