#!/usr/bin/env python3
"""
《Flora of Kwangtung and Hongkong (China)》(S. T. Dunn & W. J. Tutcher, 1912)
Royal Botanic Gardens, Kew — Bulletin of Miscellaneous Information, Add. Series X (386 pp.)
Pure-Python Embedded Text Layer Extractor, OCR Normalizer & Fuzzy Taxon Linker
===========================================================================================
Reads `Reference/Flora of Kwangtung and Hongkong.pdf` strictly read-only (~3s), clusters
positioned `BT...ET` word tokens into left-to-right visual lines, cleans early OCR quirks,
and matches 1912 families, genera, keys, and species (with 1912 HK localities & flowering
color/month) to existing HK Flora IDs via exact + fuzzy + historical synonym resolution
— NEVER adding non-HK Guangdong-only species!
"""
from __future__ import annotations

import difflib
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader
from hk_bentham1861_parser import (
    BENTHAM_FAMILY_ALIASES,
    clean_taxon_ocr_word,
    extract_bt_lines,
    fuzzy_resolve_name,
    join_hist_lines,
    norm_bi,
    norm_bi_loose,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
PDF_NAME = "Flora of Kwangtung and Hongkong.pdf"

BODY_RANGE = (35, 369)

KWANGTUNG_EXTRA_FAMILY_ALIASES: dict[str, list[str]] = {
    **BENTHAM_FAMILY_ALIASES,
    "tamarixaceae": ["tamaricaceae"],
    "tamaricaceae": ["tamaricaceae"],
    "hypericaceae": ["hypericaceae", "clusiaceae"],
    "theaceae": ["theaceae", "pentaphylacaceae"],
    "dipterocarpaceae": ["dipterocarpaceae"],
    "elaeocarpaceae": ["elaeocarpaceae"],
    "geraniaceae": ["geraniaceae", "oxalidaceae", "balsaminaceae"],
    "oxalidaceae": ["oxalidaceae"],
    "balsaminaceae": ["balsaminaceae"],
    "simarubaceae": ["simaroubaceae"],
    "ochnaceae": ["ochnaceae"],
    "chailletiaceae": ["dichapetalaceae"],
    "olacaceae": ["olacaceae", "icacinaceae", "opiliaceae"],
    "icacinaceae": ["icacinaceae"],
    "staphyleaceae": ["staphyleaceae"],
    "sabiaceae": ["sabiaceae"],
    "moringaceae": ["moringaceae"],
    "papilionaceae": ["fabaceae", "papilionaceae"],
    "caesalpiniaceae": ["fabaceae", "caesalpiniaceae"],
    "mimosaceae": ["fabaceae", "mimosaceae"],
    "haloragidaceae": ["haloragaceae"],
    "alangiaceae": ["alangiaceae", "cornaceae"],
    "nyssaceae": ["nyssaceae", "cornaceae"],
    "valerianaceae": ["caprifoliaceae", "valerianaceae"],
    "dipsacaceae": ["caprifoliaceae", "dipsacaceae"],
    "goodeniaceae": ["goodeniaceae"],
    "symplocaceae": ["symplocaceae"],
    "gesneriaceae": ["gesneriaceae"],
    "pedaliaceae": ["pedaliaceae"],
    "phrymaceae": ["phrymaceae"],
    "amaranthaceae": ["amaranthaceae"],
    "phytolaccaceae": ["phytolaccaceae"],
    "basellaceae": ["basellaceae"],
    "saururaceae": ["saururaceae"],
    "myristicaceae": ["myristicaceae"],
    "hernandiaceae": ["hernandiaceae"],
    "thymelaeaceae": ["thymelaeaceae"],
    "elaeagnaceae": ["elaeagnaceae"],
    "podostemaceae": ["podostemaceae"],
    "buxaceae": ["buxaceae"],
    "moraceae": ["moraceae"],
    "ulmaceae": ["ulmaceae"],
    "juglandaceae": ["juglandaceae"],
    "myricaceae": ["myricaceae"],
    "casuarinaceae": ["casuarinaceae"],
    "cupuliferae": ["fagaceae", "betulaceae"],
    "fagaceae": ["fagaceae"],
    "salicaceae": ["salicaceae"],
    "ceratophyllaceae": ["ceratophyllaceae"],
    "gnetaceae": ["gnetaceae"],
    "taxaceae": ["taxaceae", "podocarpaceae", "cephalotaxaceae"],
    "pinaceae": ["pinaceae", "cupressaceae"],
    "hydrocharitaceae": ["hydrocharitaceae"],
    "orchidaceae": ["orchidaceae"],
    "zingiberaceae": ["zingiberaceae"],
    "musaceae": ["musaceae"],
    "cannaceae": ["cannaceae"],
    "marantaceae": ["marantaceae"],
    "haemodoraceae": ["haemodoraceae"],
    "iridaceae": ["iridaceae"],
    "amaryllidaceae": ["amaryllidaceae", "hypoxidaceae"],
    "taccaceae": ["taccaceae", "dioscoreaceae"],
    "dioscoreaceae": ["dioscoreaceae"],
    "roxburghiaceae": ["stemonaceae"],
    "stemonaceae": ["stemonaceae"],
    "commelinaceae": ["commelinaceae"],
    "flagellariaceae": ["flagellariaceae"],
    "typhaceae": ["typhaceae"],
    "araceae": ["araceae"],
    "alismataceae": ["alismataceae"],
    "naiadaceae": ["potamogetonaceae", "najadaceae", "hydrocharitaceae"],
    "triuridaceae": ["triuridaceae"],
    "eriocaulaceae": ["eriocaulaceae"],
    "polypodiaceae": ["polypodiaceae", "pteridaceae", "dryopteridaceae", "aspleniaceae", "thelypteridaceae", "tectariaceae", "athyriaceae", "blechnaceae", "davalliaceae", "lindsaeaceae", "dennstaedtiaceae", "adiantaceae", "vittariaceae"],
    "gleicheniaceae": ["gleicheniaceae"],
    "schizaeaceae": ["schizaeaceae", "lygodiaceae"],
    "osmundaceae": ["osmundaceae"],
    "marattiaceae": ["marattiaceae"],
    "ophioglossaceae": ["ophioglossaceae"],
    "hymenophyllaceae": ["hymenophyllaceae"],
    "cyatheaceae": ["cyatheaceae"],
    "dicksoniaceae": ["dicksoniaceae", "cibotiaceae"],
    "marsileaceae": ["marsileaceae"],
    "salviniaceae": ["salviniaceae", "azollaceae"],
    "equisetaceae": ["equisetaceae"],
    "selaginellaceae": ["selaginellaceae"],
    "psilotaceae": ["psilotaceae"],
}

_HK_LOC_RE = re.compile(
    r"\b(hongkong|hong\s+kong|kowloon|new\s+territor|lantao|lantau|lamma|"
    r"victoria\s+peak|mt\.?\s*victoria|mt\.?\s*parker|mt\.?\s*gough|mt\.?\s*davis|"
    r"mt\.?\s*kellet|mt\.?\s*nicholson|happy\s+valley|pokfulam|aberdeen|stanley|"
    r"shaukiwan|shaukeiwan|repulse\s+bay|deep\s+water|taitam|tai\s+tam|taipo|tai\s+po|"
    r"taimoshan|tai\s+mo\s+shan|shatin|sha\s+tin|saikung|sai\s+kung|fanling|castle\s+peak|"
    r"ma\s+on\s+shan|putoy|po\s+toi|stonecutters|green\s+island|little\s+hongkong|"
    r"wongneichong|bowen\s+road|lugard|peak\s+road|botanic\s+gardens|mirs\s+bay|tolo)\b",
    re.I,
)


def parse_kwangtung1912(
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

    fam_vocab = set(KWANGTUNG_EXTRA_FAMILY_ALIASES.keys()) | set(fam_by_low.keys())
    genus_vocab = set(gen_by_low.keys()) | set(sp_by_gen_eps.keys())

    # Patterns tolerant of Dunn & Tutcher 1912 early OCR (`1.— PORTCJLAGA.`, `S3.— SIPHONOSTEGIA.`, `HYPEEICACEAB.`)
    fam_line_re = re.compile(r"^([A-Z][A-Z0-9]{4,24})[.,]?$")
    genus_re = re.compile(r"^([0-9A-Za-z]{1,3})[.,]?\s*[—–\-_=]+\s*([A-Z][A-Za-z0-9]{2,24})[.,]?$")
    key_gen_re = re.compile(r"^Key\s+to\s+genera", re.I)
    key_sp_re = re.compile(r"^Key\s+to\s+species", re.I)
    sp_abbr_re = re.compile(r"^(?:([0-9Il]{1,3})[.,]\s+)?([A-Z0])[.,]\s+([A-Za-z][A-Za-z0-9\-]{2,24})[.,;]?\s*(.*)$")
    sp_full_re = re.compile(r"^(?:([0-9Il]{1,3})[.,]\s+)?([A-Z][a-z]{2,22})\s+([A-Za-z][A-Za-z0-9\-]{2,24})[.,;]?\s*(.*)$")

    raw_fams: list[dict[str, Any]] = []
    raw_gens: list[dict[str, Any]] = []
    raw_sps: list[dict[str, Any]] = []

    cur_fam: dict[str, Any] | None = None
    cur_gen: dict[str, Any] | None = None
    cur_sp: dict[str, Any] | None = None
    mode = "fam"

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        for pno in range(BODY_RANGE[0], min(BODY_RANGE[1], len(pages)) + 1):
            book_p = pno - 10
            lines = extract_bt_lines(pdf, pages[pno - 1], y_tol=18.0)

            for idx, (x, y, txt) in enumerate(lines):
                if idx <= 1 and y > 2480 and re.fullmatch(r"[\d.\s]+", txt):
                    continue
                if idx <= 2 and re.match(r"^INDEX\b", txt) and pno > 365:
                    break

                # 1. Family ALL-CAPS heading (`PORTULACACEAE.`, `HYPEEICACEAB.`, `SCROPHULARIACEAE.`)
                mfam = fam_line_re.match(txt)
                if mfam and x > 380:
                    fk = fuzzy_resolve_name(mfam.group(1), fam_vocab, cutoff=0.72)
                    if fk:
                        cur_fam = {
                            "name": fk.capitalize(),
                            "key": fk,
                            "p": book_p,
                            "lines": [],
                            "keyLines": [],
                        }
                        raw_fams.append(cur_fam)
                        cur_gen = None
                        cur_sp = None
                        mode = "fam"
                        continue

                # 2. Key to genera / Key to species
                if key_gen_re.match(txt) and cur_fam is not None:
                    mode = "fam_key"
                    cur_fam["keyLines"].append(txt)
                    continue
                if key_sp_re.match(txt) and cur_gen is not None:
                    mode = "gen_key"
                    cur_gen["keyLines"].append(txt)
                    continue

                # 3. Genus heading (`1.— PORTCJLAGA.`, `83.— SIPHONOSTEGIA.`)
                mgen = genus_re.match(txt)
                if mgen:
                    g_clean = fuzzy_resolve_name(mgen.group(2), genus_vocab, cutoff=0.74) or clean_taxon_ocr_word(mgen.group(2))
                    if g_clean and len(g_clean) >= 3:
                        cur_gen = {
                            "sci": g_clean.capitalize(),
                            "num": mgen.group(1),
                            "famKey": cur_fam["key"] if cur_fam else "",
                            "p": book_p,
                            "lines": [],
                            "keyLines": [],
                        }
                        raw_gens.append(cur_gen)
                        cur_sp = None
                        mode = "gen"
                        continue

                # 4. Species entry (`1. P. oleracea, Linn.; Benth. Fl. Hongk. 17.`)
                if cur_gen is not None:
                    ma = sp_abbr_re.match(txt)
                    if ma and x < 310 and not re.search(r"\.\.\.\s*\d+\.?$", txt):
                        init_ch = "O" if ma.group(2) == "0" else ma.group(2)
                        g_init = cur_gen["sci"][0]
                        if init_ch == g_init or (g_init in ("O", "C", "G", "Q") and init_ch in ("O", "C", "G", "Q")) or (g_init in ("I", "J", "L") and init_ch in ("I", "J", "L")):
                            ep_raw = clean_taxon_ocr_word(ma.group(3))
                            if len(ep_raw) >= 3 and ep_raw not in ("fl", "fr", "var", "subsp", "fig", "tab", "vol", "no", "ind", "hongk", "kwangt", "see"):
                                bi = f"{cur_gen['sci']} {ep_raw}"
                                cur_sp = {
                                    "sci": bi,
                                    "origName": f"{cur_gen['sci']} {ma.group(3)}",
                                    "famKey": cur_fam["key"] if cur_fam else "",
                                    "genSci": cur_gen["sci"],
                                    "p": book_p,
                                    "lines": [txt],
                                }
                                raw_sps.append(cur_sp)
                                mode = "sp"
                                continue

                    mf = sp_full_re.match(txt)
                    if mf and x < 310 and not re.search(r"\.\.\.\s*\d+\.?$", txt) and fuzzy_resolve_name(mf.group(2), {cur_gen["sci"].lower()}, cutoff=0.78):
                        ep_raw = clean_taxon_ocr_word(mf.group(3))
                        if len(ep_raw) >= 3:
                            bi = f"{cur_gen['sci']} {ep_raw}"
                            cur_sp = {
                                "sci": bi,
                                "origName": f"{cur_gen['sci']} {mf.group(3)}",
                                "famKey": cur_fam["key"] if cur_fam else "",
                                "genSci": cur_gen["sci"],
                                "p": book_p,
                                "lines": [txt],
                            }
                            raw_sps.append(cur_sp)
                            mode = "sp"
                            continue

                if mode == "sp" and cur_sp is not None:
                    cur_sp["lines"].append(txt)
                elif mode == "gen_key" and cur_gen is not None:
                    cur_gen["keyLines"].append(txt)
                elif mode == "gen" and cur_gen is not None:
                    cur_gen["lines"].append(txt)
                elif mode == "fam_key" and cur_fam is not None:
                    cur_fam["keyLines"].append(txt)
                elif mode == "fam" and cur_fam is not None:
                    cur_fam["lines"].append(txt)

    # Map matched Families -> HK Families
    fam_out: dict[str, dict[str, Any]] = {}
    for f in raw_fams:
        ktxt = "\n".join(f["keyLines"]).strip()
        dtxt = join_hist_lines(f["lines"])
        if not ktxt and not dtxt:
            continue
        rec = {
            "name": f["name"],
            "p": f["p"],
            "d": dtxt[:1400],
            "k": ktxt[:3800],
        }
        for tf in KWANGTUNG_EXTRA_FAMILY_ALIASES.get(f["key"], [f["key"]]):
            fid = fam_by_low.get(tf)
            if fid and fid not in fam_out:
                fam_out[fid] = rec

    # Map matched Genera -> HK Genera
    gen_out: dict[str, dict[str, Any]] = {}
    for g in raw_gens:
        ktxt = "\n".join(g["keyLines"]).strip()
        dtxt = join_hist_lines(g["lines"])
        if not ktxt and not dtxt:
            continue
        gid = gen_by_low.get(g["sci"].lower())
        if gid and gid not in gen_out:
            gen_out[gid] = {
                "name": g["sci"],
                "p": g["p"],
                "d": dtxt[:1000],
                "k": ktxt[:3200],
            }

    # Map matched Species -> existing HK Species ONLY
    sp_out: dict[str, dict[str, Any]] = {}
    hk_mentioned_count = 0
    for sp in raw_sps:
        txt = join_hist_lines(sp["lines"])
        if len(txt) < 18:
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
        if not sid and sp["famKey"] and bi_n:
            e_low = bi_n.split()[1]
            if len(e_low) >= 5:
                cands = set()
                for tf in KWANGTUNG_EXTRA_FAMILY_ALIASES.get(sp["famKey"], [sp["famKey"]]):
                    fid = fam_by_low.get(tf)
                    if fid:
                        cands.update(sp_by_ep_in_fam.get((fid, e_low), []))
                if len(cands) == 1:
                    sid = next(iter(cands))
        if sid and sid not in sp_out:
            # Extract flowering note (`Fl. white, April.`), skipping book citations like `Fl. Hongk.` / `Fl. Brit.`
            fl_note = ""
            for mfl in re.finditer(r"\bFl\.\s*([^.\n]{2,60})", txt):
                cand_fl = mfl.group(1).strip(" .;,")
                if not re.match(r"^(?:Hongk|Brit|Ind|Coch|China|Java|As|Austr|Cap|For|Kwang|Mal|Phil|Zeyl)", cand_fl, re.I):
                    fl_note = cand_fl
            has_hk = bool(_HK_LOC_RE.search(txt))
            if has_hk:
                hk_mentioned_count += 1
            sp_out[sid] = {
                "name": sp["origName"],
                "sci": sp["sci"],
                "p": sp["p"],
                "fl": fl_note,
                "hkLoc": 1 if has_hk else 0,
                "d": txt[:1500],
            }

    elapsed = time.time() - t0
    stats = {
        "rawFamilies": len(raw_fams),
        "rawGenera": len(raw_gens),
        "rawSpecies": len(raw_sps),
        "matchedFamilies": len(fam_out),
        "matchedGenera": len(gen_out),
        "matchedSpecies": len(sp_out),
        "withHkLocality": hk_mentioned_count,
        "parseSeconds": round(elapsed, 2),
    }
    print(
        f"[hk_kwangtung1912_parser] Parsed Dunn & Tutcher (1912) in {elapsed:.2f}s: "
        f"{stats['matchedFamilies']}F / {stats['matchedGenera']}G / {stats['matchedSpecies']}S matched "
        f"(raw={stats['rawFamilies']}F/{stats['rawGenera']}G/{stats['rawSpecies']}S, HK-loc={hk_mentioned_count})"
    )
    return {
        "source": "Flora of Kwangtung and Hongkong (China) (S. T. Dunn & W. J. Tutcher, Kew Bulletin Add. Series X, 1912)",
        "stats": stats,
        "families": fam_out,
        "genera": gen_out,
        "species": sp_out,
    }


if __name__ == "__main__":
    data_dir = ROOT_DIR / "app" / "data"
    fams = list(json.loads((data_dir / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((data_dir / "genera.json").read_text(encoding="utf-8")).values())
    sps = []
    for p in sorted((data_dir / "species_chunks").glob("sp_*.json")):
        sps.extend(json.loads(p.read_text(encoding="utf-8")).values())
    res = parse_kwangtung1912(fams, gens, sps)
    for sid, rec in list(res["species"].items())[:4]:
        print("Sample 1912:", sid, rec["name"], "p.", rec["p"], "fl=", rec["fl"], "->", rec["d"][:150])
