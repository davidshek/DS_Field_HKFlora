#!/usr/bin/env python3
"""
Botanical Latin Etymology & Flower Lore PDF Compiler (Pure Python stdlib)
=========================================================================
Parses four authoritative read-only reference PDFs in Reference/:
  1. The Names of Plants (David Gledhill, Cambridge Univ. Press)     -> src: "Gledhill"
  2. Plant Names Simplified (A.T. Johnson & H.A. Smith)              -> src: "JohnsonSmith"
  3. A Portable Latin for Gardeners (Lorraine Harrison)              -> src: "Harrison"
  4. The Complete Language of Flowers - Pocket Edition (S.T. Dietz)  -> src: "Dietz" (flower lore)

Zero external dependencies: uses only Python stdlib (mmap, re, zlib, json, time).
NEVER modifies Reference/ PDFs.
Outputs compact offline JSON to app/data/latin_dict.json.
"""
from __future__ import annotations

import json
import mmap
import re
import time
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
OUT_PATH = ROOT_DIR / "app" / "data" / "latin_dict.json"

BOOK_FILES = {
    "Gledhill": "The Names of Plants.pdf",
    "JohnsonSmith": "Plant Names Simplified.pdf",
    "Harrison": "A Portable Latin for Gardeners More than 1,500 Essential Plant Names and the Secrets They Contain.pdf",
    "Dietz": "The Complete Language of Flowers A Definitive and Illustrated History - Pocket Edition.pdf",
}

SOURCES_META = [
    {
        "id": "Gledhill",
        "title": "The Names of Plants",
        "short": "Names of Plants",
        "author": "David Gledhill (Cambridge Univ. Press)",
    },
    {
        "id": "JohnsonSmith",
        "title": "Plant Names Simplified",
        "short": "Plant Names Simplified",
        "author": "A. T. Johnson & H. A. Smith",
    },
    {
        "id": "Harrison",
        "title": "A Portable Latin for Gardeners",
        "short": "Latin for Gardeners",
        "author": "Lorraine Harrison",
    },
    {
        "id": "Dietz",
        "title": "The Complete Language of Flowers",
        "short": "Language of Flowers",
        "author": "S. Theresa Dietz",
    },
]


# ---------------------------------------------------------------------------
# Generic Pure-Python PDF Reader (/ObjStm, /ToUnicode CMaps, Form XObjects)
# ---------------------------------------------------------------------------
class PurePdfReader:
    def __init__(self, path: Path):
        self.path = path
        self._f = open(path, "rb")
        self._mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
        self.obj_spans: dict[int, tuple[int, int]] = {}
        self.objs_from_stm: dict[int, bytes] = {}
        self._cmap_cache: dict[int, tuple[int, dict[bytes, str]] | None] = {}
        self._index_objects()

    def close(self):
        try:
            self._mm.close()
        finally:
            self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _index_objects(self):
        mm = self._mm
        for m in re.finditer(rb"(?:^|[\r\n])(\d+)\s+0\s+obj\b", mm):
            oid = int(m.group(1))
            start = m.end()
            end = mm.find(b"endobj", start)
            if end != -1:
                self.obj_spans[oid] = (start, end)
        # Decompress PDF 1.5+ /ObjStm object streams
        for oid, (s, e) in self.obj_spans.items():
            head = mm[s : min(e, s + 350)]
            if b"/ObjStm" not in head:
                continue
            body = mm[s:e]
            si = body.find(b"stream")
            if si == -1:
                continue
            hdr = body[:si]
            mf = re.search(rb"/First\s+(\d+)", hdr)
            mn = re.search(rb"/N\s+(\d+)", hdr)
            if not (mf and mn):
                continue
            first, n_cnt = int(mf.group(1)), int(mn.group(1))
            st_start = si + 6
            if body[st_start : st_start + 2] == b"\r\n":
                st_start += 2
            elif body[st_start : st_start + 1] in (b"\n", b"\r"):
                st_start += 1
            raw = body[st_start : body.rfind(b"endstream")].rstrip(b"\r\n")
            try:
                dec = zlib.decompress(raw)
            except Exception:
                try:
                    dec = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    continue
            nums = [int(x) for x in dec[:first].split()]
            for i in range(n_cnt):
                sub_id = nums[2 * i]
                off = first + nums[2 * i + 1]
                nxt = first + nums[2 * (i + 1) + 1] if i + 1 < n_cnt else len(dec)
                self.objs_from_stm[sub_id] = dec[off:nxt]

    def get_obj(self, oid: int) -> bytes:
        if oid in self.objs_from_stm:
            return self.objs_from_stm[oid]
        sp = self.obj_spans.get(oid)
        if sp:
            return self._mm[sp[0] : sp[1]]
        return b""

    def get_stream(self, oid: int) -> bytes | None:
        sp = self.obj_spans.get(oid)
        if not sp:
            return None
        body = self._mm[sp[0] : sp[1]]
        si = body.find(b"stream")
        if si == -1:
            return None
        hdr = body[:si]
        if b"/Subtype/Image" in hdr or b"/Subtype /Image" in hdr:
            return None
        st_start = si + 6
        if body[st_start : st_start + 2] == b"\r\n":
            st_start += 2
        elif body[st_start : st_start + 1] in (b"\n", b"\r"):
            st_start += 1
        end = body.rfind(b"endstream")
        if end == -1:
            return None
        raw = body[st_start:end].rstrip(b"\r\n")
        if b"/FlateDecode" in hdr:
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    return None
        return raw

    def get_ordered_pages(self) -> list[int]:
        """Traverse the PDF /Pages -> /Kids tree in exact reading order."""
        # Collect all candidate /Pages roots from any /Catalog objects
        roots: list[int] = []
        all_oids = list(self.objs_from_stm.keys()) + list(self.obj_spans.keys())
        for oid in all_oids:
            b = self.get_obj(oid)
            # Skip streams
            if b"stream" in b[:200] and b"/Type" not in b[:200]:
                continue
            if re.search(rb"/Type\s*/Catalog\b", b):
                m = re.search(rb"/Pages\s+(\d+)\s+0\s+R", b)
                if m:
                    roots.append(int(m.group(1)))

        def walk_root(root_id: int) -> list[int]:
            pages: list[int] = []
            visited: set[int] = set()

            def walk(oid: int):
                if oid in visited:
                    return
                visited.add(oid)
                b = self.get_obj(oid)
                if not b:
                    return
                # Check /Type /Pages anywhere in dict (not just first 400 bytes!)
                if re.search(rb"/Type\s*/Pages\b", b):
                    km = re.search(rb"/Kids\s*\[(.*?)\]", b, re.S)
                    if km:
                        for cid in re.findall(rb"(\d+)\s+0\s+R", km.group(1)):
                            walk(int(cid))
                    else:
                        km_ref = re.search(rb"/Kids\s+(\d+)\s+0\s+R", b)
                        if km_ref:
                            kb = self.get_obj(int(km_ref.group(1)))
                            for cid in re.findall(rb"(\d+)\s+0\s+R", kb):
                                walk(int(cid))
                elif re.search(rb"/Type\s*/Page\b", b):
                    pages.append(oid)

            walk(root_id)
            return pages

        best_pages: list[int] = []
        for r in roots:
            p = walk_root(r)
            if len(p) > len(best_pages):
                best_pages = p

        if not best_pages:
            for oid in sorted(set(all_oids)):
                b = self.get_obj(oid)
                if len(b) < 8000 and re.search(rb"/Type\s*/Page\b", b) and not re.search(rb"/Type\s*/Pages\b", b):
                    best_pages.append(oid)
        return best_pages

    @staticmethod
    def parse_cmap(cmap_bytes: bytes) -> dict[bytes, str]:
        text = cmap_bytes.decode("latin1", errors="ignore")
        mapping: dict[bytes, str] = {}
        for blk in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
            for s_h, d_h in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
                try:
                    mapping[bytes.fromhex(s_h)] = bytes.fromhex(d_h).decode("utf-16-be", errors="ignore")
                except Exception:
                    pass
        for blk in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
            for line in blk.splitlines():
                m1 = re.match(r"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", line)
                if m1:
                    sh, eh, dh = m1.groups()
                    sl = len(sh) // 2
                    sv, ev, dv = int(sh, 16), int(eh, 16), int(dh, 16)
                    for i in range(ev - sv + 1):
                        if dv + i < 0x110000:
                            mapping[(sv + i).to_bytes(sl, "big")] = chr(dv + i)
                else:
                    m2 = re.match(r"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", line)
                    if m2:
                        sh, eh, arr = m2.groups()
                        sl = len(sh) // 2
                        sv = int(sh, 16)
                        for i, vh in enumerate(re.findall(r"<([0-9A-Fa-f]+)>", arr)):
                            try:
                                mapping[(sv + i).to_bytes(sl, "big")] = bytes.fromhex(vh).decode("utf-16-be", errors="ignore")
                            except Exception:
                                pass
        return mapping

    def get_font_cmap(self, foid: int) -> tuple[int, dict[bytes, str]] | None:
        if foid in self._cmap_cache:
            return self._cmap_cache[foid]
        fb = self.get_obj(foid)
        res = None
        m = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", fb)
        if m:
            dec = self.get_stream(int(m.group(1)))
            if dec:
                cm = self.parse_cmap(dec)
                if cm:
                    klen = len(next(iter(cm.keys())))
                    res = (klen, cm)
        self._cmap_cache[foid] = res
        return res

    def get_font_base_name(self, foid: int) -> str:
        fb = self.get_obj(foid)
        m = re.search(rb"/BaseFont\s*/([^\s/<>\[\]]+)", fb)
        if m:
            return m.group(1).decode("latin1", errors="ignore")
        dm = re.search(rb"/DescendantFonts\s*\[\s*(\d+)\s+0\s+R", fb)
        if dm:
            dfb = self.get_obj(int(dm.group(1)))
            m2 = re.search(rb"/BaseFont\s*/([^\s/<>\[\]]+)", dfb)
            if m2:
                return m2.group(1).decode("latin1", errors="ignore")
        return ""

    def resolve_resources(self, obj_bytes: bytes) -> tuple[dict[str, tuple[int, dict[bytes, str]] | None], dict[str, str], dict[str, int]]:
        res = obj_bytes
        rm = re.search(rb"/Resources\s+(\d+)\s+0\s+R", obj_bytes[:1500])
        if rm:
            res = self.get_obj(int(rm.group(1)))
        else:
            rm_inl = re.search(rb"/Resources\s*<<", obj_bytes[:2000])
            if rm_inl:
                res = obj_bytes[rm_inl.start() : rm_inl.start() + 5000]

        fm_ref = re.search(rb"/Font\s+(\d+)\s+0\s+R", res)
        if fm_ref:
            fb = self.get_obj(int(fm_ref.group(1)))
        else:
            fm_inl = re.search(rb"/Font\s*<<(.*?)>>", res, re.S)
            fb = fm_inl.group(1) if fm_inl else res

        fmaps: dict[str, tuple[int, dict[bytes, str]] | None] = {}
        fnames: dict[str, str] = {}
        for fn, foid_b in re.findall(rb"/([A-Za-z0-9_+-]+)\s+(\d+)\s+0\s+R", fb):
            key = fn.decode("latin1")
            foid = int(foid_b)
            fmaps[key] = self.get_font_cmap(foid)
            fnames[key] = self.get_font_base_name(foid)

        xm_ref = re.search(rb"/XObject\s+(\d+)\s+0\s+R", res)
        if xm_ref:
            xb = self.get_obj(int(xm_ref.group(1)))
        else:
            xm_inl = re.search(rb"/XObject\s*<<(.*?)>>", res, re.S)
            xb = xm_inl.group(1) if xm_inl else b""
        xobjs = {xn.decode("latin1"): int(xoid) for xn, xoid in re.findall(rb"/([A-Za-z0-9_+-]+)\s+(\d+)\s+0\s+R", xb)}
        return fmaps, fnames, xobjs

    def get_page_contents(self, poid: int) -> bytes:
        pb = self.get_obj(poid)
        cids: list[int] = []
        cm_a = re.search(rb"/Contents\s*\[(.*?)\]", pb, re.S)
        if cm_a:
            cids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", cm_a.group(1))]
        else:
            cm_1 = re.search(rb"/Contents\s+(\d+)\s+0\s+R", pb)
            if cm_1:
                cids = [int(cm_1.group(1))]
        parts = []
        for cid in cids:
            st = self.get_stream(cid)
            if st:
                parts.append(st)
        return b"\n".join(parts)


def unescape_pdf_lit(b: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(b)
    while i < n:
        c = b[i]
        if c == 92 and i + 1 < n:
            nx = b[i + 1]
            if nx == ord("n"):
                out.append(10); i += 2
            elif nx == ord("r"):
                out.append(13); i += 2
            elif nx == ord("t"):
                out.append(9); i += 2
            elif nx == ord("b"):
                out.append(8); i += 2
            elif nx == ord("f"):
                out.append(12); i += 2
            elif nx in (ord("("), ord(")"), 92):
                out.append(nx); i += 2
            elif nx == 13 and i + 2 < n and b[i + 2] == 10:
                i += 3
            elif nx in (10, 13):
                i += 2
            elif 48 <= nx <= 55:
                octs = bytes([nx])
                j = i + 2
                while j < min(n, i + 4) and 48 <= b[j] <= 55:
                    octs += bytes([b[j]])
                    j += 1
                out.append(int(octs, 8) & 0xFF)
                i = j
            else:
                out.append(nx); i += 2
        else:
            out.append(c)
            i += 1
    return bytes(out)


def decode_bytes_with_cmap(raw: bytes, fc: tuple[int, dict[bytes, str]] | None, fallback_enc: str = "cp1252") -> str:
    if not fc:
        return raw.decode(fallback_enc, errors="replace")
    klen, cm = fc
    out = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i : i + klen]
        if ch in cm:
            out.append(cm[ch])
            i += klen
        else:
            out.append(chr(raw[i]) if 32 <= raw[i] < 127 else "")
            i += 1
    return "".join(out)


def clean_text(s: str) -> str:
    if not s:
        return ""
    s = (
        s.replace("\u00ad", "")
        .replace("\ufb00", "ff")
        .replace("\ufb01", "fi")
        .replace("\ufb02", "fl")
        .replace("\ufb03", "ffi")
        .replace("\ufb04", "ffl")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00a0", " ")
    )
    # Strip control chars, replacement chars, and decorative PUA icons (e.g. Harrison U+F041)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd\ue000-\uf8ff]", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def clean_gledhill_def(b: str) -> str:
    """Clean minor punctuation artifacts left where Greek SPIonic script tokens were skipped."""
    b = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", b)
    # Fix missing space before '(' or after ')' (e.g. 'tomentum(padding)', '(chinensis)from China')
    b = re.sub(r"([a-zA-Z])\(", r"\1 (", b)
    b = re.sub(r"\)([a-zA-Z])", r") \1", b)
    # Clean empty Greek script gaps like ', , ', ', -(', ', -' at end, '(, )'
    b = re.sub(r",\s*-\s*\(", " (", b)
    b = re.sub(r",\s*,\s*", ", ", b)
    b = re.sub(r"\(\s*,\s*\)", "", b)
    b = re.sub(r",\s*\)", ")", b)
    b = re.sub(r"\(\s*\)", "", b)
    b = re.sub(r"[,;\s-]+$", "", b)
    b = re.sub(r"\s{2,}", " ", b)
    return b.strip()


def normalize_headword_key(word: str) -> str:
    w = word.strip().lower()
    w = re.sub(r"^[^a-z]+|[^a-z-]+$", "", w)
    return w


def expand_latin_gender_variants(word: str, suffix_str: str) -> list[str]:
    if not suffix_str:
        return []
    out = []
    wl = word.lower()
    suffixes = re.findall(r"-([a-z]+)", suffix_str.lower())
    for suf in suffixes:
        cand = ""
        if wl.endswith("us") and suf in ("a", "um"):
            cand = word[:-2] + suf
        elif wl.endswith("is") and suf in ("e", "is"):
            cand = word[:-2] + suf
        elif wl.endswith("er") and suf in ("a", "um", "ra", "rum", "is", "e"):
            cand = (word[:-2] + suf) if suf in ("ra", "rum") else (word + suf)
        elif wl.endswith("or") and suf in ("us", "a", "um"):
            cand = word[:-2] + suf
        elif wl.endswith("ens") and suf in ("entis",):
            cand = word[:-1] + "tis"
        elif wl.endswith("es") and suf in ("is", "e"):
            cand = word[:-2] + suf
        elif wl.endswith("a") and suf in ("us", "um"):
            cand = word[:-1] + suf
        elif wl.endswith("um") and suf in ("us", "a"):
            cand = word[:-2] + suf
        if cand and cand.lower() != wl and cand not in out:
            out.append(cand)
    return out


# ---------------------------------------------------------------------------
# Parser 1: The Names of Plants (David Gledhill, Cambridge Univ. Press)
# ---------------------------------------------------------------------------
def _decode_gledhill_bytes(raw: bytes) -> str:
    out = []
    for b in raw:
        if b == 0xDE:
            out.append("fi")
        elif b == 0xDF:
            out.append("fl")
        elif b < 128:
            out.append(chr(b))
        else:
            out.append(bytes([b]).decode("mac_roman", errors="replace"))
    return "".join(out)


def parse_gledhill(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Parse David Gledhill's 'The Names of Plants' A-Z glossary (pages ~41..425).
    Tracks true page-space (x, y) using Tm text-matrix scale (tm_sx, tm_sy) + Td/TD/T*!
    """
    entries_raw: list[tuple[str, str]] = []

    tok_re = re.compile(
        rb"/([A-Za-z0-9_+-]+)\s+([\d.]+)\s+Tf"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(T[dD])"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+Tm"
        rb"|(-?[\d.]+)\s+TL"
        rb"|\bT\*"
        rb"|\[((?:\\.|[^\]])*?)\]\s*TJ"
        rb"|\(((?:\\.|[^\)])*?)\)\s*Tj",
        re.S,
    )
    arr_re = re.compile(rb"\(((?:\\.|[^\)])*?)\)|(-?\d+(?:\.\d+)?)", re.S)

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        in_glossary = False
        cur_head_parts: list[str] = []
        cur_body_parts: list[str] = []
        collecting_head = False

        def flush_entry():
            nonlocal cur_head_parts, cur_body_parts
            if cur_head_parts and cur_body_parts:
                h = clean_text(" ".join(cur_head_parts))
                b = clean_gledhill_def(clean_text(" ".join(cur_body_parts)))
                h = re.sub(r"\s+,", ",", h)
                if h and b:
                    entries_raw.append((h, b))
            cur_head_parts = []
            cur_body_parts = []

        for p_idx, poid in enumerate(pages):
            if p_idx < 39:
                continue  # Front essays end at page ~40
            st = pdf.get_page_contents(poid)
            if not st:
                continue
            _, fnames, _ = pdf.resolve_resources(pdf.get_obj(poid))

            cur_font = ""
            tm_sx, tm_sy = 1.0, 1.0
            tx, ty = 0.0, 0.0
            tl = 1.056
            lines: list[dict[str, Any]] = []
            cur_line: dict[str, Any] | None = None

            def ensure_line(x: float, y: float):
                nonlocal cur_line
                if cur_line is None or abs(y - cur_line["y"]) > 2.5:
                    cur_line = {"x": x, "y": y, "spans": []}
                    lines.append(cur_line)

            for m in tok_re.finditer(st):
                if m.group(1):
                    cur_font = m.group(1).decode("latin1")
                elif m.group(3):
                    dx, dy = float(m.group(3)), float(m.group(4))
                    tx += dx * tm_sx
                    ty += dy * tm_sy
                    if m.group(5) == b"TD":
                        tl = -dy
                elif m.group(6):
                    tm_sx = float(m.group(6)) or 1.0
                    tm_sy = float(m.group(9)) or 1.0
                    tx = float(m.group(10))
                    ty = float(m.group(11))
                elif m.group(12):
                    tl = float(m.group(12))
                elif m.group(0) == b"T*":
                    ty -= tl * tm_sy
                else:
                    if m.group(13) is not None:
                        pieces = []
                        for im in arr_re.finditer(m.group(13)):
                            if im.group(1) is not None:
                                pieces.append(_decode_gledhill_bytes(unescape_pdf_lit(im.group(1))))
                            elif im.group(2) is not None and float(im.group(2)) < -140:
                                pieces.append(" ")
                        txt = "".join(pieces)
                    else:
                        txt = _decode_gledhill_bytes(unescape_pdf_lit(m.group(14)))
                    if not txt:
                        continue
                    fname = fnames.get(cur_font, "")
                    # Skip Greek symbol font SPIonic / MathPi glitches cleanly or keep ascii
                    if "SPIonic" in fname or "MathematicalPi" in fname:
                        continue
                    ensure_line(tx, ty)
                    cur_line["spans"].append((fname, txt))

            if not lines:
                continue

            # Detect start of glossary (page 41 has "The glossary" / "a-, ab-, abs-", page 42 has "absum")
            page_flat = " ".join("".join(s[1] for s in ln["spans"]) for ln in lines[:12])
            if not in_glossary:
                if "The glossary" in page_flat or "a-, ab-, abs-" in page_flat or "absum" in page_flat:
                    in_glossary = True
                else:
                    continue
            if p_idx > 410 and ("Bibliography" in page_flat or "Further reading" in page_flat):
                flush_entry()
                break

            # Sort lines top-to-bottom; exclude top running header (y > 605) & bottom page number (y < 40)
            body_lines = [ln for ln in lines if 40 < ln["y"] < 608]
            body_lines.sort(key=lambda ln: (-round(ln["y"], 1), ln["x"]))
            if not body_lines:
                continue

            # Minimum left margin on this page (49.05pt on odd/even pages, ~56.7pt on odd pages)
            xs = [ln["x"] for ln in body_lines if "".join(s[1] for s in ln["spans"]).strip()]
            if not xs:
                continue
            min_x = min(xs)

            for ln in body_lines:
                full_txt = "".join(s[1] for s in ln["spans"]).strip()
                if not full_txt or re.fullmatch(r"[A-Z]", full_txt) or re.fullmatch(r"\d{1,3}", full_txt):
                    continue
                if full_txt.lower() == "the glossary":
                    continue

                is_at_margin = (ln["x"] - min_x) < 4.5
                first_fname = ln["spans"][0][0]
                first_is_ital = ("Ital" in first_fname or "Bold" in first_fname)

                if is_at_margin and first_is_ital:
                    flush_entry()
                    head_buf = []
                    body_buf = []
                    in_head_part = True
                    for fname, txt in ln["spans"]:
                        is_roman = ("Roman" in fname) or (not ("Ital" in fname or "Bold" in fname))
                        if in_head_part and is_roman and txt.strip():
                            in_head_part = False
                        if in_head_part:
                            head_buf.append(txt)
                        else:
                            body_buf.append(txt)
                    h_str = "".join(head_buf).strip()
                    b_str = "".join(body_buf).strip()
                    if h_str:
                        cur_head_parts = [h_str]
                        cur_body_parts = [b_str] if b_str else []
                        collecting_head = not bool(b_str)
                else:
                    if not cur_head_parts:
                        continue
                    if collecting_head:
                        head_buf = []
                        body_buf = []
                        in_head_part = True
                        for fname, txt in ln["spans"]:
                            is_roman = ("Roman" in fname) or (not ("Ital" in fname or "Bold" in fname))
                            if in_head_part and is_roman and txt.strip():
                                in_head_part = False
                            if in_head_part:
                                head_buf.append(txt)
                            else:
                                body_buf.append(txt)
                        if head_buf:
                            cur_head_parts.append("".join(head_buf).strip())
                        if body_buf:
                            cur_body_parts.append("".join(body_buf).strip())
                            collecting_head = False
                    else:
                        cur_body_parts.append(full_txt)

        flush_entry()

    parsed: list[dict[str, Any]] = []
    for h_raw, b_raw in entries_raw:
        if len(b_raw) < 3 or len(h_raw) > 130:
            continue
        h_clean = re.sub(r"\s+", " ", h_raw).strip(" ,;.")
        if not re.search(r"[A-Za-z]", h_clean):
            continue
        sub_heads = [s.strip() for s in h_clean.split(",") if s.strip()]
        for sh in sub_heads:
            m = re.match(r"^([A-Za-z][A-Za-z'-]{0,40})(?:\s+((?:-[a-z]+\b[\s,]*)+))?$", sh)
            if not m:
                m2 = re.match(r"^([A-Za-z][A-Za-z' -]{1,42}?)(?:\s+((?:-[a-z]+\b[\s,]*)+))?$", sh)
                if not m2:
                    continue
                word, variants_str = m2.group(1).strip(), (m2.group(2) or "").strip()
            else:
                word, variants_str = m.group(1).strip(), (m.group(2) or "").strip()
            if len(word) < 2 and not word.endswith("-"):
                continue
            variants = expand_latin_gender_variants(word, variants_str)
            parsed.append({
                "head": word,
                "variants": variants,
                "pron": "",
                "def": b_raw,
                "src": "Gledhill",
            })
    return parsed


# ---------------------------------------------------------------------------
# Parser 2: Plant Names Simplified (A. T. Johnson & H. A. Smith)
# ---------------------------------------------------------------------------
# Verified from context inspection of all 6 PUA glyphs in Plant Names Simplified
PNS_PUA_MAP = {
    "\ue039": "ft",
    "\ue03a": "ck",
    "\ue03b": "ch",
    "\ue03c": "tt",
    "\ue048": "Qu",
    "\ue049": "Th",
}


def parse_johnson_smith(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Parse 'Plant Names Simplified' (1-byte /ToUnicode CMaps).
    Every entry starts on a new line with:
      Headword, PRON-un-ci-A-tion[,;] definition...
    (or cross-reference: Headword, see ...)
    """
    tok_re = re.compile(
        rb"/([A-Za-z0-9_+-]+)\s+([\d.]+)\s+Tf"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(T[dD])"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+Tm"
        rb"|\bT\*"
        rb"|\[((?:\\.|[^\]])*?)\]\s*TJ"
        rb"|\(((?:\\.|[^\)])*?)\)\s*Tj"
        rb"|<([0-9A-Fa-f\s]+)>\s*Tj",
        re.S,
    )
    arr_re = re.compile(rb"\(((?:\\.|[^\)])*?)\)|<([0-9A-Fa-f\s]+)>|(-?\d+(?:\.\d+)?)", re.S)

    all_lines: list[tuple[str, str]] = []  # (first_font_key, line_text)

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        in_dict = False

        for p_idx, poid in enumerate(pages):
            if p_idx < 12:
                continue
            st = pdf.get_page_contents(poid)
            if not st:
                continue
            fmaps, _, _ = pdf.resolve_resources(pdf.get_obj(poid))

            cur_font = ""
            tm_sx, tm_sy = 1.0, 1.0
            tx, ty = 0.0, 0.0
            lines: list[dict[str, Any]] = []
            cur_line: dict[str, Any] | None = None

            def ensure_line(x: float, y: float):
                nonlocal cur_line
                if cur_line is None or abs(y - cur_line["y"]) > 2.2:
                    cur_line = {"x": x, "y": y, "parts": []}
                    lines.append(cur_line)

            for m in tok_re.finditer(st):
                if m.group(1):
                    cur_font = m.group(1).decode("latin1")
                elif m.group(3):
                    dx, dy = float(m.group(3)), float(m.group(4))
                    tx += dx * tm_sx
                    ty += dy * tm_sy
                elif m.group(6):
                    tm_sx = float(m.group(6)) or 1.0
                    tm_sy = float(m.group(9)) or 1.0
                    tx = float(m.group(10))
                    ty = float(m.group(11))
                elif m.group(0) == b"T*":
                    ty -= 12.0
                else:
                    fc = fmaps.get(cur_font)
                    if m.group(12) is not None:
                        pieces = []
                        for im in arr_re.finditer(m.group(12)):
                            if im.group(1) is not None:
                                pieces.append(decode_bytes_with_cmap(unescape_pdf_lit(im.group(1)), fc))
                            elif im.group(2) is not None:
                                try:
                                    raw_h = bytes.fromhex(re.sub(rb"\s+", b"", im.group(2)).decode("ascii"))
                                    pieces.append(decode_bytes_with_cmap(raw_h, fc))
                                except Exception:
                                    pass
                            elif im.group(3) is not None and float(im.group(3)) < -200:
                                pieces.append(" ")
                        txt = "".join(pieces)
                    elif m.group(13) is not None:
                        txt = decode_bytes_with_cmap(unescape_pdf_lit(m.group(13)), fc)
                    else:
                        try:
                            raw_h = bytes.fromhex(re.sub(rb"\s+", b"", m.group(14)).decode("ascii"))
                            txt = decode_bytes_with_cmap(raw_h, fc)
                        except Exception:
                            txt = ""
                    if not txt:
                        continue
                    for k, v in PNS_PUA_MAP.items():
                        if k in txt:
                            txt = txt.replace(k, v)
                    ensure_line(tx, ty)
                    cur_line["parts"].append((cur_font, txt))

            if not lines:
                continue
            # Plant Names Simplified uses an inverted Y coordinate system (Y increases downward)!
            lines.sort(key=lambda ln: (round(ln["y"], 1), ln["x"]))

            page_lines = []
            for ln in lines:
                t = clean_text("".join(p[1] for p in ln["parts"]))
                if not t or re.fullmatch(r"\d{1,3}", t) or re.fullmatch(r"[A-Z]", t):
                    continue
                if not in_dict:
                    if re.match(r"^(Abelia|Abies|Acacia),", t):
                        in_dict = True
                if in_dict:
                    page_lines.append((ln["parts"][0][0], t))

            if in_dict and p_idx > 390 and any(t.upper().startswith(("GLOSSARY", "INDEX", "SPECIFIC EPITHETS")) for _, t in page_lines[:3]):
                break
            all_lines.extend(page_lines)

    # Match "<LatinWord>, <PRON>[,;]" where <PRON> has a stressed ALL-CAPS syllable (e.g. FI-kus, FUL-jens, al-A-ta, a-KA-she-a)
    entry_cand_re = re.compile(r"^([A-Za-z][A-Za-z'-]{1,36}),\s*([A-Za-z'-]{2,40})\s*([,;])\s*(.*)$")
    pron_caps_re = re.compile(r"(?:^|-)[A-Z]{1,6}(?:-|$)")
    seealso_re = re.compile(r"^([A-Za-z][A-Za-z'-]{1,36}),\s*(see\s+.+)$")

    parsed: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    def flush():
        nonlocal cur
        if cur:
            defn = clean_text(" ".join(cur["body"]))
            defn = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", defn)
            defn = re.sub(r"[\ue000-\uf8ff]", "", defn).strip()
            if defn and len(defn) >= 3:
                parsed.append({
                    "head": cur["head"],
                    "variants": [],
                    "pron": cur["pron"],
                    "def": defn,
                    "src": "JohnsonSmith",
                })
        cur = None

    for _, line in all_lines:
        m = entry_cand_re.match(line)
        if m and ("-" in m.group(2) or m.group(2).isupper()) and pron_caps_re.search(m.group(2)):
            flush()
            head, pron, _, rest = m.groups()
            cur = {"head": head.strip(), "pron": pron.strip(), "body": [rest.strip()] if rest.strip() else []}
            continue
        m2 = seealso_re.match(line)
        if m2 and len(m2.group(1)) >= 3:
            flush()
            cur = {"head": m2.group(1).strip(), "pron": "", "body": [m2.group(2).strip()]}
            continue
        if cur:
            cur["body"].append(line)

    flush()
    return parsed


# ---------------------------------------------------------------------------
# Parser 3: A Portable Latin for Gardeners (Lorraine Harrison)
# ---------------------------------------------------------------------------
def parse_harrison(pdf_path: Path) -> list[dict[str, Any]]:
    """
    Parse Lorraine Harrison's 'A Portable Latin for Gardeners' (all 160 pages).
    """
    tok_re = re.compile(
        rb"/([A-Za-z0-9_+-]+)\s+([\d.]+)\s+Tf"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(T[dD])"
        rb"|(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+Tm"
        rb"|\bT\*"
        rb"|\[((?:\\.|[^\]])*?)\]\s*TJ"
        rb"|\(((?:\\.|[^\)])*?)\)\s*Tj"
        rb"|<([0-9A-Fa-f\s]+)>\s*Tj",
        re.S,
    )
    arr_re = re.compile(rb"\(((?:\\.|[^\)])*?)\)|<([0-9A-Fa-f\s]+)>|(-?\d+(?:\.\d+)?)", re.S)

    parsed: list[dict[str, Any]] = []

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        for p_idx, poid in enumerate(pages):
            if p_idx < 8 or p_idx > 143:
                continue  # Front matter & back index (pages 145-160)
            st = pdf.get_page_contents(poid)
            if not st:
                continue
            fmaps, fnames, _ = pdf.resolve_resources(pdf.get_obj(poid))

            cur_font = ""
            tm_sx, tm_sy = 1.0, 1.0
            tx, ty = 0.0, 0.0
            spans: list[tuple[float, float, str, float, str]] = []

            for m in tok_re.finditer(st):
                if m.group(1):
                    cur_font = m.group(1).decode("latin1")
                elif m.group(3):
                    dx, dy = float(m.group(3)), float(m.group(4))
                    tx += dx * tm_sx
                    ty += dy * tm_sy
                elif m.group(6):
                    tm_sx = float(m.group(6)) or 1.0
                    tm_sy = float(m.group(9)) or 1.0
                    tx = float(m.group(10))
                    ty = float(m.group(11))
                elif m.group(0) == b"T*":
                    ty -= 10.0 * (tm_sy if tm_sy > 0 else 1.0)
                else:
                    fc = fmaps.get(cur_font)
                    if m.group(12) is not None:
                        pieces = []
                        for im in arr_re.finditer(m.group(12)):
                            if im.group(1) is not None:
                                pieces.append(decode_bytes_with_cmap(unescape_pdf_lit(im.group(1)), fc))
                            elif im.group(2) is not None:
                                try:
                                    raw_h = bytes.fromhex(re.sub(rb"\s+", b"", im.group(2)).decode("ascii"))
                                    pieces.append(decode_bytes_with_cmap(raw_h, fc))
                                except Exception:
                                    pass
                            elif im.group(3) is not None and float(im.group(3)) < -160:
                                pieces.append(" ")
                        txt = "".join(pieces)
                    elif m.group(13) is not None:
                        txt = decode_bytes_with_cmap(unescape_pdf_lit(m.group(13)), fc)
                    else:
                        try:
                            raw_h = bytes.fromhex(re.sub(rb"\s+", b"", m.group(14)).decode("ascii"))
                            txt = decode_bytes_with_cmap(raw_h, fc)
                        except Exception:
                            txt = ""
                    txt = clean_text(txt)
                    if txt:
                        spans.append((tx, ty, fnames.get(cur_font, cur_font), abs(tm_sy), txt))

            if not spans:
                continue

            # Harrison (InDesign PDF) emits each column/text-frame sequentially in exact reading order!
            # Group ONLY consecutive spans on the same baseline (abs(y - prev_y) < 2.2) within the same column (abs(x - prev_x) < 100)
            body_spans = [sp for sp in spans if 25 <= sp[1] <= 518]
            if not body_spans:
                continue
            lines_txt: list[tuple[str, str, float]] = []
            cur_y = None
            cur_x = None
            cur_items: list[tuple[float, str, float, str]] = []

            def flush_h_line():
                nonlocal cur_items
                if not cur_items:
                    return
                cur_items.sort(key=lambda it: it[0])
                text = clean_text(" ".join(it[3] for it in cur_items))
                if text and not re.fullmatch(r"\d{1,3}", text) and not (text.isupper() and len(text) > 6):
                    lines_txt.append((text, cur_items[0][1], cur_items[0][2]))
                cur_items = []

            for x, y, fn, sz, txt in body_spans:
                if cur_y is None or abs(y - cur_y) > 2.2 or (cur_x is not None and abs(x - cur_x) > 105):
                    flush_h_line()
                    cur_y = y
                cur_x = x
                cur_items.append((x, fn, sz, txt))
            flush_h_line()

            pron_cand_re = re.compile(r"^([A-Za-z'-]{2,40})(?:\s+(.*))?$")
            pron_caps_re = re.compile(r"(?:^|-)[A-Z]{1,6}(?:-|$)")

            def match_harrison_pron(s: str):
                pm = pron_cand_re.match(s)
                if pm and "-" in pm.group(1) and pron_caps_re.search(pm.group(1)):
                    return pm
                return None

            i = 0
            n = len(lines_txt)
            while i < n:
                line_t, fn, sz = lines_txt[i]
                if re.fullmatch(r"[A-Za-z][a-z-]{1,32}", line_t) and i + 1 < n:
                    nxt_t = lines_txt[i + 1][0]
                    pm = match_harrison_pron(nxt_t)
                    if pm:
                        head = line_t.strip()
                        pron = pm.group(1).strip()
                        rest_on_pron = (pm.group(2) or "").strip()
                        variants: list[str] = []
                        def_parts: list[str] = []
                        if rest_on_pron:
                            def_parts.append(rest_on_pron)
                        j = i + 2
                        if j < n and not def_parts:
                            vt = lines_txt[j][0]
                            if re.fullmatch(r"[a-z-]{2,32}(?:,\s*[a-z-]{2,32}){0,3}", vt):
                                variants = [v.strip() for v in vt.split(",") if v.strip() and v.strip().lower() != head.lower()]
                                j += 1
                        while j < n:
                            jt = lines_txt[j][0]
                            if (
                                re.fullmatch(r"[A-Za-z][a-z-]{1,32}", jt)
                                and j + 1 < n
                                and match_harrison_pron(lines_txt[j + 1][0])
                            ):
                                break
                            if lines_txt[j][2] > sz + 2.5 and len(jt) < 35:
                                break
                            def_parts.append(jt)
                            j += 1
                        defn = clean_text(" ".join(def_parts))
                        defn = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", defn)
                        if defn and len(defn) <= 320:
                            parsed.append({
                                "head": head,
                                "variants": variants,
                                "pron": pron,
                                "def": defn,
                                "src": "Harrison",
                            })
                        i = j
                        continue
                i += 1
    return parsed


# ---------------------------------------------------------------------------
# Parser 4: The Complete Language of Flowers - Pocket Edition (S. Theresa Dietz)
# ---------------------------------------------------------------------------
def parse_dietz_flowers(pdf_path: Path) -> list[dict[str, Any]]:
    tok_re = re.compile(
        rb"/([A-Za-z0-9_+-]+)\s+[\d.]+\s+Tf"
        rb"|\[((?:\\.|[^\]])*?)\]\s*TJ"
        rb"|\(((?:\\.|[^\)])*?)\)\s*Tj"
        rb"|<([0-9A-Fa-f\s]+)>\s*Tj"
        rb"|/([A-Za-z0-9_+-]+)\s+Do\b"
        rb"|\b(T\*|TD|Td|Tm)\b",
        re.S,
    )
    arr_re = re.compile(rb"\(((?:\\.|[^\)])*?)\)|<([0-9A-Fa-f\s]+)>|(-?\d+(?:\.\d+)?)", re.S)

    full_pages_text: list[str] = []

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()

        def extract_stream(st: bytes, fmaps: dict, xobjs: dict, depth: int = 0) -> str:
            cur = ""
            out = []
            for m in tok_re.finditer(st):
                if m.group(1):
                    cur = m.group(1).decode("latin1")
                elif m.group(2) is not None:
                    fc = fmaps.get(cur)
                    p = []
                    for im in arr_re.finditer(m.group(2)):
                        if im.group(1) is not None:
                            p.append(decode_bytes_with_cmap(unescape_pdf_lit(im.group(1)), fc))
                        elif im.group(2) is not None:
                            try:
                                raw_h = bytes.fromhex(re.sub(rb"\s+", b"", im.group(2)).decode("ascii"))
                                p.append(decode_bytes_with_cmap(raw_h, fc))
                            except Exception:
                                pass
                        elif im.group(3) is not None and float(im.group(3)) < -180:
                            p.append(" ")
                    out.append("".join(p))
                elif m.group(3) is not None:
                    out.append(decode_bytes_with_cmap(unescape_pdf_lit(m.group(3)), fmaps.get(cur)))
                elif m.group(4) is not None:
                    try:
                        raw_h = bytes.fromhex(re.sub(rb"\s+", b"", m.group(4)).decode("ascii"))
                        out.append(decode_bytes_with_cmap(raw_h, fmaps.get(cur)))
                    except Exception:
                        pass
                elif m.group(5) and depth < 3:
                    xn = m.group(5).decode("latin1")
                    if xn in xobjs:
                        xoid = xobjs[xn]
                        xob = pdf.get_obj(xoid)
                        if b"/Subtype/Form" in xob[:300] or b"/Subtype /Form" in xob[:300]:
                            xfmaps, _, xxobjs = pdf.resolve_resources(xob)
                            merged_f = dict(fmaps)
                            merged_f.update(xfmaps)
                            xst = pdf.get_stream(xoid)
                            if xst:
                                out.append("\n" + extract_stream(xst, merged_f, xxobjs, depth + 1) + "\n")
                elif m.group(6):
                    out.append("\n")
            return "".join(out)

        for poid in pages:
            pb = pdf.get_obj(poid)
            fmaps, _, xobjs = pdf.resolve_resources(pb)
            st = pdf.get_page_contents(poid)
            if not st:
                continue
            txt = extract_stream(st, fmaps, xobjs)
            if "No." in txt or "SYMBOLIC MEANINGS" in txt or "FOLKLORE" in txt:
                full_pages_text.append(txt)

    joined = "\n".join(full_pages_text)
    joined = re.sub(r"The Complete Language of Flowers\s*\]\s*\n?\s*\d{1,3}\b", "\n", joined)
    joined = re.sub(r"\[\s*\d{1,3}\s*\n?\s*The Complete Language of Flowers", "\n", joined)
    joined = re.sub(r"\n{2,}", "\n", joined)

    parts = re.split(r"(?=\bNo\.\s*\d{3,4}\b)", joined)
    lore_entries: list[dict[str, Any]] = []

    for blk in parts:
        m_no = re.match(r"\bNo\.\s*(\d{3,4})\s*\n+([^\n]+)\n?(.*)", blk, re.S)
        if not m_no:
            continue
        no_str = m_no.group(1)
        sci_line = clean_text(m_no.group(2))
        rest = m_no.group(3)

        if not sci_line or len(sci_line) > 90:
            continue
        common_names: list[str] = []
        m_cn = re.search(r"\|(.*?)\|\s*\n", rest, re.S)
        if m_cn:
            raw_cn = clean_text(m_cn.group(1).replace("\n", " "))
            common_names = [c.strip() for c in raw_cn.split("|") if c.strip()][:8]

        def extract_sec(label_re: str) -> str:
            sm = re.search(
                label_re + r"\s*\n?(.*?)(?=\n\s*(?:SYMBOLIC MEANINGS|POSSIBLE POWERS|FOLKLORE AND FACTS|No\.\s*\d{3,4})|\Z)",
                rest,
                re.S,
            )
            if not sm:
                return ""
            val = clean_text(sm.group(1).replace("\n", " "))
            val = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", val)
            return val

        meanings = extract_sec(r"SYMBOLIC MEANINGS")
        powers = extract_sec(r"POSSIBLE POWERS")
        folklore = extract_sec(r"FOLKLORE AND FACTS")

        if not (meanings or folklore):
            continue

        sci_clean = re.sub(r"\s*\(.*?\)\s*", " ", sci_line).strip(" ,.;|")
        sci_clean = re.sub(r"\s+", " ", sci_clean)
        if not re.search(r"[A-Za-z]{2,}", sci_clean):
            continue

        entry: dict[str, Any] = {
            "no": no_str,
            "sci": sci_clean,
            "m": meanings,
        }
        if common_names:
            entry["cn"] = common_names
        if powers:
            entry["pw"] = powers
        if folklore:
            entry["f"] = folklore
        lore_entries.append(entry)

    return lore_entries


# ---------------------------------------------------------------------------
# Merge & Deduplicate into Compact app/data/latin_dict.json
# ---------------------------------------------------------------------------
def build_latin_dictionary(out_path: Path | None = OUT_PATH) -> dict[str, Any]:
    t0 = time.time()
    print("  [Latin] Parsing 1/4: The Names of Plants (Gledhill)...")
    gledhill = parse_gledhill(REF_DIR / BOOK_FILES["Gledhill"])
    print(f"          -> {len(gledhill):,} raw entries")

    print("  [Latin] Parsing 2/4: Plant Names Simplified (Johnson & Smith)...")
    j_smith = parse_johnson_smith(REF_DIR / BOOK_FILES["JohnsonSmith"])
    print(f"          -> {len(j_smith):,} raw entries")

    print("  [Latin] Parsing 3/4: A Portable Latin for Gardeners (Harrison)...")
    harrison = parse_harrison(REF_DIR / BOOK_FILES["Harrison"])
    print(f"          -> {len(harrison):,} raw entries")

    print("  [Latin] Parsing 4/4: The Complete Language of Flowers (Dietz)...")
    dietz_lore = parse_dietz_flowers(REF_DIR / BOOK_FILES["Dietz"])
    print(f"          -> {len(dietz_lore):,} flower lore entries")

    merged: dict[str, dict[str, Any]] = {}

    def add_record(rec: dict[str, Any]):
        head = rec["head"].strip()
        key = normalize_headword_key(head)
        if not key or (len(key) < 2 and not head.endswith("-")):
            return
        if head.endswith("-") and not key.endswith("-"):
            key = key + "-"
        if key not in merged:
            merged[key] = {
                "t": head,
                "v": [],
                "p": "",
                "defs": [],
            }
        slot = merged[key]
        if head[0].isupper() and not slot["t"][0].isupper():
            slot["t"] = head
        for v in rec.get("variants") or []:
            vl = v.strip()
            if vl and vl.lower() != key and vl not in slot["v"]:
                slot["v"].append(vl)
        if rec.get("pron"):
            if not slot["p"] or rec["src"] == "Harrison":
                slot["p"] = rec["pron"]
        defn = rec["def"].strip()
        src = rec["src"]
        if defn:
            existing_same = [d for d in slot["defs"] if d["s"] == src]
            if not existing_same:
                slot["defs"].append({"s": src, "d": defn})
            elif len(defn) > len(existing_same[0]["d"]) and defn not in existing_same[0]["d"]:
                if existing_same[0]["d"][:25].lower() != defn[:25].lower():
                    # Avoid bloating with huge concatenation
                    if len(existing_same[0]["d"]) < 260:
                        existing_same[0]["d"] = existing_same[0]["d"] + " | " + defn
                else:
                    existing_same[0]["d"] = defn

    # Build variant->canonical map after loading Gledhill + Harrison so JohnsonSmith feminine/neuter
    # forms (e.g. 'microcarpa', 'tomentosa', 'orientale') merge cleanly into their canonical lemma
    # (e.g. 'microcarpus', 'tomentosus', 'orientalis') instead of shadowing Gledhill!
    variant_to_canon: dict[str, str] = {}

    for rec in gledhill:
        add_record(rec)
    for rec in harrison:
        add_record(rec)

    for k, slot in merged.items():
        for v in slot["v"]:
            vl = v.lower()
            if vl not in merged:
                variant_to_canon[vl] = k

    for rec in j_smith:
        # Skip unhelpful pure cross-references like "see A. linearis." if canonical already exists
        if rec["def"].lower().startswith("see "):
            k_raw = normalize_headword_key(rec["head"])
            if k_raw in merged or k_raw in variant_to_canon:
                continue
        k_raw = normalize_headword_key(rec["head"])
        if k_raw in variant_to_canon:
            canon_k = variant_to_canon[k_raw]
            rec = dict(rec)
            rec["head"] = merged[canon_k]["t"]
        add_record(rec)

    entries_list = []
    source_counts = Counter()
    for key in sorted(merged.keys()):
        item = merged[key]
        if not item["defs"]:
            continue
        compact: dict[str, Any] = {"t": item["t"], "defs": item["defs"]}
        if item["v"]:
            compact["v"] = item["v"]
        if item["p"]:
            compact["p"] = item["p"]
        entries_list.append(compact)
        for d in item["defs"]:
            source_counts[d["s"]] += 1

    lore_dedup: list[dict[str, Any]] = []
    seen_lore: set[str] = set()
    for item in dietz_lore:
        lk = item["sci"].lower()
        if lk in seen_lore:
            continue
        seen_lore.add(lk)
        lore_dedup.append(item)
    lore_dedup.sort(key=lambda x: x["sci"].lower())
    source_counts["Dietz"] = len(lore_dedup)

    payload = {
        "version": "1.0",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "sources": SOURCES_META,
        "stats": {
            "totalTerms": len(entries_list),
            "totalLore": len(lore_dedup),
            "bySource": dict(source_counts),
        },
        "entries": entries_list,
        "lore": lore_dedup,
    }

    elapsed = time.time() - t0
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        size_kb = out_path.stat().st_size / 1024
        print(
            f"  [Latin] Built {out_path.name}: {len(entries_list):,} Latin terms + {len(lore_dedup):,} flower lore entries "
            f"({size_kb:.1f} KB) in {elapsed:.1f}s"
        )
    else:
        print(
            f"  [Latin] Compiled in-memory: {len(entries_list):,} Latin terms + {len(lore_dedup):,} flower lore entries "
            f"in {elapsed:.1f}s"
        )
    print(f"          By source: {dict(source_counts)}")
    return payload


if __name__ == "__main__":
    build_latin_dictionary()
