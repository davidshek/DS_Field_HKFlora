#!/usr/bin/env python3
"""Automated verification of compiled app/data JSON bundles."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "app" / "data"


def main() -> None:
    meta = json.loads((DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    idx = json.loads((DATA_DIR / "index.json").read_text(encoding="utf-8"))
    traits = json.loads((DATA_DIR / "traits.json").read_text(encoding="utf-8"))
    fams = json.loads((DATA_DIR / "families.json").read_text(encoding="utf-8"))
    gens = json.loads((DATA_DIR / "genera.json").read_text(encoding="utf-8"))
    s2t = json.loads((DATA_DIR / "s2t.json").read_text(encoding="utf-8"))

    # Load all species chunks
    sp_all = {}
    for i in range(8):
        ch = json.loads((DATA_DIR / "species_chunks" / f"sp_{i}.json").read_text(encoding="utf-8"))
        sp_all.update(ch)

    assert meta["stats"]["hkFamilies"] == 263, f"Expected 263 public HK families, got {meta['stats']['hkFamilies']}"
    assert meta["stats"]["hkSpecies"] == 3348, f"Expected 3348 public HK species, got {meta['stats']['hkSpecies']}"
    assert "S_HK_13421" in sp_all and sp_all["S_HK_13421"]["zhHK"] == "膜質線柱蘭"
    assert meta["stats"]["hkFerns"] == 233, f"Expected 233 public HK ferns, got {meta['stats']['hkFerns']}"
    assert "kfbgFernSpecies" not in meta["stats"], "Public meta.json must not leak kfbgFernSpecies!"
    assert "dictTerms" not in meta["stats"] and "latinTerms" not in meta["stats"], "Public meta.json must not leak dictionary stats!"
    assert len(idx["species"]) == len(sp_all), "Index species count != chunks species count"
    assert len(s2t["chars"]) > 800, "S2T char map unexpectedly small"

    # Verify Plant Type repair: zero invalid plant types among HK species
    valid_pt = {"被子植物（雙子葉植物）", "被子植物（單子葉植物）", "蕨類植物", "裸子植物"}
    bad_pt = [s["id"] for s in idx["species"] if s["hk"] and s["pt"] not in valid_pt]
    assert not bad_pt, f"Found {len(bad_pt)} HK species with invalid Plant Type: {bad_pt[:5]}"

    print("PASS: Core schema, counts, Plant Type repair & S2T verified!")

    # Verify organ splitting on 4 iconic HK species
    sp_by_short = {v["sciShort"].lower(): v for v in sp_all.values() if v["isHK"]}
    for name in ("acacia confusa", "ficus microcarpa", "rhodomyrtus tomentosa", "acanthus ilicifolius"):
        sp = sp_by_short.get(name)
        assert sp is not None, f"Missing {name}"
        print(f"\n=== {sp['sci']} ({sp['zhHK']} / {sp['zhSZ']}) [src={sp['src']}] ===")
        for lang, key in (("EN", "fohk"), ("ZH", "fosz")):
            block = sp.get(key)
            if not block:
                print(f"  {lang}: NONE")
                continue
            orgs = block["organs"]
            summary = {k: (v[:48] + "…" if len(v) > 48 else v) for k, v in orgs.items() if v}
            print(f"  {lang} organs: {summary}")
        print(f"  Traits ({len(sp['traits'])}): {sp['traits'][:12]}")

    # Verify key traits & indumentum overview
    print("\n=== Spot-check Key Traits & Indumentum ===")
    all_t = {t["id"]: t for t in traits["traits"]}
    all_t.update({t["id"]: t for t in traits["indumentum"]})
    for tid in ("ind_stellate", "ind_glandular", "ind_strigose", "ind_medifixed", "leaf_hair_stellate", "leaf_3veined", "leaf_phyllode", "fruit_legume", "habit_latex"):
        t = all_t[tid]
        ex = [(e["sci"], e["zh"]) for e in t["examples"][:3]]
        print(f"  {tid:20s} ({t['zh']} / {t['en']}): HK sp={t['hkSpeciesCount']}, fam={t['hkFamilyCount']} (direct={len(t['directFamilies'])}), gen={t['hkGenusCount']} (direct={len(t['directGenera'])}), ex={ex}")

    # Verify dichotomous keys have internal links
    fam_keys_linked = sum(1 for f in fams.values() for k in (f["keyEn"] + f["keyZh"]) if k["targetId"])
    gen_keys_linked = sum(1 for g in gens.values() for k in (g["keyEn"] + g["keyZh"]) if k["targetId"])
    print(f"\nPASS: Dichotomous keys linked -> Family->Genus links={fam_keys_linked}, Genus->Species links={gen_keys_linked}")
    assert fam_keys_linked > 500 and gen_keys_linked > 1500

    # Phase 2 Verification: top_keys.json, family_guides.json & Species Quick-ID
    top_keys = json.loads((DATA_DIR / "top_keys.json").read_text(encoding="utf-8"))
    fguides = json.loads((DATA_DIR / "family_guides.json").read_text(encoding="utf-8"))
    hk_fids = {f["id"] for f in idx["families"] if f["hk"]}
    reached = set()
    for sec in top_keys.values():
        for cp in sec.get("couplets", []):
            if cp.get("targetFamily"):
                reached.add(cp["targetFamily"])
            for fid in cp.get("familyChoices", []):
                reached.add(fid)
            if cp.get("nextSection"):
                assert cp["nextSection"] in top_keys, f"Broken nextSection: {cp['nextSection']}"
        for fid in sec.get("otherFamilies", []):
            reached.add(fid)
    assert reached == hk_fids, f"Top keys coverage mismatch: missing={hk_fids - reached}"
    assert len(top_keys["ferns"]["couplets"]) == 24, f"Expected 24 public fern family key leads, got {len(top_keys['ferns']['couplets'])}"
    curated_fams = sum(1 for v in fguides["families"].values() if v.get("core"))
    curated_gens = sum(1 for v in fguides["genera"].values() if v.get("core"))
    print(f"PASS: Phase 2/5 top_keys covers ALL {len(reached)}/{len(hk_fids)} HK families (incl. KFBG 58-couplet Fern Key)! Curated guides: {curated_fams} families, {curated_gens} genera.")

    print("\n=== Spot-check Phase 2 Species Field Quick-ID ===")
    for name in ("ficus microcarpa", "acacia confusa", "mallotus paniculatus", "rhodomyrtus tomentosa"):
        sp = sp_by_short.get(name)
        if not sp:
            continue
        q = sp.get("quickId", {})
        non_empty = {k: v for k, v in q.items() if v}
        print(f"  {sp['sciShort']} ({sp['zhHK']}): {non_empty}")

    # Phase 3 & Content Audit Zero-False-Positive Verification
    print("\n=== Phase 3 & Content Audit Verification ===")
    apg4 = json.loads((DATA_DIR / "apg4_map.json").read_text(encoding="utf-8"))
    assert apg4["totalFamilies"] == 263, f"Expected 263 public APG4 rows, got {apg4['totalFamilies']}"
    assert apg4["changedCount"] >= 60, f"Expected >=60 changed/split families, got {apg4['changedCount']}"
    for row in apg4["rows"]:
        assert row["targets"], f"Empty APG targets for {row['fohkSci']}"
        for t in row["targets"]:
            assert t["apgSci"] and t["apgZh"], f"Missing APG sci/zh in {row['fohkSci']}: {t}"

    # Verify iconic APG IV splits at species level
    assert sp_by_short["acacia confusa"]["apgFam"] == "Fabaceae"
    assert sp_by_short["acacia confusa"]["cuhkUrl"].endswith("/factsheet-pro/acacia-confusa/")
    assert sp_by_short["abelia chinensis"]["cuhkUrl"] == "", "Abelia chinensis must not have a guessed 404 CUHK URL"
    assert sp_by_short["callicarpa nudiflora"]["apgFam"] == "Lamiaceae"
    assert sp_by_short["glochidion eriocarpum"]["apgFam"] == "Phyllanthaceae"
    assert sp_by_short["ardisia crenata"]["apgFam"] == "Primulaceae"
    assert sp_by_short["eurya chinensis"]["apgFam"] == "Pentaphylacaceae"
    assert sp_by_short["avicennia marina"]["apgFam"] == "Acanthaceae"

    # Verify Content Audit bug fixes
    bad_syc = [s["id"] for s in idx["species"] if s["hk"] and s["fid"] != "F_moraceae" and "flower_syconium" in s["tr"]]
    assert not bad_syc, f"Non-Moraceae species tagged flower_syconium: {bad_syc[:5]}"

    bad_spaces = [v["id"] for v in sp_all.values() if v.get("illus") and " " in v["illus"]]
    assert not bad_spaces, f"Illustration URLs with unencoded spaces: {bad_spaces}"

    bambusa_hk = [s for s in idx["species"] if s["hk"] and s["gid"] == "G_bambusa"]
    bambusa_ok = sum(1 for s in bambusa_hk if "Bamboo 竹類" in sp_all[s["id"]]["quickId"]["growthForm"])
    assert bambusa_ok == len(bambusa_hk) and bambusa_ok == 45, f"Bambusa bamboo tagging mismatch: {bambusa_ok}/{len(bambusa_hk)}"

    non_poa_bam = [s["id"] for s in idx["species"] if s["hk"] and s["fid"] != "F_poaceae" and "Bamboo 竹類" in (sp_all[s["id"]].get("quickId") or {}).get("growthForm", [])]
    assert not non_poa_bam, f"Non-Poaceae tagged Bamboo: {non_poa_bam}"

    # Verify Reference/科屬口訣.txt integration
    poems_cnt = sum(1 for v in fguides["families"].values() if v.get("poem"))
    verses_cnt = sum(1 for v in fguides["families"].values() if v.get("classicVerse"))
    assert poems_cnt >= 95 and verses_cnt >= 25, f"Mnemonics count too low: verses={verses_cnt}, poems={poems_cnt}"
    assert "木蘭科" in fguides["families"]["F_magnoliaceae"]["classicVerse"]
    assert fguides["families"]["F_rubiaceae"]["poem"], "Missing Rubiaceae poem from 科屬口訣.txt"

    # Verify Mimosa diplotricha is NOT falsely marked Simple 單葉
    mim = sp_by_short.get("mimosa diplotricha")
    if mim:
        assert "Simple 單葉" not in mim["quickId"]["leafType"], "Mimosa diplotricha falsely marked Simple!"

    # Verify v3.5.0 Zero-Leakage Public Data & AES-256 Encrypted Vault Integrity
    print("\n=== v3.5.0 Zero-Leakage Public Bundle & Encrypted Vault Verification ===")
    assert not (DATA_DIR / "botanical_dict.json").exists(), "Plaintext botanical_dict.json must NOT exist in app/data/!"
    assert not (DATA_DIR / "latin_dict.json").exists(), "Plaintext latin_dict.json must NOT exist in app/data/!"
    assert not (DATA_DIR / "vault_hk_outdoor.json").exists(), "Plaintext vault_hk_outdoor.json must NOT exist!"
    assert not (DATA_DIR / "vault_hk_habitat.json").exists(), "Plaintext vault_hk_habitat.json must NOT exist!"
    assert "F_monachosoraceae" not in fams, "KFBG-only F_monachosoraceae leaked into public families.json!"
    kfbg_leaks_f = [k for k, v in fams.items() if v.get("zhSrc") == "kfbg"]
    kfbg_leaks_g = [k for k, v in gens.items() if v.get("zhSrc") == "kfbg"]
    kfbg_leaks_s = [k for k, v in sp_all.items() if v.get("zhSrc") == "kfbg" or k.startswith("S_KFBG_")]
    assert not kfbg_leaks_f and not kfbg_leaks_g and not kfbg_leaks_s, (
        f"KFBG leaked into public bundles: f={len(kfbg_leaks_f)}, g={len(kfbg_leaks_g)}, s={len(kfbg_leaks_s)}"
    )
    pub_fern_traits = [t for t in traits["traits"] if t["organ"] == "fern"]
    assert not pub_fern_traits, f"fern_* traits leaked into public traits.json: {len(pub_fern_traits)}"
    assert not any(o["id"] == "fern" for o in traits["organs"]), "fern organ leaked into public traits.json!"

    # Verify ZERO occurrence of local passphrase anywhere in app/ or scripts/
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "scripts"))
    from vault_crypto import decrypt_vault_to_json, load_vault_passphrase
    pw = load_vault_passphrase()
    for scan_dir in (ROOT / "app", ROOT / "scripts"):
        for fp in scan_dir.rglob("*"):
            if fp.is_file() and fp.suffix in (".js", ".html", ".css", ".json", ".py", ".txt", ".md"):
                txt = fp.read_text(encoding="utf-8", errors="ignore")
                assert pw not in txt, f"CRITICAL: Passphrase found in tracked file {fp}!"

    # Decrypt all 5 vaults & verify 100% lossless content restoration
    v_chk = decrypt_vault_to_json(DATA_DIR / "vault_check.enc", pw)
    assert v_chk.get("ok") is True, "vault_check.enc failed!"

    v_kfbg = decrypt_vault_to_json(DATA_DIR / "vault_kfbg.enc", pw)
    assert len(v_kfbg["familiesDetail"]) == 47, f"Expected 47 KFBG fern families in vault, got {len(v_kfbg['familiesDetail'])}"
    assert len(v_kfbg["generaDetail"]) == 96, f"Expected 96 KFBG fern genera in vault, got {len(v_kfbg['generaDetail'])}"
    assert len(v_kfbg["speciesDetail"]) >= 235, f"Expected >=235 KFBG fern species in vault, got {len(v_kfbg['speciesDetail'])}"
    # Verify 0 OCR noise species remain & missing Excel species were added
    kfbg_ids = set(v_kfbg["speciesDetail"].keys())
    for bad_id in ("S_KFBG_nephrolepis_exaltata", "S_KFBG_ctenitis_eatoni", "S_KFBG_allantodia_doederleinii"):
        assert bad_id not in kfbg_ids, f"OCR noise species {bad_id} was NOT cleaned!"
    kfbg_scis = " ".join(s.get("sciShort", "").lower() for s in v_kfbg["speciesDetail"].values())
    assert "adiantum capillus-junonis" in kfbg_scis, "Missing Adiantum capillus-junonis in vault_kfbg!"
    assert "salvinia molesta" in kfbg_scis, "Missing Salvinia molesta in vault_kfbg!"
    tw_cnt = sum(1 for m in v_kfbg.get("fernMetaById", {}).values() if m.get("zhTW"))
    assert tw_cnt >= 130, f"Expected >=130 Taiwan fern names matched, got {tw_cnt}"
    assert len(v_kfbg["fernTraits"]["traits"]) >= 30, "Missing fern traits in vault!"
    assert v_kfbg["fernTopKey"] and len(v_kfbg["fernTopKey"]["couplets"]) >= 110, "Missing 58-couplet KFBG fern key in vault!"
    cls_idx = v_kfbg.get("hkClassicsIndex", {})
    assert len(cls_idx.get("bentham", {}).get("s", [])) >= 650, "Missing bentham index in vault_kfbg!"
    assert len(cls_idx.get("kwangtung", {}).get("s", [])) >= 1200, "Missing kwangtung index in vault_kfbg!"
    assert len(cls_idx.get("edie", {}).get("s", [])) >= 130, "Missing edie index in vault_kfbg!"
    print(f"PASS: vault_kfbg.enc decrypted & verified! (47 fams, 96 gens, {len(v_kfbg['speciesDetail'])} sps, 0 OCR noise, {tw_cnt} Taiwan names, hkClassicsIndex ready)")

    v_hkt = decrypt_vault_to_json(DATA_DIR / "vault_hktrees.enc", pw)
    assert len(v_hkt["familyGuides"]) >= 14, f"Expected >=14 HK Trees families, got {len(v_hkt['familyGuides'])}"
    assert len(v_hkt["genusGuides"]) >= 2, f"Expected >=2 HK Trees genera, got {len(v_hkt['genusGuides'])}"
    total_hkt_sp = len(v_hkt["speciesOverlay"]) + len(v_hkt["newSpeciesIndex"])
    assert total_hkt_sp >= 240, f"Expected >=240 HK Trees species, got {total_hkt_sp}"
    print(f"PASS: vault_hktrees.enc decrypted & verified! ({len(v_hkt['familyGuides'])} fams, {len(v_hkt['genusGuides'])} gens, {len(v_hkt['speciesOverlay'])} matched + {len(v_hkt['newSpeciesIndex'])} new sps)")

    # Verify zero leakage of zhTW / kfbgNo / hktree / cn_flora / mabberley / v3.9.0 / v3.10.0 books in public bundles
    for fp in DATA_DIR.rglob("*.json"):
        txt = fp.read_text(encoding="utf-8")
        for forbidden in (
            '"zhTW"', '"kfbgNo"', '"hkTree"', "S_HKTREE_", "香港觀賞樹木彙編",
            '"hasCnFlora"', "中国维管植物", "中國維管植物", '"src":"cn"', '"F_acanthochlamydaceae"', '"F_biebersteiniaceae"',
            '"treeWalkBySp"', '"ovtBySp"', '"ecoRiverBySp"', '"dsdTreeBySp"', '"afcdOtherTreeBySp"', '"haLargeTreeBySp"', '"hydSpecDomain"', "古樹名木及石牆樹", "渠務署生態河道", "trig_stations", "三角網測站",
            "Mabberley's Plant-Book",
            "Dictionary of Bible Plants", "Botany for Gardeners", '"biblePlants"', "香港有趣植物", '"hkFun"',
            "Atlas of Poisonous Plants", "毒理學參考化驗室", '"hkPoison"', "S_POISON_", "Amanita farinosa",
            "香港中草藥", '"hkHerbs"', "S_HERB_",
            "The Hong Kong Naturalist", '"hkNaturalist"', "vault_hknat.json",
            "Ferns of Hong Kong", "Flora Hongkongensis", "Flora of Kwangtung",
            '"hkOmnibus"', "S_OMNI_", "杜羅華", "vault_hk_classics.json",
            "The Families and Genera of Vascular Plants", "vault_kubitzki.json", '"hkClassicsIndex"',
            "S_TWF_", '"twFern"', "郭城孟", "蕨類圖鑑", "vault_tw_ferns.json", "vault_tw_fern_drawings.json",
            "Fay-Wei Li", "ferns_survival", "vault_botany_ferns_imgs.json",
            "vault_hk_insects.json", "Checklist of Insects of Hong Kong", '"speciesHosts"', '"genusHosts"',
            "Ronse De Craene", "vault_floral_diagrams.json", "vault_floral_imgs.json", '"floral_diagrams"',
        ):
            assert forbidden not in txt, f"LEAK: {forbidden} found in public {fp.name}!"

    # Verify v3.10.0 HK Poisonous Plants (HA TRL 2018) inside vault_hktrees.enc
    hkp = v_hkt.get("hkPoison", {})
    hkp_st = hkp.get("stats", {})
    assert hkp_st.get("total") == 117, f"Expected 117 HK Poisonous monographs, got {hkp_st}"
    assert hkp_st.get("bothLang") == 117, f"Expected 117 bilingual monographs, got {hkp_st}"
    assert hkp_st.get("fungi") == 2, f"Expected 2 HK poisonous fungi, got {hkp_st}"
    assert hkp_st.get("trlCases", 0) >= 19, f"Low TRL cases count: {hkp_st}"
    hkp_blob = json.dumps(hkp, ensure_ascii=False)
    assert "\ufffd" not in hkp_blob and not any(0xE000 <= ord(c) <= 0xF8FF for c in hkp_blob), "Garbled text in hkPoison!"
    print(
        f"PASS: HK Poisonous Plants (HA TRL 2018) verified in vault_hktrees.enc! "
        f"({hkp_st['total']} monographs: {hkp_st['plants']} plants + {hkp_st['fungi']} fungi, {hkp_st['trlCases']} TRL cases, 0 garbled)"
    )

    # Verify v3.10.0 HK Medicinal Herbs (Vols 1-8) inside vault_hktrees.enc
    hkh = v_hkt.get("hkHerbs", {})
    hkh_st = hkh.get("stats", {})
    assert hkh_st.get("volumes") == 8, f"Expected all 8 volumes of HK Herbs, got {hkh_st}"
    assert hkh_st.get("total", 0) >= 720, f"Low HK Herbs entry count across 8 vols: {hkh_st}"
    print(
        f"PASS: HK Medicinal Herbs (Vols 1-8) verified in vault_hktrees.enc! "
        f"({hkh_st['total']} entries / {hkh_st['uniqueSpecies']} unique sps across {hkh_st['volumes']} vols: "
        f"{hkh_st['matched']} matched + {hkh_st['newSpecies']} new)"
    )

    # Verify v3.12.0 Urban Council HK Trees Omnibus + Bark inside vault_hktrees.enc
    hko = v_hkt.get("hkOmnibus", {})
    hko_st = hko.get("stats", {})
    assert hko_st.get("totalTrees", 0) >= 280, f"Low HK Tree Omnibus count: {hko_st}"
    assert hko_st.get("withBarkDesc", 0) >= 120, f"Low HK Tree Omnibus bark count: {hko_st}"
    print(
        f"PASS: Urban Council HK Trees Omnibus verified in vault_hktrees.enc! "
        f"({hko_st['totalTrees']} trees: {hko_st['matchedExisting']} matched + {hko_st['newSpecies']} new, {hko_st['withBarkDesc']} with Bark desc)"
    )

    # Verify v3.9.0 HK Fun Plants (Vol.1-2) inside vault_hktrees.enc
    hkfun = v_hkt.get("hkFun", {})
    hkf_st = hkfun.get("stats", {})
    assert hkf_st.get("speciesMatched", 0) >= 140, f"Low HK Fun Plants species count: {hkf_st}"
    assert hkf_st.get("totalStories", 0) >= 160, f"Low HK Fun Plants story count: {hkf_st}"
    print(
        f"PASS: HK Fun Plants (Vol.1-2) verified in vault_hktrees.enc! "
        f"({hkf_st['speciesMatched']} HK sps, {hkf_st['generaMatched']} HK gens, {hkf_st['totalStories']} stories)"
    )

    # Verify v3.9.0+ Botany for Gardeners + v3.12.0 Bonus Units Vault (vault_botany.enc)
    v_bot = decrypt_vault_to_json(DATA_DIR / "vault_botany.enc", pw)
    b_st = v_bot.get("stats", {})
    assert b_st.get("parts", 0) >= 9, f"Expected >=9 Botany parts (6 Capon + 3 HK bonus), got {b_st}"
    assert b_st.get("chapters", 0) >= 15, f"Expected >=15 Botany chapters, got {b_st}"
    assert b_st.get("sections", 0) >= 98, f"Low Botany sections count: {b_st}"
    assert b_st.get("glossaryTerms", 0) >= 350, f"Low Botany glossary terms: {b_st}"
    bot_all_txt = " ".join(
        s["d"] for p in v_bot["parts"] for ch in p["chapters"] for s in ch["sections"]
    ) + " " + " ".join(g["d"] for g in v_bot["glossary"])
    assert "\ufffd" not in bot_all_txt and not any(0xE000 <= ord(c) <= 0xF8FF for c in bot_all_txt), "Garbled text in vault_botany.enc!"
    assert "_Botany" not in bot_all_txt, "Prepress _Botany slug leaked into vault_botany.enc!"
    assert v_bot["glossary"][0]["t"].lower() == "abscisic acid", f"Unexpected first Botany glossary term: {v_bot['glossary'][0]}"
    bot_books = {p.get("bookId") for p in v_bot["parts"]}
    assert {"capon", "edie1978", "bentham1861", "omnibus", "twferns", "ferns_survival", "floral_diagrams"}.issubset(bot_books), f"Missing bookId tags in vault_botany: {bot_books}"
    fs_part = next((p for p in v_bot["parts"] if p.get("bookId") == "ferns_survival"), None)
    assert fs_part and len(fs_part.get("chapters", [])) == 12, f"Expected 12 chapters in ferns_survival, got {fs_part and len(fs_part.get('chapters', []))}"
    fs_secs = sum(len(c.get("sections", [])) for c in fs_part["chapters"])
    assert fs_secs >= 75, f"Low ferns_survival sections: {fs_secs}"
    fd_parts_v = [p for p in v_bot["parts"] if p.get("bookId") == "floral_diagrams"]
    assert len(fd_parts_v) == 3, f"Expected 3 parts for floral_diagrams Book #7, got {len(fd_parts_v)}"
    fd_ch_cnt = sum(len(p.get("chapters", [])) for p in fd_parts_v)
    assert fd_ch_cnt == 14, f"Expected 14 chapters in floral_diagrams, got {fd_ch_cnt}"
    print(
        f"PASS: vault_botany.enc decrypted & verified! "
        f"({len(bot_books)} books, {b_st['parts']} parts, {b_st['chapters']} chapters, {b_st['sections']} sections, {b_st['words']:,} words, {b_st['glossaryTerms']} glossary terms)"
    )

    # Verify v3.21.0 Floral Diagrams (2nd Ed., 2022) Vaults (vault_floral_diagrams.enc + vault_floral_imgs.enc)
    v_fd = decrypt_vault_to_json(DATA_DIR / "vault_floral_diagrams.enc", pw)
    fd_st = v_fd.get("stats", {})
    assert fd_st.get("monographs", 0) >= 175, f"Low Floral Diagrams monographs: {fd_st}"
    assert fd_st.get("matchedHkFams", 0) >= 155, f"Low Floral Diagrams HK families matched: {fd_st}"
    assert fd_st.get("matchedHkGens", 0) >= 95, f"Low Floral Diagrams HK genera matched: {fd_st}"
    assert fd_st.get("matchedHkSps", 0) >= 25, f"Low Floral Diagrams HK species matched: {fd_st}"
    assert v_fd.get("symbolTables", {}).get("tbl3_1", {}).get("imgKey") == "82573tbl3_1", "Missing Table 3.1 symbol legend!"
    fd_blob = json.dumps(v_fd, ensure_ascii=False)
    assert "\ufffd" not in fd_blob and not any(0xE000 <= ord(c) <= 0xF8FF for c in fd_blob), "Garbled text in vault_floral_diagrams.enc!"

    v_fdi = decrypt_vault_to_json(DATA_DIR / "vault_floral_imgs.enc", pw)
    fdi_map = v_fdi.get("images", {})
    assert len(fdi_map) >= 200, f"Low Floral Diagrams WebP image count: {len(fdi_map)}"
    assert "82573tbl3_1" in fdi_map and fdi_map["82573tbl3_1"].startswith("data:image/webp;base64,"), "Table 3.1 WebP missing/invalid!"
    print(
        f"PASS: vault_floral_diagrams.enc + vault_floral_imgs.enc decrypted & verified! "
        f"({fd_st['monographs']} monographs, HK {fd_st['matchedHkFams']}F/{fd_st['matchedHkGens']}G/{fd_st['matchedHkSps']}S, {len(fdi_map)} WebP plates, 0 garbled)"
    )

    # Verify v3.21.0 GBIF × APG IV / PPG I linear phylogenetic sort keys in index.json
    fam_p = {f["sci"]: f.get("p", 99999) for f in idx["families"]}
    assert all(isinstance(f.get("p"), int) and f["p"] < 89000 and f.get("ord") for f in idx["families"] if f.get("hk")), "Unplaced HK family in index.json!"
    assert all(isinstance(g.get("p"), int) and g.get("ord") for g in idx["genera"]), "Missing phylogenetic rank on genus!"
    assert all(isinstance(s.get("p"), int) and s.get("ord") for s in idx["species"]), "Missing phylogenetic rank on species!"
    assert fam_p["Lycopodiaceae"] < fam_p["Polypodiaceae"] < fam_p["Pinaceae"] < fam_p["Magnoliaceae"] < fam_p["Orchidaceae"] < fam_p["Fabaceae"] < fam_p["Asteraceae"], f"Bad phylo order: {fam_p}"
    print(f"PASS: GBIF × PPG I / Christenhusz / APG IV linear phylogenetic order verified across all {len(idx['families'])}F / {len(idx['genera'])}G / {len(idx['species'])}S!")

    v_fsi = decrypt_vault_to_json(DATA_DIR / "vault_botany_ferns_imgs.enc", pw)
    fsi_map = v_fsi.get("images", {})
    assert len(fsi_map) >= 60, f"Low Ferns Survival images count: {len(fsi_map)}"
    assert next(iter(fsi_map.values())).startswith("data:image/jpeg;base64,"), "Ferns image must be base64 JPEG!"
    print(f"PASS: vault_botany_ferns_imgs.enc decrypted & verified! ({len(fsi_map)} botanical plates & diagrams)")

    # Verify v3.18.0 AFCD Checklist of Insects of Hong Kong 2nd Ed. (vault_hk_insects.enc)
    v_ins = decrypt_vault_to_json(DATA_DIR / "vault_hk_insects.enc", pw)
    ins_st = v_ins.get("stats", {})
    assert len(v_ins.get("speciesHosts", {})) >= 1650, f"Low AFCD insect matched species: {len(v_ins.get('speciesHosts', {}))}"
    assert len(v_ins.get("genusHosts", {})) >= 600, f"Low AFCD insect matched genera: {len(v_ins.get('genusHosts', {}))}"
    assert len(v_ins.get("insects", [])) >= 3400, f"Low AFCD unique insects: {len(v_ins.get('insects', []))}"
    assert len(v_ins.get("enemies", [])) >= 500, f"Low AFCD linked natural enemies: {len(v_ins.get('enemies', []))}"
    assert ins_st.get("butterflyHostSpecies", 0) >= 500, f"Low butterfly host species: {ins_st}"
    assert ins_st.get("storedProductSpecies", 0) >= 30, f"Low stored product species: {ins_st}"
    assert "LEPI" in v_ins.get("orders", {}) and "HEMI" in v_ins.get("orders", {}), "Missing insect orders lookup!"
    print(
        f"PASS: vault_hk_insects.enc decrypted & verified! "
        f"({ins_st['matchedSpecies']} spp [{ins_st['butterflyHostSpecies']} butterflies, {ins_st['storedProductSpecies']} stored] "
        f"+ {ins_st['matchedGenera']} genera, {ins_st['uniqueInsects']} insects, {ins_st['uniqueEnemies']} natural enemies)"
    )

    # Verify v3.11.0 The Hong Kong Naturalist (1930-1941) Vault (vault_hknat.enc)
    v_hkn = decrypt_vault_to_json(DATA_DIR / "vault_hknat.enc", pw)
    hkn_st = v_hkn.get("stats", {})
    assert hkn_st.get("issues") == 36, f"Expected 36 HK Naturalist issues, got {hkn_st}"
    assert hkn_st.get("articles") == 443, f"Expected 443 HK Naturalist articles, got {hkn_st}"
    assert hkn_st.get("emptyArticles") == 0, f"Found empty articles in vault_hknat.enc: {hkn_st}"
    assert hkn_st.get("botanyArticles", 0) >= 85, f"Low botany articles count: {hkn_st}"
    assert hkn_st.get("linkedFamilies", 0) >= 90, f"Low linked HK families: {hkn_st}"
    assert hkn_st.get("linkedGenera", 0) >= 300, f"Low linked HK genera: {hkn_st}"
    assert hkn_st.get("linkedSpecies", 0) >= 240, f"Low linked HK species: {hkn_st}"
    assert len(v_hkn.get("taxonIndex", {}).get("f", {}).get("F_orchidaceae", [])) >= 15, "Low Orchidaceae backlinks!"
    bad_hkn = sum(1 for a in v_hkn["articles"] if not a.get("tx") or "\ufffd" in a["tx"] or any(0xE000 <= ord(c) <= 0xF8FF for c in a["tx"]))
    assert bad_hkn == 0, f"Found {bad_hkn} empty or garbled HK Naturalist articles!"
    print(
        f"PASS: vault_hknat.enc decrypted & verified! "
        f"({hkn_st['issues']} issues, {hkn_st['articles']} articles, {hkn_st['botanyArticles']} botany, "
        f"{hkn_st['linkedFamilies']}F/{hkn_st['linkedGenera']}G/{hkn_st['linkedSpecies']}S = {hkn_st['totalBacklinks']:,} backlinks, 0 empty/garbled)"
    )

    # Verify v3.12.0 3 Classic English HK Floras Vault (vault_hk_classics.enc)
    v_cls = decrypt_vault_to_json(DATA_DIR / "vault_hk_classics.enc", pw)
    ed_st = v_cls.get("edie1978", {}).get("stats", {})
    be_st = v_cls.get("bentham1861", {}).get("stats", {})
    kw_st = v_cls.get("kwangtung1912", {}).get("stats", {})
    assert ed_st.get("matchedSpecies", 0) >= 130, f"Low Edie 1978 matched ferns: {ed_st}"
    assert be_st.get("matchedSpecies", 0) >= 650, f"Low Bentham 1861 matched species: {be_st}"
    assert kw_st.get("matchedSpecies", 0) >= 1200, f"Low Dunn & Tutcher 1912 matched species: {kw_st}"
    cls_blob = json.dumps(v_cls, ensure_ascii=False)
    assert "\ufffd" not in cls_blob and not any(0xE000 <= ord(c) <= 0xF8FF for c in cls_blob), "Garbled text in vault_hk_classics.enc!"
    print(
        f"PASS: vault_hk_classics.enc decrypted & verified! "
        f"(Edie 1978={ed_st['matchedSpecies']}S/{ed_st['matchedGenera']}G/{ed_st['matchedFamilies']}F, "
        f"Bentham 1861={be_st['matchedSpecies']}S/{be_st['matchedFamilies']}F, "
        f"Dunn & Tutcher 1912={kw_st['matchedSpecies']}S/{kw_st['matchedFamilies']}F, 0 garbled)"
    )

    # Verify v3.13.0 Kubitzki 15-Vol 《The Families and Genera of Vascular Plants》 Vault (vault_kubitzki.enc)
    v_kub = decrypt_vault_to_json(DATA_DIR / "vault_kubitzki.enc", pw)
    kb_st = v_kub.get("stats", {})
    assert kb_st.get("volumes") == 15, f"Expected 15 Kubitzki volumes, got {kb_st}"
    assert kb_st.get("hkFamilies", 0) >= 240, f"Low Kubitzki HK families: {kb_st}"
    assert kb_st.get("matchedFamilies", 0) >= 340, f"Low Kubitzki total families: {kb_st}"
    assert kb_st.get("familyKeys", 0) >= 220, f"Low Kubitzki family keys: {kb_st}"
    assert kb_st.get("hkGenera", 0) >= 950, f"Low Kubitzki HK genera: {kb_st}"
    assert kb_st.get("matchedGenera", 0) >= 2200, f"Low Kubitzki total genera: {kb_st}"
    for req_kf in ("F_asteraceae", "F_poaceae", "F_euphorbiaceae", "F_moraceae", "F_araceae", "F_aspleniaceae"):
        assert req_kf in v_kub["families"], f"Missing expected family {req_kf} in vault_kubitzki.enc!"
    for req_kg in ("G_ficus", "G_bambusa", "G_ilex", "G_canarium"):
        assert req_kg in v_kub["genera"], f"Missing expected genus {req_kg} in vault_kubitzki.enc!"
    kub_blob = json.dumps(v_kub, ensure_ascii=False)
    assert "\ufffd" not in kub_blob and not any(0xE000 <= ord(c) <= 0xF8FF for c in kub_blob), "Garbled text in vault_kubitzki.enc!"
    print(
        f"PASS: vault_kubitzki.enc decrypted & verified! "
        f"(15 vols, {kb_st['matchedFamilies']} fams [HK={kb_st['hkFamilies']}, Keys={kb_st['familyKeys']}], "
        f"{kb_st['matchedGenera']} gens [HK={kb_st['hkGenera']}], 0 garbled)"
    )

    # Verify v3.14.0 + v3.15.0 HK Outdoor (28 offline layers) & Territory-wide Habitat Map Vaults
    v_od = decrypt_vault_to_json(DATA_DIR / "vault_hk_outdoor.enc", pw)
    od_st = v_od.get("stats", {})
    assert od_st.get("offlineLayers") == 31, f"Expected 31 offline outdoor layers, got {od_st}"
    assert od_st.get("hikingTrails", 0) >= 160, f"Low hiking trails count: {od_st}"
    assert od_st.get("treeWalkPanels", 0) >= 200 and od_st.get("treeWalkMatched", 0) >= 200, f"Low tree walk match: {od_st}"
    assert od_st.get("ovtTotal", 0) >= 700 and od_st.get("ovtMatched", 0) >= 700, f"Low OVT match: {od_st}"
    assert od_st.get("dsdEcoRivers") == 26, f"Expected 26 DSD Eco-Rivers, got {od_st}"
    assert od_st.get("dsdEcoRiverSpecies", 0) >= 700 and od_st.get("dsdEcoRiverLinks", 0) >= 4000, f"Low DSD Eco-River flora match: {od_st}"
    assert od_st.get("dsdTreesTotal", 0) >= 3200 and od_st.get("dsdTreesMatched", 0) >= 2800, f"Low DSD Trees match: {od_st}"
    assert od_st.get("ceddTreesTotal", 0) >= 70 and od_st.get("ceddTreesMatched", 0) >= 65, f"Low CEDD Trees match: {od_st}"
    assert od_st.get("afcdOtherTreesTotal", 0) >= 3500 and od_st.get("afcdOtherTreesMatched", 0) >= 3100, f"Low AFCD Other Trees match: {od_st}"
    assert od_st.get("haLargeTreesTotal", 0) >= 4300 and od_st.get("haLargeTreesMatched", 0) >= 4200, f"Low HA Large Trees match: {od_st}"
    assert any(m.get("key") == "live_archsd_trees" for m in v_od.get("liveTreeMeta", [])), "Missing live_archsd_trees in liveTreeMeta!"
    assert od_st.get("trigStations", 0) >= 220, f"Low LandsD Trig Stations count: {od_st}"
    assert od_st.get("marineParks") == 9, f"Expected 9 Marine Parks, got {od_st}"
    assert od_st.get("distancePosts", 0) >= 1000, f"Low distance posts count: {od_st}"
    assert len(v_od.get("hydSpecDomain", {})) >= 750, f"Low HyD SPEC_TYPE domain count: {len(v_od.get('hydSpecDomain', {}))}"
    assert len(v_kfbg.get("treeWalkBySp", {})) >= 80, f"Low treeWalkBySp in vault_kfbg: {len(v_kfbg.get('treeWalkBySp', {}))}"
    assert len(v_kfbg.get("ovtBySp", {})) >= 65, f"Low ovtBySp in vault_kfbg: {len(v_kfbg.get('ovtBySp', {}))}"
    assert len(v_kfbg.get("ecoRiverBySp", {})) >= 700, f"Low ecoRiverBySp in vault_kfbg: {len(v_kfbg.get('ecoRiverBySp', {}))}"
    assert len(v_kfbg.get("dsdTreeBySp", {})) >= 110, f"Low dsdTreeBySp in vault_kfbg: {len(v_kfbg.get('dsdTreeBySp', {}))}"
    assert len(v_kfbg.get("ceddTreeBySp", {})) >= 20, f"Low ceddTreeBySp in vault_kfbg: {len(v_kfbg.get('ceddTreeBySp', {}))}"
    assert len(v_kfbg.get("afcdOtherTreeBySp", {})) >= 180, f"Low afcdOtherTreeBySp in vault_kfbg: {len(v_kfbg.get('afcdOtherTreeBySp', {}))}"
    assert len(v_kfbg.get("haLargeTreeBySp", {})) >= 75, f"Low haLargeTreeBySp in vault_kfbg: {len(v_kfbg.get('haLargeTreeBySp', {}))}"
    print(
        f"PASS: vault_hk_outdoor.enc decrypted & verified! "
        f"({od_st['offlineLayers']} layers, {od_st['hikingTrails']} trails, {od_st['treeWalkMatched']}/{od_st['treeWalkPanels']} tree walks, "
        f"{od_st['ovtMatched']}/{od_st['ovtTotal']} OVT, {od_st['dsdEcoRivers']} DSD rivers [{od_st['dsdEcoRiverSpecies']} spp./{od_st['dsdEcoRiverLinks']} links], "
        f"{od_st['dsdTreesMatched']}/{od_st['dsdTreesTotal']} DSD trees, {od_st['ceddTreesMatched']}/{od_st['ceddTreesTotal']} CEDD trees, "
        f"{od_st['afcdOtherTreesMatched']}/{od_st['afcdOtherTreesTotal']} AFCD other trees, {od_st['haLargeTreesMatched']}/{od_st['haLargeTreesTotal']} HA large trees, "
        f"{od_st['trigStations']} trig stations, {od_st['marineParks']} marine parks)"
    )

    v_hab = decrypt_vault_to_json(DATA_DIR / "vault_hk_habitat.enc", pw)
    hab_classes = v_hab.get("classes", [])
    hab_polys = v_hab.get("polygons", [])
    assert len(hab_classes) >= 14, f"Expected >=14 habitat classes, got {len(hab_classes)}: {hab_classes}"
    assert len(hab_polys) >= 5000, f"Expected >=5000 habitat polygons, got {len(hab_polys)}"
    assert "Woodland" in hab_classes and "Mangrove" in hab_classes, f"Missing Woodland/Mangrove in habitat classes: {hab_classes}"
    print(
        f"PASS: vault_hk_habitat.enc decrypted & verified! "
        f"({len(hab_classes)} habitat classes, {len(hab_polys):,} simplified polygons)"
    )

    # Verify v3.16.0 Guo Cheng-Meng 《台灣蕨類圖鑑 1–2 冊》 Vaults (vault_tw_ferns.enc + vault_tw_fern_drawings.enc)
    v_twf = decrypt_vault_to_json(DATA_DIR / "vault_tw_ferns.enc", pw)
    twf_st = v_twf.get("stats", {})
    assert twf_st.get("totalSpecies", 0) >= 560, f"Low Taiwan Fern total species count: {twf_st}"
    assert twf_st.get("vol1Species", 0) >= 290, f"Low Taiwan Fern Vol.1 species count: {twf_st}"
    assert twf_st.get("vol2Species", 0) >= 260, f"Low Taiwan Fern Vol.2 species count: {twf_st}"
    assert twf_st.get("matchedExisting", 0) >= 115, f"Low HK overlapping fern match count: {twf_st}"
    assert twf_st.get("newTaiwanSpecies", 0) >= 430, f"Low Taiwan-only fern count: {twf_st}"
    assert twf_st.get("familyGuides", 0) >= 30, f"Low Taiwan Fern family guides count: {twf_st}"
    assert len(v_twf.get("newSpeciesIndex", [])) == len(v_twf.get("newSpeciesDetail", {})), "newSpeciesIndex/Detail mismatch!"
    twf_blob = json.dumps(v_twf, ensure_ascii=False)
    assert "\ufffd" not in twf_blob and not any(0xE000 <= ord(c) <= 0xF8FF for c in twf_blob), "Garbled text in vault_tw_ferns.enc!"

    v_twd = decrypt_vault_to_json(DATA_DIR / "vault_tw_fern_drawings.enc", pw)
    twd_map = v_twd.get("drawings", {})
    assert len(twd_map) >= 540, f"Low Taiwan Fern line drawings count: {len(twd_map)}"
    sample_d = next(iter(twd_map.values()))
    assert sample_d.startswith("data:image/png;base64,"), "Drawing must be base64 PNG data URL!"
    print(
        f"PASS: vault_tw_ferns.enc + vault_tw_fern_drawings.enc decrypted & verified! "
        f"({twf_st['totalSpecies']} spp. [V1={twf_st['vol1Species']}, V2={twf_st['vol2Species']}] | "
        f"HK matched={twf_st['matchedExisting']}, TW new={twf_st['newTaiwanSpecies']}, "
        f"{twf_st['familyGuides']} family guides, {len(twd_map)} B&W line drawings, RedList={twf_st['redListCount']}, 0 garbled)"
    )

    # Verify v3.8.0 Mabberley's Plant-Book (4th ed.) Vault (vault_mabberley.enc)
    v_mab = decrypt_vault_to_json(DATA_DIR / "vault_mabberley.enc", pw)
    m_st = v_mab.get("stats", {})
    assert m_st.get("totalEntries", 0) >= 20000, f"Low Mabberley entry count: {m_st}"
    assert m_st.get("authors", 0) >= 3000, f"Low Mabberley author count: {m_st}"
    assert m_st.get("abbrevs", 0) >= 500, f"Low Mabberley abbrev count: {m_st}"
    mab_bad = sum(1 for e in v_mab["entries"] if "\ufffd" in e["d"] or any(0xE000 <= ord(c) <= 0xF8FF for c in e["d"]))
    assert mab_bad == 0, f"Found {mab_bad} garbled Mabberley entries!"
    mab_map = {}
    for e in v_mab["entries"]:
        mab_map.setdefault(e["t"].lower(), e)
    for req_t in ("sapindaceae", "fagaceae", "rosaceae", "ficus", "acacia", "fadyenia", "adoxa"):
        assert req_t in mab_map, f"Missing expected Mabberley entry: {req_t}"
    assert "Tectaria" in (mab_map["fadyenia"].get("eq") or []), "Missing Fadyenia = Tectaria synonym link!"
    auth_keys = {a["a"].lower() for a in v_mab["authors"]}
    for req_au in ("l.", "l.f.", "merr.", "benth.", "hook.f.", "hance", "aiton", "hassk."):
        assert req_au in auth_keys, f"Missing expected Mabberley author: {req_au}"
    print(
        f"PASS: vault_mabberley.enc decrypted & verified! "
        f"({m_st['totalEntries']:,} entries, {m_st['authors']:,} authors, {m_st['abbrevs']} abbrevs, 0 garbled)"
    )

    # Verify v3.7.0 Chinese Vascular Plant 3-Book Vault (vault_cn_flora.enc)
    v_cn = decrypt_vault_to_json(DATA_DIR / "vault_cn_flora.enc", pw)
    cn_st = v_cn.get("stats", {})
    assert cn_st.get("hkFamiliesCovered", 0) >= 250, f"Low CN Flora HK family coverage: {cn_st}"
    assert cn_st.get("hkGeneraCovered", 0) >= 1200, f"Low CN Flora HK genus coverage: {cn_st}"
    assert cn_st.get("newFamilies", 0) >= 130, f"Low CN Flora China-only families: {cn_st}"
    assert cn_st.get("newGenera", 0) >= 1800, f"Low CN Flora China-only genera: {cn_st}"
    assert cn_st.get("floraKeys", 0) >= 180, f"Low CN Flora genus keys: {cn_st}"
    for req_fid in ("F_rosaceae", "F_rutaceae", "F_sapindaceae", "F_araceae", "F_calycanthaceae", "F_aceraceae", "F_adoxaceae"):
        assert req_fid in v_cn["familyInfo"], f"Missing expected family {req_fid} in vault_cn_flora!"
    assert v_cn["familyInfo"]["F_sapindaceae"].get("flora", {}).get("k"), "Missing Sapindaceae genus key!"
    assert v_cn["familyInfo"]["F_aceraceae"].get("apgAlias") == "Sapindaceae", "Missing APG IV alias on F_aceraceae!"
    assert "G_ficus" in v_cn["genusInfo"] and "G_calycanthus" in v_cn["genusInfo"], "Missing Ficus/Calycanthus in vault_cn_flora!"
    assert "F_adoxaceae" in v_cn["newFamiliesDetail"], "Missing China-only F_adoxaceae in newFamiliesDetail!"
    print(
        f"PASS: vault_cn_flora.enc decrypted & verified! "
        f"(HK {cn_st['hkFamiliesCovered']} fams / {cn_st['hkGeneraCovered']} gens + "
        f"China-only {cn_st['newFamilies']} fams / {cn_st['newGenera']} gens, {cn_st['floraKeys']} family keys)"
    )

    # Verify enriched Taiwan-name Excel output exists
    xl_out = ROOT / "Reference" / "香港蕨類名錄20260127_ver.KFBG2003_已補台灣名.xlsx"
    assert xl_out.exists() and xl_out.stat().st_size > 10000, "Missing enriched Taiwan fern Excel!"
    print(f"PASS: Enriched Excel verified: {xl_out.name} ({xl_out.stat().st_size // 1024} KB)")

    bdict = decrypt_vault_to_json(DATA_DIR / "vault_en_dict.enc", pw)
    assert bdict["stats"]["totalTerms"] >= 5000, f"Expected >=5000 dict terms, got {bdict['stats']['totalTerms']}"
    assert bdict["stats"].get("floralDiagramsTerms", 0) >= 250, f"Low Floral Diagrams glossary merge: {bdict['stats']}"
    bdict_map = {e["t"].lower(): e for e in bdict["entries"]}
    for chk_w in ("acuminate", "glabrous", "puberulent", "stellate", "stipule", "indusium", "caducous", "abaxial", "accrescent"):
        assert chk_w in bdict_map and bdict_map[chk_w]["defs"], f"Missing key dictionary term: {chk_w}"
    print(f"PASS: vault_en_dict.enc decrypted & verified! ({bdict['stats']['totalTerms']:,} terms, incl. {bdict['stats']['floralDiagramsTerms']} Floral Diagrams 2022)")

    ldict = decrypt_vault_to_json(DATA_DIR / "vault_latin_dict.enc", pw)
    assert ldict["stats"]["totalTerms"] >= 18000, f"Expected >=18000 Latin terms, got {ldict['stats']['totalTerms']}"
    assert ldict["stats"]["totalLore"] >= 900, f"Expected >=900 flower lore entries, got {ldict['stats']['totalLore']}"
    by_src = ldict["stats"]["bySource"]
    for sk in ("Gledhill", "JohnsonSmith", "Harrison", "Dietz"):
        assert by_src.get(sk, 0) >= 900, f"Low/missing Latin source {sk}: {by_src.get(sk, 0)}"
    bad_pua = sum(1 for e in ldict["entries"] for d in e["defs"] if "\ufffd" in d["d"] or any(0xE000 <= ord(c) <= 0xF8FF for c in d["d"]))
    assert bad_pua == 0, f"Found {bad_pua} garbled Latin entries!"

    # Verify v3.9.0 A Dictionary of Bible Plants inside vault_latin_dict.enc
    bplants = ldict.get("biblePlants", [])
    assert len(bplants) >= 85, f"Low Bible Plants entry count: {len(bplants)}"
    bp_titles = {e["t"].lower(): e for e in bplants}
    for req_bp in ("acacia", "fig", "pomegranate", "saffron", "wormwood", "olive"):
        assert req_bp in bp_titles, f"Missing expected Bible plant: {req_bp}"
    bp_all_txt = " ".join((e.get("q", "") + " " + e.get("d", "")) for e in bplants)
    assert "\ufffd" not in bp_all_txt and not any(0xE000 <= ord(c) <= 0xF8FF for c in bp_all_txt), "Garbled text in biblePlants!"
    assert " rst " not in bp_all_txt and " ower" not in bp_all_txt, "Palatino fi/fl ligature dropout in biblePlants!"
    print(f"PASS: vault_latin_dict.enc decrypted & verified! ({ldict['stats']['totalTerms']:,} Latin terms + {ldict['stats']['totalLore']:,} flower lore + {len(bplants)} Bible plants)")
    print("PASS: ZERO plaintext leakage in public app/data/ and ZERO passphrase trace in app/ & scripts/!")

    print(f"PASS: Phase 3 verified! Public APG4={apg4['totalFamilies']} fams ({apg4['changedCount']} changed/split), "
          f"CUHK verified={meta['stats']['cuhkVerifiedSpecies']}, Mnemonics={verses_cnt} verses / {poems_cnt} poems, "
          f"0 syconium FPs, 0 URL spaces, 45/45 Bambusa tagged.")


if __name__ == "__main__":
    main()
