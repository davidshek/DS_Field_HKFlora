#!/usr/bin/env python3
"""
HK Fern Checklist (KFBG 2003 Excel) Alignment & Taiwan Fern Name Enricher
=========================================================================
Read-only inputs:
  - Reference/香港蕨類名錄20260127 ver.KFBG2003.xlsx  (242 authoritative HK fern rows)
  - Reference/2019全圖鑑索引_蕨類.xlsx                (786 Taiwan fern rows)

Outputs:
  - Returns authoritative KFBG whitelist, canonical name normalization, Excel-only
    additions, and Taiwan Chinese name (`zhTW`) lookup for build_data.py.
  - Writes an enriched copy (never mutating original):
    Reference/香港蕨類名錄20260127_ver.KFBG2003_已補台灣名.xlsx
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import openpyxl

# Verified spelling / hyphenation / KFBG-synonym alignments from the HK Excel
# (Raw Excel spelling is always preserved as a searchable synonym!)
EXCEL_CANONICAL_FIXES: dict[str, str] = {
    "crepidomanes bipinctatum": "Crepidomanes bipunctatum",
    "allantodia viressens": "Allantodia virescens",
    "asplenium austrochinensis": "Asplenium austrochinense",
    "polystichum exmium": "Polystichum eximium",
    "quercifilix zelanica": "Quercifilix zeylanica",
    "elaphoglossum yushinagae": "Elaphoglossum yoshinagae",
    "davallia fomosana": "Davallia formosana",
    "humata tyermanni": "Humata tyermanii",
    "hymenophyllum austro-sinicum": "Hymenophyllum austrosinicum",
    "dryopteris championi": "Dryopteris championii",
    "davallia austro-sinica": "Davallia austrosinica",
    "lepisorus obscure-venulosus": "Lepisorus obscurevenulosus",
    "diplopterygium cantonensis": "Diplopterygium cantonense",
    "dicranopteris ampla": "Dicranopteris splendida",
    "diplopterygium": "Diplopterygium sp.",
    "microgonium sp": "Microgonium sp.",
}

# Verified orthographic genus/epithet variants between KFBG 2003 (Ching) and Taiwan 2019 (PPG I / Fl. Taiwan)
ORTHO_EQUIV: list[tuple[str, str]] = [
    ("microsorium ", "microsorum "),
    ("austro-sin", "austrosin"),
    ("obscure-venulosus", "obscurevenulosus"),
    ("capillus–junonis", "capillus-junonis"),
    ("capillus–veneris", "capillus-veneris"),
    ("tyermanni", "tyermanii"),
    ("championi", "championii"),
]


def norm_fern_sci(s: str) -> str:
    """Normalize a fern scientific name to lowercase Genus species [rank infra] without authors."""
    if not s:
        return ""
    s = str(s).strip()
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u00d7", "x ").replace("×", "x ")
    s = re.sub(r"\s+", " ", s)
    tokens = s.split()
    if not tokens:
        return ""
    if len(tokens) == 1:
        return tokens[0].lower()
    if tokens[1].lower() in ("sp", "sp."):
        return f"{tokens[0].lower()} sp."
    out = [tokens[0], tokens[1]]
    start_i = 2
    if tokens[1].lower() == "x" and len(tokens) >= 3:
        out = [tokens[0], "x", tokens[2]]
        start_i = 3
    for i in range(start_i, len(tokens) - 1):
        t = tokens[i].lower().rstrip(".")
        if t in ("subsp", "ssp", "var", "f", "fo"):
            rk = {"ssp": "subsp.", "subsp": "subsp.", "var": "var.", "f": "f.", "fo": "f."}[t]
            ep = tokens[i + 1].rstrip(",.;")
            if re.match(r"^[a-z\-]+$", ep):
                out.extend([rk, ep])
            break
    res = " ".join(out).lower()
    for a, b in ORTHO_EQUIV:
        res = res.replace(a, b)
    return res


def binomial_fern(s: str) -> str:
    n = norm_fern_sci(s)
    parts = n.split()
    if len(parts) >= 3 and parts[1] == "x":
        return " ".join(parts[:3])
    return " ".join(parts[:2])


def load_hk_fern_excel(xlsx_path: Path) -> list[dict[str, Any]]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active
    rows: list[dict[str, Any]] = []
    for row_idx, r in enumerate(ws.iter_rows(min_row=3, values_only=True), start=3):
        if not any(r):
            continue
        fam_zh, fam_en, gen_no, gen_zh, gen_en, sp_no, zh, sci, syn, tw = (list(r) + [None] * 10)[:10]
        sci_raw = str(sci or "").strip()
        if not sci_raw:
            continue
        sci_low = re.sub(r"\s+", " ", sci_raw.lower())
        canonical = EXCEL_CANONICAL_FIXES.get(sci_low, sci_raw)
        extra_syns = [x.strip() for x in re.split(r"[;,；、\n]+", str(syn or "")) if x.strip()]
        if canonical.lower() != sci_raw.lower() and sci_raw.lower() not in ("diplopterygium", "microgonium sp"):
            extra_syns.append(sci_raw)
        fam_zh_clean = re.sub(r"^\d+\.\s*", "", str(fam_zh or "").strip())
        gen_sci = str(gen_en or "").strip().split()[0] if gen_en else canonical.split()[0]
        rows.append({
            "rowIdx": row_idx,
            "kfbgNo": str(sp_no or "").strip(),
            "famZh": fam_zh_clean,
            "famSci": str(fam_en or "").strip(),
            "genNo": str(gen_no or "").strip(),
            "genZh": str(gen_zh or "").strip(),
            "genSci": gen_sci,
            "zhHK": str(zh or "").strip(),
            "sciRaw": sci_raw,
            "sciCanonical": canonical,
            "normKey": norm_fern_sci(canonical),
            "biKey": binomial_fern(canonical),
            "extraSyns": extra_syns,
            "twExisting": str(tw or "").strip(),
        })
    return rows


def load_taiwan_fern_excel(xlsx_path: Path) -> dict[str, Any]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active
    by_norm: dict[str, list[dict[str, str]]] = {}
    by_bi: dict[str, list[dict[str, str]]] = {}
    all_rows: list[dict[str, str]] = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not any(r):
            continue
        rid, fot_f, fot_fz, apg_f, apg_fz, sci, zh, grade, basis = (list(r) + [None] * 9)[:9]
        sci_s = str(sci or "").strip()
        zh_s = str(zh or "").strip()
        if not sci_s or not zh_s:
            continue
        rec = {
            "id": str(rid or "").strip(),
            "sci": sci_s,
            "zhTW": zh_s,
            "fotFam": str(fot_f or "").strip(),
            "apgFam": str(apg_f or "").strip(),
            "grade": str(grade or "").strip(),
        }
        all_rows.append(rec)
        n = norm_fern_sci(sci_s)
        b = binomial_fern(sci_s)
        by_norm.setdefault(n, []).append(rec)
        # Only prefer non-infraspecific rows as primary binomial fallback
        if n == b:
            by_bi.setdefault(b, []).insert(0, rec)
        else:
            by_bi.setdefault(b, []).append(rec)
    return {"rows": all_rows, "byNorm": by_norm, "byBi": by_bi}


def match_taiwan_fern(
    tw_index: dict[str, Any],
    sci: str,
    synonyms: list[str] | None = None,
) -> dict[str, str] | None:
    """Match a fern species against Taiwan 2019 Fern Index strictly by Latin scientific name / synonyms."""
    by_norm = tw_index["byNorm"]
    by_bi = tw_index["byBi"]

    def _try_one(name: str, is_syn: bool) -> dict[str, str] | None:
        if not name or name.lower().endswith(" sp.") or name.lower().endswith(" sp"):
            return None
        n = norm_fern_sci(name)
        b = binomial_fern(name)
        if n in by_norm:
            rec = by_norm[n][0]
            return {
                "zhTW": rec["zhTW"],
                "twSci": rec["sci"],
                "twGrade": rec["grade"],
                "matchHow": "syn_exact" if is_syn else "exact",
            }
        # Only allow binomial fallback when the target itself is a binomial (avoid matching var. A to unrelated var. B)
        if b in by_bi and (n == b or len(by_bi[b]) == 1):
            rec = by_bi[b][0]
            return {
                "zhTW": rec["zhTW"],
                "twSci": rec["sci"],
                "twGrade": rec["grade"],
                "matchHow": "syn_bi" if is_syn else "binomial",
            }
        return None

    hit = _try_one(sci, False)
    if hit:
        return hit
    for syn in synonyms or []:
        hit = _try_one(syn, True)
        if hit:
            return hit
    return None


def export_enriched_fern_excel(
    src_xlsx: Path,
    out_xlsx: Path,
    hk_rows: list[dict[str, Any]],
    tw_index: dict[str, Any],
    syn_map_by_norm: dict[str, list[str]],
) -> dict[str, int]:
    """Create a clean copy of the HK Fern Excel with the '台灣名稱' column populated."""
    shutil.copy2(src_xlsx, out_xlsx)
    wb = openpyxl.load_workbook(out_xlsx)
    ws = wb.active

    # Ensure header row 2 has clean labels
    ws.cell(row=2, column=9, value="同義名 / 異名對照")
    ws.cell(row=2, column=10, value="台灣名稱 (2019全圖鑑索引)")

    matched_cnt = 0
    diff_cnt = 0
    syn_matched_cnt = 0

    for r in hk_rows:
        syns = list(r["extraSyns"])
        syns.extend(syn_map_by_norm.get(r["normKey"], []))
        syns.extend(syn_map_by_norm.get(r["biKey"], []))
        # Deduplicate synonyms preserving order
        seen_s = set()
        uniq_syns = []
        for x in syns:
            xl = x.lower()
            if xl not in seen_s:
                seen_s.add(xl)
                uniq_syns.append(x)

        hit = match_taiwan_fern(tw_index, r["sciCanonical"], uniq_syns)
        if hit:
            matched_cnt += 1
            tw_name = hit["zhTW"]
            ws.cell(row=r["rowIdx"], column=10, value=tw_name)
            if tw_name != r["zhHK"]:
                diff_cnt += 1
            if hit["matchHow"].startswith("syn"):
                syn_matched_cnt += 1
                # Record matched Taiwan Latin name in column 9 if empty
                cur_syn = str(ws.cell(row=r["rowIdx"], column=9).value or "").strip()
                tw_bi = binomial_fern(hit["twSci"]).capitalize()
                if tw_bi and tw_bi.lower() not in cur_syn.lower():
                    ws.cell(row=r["rowIdx"], column=9, value=(f"{cur_syn}; {tw_bi}" if cur_syn else tw_bi))

    # Add a concise summary worksheet
    if "配對統計" in wb.sheetnames:
        del wb["配對統計"]
    ws_sum = wb.create_sheet("配對統計")
    ws_sum.append(["項目", "數值", "說明"])
    ws_sum.append(["香港蕨類名錄總種數 (KFBG 2003 Excel)", len(hk_rows), "依據 香港蕨類名錄20260127 ver.KFBG2003.xlsx"])
    ws_sum.append(["成功配對台灣名稱數", matched_cnt, "以拉丁學名及異名對照 2019全圖鑑索引_蕨類.xlsx"])
    ws_sum.append(["其中透過同義學名配對", syn_matched_cnt, "已於「同義名 / 異名對照」欄註明對應學名"])
    ws_sum.append(["港台中文名稱不同者", diff_cnt, "例如：蛇足石杉↔長柄千層塔、鐵芒萁↔芒萁、翠雲草↔藍地柏"])
    ws_sum.append(["未見於台灣 2019 索引者", len(hk_rows) - matched_cnt, "留空不臆測（部分為華南特有或栽培種）"])

    wb.save(out_xlsx)
    return {
        "total": len(hk_rows),
        "matched": matched_cnt,
        "synMatched": syn_matched_cnt,
        "diffZh": diff_cnt,
    }


def prepare_fern_enrichment(
    ref_dir: Path,
    syn_map_by_norm: dict[str, list[str]] | None = None,
    write_excel: bool = True,
) -> dict[str, Any]:
    hk_path = ref_dir / "香港蕨類名錄20260127 ver.KFBG2003.xlsx"
    tw_path = ref_dir / "2019全圖鑑索引_蕨類.xlsx"
    hk_rows = load_hk_fern_excel(hk_path)
    tw_index = load_taiwan_fern_excel(tw_path)

    by_norm: dict[str, dict[str, Any]] = {}
    by_bi: dict[str, dict[str, Any]] = {}
    for r in hk_rows:
        by_norm[r["normKey"]] = r
        by_bi.setdefault(r["biKey"], r)
        for es in r["extraSyns"]:
            by_norm.setdefault(norm_fern_sci(es), r)

    export_stats = None
    if write_excel:
        out_xlsx = ref_dir / "香港蕨類名錄20260127_ver.KFBG2003_已補台灣名.xlsx"
        export_stats = export_enriched_fern_excel(
            hk_path, out_xlsx, hk_rows, tw_index, syn_map_by_norm or {}
        )

    return {
        "hkRows": hk_rows,
        "byNorm": by_norm,
        "byBi": by_bi,
        "twIndex": tw_index,
        "exportStats": export_stats,
    }


if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "scripts"))
    from kfbg_fern_parser import parse_kfbg_ferns

    kfbg = parse_kfbg_ferns(root / "Reference" / "KFBG蕨類植物門.md")
    syn_map: dict[str, list[str]] = {}
    for sp in kfbg["species"]:
        n = norm_fern_sci(sp["sciShort"])
        b = binomial_fern(sp["sciShort"])
        syns = list(sp.get("synonyms") or [])
        syn_map.setdefault(n, []).extend(syns)
        syn_map.setdefault(b, []).extend(syns)
        for s in syns:
            syn_map.setdefault(norm_fern_sci(s), []).append(sp["sciShort"])

    res = prepare_fern_enrichment(root / "Reference", syn_map, write_excel=True)
    print("KFBG MD parsed species:", len(kfbg["species"]))
    has_cap = [s for s in kfbg["species"] if "junonis" in s["sciShort"].lower()]
    print("Adiantum capillus-junonis captured:", [(s["sciShort"], s["zhName"]) for s in has_cap])
    print("Excel export stats:", res["exportStats"])
