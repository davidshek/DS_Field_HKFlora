#!/usr/bin/env python3
"""
《Floral Diagrams: An Aid to Understanding Flower Morphology and Evolution》
(2nd Edition, Louis P. Ronse De Craene, Cambridge University Press, 2022)
Pure Python Standard-Library + Pillow EPUB Compiler (v3.21.0, Phase 25)
==========================================================================
Reads the read-only EPUB in `Reference/` and compiles 4 clean outputs:
  1. `botany_parts` (3 Parts / 14 Chapters -> merged into `vault_botany.enc` as Book #7)
     - Part I  : Introduction to Floral Diagrams (Ch. 1–3, incl. Table 3.1 Symbol Key)
     - Part II : Floral Diagrams in the Major Clades of Flowering Plants (Ch. 4–11)
     - Part III: Conclusions (Ch. 12–14)
     - Embeds `[[FDIMG:key|caption]]` figure anchors, `[[FORMULA:...]]` Unicode floral
       formulas (preserving superior/inferior/half-inferior ovary styling), and clickable
       App taxon links (`taxa`).
  2. `floral_diagrams_index` -> encrypted lazy-loaded `app/data/vault_floral_diagrams.enc`
     - Structured 177 Family Monographs (general formula, example species formulas,
       linked floral diagram figures, concise floral morphology summary, classroom `secId`)
     - Pre-computed 3-tier App ID maps (`byFamId`, `byGenId`, `bySpId`) including APG IV
       merges/splits so virtually every angiosperm Family, Genus & Species in the App
       resolves cleanly!
     - Symbol legend table keys (`82573tbl3_1`, `82573tbl2_1`).
  3. `floral_imgs_payload` -> encrypted lazy-loaded `app/data/vault_floral_imgs.enc`
     - All 203 genuine botanical floral diagrams & symbol tables compressed to crisp WebP
       (max width 760px, q=72, ~3.5 MB total), cached in gitignored
       `Reference/.floral_diagrams_imgs_cache.json`.
  4. `glossary_terms` -> 280 floral morphology Glossary entries merged into
     `vault_en_dict.enc` & Botany Book Glossary.
"""
from __future__ import annotations

import base64
import html
import io
import json
import re
import time
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
EPUB_NAME = "Floral Diagrams An Aid to Understanding Flower Morphology and Evolution.epub"
IMG_CACHE_PATH = REF_DIR / ".floral_diagrams_imgs_cache.json"
IMG_CACHE_VERSION = 1

SKIP_IMG_PREFIXES = ("icon_", "logo", "cover")

# Subfamily / classical family statement titles -> parent/related families
SUBFAMILY_TO_FAMILIES: dict[str, list[str]] = {
    "leguminosae": ["Fabaceae", "Caesalpiniaceae", "Mimosaceae", "Papilionaceae"],
    "mimosoid clade": ["Mimosaceae", "Fabaceae"],
    "detarioideae": ["Caesalpiniaceae", "Fabaceae"],
    "cercidoideae": ["Caesalpiniaceae", "Fabaceae"],
    "papilionoideae": ["Fabaceae", "Papilionaceae"],
    "byttnerioideae": ["Sterculiaceae", "Malvaceae"],
    "tilioideae": ["Tiliaceae", "Malvaceae"],
    "sterculioideae": ["Sterculiaceae", "Malvaceae"],
    "malvoideae": ["Malvaceae", "Bombacaceae"],
    "theophrastoideae": ["Primulaceae", "Myrsinaceae"],
    "primuloideae": ["Primulaceae"],
    "compositae": ["Asteraceae"],
    "gramineae": ["Poaceae"],
    "palmae": ["Arecaceae"],
    "umbelliferae": ["Apiaceae"],
    "cruciferae": ["Brassicaceae"],
    "labiatae": ["Lamiaceae"],
    "guttiferae": ["Clusiaceae"],
}

# Classical & APG IV family synonyms to ensure maximum accurate matching to FOHK/FOSZ/CN families
FAMILY_SYNONYM_MAP: dict[str, list[str]] = {
    "asteraceae": ["compositae"],
    "fabaceae": ["leguminosae", "caesalpiniaceae", "mimosaceae", "papilionaceae"],
    "poaceae": ["gramineae"],
    "arecaceae": ["palmae"],
    "apiaceae": ["umbelliferae"],
    "brassicaceae": ["cruciferae"],
    "lamiaceae": ["labiatae", "verbenaceae"],
    "clusiaceae": ["guttiferae"],
    "schisandraceae": ["illiciaceae"],
    "malvaceae": ["bombacaceae", "sterculiaceae", "tiliaceae"],
    "apocynaceae": ["asclepiadaceae"],
    "amaranthaceae": ["chenopodiaceae"],
    "araceae": ["lemnaceae"],
    "asparagaceae": ["agavaceae", "ruscaceae", "dracaenaceae"],
    "asphodelaceae": ["aloeaceae", "xanthorrhoeaceae"],
    "convolvulaceae": ["cuscutaceae"],
    "sapindaceae": ["aceraceae", "hippocastanaceae"],
    "papaveraceae": ["fumariaceae"],
    "salicaceae": ["flacourtiaceae"],
    "cornaceae": ["alangiaceae"],
    "primulaceae": ["myrsinaceae", "theophrastaceae", "maesaceae"],
    "lythraceae": ["punicaceae", "sonneratiaceae", "trapaceae"],
    "adoxaceae": ["viburnaceae"],
    "viburnaceae": ["adoxaceae"],
    "santalaceae": ["viscaceae"],
    "scrophulariaceae": ["buddlejaceae", "myoporaceae"],
    "plantaginaceae": ["callitrichaceae"],
    "dioscoreaceae": ["taccaceae"],
    "alismataceae": ["limnocharitaceae"],
    "typhaceae": ["sparganiaceae"],
    "campanulaceae": ["lobeliaceae"],
    "caprifoliaceae": ["valerianaceae", "dipsacaceae"],
    "cannabaceae": ["ulmaceae"],
    "polygalaceae": ["xanthophyllaceae"],
    "celastraceae": ["hippocrateaceae", "parnassiaceae"],
    "capparaceae": ["cleomaceae"],
    "euphorbiaceae": ["phyllanthaceae"],
    "gentianaceae": ["loganiaceae"],
    "theaceae": ["pentaphylacaceae"],
}


def _strip_kobo(raw: str) -> str:
    """Strip Kobo EPUB wrapper spans and index anchors while preserving semantic tags."""
    s = re.sub(r'<a\s+class="target index"[^>]*/>', "", raw)
    s = re.sub(r'<a\s+id="page_(\d+)"[^>]*/>', r"[[PG:\1]]", s)
    s = re.sub(r'<span[^>]*class="koboSpan"[^>]*>', "", s)
    # Remove matching closing spans carefully: easiest is to unwrap koboSpan before stripping tags
    return s


def _strip_all_tags(raw: str) -> str:
    s = re.sub(r'<a\s+id="page_\d+"[^>]*/>', "", raw)
    s = re.sub(r"<br\s*/?>", " ", raw, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _encode_formula_html(raw_html: str) -> str:
    """
    Convert floral formula HTML into clean plain text with lightweight semantic
    markers for superior (underline), inferior (overline/macron), and superscript/subscript.
    """
    s = raw_html
    # Unwrap koboSpan & altfont spans
    s = re.sub(r'<span[^>]*class="koboSpan"[^>]*>(.*?)</span>', r"\1", s, flags=re.S)
    # Repeat once for nested koboSpan
    s = re.sub(r'<span[^>]*class="koboSpan"[^>]*>(.*?)</span>', r"\1", s, flags=re.S)
    s = re.sub(r'<span[^>]*class="unicode-altfont[^"]*"[^>]*>(.*?)</span>', r"\1", s, flags=re.S)
    # Preserve superior ovary underline: <span class="underline">G</span> -> [[SUP:G]]
    s = re.sub(r'<span[^>]*class="underline"[^>]*>(.*?)</span>', lambda m: f"[[SUP:{_strip_all_tags(m.group(1))}]]", s, flags=re.S)
    # Preserve overline if present
    s = re.sub(r'<span[^>]*class="overline"[^>]*>(.*?)</span>', lambda m: f"[[INF:{_strip_all_tags(m.group(1))}]]", s, flags=re.S)
    # Handle Ğ / Ḡ / Ḡ (combining macron/breve used by CUP EPUB for inferior ovary!)
    s = s.replace("Ğ", "[[INF:G]]").replace("Ḡ", "[[INF:G]]").replace("G\u0304", "[[INF:G]]").replace("G\u0306", "[[INF:G]]")
    # Handle -G- (half-inferior ovary in Ronse De Craene's notation)
    s = re.sub(r"-G-", "[[HALF:G]]", s)
    # Preserve <sup> and <sub>
    s = re.sub(r"<sup[^>]*>(.*?)</sup>", lambda m: f"^{_strip_all_tags(m.group(1))}", s, flags=re.S)
    s = re.sub(r"<sub[^>]*>(.*?)</sub>", lambda m: f"_{_strip_all_tags(m.group(1))}", s, flags=re.S)
    s = _strip_all_tags(s)
    # Clean stray spaces around markers
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _norm_bi(sci: str) -> str:
    s = re.sub(r"\([^)]*\)", " ", sci or "").strip()
    s = re.sub(r"[×x]\s*", "", s)
    toks = re.findall(r"[A-Za-z][A-Za-z\-]*", s)
    if len(toks) >= 2:
        return f"{toks[0].lower()} {toks[1].lower()}"
    return toks[0].lower() if toks else ""


def _is_formula_line(text: str) -> bool:
    t = text.strip()
    if not t or len(t) > 260:
        return False
    if re.search(r"^(?:General (?:floral )?formula|Staminate|Pistillate|Bisexual|Male|Female|Ray|Disc|Disk|Terminal|Lateral|Cleistogamous|Chasmogamous)", t, re.I):
        if re.search(r"[✶✳✱✴⊕⟷↔→↓↗↖↺↻]|(?:\b[PKCAG]\s*[\(\[0-9∞])|\[\[(?:SUP|INF|HALF):G\]\]", t):
            return True
    if re.match(r"^(?:\(?[✶✳✱✴⊕⟷↔→↓↗↖↺↻☿♂♀]+\)?)", t) and re.search(r"(?:\b[PKCAG]\s*[\(\[0-9∞])|\[\[(?:SUP|INF|HALF):G\]\]", t):
        return True
    return False


def _compress_floral_images(zf: zipfile.ZipFile, used_keys: set[str], ref_dir: Path) -> dict[str, str]:
    cache_file = ref_dir / IMG_CACHE_PATH.name
    if cache_file.exists():
        try:
            c = json.loads(cache_file.read_text(encoding="utf-8"))
            if c.get("version") == IMG_CACHE_VERSION and len(c.get("images", {})) >= len(used_keys) * 0.95:
                if all(k in c["images"] for k in ("82573tbl3_1", "82573tbl2_1") if k in used_keys):
                    return c["images"]
        except Exception:
            pass

    t0 = time.time()
    images: dict[str, str] = {}
    by_stem: dict[str, str] = {}
    for n in zf.namelist():
        if n.lower().endswith(".png") and "/images/" in n.lower():
            stem = Path(n).stem
            if any(stem.lower().startswith(p) for p in SKIP_IMG_PREFIXES):
                continue
            by_stem[stem] = n

    target_keys = sorted(set(by_stem.keys()) | (used_keys & set(by_stem.keys())))
    for key in target_keys:
        zip_path = by_stem.get(key)
        if not zip_path:
            continue
        raw_bytes = zf.read(zip_path)
        try:
            im = Image.open(io.BytesIO(raw_bytes))
            if im.mode in ("RGBA", "LA", "P"):
                # Composite transparency cleanly onto crisp white background for floral diagrams
                bg = Image.new("RGB", im.size, (255, 255, 255))
                im_rgba = im.convert("RGBA")
                bg.paste(im_rgba, mask=im_rgba.split()[-1])
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            w, h = im.size
            max_w = 820 if "tbl" in key.lower() else 760
            max_h = 1500
            scale = min(1.0, max_w / max(1, w), max_h / max(1, h))
            if scale < 1.0:
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="WEBP", quality=72, method=4)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            images[key] = f"data:image/webp;base64,{b64}"
        except Exception:
            continue

    cache_file.write_text(
        json.dumps({"version": IMG_CACHE_VERSION, "images": images}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    tot_kb = sum(len(v) * 3 // 4 for v in images.values()) / 1024
    print(f"  [Floral Diagrams] Compressed {len(images)} WebP floral diagrams & tables ({tot_kb:.0f} KB) in {time.time() - t0:.1f}s")
    return images


def _extract_figures_map(raw_html: str) -> dict[str, dict[str, Any]]:
    """Extract all <div class="fig" id="..."> and <div class="table-wrap" id="..."> blocks in a chapter."""
    figs: dict[str, dict[str, Any]] = {}
    # Figures
    for m in re.finditer(r'<div class="fig"[^>]*id="([^"]+)"[^>]*>(.*?)</div>\s*</div>', raw_html, flags=re.S):
        fid = m.group(1)
        body = m.group(2)
        img_m = re.search(r'<img[^>]+src="([^"]+)"', body)
        cap_m = re.search(r'<div class="caption">(.*)', body, flags=re.S)
        if not img_m:
            continue
        img_key = Path(img_m.group(1)).stem
        cap_html = cap_m.group(1) if cap_m else ""
        cap_txt = _strip_all_tags(cap_html)
        lbl_m = re.match(r"^(Figure\s+\d+\.\d+[A-Za-z–\-]*)\s*(.*)$", cap_txt)
        fig_lbl = lbl_m.group(1) if lbl_m else fid
        italics = [_strip_all_tags(x) for x in re.findall(r'<span class="italic">(.*?)</span>', cap_html, flags=re.S)]
        figs[fid] = {
            "figId": fid,
            "imgKey": img_key,
            "figLabel": fig_lbl,
            "caption": cap_txt,
            "italics": italics,
        }
    # Image-based tables (e.g. Table 2.1, Table 3.1)
    for m in re.finditer(r'<div class="table-wrap"[^>]*id="([^"]+)"[^>]*>(.*?)</div>\s*</div>', raw_html, flags=re.S):
        tid = m.group(1)
        body = m.group(2)
        img_m = re.search(r'<img[^>]+src="([^"]+)"', body)
        if not img_m:
            continue
        img_key = Path(img_m.group(1)).stem
        cap_m = re.search(r'<div class="caption">(.*?)</div>', body, flags=re.S)
        cap_txt = _strip_all_tags(cap_m.group(1)) if cap_m else tid
        figs[tid] = {
            "figId": tid,
            "imgKey": img_key,
            "figLabel": cap_txt.split(".")[0][:30],
            "caption": cap_txt,
            "italics": [],
        }
    return figs


def _extract_section_taxa(
    html_chunk: str,
    fam_by_sci: dict[str, dict[str, str]],
    gen_by_sci: dict[str, dict[str, str]],
    sp_by_bi: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    """Find App-linked angiosperm species, genera & families mentioned in a section."""
    found_sp: dict[str, dict[str, str]] = {}
    found_gen: dict[str, dict[str, str]] = {}
    found_fam: dict[str, dict[str, str]] = {}

    for m in re.finditer(r'<span class="italic">(.*?)</span>', html_chunk, flags=re.S):
        txt = _strip_all_tags(m.group(1))
        if not txt or len(txt) > 90:
            continue
        # Family in italics (e.g. statement title)
        for fm in re.findall(r"\b([A-Z][a-z]+aceae)\b", txt):
            fl = fm.lower()
            if fl in fam_by_sci and fam_by_sci[fl]["id"] not in found_fam:
                info = fam_by_sci[fl]
                found_fam[info["id"]] = {"r": "family", "id": info["id"], "sci": info["sci"], "zh": info["zh"]}
        bi = _norm_bi(txt)
        if bi in sp_by_bi and sp_by_bi[bi]["id"] not in found_sp:
            info = sp_by_bi[bi]
            found_sp[info["id"]] = {"r": "species", "id": info["id"], "sci": info["sci"], "zh": info["zh"]}
            continue
        toks = re.findall(r"[A-Za-z][A-Za-z\-]*", txt)
        if toks and toks[0][0].isupper() and not toks[0].endswith("aceae"):
            gk = toks[0].lower()
            if gk in gen_by_sci and gen_by_sci[gk]["id"] not in found_gen:
                info = gen_by_sci[gk]
                found_gen[info["id"]] = {"r": "genus", "id": info["id"], "sci": info["sci"], "zh": info["zh"]}

    # Also match plain-text family names ending in -aceae
    plain = _strip_all_tags(html_chunk)
    for fm in re.findall(r"\b([A-Z][a-z]+aceae)\b", plain):
        fl = fm.lower()
        if fl in fam_by_sci and fam_by_sci[fl]["id"] not in found_fam:
            info = fam_by_sci[fl]
            found_fam[info["id"]] = {"r": "family", "id": info["id"], "sci": info["sci"], "zh": info["zh"]}

    out: list[dict[str, str]] = []
    for bucket, lim in ((found_fam, 24), (found_sp, 18), (found_gen, 16)):
        for item in sorted(bucket.values(), key=lambda x: x["sci"])[:lim]:
            out.append(item)
    return out


def _html_chunk_to_lines(html_chunk: str, figs_map: dict[str, dict[str, Any]], used_imgs: set[str]) -> list[str]:
    """Convert an EPUB HTML section chunk into structured reader lines (preserving figures & floral formulas)."""
    s = html_chunk
    # Replace <div class="fig" id="...">...</div> with inline marker token
    def _rep_fig(m: re.Match) -> str:
        fid = m.group(1)
        f = figs_map.get(fid)
        if not f:
            return ""
        used_imgs.add(f["imgKey"])
        cap = f["caption"].replace("]]", "]").replace("|", "·")
        return f"\n<p>[[FDIMG:{f['imgKey']}|{cap}]]</p>\n"

    s = re.sub(r'<div class="fig"[^>]*id="([^"]+)"[^>]*>.*?</div>\s*</div>', _rep_fig, s, flags=re.S)
    s = re.sub(r'<div class="table-wrap"[^>]*id="([^"]+)"[^>]*>.*?</div>\s*</div>', _rep_fig, s, flags=re.S)

    # Convert statement blocks cleanly into heading + formula markers
    def _rep_stmt(m: re.Match) -> str:
        fam_t = _strip_all_tags(m.group(1))
        inner = m.group(2)
        parts = [f"<p>[[SUBHEAD:{fam_t}]]</p>"]
        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", inner, flags=re.S):
            enc = _encode_formula_html(pm.group(1))
            if not enc:
                continue
            if _is_formula_line(enc):
                parts.append(f"<p>[[FORMULA:{enc}]]</p>")
            else:
                parts.append(f"<p>[[SPEC:{enc}]]</p>")
        return "\n".join(parts)

    s = re.sub(r'<div class="statement"><div class="statement">(.*?)</div>(.*?)</div>', _rep_stmt, s, flags=re.S)

    # Extract subheadings <h2>, <h3>, <h4> and paragraphs <p> in document order
    lines: list[str] = []
    for m in re.finditer(r"<(h[2-5]|p|li)[^>]*>(.*?)</\1>", s, flags=re.S):
        tag = m.group(1).lower()
        inner = m.group(2)
        if "[[FDIMG:" in inner or "[[FORMULA:" in inner or "[[SUBHEAD:" in inner or "[[SPEC:" in inner:
            txt = _strip_all_tags(inner)
            if txt:
                lines.append(txt)
            continue
        if tag.startswith("h"):
            ht = _strip_all_tags(inner)
            if ht:
                lines.append(f"[[SUBHEAD:{ht}]]")
        else:
            enc = _encode_formula_html(inner)
            if not enc:
                continue
            if _is_formula_line(enc):
                lines.append(f"[[FORMULA:{enc}]]")
            else:
                # Strip any leftover formula markers if not a formula line
                plain = _strip_all_tags(inner)
                if plain:
                    lines.append(plain)
    return lines


def _parse_family_monographs_from_chapter(
    raw_html: str,
    ch_title: str,
    sec_spans: list[tuple[int, int, str, str]],
    figs_map: dict[str, dict[str, Any]],
    used_imgs: set[str],
) -> list[dict[str, Any]]:
    """
    Extract every <div class="statement"> Family Monograph block in Part II chapters,
    capturing: family title, order/clade context, classroom `secId`, general formula,
    species floral formulas, linked floral diagram figures, and concise morphology summary!
    """
    monographs: list[dict[str, Any]] = []
    stmt_matches = list(re.finditer(r'<div class="statement"><div class="statement">(.*?)</div>(.*?)</div>', raw_html, flags=re.S))

    for idx, m in enumerate(stmt_matches):
        fam_title = _strip_all_tags(m.group(1))
        fam_names = re.findall(r"\b([A-Z][a-z]+aceae)\b", fam_title)
        if not fam_names:
            tl = fam_title.lower()
            for sub_k, mapped_fams in SUBFAMILY_TO_FAMILIES.items():
                if sub_k in tl:
                    fam_names = list(mapped_fams)
                    break
        if not fam_names:
            continue
        primary_fam = fam_names[0]
        body_html = m.group(2)

        # Find which classroom section contains this statement
        pos = m.start()
        sec_id = sec_spans[0][2] if sec_spans else ""
        order_ctx = ch_title
        for st_p, en_p, sid, s_title in sec_spans:
            if st_p <= pos < en_p:
                sec_id = sid
                order_ctx = s_title
                break

        # Parse paragraphs inside <div class="statement"> into species entries & formulas
        general_formula = ""
        species_formulas: list[dict[str, Any]] = []
        current_sp: dict[str, Any] | None = None

        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", body_html, flags=re.S):
            p_html = pm.group(1)
            p_enc = _encode_formula_html(p_html)
            if not p_enc:
                continue
            # Does this paragraph reference a Figure?
            fig_refs = re.findall(r'href="#(FIGm-fig-\d+)"', p_html)
            if re.match(r"^General (?:floral )?formula", p_enc, re.I):
                general_formula = re.sub(r"^General (?:floral )?formula(?:\s*\([^)]*\))?\s*:\s*", "", p_enc, flags=re.I).strip()
            elif fig_refs:
                # Example species line!
                ital = [_strip_all_tags(x) for x in re.findall(r'<span class="italic">(.*?)</span>', p_html, flags=re.S)]
                # Remove author/citation tail after comma for clean species display
                sp_name = ital[0] if ital else ""
                fig_id = fig_refs[0]
                fig_obj = figs_map.get(fig_id)
                if fig_obj:
                    used_imgs.add(fig_obj["imgKey"])
                current_sp = {
                    "figId": fig_id,
                    "imgKey": fig_obj["imgKey"] if fig_obj else "",
                    "figLabel": fig_obj["figLabel"] if fig_obj else "",
                    "caption": fig_obj["caption"] if fig_obj else "",
                    "taxon": sp_name,
                    "line": p_enc,
                    "formulas": [],
                    "italics": list(dict.fromkeys(ital + (fig_obj["italics"] if fig_obj else []))),
                }
                species_formulas.append(current_sp)
            elif _is_formula_line(p_enc):
                if current_sp is not None:
                    current_sp["formulas"].append(p_enc)
                elif not general_formula:
                    general_formula = p_enc
            else:
                # Could be a continuation or un-figured species formula note
                if current_sp is not None and len(p_enc) < 160 and re.search(r"[✶✳⟷↔→↓]|[PKCAG]\d", p_enc):
                    current_sp["formulas"].append(p_enc)

        # Grab following morphology narrative paragraphs up to next statement or next <div class="sec">
        next_pos = stmt_matches[idx + 1].start() if idx + 1 < len(stmt_matches) else len(raw_html)
        after_html = raw_html[m.end():next_pos]
        # Stop at next major heading / section boundary
        m_stop = re.search(r'<div class="sec"|<h[1-3][^>]*>', after_html)
        if m_stop:
            after_html = after_html[:m_stop.start()]
        # Remove embedded figure divs before extracting summary prose
        after_no_fig = re.sub(r'<div class="fig"[^>]*>.*?</div>\s*</div>', "", after_html, flags=re.S)
        prose_paras = []
        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", after_no_fig, flags=re.S):
            pt = _strip_all_tags(pm.group(1))
            if pt and len(pt) >= 25:
                prose_paras.append(pt)
        summary = "\n".join(prose_paras[:3])
        if len(summary) > 1350:
            summary = summary[:1320].rsplit(" ", 1)[0].rstrip(",;:") + "…"

        # Deduplicate diagrams by imgKey while preserving distinct species formulas on same plate (e.g. Fig 5.8A & B)
        diagrams: list[dict[str, Any]] = []
        seen_fig_taxon: set[tuple[str, str]] = set()
        for sf in species_formulas:
            if not sf.get("imgKey"):
                continue
            k = (sf["imgKey"], sf.get("taxon", ""))
            if k in seen_fig_taxon:
                continue
            seen_fig_taxon.add(k)
            diagrams.append({
                "imgKey": sf["imgKey"],
                "figLabel": sf["figLabel"],
                "taxon": sf["taxon"],
                "formulas": sf["formulas"],
                "caption": sf["caption"],
                "italics": sf["italics"],
            })

        monographs.append({
            "id": f"fd_fam_{len(monographs) + 1:03d}_{primary_fam.lower()}",
            "family": primary_fam,
            "familyTitle": fam_title,
            "allFamilies": fam_names,
            "clade": ch_title,
            "order": order_ctx,
            "secId": sec_id,
            "generalFormula": general_formula,
            "diagrams": diagrams,
            "summary": summary,
        })
    return monographs


def _parse_glossary(raw_html: str) -> list[dict[str, str]]:
    """Parse all ~280 floral morphology Glossary entries from Text/glossary.xhtml."""
    terms: list[dict[str, str]] = []
    for m in re.finditer(r'<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>', raw_html, flags=re.S):
        term = _strip_all_tags(m.group(1)).rstrip(":").strip()
        defn = _strip_all_tags(m.group(2)).strip()
        if term and defn and len(term) <= 80:
            terms.append({
                "term": term,
                "def": defn,
                "src": "Floral Diagrams (Ronse De Craene, 2022)",
            })
    return terms


def parse_floral_diagrams(
    families_all: list[dict[str, Any]],
    genera_all: list[dict[str, Any]],
    species_all: list[dict[str, Any]],
    apg4_overrides: dict[str, str] | None = None,
    fohk_to_modern: dict[str, str] | None = None,
    ref_dir: Path = REF_DIR,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any], list[dict[str, str]]]:
    """
    Main compiler entry point called by `build_data.py`.
    Returns: (botany_parts_3, floral_diagrams_index, floral_imgs_payload, glossary_terms)
    """
    t0 = time.time()
    epub_path = ref_dir / EPUB_NAME
    if not epub_path.exists():
        cands = list(ref_dir.glob("*Floral*Diagram*.epub"))
        if not cands:
            raise FileNotFoundError(f"Missing EPUB: {epub_path}")
        epub_path = cands[0]

    # Build App taxonomy lookup tables (prefer HK records when duplicates exist)
    fam_by_sci: dict[str, dict[str, str]] = {}
    fams_by_sci_all: dict[str, list[dict[str, Any]]] = {}
    for f in families_all:
        sci = (f.get("sci") or "").strip()
        fk = sci.lower().split()[0] if sci else ""
        if not fk:
            continue
        is_hk = bool(f.get("isHK") or f.get("hk"))
        info = {"id": f["id"], "sci": sci, "zh": f.get("zhHK") or f.get("zhSZ") or "", "hk": is_hk}
        fams_by_sci_all.setdefault(fk, []).append(info)
        if fk not in fam_by_sci or is_hk:
            fam_by_sci[fk] = info

    gen_by_sci: dict[str, dict[str, str]] = {}
    gens_by_sci_all: dict[str, list[dict[str, Any]]] = {}
    for g in genera_all:
        sci = (g.get("sci") or "").strip()
        gk = sci.lower().split()[0] if sci else ""
        if not gk or len(gk) < 3:
            continue
        is_hk = bool(g.get("isHK") or g.get("hk"))
        info = {"id": g["id"], "sci": sci, "zh": g.get("zhHK") or g.get("zhSZ") or "", "hk": is_hk}
        gens_by_sci_all.setdefault(gk, []).append(info)
        if gk not in gen_by_sci or is_hk:
            gen_by_sci[gk] = info

    sp_by_bi: dict[str, dict[str, str]] = {}
    sps_by_bi_all: dict[str, list[dict[str, Any]]] = {}
    for s in species_all:
        sci_s = (s.get("sciShort") or s.get("sShort") or s.get("sci") or "").strip()
        bi = _norm_bi(sci_s)
        if not bi or " " not in bi:
            continue
        is_hk = bool(s.get("isHK") or s.get("hk"))
        zh = s.get("zhHK") or s.get("zhTW") or s.get("zhSZ") or ""
        info = {"id": s["id"], "sci": " ".join(sci_s.split()[:2]), "zh": zh, "hk": is_hk}
        sps_by_bi_all.setdefault(bi, []).append(info)
        if bi not in sp_by_bi or is_hk:
            sp_by_bi[bi] = info

    # 3 Parts covering all 14 Chapters of Floral Diagrams (2nd Ed., 2022)
    part_specs = [
        (
            "part_fd_1",
            12,
            "Part I · Introduction to Floral Diagrams (Ch. 1–3)",
            [
                ("OEBPS/Text/book-part2.xhtml", "fd_ch01", 1, "Introduction to Flower Morphology"),
                ("OEBPS/Text/book-part3.xhtml", "fd_ch02", 2, "The Significance of Floral Diagrams"),
                ("OEBPS/Text/book-part4.xhtml", "fd_ch03", 3, "Floral Diagrams Used in This Book (Symbols & Table 3.1)"),
            ],
            False,
        ),
        (
            "part_fd_2",
            13,
            "Part II · Floral Diagrams in the Major Clades of Flowering Plants (Ch. 4–11)",
            [
                ("OEBPS/Text/book-part6.xhtml", "fd_ch04", 4, "Systematic Significance of Floral Diagrams"),
                ("OEBPS/Text/book-part7.xhtml", "fd_ch05", 5, "Basal Angiosperms: The Ascent of Flowers"),
                ("OEBPS/Text/book-part8.xhtml", "fd_ch06", 6, "Monocots: Variation on a Trimerous Bauplan"),
                ("OEBPS/Text/book-part9.xhtml", "fd_ch07", 7, "Early Diverging Eudicots"),
                ("OEBPS/Text/book-part10.xhtml", "fd_ch08", 8, "Basal Pentapetalae"),
                ("OEBPS/Text/book-part11.xhtml", "fd_ch09", 9, "Rosids: The Diplostemonous Alliance"),
                ("OEBPS/Text/book-part12.xhtml", "fd_ch10", 10, "Caryophyllids: How to Reinvent Lost Petals"),
                ("OEBPS/Text/book-part13.xhtml", "fd_ch11", 11, "Asterids: Tubes and Pseudanthia"),
            ],
            True,
        ),
        (
            "part_fd_3",
            14,
            "Part III · Conclusions & Evolutionary Outlook (Ch. 12–14)",
            [
                ("OEBPS/Text/book-part15.xhtml", "fd_ch12", 12, "Distinctive Systematic Characters and Apomorphic Tendencies"),
                ("OEBPS/Text/book-part16.xhtml", "fd_ch13", 13, "Floral Diagrams and Major Angiosperm Groups"),
                ("OEBPS/Text/book-part17.xhtml", "fd_ch14", 14, "Outlook"),
            ],
            False,
        ),
    ]

    botany_parts: list[dict[str, Any]] = []
    all_monographs: list[dict[str, Any]] = []
    used_imgs: set[str] = {"82573tbl3_1", "82573tbl2_1"}
    glossary_terms: list[dict[str, str]] = []

    with zipfile.ZipFile(epub_path, "r") as zf:
        for part_id, part_num, part_title, ch_specs, is_part2 in part_specs:
            chapters_out: list[dict[str, Any]] = []
            for xhtml_path, ch_id, ch_num, ch_fallback in ch_specs:
                if xhtml_path not in zf.namelist():
                    continue
                raw = zf.read(xhtml_path).decode("utf-8", errors="ignore")
                figs_map = _extract_figures_map(raw)
                # Extract printed start page
                pg_m = re.search(r'<a\s+id="page_(\d+)"', raw)
                ch_page = int(pg_m.group(1)) if pg_m else 1

                # Split chapter into clean sections by top-level <div class="sec" id="A-sec-...">
                a_matches = list(re.finditer(r'<div class="sec"[^>]*id="(A-sec-\d+)"[^>]*>', raw))
                sec_chunks: list[tuple[int, int, str, str, str]] = []
                if a_matches:
                    # Include any intro content before the first A-sec if substantial
                    body_m = re.search(r'<div class="body">', raw)
                    b_start = body_m.end() if body_m else 0
                    if a_matches[0].start() - b_start > 600:
                        intro_h = raw[b_start:a_matches[0].start()]
                        if len(_strip_all_tags(intro_h)) > 160:
                            sec_chunks.append((b_start, a_matches[0].start(), f"{ch_id}_s00", f"{ch_num}.0 Overview · {ch_fallback}", intro_h))
                    for si, am in enumerate(a_matches):
                        st_p = am.start()
                        en_p = a_matches[si + 1].start() if si + 1 < len(a_matches) else len(raw)
                        chunk = raw[st_p:en_p]
                        hm = re.search(r"<h[1-3][^>]*>(.*?)</h[1-3]>", chunk, flags=re.S)
                        s_title = _strip_all_tags(hm.group(1)) if hm else f"Section {si + 1}"
                        sec_chunks.append((st_p, en_p, f"{ch_id}_s{si + 1:02d}", s_title, chunk))
                else:
                    body_m = re.search(r'<div class="body">', raw)
                    b_start = body_m.end() if body_m else 0
                    sec_chunks.append((b_start, len(raw), f"{ch_id}_s01", ch_fallback, raw[b_start:]))

                sections_out: list[dict[str, Any]] = []
                sec_spans: list[tuple[int, int, str, str]] = []
                for st_p, en_p, sec_id, s_title, chunk in sec_chunks:
                    sec_spans.append((st_p, en_p, sec_id, s_title))
                    lines = _html_chunk_to_lines(chunk, figs_map, used_imgs)
                    if not lines:
                        continue
                    text_body = "\n".join(lines)
                    spg_m = re.search(r'<a\s+id="page_(\d+)"', chunk)
                    sec_pg = int(spg_m.group(1)) if spg_m else ch_page
                    plain_wc = len(re.findall(r"[A-Za-z0-9]+", re.sub(r"\[\[[A-Z]+:[^\]]*\]\]", " ", text_body)))
                    read_min = max(1, round(plain_wc / 180))
                    taxa = _extract_section_taxa(chunk, fam_by_sci, gen_by_sci, sp_by_bi)
                    sections_out.append({
                        "id": sec_id,
                        "t": s_title,
                        "p": sec_pg,
                        "wc": plain_wc,
                        "min": read_min,
                        "d": text_body,
                        "taxa": taxa,
                    })

                if is_part2:
                    monos = _parse_family_monographs_from_chapter(raw, ch_fallback, sec_spans, figs_map, used_imgs)
                    all_monographs.extend(monos)

                if sections_out:
                    chapters_out.append({
                        "id": ch_id,
                        "num": ch_num,
                        "t": ch_fallback,
                        "p": ch_page,
                        "sections": sections_out,
                    })

            botany_parts.append({
                "id": part_id,
                "num": part_num,
                "t": part_title,
                "src": "Floral Diagrams: An Aid to Understanding Flower Morphology and Evolution (2nd Ed., Louis P. Ronse De Craene, Cambridge University Press, 2022)",
                "bookId": "floral_diagrams",
                "bookTitle": "Floral Diagrams (2022)",
                "bookAuthor": "Louis P. Ronse De Craene (Cambridge Univ. Press, 2nd Ed. 2022)",
                "bookIcon": "🌸",
                "chapters": chapters_out,
            })

        # Glossary
        if "OEBPS/Text/glossary.xhtml" in zf.namelist():
            glossary_terms = _parse_glossary(zf.read("OEBPS/Text/glossary.xhtml").decode("utf-8", errors="ignore"))

        # Compress all 203 botanical floral diagram & symbol table PNGs to WebP
        images_map = _compress_floral_images(zf, used_imgs, ref_dir)

    # Build 3-tier App ID lookup indices: byFamId, byGenId, bySpId!
    monos_by_id: dict[str, dict[str, Any]] = {}
    by_fam_sci: dict[str, list[str]] = {}
    by_fam_id: dict[str, list[str]] = {}
    by_gen_id: dict[str, list[dict[str, str]]] = {}
    by_sp_id: dict[str, list[dict[str, str]]] = {}

    for mono in all_monographs:
        mid = mono["id"]
        monos_by_id[mid] = mono
        # Collect all candidate family keys (book family names + classical/APG IV synonyms)
        cand_fams: set[str] = set()
        for fn in mono["allFamilies"]:
            fl = fn.lower()
            cand_fams.add(fl)
            for syn in FAMILY_SYNONYM_MAP.get(fl, []):
                cand_fams.add(syn)
            by_fam_sci.setdefault(fl, [])
            if mid not in by_fam_sci[fl]:
                by_fam_sci[fl].append(mid)

        # Link to App Family IDs (both direct and via FOHK->Modern APG IV map!)
        for fl in cand_fams:
            for finfo in fams_by_sci_all.get(fl, []):
                fid = finfo["id"]
                by_fam_id.setdefault(fid, [])
                if mid not in by_fam_id[fid]:
                    by_fam_id[fid].append(mid)

        # Link directly illustrated Genera & Species to their exact diagram inside this monograph
        for d_idx, dg in enumerate(mono["diagrams"]):
            for it in dg.get("italics", []):
                toks = re.findall(r"[A-Za-z][A-Za-z\-]*", it)
                if not toks or not toks[0][0].isupper() or toks[0].endswith("aceae"):
                    continue
                gk = toks[0].lower()
                for ginfo in gens_by_sci_all.get(gk, []):
                    gid = ginfo["id"]
                    lst = by_gen_id.setdefault(gid, [])
                    ref = {"mid": mid, "dIdx": d_idx}
                    if ref not in lst:
                        lst.append(ref)
                if len(toks) >= 2 and toks[1][0].islower() and toks[1] not in ("sp", "spp", "sensu", "var", "subsp", "cf", "aff"):
                    bi = f"{gk} {toks[1].lower()}"
                    for sinfo in sps_by_bi_all.get(bi, []):
                        sid = sinfo["id"]
                        lst = by_sp_id.setdefault(sid, [])
                        ref = {"mid": mid, "dIdx": d_idx}
                        if ref not in lst:
                            lst.append(ref)

    # Also bridge any FOHK family whose APG IV modern family is in by_fam_sci!
    if fohk_to_modern:
        for fohk_fam, mod_fam in fohk_to_modern.items():
            m_mids = by_fam_sci.get(mod_fam.lower(), [])
            if not m_mids:
                continue
            for finfo in fams_by_sci_all.get(fohk_fam.lower(), []):
                fid = finfo["id"]
                by_fam_id.setdefault(fid, [])
                for mid in m_mids:
                    if mid not in by_fam_id[fid]:
                        by_fam_id[fid].append(mid)

    # Count HK-specific coverage for accurate Settings stats
    hk_fam_ids = {f["id"] for f in families_all if f.get("isHK") or f.get("hk")}
    hk_gen_ids = {g["id"] for g in genera_all if g.get("isHK") or g.get("hk")}
    hk_sp_ids = {s["id"] for s in species_all if s.get("isHK") or s.get("hk")}

    total_chapters = sum(len(p["chapters"]) for p in botany_parts)
    total_sections = sum(len(c["sections"]) for p in botany_parts for c in p["chapters"])
    total_words = sum(s["wc"] for p in botany_parts for c in p["chapters"] for s in c["sections"])

    floral_diagrams_index = {
        "version": "1.0",
        "source": "Floral Diagrams: An Aid to Understanding Flower Morphology and Evolution (2nd Ed., Louis P. Ronse De Craene, Cambridge University Press, 2022)",
        "symbolTables": {
            "tbl3_1": {
                "imgKey": "82573tbl3_1",
                "title": "Table 3.1 · Floral Diagram Symbols Used in This Book (花圖式標準符號圖例)",
                "secId": "fd_ch03_s01",
            },
            "tbl2_1": {
                "imgKey": "82573tbl2_1",
                "title": "Table 2.1 · Comparison of Floral Formula Symbols (花程式符號對照表)",
                "secId": "fd_ch02_s01",
            },
        },
        "monographs": monos_by_id,
        "byFamSci": by_fam_sci,
        "byFamId": by_fam_id,
        "byGenId": by_gen_id,
        "bySpId": by_sp_id,
        "stats": {
            "chapters": total_chapters,
            "sections": total_sections,
            "words": total_words,
            "monographs": len(monos_by_id),
            "images": len(images_map),
            "glossaryTerms": len(glossary_terms),
            "matchedFamsTotal": len(by_fam_id),
            "matchedHkFams": len(set(by_fam_id.keys()) & hk_fam_ids),
            "matchedGensTotal": len(by_gen_id),
            "matchedHkGens": len(set(by_gen_id.keys()) & hk_gen_ids),
            "matchedSpsTotal": len(by_sp_id),
            "matchedHkSps": len(set(by_sp_id.keys()) & hk_sp_ids),
            "parseSeconds": round(time.time() - t0, 2),
        },
    }

    floral_imgs_payload = {
        "version": "1.0",
        "source": floral_diagrams_index["source"],
        "count": len(images_map),
        "images": images_map,
    }
    return botany_parts, floral_diagrams_index, floral_imgs_payload, glossary_terms


if __name__ == "__main__":
    from apg4_config import FOHK_FAMILY_DEFAULT_MODERN
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    parts, fd_idx, fd_imgs, gloss = parse_floral_diagrams(
        idx["families"], idx["genera"], idx["species"], fohk_to_modern=FOHK_FAMILY_DEFAULT_MODERN
    )
    st = fd_idx["stats"]
    print("Stats:", json.dumps(st, ensure_ascii=False, indent=2))
    print("Sample 3 monographs:")
    for mid in list(fd_idx["monographs"].keys())[15:18]:
        m = fd_idx["monographs"][mid]
        print(f"  {m['family']} ({m['order']}) | sec={m['secId']} | genF={m['generalFormula']} | diags={len(m['diagrams'])}")
        for d in m["diagrams"][:2]:
            print(f"    -> {d['imgKey']} | {d['taxon']} | formulas={d['formulas']}")
    print("Sample 3 glossary terms:", gloss[:3])
