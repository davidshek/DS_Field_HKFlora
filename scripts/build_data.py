#!/usr/bin/env python3
"""
Hong Kong Flora (FOHK x FOSZ) Data Compiler
===========================================
Reads the read-only CSV datasets in FOHK/ and FOSZ/, performs deduplication,
Plant Type repair, Hong Kong-primary bilingual matching, organ-based sentence
splitting (CUHK Factsheet Pro model), bilingual morphological trait extraction
with negation filtering, dichotomous key parsing, and S2T dictionary generation.

Outputs compact offline-ready static JSON bundles into app/data/.
Run with:
    python scripts/build_data.py
"""

from __future__ import annotations

import csv
import ctypes
import glob
import html
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

# Allow running from workspace root or scripts/
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from trait_config import (  # noqa: E402
    FAMILY_ALIASES,
    GROUPS,
    INDUMENTUM_TYPES,
    NEG_EN_DEFAULT,
    NEG_ZH_DEFAULT,
    ORGANS,
    TRAITS,
    VALID_PLANT_TYPES,
)
from top_keys_config import TOP_KEY_SECTIONS  # noqa: E402
from family_guides_config import FAMILY_GUIDES, GENUS_GUIDES  # noqa: E402
from fern_excel_enricher import (  # noqa: E402
    binomial_fern,
    export_enriched_fern_excel,
    match_taiwan_fern,
    norm_fern_sci,
    prepare_fern_enrichment,
)
from hk_trees_ocr_parser import norm_latin_key as norm_hktree_sci, parse_hk_trees  # noqa: E402
from cn_flora_ocr_parser import parse_all_cn_flora  # noqa: E402
from mabberley_parser import parse_mabberley_book  # noqa: E402
from bible_plants_parser import parse_bible_plants  # noqa: E402
from botany_course_parser import parse_botany_course  # noqa: E402
from hk_fun_plants_ocr_parser import parse_hk_fun_plants  # noqa: E402
from hk_poison_plants_parser import parse_hk_poison_plants  # noqa: E402
from hk_herbs_ocr_parser import parse_hk_herbs  # noqa: E402
from hk_naturalist_parser import parse_hk_naturalist  # noqa: E402
from hk_edie_ferns_parser import parse_edie_ferns  # noqa: E402
from hk_bentham1861_parser import parse_bentham1861  # noqa: E402
from hk_kwangtung1912_parser import parse_kwangtung1912  # noqa: E402
from hk_tree_omnibus_ocr_parser import parse_hk_tree_omnibus  # noqa: E402
from kubitzki_parser import parse_kubitzki  # noqa: E402
from hk_outdoor_fetcher import compile_hk_outdoor_and_habitat  # noqa: E402
from tw_ferns_ocr_parser import parse_tw_ferns  # noqa: E402
from ferns_survival_parser import parse_ferns_survival  # noqa: E402
from hk_insects_parser import parse_hk_insects  # noqa: E402
from floral_diagrams_parser import parse_floral_diagrams  # noqa: E402
from gbif_phylo_order import build_gbif_phylo_map  # noqa: E402
from quick_id_extractor import (  # noqa: E402
    aggregate_taxon_profile,
    extract_plant_sex,
    extract_species_quick_id,
    strip_leaflet_clauses,
)
from mnemonics_parser import parse_mnemonics_file  # noqa: E402
from kfbg_fern_parser import parse_kfbg_ferns  # noqa: E402
from glossary_pdf_parser import build_botanical_dictionary  # noqa: E402
from latin_etymology_parser import build_latin_dictionary  # noqa: E402
from vault_crypto import (  # noqa: E402
    derive_keys,
    encrypt_json_to_vault,
    load_or_create_vault_salt,
    load_vault_passphrase,
)
from cuhk_urls_config import CUHK_VERIFIED_URLS  # noqa: E402
from apg4_config import (  # noqa: E402
    FOHK_FAMILY_DEFAULT_MODERN,
    FOHK_FAMILY_SYSTEM,
    MODERN_FAMILY_ZH,
    resolve_modern_family,
)

FOHK_DIR = ROOT_DIR / "FOHK"
FOSZ_DIR = ROOT_DIR / "FOSZ"
REF_DIR = ROOT_DIR / "Reference"
OUT_DIR = ROOT_DIR / "app" / "data"
CHUNKS_DIR = OUT_DIR / "species_chunks"
NUM_SPECIES_CHUNKS = 8


# ---------------------------------------------------------------------------
# Helpers: CSV loading, string cleaning, scientific name normalization
# ---------------------------------------------------------------------------
def find_csv(folder: Path, prefix: str) -> Path:
    matches = sorted(folder.glob(f"{prefix}*.csv"))
    if not matches:
        raise FileNotFoundError(f"Could not find CSV matching {folder / (prefix + '*.csv')}")
    return matches[-1]


def load_csv(path: Path) -> list[dict[str, str]]:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("utf-8", b"", 0, 1, f"Failed to decode {path}")


def clean_ws(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u00a0", " ").replace("\u2011", "-").replace("\u2010", "-")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    s = html.unescape(raw)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?p[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return clean_ws(s)


def norm_family_key(name: str) -> str:
    if not name:
        return ""
    s = name.strip().lower()
    s = re.sub(r"\s+", " ", s)
    return FAMILY_ALIASES.get(s, s)


def norm_genus_key(name: str) -> str:
    if not name:
        return ""
    s = name.strip()
    if "(ln)" in s:
        s = s.split("(ln)")[-1].strip()
    parts = s.split()
    if not parts:
        return ""
    # Skip leading Chinese token if present (e.g. "忍冬属 Lonicera")
    for tok in parts:
        if re.match(r"^[A-Za-z][A-Za-z\-]+$", tok):
            return tok.lower()
    return parts[0].lower()


def extract_taxon_keys(sci_name: str) -> tuple[str, str]:
    """
    Returns (full_key, binomial_key) stripped of author citations.
    Examples:
      'Acanthus ilicifolius L.' -> ('acanthus ilicifolius', 'acanthus ilicifolius')
      'Acanthus ilicifolius L. var. xiamenensis (R. T. Zhang) Y. F. Deng'
         -> ('acanthus ilicifolius var. xiamenensis', 'acanthus ilicifolius')
      'Ficus microcarpa L. f.' -> ('ficus microcarpa', 'ficus microcarpa')
    """
    if not sci_name:
        return "", ""
    s = clean_ws(sci_name)
    # Remove quotes / cultivar markers only for binomial matching
    s_clean = re.sub(r"[×x]\s+", "", s)
    tokens = s_clean.split()
    if len(tokens) < 2:
        k = s_clean.lower()
        return k, k
    genus = re.sub(r"[^A-Za-z\-]", "", tokens[0]).lower()
    epithet = re.sub(r"[^A-Za-z\-]", "", tokens[1]).lower()
    if not genus or not epithet:
        k = s_clean.lower()
        return k, k
    binomial = f"{genus} {epithet}"
    # Check for infraspecific rank (var., subsp., ssp., f. followed by lowercase epithet, NOT "L. f.")
    m = re.search(r"\b(var\.|subsp\.|ssp\.|f\.)\s+([a-z][a-z\-]{2,})\b", s)
    if m:
        rank = "subsp." if m.group(1) in ("subsp.", "ssp.") else m.group(1)
        infra = m.group(2).lower()
        return f"{binomial} {rank} {infra}", binomial
    return binomial, binomial


def display_sci_short(sci_name: str) -> str:
    """Clean short scientific name for URL slugs (e.g. 'Acacia confusa')."""
    _, bi = extract_taxon_keys(sci_name)
    if not bi:
        return ""
    parts = bi.split()
    if len(parts) >= 2:
        return f"{parts[0].capitalize()} {parts[1]}"
    return parts[0].capitalize()


def parse_months(text: str) -> list[int]:
    """Parse HK Herbarium month strings like '4月 - 7月', '11月 - 次年2月', '全年', '3月、5月'."""
    if not text:
        return []
    t = text.strip()
    if not t:
        return []
    if "全年" in t:
        return list(range(1, 13))
    months: set[int] = set()
    # Ranges like 4月 - 7月 or 10月 - 次年2月
    for m in re.finditer(r"(\d{1,2})\s*月?\s*[-–—至~]\s*(?:次年|翌年)?\s*(\d{1,2})\s*月?", t):
        a, b = int(m.group(1)), int(m.group(2))
        if 1 <= a <= 12 and 1 <= b <= 12:
            if a <= b:
                months.update(range(a, b + 1))
            else:
                months.update(range(a, 13))
                months.update(range(1, b + 1))
    if not months:
        for m in re.finditer(r"(\d{1,2})\s*月", t):
            v = int(m.group(1))
            if 1 <= v <= 12:
                months.add(v)
    return sorted(months)


# ---------------------------------------------------------------------------
# HTML Section Parsers (FOHK & FOSZ)
# ---------------------------------------------------------------------------
def parse_fohk_html(raw: str, rank: str = "species") -> dict:
    if not raw or not raw.strip():
        return {"nomenclature": "", "morphology": "", "locality": "", "distribution": "", "ecology": "", "uses": "", "notes": "", "synonyms": []}
    s = raw.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1].strip()
    s = html.unescape(s)
    # Extract italicized binomials from nomenclature block before stripping HTML
    # Split paragraphs by double <br/> or </p><p>
    s = re.sub(r"</p>\s*,?\s*<p[^>]*>", "\n\n", s, flags=re.I)
    s = re.sub(r"</?p[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<br\s*/?>\s*<br\s*/?>", "\n\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    # Handle comma-separated scraped paragraphs like ", \n, Shrub..." or "</p>, <p>"
    s = re.sub(r",\s*\n\s*,?\s*", "\n\n", s)
    s = re.sub(r"\n,\s*", "\n\n", s)

    # Extract italic synonyms from the first paragraph for species
    blocks = [b.strip() for b in re.split(r"\n\s*\n", s) if b.strip()]
    synonyms = []
    if rank == "species" and blocks:
        for im in re.findall(r"<i>([^<]{4,90})</i>", blocks[0]):
            _, bi = extract_taxon_keys(im)
            if bi and " " in bi and bi not in synonyms:
                synonyms.append(bi)

    plain_blocks = [clean_ws(re.sub(r"<[^>]+>", "", b)) for b in blocks]
    plain_blocks = [b for b in plain_blocks if b]

    res = {
        "nomenclature": "",
        "morphology": "",
        "locality": "",
        "distribution": "",
        "ecology": "",
        "uses": "",
        "notes": "",
        "synonyms": synonyms,
    }

    if rank in ("family", "genus"):
        # Family/Genus FOHK text usually starts directly with morphology
        morph_parts = []
        for b in plain_blocks:
            if re.match(r"^(?:Distribution|About \d|One genus|Two genera|Three genera|\d+ genera|A family|A genus|Cosmopolitan)", b, re.I):
                res["distribution"] = (res["distribution"] + "\n" + b).strip()
            else:
                morph_parts.append(b)
        res["morphology"] = "\n\n".join(morph_parts)
        return res

    # Species FOHK text:
    # Block 0 is typically nomenclature (scientific name + citations + synonyms)
    # Middle block(s) are morphology
    # Last block contains Locality:, Distribution:, Ecology:, Uses:, Notes:
    morph_parts = []
    for idx, b in enumerate(plain_blocks):
        if idx == 0 and (re.search(r"\b1[789]\d\d\b|\b20[012]\d\b|FHK|FKH|FRPS|FOC|FGD|FHN|Check List", b)):
            res["nomenclature"] = b
            continue
        if re.search(r"(?:^|\n)\s*(?:Locality|Distribution|Ecology|Uses|Notes)\s*:", b):
            # Split labeled metadata lines
            for line in b.split("\n"):
                line = line.strip()
                if not line:
                    continue
                m = re.match(r"^(Locality|Distribution|Ecology|Uses|Notes)\s*:\s*(.*)$", line, re.I)
                if m:
                    key = m.group(1).lower()
                    res[key] = (res[key] + " " + m.group(2)).strip()
                else:
                    # Append to last non-empty meta or notes
                    for k in ("notes", "uses", "ecology", "distribution", "locality"):
                        if res[k]:
                            res[k] = (res[k] + " " + line).strip()
                            break
        else:
            morph_parts.append(b)

    res["morphology"] = "\n\n".join(morph_parts)
    if not res["morphology"] and res["nomenclature"] and len(plain_blocks) == 1:
        # Rare case: single block without split
        res["morphology"] = res["nomenclature"]
        res["nomenclature"] = ""
    return res


def parse_fosz_html(raw: str, rank: str = "species") -> dict:
    if not raw or not raw.strip():
        return {"nomenclature": "", "morphology": "", "locality": "", "distribution": "", "ecology": "", "uses": "", "notes": "", "synonyms": []}
    s = html.unescape(raw.strip())
    # FOSZ uses <p> as paragraph separators (often unclosed)
    parts = [clean_ws(re.sub(r"<[^>]+>", "", p)) for p in re.split(r"<p[^>]*>", s, flags=re.I)]
    parts = [p for p in parts if p]

    res = {
        "nomenclature": "",
        "morphology": "",
        "locality": "",
        "distribution": "",
        "ecology": "",
        "uses": "",
        "notes": "",
        "synonyms": [],
    }
    nom_parts = []
    morph_parts = []

    for p in parts:
        # Extract synonyms marked with ≡ or =
        if "≡" in p or (rank == "species" and re.match(r"^[A-Z][a-z]+", p) and re.search(r"\b1[789]\d\d\b|\b20[012]\d\b", p)):
            nom_parts.append(p)
            for sm in re.findall(r"[≡=]\s*([A-Z][a-z]+\s+[a-z][a-z\-]+(?:\s+(?:var\.|subsp\.|ssp\.)\s+[a-z\-]+)?)", p):
                _, bi = extract_taxon_keys(sm)
                if bi and bi not in res["synonyms"]:
                    res["synonyms"].append(bi)
            continue
        if re.match(r"^产\s*地\s*[：:]", p):
            res["locality"] = re.sub(r"^产\s*地\s*[：:]\s*", "", p)
            continue
        if re.match(r"^分\s*布\s*[：:]", p):
            res["distribution"] = re.sub(r"^分\s*布\s*[：:]\s*", "", p)
            continue
        if re.match(r"^用\s*途\s*[：:]", p):
            res["uses"] = re.sub(r"^用\s*途\s*[：:]\s*", "", p)
            continue
        if re.match(r"^生\s*境\s*[：:]", p):
            res["ecology"] = re.sub(r"^生\s*境\s*[：:]\s*", "", p)
            continue
        if re.match(r"^(?:附\s*注|注|备\s*注)\s*[：:]", p):
            res["notes"] = re.sub(r"^(?:附\s*注|注|备\s*注)\s*[：:]\s*", "", p)
            continue
        # Family/Genus distribution paragraph (e.g. "约100属，1200种...")
        if rank in ("family", "genus") and re.match(r"^(?:约|全[世球]界|本[科属]|共)?\s*\d+\s*[属种]", p):
            res["distribution"] = (res["distribution"] + "\n" + p).strip()
            continue
        morph_parts.append(p)

    res["nomenclature"] = "\n".join(nom_parts)
    res["morphology"] = "\n\n".join(morph_parts)
    return res


# ---------------------------------------------------------------------------
# Organ-Based Sentence Splitter (CUHK Factsheet Pro alignment!)
# Splits EN & ZH morphology paragraphs into: habit, stem, leaf, flower, fruit
# ---------------------------------------------------------------------------
EN_ORGAN_RULES = [
    ("fruit", re.compile(
        r"^(?:Fruits?|Capsules?|Berr(?:y|ies)|Drupes?|Legumes?|Pods?|Achenes?|Follicles?|Samaras?|Nuts?|Nutlets?|"
        r"Acorns?|Cupules?|Caryops(?:is|es)|Schizocarps?|Syncarps?|Syconi(?:a|um)|Figs?|Infructescences?|"
        r"Seeds?|Endosperm|Embryo|Arils?|Pappus|Sori|Indusi(?:a|um)|Sporangia|Spores?|Cones?|Strobili?)\b",
        re.I,
    )),
    ("flower", re.compile(
        r"^(?:Inflorescences?|Flowers?|Fl(?:ower)?s\.?|Spikes?|Racemes?|Panicles?|Cymes?|Umbels?|Corymbs?|"
        r"Capitul(?:a|um)|Heads?|Catkins?|Spadix|Spathe|Spikelets?|Glumes?|Lemmas?|Paleas?|Involucres?|"
        r"Peduncles?|Pedicels?|Bracts?|Bracteoles?|Calyx|Sepals?|Corolla|Petals?|Perianth|Tepals?|"
        r"Stamens?|Filaments?|Anthers?|Staminodes?|Disc|Disk|Ovar(?:y|ies)|Carpels?|Pistils?|Styles?|Stigmas?|Ovules?|"
        r"Male flowers?|Female flowers?|Staminate|Pistillate|Bisexual flowers?|Unisexual flowers?|Flowering)\b",
        re.I,
    )),
    ("leaf", re.compile(
        r"^(?:Leaves?|Leaf|Leaflets?|Pinnae?|Pinnules?|Fronds?|Blades?|Leaf[- ]?blades?|Lamina|"
        r"Petioles?|Petiolules?|Rachis|Stipules?|Stipels?|Ochrea|Leaf[- ]?sheaths?|Ligules?|Phyllodi(?:a|um)|"
        r"Basal leaves?|Cauline leaves?|Stem leaves?|Upper leaves?|Lower leaves?)\b",
        re.I,
    )),
    ("stem", re.compile(
        r"^(?:Stems?|Trunks?|Bark|Branches?|Branchlets?|Twigs?|Shoots?|Culms?|Rhizomes?|Stolons?|Runners?|"
        r"Tubers?|Bulbs?|Corms?|Roots?|Aerial roots?|Young branches?|Young branchlets?|Old branches?|Nodes?|Internodes?)\b",
        re.I,
    )),
    ("habit", re.compile(
        r"^(?:Evergreen|Deciduous|Large|Small|Tall|Erect|Prostrate|Creeping|Climbing|Twining|Scandent|Aquatic|Epiphytic|"
        r"Perennial|Annual|Biennial|Woody|Herbaceous|Dioecious|Monoecious|Terrestrial|Lithophytic|Parasitic|"
        r"Trees?|Shrubs?|Subshrubs?|Undershrubs?|Herbs?|Climbers?|Lianas?|Vines?|Bamboos?|Palms?|Ferns?|Plants?)\b",
        re.I,
    )),
]

ZH_ORGAN_RULES = [
    ("fruit", re.compile(
        r"^(?:果(?:实|序|柄|梗|皮|瓣|翅|核|期)?|蒴果|浆果|核果|荚果|节荚|瘦果|蓇葖|翅果|坚果|小坚果|壳斗|颖果|"
        r"聚合果|聚花果|分果|悬果|双悬果|梨果|瓠果|柑果|榕果|隐花果|球果|种子|种皮|种翅|假种皮|胚乳|子叶|"
        r"孢子囊|囊群|孢子|果熟)"
    )),
    ("flower", re.compile(
        r"^(?:花(?:序|梗|柄|托|萼|冠|瓣|被|药|丝|柱|粉|盘|蕾|期|朵|单生|腋生|顶生|两性|单性|雌雄)?|"
        r"总状|圆锥|穗状|聚伞|伞形|伞房|头状|葇荑|隐头|肉穗|佛焰|小穗|总苞|苞片|小苞片|萼片|萼筒|萼齿|"
        r"雄蕊|退化雄蕊|雌蕊|子房|心皮|柱头|胚珠|雄花|雌花|两性花|舌状花|管状花|小花|颖片|外稃|内稃|副花冠|被丝托|球花)"
    )),
    ("leaf", re.compile(
        r"^(?:叶(?:片|柄|轴|序|缘|脉|鞘|舌|枕|耳|痕|状柄)?|小叶|羽片|小羽片|裂片|托叶|小托叶|基生叶|茎生叶|营养叶|孢子叶|复叶|单叶|顶小叶|侧小叶)"
    )),
    ("stem", re.compile(
        r"^(?:茎|主茎|地上茎|地下茎|根状茎|块茎|鳞茎|球茎|匍匐茎|枝|分枝|小枝|嫩枝|幼枝|老枝|当年生枝|一年生枝|"
        r"树干|主干|树皮|皮孔|秆|竹秆|节间|节上|气根|气生根|根|块根|须根|成年树的大枝|全株)"
    )),
    ("habit", re.compile(
        r"^(?:常绿|落叶|乔木|大乔木|小乔木|灌木|小灌木|亚灌木|半灌木|草本|一年生|二年生|多年生|藤本|木质藤本|草质藤本|"
        r"攀援|缠绕|匍匐|直立|水生|沉水|浮水|附生|寄生|半寄生|腐生|土生|石生|陆生|植株|株高|高\d|竹类)"
    )),
]

# Secondary substring hints when a sentence doesn't start with an explicit organ noun
EN_ORGAN_FALLBACK = [
    ("fruit", re.compile(r"\b(?:capsule|berry|berries|drupe|legume|pod|achene|follicle|samara|nutlet|cupule|caryopsis|seeds?|sori|sporangia)\b", re.I)),
    ("flower", re.compile(r"\b(?:inflorescence|raceme|panicle|spike|cyme|umbel|corymb|capitulum|catkin|flowers?|calyx|sepals?|corolla|petals?|stamens?|anthers?|ovary|style|stigma|bracts?)\b", re.I)),
    ("leaf", re.compile(r"\b(?:leaves|leaf blade|leaflets?|petioles?|stipules?|venation|veins|margin|phyllod)\b", re.I)),
    ("stem", re.compile(r"\b(?:stems?|branchlets?|branches|bark|rhizome|culms?|lenticels?|aerial roots?)\b", re.I)),
]

ZH_ORGAN_FALLBACK = [
    ("fruit", re.compile(r"(?:蒴果|浆果|核果|荚果|瘦果|蓇葖|翅果|坚果|壳斗|颖果|聚合果|聚花果|种子|孢子囊)")),
    ("flower", re.compile(r"(?:花序|花萼|萼片|花冠|花瓣|雄蕊|花药|花丝|子房|花柱|柱头|苞片|小穗)")),
    ("leaf", re.compile(r"(?:叶片|叶柄|小叶|托叶|羽片|叶缘|侧脉|网脉|叶状柄)")),
    ("stem", re.compile(r"(?:树皮|小枝|嫩枝|枝条|根状茎|皮孔|气生根|气根)")),
]


def _split_en_sentences(text: str) -> list[str]:
    if not text:
        return []
    # Protect common botanical abbreviations before splitting on ". "
    protected = re.sub(
        r"\b(ca|var|subsp|ssp|f|diam|mm|cm|m|ft|in|fig|pl|no|sp|spp|syn|auct|cf|et|al|fl|fr|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.",
        r"\1<DOT>",
        text,
    )
    raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|\n+", protected)
    return [s.replace("<DOT>", ".").strip() for s in raw_sents if s.strip()]


def _split_zh_sentences(text: str) -> list[str]:
    if not text:
        return []
    raw_sents = re.split(r"(?<=[。！？])\s*|\n+", text)
    return [s.strip() for s in raw_sents if s.strip()]


def split_organs_en(text: str) -> dict[str, str]:
    buckets: dict[str, list[str]] = {o["id"]: [] for o in ORGANS}
    if not text:
        return {k: "" for k in buckets}
    current = "habit"
    for sent in _split_en_sentences(text):
        # Also handle semicolon sub-clauses inside the first sentence (e.g. "Erect shrubs, 2 m; stems glabrous.")
        sub_clauses = [c.strip() for c in re.split(r";\s*", sent) if c.strip()] if len(sent) > 60 else [sent]
        for idx, clause in enumerate(sub_clauses):
            piece = clause + (";" if idx < len(sub_clauses) - 1 and not clause.endswith((".", ";")) else "")
            matched = None
            for organ_id, rx in EN_ORGAN_RULES:
                if rx.search(clause):
                    matched = organ_id
                    break
            if not matched:
                for organ_id, rx in EN_ORGAN_FALLBACK:
                    if rx.search(clause):
                        matched = organ_id
                        break
            if matched:
                current = matched
            buckets[current].append(piece)
    return {k: " ".join(v).strip() for k, v in buckets.items()}


def split_organs_zh(text: str) -> dict[str, str]:
    buckets: dict[str, list[str]] = {o["id"]: [] for o in ORGANS}
    if not text:
        return {k: "" for k in buckets}
    current = "habit"
    for sent in _split_zh_sentences(text):
        # Skip trailing flowering/fruiting lines into flower/fruit appropriately
        if re.match(r"^花期[：:]", sent):
            buckets["flower"].append(sent)
            continue
        if re.match(r"^果期[：:]", sent):
            buckets["fruit"].append(sent)
            continue
        # Split on Chinese semicolon ； when a sentence mixes two organs
        sub_clauses = [c.strip() for c in re.split(r"；\s*", sent) if c.strip()] if "；" in sent else [sent]
        for idx, clause in enumerate(sub_clauses):
            piece = clause + ("；" if idx < len(sub_clauses) - 1 and not clause.endswith(("。", "；")) else "")
            matched = None
            for organ_id, rx in ZH_ORGAN_RULES:
                if rx.search(clause):
                    matched = organ_id
                    break
            if not matched:
                for organ_id, rx in ZH_ORGAN_FALLBACK:
                    if rx.search(clause):
                        matched = organ_id
                        break
            if matched:
                current = matched
            buckets[current].append(piece)
    return {k: "".join(v).strip() for k, v in buckets.items()}


# ---------------------------------------------------------------------------
# Trait Extraction with Negation Protection & Evidence Snippets
# ---------------------------------------------------------------------------
COMPILED_TRAITS = []
for _t in TRAITS:
    COMPILED_TRAITS.append({
        **_t,
        "_zh_rx": re.compile(_t["zh_re"]) if _t.get("zh_re") else None,
        "_en_rx": re.compile(_t["en_re"], re.I) if _t.get("en_re") else None,
    })

COMPILED_IND = []
for _ind in INDUMENTUM_TYPES:
    COMPILED_IND.append({
        **_ind,
        "_zh_rx": re.compile(_ind["zh_re"]),
        "_en_rx": re.compile(_ind["en_re"], re.I),
    })

NEG_ZH_RX = re.compile(NEG_ZH_DEFAULT)
NEG_EN_RX = re.compile(rf"\b{NEG_EN_DEFAULT}\b", re.I)


def _match_in_text_zh(text: str, rx: re.Pattern, skip_neg: bool = False) -> str:
    """Returns matched snippet (<= 65 chars) or '' if not matched / negated."""
    if not text or not rx:
        return ""
    for clause in re.split(r"[。；;，,！？\n]+", text):
        clause = clause.strip()
        if not clause:
            continue
        m = rx.search(clause)
        if not m:
            continue
        if not skip_neg:
            # Check up to 5 chars immediately before the match for Chinese negation
            prefix = clause[max(0, m.start() - 5): m.start()]
            if NEG_ZH_RX.search(prefix):
                continue
        # Build clean snippet around match
        if len(clause) <= 55:
            return clause
        s0 = max(0, m.start() - 18)
        s1 = min(len(clause), m.end() + 26)
        snip = clause[s0:s1]
        if s0 > 0:
            snip = "…" + snip
        if s1 < len(clause):
            snip = snip + "…"
        return snip
    return ""


def _match_in_text_en(text: str, rx: re.Pattern, skip_neg: bool = False) -> str:
    """Returns matched snippet (<= 95 chars) or '' if not matched / negated."""
    if not text or not rx:
        return ""
    for clause in re.split(r"[.;\n]+", text):
        clause = clause.strip()
        if not clause:
            continue
        m = rx.search(clause)
        if not m:
            continue
        if not skip_neg:
            prefix = clause[max(0, m.start() - 24): m.start()]
            if NEG_EN_RX.search(prefix):
                continue
        if len(clause) <= 85:
            return clause
        s0 = max(0, m.start() - 28)
        s1 = min(len(clause), m.end() + 45)
        snip = clause[s0:s1].strip()
        if s0 > 0:
            snip = "…" + snip
        if s1 < len(clause):
            snip = snip + "…"
        return snip
    return ""


def extract_traits_for_taxon(organs_en: dict[str, str], organs_zh: dict[str, str],
                             full_en: str, full_zh: str, is_fern: bool = False,
                             family_key: str = "", eco_en: str = "", eco_zh: str = "") -> tuple[list[str], dict[str, dict], dict[str, list[str]]]:
    """
    Returns:
      trait_ids: sorted list of matched trait IDs (including organ-specific & cross-organ ind_*)
      snippets:  { trait_id: { 'en': ..., 'zh': ... } }
      ind_organs: { 'ind_<key>': ['stem', 'leaf', ...] }
    """
    matched_ids: set[str] = set()
    snippets: dict[str, dict[str, str]] = {}
    ind_organs: dict[str, list[str]] = {}

    if is_fern:
        matched_ids.add("habit_fern")

    for t in COMPILED_TRAITS:
        tid = t["id"]
        organ = t["organ"]
        skip_neg = t.get("skip_neg", False)

        # Strict guard: fern-specific traits ONLY apply to Pteridophytes (0 false hits on seed plants!)
        if organ == "fern":
            if not is_fern:
                continue
            en_text = (full_en + " " + eco_en).strip() if t["group"] == "fern_ecology" else full_en
            zh_text = (full_zh + " " + eco_zh).strip() if t["group"] == "fern_ecology" else full_zh
        else:
            # Strict guard: syconium (fig) only occurs in Moraceae
            if tid == "flower_syconium" and family_key and family_key != "moraceae":
                continue

            en_text = organs_en.get(organ, "")
            zh_text = organs_zh.get(organ, "")
            # Guard against 'leaflets opposite / 小葉對生' falsely tagging whole-leaf arrangement
            if t["group"] == "leaf_arr":
                en_text, zh_text = strip_leaflet_clauses(en_text, zh_text)
            # Special cross-organ fallback for whole-plant exudates/habit when stated anywhere
            if organ == "habit" and t["group"] == "habit_exudate":
                en_text = full_en
                zh_text = full_zh
            elif organ == "stem" and t["id"] in ("stem_tendril", "stem_aerial_root"):
                en_text = en_text or full_en
                zh_text = zh_text or full_zh

        en_snip = _match_in_text_en(en_text, t["_en_rx"], skip_neg)
        zh_snip = _match_in_text_zh(zh_text, t["_zh_rx"], skip_neg)

        if en_snip or zh_snip:
            matched_ids.add(tid)
            entry = {}
            if en_snip:
                entry["en"] = en_snip
            if zh_snip:
                entry["zh"] = zh_snip
            snippets[tid] = entry

    # Cross-organ Indumentum Index (scan all 5 standard organs per hair type)
    for ind in COMPILED_IND:
        ind_id = f"ind_{ind['key']}"
        skip_neg = ind.get("skip_neg", False)
        hit_organs: list[str] = []
        best_en = ""
        best_zh = ""
        for o in ORGANS:
            oid = o["id"]
            if oid == "fern":
                continue
            es = _match_in_text_en(organs_en.get(oid, ""), ind["_en_rx"], skip_neg)
            zs = _match_in_text_zh(organs_zh.get(oid, ""), ind["_zh_rx"], skip_neg)
            if es or zs:
                hit_organs.append(oid)
                if not best_en and es:
                    best_en = es
                if not best_zh and zs:
                    best_zh = zs
        # Fallback to full morphology if text wasn't split into an organ bucket
        if not hit_organs and (full_en or full_zh):
            es = _match_in_text_en(full_en, ind["_en_rx"], skip_neg)
            zs = _match_in_text_zh(full_zh, ind["_zh_rx"], skip_neg)
            if es or zs:
                hit_organs.append("habit")
                best_en = es
                best_zh = zs

        if hit_organs:
            matched_ids.add(ind_id)
            ind_organs[ind_id] = hit_organs
            entry = {}
            if best_en:
                entry["en"] = best_en
            if best_zh:
                entry["zh"] = best_zh
            snippets[ind_id] = entry

    return sorted(matched_ids), snippets, ind_organs


# ---------------------------------------------------------------------------
# Dichotomous Key Parser
# ---------------------------------------------------------------------------
def parse_fohk_key(rows: list[dict], target_rank: str, oid_to_id: dict[str, str]) -> list[dict]:
    seen = set()
    out = []
    for r in rows:
        num = clean_ws(r.get("#", ""))
        desc = clean_ws(r.get("Describe", ""))
        to_txt = clean_ws(r.get("To", ""))
        link = clean_ws(r.get("Link", ""))
        if not num and not desc:
            continue
        sig = (num, desc, to_txt)
        if sig in seen:
            continue
        seen.add(sig)
        # Extract target internal ID from link (?pType=genus&oID=4822 or pType=species&oID=7924)
        target_id = ""
        m_oid = re.search(r"oID=(\d+)", link)
        if m_oid and m_oid.group(1) in oid_to_id:
            target_id = oid_to_id[m_oid.group(1)]
        # Extract next couplet step if To is a pure number (e.g. '2', '12')
        next_step = ""
        if not target_id and re.match(r"^\d+$", to_txt):
            next_step = to_txt
        out.append({
            "step": num.rstrip("."),
            "text": desc,
            "to": to_txt,
            "next": next_step,
            "targetId": target_id,
            "targetRank": target_rank if target_id else "",
        })
    return out


def parse_fosz_key(rows: list[dict], target_rank: str, name_to_id: dict[str, str]) -> list[dict]:
    seen = set()
    out = []
    for r in rows:
        num = clean_ws(r.get("#", ""))
        if num.endswith(".0"):
            num = num[:-2]
        desc = clean_ws(r.get("Describe", ""))
        to_txt = clean_ws(r.get("To", ""))
        if to_txt.lower() == "na":
            to_txt = ""
        link = clean_ws(r.get("Link", ""))
        if not num and not desc:
            continue
        sig = (num, desc, to_txt)
        if sig in seen:
            continue
        seen.add(sig)

        target_id = ""
        if link:
            # Link looks like /fsz/info/Huperzia or /fsz/info/Clematis loureiroana
            slug = link.split("/fsz/info/")[-1].strip()
            if target_rank == "genus":
                gk = norm_genus_key(slug)
                target_id = name_to_id.get(gk, "")
            else:
                fk, bk = extract_taxon_keys(slug)
                target_id = name_to_id.get(fk, "") or name_to_id.get(bk, "")

        # Extract next step number in parens at end of Describe like "(2)" or "（2）"
        next_step = ""
        if not target_id:
            m_next = re.search(r"[（(]\s*(\d+)\s*[）)]\s*$", desc)
            if m_next:
                next_step = m_next.group(1)
            elif re.match(r"^\d+$", to_txt):
                next_step = to_txt

        out.append({
            "step": num,
            "text": desc,
            "to": to_txt,
            "next": next_step,
            "targetId": target_id,
            "targetRank": target_rank if target_id else "",
        })
    return out


# ---------------------------------------------------------------------------
# Windows Native S2T Dictionary Generator (100% offline coverage for FOSZ)
# ---------------------------------------------------------------------------
S2T_PHRASE_OVERRIDES = {
    "植物志": "植物誌",
    "树干": "樹幹",
    "主干": "主幹",
    "茎干": "莖幹",
    "干生花": "幹生花",
    "老干": "老幹",
    "枝干": "枝幹",
    "干果": "乾果",
    "干膜质": "乾膜質",
    "干后": "乾後",
    "干时": "乾時",
    "干燥": "乾燥",
    "干枯": "乾枯",
    "卷须": "捲鬚",
    "复叶": "複葉",
    "复果": "複果",
    "复伞形": "複傘形",
    "复总状": "複總狀",
    "疏松": "疏鬆",
    "松散": "鬆散",
    "蓬松": "蓬鬆",
    "松软": "鬆軟",
    "里": "裡",
    "里面": "裡面",
    "发亮": "發亮",
    "发达": "發達",
    "发育": "發育",
    "发生": "發生",
    "发芽": "發芽",
    "头发": "頭髮",
    "须根": "鬚根",
    "芒须": "芒鬚",
    "后变": "後變",
    "以后": "以後",
    "随后": "隨後",
    "先后": "先後",
    "向后": "向後",
    "熟后": "熟後",
    "落后": "落後",
    "花后": "花後",
    "果后": "果後",
    "表面": "表面",
    "钟乳体": "鐘乳體",
    "钟状": "鐘狀",
    "浅钟形": "淺鐘形",
    "钟形": "鐘形",
    "面": "面",
    "只": "只",
    "余": "餘",
    "纤毛": "纖毛",
    "绒毛": "絨毛",
    "茸毛": "茸毛",
    "台": "臺",
    "台湾": "台灣",
    "准": "準",
    "并": "並",
    "合并": "合併",
    "并生": "並生",
    "采": "採",
    "采集": "採集",
    "冲": "沖",
    "葵涌": "葵涌",
    "涌": "涌",
    "系": "系",
    "游离": "游離",
    "生于": "生於",
    "布于": "布於",
    "位于": "位於",
    "产于": "產於",
    "着生于": "著生於",
    "见于": "見於",
    "存于": "存於",
    "属于": "屬於",
    "附生于": "附生於",
    "散生于": "散生於",
    "单生于": "單生於",
    "集生于": "集生於",
    "顶生于": "頂生於",
    "背生于": "背生於",
    "斜生于": "斜生於",
    "聚生于": "聚生於",
    "排于": "排於",
    "藏于": "藏於",
    "包于": "包於",
    "伸出于": "伸出於",
    "突出于": "突出於",
    "下陷于": "下陷於",
    "不同于": "不同於",
    "近似于": "近似於",
    "相似于": "相似於",
    "介乎于": "介乎於",
    "仅见于": "僅見於",
    "限于": "限於",
    "大于": "大於",
    "小于": "小於",
    "长于": "長於",
    "短于": "短於",
    "宽于": "寬於",
    "高于": "高於",
    "低于": "低於",
    "近于": "近於",
    "趋于": "趨於",
    "由于": "由於",
    "关于": "關於",
    "对于": "對於",
    "至于": "至於",
    "易于": "易於",
    "适于": "適於",
    "多于": "多於",
    "少于": "少於",
    "合于": "合於",
    "开于": "開於",
    "达于": "達於",
    "贴于": "貼於",
    "紧贴于": "緊貼於",
    "垂于": "垂於",
    "满布于": "滿布於",
    "分布于": "分佈於",
    "分布": "分佈",
    "广布于": "廣佈於",
    "广布": "廣佈",
    "谷": "谷",
    "山谷": "山谷",
    "沟谷": "溝谷",
    "溪谷": "溪谷",
    "板": "板",
    "木板": "木板",
    "板根": "板根",
    "叶": "葉",
    "茎": "莖",
    "脉": "脈",
    "齿": "齒",
    "圆": "圓",
    "锥": "錐",
    "总": "總",
    "伞": "傘",
    "鳞": "鱗",
    "无": "無",
    "长": "長",
    "针": "針",
    "乔": "喬",
    "树": "樹",
    "丝": "絲",
    "单": "單",
    "双": "雙",
    "对": "對",
    "轮": "輪",
    "两": "兩",
}


def build_s2t_json(all_zh_texts: list[str]) -> dict:
    """Collect every CJK char across all texts and map Simplified -> Traditional via Windows LCMapStringEx."""
    chars = set()
    for t in all_zh_texts:
        if not t:
            continue
        for ch in t:
            code = ord(ch)
            if 0x4E00 <= code <= 0x9FFF:
                chars.add(ch)

    k32 = ctypes.windll.kernel32
    LCMAP_TRADITIONAL_CHINESE = 0x04000000
    char_map: dict[str, str] = {}
    for ch in sorted(chars):
        n = k32.LCMapStringEx("zh-CN", LCMAP_TRADITIONAL_CHINESE, ch, 1, None, 0, None, None, 0)
        if n > 0:
            buf = ctypes.create_unicode_buffer(n)
            k32.LCMapStringEx("zh-CN", LCMAP_TRADITIONAL_CHINESE, ch, 1, buf, n, None, None, 0)
            trad = buf.value
            if trad and trad != ch:
                # Avoid bad default single-char conversions handled by phrases
                if ch in ("干", "松", "面", "谷", "系", "板", "冲", "涌", "只", "后", "发", "复", "里", "志", "台"):
                    continue
                char_map[ch] = trad

    # Add safe default single-char conversions for botanical frequency
    char_map["后"] = "後"
    char_map["发"] = "發"
    char_map["复"] = "複"
    char_map["须"] = "鬚"
    char_map["卷"] = "捲"
    char_map["余"] = "餘"
    char_map["并"] = "並"
    char_map["钟"] = "鐘"
    char_map["范"] = "範"
    char_map["历"] = "歷"
    char_map["系"] = "系"
    char_map["采"] = "採"

    # Build ordered phrase list (longest first)
    phrases = sorted(
        [(k, v) for k, v in S2T_PHRASE_OVERRIDES.items() if len(k) >= 2 and k != v],
        key=lambda x: -len(x[0]),
    )
    return {
        "phrases": phrases,
        "chars": char_map,
    }


def apply_s2t(text: str, s2t_data: dict) -> str:
    if not text:
        return ""
    res = text
    for k, v in s2t_data["phrases"]:
        if k in res:
            res = res.replace(k, v)
    cmap = s2t_data["chars"]
    return "".join(cmap.get(c, c) for c in res)


# ---------------------------------------------------------------------------
# Main Build Pipeline
# ---------------------------------------------------------------------------
def main() -> None:
    t0 = time.time()
    print("[1/7] Loading FOHK and FOSZ CSV files...")

    fohk_fam_list = load_csv(find_csv(FOHK_DIR, "FOHK_Family List"))
    fohk_fam_det = load_csv(find_csv(FOHK_DIR, "FOHK_Family Details List"))
    fohk_gen_list = load_csv(find_csv(FOHK_DIR, "FOHK_Genus List"))
    fohk_gen_det = load_csv(find_csv(FOHK_DIR, "FOHK_Genus Details List"))
    fohk_sp_list = load_csv(find_csv(FOHK_DIR, "FOHK_SpeciesList"))
    fohk_sp_det = load_csv(find_csv(FOHK_DIR, "FOHK_Species Details List"))
    fohk_ferns = load_csv(find_csv(FOHK_DIR, "FOHK_Ferns_Species List"))

    fosz_fam_list = load_csv(find_csv(FOSZ_DIR, "FOSZ_Family List"))
    fosz_fam_det = load_csv(find_csv(FOSZ_DIR, "FOSZ_Family Detail List"))
    fosz_fg_list = load_csv(find_csv(FOSZ_DIR, "FOSZ_FamilynGenus List"))
    fosz_gen_det = load_csv(find_csv(FOSZ_DIR, "FOSZ_Genus Detail List"))
    fosz_sp_det = load_csv(find_csv(FOSZ_DIR, "FOSZ_Species Detail List"))

    fern_sids = {r["SID"].strip() for r in fohk_ferns if r.get("SID")}

    # -----------------------------------------------------------------------
    # 2. Build Families (HK-Primary)
    # -----------------------------------------------------------------------
    print("[2/7] Merging Families & Genera (HK-primary)...")
    families: dict[str, dict] = {}
    fid_to_fam_id: dict[str, str] = {}
    fam_key_to_id: dict[str, str] = {}

    # Group FOHK family detail rows by FID
    fohk_fam_det_by_fid: dict[str, list[dict]] = defaultdict(list)
    for r in fohk_fam_det:
        fid = r.get("FID", "").strip()
        if fid:
            fohk_fam_det_by_fid[fid].append(r)

    for r in fohk_fam_list:
        fid = r.get("FID", "").strip()
        raw_fam = r.get("Family", "").strip()
        zh_hk, en = (raw_fam.split("(ln)", 1) + [""])[:2] if "(ln)" in raw_fam else ("", raw_fam)
        zh_hk, en = zh_hk.strip(), en.strip()
        fkey = norm_family_key(en)
        fam_id = f"F_{fkey}"
        fid_to_fam_id[fid] = fam_id
        fam_key_to_id[fkey] = fam_id

        det_rows = fohk_fam_det_by_fid.get(fid, [])
        fohk_raw = ""
        for dr in det_rows:
            if dr.get("FOHK", "").strip():
                fohk_raw = dr["FOHK"]
                break

        families[fam_id] = {
            "id": fam_id,
            "isHK": True,
            "fohkId": fid,
            "sci": en,
            "zhHK": zh_hk,
            "zhSZ": "",
            "fohkRaw": fohk_raw,
            "fohkKeyRows": det_rows,
            "foszRaw": "",
            "foszKeyRows": [],
            "genera": [],
            "speciesCount": 0,
            "hkSpeciesCount": 0,
        }

    # Group FOSZ family detail rows by canonical family key
    fosz_fam_det_by_key: dict[str, list[dict]] = defaultdict(list)
    fosz_fam_zh_by_key: dict[str, str] = {}
    fosz_fam_en_by_key: dict[str, str] = {}
    for r in fosz_fam_det:
        fe = r.get("Family_ENG", "").strip()
        fc = r.get("Family", "").strip()
        if not fe:
            continue
        fkey = norm_family_key(fe)
        fosz_fam_det_by_key[fkey].append(r)
        if fc and fkey not in fosz_fam_zh_by_key:
            fosz_fam_zh_by_key[fkey] = fc
        if fe and fkey not in fosz_fam_en_by_key:
            fosz_fam_en_by_key[fkey] = fe.title() if fe.isupper() else fe

    for fkey, det_rows in fosz_fam_det_by_key.items():
        fosz_raw = ""
        for dr in det_rows:
            if dr.get("FOSZ", "").strip():
                fosz_raw = dr["FOSZ"]
                break
        if fkey in fam_key_to_id:
            fam = families[fam_key_to_id[fkey]]
            fam["zhSZ"] = fosz_fam_zh_by_key.get(fkey, "")
            fam["foszRaw"] = fosz_raw
            fam["foszKeyRows"] = det_rows
        else:
            # Skip subfam rows like "subfam. bambusoideae" as standalone families
            if fkey.startswith("subfam"):
                continue
            fam_id = f"F_{fkey}"
            fam_key_to_id[fkey] = fam_id
            families[fam_id] = {
                "id": fam_id,
                "isHK": False,
                "fohkId": "",
                "sci": fosz_fam_en_by_key.get(fkey, fkey.capitalize()),
                "zhHK": "",
                "zhSZ": fosz_fam_zh_by_key.get(fkey, ""),
                "fohkRaw": "",
                "fohkKeyRows": [],
                "foszRaw": fosz_raw,
                "foszKeyRows": det_rows,
                "genera": [],
                "speciesCount": 0,
                "hkSpeciesCount": 0,
            }

    # -----------------------------------------------------------------------
    # 3. Build Genera (HK-Primary)
    # -----------------------------------------------------------------------
    genera: dict[str, dict] = {}
    gid_to_gen_id: dict[str, str] = {}
    gen_key_to_id: dict[str, str] = {}

    # Pre-map GID -> FID from FOHK_Family Details List key links
    gid_to_fid: dict[str, str] = {}
    for r in fohk_fam_det:
        link = r.get("Link", "")
        m = re.search(r"pType=genus&oID=(\d+)", link)
        if m:
            gid_to_fid[m.group(1)] = r.get("FID", "").strip()

    # Also pre-map genus_key -> family_key from FOHK_SpeciesList & FOSZ_FamilynGenus
    gen_key_to_fam_key: dict[str, str] = {}
    for r in fohk_sp_list:
        gk = norm_genus_key(r.get("Species", ""))
        fk = norm_family_key(r.get("Family_ENG", ""))
        if gk and fk and gk not in gen_key_to_fam_key:
            gen_key_to_fam_key[gk] = fk

    fosz_gen_to_fam_key: dict[str, str] = {}
    for r in fosz_fg_list:
        gk = norm_genus_key(r.get("GLink", "").split("/")[-1])
        fk = norm_family_key(r.get("FLink", "").split("/")[-1])
        if gk and fk:
            fosz_gen_to_fam_key[gk] = fk
            if gk not in gen_key_to_fam_key:
                gen_key_to_fam_key[gk] = fk

    fohk_gen_det_by_gid: dict[str, list[dict]] = defaultdict(list)
    for r in fohk_gen_det:
        gid = r.get("GID", "").strip()
        if gid:
            fohk_gen_det_by_gid[gid].append(r)

    for r in fohk_gen_list:
        gid = r.get("GID", "").strip()
        raw_gen = r.get("Genus", "").strip()
        zh_hk, en = (raw_gen.split("(ln)", 1) + [""])[:2] if "(ln)" in raw_gen else ("", raw_gen)
        zh_hk, en = zh_hk.strip(), en.strip()
        gkey = norm_genus_key(en)
        if not gkey:
            continue
        gen_id = f"G_{gkey}"
        gid_to_gen_id[gid] = gen_id
        gen_key_to_id[gkey] = gen_id

        fam_id = ""
        if gid in gid_to_fid and gid_to_fid[gid] in fid_to_fam_id:
            fam_id = fid_to_fam_id[gid_to_fid[gid]]
        elif gkey in gen_key_to_fam_key and gen_key_to_fam_key[gkey] in fam_key_to_id:
            fam_id = fam_key_to_id[gen_key_to_fam_key[gkey]]

        det_rows = fohk_gen_det_by_gid.get(gid, [])
        fohk_raw = ""
        for dr in det_rows:
            if dr.get("FOHK", "").strip():
                fohk_raw = dr["FOHK"]
                break

        genera[gen_id] = {
            "id": gen_id,
            "isHK": True,
            "fohkId": gid,
            "familyId": fam_id,
            "sci": en,
            "zhHK": zh_hk,
            "zhSZ": "",
            "fohkRaw": fohk_raw,
            "fohkKeyRows": det_rows,
            "foszRaw": "",
            "foszKeyRows": [],
            "species": [],
            "hkSpeciesCount": 0,
        }

    # Merge FOSZ Genera
    fosz_gen_det_by_key: dict[str, list[dict]] = defaultdict(list)
    fosz_gen_meta: dict[str, tuple[str, str, str]] = {}
    for r in fosz_gen_det:
        ge = r.get("Genus_ENG", "").strip()
        gc = r.get("Genus_CHI", "").strip()
        fm = r.get("Family", "").strip()
        gkey = norm_genus_key(ge)
        if not gkey:
            continue
        fosz_gen_det_by_key[gkey].append(r)
        if gkey not in fosz_gen_meta:
            # Extract English family name from "毛茛科 RANUNCULACEAE"
            m_fe = re.search(r"([A-Za-z\(\)]+)\s*$", fm)
            fkey = norm_family_key(m_fe.group(1)) if m_fe else fosz_gen_to_fam_key.get(gkey, "")
            fosz_gen_meta[gkey] = (ge.split()[0].capitalize(), gc, fkey)

    for gkey, det_rows in fosz_gen_det_by_key.items():
        fosz_raw = ""
        for dr in det_rows:
            if dr.get("FOSZ", "").strip():
                fosz_raw = dr["FOSZ"]
                break
        sci_cap, gc, fkey = fosz_gen_meta.get(gkey, (gkey.capitalize(), "", ""))
        if gkey in gen_key_to_id:
            gen = genera[gen_key_to_id[gkey]]
            gen["zhSZ"] = gc
            gen["foszRaw"] = fosz_raw
            gen["foszKeyRows"] = det_rows
            if not gen["familyId"] and fkey in fam_key_to_id:
                gen["familyId"] = fam_key_to_id[fkey]
        else:
            gen_id = f"G_{gkey}"
            gen_key_to_id[gkey] = gen_id
            fam_id = fam_key_to_id.get(fkey, "")
            genera[gen_id] = {
                "id": gen_id,
                "isHK": False,
                "fohkId": "",
                "familyId": fam_id,
                "sci": sci_cap,
                "zhHK": "",
                "zhSZ": gc,
                "fohkRaw": "",
                "fohkKeyRows": [],
                "foszRaw": fosz_raw,
                "foszKeyRows": det_rows,
                "species": [],
                "hkSpeciesCount": 0,
            }

    # -----------------------------------------------------------------------
    # 4. Build Species (HK-Primary + 3-tier FOSZ matching + Plant Type repair)
    # -----------------------------------------------------------------------
    print("[3/7] Merging Species, repairing Plant Type & matching synonyms...")
    fohk_sp_det_by_sid: dict[str, dict] = {}
    for r in fohk_sp_det:
        sid = r.get("SID", "").strip()
        if not sid:
            continue
        if sid not in fohk_sp_det_by_sid:
            fohk_sp_det_by_sid[sid] = r
        else:
            # Fill any blank fields from duplicate row
            existing = fohk_sp_det_by_sid[sid]
            for k, v in r.items():
                if not existing.get(k) and v:
                    existing[k] = v

    # Compute majority valid Plant Type per family so we can repair the 110 corrupted rows
    fam_plant_types: dict[str, Counter] = defaultdict(Counter)
    for r in fohk_sp_list:
        sid = r.get("SID", "").strip()
        det = fohk_sp_det_by_sid.get(sid, {})
        pt = det.get("Plant Type", "").strip()
        fk = norm_family_key(r.get("Family_ENG", ""))
        if pt in VALID_PLANT_TYPES and fk:
            fam_plant_types[fk][pt] += 1

    species_list: list[dict] = []
    sid_to_sp_id: dict[str, str] = {}
    sp_full_to_id: dict[str, str] = {}
    sp_bi_to_ids: dict[str, list[str]] = defaultdict(list)
    sp_syn_to_ids: dict[str, list[str]] = defaultdict(list)
    repaired_pt_count = 0

    for idx, r in enumerate(fohk_sp_list):
        sid = r.get("SID", "").strip()
        sci_full = clean_ws(r.get("Species", ""))
        full_key, bi_key = extract_taxon_keys(sci_full)
        sp_id = f"S_HK_{sid}" if sid else f"S_HK_R{idx}"
        sid_to_sp_id[sid] = sp_id

        fk = norm_family_key(r.get("Family_ENG", ""))
        fam_id = fam_key_to_id.get(fk, "")
        gk = norm_genus_key(sci_full)
        gen_id = gen_key_to_id.get(gk, "")
        if not gen_id and gk:
            # Create missing HK genus stub from species list
            gen_id = f"G_{gk}"
            gen_key_to_id[gk] = gen_id
            genera[gen_id] = {
                "id": gen_id,
                "isHK": True,
                "fohkId": "",
                "familyId": fam_id,
                "sci": gk.capitalize(),
                "zhHK": "",
                "zhSZ": "",
                "fohkRaw": "",
                "fohkKeyRows": [],
                "foszRaw": "",
                "foszKeyRows": [],
                "species": [],
                "hkSpeciesCount": 0,
            }
        if gen_id and not genera[gen_id]["familyId"] and fam_id:
            genera[gen_id]["familyId"] = fam_id

        det = fohk_sp_det_by_sid.get(sid, {})
        pt = det.get("Plant Type", "").strip()
        if pt not in VALID_PLANT_TYPES:
            if sid in fern_sids:
                pt = "蕨類植物"
                repaired_pt_count += 1
            elif fk in fam_plant_types and fam_plant_types[fk]:
                pt = fam_plant_types[fk].most_common(1)[0][0]
                repaired_pt_count += 1
            else:
                pt = "被子植物（雙子葉植物）"
                repaired_pt_count += 1

        fohk_parsed = parse_fohk_html(det.get("FOHK", ""), rank="species")

        # Collect synonyms from Synonym col + FOHK nomenclature
        syns = list(fohk_parsed["synonyms"])
        syn_col = clean_ws(det.get("Synonym", ""))
        if syn_col:
            for part in re.split(r"[,;]", syn_col):
                _, sbi = extract_taxon_keys(part)
                if sbi and " " in sbi and sbi not in syns:
                    syns.append(sbi)

        illus = clean_ws(det.get("Illustration", ""))
        if illus and not illus.startswith("http"):
            illus = ""
        elif illus:
            illus = illus.replace(" ", "%20")

        fl_raw = clean_ws(det.get("Flower", ""))
        fr_raw = clean_ws(det.get("Fruit", ""))

        sp_obj = {
            "id": sp_id,
            "isHK": True,
            "fohkId": sid,
            "familyId": fam_id,
            "genusId": gen_id,
            "sci": sci_full,
            "sciShort": display_sci_short(sci_full),
            "fullKey": full_key,
            "biKey": bi_key,
            "zhHK": clean_ws(r.get("Chi Name", "")),
            "zhSZ": "",
            "en": clean_ws(r.get("Eng Name", "") or det.get("Common Name_ENG", "")),
            "plantType": pt,
            "isFern": (sid in fern_sids) or (pt == "蕨類植物"),
            "native": clean_ws(det.get("Native", "")),
            "cap96": clean_ws(det.get("Cap 96", "")) == "是",
            "cap586": clean_ws(det.get("Cap 586", "")) == "是",
            "rpphk": clean_ws(det.get("RPPHK", "")),
            "flText": fl_raw,
            "frText": fr_raw,
            "flMonths": parse_months(fl_raw),
            "frMonths": parse_months(fr_raw),
            "illus": illus,
            "illusDesc": "",
            "synonyms": syns,
            "fohk": fohk_parsed,
            "fosz": None,
        }
        species_list.append(sp_obj)

        if full_key:
            sp_full_to_id[full_key] = sp_id
        if bi_key:
            sp_bi_to_ids[bi_key].append(sp_id)
        for sbi in syns:
            sp_syn_to_ids[sbi].append(sp_id)

    # Verified AFCD BIH (bih.gov.hk taxon_group_id=8) supplement not yet in read-only FOHK CSV:
    # Zeuxine membranacea Lindl. (SID=13421, BIH species_id=6128) — 100% official AFCD fields, zero fabrication.
    if "13421" not in sid_to_sp_id and "F_orchidaceae" in families:
        zm_sid = "13421"
        zm_id = f"S_HK_{zm_sid}"
        zm_sci = "Zeuxine membranacea Lindl."
        zm_full, zm_bi = extract_taxon_keys(zm_sci)
        zm_gid = gen_key_to_id.get("zeuxine", "G_zeuxine")
        zm_obj = {
            "id": zm_id,
            "isHK": True,
            "fohkId": zm_sid,
            "familyId": "F_orchidaceae",
            "genusId": zm_gid,
            "sci": zm_sci,
            "sciShort": "Zeuxine membranacea",
            "fullKey": zm_full,
            "biKey": zm_bi,
            "zhHK": "膜質線柱蘭",
            "zhSZ": "",
            "en": "Delicate Zeuxine",
            "plantType": "被子植物（單子葉植物）",
            "isFern": False,
            "native": "原生",
            "cap96": True,
            "cap586": True,
            "rpphk": "",
            "flText": "8月 - 10月",
            "frText": "",
            "flMonths": [8, 9, 10],
            "frMonths": [],
            "illus": "https://bih.gov.hk/Multimedia/multimedia-dataset/2/18320/18320.jpg",
            "illusDesc": "香港植物標本室實拍圖片（源自漁農自然護理署 AFCD 香港生物多樣性資訊站 BIH）。",
            "synonyms": ["zeuxine tripleura"],
            "fohk": {
                "nomenclature": "Zeuxine membranacea Lindl. (= Zeuxine tripleura Lindl.)",
                "morphology": "",
                "locality": "",
                "distribution": "",
                "ecology": "",
                "uses": "",
                "notes": "Source: AFCD Biodiversity Information Hub (bih.gov.hk, species_id=6128, ext_species_id=13421). Newly recorded Hong Kong native orchid not yet included in the earlier FOHK CSV export; click the Hong Kong Herbarium link above for the official page.",
                "synonyms": ["zeuxine tripleura"],
            },
            "fosz": None,
        }
        species_list.append(zm_obj)
        sid_to_sp_id[zm_sid] = zm_id
        sp_full_to_id[zm_full] = zm_id
        sp_bi_to_ids[zm_bi].append(zm_id)
        sp_syn_to_ids["zeuxine tripleura"].append(zm_id)

    sp_by_id = {s["id"]: s for s in species_list}

    # Match FOSZ Species onto HK Species (3 tiers: full_key -> binomial -> synonym)
    matched_tier1 = matched_tier2 = matched_tier3 = sz_only_count = 0
    seen_fosz_keys = set()

    for idx, r in enumerate(fosz_sp_det):
        sci_full = clean_ws(r.get("Species_Full", "") or r.get("Species", ""))
        if not sci_full:
            continue
        full_key, bi_key = extract_taxon_keys(sci_full)
        if full_key in seen_fosz_keys:
            continue
        seen_fosz_keys.add(full_key)

        fosz_parsed = parse_fosz_html(r.get("FOSZ", ""), rank="species")
        zh_sz = clean_ws(r.get("Common Name_CHI", ""))
        ill_desc = clean_ws(r.get("Ill_Desc", ""))

        target_sp = None
        # Tier 1: Exact full key (with var./subsp. if present)
        if full_key in sp_full_to_id:
            cand = sp_by_id[sp_full_to_id[full_key]]
            if cand["fosz"] is None:
                target_sp = cand
                matched_tier1 += 1
        # Tier 2: Binomial match (for nominate species)
        if target_sp is None and bi_key in sp_bi_to_ids:
            for cid in sp_bi_to_ids[bi_key]:
                cand = sp_by_id[cid]
                if cand["fosz"] is None and (cand["fullKey"] == bi_key or full_key == bi_key):
                    target_sp = cand
                    matched_tier2 += 1
                    break
        # Tier 3: Synonym match (FOHK synonyms matching FOSZ binomial, or FOSZ synonyms matching FOHK binomial)
        if target_sp is None:
            if bi_key in sp_syn_to_ids:
                for cid in sp_syn_to_ids[bi_key]:
                    cand = sp_by_id[cid]
                    if cand["fosz"] is None:
                        target_sp = cand
                        matched_tier3 += 1
                        break
        if target_sp is None:
            for sbi in fosz_parsed["synonyms"]:
                if sbi in sp_bi_to_ids:
                    for cid in sp_bi_to_ids[sbi]:
                        cand = sp_by_id[cid]
                        if cand["fosz"] is None:
                            target_sp = cand
                            matched_tier3 += 1
                            break
                if target_sp is not None:
                    break

        if target_sp is not None:
            target_sp["fosz"] = fosz_parsed
            target_sp["zhSZ"] = zh_sz
            target_sp["illusDesc"] = ill_desc
            for sbi in fosz_parsed["synonyms"]:
                if sbi not in target_sp["synonyms"]:
                    target_sp["synonyms"].append(sbi)
        else:
            # Store SZ-only species (isHK=False, hidden by default, shown only if user opts in)
            sz_only_count += 1
            sp_id = f"S_SZ_{idx}"
            # Resolve Family & Genus
            fm = r.get("Family", "").strip()
            m_fe = re.search(r"([A-Za-z\(\)]+)\s*$", fm)
            fk = norm_family_key(m_fe.group(1)) if m_fe else ""
            fam_id = fam_key_to_id.get(fk, "")
            gk = norm_genus_key(sci_full)
            gen_id = gen_key_to_id.get(gk, "")
            if not gen_id and gk:
                gen_id = f"G_{gk}"
                gen_key_to_id[gk] = gen_id
                genera[gen_id] = {
                    "id": gen_id,
                    "isHK": False,
                    "fohkId": "",
                    "familyId": fam_id,
                    "sci": gk.capitalize(),
                    "zhHK": "",
                    "zhSZ": clean_ws(r.get("Genus", "").split()[0]) if r.get("Genus") else "",
                    "fohkRaw": "",
                    "fohkKeyRows": [],
                    "foszRaw": "",
                    "foszKeyRows": [],
                    "species": [],
                    "hkSpeciesCount": 0,
                }
            sp_obj = {
                "id": sp_id,
                "isHK": False,
                "fohkId": "",
                "familyId": fam_id,
                "genusId": gen_id,
                "sci": sci_full,
                "sciShort": display_sci_short(sci_full),
                "fullKey": full_key,
                "biKey": bi_key,
                "zhHK": "",
                "zhSZ": zh_sz,
                "en": "",
                "plantType": "",
                "isFern": False,
                "native": "",
                "cap96": False,
                "cap586": False,
                "rpphk": "",
                "flText": "",
                "frText": "",
                "flMonths": [],
                "frMonths": [],
                "illus": "",
                "illusDesc": ill_desc,
                "synonyms": list(fosz_parsed["synonyms"]),
                "fohk": None,
                "fosz": fosz_parsed,
            }
            species_list.append(sp_obj)
            sp_by_id[sp_id] = sp_obj
            if full_key and full_key not in sp_full_to_id:
                sp_full_to_id[full_key] = sp_id

    # -----------------------------------------------------------------------
    # 4B. Merge KFBG Flora of Hong Kong — Pteridophyta (2003, Chinese authoritative HK fern flora)
    # Replaces missing HK fern descriptions/keys across all 47 families, 96 genera & ~247 HK fern species!
    # Preserves existing FOHK IDs, illustrations, Cap 96/586 & post-2003 FOHK additions!
    # -----------------------------------------------------------------------
    kfbg_md_path = REF_DIR / "KFBG蕨類植物門.md"
    kfbg_data = parse_kfbg_ferns(kfbg_md_path) if kfbg_md_path.exists() else None
    fern_xl = prepare_fern_enrichment(REF_DIR, write_excel=False) if (REF_DIR / "香港蕨類名錄20260127 ver.KFBG2003.xlsx").exists() else None
    kfbg_sp_matched = 0
    kfbg_sp_added = 0
    kfbg_sp_filtered = 0
    if kfbg_data:
        print(f"      Merging KFBG Pteridophyta ({len(kfbg_data['families'])} fams, {len(kfbg_data['genera'])} gens, {len(kfbg_data['species'])} sps)...")

        # 4B.1 Families (47)
        for fkey_low, kf in kfbg_data["families"].items():
            fkey = norm_family_key(kf["sci"])
            if fkey in fam_key_to_id:
                fam = families[fam_key_to_id[fkey]]
                fam["isHK"] = True
                if not fam["zhHK"]:
                    fam["zhHK"] = kf["zh"]
            else:
                fam_id = f"F_{fkey}"
                fam_key_to_id[fkey] = fam_id
                fam = {
                    "id": fam_id,
                    "isHK": True,
                    "fohkId": "",
                    "sci": kf["sci"],
                    "zhHK": kf["zh"],
                    "zhSZ": "",
                    "fohkRaw": "",
                    "fohkKeyRows": [],
                    "foszRaw": "",
                    "foszKeyRows": [],
                    "genera": [],
                    "speciesCount": 0,
                    "hkSpeciesCount": 0,
                }
                families[fam_id] = fam
            fam["zhSrc"] = "kfbg"
            fam["kfbgDesc"] = kf["descZh"]
            fam["kfbgKeyLeads"] = kf["keyZh"]

        # 4B.2 Genera (96)
        for gkey_low, kg in kfbg_data["genera"].items():
            gkey = norm_genus_key(kg["sci"])
            fkey = norm_family_key(kg["famSci"])
            fam_id = fam_key_to_id.get(fkey, f"F_{fkey}")
            if gkey in gen_key_to_id:
                gen = genera[gen_key_to_id[gkey]]
                gen["isHK"] = True
                if not gen["familyId"]:
                    gen["familyId"] = fam_id
                if not gen["zhHK"] and kg["zh"]:
                    gen["zhHK"] = kg["zh"]
            else:
                gen_id = f"G_{gkey}"
                gen_key_to_id[gkey] = gen_id
                gen = {
                    "id": gen_id,
                    "isHK": True,
                    "fohkId": "",
                    "familyId": fam_id,
                    "sci": kg["sci"],
                    "zhHK": kg["zh"],
                    "zhSZ": "",
                    "fohkRaw": "",
                    "fohkKeyRows": [],
                    "foszRaw": "",
                    "foszKeyRows": [],
                    "species": [],
                    "hkSpeciesCount": 0,
                }
                genera[gen_id] = gen
            gen["zhSrc"] = "kfbg"
            gen["kfbgDesc"] = kg["descZh"]
            gen["kfbgKeyLeads"] = kg["keyZh"]

        # 4B.3 Species (247) — Match FOHK HK fern species first, then add KFBG-only HK native fern species!
        def _kfbg_sp_norm(txt: str) -> str:
            t = re.sub(r"\s+", " ", (txt or "").lower().replace("-", "").replace("ii", "i")).strip()
            parts = t.split()
            if len(parts) >= 4 and parts[2] in ("var.", "subsp.", "f."):
                return f"{parts[0]} {parts[1]} {parts[2]} {parts[3]}"
            return " ".join(parts[:2])

        # Known FOHK CSV spelling typos -> canonical KFBG binomial
        FOHK_FERN_TYPO_MAP = {
            "cyclosorus latipinnus": "cyclosorus latipinna",
            "pronephrium simplehook": "pronephrium simplex",
            "quercifilizeylanica houtt": "quercifilix zeylanica",
        }

        hk_fern_by_norm: dict[str, dict] = {}
        for s in species_list:
            if s["isHK"] and s["isFern"]:
                nk = _kfbg_sp_norm(s["sciShort"])
                hk_fern_by_norm[nk] = s
                if nk in FOHK_FERN_TYPO_MAP:
                    hk_fern_by_norm[_kfbg_sp_norm(FOHK_FERN_TYPO_MAP[nk])] = s
                # Also index 2-word binomial for base matching
                bi = " ".join(nk.split()[:2])
                if bi not in hk_fern_by_norm:
                    hk_fern_by_norm[bi] = s

        for ksp in kfbg_data["species"]:
            nk_full = _kfbg_sp_norm(ksp["sciShort"])
            target_s = hk_fern_by_norm.get(nk_full)
            if not target_s:
                for syn in ksp.get("synonyms", []):
                    sn = _kfbg_sp_norm(syn)
                    if sn in hk_fern_by_norm:
                        target_s = hk_fern_by_norm[sn]
                        break

            kfbg_parsed_obj = {
                "nomenclature": ksp["sciFull"],
                "morphology": ksp["morphZh"],
                "locality": ksp["hkLoc"],
                "distribution": ksp["distZh"],
                "ecology": ksp["notesZh"],
                "uses": f"別名：{ksp['aliases']}" if ksp["aliases"] else "",
                "notes": "資料來源：嘉道理農場暨植物園《香港植物志・蕨類植物門》（2003）",
                "synonyms": list(ksp["synonyms"]),
            }

            if target_s is not None:
                target_s["fosz"] = kfbg_parsed_obj
                target_s["zhSrc"] = "kfbg"
                if not target_s["en"] and ksp["enName"]:
                    target_s["en"] = ksp["enName"]
                for syn in ksp["synonyms"]:
                    if syn and syn not in target_s["synonyms"]:
                        target_s["synonyms"].append(syn)
                if ksp["sciShort"] and ksp["sciShort"].lower() != target_s["sciShort"].lower():
                    if ksp["sciShort"] not in target_s["synonyms"]:
                        target_s["synonyms"].insert(0, ksp["sciShort"])
                kfbg_sp_matched += 1
            else:
                # Authoritative KFBG 2003 Excel whitelist: skip OCR footnote / cultivar noise not in Excel!
                xl_match = None
                if fern_xl:
                    fn_k = norm_fern_sci(ksp["sciShort"])
                    fb_k = binomial_fern(ksp["sciShort"])
                    xl_match = fern_xl["byNorm"].get(fn_k) or fern_xl["byBi"].get(fb_k)
                    if not xl_match:
                        for syn in ksp.get("synonyms", []):
                            xl_match = fern_xl["byNorm"].get(norm_fern_sci(syn)) or fern_xl["byBi"].get(binomial_fern(syn))
                            if xl_match:
                                break
                    if not xl_match:
                        kfbg_sp_filtered += 1
                        continue

                # Add verified KFBG-recorded Hong Kong fern species missing from older FOHK CSV!
                fkey = norm_family_key(ksp["famSci"])
                gkey = norm_genus_key(ksp["genSci"])
                fam_id = fam_key_to_id.get(fkey, f"F_{fkey}")
                gen_id = gen_key_to_id.get(gkey, f"G_{gkey}")
                slug = re.sub(r"[^a-z0-9]+", "_", ksp["sciShort"].lower()).strip("_")
                sp_id = f"S_KFBG_{slug}"
                if sp_id in sp_by_id:
                    continue
                full_key, bi_key = extract_taxon_keys(ksp["sciShort"])
                zh_use = (xl_match["zhHK"] if xl_match and xl_match["zhHK"] else ksp["zhName"])
                sp_obj = {
                    "id": sp_id,
                    "isHK": True,
                    "fohkId": "",
                    "familyId": fam_id,
                    "genusId": gen_id,
                    "sci": ksp["sciFull"] or ksp["sciShort"],
                    "sciShort": ksp["sciShort"],
                    "fullKey": full_key,
                    "biKey": bi_key,
                    "zhHK": zh_use,
                    "zhSZ": "",
                    "en": ksp["enName"],
                    "plantType": "蕨類植物",
                    "isFern": True,
                    "native": "原生",
                    "cap96": False,
                    "cap586": False,
                    "rpphk": "",
                    "flText": "",
                    "frText": "",
                    "flMonths": [],
                    "frMonths": [],
                    "illus": "",
                    "illusDesc": "",
                    "synonyms": list(ksp["synonyms"]),
                    "fohk": None,
                    "fosz": kfbg_parsed_obj,
                    "zhSrc": "kfbg",
                }
                species_list.append(sp_obj)
                sp_by_id[sp_id] = sp_obj
                if full_key and full_key not in sp_full_to_id:
                    sp_full_to_id[full_key] = sp_id
                kfbg_sp_added += 1

        # 4B.4 Align against authoritative KFBG 2003 Excel (242 rows): attach kfbgNo & add any missing Excel rows!
        if fern_xl:
            all_hk_ferns_map: dict[str, dict] = {}
            all_hk_ferns_bi: dict[str, dict] = {}
            for s in species_list:
                if s["isHK"] and s["isFern"]:
                    n1 = norm_fern_sci(s["sciShort"])
                    b1 = binomial_fern(s["sciShort"])
                    all_hk_ferns_map[n1] = s
                    all_hk_ferns_bi.setdefault(b1, s)
                    for syn in s.get("synonyms") or []:
                        all_hk_ferns_map.setdefault(norm_fern_sci(syn), s)

            xl_added = 0
            for xr in fern_xl["hkRows"]:
                sp_hit = all_hk_ferns_map.get(xr["normKey"]) or all_hk_ferns_bi.get(xr["biKey"])
                if not sp_hit:
                    for es in xr["extraSyns"]:
                        sp_hit = all_hk_ferns_map.get(norm_fern_sci(es)) or all_hk_ferns_bi.get(binomial_fern(es))
                        if sp_hit:
                            break
                if sp_hit is not None:
                    sp_hit["kfbgNo"] = xr["kfbgNo"]
                    sp_hit["inKfbgExcel"] = True
                    for es in xr["extraSyns"]:
                        if es and es not in sp_hit["synonyms"]:
                            sp_hit["synonyms"].append(es)
                    if xr["zhHK"] and not sp_hit.get("zhHK"):
                        sp_hit["zhHK"] = xr["zhHK"]
                else:
                    # Excel-listed species not in FOHK or KFBG MD (e.g., Salvinia molesta, Diplopterygium sp., Microgonium sp.)
                    fkey = norm_family_key(xr["famSci"])
                    gkey = norm_genus_key(xr["genSci"])
                    fam_id = fam_key_to_id.get(fkey, f"F_{fkey}")
                    gen_id = gen_key_to_id.get(gkey, f"G_{gkey}")
                    slug = re.sub(r"[^a-z0-9]+", "_", f"{xr['kfbgNo']}_{xr['sciCanonical']}".lower()).strip("_")
                    sp_id = f"S_KFBG_{slug}"
                    full_key, bi_key = extract_taxon_keys(xr["sciCanonical"])
                    note_txt = (
                        "香港蕨類名錄（20260127 ver.KFBG2003）收錄條目；原誌未附完整形態描述，僅保留分類索引。"
                    )
                    if xr["sciCanonical"].lower() == "microgonium sp.":
                        note_txt = "KFBG 1999年5月於馬鞍山海拔 600m 山溪岩壁採獲單葉假脈屬標本（李添進 W225），因標本不夠完整暫未定種。"
                    sp_obj = {
                        "id": sp_id,
                        "isHK": True,
                        "fohkId": "",
                        "familyId": fam_id,
                        "genusId": gen_id,
                        "sci": xr["sciCanonical"],
                        "sciShort": xr["sciCanonical"],
                        "fullKey": full_key,
                        "biKey": bi_key,
                        "zhHK": xr["zhHK"],
                        "zhSZ": "",
                        "en": "",
                        "plantType": "蕨類植物",
                        "isFern": True,
                        "native": "外來" if "salvinia molesta" in xr["sciCanonical"].lower() else "原生",
                        "cap96": False,
                        "cap586": False,
                        "rpphk": "",
                        "flText": "",
                        "frText": "",
                        "flMonths": [],
                        "frMonths": [],
                        "illus": "",
                        "illusDesc": "",
                        "synonyms": list(xr["extraSyns"]),
                        "fohk": None,
                        "fosz": {
                            "nomenclature": xr["sciCanonical"],
                            "morphology": "",
                            "locality": "",
                            "distribution": "",
                            "ecology": "",
                            "uses": "",
                            "notes": note_txt,
                            "synonyms": list(xr["extraSyns"]),
                        },
                        "zhSrc": "kfbg",
                        "kfbgNo": xr["kfbgNo"],
                        "inKfbgExcel": True,
                    }
                    species_list.append(sp_obj)
                    sp_by_id[sp_id] = sp_obj
                    kfbg_sp_added += 1
                    xl_added += 1

            # 4B.5 Match ALL HK ferns against Taiwan 2019 Fern Index & export updated Excel!
            full_fern_syn_map: dict[str, list[str]] = {}
            tw_matched_total = 0
            for s in species_list:
                if not (s["isHK"] and s["isFern"]):
                    continue
                syns_all = list(s.get("synonyms") or [])
                if s.get("fosz") and s["fosz"].get("synonyms"):
                    syns_all.extend(s["fosz"]["synonyms"])
                n1 = norm_fern_sci(s["sciShort"])
                b1 = binomial_fern(s["sciShort"])
                full_fern_syn_map.setdefault(n1, []).extend(syns_all)
                full_fern_syn_map.setdefault(b1, []).extend(syns_all)
                tw_hit = match_taiwan_fern(fern_xl["twIndex"], s["sciShort"], syns_all)
                if tw_hit:
                    s["zhTW"] = tw_hit["zhTW"]
                    s["twSci"] = tw_hit["twSci"]
                    tw_matched_total += 1

            xl_exp = export_enriched_fern_excel(
                REF_DIR / "香港蕨類名錄20260127 ver.KFBG2003.xlsx",
                REF_DIR / "香港蕨類名錄20260127_ver.KFBG2003_已補台灣名.xlsx",
                fern_xl["hkRows"],
                fern_xl["twIndex"],
                full_fern_syn_map,
            )
            print(
                f"      KFBG Fern Species: {kfbg_sp_matched} matched FOHK, {kfbg_sp_added} added (incl. {xl_added} Excel-only), "
                f"{kfbg_sp_filtered} OCR noise filtered! Taiwan names matched: {tw_matched_total} HK ferns (Excel export: {xl_exp['matched']}/{xl_exp['total']}, {xl_exp['diffZh']} diff zh)."
            )
        else:
            print(f"      KFBG Fern Species: {kfbg_sp_matched} matched existing FOHK ferns, {kfbg_sp_added} newly added HK ferns!")

    # Build lookup map for FOSZ species key links (fullKey/biKey -> sp_id, preferring HK species)
    fosz_sp_link_map: dict[str, str] = {}
    for s in species_list:
        if s["isHK"]:
            if s["fullKey"]:
                fosz_sp_link_map[s["fullKey"]] = s["id"]
            if s["biKey"] and s["biKey"] not in fosz_sp_link_map:
                fosz_sp_link_map[s["biKey"]] = s["id"]
    for s in species_list:
        if not s["isHK"]:
            if s["fullKey"] and s["fullKey"] not in fosz_sp_link_map:
                fosz_sp_link_map[s["fullKey"]] = s["id"]
            if s["biKey"] and s["biKey"] not in fosz_sp_link_map:
                fosz_sp_link_map[s["biKey"]] = s["id"]

    # Link Family -> Genera -> Species lists
    for gen_id, g in genera.items():
        fid = g["familyId"]
        if fid and fid in families:
            families[fid]["genera"].append(gen_id)

    for s in species_list:
        gid = s["genusId"]
        fid = s["familyId"]
        if gid and gid in genera:
            genera[gid]["species"].append(s["id"])
            if s["isHK"]:
                genera[gid]["hkSpeciesCount"] += 1
        if fid and fid in families:
            families[fid]["speciesCount"] += 1
            if s["isHK"]:
                families[fid]["hkSpeciesCount"] += 1

    # -----------------------------------------------------------------------
    # 5. Parse Descriptions into Organs, Parse Keys & Extract Bilingual Traits
    # -----------------------------------------------------------------------
    print("[4/7] Parsing organ sections, dichotomous keys & extracting bilingual traits...")

    # Track trait rollups (focusing on HK taxa as primary, plus SZ counts)
    # trait_id -> { directFamHK, directGenHK, spHK, famCountHK, genCountHK, famExamplesHK, genExamplesHK }
    trait_direct_fam_hk: dict[str, set[str]] = defaultdict(set)
    trait_direct_gen_hk: dict[str, set[str]] = defaultdict(set)
    trait_sp_hk: dict[str, list[str]] = defaultdict(list)
    trait_fam_sp_hk: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    trait_gen_sp_hk: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    all_zh_texts_for_s2t: list[str] = []

    families_detail_out: dict[str, dict] = {}
    fam_sex_map: dict[str, list[str]] = {}
    fam_simple_confirmed: dict[str, bool] = {}
    fam_organs_cache: dict[str, tuple[dict, dict]] = {}
    for fid, f in families.items():
        fohk_p = parse_fohk_html(f["fohkRaw"], rank="family") if f["fohkRaw"] else None
        if f.get("zhSrc") == "kfbg" and f.get("kfbgDesc"):
            fosz_p = {"morphology": f["kfbgDesc"], "distribution": ""}
        else:
            fosz_p = parse_fosz_html(f["foszRaw"], rank="family") if f["foszRaw"] else None
        en_m = fohk_p["morphology"] if fohk_p else ""
        zh_m = fosz_p["morphology"] if fosz_p else ""
        if f["zhSZ"]:
            all_zh_texts_for_s2t.append(f["zhSZ"])
        if f["zhHK"]:
            all_zh_texts_for_s2t.append(f["zhHK"])
        if zh_m:
            all_zh_texts_for_s2t.append(zh_m)
        if fosz_p and fosz_p["distribution"]:
            all_zh_texts_for_s2t.append(fosz_p["distribution"])

        org_en = split_organs_en(en_m)
        org_zh = split_organs_zh(zh_m)
        fam_organs_cache[fid] = (org_en, org_zh)
        fam_sex_map[fid] = extract_plant_sex(en_m, zh_m)
        le_f = org_en.get("leaf", "")
        lz_f = org_zh.get("leaf", "")
        has_simple_f = bool(re.search(r"\bsimple\b", le_f, re.I) or re.search(r"单叶|單葉", lz_f))
        has_comp_f = bool(re.search(r"\b(?:compound|pinnate|bipinnate|trifoliolate|leaflets?)\b", le_f, re.I) or re.search(r"[复複][叶葉]|羽[状狀]|小[叶葉]", lz_f))
        fam_simple_confirmed[fid] = has_simple_f and not has_comp_f
        fkey_clean = fid[2:] if fid.startswith("F_") else fid
        f_is_fern = (f.get("zhSrc") == "kfbg") or (f.get("plantType") == "蕨類植物")
        t_ids, t_snips, ind_orgs = extract_traits_for_taxon(org_en, org_zh, en_m, zh_m, is_fern=f_is_fern, family_key=fkey_clean)

        if f["isHK"]:
            for tid in t_ids:
                trait_direct_fam_hk[tid].add(fid)

        key_en = parse_fohk_key(f["fohkKeyRows"], "genus", gid_to_gen_id)
        if f.get("zhSrc") == "kfbg" and f.get("kfbgKeyLeads"):
            key_zh = []
            for kl in f["kfbgKeyLeads"]:
                tgt_id = gen_key_to_id.get(norm_genus_key(kl["targetSci"]), "") if kl["targetSci"] else ""
                key_zh.append({
                    "step": kl["step"],
                    "text": kl["text"],
                    "to": kl["to"],
                    "next": kl["next"],
                    "targetId": tgt_id,
                    "targetRank": "genus" if tgt_id else "",
                })
        else:
            key_zh = parse_fosz_key(f["foszKeyRows"], "genus", gen_key_to_id)
        for kr in key_zh:
            if kr["text"]:
                all_zh_texts_for_s2t.append(kr["text"])
            if kr["to"]:
                all_zh_texts_for_s2t.append(kr["to"])

        has_en = bool(en_m)
        has_zh = bool(zh_m)
        if f.get("zhSrc") == "kfbg" and has_zh and not has_en:
            src = "kfbg"
        else:
            src = "both" if (has_en and has_zh) else ("hk" if has_en else ("sz" if has_zh else ("hk" if f["isHK"] else "sz")))
        f["src"] = src
        f["traits"] = t_ids

        families_detail_out[fid] = {
            "id": fid,
            "isHK": f["isHK"],
            "fohkId": f["fohkId"],
            "sci": f["sci"],
            "zhHK": f["zhHK"],
            "zhSZ": f["zhSZ"],
            "src": src,
            "zhSrc": f.get("zhSrc", "fosz" if has_zh else ""),
            "fohk": {
                "organs": {k: v for k, v in org_en.items() if v},
                "dist": fohk_p["distribution"] if fohk_p else "",
            } if fohk_p and (en_m or fohk_p["distribution"]) else None,
            "fosz": {
                "organs": {k: v for k, v in org_zh.items() if v},
                "dist": fosz_p["distribution"] if fosz_p else "",
            } if fosz_p and (zh_m or fosz_p["distribution"]) else None,
            "keyEn": key_en,
            "keyZh": key_zh,
            "traits": t_ids,
            "traitSnippets": t_snips,
            "indOrgans": ind_orgs,
            "genera": sorted(set(f["genera"]), key=lambda x: genera[x]["sci"].lower()),
        }

    genera_detail_out: dict[str, dict] = {}
    gen_sex_map: dict[str, list[str]] = {}
    gen_simple_confirmed: dict[str, bool] = {}
    gen_organs_cache: dict[str, tuple[dict, dict]] = {}
    for gid, g in genera.items():
        fohk_p = parse_fohk_html(g["fohkRaw"], rank="genus") if g["fohkRaw"] else None
        if g.get("zhSrc") == "kfbg" and g.get("kfbgDesc"):
            fosz_p = {"morphology": g["kfbgDesc"], "distribution": ""}
        else:
            fosz_p = parse_fosz_html(g["foszRaw"], rank="genus") if g["foszRaw"] else None
        en_m = fohk_p["morphology"] if fohk_p else ""
        zh_m = fosz_p["morphology"] if fosz_p else ""
        if g["zhSZ"]:
            all_zh_texts_for_s2t.append(g["zhSZ"])
        if g["zhHK"]:
            all_zh_texts_for_s2t.append(g["zhHK"])
        if zh_m:
            all_zh_texts_for_s2t.append(zh_m)
        if fosz_p and fosz_p["distribution"]:
            all_zh_texts_for_s2t.append(fosz_p["distribution"])

        org_en = split_organs_en(en_m)
        org_zh = split_organs_zh(zh_m)
        gen_organs_cache[gid] = (org_en, org_zh)
        gen_sex_map[gid] = extract_plant_sex(en_m, zh_m)
        le_g = org_en.get("leaf", "")
        lz_g = org_zh.get("leaf", "")
        has_simple_g = bool(re.search(r"\bsimple\b", le_g, re.I) or re.search(r"单叶|單葉", lz_g))
        has_comp_g = bool(re.search(r"\b(?:compound|pinnate|bipinnate|trifoliolate|leaflets?)\b", le_g, re.I) or re.search(r"[复複][叶葉]|羽[状狀]|小[叶葉]", lz_g))
        gen_simple_confirmed[gid] = has_simple_g and not has_comp_g
        gf_id = g["familyId"]
        gf_key = gf_id[2:] if gf_id.startswith("F_") else gf_id
        g_is_fern = (g.get("zhSrc") == "kfbg") or (families.get(gf_id, {}).get("zhSrc") == "kfbg")
        t_ids, t_snips, ind_orgs = extract_traits_for_taxon(org_en, org_zh, en_m, zh_m, is_fern=g_is_fern, family_key=gf_key)

        if g["isHK"]:
            for tid in t_ids:
                trait_direct_gen_hk[tid].add(gid)

        key_en = parse_fohk_key(g["fohkKeyRows"], "species", sid_to_sp_id)
        if g.get("zhSrc") == "kfbg" and g.get("kfbgKeyLeads"):
            key_zh = []
            for kl in g["kfbgKeyLeads"]:
                tgt_id = ""
                if kl["targetSci"]:
                    fk, bk = extract_taxon_keys(kl["targetSci"])
                    tgt_id = fosz_sp_link_map.get(fk, "") or fosz_sp_link_map.get(bk, "")
                key_zh.append({
                    "step": kl["step"],
                    "text": kl["text"],
                    "to": kl["to"],
                    "next": kl["next"],
                    "targetId": tgt_id,
                    "targetRank": "species" if tgt_id else "",
                })
        else:
            key_zh = parse_fosz_key(g["foszKeyRows"], "species", fosz_sp_link_map)
        for kr in key_zh:
            if kr["text"]:
                all_zh_texts_for_s2t.append(kr["text"])
            if kr["to"]:
                all_zh_texts_for_s2t.append(kr["to"])

        has_en = bool(en_m)
        has_zh = bool(zh_m)
        if g.get("zhSrc") == "kfbg" and has_zh and not has_en:
            src = "kfbg"
        else:
            src = "both" if (has_en and has_zh) else ("hk" if has_en else ("sz" if has_zh else ("hk" if g["isHK"] else "sz")))
        g["src"] = src
        g["traits"] = t_ids

        g_fohk_fam = families[g["familyId"]]["sci"] if g["familyId"] in families else ""
        g_apg_sci, g_apg_zh, g_apg_sys = resolve_modern_family(g_fohk_fam, g["sci"]) if g_fohk_fam else ("", "", "APG IV")
        g_apg_changed = bool(g_fohk_fam and g_apg_sci and g_apg_sci.lower() != g_fohk_fam.lower())
        g["apgFam"] = g_apg_sci
        g["apgFamZh"] = g_apg_zh
        g["apgSys"] = g_apg_sys
        g["apgChanged"] = g_apg_changed

        genera_detail_out[gid] = {
            "id": gid,
            "isHK": g["isHK"],
            "fohkId": g["fohkId"],
            "familyId": g["familyId"],
            "sci": g["sci"],
            "zhHK": g["zhHK"],
            "zhSZ": g["zhSZ"],
            "src": src,
            "zhSrc": g.get("zhSrc", "fosz" if has_zh else ""),
            "apgFam": g_apg_sci,
            "apgFamZh": g_apg_zh,
            "apgSys": g_apg_sys,
            "apgChanged": g_apg_changed,
            "fohk": {
                "organs": {k: v for k, v in org_en.items() if v},
                "dist": fohk_p["distribution"] if fohk_p else "",
            } if fohk_p and (en_m or fohk_p["distribution"]) else None,
            "fosz": {
                "organs": {k: v for k, v in org_zh.items() if v},
                "dist": fosz_p["distribution"] if fosz_p else "",
            } if fosz_p and (zh_m or fosz_p["distribution"]) else None,
            "keyEn": key_en,
            "keyZh": key_zh,
            "traits": t_ids,
            "traitSnippets": t_snips,
            "indOrgans": ind_orgs,
            "species": sorted(set(g["species"]), key=lambda x: sp_by_id[x]["sci"].lower()),
        }

    # Process Species & distribute into 8 alphabet/hash chunks
    species_chunks: list[dict[str, dict]] = [{} for _ in range(NUM_SPECIES_CHUNKS)]
    species_index_out: list[dict] = []
    hk_qids_by_fam: dict[str, list[dict]] = defaultdict(list)
    hk_qids_by_gen: dict[str, list[dict]] = defaultdict(list)
    hk_pt_by_fam: dict[str, Counter] = defaultdict(Counter)

    def pick_chunk(sci: str) -> int:
        c = (sci[:1] or "a").upper()
        if c <= "B":
            return 0
        if c <= "D":
            return 1
        if c <= "G":
            return 2
        if c <= "L":
            return 3
        if c <= "O":
            return 4
        if c <= "R":
            return 5
        if c <= "T":
            return 6
        return 7

    # Sort species alphabetically for clean UI browsing
    species_list.sort(key=lambda x: (0 if x["isHK"] else 1, x["sci"].lower()))

    for s in species_list:
        fohk_p = s["fohk"]
        fosz_p = s["fosz"]
        en_m = fohk_p["morphology"] if fohk_p else ""
        zh_m = fosz_p["morphology"] if fosz_p else ""
        if s["zhSZ"]:
            all_zh_texts_for_s2t.append(s["zhSZ"])
        if s["zhHK"]:
            all_zh_texts_for_s2t.append(s["zhHK"])
        if s["illusDesc"]:
            all_zh_texts_for_s2t.append(s["illusDesc"])
        if fosz_p:
            for field in ("morphology", "locality", "distribution", "ecology", "uses", "notes"):
                if fosz_p.get(field):
                    all_zh_texts_for_s2t.append(fosz_p[field])

        org_en = split_organs_en(en_m)
        org_zh = split_organs_zh(zh_m)
        sf_id = s["familyId"]
        sg_id = s["genusId"]
        sf_key = sf_id[2:] if sf_id.startswith("F_") else sf_id
        sg_key = sg_id[2:] if sg_id.startswith("G_") else sg_id
        sp_eco_en = ((fohk_p["ecology"] if fohk_p else "") + " " + (fohk_p["locality"] if fohk_p else "")).strip()
        sp_eco_zh = ((fosz_p["ecology"] if fosz_p else "") + " " + (fosz_p["locality"] if fosz_p else "")).strip()
        t_ids, t_snips, ind_orgs = extract_traits_for_taxon(
            org_en, org_zh, en_m, zh_m, is_fern=s["isFern"], family_key=sf_key, eco_en=sp_eco_en, eco_zh=sp_eco_zh
        )

        # Strict evidence-only: inherit sex ONLY from genus if unambiguous (1 value); never broadly from family!
        inherited_sex = gen_sex_map.get(sg_id) or []
        parent_simple = bool(gen_simple_confirmed.get(sg_id) or fam_simple_confirmed.get(sf_id))
        quick_id = extract_species_quick_id(
            org_en,
            org_zh,
            (fohk_p["ecology"] if fohk_p else "") + " " + (fohk_p["locality"] if fohk_p else ""),
            (fosz_p["locality"] if fosz_p else "") + " " + (fosz_p["ecology"] if fosz_p else ""),
            is_fern=s["isFern"],
            inherited_sex=inherited_sex,
            genus_key=sg_key,
            family_key=sf_key,
            parent_simple_confirmed=parent_simple,
        )

        # Resolve verified APG IV / PPG I modern family & verified CUHK Herbarium URL
        sp_fohk_fam = families[sf_id]["sci"] if sf_id in families else ""
        sp_gen_sci = genera[sg_id]["sci"] if sg_id in genera else sg_key.capitalize()
        sp_apg_sci, sp_apg_zh, sp_apg_sys = resolve_modern_family(sp_fohk_fam, sp_gen_sci) if sp_fohk_fam else ("", "", "APG IV")
        sp_apg_changed = bool(sp_fohk_fam and sp_apg_sci and sp_apg_sci.lower() != sp_fohk_fam.lower())

        sp_slug = re.sub(r"[^a-z0-9]+", "-", (s["sciShort"] or "").lower()).strip("-")
        cuhk_hit = CUHK_VERIFIED_URLS.get(sp_slug)
        cuhk_kind, cuhk_url = cuhk_hit if cuhk_hit else ("", "")

        has_en = bool(en_m)
        has_zh = bool(zh_m)
        if s.get("zhSrc") == "kfbg" and has_zh and not has_en:
            src = "kfbg"
        else:
            src = "both" if (has_en and has_zh) else ("hk" if has_en else ("sz" if has_zh else ("hk" if s["isHK"] else "sz")))
        chunk_idx = pick_chunk(s["sci"])

        if s["isHK"]:
            if s["familyId"]:
                hk_qids_by_fam[s["familyId"]].append(quick_id)
                if s["plantType"]:
                    hk_pt_by_fam[s["familyId"]][s["plantType"]] += 1
            if s["genusId"]:
                hk_qids_by_gen[s["genusId"]].append(quick_id)
            for tid in t_ids:
                trait_sp_hk[tid].append(s["id"])
                if s["familyId"]:
                    trait_fam_sp_hk[tid][s["familyId"]].append(s["id"])
                if s["genusId"]:
                    trait_gen_sp_hk[tid][s["genusId"]].append(s["id"])

        # Compact index entry (for instant offline search & multi-trait filtering!)
        # Store short evidence snippets only in chunks; keep index super light!
        species_index_out.append({
            "id": s["id"],
            "hk": 1 if s["isHK"] else 0,
            "c": chunk_idx,
            "fid": s["familyId"],
            "gid": s["genusId"],
            "sci": s["sci"],
            "sShort": s["sciShort"],
            "zhHK": s["zhHK"],
            "zhSZ": s["zhSZ"],
            "en": s["en"],
            "src": src,
            "nat": s["native"],
            "pt": s["plantType"],
            "fern": 1 if s["isFern"] else 0,
            "c96": 1 if s["cap96"] else 0,
            "c586": 1 if s["cap586"] else 0,
            "fl": s["flMonths"],
            "fr": s["frMonths"],
            "img": 1 if s["illus"] else 0,
            "apg": sp_apg_sci,
            "apgZh": sp_apg_zh,
            "apgDiff": 1 if sp_apg_changed else 0,
            "syns": s["synonyms"][:6],
            "tr": t_ids,
            "io": ind_orgs,  # compact organ map for ind_* traits
        })

        # Full species detail record in chunk
        species_chunks[chunk_idx][s["id"]] = {
            "id": s["id"],
            "isHK": s["isHK"],
            "fohkId": s["fohkId"],
            "familyId": s["familyId"],
            "genusId": s["genusId"],
            "apgFam": sp_apg_sci,
            "apgFamZh": sp_apg_zh,
            "apgSys": sp_apg_sys,
            "apgChanged": sp_apg_changed,
            "cuhkKind": cuhk_kind,
            "cuhkUrl": cuhk_url,
            "sci": s["sci"],
            "sciShort": s["sciShort"],
            "zhHK": s["zhHK"],
            "zhSZ": s["zhSZ"],
            "en": s["en"],
            "src": src,
            "zhSrc": s.get("zhSrc", "fosz" if has_zh else ""),
            "native": s["native"],
            "plantType": s["plantType"],
            "isFern": s["isFern"],
            "cap96": s["cap96"],
            "cap586": s["cap586"],
            "rpphk": s["rpphk"],
            "flText": s["flText"],
            "frText": s["frText"],
            "flMonths": s["flMonths"],
            "frMonths": s["frMonths"],
            "illus": s["illus"],
            "illusDesc": s["illusDesc"],
            "synonyms": s["synonyms"],
            "fohk": {
                "nom": fohk_p["nomenclature"],
                "organs": {k: v for k, v in org_en.items() if v},
                "loc": fohk_p["locality"],
                "dist": fohk_p["distribution"],
                "eco": fohk_p["ecology"],
                "uses": fohk_p["uses"],
                "notes": fohk_p["notes"],
            } if fohk_p and (en_m or fohk_p["nomenclature"] or fohk_p["locality"]) else None,
            "fosz": {
                "nom": fosz_p["nomenclature"],
                "organs": {k: v for k, v in org_zh.items() if v},
                "loc": fosz_p["locality"],
                "dist": fosz_p["distribution"],
                "eco": fosz_p["ecology"],
                "uses": fosz_p["uses"],
                "notes": fosz_p["notes"],
            } if fosz_p and (zh_m or fosz_p["locality"]) else None,
            "traits": t_ids,
            "traitSnippets": t_snips,
            "indOrgans": ind_orgs,
            "quickId": quick_id,
        }

    # Include KFBG top-level fern family key texts in S2T dictionary too!
    if kfbg_data and kfbg_data.get("topFernKey"):
        for cp in kfbg_data["topFernKey"]["couplets"]:
            if cp.get("zh"):
                all_zh_texts_for_s2t.append(cp["zh"])
            if cp.get("toZh"):
                all_zh_texts_for_s2t.append(cp["toZh"])

    # -----------------------------------------------------------------------
    # 6. Build S2T Dictionary & Curated Trait Metadata (with HK Examples!)
    # -----------------------------------------------------------------------
    print("[5/7] Building offline S2T dictionary & curated HK glossary examples...")
    s2t_data = build_s2t_json(all_zh_texts_for_s2t)

    # Convert KFBG-only Simplified Chinese taxon titles (`zhHK`) to Traditional Chinese cleanly
    for fid_k, f_obj in families.items():
        if f_obj.get("zhSrc") == "kfbg" and f_obj["zhHK"]:
            f_obj["zhHK"] = apply_s2t(f_obj["zhHK"], s2t_data)
            families_detail_out[fid_k]["zhHK"] = f_obj["zhHK"]
    for gid_k, g_obj in genera.items():
        if g_obj.get("zhSrc") == "kfbg" and g_obj["zhHK"]:
            g_obj["zhHK"] = apply_s2t(g_obj["zhHK"], s2t_data)
            genera_detail_out[gid_k]["zhHK"] = g_obj["zhHK"]
    for sp_idx_item in species_index_out:
        if sp_idx_item["src"] == "kfbg" and sp_idx_item["zhHK"]:
            sp_idx_item["zhHK"] = apply_s2t(sp_idx_item["zhHK"], s2t_data)
            ch_obj = species_chunks[sp_idx_item["c"]].get(sp_idx_item["id"])
            if ch_obj:
                ch_obj["zhHK"] = sp_idx_item["zhHK"]

    # Helper to pick the 4 best HK example species for a trait (prefer bilingual + native + illus + both snippets)
    sp_chunk_lookup = {}
    for ci, ch in enumerate(species_chunks):
        for sid, sdet in ch.items():
            sp_chunk_lookup[sid] = sdet

    def pick_best_examples(sp_ids: list[str], tid: str, limit: int = 4) -> list[dict]:
        scored = []
        for sid in sp_ids:
            sd = sp_chunk_lookup.get(sid)
            if not sd or not sd["isHK"]:
                continue
            snip = sd["traitSnippets"].get(tid, {})
            score = 0
            if sd["src"] == "both":
                score += 10
            if sd["native"] == "原生":
                score += 6
            if sd["illus"]:
                score += 4
            if snip.get("en") and snip.get("zh"):
                score += 8
            elif snip.get("en") or snip.get("zh"):
                score += 3
            if sd["zhHK"]:
                score += 2
            scored.append((score, sd["sci"], sd, snip))
        scored.sort(key=lambda x: (-x[0], x[1]))
        # Prefer diverse genera among examples
        out = []
        used_genera = set()
        for _, _, sd, snip in scored:
            if len(out) >= limit:
                break
            if sd["genusId"] in used_genera and len(scored) > limit * 2:
                continue
            used_genera.add(sd["genusId"])
            out.append({
                "id": sd["id"],
                "sci": sd["sciShort"] or sd["sci"],
                "zh": sd["zhHK"] or apply_s2t(sd["zhSZ"], s2t_data),
                "famId": sd["familyId"],
                "enSnip": snip.get("en", ""),
                "zhSnip": apply_s2t(snip.get("zh", ""), s2t_data),
                "organs": sd["indOrgans"].get(tid, []) if tid.startswith("ind_") else [],
            })
        return out

    traits_out = []
    for t in TRAITS:
        tid = t["id"]
        direct_fams = sorted(trait_direct_fam_hk.get(tid, set()))
        direct_gens = sorted(trait_direct_gen_hk.get(tid, set()))
        hk_sps = trait_sp_hk.get(tid, [])
        traits_out.append({
            "id": tid,
            "organ": t["organ"],
            "group": t["group"],
            "indKey": t.get("ind_key", ""),
            "zh": t["zh"],
            "zhAlt": t.get("zh_alt", ""),
            "en": t["en"],
            "enVar": t.get("en_variants", ""),
            "defZh": t["def_zh"],
            "tip": t["tip"],
            "svg": t["svg"],
            "hkSpeciesCount": len(hk_sps),
            "hkFamilyCount": len(set(direct_fams) | set(trait_fam_sp_hk.get(tid, {}).keys())),
            "hkGenusCount": len(set(direct_gens) | set(trait_gen_sp_hk.get(tid, {}).keys())),
            "directFamilies": direct_fams,
            "directGenera": direct_gens,
            "examples": pick_best_examples(hk_sps, tid, limit=4),
            "zhRe": t.get("zh_re", ""),
            "enRe": t.get("en_re", ""),
        })

    indumentum_out = []
    for ind in INDUMENTUM_TYPES:
        tid = f"ind_{ind['key']}"
        direct_fams = sorted(trait_direct_fam_hk.get(tid, set()))
        direct_gens = sorted(trait_direct_gen_hk.get(tid, set()))
        hk_sps = trait_sp_hk.get(tid, [])
        indumentum_out.append({
            "id": tid,
            "key": ind["key"],
            "organ": "indumentum",
            "group": "indumentum_all",
            "zh": ind["zh"],
            "zhAlt": ind.get("zh_alt", ""),
            "en": ind["en"],
            "enVar": ind.get("en_variants", ""),
            "defZh": ind["def_zh"],
            "tip": ind["tip"],
            "svg": ind["svg"],
            "hkSpeciesCount": len(hk_sps),
            "hkFamilyCount": len(set(direct_fams) | set(trait_fam_sp_hk.get(tid, {}).keys())),
            "hkGenusCount": len(set(direct_gens) | set(trait_gen_sp_hk.get(tid, {}).keys())),
            "directFamilies": direct_fams,
            "directGenera": direct_gens,
            "examples": pick_best_examples(hk_sps, tid, limit=5),
            "zhRe": ind["zh_re"],
            "enRe": ind["en_re"],
        })

    # Compact Family & Genus index arrays + Family/Genus Field Guides (merged with Reference/科屬口訣.txt!)
    ref_mnemonics = parse_mnemonics_file(REF_DIR / "科屬口訣.txt")
    family_guides_out = {"families": {}, "genera": {}}
    apg4_rows_out = []
    families_index_out = []
    for fid, f in sorted(families.items(), key=lambda x: (0 if x[1]["isHK"] else 1, x[1]["sci"].lower())):
        curated = FAMILY_GUIDES.get(fid)
        mnem = ref_mnemonics.get(fid, {})
        o_en, o_zh = fam_organs_cache.get(fid, ({}, {}))
        prof = aggregate_taxon_profile(hk_qids_by_fam.get(fid, []), o_en, o_zh)

        # Build verified APG IV / PPG I breakdown across all HK genera in this FOHK family
        hk_child_gens = [genera[gid] for gid in sorted(set(f["genera"])) if gid in genera and genera[gid]["isHK"]]
        apg_groups: dict[str, dict] = {}
        for cg in hk_child_gens:
            m_sci = cg.get("apgFam") or resolve_modern_family(f["sci"], cg["sci"])[0]
            m_zh = cg.get("apgFamZh") or MODERN_FAMILY_ZH.get(m_sci, "")
            if m_sci not in apg_groups:
                apg_groups[m_sci] = {"apgSci": m_sci, "apgZh": m_zh, "genera": [], "speciesCount": 0}
            apg_groups[m_sci]["genera"].append(cg["sci"])
            apg_groups[m_sci]["speciesCount"] += cg.get("hkSpeciesCount", 0)
        if not apg_groups and f["isHK"]:
            m_sci, m_zh, _ = resolve_modern_family(f["sci"])
            apg_groups[m_sci] = {"apgSci": m_sci, "apgZh": m_zh, "genera": [], "speciesCount": f["hkSpeciesCount"]}

        targets_sorted = sorted(
            apg_groups.values(),
            key=lambda x: (-x["speciesCount"], 0 if x["apgSci"].lower() == f["sci"].lower() else 1, x["apgSci"]),
        )
        apg_sys = FOHK_FAMILY_SYSTEM.get(f["sci"], "APG IV")
        if len(targets_sorted) > 1:
            apg_status = "split"
        elif targets_sorted and targets_sorted[0]["apgSci"].lower() != f["sci"].lower():
            apg_status = "merged"
        else:
            apg_status = "same"

        if f["isHK"]:
            families_detail_out[fid]["apgSys"] = apg_sys
            families_detail_out[fid]["apgStatus"] = apg_status
            families_detail_out[fid]["apgTargets"] = targets_sorted
            apg4_rows_out.append({
                "fid": fid,
                "fohkSci": f["sci"],
                "fohkZh": f["zhHK"] or apply_s2t(f["zhSZ"], s2t_data),
                "system": apg_sys,
                "status": apg_status,
                "hkSpecies": f["hkSpeciesCount"],
                "hkGenera": len(hk_child_gens),
                "targets": targets_sorted,
            })

        has_mnem = bool(mnem.get("classicVerse") or mnem.get("poem"))
        is_core = bool((curated and curated.get("core")) or has_mnem)
        preview_tag = mnem.get("classicVerse") or (curated["tagZh"] if curated else "")

        if f["isHK"] or curated or has_mnem:
            family_guides_out["families"][fid] = {
                "core": is_core,
                "classicVerse": mnem.get("classicVerse", ""),
                "classicSource": mnem.get("classicSource", ""),
                "poemTitle": mnem.get("poemTitle", ""),
                "poem": mnem.get("poem", []),
                "poemSource": mnem.get("poemSource", ""),
                "extraPoemTitle": mnem.get("extraPoemTitle", ""),
                "extraPoem": mnem.get("extraPoem", []),
                "tagZh": curated["tagZh"] if curated else "",
                "tagEn": curated["tagEn"] if curated else "",
                "keys": [{"title": k[0], "desc": k[1]} for k in curated["keys"]] if curated else [],
                "lookalikes": curated.get("lookalikes", "") if curated else "",
                "profile": prof,
            }
        families_index_out.append({
            "id": fid,
            "hk": 1 if f["isHK"] else 0,
            "sci": f["sci"],
            "zhHK": f["zhHK"],
            "zhSZ": f["zhSZ"],
            "src": f["src"],
            "gCnt": len(hk_child_gens),
            "sCnt": f["hkSpeciesCount"],
            "sAll": f["speciesCount"],
            "tr": f["traits"],
            "hasKey": 1 if (families_detail_out[fid]["keyEn"] or families_detail_out[fid]["keyZh"]) else 0,
            "core": 1 if is_core else 0,
            "hasPoem": 1 if mnem.get("poem") else 0,
            "tagZh": preview_tag,
            "apgList": [t["apgSci"] for t in targets_sorted],
            "apgZhList": [t["apgZh"] for t in targets_sorted if t["apgZh"]],
            "apgStatus": apg_status,
        })

    genera_index_out = []
    for gid, g in sorted(genera.items(), key=lambda x: (0 if x[1]["isHK"] else 1, x[1]["sci"].lower())):
        curated = GENUS_GUIDES.get(gid)
        o_en, o_zh = gen_organs_cache.get(gid, ({}, {}))
        prof = aggregate_taxon_profile(hk_qids_by_gen.get(gid, []), o_en, o_zh)
        if g["isHK"] or curated:
            family_guides_out["genera"][gid] = {
                "core": bool(curated and curated.get("core")),
                "tagZh": curated["tagZh"] if curated else "",
                "tagEn": curated["tagEn"] if curated else "",
                "keys": [{"title": k[0], "desc": k[1]} for k in curated["keys"]] if curated else [],
                "lookalikes": curated.get("lookalikes", "") if curated else "",
                "profile": prof,
            }
        genera_index_out.append({
            "id": gid,
            "hk": 1 if g["isHK"] else 0,
            "fid": g["familyId"],
            "sci": g["sci"],
            "zhHK": g["zhHK"],
            "zhSZ": g["zhSZ"],
            "src": g["src"],
            "sCnt": g["hkSpeciesCount"],
            "sAll": len(set(g["species"])),
            "tr": g["traits"],
            "hasKey": 1 if (genera_detail_out[gid]["keyEn"] or genera_detail_out[gid]["keyZh"]) else 0,
            "core": 1 if (curated and curated.get("core")) else 0,
            "apg": g.get("apgFam", ""),
            "apgZh": g.get("apgFamZh", ""),
            "apgDiff": 1 if g.get("apgChanged") else 0,
        })

    # Build top_keys.json and auto-cover 100% of all HK families!
    hk_fam_ids = {fid for fid, f in families.items() if f["isHK"]}
    top_keys_out = json.loads(json.dumps(TOP_KEY_SECTIONS, ensure_ascii=False))
    if kfbg_data and kfbg_data.get("topFernKey"):
        kfbg_top = json.loads(json.dumps(kfbg_data["topFernKey"], ensure_ascii=False))
        # Apply S2T to topFernKey couplets so Hong Kong Traditional Chinese displays natively
        for cp in kfbg_top["couplets"]:
            if cp.get("zh"):
                cp["zh"] = apply_s2t(cp["zh"], s2t_data)
            if cp.get("toZh"):
                cp["toZh"] = apply_s2t(cp["toZh"], s2t_data)
        top_keys_out["ferns"] = kfbg_top
    covered_fams: set[str] = set()
    for sec in top_keys_out.values():
        for cp in sec["couplets"]:
            if cp.get("targetFamily"):
                if cp["targetFamily"] in hk_fam_ids:
                    covered_fams.add(cp["targetFamily"])
                else:
                    cp.pop("targetFamily", None)
            if cp.get("familyChoices"):
                valid = [fid for fid in cp["familyChoices"] if fid in hk_fam_ids]
                cp["familyChoices"] = valid
                covered_fams.update(valid)

    # Append any remaining minor HK families cleanly into their Major Plant Group so 100% of 263 HK families are reachable
    uncovered = sorted(hk_fam_ids - covered_fams)
    uncovered_by_sec: dict[str, list[str]] = defaultdict(list)
    for fid in uncovered:
        pt = hk_pt_by_fam[fid].most_common(1)[0][0] if hk_pt_by_fam[fid] else "被子植物（雙子葉植物）"
        if "蕨類" in pt:
            uncovered_by_sec["ferns"].append(fid)
        elif "裸子" in pt:
            uncovered_by_sec["gymno"].append(fid)
        elif "單子葉" in pt:
            uncovered_by_sec["monocots"].append(fid)
        else:
            uncovered_by_sec["dicots"].append(fid)

    for sec_id, fids in uncovered_by_sec.items():
        if not fids or sec_id not in top_keys_out:
            continue
        fids.sort(key=lambda x: (-families[x]["hkSpeciesCount"], families[x]["sci"].lower()))
        top_keys_out[sec_id]["otherFamilies"] = fids

    # -----------------------------------------------------------------------
    # 7. Split Public Data vs Encrypted Reference Vaults & Write Output Files
    # -----------------------------------------------------------------------
    print("[6/7] Splitting public FOHK x FOSZ bundles & encrypting private reference vaults ...")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

    # Remove any legacy plaintext reference dictionaries from app/data/
    for legacy_plain in ("botanical_dict.json", "latin_dict.json"):
        lp = OUT_DIR / legacy_plain
        if lp.exists():
            lp.unlink()

    # Load local secret passphrase (gitignored Reference/.vault_key.txt) & build salt
    vault_pw = load_vault_passphrase()
    vault_salt = load_or_create_vault_salt()
    vault_enc_key, vault_mac_key = derive_keys(vault_pw, vault_salt)

    # Build verified English->Chinese lookup from curated traits & indumentum
    trait_en_to_zh: dict[str, str] = {}
    for item in list(INDUMENTUM_TYPES) + list(TRAITS):
        zh_lbl = item.get("zh", "")
        if not zh_lbl:
            continue
        raw_ens = [item.get("en", ""), item.get("en_variants", "")]
        for raw_e in raw_ens:
            for seg in re.split(r"[/,;()]+", raw_e or ""):
                w = seg.strip().lower()
                if 3 <= len(w) <= 32 and re.match(r"^[a-z][a-z\-\s]*$", w):
                    if w not in trait_en_to_zh:
                        trait_en_to_zh[w] = zh_lbl
    botanical_dict = build_botanical_dictionary(REF_DIR, trait_en_to_zh)
    latin_dict = build_latin_dictionary(out_path=None)

    # --- Extract KFBG 2003 Fern Overlay + Fern-Specific Traits into vault_kfbg ---
    fern_trait_ids = {t["id"] for t in traits_out if t["organ"] == "fern"}
    kfbg_only_fam_ids = {
        fid for fid, f in families.items()
        if f.get("zhSrc") == "kfbg" and not f.get("fohkId") and not f.get("foszRaw")
    }
    kfbg_only_gen_ids = {
        gid for gid, g in genera.items()
        if g.get("zhSrc") == "kfbg" and not g.get("fohkId") and not g.get("foszRaw")
    }
    kfbg_only_sp_ids = {s["id"] for s in species_list if s["id"].startswith("S_KFBG_")}

    vault_kfbg_families_idx = [dict(f) for f in families_index_out if families_detail_out.get(f["id"], {}).get("zhSrc") == "kfbg"]
    vault_kfbg_families_det = {fid: dict(fd) for fid, fd in families_detail_out.items() if fd.get("zhSrc") == "kfbg"}

    vault_kfbg_genera_idx = [dict(g) for g in genera_index_out if genera_detail_out.get(g["id"], {}).get("zhSrc") == "kfbg"]
    vault_kfbg_genera_det = {gid: dict(gd) for gid, gd in genera_detail_out.items() if gd.get("zhSrc") == "kfbg"}

    vault_kfbg_species_idx = []
    vault_kfbg_species_det: dict[str, dict] = {}
    vault_extra_fern_traits: dict[str, list[str]] = {}
    vault_fern_meta_by_id: dict[str, dict] = {}
    for s_idx in species_index_out:
        sid = s_idx["id"]
        s_det = species_chunks[s_idx["c"]].get(sid)
        s_raw = sp_by_id.get(sid, {})
        # Collect encrypted fern metadata (zhTW, twSci, kfbgNo, inKfbgExcel) for ALL HK ferns (never leaked to public!)
        f_meta = {}
        if s_raw.get("zhTW"):
            f_meta["zhTW"] = s_raw["zhTW"]
            if s_raw.get("twSci"):
                f_meta["twSci"] = s_raw["twSci"]
        if s_raw.get("kfbgNo"):
            f_meta["kfbgNo"] = s_raw["kfbgNo"]
            f_meta["inKfbgExcel"] = True
        if f_meta:
            vault_fern_meta_by_id[sid] = f_meta

        if s_det and s_det.get("zhSrc") == "kfbg":
            si_copy = dict(s_idx)
            sd_copy = dict(s_det)
            if f_meta:
                si_copy.update(f_meta)
                sd_copy.update(f_meta)
            vault_kfbg_species_idx.append(si_copy)
            vault_kfbg_species_det[sid] = sd_copy
        elif s_idx.get("fern"):
            f_trs = [tid for tid in (s_idx.get("tr") or []) if tid in fern_trait_ids]
            if f_trs:
                vault_extra_fern_traits[sid] = f_trs

    vault_kfbg_family_guides = {
        "families": {fid: family_guides_out["families"][fid] for fid in kfbg_only_fam_ids if fid in family_guides_out["families"]},
        "genera": {gid: family_guides_out["genera"][gid] for gid in kfbg_only_gen_ids if gid in family_guides_out["genera"]},
    }
    vault_kfbg_apg4_rows = [r for r in apg4_rows_out if r.get("fid") in kfbg_only_fam_ids]

    # --- Parse & Match 《香港觀賞樹木彙編》 Vol 1-3 into encrypted vault_hktrees.enc ---
    hk_trees_raw = parse_hk_trees(REF_DIR)
    hktree_fam_guides: dict[str, dict] = {}
    for fk_low, f_rec in hk_trees_raw["families"].items():
        fk_norm = norm_family_key(f_rec.get("sci") or fk_low)
        fid = fam_key_to_id.get(fk_norm)
        if not fid:
            # Also try matching by Chinese family name
            for fobj in families.values():
                if fobj.get("zhHK") == f_rec.get("zh") or fobj.get("zhSZ") == f_rec.get("zh"):
                    fid = fobj["id"]
                    break
        if fid:
            hktree_fam_guides[fid] = {
                "zh": f_rec["zh"],
                "sci": f_rec["sci"],
                "vol": f_rec["vol"],
                "pages": f_rec["pages"],
                "desc": f_rec["desc"],
            }

    hktree_gen_guides: dict[str, dict] = {}
    for gk_low, g_rec in hk_trees_raw["genera"].items():
        gk_norm = norm_genus_key(g_rec.get("sci") or gk_low)
        gid = gen_key_to_id.get(gk_norm)
        if not gid:
            for gobj in genera.values():
                if gobj.get("zhHK") == g_rec.get("zh") or gobj.get("zhSZ") == g_rec.get("zh"):
                    gid = gobj["id"]
                    break
        if gid:
            hktree_gen_guides[gid] = {
                "zh": g_rec["zh"],
                "sci": g_rec["sci"],
                "vol": g_rec["vol"],
                "pages": g_rec["pages"],
                "desc": g_rec["desc"],
            }

    # Build scientific-name & synonym lookup across all existing species (preferring HK species)
    sp_match_by_tree_key: dict[str, str] = {}
    sp_match_by_tree_bi: dict[str, str] = {}
    for is_hk_pass in (True, False):
        for s in species_list:
            if bool(s["isHK"]) != is_hk_pass:
                continue
            k1 = norm_hktree_sci(s["sciShort"])
            b1 = " ".join(k1.split()[:2])
            if k1 and k1 not in sp_match_by_tree_key:
                sp_match_by_tree_key[k1] = s["id"]
            if b1 and b1 not in sp_match_by_tree_bi:
                sp_match_by_tree_bi[b1] = s["id"]
            for syn in s.get("synonyms") or []:
                ks = norm_hktree_sci(syn)
                if ks and ks not in sp_match_by_tree_key:
                    sp_match_by_tree_key[ks] = s["id"]

    hktree_sp_overlay: dict[str, dict] = {}
    hktree_new_sp_index: list[dict] = []
    hktree_new_sp_detail: dict[str, dict] = {}
    hktree_new_sp_ids_seen: set[str] = set()

    for tsp in hk_trees_raw["species"]:
        tk = tsp["normKey"]
        tbi = " ".join(tk.split()[:2])
        matched_sid = sp_match_by_tree_key.get(tk) or sp_match_by_tree_bi.get(tbi)
        tree_card = {
            "zh": tsp["zh"],
            "sci": tsp["sci"],
            "famZh": tsp["famZh"],
            "famSci": tsp["famSci"],
            "vol": tsp["vol"],
            "pages": tsp["pages"],
            "habit": tsp["habit"],
            "dist": tsp["dist"],
            "native": tsp["native"],
            "locations": tsp["locations"],
            "morph": tsp["morph"],
            "desc": tsp["desc"],
        }
        if matched_sid:
            # Prefer longer/richer entry if same species appears twice
            if matched_sid not in hktree_sp_overlay or len(tree_card["desc"]) > len(hktree_sp_overlay[matched_sid]["desc"]):
                hktree_sp_overlay[matched_sid] = tree_card
        else:
            # Ornamental HK tree species not in FOHK CSV -> add into encrypted vault index!
            slug = re.sub(r"[^a-z0-9]+", "_", tk).strip("_")
            if not slug or slug in hktree_new_sp_ids_seen:
                continue
            hktree_new_sp_ids_seen.add(slug)
            sid = f"S_HKTREE_{slug}"
            # Resolve Family & Genus
            fk_norm = norm_family_key(tsp["famSci"]) if tsp["famSci"] else ""
            fid = fam_key_to_id.get(fk_norm, "")
            if not fid and tsp["famZh"]:
                for fobj in families.values():
                    if fobj.get("zhHK") == tsp["famZh"] or fobj.get("zhSZ") == tsp["famZh"]:
                        fid = fobj["id"]
                        break
            gk_norm = norm_genus_key(tsp["sci"])
            gid = gen_key_to_id.get(gk_norm, "")
            if not fid and gid and gid in genera:
                fid = genera[gid].get("familyId", "")
            sci_short = " ".join(tsp["sci"].split()[:2])
            nat_lbl = "原生" if tsp["native"] == "是" else "栽培"
            pt_lbl = "被子植物（單子葉植物）" if tsp["famSci"] in ("Arecaceae", "Asparagaceae", "Musaceae", "Strelitziaceae", "Poaceae") else (
                "裸子植物" if tsp["famSci"] in ("Cycadaceae", "Araucariaceae", "Pinaceae", "Cupressaceae", "Podocarpaceae") else "被子植物（雙子葉植物）"
            )
            hktree_new_sp_index.append({
                "id": sid,
                "hk": 1,
                "c": -1,
                "fid": fid,
                "gid": gid,
                "sci": tsp["sci"],
                "sShort": sci_short,
                "zhHK": tsp["zh"] or sci_short,
                "zhSZ": "",
                "en": "",
                "src": "hktree",
                "nat": nat_lbl,
                "pt": pt_lbl,
                "fern": 0,
                "c96": 0,
                "c586": 0,
                "fl": [],
                "fr": [],
                "img": 0,
                "apg": tsp["famSci"] or "",
                "apgZh": tsp["famZh"] or "",
                "apgDiff": 0,
                "syns": [],
                "tr": [],
                "io": {},
                "hasHkTree": 1,
            })
            hktree_new_sp_detail[sid] = {
                "id": sid,
                "isHK": True,
                "familyId": fid,
                "genusId": gid,
                "sci": tsp["sci"],
                "sciShort": sci_short,
                "zhHK": tsp["zh"] or sci_short,
                "zhSZ": "",
                "en": "",
                "src": "hktree",
                "zhSrc": "hktree",
                "plantType": pt_lbl,
                "isFern": False,
                "native": nat_lbl,
                "cap96": False,
                "cap586": False,
                "rpphk": "",
                "flText": "",
                "frText": "",
                "flMonths": [],
                "frMonths": [],
                "illus": "",
                "illusDesc": "",
                "synonyms": [],
                "fohk": None,
                "fosz": None,
                "traits": [],
                "traitSnippets": {},
                "indOrgans": {},
                "quickId": {k: [] for k in ("growthForm", "climbingMethod", "habitats", "leafArrangement", "leafType", "leafIndumentum", "leafShape", "leafMargin", "leafTexture", "plantSex", "flowerColor", "inflPosition", "inflType", "fruitType", "fruitColor", "fruitShape")},
                "hkTree": tree_card,
            }

    # Parse 《香港有趣植物 (1) & (2)》 (358 pages WinRT OCR cached) & merge into vault_hktrees.enc!
    hk_fun_sp_lookup = {
        s["id"]: {"sciShort": s["sciShort"], "zhHK": s.get("zhHK", ""), "zhSZ": s.get("zhSZ", ""), "synonyms": s.get("synonyms", [])}
        for s in species_list if s["isHK"]
    }
    hk_fun_gen_lookup = {
        gid: {"sci": g["sci"], "zhHK": g.get("zhHK", ""), "zhSZ": g.get("zhSZ", "")}
        for gid, g in genera.items() if g["isHK"]
    }
    hk_fun_fam_lookup = {
        fid: {"sci": f["sci"], "zhHK": f.get("zhHK", ""), "zhSZ": f.get("zhSZ", "")}
        for fid, f in families.items() if f["isHK"]
    }
    hk_fun_data = parse_hk_fun_plants(hk_fun_sp_lookup, hk_fun_gen_lookup, hk_fun_fam_lookup, REF_DIR, workers=4)
    hkf_st = hk_fun_data["stats"]
    print(
        f"      HK Fun Plants (Vol.1-2) matched: {hkf_st['speciesMatched']} HK sps, "
        f"{hkf_st['generaMatched']} HK gens, {hkf_st['familiesMatched']} HK fams ({hkf_st['totalStories']} stories)!"
    )

    # Shared helper to resolve any binomial / synonym / HK Chinese name against all existing species (FOHK + KFBG + HK Trees + newly added)
    all_sp_by_bi: dict[str, str] = {}
    all_sp_by_syn: dict[str, str] = {}
    all_sp_by_zh: dict[str, str] = {}
    for s in species_list:
        bi = norm_hktree_sci(s["sciShort"])
        if bi and (bi not in all_sp_by_bi or s["isHK"]):
            all_sp_by_bi[bi] = s["id"]
        for syn in s.get("synonyms") or []:
            sbi = norm_hktree_sci(syn)
            if sbi and (sbi not in all_sp_by_syn or s["isHK"]):
                all_sp_by_syn[sbi] = s["id"]
        for zf in (s.get("zhHK", ""), s.get("zhSZ", "")):
            for zp in re.split(r"[、，,;；/／\s]+", zf):
                zp = zp.strip()
                if len(zp) >= 2 and (zp not in all_sp_by_zh or s["isHK"]):
                    all_sp_by_zh[zp] = s["id"]
    for s in hktree_new_sp_index:
        bi = norm_hktree_sci(s["sShort"])
        if bi and bi not in all_sp_by_bi:
            all_sp_by_bi[bi] = s["id"]
        if s.get("zhHK") and len(s["zhHK"]) >= 2 and s["zhHK"] not in all_sp_by_zh:
            all_sp_by_zh[s["zhHK"]] = s["id"]

    _EMPTY_QID = {k: [] for k in ("growthForm", "climbingMethod", "habitats", "leafArrangement", "leafType", "leafIndumentum", "leafShape", "leafMargin", "leafTexture", "plantSex", "flowerColor", "inflPosition", "inflType", "fruitType", "fruitColor", "fruitShape")}

    def _resolve_fam_gen(sci_str: str, fam_sci: str = "", fam_zh: str = "") -> tuple[str, str]:
        fk_n = norm_family_key(fam_sci) if fam_sci else ""
        fid_r = fam_key_to_id.get(fk_n, "")
        if not fid_r and fam_zh:
            for fobj in families.values():
                if fobj.get("zhHK") == fam_zh or fobj.get("zhSZ") == fam_zh:
                    fid_r = fobj["id"]
                    break
        gk_n = norm_genus_key(sci_str)
        gid_r = gen_key_to_id.get(gk_n, "")
        if not fid_r and gid_r and gid_r in genera:
            fid_r = genera[gid_r].get("familyId", "")
        return fid_r, gid_r

    # Parse 《香港有毒植物圖鑑》 (HA TRL 2018 — 117 bilingual monographs: 115 plants + 2 HK poisonous fungi)
    hk_poison_raw = parse_hk_poison_plants(REF_DIR)
    poison_sp_overlay: dict[str, dict[str, Any]] = {}
    poison_new_sp_index: list[dict[str, Any]] = []
    poison_new_sp_detail: dict[str, dict[str, Any]] = {}
    poison_new_slugs: set[str] = set()

    for pe in hk_poison_raw["entries"]:
        bi = norm_hktree_sci(pe["sci"])
        matched_sid = all_sp_by_bi.get(bi) or all_sp_by_syn.get(bi)
        if not matched_sid and pe.get("zh") and not pe.get("isFungus"):
            matched_sid = all_sp_by_zh.get(pe["zh"])
        if matched_sid:
            poison_sp_overlay[matched_sid] = pe
        else:
            slug = re.sub(r"[^a-z0-9]+", "_", bi or pe["sci"].lower()).strip("_")
            if not slug or slug in poison_new_slugs:
                continue
            poison_new_slugs.add(slug)
            sid = f"S_POISON_{slug}"
            fid_p, gid_p = ("", "") if pe["isFungus"] else _resolve_fam_gen(pe["sci"], pe.get("famSci", ""), pe.get("famZh", ""))
            sci_short = " ".join(pe["sci"].split()[:2])
            pt_lbl = "真菌（附錄：本地毒菇）" if pe["isFungus"] else "被子植物"
            poison_new_sp_index.append({
                "id": sid,
                "hk": 1,
                "c": -1,
                "fid": fid_p,
                "gid": gid_p,
                "sci": pe["sci"],
                "sShort": sci_short,
                "zhHK": pe["zh"] or sci_short,
                "zhSZ": "",
                "en": pe.get("enCommon", ""),
                "src": "poison",
                "nat": "本地記錄" if pe["isFungus"] else "栽培／記錄",
                "pt": pt_lbl,
                "fern": 0,
                "c96": 0,
                "c586": 0,
                "fl": [],
                "fr": [],
                "img": 0,
                "apg": pe.get("famSci", ""),
                "apgZh": pe.get("famZh", ""),
                "apgDiff": 0,
                "syns": [],
                "tr": [],
                "io": {},
                "isPoison": 1,
                "isFungus": 1 if pe["isFungus"] else 0,
            })
            poison_new_sp_detail[sid] = {
                "id": sid,
                "isHK": True,
                "familyId": fid_p,
                "genusId": gid_p,
                "sci": pe["sci"],
                "sciShort": sci_short,
                "zhHK": pe["zh"] or sci_short,
                "zhSZ": "",
                "en": pe.get("enCommon", ""),
                "src": "poison",
                "zhSrc": "poison",
                "plantType": pt_lbl,
                "isFern": False,
                "native": "本地記錄" if pe["isFungus"] else "栽培／記錄",
                "cap96": False,
                "cap586": False,
                "rpphk": "",
                "flText": "",
                "frText": "",
                "flMonths": [],
                "frMonths": [],
                "illus": "",
                "illusDesc": "",
                "synonyms": [],
                "fohk": None,
                "fosz": None,
                "traits": [],
                "traitSnippets": {},
                "indOrgans": {},
                "quickId": dict(_EMPTY_QID),
                "hkPoison": pe,
            }
            if bi and bi not in all_sp_by_bi:
                all_sp_by_bi[bi] = sid
            if pe.get("zh") and pe["zh"] not in all_sp_by_zh:
                all_sp_by_zh[pe["zh"]] = sid

    hk_poison_payload = {
        "source": hk_poison_raw["source"],
        "disclaimerZh": hk_poison_raw["disclaimerZh"],
        "disclaimerEn": hk_poison_raw["disclaimerEn"],
        "stats": {
            **hk_poison_raw["stats"],
            "matched": len(poison_sp_overlay),
            "newSpecies": len(poison_new_sp_index),
        },
        "speciesOverlay": poison_sp_overlay,
        "newSpeciesIndex": poison_new_sp_index,
        "newSpeciesDetail": poison_new_sp_detail,
    }
    print(
        f"      HK Poisonous Plants (HA TRL 2018): {hk_poison_raw['stats']['total']} monographs "
        f"({len(poison_sp_overlay)} matched existing + {len(poison_new_sp_index)} new incl. {hk_poison_raw['stats']['fungi']} fungi, "
        f"{hk_poison_raw['stats']['trlCases']} TRL cases) in {hk_poison_raw['stats']['parseSeconds']}s"
    )

    # Parse 全套《香港中草藥》第 1–8 冊 (~800 bilingual HK medicinal herbs, cached WinRT OCR)
    hk_herbs_raw = parse_hk_herbs(REF_DIR, workers=4)
    herbs_sp_overlay: dict[str, list[dict[str, Any]]] = {}
    herbs_new_sp_index: list[dict[str, Any]] = []
    herbs_new_sp_detail: dict[str, dict[str, Any]] = {}
    herbs_new_by_slug: dict[str, str] = {}

    for he in hk_herbs_raw["entries"]:
        bi = norm_hktree_sci(he["sci"])
        matched_sid = all_sp_by_bi.get(bi) or all_sp_by_syn.get(bi)
        if not matched_sid and he.get("zh"):
            matched_sid = all_sp_by_zh.get(he["zh"])
        if matched_sid:
            herbs_sp_overlay.setdefault(matched_sid, []).append(he)
        else:
            slug = re.sub(r"[^a-z0-9]+", "_", bi or he["sci"].lower()).strip("_")
            if not slug:
                continue
            if slug in herbs_new_by_slug:
                existing_sid = herbs_new_by_slug[slug]
                herbs_new_sp_detail[existing_sid]["hkHerbs"].append(he)
                continue
            sid = f"S_HERB_{slug}"
            herbs_new_by_slug[slug] = sid
            fid_h, gid_h = _resolve_fam_gen(he["sci"])
            sci_short = " ".join(he["sci"].split()[:2])
            herbs_new_sp_index.append({
                "id": sid,
                "hk": 1,
                "c": -1,
                "fid": fid_h,
                "gid": gid_h,
                "sci": he["sci"],
                "sShort": sci_short,
                "zhHK": he["zh"] or sci_short,
                "zhSZ": "",
                "en": "",
                "src": "hkherb",
                "nat": "栽培／藥用",
                "pt": "被子植物",
                "fern": 0,
                "c96": 0,
                "c586": 0,
                "fl": [],
                "fr": [],
                "img": 0,
                "apg": "",
                "apgZh": "",
                "apgDiff": 0,
                "syns": [],
                "tr": [],
                "io": {},
                "isHerb": 1,
            })
            herbs_new_sp_detail[sid] = {
                "id": sid,
                "isHK": True,
                "familyId": fid_h,
                "genusId": gid_h,
                "sci": he["sci"],
                "sciShort": sci_short,
                "zhHK": he["zh"] or sci_short,
                "zhSZ": "",
                "en": "",
                "src": "hkherb",
                "zhSrc": "hkherb",
                "plantType": "被子植物",
                "isFern": False,
                "native": "栽培／藥用",
                "cap96": False,
                "cap586": False,
                "rpphk": "",
                "flText": "",
                "frText": "",
                "flMonths": [],
                "frMonths": [],
                "illus": "",
                "illusDesc": "",
                "synonyms": [],
                "fohk": None,
                "fosz": None,
                "traits": [],
                "traitSnippets": {},
                "indOrgans": {},
                "quickId": dict(_EMPTY_QID),
                "hkHerbs": [he],
            }
            if bi and bi not in all_sp_by_bi:
                all_sp_by_bi[bi] = sid

    hk_herbs_payload = {
        "source": hk_herbs_raw["source"],
        "disclaimerZh": hk_herbs_raw["disclaimerZh"],
        "disclaimerEn": hk_herbs_raw["disclaimerEn"],
        "stats": {
            **hk_herbs_raw["stats"],
            "matched": len(herbs_sp_overlay),
            "newSpecies": len(herbs_new_sp_index),
            "uniqueSpecies": len(herbs_sp_overlay) + len(herbs_new_sp_index),
        },
        "speciesOverlay": herbs_sp_overlay,
        "newSpeciesIndex": herbs_new_sp_index,
        "newSpeciesDetail": herbs_new_sp_detail,
    }
    print(
        f"      HK Medicinal Herbs (Vols 1-8): {hk_herbs_raw['stats']['total']} entries across {hk_herbs_raw['stats']['volumes']} vols "
        f"({len(herbs_sp_overlay)} matched existing + {len(herbs_new_sp_index)} new species)!"
    )

    vault_hktrees_payload = {
        "version": "1.2",
        "source": "《香港觀賞樹木彙編》第 1–3 冊（歐陽卓立著 · 香港自然探索學會）",
        "stats": {
            "families": len(hktree_fam_guides),
            "genera": len(hktree_gen_guides),
            "matchedSpecies": len(hktree_sp_overlay),
            "newSpecies": len(hktree_new_sp_index),
            "totalSpecies": len(hktree_sp_overlay) + len(hktree_new_sp_index),
            "volumes": hk_trees_raw["stats"]["volumes"],
            "hkFun": hkf_st,
            "hkPoison": hk_poison_payload["stats"],
            "hkHerbs": hk_herbs_payload["stats"],
        },
        "familyGuides": hktree_fam_guides,
        "genusGuides": hktree_gen_guides,
        "speciesOverlay": hktree_sp_overlay,
        "newSpeciesIndex": hktree_new_sp_index,
        "newSpeciesDetail": hktree_new_sp_detail,
        "hkFun": hk_fun_data,
        "hkPoison": hk_poison_payload,
        "hkHerbs": hk_herbs_payload,
    }
    print(
        f"      HK Ornamental Trees matched: {len(hktree_fam_guides)} fams, {len(hktree_gen_guides)} gens, "
        f"{len(hktree_sp_overlay)} matched existing sps + {len(hktree_new_sp_index)} new ornamental sps!"
    )

    # --- Parse & Match 3 Chinese Vascular Plant Authorities (Tree + Dict + Flora) into vault_cn_flora.enc ---
    cn_raw = parse_all_cn_flora(REF_DIR, workers=4)
    cn_fam_merged: dict[str, dict[str, Any]] = {}
    cn_gen_merged: dict[str, dict[str, Any]] = {}

    for bkey in ("tree", "dict", "flora"):
        for fk_low, frec in cn_raw[bkey]["families"].items():
            fk = norm_family_key(frec.get("sci") or fk_low)
            if not fk or not fk.endswith("aceae") or len(fk) < 7:
                continue
            slot = cn_fam_merged.setdefault(fk, {"sci": frec["sci"], "zh": "", "books": {}})
            # Prefer cleanest Chinese family name (flora > dict > tree)
            if frec.get("zh") and (not slot["zh"] or bkey in ("flora", "dict")):
                slot["zh"] = frec["zh"]
            entry = {"p": frec.get("page", 0), "d": frec.get("desc", "")}
            if bkey == "flora" and frec.get("keyText"):
                entry["k"] = frec["keyText"]
            slot["books"][bkey] = entry

        for gk_low, grec in cn_raw[bkey]["genera"].items():
            gk = norm_genus_key(grec.get("sci") or gk_low)
            if not gk or len(gk) < 3 or gk.endswith("aceae"):
                continue
            slot = cn_gen_merged.setdefault(gk, {"sci": grec["sci"], "zh": "", "famSci": "", "books": {}})
            if grec.get("zh") and (not slot["zh"] or bkey in ("flora", "dict")):
                slot["zh"] = grec["zh"]
            if grec.get("famSci") and not slot["famSci"]:
                slot["famSci"] = grec["famSci"]
            slot["books"][bkey] = {"p": grec.get("page", 0), "d": grec.get("desc", "")}

    cn_fam_info_by_id: dict[str, dict[str, Any]] = {}
    cn_new_fams_idx: list[dict[str, Any]] = []
    cn_new_fams_det: dict[str, dict[str, Any]] = {}
    cn_fam_key_to_id = dict(fam_key_to_id)

    for fk, slot in sorted(cn_fam_merged.items()):
        fid = cn_fam_key_to_id.get(fk)
        if fid:
            cn_fam_info_by_id[fid] = slot["books"]
        else:
            fid = f"F_{fk}"
            cn_fam_key_to_id[fk] = fid
            cn_fam_info_by_id[fid] = slot["books"]
            has_k = 1 if slot["books"].get("flora", {}).get("k") else 0
            cn_new_fams_idx.append({
                "id": fid,
                "hk": 0,
                "sci": slot["sci"],
                "zhHK": "",
                "zhSZ": slot["zh"],
                "src": "cn",
                "gCnt": 0,
                "sCnt": 0,
                "hasKey": has_k,
                "core": 0,
                "apgList": [slot["sci"]],
                "apgZhList": [slot["zh"]] if slot["zh"] else [],
                "apgDiff": 0,
                "tr": [],
                "hasCnFlora": 1,
            })
            cn_new_fams_det[fid] = {
                "id": fid,
                "isHK": False,
                "sci": slot["sci"],
                "zhHK": "",
                "zhSZ": slot["zh"],
                "src": "cn",
                "genera": [],
                "fohk": None,
                "fosz": None,
                "traits": [],
                "traitSnippets": {},
                "indOrgans": {},
                "keyEn": [],
                "keyZh": [],
            }

    # Also cross-link FOHK families whose old family name was merged in APG IV (e.g. Bombacaceae -> Malvaceae, Caesalpiniaceae -> Fabaceae)!
    apg_by_fid = {r["fid"]: r for r in apg4_rows_out}
    for fid in families:
        if fid in cn_fam_info_by_id:
            continue
        ar = apg_by_fid.get(fid)
        targets = ar.get("targets") if ar else None
        if targets:
            for tgt in targets:
                apg_fk = norm_family_key(tgt.get("apgSci", ""))
                if apg_fk in cn_fam_merged:
                    cn_fam_info_by_id[fid] = {**cn_fam_merged[apg_fk]["books"], "apgAlias": cn_fam_merged[apg_fk]["sci"]}
                    break

    cn_gen_info_by_id: dict[str, dict[str, Any]] = {}
    cn_new_gens_idx: list[dict[str, Any]] = []
    cn_new_gens_det: dict[str, dict[str, Any]] = {}
    cn_new_fam_gen_cnt: Counter = Counter()

    for gk, slot in sorted(cn_gen_merged.items()):
        gid = gen_key_to_id.get(gk)
        if gid:
            cn_gen_info_by_id[gid] = slot["books"]
        else:
            gid = f"G_{gk}"
            fk = norm_family_key(slot["famSci"]) if slot["famSci"] else ""
            fid = cn_fam_key_to_id.get(fk, "")
            cn_gen_info_by_id[gid] = slot["books"]
            if fid in cn_new_fams_det:
                cn_new_fams_det[fid]["genera"].append(gid)
                cn_new_fam_gen_cnt[fid] += 1
            cn_new_gens_idx.append({
                "id": gid,
                "hk": 0,
                "fid": fid,
                "sci": slot["sci"],
                "zhHK": "",
                "zhSZ": slot["zh"],
                "src": "cn",
                "sCnt": 0,
                "hasKey": 0,
                "core": 0,
                "apg": slot["famSci"] or "",
                "apgZh": "",
                "apgDiff": 0,
                "tr": [],
                "hasCnFlora": 1,
            })
            cn_new_gens_det[gid] = {
                "id": gid,
                "isHK": False,
                "familyId": fid,
                "sci": slot["sci"],
                "zhHK": "",
                "zhSZ": slot["zh"],
                "src": "cn",
                "species": [],
                "fohk": None,
                "fosz": None,
                "traits": [],
                "traitSnippets": {},
                "indOrgans": {},
                "keyEn": [],
                "keyZh": [],
            }

    for nf in cn_new_fams_idx:
        nf["gCnt"] = cn_new_fam_gen_cnt.get(nf["id"], 0)

    cn_hk_fam_cov = sum(1 for f in families.values() if f["isHK"] and f["id"] in cn_fam_info_by_id)
    cn_hk_gen_cov = sum(1 for g in genera.values() if g["isHK"] and g["id"] in cn_gen_info_by_id)
    vault_cn_flora_payload = {
        "version": "1.0",
        "sources": {
            "tree": "《中國維管植物生命之樹》（陳之端等著 · 科學出版社）",
            "dict": "《中國維管植物科屬詞典》（李德銖主編 · 科學出版社）",
            "flora": "《中國維管植物科屬誌》（李德銖主編 · 科學出版社）",
        },
        "stats": {
            **cn_raw["stats"],
            "totalFamilies": len(cn_fam_info_by_id),
            "totalGenera": len(cn_gen_info_by_id),
            "hkFamiliesCovered": cn_hk_fam_cov,
            "hkGeneraCovered": cn_hk_gen_cov,
            "newFamilies": len(cn_new_fams_idx),
            "newGenera": len(cn_new_gens_idx),
        },
        "familyInfo": cn_fam_info_by_id,
        "genusInfo": cn_gen_info_by_id,
        "newFamiliesIndex": cn_new_fams_idx,
        "newFamiliesDetail": cn_new_fams_det,
        "newGeneraIndex": cn_new_gens_idx,
        "newGeneraDetail": cn_new_gens_det,
    }
    print(
        f"      CN Vascular Flora (3 books) matched: HK {cn_hk_fam_cov} fams / {cn_hk_gen_cov} gens + "
        f"{len(cn_new_fams_idx)} China-only fams / {len(cn_new_gens_idx)} China-only gens! "
        f"(Keys: {cn_raw['stats']['floraKeys']} families)"
    )

    # Parse Mabberley's Plant-Book (4th ed.) into dedicated encrypted vault_mabberley.enc
    mabberley_data = parse_mabberley_book(REF_DIR)
    mab_st = mabberley_data["stats"]
    print(
        f"      Mabberley's Plant-Book (4th ed.): {mab_st['totalEntries']:,} entries "
        f"({mab_st['families']} fams, {mab_st['genera']:,} gens, {mab_st['synonyms']:,} syns, {mab_st['common']:,} common) + "
        f"{mab_st['authors']:,} authors + {mab_st['abbrevs']} abbrevs in {mab_st['parseSeconds']}s"
    )

    # Parse 《A Dictionary of Bible Plants》(Cambridge Univ. Press, 2012) & merge into vault_latin_dict.enc!
    bible_data = parse_bible_plants(REF_DIR)
    bp_st = bible_data["stats"]
    latin_dict["biblePlants"] = bible_data["entries"]
    latin_dict["bibleSource"] = bible_data["source"]
    latin_dict["stats"]["totalBiblePlants"] = bp_st["totalEntries"]
    print(
        f"      A Dictionary of Bible Plants: {bp_st['totalEntries']} entries "
        f"(OT={bp_st['otEntries']}, NT={bp_st['ntEntries']}) in {bp_st['parseSeconds']}s -> merged into vault_latin_dict.enc"
    )

    # Parse 《Botany for Gardeners》(Brian Capon, Timber Press, 2005) -> dedicated encrypted vault_botany.enc!
    botany_course_data = parse_botany_course(REF_DIR)
    bc_st = botany_course_data["stats"]
    print(
        f"      Botany for Gardeners: {bc_st['parts']} parts, {bc_st['chapters']} chapters, "
        f"{bc_st['sections']} sections ({bc_st['words']:,} words) + {bc_st['glossaryTerms']} glossary terms in {bc_st['parseSeconds']}s"
    )

    # Parse 《The Hong Kong Naturalist》(1930–1941, 36 issues / 443 articles) -> dedicated encrypted vault_hknat.enc!
    hknat_fams_all = list(families_detail_out.values())
    hknat_gens_all = list(genera_detail_out.values())
    hknat_sps_all: list[dict[str, Any]] = []
    for ch in species_chunks:
        hknat_sps_all.extend(ch.values())
    hknat_sps_all.extend(hktree_new_sp_detail.values())
    hknat_sps_all.extend(hk_poison_payload["newSpeciesDetail"].values())
    hknat_sps_all.extend(hk_herbs_payload["newSpeciesDetail"].values())
    hknat_data = parse_hk_naturalist(hknat_fams_all, hknat_gens_all, hknat_sps_all, REF_DIR / "The Hong Kong Naturalist")
    hkn_st = hknat_data["stats"]
    print(
        f"      The Hong Kong Naturalist (1930–1941): {hkn_st['issues']} issues, {hkn_st['articles']} articles "
        f"({hkn_st['botanyArticles']} botany, {hkn_st['pages']:,} pp., {hkn_st['words']:,} words) | "
        f"Linked HK taxa: {hkn_st['linkedFamilies']}F / {hkn_st['linkedGenera']}G / {hkn_st['linkedSpecies']}S "
        f"({hkn_st['totalBacklinks']:,} backlinks)"
    )

    # v3.12.0 (Phase 15): 4 Classic HK Flora Works -> vault_hk_classics.enc + vault_hktrees.enc + vault_botany.enc + vault_en_dict.enc!
    edie_data = parse_edie_ferns(hknat_fams_all, hknat_gens_all, hknat_sps_all, REF_DIR)
    bentham_data = parse_bentham1861(hknat_fams_all, hknat_gens_all, hknat_sps_all, REF_DIR)
    kwangtung_data = parse_kwangtung1912(hknat_fams_all, hknat_gens_all, hknat_sps_all, REF_DIR)
    omnibus_data = parse_hk_tree_omnibus(hknat_fams_all, hknat_gens_all, hknat_sps_all, REF_DIR)

    # 1) Merge Urban Council 《香港樹木彙編》(Thrower) + Bark descriptions into vault_hktrees.enc
    vault_hktrees_payload["hkOmnibus"] = {
        "source": omnibus_data["source"],
        "stats": omnibus_data["stats"],
        "speciesOverlay": omnibus_data["speciesOverlay"],
        "newSpeciesIndex": omnibus_data["newSpeciesIndex"],
        "newSpeciesDetail": omnibus_data["newSpeciesDetail"],
    }

    # 2) Tag every part in vault_botany.enc with clean Book metadata for book-grouped classroom view (v3.13.0)
    for cp_part in botany_course_data.get("parts", []):
        cp_part.setdefault("bookId", "capon")
        cp_part.setdefault("bookTitle", "Botany for Gardeners")
        cp_part.setdefault("bookAuthor", "Brian Capon (Revised Ed., Timber Press, 2005)")
        cp_part.setdefault("bookIcon", "📗")

    bonus_specs = (
        (edie_data["introPart"], "edie1978", "Ferns of Hong Kong · 蕨類生物學導論", "H. H. Edie (Hong Kong Univ. Press, 1978)", "🌿"),
        (bentham_data["prefacePart"], "bentham1861", "Flora Hongkongensis · 1861 序言與香港採集史", "George Bentham (Lovell Reeve, London, 1861)", "📜"),
        (omnibus_data["introPart"], "omnibus", "香港樹木彙編 · 樹皮辨識專題與術語", "杜羅華 S. L. Thrower（香港市政局）", "🪵"),
    )
    for bonus_part, bk_id, bk_title, bk_author, bk_icon in bonus_specs:
        if bonus_part and bonus_part.get("chapters") and bonus_part["chapters"][0].get("sections"):
            bonus_part["bookId"] = bk_id
            bonus_part["bookTitle"] = bk_title
            bonus_part["bookAuthor"] = bk_author
            bonus_part["bookIcon"] = bk_icon
            botany_course_data["parts"].append(bonus_part)
    botany_course_data["stats"]["parts"] = len(botany_course_data["parts"])
    botany_course_data["stats"]["chapters"] = sum(len(p["chapters"]) for p in botany_course_data["parts"])
    botany_course_data["stats"]["sections"] = sum(len(c["sections"]) for p in botany_course_data["parts"] for c in p["chapters"])
    botany_course_data["stats"]["books"] = len({p.get("bookId", "capon") for p in botany_course_data["parts"]})

    # v3.13.0 (Phase 16): Kubitzki 15-Vol 《The Families and Genera of Vascular Plants》 -> vault_kubitzki.enc!
    kub_fams_all = list(families_detail_out.values()) + list(cn_new_fams_det.values())
    kub_gens_all = list(genera_detail_out.values()) + list(cn_new_gens_det.values())
    kubitzki_data = parse_kubitzki(kub_fams_all, kub_gens_all, REF_DIR, workers=4)
    kb_st = kubitzki_data["stats"]
    print(
        f"      Kubitzki (Vols. 1–15, {kb_st['totalPages']:,} pp.): matched {kb_st['matchedFamilies']} fams "
        f"(HK={kb_st['hkFamilies']}, CN={kb_st['cnOnlyFamilies']}, Keys={kb_st['familyKeys']}) & "
        f"{kb_st['matchedGenera']} gens (HK={kb_st['hkGenera']}, CN={kb_st['cnOnlyGenera']}) in {kb_st['parseSeconds']}s"
    )

    # v3.14.0 (Phase 17): 29 HK Gov Outdoor, Trail, Habitat & Official Tree Datasets -> vault_hk_outdoor.enc + vault_hk_habitat.enc!
    outdoor_sps_all = hknat_sps_all + list(omnibus_data["newSpeciesDetail"].values())
    outdoor_data, habitat_data, outdoor_kfbg_links = compile_hk_outdoor_and_habitat(outdoor_sps_all, REF_DIR)
    od_st = outdoor_data["stats"]
    print(
        f"      HK Gov Outdoor & Trees (33 APIs): {od_st['offlineLayers']} offline layers "
        f"({od_st['polylineTotal']} polylines, {od_st['pointTotal']} points) | "
        f"Tree Walks={od_st['treeWalkMatched']}/{od_st['treeWalkPanels']} ({od_st['treeWalkSpecies']} spp.), "
        f"OVT={od_st['ovtMatched']}/{od_st['ovtTotal']} ({od_st['ovtSpecies']} spp.) | "
        f"DSD Rivers={od_st['dsdEcoRivers']} ({od_st['dsdEcoRiverSpecies']} spp., {od_st['dsdEcoRiverLinks']} links), "
        f"DSD Trees={od_st['dsdTreesMatched']}/{od_st['dsdTreesTotal']} ({od_st['dsdTreesSpecies']} spp.), "
        f"CEDD Trees={od_st['ceddTreesMatched']}/{od_st['ceddTreesTotal']}, "
        f"AFCD Other Trees={od_st['afcdOtherTreesMatched']}/{od_st['afcdOtherTreesTotal']} ({od_st['afcdOtherTreesSpecies']} spp.), "
        f"HA Large Trees={od_st['haLargeTreesMatched']}/{od_st['haLargeTreesTotal']} ({od_st['haLargeTreesSpecies']} spp.), "
        f"Trig Stations={od_st['trigStations']}, "
        f"Marine Parks={od_st['marineParks']} | "
        f"Habitat={od_st['habitatPolygons']} polygons ({od_st['habitatClasses']} classes)"
    )

    # v3.16.0 (Phase 20): Guo Cheng-Meng 《台灣蕨類圖鑑 1–2 冊》 -> vault_tw_ferns.enc + vault_tw_fern_drawings.enc + Book #5 in vault_botany.enc!
    tw_ferns_data, tw_drawings_data, tw_botany_part = parse_tw_ferns(
        kub_fams_all, kub_gens_all, outdoor_sps_all, REF_DIR, workers=5
    )
    twf_st = tw_ferns_data["stats"]
    print(
        f"      Taiwan Fern Guides (Vol.1 & Vol.2): {twf_st['totalSpecies']} spp. "
        f"(Vol.1={twf_st['vol1Species']}, Vol.2={twf_st['vol2Species']} | "
        f"HK matched={twf_st['matchedExisting']}, Taiwan new={twf_st['newTaiwanSpecies']} | "
        f"Families={twf_st['familyGuides']}, Drawings={twf_st['drawings']}, RedList={twf_st['redListCount']}) "
        f"in {twf_st['parseSeconds']}s"
    )
    if tw_botany_part and tw_botany_part.get("chapters") and any(c.get("sections") for c in tw_botany_part["chapters"]):
        botany_course_data["parts"].append(tw_botany_part)

    # v3.17.0 (Phase 21): 《Ferns: Lessons in Survival》(2025 EPUB) -> Book #6 in vault_botany.enc + vault_botany_ferns_imgs.enc!
    all_sps_with_tw = outdoor_sps_all + list(tw_ferns_data.get("newSpeciesDetail", {}).values())
    ferns_surv_part, ferns_surv_imgs = parse_ferns_survival(kub_fams_all, kub_gens_all, all_sps_with_tw, REF_DIR)
    fs_st = ferns_surv_part["stats"]
    print(
        f"      Ferns: Lessons in Survival (2025): {fs_st['chapters']} chapters, {fs_st['sections']} sections "
        f"({fs_st['words']:,} words), {fs_st['images']} botanical plates/diagrams, {fs_st['linkedTaxa']} App taxa linked in {fs_st['parseSeconds']}s"
    )
    if ferns_surv_part and ferns_surv_part.get("chapters"):
        botany_course_data["parts"].append(ferns_surv_part)

    botany_course_data["stats"]["parts"] = len(botany_course_data["parts"])
    botany_course_data["stats"]["chapters"] = sum(len(p["chapters"]) for p in botany_course_data["parts"])
    botany_course_data["stats"]["sections"] = sum(len(c["sections"]) for p in botany_course_data["parts"] for c in p["chapters"])
    botany_course_data["stats"]["books"] = len({p.get("bookId", "capon") for p in botany_course_data["parts"]})

    # v3.18.0 (Phase 22): AFCD Checklist of Insects of Hong Kong 2nd Ed. (2025) -> vault_hk_insects.enc!
    hk_insects_data = parse_hk_insects(kub_fams_all, kub_gens_all, all_sps_with_tw, REF_DIR)

    # v3.21.0 (Phase 25): 《Floral Diagrams》(2nd Ed., 2022 EPUB) -> Book #7 in vault_botany.enc + vault_floral_diagrams.enc + vault_floral_imgs.enc!
    fd_parts, floral_diagrams_data, floral_imgs_data, fd_glossary = parse_floral_diagrams(
        kub_fams_all, kub_gens_all, all_sps_with_tw,
        fohk_to_modern=FOHK_FAMILY_DEFAULT_MODERN, ref_dir=REF_DIR
    )
    fd_st = floral_diagrams_data["stats"]
    print(
        f"      Floral Diagrams (Ronse De Craene, 2022): {fd_st['chapters']} chapters, {fd_st['sections']} sections "
        f"({fd_st['words']:,} words), {fd_st['monographs']} family monographs, {fd_st['images']} WebP diagrams, "
        f"{fd_st['glossaryTerms']} glossary terms | HK matched: {fd_st['matchedHkFams']}F / {fd_st['matchedHkGens']}G / {fd_st['matchedHkSps']}S "
        f"in {fd_st['parseSeconds']}s"
    )
    for fdp in fd_parts:
        if fdp.get("chapters"):
            botany_course_data["parts"].append(fdp)

    botany_course_data["stats"]["parts"] = len(botany_course_data["parts"])
    botany_course_data["stats"]["chapters"] = sum(len(p["chapters"]) for p in botany_course_data["parts"])
    botany_course_data["stats"]["sections"] = sum(len(c["sections"]) for p in botany_course_data["parts"] for c in p["chapters"])
    botany_course_data["stats"]["books"] = len({p.get("bookId", "capon") for p in botany_course_data["parts"]})

    # v3.21.0 (Phase 25): GBIF Backbone × PPG I / Christenhusz / APG IV linear phylogenetic sort keys
    all_phylo_fams: set[str] = set(MODERN_FAMILY_ZH.keys())
    for f_i in families_index_out:
        if f_i.get("sci"):
            all_phylo_fams.add(f_i["sci"])
        for af in (f_i.get("apgList") or []):
            if af:
                all_phylo_fams.add(af)
    for f_cn in cn_new_fams_idx:
        if f_cn.get("sci"):
            all_phylo_fams.add(f_cn["sci"])
    for g_i in genera_index_out:
        if g_i.get("apg"):
            all_phylo_fams.add(g_i["apg"])
    for s_i in species_index_out:
        if s_i.get("apg"):
            all_phylo_fams.add(s_i["apg"])

    gbif_phylo = build_gbif_phylo_map(sorted(all_phylo_fams), ref_dir=REF_DIR)
    fam_sci_by_id = {f_i["id"]: f_i["sci"] for f_i in families_index_out}
    for f_cn in cn_new_fams_idx:
        fam_sci_by_id[f_cn["id"]] = f_cn["sci"]

    def _lookup_phylo(fam_sci_cand: str, fallback_fid: str = "", is_fungus: bool = False) -> dict[str, Any]:
        if is_fungus:
            return {"p": 95001, "ord": "Agaricales", "ordZh": "傘菌目", "clade": "Fungi", "cladeZh": "真菌界"}
        for cand in (fam_sci_cand, fam_sci_by_id.get(fallback_fid, "")):
            k = (cand or "").strip().split()[0].lower() if cand else ""
            if k and k in gbif_phylo:
                return gbif_phylo[k]
        return {"p": 89000, "ord": "Incertae sedis", "ordZh": "位置未定", "clade": "Other", "cladeZh": "其他"}

    for f_i in families_index_out:
        ph = _lookup_phylo(f_i.get("sci", ""))
        f_i["p"] = ph["p"]
        f_i["ord"] = ph["ord"]
        f_i["ordZh"] = ph["ordZh"]
        f_i["clade"] = ph["clade"]
        f_i["cladeZh"] = ph["cladeZh"]
        if f_i["id"] in families_detail_out:
            families_detail_out[f_i["id"]]["order"] = ph["ord"]
            families_detail_out[f_i["id"]]["orderZh"] = ph["ordZh"]
            families_detail_out[f_i["id"]]["cladeZh"] = ph["cladeZh"]

    for f_cn in cn_new_fams_idx:
        ph = _lookup_phylo(f_cn.get("sci", ""))
        f_cn["p"] = ph["p"]
        f_cn["ord"] = ph["ord"]
        f_cn["ordZh"] = ph["ordZh"]
        f_cn["clade"] = ph["clade"]
        f_cn["cladeZh"] = ph["cladeZh"]

    for g_i in genera_index_out:
        ph = _lookup_phylo(g_i.get("apg") or "", g_i.get("fid", ""))
        g_i["p"] = ph["p"]
        g_i["ord"] = ph["ord"]
        g_i["ordZh"] = ph["ordZh"]
        g_i["clade"] = ph["clade"]
        g_i["cladeZh"] = ph["cladeZh"]
        if g_i["id"] in genera_detail_out:
            genera_detail_out[g_i["id"]]["order"] = ph["ord"]
            genera_detail_out[g_i["id"]]["orderZh"] = ph["ordZh"]

    for g_cn in cn_new_gens_idx:
        ph = _lookup_phylo(g_cn.get("apg") or "", g_cn.get("fid", ""))
        g_cn["p"] = ph["p"]
        g_cn["ord"] = ph["ord"]
        g_cn["ordZh"] = ph["ordZh"]
        g_cn["clade"] = ph["clade"]
        g_cn["cladeZh"] = ph["cladeZh"]

    for s_i in species_index_out:
        ph = _lookup_phylo(s_i.get("apg") or "", s_i.get("fid", ""))
        s_i["p"] = ph["p"]
        s_i["ord"] = ph["ord"]
        s_i["ordZh"] = ph["ordZh"]
        s_i["clade"] = ph["clade"]
        s_i["cladeZh"] = ph["cladeZh"]

    for f_k in vault_kfbg_families_idx:
        ph = _lookup_phylo(f_k.get("sci", ""))
        f_k["p"] = ph["p"]
        f_k["ord"] = ph["ord"]
        f_k["ordZh"] = ph["ordZh"]
        f_k["clade"] = ph["clade"]
        f_k["cladeZh"] = ph["cladeZh"]

    for g_k in vault_kfbg_genera_idx:
        ph = _lookup_phylo(g_k.get("apg") or "", g_k.get("fid", ""))
        g_k["p"] = ph["p"]
        g_k["ord"] = ph["ord"]
        g_k["ordZh"] = ph["ordZh"]
        g_k["clade"] = ph["clade"]
        g_k["cladeZh"] = ph["cladeZh"]

    for extra_sp_list in (
        vault_kfbg_species_idx,
        hktree_new_sp_index,
        poison_new_sp_index,
        herbs_new_sp_index,
        omnibus_data.get("newSpeciesIndex", []),
        tw_ferns_data.get("newSpeciesIndex", []),
    ):
        for s_i in extra_sp_list:
            ph = _lookup_phylo(s_i.get("apg") or "", s_i.get("fid", ""), is_fungus=bool(s_i.get("isFungus")))
            s_i["p"] = ph["p"]
            s_i["ord"] = ph["ord"]
            s_i["ordZh"] = ph["ordZh"]
            s_i["clade"] = ph["clade"]
            s_i["cladeZh"] = ph["cladeZh"]

    # 3) Merge Edie (1978) Fern Glossary & Ronse De Craene (2022) Floral Diagrams Glossary into vault_en_dict.enc
    dict_by_key = {e["t"].lower(): e for e in botanical_dict.get("entries", [])}
    edie_gloss_added = 0
    edie_gloss_enriched = 0
    for ge in edie_data.get("glossary", []):
        k = ge["t"].lower()
        if k in dict_by_key:
            defs = dict_by_key[k].setdefault("defs", [])
            if not any(d.get("s") == "Edie1978" for d in defs):
                defs.append({"s": "Edie1978", "d": ge["d"]})
                edie_gloss_enriched += 1
        else:
            new_e = {"t": ge["t"], "a": [], "defs": [{"s": "Edie1978", "d": ge["d"]}], "zh": ""}
            botanical_dict["entries"].append(new_e)
            dict_by_key[k] = new_e
            edie_gloss_added += 1

    fd_gloss_added = 0
    fd_gloss_enriched = 0
    for ge in fd_glossary:
        k = ge["term"].lower()
        if k in dict_by_key:
            defs = dict_by_key[k].setdefault("defs", [])
            if not any(d.get("s") == "FloralDiagrams2022" for d in defs):
                defs.append({"s": "FloralDiagrams2022", "d": ge["def"]})
                fd_gloss_enriched += 1
        else:
            new_e = {"t": ge["term"], "a": [], "defs": [{"s": "FloralDiagrams2022", "d": ge["def"]}], "zh": ""}
            botanical_dict["entries"].append(new_e)
            dict_by_key[k] = new_e
            fd_gloss_added += 1

    botanical_dict["entries"].sort(key=lambda e: e["t"].lower())
    botanical_dict["stats"]["totalTerms"] = len(botanical_dict["entries"])
    botanical_dict["stats"]["edieFernTerms"] = edie_gloss_added + edie_gloss_enriched
    botanical_dict["stats"]["floralDiagramsTerms"] = fd_gloss_added + fd_gloss_enriched
    print(f"      Merged Glossaries into vault_en_dict.enc: Edie (+{edie_gloss_added} new, {edie_gloss_enriched} enriched) | Floral Diagrams (+{fd_gloss_added} new, {fd_gloss_enriched} enriched)")

    # 4) Pack 3 Classic English HK Floras into dedicated lazy-loaded vault_hk_classics.enc
    vault_hk_classics_payload = {
        "version": "1.0",
        "edie1978": {
            "source": edie_data["source"],
            "stats": edie_data["stats"],
            "families": edie_data["families"],
            "genera": edie_data["genera"],
            "species": edie_data["species"],
        },
        "kwangtung1912": {
            "source": kwangtung_data["source"],
            "stats": kwangtung_data["stats"],
            "families": kwangtung_data["families"],
            "genera": kwangtung_data["genera"],
            "species": kwangtung_data["species"],
        },
        "bentham1861": {
            "source": bentham_data["source"],
            "stats": bentham_data["stats"],
            "families": bentham_data["families"],
            "genera": bentham_data["genera"],
            "species": bentham_data["species"],
        },
    }

    hk_sps_all = [s for s in species_list if s["isHK"]]
    vault_kfbg_payload = {
        "version": "1.1",
        "stats": {
            "hkFamiliesTotal": sum(1 for f in families.values() if f["isHK"]),
            "hkGeneraTotal": sum(1 for g in genera.values() if g["isHK"]),
            "hkSpeciesTotal": len(hk_sps_all) + len(hktree_new_sp_index),
            "hkFerns": sum(1 for s in hk_sps_all if s["isFern"]),
            "kfbgFernSpecies": sum(1 for s in hk_sps_all if s.get("zhSrc") == "kfbg"),
            "kfbgExcelSpecies": sum(1 for s in hk_sps_all if s.get("inKfbgExcel")),
            "taiwanFernMatched": sum(1 for s in hk_sps_all if s.get("zhTW")),
            "kfbgFernFamKeys": sum(1 for f in families_detail_out.values() if f.get("zhSrc") == "kfbg" and f.get("keyZh")),
            "kfbgFernGenKeys": sum(1 for g in genera_detail_out.values() if g.get("zhSrc") == "kfbg" and g.get("keyZh")),
            "fernTraits": len(fern_trait_ids),
            "dictTerms": botanical_dict["stats"]["totalTerms"],
            "dictZhLinked": botanical_dict["stats"]["zhLinked"],
            "latinTerms": latin_dict["stats"]["totalTerms"],
            "latinLore": latin_dict["stats"]["totalLore"],
            "hkTreesFamilies": len(hktree_fam_guides),
            "hkTreesGenera": len(hktree_gen_guides),
            "hkTreesSpecies": len(hktree_sp_overlay) + len(hktree_new_sp_index),
            "hkTreesNewSpecies": len(hktree_new_sp_index),
            "cnFloraFamilies": len(cn_fam_info_by_id),
            "cnFloraGenera": len(cn_gen_info_by_id),
            "cnFloraHkFams": cn_hk_fam_cov,
            "cnFloraHkGens": cn_hk_gen_cov,
            "cnFloraNewFams": len(cn_new_fams_idx),
            "cnFloraNewGens": len(cn_new_gens_idx),
            "cnFloraKeys": cn_raw["stats"]["floraKeys"],
            "mabEntries": mab_st["totalEntries"],
            "mabFamilies": mab_st["families"],
            "mabGenera": mab_st["genera"],
            "mabSynonyms": mab_st["synonyms"],
            "mabCommon": mab_st["common"],
            "mabAuthors": mab_st["authors"],
            "mabAbbrevs": mab_st["abbrevs"],
            "biblePlants": bp_st["totalEntries"],
            "botanyChapters": botany_course_data["stats"]["chapters"],
            "botanySections": botany_course_data["stats"]["sections"],
            "botanyGlossary": bc_st["glossaryTerms"],
            "hkFunSpecies": hkf_st["speciesMatched"],
            "hkFunGenera": hkf_st["generaMatched"],
            "hkFunStories": hkf_st["totalStories"],
            "hkPoisonTotal": hk_poison_payload["stats"]["total"],
            "hkPoisonPlants": hk_poison_payload["stats"]["plants"],
            "hkPoisonFungi": hk_poison_payload["stats"]["fungi"],
            "hkPoisonTrlCases": hk_poison_payload["stats"]["trlCases"],
            "hkHerbsTotal": hk_herbs_payload["stats"]["uniqueSpecies"],
            "hkHerbsVols": hk_herbs_payload["stats"]["volumes"],
            "hkNatIssues": hkn_st["issues"],
            "hkNatArticles": hkn_st["articles"],
            "hkNatBotanyArticles": hkn_st["botanyArticles"],
            "hkNatLinkedTaxa": hkn_st["linkedTaxaTotal"],
            "hkNatTotalLinks": hkn_st["totalBacklinks"],
            "hkNatWords": hkn_st["words"],
            "edieFernsSpecies": edie_data["stats"]["matchedSpecies"],
            "edieFernsFamilies": edie_data["stats"]["matchedFamilies"],
            "edieFernsGenera": edie_data["stats"]["matchedGenera"],
            "bentham1861Species": bentham_data["stats"]["matchedSpecies"],
            "bentham1861Families": bentham_data["stats"]["matchedFamilies"],
            "kwangtung1912Species": kwangtung_data["stats"]["matchedSpecies"],
            "kwangtung1912Families": kwangtung_data["stats"]["matchedFamilies"],
            "hkOmnibusTrees": omnibus_data["stats"]["totalTrees"],
            "hkOmnibusBark": omnibus_data["stats"]["withBarkDesc"],
            "hkOmnibusNewSpecies": omnibus_data["stats"]["newSpecies"],
            "kubitzkiFamilies": kb_st["matchedFamilies"],
            "kubitzkiHkFamilies": kb_st["hkFamilies"],
            "kubitzkiGenera": kb_st["matchedGenera"],
            "kubitzkiHkGenera": kb_st["hkGenera"],
            "kubitzkiKeys": kb_st["familyKeys"],
            "hkOutdoorLayers": od_st["offlineLayers"] + 6,
            "hkHikingTrails": od_st["hikingTrails"],
            "hkDistancePosts": od_st["distancePosts"],
            "hkTreeWalkPanels": od_st["treeWalkPanels"],
            "hkTreeWalkSpecies": od_st["treeWalkSpecies"],
            "hkOvtTotal": od_st["ovtTotal"],
            "hkOvtMatched": od_st["ovtMatched"],
            "hkOvtSpecies": od_st["ovtSpecies"],
            "hkDsdEcoRivers": od_st["dsdEcoRivers"],
            "hkDsdEcoRiverSpecies": od_st["dsdEcoRiverSpecies"],
            "hkDsdEcoRiverLinks": od_st["dsdEcoRiverLinks"],
            "hkDsdTreesTotal": od_st["dsdTreesTotal"],
            "hkDsdTreesSpecies": od_st["dsdTreesSpecies"],
            "hkCeddTreesTotal": od_st["ceddTreesTotal"],
            "hkAfcdOtherTreesTotal": od_st["afcdOtherTreesTotal"],
            "hkAfcdOtherTreesSpecies": od_st["afcdOtherTreesSpecies"],
            "hkHaLargeTreesTotal": od_st["haLargeTreesTotal"],
            "hkHaLargeTreesSpecies": od_st["haLargeTreesSpecies"],
            "hkArchsdTreesTotal": od_st["archsdTreesTotal"],
            "hkTrigStations": od_st["trigStations"],
            "hkMarineParks": od_st["marineParks"],
            "hkHabitatPolygons": od_st["habitatPolygons"],
            "hkHabitatClasses": od_st["habitatClasses"],
            "hkLiveTreesTotal": 530651,
            "twFernsTotal": twf_st["totalSpecies"],
            "twFernsVol1": twf_st["vol1Species"],
            "twFernsVol2": twf_st["vol2Species"],
            "twFernsMatchedHk": twf_st["matchedExisting"],
            "twFernsNew": twf_st["newTaiwanSpecies"],
            "twFernsFamilies": twf_st["familyGuides"],
            "twFernsDrawings": twf_st["drawings"],
            "twFernsRedList": twf_st["redListCount"],
            "botanyBooks": botany_course_data["stats"]["books"],
            "fernsSurvivalSections": fs_st["sections"],
            "fernsSurvivalImages": fs_st["images"],
            "fernsSurvivalLinkedTaxa": fs_st["linkedTaxa"],
            "floralDiagramsMonographs": fd_st["monographs"],
            "floralDiagramsImages": fd_st["images"],
            "floralDiagramsHkFams": fd_st["matchedHkFams"],
            "floralDiagramsHkGens": fd_st["matchedHkGens"],
            "floralDiagramsHkSps": fd_st["matchedHkSps"],
            "floralDiagramsGlossary": fd_st["glossaryTerms"],
        },
        "treeWalkBySp": outdoor_kfbg_links["treeWalkBySp"],
        "ovtBySp": outdoor_kfbg_links["ovtBySp"],
        "ecoRiverBySp": outdoor_kfbg_links["ecoRiverBySp"],
        "dsdTreeBySp": outdoor_kfbg_links["dsdTreeBySp"],
        "ceddTreeBySp": outdoor_kfbg_links["ceddTreeBySp"],
        "afcdOtherTreeBySp": outdoor_kfbg_links["afcdOtherTreeBySp"],
        "haLargeTreeBySp": outdoor_kfbg_links["haLargeTreeBySp"],
        "hkClassicsIndex": {
            "bentham": {
                "f": sorted(bentham_data["families"].keys()),
                "g": sorted(bentham_data["genera"].keys()),
                "s": sorted(bentham_data["species"].keys()),
            },
            "kwangtung": {
                "f": sorted(kwangtung_data["families"].keys()),
                "g": sorted(kwangtung_data["genera"].keys()),
                "s": sorted(kwangtung_data["species"].keys()),
            },
            "edie": {
                "f": sorted(edie_data["families"].keys()),
                "g": sorted(edie_data["genera"].keys()),
                "s": sorted(edie_data["species"].keys()),
            },
        },
        "fernTraits": {
            "organ": next((o for o in ORGANS if o["id"] == "fern"), None),
            "groups": [g for g in GROUPS if g["organ"] == "fern"],
            "traits": [t for t in traits_out if t["organ"] == "fern"],
        },
        "fernTopKey": top_keys_out.get("ferns"),
        "familiesIndex": vault_kfbg_families_idx,
        "familiesDetail": vault_kfbg_families_det,
        "generaIndex": vault_kfbg_genera_idx,
        "generaDetail": vault_kfbg_genera_det,
        "speciesIndex": vault_kfbg_species_idx,
        "speciesDetail": vault_kfbg_species_det,
        "fernMetaById": vault_fern_meta_by_id,
        "extraFernTraits": vault_extra_fern_traits,
        "familyGuides": vault_kfbg_family_guides,
        "apg4Rows": vault_kfbg_apg4_rows,
    }

    # --- Scrub ALL KFBG 2003 text & fern_* traits from PUBLIC bundles (ZERO leakage!) ---
    pub_species_index: list[dict] = []
    pub_species_chunks: list[dict[str, dict]] = [{} for _ in range(NUM_SPECIES_CHUNKS)]
    pub_fam_sp_cnt: Counter = Counter()
    pub_gen_sp_cnt: Counter = Counter()

    for s_idx in species_index_out:
        sid = s_idx["id"]
        if sid in kfbg_only_sp_ids:
            continue
        ci = s_idx["c"]
        s_det = dict(species_chunks[ci][sid])
        s_i = dict(s_idx)

        if s_det.get("zhSrc") == "kfbg":
            # Strip KFBG 2003 overlay back to pure FOHK/FOSZ public state
            s_det["fosz"] = None
            s_det["zhSrc"] = ""
            s_det["src"] = "hk" if s_det.get("isHK") else "sz"
            s_i["src"] = s_det["src"]
            # Re-strip KFBG-sourced traits back to FOHK-only traits (empty if FOHK has no EN text)
            if not (s_det.get("fohk") and s_det["fohk"].get("organs")):
                base_tr = ["habit_fern"] if s_det.get("isFern") else []
                s_det["traits"] = base_tr
                s_det["traitSnippets"] = {}
                s_det["indOrgans"] = {}
                s_det["quickId"] = {k: [] for k in (s_det.get("quickId") or {})}
                s_i["tr"] = base_tr
                s_i["io"] = {}
            else:
                s_det["traits"] = [tid for tid in s_det["traits"] if tid not in fern_trait_ids]
                s_det["traitSnippets"] = {k: v for k, v in s_det["traitSnippets"].items() if k not in fern_trait_ids}
                s_i["tr"] = [tid for tid in s_i["tr"] if tid not in fern_trait_ids]
        else:
            s_det["traits"] = [tid for tid in s_det["traits"] if tid not in fern_trait_ids]
            s_det["traitSnippets"] = {k: v for k, v in s_det["traitSnippets"].items() if k not in fern_trait_ids}
            s_i["tr"] = [tid for tid in s_i["tr"] if tid not in fern_trait_ids]

        pub_species_index.append(s_i)
        pub_species_chunks[ci][sid] = s_det
        if s_i["hk"]:
            if s_i["fid"]:
                pub_fam_sp_cnt[s_i["fid"]] += 1
            if s_i["gid"]:
                pub_gen_sp_cnt[s_i["gid"]] += 1

    pub_genera_index: list[dict] = []
    pub_genera_detail: dict[str, dict] = {}
    for g_idx in genera_index_out:
        gid = g_idx["id"]
        if gid in kfbg_only_gen_ids:
            continue
        g_det = dict(genera_detail_out[gid])
        g_i = dict(g_idx)
        g_det["species"] = [sid for sid in g_det.get("species", []) if sid not in kfbg_only_sp_ids]
        g_i["sCnt"] = pub_gen_sp_cnt.get(gid, 0) if g_i["hk"] else len(g_det["species"])
        if g_det.get("zhSrc") == "kfbg":
            g_det["fosz"] = None
            g_det["keyZh"] = []
            g_det["zhSrc"] = ""
            g_det["src"] = "hk" if g_det.get("isHK") else "sz"
            g_i["src"] = g_det["src"]
            g_det["traits"] = [tid for tid in g_det.get("traits", []) if tid not in fern_trait_ids and (g_det.get("fohk") or tid == "habit_fern")]
            g_det["traitSnippets"] = {k: v for k, v in g_det.get("traitSnippets", {}).items() if k in g_det["traits"]}
            g_i["tr"] = list(g_det["traits"])
            if not g_det.get("fohk"):
                g_det["indOrgans"] = {}
        else:
            g_det["traits"] = [tid for tid in g_det.get("traits", []) if tid not in fern_trait_ids]
            g_det["traitSnippets"] = {k: v for k, v in g_det.get("traitSnippets", {}).items() if k not in fern_trait_ids}
            g_i["tr"] = list(g_det["traits"])
        pub_genera_index.append(g_i)
        pub_genera_detail[gid] = g_det

    pub_families_index: list[dict] = []
    pub_families_detail: dict[str, dict] = {}
    for f_idx in families_index_out:
        fid = f_idx["id"]
        if fid in kfbg_only_fam_ids:
            continue
        f_det = dict(families_detail_out[fid])
        f_i = dict(f_idx)
        f_det["genera"] = [gid for gid in f_det.get("genera", []) if gid not in kfbg_only_gen_ids]
        f_i["gCnt"] = len(f_det["genera"])
        f_i["sCnt"] = pub_fam_sp_cnt.get(fid, 0) if f_i["hk"] else f_i["sCnt"]
        if f_det.get("zhSrc") == "kfbg":
            f_det["fosz"] = None
            f_det["keyZh"] = []
            f_det["zhSrc"] = ""
            f_det["src"] = "hk" if f_det.get("isHK") else "sz"
            f_i["src"] = f_det["src"]
            f_det["traits"] = [tid for tid in f_det.get("traits", []) if tid not in fern_trait_ids and (f_det.get("fohk") or tid == "habit_fern")]
            f_det["traitSnippets"] = {k: v for k, v in f_det.get("traitSnippets", {}).items() if k in f_det["traits"]}
            f_i["tr"] = list(f_det["traits"])
            if not f_det.get("fohk"):
                f_det["indOrgans"] = {}
        else:
            f_det["traits"] = [tid for tid in f_det.get("traits", []) if tid not in fern_trait_ids]
            f_det["traitSnippets"] = {k: v for k, v in f_det.get("traitSnippets", {}).items() if k not in fern_trait_ids}
            f_i["tr"] = list(f_det["traits"])
        pub_families_index.append(f_i)
        pub_families_detail[fid] = f_det

    # Public traits.json: remove fern organ, fern groups, fern_* traits, and KFBG-only examples/families
    pub_organs = [o for o in ORGANS if o["id"] != "fern"]
    pub_groups = [g for g in GROUPS if g["organ"] != "fern"]
    pub_traits_out = []
    for t in traits_out:
        if t["organ"] == "fern":
            continue
        tc = dict(t)
        tc["directFamilies"] = [fid for fid in tc.get("directFamilies", []) if fid not in kfbg_only_fam_ids]
        tc["directGenera"] = [gid for gid in tc.get("directGenera", []) if gid not in kfbg_only_gen_ids]
        tc["examples"] = [ex for ex in tc.get("examples", []) if ex["id"] not in kfbg_only_sp_ids]
        pub_traits_out.append(tc)
    pub_indumentum_out = []
    for ind in indumentum_out:
        ic = dict(ind)
        ic["directFamilies"] = [fid for fid in ic.get("directFamilies", []) if fid not in kfbg_only_fam_ids]
        ic["directGenera"] = [gid for gid in ic.get("directGenera", []) if gid not in kfbg_only_gen_ids]
        ic["examples"] = [ex for ex in ic.get("examples", []) if ex["id"] not in kfbg_only_sp_ids]
        pub_indumentum_out.append(ic)

    # Public top_keys.json: use original non-KFBG TOP_KEY_SECTIONS["ferns"] with all public HK fern families!
    pub_top_keys = json.loads(json.dumps(top_keys_out, ensure_ascii=False))
    pub_fern_sec = json.loads(json.dumps(TOP_KEY_SECTIONS["ferns"], ensure_ascii=False))
    pub_hk_fam_set = {f["id"] for f in pub_families_index if f["hk"]}
    pub_fern_covered: set[str] = set()
    for cp in pub_fern_sec.get("couplets", []):
        if cp.get("targetId") in pub_hk_fam_set:
            pub_fern_covered.add(cp["targetId"])
        if cp.get("familyChoices"):
            valid_f = [fid for fid in cp["familyChoices"] if fid in pub_hk_fam_set]
            cp["familyChoices"] = valid_f
            pub_fern_covered.update(valid_f)
    pub_fern_fams = [
        f["id"] for f in pub_families_index
        if f["hk"] and "蕨類" in (hk_pt_by_fam[f["id"]].most_common(1)[0][0] if hk_pt_by_fam[f["id"]] else "")
        and f["id"] not in pub_fern_covered
    ]
    pub_fern_fams.sort(key=lambda x: (-pub_fam_sp_cnt.get(x, 0), families[x]["sci"].lower()))
    if pub_fern_fams:
        pub_fern_sec["otherFamilies"] = pub_fern_fams
    pub_top_keys["ferns"] = pub_fern_sec

    pub_family_guides = {
        "families": {k: v for k, v in family_guides_out["families"].items() if k not in kfbg_only_fam_ids},
        "genera": {k: v for k, v in family_guides_out["genera"].items() if k not in kfbg_only_gen_ids},
    }
    pub_apg4_rows = [r for r in apg4_rows_out if r.get("fid") not in kfbg_only_fam_ids]

    def dump_json(path: Path, obj: object) -> int:
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        path.write_text(raw, encoding="utf-8")
        return len(raw.encode("utf-8"))

    sizes = {}
    sizes["index.json"] = dump_json(OUT_DIR / "index.json", {
        "families": pub_families_index,
        "genera": pub_genera_index,
        "species": pub_species_index,
    })
    sizes["traits.json"] = dump_json(OUT_DIR / "traits.json", {
        "organs": pub_organs,
        "groups": pub_groups,
        "traits": pub_traits_out,
        "indumentum": pub_indumentum_out,
    })
    sizes["families.json"] = dump_json(OUT_DIR / "families.json", pub_families_detail)
    sizes["genera.json"] = dump_json(OUT_DIR / "genera.json", pub_genera_detail)
    sizes["s2t.json"] = dump_json(OUT_DIR / "s2t.json", s2t_data)
    sizes["top_keys.json"] = dump_json(OUT_DIR / "top_keys.json", pub_top_keys)
    sizes["family_guides.json"] = dump_json(OUT_DIR / "family_guides.json", pub_family_guides)
    sizes["apg4_map.json"] = dump_json(OUT_DIR / "apg4_map.json", {
        "standard": "APG IV (2016) / PPG I (2016) / Christenhusz (現代裸子) — 交叉核實自 GBIF Backbone Taxonomy",
        "totalFamilies": len(pub_apg4_rows),
        "changedCount": sum(1 for r in pub_apg4_rows if r["status"] != "same"),
        "rows": pub_apg4_rows,
    })

    # Encrypt private reference vaults (AES-256-CTR + HMAC-SHA256 + gzip)
    sizes["vault_check.enc"] = encrypt_json_to_vault(
        {"ok": True, "v": "3.22.0"}, OUT_DIR / "vault_check.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_kfbg.enc"] = encrypt_json_to_vault(
        vault_kfbg_payload, OUT_DIR / "vault_kfbg.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_en_dict.enc"] = encrypt_json_to_vault(
        botanical_dict, OUT_DIR / "vault_en_dict.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_latin_dict.enc"] = encrypt_json_to_vault(
        latin_dict, OUT_DIR / "vault_latin_dict.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hktrees.enc"] = encrypt_json_to_vault(
        vault_hktrees_payload, OUT_DIR / "vault_hktrees.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_cn_flora.enc"] = encrypt_json_to_vault(
        vault_cn_flora_payload, OUT_DIR / "vault_cn_flora.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_mabberley.enc"] = encrypt_json_to_vault(
        mabberley_data, OUT_DIR / "vault_mabberley.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_botany.enc"] = encrypt_json_to_vault(
        botany_course_data, OUT_DIR / "vault_botany.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hknat.enc"] = encrypt_json_to_vault(
        hknat_data, OUT_DIR / "vault_hknat.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hk_classics.enc"] = encrypt_json_to_vault(
        vault_hk_classics_payload, OUT_DIR / "vault_hk_classics.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_kubitzki.enc"] = encrypt_json_to_vault(
        kubitzki_data, OUT_DIR / "vault_kubitzki.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hk_outdoor.enc"] = encrypt_json_to_vault(
        outdoor_data, OUT_DIR / "vault_hk_outdoor.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hk_habitat.enc"] = encrypt_json_to_vault(
        habitat_data, OUT_DIR / "vault_hk_habitat.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_tw_ferns.enc"] = encrypt_json_to_vault(
        tw_ferns_data, OUT_DIR / "vault_tw_ferns.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_tw_fern_drawings.enc"] = encrypt_json_to_vault(
        tw_drawings_data, OUT_DIR / "vault_tw_fern_drawings.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_botany_ferns_imgs.enc"] = encrypt_json_to_vault(
        ferns_surv_imgs, OUT_DIR / "vault_botany_ferns_imgs.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_hk_insects.enc"] = encrypt_json_to_vault(
        hk_insects_data, OUT_DIR / "vault_hk_insects.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_floral_diagrams.enc"] = encrypt_json_to_vault(
        floral_diagrams_data, OUT_DIR / "vault_floral_diagrams.enc", vault_enc_key, vault_mac_key, vault_salt
    )
    sizes["vault_floral_imgs.enc"] = encrypt_json_to_vault(
        floral_imgs_data, OUT_DIR / "vault_floral_imgs.enc", vault_enc_key, vault_mac_key, vault_salt
    )

    chunk_files = []
    for ci, ch in enumerate(pub_species_chunks):
        fname = f"species_chunks/sp_{ci}.json"
        sizes[fname] = dump_json(OUT_DIR / fname, ch)
        chunk_files.append(f"data/{fname}")

    pub_hk_fams = [f for f in pub_families_index if f["hk"]]
    pub_hk_gens = [g for g in pub_genera_index if g["hk"]]
    pub_hk_sps = [s for s in pub_species_index if s["hk"]]

    meta = {
        "appVersion": "3.22.0",
        "version": time.strftime("%Y%m%d.%H%M%S"),
        "stats": {
            "hkFamilies": len(pub_hk_fams),
            "hkFamiliesBoth": sum(1 for f in pub_hk_fams if f["src"] == "both"),
            "hkGenera": len(pub_hk_gens),
            "hkGeneraBoth": sum(1 for g in pub_hk_gens if g["src"] == "both"),
            "hkSpecies": len(pub_hk_sps),
            "hkSpeciesBoth": sum(1 for s in pub_hk_sps if s["src"] == "both"),
            "hkFerns": sum(1 for s in pub_hk_sps if s["fern"]),
            "hkIllus": sum(1 for s in pub_hk_sps if s["img"]),
            "szOnlySpecies": sz_only_count,
            "totalTraits": len(pub_traits_out),
            "indumentumTypes": len(pub_indumentum_out),
            "s2tChars": len(s2t_data["chars"]),
            "repairedPlantTypes": repaired_pt_count,
            "apg4ChangedFamilies": sum(1 for r in pub_apg4_rows if r["status"] != "same"),
            "cuhkVerifiedSpecies": sum(1 for ch in pub_species_chunks for sd in ch.values() if sd.get("cuhkUrl")),
            "mnemonicFamilies": sum(1 for v in pub_family_guides["families"].values() if v.get("classicVerse") or v.get("poem")),
        },
        "offlineAssets": [
            "data/meta.json",
            "data/index.json",
            "data/traits.json",
            "data/s2t.json",
            "data/top_keys.json",
            "data/family_guides.json",
            "data/apg4_map.json",
            "data/vault_check.enc",
            "data/vault_kfbg.enc",
            "data/vault_en_dict.enc",
            "data/vault_latin_dict.enc",
            "data/vault_hktrees.enc",
            "data/vault_cn_flora.enc",
            "data/vault_mabberley.enc",
            "data/vault_botany.enc",
            "data/vault_hknat.enc",
            "data/vault_hk_classics.enc",
            "data/vault_kubitzki.enc",
            "data/vault_hk_outdoor.enc",
            "data/vault_hk_habitat.enc",
            "data/vault_tw_ferns.enc",
            "data/vault_tw_fern_drawings.enc",
            "data/vault_botany_ferns_imgs.enc",
            "data/vault_hk_insects.enc",
            "data/vault_floral_diagrams.enc",
            "data/vault_floral_imgs.enc",
            "data/families.json",
            "data/genera.json",
            *chunk_files,
        ],
    }
    sizes["meta.json"] = dump_json(OUT_DIR / "meta.json", meta)

    dt = time.time() - t0
    print(f"[7/7] Build complete in {dt:.2f}s!")
    print("--- Summary Stats ---")
    for k, v in meta["stats"].items():
        print(f"  {k:22s}: {v}")
    print(f"  FOSZ Species Matches  : Tier1(full)={matched_tier1}, Tier2(bi)={matched_tier2}, Tier3(syn)={matched_tier3} => Total={matched_tier1+matched_tier2+matched_tier3}")
    print("--- Output Sizes ---")
    total_bytes = sum(sizes.values())
    for k, sz in sizes.items():
        print(f"  {k:28s}: {sz / 1024:7.1f} KB")
    print(f"  {'TOTAL':28s}: {total_bytes / (1024*1024):7.2f} MB")


if __name__ == "__main__":
    main()
