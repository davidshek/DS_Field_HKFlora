#!/usr/bin/env python3
"""
《Ferns: Lessons in Survival from Earth's Most Adaptable Plants》
(Fay-Wei Li & Jacob S. Suissa, Hardie Grant North America, 2025)
Pure Python Standard-Library + Pillow EPUB Compiler (v3.17.0, Phase 21)
=======================================================================
Reads the read-only EPUB in `Reference/` and compiles:
  1. `ferns_survival_part` -> merged into `app/data/vault_botany.enc` as Book #6
     - Introduction (1 chapter / 1 section)
     - Chapters 1-10 (~70 bite-sized sections split cleanly by <h2>)
     - Further Reading (Books & Scientific Journal Articles)
     - Preserves printed book page numbers, epigraph quotes (`[[QUOTE:...]]`),
       Species Spotlight vignettes (`[[SPOTLIGHT:...]]`), inline figure anchors
       (`[[IMG:key|caption]]`), and clickable App-linked fern taxa (`taxa`).
  2. `ferns_imgs_payload` -> encrypted lazy-loaded `app/data/vault_botany_ferns_imgs.enc`
     - ~70 compressed botanical plates & scientific diagrams (decorative rules
       like line.jpg / line2.jpg stripped; max width 760px, JPEG q=74).
     - Cached locally in gitignored `Reference/.ferns_survival_imgs_cache.json`.
"""
from __future__ import annotations

import base64
import html
import io
import json
import re
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
EPUB_NAME = "Ferns Lessons in Survival From Earth’s Most Adaptable Plants.epub"
IMG_CACHE_PATH = REF_DIR / ".ferns_survival_imgs_cache.json"
IMG_CACHE_VERSION = 3

DECORATIVE_IMGS = {"line.jpg", "line2.jpg", "cover.jpg", "title.jpg"}


def _strip_tags(raw: str) -> str:
    t = re.sub(r"<span[^>]*pagebreak[^>]*/>", "", raw, flags=re.I)
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _norm_bi(sci: str) -> str:
    s = re.sub(r"\([^)]*\)", " ", sci or "").strip()
    s = re.sub(r"[×x]\s*", "", s)
    toks = re.findall(r"[A-Za-z][A-Za-z\-]*", s)
    if len(toks) >= 2:
        return f"{toks[0].lower()} {toks[1].lower()}"
    return toks[0].lower() if toks else ""


def _compress_epub_images(zf: zipfile.ZipFile, img_refs: set[str], ref_dir: Path) -> dict[str, str]:
    cache_path = ref_dir / IMG_CACHE_PATH.name
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("version") == IMG_CACHE_VERSION and len(c.get("images", {})) >= len(img_refs) * 0.95:
                return c["images"]
        except Exception:
            pass

    t0 = time.time()
    images: dict[str, str] = {}
    names_set = set(zf.namelist())
    for key in sorted(img_refs):
        # key is like 'himg-15-1' -> 'OEBPS/images/himg-15-1.jpg'
        cand = next((n for n in names_set if Path(n).stem == key and n.startswith("OEBPS/images/")), None)
        if not cand:
            continue
        raw_bytes = zf.read(cand)
        try:
            im = Image.open(io.BytesIO(raw_bytes))
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            elif im.mode == "L":
                im = im.convert("RGB")
            w, h = im.size
            max_w, max_h = 640, 840
            scale = min(1.0, max_w / max(1, w), max_h / max(1, h))
            if scale < 1.0:
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=66, optimize=True, progressive=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            images[key] = f"data:image/jpeg;base64,{b64}"
        except Exception:
            continue

    cache_path.write_text(
        json.dumps({"version": IMG_CACHE_VERSION, "images": images}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    tot_kb = sum(len(v) * 3 // 4 for v in images.values()) / 1024
    print(f"  [Ferns Survival] Compressed {len(images)} botanical plates & diagrams ({tot_kb:.0f} KB JPEG) in {time.time()-t0:.1f}s")
    return images


def _extract_section_taxa(
    html_chunk: str,
    plain_text: str,
    fam_by_sci: dict[str, dict[str, str]],
    gen_by_sci: dict[str, dict[str, str]],
    sp_by_bi: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    """Find italicized Latin fern species, genera & families mentioned in this section that exist in our App."""
    found_sp: dict[str, dict[str, str]] = {}
    found_gen: dict[str, dict[str, str]] = {}
    found_fam: dict[str, dict[str, str]] = {}

    # 1) Check all <i> / <em> spans (exact Latin names in book!)
    for em in re.findall(r"<(?:i|em)[^>]*>(.*?)</(?:i|em)>", html_chunk, flags=re.S | re.I):
        t = _strip_tags(em)
        if not t or len(t) < 4:
            continue
        # Match binomial species first
        m_bi = re.match(r"^([A-Z][a-z]{2,})\s+(?:×\s*)?([a-z][a-z\-]{2,})\b", t)
        if m_bi:
            bi = f"{m_bi.group(1).lower()} {m_bi.group(2).lower()}"
            if bi in sp_by_bi:
                rec = sp_by_bi[bi]
                found_sp[rec["id"]] = rec
                continue
            gk = m_bi.group(1).lower()
            if gk in gen_by_sci:
                rec = gen_by_sci[gk]
                found_gen[rec["id"]] = rec
            continue
        # Match single genus name (capitalized)
        m_g = re.match(r"^([A-Z][a-z]{3,})$", t)
        if m_g:
            gk = m_g.group(1).lower()
            if gk in gen_by_sci:
                rec = gen_by_sci[gk]
                found_gen[rec["id"]] = rec

    # 2) Also match family names (-aceae) anywhere in plain text
    for fk_raw in re.findall(r"\b([A-Z][a-z]{3,}aceae)\b", plain_text):
        fk = fk_raw.lower()
        if fk in fam_by_sci:
            rec = fam_by_sci[fk]
            found_fam[rec["id"]] = rec

    # Suppress redundant genus link if a species of that exact genus is already linked in this section
    sp_genera = {rec["sci"].split()[0].lower() for rec in found_sp.values() if rec.get("sci")}
    out: list[dict[str, str]] = []
    for rec in sorted(found_sp.values(), key=lambda x: x["sci"]):
        out.append({"r": "species", "id": rec["id"], "sci": rec["sci"], "zh": rec["zh"]})
    for rec in sorted(found_gen.values(), key=lambda x: x["sci"]):
        if rec["sci"].split()[0].lower() in sp_genera:
            continue
        out.append({"r": "genus", "id": rec["id"], "sci": rec["sci"], "zh": rec["zh"]})
    for rec in sorted(found_fam.values(), key=lambda x: x["sci"]):
        out.append({"r": "family", "id": rec["id"], "sci": rec["sci"], "zh": rec["zh"]})
    return out[:18]


def _parse_xhtml_chapter(
    raw_xhtml: str,
    ch_id: str,
    ch_num: int,
    fallback_title: str,
    fam_by_sci: dict[str, dict[str, str]],
    gen_by_sci: dict[str, dict[str, str]],
    sp_by_bi: dict[str, dict[str, str]],
    used_imgs: set[str],
) -> dict[str, Any]:
    """Parse one EPUB chapter XHTML into structured sections with markers for quotes, spotlights & figures."""
    body_m = re.search(r"<body[^>]*>(.*)</body>", raw_xhtml, flags=re.S | re.I)
    body_html = body_m.group(1) if body_m else raw_xhtml
    # Strip self-closing <p class="break"/> and <p class="hr"/> so they never swallow a following <figure>!
    body_html = re.sub(r"<p\b[^>]*/>", "", body_html, flags=re.I)

    # Extract top-level block elements in exact document order
    block_re = re.compile(
        r"<(h1|h2|h3|p|figure)\b([^>]*)>(.*?)</\1>|<span[^>]*epub:type=\"pagebreak\"[^>]*title=\"(\d+)\"[^>]*/>",
        flags=re.S | re.I,
    )

    ch_title = fallback_title
    cur_page = 1
    first_page = 0

    sections: list[dict[str, Any]] = []
    cur_sec_title = ""
    cur_sec_page = 0
    cur_blocks: list[str] = []
    cur_raw_html: list[str] = []

    pending_quote_text = ""
    pending_spot_sci = ""
    pending_spot_common = ""
    pending_img_idx = -1

    def flush_quote() -> None:
        nonlocal pending_quote_text
        if pending_quote_text:
            cur_blocks.append(f"[[QUOTE:{pending_quote_text}|]]")
            pending_quote_text = ""

    def flush_spotlight() -> None:
        nonlocal pending_spot_sci, pending_spot_common
        if pending_spot_sci or pending_spot_common:
            cur_blocks.append(f"[[SPOTLIGHT:{pending_spot_sci}|{pending_spot_common}|]]")
            pending_spot_sci = ""
            pending_spot_common = ""

    def flush_section() -> None:
        nonlocal cur_blocks, cur_raw_html, pending_img_idx
        flush_quote()
        flush_spotlight()
        if not cur_blocks:
            return
        body_text = "\n".join(cur_blocks).strip()
        if not body_text:
            cur_blocks = []
            cur_raw_html = []
            pending_img_idx = -1
            return
        # Word count excludes marker brackets/keys
        prose_for_wc = re.sub(r"\[\[IMG:[^|\]]+\|?([^\]]*)\]\]", r"\1", body_text)
        prose_for_wc = re.sub(r"\[\[(?:QUOTE|SPOTLIGHT|SUBHEAD):([^\]]+)\]\]", r"\1", prose_for_wc)
        wc = len(re.findall(r"[A-Za-z0-9'\-]+", prose_for_wc))
        sec_idx = len(sections) + 1
        sec_t = cur_sec_title or (ch_title if ch_num == 0 else f"Overview — {ch_title}")
        taxa = _extract_section_taxa(
            "\n".join(cur_raw_html),
            prose_for_wc,
            fam_by_sci,
            gen_by_sci,
            sp_by_bi,
        )
        sections.append({
            "id": f"fs_{ch_id}_s{sec_idx}",
            "t": sec_t,
            "p": cur_sec_page or first_page or cur_page,
            "wc": wc,
            "min": max(1, round(wc / 195)),
            "d": body_text,
            **({"taxa": taxa} if taxa else {}),
        })
        cur_blocks = []
        cur_raw_html = []
        pending_img_idx = -1

    for m in block_re.finditer(body_html):
        pb = m.group(4)
        if pb:
            cur_page = int(pb)
            if not first_page:
                first_page = cur_page
            continue

        tag = m.group(1).lower()
        attrs = m.group(2) or ""
        inner = m.group(3) or ""
        cls_m = re.search(r'class="([^"]+)"', attrs)
        cls = (cls_m.group(1) if cls_m else "").strip().lower()

        # Track inline pagebreaks inside tags
        for pbm in re.finditer(r'epub:type="pagebreak"[^>]*title="(\d+)"', inner, flags=re.I):
            cur_page = int(pbm.group(1))
            if not first_page:
                first_page = cur_page

        if tag == "h1":
            t = _strip_tags(inner)
            # Clean leading chapter number from h1 (`1 WHAT IS A FERN?` -> `What Is a Fern?`)
            t = re.sub(r"^\d+\s+", "", t).strip()
            if t:
                ch_title = t.title() if t.isupper() else t
                # Fix minor Title Case prepositions
                for small_w in (" In ", " Of ", " The ", " And ", " On ", " As ", " A ", " To ", " From "):
                    ch_title = ch_title.replace(small_w, small_w.lower())
                if ch_title:
                    ch_title = ch_title[0].upper() + ch_title[1:]
            if not cur_sec_page:
                cur_sec_page = cur_page
            continue

        if tag == "h2":
            flush_section()
            cur_sec_title = _strip_tags(inner)
            cur_sec_page = cur_page
            continue

        if tag == "h3":
            flush_quote()
            flush_spotlight()
            pending_img_idx = -1
            sub_t = _strip_tags(inner)
            if sub_t:
                cur_blocks.append(f"[[SUBHEAD:{sub_t}]]")
                cur_raw_html.append(inner)
            continue

        if tag == "figure":
            flush_quote()
            flush_spotlight()
            img_m = re.search(r'src="([^"]+)"', inner, flags=re.I)
            if img_m:
                src = img_m.group(1)
                fname = Path(src).name.lower()
                if fname not in DECORATIVE_IMGS:
                    img_key = Path(src).stem
                    used_imgs.add(img_key)
                    cap_m = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", inner, flags=re.S | re.I)
                    cap_txt = _strip_tags(cap_m.group(1)) if cap_m else ""
                    cur_blocks.append(f"[[IMG:{img_key}|{cap_txt}]]")
                    pending_img_idx = len(cur_blocks) - 1
            continue

        if tag == "p":
            if cls in ("break", "hr"):
                continue
            # Check for inline decorative image-only paragraph
            if cls == "ser" and "<img" in inner.lower():
                img_m = re.search(r'src="([^"]+)"', inner, flags=re.I)
                if img_m and Path(img_m.group(1)).name.lower() in DECORATIVE_IMGS:
                    continue
                if img_m:
                    img_key = Path(img_m.group(1)).stem
                    used_imgs.add(img_key)
                    cur_blocks.append(f"[[IMG:{img_key}|]]")
                    pending_img_idx = len(cur_blocks) - 1
                    continue

            txt = _strip_tags(inner)
            if not txt:
                continue

            # Figure caption immediately following an image
            if cls == "cap":
                if pending_img_idx >= 0 and cur_blocks[pending_img_idx].startswith("[[IMG:"):
                    cur_blocks[pending_img_idx] = cur_blocks[pending_img_idx][:-2] + txt.replace("|", "—") + "]]"
                    pending_img_idx = -1
                else:
                    cur_blocks.append(f"[[CAPTION:{txt}]]")
                cur_raw_html.append(inner)
                continue

            pending_img_idx = -1

            # Chapter Epigraph Quote (txc + txc-1)
            if cls == "txc":
                flush_quote()
                flush_spotlight()
                pending_quote_text = txt.replace("|", "—")
                cur_raw_html.append(inner)
                continue
            if cls == "txc-1":
                if pending_quote_text:
                    cur_blocks.append(f"[[QUOTE:{pending_quote_text}|{txt.replace('|', '—')}]]")
                    pending_quote_text = ""
                else:
                    cur_blocks.append(f"[[QUOTE:|{txt.replace('|', '—')}]]")
                cur_raw_html.append(inner)
                continue

            # Species Spotlight (txc-2 = SciName (Family), txc-3 = Common Name, txc-4 = Narrative)
            if cls == "txc-2":
                flush_quote()
                flush_spotlight()
                pending_spot_sci = txt.replace("|", "—")
                cur_raw_html.append(inner)
                continue
            if cls == "txc-3":
                pending_spot_common = txt.replace("|", "—")
                cur_raw_html.append(inner)
                continue
            if cls == "txc-4":
                if pending_spot_sci or pending_spot_common:
                    cur_blocks.append(f"[[SPOTLIGHT:{pending_spot_sci}|{pending_spot_common}|{txt.replace('|', '—')}]]")
                    pending_spot_sci = ""
                    pending_spot_common = ""
                else:
                    cur_blocks.append(txt)
                cur_raw_html.append(inner)
                continue

            flush_quote()
            flush_spotlight()
            cur_blocks.append(txt)
            cur_raw_html.append(inner)

    flush_section()
    return {
        "id": ch_id,
        "num": ch_num,
        "p": first_page or 1,
        "t": ch_title,
        "sections": sections,
    }


def parse_ferns_survival(
    families_all: list[dict[str, Any]],
    genera_all: list[dict[str, Any]],
    species_all: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Returns:
      1) `ferns_survival_part` -> appended to `vault_botany.enc` parts as Book #6
      2) `ferns_imgs_payload`  -> encrypted as `app/data/vault_botany_ferns_imgs.enc`
    """
    t0 = time.time()
    epub_path = ref_dir / EPUB_NAME
    if not epub_path.exists():
        # Fallback: match any EPUB in Reference/ containing 'Lessons in Survival'
        cands = list(ref_dir.glob("*Lessons in Survival*.epub"))
        if not cands:
            raise FileNotFoundError(f"Missing EPUB: {epub_path}")
        epub_path = cands[0]

    # Build fast lookup maps across ALL App families, genera & species (incl. HK, KFBG & Taiwan ferns!)
    fam_by_sci: dict[str, dict[str, str]] = {}
    for f in families_all:
        sci = (f.get("sci") or "").strip()
        fk = sci.lower().split()[0] if sci else ""
        if fk and fk.endswith("aceae"):
            is_hk = bool(f.get("isHK") or f.get("hk"))
            if fk not in fam_by_sci or is_hk:
                fam_by_sci[fk] = {"id": f["id"], "sci": sci, "zh": f.get("zhHK") or f.get("zhSZ") or ""}

    gen_by_sci: dict[str, dict[str, str]] = {}
    for g in genera_all:
        sci = (g.get("sci") or "").strip()
        gk = sci.lower().split()[0] if sci else ""
        if gk and len(gk) >= 3:
            is_hk = bool(g.get("isHK") or g.get("hk"))
            if gk not in gen_by_sci or is_hk:
                gen_by_sci[gk] = {"id": g["id"], "sci": sci, "zh": g.get("zhHK") or g.get("zhSZ") or ""}

    sp_by_bi: dict[str, dict[str, str]] = {}
    for s in species_all:
        sci_s = (s.get("sciShort") or s.get("sShort") or s.get("sci") or "").strip()
        bi = _norm_bi(sci_s)
        if not bi or " " not in bi:
            continue
        is_hk = bool(s.get("isHK") or s.get("hk"))
        zh = s.get("zhHK") or s.get("zhTW") or s.get("zhSZ") or ""
        if bi not in sp_by_bi or is_hk:
            sp_by_bi[bi] = {"id": s["id"], "sci": " ".join(sci_s.split()[:2]), "zh": zh}

    chapter_specs = [
        ("OEBPS/frontmatter.xhtml", "fs_ch00", 0, "Introduction"),
        ("OEBPS/chapter01.xhtml", "fs_ch01", 1, "What Is a Fern?"),
        ("OEBPS/chapter02.xhtml", "fs_ch02", 2, "Ferns in the Shadows"),
        ("OEBPS/chapter03.xhtml", "fs_ch03", 3, "Ferns on Trees"),
        ("OEBPS/chapter04.xhtml", "fs_ch04", 4, "Ferns as Trees"),
        ("OEBPS/chapter05.xhtml", "fs_ch05", 5, "Ferns and Animals"),
        ("OEBPS/chapter06.xhtml", "fs_ch06", 6, "Ferns in the Water"),
        ("OEBPS/chapter07.xhtml", "fs_ch07", 7, "Ferns in the Desert"),
        ("OEBPS/chapter08.xhtml", "fs_ch08", 8, "Ferns as Weeds"),
        ("OEBPS/chapter09.xhtml", "fs_ch09", 9, "Ferns and Humans"),
        ("OEBPS/chapter10.xhtml", "fs_ch10", 10, "Ferns of the Future"),
        ("OEBPS/backmatter01.xhtml", "fs_ch11", 0, "Further Reading"),
    ]

    chapters: list[dict[str, Any]] = []
    used_imgs: set[str] = set()
    with zipfile.ZipFile(epub_path) as zf:
        for xhtml_path, ch_id, ch_num, fallback_t in chapter_specs:
            if xhtml_path not in zf.namelist():
                continue
            raw = zf.read(xhtml_path).decode("utf-8", errors="ignore")
            ch_obj = _parse_xhtml_chapter(
                raw, ch_id, ch_num, fallback_t, fam_by_sci, gen_by_sci, sp_by_bi, used_imgs
            )
            if ch_obj["sections"]:
                chapters.append(ch_obj)
        images_map = _compress_epub_images(zf, used_imgs, ref_dir)

    total_secs = sum(len(c["sections"]) for c in chapters)
    total_words = sum(s["wc"] for c in chapters for s in c["sections"])
    linked_ids = {t["id"] for c in chapters for s in c["sections"] for t in s.get("taxa", [])}

    ferns_survival_part = {
        "id": "part_ferns_survival",
        "num": 11,
        "t": "Ferns: Lessons in Survival (Introduction · Ch. 1–10 · Further Reading)",
        "src": "Ferns: Lessons in Survival from Earth's Most Adaptable Plants (Fay-Wei Li & Jacob S. Suissa, Hardie Grant North America, 2025)",
        "bookId": "ferns_survival",
        "bookTitle": "Ferns: Lessons in Survival",
        "bookAuthor": "Fay-Wei Li & Jacob S. Suissa (Hardie Grant, 2025)",
        "bookIcon": "🌿",
        "chapters": chapters,
        "stats": {
            "chapters": len(chapters),
            "sections": total_secs,
            "words": total_words,
            "images": len(images_map),
            "linkedTaxa": len(linked_ids),
            "parseSeconds": round(time.time() - t0, 2),
        },
    }

    ferns_imgs_payload = {
        "version": "1.0",
        "source": ferns_survival_part["src"],
        "count": len(images_map),
        "images": images_map,
    }
    return ferns_survival_part, ferns_imgs_payload


if __name__ == "__main__":
    import gzip
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    fams = list(json.loads((ROOT_DIR / "app" / "data" / "families.json").read_text(encoding="utf-8")).values())
    gens = list(json.loads((ROOT_DIR / "app" / "data" / "genera.json").read_text(encoding="utf-8")).values())
    part, imgs = parse_ferns_survival(fams, gens, idx["species"], REF_DIR)
    st = part["stats"]
    gz_p = gzip.compress(json.dumps(part, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    gz_i = gzip.compress(json.dumps(imgs, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("\n=== Ferns: Lessons in Survival Summary ===")
    for k, v in st.items():
        print(f"  {k:16s}: {v}")
    print(f"  Gzipped text    : {len(gz_p)/1024:.1f} KB")
    print(f"  Gzipped images  : {len(gz_i)/1024:.1f} KB ({len(gz_i)/1024/1024:.2f} MB)")
    for ch in part["chapters"]:
        print(f"  Ch {ch['num']:2d} p.{ch['p']:3d} | {ch['t']:26s} | {len(ch['sections']):2d} sections | taxa={sum(len(s.get('taxa',[])) for s in ch['sections'])}")
