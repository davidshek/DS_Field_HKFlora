#!/usr/bin/env python3
"""
《The Families and Genera of Vascular Plants》(Klaus Kubitzki, ed., Springer, Vols. 1–15)
Pure-Python Multi-Volume Two-Column PDF Parser (Zero OCR, Zero External Deps)
=======================================================================================
Reads all 15 read-only PDFs in `Reference/The families and genera of vascular planrs/`
(7,052 pages total), decodes WinAnsi / MacRoman / /Differences / /ToUnicode CMaps with
exact PDF Tlm/CTM two-column geometry, and extracts:
  - Family treatments (volume, pages, author(s), diagnostic morphological & ecological
    description, plus Key to the Genera)
  - Numbered & monogeneric Genus treatments (volume, page, family, full heading & verbatim
    morphology, species count, and world distribution)

Filtered strictly to taxa present in our App (Hong Kong + China vascular plant families
and genera, including FOHK <-> APG IV / PPG I family aliases) to keep the encrypted
offline vault (`app/data/vault_kubitzki.enc`) compact (~1.5–2.5 MB) and instant-loading.

Caches raw parsed family/genus dictionary in gitignored
`Reference/.kubitzki_parsed_cache.json` so subsequent `build_data.py` builds take <0.3s.
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import time
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
KUBITZKI_SUBDIR = "The families and genera of vascular planrs"
CACHE_FILE = ".kubitzki_parsed_cache.json"
CACHE_VERSION = 3

# Complete Adobe glyph-name -> Unicode map for Springer /Differences fonts
_GLYPH_MAP: dict[str, str] = {
    "fi": "fi", "fl": "fl", "ff": "ff", "ffi": "ffi", "ffl": "ffl",
    "endash": "–", "emdash": "—", "hyphen": "-", "minus": "−",
    "quoteleft": "‘", "quoteright": "’", "quotedblleft": "“", "quotedblright": "”",
    "quotesingle": "'", "quotedbl": '"', "bullet": "•", "ellipsis": "…",
    "multiply": "×", "plusminus": "±", "degree": "°", "mu": "µ", "micro": "µ",
    "equal": "=", "lessequal": "≤", "greaterequal": "≥", "approxequal": "≈",
    "notequal": "≠", "dagger": "†", "daggerdbl": "‡", "section": "§",
    "onehalf": "½", "onequarter": "¼", "threequarters": "¾",
    "adieresis": "ä", "odieresis": "ö", "udieresis": "ü",
    "Adieresis": "Ä", "Odieresis": "Ö", "Udieresis": "Ü",
    "germandbls": "ß", "eacute": "é", "egrave": "è", "ecircumflex": "ê", "edieresis": "ë",
    "Eacute": "É", "Egrave": "È", "aacute": "á", "agrave": "à", "acircumflex": "â",
    "atilde": "ã", "aring": "å", "Aacute": "Á", "Aring": "Å",
    "oacute": "ó", "ograve": "ò", "ocircumflex": "ô", "otilde": "õ", "oslash": "ø",
    "Oslash": "Ø", "iacute": "í", "igrave": "ì", "icircumflex": "î", "idieresis": "ï",
    "uacute": "ú", "ugrave": "ù", "ucircumflex": "û", "ntilde": "ñ", "ccedilla": "ç",
    "Ccedilla": "Ç", "yacute": "ý", "ydieresis": "ÿ", "ae": "æ", "AE": "Æ",
    "oe": "œ", "OE": "Œ", "scaron": "š", "Scaron": "Š", "zcaron": "ž", "Zcaron": "Ž",
    "ccaron": "č", "Ccaron": "Č", "rcaron": "ř", "cacute": "ć", "lslash": "ł",
    "space": " ", "nbspace": " ", "nonbreakingspace": " ",
}

_TOKEN_RE = re.compile(
    rb"/([A-Za-z0-9_+-]+)\s+([\d.+-]+)\s+Tf"
    rb"|(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>)\s*Tj"
    rb"|\[(.*?)\]\s*TJ"
    rb"|(\bBT\b|\bET\b|T\*|\bq\b|\bQ\b)"
    rb"|([\d.+-]+)\s+([\d.+-]+)\s+T([dD])"
    rb"|([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+(Tm|cm)"
    rb"|([\d.+-]+)\s+TL",
    re.S,
)

_TJ_ITEM_RE = re.compile(rb"(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>)|([-+]?\d+(?:\.\d+)?)", re.S)

VOL_META: dict[int, tuple[str, int]] = {
    1: ("Pteridophytes and Gymnosperms", 1990),
    2: ("Flowering Plants · Dicotyledons: Magnoliid, Hamamelid and Caryophyllid Families", 1993),
    3: ("Flowering Plants · Monocotyledons: Lilianae (except Orchidaceae)", 1998),
    4: ("Flowering Plants · Monocotyledons: Alismatanae and Commelinanae (not including Poaceae)", 1998),
    5: ("Flowering Plants · Dicotyledons: Malvales, Capparales and Non-betalain Caryophyllales", 2003),
    6: ("Flowering Plants · Dicotyledons: Celastrales, Oxalidales, Rosales, Cornales, Ericales", 2004),
    7: ("Flowering Plants · Dicotyledons: Lamiales (except Acanthaceae including Avicenniaceae)", 2004),
    8: ("Flowering Plants · Eudicots: Asterales", 2007),
    9: ("Flowering Plants · Eudicots: Berberidopsidales, Buxales, Crossosomatales, Fabales p.p., Geraniales, Gunnerales, Myrtales p.p., Proteales, Saxifragales, Vitales, Zygophyllales, Clusiaceae Alliance, Passifloraceae Alliance, Dilleniaceae, Huaceae, Picramniaceae, Sabiaceae", 2007),
    10: ("Flowering Plants · Eudicots: Sapindales, Cucurbitales, Myrtaceae", 2011),
    11: ("Flowering Plants · Eudicots: Malpighiales", 2014),
    12: ("Flowering Plants · Eudicots: Santalales, Balanophorales", 2015),
    13: ("Flowering Plants · Monocots: Poaceae", 2015),
    14: ("Flowering Plants · Eudicots: Aquifoliales, Boraginales, Bruniales, Dipsacales, Escalloniales, Garryales, Paracryphiales, Solanales (except Convolvulaceae), Icacinaceae, Metteniusaceae, Vahliaceae", 2016),
    15: ("Flowering Plants · Eudicots: Apiales, Gentianales (except Rubiaceae)", 2018),
}

# Classic/historical family aliases -> modern/FOHK/Kubitzki equivalents
FAMILY_SYNONYMS: dict[str, list[str]] = {
    "gramineae": ["poaceae"],
    "poaceae": ["gramineae"],
    "compositae": ["asteraceae"],
    "asteraceae": ["compositae"],
    "umbelliferae": ["apiaceae"],
    "apiaceae": ["umbelliferae"],
    "labiatae": ["lamiaceae"],
    "lamiaceae": ["labiatae"],
    "cruciferae": ["brassicaceae"],
    "brassicaceae": ["cruciferae"],
    "palmae": ["arecaceae"],
    "arecaceae": ["palmae"],
    "guttiferae": ["clusiaceae", "hypericaceae", "calophyllaceae"],
    "clusiaceae": ["guttiferae"],
    "asclepiadaceae": ["apocynaceae"],
    "aceraceae": ["sapindaceae"],
    "hippocastanaceae": ["sapindaceae"],
    "bombacaceae": ["malvaceae"],
    "sterculiaceae": ["malvaceae"],
    "tiliaceae": ["malvaceae"],
    "chenopodiaceae": ["amaranthaceae"],
    "flindersiaceae": ["rutaceae"],
    "myrsinaceae": ["primulaceae"],
    "theophrastaceae": ["primulaceae"],
    "punicaceae": ["lythraceae"],
    "sonneratiaceae": ["lythraceae"],
    "trapaceae": ["lythraceae"],
    "epacridaceae": ["ericaceae"],
    "pyrolaceae": ["ericaceae"],
    "monotropaceae": ["ericaceae"],
    "scrophulariaceae": ["plantaginaceae", "orobanchaceae", "linderniaceae", "phrymaceae", "paulowniaceae"],
    "buddlejaceae": ["scrophulariaceae"],
    "myoporaceae": ["scrophulariaceae"],
    "avicenniaceae": ["acanthaceae", "verbenaceae"],
    "taxodiaceae": ["cupressaceae"],
    "cephalotaxaceae": ["taxaceae"],
    "flacourtiaceae": ["salicaceae", "achariaceae"],
    "samydaceae": ["salicaceae"],
    "convallariaceae": ["asparagaceae", "liliaceae"],
    "ruscaceae": ["asparagaceae", "liliaceae"],
    "dracaenaceae": ["asparagaceae", "agavaceae"],
    "agavaceae": ["asparagaceae"],
    "anthericaceae": ["asparagaceae"],
    "hyacinthaceae": ["asparagaceae"],
    "alliaceae": ["amaryllidaceae", "liliaceae"],
    "hemerocallidaceae": ["asphodelaceae", "xanthorrhoeaceae", "liliaceae"],
    "asphodelaceae": ["xanthorrhoeaceae", "liliaceae"],
    "phormiaceae": ["asphodelaceae", "liliaceae"],
    "colchicaceae": ["liliaceae"],
    "melanthiaceae": ["liliaceae"],
    "trilliaceae": ["melanthiaceae", "liliaceae"],
    "smilacaceae": ["liliaceae"],
    "sparganiaceae": ["typhaceae"],
    "lemnaceae": ["araceae"],
    "najadaceae": ["hydrocharitaceae"],
    "zannichelliaceae": ["potamogetonaceae"],
    "capparaceae": ["capparidaceae"],
    "capparidaceae": ["capparaceae"],
    "cleomaceae": ["capparaceae", "capparidaceae"],
    "nyssaceae": ["cornaceae"],
    "alangiaceae": ["cornaceae"],
    "aucubaceae": ["garryaceae", "cornaceae"],
    "helwingiaceae": ["cornaceae"],
    "torricelliaceae": ["cornaceae"],
    "sambucaceae": ["adoxaceae", "caprifoliaceae"],
    "viburnaceae": ["adoxaceae", "caprifoliaceae"],
    "valerianaceae": ["caprifoliaceae"],
    "dipsacaceae": ["caprifoliaceae"],
    "morinaceae": ["caprifoliaceae"],
    "linnaeaceae": ["caprifoliaceae"],
    "ternstroemiaceae": ["pentaphylacaceae", "theaceae"],
    "pentaphylacaceae": ["theaceae"],
    "bretschneideraceae": ["akaniaceae"],
    "hippocrateaceae": ["celastraceae"],
    "leeaceae": ["vitaceae"],
    "viscaceae": ["santalaceae", "loranthaceae"],
    "olacaceae": ["erythropalaceae", "schoepfiaceae", "ximeniaceae"],
    "icacinaceae": ["cardiopteridaceae", "stemonuraceae", "metteniusaceae"],
    "euphorbiaceae": ["phyllanthaceae", "putranjivaceae", "picrodendraceae", "peraceae"],
    "phyllanthaceae": ["euphorbiaceae"],
    "celtidaceae": ["cannabaceae", "ulmaceae"],
    "cecropiaceae": ["urticaceae"],
    "illiciaceae": ["schisandraceae"],
    "nelumbonaceae": ["nymphaeaceae"],
    "cabombaceae": ["nymphaeaceae"],
    "fumariaceae": ["papaveraceae"],
    "podophyllaceae": ["berberidaceae"],
    "hydrangeaceae": ["saxifragaceae"],
    "iteaceae": ["saxifragaceae", "escalloniaceae"],
    "grossulariaceae": ["saxifragaceae"],
    "parnassiaceae": ["celastraceae", "saxifragaceae"],
    "penthoraceae": ["crassulaceae", "saxifragaceae"],
    "altingiaceae": ["hamamelidaceae"],
    "cuscutaceae": ["convolvulaceae"],
    "hydrophyllaceae": ["boraginaceae"],
    "ehretiaceae": ["boraginaceae"],
    "cordiaceae": ["boraginaceae"],
    "heliotropiaceae": ["boraginaceae"],
    "lobeliaceae": ["campanulaceae"],
    "sphenocleaceae": ["campanulaceae"],
    "menyanthaceae": ["gentianaceae"],
    "loganiaceae": ["gelsemiaceae", "strychnaceae", "spigeliaceae"],
    "potaliaceae": ["gentianaceae", "loganiaceae"],
    "angiopteridaceae": ["marattiaceae"],
    "botrychiaceae": ["ophioglossaceae"],
    "helminthostachyaceae": ["ophioglossaceae"],
    "lygodiaceae": ["schizaeaceae"],
    "cibotiaceae": ["dicksoniaceae"],
    "pteridiaceae": ["dennstaedtiaceae"],
    "hypolepidaceae": ["dennstaedtiaceae"],
    "monachosoraceae": ["dennstaedtiaceae"],
    "lindsaeaceae": ["dennstaedtiaceae", "lindsaeaceae"],
    "adiantaceae": ["pteridaceae"],
    "sinopteridaceae": ["pteridaceae"],
    "hemionitidaceae": ["pteridaceae"],
    "parkeriaceae": ["pteridaceae"],
    "vittariaceae": ["pteridaceae"],
    "acrostichaceae": ["pteridaceae"],
    "drynariaceae": ["polypodiaceae"],
    "grammitidaceae": ["polypodiaceae"],
    "loxogrammaceae": ["polypodiaceae"],
    "cheiropleuriaceae": ["dipteridaceae", "polypodiaceae"],
    "nephrolepidaceae": ["oleandraceae", "lomariopsidaceae", "davalliaceae"],
    "tectariaceae": ["dryopteridaceae", "aspidiaceae"],
    "aspidiaceae": ["dryopteridaceae", "tectariaceae"],
    "athyriaceae": ["woodsiaceae", "dryopteridaceae"],
    "woodsiaceae": ["athyriaceae", "dryopteridaceae"],
    "bolbitidaceae": ["lomariopsidaceae", "dryopteridaceae"],
    "elaphoglossaceae": ["lomariopsidaceae", "dryopteridaceae"],
    "onocleaceae": ["woodsiaceae", "dryopteridaceae"],
    "huperziaceae": ["lycopodiaceae"],
    "azollaceae": ["salviniaceae"],
    "stenochlaenaceae": ["blechnaceae"],
    "verbenaceae": ["lamiaceae"],
}


def _mat_mul(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, ...]:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


def _build_font_decoder(reader: PurePdfReader, foid: int, cache: dict[int, Any]) -> Any:
    if foid in cache:
        return cache[foid]
    cmap = reader.get_font_cmap(foid)
    if cmap:
        res = ("cmap", cmap)
        cache[foid] = res
        return res
    fb = reader.get_obj(foid)
    base_enc = "cp1252"
    diffs: dict[int, str] = {}
    em = re.search(rb"/Encoding\s*/([A-Za-z0-9]+)", fb)
    em2 = re.search(rb"/Encoding\s+(\d+)\s+0\s+R", fb)
    if em:
        if "MacRoman" in em.group(1).decode("latin1"):
            base_enc = "mac_roman"
    elif em2:
        eb = reader.get_obj(int(em2.group(1)))
        bm = re.search(rb"/BaseEncoding\s*/([A-Za-z0-9]+)", eb)
        if bm and "MacRoman" in bm.group(1).decode("latin1"):
            base_enc = "mac_roman"
        dm = re.search(rb"/Differences\s*\[(.*?)\]", eb, re.S)
        if dm:
            code = 0
            for num_b, name_b in re.findall(rb"(\d+)|/([A-Za-z0-9_.+-]+)", dm.group(1)):
                if num_b:
                    code = int(num_b)
                else:
                    gname = name_b.decode("latin1")
                    if gname in _GLYPH_MAP:
                        diffs[code] = _GLYPH_MAP[gname]
                    elif len(gname) == 1:
                        diffs[code] = gname
                    code += 1
    res = ("enc", (base_enc, diffs))
    cache[foid] = res
    return res


def _decode_raw(raw: bytes, dec: Any) -> str:
    if not dec:
        return raw.decode("cp1252", errors="replace")
    kind, val = dec
    if kind == "cmap":
        klen, cm = val
        out = []
        i, n = 0, len(raw)
        while i < n:
            ch = raw[i : i + klen]
            if ch in cm:
                out.append(cm[ch])
                i += klen
            else:
                out.append(chr(raw[i]) if 32 <= raw[i] < 127 else "")
                i += 1
        return "".join(out)
    base_enc, diffs = val
    if not diffs:
        return raw.decode(base_enc, errors="replace")
    return "".join(
        diffs[b] if b in diffs else bytes([b]).decode(base_enc, errors="replace")
        for b in raw
    )


def _clean_line(s: str) -> str:
    if not s:
        return ""
    s = (
        s.replace("\u00ad", "-")
        .replace("\ufb00", "ff")
        .replace("\ufb01", "fi")
        .replace("\ufb02", "fl")
        .replace("\ufb03", "ffi")
        .replace("\ufb04", "ffl")
        .replace("\u00a0", " ")
    )
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd\ue000-\uf8ff]", "", s)
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s


def _find_column_split_x(spans: list[tuple[float, float, float, str]], pw: float) -> float:
    """
    Find the clean vertical gutter between Column 1 and Column 2 in [0.40*pw, 0.56*pw].
    Falls back to pw * 0.485 if spans don't show a clear bimodal split.
    """
    lo, hi = pw * 0.41, pw * 0.56
    # Column 2 left-margin starts cluster sharply near pw * 0.48-0.52
    right_starts = [s[0] for s in spans if lo <= s[0] <= hi]
    if len(right_starts) >= 8:
        # Bucket starts by 4pt bins and pick the densest right-column margin bin
        bins: dict[int, int] = {}
        for x in right_starts:
            b = int(x // 4)
            bins[b] = bins.get(b, 0) + 1
        best_bin, best_cnt = max(bins.items(), key=lambda kv: kv[1])
        if best_cnt >= 5:
            # Split 6pt to the left of the dominant column-2 margin!
            return best_bin * 4.0 - 6.0
    return pw * 0.485


def _extract_page_lines(
    reader: PurePdfReader,
    poid: int,
    fdec_cache: dict[int, Any],
) -> tuple[list[tuple[float, float, str]], str]:
    """
    Extract two-column reading-order lines [(y, font_size, text), ...] plus top running header text.
    """
    pb = reader.get_obj(poid)
    mb = re.search(rb"/MediaBox\s*\[\s*([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)", pb)
    pw = float(mb.group(3)) if mb else 547.0
    ph = float(mb.group(4)) if mb else 737.0

    res = pb
    rm = re.search(rb"/Resources\s+(\d+)\s+0\s+R", pb[:1500])
    if rm:
        res = reader.get_obj(int(rm.group(1)))
    else:
        rm_inl = re.search(rb"/Resources\s*<<", pb[:2000])
        if rm_inl:
            res = pb[rm_inl.start() : rm_inl.start() + 5000]
    fm_ref = re.search(rb"/Font\s+(\d+)\s+0\s+R", res)
    if fm_ref:
        fb = reader.get_obj(int(fm_ref.group(1)))
    else:
        fm_inl = re.search(rb"/Font\s*<<(.*?)>>", res, re.S)
        fb = fm_inl.group(1) if fm_inl else res

    fdec: dict[str, Any] = {}
    for fn, foid_b in re.findall(rb"/([A-Za-z0-9_+-]+)\s+(\d+)\s+0\s+R", fb):
        fdec[fn.decode("latin1")] = _build_font_decoder(reader, int(foid_b), fdec_cache)

    stream = reader.get_page_contents(poid)
    if not stream:
        return [], ""

    spans: list[tuple[float, float, float, str]] = []
    cur_dec = None
    cur_fs = 10.0
    tlm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    ctm_stack: list[tuple[float, ...]] = []
    tl = 12.0

    for m in _TOKEN_RE.finditer(stream):
        if m.group(1):
            cur_dec = fdec.get(m.group(1).decode("latin1"))
            cur_fs = abs(float(m.group(2)))
        elif m.group(5):
            kw = m.group(5)
            if kw == b"BT":
                tlm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            elif kw == b"T*":
                tlm = _mat_mul((1.0, 0.0, 0.0, 1.0, 0.0, -tl), tlm)
            elif kw == b"q":
                ctm_stack.append(ctm)
            elif kw == b"Q":
                if ctm_stack:
                    ctm = ctm_stack.pop()
        elif m.group(6) is not None:
            dx, dy = float(m.group(6)), float(m.group(7))
            if m.group(8) == b"D":
                tl = -dy
            tlm = _mat_mul((1.0, 0.0, 0.0, 1.0, dx, dy), tlm)
        elif m.group(9) is not None:
            mat = tuple(float(m.group(i)) for i in range(9, 15))
            if m.group(15) == b"Tm":
                tlm = mat
            else:
                ctm = _mat_mul(mat, ctm)
        elif m.group(16) is not None:
            tl = float(m.group(16))
        elif m.group(3) or m.group(4) is not None:
            if m.group(3):
                tok = m.group(3)
                raw = (
                    unescape_pdf_lit(tok[1:-1])
                    if tok.startswith(b"(")
                    else bytes.fromhex(re.sub(rb"\s+", b"", tok[1:-1]).decode("ascii"))
                )
                txt = _decode_raw(raw, cur_dec)
            else:
                parts = []
                for sm in _TJ_ITEM_RE.finditer(m.group(4)):
                    if sm.group(1):
                        tok = sm.group(1)
                        raw = (
                            unescape_pdf_lit(tok[1:-1])
                            if tok.startswith(b"(")
                            else bytes.fromhex(re.sub(rb"\s+", b"", tok[1:-1]).decode("ascii"))
                        )
                        parts.append(_decode_raw(raw, cur_dec))
                    elif sm.group(2) and float(sm.group(2)) < -115:
                        parts.append(" ")
                txt = "".join(parts)
            if txt.strip():
                gm = _mat_mul(tlm, ctm)
                gx, gy = gm[4], gm[5]
                eff_fs = cur_fs * abs(gm[0]) if abs(gm[0]) > 0.05 else cur_fs
                spans.append((gx, gy, eff_fs, txt))

    if not spans:
        return [], ""

    # Identify ONLY the topmost single running-header line (never swallow body lines!)
    max_y = max(s[1] for s in spans)
    hdr_text = ""
    if max_y > ph * 0.86:
        hdr_spans = [s for s in spans if abs(s[1] - max_y) <= 4.0 and s[2] <= 11.2]
        hdr_cand = _clean_line(" ".join(s[3].strip() for s in sorted(hdr_spans, key=lambda z: z[0]) if s[3].strip()))
        # Do NOT strip a nomenclature line ("Compositae Adans., Fam. Pl...") as a running header
        is_nom_line = bool(re.search(r"\(\d{4}\)|nom\.\s*(?:cons|alt)", hdr_cand))
        if hdr_cand and not is_nom_line and len(hdr_cand) <= 85 and (
            re.search(r"\b\d{1,3}\b", hdr_cand)
            or _HDR_FAM_RE.search(hdr_cand)
            or "Contents" in hdr_cand
            or "Index" in hdr_cand
            or "Preface" in hdr_cand
        ):
            hdr_text = hdr_cand
            hdr_set = set(id(s) for s in hdr_spans)
            body_spans = [s for s in spans if id(s) not in hdr_set]
        else:
            body_spans = spans
    else:
        body_spans = spans

    if not body_spans:
        return [], hdr_text

    mid = _find_column_split_x(body_spans, pw)

    # Full-width top banner if a large family title (fs >= 12.2) sits near the top
    max_top_fs = max((s[2] for s in body_spans if s[1] > ph * 0.65), default=0.0)
    banner_cut_y = ph * 2.0
    if max_top_fs >= 12.2:
        large_ys = [s[1] for s in body_spans if s[2] >= 12.2 and s[1] > ph * 0.55]
        if large_ys:
            banner_cut_y = max(large_ys) - 14.0

    banner_spans = [s for s in body_spans if s[1] >= banner_cut_y]
    col_body = [s for s in body_spans if s[1] < banner_cut_y]
    left_spans = [s for s in col_body if s[0] < mid]
    right_spans = [s for s in col_body if s[0] >= mid]

    def group_col(c_spans: list[tuple[float, float, float, str]]) -> list[tuple[float, float, str]]:
        if not c_spans:
            return []
        c_spans.sort(key=lambda s: (-s[1], s[0]))
        lines: list[tuple[float, float, str]] = []
        cur = [c_spans[0]]
        for s in c_spans[1:]:
            if abs(s[1] - cur[0][1]) <= 2.6:
                cur.append(s)
            else:
                cur.sort(key=lambda z: z[0])
                txt = _clean_line(" ".join(z[3].strip() for z in cur if z[3].strip()))
                if txt:
                    lines.append((round(cur[0][1], 1), round(max(z[2] for z in cur), 1), txt))
                cur = [s]
        cur.sort(key=lambda z: z[0])
        txt = _clean_line(" ".join(z[3].strip() for z in cur if z[3].strip()))
        if txt:
            lines.append((round(cur[0][1], 1), round(max(z[2] for z in cur), 1), txt))
        return lines

    return group_col(banner_spans) + group_col(left_spans) + group_col(right_spans), hdr_text


def _dehyphenate_join(lines: list[str]) -> str:
    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if not buf:
            return
        text = ""
        for ln in buf:
            if not text:
                text = ln
            elif text.endswith("-") and len(text) >= 3 and text[-2].isalpha() and ln and ln[0].islower():
                text = text[:-1] + ln
            else:
                text = text + " " + ln
        text = re.sub(r"\s{2,}", " ", text).strip()
        text = re.sub(r"\s+([,.;:!?\)])", r"\1", text)
        text = re.sub(r"\(\s+", "(", text)
        if text:
            paras.append(text)
        buf.clear()

    for ln in lines:
        s = ln.strip()
        if not s:
            flush()
            continue
        if _SUBSEC_RE.match(s):
            flush()
            paras.append(s)
            continue
        buf.append(s)
    flush()
    return "\n\n".join(paras)


_ALT_FAM_NAMES = r"(?:Compositae|Gramineae|Umbelliferae|Labiatae|Cruciferae|Palmae|Guttiferae)"
_FAM_TITLE_RE = re.compile(rf"^([A-Z][a-z]+aceae|{_ALT_FAM_NAMES})\s*$")
_HDR_FAM_RE = re.compile(rf"\b([A-Z][a-z]+aceae|{_ALT_FAM_NAMES})\b")
_HDR_PAGE_NUM_RE = re.compile(r"(?:^|\s)(\d{1,3})(?:\s|$)")

_BIBLIO_RE = re.compile(
    r"^(?:Selected\s+Bibliography|SELECTED\s+BIBLIOGRAPHY|References|REFERENCES|Literature\s+Cited)\b"
)
_INDEX_RE = re.compile(r"^(?:Index\s+of\s+Scientific\s+Names|INDEX\s+OF\s+SCIENTIFIC\s+NAMES)\b")
_SUBFAM_TRIBE_RE = re.compile(
    r"^(?:[IVXLC]+\.\s*)?(?:Subfam(?:ily|\.)|Tribe|Subtribe)\s+[A-Z][a-z]+",
)
_SUBSEC_RE = re.compile(
    r"^(?:VEGETATIVE\s+(?:MORPHOLOGY|STRUCTURES|ANATOMY)|INFLORESCENCE(?:S)?(?:\s+AND\s+FLOWERS?)?|FLOWERS?(?:\s+AND\s+FRUITS?)?|"
    r"EMBRYOLOGY|POLLEN(?:\s+MORPHOLOGY)?|KARYOLOGY|POLLINATION|FRUIT(?:S)?(?:\s+AND\s+SEEDS?)?|DISPERSAL|PHYTOCHEMISTRY|"
    r"SUBDIVISION(?:\s+AND\s+RELATIONSHIPS)?|AFFINITIES|DISTRIBUTION(?:\s+AND\s+HABITATS?)?|ECOLOGY|ECONOMIC\s+IMPORTANCE|USES|"
    r"MORPHOLOGY|ANATOMY|FLORAL\s+(?:STRUCTURE|MORPHOLOGY)|REPRODUCTIVE\s+BIOLOGY|FOSSIL\s+RECORD|CONSERVATION|"
    r"Vegetative\s+(?:Morphology|Structures|Anatomy)|Inflorescence(?:s)?(?:\s+and\s+Flowers?)?|Floral\s+(?:Structure|Morphology)|"
    r"Flower(?:s)?(?:\s+and\s+Fruits?)?|Embryology|Pollen(?:\s+Morphology)?|Karyology|Pollination|Fruit(?:s)?(?:\s+and\s+Seeds?)?|"
    r"Dispersal|Phytochemistry|Subdivision(?:\s+and\s+Relationships)?|Affinities|Distribution(?:\s+and\s+Habitats?)?|"
    r"Ecology|Economic\s+Importance|Uses|Fossil\s+Record|Conservation|Genera\s+of\s+[A-Z][a-z]+aceae)\.?$"
)

# Numbered Genus heading: "10. Canarium Stickm. Figs. 15R–X, 18" or "186. Lycochloa Samuelsson"
_GENUS_HEAD_RE = re.compile(
    r"^(\d{1,4})\s*\.\s*(?:\?\s*)?([A-Z][a-z]{2,}(?:-[a-z]+)?)\s+([A-Z\(][^\n]{0,120})$"
)
# Unnumbered monogeneric heading: "Ilex L." or "Symplocos Jacq." (must be confirmed by nomenclature next line!)
_MONO_GENUS_HEAD_RE = re.compile(
    r"^([A-Z][a-z]{2,}(?:-[a-z]+)?)\s+((?:\([A-Z][A-Za-z.\s&-]+\)\s*)?[A-Z][A-Za-z.'\-]+(?:\s+(?:f\.|fil\.|et|&|ex|in|[A-Z][A-Za-z.'\-]+)){0,4})(?:\s+Fig.*)?$"
)

_NON_GENUS_WORDS = {
    "Leaves", "Leaf", "Plants", "Plant", "Trees", "Tree", "Shrubs", "Shrub", "Herbs", "Herb",
    "Flowers", "Flower", "Fruits", "Fruit", "Seeds", "Seed", "Stems", "Stem", "Roots", "Root",
    "Stamens", "Stamen", "Petals", "Petal", "Sepals", "Sepal", "Calyx", "Corolla", "Ovary",
    "Carpels", "Carpel", "Style", "Styles", "Stigma", "Stigmas", "Perianth", "Inflorescence",
    "Inflorescences", "Bracts", "Bract", "Spikes", "Spike", "Spikelets", "Spikelet", "Panicle",
    "Capsule", "Berry", "Drupe", "Achene", "Nut", "Follicle", "Pod", "Sori", "Sorus", "Indusium",
    "Indusia", "Spores", "Spore", "Fronds", "Frond", "Rhizome", "Rhizomes", "Pinnae", "Pinna",
    "Veins", "Vein", "Hairs", "Hair", "Scales", "Scale", "Spines", "Spine", "Thorns", "Thorn",
    "Annual", "Annuals", "Perennial", "Perennials", "Biennial", "Woody", "Herbaceous", "Aquatic",
    "Epiphytic", "Terrestrial", "Climbing", "Climbers", "Vines", "Lianas", "Monoecious", "Dioecious",
    "Bisexual", "Unisexual", "Glabrous", "Pubescent", "Hairy", "Stellate", "Simple", "Compound",
    "Pinnate", "Palmate", "Alternate", "Opposite", "Whorled", "Basal", "Terminal", "Axillary",
    "Solitary", "Paired", "Clustered", "Small", "Large", "Tall", "Short", "Long", "Broad", "Narrow",
    "White", "Yellow", "Red", "Blue", "Green", "Pink", "Purple", "Brown", "Black", "Orange",
    "Subfamily", "Tribe", "Subtribe", "Section", "Group", "Alliance", "Clade", "Genera", "Genus",
    "Species", "Key", "Note", "Notes", "Fig", "Figs", "Table", "Plate", "Part", "Vol", "See",
    "Upper", "Lower", "Inner", "Outer", "Anterior", "Posterior", "Dorsal", "Ventral", "Lateral",
    "Central", "Marginal", "Apical", "Subapical", "Sessile", "Petiolate", "Stipulate", "Exstipulate",
    "Tubular", "Campanulate", "Rotate", "Bilabiate", "Actinomorphic", "Zygomorphic", "Regular",
    "Irregular", "Free", "Fused", "Connate", "Adnate", "Superior", "Inferior", "Syncarpous",
    "Apocarpous", "Unilocular", "Bilocular", "Trilocular", "Plurilocular", "Ovules", "Ovule",
    "Anthers", "Anther", "Filaments", "Filament", "Pollen", "Nectary", "Disc", "Disk", "Receptacle",
    "Hypanthium", "Pedicel", "Pedicels", "Peduncle", "Culms", "Culm", "Sheaths", "Sheath",
    "Ligule", "Ligules", "Glumes", "Glume", "Lemma", "Lemmas", "Palea", "Paleas", "Lodicules",
    "Rachilla", "Rachis", "Awn", "Awns", "Both", "All", "Some", "Most", "Few", "Many", "One",
    "Two", "Three", "Four", "Five", "Six", "More", "Less", "Not", "Without", "With", "From",
    "Into", "Upon", "Over", "Under", "Above", "Below", "Near", "Only", "Usually", "Rarely",
    "Always", "Never", "Often", "Sometimes", "Mainly", "Mostly", "Either", "Neither",
    "Blade", "Blades", "Lamina", "Petiole", "Petioles", "Stipules", "Stipule", "Tepals", "Tepal",
    "Branches", "Branch", "Twigs", "Twig", "Shoots", "Shoot", "Bark", "Wood", "Latex", "Resin",
    "Glands", "Gland", "Oil", "Crystals", "Ripe", "Mature", "Young", "Old", "Fertile", "Sterile",
    "Male", "Female", "Staminate", "Pistillate", "Hermaphrodite", "Polygamous", "Androecium",
    "Gynoecium", "Pistil", "Pistils", "Dehiscent", "Indehiscent", "Fleshy", "Dry", "Winged",
    "Spiny", "Smooth", "Rough", "Ribbed", "Grooved", "Striate", "Reticulate", "Pitted", "Flat",
    "Round", "Oval", "Ovate", "Linear", "Lanceolate", "Elliptic", "Oblong", "Orbicular", "Cordate",
    "Cones", "Cone", "Strobili", "Strobilus", "Microsporangia", "Megasporangia", "Sporangia",
    "Sporophylls", "Prothallus", "Gametophyte", "Sporophyte", "Vascular", "Stele", "Xylem", "Phloem",
    "Selected", "General", "Introduction", "Preface", "Contents", "Index", "Literature", "References",
    "Flora", "Systematics", "Evolution", "Phylogeny", "Taxonomy", "Morphology", "Anatomy", "Ecology",
}

_FIG_CAPTION_RE = re.compile(r"^Fig(?:s)?\.\s*\d+[A-Za-z0-9\-\u2013,\s]*\.")
_AUTHOR_LINE_RE = re.compile(r"^[A-Z]\.(?:\s*[A-Z]\.)*\s+[A-Z][A-Za-z\s,.\-&']+$")


def _is_key_heading(line: str) -> bool:
    """Detect 'Key to the Genera', 'KEY TO THE GENERA', or spaced small caps 'K EY TO THE G ENERA'."""
    compact = re.sub(r"\s+", "", line).upper()
    return (
        compact.startswith("KEYTOTHEGENERA")
        or compact.startswith("KEYTOGENERA")
        or compact.startswith("KEYTOTHESUBFAMILIES")
        or compact.startswith("KEYTOSUBFAMILIES")
        or compact.startswith("KEYTOTHETRIBES")
        or compact.startswith("KEYTOTRIBES")
        or compact.startswith("KEYTOARTIFICIAL")
    )


def _looks_like_genus_heading(line: str, next_lines: list[str], in_key: bool, in_biblio: bool) -> tuple[str, str] | None:
    """
    Detect numbered ('10. Canarium Stickm.') or monogeneric ('Ilex L.') Kubitzki genus heading.
    """
    s = line.strip()
    m = _GENUS_HEAD_RE.match(s)
    if m:
        num = int(m.group(1))
        genus = m.group(2)
        rest = m.group(3).strip()
        if genus in _NON_GENUS_WORDS or genus.endswith("aceae") or genus.endswith("oideae") or genus.endswith("eae"):
            return None
        if re.search(r"(?:\.{2,}|;\s*[a-z]|[a-z]\s+\d{1,3}$)", rest) or len(rest) > 95:
            return None
        if re.search(
            r"\b(?:the|and|with|without|are|is|were|from|into|having|lacking|usually|rarely|always|never|leaves|flowers|fruits|seeds|petals|sepals|stamens|ovary|stems|species|genera|plants|trees|shrubs|herbs)\b",
            rest,
        ):
            return None
        # Confirm it's not a bibliography line like "1. Smith, J. 1984..."
        if re.search(r"\b(?:18\d\d|19\d\d|20[01]\d)\b", rest):
            return None
        has_nom_confirm = any(
            nl.startswith(genus + " ") or nl.startswith(genus + ",") or re.match(r"^\(?1[789]\d\d\)", nl)
            for nl in next_lines[:3]
        )
        if in_biblio and not has_nom_confirm:
            return None
        if in_key and not has_nom_confirm and num != 1:
            return None
        return genus, f"{num}. {genus} {rest}".strip()

    # Unnumbered monogeneric genus heading (ONLY when strictly confirmed by nomenclature citation on next line!)
    if not in_key and not in_biblio and len(s) <= 75:
        m2 = _MONO_GENUS_HEAD_RE.match(s)
        if m2:
            genus = m2.group(1)
            rest = m2.group(2).strip()
            if genus not in _NON_GENUS_WORDS and not genus.endswith("aceae") and not genus.endswith("eae"):
                if not re.search(r"\b(?:18\d\d|19\d\d|20[01]\d)\b", rest):
                    for nl in next_lines[:2]:
                        if (nl.startswith(genus + " ") or nl.startswith(genus + ",")) and re.search(r"\(\d{4}\)", nl):
                            return genus, f"{genus} {rest}".strip()
    return None


def _parse_single_volume(pdf_path_str: str) -> dict[str, Any]:
    pdf_path = Path(pdf_path_str)
    vm = re.search(r"Vol\.?(\d+)", pdf_path.name, re.I)
    vol_num = int(vm.group(1)) if vm else 0

    families_out: dict[str, dict[str, Any]] = {}
    genera_out: dict[str, dict[str, Any]] = {}

    with PurePdfReader(pdf_path) as reader:
        pages = reader.get_ordered_pages()
        n_pages = len(pages)
        fdec_cache: dict[int, Any] = {}

        page_data: list[tuple[int, str, list[tuple[float, float, str]]]] = []
        printed_pno = 0
        for idx, poid in enumerate(pages):
            lines, hdr = _extract_page_lines(reader, poid, fdec_cache)
            pm = _HDR_PAGE_NUM_RE.search(hdr)
            if pm:
                cand = int(pm.group(1))
                if 1 <= cand <= n_pages + 30:
                    printed_pno = cand
            elif printed_pno > 0:
                printed_pno += 1
            page_data.append((printed_pno or (idx + 1), hdr, lines))

    # Locate end of body (before Index of Scientific Names)
    end_idx = len(page_data)
    for i in range(int(len(page_data) * 0.72), len(page_data)):
        pno, hdr, lines = page_data[i]
        if any(_INDEX_RE.match(t) for _, _, t in lines[:8]) or "Index of Scientific Names" in hdr:
            end_idx = i
            break

    # Locate start of body (after Contents/Preface/Contributors)
    start_idx = 0
    if vol_num == 13:
        for i in range(min(30, end_idx)):
            _, hdr, lines = page_data[i]
            if any(re.match(r"^(?:Introduction|Poaceae|Description\s+and\s+Vegetative)", t, re.I) for _, _, t in lines[:6]):
                start_idx = i
                break
    else:
        for i in range(4, min(45, end_idx)):
            _, hdr, lines = page_data[i]
            if any(w in hdr for w in ("Contents", "Preface", "Contributors", "Conspectus")):
                continue
            if any(t in ("Contents", "Preface", "List of Contributors") for _, _, t in lines[:4]):
                continue
            # Start at first page that has a family heading OR family running header
            has_fam_hdr = bool(_HDR_FAM_RE.search(hdr))
            has_fam_title = any(_FAM_TITLE_RE.match(t) for _, _, t in lines[:8])
            if has_fam_title or has_fam_hdr:
                start_idx = i
                break

    cur_fam: str = "Poaceae" if vol_num == 13 else ""
    cur_fam_start_p: int = page_data[start_idx][0] if start_idx < len(page_data) else 1
    cur_fam_end_p: int = cur_fam_start_p
    cur_fam_authors: list[str] = []
    cur_fam_desc_lines: list[str] = []
    cur_fam_key_lines: list[str] = []
    mode: str = "fam_desc" if vol_num == 13 else "idle"
    cur_gen_key: str = ""
    cur_gen_name: str = ""
    cur_gen_page: int = 1
    cur_gen_lines: list[str] = []
    in_fig_caption = False

    def flush_genus():
        nonlocal cur_gen_key, cur_gen_name, cur_gen_lines
        if cur_gen_key and cur_gen_lines:
            body = _dehyphenate_join(cur_gen_lines)
            if len(body) >= 35:
                gk = cur_gen_key.lower()
                if gk not in genera_out or len(body) > len(genera_out[gk]["d"]):
                    genera_out[gk] = {
                        "v": vol_num,
                        "p": cur_gen_page,
                        "fam": cur_fam,
                        "sci": cur_gen_key,
                        "name": cur_gen_name,
                        "d": body[:3800],
                    }
        cur_gen_key = ""
        cur_gen_name = ""
        cur_gen_lines = []

    def flush_family():
        nonlocal cur_fam, cur_fam_authors, cur_fam_desc_lines, cur_fam_key_lines
        flush_genus()
        if cur_fam:
            desc = _dehyphenate_join(cur_fam_desc_lines)
            key_txt = "\n".join(cur_fam_key_lines).strip()
            if len(desc) >= 60 or len(key_txt) >= 60:
                fk = cur_fam.lower()
                au_str = "; ".join(dict.fromkeys(cur_fam_authors))[:140]
                p_range = f"{cur_fam_start_p}–{cur_fam_end_p}" if cur_fam_end_p > cur_fam_start_p else str(cur_fam_start_p)
                if fk not in families_out or len(desc) > len(families_out[fk]["d"]):
                    rec: dict[str, Any] = {
                        "v": vol_num,
                        "p": p_range,
                        "name": cur_fam,
                        "au": au_str,
                        "d": desc[:5200],
                    }
                    if key_txt:
                        rec["k"] = key_txt[:14000]
                    families_out[fk] = rec
        cur_fam = ""
        cur_fam_authors = []
        cur_fam_desc_lines = []
        cur_fam_key_lines = []

    def start_new_family(fam_name: str, pno: int):
        nonlocal cur_fam, cur_fam_start_p, cur_fam_end_p, mode
        flush_family()
        cur_fam = fam_name
        cur_fam_start_p = pno
        cur_fam_end_p = pno
        mode = "fam_desc"

    for i in range(start_idx, end_idx):
        pno, hdr, lines = page_data[i]
        texts = [t for _, _, t in lines]
        in_fig_caption = False

        # 1) Explicit Family title near top of page (non-Vol.13)
        switched_by_title = False
        if vol_num != 13 and lines:
            fam_found_at = -1
            fam_found_name = ""
            for li in range(min(10, len(lines))):
                y, fs, t = lines[li]
                fm = _FAM_TITLE_RE.match(t)
                if not fm:
                    # Also match nomenclature-first family heading like "Compositae Adans., Fam. Pl. 2: 103 (1763)"
                    m_nom = re.match(rf"^([A-Z][a-z]+aceae|{_ALT_FAM_NAMES})\s+[A-Z][^(\n]{{1,60}}\(\d{{4}}\)", t)
                    if m_nom and li <= 2 and m_nom.group(1).lower() != cur_fam.lower():
                        fam_found_at = li
                        fam_found_name = m_nom.group(1)
                        break
                else:
                    cand = fm.group(1)
                    if fs >= 10.5 or li <= 3:
                        next_blob = " ".join(texts[li + 1 : li + 5])
                        if not re.search(r"\b(?:19\d\d|20[01]\d)\.\s+[A-Z]", next_blob[:60]):
                            fam_found_at = li
                            fam_found_name = cand
                            break
            if fam_found_at >= 0 and fam_found_name.lower() != cur_fam.lower():
                start_new_family(fam_found_name, pno)
                switched_by_title = True
                lines = lines[fam_found_at + 1 :]
                texts = [t for _, _, t in lines]
                consume = 0
                for li in range(min(6, len(lines))):
                    _, fs, t = lines[li]
                    if re.match(r"^[A-Z][a-z]+aceae\s+[A-Z]", t) and ("(" in t or "nom." in t):
                        cur_fam_desc_lines.append(t)
                        consume = li + 1
                    elif len(t) <= 70 and (
                        _AUTHOR_LINE_RE.match(t)
                        or (re.match(r"^[A-Z.\-\s,]+(?:and|&)\s+[A-Z.\-\s]+$", t) and len(t) >= 5)
                    ):
                        au_clean = re.sub(r"\b([A-Z])\s+([A-Z]{2,})\b", r"\1\2", t)
                        cur_fam_authors.append(au_clean.title() if au_clean.isupper() else au_clean)
                        consume = li + 1
                    else:
                        break
                lines = lines[consume:]
                texts = [t for _, _, t in lines]

        # 2) Running-header fallback: catches families whose title page had OCR font quirks or started mid-page!
        if vol_num != 13 and not switched_by_title and hdr:
            if not any(w in hdr for w in ("General Traits", "Notes on", "Higher Level", "Conspectus", "Bibliography", "Index", "Contents", "Preface")):
                hm = _HDR_FAM_RE.search(hdr)
                if hm:
                    hdr_fam = hm.group(1)
                    if hdr_fam.lower() != cur_fam.lower() and hdr_fam.lower() not in families_out:
                        start_new_family(hdr_fam, pno)

        if cur_fam:
            cur_fam_end_p = pno

        # Walk lines on this page
        for li, (y, fs, t) in enumerate(lines):
            if re.match(r"^\d{1,3}$", t) or re.match(r"^[A-Z]$", t):
                continue
            if _FIG_CAPTION_RE.match(t):
                in_fig_caption = True
                continue
            if in_fig_caption:
                if fs <= 9.2 or t.endswith(")") or "Fig." in t:
                    if t.endswith(")") and (re.search(r"\d{4}\)", t) or "orig." in t.lower() or "from " in t.lower()):
                        in_fig_caption = False
                    continue
                in_fig_caption = False

            # Mid-page family title (e.g. small family starting right below previous family's bibliography!)
            if vol_num != 13 and li >= 2:
                fm_mid = _FAM_TITLE_RE.match(t)
                if fm_mid and fs >= 11.5:
                    cand = fm_mid.group(1)
                    if cand.lower() != cur_fam.lower() and cand.lower() not in families_out:
                        start_new_family(cand, pno)
                        continue

            if _BIBLIO_RE.match(t):
                # Do not permanently silence a newly started family if References appears at top of col 1 before col 2 text
                if cur_fam and len(cur_fam_desc_lines) < 3 and li < 4:
                    continue
                flush_genus()
                mode = "biblio"
                continue

            # Detect Key to Genera (also exits biblio in multi-subfamily volumes like Vol.11/13/8!)
            if cur_fam and _is_key_heading(t):
                flush_genus()
                mode = "fam_key"
                if len(cur_fam_key_lines) < 420:
                    cur_fam_key_lines.append(t)
                continue

            # Subfamily / Tribe heading exits biblio in Vol.13 Poaceae / Vol.8 Asteraceae / Vol.11 Euphorbiaceae
            if mode == "biblio" and _SUBFAM_TRIBE_RE.match(t) and (fs >= 10.5 or vol_num in (8, 11, 13)):
                mode = "fam_desc" if len(cur_fam_desc_lines) < 280 else "idle"
                if mode == "fam_desc":
                    cur_fam_desc_lines.append(t)
                continue

            # Detect numbered or monogeneric Genus heading
            gh = _looks_like_genus_heading(
                t,
                texts[li + 1 : li + 5],
                in_key=(mode == "fam_key"),
                in_biblio=(mode == "biblio"),
            )
            if gh:
                flush_genus()
                gen_sci, gen_full = gh
                cur_gen_key = gen_sci
                cur_gen_name = gen_full
                cur_gen_page = pno
                cur_gen_lines = []
                mode = "genus"
                continue

            if mode == "biblio":
                continue

            if mode == "fam_desc":
                if len(cur_fam_desc_lines) < 280:
                    cur_fam_desc_lines.append(t)
            elif mode == "fam_key":
                if len(cur_fam_key_lines) < 420:
                    cur_fam_key_lines.append(t)
            elif mode == "genus":
                if len(cur_gen_lines) < 120:
                    cur_gen_lines.append(t)

    flush_family()
    return {
        "vol": vol_num,
        "pages": n_pages,
        "families": families_out,
        "genera": genera_out,
    }


def _load_or_parse_all_volumes(ref_dir: Path, workers: int = 4) -> dict[str, Any]:
    cache_path = ref_dir / CACHE_FILE
    if cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("cacheVersion") == CACHE_VERSION and cached.get("families") and cached.get("genera"):
                return cached
        except Exception:
            pass

    kub_dir = ref_dir / KUBITZKI_SUBDIR
    if not kub_dir.exists():
        raise FileNotFoundError(f"Kubitzki folder not found: {kub_dir}")
    pdfs = sorted(kub_dir.glob("*.pdf"))
    t0 = time.time()

    all_fams: dict[str, dict[str, Any]] = {}
    all_gens: dict[str, dict[str, Any]] = {}
    total_pages = 0

    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_parse_single_volume, str(p)) for p in pdfs]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            total_pages += res["pages"]
            for fk, fv in res["families"].items():
                if fk not in all_fams or len(fv["d"]) > len(all_fams[fk]["d"]):
                    all_fams[fk] = fv
            for gk, gv in res["genera"].items():
                if gk not in all_gens or len(gv["d"]) > len(all_gens[gk]["d"]):
                    all_gens[gk] = gv

    raw = {
        "cacheVersion": CACHE_VERSION,
        "volumes": len(pdfs),
        "totalPages": total_pages,
        "parseSeconds": round(time.time() - t0, 1),
        "families": all_fams,
        "genera": all_gens,
    }
    cache_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    return raw


def parse_kubitzki(
    families_all: list[dict[str, Any]],
    genera_all: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
    workers: int = 4,
) -> dict[str, Any]:
    """
    Match Kubitzki Vols. 1–15 families & genera against all App families & genera
    (Hong Kong + China vascular plants, including APG IV / PPG I family aliases).
    """
    t0 = time.time()
    raw = _load_or_parse_all_volumes(ref_dir, workers=workers)
    k_fams: dict[str, dict[str, Any]] = raw["families"]
    k_gens: dict[str, dict[str, Any]] = raw["genera"]

    def _lookup_fam(sci: str) -> tuple[dict[str, Any] | None, str]:
        k = re.sub(r"[^a-z]", "", (sci or "").lower())
        if not k:
            return None, ""
        if k in k_fams:
            return k_fams[k], ""
        for alias in FAMILY_SYNONYMS.get(k, []):
            if alias in k_fams:
                return k_fams[alias], k_fams[alias]["name"]
        return None, ""

    matched_fams: dict[str, dict[str, Any]] = {}
    hk_fam_hits = 0
    cn_fam_hits = 0
    fam_keys_cnt = 0

    for f in families_all:
        fid = f["id"]
        sci = (f.get("sci") or "").strip().split()[0]
        rec, via = _lookup_fam(sci)
        if not rec:
            apg_list = []
            if f.get("apgSci"):
                apg_list.append(f["apgSci"])
            for tgt in f.get("apgTargets") or []:
                if tgt.get("apgSci"):
                    apg_list.append(tgt["apgSci"])
            for apg_sci in apg_list:
                r2, _ = _lookup_fam(apg_sci)
                if r2:
                    rec = r2
                    via = r2["name"]
                    break
        if rec:
            out = dict(rec)
            if via and via.lower() != sci.lower():
                out["via"] = via
            matched_fams[fid] = out
            if out.get("k"):
                fam_keys_cnt += 1
            if f.get("isHK") or f.get("hk"):
                hk_fam_hits += 1
            else:
                cn_fam_hits += 1

    matched_gens: dict[str, dict[str, Any]] = {}
    hk_gen_hits = 0
    cn_gen_hits = 0

    for g in genera_all:
        gid = g["id"]
        sci = (g.get("sci") or "").strip().split()[0]
        gk = re.sub(r"[^a-z-]", "", sci.lower())
        if not gk:
            continue
        rec = k_gens.get(gk)
        if rec:
            matched_gens[gid] = dict(rec)
            if g.get("isHK") or g.get("hk"):
                hk_gen_hits += 1
            else:
                cn_gen_hits += 1

    return {
        "source": "The Families and Genera of Vascular Plants (Klaus Kubitzki, ed., Springer, Vols. 1–15, 1990–2018)",
        "volMeta": {str(k): {"t": v[0], "y": v[1]} for k, v in VOL_META.items()},
        "stats": {
            "volumes": raw["volumes"],
            "totalPages": raw["totalPages"],
            "rawFamilies": len(k_fams),
            "rawGenera": len(k_gens),
            "matchedFamilies": len(matched_fams),
            "hkFamilies": hk_fam_hits,
            "cnOnlyFamilies": cn_fam_hits,
            "familyKeys": fam_keys_cnt,
            "matchedGenera": len(matched_gens),
            "hkGenera": hk_gen_hits,
            "cnOnlyGenera": cn_gen_hits,
            "parseSeconds": round(time.time() - t0, 1),
        },
        "families": matched_fams,
        "genera": matched_gens,
    }


if __name__ == "__main__":
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    out = parse_kubitzki(idx["families"], idx["genera"], REF_DIR, workers=4)
    st = out["stats"]
    print("=== Kubitzki Vols. 1-15 Parse Summary (v2, vs public index) ===")
    for k, v in st.items():
        print(f"  {k:18s}: {v}")
    import gzip
    gz = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print(f"  Gzipped payload   : {len(gz)/1024:.1f} KB")
    from collections import Counter
    cache = json.loads((REF_DIR / CACHE_FILE).read_text(encoding="utf-8"))
    fv = Counter(v["v"] for v in cache["families"].values())
    gv = Counter(v["v"] for v in cache["genera"].values())
    print("\nPer-volume counts:")
    for v in range(1, 16):
        print(f"  Vol.{v:02d}: {fv[v]:3d} fams | {gv[v]:4d} gens")
    # Spot check Bambusa, Asteraceae, Euphorbiaceae, Aspleniaceae
    for fk in ("asteraceae", "euphorbiaceae", "poaceae", "aspleniaceae", "araceae"):
        r = cache["families"].get(fk)
        print(f"  FAM {fk:16s}: {'Vol.'+str(r['v'])+' p.'+str(r['p'])+' desc='+str(len(r['d']))+' key='+str(len(r.get('k',''))) if r else 'MISSING'}")
    for gk in ("bambusa", "ilex", "ficus", "canarium", "euphorbia", "asplenium"):
        r = cache["genera"].get(gk)
        print(f"  GEN {gk:16s}: {'Vol.'+str(r['v'])+' p.'+str(r['p'])+' ('+r['fam']+') desc='+str(len(r['d'])) if r else 'MISSING'}")
