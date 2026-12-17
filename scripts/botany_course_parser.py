#!/usr/bin/env python3
"""
《Botany for Gardeners》(Brian Capon, Revised Edition, Timber Press, 2005)
Pure Python Standard-Library Vector PDF Compiler
==========================================================================
Zero OCR, zero external dependencies. Reads Reference/Botany for Gardeners.pdf
read-only and extracts the exact original English curriculum:
  - 5 Parts (Growth, Organization, Adaptation, Functions, Reproduction)
  - 10 Chapters + ~70 bite-sized Sections (2-5 min reads each)
  - Introduction, Epilogue & Appendix: Plant Names
  - Book Glossary (alphabetical concise botanical terms)
Strips prepress slugs (`001-033_Botany ...`), running headers, and photo captions cleanly.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, clean_text, decode_bytes_with_cmap, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "Botany for Gardeners.pdf"

_OP_RE = re.compile(
    rb"(/([A-Za-z0-9_+-]+)\s+([\d.\-]+)\s+Tf"
    rb"|([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+Tm"
    rb"|([\d.\-]+)\s+([\d.\-]+)\s+(T[dD])"
    rb"|([\d.\-]+)\s+TL"
    rb"|(?<![A-Za-z0-9_])(T\*)"
    rb"|\[((?:[^\[\]()\\]|\\.|(?:\((?:\\.|[^\\)])*\)))*?)\]\s*TJ"
    rb"|\(((?:\\.|[^\\)])*)\)\s*Tj"
    rb"|<([0-9A-Fa-f]+)>\s*Tj)",
    re.S,
)
_TJ_ITEM_RE = re.compile(rb"\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f]+)>|(-?\d+(?:\.\d+)?)")

# Exact authoritative Table of Contents from pages 5-8 of Botany for Gardeners (Rev. Ed., 2005)
# Book page numbers (pdf_page = book_page - 1? Let's verify offset dynamically from running header!)
COURSE_STRUCTURE = [
    {
        "id": "part_0",
        "part": "Preface & Introduction",
        "chapters": [
            {
                "id": "ch_0",
                "num": 0,
                "title": "Introduction",
                "startBookPage": 9,
                "sections": [
                    ("Introduction", 9),
                ],
            }
        ],
    },
    {
        "id": "part_1",
        "part": "PART I. GROWTH",
        "chapters": [
            {
                "id": "ch_1",
                "num": 1,
                "title": "Cells and Seeds: Basics and Beginnings",
                "startBookPage": 16,
                "sections": [
                    ("Cells", 16),
                    ("Cell Walls", 18),
                    ("Wall Structure and Cell Growth", 20),
                    ("Growth Processes", 22),
                    ("Meristems", 22),
                    ("Seed Coats", 24),
                    ("Food-Storage Structures and the Embryo", 25),
                    ("Seed Germination", 29),
                    ("Other Germination Requirements", 31),
                ],
            },
            {
                "id": "ch_2",
                "num": 2,
                "title": "Roots and Shoots: How Plants Mature",
                "startBookPage": 34,
                "sections": [
                    ("Root Systems", 34),
                    ("Root Growth", 36),
                    ("Root Hairs and Branches", 37),
                    ("Primary Growth in Stems", 38),
                    ("Development of a Woody Twig", 44),
                    ("Features of a Woody Twig", 45),
                    ("Leaves", 47),
                ],
            },
        ],
    },
    {
        "id": "part_2",
        "part": "PART II. ORGANIZATION",
        "chapters": [
            {
                "id": "ch_3",
                "num": 3,
                "title": "Inside Stems",
                "startBookPage": 56,
                "sections": [
                    ("Herbaceous Stems", 56),
                    ("Stem Thickening", 59),
                    ("Other Features of Wood", 64),
                    ("Monocot Stems", 67),
                ],
            },
            {
                "id": "ch_4",
                "num": 4,
                "title": "Inside Roots and Leaves",
                "startBookPage": 71,
                "sections": [
                    ("A Root's Primary Tissues", 71),
                    ("Secondary Growth in Roots", 73),
                    ("Cellular Organization in Leaves", 74),
                    ("Plant Cell Types", 79),
                ],
            },
        ],
    },
    {
        "id": "part_3",
        "part": "PART III. ADAPTATION",
        "chapters": [
            {
                "id": "ch_5",
                "num": 5,
                "title": "Adaptations for Protection",
                "startBookPage": 87,
                "sections": [
                    ("The Garden Habitat", 87),
                    ("Environmental Modification", 88),
                    ("Limiting Factors", 91),
                    ("Protection in Extreme Environments", 92),
                    ("Protection against Animals", 96),
                    ("Protection by Camouflage", 99),
                    ("Protection by Ants", 100),
                    ("Wound Healing", 101),
                    ("Chemical Protection", 103),
                    ("Mode of Operation of Chemical Protectants", 106),
                    ("Other Methods of Defense", 108),
                ],
            },
            {
                "id": "ch_6",
                "num": 6,
                "title": "Adaptations to Fulfill Basic Needs",
                "startBookPage": 109,
                "sections": [
                    ("Competition between Plants", 109),
                    ("Reaching toward the Sun", 110),
                    ("Spreading Stems", 111),
                    ("Climbing Structures", 113),
                    ("Lianas and Epiphytes", 115),
                    ("Supportive Roots", 115),
                    ("Special Methods of Water Uptake", 117),
                    ("Adaptations for Water Storage", 118),
                    ("Underground Food- and Water-Storage Organs", 120),
                    ("Saprophytes and Parasites", 124),
                    ("Mycorrhizae and Root Nodules", 126),
                    ("Insectivorous Plants", 128),
                ],
            },
        ],
    },
    {
        "id": "part_4",
        "part": "PART IV. FUNCTIONS",
        "chapters": [
            {
                "id": "ch_7",
                "num": 7,
                "title": "Control of Growth and Development",
                "startBookPage": 134,
                "sections": [
                    ("Growth Responses to Light", 134),
                    ("Responses to Gravity and Touch", 137),
                    ("Other Growth Movements in Plants", 140),
                    ("Hormones and the Aging Process", 141),
                    ("Control of Branching and Adventitious Root Formation", 143),
                    ("Other Hormone Effects: Synthetic Growth Regulators", 144),
                    ("Environmental Control: Temperature", 145),
                    ("Vernalization", 147),
                    ("Environmental Control: Photoperiod", 148),
                ],
            },
            {
                "id": "ch_8",
                "num": 8,
                "title": "The Uptake and Use of Water, Minerals, and Light",
                "startBookPage": 152,
                "sections": [
                    ("Osmosis: The Cell's Water Pump", 152),
                    ("Development of Root Pressure", 155),
                    ("Transpirational Pull", 156),
                    ("Cold Hardening", 158),
                    ("Mineral Nutrient Needs", 158),
                    ("Soils", 163),
                    ("The Photosynthetic Apparatus", 165),
                    ("Light Transformed into the Energy in Food", 168),
                    ("The Photosynthetic Process", 169),
                    ("Gas Exchange with the Atmosphere", 172),
                ],
            },
        ],
    },
    {
        "id": "part_5",
        "part": "PART V. REPRODUCTION",
        "chapters": [
            {
                "id": "ch_9",
                "num": 9,
                "title": "From Flowers to Fruits",
                "startBookPage": 178,
                "sections": [
                    ("Flower Parts and Their Functions", 178),
                    ("Pollination by Animals", 182),
                    ("Road Maps and Rewards", 183),
                    ("Inflorescences", 186),
                    ("Pollination by Wind and Water", 189),
                    ("Pollination Alternatives", 191),
                    ("The Reproductive Process", 193),
                    ("Seedless Fruits and Unusual Embryos", 195),
                    ("Fruit Types", 195),
                    ("Seed Dispersal", 198),
                    ("The Cost of Reproduction", 200),
                ],
            },
            {
                "id": "ch_10",
                "num": 10,
                "title": "Strategies of Inheritance",
                "startBookPage": 201,
                "sections": [
                    ("Genetics: The Science of Heredity", 201),
                    ("Mitosis and Meiosis", 202),
                    ("The Life Cycle of a Moss", 203),
                    ("The Life Cycle of a Fern", 205),
                    ("The Two Generations of Flowering Plants", 207),
                    ("Chromosome Segregation during Meiosis", 209),
                    ("Gene Segregation during Meiosis", 210),
                    ("Consequences of Imperfection", 213),
                    ("The Origins of Polyploidy", 214),
                    ("Custom-made Plants of the Future", 217),
                ],
            },
            {
                "id": "ch_11",
                "num": 11,
                "title": "Epilogue & Appendix: Plant Names",
                "startBookPage": 219,
                "sections": [
                    ("Epilogue", 219),
                    ("Appendix: Plant Names", 220),
                ],
            },
        ],
    },
]


def _extract_spans(pdf: PurePdfReader, poid: int) -> list[tuple[float, float, float, str, str]]:
    """Extract positioned text spans: (x, y, sz, font_short, text)."""
    pb = pdf.get_obj(poid)
    fmaps, fnames, _ = pdf.resolve_resources(pb)
    c = pdf.get_page_contents(poid)
    if not c:
        return []

    cur_f = ""
    fsz = 1.0
    sx = sy = 1.0
    x = y = lx = ly = 0.0
    tl = 0.0
    spans: list[tuple[float, float, float, str, str]] = []

    for m in _OP_RE.finditer(c):
        if m.group(2) is not None:
            cur_f = m.group(2).decode("latin1")
            fsz = float(m.group(3))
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
                    parts.append(decode_bytes_with_cmap(unescape_pdf_lit(im.group(1)), fmaps.get(cur_f)))
                elif im.group(2) is not None:
                    parts.append(decode_bytes_with_cmap(bytes.fromhex(im.group(2).decode()), fmaps.get(cur_f)))
                elif im.group(3) is not None and float(im.group(3)) < -110:
                    parts.append(" ")
            t = clean_text("".join(parts))
            if t:
                fn = fnames.get(cur_f, cur_f).split("+")[-1]
                spans.append((x, y, round(abs(fsz * sy), 1), fn, t))
        elif m.group(16) is not None:
            t = clean_text(decode_bytes_with_cmap(unescape_pdf_lit(m.group(16)), fmaps.get(cur_f)))
            if t:
                fn = fnames.get(cur_f, cur_f).split("+")[-1]
                spans.append((x, y, round(abs(fsz * sy), 1), fn, t))
        elif m.group(17) is not None:
            t = clean_text(decode_bytes_with_cmap(bytes.fromhex(m.group(17).decode()), fmaps.get(cur_f)))
            if t:
                fn = fnames.get(cur_f, cur_f).split("+")[-1]
                spans.append((x, y, round(abs(fsz * sy), 1), fn, t))
    return spans


def _fix_prose(s: str) -> str:
    s = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", r"\1\2", s)
    s = re.sub(r"\s+([,.;:!?\)])", r"\1", s)
    s = re.sub(r"(\()\s+", r"\1", s)
    s = re.sub(r"\s+—\s*", " — ", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def _norm_heading(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def parse_botany_course(ref_dir: Path = REF_DIR) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    # Build flat ordered list of sections with normalized heading match keys
    flat_sections: list[dict[str, Any]] = []
    for p_obj in COURSE_STRUCTURE:
        for ch_obj in p_obj["chapters"]:
            for s_idx, (stitle, spage) in enumerate(ch_obj["sections"]):
                sid = f"{ch_obj['id']}_s{s_idx + 1}"
                flat_sections.append({
                    "id": sid,
                    "partId": p_obj["id"],
                    "chapterId": ch_obj["id"],
                    "title": stitle,
                    "normTitle": _norm_heading(stitle),
                    "bookPage": spage,
                    "paras": [],
                })

    # Extract all pages with their detected book page number
    glossary: list[dict[str, str]] = []

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()

        # Pass 1: Extract body lines (book pp. 9..223) + detect exact heading transitions
        # In Botany for Gardeners PDF, pdf_page_idx (1-based) ≈ book_page (e.g. pdf p.15 = book p.15, pdf p.221 = book p.222)
        cur_sec_idx = -1
        # Collect ordered stream of (book_page, kind, text, is_new_para)
        body_events: list[tuple[int, str, str, bool]] = []

        for pno in range(9, min(225, len(pages)) + 1):
            spans = _extract_spans(pdf, pages[pno - 1])
            if not spans:
                continue

            # Detect EXACT book page number from prepress Courier slug (`... Page 220`) or running header
            book_p = pno
            for x, y, sz, fn, txt in spans:
                ms = re.search(r"_Botany\b.*?\bPage\s+(\d{1,3})\b", txt)
                if ms:
                    book_p = int(ms.group(1))
                    break
            else:
                for x, y, sz, fn, txt in spans:
                    if y > 665.0 and sz <= 8.5:
                        mp = re.search(r"\b(\d{1,3})\b", txt)
                        if mp:
                            v = int(mp.group(1))
                            if 8 <= v <= 235:
                                book_p = v
                                break

            # Stop before Glossary (book p. 224)
            if book_p >= 224 or any("Glossary" in s[4] and s[1] > 665 for s in spans):
                break

            # Filter out prepress slugs (Courier), running headers (y > 665), bottom slugs (y < 40), and figure captions (Univers sz <= 8.8)
            valid = []
            for x, y, sz, fn, txt in spans:
                if "Courier" in fn or y > 665.0 or y < 40.0:
                    continue
                if re.search(r"\d{3}-\d{3}_Botany", txt):
                    continue
                # Skip figure captions & diagram labels (`Univers` non-bold sz <= 9.0, or single letters a/b/c/d)
                if "Univers" in fn and "Bold" not in fn and sz <= 9.2:
                    continue
                if len(txt) == 1 and txt.isalpha() and sz < 9.5:
                    continue
                valid.append((x, y, sz, fn, txt))

            if not valid:
                continue

            # Group into lines by y (top-to-bottom, tol 3.0pt)
            valid.sort(key=lambda s: (-round(s[1] / 3.0), s[0]))
            lines: list[list[tuple[float, float, float, str, str]]] = []
            for sp in valid:
                if lines and abs(sp[1] - lines[-1][0][1]) <= 3.2:
                    lines[-1].append(sp)
                else:
                    lines.append([sp])
            for ln in lines:
                ln.sort(key=lambda s: s[0])

            # Estimate body left margin from JansonText-Roman sz >= 9.5 lines
            janson_xs = [ln[0][0] for ln in lines if "JansonText" in ln[0][3] and ln[0][2] >= 9.4]
            body_margin = min(janson_xs) if janson_xs else 121.0

            for ln in lines:
                x0, y0, sz0, fn0, _ = ln[0]
                line_txt = " ".join(s[4] for s in ln).strip()
                if not line_txt:
                    continue
                # Skip pure page numbers
                if re.fullmatch(r"\d{1,3}", line_txt):
                    continue
                # Detect section subheadings (pure Univers-CondensedBold / ALL-CAPS line; do NOT misclassify mixed lead-in prose!)
                has_janson = any("JansonText" in s[3] for s in ln)
                is_subhead = (
                    (not has_janson and "Univers" in fn0 and "Bold" in fn0)
                    or (not has_janson and "StoneSerif" in fn0 and sz0 >= 11.0)
                    or (not has_janson and line_txt.isupper() and len(line_txt) >= 4)
                )
                if is_subhead:
                    body_events.append((book_p, "H", line_txt, True))
                elif (has_janson or "JansonText" in fn0) and sz0 >= 9.2:
                    is_para = (x0 >= body_margin + 7.5) or ("Univers" in fn0 and has_janson)
                    body_events.append((book_p, "P", line_txt, is_para))

        # Assign body_events into flat_sections using exact heading match + page window!
        for book_p, kind, txt, is_para in body_events:
            if kind == "H":
                nt = _norm_heading(txt)
                # Try matching the next upcoming section (within -2..+2 page window)
                matched = -1
                for idx in range(max(0, cur_sec_idx), min(len(flat_sections), cur_sec_idx + 5)):
                    sec = flat_sections[idx]
                    if abs(book_p - sec["bookPage"]) <= 2:
                        if nt == sec["normTitle"] or (len(nt) >= 4 and (nt in sec["normTitle"] or sec["normTitle"] in nt)):
                            matched = idx
                            break
                if matched >= 0:
                    cur_sec_idx = matched
                    continue
                # Check if heading starts a known section slightly further ahead (e.g. skipping part divider page)
                for idx in range(cur_sec_idx + 1, len(flat_sections)):
                    sec = flat_sections[idx]
                    if abs(book_p - sec["bookPage"]) <= 2 and (nt == sec["normTitle"] or sec["normTitle"] in nt):
                        cur_sec_idx = idx
                        matched = idx
                        break
                if matched >= 0:
                    continue
                # Otherwise ignore part/chapter banner headers
                continue

            # Prose line (`P`): if we haven't entered Introduction yet and book_p >= 9, enter sec 0
            if cur_sec_idx < 0 and book_p >= 9:
                cur_sec_idx = 0
            # Safety advance: if book_p jumped past the next section's start page (e.g. heading split across 2 lines or missed)
            while cur_sec_idx + 1 < len(flat_sections) and book_p > flat_sections[cur_sec_idx + 1]["bookPage"]:
                cur_sec_idx += 1

            if 0 <= cur_sec_idx < len(flat_sections):
                sec = flat_sections[cur_sec_idx]
                if is_para or not sec["paras"]:
                    sec["paras"].append([txt])
                else:
                    sec["paras"][-1].append(txt)

        # Pass 2: Extract Book Glossary (PDF pages ~223..234, 2-column JansonText-Bold sz=8.0)
        cur_g_term = ""
        cur_g_parts: list[str] = []

        def flush_g():
            nonlocal cur_g_term, cur_g_parts
            if cur_g_term and cur_g_parts:
                d = _fix_prose(" ".join(cur_g_parts))
                if len(d) >= 5:
                    glossary.append({"t": cur_g_term.strip(), "d": d})
            cur_g_term = ""
            cur_g_parts = []

        for pno in range(222, min(236, len(pages)) + 1):
            spans = _extract_spans(pdf, pages[pno - 1])
            if not spans:
                continue
            bp_g = pno
            for x, y, sz, fn, txt in spans:
                ms = re.search(r"_Botany\b.*?\bPage\s+(\d{1,3})\b", txt)
                if ms:
                    bp_g = int(ms.group(1))
                    break
            hdr = " ".join(s[4] for s in spans if s[1] > 665.0)
            if bp_g >= 234 or ("Index" in hdr and "Glossary" not in hdr):
                break
            if bp_g < 224:
                continue

            valid = [
                s for s in spans
                if 45.0 <= s[1] <= 665.0 and "Courier" not in s[3] and "JansonText" in s[3] and s[2] <= 8.5
            ]
            if not valid:
                continue

            # Split into Left col (x < 260) and Right col (x >= 260)
            for col_spans in ([s for s in valid if s[0] < 260.0], [s for s in valid if s[0] >= 260.0]):
                if not col_spans:
                    continue
                col_spans.sort(key=lambda s: (-round(s[1] / 2.5), s[0]))
                lines = []
                for sp in col_spans:
                    if lines and abs(sp[1] - lines[-1][0][1]) <= 2.8:
                        lines[-1].append(sp)
                    else:
                        lines.append([sp])
                for ln in lines:
                    ln.sort(key=lambda s: s[0])
                c_margin = min(ln[0][0] for ln in lines)

                for ln in lines:
                    x0, y0, sz0, fn0, t0_s = ln[0]
                    if "Bold" in fn0 and x0 <= c_margin + 3.5:
                        flush_g()
                        hw = []
                        rest = []
                        in_b = True
                        for sp in ln:
                            if in_b and "Bold" in sp[3]:
                                hw.append(sp[4])
                            else:
                                in_b = False
                                rest.append(sp[4])
                        cur_g_term = clean_text(" ".join(hw))
                        if rest:
                            cur_g_parts.append(" ".join(rest))
                    elif cur_g_term:
                        cur_g_parts.append(" ".join(s[4] for s in ln))
        flush_g()

    # Finalize structured Parts -> Chapters -> Sections
    sec_by_id = {}
    total_words = 0
    for sec in flat_sections:
        paras = [_fix_prose(" ".join(p)) for p in sec["paras"] if p]
        paras = [p for p in paras if len(p) >= 20]
        body = "\n".join(paras)
        wc = len(body.split())
        total_words += wc
        sec_by_id[sec["id"]] = {
            "id": sec["id"],
            "t": sec["title"],
            "p": sec["bookPage"],
            "wc": wc,
            "min": max(1, round(wc / 180)),
            "d": body,
        }

    parts_out = []
    total_sections = 0
    for p_obj in COURSE_STRUCTURE:
        chs_out = []
        for ch_obj in p_obj["chapters"]:
            secs_out = []
            for s_idx, (stitle, spage) in enumerate(ch_obj["sections"]):
                srec = sec_by_id[f"{ch_obj['id']}_s{s_idx + 1}"]
                if srec["d"]:
                    secs_out.append(srec)
                    total_sections += 1
            if secs_out:
                chs_out.append({
                    "id": ch_obj["id"],
                    "num": ch_obj["num"],
                    "t": ch_obj["title"],
                    "p": ch_obj["startBookPage"],
                    "sections": secs_out,
                })
        if chs_out:
            parts_out.append({
                "id": p_obj["id"],
                "t": p_obj["part"],
                "chapters": chs_out,
            })

    elapsed = time.time() - t0
    return {
        "version": "1.0",
        "source": "Botany for Gardeners (Brian Capon, Revised Edition, Timber Press, 2005)",
        "stats": {
            "parts": len(parts_out),
            "chapters": sum(len(p["chapters"]) for p in parts_out),
            "sections": total_sections,
            "words": total_words,
            "glossaryTerms": len(glossary),
            "parseSeconds": round(elapsed, 2),
        },
        "parts": parts_out,
        "glossary": glossary,
    }


if __name__ == "__main__":
    res = parse_botany_course(REF_DIR)
    print("=== Botany for Gardeners Parsed ===")
    print(json.dumps(res["stats"], ensure_ascii=False, indent=2))
    for p in res["parts"]:
        print(f"\n[{p['t']}]")
        for ch in p["chapters"]:
            print(f"  Ch.{ch['num']}: {ch['t']} ({len(ch['sections'])} sections)")
            for s in ch["sections"][:2]:
                print(f"    - {s['t']} (p.{s['p']}, {s['wc']} words): {s['d'][:85]}...")
    print(f"\nGlossary samples ({len(res['glossary'])} total):")
    for g in res["glossary"][:6]:
        print(f"  {g['t']:18s}: {g['d']}")
    bad = sum(1 for p in res["parts"] for ch in p["chapters"] for s in ch["sections"] if "\ufffd" in s["d"] or any(0xE000 <= ord(c) <= 0xF8FF for c in s["d"]))
    slug_leak = sum(1 for p in res["parts"] for ch in p["chapters"] for s in ch["sections"] if "_Botany" in s["d"])
    print(f"\nGarbled/PUA: {bad}, Prepress slug leaks: {slug_leak}")
