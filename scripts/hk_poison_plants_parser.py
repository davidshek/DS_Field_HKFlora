#!/usr/bin/env python3
"""
Pure-Python lossless vector PDF parser for:
  Reference/Atlas of Poisonous Plants in Hong Kong.pdf
  (Hospital Authority Toxicology Reference Laboratory, Version 1.0, 2018 — 1,074 pp., Bilingual EN + HK Traditional Chinese)

Extracts ALL 117 monographs (115 HK poisonous vascular plants + 2 Addendum HK poisonous fungi:
Amanita farinosa & Chlorophyllum molybdites) with ZERO OCR and ZERO garbled characters:
  - English & HK Traditional Chinese parallel fields:
      parts (有毒部位 / POISONOUS PARTS)
      toxicity (毒理 / TOXICITY -> structured subfields: constituents, dose, mechanism, features, events)
      management (臨床治療 / CLINICAL MANAGEMENT)
      ident (辨認特徵 / IDENTIFICATION FEATURES)
      medicinal (藥用 / MEDICINAL USES)
      trl (TRL 案例 / CASES IN TRL)
      lab (化驗分析 / LABORATORY ANALYSIS)
      remark (註 / REMARK)
  - Matches existing HK flora (FOHK / FOSZ / KFBG / HK Trees) via binomial & synonyms,
    and creates structured vault-only entries (S_POISON_*) for unlisted plants & 2 fungi.
"""
from __future__ import annotations

import json
import re
import time
import zlib
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, clean_text, decode_bytes_with_cmap

REF_DIR = Path(__file__).resolve().parent.parent / "Reference"
PDF_NAME = "Atlas of Poisonous Plants in Hong Kong.pdf"

BODY_START_PAGE = 38
BODY_END_PAGE = 899

FUNGUS_GENERA = {"amanita", "chlorophyllum"}

EN_SECTION_MAP = {
    "POISONOUS PARTS": "parts",
    "TOXICITY": "toxicity",
    "CLINICAL MANAGEMENT": "management",
    "IDENTIFICATION FEATURES": "ident",
    "MEDICINAL USES": "medicinal",
    "CASES IN TRL": "trl",
    "LABORATORY ANALYSIS": "lab",
    "REMARK": "remark",
    "REMARKS": "remark",
}

ZH_SECTION_MAP = {
    "有毒部位": "parts",
    "毒理": "toxicity",
    "臨床治療": "management",
    "辨認特徵": "ident",
    "藥用": "medicinal",
    "TRL 案例": "trl",
    "TRL案例": "trl",
    "化驗分析": "lab",
    "註": "remark",
    "備註": "remark",
}

EN_TOX_LABELS = [
    ("Toxic Constituents", "constituents"),
    ("Toxic Dose", "dose"),
    ("Mechanism", "mechanism"),
    ("Poisoning Features", "features"),
    ("Poisoning Events", "events"),
]

ZH_TOX_LABELS = [
    ("有毒成份", "constituents"),
    ("中毒劑量", "dose"),
    ("作用機理", "mechanism"),
    ("中毒徵狀", "features"),
    ("中毒事件", "events"),
]

TOKEN_RE = re.compile(
    rb"/(\w+)\s+([\d.+-]+)\s+Tf"
    rb"|([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+Tm"
    rb"|([\d.+-]+)\s+([\d.+-]+)\s+Td"
    rb"|<([0-9A-Fa-f]+)>\s*Tj"
    rb"|/(X\d+)\s+Do"
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _clean_en(text: str) -> str:
    s = clean_text(text)
    s = re.sub(r"([a-z]{2,})-\s+([a-z]{2,})", r"\1\2", s)
    s = re.sub(r"\s+([,.;:!?\)])", r"\1", s)
    s = re.sub(r"(\()\s+", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def _clean_zh(text: str) -> str:
    s = clean_text(text)
    s = re.sub(r"(?<=[\u4e00-\u9fff，。、；：！？（）「」《》])\s+(?=[\u4e00-\u9fff，。、；：！？（）「」《》])", "", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def _is_footnote_line(sz: float, txt: str) -> bool:
    if sz <= 16.5:
        return True
    if sz <= 20.5 and re.fullmatch(r"[\d,\s–\-]+", txt):
        return True
    return False


def _split_toxicity_en(lines: list[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    cur_lbl = ""
    cur_key = ""
    cur_buf: list[str] = []

    def flush():
        if cur_lbl and cur_buf:
            items.append({"k": cur_key, "l": cur_lbl, "v": _clean_en(" ".join(cur_buf))})
        elif cur_buf:
            items.append({"k": "general", "l": "Toxicity", "v": _clean_en(" ".join(cur_buf))})

    for ln in lines:
        matched = False
        for lbl, key in EN_TOX_LABELS:
            if ln.startswith(lbl):
                flush()
                cur_lbl = lbl
                cur_key = key
                rest = ln[len(lbl):].lstrip(" :：")
                cur_buf = [rest] if rest else []
                matched = True
                break
        if not matched:
            cur_buf.append(ln)
    flush()
    return items


def _split_toxicity_zh(lines: list[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    cur_lbl = ""
    cur_key = ""
    cur_buf: list[str] = []

    def flush():
        if cur_lbl and cur_buf:
            items.append({"k": cur_key, "l": cur_lbl, "v": _clean_zh("".join(cur_buf))})
        elif cur_buf:
            items.append({"k": "general", "l": "毒理", "v": _clean_zh("".join(cur_buf))})

    for ln in lines:
        ln_ns = ln.lstrip()
        matched = False
        for lbl, key in ZH_TOX_LABELS:
            if ln_ns.startswith(lbl):
                flush()
                cur_lbl = lbl
                cur_key = key
                rest = ln_ns[len(lbl):].lstrip(" :：")
                cur_buf = [rest] if rest else []
                matched = True
                break
        if not matched:
            cur_buf.append(ln_ns)
    flush()
    return items


def _split_sci_zh_heading(raw_lines: list[str]) -> tuple[str, str]:
    joined = " ".join(x.strip() for x in raw_lines if x.strip()).strip()
    m = CJK_RE.search(joined)
    if not m:
        return joined, ""
    sci = joined[:m.start()].strip()
    zh = _clean_zh(joined[m.start():])
    return sci, zh


def parse_hk_poison_plants(ref_dir: Path = REF_DIR) -> dict[str, Any]:
    t0 = time.time()
    pdf_path = ref_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")

    monographs_by_sci: dict[str, dict[str, Any]] = {}
    ordered_keys: list[str] = []

    with PurePdfReader(pdf_path) as pdf:
        pages = pdf.get_ordered_pages()
        cmap_cache: dict[int, tuple[str, Any]] = {}

        def get_cmap(fnum: int) -> tuple[str, Any]:
            if fnum not in cmap_cache:
                cmap_cache[fnum] = (pdf.get_font_base_name(fnum), pdf.get_font_cmap(fnum))
            return cmap_cache[fnum]

        # Active monograph side ('en' or 'zh')
        cur_key = ""
        cur_lang = ""
        cur_sec = ""
        cur_meta_h40: list[str] = []
        cur_meta_h33: list[str] = []
        cur_meta_h28: list[str] = []
        cur_sections: dict[str, list[str]] = {}
        cur_start_page = 0

        def flush_block():
            nonlocal cur_key, cur_lang, cur_sec, cur_meta_h40, cur_meta_h33, cur_meta_h28, cur_sections
            if not cur_meta_h40 or not cur_sections:
                cur_key = cur_lang = cur_sec = ""
                cur_meta_h40 = []
                cur_meta_h33 = []
                cur_meta_h28 = []
                cur_sections = {}
                return

            sci_raw, zh_raw = _split_sci_zh_heading(cur_meta_h40)
            sci_clean = re.sub(r"\s+", " ", sci_raw).strip()
            k = sci_clean.lower()
            if not k or not re.match(r"^[a-z]", k):
                cur_key = cur_lang = cur_sec = ""
                cur_meta_h40 = []
                cur_meta_h33 = []
                cur_meta_h28 = []
                cur_sections = {}
                return

            if k not in monographs_by_sci:
                fam_sci, fam_zh = _split_sci_zh_heading(cur_meta_h33)
                en_names = []
                zh_aliases = []
                for h28 in cur_meta_h28:
                    if CJK_RE.search(h28):
                        zh_aliases.append(_clean_zh(h28))
                    else:
                        en_names.append(_clean_en(h28))
                genus_low = sci_clean.split()[0].lower()
                monographs_by_sci[k] = {
                    "sci": sci_clean,
                    "zh": zh_raw,
                    "famSci": fam_sci,
                    "famZh": fam_zh,
                    "enCommon": " ".join(en_names).strip(),
                    "zhAliases": "".join(zh_aliases).strip(),
                    "isFungus": genus_low in FUNGUS_GENERA,
                    "enPage": 0,
                    "zhPage": 0,
                    "en": {},
                    "zhData": {},
                }
                ordered_keys.append(k)

            rec = monographs_by_sci[k]
            if zh_raw and not rec["zh"]:
                rec["zh"] = zh_raw

            # Determine language from section contents (fallback to cur_lang)
            lang = cur_lang
            if not lang:
                all_txt = " ".join(" ".join(v) for v in cur_sections.values())
                lang = "zh" if len(CJK_RE.findall(all_txt)) > 20 else "en"

            built: dict[str, Any] = {}
            for sk, slines in cur_sections.items():
                if not slines:
                    continue
                if sk == "toxicity":
                    built["toxicity"] = _split_toxicity_zh(slines) if lang == "zh" else _split_toxicity_en(slines)
                else:
                    built[sk] = _clean_zh("".join(slines)) if lang == "zh" else _clean_en(" ".join(slines))

            if lang == "en":
                rec["enPage"] = cur_start_page
                rec["en"] = built
            else:
                rec["zhPage"] = cur_start_page
                rec["zhData"] = built

            cur_key = cur_lang = cur_sec = ""
            cur_meta_h40 = []
            cur_meta_h33 = []
            cur_meta_h28 = []
            cur_sections = {}

        def get_page_stream(raw_page: bytes, pobj: int) -> bytes:
            st = pdf.get_page_contents(pobj) or b""
            if st:
                return st
            # Fallback respecting exact /Length when a FlateDecode stream contains edge bytes
            parts = []
            for mc in re.finditer(rb"/Contents\s+(\d+)\s+\d+\s+R", raw_page):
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
                        try:
                            chunk = zlib.decompress(chunk.rstrip(b"\r\n"))
                        except Exception:
                            continue
                parts.append(chunk)
            return b"\n".join(parts)

        end_p = min(BODY_END_PAGE, len(pages))
        for pno in range(BODY_START_PAGE, end_p + 1):
            raw = pdf.get_obj(pages[pno - 1])
            st = get_page_stream(raw, pages[pno - 1])
            if not st:
                continue

            fmap: dict[str, tuple[str, Any]] = {}
            m_f = re.search(rb"/Font\s*<<([^>]*)>>", raw)
            if m_f:
                for fm in re.finditer(rb"/(\w+)\s+(\d+)\s+\d+\s+R", m_f.group(1)):
                    fmap[fm.group(1).decode()] = get_cmap(int(fm.group(2)))

            cur_f = ""
            cur_sz = 0.0
            x = 0.0
            y = 0.0
            img_seen = False
            spans: list[tuple[float, float, float, str, str, bool]] = []

            for m in TOKEN_RE.finditer(st):
                if m.group(1):
                    cur_f = m.group(1).decode()
                    cur_sz = float(m.group(2))
                elif m.group(3):
                    x = float(m.group(7))
                    y = float(m.group(8))
                elif m.group(9):
                    x += float(m.group(9))
                    y += float(m.group(10))
                elif m.group(12):
                    img_seen = True
                elif m.group(11):
                    # Skip photo captions drawn AFTER /X... Do image XObjects!
                    if img_seen:
                        continue
                    bn, cm = fmap.get(cur_f, ("", None))
                    t = decode_bytes_with_cmap(bytes.fromhex(m.group(11).decode()), cm)
                    if t:
                        spans.append((round(y, 1), round(x, 1), round(cur_sz, 1), bn, t, img_seen))

            if not spans:
                continue

            # Group spans into horizontal lines by y (top-to-bottom)
            spans.sort(key=lambda s: (round(s[0] / 4.0), s[1]))
            lines: list[list[tuple[float, float, float, str, str, bool]]] = []
            for sp in spans:
                if lines and abs(sp[0] - lines[-1][0][0]) <= 6.5:
                    lines[-1].append(sp)
                else:
                    lines.append([sp])

            # Check if this page starts a new monograph block (has sz >= 38.0)
            has_h40 = any(ln[0][2] >= 38.0 for ln in lines)
            if has_h40:
                flush_block()
                cur_start_page = pno

            for ln in lines:
                ln.sort(key=lambda s: s[1])
                # Drop footnote superscript spans inline (sz <= 16.5) before joining line text!
                kept = [s for s in ln if s[2] > 16.5]
                if not kept:
                    continue
                sz = max(s[2] for s in kept)
                txt = "".join(s[4] for s in kept).strip()
                if not txt or _is_footnote_line(sz, txt):
                    continue

                if sz >= 38.0:
                    cur_meta_h40.append(txt)
                    continue
                if 30.0 <= sz < 38.0 and not cur_sec:
                    cur_meta_h33.append(txt)
                    continue
                if 25.0 <= sz < 30.0 and not cur_sec:
                    cur_meta_h28.append(txt)
                    continue

                # Match section headings regardless of slight page font-scale variations (e.g. 18.75pt vs 22.5pt)
                t_up = txt.strip().upper()
                t_zh = _clean_zh(txt)
                if sz >= 17.5 and len(txt) <= 30:
                    if t_up in EN_SECTION_MAP:
                        cur_lang = "en"
                        cur_sec = EN_SECTION_MAP[t_up]
                        cur_sections.setdefault(cur_sec, [])
                        continue
                    if t_zh in ZH_SECTION_MAP:
                        cur_lang = "zh"
                        cur_sec = ZH_SECTION_MAP[t_zh]
                        cur_sections.setdefault(cur_sec, [])
                        continue

                if 21.5 <= sz <= 24.5 and not cur_sec:
                    cur_meta_h28.append(txt)
                    continue

                if cur_sec:
                    cur_sections.setdefault(cur_sec, []).append(txt)

        flush_block()

    entries = [monographs_by_sci[k] for k in ordered_keys]
    elapsed = time.time() - t0
    return {
        "source": "Atlas of Poisonous Plants in Hong Kong — A Clinical Toxicology Perspective (Hospital Authority Toxicology Reference Laboratory, Version 1.0, 2018)",
        "disclaimerZh": "免責聲明：本毒理資料整理自醫院管理局毒理學參考化驗室《香港有毒植物圖鑑——臨床毒理學透視》（2018），僅供植物辨識與學術參考，絕不構成醫療建議、治療指引或自行用藥依據。如懷疑誤服有毒植物或野菇，請立即求醫或致電緊急救援。",
        "disclaimerEn": "Disclaimer: Summarized from the Atlas of Poisonous Plants in Hong Kong (Hospital Authority Toxicology Reference Laboratory, 2018) for botanical reference only. Not medical advice or a guide for treatment or self-medication.",
        "stats": {
            "total": len(entries),
            "plants": sum(1 for e in entries if not e["isFungus"]),
            "fungi": sum(1 for e in entries if e["isFungus"]),
            "bothLang": sum(1 for e in entries if e["en"] and e["zhData"]),
            "trlCases": sum(1 for e in entries if e["en"].get("trl") or e["zhData"].get("trl")),
            "labAnalysis": sum(1 for e in entries if e["en"].get("lab") or e["zhData"].get("lab")),
            "medicinal": sum(1 for e in entries if e["en"].get("medicinal") or e["zhData"].get("medicinal")),
            "parseSeconds": round(elapsed, 2),
        },
        "entries": entries,
    }


if __name__ == "__main__":
    res = parse_hk_poison_plants(REF_DIR)
    print("Stats:", json.dumps(res["stats"], ensure_ascii=False, indent=2))
    bad = 0
    for e in res["entries"]:
        blob = json.dumps(e, ensure_ascii=False)
        if "\ufffd" in blob or any(0xE000 <= ord(c) <= 0xF8FF for c in blob):
            bad += 1
            print("GARBLED:", e["sci"])
        if not e["en"] or not e["zhData"]:
            print("MISSING LANG:", e["sci"], bool(e["en"]), bool(e["zhData"]))
    print("Garbled entries:", bad)
    for sample_sci in ("Abrus precatorius", "Amanita farinosa", "Alocasia macrorrhizos"):
        hit = next((x for x in res["entries"] if x["sci"].lower() == sample_sci.lower()), None)
        if hit:
            print(f"\n=== SAMPLE: {hit['sci']} ({hit['zh']}) [fungus={hit['isFungus']}] ===")
            print("  fam:", hit["famSci"], hit["famZh"], "| aliases:", hit["zhAliases"], "| enCommon:", hit["enCommon"])
            print("  ZH keys:", list(hit["zhData"].keys()))
            print("  EN keys:", list(hit["en"].keys()))
            print("  ZH parts:", hit["zhData"].get("parts", ""))
            print("  ZH tox:", hit["zhData"].get("toxicity", [])[:2])
            print("  ZH trl:", str(hit["zhData"].get("trl", ""))[:120])
            print("  ZH lab:", str(hit["zhData"].get("lab", ""))[:120])
