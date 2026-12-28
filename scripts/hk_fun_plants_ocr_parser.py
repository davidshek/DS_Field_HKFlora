#!/usr/bin/env python3
"""
《香港有趣植物 (1)》 & 《香港有趣植物 (2)》 Local WinRT OCR & Structured Parser
===============================================================================
Uses 4-worker parallel Windows WinRT (zh-Hant-HK + en-US) OCR (zero external deps),
permanently caches all 358 pages to gitignored `Reference/.hkfun_ocr_cache.json`,
and parses chapters + individual HK species / genus / family ecological stories!
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from cn_flora_ocr_parser import PS_WORKER_SCRIPT, _normalize_lines

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
CACHE_PATH = REF_DIR / ".hkfun_ocr_cache.json"

FUN_BOOKS = [
    {"vol": 1, "file": "香港有趣植物 (1).pdf", "totalPages": 198, "scale": 1.5, "bodyStart": 8},
    {"vol": 2, "file": "香港有趣植物 (2).pdf", "totalPages": 160, "scale": 1.5, "bodyStart": 10},
]

CJK_CH = r"\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"
CJK_P = r"，。；：、（）「」『』《》？！—·～~"
_RE_SP_CJK = re.compile(rf"(?<=[{CJK_CH}{CJK_P}])\s+(?=[{CJK_CH}{CJK_P}])")

HKFUN_OCR_FIXES = [
    ("冖", "一"),
    ("乛", "一"),
    ("挸", "視"),
    ("俓", "經"),
    ("犆物", "植物"),
    ("野社鵑", "野杜鵑"),
    ("野釷鵑", "野杜鵑"),
    ("花朶", "花朵"),
    ("花瓣", "花瓣"),
    ("大璵山", "大嶼山"),
    ("淡收塲", "淡收場"),
    ("極為為", "極為"),
    ("蹤影", "蹤影"),
    ("踪影", "蹤影"),
    ("内裡", "內裡"),
    ("内有", "內有"),
    ("人囗", "人口"),
    ("丶", "、"),
]


def _clean_hk_zh(s: str) -> str:
    s = (s or "").strip()
    s = _RE_SP_CJK.sub("", s)
    s = _RE_SP_CJK.sub("", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*,\s*", "，", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*;\s*", "；", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*:\s*", "：", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*\?\s*", "？", s)
    s = re.sub(rf"(?<=[{CJK_CH}])\s*!\s*", "！", s)
    for a, b in HKFUN_OCR_FIXES:
        s = s.replace(a, b)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def ensure_hkfun_ocr_cache(ref_dir: Path = REF_DIR, workers: int = 4) -> dict[str, Any]:
    cache_file = ref_dir / ".hkfun_ocr_cache.json"
    cache: dict[str, Any] = {"volumes": {}}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {"volumes": {}}
    vols = cache.setdefault("volumes", {})

    tmp_dir = Path(tempfile.mkdtemp(prefix="hkfun_ocr_"))
    try:
        ps1 = tmp_dir / "worker.ps1"
        ps1.write_text(PS_WORKER_SCRIPT, encoding="utf-8")

        for b in FUN_BOOKS:
            vkey = str(b["vol"])
            pdf_path = ref_dir / b["file"]
            if not pdf_path.exists():
                raise FileNotFoundError(f"Missing {pdf_path}")
            st = pdf_path.stat()
            sig = f"{st.st_size}:{int(st.st_mtime)}"
            vrec = vols.get(vkey, {})
            pages_acc: dict[str, Any] = vrec.get("pages", {}) if vrec.get("sig") == sig else {}
            total = b["totalPages"]

            missing = [p for p in range(1, total + 1) if str(p) not in pages_acc]
            if not missing:
                continue

            # Group missing pages into chunks of 12 pages
            chunks: list[tuple[int, int]] = []
            s = prev = missing[0]
            for p in missing[1:]:
                if p == prev + 1 and (p - s + 1) < 12:
                    prev = p
                else:
                    chunks.append((s, prev))
                    s = prev = p
            chunks.append((s, prev))

            print(f"  [HKFun Vol.{vkey}] OCR {len(missing)}/{total} pages across {len(chunks)} chunks ({workers} workers)...", flush=True)
            t0 = time.time()

            def _run_chunk(idx: int, p_s: int, p_e: int) -> dict[str, Any]:
                out_j = tmp_dir / f"v{vkey}_{idx}_{p_s}_{p_e}.json"
                subprocess.run(
                    [
                        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", str(ps1),
                        "-PdfPath", str(pdf_path.resolve()),
                        "-StartPage", str(p_s),
                        "-EndPage", str(p_e),
                        "-Scale", str(b["scale"]),
                        "-OutJsonPath", str(out_j),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                return json.loads(out_j.read_text(encoding="utf-8"))

            done = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(_run_chunk, i, cs, ce): (cs, ce) for i, (cs, ce) in enumerate(chunks)}
                for fut in concurrent.futures.as_completed(futs):
                    cd = fut.result()
                    cs_r, ce_r = futs[fut]
                    for p_i in range(cs_r, ce_r + 1):
                        v = cd.get(str(p_i), {})
                        pages_acc[str(p_i)] = {
                            "w": v.get("w", 0),
                            "h": v.get("h", 0),
                            "zh": _normalize_lines(v.get("zh")),
                            "en": _normalize_lines(v.get("en")),
                        }
                    done += 1
                    if done % 4 == 0 or done == len(chunks):
                        vols[vkey] = {"file": b["file"], "sig": sig, "totalPages": total, "pages": pages_acc}
                        cache_file.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                        print(f"    [HKFun Vol.{vkey}] {len(pages_acc)}/{total} pages cached ({time.time() - t0:.1f}s)", flush=True)

            vols[vkey] = {"file": b["file"], "sig": sig, "totalPages": total, "pages": pages_acc}
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return cache


def _norm_sci_key(s: str) -> str:
    s = (s or "").strip().lower()
    s = s.replace("/", "l")  # WinRT italic 'l' often OCR'd as '/' (e.g. ovalifo/ium -> ovalifolium, kiusianus)
    s = re.sub(r"[^a-z\s\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _extract_latin_candidates(en_lines: list[list[Any]], zh_lines: list[list[Any]]) -> list[tuple[int, str, str]]:
    """
    Find species/genus headings on a page: lines with `(Genus species)` or `(Genus spp.)` in EN
    paired with Chinese heading text at the same Y coordinate!
    Returns list of (y, latin_clean, zh_heading_clean).
    """
    hits: list[tuple[int, str, str]] = []
    for et, ex, ey, ew, eh in en_lines:
        # Match binomial `(Amorphophallus kiusianus)` or genus `(Arisaema spp.)` (allowing italic '/' -> 'l')
        m = re.search(r"\(\s*([A-Z][A-Za-z/]{2,}\s+[a-z/][a-z/\-]{2,}|[A-Z][A-Za-z/]{2,}\s+spp\.?)\s*\)", et)
        if not m:
            continue
        raw_lat = m.group(1).strip()
        lat = re.sub(r"([A-Za-z])/([A-Za-z])", r"\1l\2", raw_lat)
        lat = re.sub(r"([A-Za-z])/", r"\1l", lat)
        lat = re.sub(r"/([a-z])", r"l\1", lat)
        lat = re.sub(r"\s+", " ", lat).strip()
        # Exclude obvious non-botanical English parenthetical phrases
        w0 = lat.split()[0].lower()
        if w0 in ("the", "and", "for", "from", "with", "also", "see", "not", "only", "most", "some", "many", "new", "hong", "kong", "china", "jack", "part", "chapter"):
            continue
        # Find nearby ZH line at same Y
        zh_near = [ln for ln in zh_lines if abs(ln[2] - ey) <= 45]
        zh_near.sort(key=lambda z: z[1])
        zh_txt = _clean_hk_zh(" ".join(z[0] for z in zh_near))
        # Extract Chinese plant name right before '('
        zh_name = re.split(r"[\(（]", zh_txt)[0].strip()
        zh_name = re.sub(r"^[^\u4e00-\u9fff]+", "", zh_name)
        zh_name = re.sub(r"[^\u4e00-\u9fff]+$", "", zh_name)
        if not any(abs(ey - hy) <= 35 for hy, _, _ in hits):
            hits.append((ey, lat, zh_name))
    hits.sort()
    return hits


def parse_hk_fun_plants(
    hk_species_lookup: dict[str, dict[str, Any]],
    hk_genera_lookup: dict[str, dict[str, Any]],
    hk_families_lookup: dict[str, dict[str, Any]],
    ref_dir: Path = REF_DIR,
    workers: int = 4,
) -> dict[str, Any]:
    """
    Parse both volumes of 《香港有趣植物 (1) & (2)》 and map every chapter & species story
    directly onto existing HK species / genus / family IDs using:
      1. Exact / fuzzy Latin binomial & genus match from `(Latin name)` headings
      2. Exact HK Chinese name match for species/genera/families (e.g. 東亞魔芋, 瘤果槲寄生, 台灣相思, 天南星科)
    """
    cache = ensure_hkfun_ocr_cache(ref_dir, workers=workers)
    vols = cache.get("volumes", {})

    # Build fast lookup maps from provided HK taxonomy
    sp_by_bi: dict[str, str] = {}
    sp_by_zh: dict[str, str] = {}
    for sid, sp in hk_species_lookup.items():
        bk = _norm_sci_key(sp.get("sciShort", ""))
        parts = bk.split()
        if len(parts) >= 2:
            sp_by_bi.setdefault(f"{parts[0]} {parts[1]}", sid)
        for syn in sp.get("synonyms") or []:
            sb = _norm_sci_key(syn).split()
            if len(sb) >= 2:
                sp_by_bi.setdefault(f"{sb[0]} {sb[1]}", sid)
        for zf in (sp.get("zhHK", ""), sp.get("zhSZ", "")):
            for zname in re.split(r"[、，,；;（()）/\s]+", zf):
                zname = zname.strip()
                if len(zname) >= 2:
                    sp_by_zh.setdefault(zname, sid)
                    # Traditional/variant 臺灣 <-> 台灣
                    if "臺" in zname:
                        sp_by_zh.setdefault(zname.replace("臺", "台"), sid)
                    if "台" in zname:
                        sp_by_zh.setdefault(zname.replace("台", "臺"), sid)

    gen_by_key: dict[str, str] = {}
    gen_by_zh: dict[str, str] = {}
    for gid, g in hk_genera_lookup.items():
        gk = _norm_sci_key(g.get("sci", "")).split()
        if gk:
            gen_by_key.setdefault(gk[0], gid)
        for zf in (g.get("zhHK", ""), g.get("zhSZ", "")):
            for zname in re.split(r"[、，,；;（()）/\s]+", zf):
                zname = zname.strip()
                if len(zname) >= 2:
                    gen_by_zh.setdefault(zname, gid)
                    if zname.endswith("屬") and len(zname) >= 3:
                        gen_by_zh.setdefault(zname[:-1], gid)

    fam_by_zh: dict[str, str] = {}
    for fid, f in hk_families_lookup.items():
        for zf in (f.get("zhHK", ""), f.get("zhSZ", "")):
            for zname in re.split(r"[、，,；;（()）/\s]+", zf):
                zname = zname.strip()
                if len(zname) >= 2 and zname.endswith("科"):
                    fam_by_zh.setdefault(zname, fid)

    # Fuzzy binomial helper (handles single-char OCR typos like `kiusianus` / `on sa` when genus+zh match)
    def match_taxon(lat: str, zh_name: str) -> tuple[str, str]:
        """Returns (rank, id) or ('', '')"""
        nk = _norm_sci_key(lat)
        toks = nk.split()
        # 1. Exact Latin binomial match
        if len(toks) >= 2 and toks[1] not in ("sp", "spp"):
            bi = f"{toks[0]} {toks[1]}"
            if bi in sp_by_bi:
                return "species", sp_by_bi[bi]
        # 2. Exact HK Chinese species name match (longest suffix/clean match >= 2 chars)
        if zh_name:
            if zh_name in sp_by_zh:
                return "species", sp_by_zh[zh_name]
            # Handle minor OCR truncation like `灣思` vs full heading or prefix noise
            for l_sub in range(min(len(zh_name), 8), 2, -1):
                sub = zh_name[-l_sub:]
                if sub in sp_by_zh:
                    return "species", sp_by_zh[sub]
        # 3. Fuzzy binomial match within same genus (edit distance <= 2 on epithet!)
        if len(toks) >= 2 and toks[1] not in ("sp", "spp") and toks[0] in gen_by_key:
            g_pref = toks[0] + " "
            ep = toks[1]
            best_sid, best_score = "", 0
            for bi_k, sid in sp_by_bi.items():
                if not bi_k.startswith(g_pref):
                    continue
                ep2 = bi_k[len(g_pref):]
                if abs(len(ep) - len(ep2)) <= 3:
                    common = sum(1 for a, b in zip(ep, ep2) if a == b)
                    ratio = common / max(len(ep), len(ep2), 1)
                    if ratio >= 0.72 and ratio > best_score:
                        best_score = ratio
                        best_sid = sid
            if best_sid:
                return "species", best_sid
        # 4. Genus match (`(Arisaema spp.)` or genus of unmatched species)
        if toks and toks[0] in gen_by_key:
            return "genus", gen_by_key[toks[0]]
        if zh_name:
            if zh_name in gen_by_zh:
                return "genus", gen_by_zh[zh_name]
            if zh_name in fam_by_zh:
                return "family", fam_by_zh[zh_name]
        return "", ""

    species_stories: dict[str, list[dict[str, Any]]] = {}
    genus_stories: dict[str, list[dict[str, Any]]] = {}
    family_stories: dict[str, list[dict[str, Any]]] = {}

    def add_story(rank: str, tid: str, vol: int, chapter: str, title: str, lat: str, p_start: int, p_end: int, lines: list[str]):
        # Clean & join paragraphs
        clean_lines = [ln for ln in lines if len(re.findall(rf"[{CJK_CH}]", ln)) >= 5]
        body = "".join(clean_lines).strip()
        # Break into readable paragraphs after sentence ends every ~140-220 chars
        if len(body) < 35:
            return
        paras: list[str] = []
        buf = ""
        for seg in re.split(r"(?<=[。！？])", body):
            seg = seg.strip()
            if not seg:
                continue
            buf += seg
            if len(buf) >= 135:
                paras.append(buf)
                buf = ""
        if buf:
            if paras and len(buf) < 40:
                paras[-1] += buf
            else:
                paras.append(buf)
        text = "\n".join(paras)
        page_str = f"{p_start}" if p_start == p_end else f"{p_start}–{p_end}"
        rec = {
            "vol": vol,
            "chapter": chapter,
            "title": title,
            "lat": lat,
            "pages": page_str,
            "desc": text,
        }
        target_map = species_stories if rank == "species" else (genus_stories if rank == "genus" else family_stories)
        arr = target_map.setdefault(tid, [])
        # Merge if same vol & same title already appended
        if arr and arr[-1]["vol"] == vol and arr[-1]["title"] == title:
            arr[-1]["desc"] += "\n" + text
            arr[-1]["pages"] = f"{arr[-1]['pages'].split('–')[0]}–{p_end}"
        else:
            arr.append(rec)

    total_sections = 0
    for b in FUN_BOOKS:
        vnum = b["vol"]
        vdata = vols.get(str(vnum), {})
        pages = vdata.get("pages", {})
        total_p = b["totalPages"]

        cur_chapter = ""
        cur_rank = ""
        cur_tid = ""
        cur_title = ""
        cur_lat = ""
        cur_p_start = 0
        cur_p_end = 0
        cur_lines: list[str] = []

        def flush_cur():
            nonlocal cur_rank, cur_tid, cur_title, cur_lat, cur_lines, total_sections
            if cur_rank and cur_tid and cur_lines:
                add_story(cur_rank, cur_tid, vnum, cur_chapter, cur_title, cur_lat, cur_p_start, cur_p_end, cur_lines)
                total_sections += 1
            cur_rank = cur_tid = cur_title = cur_lat = ""
            cur_lines = []

        for pno in range(b["bodyStart"], total_p + 1):
            pg = pages.get(str(pno))
            if not pg or not pg.get("h"):
                continue
            ph = pg["h"]
            pw = pg["w"]
            zlines = sorted([ln for ln in pg.get("zh", []) if 90 < ln[2] < ph - 90], key=lambda z: (z[2], z[1]))
            elines = [ln for ln in pg.get("en", []) if 90 < ln[2] < ph - 90]
            if not zlines:
                continue

            # Detect Chapter title page (`CHAPTER 01` / `Chapter 09` near top)
            en_top = " ".join(ln[0] for ln in elines if ln[2] < ph * 0.35)
            zh_top = [_clean_hk_zh(ln[0]) for ln in zlines if ln[2] < ph * 0.35]
            if re.search(r"Ch[a-zA-Z\*]{2,6}r\s*\d*", en_top, re.I) or any(re.search(r"CHAPTER", t, re.I) for t in zh_top):
                # Look for short Chinese chapter name near top
                for zt in zh_top:
                    zc = re.sub(r"[A-Za-z0-9\s\*\.\-_:]+", "", zt).strip()
                    if 2 <= len(zc) <= 10 and not any(bad in zc for bad in ("目錄", "作者", "自序")):
                        flush_cur()
                        cur_chapter = zc
                        # Check if chapter itself is a HK family/genus/species intro (e.g. 天南星, 海芋, 魔芋, 山茶, 鳳眼藍)
                        rk_c, id_c = match_taxon("", zc)
                        if not rk_c and (zc + "科") in fam_by_zh:
                            rk_c, id_c = "family", fam_by_zh[zc + "科"]
                        if rk_c:
                            cur_rank, cur_tid, cur_title, cur_lat = rk_c, id_c, zc, ""
                            cur_p_start = cur_p_end = pno
                        break

            # Find Latin-parenthetical species/genus headings on this page
            lat_hits = _extract_latin_candidates(elines, zlines)
            # Also check headings containing exact HK Chinese species names (e.g. `東亞魔芋 (0 0 ha//us kiusianus)` where Latin OCR broke!)
            zh_only_hits: list[tuple[int, str, str]] = []
            for ln in zlines:
                zt = _clean_hk_zh(ln[0])
                # Check prefix before '(' OR full short standalone line
                pre_paren = re.split(r"[\(（]", zt)[0].strip()
                zc = re.sub(r"[^\u4e00-\u9fff]", "", pre_paren if ("(" in zt or "（" in zt) else zt)
                if 2 <= len(zc) <= 8 and zc in sp_by_zh and not any(abs(ln[2] - hy) <= 50 for hy, _, _ in lat_hits):
                    if len(pre_paren) <= 14 or len(zt) <= 16:
                        zh_only_hits.append((ln[2], "", zc))

            all_hits = sorted(lat_hits + zh_only_hits, key=lambda x: x[0])

            # Walk lines on page, switching active taxon whenever passing a heading Y
            hit_idx = 0
            for ln in zlines:
                y = ln[2]
                while hit_idx < len(all_hits) and y >= all_hits[hit_idx][0] - 20:
                    hy, hlat, hzh = all_hits[hit_idx]
                    hit_idx += 1
                    rk, tid = match_taxon(hlat, hzh)
                    if rk and tid:
                        if tid != cur_tid or rk != cur_rank:
                            flush_cur()
                            cur_rank, cur_tid = rk, tid
                            cur_title = hzh or (hk_species_lookup.get(tid, {}).get("zhHK") if rk == "species" else "") or hlat
                            cur_lat = hlat
                            cur_p_start = cur_p_end = pno
                        else:
                            cur_p_end = pno

                zt = _clean_hk_zh(ln[0])
                if not zt:
                    continue
                # Skip heading line itself & pure short photo captions (< 10 CJK chars and short)
                if cur_lat and any(w in zt for w in cur_lat.split()[:1]):
                    continue
                if len(re.findall(rf"[{CJK_CH}]", zt)) < 7:
                    continue
                if cur_rank and cur_tid:
                    cur_lines.append(zt)
                    cur_p_end = pno
                elif cur_chapter:
                    # Also check if a paragraph explicitly introduces a HK family (`天南星科植物為...`)
                    m_fam = re.match(rf"^([{CJK_CH}]{{2,6}}科)", zt)
                    if m_fam and m_fam.group(1) in fam_by_zh:
                        cur_rank, cur_tid = "family", fam_by_zh[m_fam.group(1)]
                        cur_title = m_fam.group(1)
                        cur_lat = ""
                        cur_p_start = cur_p_end = pno
                        cur_lines.append(zt)

        flush_cur()

    return {
        "source": "《香港有趣植物》第 1–2 冊（葉國樑著 · 郊野公園之友會／天地圖書）",
        "stats": {
            "speciesMatched": len(species_stories),
            "generaMatched": len(genus_stories),
            "familiesMatched": len(family_stories),
            "totalStories": sum(len(v) for v in species_stories.values())
            + sum(len(v) for v in genus_stories.values())
            + sum(len(v) for v in family_stories.values()),
        },
        "species": species_stories,
        "genera": genus_stories,
        "families": family_stories,
    }


if __name__ == "__main__":
    t0 = time.time()
    cache = ensure_hkfun_ocr_cache(REF_DIR, workers=4)
    print(f"OCR cache ready in {time.time() - t0:.1f}s!")
    # Quick test against compiled public index.json
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    sp_l = {s["id"]: {"sciShort": s["sShort"], "zhHK": s["zhHK"], "zhSZ": s["zhSZ"], "synonyms": s.get("syns", [])} for s in idx["species"] if s["hk"]}
    gn_l = {g["id"]: {"sci": g["sci"], "zhHK": g["zhHK"], "zhSZ": g["zhSZ"]} for g in idx["genera"] if g["hk"]}
    fm_l = {f["id"]: {"sci": f["sci"], "zhHK": f["zhHK"], "zhSZ": f["zhSZ"]} for f in idx["families"] if f["hk"]}
    res = parse_hk_fun_plants(sp_l, gn_l, fm_l, REF_DIR, workers=4)
    print("Parsed stats:", json.dumps(res["stats"], ensure_ascii=False, indent=2))
    print("\nSample matched species (first 12):")
    for sid, arr in list(res["species"].items())[:12]:
        sp = sp_l.get(sid, {})
        print(f"  {sid:12s} {sp.get('zhHK','')} ({sp.get('sciShort','')}) -> Vol.{arr[0]['vol']} p.{arr[0]['pages']} [{arr[0]['chapter']}]: {arr[0]['desc'][:80]}...")
    print("\nSample matched families:")
    for fid, arr in list(res["families"].items())[:8]:
        fm = fm_l.get(fid, {})
        print(f"  {fid:20s} {fm.get('zhHK','')} ({fm.get('sci','')}) -> Vol.{arr[0]['vol']} p.{arr[0]['pages']}: {arr[0]['desc'][:80]}...")
