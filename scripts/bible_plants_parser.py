#!/usr/bin/env python3
"""
《A Dictionary of Bible Plants》(Lytton John Musselman, Cambridge Univ. Press, 2012)
Pure Python Standard-Library Vector PDF Compiler
==================================================================================
Zero OCR, zero external dependencies. Decodes Palatino `/Encoding /Differences`
(restoring `0x1E = fi`, `0x1F = fl` ligatures cleanly) and uses exact typographic
rules (sz=10.0 Bold entry heading, sz=9.0 Scripture/Hebrew/Greek quote block,
sz=9.5 two-column body essay, skipping sz=7.5 photo captions and running headers).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, clean_text, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "A Dictionary of Bible Plants.pdf"

# Exact A-Z dictionary body: PDF pages 28..163 (book pp. 15..150, Acacia .. Wormwood)
BODY_START_PAGE = 28
BODY_END_PAGE = 163

# Palatino-Roman /Encoding /Differences starting at byte 19 (verified from PDF object)
_PALATINO_DIFF = {
    19: "Ł", 20: "ł", 21: "−", 22: "⁄", 23: "˘", 24: "ˇ",
    25: "ı", 26: "˙", 27: "˝", 28: "˛", 29: "˚",
    30: "fi", 31: "fl",
}

_OP_RE = re.compile(
    rb"(/([A-Za-z0-9_+-]+)\s+([\d.\-]+)\s+Tf"
    rb"|([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+Tm"
    rb"|([\d.\-]+)\s+([\d.\-]+)\s+(T[dD])"
    rb"|([\d.\-]+)\s+TL"
    rb"|(?<![A-Za-z0-9_])(T\*)"
    rb"|\[((?:[^\[\]()\\]|\\.|(?:\((?:\\.|[^\\)])*\)))*?)\]\s*TJ"
    rb"|\(((?:\\.|[^\\)])*)\)\s*Tj)",
    re.S,
)
_TJ_ITEM_RE = re.compile(rb"\(((?:\\.|[^\\)])*)\)|(-?\d+(?:\.\d+)?)")

# Old & New Testament book names for structured Scripture Book tagging & filtering
OT_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth",
    "1 Samuel", "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra",
    "Nehemiah", "Esther", "Job", "Psalms", "Psalm", "Proverbs", "Ecclesiastes",
    "Song of Solomon", "Song of Songs", "Isaiah", "Jeremiah", "Lamentations", "Ezekiel",
    "Daniel", "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk",
    "Zephaniah", "Haggai", "Zechariah", "Malachi",
]
NT_BOOKS = [
    "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians",
    "Galatians", "Ephesians", "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
    "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James", "1 Peter", "2 Peter",
    "1 John", "2 John", "3 John", "Jude", "Revelation",
]
_OT_SET = set(OT_BOOKS)
_NT_SET = set(NT_BOOKS)
_ALL_BOOKS_RE = re.compile(
    r"\b(" + "|".join(re.escape(b) for b in sorted(OT_BOOKS + NT_BOOKS, key=len, reverse=True)) + r")\b"
)


def _decode_bible_bytes(raw: bytes) -> str:
    out: list[str] = []
    for byte in raw:
        if byte in _PALATINO_DIFF:
            out.append(_PALATINO_DIFF[byte])
        elif byte >= 128:
            out.append(bytes([byte]).decode("cp1252", errors="ignore"))
        elif byte >= 32:
            out.append(chr(byte))
    return "".join(out)


def _extract_spans(pdf: PurePdfReader, poid: int) -> list[tuple[float, float, float, str, str]]:
    """Returns list of (x, y, font_size, style, text) where style in {'B', 'I', 'SC', 'R'}."""
    pb = pdf.get_obj(poid)
    _, fnames, _ = pdf.resolve_resources(pb)
    c = pdf.get_page_contents(poid)
    if not c:
        return []

    def style_of(fk: str) -> str:
        fn = fnames.get(fk, "")
        if "Bold" in fn:
            return "B"
        if "Italic" in fn:
            return "I"
        if "SC" in fn:
            return "SC"
        return "R"

    cur_f = ""
    f_sz = 1.0
    sx = sy = 1.0
    x = y = lx = ly = 0.0
    tl = 0.0
    spans: list[tuple[float, float, float, str, str]] = []

    for m in _OP_RE.finditer(c):
        if m.group(2) is not None:
            cur_f = m.group(2).decode("latin1")
            f_sz = float(m.group(3))
        elif m.group(4) is not None:
            sx = float(m.group(4))
            sy = float(m.group(7))
            x = lx = float(m.group(8))
            y = ly = float(m.group(9))
        elif m.group(12) is not None:
            lx += float(m.group(10)) * sx
            ly += float(m.group(11)) * sy
            x, y = lx, ly
            if m.group(12) == b"TD":
                tl = -float(m.group(11))
        elif m.group(13) is not None:
            tl = float(m.group(13))
        elif m.group(14) is not None:
            ly -= tl * sy
            x, y = lx, ly
        elif m.group(15) is not None:
            parts = []
            for im in _TJ_ITEM_RE.finditer(m.group(15)):
                if im.group(1) is not None:
                    parts.append(_decode_bible_bytes(unescape_pdf_lit(im.group(1))))
                elif im.group(2) is not None and float(im.group(2)) < -85:
                    parts.append(" ")
            t = clean_text("".join(parts))
            if t:
                spans.append((x, y, round(abs(f_sz * sy), 1), style_of(cur_f), t))
        elif m.group(16) is not None:
            t = clean_text(_decode_bible_bytes(unescape_pdf_lit(m.group(16))))
            if t:
                spans.append((x, y, round(abs(f_sz * sy), 1), style_of(cur_f), t))

    return spans


def _fix_text(s: str) -> str:
    s = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", r"\1\2", s)
    s = re.sub(r"\s+([,.;:!?\)])", r"\1", s)
    s = re.sub(r"(\(|\[)\s+", r"\1", s)
    s = re.sub(r":(?=\d)", ":", s)
    s = re.sub(r";([A-Za-z])", r"; \1", s)
    s = re.sub(r":\"", ': "', s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def _extract_latin_taxa(sci_header: str, body_text: str) -> tuple[list[str], list[str]]:
    """
    Extract canonical Latin species binomials (e.g. 'Crocus sativus', 'Acacia nilotica', 'Acacia albida')
    and Latin genus names (e.g. 'Crocus', 'Acacia') from the entry's scientific header line (with fallback to intro).
    Expands abbreviated second species like `Acacia nilotica, A. albida` -> `Acacia albida`!
    """
    species_out: list[str] = []
    genera_out: list[str] = []

    stop_words = {
        "and", "other", "species", "see", "also", "various", "genus", "family", "hebrew", "greek",
        "latin", "arabic", "english", "bible", "song", "solomon", "exodus", "genesis", "isaiah",
        "matthew", "luke", "mark", "john", "psalms", "jeremiah", "ezekiel", "numbers", "deuteronomy",
        "proverbs", "leviticus", "joshua", "judges", "samuel", "kings", "chronicles", "corinthians",
        "revelation", "hebrews", "james", "peter", "unknown", "several", "many", "plants", "trees",
        "wild", "field", "garden", "biblical", "ancient", "modern", "egypt", "israel", "syria",
        "lebanon", "jordan", "palestine", "mediterranean", "asia", "africa", "europe",
    }

    def scan_str(src: str):
        last_genus = ""
        # Match full binomial `Genus species` or abbreviated `G. species` or single `Genus`
        for m in re.finditer(r"\b([A-Z][a-z]{2,})\s+([a-z][a-z\-]{2,})\b|\b([A-Z])\.\s*([a-z][a-z\-]{2,})\b", src):
            if m.group(1):
                g, ep = m.group(1), m.group(2)
                if g.lower() in stop_words or ep.lower() in stop_words:
                    continue
                last_genus = g
                bi = f"{g} {ep}"
                if bi not in species_out:
                    species_out.append(bi)
                if g not in genera_out:
                    genera_out.append(g)
            elif m.group(3) and last_genus and last_genus.startswith(m.group(3)):
                ep = m.group(4)
                if ep.lower() not in stop_words:
                    bi = f"{last_genus} {ep}"
                    if bi not in species_out:
                        species_out.append(bi)

        # Also catch standalone Genus names in header (e.g. `Aquilaria`, `Pistacia`, `Quercus spp.`)
        for m in re.finditer(r"\b([A-Z][a-z]{3,})\b", src):
            g = m.group(1)
            if g.lower() not in stop_words and g not in genera_out:
                genera_out.append(g)

    if sci_header:
        scan_str(sci_header)
    # If header had no binomials (e.g. "Various Species" or generic heading), scan first 400 chars of body
    if not genera_out and body_text:
        scan_str(body_text[:400])

    return species_out[:12], genera_out[:10]


def parse_bible_plants(ref_dir: Path = REF_DIR) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    entries: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    def flush():
        nonlocal cur
        if not cur:
            return
        title = clean_text(cur["t"])
        sci_hdr = _fix_text(" ".join(cur["sci_parts"]))
        quote_raw = _fix_text(" ".join(cur["quote_parts"]))
        # Rebuild clean paragraphs
        paras = [_fix_text(" ".join(p)) for p in cur["paras"] if p]
        paras = [p for p in paras if len(p) >= 12]
        body = "\n".join(paras)
        if title and (body or quote_raw):
            sp_list, gen_list = _extract_latin_taxa(sci_hdr, body)
            # Extract original Hebrew/Greek terms & Scripture books from quote_raw + body
            books = []
            for bm in _ALL_BOOKS_RE.finditer(quote_raw + " " + body):
                bn = "Psalms" if bm.group(1) == "Psalm" else ("Song of Solomon" if bm.group(1) == "Song of Songs" else bm.group(1))
                if bn not in books:
                    books.append(bn)
            testaments = []
            if any(b in _OT_SET for b in books):
                testaments.append("OT")
            if any(b in _NT_SET for b in books):
                testaments.append("NT")

            rec: dict[str, Any] = {
                "id": "BP_" + re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_"),
                "t": title,
                "p": cur["p"],
                "sci": sci_hdr,
                "sp": sp_list,
                "gen": gen_list,
                "q": quote_raw,
                "bk": books[:15],
                "tst": testaments,
                "d": body,
            }
            entries.append(rec)
        cur = None

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        end_p = min(BODY_END_PAGE, len(pages))

        for pno in range(BODY_START_PAGE, end_p + 1):
            book_p = pno - 13  # PDF p.28 = book p.15
            spans = _extract_spans(pdf, pages[pno - 1])
            if not spans:
                continue

            # Filter out running headers (y > 655), page footer numbers (y < 38), big letter dividers (sz > 18), and photo captions (sz <= 8.2)
            valid = [
                s for s in spans
                if 38.0 <= s[1] <= 655.0
                and 8.4 <= s[2] <= 14.0
                and not (s[1] < 52.0 and re.fullmatch(r"\d{1,3}", s[4]))
            ]
            if not valid:
                continue

            # Two columns on page: left column (x < 248) then right column (x >= 248; right margin is ~257.7)!
            cols = [
                [s for s in valid if s[0] < 248.0],
                [s for s in valid if s[0] >= 248.0],
            ]

            for col_idx, col_spans in enumerate(cols):
                if not col_spans:
                    continue
                # Group spans into horizontal lines by y (descending top-to-bottom, tol 3.0pt)
                col_spans.sort(key=lambda s: (-round(s[1] / 3.0), s[0]))
                lines: list[list[tuple[float, float, float, str, str]]] = []
                for sp in col_spans:
                    if lines and abs(sp[1] - lines[-1][0][1]) <= 3.2:
                        lines[-1].append(sp)
                    else:
                        lines.append([sp])
                for ln in lines:
                    ln.sort(key=lambda s: s[0])

                col_margin = 54.8 if col_idx == 0 else 257.7
                cand_m = [ln[0][0] for ln in lines if (45.0 <= ln[0][0] <= 62.0 if col_idx == 0 else 250.0 <= ln[0][0] <= 265.0)]
                if cand_m:
                    col_margin = min(cand_m)

                for ln in lines:
                    x0, y0, sz0, st0, t0_txt = ln[0]
                    line_txt = " ".join(s[4] for s in ln).strip()
                    if not line_txt:
                        continue

                    # 1. Detect NEW ENTRY HEADING: starts with Bold sz >= 9.6 at column margin!
                    if st0 == "B" and sz0 >= 9.6 and x0 <= col_margin + 6.0:
                        # Collect leading bold tokens as title, remaining spans on same line as scientific header!
                        title_toks = []
                        sci_toks = []
                        in_title = True
                        for sp in ln:
                            if in_title and sp[3] == "B" and sp[2] >= 9.6:
                                title_toks.append(sp[4])
                            else:
                                in_title = False
                                sci_toks.append(sp[4])
                        cand_title = clean_text(" ".join(title_toks)).rstrip(",;:")
                        if cand_title and len(cand_title) >= 2 and re.search(r"[A-Za-z]{2,}", cand_title):
                            flush()
                            cur = {
                                "t": cand_title,
                                "p": book_p,
                                "sci_parts": sci_toks,
                                "quote_parts": [],
                                "paras": [],
                                "in_hdr": True,
                            }
                            continue

                    if not cur:
                        continue

                    # 2. Scripture / Hebrew / Greek bracketed quote block (sz ≈ 9.0, indented ~9pt)
                    if sz0 <= 9.15:
                        cur["in_hdr"] = False
                        cur["quote_parts"].append(line_txt)
                        continue

                    # 3. Continuation of scientific name header right below Bold heading (before quote/body starts!)
                    if cur["in_hdr"]:
                        # If line starts with `[` or is clearly long body prose, switch out of header
                        if line_txt.startswith("[") or len(line_txt) > 52:
                            cur["in_hdr"] = False
                        else:
                            # Still part of wrapped scientific name line (e.g. "Species", "and Other Species")
                            cur["sci_parts"].append(line_txt)
                            continue

                    # 4. Main essay body line (sz ≈ 9.5): indented x0 >= col_margin + 5.5 starts a NEW paragraph!
                    is_new_para = (x0 >= col_margin + 5.5) or not cur["paras"]
                    if is_new_para:
                        cur["paras"].append([line_txt])
                    else:
                        cur["paras"][-1].append(line_txt)

    flush()
    elapsed = time.time() - t0
    return {
        "version": "1.0",
        "source": "A Dictionary of Bible Plants (Lytton John Musselman, Cambridge Univ. Press, 2012)",
        "stats": {
            "totalEntries": len(entries),
            "withLatin": sum(1 for e in entries if e["sp"] or e["gen"]),
            "withScripture": sum(1 for e in entries if e["q"] or e["bk"]),
            "otEntries": sum(1 for e in entries if "OT" in e["tst"]),
            "ntEntries": sum(1 for e in entries if "NT" in e["tst"]),
            "parseSeconds": round(elapsed, 2),
        },
        "entries": entries,
    }


if __name__ == "__main__":
    res = parse_bible_plants(REF_DIR)
    print("=== A Dictionary of Bible Plants Parsed ===")
    print(json.dumps(res["stats"], ensure_ascii=False, indent=2))
    by_t = {e["t"].lower(): e for e in res["entries"]}
    for k in ("acacia", "aloeswood", "fig", "grape", "pomegranate", "saffron", "sycomore", "wormwood"):
        e = by_t.get(k)
        if e:
            print(f"\n  [{e['t']}] p.{e['p']} sci={e['sci']!r} sp={e['sp']} gen={e['gen']} tst={e['tst']}")
            print(f"    Q: {e['q'][:110]}")
            print(f"    D: {e['d'][:130]}...")
        else:
            print(f"  [MISS] {k}")
    # Check zero ligature dropouts (' rst ', ' eld ', ' g ') & zero PUA/replacement chars
    bad_pua = sum(1 for e in res["entries"] if "\ufffd" in e["d"] or any(0xE000 <= ord(c) <= 0xF8FF for c in e["d"]))
    bad_lig = sum(1 for e in res["entries"] if re.search(r"\b(rst|eld|ower|ax)\b", e["d"]))
    print(f"\nGarbled/PUA: {bad_pua}, Ligature dropouts (rst/eld/ower/ax): {bad_lig}")
    print("All titles:", [e["t"] for e in res["entries"]])
