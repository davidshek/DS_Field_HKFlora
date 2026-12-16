#!/usr/bin/env python3
"""
Mabberley's Plant-Book (4th Edition, Cambridge Univ. Press, 2017) PDF Compiler
==============================================================================
Pure Python standard-library parser (zero external dependencies, zero OCR).
Reads Reference/Mabberleys Plant-Book.pdf read-only via PurePdfReader and extracts:
  1. Main A-Z Encyclopedia (PDF pp. 23..1018, ~26,000 entries):
       - Latin Families ('f'), Latin Genera ('g'), Latin Synonyms '=' ('s'), Vernacular/Common Names ('c')
       - Preserves synonym targets (eq), family placement (fam), and exact printed book page (p)
  2. General Abbreviations & Symbols (PDF pp. 1051..1060):
       - Botanical, geographic, and bibliographic abbreviations used throughout the text
  3. Botanical Author Abbreviations (PDF pp. 1060..1122):
       - Standard taxonomic author abbreviations with full names & life dates (e.g. Merr., Benth., L. f., Hance)
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

from latin_etymology_parser import (
    PurePdfReader,
    clean_text,
    decode_bytes_with_cmap,
    unescape_pdf_lit,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "Mabberleys Plant-Book.pdf"

# Exact PDF 1-based page ranges verified on 4th Edition (1,124 pages total)
MAIN_START_PAGE = 23    # Book p. 1 ('A' / Aa)
MAIN_END_PAGE = 1018    # Book p. 996 (Zyzyxia)
ABBREV_START_PAGE = 1051
ABBREV_END_PAGE = 1122

# PDF token regex capturing Tf, Tm, Td/TD, T*, TL, TJ, and Tj operators in exact stream order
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

# Known classical alternative family names in Mabberley (APG/traditional)
CLASSIC_ALT_FAMILIES = {
    "compositae",
    "cruciferae",
    "gramineae",
    "guttiferae",
    "labiatae",
    "leguminosae",
    "palmae",
    "umbelliferae",
}

# Known LucidaSansUnicode22 (no ToUnicode) single-byte symbol mappings in Mabberley
_LUCIDA_FALLBACK = {
    b"\x20": "∞",  # 'numerous' on p.1060 uses LucidaSansUnicode22 space-slot for infinity/symbol or keep safe
}


def _decode_span_bytes(raw: bytes, fkey: str, fmaps: dict, fnames: dict) -> str:
    fname = fnames.get(fkey, "")
    fc = fmaps.get(fkey)
    if fc:
        return decode_bytes_with_cmap(raw, fc)
    if "LucidaSansUnicode" in fname:
        # Rare symbol slot without ToUnicode — avoid emitting garbage bytes
        if raw == b" ":
            return "∞"
        return ""
    return raw.decode("cp1252", errors="ignore")


def _extract_page_spans(
    pdf: PurePdfReader,
    poid: int,
    *,
    split_tab_kern: float | None = None,
) -> list[tuple[float, float, str, str, bool]]:
    """
    Extract positioned text spans from one PDF page with accurate CTM tracking (Tm/TD/Td/T*/TL).
    Returns list of (x, y, style, text, is_tab_rhs):
      style in {'B' (Bold), 'I' (Italic), 'BI' (BoldItalic), 'S' (MTSY symbol), 'R' (Roman)}
    If `split_tab_kern` is set (e.g. -1200.0 for Abbreviations), splits TJ arrays at large negative kerning jumps!
    """
    pb = pdf.get_obj(poid)
    fmaps, fnames, _ = pdf.resolve_resources(pb)
    content = pdf.get_page_contents(poid)
    if not content:
        return []

    def font_style(fkey: str) -> str:
        fn = fnames.get(fkey, "")
        if "MTSY" in fn or "RMTMI" in fn:
            return "S"
        if "BoldItalic" in fn:
            return "BI"
        if "Bold" in fn:
            return "B"
        if "Italic" in fn:
            return "I"
        return "R"

    cur_f = ""
    sx = sy = 1.0
    x = y = 0.0
    lx = ly = 0.0
    tl = 0.0  # text leading (for T*)
    spans: list[tuple[float, float, str, str, bool]] = []

    for m in _OP_RE.finditer(content):
        if m.group(2) is not None:  # Tf
            cur_f = m.group(2).decode("latin1")
        elif m.group(4) is not None:  # Tm: a b c d e f
            sx = float(m.group(4))
            sy = float(m.group(7))
            x = lx = float(m.group(8))
            y = ly = float(m.group(9))
        elif m.group(12) is not None:  # Td / TD
            dx = float(m.group(10))
            dy = float(m.group(11))
            lx += dx * sx
            ly += dy * sy
            x, y = lx, ly
            if m.group(12) == b"TD":
                tl = -dy
        elif m.group(13) is not None:  # TL
            tl = float(m.group(13))
        elif m.group(14) is not None:  # T*
            ly -= tl * sy
            x, y = lx, ly
        elif m.group(15) is not None:  # [...] TJ
            arr = m.group(15)
            st = font_style(cur_f)
            if split_tab_kern is not None:
                segs: list[tuple[str, bool]] = []
                buf: list[str] = []
                in_rhs = False
                for im in _TJ_ITEM_RE.finditer(arr):
                    if im.group(1) is not None:
                        buf.append(_decode_span_bytes(unescape_pdf_lit(im.group(1)), cur_f, fmaps, fnames))
                    elif im.group(2) is not None:
                        buf.append(_decode_span_bytes(bytes.fromhex(im.group(2).decode()), cur_f, fmaps, fnames))
                    elif im.group(3) is not None:
                        kv = float(im.group(3))
                        if kv <= split_tab_kern and not in_rhs and buf:
                            segs.append((clean_text("".join(buf)), False))
                            buf = []
                            in_rhs = True
                        elif kv < -120:
                            buf.append(" ")
                if buf:
                    segs.append((clean_text("".join(buf)), in_rhs))
                for txt, is_rhs in segs:
                    if txt:
                        spans.append((x, y, st, txt, is_rhs))
            else:
                buf = []
                for im in _TJ_ITEM_RE.finditer(arr):
                    if im.group(1) is not None:
                        buf.append(_decode_span_bytes(unescape_pdf_lit(im.group(1)), cur_f, fmaps, fnames))
                    elif im.group(2) is not None:
                        buf.append(_decode_span_bytes(bytes.fromhex(im.group(2).decode()), cur_f, fmaps, fnames))
                    elif im.group(3) is not None and float(im.group(3)) < -120:
                        buf.append(" ")
                txt = clean_text("".join(buf))
                if txt:
                    spans.append((x, y, st, txt, False))
        elif m.group(16) is not None:  # (...) Tj
            txt = clean_text(_decode_span_bytes(unescape_pdf_lit(m.group(16)), cur_f, fmaps, fnames))
            if txt:
                spans.append((x, y, font_style(cur_f), txt, False))
        elif m.group(17) is not None:  # <...> Tj
            txt = clean_text(_decode_span_bytes(bytes.fromhex(m.group(17).decode()), cur_f, fmaps, fnames))
            if txt:
                spans.append((x, y, font_style(cur_f), txt, False))

    return spans


def _fix_mabberley_text(text: str) -> str:
    """Clean hyphenation line-breaks and spacing artifacts from Palatino vector extraction."""
    if not text:
        return ""
    # Rejoin end-of-line word hyphenations (e.g. 'classifi- cation' -> 'classification')
    # Preserve genuine botanical compound hyphens like 'wind-poll.', '1-seeded', 'sub-trop.'
    text = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", lambda m: _rejoin_hyphen(m.group(1), m.group(2)), text)
    # Fix punctuation spacing
    text = re.sub(r"\s+([,.;:!?\)])", r"\1", text)
    text = re.sub(r"(\()\s+", r"\1", text)
    text = re.sub(r"\s*=\s*", " = ", text)
    text = re.sub(r"\s{2,}", " ", text)
    # Fix rare Palatino ligature typo if any ('fl' vs 'fi' in 'classiflcation' only on cover; body uses ToUnicode cleanly)
    return text.strip()


_KEEP_HYPHEN_PREFIXES = {
    "sub", "semi", "non", "anti", "pre", "post", "neo", "pseudo", "micro", "macro",
    "self", "wind", "bird", "bat", "bee", "ant", "fly", "moth", "water", "insect",
    "ever", "well", "ill", "half", "long", "short", "thin", "thick", "wide", "broad",
    "flat", "red", "blue", "white", "black", "yellow", "green", "pink", "purple",
    "golden", "silver", "sweet", "sour", "bitter", "wild", "false", "true", "sea",
    "tree", "wood", "leaf", "root", "stem", "seed", "fruit", "flower", "bark", "nut",
    "oil", "gum", "wax", "dye", "tea", "rose", "star", "sun", "moon", "fire", "water",
    "old", "new", "high", "low", "mid", "all", "two", "three", "four", "five", "many",
    "few", "one", "single", "double", "cross", "free", "open", "half", "full",
}


def _rejoin_hyphen(left: str, right: str) -> str:
    if left.lower() in _KEEP_HYPHEN_PREFIXES or right.lower() in ("like", "shaped", "seeded", "celled", "lobed", "veined", "nerved", "flowered", "leaved", "fruited", "winged", "spined", "pollinated", "poll.", "borne", "based", "free", "rich", "poor", "born"):
        return f"{left}-{right}"
    return left + right


def _classify_entry(headword: str, body: str) -> tuple[str, list[str], str]:
    """
    Classify a Mabberley entry into:
      'f' = Family (accepted or cross-referenced botanical family)
      'g' = Accepted Genus
      's' = Synonym (Latin name with `= Target`)
      'c' = Common / Vernacular / Commercial name
    Also extracts synonym target list (eq) and parent family name (fam) when present.
    """
    hw = headword.strip()
    hw_low = hw.lower()
    b = body.strip()

    # Check if synonym entry: starts with optional author citation then `=`
    # e.g. "Hook. = Tectaria", "(Engl.) Aubrév. & Pellegrin = Chrysophyllum", "= Acacia"
    eq_targets: list[str] = []
    m_eq = re.match(r"^(?:[^.=;]{0,65}\.?\s*)?=\s*([A-Z][a-zA-Z×\-]+(?:\s+[a-z\-]+)?)", b)
    # Distinguish genus/family synonym from vernacular cross-ref (`banyan Ficus benghalensis`)
    is_latin_single = bool(re.match(r"^[×x]?\s*[A-Z][a-zA-Z\-]+(?:\s+[a-z\-]+)?$", hw))
    is_fam_name = (
        is_latin_single
        and " " not in hw.lstrip("×x ")
        and (hw_low.endswith("aceae") or hw_low in CLASSIC_ALT_FAMILIES)
    )

    if m_eq and is_latin_single:
        # Extract all Latin targets right after `=` (handles `= A or B`, `= A / B`)
        after_eq = b[m_eq.start(1) : m_eq.start(1) + 90]
        # Stop at period or semicolon
        after_eq = re.split(r"[.;(\[]", after_eq)[0]
        for tok in re.findall(r"\b([A-Z][a-z]{2,}(?:\s+[a-z]{2,})?)\b", after_eq):
            if tok not in eq_targets:
                eq_targets.append(tok)
        if is_fam_name:
            # Families like `Abietaceae = Pinaceae` -> keep kind='f' with eq!
            return "f", eq_targets, ""
        # Short pure synonym entry (e.g. `Hook. = Tectaria` or `= Baissea`)
        if len(b) < 160 or b.lstrip().startswith("="):
            return "s", eq_targets, ""

    if is_fam_name:
        return "f", eq_targets, ""

    # Accepted Genus: starts with capital Latin word (possibly `×` hybrid) AND body mentions a Family name (*aceae or classic family)
    if is_latin_single and " " not in hw.lstrip("×x "):
        m_fam = re.search(
            r"\b([A-Z][a-z]+aceae|Compositae|Cruciferae|Gramineae|Guttiferae|Labiatae|Leguminosae|Palmae|Umbelliferae)\b",
            b[:240],
        )
        if m_fam:
            return "g", eq_targets, m_fam.group(1)
        # Also catch genera whose entry references Algae/Bryophyta/etc. or short genus authority
        if re.match(r"^[A-Z(].*\.", b[:60]) and not hw.islower():
            return "g", eq_targets, ""

    # Common / vernacular / horticultural / multi-word name
    return "c", eq_targets, ""


def _parse_main_dictionary(pdf: PurePdfReader, pages: list[int]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    cur_hw = ""
    cur_page = 0
    cur_parts: list[str] = []

    def flush():
        nonlocal cur_hw, cur_page, cur_parts
        if not cur_hw:
            return
        body = _fix_mabberley_text(" ".join(cur_parts))
        hw = clean_text(cur_hw).rstrip(",;:")
        if hw and len(hw) >= 2 and body:
            kind, eq_list, fam = _classify_entry(hw, body)
            rec: dict[str, Any] = {
                "t": hw,
                "k": kind,
                "p": cur_page,
                "d": body,
            }
            if eq_list:
                rec["eq"] = eq_list[:3]
            if fam:
                rec["fam"] = fam
            entries.append(rec)
        cur_hw = ""
        cur_parts = []

    end_p = min(MAIN_END_PAGE, len(pages))
    for pno in range(MAIN_START_PAGE, end_p + 1):
        book_p = pno - MAIN_START_PAGE + 1
        spans = _extract_page_spans(pdf, pages[pno - 1])
        if not spans:
            continue

        # Filter out running header (y > 615) and bottom page number (y < 65)
        body_spans = [s for s in spans if 65.0 <= s[1] <= 615.0]
        if not body_spans:
            continue

        # Determine left margin of this page (odd ~26.6, even ~29.7)
        # Group spans into visual lines by y (tolerance 2.2pt) preserving stream x-order
        lines: list[list[tuple[float, float, str, str, bool]]] = []
        for sp in body_spans:
            if lines and abs(sp[1] - lines[-1][0][1]) <= 2.2:
                lines[-1].append(sp)
            else:
                lines.append([sp])

        # Compute base left margin safely (odd pages ~26.6, even pages ~29.7; ignore rare negative Td outliers!)
        cand_xs = [ln[0][0] for ln in lines if 20.0 <= ln[0][0] <= 34.0]
        min_x = min(cand_xs) if cand_xs else (26.6 if pno % 2 == 1 else 29.7)

        for ln in lines:
            first_x, first_y, first_st, first_txt, _ = ln[0]
            # Skip single big letter section dividers ('A', 'B', ..., 'Z')
            if len(ln) == 1 and re.fullmatch(r"[A-Z]", first_txt) and first_x > min_x + 40:
                continue

            # New entry detection: starts at left margin (within [min_x - 2.5, min_x + 3.5]) AND starts in Bold ('B')!
            # Continuation lines are indented ~9pt (min_x + 8..10pt); species binomials are BoldItalic ('BI')!
            is_at_margin = (min_x - 2.5 <= first_x <= min_x + 3.5)
            if is_at_margin and first_st == "B":
                # Some multi-word bold headwords (like 'African violet' or 'x Fatshedera') span 2 adjacent Bold spans
                hw_toks = [first_txt]
                idx = 1
                while idx < len(ln) and ln[idx][2] == "B":
                    # Stop if a bold token starts a separate clause or is separated far right
                    hw_toks.append(ln[idx][3])
                    idx += 1
                cand_hw = clean_text(" ".join(hw_toks))
                rest_toks = [s[3] for s in ln[idx:]]

                # Guard against rare bold subheading/noise inside a long entry (must have at least 2 letters)
                if re.search(r"[A-Za-z]{2,}", cand_hw) and len(cand_hw) <= 75:
                    flush()
                    cur_hw = cand_hw
                    cur_page = book_p
                    if rest_toks:
                        cur_parts.append(" ".join(rest_toks))
                    continue

            # Otherwise append entire line to current entry
            line_txt = " ".join(s[3] for s in ln)
            if cur_hw and line_txt:
                cur_parts.append(line_txt)

    flush()
    return entries


def _expand_paren_variants(abbr: str) -> list[str]:
    """
    Expand Mabberley parenthetical abbreviation variants:
      'Bak(er), C.' -> ['Bak., C.', 'Baker, C.']
      'Arech(av).'  -> ['Arech.', 'Arechav.']
      'Williams, I.(J.)' -> ['Williams, I.', 'Williams, I.J.']
    """
    out: list[str] = []
    if "(" not in abbr or ")" not in abbr:
        return out
    short_v = re.sub(r"\([^)]*\)", "", abbr).strip()
    long_v = abbr.replace("(", "").replace(")", "").strip()
    for v in (short_v, long_v):
        v = re.sub(r"\s{2,}", " ", v).strip()
        if v and v != abbr and v not in out:
            out.append(v)
    return out


def _parse_abbreviations_and_authors(
    pdf: PurePdfReader,
    pages: list[int],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Parse PDF pp. 1051..1122:
      Section 1 (`1. General`, pp. 1051..1060 before `2. Authors' Names`) -> abbrevs
      Section 2 (`2. Authors' Names`, pp. 1060..1122) -> authors
    Uses the exact tab-aligned TJ negative kerning jump (<= -1200) + x-indent continuation detection!
    """
    abbrevs: list[dict[str, Any]] = []
    authors: list[dict[str, Any]] = []

    mode = "general"  # 'general' | 'authors'
    cur_list = abbrevs

    end_p = min(ABBREV_END_PAGE, len(pages))
    for pno in range(ABBREV_START_PAGE, end_p + 1):
        spans = _extract_page_spans(pdf, pages[pno - 1], split_tab_kern=-1100.0)
        if not spans:
            continue

        body_spans = [s for s in spans if 65.0 <= s[1] <= 615.0]
        if not body_spans:
            continue

        # Group into horizontal lines by y (tol 2.2pt)
        lines: list[list[tuple[float, float, str, str, bool]]] = []
        for sp in body_spans:
            if lines and abs(sp[1] - lines[-1][0][1]) <= 2.2:
                lines[-1].append(sp)
            else:
                lines.append([sp])

        # Left margin for this page (~26.6 odd, ~29.7 even; ignore negative outliers)
        left_xs = [ln[0][0] for ln in lines if 20.0 <= ln[0][0] <= 36.0]
        min_x = min(left_xs) if left_xs else (26.6 if pno % 2 == 1 else 29.7)

        for ln in lines:
            full_line = " ".join(s[3] for s in ln).strip()
            if not full_line:
                continue

            # Detect transition to Section 2: Authors' Names (on p.1060)
            if "2." in full_line and "Authors" in full_line and ln[0][2] == "B":
                mode = "authors"
                cur_list = authors
                continue

            # Skip introductory prose paragraphs right under section headers (p.1051 NB note, p.1060 Authors intro)
            if pno == 1051 and ln[0][1] > 450.0:
                continue
            if pno == 1060 and mode == "authors" and ln[0][1] > 225.0:
                continue

            first_x = ln[0][0]
            # Continuation line indented at RHS column (x >= min_x + 40, e.g. x ≈ 110pt)
            if first_x >= min_x + 40.0:
                if cur_list:
                    key_field = "n" if mode == "authors" else "d"
                    cur_list[-1][key_field] = _fix_mabberley_text(cur_list[-1][key_field] + " " + full_line)
                continue

            # Extract LHS (key) and RHS (value):
            # Case A: Split via large negative kerning inside a single TJ (is_tab_rhs == True)
            lhs_parts = []
            rhs_parts = []
            hit_rhs = False
            for sx, sy, st, txt, is_rhs in ln:
                if is_rhs or sx >= min_x + 40.0:
                    hit_rhs = True
                if hit_rhs:
                    rhs_parts.append(txt)
                else:
                    lhs_parts.append(txt)

            lhs = clean_text(" ".join(lhs_parts))
            rhs = _fix_mabberley_text(" ".join(rhs_parts))

            # Case B: Rare fallback if kerning wasn't triggered on a very long abbreviation
            if lhs and not rhs:
                # Try splitting at first capitalized Surname/Word repeat for authors (`Gillespie Gillespie, ...`)
                m_dup = re.match(r"^([A-Za-zÀ-ÿ\.,'\-\(\)\s]{1,28}?)\s+([A-Z][a-zÀ-ÿ'\-]+,\s+.+)$", lhs)
                if m_dup and mode == "authors":
                    lhs, rhs = m_dup.group(1).strip(), m_dup.group(2).strip()

            if not lhs or not rhs:
                continue

            if mode == "authors":
                rec: dict[str, Any] = {"a": lhs, "n": rhs}
                variants = _expand_paren_variants(lhs)
                if variants:
                    rec["v"] = variants
                authors.append(rec)
            else:
                abbrevs.append({"a": lhs, "d": rhs})

    return abbrevs, authors


def parse_mabberley_book(ref_dir: Path = REF_DIR) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        entries = _parse_main_dictionary(pdf, pages)
        abbrevs, authors = _parse_abbreviations_and_authors(pdf, pages)

    kind_cnt = Counter(e["k"] for e in entries)
    elapsed = time.time() - t0
    return {
        "version": "1.0",
        "source": "Mabberley's Plant-Book (4th ed., David J. Mabberley, Cambridge Univ. Press, 2017)",
        "stats": {
            "totalEntries": len(entries),
            "families": kind_cnt["f"],
            "genera": kind_cnt["g"],
            "synonyms": kind_cnt["s"],
            "common": kind_cnt["c"],
            "authors": len(authors),
            "abbrevs": len(abbrevs),
            "parseSeconds": round(elapsed, 2),
        },
        "entries": entries,
        "authors": authors,
        "abbrevs": abbrevs,
    }


if __name__ == "__main__":
    data = parse_mabberley_book(REF_DIR)
    print("=== Mabberley's Plant-Book (4th ed.) Parsed ===")
    print(json.dumps(data["stats"], ensure_ascii=False, indent=2))

    # Prioritize Latin accepted/synonym entries over lowercase vernacular names on same key
    kind_prio = {"f": 0, "g": 1, "s": 2, "c": 3}
    by_k = {}
    for e in sorted(data["entries"], key=lambda x: kind_prio.get(x["k"], 9)):
        by_k.setdefault(e["t"].lower(), e)
    auth_k = {}
    for a in data["authors"]:
        auth_k.setdefault(a["a"].lower(), a)
        for v in a.get("v", []):
            auth_k.setdefault(v.lower(), a)

    print("\n--- Spot-check Entries ---")
    for term in ("sapindaceae", "fagaceae", "rosaceae", "acacia", "ficus", "fadyenia", "adoxa", "banyan"):
        e = by_k.get(term)
        if e:
            print(f"  [{e['k']}] {e['t']} (p.{e['p']}, fam={e.get('fam','')}, eq={e.get('eq',[])}): {e['d'][:130]}...")
        else:
            print(f"  [MISS] {term}")

    print("\n--- Spot-check Authors ---")
    for au in ("l.", "l. f.", "merr.", "benth.", "hook. f.", "hance", "aiton", "hassk.", "zucc."):
        hit = auth_k.get(au) or auth_k.get(au.replace(" ", ""))
        print(f"  {au:10s} -> {hit['a'] + ' = ' + hit['n'] if hit else 'MISS'}")

    print("\n--- Spot-check General Abbrevs (first 10) ---")
    for ab in data["abbrevs"][:10]:
        print(f"  {ab['a']:12s} -> {ab['d']}")

    # Check garbled / replacement chars
    bad = sum(
        1 for e in data["entries"]
        if "\ufffd" in e["d"] or "\ufffd" in e["t"] or any(0xE000 <= ord(c) <= 0xF8FF for c in e["d"])
    )
    print(f"\nGarbled/PUA entries: {bad}")
