"""
Parser for Read-Only Reference/科屬口訣.txt
==========================================
Reads Reference/科屬口訣.txt verbatim (zero invention) and extracts:
  1. 28 classic one-line HK/South China family mnemonics (一句七言口訣)
  2. 90+ full multi-line Family Feature Poems (科特徵歌)

Maps Chinese family names (including historical/variant names in the source file
such as 鴨趾草科 -> Commelinaceae, 山竹子科/藤黃科 -> Clusiaceae, 天料木科 -> Flacourtiaceae,
茶科 -> Theaceae, 豆科 -> Fabaceae/Caesalpiniaceae/Mimosaceae, 杉科 -> Taxodiaceae, etc.)
to canonical FOHK family IDs (e.g. 'F_magnoliaceae').
"""
from __future__ import annotations

import re
from pathlib import Path

# Verified Chinese family name -> FOHK family ID(s) mapping
# (Some classic names like 豆科 apply to all 3 FOHK legume families; 鴨趾草科 is a typo in source text for 鴨跖草科)
ZH_FAM_TO_FOHK_IDS: dict[str, list[str]] = {
    "木蘭科": ["F_magnoliaceae"],
    "八角科": ["F_illiciaceae"],
    "樟科": ["F_lauraceae"],
    "山龍眼科": ["F_proteaceae"],
    "天料木科": ["F_flacourtiaceae"],
    "茶科": ["F_theaceae"],
    "山茶科": ["F_theaceae"],
    "龍腦香科": ["F_dipterocarpaceae"],
    "桃金娘科": ["F_myrtaceae"],
    "山竹子科": ["F_clusiaceae"],
    "藤黃科": ["F_clusiaceae"],
    "椴樹科": ["F_tiliaceae"],
    "杜英科": ["F_elaeocarpaceae"],
    "梧桐科": ["F_sterculiaceae"],
    "錦葵科": ["F_malvaceae"],
    "大戟科": ["F_euphorbiaceae"],
    "薔薇科": ["F_rosaceae"],
    "十字花科": ["F_brassicaceae"],
    "桑科": ["F_moraceae"],
    "芸香科": ["F_rutaceae"],
    "橄欖科": ["F_burseraceae"],
    "楝科": ["F_meliaceae"],
    "無患子科": ["F_sapindaceae"],
    "槭樹科": ["F_aceraceae"],
    "漆樹科": ["F_anacardiaceae"],
    "木犀科": ["F_oleaceae"],
    "茜草科": ["F_rubiaceae"],
    "玄參科": ["F_scrophulariaceae"],
    "紫葳科": ["F_bignoniaceae"],
    "馬鞭草科": ["F_verbenaceae"],
    "夾竹桃科": ["F_apocynaceae"],
    # Poem section families
    "蘇鐵科": ["F_cycadaceae"],
    "銀杏科": ["F_ginkgoaceae"],
    "松科": ["F_pinaceae"],
    "杉科": ["F_taxodiaceae"],
    "柏科": ["F_cupressaceae"],
    "羅漢松科": ["F_podocarpaceae"],
    "三尖杉科": ["F_cephalotaxaceae"],
    "三白草科": ["F_saururaceae"],
    "楊柳科": ["F_salicaceae"],
    "胡桃科": ["F_juglandaceae"],
    "樺木科": ["F_betulaceae"],
    "殼斗科": ["F_fagaceae"],
    "榆科": ["F_ulmaceae"],
    "蕁麻科": ["F_urticaceae"],
    "蓼科": ["F_polygonaceae"],
    "藜科": ["F_chenopodiaceae"],
    "莧科": ["F_amaranthaceae"],
    "紫茉莉科": ["F_nyctaginaceae"],
    "商陸科": ["F_phytolaccaceae"],
    "馬齒莧科": ["F_portulacaceae"],
    "石竹科": ["F_caryophyllaceae"],
    "睡蓮科": ["F_nymphaeaceae"],
    "連香樹科": ["F_cercidiphyllaceae"],
    "毛茛科": ["F_ranunculaceae"],
    "小檗科": ["F_berberidaceae"],
    "臘梅科": ["F_calycanthaceae"],
    "罌粟科": ["F_papaveraceae"],
    "景天科": ["F_crassulaceae"],
    "海桐科": ["F_pittosporaceae"],
    "海桐花科": ["F_pittosporaceae"],
    "金縷梅科": ["F_hamamelidaceae"],
    "杜仲科": ["F_eucommiaceae"],
    "懸鈴木科": ["F_platanaceae"],
    "豆科": ["F_fabaceae", "F_caesalpiniaceae", "F_mimosaceae"],
    "酢漿草科": ["F_oxalidaceae"],
    "牻牛兒苗科": ["F_geraniaceae"],
    "蒺藜科": ["F_zygophyllaceae"],
    "苦木科": ["F_simaroubaceae"],
    "遠志科": ["F_polygalaceae"],
    "秋海棠科": ["F_begoniaceae"],
    "仙人掌科": ["F_cactaceae"],
    "黃楊科": ["F_buxaceae"],
    "冬青科": ["F_aquifoliaceae"],
    "衛矛科": ["F_celastraceae"],
    "省沽油科": ["F_staphyleaceae"],
    "七葉樹科": ["F_hippocastanaceae"],
    "鳳仙花科": ["F_balsaminaceae"],
    "鼠李科": ["F_rhamnaceae"],
    "葡萄科": ["F_vitaceae"],
    "獼猴桃科": ["F_actinidiaceae"],
    "檉柳科": ["F_tamaricaceae"],
    "堇菜科": ["F_violaceae"],
    "瑞香科": ["F_thymelaeaceae"],
    "胡頹子科": ["F_elaeagnaceae"],
    "千屈菜科": ["F_lythraceae"],
    "安石榴科": ["F_punicaceae"],
    "八角楓科": ["F_alangiaceae"],
    "藍果樹科": ["F_nyssaceae"],
    "五加科": ["F_araliaceae"],
    "傘形科": ["F_apiaceae"],
    "山茱萸科": ["F_cornaceae"],
    "藍雪科": ["F_plumbaginaceae"],
    "柿樹科": ["F_ebenaceae"],
    "馬錢科": ["F_loganiaceae"],
    "蘿藦科": ["F_asclepiadaceae"],
    "旋花科": ["F_convolvulaceae"],
    "花荵科": ["F_polemoniaceae"],
    "紫草科": ["F_boraginaceae"],
    "唇形科": ["F_lamiaceae"],
    "茄科": ["F_solanaceae"],
    "胡麻科": ["F_pedaliaceae"],
    "車前科": ["F_plantaginaceae"],
    "忍冬科": ["F_caprifoliaceae"],
    "敗醬科": ["F_valerianaceae"],
    "葫蘆科": ["F_cucurbitaceae"],
    "桔梗科": ["F_campanulaceae"],
    "菊科": ["F_asteraceae"],
    "禾本科": ["F_poaceae"],
    "莎草科": ["F_cyperaceae"],
    "棕櫚科": ["F_arecaceae"],
    "天南星科": ["F_araceae"],
    "鴨趾草科": ["F_commelinaceae"],
    "鴨跖草科": ["F_commelinaceae"],
    "雨久花科": ["F_pontederiaceae"],
    "百合科": ["F_liliaceae"],
    "石蒜科": ["F_liliaceae"],  # In FOHK old system Amaryllidaceae is within Liliaceae
    "薯蕷科": ["F_dioscoreaceae"],
    "鳶尾科": ["F_iridaceae"],
    "芭蕉科": ["F_musaceae"],
    "薑科": ["F_zingiberaceae"],
    "美人蕉科": ["F_cannaceae"],
}


def parse_mnemonics_file(path: Path) -> dict[str, dict]:
    """
    Parse Reference/科屬口訣.txt verbatim into:
      { family_id: { "classicVerse": str, "classicSource": str, "poemTitle": str, "poem": list[str] } }
    """
    if not path.exists():
        return {}

    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[str, dict] = {}

    def _ensure(fid: str) -> dict:
        if fid not in out:
            out[fid] = {}
        return out[fid]

    # Split into Part 1 (before "特徵歌") and Part 2 (from "特徵歌" onward)
    poem_start_idx = len(lines)
    for i, raw in enumerate(lines):
        if "特徵歌" in raw:
            poem_start_idx = i + 1
            break

    # --- Part 1: Classic 28 one-line mnemonics ---
    part1_names = sorted(ZH_FAM_TO_FOHK_IDS.keys(), key=len, reverse=True)
    for raw in lines[:poem_start_idx]:
        line = raw.strip()
        if not line or line.startswith("http") or line.startswith("本口訣") or "特徵歌" in line:
            continue
        # Strip trailing Hutchinson family numbers (e.g. "。1", "。2A", "。143，39")
        verse = re.sub(r"[0-9A-Za-z，,\s]+$", "", line).strip()
        if not verse:
            continue
        matched_fids = []
        for zh_name in part1_names:
            if zh_name in verse:
                for fid in ZH_FAM_TO_FOHK_IDS[zh_name]:
                    if fid not in matched_fids:
                        matched_fids.append(fid)
        for fid in matched_fids:
            slot = _ensure(fid)
            slot["classicVerse"] = verse
            slot["classicSource"] = "科屬口訣.txt"

    # --- Part 2: Multi-line Family Feature Poems (特徵歌) ---
    cur_title = ""
    cur_lines: list[str] = []

    def _flush_poem():
        if not cur_title or not cur_lines:
            return
        fids = ZH_FAM_TO_FOHK_IDS.get(cur_title, [])
        for fid in fids:
            slot = _ensure(fid)
            # Keep primary poem if already set (e.g., avoid 石蒜科 overwriting 百合科)
            if "poem" not in slot:
                slot["poemTitle"] = cur_title
                slot["poem"] = list(cur_lines)
                slot["poemSource"] = "科屬口訣.txt"
            elif cur_title == "石蒜科" and fid == "F_liliaceae":
                slot["extraPoemTitle"] = cur_title
                slot["extraPoem"] = list(cur_lines)

    for raw in lines[poem_start_idx:]:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("http"):
            _flush_poem()
            cur_title = ""
            cur_lines = []
            continue
        # A header line is a short family name ending in "科" with no punctuation
        if re.match(r"^[\u4e00-\u9fff]{1,6}科$", line):
            _flush_poem()
            cur_title = line
            cur_lines = []
        elif cur_title:
            cur_lines.append(line)

    _flush_poem()
    return out


if __name__ == "__main__":
    res = parse_mnemonics_file(Path(__file__).resolve().parent.parent / "Reference" / "科屬口訣.txt")
    verses = sum(1 for v in res.values() if v.get("classicVerse"))
    poems = sum(1 for v in res.values() if v.get("poem"))
    print(f"Parsed mnemonics: {len(res)} family entries ({verses} classic verses, {poems} feature poems)")
    for k in ("F_magnoliaceae", "F_myrtaceae", "F_rubiaceae", "F_commelinaceae", "F_moraceae"):
        print(" ", k, "->", res.get(k))
