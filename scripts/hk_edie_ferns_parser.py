#!/usr/bin/env python3
"""
《Ferns of Hong Kong》(H. H. Edie, Hong Kong University Press, 1978, 324 pp.)
Pure-Python Lossless UTF-16BE Vector/Text-Layer Parser
===========================================================================
Reads `Reference/Ferns Of Hong Kong.pdf` strictly read-only (0 OCR, ~2s) and extracts:
  1. Fern Biology Introduction (8 sections: Definition, Life-cycle, Ecology,
     Classification, Nomenclature, Morphology, Evolution, Identifying Ferns & Using Keys)
     -> merged into `vault_botany.enc` (Botany Course bonus unit).
  2. Fern Pteridology Glossary (pp. 261–264, 2-column exact y-aligned terms)
     -> merged into `vault_en_dict.enc` (source tag `Edie1978`).
  3. Synonym Map from Checklist (pp. 24–44) to maximize cross-era matching.
  4. 26 Families/Groups + Genera + ~175 HK Fern Species structured accounts
     (Habit, Rhizome, Stipes, Lamina, Sori, Distribution, Field Notes, Keys)
     matched via canonical sci names + synonyms to existing HK Flora IDs
     -> packaged into `vault_hk_classics.enc["edie1978"]`.
"""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "Ferns Of Hong Kong.pdf"

_BT_RE = re.compile(rb"BT(.*?)ET", re.S)
_TOK_RE = re.compile(
    rb"([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+Tm"
    rb"|([\d.+-]+)\s+([\d.+-]+)\s+T[dD]"
    rb"|<([0-9A-Fa-f]+)>",
    re.S,
)

# Edie 1978 Group/Family -> modern/FOHK/KFBG family sci names
EDIE_GROUP_TO_FAMS: dict[str, list[str]] = {
    "ophioglossaceae": ["ophioglossaceae", "botrychiaceae", "helminthostachyaceae"],
    "marattiaceae": ["marattiaceae", "angiopteridaceae"],
    "osmundaceae": ["osmundaceae"],
    "schizaeaceae": ["schizaeaceae", "lygodiaceae"],
    "schizaeceae": ["schizaeaceae", "lygodiaceae"],
    "gleicheniaceae": ["gleicheniaceae"],
    "hymenophyllaceae": ["hymenophyllaceae"],
    "dicksoniaceae": ["dicksoniaceae", "cibotiaceae"],
    "cyatheaceae": ["cyatheaceae"],
    "plagiogyria": ["plagiogyriaceae"],
    "dennstaedtia": ["dennstaedtiaceae", "pteridiaceae", "hypolepidaceae", "monachosoraceae"],
    "lindsaea": ["lindsaeaceae"],
    "davallia": ["davalliaceae"],
    "polypodiaceae": ["polypodiaceae", "drynariaceae", "loxogrammaceae"],
    "grammitidaceae": ["grammitidaceae", "polypodiaceae"],
    "thelypteridaceae": ["thelypteridaceae"],
    "nephrolepis": ["nephrolepidaceae", "oleandraceae", "lomariopsidaceae"],
    "blechnum": ["blechnaceae"],
    "asplenium": ["aspleniaceae"],
    "lomariopsis": ["lomariopsidaceae", "elaphoglossaceae", "bolbitidaceae"],
    "tectaria": ["tectariaceae", "aspidiaceae", "dryopteridaceae"],
    "dryopteris": ["dryopteridaceae"],
    "athyrium": ["athyriaceae", "woodsiaceae"],
    "pteris": ["pteridaceae", "acrostichaceae", "sinopteridaceae", "hemionitidaceae", "parkeriaceae"],
    "adiantum": ["adiantaceae", "pteridaceae"],
    "vittaria": ["vittariaceae", "pteridaceae"],
    "hydropteridiales": ["marsileaceae", "salviniaceae", "azollaceae"],
}

# Known Edie 1978 genus/species historical synonyms -> modern HK/KFBG names
EDIE_SYNONYM_OVERRIDES: dict[str, str] = {
    "microsorium": "microsorum",
    "microsorium punctatum": "microsorum punctatum",
    "microsorium pteropus": "microsorum pteropus",
    "microsorium zippelii": "microsorum zippelii",
    "microsorium fortunei": "microsorum fortunei",
    "pseudodrynaria coronans": "aglaomorpha coronans",
    "crypsinus hastatus": "selliguea hastata",
    "gleichenia cantonensis": "diplopterygium cantonense",
    "gleichenia chinensis": "diplopterygium chinense",
    "gleichenia laevissima": "diplopterygium laevissimum",
    "gleichenia blotiana": "diplopterygium blotianum",
    "pteridium aquilinum": "pteridium revolutum",
    "sphenomeris chusana": "odontosoria chinensis",
    "humata repens": "davallia repens",
    "humata tyermannii": "davallia tyermannii",
    "nephrolepis auriculata": "nephrolepis cordifolia",
    "blechnum orientale": "blechnopsis orientalis",
    "diplazium lanceum": "diplazium subsinuatum",
    "ctenitis eatonii": "ctenitis eatoni",
    "tectaria zeilanica": "quercifilix zeylanica",
    "tectaria leuzeana": "pleocnemia winitii",
    "ceratopteris thalictroides": "ceratopteris thalictroides",
    "adaintum": "adiantum",
    "cyclosorus parasiticus": "christella parasitica",
    "christella parasitica": "cyclosorus parasiticus",
    "sphaerostephanos heterocarpus": "cyclosorus heterocarpus",
    "macrothelypteris torresiana": "macrothelypteris torresiana",
    "pronephrium simplex": "abacopteris simplex",
    "asplenium normale": "asplenium normale",
    "elaphoglossum yoshinagae": "elaphoglossum yoshinagae",
    "bolbitis subcordata": "bolbitis subcordata",
    "egenolfia appendiculata": "bolbitis appendiculata",
    "eupodium": "angiopteris",
    "angiopteris evecta": "angiopteris fokiensis",
    "cibotium barometz": "cibotium barometz",
    "cyathea podophylla": "alsophila podophylla",
    "cyathea spinulosa": "alsophila spinulosa",
    "cyathea hancockii": "gymnosphaera hancockii",
    "mecodium badium": "hymenophyllum badium",
    "crepidomanes bipunctatum": "crepidomanes bipunctatum",
    "gonocormus minutus": "crepidomanes minutum",
    "selenodesmium obscurum": "cephalomanes obscurum",
    "vandenboschia auriculata": "vandenboschia auriculata",
    "vandenboschia maxima": "vandenboschia maxima",
    "cheilanthes tenuifolia": "cheilanthes tenuifolia",
    "cheilanthes mysurensis": "cheilanthes chusana",
    "pityrogramma calomelanos": "pityrogramma calomelanos",
    "onychium japonicum": "onychium japonicum",
    "marsilea crenata": "marsilea quadrifolia",
    "lygodium circinnatum": "lygodium circinatum",
    "hymenophyllum polyanthos": "mecodium polyanthos",
    "hymenophyllum javanicum": "mecodium javanicum",
    "hymenophyllum barbatum": "hymenophyllum barbatum",
    "trichomanes obscurum": "selenodesmium obscurum",
    "trichomanes radicans": "vandenboschia maxima",
    "schizoloma orbiculatum": "lindsaea orbiculata",
    "microsorium fortuni": "microsorum fortunei",
    "christella subpubescens": "cyclosorus subpubescens",
    "nephrolepis cordifolia": "nephrolepis auriculata",
    "ophioglossum nudicaule": "ophioglossum parvifolium",
}


def _clean_line(s: str) -> str:
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\uf000-\uf8ff\ufffd]", "", s)
    s = s.replace("\u00a0", " ")
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _extract_page_lines(pdf: PurePdfReader, pobj: int) -> list[tuple[float, float, str]]:
    """Extract individual positioned (x, y, text) lines using UTF-16BE decoding + Tm/Td tracking."""
    st = pdf.get_page_contents(pobj) or b""
    if not st:
        return []
    raw_items: list[tuple[float, float, str]] = []
    for bm in _BT_RE.finditer(st):
        blk = bm.group(1)
        x, y = 0.0, 0.0
        cur_x, cur_y = 0.0, 0.0
        cur_buf: list[str] = []

        def flush_cur():
            if not cur_buf:
                return
            txt = _clean_line("".join(cur_buf))
            if txt:
                raw_items.append((cur_x, cur_y, txt))
            cur_buf.clear()

        for m in _TOK_RE.finditer(blk):
            if m.group(1) is not None:
                flush_cur()
                x = float(m.group(5))
                y = float(m.group(6))
                cur_x, cur_y = x, y
            elif m.group(7) is not None:
                dx = float(m.group(7))
                dy = float(m.group(8))
                if abs(dy) > 2.0:
                    flush_cur()
                    x += dx
                    y += dy
                    cur_x, cur_y = x, y
                else:
                    x += dx
                    y += dy
                    if dx > 25.0 and cur_buf:
                        # Wide horizontal jump on same line -> separate column token
                        flush_cur()
                        cur_x, cur_y = x, y
            elif m.group(9) is not None:
                h = m.group(9).decode()
                if len(h) % 4 == 0:
                    cur_buf.append(bytes.fromhex(h).decode("utf-16-be", "replace"))
        flush_cur()

    return raw_items


def _merge_line_items(items: list[tuple[float, float, str]], y_tol: float = 4.0) -> list[tuple[float, float, str]]:
    if not items:
        return []
    ordered = sorted(items, key=lambda t: (-round(t[1] / 2.0), t[0]))
    merged: list[tuple[float, float, str]] = []
    for x, y, txt in ordered:
        if merged and abs(merged[-1][1] - y) <= y_tol:
            px, py, ptxt = merged[-1]
            merged[-1] = (px, py, (ptxt + " " + txt).strip())
        else:
            merged.append((x, y, txt))
    return merged


def _join_prose(lines: list[str]) -> str:
    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if not buf:
            return
        joined = ""
        for ln in buf:
            if not joined:
                joined = ln
            elif joined.endswith("-") and not joined.endswith("--") and re.match(r"^[a-z]", ln):
                joined = joined[:-1] + ln
            else:
                joined += " " + ln
        joined = re.sub(r"\s{2,}", " ", joined).strip()
        if joined:
            paras.append(joined)
        buf.clear()

    for ln in lines:
        if ln == "__PARA__":
            flush()
        else:
            buf.append(ln)
    flush()
    return "\n\n".join(paras)


def _is_running_header(txt: str, y: float) -> bool:
    if y < 500:
        return False
    t = txt.strip()
    if re.match(r"^\d{1,3}\s+Ferns of Hong Kong", t, re.I):
        return True
    if re.match(r"^Ferns of Hong Kong\s*\d{0,3}$", t, re.I):
        return True
    if re.match(r"^[IVXLCDM]+\.\s+[A-Za-z ]+\s+\d{1,3}$", t):
        return True
    if re.match(r"^(Definition|Life-cycle|Ecology|Classification|Nomenclature|Morphology|Evolution|Checklist|Glossary)\s*\d*$", t, re.I):
        return True
    if re.match(r"^\d{1,3}$", t):
        return True
    return False


def _is_fig_caption(txt: str) -> bool:
    return bool(re.match(r"^Fi[cg]\.\s*\d+\.", txt, re.I))


def _parse_introduction(pdf: PurePdfReader, pages: list[int]) -> dict[str, Any]:
    """Extract the 8 Introduction & Identifying Ferns sections for Botany Course."""
    # Scan PDF pp. 25–47 (Introduction) + pp. 69–72 (A note on identifying ferns)
    intro_headings = [
        ("edie_intro_def", "Definition of a Fern", 25, 28),
        ("edie_intro_life", "Life-cycle of a Typical Fern", 28, 30),
        ("edie_intro_eco", "Ecology of Hong Kong Ferns", 30, 33),
        ("edie_intro_class", "Classification of Ferns", 34, 36),
        ("edie_intro_nom", "Nomenclature & Scientific Names", 36, 37),
        ("edie_intro_morph", "Fern Morphology & Terminology", 37, 45),
        ("edie_intro_evol", "Evolution of Ferns", 45, 47),
    ]
    # Also locate "A note on identifying ferns" (around pp. 69–76)
    id_start, id_end = 0, 0
    for pno in range(66, 85):
        items = _merge_line_items(_extract_page_lines(pdf, pages[pno - 1]))
        joined_top = " ".join(t[2] for t in items[:5])
        if re.search(r"identifying\s+ferns", joined_top, re.I) and not id_start:
            id_start = pno
        if id_start and re.search(r"general\s+key", joined_top, re.I):
            id_end = pno - 1
            break
    if id_start:
        intro_headings.append(("edie_intro_keys", "Identifying Ferns & Using the Keys", id_start, max(id_start, id_end or id_start + 1)))

    sections = []
    for sid, title, p_start, p_end in intro_headings:
        raw_lines: list[str] = []
        for pno in range(p_start, min(p_end, len(pages)) + 1):
            merged = _merge_line_items(_extract_page_lines(pdf, pages[pno - 1]))
            prev_y = None
            for x, y, txt in merged:
                if _is_running_header(txt, y):
                    continue
                if _is_fig_caption(txt) or len(txt) <= 3:
                    continue
                # Skip diagram label fragments
                if re.fullmatch(r"[\W\dA-H()]+", txt) and len(txt) < 18:
                    continue
                if prev_y is not None and (prev_y - y) > 19.0:
                    raw_lines.append("__PARA__")
                raw_lines.append(txt)
                prev_y = y
            raw_lines.append("__PARA__")
        prose = _join_prose(raw_lines)
        wc = len(prose.split())
        if wc >= 40:
            book_p = p_start - 24 if p_start <= 68 else p_start - 24
            sections.append({
                "id": sid,
                "t": title,
                "p": book_p,
                "wc": wc,
                "min": max(1, round(wc / 180)),
                "d": prose,
            })

    return {
        "id": "part_edie_ferns",
        "t": "FERNS OF HONG KONG · Introduction (H. H. Edie, 1978)",
        "src": "Ferns of Hong Kong (H. H. Edie, Hong Kong University Press, 1978)",
        "chapters": [
            {
                "id": "ch_edie_intro",
                "num": 0,
                "t": "Fern Biology, Ecology & Field Identification (Hong Kong)",
                "p": 1,
                "sections": sections,
            }
        ],
    }


def _parse_glossary(pdf: PurePdfReader, pages: list[int]) -> list[dict[str, str]]:
    """Extract the 2-column Fern Glossary (PDF pp. 293–296) cleanly by x-column & y-alignment."""
    entries: list[dict[str, str]] = []
    for pno in range(293, min(297, len(pages)) + 1):
        items = _extract_page_lines(pdf, pages[pno - 1])
        # Separate left-column headwords (x < 75) and right-column definitions (x >= 75)
        left_terms: list[tuple[float, str]] = []
        right_defs: list[tuple[float, str]] = []
        for x, y, txt in items:
            if y > 495 or txt.upper() == "GLOSSARY" or re.fullmatch(r"\d{3}", txt) or "Ferns of Hong Kong" in txt:
                continue
            if x < 75.0:
                # Occasionally two single words got joined on same line or one term per y
                left_terms.append((y, txt))
            else:
                right_defs.append((y, txt))

        left_terms.sort(key=lambda t: -t[0])
        right_defs.sort(key=lambda t: -t[0])

        # Pair each left term y_i with all right_def lines sitting between y_i+4 and y_{i+1}+4
        for i, (ty, raw_term) in enumerate(left_terms):
            next_ty = left_terms[i + 1][0] if i + 1 < len(left_terms) else -999.0
            # Handle occasional merged terms like "Acroscopic Abortive" only if exact word count matches?
            # Wait: check if raw_term has multiple Capitalized words -> split only if NOT a valid 2-word phrase
            matched_defs = [d for dy, d in right_defs if (next_ty + 4.0) < dy <= (ty + 5.0)]
            if not matched_defs:
                continue
            def_text = _join_prose(matched_defs)
            # Clean hyphenation
            def_text = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", r"\1\2", def_text)
            term_clean = raw_term.strip(" .,:;")
            if re.fullmatch(r"[A-Z][a-z\-]{2,28}(?:\s+[a-z][a-z\-]{1,20})?", term_clean) and len(def_text) >= 4:
                entries.append({"t": term_clean, "d": def_text})

    # Deduplicate keeping longest definition
    by_k: dict[str, dict[str, str]] = {}
    for e in entries:
        k = e["t"].lower()
        if k not in by_k or len(e["d"]) > len(by_k[k]["d"]):
            by_k[k] = e
    return sorted(by_k.values(), key=lambda x: x["t"].lower())


def _parse_checklist_synonyms(pdf: PurePdfReader, pages: list[int]) -> dict[str, list[str]]:
    """Extract accepted_name -> [synonyms] from Edie's Checklist (PDF pp. 48–68)."""
    syn_map: dict[str, list[str]] = defaultdict(list)
    binom_re = re.compile(r"\b([A-Z][a-z]{2,22})\s+([a-z][a-z\-]{2,22})\b")
    for pno in range(48, min(69, len(pages)) + 1):
        merged = _merge_line_items(_extract_page_lines(pdf, pages[pno - 1]))
        lines = [t[2] for t in merged if not _is_running_header(t[2], t[1])]
        joined = _join_prose(lines)
        for seg in re.split(r"\n+", joined):
            if "—" not in seg:
                continue
            parts = seg.split("—")
            m0 = binom_re.search(parts[0])
            if not m0:
                continue
            acc = f"{m0.group(1)} {m0.group(2)}".lower()
            for sp in parts[1:]:
                ms = binom_re.search(sp)
                if ms:
                    s_bi = f"{ms.group(1)} {ms.group(2)}".lower()
                    if s_bi != acc and s_bi not in syn_map[acc]:
                        syn_map[acc].append(s_bi)
    return dict(syn_map)


def _split_species_fields(raw_lines: list[str]) -> dict[str, str]:
    """Parse Edie's structured species paragraphs: Rhizome, Stipes, Lamina, Fronds, Sori, Distribution, Field Notes."""
    prose = _join_prose(raw_lines)
    # Remove embedded figure captions cleanly
    prose = re.sub(r"(?:^|\n\n)Fi[cg]\.\s*\d+\.[^\n]+", "", prose)
    prose = re.sub(r"\n{3,}", "\n\n", prose).strip()

    fields: dict[str, list[str]] = defaultdict(list)
    cur_key = "notes"
    label_re = re.compile(
        r"^(Habit|Rhizome|Stipes?|Fronds?|Lamina|Pinnae|Sori|Spike|Sporocarps?|Distribution|Venation)\s*[:;]\s*(.*)$",
        re.I,
    )
    key_norm = {
        "habit": "habit",
        "rhizome": "rhizome",
        "stipe": "stipes",
        "stipes": "stipes",
        "frond": "lamina",
        "fronds": "lamina",
        "lamina": "lamina",
        "pinnae": "lamina",
        "venation": "lamina",
        "sori": "sori",
        "spike": "sori",
        "sporocarp": "sori",
        "sporocarps": "sori",
        "distribution": "dist",
    }

    for para in prose.split("\n\n"):
        p = para.strip()
        if not p:
            continue
        # Check if multiple inline labels appear inside a single paragraph (e.g. "Rhizome: ... Stipes: ... Lamina: ...")
        segments = re.split(
            r"(?=(?:^|\s)(?:Habit|Rhizome|Stipes?|Fronds?|Lamina|Sori|Spike|Sporocarps?|Distribution)\s*[:;]\s)",
            p,
        )
        if len(segments) > 1:
            for seg in segments:
                seg = seg.strip()
                if not seg:
                    continue
                ml = label_re.match(seg)
                if ml:
                    k = key_norm.get(ml.group(1).lower(), "notes")
                    cur_key = k
                    val = ml.group(2).strip()
                    if val:
                        fields[k].append(val)
                else:
                    fields[cur_key].append(seg)
        else:
            ml = label_re.match(p)
            if ml:
                k = key_norm.get(ml.group(1).lower(), "notes")
                cur_key = k
                val = ml.group(2).strip()
                if val:
                    fields[k].append(val)
            else:
                # Paragraphs after Distribution are Edie's signature Field Recognition Notes!
                if cur_key == "dist":
                    cur_key = "notes"
                fields[cur_key].append(p)

    out: dict[str, str] = {}
    for k in ("habit", "rhizome", "stipes", "lamina", "sori", "dist", "notes"):
        if fields.get(k):
            out[k] = "\n\n".join(fields[k]).strip()
    return out


def _norm_bi(sci: str) -> str:
    s = (sci or "").lower().replace("-", "").replace("ii", "i")
    parts = re.findall(r"[a-z]+", s)
    return f"{parts[0]} {parts[1]}" if len(parts) >= 2 else ""


def _norm_bi_loose(sci: str) -> str:
    """Collapse double letters to handle minor spelling variants (vachelii/vachellii, circinnatum/circinatum)."""
    b = _norm_bi(sci)
    return re.sub(r"([a-z])\1+", r"\1", b) if b else ""


def parse_edie_ferns(
    families: list[dict[str, Any]],
    genera: list[dict[str, Any]],
    species: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    # Build HK target lookup tables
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
    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        sid = s["id"]
        sc = s.get("sciShort") or s.get("sci") or ""
        bi = _norm_bi(sc)
        if bi:
            sp_by_bi.setdefault(bi, sid)
            sp_by_bi_loose.setdefault(_norm_bi_loose(sc), sid)
    for s in species:
        if not s.get("isHK", s.get("hk", 1)):
            continue
        sid = s["id"]
        for syn in (s.get("synonyms") or s.get("syns") or []):
            bi = _norm_bi(str(syn))
            if bi:
                sp_by_bi.setdefault(bi, sid)
                sp_by_bi_loose.setdefault(_norm_bi_loose(str(syn)), sid)

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        intro_part = _parse_introduction(pdf, pages)
        glossary = _parse_glossary(pdf, pages)
        checklist_syns = _parse_checklist_synonyms(pdf, pages)

        # Build valid fern genus whitelist (HK genera + Edie overrides + checklist genera)
        known_genera: set[str] = set(gen_by_low.keys())
        for k, v in EDIE_SYNONYM_OVERRIDES.items():
            known_genera.add(k.split()[0].lower())
            known_genera.add(v.split()[0].lower())
        for acc, syns in checklist_syns.items():
            known_genera.add(acc.split()[0].lower())
            for syn in syns:
                known_genera.add(syn.split()[0].lower())
        for extra_g in (
            "ophioglossum", "botrychium", "helminthostachys", "angiopteris", "osmunda",
            "lygodium", "schizaea", "gleichenia", "dicranopteris", "hymenophyllum",
            "mecodium", "meringos", "vandenboschia", "crepidomanes", "gonocormus",
            "selenodesmium", "microgonium", "trichomanes", "cibotium", "cyathea",
            "alsophila", "gymnosphaera", "plagiogyria", "dennstaedtia", "microlepia",
            "hypolepis", "pteridium", "hstiopteris", "histiopteris", "lindsaea",
            "sphenomeris", "odontosoria", "davallia", "humata", "leucostegia",
            "polypodium", "microsorium", "microsorum", "colysis", "lepisorus",
            "neocheiropteris", "pyrrosia", "drynaria", "pseudodrynaria", "aglaomorpha",
            "crypsinus", "phymatodes", "phymatosorus", "lemaphyllum", "lemmaphyllum",
            "loxogramme", "grammitis", "prosaptia", "ctenopteris", "thelypteris",
            "cyclosorus", "christella", "sphaerostephanos", "macrothelypteris",
            "pseudocyclosorus", "pronephrium", "abacopteris", "ampelopteris",
            "dictyocline", "stegnograrnma", "stegnogramma", "nephrolepis", "oleandra",
            "blechnum", "blechnopsis", "woodwardia", "brainea", "asplenium",
            "lomariopsis", "bolbitis", "egenolfia", "elaphoglossum", "tectaria",
            "ctenitis", "heterogonium", "quercifilix", "pleocnemia", "dryopteris",
            "polystichum", "arachniodes", "cyrtomium", "rumohra", "athyrium",
            "diplazium", "allantodia", "lunathyrium", "deparias", "pteris",
            "acrostichum", "ceratopteris", "cheilanthes", "aleuritopteris", "onychium",
            "pityrogramma", "pellaea", "doryopteris", "hemionitis", "conniogramme",
            "coniogramme", "adiantum", "vittaria", "antrophyum", "marsilea",
            "salvinia", "azolla",
        ):
            known_genera.add(extra_g)

        # Parse Body: PDF pp. 85–292 (Book pp. 53–260) -> Groups/Families, Genera, Keys & Species!
        raw_groups: list[dict[str, Any]] = []
        raw_genera: list[dict[str, Any]] = []
        raw_species: list[dict[str, Any]] = []

        # Heading regexes
        group_re = re.compile(r"^(?:[oS\W\d]{0,4})?([IVX]{1,5}|Il)\.\s+([A-Z][A-Za-z]+(?:\s+Group)?)\s*$")
        genus_re = re.compile(r"^(?:\d{1,2}\.\s+)?([A-Z]{4,24})(?:\s+[A-Z][A-Za-z.&'\- ]{0,40})?$")
        sp_num_re = re.compile(r"^(\d{1,2})\.\s+([A-Z][a-z]{2,22}\s+[a-z][a-z\-]{2,22})(?:\s+(.*))?$")
        sp_single_re = re.compile(r"^([A-Z][a-z]{2,22}\s+[a-z][a-z\-]{2,22})\s+(?:\([A-Z]|[A-Z]\.|L\.|Sw\.|Hook|Ching|Blume|Presl|Wall|Christ|Copel|Sm\.|Mett|Diels|Desv|Kuhn|Fée|Fee|R\.\s*Br|Forst|Thunb|Kaulf|Bedd|Don|Baker|C\.\s*Chr|Nakai|Tagawa|Holtt|Hance|Benth|Sledge|Tard|Alston|Morton)")
        key_start_re = re.compile(r"^Key\s+to\s+the\s+(genera|species)", re.I)

        cur_group: dict[str, Any] | None = None
        cur_gen: dict[str, Any] | None = None
        cur_sp: dict[str, Any] | None = None
        mode = "group"  # 'group' | 'group_key' | 'genus' | 'genus_key' | 'species'

        for pno in range(85, min(293, len(pages)) + 1):
            book_p = pno - 32
            merged = _merge_line_items(_extract_page_lines(pdf, pages[pno - 1]))
            prev_y = None
            for x, y, txt in merged:
                if _is_running_header(txt, y):
                    continue
                if _is_fig_caption(txt):
                    continue
                t = txt.strip()
                if not t or re.fullmatch(r"\d{1,3}", t):
                    continue

                # 1. New Family / Group heading (Roman numeral I. .. XXVI.)
                mg = group_re.match(t)
                if mg and y > 260:
                    gname = mg.group(2).strip()
                    gkey = gname.lower().replace(" group", "").strip()
                    if gkey in EDIE_GROUP_TO_FAMS:
                        cur_sp = None
                        cur_gen = None
                        cur_group = {
                            "roman": "II" if mg.group(1) == "Il" else mg.group(1),
                            "name": gname,
                            "key": gkey,
                            "p": book_p,
                            "lines": [],
                            "keyLines": [],
                        }
                        raw_groups.append(cur_group)
                        mode = "group"
                        prev_y = y
                        continue

                # 2. Key to genera / Key to species
                mk = key_start_re.match(t)
                if mk:
                    if mk.group(1).lower() == "genera" and cur_group is not None:
                        mode = "group_key"
                        cur_group["keyLines"].append(t)
                    elif cur_gen is not None:
                        mode = "genus_key"
                        cur_gen["keyLines"].append(t)
                    prev_y = y
                    continue

                # 3. Numbered Species heading (`1. Gleichenia cantonensis Ching`) — strictly require known fern genus!
                ms = sp_num_re.match(t)
                if ms and not t.endswith("...") and not re.search(r"\.\s*\d+\.$", t) and ":" not in ms.group(2):
                    bi = ms.group(2).strip()
                    w1 = bi.split()[0].lower()
                    if w1 in known_genera:
                        full_h = re.sub(r"\(Plate\s+[IVX]+\)", "", t).strip()
                        full_h = re.sub(r"^\d{1,2}\.\s+", "", full_h).strip()
                        cur_sp = {
                            "sci": bi,
                            "sciFull": full_h,
                            "groupKey": cur_group["key"] if cur_group else "",
                            "genSci": cur_gen["sci"] if cur_gen else bi.split()[0],
                            "p": book_p,
                            "lines": [],
                        }
                        raw_species.append(cur_sp)
                        mode = "species"
                        prev_y = y
                        continue

                # 4. Unnumbered single-species heading (`Marsilea crenata Presl`, `Ophioglossum reticulatum L.`)
                ms1 = sp_single_re.match(t)
                if ms1 and len(t) <= 85 and ":" not in t and not t.endswith("."):
                    bi = ms1.group(1).strip()
                    w1 = bi.split()[0].lower()
                    if w1 in known_genera:
                        full_h = re.sub(r"\(Plate\s+[IVX]+\)", "", t).strip()
                        cur_sp = {
                            "sci": bi,
                            "sciFull": full_h,
                            "groupKey": cur_group["key"] if cur_group else "",
                            "genSci": cur_gen["sci"] if cur_gen else bi.split()[0],
                            "p": book_p,
                            "lines": [],
                        }
                        raw_species.append(cur_sp)
                        mode = "species"
                        prev_y = y
                        continue

                # 5. Genus ALL-CAPS heading (`2. DICRANOPTERIS BERNHARDI`, `LYGODIUM SWARTZ`, `OPHIOGLOSSUM L.`)
                mgn = genus_re.match(t)
                if mgn and len(t) <= 75 and not t.startswith("KEY "):
                    gword_low = mgn.group(1).lower()
                    if gword_low in known_genera:
                        cur_sp = None
                        cur_gen = {
                            "sci": gword_low.capitalize(),
                            "heading": t,
                            "groupKey": cur_group["key"] if cur_group else "",
                            "p": book_p,
                            "lines": [],
                            "keyLines": [],
                        }
                        raw_genera.append(cur_gen)
                        mode = "genus"
                        prev_y = y
                        continue

                # Append text to active target
                gap = (prev_y - y) if prev_y is not None else 0.0
                if mode == "species" and cur_sp is not None:
                    if gap > 18.0:
                        cur_sp["lines"].append("__PARA__")
                    cur_sp["lines"].append(t)
                elif mode == "genus_key" and cur_gen is not None:
                    cur_gen["keyLines"].append(t)
                elif mode == "genus" and cur_gen is not None:
                    if gap > 18.0:
                        cur_gen["lines"].append("__PARA__")
                    cur_gen["lines"].append(t)
                elif mode == "group_key" and cur_group is not None:
                    cur_group["keyLines"].append(t)
                elif mode == "group" and cur_group is not None:
                    if gap > 18.0:
                        cur_group["lines"].append("__PARA__")
                    cur_group["lines"].append(t)
                prev_y = y

    # Map matched Families, Genera, Species -> existing HK Flora IDs!
    fam_out: dict[str, dict[str, Any]] = {}
    for g in raw_groups:
        desc = _join_prose(g["lines"])
        key_txt = "\n".join(g["keyLines"]).strip()
        if not desc and not key_txt:
            continue
        rec = {
            "name": f"{g['roman']}. {g['name']}",
            "p": g["p"],
            "d": desc,
            "k": key_txt,
        }
        for tgt_fam in EDIE_GROUP_TO_FAMS.get(g["key"], [g["key"]]):
            fid = fam_by_low.get(tgt_fam)
            if fid and fid not in fam_out:
                fam_out[fid] = rec

    gen_out: dict[str, dict[str, Any]] = {}
    for g in raw_genera:
        desc = _join_prose(g["lines"])
        key_txt = "\n".join(g["keyLines"]).strip()
        if not desc and not key_txt:
            continue
        glow = g["sci"].lower()
        gid = gen_by_low.get(glow) or gen_by_low.get(EDIE_SYNONYM_OVERRIDES.get(glow, ""))
        if gid and gid not in gen_out:
            gen_out[gid] = {
                "name": g["sci"],
                "p": g["p"],
                "d": desc,
                "k": key_txt,
            }

    sp_out: dict[str, dict[str, Any]] = {}
    unmatched_sps: list[str] = []
    for sp in raw_species:
        fields = _split_species_fields(sp["lines"])
        if not fields:
            continue
        bi_norm = _norm_bi(sp["sci"])
        bi_low = sp["sci"].lower()
        sid = sp_by_bi.get(bi_norm) or sp_by_bi_loose.get(_norm_bi_loose(sp["sci"]))
        if not sid and bi_low in EDIE_SYNONYM_OVERRIDES:
            ov = EDIE_SYNONYM_OVERRIDES[bi_low]
            sid = sp_by_bi.get(_norm_bi(ov)) or sp_by_bi_loose.get(_norm_bi_loose(ov))
        if not sid:
            # Try Edie's own checklist synonyms
            for syn in checklist_syns.get(bi_low, []):
                sid = sp_by_bi.get(_norm_bi(syn)) or sp_by_bi_loose.get(_norm_bi_loose(syn))
                if sid:
                    break
        if not sid:
            # Try genus override + epithet
            g_part, e_part = (bi_low.split() + ["", ""])[:2]
            if g_part in EDIE_SYNONYM_OVERRIDES:
                cand = f"{EDIE_SYNONYM_OVERRIDES[g_part]} {e_part}"
                sid = sp_by_bi.get(_norm_bi(cand)) or sp_by_bi_loose.get(_norm_bi_loose(cand))
        if sid:
            if sid not in sp_out:
                sp_out[sid] = {
                    "name": sp["sciFull"],
                    "sci": sp["sci"],
                    "p": sp["p"],
                    **fields,
                }
        else:
            unmatched_sps.append(sp["sci"])

    elapsed = time.time() - t0
    stats = {
        "rawGroups": len(raw_groups),
        "rawGenera": len(raw_genera),
        "rawSpecies": len(raw_species),
        "matchedFamilies": len(fam_out),
        "matchedGenera": len(gen_out),
        "matchedSpecies": len(sp_out),
        "unmatchedSpecies": len(unmatched_sps),
        "introSections": len(intro_part["chapters"][0]["sections"]),
        "glossaryTerms": len(glossary),
        "parseSeconds": round(elapsed, 2),
    }
    print(
        f"[hk_edie_ferns_parser] Parsed Edie (1978) in {elapsed:.2f}s: "
        f"{stats['matchedFamilies']}F / {stats['matchedGenera']}G / {stats['matchedSpecies']}S matched "
        f"(raw={stats['rawSpecies']} sps, unmatched={stats['unmatchedSpecies']}), "
        f"Intro={stats['introSections']} secs, Glossary={stats['glossaryTerms']} terms"
    )
    return {
        "source": "Ferns of Hong Kong (H. H. Edie, Hong Kong University Press, 1978)",
        "stats": stats,
        "families": fam_out,
        "genera": gen_out,
        "species": sp_out,
        "introPart": intro_part,
        "glossary": glossary,
        "unmatchedSample": unmatched_sps[:20],
    }


if __name__ == "__main__":
    data_dir = ROOT_DIR / "app" / "data"
    fams = list(json.loads((data_dir / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((data_dir / "genera.json").read_text(encoding="utf-8")).values())
    sps = []
    for p in sorted((data_dir / "species_chunks").glob("sp_*.json")):
        sps.extend(json.loads(p.read_text(encoding="utf-8")).values())
    res = parse_edie_ferns(fams, gens, sps)
    print("Intro sections:", [(s["id"], s["t"], s["wc"]) for s in res["introPart"]["chapters"][0]["sections"]])
    print("Glossary sample:", res["glossary"][:6])
    print("Unmatched sample:", res["unmatchedSample"][:12])
    # Spot check Adiantum flabellulatum
    for sid, rec in res["species"].items():
        if "flabellulatum" in rec["sci"].lower():
            print("Spot-check Adiantum flabellulatum:", json.dumps(rec, ensure_ascii=False)[:500])
            break
