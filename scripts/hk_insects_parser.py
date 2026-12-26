#!/usr/bin/env python3
"""
AFCD Checklist of Insects of Hong Kong (2nd Edition, 2025) — Plant-Insect Ecology Parser
========================================================================================
Integrates plant-related ecological records from 4 AFCD Part 2 CSV files + Part 1 taxonomic lookup:
  1. afcd_insects_2nd_ed_part2_plant_hosts.csv       (Live host plants <-> phytophagous insects)
  2. afcd_insects_2nd_ed_part2_stored_products.csv   (Plant-derived stored products / herbs / timber)
  3. afcd_insects_2nd_ed_part2_natural_enemies.csv   (Tri-trophic links: host plant -> insect -> natural enemies)
  4. afcd_insects_2nd_ed_taxonomic_list.csv          (Order ZH/EN lookup + missing ZH/EN name backfill)
  * Excludes afcd_insects_2nd_ed_part2_vertebrate_parasites.csv (0 plant records; pure vertebrate ectoparasites).

Matching policy ("種歸種、屬歸屬"):
  - Exact species binomials (including App synonyms, KFBG ferns, TW ferns) attach strictly to Species pages.
  - Genus-level records ("Genus sp." / "Genus spp.") attach strictly to Genus pages (never copied to child species).
  - Normalized integer-indexed output keeps vault_hk_insects.enc ultra-compact (~300 KB).
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

BUTTERFLY_FAMILIES = {
    "papilionidae",
    "pieridae",
    "nymphalidae",
    "lycaenidae",
    "hesperiidae",
    "riodinidae",
}

# Normalize rare CSV order-code typos and missing Isoptera entry
ORDER_CODE_FIX = {
    "HYMN": "HYME",
    "HYNE": "HYME",
    "PSCO": "PSOC",
}

DEFAULT_ORDERS = {
    "BLAT": ("Blattaria", "蜚蠊目"),
    "COLE": ("Coleoptera", "鞘翅目"),
    "COLL": ("Collembola", "彈尾目"),
    "DERM": ("Dermaptera", "革翅目"),
    "DIPT": ("Diptera", "雙翅目"),
    "EMBI": ("Embioptera", "紡足目"),
    "EPHE": ("Ephemeroptera", "蜉蝣目"),
    "HEMI": ("Hemiptera", "半翅目"),
    "HYME": ("Hymenoptera", "膜翅目"),
    "ISOP": ("Isoptera", "等翅目（白蟻）"),
    "LEPI": ("Lepidoptera", "鱗翅目"),
    "MANT": ("Mantodea", "螳螂目"),
    "MEGA": ("Megaloptera", "廣翅目"),
    "NEUR": ("Neuroptera", "脈翅目"),
    "ODON": ("Odonata", "蜻蜓目"),
    "ORTH": ("Orthoptera", "直翅目"),
    "PHAS": ("Phasmida", "䗛目（竹節蟲）"),
    "PLEC": ("Plecoptera", "襀翅目"),
    "PROT": ("Protura", "原尾目"),
    "PSOC": ("Psocoptera", "囓蟲目"),
    "STRE": ("Strepsiptera", "撚翅目"),
    "THYS": ("Thysanoptera", "纓翅目"),
    "TRIC": ("Trichoptera", "毛翅目"),
    "ZYGE": ("Zygentoma", "衣魚目"),
}

# Known minor CSV typos in insect family names
FAMILY_TYPO_FIX = {
    "Pentatomiade": ("Pentatomidae", "蝽科"),
}

# Friendly Traditional Chinese translations for common stored-product plant part annotations
PART_ZH_MAP = {
    "dried root": "乾根／中藥材",
    "dried roots": "乾根／中藥材",
    "dried rhizome": "乾根莖／中藥材",
    "dried fruit": "乾果",
    "dried fruits": "乾果",
    "dried seed": "乾種子",
    "dried seeds": "乾種子",
    "dried leaf": "乾葉",
    "dried leaves": "乾葉",
    "dried flower": "乾花",
    "dried stem": "乾莖",
    "dried tuber": "乾塊莖",
    "stored nut": "儲藏堅果",
    "stored nuts": "儲藏堅果",
    "stored grain": "儲藏穀物",
    "stored seeds": "儲藏種子",
    "stored seed": "儲藏種子",
    "stored beans": "儲藏豆類",
    "stored bean": "儲藏豆類",
    "nut": "堅果",
    "nuts": "堅果",
    "seed": "種子",
    "seeds": "種子",
    "grain": "穀物",
    "grains": "穀物",
    "kernels": "果仁",
    "kernel": "果仁",
    "peanut products": "花生製品",
    "hay": "乾草",
    "timber": "木材",
    "wood": "木材",
    "bark": "樹皮",
    "tuber": "塊莖",
    "rhizome": "根莖",
    "root": "根部",
    "fruit": "果實",
    "pod": "莢果",
    "pods": "莢果",
    "flour": "麵粉／粉劑",
    "tea": "茶葉",
    "spice": "香料",
    "bamboo": "竹材",
    "straw": "禾稈／乾草",
    "bran": "糠麩",
    "oil cake": "油餅",
    "copra": "椰乾",
    "cocoa": "可可",
    "coffee": "咖啡豆",
    "tobacco": "煙草",
}


def norm_order_code(code: str) -> str:
    c = (code or "").strip().upper()
    return ORDER_CODE_FIX.get(c, c)


def clean_str(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def norm_plant_binom(raw: str) -> tuple[str, bool]:
    """
    Returns (normalized_key, is_genus_sp).
    Examples:
      'Abelmoschus esculentus (L.) Moench' -> ('abelmoschus esculentus', False)
      'Abelia x grandiflora L.' -> ('abelia grandiflora', False)
      'Ficus sp.' -> ('ficus', True)
      'Citrus spp.' -> ('citrus', True)
      'Arachis hypogaea L. (stored nut)' -> ('arachis hypogaea', False)
    """
    s = clean_str(raw)
    if not s:
        return "", False
    # Strip parenthetical notes & authorities like (L.), (dried root)
    s_no_paren = re.sub(r"\([^)]*\)", " ", s)
    s_no_paren = re.sub(r"\s+", " ", s_no_paren).strip()
    # Strip trailing punctuation
    parts = [p.strip(",;") for p in s_no_paren.split() if p.strip(",;")]
    if not parts:
        return "", False
    g = re.sub(r"[^a-zA-Z-]", "", parts[0]).lower()
    if not g or len(g) < 2:
        return "", False
    if len(parts) == 1:
        return g, True
    p1 = parts[1].lower().rstrip(".")
    if p1 in ("sp", "spp", "cv", "var", "subsp", "ssp", "f", "hybrid", "hybrids"):
        return g, True
    if parts[1] in ("x", "×") and len(parts) >= 3:
        ep = re.sub(r"[^a-zA-Z-]", "", parts[2]).lower()
        if ep and ep not in ("sp", "spp"):
            return f"{g} {ep}", False
        return g, True
    # Check if second token looks like an epithet (lowercase latin word)
    ep_raw = parts[1]
    if ep_raw and ep_raw[0].islower() and re.match(r"^[a-z][a-z-]+$", ep_raw):
        return f"{g} {ep_raw.lower()}", False
    # Sometimes authority directly follows genus (e.g. "Ficus L.")
    if ep_raw and ep_raw[0].isupper():
        return g, True
    ep = re.sub(r"[^a-zA-Z-]", "", ep_raw).lower()
    if ep in ("sp", "spp"):
        return g, True
    return f"{g} {ep}" if ep else g, (not bool(ep))


def norm_insect_key(raw: str) -> str:
    """Normalize an insect scientific name to genus + epithet (+ optional subspecies) lowercase."""
    s = clean_str(raw)
    if not s:
        return ""
    # Strip parenthetical authors or subgenus
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    parts = s.split()
    if len(parts) >= 2:
        g = re.sub(r"[^a-zA-Z-]", "", parts[0]).lower()
        ep = parts[1].lower()
        if ep in ("sp.", "spp.", "sp", "spp"):
            return f"{g} sp."
        ep_clean = re.sub(r"[^a-zA-Z-]", "", ep)
        if not ep_clean:
            return g
        # Include subspecies if third token is lowercase latin epithet (not author/year)
        if len(parts) >= 3 and re.match(r"^[a-z][a-z-]{2,}$", parts[2]):
            return f"{g} {ep_clean} {parts[2].lower()}"
        return f"{g} {ep_clean}"
    return re.sub(r"[^a-zA-Z-]", "", parts[0]).lower() if parts else ""


def norm_insect_binom(raw: str) -> str:
    """Strictly 2-word genus + species key for broader natural-enemy fallback matching."""
    k = norm_insect_key(raw)
    parts = k.split()
    return " ".join(parts[:2]) if len(parts) >= 2 else k


def extract_stored_part(host_name: str) -> str:
    """Extract parenthetical plant-part/product note from stored_products host_name, e.g. 'dried root'."""
    matches = re.findall(r"\(([^)]+)\)", host_name or "")
    parts = []
    for m in matches:
        t = clean_str(m)
        if not t:
            continue
        # Skip botanical author parentheticals like (L.), (J.E. Lange), (Y.H. Chou & C.C. Hsu)
        if re.match(r"^[A-Z][A-Za-z.\s,&'-]+$", t) and (
            "." in t or "&" in t or t[0].isupper()
        ):
            # Unless it's a known capitalized product word
            if t.lower() not in PART_ZH_MAP:
                continue
        parts.append(t)
    if not parts:
        return ""
    raw_part = "; ".join(parts)
    zh = PART_ZH_MAP.get(raw_part.lower())
    return f"{zh} ({raw_part})" if zh else raw_part


def _load_taxonomic_lookup(ref_dir: Path) -> tuple[dict[str, list[str]], dict[str, dict[str, str]]]:
    """Load order ZH/EN mapping and insect name backfill from taxonomic_list.csv."""
    orders: dict[str, list[str]] = {k: [v[0], v[1]] for k, v in DEFAULT_ORDERS.items()}
    tax_lookup: dict[str, dict[str, str]] = {}
    tax_path = ref_dir / "afcd_insects_2nd_ed_taxonomic_list.csv"
    if not tax_path.exists():
        return orders, tax_lookup

    with tax_path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            o = clean_str(r.get("order"))
            oz = clean_str(r.get("order_zh"))
            if o and len(o) >= 4:
                code = norm_order_code(o[:4])
                if code and code not in orders:
                    orders[code] = [o, oz or o]
                elif code and oz and not orders[code][1]:
                    orders[code][1] = oz

            sci = clean_str(r.get("scientific_name"))
            if not sci:
                continue
            k_full = norm_insect_key(sci)
            k_bin = norm_insect_binom(sci)
            info = {
                "zh": clean_str(r.get("common_name_zh")),
                "en": clean_str(r.get("common_name_en")),
                "fam": clean_str(r.get("family")),
                "famZh": clean_str(r.get("family_zh")),
                "ord": norm_order_code(o[:4]) if o and len(o) >= 4 else "",
            }
            for k in (k_full, k_bin):
                if not k:
                    continue
                prev = tax_lookup.get(k)
                if not prev:
                    tax_lookup[k] = dict(info)
                else:
                    for fld in ("zh", "en", "fam", "famZh", "ord"):
                        if not prev[fld] and info[fld]:
                            prev[fld] = info[fld]
    return orders, tax_lookup


def parse_hk_insects(
    all_families: list[dict[str, Any]],
    all_genera: list[dict[str, Any]],
    all_species: list[dict[str, Any]],
    ref_dir: Path,
) -> dict[str, Any]:
    """
    Compile AFCD Checklist of Insects of Hong Kong 2nd Ed. (2025) plant-related data
    into a compact normalized payload for vault_hk_insects.enc.
    """
    ph_path = ref_dir / "afcd_insects_2nd_ed_part2_plant_hosts.csv"
    st_path = ref_dir / "afcd_insects_2nd_ed_part2_stored_products.csv"
    ne_path = ref_dir / "afcd_insects_2nd_ed_part2_natural_enemies.csv"

    if not ph_path.exists():
        print(f"  [hk_insects] WARNING: {ph_path} not found, skipping.")
        return {
            "orders": {},
            "insects": [],
            "enemies": [],
            "speciesHosts": {},
            "genusHosts": {},
            "stats": {},
        }

    orders, tax_lookup = _load_taxonomic_lookup(ref_dir)

    # 1. Index App species (prefer HK species when duplicate binomials exist)
    sp_by_bin: dict[str, dict[str, Any]] = {}

    def _reg_sp(key: str, sp: dict[str, Any], is_primary: bool = True) -> None:
        if not key or " " not in key:
            return
        prev = sp_by_bin.get(key)
        if not prev:
            sp_by_bin[key] = sp
            return
        # Prefer primary sci over synonym, and HK over non-HK
        prev_score = (2 if prev.get("hk") else 0) + (1 if prev.get("src") in ("both", "hk", "kfbg") else 0)
        new_score = (2 if sp.get("hk") else 0) + (1 if sp.get("src") in ("both", "hk", "kfbg") else 0)
        if is_primary and new_score > prev_score:
            sp_by_bin[key] = sp

    for sp in all_species:
        for fld in ("sciShort", "sci"):
            k, is_g = norm_plant_binom(sp.get(fld, ""))
            if k and not is_g:
                _reg_sp(k, sp, is_primary=True)
    # Register synonyms second so accepted names always win
    for sp in all_species:
        syns = sp.get("syn") or sp.get("synonyms") or []
        if isinstance(syns, str):
            syns = [syns]
        for syn in syns:
            k, is_g = norm_plant_binom(syn)
            if k and not is_g and k not in sp_by_bin:
                _reg_sp(k, sp, is_primary=False)

    # Index App genera (prefer HK genera)
    gen_by_latin: dict[str, dict[str, Any]] = {}
    for g in all_genera:
        sci = clean_str(g.get("sci") or g.get("latin") or "")
        if not sci:
            continue
        k = sci.split()[0].lower()
        prev = gen_by_latin.get(k)
        if not prev or (g.get("hk") and not prev.get("hk")):
            gen_by_latin[k] = g

    # 2. Insect intern table (deduplicated across plant_hosts & stored_products)
    insect_id_by_key: dict[str, int] = {}
    insects_raw: list[dict[str, Any]] = []

    def get_or_add_insect(row: dict[str, str]) -> int | None:
        sci = clean_str(row.get("insect_scientific_name"))
        if not sci:
            return None
        # Fix rare CSV malformed rows where sci is just a genus and authority holds the full name
        auth = clean_str(row.get("insect_authority"))
        if " " not in sci and auth.startswith(sci + " "):
            m = re.match(r"^([A-Z][a-z-]+\s+[a-z-]+(?:\s+[a-z-]+)?)\s+(.*)$", auth)
            if m:
                sci = m.group(1)
                auth = m.group(2)

        ikey = norm_insect_key(sci)
        if not ikey:
            return None

        ord_code = norm_order_code(row.get("insect_order_code", ""))
        fam = clean_str(row.get("insect_family"))
        fam_zh = clean_str(row.get("insect_family_zh"))
        if fam in FAMILY_TYPO_FIX:
            fam, fixed_zh = FAMILY_TYPO_FIX[fam]
            if not fam_zh:
                fam_zh = fixed_zh
        zh = clean_str(row.get("insect_common_name_zh"))
        en = clean_str(row.get("insect_common_name"))

        # Backfill missing fields from Part 1 taxonomic_list
        tinfo = tax_lookup.get(ikey) or tax_lookup.get(norm_insect_binom(sci))
        if tinfo:
            if not zh and tinfo["zh"]:
                zh = tinfo["zh"]
            if not en and tinfo["en"]:
                en = tinfo["en"]
            if not fam and tinfo["fam"]:
                fam = tinfo["fam"]
            if not fam_zh and tinfo["famZh"]:
                fam_zh = tinfo["famZh"]
            if not ord_code and tinfo["ord"]:
                ord_code = tinfo["ord"]

        is_bf = 1 if fam.lower() in BUTTERFLY_FAMILIES else 0

        existing_id = insect_id_by_key.get(ikey)
        if existing_id is not None:
            rec = insects_raw[existing_id]
            # Merge any richer metadata
            if not rec["zh"] and zh:
                rec["zh"] = zh
            if not rec["en"] and en:
                rec["en"] = en
            if not rec["fam"] and fam:
                rec["fam"] = fam
            if not rec["famZh"] and fam_zh:
                rec["famZh"] = fam_zh
            if not rec["ord"] and ord_code:
                rec["ord"] = ord_code
            if not rec["auth"] and auth:
                rec["auth"] = auth
            if is_bf:
                rec["bf"] = 1
            return existing_id

        iid = len(insects_raw)
        insect_id_by_key[ikey] = iid
        insects_raw.append(
            {
                "sci": sci,
                "zh": zh,
                "en": en,
                "ord": ord_code,
                "fam": fam,
                "famZh": fam_zh,
                "bf": is_bf,
                "auth": auth,
                "key": ikey,
                "bin": norm_insect_binom(sci),
                "enemies": [],
            }
        )
        return iid

    # 3. Parse part2_plant_hosts.csv (Live plant hosts)
    sp_live: dict[str, set[int]] = defaultdict(set)
    gen_live: dict[str, set[int]] = defaultdict(set)
    ph_total_rows = 0
    ph_sp_rows = 0
    ph_gen_rows = 0

    with ph_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            ph_total_rows += 1
            host_raw = clean_str(row.get("host_scientific_name"))
            if not host_raw:
                continue
            pkey, is_gen_sp = norm_plant_binom(host_raw)
            if not pkey:
                continue

            if not is_gen_sp and pkey in sp_by_bin:
                iid = get_or_add_insect(row)
                if iid is not None:
                    sp_live[sp_by_bin[pkey]["id"]].add(iid)
                    ph_sp_rows += 1
            elif is_gen_sp:
                g_key = clean_str(row.get("host_genus")).lower() or pkey
                if g_key in gen_by_latin:
                    iid = get_or_add_insect(row)
                    if iid is not None:
                        gen_live[gen_by_latin[g_key]["id"]].add(iid)
                        ph_gen_rows += 1

    # 4. Parse part2_stored_products.csv (Plant-derived stored products ONLY)
    sp_stored: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    gen_stored: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    st_total_rows = 0
    st_sp_rows = 0
    st_gen_rows = 0

    if st_path.exists():
        with st_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                st_total_rows += 1
                host_raw = clean_str(row.get("host_name"))
                if not host_raw:
                    continue
                pkey, is_gen_sp = norm_plant_binom(host_raw)
                if not pkey:
                    continue
                part = extract_stored_part(host_raw)
                if not is_gen_sp and pkey in sp_by_bin:
                    iid = get_or_add_insect(row)
                    if iid is not None:
                        sp_stored[sp_by_bin[pkey]["id"]][iid].add(part)
                        st_sp_rows += 1
                elif is_gen_sp and pkey in gen_by_latin:
                    iid = get_or_add_insect(row)
                    if iid is not None:
                        gen_stored[gen_by_latin[pkey]["id"]][iid].add(part)
                        st_gen_rows += 1

    # 5. Parse part2_natural_enemies.csv (Tri-trophic links to matched plant-feeding insects)
    # Build lookup from both exact insect key and 2-word binomial key -> list of iids
    iids_by_exact: dict[str, list[int]] = defaultdict(list)
    iids_by_bin: dict[str, list[int]] = defaultdict(list)
    for iid, rec in enumerate(insects_raw):
        iids_by_exact[rec["key"]].append(iid)
        iids_by_bin[rec["bin"]].append(iid)

    enemy_id_by_key: dict[str, int] = {}
    enemies_raw: list[list[str]] = []
    ne_total_rows = 0
    ne_linked_rows = 0
    ne_linked_insects: set[int] = set()

    if ne_path.exists():
        with ne_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                ne_total_rows += 1
                prey_raw = clean_str(row.get("host_scientific_name"))
                if not prey_raw:
                    continue
                pk_exact = norm_insect_key(prey_raw)
                pk_bin = norm_insect_binom(prey_raw)
                target_iids = iids_by_exact.get(pk_exact) or iids_by_bin.get(pk_bin)
                if not target_iids:
                    continue

                esci = clean_str(row.get("insect_scientific_name"))
                if not esci:
                    continue
                ekey = norm_insect_key(esci)
                if not ekey:
                    continue

                eid = enemy_id_by_key.get(ekey)
                if eid is None:
                    eord = norm_order_code(row.get("insect_order_code", ""))
                    efam = clean_str(row.get("insect_family"))
                    efam_zh = clean_str(row.get("insect_family_zh"))
                    if efam in FAMILY_TYPO_FIX:
                        efam, fzh = FAMILY_TYPO_FIX[efam]
                        if not efam_zh:
                            efam_zh = fzh
                    ezh = clean_str(row.get("insect_common_name_zh"))
                    een = clean_str(row.get("insect_common_name"))
                    tinfo = tax_lookup.get(ekey) or tax_lookup.get(norm_insect_binom(esci))
                    if tinfo:
                        if not ezh and tinfo["zh"]:
                            ezh = tinfo["zh"]
                        if not een and tinfo["en"]:
                            een = tinfo["en"]
                        if not efam and tinfo["fam"]:
                            efam = tinfo["fam"]
                        if not efam_zh and tinfo["famZh"]:
                            efam_zh = tinfo["famZh"]
                        if not eord and tinfo["ord"]:
                            eord = tinfo["ord"]
                    eid = len(enemies_raw)
                    enemy_id_by_key[ekey] = eid
                    enemies_raw.append([esci, ezh, een, eord, efam, efam_zh])

                for iid in target_iids:
                    if eid not in insects_raw[iid]["enemies"]:
                        insects_raw[iid]["enemies"].append(eid)
                    ne_linked_insects.add(iid)
                ne_linked_rows += 1

    # 6. Sort insect lists deterministically (butterflies first, then by order, then sci)
    def _sort_iids(iid_iter) -> list[int]:
        return sorted(
            iid_iter,
            key=lambda i: (
                0 if insects_raw[i]["bf"] else 1,
                insects_raw[i]["ord"],
                insects_raw[i]["fam"],
                insects_raw[i]["sci"].lower(),
            ),
        )

    species_hosts: dict[str, dict[str, Any]] = {}
    all_sp_ids = set(sp_live.keys()) | set(sp_stored.keys())
    butterfly_sp_count = 0
    for sid in sorted(all_sp_ids):
        h_list = _sort_iids(sp_live.get(sid, set()))
        bf_cnt = sum(1 for i in h_list if insects_raw[i]["bf"])
        if bf_cnt > 0:
            butterfly_sp_count += 1
        entry: dict[str, Any] = {}
        if h_list:
            entry["h"] = h_list
        if bf_cnt:
            entry["b"] = bf_cnt
        if sid in sp_stored:
            st_pairs = []
            for iid in _sort_iids(sp_stored[sid].keys()):
                parts = sorted(p for p in sp_stored[sid][iid] if p)
                st_pairs.append([iid, " / ".join(parts)])
            if st_pairs:
                entry["st"] = st_pairs
        if entry:
            species_hosts[sid] = entry

    genus_hosts: dict[str, dict[str, Any]] = {}
    all_gen_ids = set(gen_live.keys()) | set(gen_stored.keys())
    butterfly_gen_count = 0
    for gid in sorted(all_gen_ids):
        g_list = _sort_iids(gen_live.get(gid, set()))
        bf_cnt = sum(1 for i in g_list if insects_raw[i]["bf"])
        if bf_cnt > 0:
            butterfly_gen_count += 1
        entry = {}
        if g_list:
            entry["sp"] = g_list
        if bf_cnt:
            entry["b"] = bf_cnt
        if gid in gen_stored:
            st_pairs = []
            for iid in _sort_iids(gen_stored[gid].keys()):
                parts = sorted(p for p in gen_stored[gid][iid] if p)
                st_pairs.append([iid, " / ".join(parts)])
            if st_pairs:
                entry["st"] = st_pairs
        if entry:
            genus_hosts[gid] = entry

    # Compact insect tuples: [sci, zh, en, ord, fam, famZh, bf, auth, enemyIds?]
    insects_compact: list[list[Any]] = []
    used_orders: set[str] = set()
    butterfly_insects_cnt = 0
    for rec in insects_raw:
        if rec["ord"]:
            used_orders.add(rec["ord"])
        if rec["bf"]:
            butterfly_insects_cnt += 1
        eids = sorted(rec["enemies"], key=lambda e: enemies_raw[e][0].lower())
        row_arr: list[Any] = [
            rec["sci"],
            rec["zh"],
            rec["en"],
            rec["ord"],
            rec["fam"],
            rec["famZh"],
            rec["bf"],
            rec["auth"],
        ]
        if eids:
            row_arr.append(eids)
        insects_compact.append(row_arr)
    for e in enemies_raw:
        if e[3]:
            used_orders.add(e[3])

    orders_compact = {k: orders[k] for k in sorted(used_orders) if k in orders}

    stats = {
        "source": "AFCD Checklist of Insects of Hong Kong (2nd Ed., 2025)",
        "matchedSpecies": len(species_hosts),
        "matchedGenera": len(genus_hosts),
        "butterflyHostSpecies": butterfly_sp_count,
        "butterflyHostGenera": butterfly_gen_count,
        "storedProductSpecies": len(sp_stored),
        "storedProductGenera": len(gen_stored),
        "uniqueInsects": len(insects_compact),
        "uniqueButterflies": butterfly_insects_cnt,
        "uniqueEnemies": len(enemies_raw),
        "insectsWithEnemies": len(ne_linked_insects),
        "plantHostRowsMatched": ph_sp_rows + ph_gen_rows,
        "storedProductRowsMatched": st_sp_rows + st_gen_rows,
        "naturalEnemyLinks": ne_linked_rows,
    }

    print(
        f"  [hk_insects] Parsed AFCD Insects 2nd Ed.: "
        f"{stats['matchedSpecies']} spp ({stats['butterflyHostSpecies']} butterfly hosts, "
        f"{stats['storedProductSpecies']} stored-product spp) + {stats['matchedGenera']} genera (Genus sp.) | "
        f"{stats['uniqueInsects']} insects ({stats['uniqueButterflies']} butterflies) | "
        f"{stats['uniqueEnemies']} natural enemies linked to {stats['insectsWithEnemies']} plant insects"
    )

    return {
        "orders": orders_compact,
        "insects": insects_compact,
        "enemies": enemies_raw,
        "speciesHosts": species_hosts,
        "genusHosts": genus_hosts,
        "stats": stats,
    }


if __name__ == "__main__":
    import gzip
    import json
    import sys

    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "scripts"))
    from vault_crypto import decrypt_vault_to_json, load_vault_passphrase

    idx = json.loads((root / "app/data/index.json").read_text(encoding="utf-8"))
    all_sps = []
    for p in sorted((root / "app/data/species_chunks").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        all_sps.extend(d.values() if isinstance(d, dict) else d)
    pw = load_vault_passphrase()
    kfbg = decrypt_vault_to_json(root / "app/data/vault_kfbg.enc", pw)
    tw = decrypt_vault_to_json(root / "app/data/vault_tw_ferns.enc", pw)
    all_sps.extend(kfbg.get("species", []))
    all_sps.extend(tw.get("newSpeciesDetail", {}).values())
    all_gens = list(idx.get("genera", [])) + list(kfbg.get("genera", []))
    all_fams = list(idx.get("families", [])) + list(kfbg.get("families", []))

    res = parse_hk_insects(all_fams, all_gens, all_sps, root / "Reference")
    raw = json.dumps(res, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gz = gzip.compress(raw, compresslevel=6)
    print(f"  [hk_insects] JSON size: {len(raw)/1024:.1f} KB -> gzip: {len(gz)/1024:.1f} KB")
    print("  [hk_insects] Stats:", json.dumps(res["stats"], ensure_ascii=False))
