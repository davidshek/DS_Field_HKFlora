"""
Botanical English Dictionary Compiler (Zero External Dependencies — Pure Python Stdlib)
=======================================================================================
Extracts clean, font-verified botanical term definitions from the 3 read-only
reference PDFs in Reference/:
  1. The Kew Plant Glossary (Henk Beentje, Royal Botanic Gardens, Kew)
  2. Illustrated Plant Glossary (Enid Mayfield, CSIRO Publishing)
  3. Botany Illustrated (Janice Glimn-Lacy & Peter B. Kaufman)

Uses exact PDF font operators (`Tf`, `Tm`, `Td`, `TD`, `T*`, `Tj`, `TJ`) and
font ligature decoding to separate headwords from definitions & strip figure
labels with high precision. NEVER modifies Reference/ PDFs.
"""
from __future__ import annotations

import re
import zlib
from collections import defaultdict
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Low-level PDF Content Stream Tokenizer (font + size + x/y coordinates)
# ---------------------------------------------------------------------------
def _unescape_pdf_str(raw_s: str) -> str:
    """Decode PDF literal string escapes including octal sequences."""
    out: list[str] = []
    i = 0
    n = len(raw_s)
    while i < n:
        c = raw_s[i]
        if c == "\\" and i + 1 < n:
            nxt = raw_s[i + 1]
            if nxt in "()\\":
                out.append(nxt)
                i += 2
            elif nxt == "n":
                out.append("\n")
                i += 2
            elif nxt == "r":
                out.append("\r")
                i += 2
            elif nxt == "t":
                out.append("\t")
                i += 2
            elif nxt == "b":
                out.append("\b")
                i += 2
            elif nxt == "f":
                out.append("\f")
                i += 2
            elif nxt in "\r\n":
                # Escaped line continuation
                i += 2
                if nxt == "\r" and i < n and raw_s[i] == "\n":
                    i += 1
            elif nxt in "01234567":
                m = re.match(r"[0-7]{1,3}", raw_s[i + 1 : i + 4])
                if m:
                    out.append(chr(int(m.group(0), 8)))
                    i += 1 + len(m.group(0))
                else:
                    i += 2
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _decode_ligatures(text: str, mode: str) -> str:
    """Fix font-specific ligature and punctuation byte codes from each PDF."""
    if not text:
        return ""
    if mode == "ipg":
        # Illustrated Plant Glossary: /Differences 24/Gamma/uni00A0/ring/f_f_l/f_f_i/f_l/f_f/f_i
        # -> 27=ffl, 28=ffi, 29=fl, 30=ff, 31=fi
        rep = {
            "\x18": "Γ",
            "\x19": " ",
            "\x1a": "°",
            "\x1b": "ffl",
            "\x1c": "ffi",
            "\x1d": "fl",
            "\x1e": "ff",
            "\x1f": "fi",
            "\x80": "•",
            "\x81": "†",
            "\x82": "‡",
            "\x83": "…",
            "\x84": "—",
            "\x85": "–",
            "\x8a": "−",
            "\x8e": "“",
            "\x8f": "”",
            "\x90": "‘",
            "\x91": "’",
            "\x92": "’",
            "\x93": "“",
            "\x94": "”",
            "\x96": "–",
            "\x97": "—",
            "\xa0": " ",
        }
        for k, v in rep.items():
            if k in text:
                text = text.replace(k, v)
    elif mode == "kew":
        # The Kew Plant Glossary: WinAnsi / standard PDF encoding
        rep = {
            "\x85": "…",
            "\x91": "‘",
            "\x92": "’",
            "\x93": "“",
            "\x94": "”",
            "\x95": "•",
            "\x96": "–",
            "\x97": "—",
            "\xa0": " ",
            "\x01": "fi",
            "\x02": "fl",
            "\x1e": "fl",
            "\x1f": "fi",
        }
        for k, v in rep.items():
            if k in text:
                text = text.replace(k, v)
    elif mode == "bi":
        # Botany Illustrated: Helvetica / MacRoman-like ligatures
        # Notice `Modi\x93cations` -> Modifications (`\x93` = fi!), `\x94` = fl, `\x84` = —, `\x91`/`\x92` quotes
        rep = {
            "\x84": "—",
            "\x85": "–",
            "\x93": "fi",
            "\x94": "fl",
            "\xd2": "“",
            "\xd3": "”",
            "\xd4": "‘",
            "\xd5": "’",
            "\xd0": "–",
            "\xd1": "—",
            "\x92": "’",
            "\x91": "‘",
            "\x96": "–",
            "\x97": "—",
            "\xa0": " ",
            "\xde": "fi",
            "\xdf": "fl",
        }
        for k, v in rep.items():
            if k in text:
                text = text.replace(k, v)
        # Contextual fallback for remaining smart-quote `“` used as `fi` inside words
        text = re.sub(r"([A-Za-z])“([a-z])", r"\1fi\2", text)
        text = re.sub(r"([A-Za-z])”([a-z])", r"\1fl\2", text)
        text = re.sub(r"([A-Za-z])„([A-Za-z])", r"\1 — \2", text)
    # Strip any remaining non-printable control chars (except \n and \t) and stray Latin-1 C1 chars
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)
    return text


def _extract_runs_from_stream(stream_text: str, mode: str, space_thresh: float = -120.0) -> list[dict[str, Any]]:
    """
    Parse a single PDF content stream into ordered text runs:
      [{ "font": "/T1_2", "size": 8.5, "x": 144.5, "y": 711.4, "text": "actinomorphic", "nl": True }, ...]
    """
    runs: list[dict[str, Any]] = []
    for bt in re.finditer(r"\bBT\b(.*?)\bET\b", stream_text, re.S):
        blk = bt.group(1)
        font = ""
        tf_size = 1.0
        tm_scale = 1.0
        tx, ty = 0.0, 0.0
        pos = 0
        n = len(blk)
        new_line = True

        # Tokenize operators inside BT..ET
        while pos < n:
            c = blk[pos]
            if c in " \t\r\n":
                pos += 1
                continue
            if c == "/":
                # Font name e.g. `/T1_2 1 Tf`
                m_tf = re.match(r"(/[^\s/\[\]<>()]+)\s+(-?\d+(?:\.\d+)?)\s+Tf\b", blk[pos:])
                if m_tf:
                    font = m_tf.group(1)
                    tf_size = abs(float(m_tf.group(2)))
                    pos += m_tf.end()
                    continue
                pos += 1
                continue
            if c == "(":
                # Literal string (...) followed by Tj / ' / "
                depth = 1
                p0 = pos + 1
                pos += 1
                while pos < n and depth > 0:
                    ch = blk[pos]
                    if ch == "\\" and pos + 1 < n:
                        pos += 2
                    elif ch == "(":
                        depth += 1
                        pos += 1
                    elif ch == ")":
                        depth -= 1
                        pos += 1
                    else:
                        pos += 1
                raw_s = blk[p0 : pos - 1]
                txt = _decode_ligatures(_unescape_pdf_str(raw_s), mode)
                if txt:
                    runs.append({
                        "font": font,
                        "size": round(tf_size * tm_scale, 2),
                        "x": round(tx, 1),
                        "y": round(ty, 1),
                        "text": txt,
                        "nl": new_line,
                    })
                    new_line = False
                continue
            if c == "[":
                # TJ array
                pos += 1
                parts: list[str] = []
                while pos < n and blk[pos] != "]":
                    ch = blk[pos]
                    if ch == "(":
                        depth = 1
                        p0 = pos + 1
                        pos += 1
                        while pos < n and depth > 0:
                            cc = blk[pos]
                            if cc == "\\" and pos + 1 < n:
                                pos += 2
                            elif cc == "(":
                                depth += 1
                                pos += 1
                            elif cc == ")":
                                depth -= 1
                                pos += 1
                            else:
                                pos += 1
                        parts.append(_unescape_pdf_str(blk[p0 : pos - 1]))
                    elif ch in "-0123456789.":
                        mn = re.match(r"-?\d+(?:\.\d+)?", blk[pos:])
                        if mn:
                            val = float(mn.group(0))
                            if val <= space_thresh:
                                parts.append(" ")
                            pos += mn.end()
                        else:
                            pos += 1
                    else:
                        pos += 1
                if pos < n and blk[pos] == "]":
                    pos += 1
                txt = _decode_ligatures("".join(parts), mode)
                if txt:
                    runs.append({
                        "font": font,
                        "size": round(tf_size * tm_scale, 2),
                        "x": round(tx, 1),
                        "y": round(ty, 1),
                        "text": txt,
                        "nl": new_line,
                    })
                    new_line = False
                continue
            if c in "-0123456789.":
                # Check 6-number Tm matrix: a b c d e f Tm
                m_tm = re.match(
                    r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+Tm\b",
                    blk[pos:],
                )
                if m_tm:
                    a = abs(float(m_tm.group(1)))
                    d = abs(float(m_tm.group(4)))
                    tm_scale = max(a, d) if max(a, d) > 0 else 1.0
                    nx, ny = float(m_tm.group(5)), float(m_tm.group(6))
                    if abs(ny - ty) > 2.0 or nx < tx - 20.0:
                        new_line = True
                    tx, ty = nx, ny
                    pos += m_tm.end()
                    continue
                # Check 2-number Td / TD
                m_td = re.match(r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(?:Td|TD)\b", blk[pos:])
                if m_td:
                    dx, dy = float(m_td.group(1)), float(m_td.group(2))
                    tx += dx * tm_scale
                    ty += dy * tm_scale
                    if abs(dy) > 0.3:
                        new_line = True
                    pos += m_td.end()
                    continue
                # Skip any other numeric operand
                mn = re.match(r"-?\d+(?:\.\d+)?", blk[pos:])
                pos += mn.end() if mn else 1
                continue
            if c == "T" and pos + 1 < n and blk[pos + 1] == "*":
                new_line = True
                pos += 2
                continue
            pos += 1
    return runs


def _iter_decompressed_streams(pdf_path: Path) -> list[str]:
    raw = pdf_path.read_bytes()
    streams: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        try:
            dec = zlib.decompress(m.group(1))
        except Exception:
            continue
        if b"BT" in dec and (b"Tj" in dec or b"TJ" in dec):
            s = dec.decode("latin1", errors="ignore")
            if len(s) > 200:
                streams.append(s)
    return streams


def _clean_ws(s: str) -> str:
    s = re.sub(r"-\s*\n\s*", "-", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([,.;:?!])", r"\1", s)
    s = re.sub(r"(\()\s+", r"\1", s)
    s = re.sub(r"\s+(\))", r"\1", s)
    return s.strip()


def _dehyphenate(text: str) -> str:
    """Rejoin line-wrap hyphenation while keeping genuine botanical hyphens (e.g. cup-shaped, star-like)."""
    keep_right = ("shaped", "like", "veined", "nerved", "lobed", "parted", "cleft", "toothed",
                  "celled", "seeded", "flowered", "leaved", "stalked", "winged", "angled",
                  "ribbed", "keeled", "tipped", "pointed", "headed", "valved", "fid", "merous",
                  "ranked", "sided", "pinnate", "partite", "sect", "ferous", "form", "ate")
    def _join(m: re.Match) -> str:
        left, right = m.group(1), m.group(2)
        if right.lower().startswith(keep_right) or left.lower() in ("sub", "semi", "pseudo", "quasi", "non", "half", "many", "few", "one", "two", "three", "four", "five", "multi", "short", "long", "broad", "narrow", "flat", "thin", "thick", "cross", "self"):
            return f"{left}-{right}"
        return f"{left}{right}"
    return re.sub(r"([A-Za-z]{2,})-\s+([a-z]{2,})", _join, text)


# ---------------------------------------------------------------------------
# 1. Parser for The Kew Plant Glossary (Henk Beentje, RBG Kew)
# ---------------------------------------------------------------------------
def parse_kew_glossary(pdf_path: Path) -> list[dict[str, Any]]:
    """
    In The Kew Plant Glossary:
      - Headwords are rendered in bold font (8.5pt) followed by regular font starting with `,`
      - Cross-ref labels (`OPPOSITE:`, `SYN.`, `SEE ALSO`) appear in small-caps (8pt initial + 6pt rest)
        followed by bold target words (8.5pt) NOT followed by a comma!
      - Pages start at the A-Z glossary body (after preface/acknowledgements) and stop before the
        end illustrations/bibliography.
    """
    streams = _iter_decompressed_streams(pdf_path)
    entries: list[dict[str, Any]] = []

    for st_idx, st in enumerate(streams):
        runs = _extract_runs_from_stream(st, mode="kew", space_thresh=-130.0)
        if not runs:
            continue
        # Detect glossary pages: they contain bold 8.5pt words followed immediately by `,`
        # Identify which font on this page is the bold headword font (8.5pt followed by `,`)
        font_comma_hits: dict[str, int] = defaultdict(int)
        for i in range(len(runs) - 1):
            r = runs[i]
            nxt = runs[i + 1]
            if 8.0 <= r["size"] <= 9.2 and nxt["text"].lstrip().startswith(","):
                if re.match(r"^[a-zA-Z\-][a-zA-Z\-\s'’\(\)]{0,45}$", r["text"].strip()):
                    font_comma_hits[r["font"]] += 1
        if not font_comma_hits:
            continue
        head_font = max(font_comma_hits, key=font_comma_hits.get)
        if font_comma_hits[head_font] < 3:
            continue

        # Walk runs on this glossary page
        cur_term = ""
        cur_parts: list[str] = []
        cur_opposites: list[str] = []
        cur_syns: list[str] = []
        cur_see: list[str] = []
        ref_mode = ""  # '' | 'opp' | 'syn' | 'see'

        def flush_entry():
            nonlocal cur_term, cur_parts, cur_opposites, cur_syns, cur_see, ref_mode
            if not cur_term:
                return
            term_clean = _clean_ws(cur_term).strip(" ,.;:")
            raw_def = _dehyphenate(_clean_ws(" ".join(cur_parts))).lstrip(",; ").strip()
            # Clean up trailing cross-ref markers if duplicated
            if term_clean and raw_def and len(term_clean) <= 60 and not term_clean.isupper():
                entries.append({
                    "term": term_clean,
                    "def": raw_def,
                    "opp": [x for x in dict.fromkeys(cur_opposites) if x],
                    "syn": [x for x in dict.fromkeys(cur_syns) if x],
                    "see": [x for x in dict.fromkeys(cur_see) if x],
                    "source": "Kew",
                })
            cur_term = ""
            cur_parts = []
            cur_opposites = []
            cur_syns = []
            cur_see = []
            ref_mode = ""

        # Skip running header/page number (top of page: y > 740 or y < 130 with digits/ALLCAPS)
        i = 0
        while i < len(runs):
            r = runs[i]
            txt = r["text"].strip()
            if not txt:
                i += 1
                continue
            # Skip running headers like `ACTINOMORPHIC…AERIAL LEAVES` or bare page numbers
            if re.match(r"^\d{1,3}$", txt) or ("…" in txt and txt.isupper()):
                i += 1
                continue
            if len(txt) == 1 and txt.isupper() and r["size"] >= 14:
                # Section letter banner `A`, `B`, `C`...
                flush_entry()
                i += 1
                continue

            # Detect small-caps label sequences like `O` + `PPOSITE` + `:` or `S` + `EE` / `S` + `YN`
            if r["font"] != head_font and r["size"] <= 8.2 and i + 1 < len(runs) and runs[i + 1]["size"] <= 6.5:
                sc_word = txt
                j = i + 1
                while j < len(runs) and runs[j]["font"] != head_font and runs[j]["size"] <= 8.2 and not runs[j]["nl"]:
                    sc_word += runs[j]["text"].strip()
                    j += 1
                    if sc_word.endswith(":"):
                        break
                sc_up = sc_word.upper()
                if "OPPOSITE" in sc_up:
                    ref_mode = "opp"
                    i = j
                    continue
                if "SYN" in sc_up:
                    ref_mode = "syn"
                    i = j
                    continue
                if "SEE" in sc_up or "COMPARE" in sc_up:
                    ref_mode = "see"
                    i = j
                    continue

            # Check if this run is a NEW headword (head_font, 8.0-9.2pt, followed by `,` or another head_font run then `,`)
            if r["font"] == head_font and 8.0 <= r["size"] <= 9.2:
                # Gather contiguous head_font runs on same/wrapped headword
                hw_tokens = [txt]
                j = i + 1
                while j < len(runs) and runs[j]["font"] == head_font and 8.0 <= runs[j]["size"] <= 9.2:
                    # Stop if newline and previous already had ref_mode
                    if ref_mode and runs[j]["nl"]:
                        break
                    hw_tokens.append(runs[j]["text"].strip())
                    j += 1
                hw_str = _clean_ws(" ".join(hw_tokens))
                nxt_txt = runs[j]["text"].lstrip() if j < len(runs) else ""

                # Is this a cross-reference target (after OPPOSITE:/SYN:/SEE or `=`)?
                if ref_mode and not nxt_txt.startswith(","):
                    if ref_mode == "opp":
                        cur_opposites.append(hw_str.strip(".,; "))
                    elif ref_mode == "syn":
                        cur_syns.append(hw_str.strip(".,; "))
                    else:
                        cur_see.append(hw_str.strip(".,; "))
                    i = j
                    continue

                if cur_parts and cur_parts[-1].rstrip().endswith("=") and not nxt_txt.startswith(","):
                    cur_syns.append(hw_str.strip(".,; "))
                    cur_parts.append(hw_str)
                    i = j
                    continue

                # If followed by `,` (or starts a new line when not in ref_mode and looks like lowercase headword)
                if nxt_txt.startswith(",") or (r["nl"] and not ref_mode and re.match(r"^[a-z][a-z\-\s]{1,35}$", hw_str)):
                    flush_entry()
                    cur_term = hw_str
                    ref_mode = ""
                    i = j
                    continue

                # Otherwise inline bold term inside definition (e.g. `1.`, `2.`, or emphasis)
                if cur_term:
                    cur_parts.append(hw_str)
                i = j
                continue

            # Regular definition text
            if cur_term:
                if ref_mode:
                    # Wait: e.g. `, ` between multiple opposite terms, or `=`
                    if txt in (",", ";", "or", "and"):
                        i += 1
                        continue
                    ref_mode = ""
                # Handle inline `= term` synonym in regular text
                if txt == "=":
                    cur_parts.append("=")
                else:
                    cur_parts.append(txt)
            i += 1

        flush_entry()

    return entries


# ---------------------------------------------------------------------------
# 2. Parser for Illustrated Plant Glossary (Enid Mayfield, CSIRO)
# ---------------------------------------------------------------------------
def parse_illustrated_plant_glossary(pdf_path: Path) -> list[dict[str, Any]]:
    """
    In Illustrated Plant Glossary (Enid Mayfield):
      - Headwords: 10.6 - 11.6 pt bold font
      - Definitions: 9.6 - 10.4 pt regular/italic font
      - Illustration labels: <= 8.8 pt (cleanly ignored!)
      - Cross-refs: `= synonym`, `cf. related`, `pl. plural`, `adj. adjective`, `n. noun`
    """
    streams = _iter_decompressed_streams(pdf_path)
    entries: list[dict[str, Any]] = []

    for st in streams:
        runs = _extract_runs_from_stream(st, mode="ipg", space_thresh=-130.0)
        if not runs:
            continue
        # Only process glossary A-Z pages (have >= 2 headword runs around 11pt AND body text around 10pt)
        hw_cnt = sum(1 for r in runs if 10.6 <= r["size"] <= 11.6 and len(r["text"].strip()) >= 2)
        body_cnt = sum(1 for r in runs if 9.5 <= r["size"] <= 10.4 and len(r["text"].strip()) >= 4)
        if hw_cnt < 2 or body_cnt < 4:
            continue

        cur_term_parts: list[str] = []
        cur_def_parts: list[str] = []
        in_head = False

        def flush():
            nonlocal cur_term_parts, cur_def_parts, in_head
            if not cur_term_parts or not cur_def_parts:
                cur_term_parts = []
                cur_def_parts = []
                in_head = False
                return
            term_raw = _clean_ws(" ".join(cur_term_parts))
            def_raw = _dehyphenate(_clean_ws(" ".join(cur_def_parts)))
            # Strip trailing grammatical notes from primary headword while keeping aliases
            # e.g., `archegone, archegonium, pl. archegonia` -> primary `archegonium` / keep full display
            if term_raw and def_raw and len(term_raw) <= 65 and len(def_raw) >= 6:
                # Skip pure back-of-book page pointers (e.g. `page 284`) and bibliography entries
                if re.match(r"^(?:see\s+)?page\s+\d+\.?$", def_raw, re.I):
                    cur_term_parts = []
                    cur_def_parts = []
                    in_head = False
                    return
                if re.search(r"\b(?:Flora of Australia|CSIRO Publishing|ISBN|Botanical Gardens|Illustrated Glossary)\b", term_raw, re.I):
                    cur_term_parts = []
                    cur_def_parts = []
                    in_head = False
                    return
                # Filter out foreword/chapter headers (all uppercase or starting with digits)
                if not term_raw.isupper() and not re.match(r"^\d+", term_raw):
                    # Extract `= synonym` and `cf. ...` from definition tail
                    syns: list[str] = []
                    sees: list[str] = []
                    m_eq = re.search(r"(?:^|\s)=\s*([A-Za-z][A-Za-z\-\s,]{1,50}?)(?=\s*(?:cf\.|opp\.|$))", def_raw)
                    if m_eq:
                        syns = [x.strip(" .;,") for x in m_eq.group(1).split(",") if x.strip(" .;,")]
                    m_cf = re.search(r"\bcf\.\s*([A-Za-z][A-Za-z\-\s,]{1,80}?)(?=\s*(?:=|$))", def_raw)
                    if m_cf:
                        sees = [x.strip(" .;,") for x in m_cf.group(1).split(",") if x.strip(" .;,")]
                    entries.append({
                        "term": term_raw.strip(" ,.;:"),
                        "def": def_raw,
                        "opp": [],
                        "syn": syns[:5],
                        "see": sees[:6],
                        "source": "CSIRO",
                    })
            cur_term_parts = []
            cur_def_parts = []
            in_head = False

        for r in runs:
            sz = r["size"]
            txt = r["text"].strip()
            if not txt:
                continue
            # Ignore page numbers at bottom/top (y < 55 or y > 760)
            if r["y"] < 55 or r["y"] > 760:
                continue
            # Ignore <= 8.8pt diagram labels & >= 15pt section letter banners
            if sz <= 8.8:
                continue
            if sz >= 14.0:
                flush()
                continue

            if 10.6 <= sz <= 11.6:
                if not in_head:
                    flush()
                    in_head = True
                cur_term_parts.append(txt)
            elif 9.5 <= sz <= 10.4:
                if cur_term_parts:
                    in_head = False
                    cur_def_parts.append(txt)

        flush()

    return entries


# ---------------------------------------------------------------------------
# 3. Parser for Botany Illustrated (Glimn-Lacy & Kaufman)
# ---------------------------------------------------------------------------
def parse_botany_illustrated(pdf_path: Path) -> list[dict[str, Any]]:
    """
    In Botany Illustrated:
      - Core concept headwords appear in `/F3` (Helvetica-Bold, ~9.96pt) ending with `.`
        followed immediately on the same baseline by `/F1` (Helvetica Regular, ~9.96pt) explanation!
    """
    streams = _iter_decompressed_streams(pdf_path)
    entries: list[dict[str, Any]] = []

    for st in streams:
        runs = _extract_runs_from_stream(st, mode="bi", space_thresh=-140.0)
        if not runs:
            continue

        cur_term = ""
        cur_def_parts: list[str] = []

        def flush():
            nonlocal cur_term, cur_def_parts
            if cur_term and cur_def_parts:
                t = _clean_ws(cur_term).rstrip(".")
                d = _dehyphenate(_clean_ws(" ".join(cur_def_parts)))
                # Keep concise botanical concept definitions (avoid chapter-length essays or figure callouts)
                if 3 <= len(t) <= 45 and 15 <= len(d) <= 650 and not re.match(r"^\d+", t):
                    # Remove inline figure letter refs like ` (a)`, ` (b, c)` for cleaner dictionary reading
                    d_clean = re.sub(r"\s*\([a-z](?:\s*,\s*[a-z])*\)", "", d)
                    d_clean = re.sub(r"\s*\(see\s+\d+\)", "", d_clean)
                    d_clean = _clean_ws(d_clean)
                    if len(d_clean) >= 15:
                        entries.append({
                            "term": t,
                            "def": d_clean,
                            "opp": [],
                            "syn": [],
                            "see": [],
                            "source": "BotanyIllus",
                        })
            cur_term = ""
            cur_def_parts = []

        for i, r in enumerate(runs):
            txt = r["text"].strip()
            if not txt:
                continue
            if r["size"] > 11.5:
                # Page title / section header
                flush()
                continue
            if r["font"] == "/F3" and 9.0 <= r["size"] <= 10.5:
                # Bold headword ending with `.` (e.g. `Deciduous.`, `Evergreen.`, `Phyllotaxy.`)
                if txt.endswith(".") and re.match(r"^[A-Z][A-Za-z\-\s']{2,42}\.$", txt):
                    flush()
                    cur_term = txt
                    continue
                else:
                    # Sub-heading without period (e.g. `Persistence`, `Leaf Types`) -> ends previous term
                    flush()
                    continue
            if cur_term and 9.0 <= r["size"] <= 10.5:
                cur_def_parts.append(txt)

        flush()

    return entries


# ---------------------------------------------------------------------------
# 4. Unified Deduplicated Botanical Dictionary Compiler
# ---------------------------------------------------------------------------
def _norm_term_key(term: str) -> str:
    # Take primary headword before `, ` or ` (` for deduplication key
    base = re.split(r"[,;(]", term)[0].strip().lower()
    base = re.sub(r"\s+", " ", base)
    return base


def build_botanical_dictionary(ref_dir: Path, trait_en_to_zh: dict[str, str] | None = None) -> dict[str, Any]:
    """
    Compiles a single unified, deduplicated offline English botanical dictionary
    from all 3 PDFs in Reference/, enriched with verified Chinese equivalents
    from our app's bilingual trait/glossary table where exact matches exist.
    """
    kew_path = ref_dir / "The Kew Plant Glossary.pdf"
    ipg_path = ref_dir / "Illustrated Plant Glossary.pdf"
    bi_path = ref_dir / "Botany Illustrated.pdf"

    kew_raw = parse_kew_glossary(kew_path) if kew_path.exists() else []
    ipg_raw = parse_illustrated_plant_glossary(ipg_path) if ipg_path.exists() else []
    bi_raw = parse_botany_illustrated(bi_path) if bi_path.exists() else []

    merged: dict[str, dict[str, Any]] = {}

    def ingest(items: list[dict[str, Any]], src_code: str):
        for it in items:
            raw_term = it["term"]
            # Handle comma-separated headword variants in Illustrated Plant Glossary e.g. `archegone, archegonium, pl. archegonia`
            display_term = raw_term
            aliases: list[str] = []
            if "," in raw_term:
                parts = [p.strip() for p in raw_term.split(",") if p.strip()]
                primary = parts[0]
                for p in parts[1:]:
                    # Strip grammatical prefixes like `pl. `, `adj. `, `n. `
                    clean_p = re.sub(r"^(?:pl|adj|n|v|sing|adv)\.\s*", "", p, flags=re.I).strip()
                    if clean_p and clean_p.lower() != primary.lower():
                        aliases.append(clean_p)
            else:
                primary = raw_term

            key = _norm_term_key(primary)
            if not key or len(key) < 2 or not re.match(r"^[a-z]", key):
                continue
            # Filter out obvious non-terms (pure numbers, Roman numerals, figure headers)
            if re.match(r"^(?:page|figure|fig|plate|table|contents|index|preface|glossary|introduction|references|acknowledgements)$", key):
                continue

            if key not in merged:
                merged[key] = {
                    "k": key,
                    "t": primary,
                    "a": [],           # aliases / plural forms
                    "zh": "",          # verified Chinese equivalent (if matched)
                    "defs": [],        # [{ "s": "Kew"|"CSIRO"|"BotanyIllus", "d": "..." }]
                    "opp": [],
                    "syn": [],
                    "see": [],
                }
            rec = merged[key]
            for al in aliases:
                if al not in rec["a"] and al.lower() != rec["t"].lower():
                    rec["a"].append(al)
            # Add definition if this source doesn't already have an identical one
            existing_srcs = {d["s"] for d in rec["defs"]}
            if src_code not in existing_srcs:
                rec["defs"].append({"s": src_code, "d": it["def"]})
            for x in it.get("opp", []):
                if x and x not in rec["opp"]:
                    rec["opp"].append(x)
            for x in it.get("syn", []):
                if x and x not in rec["syn"]:
                    rec["syn"].append(x)
            for x in it.get("see", []):
                if x and x not in rec["see"]:
                    rec["see"].append(x)

    # Priority order: 1. Kew (concise RBG Kew field standard), 2. CSIRO Illustrated Plant Glossary, 3. Botany Illustrated
    ingest(kew_raw, "Kew")
    ingest(ipg_raw, "CSIRO")
    ingest(bi_raw, "BotanyIllus")

    # Attach verified Chinese equivalents from our bilingual trait/glossary table (zero fabricated translations!)
    zh_map = trait_en_to_zh or {}
    zh_matched = 0
    for key, rec in merged.items():
        if key in zh_map:
            rec["zh"] = zh_map[key]
            zh_matched += 1
        else:
            for al in rec["a"]:
                if al.lower() in zh_map:
                    rec["zh"] = zh_map[al.lower()]
                    zh_matched += 1
                    break

    # Sort alphabetically by normalized term key
    entries_sorted = [merged[k] for k in sorted(merged.keys())]

    # Trim empty optional fields to keep JSON ultra-compact for offline hiking PWA
    compact_entries = []
    for rec in entries_sorted:
        obj: dict[str, Any] = {
            "t": rec["t"],
            "defs": rec["defs"],
        }
        if rec["a"]:
            obj["a"] = rec["a"][:5]
        if rec["zh"]:
            obj["zh"] = rec["zh"]
        if rec["opp"]:
            obj["opp"] = rec["opp"][:5]
        if rec["syn"]:
            obj["syn"] = rec["syn"][:5]
        if rec["see"]:
            obj["see"] = rec["see"][:6]
        compact_entries.append(obj)

    return {
        "sources": [
            {"id": "Kew", "name": "The Kew Plant Glossary", "short": "Kew", "author": "Henk Beentje (Royal Botanic Gardens, Kew)", "count": len(kew_raw)},
            {"id": "CSIRO", "name": "Illustrated Plant Glossary", "short": "CSIRO Illustrated", "author": "Enid Mayfield (CSIRO Publishing)", "count": len(ipg_raw)},
            {"id": "BotanyIllus", "name": "Botany Illustrated", "short": "Botany Illustrated", "author": "Janice Glimn-Lacy & Peter B. Kaufman", "count": len(bi_raw)},
        ],
        "stats": {
            "totalTerms": len(compact_entries),
            "kewRaw": len(kew_raw),
            "csiroRaw": len(ipg_raw),
            "botanyIllusRaw": len(bi_raw),
            "zhLinked": zh_matched,
        },
        "entries": compact_entries,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    res = build_botanical_dictionary(root / "Reference")
    print("=== Botanical English Dictionary Extraction Summary ===")
    for k, v in res["stats"].items():
        print(f"  {k:16s}: {v}")
    # Spot-check 12 key botanical terms
    by_t = {e["t"].lower(): e for e in res["entries"]}
    print("\n=== Spot-Check Key Botanical Terms ===")
    for w in ["acuminate", "glabrous", "puberulent", "stellate", "stipule", "petiole", "cuneate", "caducous", "actinomorphic", "pneumatophore", "deciduous", "indusium"]:
        e = by_t.get(w)
        if e:
            print(f"  [{e['t']}] ({len(e['defs'])} sources) -> {e['defs'][0]['s']}: {e['defs'][0]['d'][:110]}")
            if len(e["defs"]) > 1:
                print(f"      + {e['defs'][1]['s']}: {e['defs'][1]['d'][:95]}")
        else:
            print(f"  [{w}] NOT FOUND")
