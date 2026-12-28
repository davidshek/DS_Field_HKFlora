#!/usr/bin/env python3
"""
《The Hong Kong Naturalist》(1930–1941, Vols. 1–10 + Supplements 1, 2, 3, 6)
36 Issues · 443 Articles · Full-Text Archive Parser & Bidirectional HK Plant Linker
===================================================================================
- Reads `Reference/The Hong Kong Naturalist/` strictly read-only.
- Extracts clean paragraph-reconstructed English text from all 441 embedded-text PDFs
  via pure Python (PurePdfReader + BT...ET Td/Tj spatial line ordering).
- Runs automatic Windows WinRT `en-US` OCR fallback on the 2 image-only PDFs (11 pages),
  permanently cached in gitignored `Reference/.hknat_ocr_cache.json`.
- Classifies each article into 6 topics (botany, birds, fishes, insects, herps_mammals, general).
- Builds high-precision bidirectional links to HK Flora families, genera, and species
  with exact context snippets for backlink cards on taxon detail pages.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, clean_text, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
HKNAT_DIR = REF_DIR / "The Hong Kong Naturalist"
OCR_CACHE_PATH = REF_DIR / ".hknat_ocr_cache.json"

# Historical family aliases used in 1930-1941 Hong Kong Naturalist -> modern/FOHK family sci names
HIST_FAMILY_ALIASES = {
    "leguminosae": ["fabaceae", "caesalpiniaceae", "mimosaceae", "papilionaceae"],
    "papilionaceae": ["fabaceae", "papilionaceae"],
    "compositae": ["asteraceae", "compositae"],
    "gramineae": ["poaceae", "gramineae"],
    "palmae": ["arecaceae", "palmae"],
    "umbelliferae": ["apiaceae", "umbelliferae"],
    "labiatae": ["lamiaceae", "labiatae"],
    "cruciferae": ["brassicaceae", "cruciferae"],
    "guttiferae": ["clusiaceae", "guttiferae"],
    "filices": ["polypodiaceae"],
    "polypodiaceae": ["polypodiaceae"],
    "scrophulariaceae": ["scrophulariaceae", "plantaginaceae", "orobanchaceae", "linderniaceae"],
    "liliaceae": ["liliaceae", "asparagaceae", "asphodelaceae"],
    "euphorbiaceae": ["euphorbiaceae", "phyllanthaceae"],
    "sterculiaceae": ["sterculiaceae", "malvaceae"],
    "tiliaceae": ["tiliaceae", "malvaceae"],
    "bombacaceae": ["bombacaceae", "malvaceae"],
    "caprifoliaceae": ["caprifoliaceae", "adoxaceae", "viburnaceae"],
    "myrsinaceae": ["myrsinaceae", "primulaceae"],
    "flindersiaceae": ["rutaceae"],
    "ternstroemiaceae": ["theaceae", "pentaphylacaceae"],
    "cupuliferae": ["fagaceae"],
    "urticaceae": ["urticaceae", "moraceae"],
    "ampelideae": ["vitaceae"],
    "coniferae": ["pinaceae", "cupressaceae", "podocarpaceae"],
}

# Standalone genus names that collide with common English, anatomical, geographic, or zoological words.
# (They STILL match whenever paired in a full species binomial like `Iris speculatrix`, `Rosa laevigata`, `Viola betonicifolia`, `Morus alba`!)
AMBIGUOUS_STANDALONE_GENERA = {
    "iris", "rosa", "viola", "lotus", "pan", "poa", "morus", "pica", "rana",
    "pupa", "cola", "lima", "sida", "mora", "canna", "avena", "vinca", "corona",
    "flora", "erica", "major", "minor", "small", "short", "lee", "may", "june",
    "march", "april", "china", "india", "asia", "victoria", "gala", "lama", "nana",
    "tuna", "uva", "vera", "vita", "vola", "zona", "rota", "saga", "para", "pala",
    "pina", "sora", "tala", "tama", "tana", "tapa", "tara", "tela", "tera", "tina",
    "tola", "tona", "tora", "tuba", "vana", "vara", "vela", "vena", "vila", "vina",
    "saba", "sala", "sama", "sana", "sara", "sena", "sera", "sima", "sina", "sola",
    "soma", "sona", "sura", "rama", "rapa", "rara", "rasa", "rima", "ripa", "ruta",
    "faba", "fama", "fera", "gena", "lapa", "lara", "lira", "loma", "luma", "mala",
    "mana", "mera", "mina", "mura", "nema", "nipa", "noda", "nona", "pana", "pera",
    "pila", "pipa", "pira", "pisa", "pola", "poma", "pona", "pora", "ilex", "cornus",
    "parus", "strix", "bubo", "anas", "ardea", "larus", "falco", "turdus", "corvus",
    "pitta", "garrulax", "alcedo", "merops", "upupa", "picus", "apus", "hirundo",
    "lanius", "oriolus", "passer", "cuculus", "columba", "sterna", "milvus", "bufo",
    "gecko", "draco", "cervus", "sus", "canis", "felis", "mus", "rattus", "macaca",
    "acris", "aria", "beta", "bixa", "care", "carum", "cera", "coda", "coma", "cora",
    "cosa", "dios", "fagus", "gale", "hebe", "hoya", "inula", "juno", "kadsura",
    "linum", "luna", "malus", "mentha", "naja", "olea", "oryza", "pallas", "phlox",
    "pinna", "piper", "pisum", "poa", "prunella", "rubus", "rumex", "salvia",
    "senna", "setaria", "silene", "sonchus", "stipa", "taxus", "thymus", "ulmus",
    "urtica", "venus", "vesta", "vicia", "vitis", "yucca", "zea", "ziziphus",
    # Keep real HK botanical genera that aren't English/zoological words!
    # Wait: remove unmistakable plant genera from the exclusion list below!
}
# Restore unmistakable plant genera that never appear as English/zoological homonyms in HK Naturalist
AMBIGUOUS_STANDALONE_GENERA -= {
    "hoya", "kadsura", "fagus", "ileX", "ilex", "cornus", "rubus", "rumex",
    "salvia", "senna", "setaria", "silene", "sonchus", "stipa", "taxus", "thymus",
    "ulmus", "urtica", "vicia", "vitis", "yucca", "ziziphus", "mentha", "olea",
    "oryza", "phlox", "piper", "pisum", "linum", "malus", "prunella", "inula",
    "bixa", "carum", "acris",
}
# Add specific short/homonym HK plant genera that collide with English/Latin/Place/Author words
AMBIGUOUS_STANDALONE_GENERA |= {
    "aria", "beta", "cera", "dios", "gale", "naja", "pinna", "zea",
    "alysicarpus", # keep normal long genera
    "carica", "citrus", # keep citrus!
}
AMBIGUOUS_STANDALONE_GENERA -= {"alysicarpus", "carica", "citrus"}
# Truly ambiguous English/Zoological/Author/Place homonyms in 1930s Naturalist:
AMBIGUOUS_STANDALONE_GENERA |= {
    "iris", "rosa", "viola", "lotus", "morus", "pica", "rana", "cola", "lima",
    "sida", "mora", "canna", "vinca", "flora", "erica", "victoria", "nana",
    "vera", "vita", "rota", "saga", "para", "sora", "tala", "tana", "tara",
    "tela", "tina", "tola", "tuba", "vena", "saba", "sala", "sama", "sana",
    "sara", "sena", "sera", "sola", "soma", "sura", "rama", "rara", "rima",
    "ruta", "faba", "fera", "lira", "mala", "mana", "mina", "nipa", "pera",
    "pila", "pira", "pola", "poma", "aria", "beta", "gale", "pinna", "zea",
    "lepis", "lepus", "mille", "mollis", "niger", "alba", "rubra", "lutea",
    "indica", "sinensis", "chinensis", "japonica", "hongkongensis",
    "may", "june", "march", "april", "china", "india", "asia", "lee",
    "short", "small", "major", "minor", "long", "white", "black", "green",
    "brown", "gray", "grey", "young", "old", "new", "east", "west", "north", "south",
    "grace", "hope", "faith", "joy", "peace", "king", "queen", "prince", "duke",
    "earl", "lord", "lady", "saint", "cross", "crown", "star", "moon", "sun",
    "earth", "water", "fire", "air", "wind", "rain", "snow", "ice", "stone",
    "rock", "sand", "clay", "salt", "iron", "gold", "silver", "lead", "tin",
    "bank", "hill", "peak", "bay", "port", "fort", "park", "road", "wood",
    "field", "house", "hall", "wall", "gate", "well", "spring", "summer", "winter",
    "autumn", "part", "form", "type", "kind", "sort", "name", "note", "list",
    "book", "page", "plate", "table", "index", "group", "class", "order",
    "genus", "flora", "fauna", "paper", "study", "check", "guide", "atlas",
    "alga", "fungi", "moss", "fern", "palm", "pine", "oak", "fig", "pea", "bean",
    "tea", "rice", "corn", "oats", "rye", "flax", "hemp", "jute", "sage", "mint",
    "rue", "ash", "elm", "yew", "fir", "box", "ivy", "bay", "gum",
    "cassis", "chama", "cygnus", "daphnia", "hyena", "hydra", "ibis", "leo",
    "lynx", "meles", "mustela", "mytilus", "ostrea", "otus", "ovis", "pavo",
    "perca", "phoca", "pulex", "salmo", "scolopax", "sorex", "sturnus", "talpa",
    "tetrao", "tringa", "ursus", "vanellus", "vespa", "vulpes",
    "blume", "brown", "don", "gray", "hance", "hooker", "linnaeus", "loureiro",
    "merrill", "smith", "swartz", "thunberg", "wallich", "wilson",
    "crinum", # unmistakable plant
}
AMBIGUOUS_STANDALONE_GENERA.discard("crinum")

# PowerShell single-language WinRT OCR helper for the 2 image-only PDFs (11 pages total)
PS_EN_OCR_WORKER = r"""
param(
    [string]$PdfPath,
    [int]$RenderWidth = 2200,
    [string]$OutJsonPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
[void][Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]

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

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($PdfPath)) ([Windows.Storage.StorageFile])
$doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$engEn = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))

$pagesOut = New-Object System.Collections.ArrayList
for ($p = 0; $p -lt $doc.PageCount; $p++) {
    $page = $doc.GetPage([uint32]$p)
    $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $opt = [Windows.Data.Pdf.PdfPageRenderOptions]::new()
    $opt.DestinationWidth = [uint32]$RenderWidth
    AwaitAction ($page.RenderToStreamAsync($stream, $opt))
    $stream.Seek(0)
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $sb = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $ocr = Await ($engEn.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult])
    $lines = New-Object System.Collections.ArrayList
    foreach ($ln in $ocr.Lines) {
        if ($ln.Words.Count -eq 0) { continue }
        $minX = 999999; $minY = 999999
        foreach ($w in $ln.Words) {
            if ($w.BoundingRect.X -lt $minX) { $minX = $w.BoundingRect.X }
            if ($w.BoundingRect.Y -lt $minY) { $minY = $w.BoundingRect.Y }
        }
        [void]$lines.Add(@($ln.Text, [int]$minX, [int]$minY))
    }
    [void]$pagesOut.Add($lines)
    $sb.Dispose()
    $stream.Dispose()
    $page.Dispose()
}
$json = $pagesOut | ConvertTo-Json -Depth 5 -Compress
[System.IO.File]::WriteAllText($OutJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
"""


def _run_winrt_en_ocr(pdf_path: Path) -> list[list[list[Any]]]:
    with tempfile.TemporaryDirectory() as td:
        ps1 = Path(td) / "ocr_en.ps1"
        out_json = Path(td) / "out.json"
        ps1.write_text(PS_EN_OCR_WORKER, encoding="utf-8")
        cmd = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ps1),
            "-PdfPath", str(pdf_path.resolve()),
            "-RenderWidth", "2200",
            "-OutJsonPath", str(out_json),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode != 0:
            raise RuntimeError(f"WinRT OCR failed for {pdf_path.name}: {res.stderr[:300]}")
        return json.loads(out_json.read_text(encoding="utf-8"))


def _load_ocr_cache() -> dict[str, Any]:
    if OCR_CACHE_PATH.exists():
        try:
            return json.loads(OCR_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_ocr_cache(cache: dict[str, Any]) -> None:
    OCR_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


_BT_RE = re.compile(rb"BT(.*?)ET", re.S)
_TD_RE = re.compile(rb"([\d.+-]+)\s+([\d.+-]+)\s+T[dD]")
_TM_RE = re.compile(rb"[\d.+-]+\s+[\d.+-]+\s+[\d.+-]+\s+[\d.+-]+\s+([\d.+-]+)\s+([\d.+-]+)\s+Tm")
_TJ_LIT_RE = re.compile(rb"\(((?:\\.|[^\\)])*)\)\s*Tj")


def _get_page_stream_safe(pdf: PurePdfReader, pobj: int) -> bytes:
    st = pdf.get_page_contents(pobj) or b""
    if st:
        return st
    raw = pdf.get_obj(pobj)
    parts = []
    for mc in re.finditer(rb"/Contents\s+(\d+)\s+\d+\s+R", raw):
        ob = pdf.get_obj(int(mc.group(1)))
        si = ob.find(b"stream")
        if si < 0:
            continue
        pos = si + 6
        if ob[pos:pos + 2] == b"\r\n":
            pos += 2
        elif ob[pos:pos + 1] in (b"\n", b"\r"):
            pos += 1
        ml = re.search(rb"/Length\s+(\d+)", ob[:si])
        chunk = ob[pos:pos + int(ml.group(1))] if ml else ob[pos:ob.rfind(b"endstream")]
        if b"/FlateDecode" in ob[:si]:
            try:
                chunk = zlib.decompress(chunk)
            except Exception:
                try:
                    chunk = zlib.decompress(chunk.rstrip(b"\r\n"))
                except Exception:
                    continue
        parts.append(chunk)
    return b"\n".join(parts)


def _clean_ocr_line(s: str) -> str:
    # Remove non-printable control chars and Private Use Area garbage
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\uf000-\uf8ff\ufffd]", "", s)
    s = s.replace("\u00a0", " ")
    # Normalize common cp1252 OCR artifacts
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2022", "·")
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _lines_to_paragraphs(page_lines: list[tuple[float, float, str]], y_increases_down: bool = False) -> str:
    """Reconstruct readable paragraphs from positioned lines on a single page."""
    if not page_lines:
        return ""
    # Sort top-to-bottom, left-to-right
    if y_increases_down:
        ordered = sorted(page_lines, key=lambda t: (round(t[1] / 6.0), t[0]))
    else:
        ordered = sorted(page_lines, key=lambda t: (-round(t[1] / 3.0), t[0]))

    # Merge fragments sitting on the exact same visual line (e.g. two columns / split line)
    merged: list[tuple[float, float, str]] = []
    tol = 10.0 if y_increases_down else 4.0
    for x, y, txt in ordered:
        if not txt:
            continue
        if merged and abs(merged[-1][1] - y) <= tol:
            px, py, ptxt = merged[-1]
            merged[-1] = (px, py, (ptxt + " " + txt).strip())
        else:
            merged.append((x, y, txt))

    if not merged:
        return ""

    # Compute median line step and left margin for paragraph detection
    dys = []
    xs = []
    for i, (x, y, txt) in enumerate(merged):
        if len(txt) >= 25:
            xs.append(x)
        if i > 0:
            dy = (y - merged[i - 1][1]) if y_increases_down else (merged[i - 1][1] - y)
            if 5.0 <= dy <= 60.0:
                dys.append(dy)
    med_dy = sorted(dys)[len(dys) // 2] if dys else (32.0 if y_increases_down else 14.0)
    left_x = sorted(xs)[max(0, int(len(xs) * 0.2))] if xs else merged[0][0]
    indent_thresh = 28.0 if y_increases_down else 14.0

    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if not buf:
            return
        joined = ""
        for part in buf:
            if not joined:
                joined = part
            elif joined.endswith("-") and not joined.endswith("--") and re.match(r"^[a-z]", part):
                joined = joined[:-1] + part
            else:
                joined += " " + part
        joined = re.sub(r"\s{2,}", " ", joined).strip()
        if joined:
            paras.append(joined)
        buf.clear()

    prev_y = None
    prev_len = 0
    for x, y, txt in merged:
        # Skip pure running page number like "[ 17 ]" or "18" at very top
        if prev_y is None and re.fullmatch(r"\[?\s*\d{1,3}\s*\]?\s*[·•*]?", txt):
            prev_y = y
            continue
        new_para = False
        if prev_y is not None:
            dy = (y - prev_y) if y_increases_down else (prev_y - y)
            if dy > med_dy * 1.55:
                new_para = True
            elif (x - left_x) >= indent_thresh and len(txt) >= 15 and prev_len > 0:
                # Indented start of a new paragraph
                if buf and re.search(r"[.!?:\"')\]—–]$", buf[-1]):
                    new_para = True
                elif dy > med_dy * 1.15:
                    new_para = True
            elif txt.isupper() and 4 <= len(txt) <= 75 and not re.fullmatch(r"[IVXLCDM.\s\d]+", txt):
                new_para = True
        if new_para:
            flush()
        buf.append(txt)
        prev_y = y
        prev_len = len(txt)
    flush()
    return "\n\n".join(paras)


def extract_pdf_article(pdf_path: Path, rel_key: str, ocr_cache: dict[str, Any]) -> tuple[int, str, bool]:
    """Returns (page_count, clean_full_text, used_ocr)."""
    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        n_pages = len(pages)
        page_texts: list[str] = []
        raw_char_count = 0

        for pobj in pages:
            st = _get_page_stream_safe(pdf, pobj)
            if not st:
                continue
            plines: list[tuple[float, float, str]] = []
            for bm in _BT_RE.finditer(st):
                blk = bm.group(1)
                lits = [unescape_pdf_lit(m.group(1)).decode("cp1252", "replace") for m in _TJ_LIT_RE.finditer(blk)]
                if not lits:
                    continue
                txt = _clean_ocr_line("".join(lits))
                if not txt:
                    continue
                raw_char_count += len(txt)
                x, y = 0.0, 0.0
                mt = _TD_RE.search(blk)
                if mt:
                    x, y = float(mt.group(1)), float(mt.group(2))
                else:
                    mm = _TM_RE.search(blk)
                    if mm:
                        x, y = float(mm.group(1)), float(mm.group(2))
                plines.append((x, y, txt))
            if plines:
                ptxt = _lines_to_paragraphs(plines, y_increases_down=False)
                if ptxt:
                    page_texts.append(ptxt)

    if raw_char_count >= 40:
        return n_pages, "\n\n".join(page_texts).strip(), False

    # Fallback: Windows WinRT en-US OCR (cached permanently in gitignored Reference/.hknat_ocr_cache.json)
    cached = ocr_cache.get(rel_key)
    if cached is None:
        print(f"  [WinRT en-US OCR fallback] {rel_key} ({n_pages} pp.)...")
        cached = _run_winrt_en_ocr(pdf_path)
        ocr_cache[rel_key] = cached
        _save_ocr_cache(ocr_cache)

    # Handle PowerShell ConvertTo-Json unwrapping a 1-page list into [[text, x, y], ...]
    pages_list = cached
    if isinstance(pages_list, list) and pages_list and isinstance(pages_list[0], list) and len(pages_list[0]) == 3 and isinstance(pages_list[0][0], str):
        pages_list = [pages_list]

    ocr_pages: list[str] = []
    for plines_raw in pages_list:
        if not isinstance(plines_raw, list):
            continue
        plines = []
        for item in plines_raw:
            if isinstance(item, list) and len(item) >= 3:
                txt = _clean_ocr_line(str(item[0]))
                if txt:
                    plines.append((float(item[1]), float(item[2]), txt))
        if plines:
            ptxt = _lines_to_paragraphs(plines, y_increases_down=True)
            if ptxt:
                ocr_pages.append(ptxt)
    return n_pages, "\n\n".join(ocr_pages).strip(), True


def parse_issue_folder(folder_name: str) -> dict[str, Any]:
    """Parse chronological metadata from issue directory name."""
    m_sup = re.match(r"^Vol\.\s*Supplement\s+No\.\s*(\d+)\s*\((\d{4})\s+([A-Za-z]+)\)", folder_name)
    if m_sup:
        sup_no = int(m_sup.group(1))
        year = int(m_sup.group(2))
        mon = m_sup.group(3)
        return {
            "id": f"sup_{sup_no}",
            "sortKey": (1, sup_no, 0),
            "vol": "Supplement",
            "no": str(sup_no),
            "label": f"Supplement No. {sup_no}",
            "year": year,
            "date": f"{year} {mon}",
            "isSup": True,
        }
    m_vol = re.match(r"^Vol\.\s*(\d+)\s+No\.\s*([\d&]+)\s*\((\d{4})\s+([A-Za-z]+)\)", folder_name)
    if m_vol:
        vol = int(m_vol.group(1))
        no_str = m_vol.group(2)
        first_no = int(re.match(r"\d+", no_str).group(0))
        year = int(m_vol.group(3))
        mon = m_vol.group(4)
        return {
            "id": f"v{vol}_n{no_str.replace('&', '_')}",
            "sortKey": (0, vol, first_no),
            "vol": str(vol),
            "no": no_str,
            "label": f"Vol. {vol} No. {no_str}",
            "year": year,
            "date": f"{year} {mon}",
            "isSup": False,
        }
    return {
        "id": re.sub(r"\W+", "_", folder_name.lower()).strip("_"),
        "sortKey": (2, 0, 0),
        "vol": "",
        "no": "",
        "label": folder_name,
        "year": 0,
        "date": "",
        "isSup": False,
    }


def parse_article_filename(fname: str) -> tuple[int, str]:
    stem = fname[:-4] if fname.lower().endswith(".pdf") else fname
    m = re.match(r"^(\d+)\.\s*(.+)$", stem)
    if m:
        num = int(m.group(1))
        title = m.group(2).strip()
    else:
        num = 999
        title = stem.strip()
    # Tidy occasional filename spacing typos (keep faithful)
    title = re.sub(r",(?=[A-Za-z])", ", ", title)
    title = re.sub(r"\s{2,}", " ", title).strip()
    return num, title


# Topic classification rules (title-first, then text fallback)
_TITLE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("botany", re.compile(
        r"\b(botany|botanical|flora|orchid|orchidaceae|fern|ferns|filices|pteridophyt|"
        r"shrub|shrubs|tree|trees|flower|flowers|flowering|plant|plants|bamboo|bamboos|"
        r"moss|mosses|bryophyt|algae|alga|fungus|fungi|mushroom|lichen|camellia|rhododendron|"
        r"ficus|bauhinia|iris|lily|lilies|palm|palms|grass|grasses|sedge|vegetable|vegetables|"
        r"fruit|fruits|garden|gardening|forestry|timber|wood|woods|herbarium|herbal|medicinal|"
        r"diatom|seaweed|mangrove|pine|pinus|oak|quercus|banyan|lotus|tea|rice|lychee|litchi|"
        r"citrus|orange|pomelo|banana|ginger|aleuritopteris|alcuritoperis|polypodi|dryopteris|"
        r"adiantum|asplenium|gleichenia|lycopodium|selaginella|ginkgo|cycas|pandanus|"
        r"compositae|gramineae|leguminosae|rubiaceae|lauraceae|theaceae|moraceae|araceae|"
        r"scrophulariaceae|verbenaceae|euphorbiaceae|apocynaceae|asclepiadaceae|melastomataceae|"
        r"coniferae|gymnosperm|angiosperm|epiphyte|parasitic plant|pitcher plant|nepenthes|"
        r"sundew|drosera|rafflesia|balanophora|cuscuta|loranthus|viscum|strangler|climber|vine)\b",
        re.I,
    )),
    ("birds", re.compile(
        r"\b(bird|birds|avian|ornitholog|starling|mynah|owl|owls|eagle|eagles|hawk|hawks|"
        r"kite|falcon|osprey|vulture|heron|egret|bittern|kingfisher|cuckoo|thrush|warbler|"
        r"bulbul|barbet|duck|ducks|teal|goose|geese|gull|gulls|tern|terns|plover|snipe|"
        r"sandpiper|curlew|pigeon|dove|pheasant|quail|francolin|woodpecker|swallow|swift|"
        r"flycatcher|sunbird|white-eye|sparrow|finch|bunting|crow|magpie|jay|shrike|drongo|"
        r"oriole|pipit|wagtail|wren|babbler|tit|nuthatch|robin|redstart|chat|stonechat|"
        r"minivet|cuckoo-shrike|weaver|munia|waxbill|hoopoe|nightjar|bee-eater|roller|"
        r"hornbill|pitta|crake|rail|coot|moorhen|jacana|grebe|cormorant|pelican|petrel|"
        r"shearwater|albatross|gannet|booby|frigate|stork|ibis|spoonbill|crane|bustard|"
        r"migration|nesting|nest|plumage|avifauna|egg|eggs|fowling|game-bird)\b",
        re.I,
    )),
    ("fishes", re.compile(
        r"\b(fish|fishes|ichthyol|shark|sharks|ray|rays|skate|eel|eels|carp|perch|goby|gobies|"
        r"blenny|catfish|herring|mackerel|tuna|flounder|sole|mullet|snapper|grouper|bream|"
        r"seahorse|pipefish|puffer|triggerfish|mudskipper|fowler|marine|crustacea|crustacean|"
        r"crab|crabs|shrimp|prawn|lobster|barnacle|mollusc|mollusk|shell|shells|snail|slug|"
        r"bivalve|oyster|clam|mussel|squid|cuttlefish|octopus|coral|corals|anemone|jellyfish|"
        r"medusa|hydroid|sponge|sponges|echinoderm|starfish|brittle-star|sea-urchin|holothurian|"
        r"sea-cucumber|polychaete|worm|worms|plankton|copepod|amphipod|isopod|brachiopod|"
        r"ascidian|tunicate|bryozoa|fishery|fisheries|fishing|aquarium|littoral|intertidal)\b",
        re.I,
    )),
    ("insects", re.compile(
        r"\b(insect|insects|entomolog|butterfly|butterflies|moth|moths|lepidoptera|rhopalocera|"
        r"heterocera|beetle|beetles|coleoptera|hymenoptera|diptera|hemiptera|homoptera|heteroptera|"
        r"odonata|dragonfly|dragonflies|damselfly|cicada|cicadas|ant|ants|bee|bees|wasp|wasps|"
        r"hornet|termite|termites|mosquito|mosquitoes|anopheles|culex|aedes|fly|flies|midge|"
        r"locust|grasshopper|cricket|katydid|mantis|mantids|stick-insect|phasmid|cockroach|"
        r"earwig|thrips|aphid|scale-insect|bug|bugs|lantern-fly|caterpillar|larva|larvae|pupa|"
        r"cocoon|spider|spiders|arachnid|scorpion|centipede|millipede|myriapod|mite|tick)\b",
        re.I,
    )),
    ("herps_mammals", re.compile(
        r"\b(snake|snakes|serpent|viper|cobra|krait|python|lizard|lizards|gecko|skink|agama|"
        r"turtle|turtles|tortoise|terrapin|amphibian|amphibians|frog|frogs|toad|toads|newt|"
        r"salamander|reptile|reptiles|herpetol|mammal|mammals|mammalia|tiger|tigress|leopard|"
        r"panther|cat|wildcat|deer|muntjac|boar|pig|pangolin|bat|bats|rat|rats|mouse|mice|"
        r"shrew|mole|squirrel|monkey|macaque|otter|civet|fox|mongoose|badger|ferret|porcupine|"
        r"hare|rabbit|whale|dolphin|porpoise|dugong|cetacean|buffalo|ox|cow|dog|wolf)\b",
        re.I,
    )),
]


def classify_topic(title: str, matched_plant_count: int, text_head: str) -> str:
    for topic, pat in _TITLE_RULES:
        if pat.search(title):
            return topic
    t_low = title.lower()
    if any(k in t_low for k in (
        "editorial", "book review", "review", "climatolog", "meteorolog", "weather",
        "typhoon", "rainfall", "geolog", "mineral", "archaeolog", "prehistor",
        "paleolith", "palaeolith", "neolith", "pottery", "lamma", "lantau", "lantao",
        "correspondence", "obituary", "index", "errata", "erratum", "title page",
        "astronomy", "eclipse", "earthquake", "history", "legend", "folklore",
    )):
        return "general"
    # "Notes and Comments" or generic title: check if primarily botanical
    if matched_plant_count >= 5:
        return "botany"
    # Check opening text for strong signal if title was generic
    for topic, pat in _TITLE_RULES:
        hits = len(pat.findall(text_head[:1500]))
        if hits >= 4:
            return topic
    return "general"


class HkPlantMatcher:
    """High-precision bidirectional matcher against HK Flora families, genera, and species."""

    def __init__(
        self,
        families: list[dict[str, Any]],
        genera: list[dict[str, Any]],
        species: list[dict[str, Any]],
    ) -> None:
        self.fam_by_id = {f["id"]: f for f in families}
        self.gen_by_id = {g["id"]: g for g in genera}
        self.sp_by_id = {s["id"]: s for s in species}

        def _is_hk(rec: dict[str, Any]) -> bool:
            if "isHK" in rec:
                return bool(rec["isHK"])
            return bool(rec.get("hk", 1))

        def _fam_id(rec: dict[str, Any]) -> str:
            return rec.get("familyId") or rec.get("famId") or rec.get("fid") or ""

        def _gen_id(rec: dict[str, Any]) -> str:
            return rec.get("genusId") or rec.get("genId") or rec.get("gid") or ""

        # 1. Family lookup (lowercase sci name -> list[fid], prefer HK families)
        self.fam_name_to_ids: dict[str, list[str]] = defaultdict(list)
        for f in families:
            if not _is_hk(f):
                continue
            sci = (f.get("sci") or "").strip().lower()
            if sci and len(sci) >= 5:
                if f["id"] not in self.fam_name_to_ids[sci]:
                    self.fam_name_to_ids[sci].append(f["id"])
            apg = (f.get("apg") or f.get("apgFamily") or "").strip().lower()
            if apg and len(apg) >= 5 and apg != sci:
                if f["id"] not in self.fam_name_to_ids[apg]:
                    self.fam_name_to_ids[apg].append(f["id"])

        for alias, targets in HIST_FAMILY_ALIASES.items():
            for tgt in targets:
                if tgt in self.fam_name_to_ids:
                    for fid in self.fam_name_to_ids[tgt]:
                        if fid not in self.fam_name_to_ids[alias]:
                            self.fam_name_to_ids[alias].append(fid)

        # 2. Genus lookup (HK genera only; fast O(1) dict lookup instead of huge regex!)
        self.gen_name_to_id: dict[str, str] = {}
        self.gen_id_to_fam: dict[str, str] = {}
        self.safe_genera_set: set[str] = set()
        for g in genera:
            if not _is_hk(g):
                continue
            sci = (g.get("sci") or "").strip()
            if not sci or not re.fullmatch(r"[A-Z][a-z]{2,}", sci):
                continue
            low = sci.lower()
            if low not in self.gen_name_to_id:
                self.gen_name_to_id[low] = g["id"]
                self.gen_id_to_fam[g["id"]] = _fam_id(g)
                if low not in AMBIGUOUS_STANDALONE_GENERA and len(low) >= 4:
                    self.safe_genera_set.add(low)

        # 3. Species binomial lookup (`genus epithet` -> sid), including synonyms!
        self.binom_to_sid: dict[tuple[str, str], str] = {}
        self.sp_id_to_gen: dict[str, str] = {}
        self.sp_id_to_fam: dict[str, str] = {}
        # First pass: canonical sci names take priority
        for s in species:
            if not _is_hk(s):
                continue
            sid = s["id"]
            self.sp_id_to_gen[sid] = _gen_id(s)
            self.sp_id_to_fam[sid] = _fam_id(s)
            sci = (s.get("sciShort") or s.get("sci") or "").strip()
            parts = re.findall(r"[A-Za-z][a-z\-]+", sci)
            if len(parts) >= 2:
                g_low, e_low = parts[0].lower(), parts[1].lower()
                if len(g_low) >= 3 and len(e_low) >= 3:
                    self.binom_to_sid.setdefault((g_low, e_low), sid)
        # Second pass: synonyms
        for s in species:
            if not _is_hk(s):
                continue
            sid = s["id"]
            syns = s.get("synonyms") or s.get("syns") or []
            for syn in syns:
                parts = re.findall(r"[A-Za-z][a-z\-]+", str(syn))
                if len(parts) >= 2:
                    g_low, e_low = parts[0].lower(), parts[1].lower()
                    if len(g_low) >= 3 and len(e_low) >= 3:
                        self.binom_to_sid.setdefault((g_low, e_low), sid)

        # Fast single-pass scanners:
        # 1) Single capitalized/family word scanner (O(1) dict check for both families & safe genera!)
        self.word_scan_re = re.compile(r"\b([A-Za-z][a-z]{3,28})\b")
        # 2) Binomial scanner allowing 1930s capitalized personal epithets (e.g. `Rhododendron Westlandii`)
        self.binom_scan_re = re.compile(r"\b([A-Z][a-z]{2,24})\s+([A-Za-z][a-z\-]{2,24})\b")
        # 3) Abbreviated binomial scanner (`R. simsii`)
        self.abbr_binom_re = re.compile(r"\b([A-Z])\.\s*([A-Za-z][a-z\-]{2,24})\b")

    @staticmethod
    def _make_snippet(text: str, start: int, end: int, radius: int = 62) -> str:
        s = max(0, start - radius)
        e = min(len(text), end + radius)
        # Snap to word boundary cleanly
        if s > 0:
            sp = text.find(" ", s, start)
            if sp != -1 and sp < start:
                s = sp + 1
        if e < len(text):
            sp = text.rfind(" ", end, e)
            if sp != -1 and sp > end:
                e = sp
        snip = text[s:e].replace("\n", " ").strip()
        snip = re.sub(r"\s{2,}", " ", snip)
        if s > 0:
            snip = "…" + snip
        if e < len(text):
            snip = snip + "…"
        return snip

    def match_article(self, title: str, text: str) -> tuple[dict[str, list[str]], dict[str, dict[str, str]]]:
        """
        Returns:
          taxa: {"f": [fids], "g": [gids], "s": [sids]}
          snips: {"f": {fid: snip}, "g": {gid: snip}, "s": {sid: snip}}
        """
        combined = f"{title}\n\n{text}"
        f_snips: dict[str, str] = {}
        g_snips: dict[str, str] = {}
        s_snips: dict[str, str] = {}

        # A & C. Fast single-pass O(1) dict scan for Families (case-insensitive) & Safe Genera (Capitalized)
        seen_full_genera: dict[str, list[str]] = defaultdict(list)  # initial -> [genus_low]
        for m in self.word_scan_re.finditer(combined):
            w = m.group(1)
            low = w.lower()
            if low in self.fam_name_to_ids:
                for fid in self.fam_name_to_ids[low]:
                    if fid not in f_snips:
                        f_snips[fid] = self._make_snippet(combined, m.start(), m.end())
            if w[0].isupper() and low in self.safe_genera_set:
                gid = self.gen_name_to_id[low]
                init = w[0]
                if low not in seen_full_genera[init]:
                    seen_full_genera[init].append(low)
                if gid not in g_snips:
                    g_snips[gid] = self._make_snippet(combined, m.start(), m.end())

        # B. Full species binomial matches (including synonyms & 1930s capitalized personal epithets)
        for m in self.binom_scan_re.finditer(combined):
            g_low = m.group(1).lower()
            e_low = m.group(2).lower()
            if g_low in self.gen_name_to_id:
                init = m.group(1)[0]
                if g_low not in seen_full_genera[init]:
                    seen_full_genera[init].append(g_low)
            sid = self.binom_to_sid.get((g_low, e_low))
            if sid:
                if sid not in s_snips:
                    s_snips[sid] = self._make_snippet(combined, m.start(), m.end())
                gid = self.sp_id_to_gen.get(sid, "")
                if gid and gid not in g_snips:
                    g_snips[gid] = self._make_snippet(combined, m.start(), m.end())

        # D. Abbreviated binomials (`R. simsii`) ONLY when full genus (`Rhododendron`) was already seen in this article!
        if seen_full_genera:
            for m in self.abbr_binom_re.finditer(combined):
                init = m.group(1)
                e_low = m.group(2).lower()
                cand_genera = seen_full_genera.get(init)
                if not cand_genera:
                    continue
                hits = []
                for g_low in cand_genera:
                    sid = self.binom_to_sid.get((g_low, e_low))
                    if sid:
                        hits.append(sid)
                if len(set(hits)) == 1:
                    sid = hits[0]
                    if sid not in s_snips:
                        s_snips[sid] = self._make_snippet(combined, m.start(), m.end())
                    gid = self.sp_id_to_gen.get(sid, "")
                    if gid and gid not in g_snips:
                        g_snips[gid] = self._make_snippet(combined, m.start(), m.end())

        # E. Promote family if >= 2 distinct species/genera of that family are matched in this article
        fam_votes: Counter[str] = Counter()
        fam_first_snip: dict[str, str] = {}
        for sid, snip in s_snips.items():
            fid = self.sp_id_to_fam.get(sid, "")
            if fid:
                fam_votes[fid] += 1
                fam_first_snip.setdefault(fid, snip)
        for gid, snip in g_snips.items():
            fid = self.gen_id_to_fam.get(gid, "")
            if fid:
                fam_votes[fid] += 1
                fam_first_snip.setdefault(fid, snip)
        for fid, cnt in fam_votes.items():
            if cnt >= 2 and fid not in f_snips and fid in self.fam_by_id:
                f_snips[fid] = fam_first_snip[fid]

        taxa = {
            "f": sorted(f_snips.keys()),
            "g": sorted(g_snips.keys()),
            "s": sorted(s_snips.keys()),
        }
        snips = {"f": f_snips, "g": g_snips, "s": s_snips}
        return taxa, snips


def parse_hk_naturalist(
    families: list[dict[str, Any]],
    genera: list[dict[str, Any]],
    species: list[dict[str, Any]],
    hknat_dir: Path = HKNAT_DIR,
) -> dict[str, Any]:
    t0 = time.time()
    if not hknat_dir.exists():
        raise FileNotFoundError(f"Missing folder: {hknat_dir}")

    matcher = HkPlantMatcher(families, genera, species)
    ocr_cache = _load_ocr_cache()

    issue_dirs = [d for d in hknat_dir.iterdir() if d.is_dir()]
    parsed_dirs = [(parse_issue_folder(d.name), d) for d in issue_dirs]
    parsed_dirs.sort(key=lambda pair: pair[0]["sortKey"])

    issues_out: list[dict[str, Any]] = []
    articles_out: list[dict[str, Any]] = []
    taxon_index: dict[str, dict[str, list[dict[str, str]]]] = {"f": defaultdict(list), "g": defaultdict(list), "s": defaultdict(list)}

    topic_counts: Counter[str] = Counter()
    total_pages = 0
    total_words = 0
    ocr_articles = 0
    empty_articles = 0

    for issue_idx, (imeta, idir) in enumerate(parsed_dirs):
        pdfs = [p for p in idir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"]
        pdf_entries = [(parse_article_filename(p.name), p) for p in pdfs]
        pdf_entries.sort(key=lambda pair: (pair[0][0], pair[0][1].lower()))

        art_ids: list[str] = []
        for (art_num, art_title), pdf_path in pdf_entries:
            rel_key = f"{idir.name}/{pdf_path.name}"
            pages_n, full_text, used_ocr = extract_pdf_article(pdf_path, rel_key, ocr_cache)
            if used_ocr:
                ocr_articles += 1
            if not full_text:
                empty_articles += 1

            total_pages += pages_n
            wc = len(full_text.split())
            total_words += wc

            aid = f"{imeta['id']}_a{art_num:02d}"
            # Ensure unique ID even if two PDFs share a number prefix
            if any(a["id"] == aid for a in articles_out):
                suffix = 2
                while any(a["id"] == f"{aid}_{suffix}" for a in articles_out):
                    suffix += 1
                aid = f"{aid}_{suffix}"

            taxa, snips = matcher.match_article(art_title, full_text)
            n_taxa = len(taxa["f"]) + len(taxa["g"]) + len(taxa["s"])
            topic = classify_topic(art_title, n_taxa, full_text)

            # For clearly zoological articles (birds, fishes, insects, herps_mammals),
            # prune standalone genera that weren't backed by a species binomial or family
            # unless the article has >= 2 botanical family/species mentions, keeping precision super crisp!
            if topic in ("birds", "fishes", "insects", "herps_mammals") and len(taxa["s"]) == 0 and len(taxa["f"]) == 0:
                # Keep only very unmistakable botanical genera (>= 6 chars) if mentioned >= 2 times, else drop noise
                kept_g = []
                for gid in taxa["g"]:
                    gsci = matcher.gen_by_id.get(gid, {}).get("sci", "")
                    if len(gsci) >= 7 and len(re.findall(r"\b" + re.escape(gsci) + r"\b", full_text)) >= 2:
                        kept_g.append(gid)
                taxa["g"] = kept_g
                snips["g"] = {gid: snips["g"][gid] for gid in kept_g}

            topic_counts[topic] += 1

            # Register reverse taxon -> article links with concise context snippets
            for rank in ("f", "g", "s"):
                for tid in taxa[rank]:
                    taxon_index[rank][tid].append({
                        "a": aid,
                        "q": snips[rank].get(tid, ""),
                    })

            art_rec = {
                "id": aid,
                "ii": issue_idx,
                "num": art_num,
                "t": art_title,
                "p": pages_n,
                "wc": wc,
                "tp": topic,
                "tx": full_text,
                "f": taxa["f"],
                "g": taxa["g"],
                "s": taxa["s"],
            }
            articles_out.append(art_rec)
            art_ids.append(aid)

        issues_out.append({
            "id": imeta["id"],
            "lb": imeta["label"],
            "vol": imeta["vol"],
            "no": imeta["no"],
            "yr": imeta["year"],
            "dt": imeta["date"],
            "sup": 1 if imeta["isSup"] else 0,
            "n": len(art_ids),
            "arts": art_ids,
        })

    # Convert defaultdicts to plain dicts
    tidx_plain = {
        "f": dict(taxon_index["f"]),
        "g": dict(taxon_index["g"]),
        "s": dict(taxon_index["s"]),
    }

    stats = {
        "issues": len(issues_out),
        "articles": len(articles_out),
        "pages": total_pages,
        "words": total_words,
        "ocrArticles": ocr_articles,
        "emptyArticles": empty_articles,
        "botanyArticles": topic_counts["botany"],
        "topics": dict(topic_counts),
        "linkedFamilies": len(tidx_plain["f"]),
        "linkedGenera": len(tidx_plain["g"]),
        "linkedSpecies": len(tidx_plain["s"]),
        "linkedTaxaTotal": len(tidx_plain["f"]) + len(tidx_plain["g"]) + len(tidx_plain["s"]),
        "totalBacklinks": sum(len(v) for rk in tidx_plain.values() for v in rk.values()),
    }

    elapsed = time.time() - t0
    print(
        f"[hk_naturalist_parser] Parsed {stats['issues']} issues, {stats['articles']} articles "
        f"({stats['pages']} pp., {stats['words']:,} words, OCR={ocr_articles}, empty={empty_articles}) "
        f"in {elapsed:.2f}s | Topics={dict(topic_counts)} | "
        f"Linked HK taxa: {stats['linkedFamilies']}F / {stats['linkedGenera']}G / {stats['linkedSpecies']}S "
        f"({stats['totalBacklinks']} links)"
    )

    return {
        "meta": {
            "title": "The Hong Kong Naturalist",
            "years": "1930–1941",
            "editors": "G. A. C. Herklots & A. H. Crook",
            "note": "A Quarterly Illustrated Journal principally for Hong Kong and South China (Vols. 1–10 & Supplements 1, 2, 3, 6). Full text archived from HKU Libraries digital edition.",
        },
        "stats": stats,
        "issues": issues_out,
        "articles": articles_out,
        "taxonIndex": tidx_plain,
    }


if __name__ == "__main__":
    data_dir = ROOT_DIR / "app" / "data"
    fams_raw = json.loads((data_dir / "families.json").read_text(encoding="utf-8"))
    gens_raw = json.loads((data_dir / "genera.json").read_text(encoding="utf-8"))
    fams = list(fams_raw.values()) if isinstance(fams_raw, dict) else fams_raw
    gens = list(gens_raw.values()) if isinstance(gens_raw, dict) else gens_raw
    sps = []
    for p in sorted((data_dir / "species_chunks").glob("sp_*.json")):
        raw = json.loads(p.read_text(encoding="utf-8"))
        sps.extend(list(raw.values()) if isinstance(raw, dict) else raw)

    res = parse_hk_naturalist(fams, gens, sps)
    raw_bytes = json.dumps(res, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gz_bytes = zlib.compress(raw_bytes, 9)
    print(f"JSON raw: {len(raw_bytes)/1024/1024:.2f} MB | zlib-9: {len(gz_bytes)/1024/1024:.2f} MB")

    # Spot-check top botany articles and linked families/species
    bot_arts = [a for a in res["articles"] if a["tp"] == "botany"]
    bot_arts_sorted = sorted(bot_arts, key=lambda a: len(a["s"]) + len(a["g"]), reverse=True)
    print("\nTop 10 richest HK-plant-linked botany articles:")
    for a in bot_arts_sorted[:10]:
        iss = res["issues"][a["ii"]]
        print(f"  {iss['lb']} ({iss['dt']}) | {a['t'][:55]} | {len(a['f'])}F {len(a['g'])}G {len(a['s'])}S | {a['wc']}w")

    # Spot-check Orchidaceae & Rhododendron & Ficus
    tidx = res["taxonIndex"]
    for rk, tid, lbl in [
        ("f", "F_orchidaceae", "Orchidaceae"),
        ("g", "G_rhododendron", "Rhododendron"),
        ("g", "G_ficus", "Ficus"),
    ]:
        links = tidx[rk].get(tid, [])
        print(f"\nBacklinks for {lbl} ({tid}): {len(links)} articles")
        for lk in links[:3]:
            print(f"  -> {lk['a']}: {lk['q'][:110]}")
