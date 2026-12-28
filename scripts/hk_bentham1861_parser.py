#!/usr/bin/env python3
"""
《Flora Hongkongensis》(George Bentham, Lovell Reeve, London, 1861, 586 pp.)
Pure-Python Embedded Text Layer Extractor, OCR Normalizer & Fuzzy Taxon Linker
==============================================================================
Reads `Reference/Flora Hongkongensis.pdf` strictly read-only (~4s), clusters
positioned `BT...ET` word tokens into left-to-right visual lines, cleans 19th-
century scan ligatures (`Æ` -> `ae`), and extracts:
  1. Preface (1841–1861 Hong Kong Botanical Exploration History, PDF pp. 11–26)
     -> merged into `vault_botany.enc` (Botany Course historical unit).
  2. Flora Body (Order I. Ranunculaceae .. Order CXXV. Lycopodiaceae, PDF pp. 85–545):
     Families (Orders), Genera, and ~1,000+ HK Species with 1861 Victorian descriptions,
     early collectors (Champion, Hance, Wright, Wilford, Harland) & HK Island localities,
     matched via exact + fuzzy + historical synonym resolution to existing HK Flora IDs!
"""
from __future__ import annotations

import difflib
import json
import re
import time
import zlib
from collections import defaultdict
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "Flora Hongkongensis.pdf"

PREFACE_RANGE = (11, 26)
BODY_RANGE = (85, 548)

# 1861 Bentham Natural Order names -> modern / FOHK family keys
BENTHAM_FAMILY_ALIASES: dict[str, list[str]] = {
    "ranunculaceae": ["ranunculaceae"],
    "dilleniaceae": ["dilleniaceae"],
    "magnoliaceae": ["magnoliaceae", "schisandraceae", "illicaceae"],
    "anonaceae": ["annonaceae"],
    "annonaceae": ["annonaceae"],
    "menispermaceae": ["menispermaceae"],
    "berberideae": ["berberidaceae", "lardizabalaceae"],
    "cruciferae": ["brassicaceae", "cruciferae"],
    "capparideae": ["capparaceae", "cleomaceae"],
    "violaceae": ["violaceae"],
    "bixineae": ["flacourtiaceae", "salicaceae", "bixaceae"],
    "bixaceae": ["flacourtiaceae", "salicaceae", "bixaceae"],
    "pittosporeae": ["pittosporaceae"],
    "pittosporaceae": ["pittosporaceae"],
    "polygaleae": ["polygalaceae"],
    "caryophylleae": ["caryophyllaceae"],
    "caryophyllaceae": ["caryophyllaceae"],
    "portulacaceae": ["portulacaceae"],
    "elatineae": ["elatinaceae"],
    "hypericineae": ["hypericaceae", "clusiaceae"],
    "guttiferae": ["clusiaceae", "guttiferae", "calophyllaceae"],
    "ternstroemiaceae": ["theaceae", "pentaphylacaceae", "actinidiaceae", "stachyuraceae"],
    "malvaceae": ["malvaceae", "bombacaceae"],
    "sterculiaceae": ["sterculiaceae", "malvaceae"],
    "tiliaceae": ["tiliaceae", "elaeocarpaceae", "malvaceae"],
    "lineae": ["linaceae", "ixonanthaceae"],
    "malpighiaceae": ["malpighiaceae"],
    "rutaceae": ["rutaceae"],
    "aurantiaceae": ["rutaceae"],
    "simarubeae": ["simaroubaceae"],
    "burseraceae": ["burseraceae"],
    "meliaceae": ["meliaceae"],
    "olacineae": ["olacaceae", "icacinaceae", "opiliaceae"],
    "ilicaceae": ["aquifoliaceae"],
    "ilicinae": ["aquifoliaceae"],
    "aquifoliaceae": ["aquifoliaceae"],
    "celastrineae": ["celastraceae"],
    "rhamneae": ["rhamnaceae"],
    "ampelideae": ["vitaceae"],
    "sapindaceae": ["sapindaceae", "aceraceae", "sabiaceae", "staphyleaceae"],
    "terebinthaceae": ["anacardiaceae", "connaraceae"],
    "anacardiaceae": ["anacardiaceae"],
    "connaraceae": ["connaraceae"],
    "leguminosae": ["fabaceae", "papilionaceae", "caesalpiniaceae", "mimosaceae"],
    "rosaceae": ["rosaceae"],
    "saxifragaceae": ["saxifragaceae", "hydrangeaceae", "iteaceae", "escalloniaceae"],
    "crassulaceae": ["crassulaceae"],
    "droseraceae": ["droseraceae"],
    "hamamelideae": ["hamamelidaceae", "altingiaceae"],
    "halorageae": ["haloragaceae"],
    "rhizophoreae": ["rhizophoraceae"],
    "combretaceae": ["combretaceae"],
    "myrtaceae": ["myrtaceae"],
    "melastomaceae": ["melastomataceae"],
    "melastomataceae": ["melastomataceae"],
    "lythrarieae": ["lythraceae"],
    "onagrarieae": ["onagraceae"],
    "samydaceae": ["flacourtiaceae", "salicaceae"],
    "passifloreae": ["passifloraceae"],
    "cucurbitaceae": ["cucurbitaceae"],
    "begoniaceae": ["begoniaceae"],
    "ficoideae": ["aizoaceae", "molluginaceae"],
    "umbelliferae": ["apiaceae", "umbelliferae", "araliaceae"],
    "araliaceae": ["araliaceae"],
    "cornaceae": ["cornaceae", "alangiaceae"],
    "caprifoliaceae": ["caprifoliaceae", "viburnaceae", "adoxaceae"],
    "rubiaceae": ["rubiaceae"],
    "compositae": ["asteraceae", "compositae"],
    "stylidieae": ["stylidiaceae"],
    "goodenovieae": ["goodeniaceae"],
    "campanulaceae": ["campanulaceae"],
    "ericaceae": ["ericaceae"],
    "vacciniaceae": ["ericaceae", "vacciniaceae"],
    "plumbagineae": ["plumbaginaceae"],
    "primulaceae": ["primulaceae"],
    "myrsineae": ["myrsinaceae", "primulaceae"],
    "myrsinaceae": ["myrsinaceae", "primulaceae"],
    "sapotaceae": ["sapotaceae"],
    "ebenaceae": ["ebenaceae"],
    "styraceae": ["styracaceae", "symplocaceae"],
    "styracaceae": ["styracaceae", "symplocaceae"],
    "jasmineae": ["oleaceae"],
    "oleaceae": ["oleaceae"],
    "apocyneae": ["apocynaceae"],
    "apocynaceae": ["apocynaceae"],
    "asclepiadeae": ["asclepiadaceae", "apocynaceae"],
    "loganiaceae": ["loganiaceae", "gelsemiaceae"],
    "gentianeae": ["gentianaceae"],
    "boragineae": ["boraginaceae"],
    "convolvulaceae": ["convolvulaceae"],
    "solaneae": ["solanaceae"],
    "solanaceae": ["solanaceae"],
    "scrophularineae": ["scrophulariaceae", "plantaginaceae", "linderniaceae", "orobanchaceae"],
    "orobanchaceae": ["orobanchaceae"],
    "lentibularieae": ["lentibulariaceae"],
    "gesneraceae": ["gesneriaceae"],
    "bignoniaceae": ["bignoniaceae"],
    "acanthaceae": ["acanthaceae"],
    "verbenaceae": ["verbenaceae", "lamiaceae"],
    "labiatae": ["lamiaceae", "labiatae"],
    "plantagineae": ["plantaginaceae"],
    "nyctagineae": ["nyctaginaceae"],
    "amarantaceae": ["amaranthaceae"],
    "chenopodiaceae": ["chenopodiaceae", "amaranthaceae"],
    "polygoneae": ["polygonaceae"],
    "polygonaceae": ["polygonaceae"],
    "nepentheae": ["nepenthaceae"],
    "aristolochiaceae": ["aristolochiaceae"],
    "piperaceae": ["piperaceae", "saururaceae"],
    "chloranthaceae": ["chloranthaceae"],
    "laurineae": ["lauraceae"],
    "lauraceae": ["lauraceae"],
    "proteaceae": ["proteaceae"],
    "thymeleae": ["thymelaeaceae"],
    "elaeagneae": ["elaeagnaceae"],
    "loranthaceae": ["loranthaceae", "viscaceae"],
    "santalaceae": ["santalaceae"],
    "balanophoreae": ["balanophoraceae"],
    "euphorbiaceae": ["euphorbiaceae", "phyllanthaceae", "putranjivaceae"],
    "urticeae": ["urticaceae", "moraceae", "ulmaceae", "cannabaceae"],
    "urticaceae": ["urticaceae", "moraceae", "ulmaceae"],
    "amentaceae": ["fagaceae", "myricaceae", "juglandaceae", "betulaceae", "salicaceae"],
    "coniferae": ["pinaceae", "cupressaceae", "podocarpaceae", "taxodiaceae"],
    "cycadeae": ["cycadaceae"],
    "palmae": ["arecaceae", "palmae"],
    "pandaneae": ["pandanaceae"],
    "aroideae": ["araceae"],
    "lemnaceae": ["lemnaceae", "araceae"],
    "naiadeae": ["potamogetonaceae", "hydrocharitaceae"],
    "alismaceae": ["alismataceae"],
    "hydrocharideae": ["hydrocharitaceae"],
    "scitamineae": ["zingiberaceae", "marantaceae", "cannaceae", "musaceae"],
    "orchideae": ["orchidaceae"],
    "burmanniaceae": ["burmanniaceae"],
    "irideae": ["iridaceae"],
    "amaryllideae": ["amaryllidaceae", "hypoxidaceae"],
    "dioscorideae": ["dioscoreaceae"],
    "liliaceae": ["liliaceae", "asparagaceae", "smilacaceae", "asphodelaceae", "colchicaceae"],
    "smilaceae": ["smilacaceae"],
    "pontederiaceae": ["pontederiaceae"],
    "commelynaceae": ["commelinaceae"],
    "xyrideae": ["xyridaceae"],
    "juncaceae": ["juncaceae"],
    "eriocauleae": ["eriocaulaceae"],
    "cyperaceae": ["cyperaceae"],
    "gramineae": ["poaceae", "gramineae"],
    "filices": ["polypodiaceae", "pteridaceae", "dryopteridaceae", "aspleniaceae", "gleicheniaceae"],
    "lycopodiaceae": ["lycopodiaceae", "selaginellaceae", "psilotaceae"],
}

_BT_RE = re.compile(rb"BT(.*?)ET", re.S)
_TD_RE = re.compile(rb"([\d.+-]+)\s+([\d.+-]+)\s+T[dD]")
_TM_RE = re.compile(rb"[\d.+-]+\s+[\d.+-]+\s+[\d.+-]+\s+[\d.+-]+\s+([\d.+-]+)\s+([\d.+-]+)\s+Tm")
_TJ_RE = re.compile(rb"\(((?:\\.|[^\\)])*)\)\s*Tj")


def get_page_stream_safe(pdf: PurePdfReader, pobj: int) -> bytes:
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
                continue
        parts.append(chunk)
    return b"\n".join(parts)


def clean_hist_en(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\uf000-\uf8ff\ufffd]", "", s)
    s = s.replace("\u00a0", " ")
    s = s.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    # Fix classic 19th-century scan ligature artifacts
    s = re.sub(r"([A-Za-z]{3,})(?:iE|jE|CE\^|ce\^|C\^|E\^|\^)\b", lambda m: m.group(1) + ("AE" if m.group(1).isupper() else "ae"), s)
    s = s.replace("fVilld", "Willd").replace("Benth. Fl. Hongk,", "Benth. Fl. Hongk.")
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def extract_bt_lines(pdf: PurePdfReader, pobj: int, y_tol: float = 22.0) -> list[tuple[float, float, str]]:
    """Extract BT...ET tokens and cluster into true left-to-right visual lines (top-to-bottom)."""
    st = get_page_stream_safe(pdf, pobj)
    if not st:
        return []
    tokens: list[tuple[float, float, str]] = []
    for bm in _BT_RE.finditer(st):
        blk = bm.group(1)
        lits = [unescape_pdf_lit(m.group(1)).decode("cp1252", "replace") for m in _TJ_RE.finditer(blk)]
        if not lits:
            continue
        txt = clean_hist_en(" ".join(lits))
        if not txt:
            continue
        mt = _TD_RE.search(blk)
        if mt:
            x, y = float(mt.group(1)), float(mt.group(2))
        else:
            mm = _TM_RE.search(blk)
            x, y = (float(mm.group(1)), float(mm.group(2))) if mm else (0.0, 0.0)
        tokens.append((x, y, txt))

    if not tokens:
        return []

    # Sort descending by y, cluster into lines within y_tol, then sort each line strictly by x!
    tokens.sort(key=lambda t: -t[1])
    clusters: list[list[tuple[float, float, str]]] = []
    for tok in tokens:
        if clusters and abs(clusters[-1][0][1] - tok[1]) <= y_tol:
            clusters[-1].append(tok)
        else:
            clusters.append([tok])

    lines: list[tuple[float, float, str]] = []
    for cl in clusters:
        cl.sort(key=lambda t: t[0])
        min_x = cl[0][0]
        avg_y = sum(t[1] for t in cl) / len(cl)
        line_txt = clean_hist_en(" ".join(t[2] for t in cl))
        if line_txt:
            lines.append((min_x, avg_y, line_txt))
    return lines


def join_hist_lines(lines: list[str]) -> str:
    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if not buf:
            return
        j = ""
        for ln in buf:
            if not j:
                j = ln
            elif j.endswith("-") and not j.endswith("--") and re.match(r"^[a-z]", ln):
                j = j[:-1] + ln
            else:
                j += " " + ln
        j = re.sub(r"\s{2,}", " ", j).strip()
        if j:
            paras.append(j)
        buf.clear()

    for ln in lines:
        if ln == "__PARA__":
            flush()
        else:
            buf.append(ln)
    flush()
    return "\n\n".join(paras)


def norm_bi(sci: str) -> str:
    s = (sci or "").lower().replace("-", "").replace("ii", "i")
    parts = re.findall(r"[a-z]+", s)
    return f"{parts[0]} {parts[1]}" if len(parts) >= 2 else ""


def norm_bi_loose(sci: str) -> str:
    b = norm_bi(sci)
    return re.sub(r"([a-z])\1+", r"\1", b) if b else ""


def clean_taxon_ocr_word(w: str) -> str:
    """Normalize common 19th-century OCR errors in a single Latin genus/family/epithet token."""
    t = w.strip(" .,;:()[]'\"`^~")
    t = re.sub(r"0", "o", t)
    t = re.sub(r"1", "i", t)
    t = re.sub(r"(?:iE|jE|\^)$", "ae", t)
    t = re.sub(r"[^A-Za-z\-]", "", t)
    return t.lower()


def fuzzy_resolve_name(raw_w: str, vocab: set[str], cutoff: float = 0.80) -> str:
    low = clean_taxon_ocr_word(raw_w)
    if not low or len(low) < 3:
        return ""
    if low in vocab:
        return low
    # Quick ligature fixes
    for a, b in (("ce", "ae"), ("oe", "ae"), ("rn", "m"), ("cl", "d"), ("ii", "u"), ("tj", "u"), ("cj", "u"), ("b", "s")):
        cand = low.replace(a, b)
        if cand in vocab:
            return cand
    hits = difflib.get_close_matches(low, vocab, n=1, cutoff=cutoff)
    return hits[0] if hits else ""


def _extract_preface(pdf: PurePdfReader, pages: list[int]) -> dict[str, Any]:
    raw_lines: list[str] = []
    for pno in range(PREFACE_RANGE[0], min(PREFACE_RANGE[1], len(pages)) + 1):
        lines = extract_bt_lines(pdf, pages[pno - 1], y_tol=22.0)
        prev_y = None
        for idx, (x, y, txt) in enumerate(lines):
            if idx == 0 and y > 3500 and (re.search(r"PREFACE", txt, re.I) or re.fullmatch(r"[\d*.\s]+", txt)):
                continue
            if prev_y is not None and (prev_y - y) > 105:
                raw_lines.append("__PARA__")
            raw_lines.append(txt)
            prev_y = y
    prose = join_hist_lines(raw_lines)
    # Split cleanly into 2 sections (Explorers & Collectors vs Flora Character & Statistics)
    split_m = re.search(r"(?:The\s+total\s+number|Of\s+the\s+1056|Upon\s+the\s+whole|In\s+a\s+geographical|The\s+flora\s+of\s+Hongkong)", prose, re.I)
    secs = []
    if split_m and 1200 < split_m.start() < len(prose) - 1000:
        p1 = prose[:split_m.start()].strip()
        p2 = prose[split_m.start():].strip()
        secs.append({
            "id": "bentham_1861_hist",
            "t": "Early Botanical Exploration of Hong Kong (1841–1861: Hinds, Champion, Hance, Wright & Wilford)",
            "p": 7,
            "wc": len(p1.split()),
            "min": max(2, round(len(p1.split()) / 180)),
            "d": p1,
        })
        secs.append({
            "id": "bentham_1861_flora",
            "t": "Character, Endemism & Geographical Affinities of the 1861 Hong Kong Flora",
            "p": 13,
            "wc": len(p2.split()),
            "min": max(2, round(len(p2.split()) / 180)),
            "d": p2,
        })
    else:
        secs.append({
            "id": "bentham_1861_hist",
            "t": "Preface: Botanical History of Hong Kong (1841–1861)",
            "p": 7,
            "wc": len(prose.split()),
            "min": max(2, round(len(prose.split()) / 180)),
            "d": prose,
        })

    return {
        "id": "part_bentham_1861",
        "t": "FLORA HONGKONGENSIS · 1841–1861 Historical Preface (G. Bentham, 1861)",
        "src": "Flora Hongkongensis (George Bentham, Lovell Reeve, London, 1861)",
        "chapters": [
            {
                "id": "ch_bentham_preface",
                "num": 0,
                "t": "History of Hong Kong's First Flora (1841–1861)",
                "p": 7,
                "sections": secs,
            }
        ],
    }


def parse_bentham1861(
    families: list[dict[str, Any]],
    genera: list[dict[str, Any]],
    species: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    # Build HK lookup tables
    fam_by_low: dict[str, str] = {}
    for f in families:
        if not f.get("isHK", f.get("hk", 1)):
            continue
        sci = (f.get("sci") or "").strip().lower()
        if sci:
            fam_by_low[sci] = f["id"]

    gen_by_low: dict[str, str] = {}
    for g in genera:
        if not g.get("isHK", g.get("hk", 1)):
            continue
        sci = (g.get("sci") or "").strip().lower()
        if sci:
            gen_by_low[sci] = g["id"]

    sp_by_bi: dict[str, str] = {}
    sp_by_bi_loose: dict[str, str] = {}
    sp_by_gen_eps: dict[str, dict[str, str]] = defaultdict(dict)
    sp_by_ep_in_fam: dict[tuple[str, str], list[str]] = defaultdict(list)

    def _index_sp(sc: str, sid: str, fid: str):
        bi = norm_bi(sc)
        if not bi:
            return
        g, e = bi.split()
        sp_by_bi.setdefault(bi, sid)
        sp_by_bi_loose.setdefault(norm_bi_loose(sc), sid)
        sp_by_gen_eps[g].setdefault(e, sid)
        if fid and sid not in sp_by_ep_in_fam[(fid, e)]:
            sp_by_ep_in_fam[(fid, e)].append(sid)

    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        _index_sp(s.get("sciShort") or s.get("sci") or "", s["id"], s.get("familyId") or s.get("fid") or "")
    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        fid = s.get("familyId") or s.get("fid") or ""
        for syn in (s.get("synonyms") or s.get("syns") or []):
            _index_sp(str(syn), s["id"], fid)

    order_vocab = set(BENTHAM_FAMILY_ALIASES.keys()) | set(fam_by_low.keys())
    genus_vocab = set(gen_by_low.keys()) | set(sp_by_gen_eps.keys())

    order_re = re.compile(r"^(?:ORDER|Order|Ordbb)\s+([IVXLCDM1l]+)[.,;:]?\s+([A-Za-z^.\-]+)", re.I)
    genus_re = re.compile(r"^(\d{1,2})[.,]\s+([A-Z][A-Za-z]{2,22})(?:[.,;]\s*(.*))?$")
    sp_abbr_re = re.compile(r"^(\d{1,2})[.,]\s+([A-Z])[.,]\s+([A-Za-z][A-Za-z\-]{2,24})[.,;]?\s*(.*)$")
    sp_full_re = re.compile(r"^(\d{1,2})[.,]\s+([A-Z][a-z]{2,22})\s+([A-Za-z][A-Za-z\-]{2,24})[.,;]?\s*(.*)$")

    raw_orders: list[dict[str, Any]] = []
    raw_genera: list[dict[str, Any]] = []
    raw_species: list[dict[str, Any]] = []

    cur_order: dict[str, Any] | None = None
    cur_gen: dict[str, Any] | None = None
    cur_sp: dict[str, Any] | None = None

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        preface_part = _extract_preface(pdf, pages)

        # Locate Order I start dynamically (around p. 88–92)
        start_p = BODY_RANGE[0]
        for pno in range(83, 98):
            lines = extract_bt_lines(pdf, pages[pno - 1], y_tol=22.0)
            if any(re.search(r"Order\s+I[.,]\s+RANUNCUL", t, re.I) for _, _, t in lines):
                start_p = pno
                break
        page_offset = start_p - 1  # book p. 1 starts on start_p!

        for pno in range(start_p, min(BODY_RANGE[1], len(pages)) + 1):
            book_p = pno - page_offset
            lines = extract_bt_lines(pdf, pages[pno - 1], y_tol=22.0)
            prev_y = None
            for idx, (x, y, txt) in enumerate(lines):
                # Skip top running header (`70 TEREBINTHACEAE. [Rhus.`)
                if idx == 0 and y > 3500:
                    if re.search(r"\[|FLORA\s+HONGK", txt, re.I) or re.match(r"^\d{1,3}\s+[A-Z]{3,}", txt) or re.fullmatch(r"\d{1,3}", txt):
                        continue
                # Stop at Index
                if idx <= 2 and re.match(r"^INDEX\b", txt) and pno > 530:
                    break

                # 1. Order / Family heading
                mo = order_re.match(txt)
                if mo:
                    raw_oname = mo.group(2)
                    resolved_o = fuzzy_resolve_name(raw_oname, order_vocab, cutoff=0.72) or clean_taxon_ocr_word(raw_oname)
                    cur_order = {
                        "roman": mo.group(1).replace("l", "I").replace("1", "I"),
                        "name": resolved_o.capitalize(),
                        "key": resolved_o,
                        "p": book_p,
                        "lines": [],
                    }
                    raw_orders.append(cur_order)
                    cur_gen = None
                    cur_sp = None
                    prev_y = y
                    continue

                # 2. Genus heading (`1. CLEMATIS, Linn.` or `3. VIOLA, Linn.`)
                mg = genus_re.match(txt)
                if mg and len(txt) <= 85 and (mg.group(2).isupper() or x > 500):
                    raw_g = mg.group(2)
                    g_clean = fuzzy_resolve_name(raw_g, genus_vocab, cutoff=0.80) or clean_taxon_ocr_word(raw_g)
                    if g_clean and len(g_clean) >= 3 and g_clean not in ("order", "tribe", "series", "class", "flora", "index", "notes"):
                        cur_gen = {
                            "sci": g_clean.capitalize(),
                            "heading": txt,
                            "orderKey": cur_order["key"] if cur_order else "",
                            "p": book_p,
                            "lines": [],
                        }
                        raw_genera.append(cur_gen)
                        cur_sp = None
                        prev_y = y
                        continue

                # 3. Species entry (`1. C. Meyeniana, Walp. A tall woody climber...`)
                if cur_gen is not None:
                    ma = sp_abbr_re.match(txt)
                    if ma and (ma.group(2) == cur_gen["sci"][0] or (cur_gen["sci"][0] in ("V", "U", "I", "J") and ma.group(2) in ("V", "U", "F", "I", "J"))):
                        ep_raw = clean_taxon_ocr_word(ma.group(3))
                        if len(ep_raw) >= 3 and ep_raw not in ("fl", "fr", "var", "subsp", "sect", "fig", "tab", "vol", "no", "see", "the"):
                            rest = ma.group(4).strip()
                            bi = f"{cur_gen['sci']} {ep_raw}"
                            cur_sp = {
                                "sci": bi,
                                "origName": f"{cur_gen['sci']} {ma.group(3)}",
                                "orderKey": cur_order["key"] if cur_order else "",
                                "genSci": cur_gen["sci"],
                                "p": book_p,
                                "lines": [rest] if rest else [],
                            }
                            raw_species.append(cur_sp)
                            prev_y = y
                            continue

                    mf = sp_full_re.match(txt)
                    if mf and fuzzy_resolve_name(mf.group(2), {cur_gen["sci"].lower()}, cutoff=0.78):
                        ep_raw = clean_taxon_ocr_word(mf.group(3))
                        if len(ep_raw) >= 3:
                            rest = mf.group(4).strip()
                            bi = f"{cur_gen['sci']} {ep_raw}"
                            cur_sp = {
                                "sci": bi,
                                "origName": f"{cur_gen['sci']} {mf.group(3)}",
                                "orderKey": cur_order["key"] if cur_order else "",
                                "genSci": cur_gen["sci"],
                                "p": book_p,
                                "lines": [rest] if rest else [],
                            }
                            raw_species.append(cur_sp)
                            prev_y = y
                            continue

                gap = (prev_y - y) if prev_y is not None else 0.0
                if cur_sp is not None:
                    if gap > 105:
                        cur_sp["lines"].append("__PARA__")
                    cur_sp["lines"].append(txt)
                elif cur_gen is not None:
                    if gap > 105:
                        cur_gen["lines"].append("__PARA__")
                    cur_gen["lines"].append(txt)
                elif cur_order is not None:
                    if gap > 105:
                        cur_order["lines"].append("__PARA__")
                    cur_order["lines"].append(txt)
                prev_y = y

    # Map Orders -> HK Families
    fam_out: dict[str, dict[str, Any]] = {}
    for o in raw_orders:
        txt = join_hist_lines(o["lines"])
        if len(txt) < 30:
            continue
        targets = BENTHAM_FAMILY_ALIASES.get(o["key"], [o["key"]])
        rec = {
            "name": f"Order {o['roman']}. {o['name']}",
            "p": o["p"],
            "d": txt[:3200],
        }
        for tf in targets:
            fid = fam_by_low.get(tf)
            if fid and fid not in fam_out:
                fam_out[fid] = rec

    # Map Genera -> HK Genera
    gen_out: dict[str, dict[str, Any]] = {}
    for g in raw_genera:
        txt = join_hist_lines(g["lines"])
        if len(txt) < 25:
            continue
        gid = gen_by_low.get(g["sci"].lower())
        if gid and gid not in gen_out:
            gen_out[gid] = {
                "name": g["sci"],
                "p": g["p"],
                "d": txt[:2400],
            }

    # Map Species -> HK Species (exact -> loose -> fuzzy epithet inside same genus -> unique epithet in family)
    sp_out: dict[str, dict[str, Any]] = {}
    for sp in raw_species:
        txt = join_hist_lines(sp["lines"])
        if len(txt) < 25:
            continue
        bi_n = norm_bi(sp["sci"])
        sid = sp_by_bi.get(bi_n) or sp_by_bi_loose.get(norm_bi_loose(sp["sci"]))
        if not sid and bi_n:
            g_low, e_low = bi_n.split()
            eps_map = sp_by_gen_eps.get(g_low)
            if eps_map:
                hit_e = difflib.get_close_matches(e_low, eps_map.keys(), n=1, cutoff=0.78)
                if hit_e:
                    sid = eps_map[hit_e[0]]
        if not sid and sp["orderKey"] and bi_n:
            e_low = bi_n.split()[1]
            if len(e_low) >= 5:
                cands = set()
                for tf in BENTHAM_FAMILY_ALIASES.get(sp["orderKey"], [sp["orderKey"]]):
                    fid = fam_by_low.get(tf)
                    if fid:
                        cands.update(sp_by_ep_in_fam.get((fid, e_low), []))
                if len(cands) == 1:
                    sid = next(iter(cands))
        if sid and sid not in sp_out:
            sp_out[sid] = {
                "name": sp["origName"],
                "sci": sp["sci"],
                "p": sp["p"],
                "d": txt[:2600],
            }

    elapsed = time.time() - t0
    stats = {
        "rawOrders": len(raw_orders),
        "rawGenera": len(raw_genera),
        "rawSpecies": len(raw_species),
        "matchedFamilies": len(fam_out),
        "matchedGenera": len(gen_out),
        "matchedSpecies": len(sp_out),
        "prefaceSections": len(preface_part["chapters"][0]["sections"]),
        "parseSeconds": round(elapsed, 2),
    }
    print(
        f"[hk_bentham1861_parser] Parsed Bentham (1861) in {elapsed:.2f}s: "
        f"{stats['matchedFamilies']}F / {stats['matchedGenera']}G / {stats['matchedSpecies']}S matched "
        f"(raw={stats['rawOrders']}O/{stats['rawGenera']}G/{stats['rawSpecies']}S), "
        f"Preface={stats['prefaceSections']} secs"
    )
    return {
        "source": "Flora Hongkongensis (George Bentham, Lovell Reeve, London, 1861)",
        "stats": stats,
        "families": fam_out,
        "genera": gen_out,
        "species": sp_out,
        "prefacePart": preface_part,
    }


if __name__ == "__main__":
    data_dir = ROOT_DIR / "app" / "data"
    fams = list(json.loads((data_dir / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((data_dir / "genera.json").read_text(encoding="utf-8")).values())
    sps = []
    for p in sorted((data_dir / "species_chunks").glob("sp_*.json")):
        sps.extend(json.loads(p.read_text(encoding="utf-8")).values())
    res = parse_bentham1861(fams, gens, sps)
    print("Preface secs:", [(s["id"], s["t"], s["wc"]) for s in res["prefacePart"]["chapters"][0]["sections"]])
    for sid, rec in list(res["species"].items())[:4]:
        print("Sample 1861:", sid, rec["name"], "p.", rec["p"], "->", rec["d"][:160])
