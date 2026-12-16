"""
KFBG Flora of Hong Kong — Pteridophyta (2003) Parser & OCR Cleaner
===================================================================
Parses the read-only Reference/KFBG蕨類植物門.md (Lee, Chau & Wu, 2003,
Kadoorie Farm & Botanic Garden: 47 families, 96 genera, ~242 native/recorded
Hong Kong fern species & varieties, 58-couplet Family Key, 19 Genus Keys,
and 60 Species Keys) into structured data ready for build_data.py.

Design principles:
  - Read-only input: NEVER modifies Reference/KFBG蕨類植物門.md.
  - Surgical OCR cleanup: only fixes verified systematic OCR garbles
    (e.g., 蕨 misread in known fern family/genus/morphology terms, 匍匐, 孢子囊,
    楔形, 簇生, etc.) while preserving original scientific meaning 100%.
  - Deterministic indented dichotomous key parsing: converts KFBG's indented
    Chinese keys into interactive stepper + table couplets with verified `next`
    pointers and taxon target IDs.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# Canonical 47 families in Ching (1978) sequence from KFBG (2003)
KFBG_FAMILIES_META: list[tuple[int, str, str]] = [
    (1, "Psilotaceae", "松葉蕨科"),
    (2, "Huperziaceae", "石杉科"),
    (3, "Lycopodiaceae", "石松科"),
    (4, "Selaginellaceae", "卷柏科"),
    (5, "Equisetaceae", "木賊科"),
    (6, "Ophioglossaceae", "瓶爾小草科"),
    (7, "Angiopteridaceae", "蓮座蕨科"),
    (8, "Osmundaceae", "紫萁科"),
    (9, "Plagiogyriaceae", "瘤足蕨科"),
    (10, "Gleicheniaceae", "裡白科"),
    (11, "Lygodiaceae", "海金沙科"),
    (12, "Hymenophyllaceae", "膜蕨科"),
    (13, "Dicksoniaceae", "蚌殼蕨科"),
    (14, "Cyatheaceae", "桫欏科"),
    (15, "Monachosoraceae", "稀子蕨科"),
    (16, "Dennstaedtiaceae", "碗蕨科"),
    (17, "Lindsaeaceae", "鱗始蕨科"),
    (18, "Hypolepidaceae", "姬蕨科"),
    (19, "Pteridiaceae", "蕨科"),
    (20, "Pteridaceae", "鳳尾蕨科"),
    (21, "Acrostichaceae", "鹵蕨科"),
    (22, "Stenochlaenaceae", "光葉藤蕨科"),
    (23, "Sinopteridaceae", "中國蕨科"),
    (24, "Adiantaceae", "鐵線蕨科"),
    (25, "Parkeriaceae", "水蕨科"),
    (26, "Hemionitidaceae", "裸子蕨科"),
    (27, "Vittariaceae", "書帶蕨科"),
    (28, "Athyriaceae", "蹄蓋蕨科"),
    (29, "Thelypteridaceae", "金星蕨科"),
    (30, "Aspleniaceae", "鐵角蕨科"),
    (31, "Blechnaceae", "烏毛蕨科"),
    (32, "Dryopteridaceae", "鱗毛蕨科"),
    (33, "Aspidiaceae", "叉蕨科"),
    (34, "Bolbitidaceae", "實蕨科"),
    (35, "Lomariopsidaceae", "藤蕨科"),
    (36, "Elaphoglossaceae", "舌蕨科"),
    (37, "Nephrolepidaceae", "腎蕨科"),
    (38, "Oleandraceae", "蓧蕨科"),
    (39, "Davalliaceae", "骨碎補科"),
    (40, "Polypodiaceae", "水龍骨科"),
    (41, "Drynariaceae", "槲蕨科"),
    (42, "Platyceriaceae", "鹿角蕨科"),
    (43, "Grammitidaceae", "禾葉蕨科"),
    (44, "Loxogrammaceae", "劍蕨科"),
    (45, "Marsileaceae", "蘋科"),
    (46, "Salviniaceae", "槐葉蘋科"),
    (47, "Azollaceae", "滿江紅科"),
]

FAM_BY_NUM = {n: (sci, zh) for n, sci, zh in KFBG_FAMILIES_META}
FAM_BY_SCI = {sci.lower(): (n, sci, zh) for n, sci, zh in KFBG_FAMILIES_META}

# Verified systematic OCR substitutions (Simplified Chinese, applied before S2T)
OCR_EXACT_FIXES: list[tuple[str, str]] = [
    # Frequent botanical terms misread by OCR in KFBG scan
    ("他子囊", "孢子囊"),
    ("跑子囊", "孢子囊"),
    ("他子果", "孢子果"),
    ("他子异型", "孢子异型"),
    ("他子同型", "孢子同型"),
    ("孢子囊础", "孢子囊穗"),
    ("德状孢子囊穗", "穗状孢子囊穗"),
    ("孢子囊群有盖", "孢子囊群有盖"),
    ("雲包", "囊苞"),
    ("囊包", "囊苞"),
    ("旬l", "匍匐"),
    ("旬ω", "匍匐"),
    ("旬匆", "匍匐"),
    ("甸l", "匍匐"),
    ("甸匆", "匍匐"),
    ("彻氮", "匍匐"),
    ("间l地面", "匍匐地面"),
    ("基部模形", "基部楔形"),
    ("模形", "楔形"),
    ("叶族生", "叶簇生"),
    ("茎族生", "茎簇生"),
    ("茎短而族生", "茎短而簇生"),
    ("近生或族生", "近生或簇生"),
    ("通常从生", "通常丛生"),
    ("四入成纵沟", "凹入成纵沟"),
    ("略四陷", "略凹陷"),
    ("四陷", "凹陷"),
    ("维管東", "维管束"),
    ("项生", "顶生"),
    ("枝项", "枝顶"),
    ("C壳形", "贝壳形"),
    ("早生植物", "旱生植物"),
    ("非早生植物", "非旱生植物"),
    ("干早时", "干旱时"),
    ("早地植物", "旱地植物"),
    ("复園维状", "复圆锥状"),
    ("桶圆形", "椭圆形"),
    ("楠圆形", "椭圆形"),
    ("楠圆披针形", "椭圆披针形"),
    ("于后", "干后"),
    ("禾杆色", "禾秆色"),
    ("禾科色", "禾秆色"),
    ("禾释色", "禾秆色"),
    ("相状茎", "根状茎"),
    ("根状案", "根状茎"),
    ("拨针形", "披针形"),
    ("被针形", "披针形"),
    ("纵沟校", "纵沟棱"),
    ("沟遭", "沟槽"),
    ("楼脊", "棱脊"),
    ("馆齿状", "锯齿状"),
    ("顶端纯或微凹", "顶端钝或微凹"),
    ("O果状", "蒴果状"),
    ("松叶w试", "松叶蕨甙"),
    ("菜黄花序", "葇荑花序"),
    ("呈现y蚀", "呈啮蚀"),
    ("呈y蚀", "呈啮蚀"),
    ("有y蚀", "有啮蚀"),
    ("具y蚀", "具啮蚀"),
    ("阔l形", "阔楔形"),
    ("部l形", "部楔形"),
    ("端l头", "端钝头"),
    ("端l圆", "端钝圆"),
    ("端b圆", "端钝圆"),
    ("高达 Im", "高达 1m"),
    ("长约 Imm", "长约 1mm"),
    ("有 9 个浮2", "有 9 个浮膘"),
    ("泡胶块", "泡胶块"),
    ("紫其科", "紫萁科"),
    ("紫其属", "紫萁属"),
    ("芒其属", "芒萁属"),
    ("铁芒其", "铁芒萁"),
    ("假芒其", "假芒萁"),
    ("金星荻科", "金星蕨科"),
    ("金星藍科", "金星蕨科"),
    ("风尾", "凤尾"),
    ("鳞毛颤科", "鳞毛蕨科"),
    ("乌毛膜科", "乌毛蕨科"),
    ("书带藤科", "书带蕨科"),
    ("売藤科", "蚌壳蕨科"),
    ("売科", "蚌壳蕨科"),
    ("克彦科", "蚌壳蕨科"),
    ("瞬始談科", "鳞始蕨科"),
    ("始科", "鳞始蕨科"),
    ("碗藥科", "碗蕨科"),
    ("稀子意科", "稀子蕨科"),
    ("稀子彦科", "稀子蕨科"),
    ("稀子藥科", "稀子蕨科"),
    ("稀子属", "稀子蕨属"),
    ("稀子X", "稀子蕨"),
    ("光叶藤藥科", "光叶藤蕨科"),
    ("光叶藤談科", "光叶藤蕨科"),
    ("光叶藤彦科", "光叶藤蕨科"),
    ("瘤足廣科", "瘤足蕨科"),
    ("瘤足藥科", "瘤足蕨科"),
    ("瘤足科", "瘤足蕨科"),
    ("簡足属", "瘤足蕨属"),
    ("莲座廣科", "莲座蕨科"),
    ("莲座募科", "莲座蕨科"),
    ("莲座科", "莲座蕨科"),
    ("莲座属", "莲座蕨属"),
    ("松叶X科", "松叶蕨科"),
    ("松叶w科", "松叶蕨科"),
    ("松叶彦科", "松叶蕨科"),
    ("松叶蔵属", "松叶蕨属"),
    ("松叶科", "松叶蕨科"),
    ("铁线藥科", "铁线蕨科"),
    ("铁线X科", "铁线蕨科"),
    ("团羽铁线意", "团羽铁线蕨"),
    ("铁角彦科", "铁角蕨科"),
    ("铁角科", "铁角蕨科"),
    ("蹄盖6科", "蹄盖蕨科"),
    ("蹄盖x科", "蹄盖蕨科"),
    ("蹄盖科", "蹄盖蕨科"),
    ("仮路盖萩属", "假蹄盖蕨属"),
    ("毛子廣属", "毛轴线盖蕨属"),
    ("菜蔵属", "菜蕨属"),
    ("乌毛廣科", "乌毛蕨科"),
    ("乌毛嚴科", "乌毛蕨科"),
    ("乌毛科", "乌毛蕨科"),
    ("鹿角嚴科", "鹿角蕨科"),
    ("鹿角科", "鹿角蕨科"),
    ("禾叶彦科", "禾叶蕨科"),
    ("禾叶科", "禾叶蕨科"),
    ("剑廣科", "剑蕨科"),
    ("剑彦科", "剑蕨科"),
    ("古意科", "舌蕨科"),
    ("舌科", "舌蕨科"),
    ("实彦科", "实蕨科"),
    ("实際科", "实蕨科"),
    ("实科", "实蕨科"),
    ("藤科", "藤蕨科"),
    ("网藤藥科", "藤蕨科"),
    ("腎蔵科", "肾蕨科"),
    ("条藏科", "蓧蕨科"),
    ("条科", "蓧蕨科"),
    ("又6科", "叉蕨科"),
    ("又科", "叉蕨科"),
    ("叉科", "叉蕨科"),
    ("水彦科", "水蕨科"),
    ("裸子彦科", "裸子蕨科"),
    ("裸子科", "裸子蕨科"),
    ("中国科", "中国蕨科"),
    ("中国際科", "中国蕨科"),
    ("南科", "卤蕨科"),
    ("廣科", "蕨科"),
    ("姫科", "姬蕨科"),
    ("膜藏科", "膜蕨科"),
    ("膜科", "膜蕨科"),
    ("簡科", "瓶尔小草科"),
    ("箭科", "瓶尔小草科"),
    ("箭属", "瓶尔小草属"),
    ("棚科", "槲蕨科"),
    ("棚叶形", "槲叶形"),
    ("碎米w", "碎米蕨"),
    ("碎米6", "碎米蕨"),
    ("碎米’", "碎米蕨"),
    ("普通针毛蔵", "普通针毛蕨"),
    ("双盖属", "双盖蕨属"),
    ("金星属", "金星蕨属"),
    ("针毛属", "针毛蕨属"),
    ("星毛属", "星毛蕨属"),
    ("新月属", "新月蕨属"),
    ("圣属", "圣蕨属"),
    ("灯草属", "灯笼草属"),
    # Latin OCR typos
    ("Lyeopodiastrum", "Lycopodiastrum"),
    ("Cyytomium", "Cyrtomium"),
    ("Psilonum", "Psilotum"),
    ("Hupercia", "Huperzia"),
    ("Kunzc", "Kunze"),
    ("Hoffim.", "Hoffm."),
    ("Lygopodium", "Lycopodium"),
    ("Poudium revolutum", "Pteridium revolutum"),
]

# Contextual regex fixes for `蕨` misread as ASCII w/x/V/X/6 inside Chinese phrases
OCR_REGEX_FIXES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"([观赏陆树藤水膜石铁鳞金叉碗姬蹄剑舌实肾条禾槲鹿碎毛角耳尾盖脉筒扇穗囊肠松])(?:[wxVX6])(?=[类科属的与或及在相为似，。、；\s])"), r"\1蕨"),
    (re.compile(r"(一般|大型|中小型|树状|小型|常见|香港|中国|现代|栽培|原生|水生|土生|附生|攀援|缠绕)(?:[wxVX6])类"), r"\1蕨类"),
    (re.compile(r"(?:[wxVX6])类植物"), "蕨类植物"),
    (re.compile(r"(?<![A-Za-z])([一-龥])[wxVX](类)"), r"\1蕨\2"),
    (re.compile(r"([一-龥])[wxVX](属|科)"), r"\1蕨\2"),
    (re.compile(r"（次\s*\d+\s*项见第\s*\d+\s*页）|\(次\s*\d+\s*项见第\s*\d+\s*页\)"), ""),
    (re.compile(r"\s{2,}"), " "),
]

PAGE_BREAK_RX = re.compile(r"^\{\d+\}-{5,}$")


def clean_kfbg_ocr(text: str) -> str:
    if not text:
        return ""
    s = text.replace("\u3000", " ").replace("\r\n", "\n").replace("\r", "\n")
    for bad, good in OCR_EXACT_FIXES:
        if bad in s:
            s = s.replace(bad, good)
    for rx, rep in OCR_REGEX_FIXES:
        s = rx.sub(rep, s)
    # Fix accidental spaces around Chinese punctuation
    s = re.sub(r"([\u4e00-\u9fff])\s+([\u4e00-\u9fff])", r"\1\2", s)
    s = re.sub(r"\s+([，。；：、）])", r"\1", s)
    s = re.sub(r"([（])\s+", r"\1", s)
    return s.strip()


def _strip_plates_and_pages(block_lines: list[str]) -> list[str]:
    """Remove {page}--- markers, markdown plate tables | 图版 ... |, and bare 圖版 lines."""
    out: list[str] = []
    in_table = False
    for raw in block_lines:
        s = raw.strip()
        if not s:
            in_table = False
            out.append("")
            continue
        if PAGE_BREAK_RX.match(s):
            in_table = False
            continue
        if s.startswith("|") and s.endswith("|"):
            in_table = True
            continue
        if in_table and re.match(r"^[\|\-\s:]+$", s):
            continue
        in_table = False
        # Skip standalone plate caption paragraphs like "图版 12. 1-3..." or "◦ 1-5. 深绿卷柏..."
        if re.match(r"^(?:##\s*)?图版\s*\d+\s*[\.。]", s) or re.match(r"^[◦•]\s*\d+\s*[-–—]\s*\d+\.", s):
            continue
        if s.startswith("* 分布后加注名称缩写") or s.startswith("本书收载的栽培种，均以香港各标本馆"):
            continue
        out.append(s)
    return out


def _norm_key_sci(text: str) -> str:
    return re.sub(r"[^a-z]", "", (text or "").lower())


# ---------------------------------------------------------------------------
# 1. Generic Indented Dichotomous Key Parser (used for Family, Genus & Species keys)
# ---------------------------------------------------------------------------
def parse_indented_kfbg_key(
    raw_lines: list[str],
    level: str,  # 'family' | 'genus' | 'species'
    genus_name: str = "",
) -> list[dict[str, Any]]:
    """
    Parses a KFBG indented dichotomous key block into ordered couplet leads:
      [{ "step": "1", "text": "...", "to": "...", "targetSci": "...", "targetNum": 5, "next": "2" }, ...]
    Handles OCR wrapping where multiple leads share one line OR one lead spans multiple lines.
    """
    cleaned_lines = []
    for raw in raw_lines:
        s = raw.strip()
        if not s or PAGE_BREAK_RX.match(s) or s.startswith("|"):
            continue
        s = re.sub(r"^##\s*", "", s)
        cleaned_lines.append(s)

    joined = " ".join(cleaned_lines)
    joined = clean_kfbg_ocr(joined)
    # Remove print page cross-refs like (次 9 项见第 10 页)
    joined = re.sub(r"[（(]\s*次\s*\d+\s*项见第\s*\d+\s*页\s*[）)]", "", joined)
    # Fix OCR broken line between number & family name like "14. 35.植物体不同于上述... 科 Cyatheaceae"
    joined = re.sub(
        r"(\.\.\s*\.?\s*14\.)\s*(35\.[^。]+。)\s*科\s*Cyatheaceae",
        r"\1 桫椤科 Cyatheaceae \2",
        joined,
    )
    # Fix OCR broken line at step 28/41: "28.孢子囊群线形。 叶轴的互通.. .28. 蹄盖蕨科 Athyriaceae"
    joined = re.sub(
        r"其纵沟与\s*28\.孢子囊群线形。\s*叶轴的互通(\.\.\s*\.?28\.\s*蹄盖蕨科\s*Athyriaceae)",
        r"其纵沟与叶轴的互通\1 28.孢子囊群线形。",
        joined,
    )

    # Insert delimiter before every couplet lead start: `(^|[\s。；]|(?:aceae|[\u4e00-\u9fff])\s+)(\d{1,2})\.\s*(?=[\u4e00-\u9fff])`
    # Careful NOT to split terminal targets like `..5. 木贼科 Equisetaceae` or `..2-1. 石杉属` or `...1. 蛇足石杉`
    # Strategy: protect target markers `\.{2,}\s*\d+(?:-\d+)?\.` first!
    token_rx = re.compile(
        r"(?<!\.)(?<!\d)(?<!-)(?:^|(?<=[\s。；A-Za-z\)\]]))(\d{1,2})\.\s*(?=[\u4e00-\u9fff（(])"
    )

    # First identify all target tails (`..` or `...` followed by target taxon) so we don't split inside them
    # Normalize dotted leaders: `. ..`, `.. .`, `...`, `..` -> ` ||TARGET|| ` when followed by a taxon
    if level == "family":
        lead_rx = re.compile(
            r"(?:(?<=^)|(?<=[。；\s])|(?<=aceae)|(?<=eae))\s*(\d{1,2})\.\s*(?=[\u4e00-\u9fff（(])"
        )
    else:
        lead_rx = re.compile(
            r"(?:(?<=^)|(?<=[。；\s])|(?<=[A-Za-z\.]))\s*(\d{1,2})\.\s*(?=[\u4e00-\u9fff（(])"
        )

    # Mark target tails first so numbers inside targets (e.g., `..5. 木贼科` or `...1. 蛇足石杉`) are protected!
    def _protect_targets(txt: str) -> str:
        # Family targets: `.. 5. xxx Equisetaceae` or `14. 桫椤科 Cyatheaceae`
        if level == "family":
            txt = re.sub(
                r"(?:\.{2,}|\.\s+\.+)\s*(\d{1,2})\.\s*([^\d]{0,20}?[A-Z][a-z]+aceae)\b",
                lambda m: f" <<<TGT:{m.group(1)}|{m.group(2).strip()}>>> ",
                txt,
            )
            # Also catch `. 21. xxx Acrostichaceae` or `...33. 叉蕨科 Aspidiaceae` or `36. 舌蕨科 Elaphoglossaceae`
            txt = re.sub(
                r"(?:\.+|\s)\s*(\d{1,2})\.\s*([^。]{0,18}?[A-Z][a-z]+aceae)\b",
                lambda m: f" <<<TGT:{m.group(1)}|{m.group(2).strip()}>>> ",
                txt,
            )
        elif level == "genus":
            # Genus targets: `..2-1. 石杉属 Huperzia Bernh.` or `..29-2. 针毛蕨属 Macrothelypteris (H. Ito) Ching`
            txt = re.sub(
                r"(?:\.{2,}|\.\s+\.+|\.\s*)\s*(\d{1,2}\s*[-–—]\s*\d{1,2})\.\s*([^。；]{1,75}?[A-Z][a-z]{2,}(?:\s+(?:ex|et|emend\.|in|\([A-Za-z\.\s]+\)|[A-Z][A-Za-z\.\-]+)){0,5})",
                lambda m: f" <<<TGT:{m.group(1).replace(' ', '')}|{m.group(2).strip()}>>> ",
                txt,
            )
        else:
            # Species targets: `...1. 蛇足石杉 H. serrata (Thunb.) Trev.` or `.1. 华南海金沙L. conforme C. Chr.`
            g_abbr = (genus_name[0] + r"\.?") if genus_name else r"[A-Z]\."
            g_full = re.escape(genus_name) if genus_name else r"[A-Z][a-z]+"
            sp_pat = (
                rf"(?:\.{{2,}}|\.\s+\.+|\.\s*)\s*(\d{{1,2}}[a-z]?)\.\s*"
                rf"([^。；]{{0,35}}?(?:(?:{g_full}|{g_abbr})\s*[a-z][a-z\-]+(?:\s+(?:var\.|subsp\.|f\.)\s+[a-z][a-z\-]+)?)"
                rf"(?:\s+(?:ex|et|in|\([A-Za-z\.\s&\-]+\)|[A-Z][A-Za-z\.\-&]+)){{0,6}})"
            )
            txt = re.sub(sp_pat, lambda m: f" <<<TGT:{m.group(1)}|{m.group(2).strip()}>>> ", txt)
        return txt

    protected = _protect_targets(joined)

    # Split into leads at valid couplet numbers
    # A valid couplet number appears at start, or after `>>>`, or after `。`
    split_rx = re.compile(r"(?:^|(?<=>>>)|(?<=。))\s*(\d{1,2})\.\s*(?=[^\d\.])")
    matches = list(split_rx.finditer(protected))
    if not matches:
        return []

    raw_leads: list[dict[str, Any]] = []
    for idx, m in enumerate(matches):
        step_num = m.group(1)
        s_start = m.end()
        s_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(protected)
        chunk = protected[s_start:s_end].strip()
        if not chunk:
            continue

        # Check if chunk contains a protected target <<<TGT:num|label>>>
        tgt_m = re.search(r"<<<TGT:([^|]+)\|([^>]+)>>>", chunk)
        to_str = ""
        target_num = ""
        target_sci = ""
        if tgt_m:
            target_num = tgt_m.group(1).strip()
            to_str = tgt_m.group(2).strip().rstrip(".")
            desc = chunk[: tgt_m.start()].strip().rstrip(".。 ")
            # Extract clean Latin scientific name from to_str
            if level == "family":
                fm = re.search(r"\b([A-Z][a-z]+aceae)\b", to_str)
                if fm:
                    target_sci = fm.group(1)
                    if target_sci.lower() in FAM_BY_SCI:
                        fnum, fsci, fzh = FAM_BY_SCI[target_sci.lower()]
                        to_str = f"{fzh} {fsci}"
            elif level == "genus":
                gm = re.search(r"\b([A-Z][a-z]{2,})\b", to_str)
                if gm:
                    target_sci = gm.group(1)
            else:
                # Species: expand abbreviated genus `H. serrata` or `L.conforme` -> `Huperzia serrata`
                sm = re.search(r"([A-Z][a-z]*\.)\s*([a-z][a-z\-]+(?:\s+(?:var\.|subsp\.|f\.)\s+[a-z][a-z\-]+)?)", to_str)
                if not sm:
                    sm = re.search(r"\b([A-Z][a-z]{2,})\s+([a-z][a-z\-]+(?:\s+(?:var\.|subsp\.|f\.)\s+[a-z][a-z\-]+)?)", to_str)
                if sm:
                    g_part, ep_part = sm.group(1), sm.group(2)
                    if genus_name and (len(g_part) <= 2 or g_part.endswith(".")):
                        target_sci = f"{genus_name} {ep_part}"
                    else:
                        target_sci = f"{g_part.rstrip('.')} {ep_part}"
        else:
            desc = chunk.strip()

        desc = re.sub(r"\.{2,}$", "", desc).strip()
        if desc and not desc.endswith(("。", "；", "：", "）", ")")):
            desc += "。"

        raw_leads.append({
            "step": step_num,
            "text": desc,
            "to": to_str,
            "targetNum": target_num,
            "targetSci": target_sci,
            "next": "",
        })

    # Assign `next` step deterministically for indented keys:
    # For any non-terminal lead (no `to`), its `next` is the step of the immediately following lead!
    for i, lead in enumerate(raw_leads):
        if not lead["to"] and i + 1 < len(raw_leads):
            nxt_step = raw_leads[i + 1]["step"]
            if nxt_step != lead["step"]:
                lead["next"] = nxt_step

    return raw_leads


# ---------------------------------------------------------------------------
# 2. Full Book Parser: Top Family Key + 47 Families + 96 Genera + ~242 Species
# ---------------------------------------------------------------------------
def parse_kfbg_ferns(md_path: Path) -> dict[str, Any]:
    lines = md_path.read_text(encoding="utf-8").splitlines()

    # --- A. Top-level 58-couplet Fern Family Key (lines 208..370) ---
    key_start = next((i for i in range(180, 380) if "分科检索表" in lines[i]), 207)
    key_end = next((i for i in range(key_start + 1, 400) if "科属各论" in lines[i]), 370)
    family_key_leads = parse_indented_kfbg_key(lines[key_start + 1 : key_end], level="family")

    # Convert family_key_leads into `top_keys.json` couplet format (`step: "1a"/"1b"`)
    seen_step_cnt: dict[str, int] = {}
    top_fern_couplets: list[dict[str, Any]] = []
    for lead in family_key_leads:
        base = lead["step"]
        seen_step_cnt[base] = seen_step_cnt.get(base, 0) + 1
        suffix = "a" if seen_step_cnt[base] == 1 else "b"
        item: dict[str, Any] = {
            "step": f"{base}{suffix}",
            "zh": lead["text"],
            "en": "",  # KFBG 2003 key is Chinese-only; keep honest without fabricating English
        }
        if lead["targetSci"]:
            item["targetFamily"] = f"F_{lead['targetSci'].lower()}"
            item["toZh"] = lead["to"]
            item["toEn"] = lead["targetSci"]
        elif lead["next"]:
            item["next"] = lead["next"]
        top_fern_couplets.append(item)

    # --- B. Locate all 47 family boundaries (lines 370..7515) ---
    body_end = next((i for i in range(7480, len(lines)) if lines[i].strip() == "彩"), 7514)
    fam_bounds: list[tuple[int, str, str, int, int]] = []
    cur = key_end
    starts: list[tuple[int, str, str, int]] = []
    for fnum, fsci, fzh in KFBG_FAMILIES_META:
        found = None
        for i in range(cur, body_end):
            l = lines[i].strip()
            if re.search(rf"\b{fsci}\b", l) and (l.startswith("##") or "、" in l or l.endswith(fsci) or l.endswith(fsci + ".")):
                found = i
                cur = i + 1
                break
        if found is not None:
            starts.append((fnum, fsci, fzh, found))

    for idx_f, (fnum, fsci, fzh, s_i) in enumerate(starts):
        e_i = starts[idx_f + 1][3] if idx_f + 1 < len(starts) else body_end
        fam_bounds.append((fnum, fsci, fzh, s_i, e_i))

    families_out: dict[str, dict[str, Any]] = {}
    genera_out: dict[str, dict[str, Any]] = {}
    species_out: list[dict[str, Any]] = []

    for fnum, fsci, fzh, f_start, f_end in fam_bounds:
        f_lines = lines[f_start + 1 : f_end]

        # Locate all genus starts inside this family
        gen_hits: list[tuple[int, str, str, str]] = []  # (rel_idx, code, zh_raw, latin_sci)
        for rel_i, raw in enumerate(f_lines):
            s = raw.strip()
            # Standard header: `## 10-2. 里白属 Diplopterygium (Diels) Nakai` or `2-1. F` + next line `## Huperzia Bernh.`
            m = re.match(rf"^(?:##\s*)?{fnum}\s*[-–—]\s*(\d+)\s*[\.、：:．]?\s*(.*)$", s)
            if m:
                code = f"{fnum}-{m.group(1)}"
                rest = m.group(2).strip()
                # Check if Latin genus is on this line or next 1-3 lines
                combined = rest
                consume_end = rel_i
                if not re.search(r"\b[A-Z][a-z]{2,}\b", combined):
                    for j in range(rel_i + 1, min(rel_i + 5, len(f_lines))):
                        nxt = f_lines[j].strip()
                        if not nxt or PAGE_BREAK_RX.match(nxt):
                            continue
                        nxt_clean = re.sub(r"^##\s*", "", nxt)
                        if re.search(r"\b[A-Z][a-z]{2,}\b", nxt_clean):
                            combined = (combined + " " + nxt_clean).strip()
                            consume_end = j
                            break
                        else:
                            break
                # Avoid matching inside a 分属检索表 line (key lines start with `1.` or `..`)
                gm = re.search(r"\b([A-Z][a-z]{2,})\b", combined)
                if gm:
                    gsci = clean_kfbg_ocr(gm.group(1))
                    zh_part = clean_kfbg_ocr(combined[: gm.start()].strip())
                    gen_hits.append((rel_i, consume_end, code, zh_part, gsci))

        # Special recovery for the 2 OCR-dropped genus headers in families 28 & 29:
        # 28-2 Monomelangium Hayata and 29-2 Macrothelypteris (H. Ito) Ching
        found_gscis = {x[4].lower() for x in gen_hits}
        if fnum == 28 and "monomelangium" not in found_gscis:
            for rel_i, raw in enumerate(f_lines):
                if "Monomelangium pullingeri" in raw and "in Journ." in raw:
                    # Walk back to the line right after page break `{108}----` where genus desc starts
                    g_start = max(0, rel_i - 4)
                    for k in range(rel_i - 1, max(0, rel_i - 12), -1):
                        if PAGE_BREAK_RX.match(f_lines[k].strip()):
                            g_start = k
                            break
                    gen_hits.append((g_start, g_start, "28-2", "毛轴线盖蕨属", "Monomelangium"))
                    break
        if fnum == 29 and "macrothelypteris" not in found_gscis:
            for rel_i, raw in enumerate(f_lines):
                if re.match(r"^##\s*Macrothelypteris\b", raw.strip()):
                    gen_hits.append((rel_i, rel_i, "29-2", "针毛蕨属", "Macrothelypteris"))
                    break

        gen_hits.sort(key=lambda x: x[0])

        # --- Family description & 分属检索表 ---
        fam_intro_end = gen_hits[0][0] if gen_hits else len(f_lines)
        fam_intro_lines = _strip_plates_and_pages(f_lines[:fam_intro_end])

        # Split fam_intro_lines at `分属检索表` if present
        gkey_idx = next((i for i, l in enumerate(fam_intro_lines) if "分属检索表" in l), None)
        if gkey_idx is not None:
            fam_desc_lines = fam_intro_lines[:gkey_idx]
            fam_key_lines = fam_intro_lines[gkey_idx + 1 :]
            fam_key_leads = parse_indented_kfbg_key(fam_key_lines, level="genus")
        else:
            fam_desc_lines = fam_intro_lines
            fam_key_leads = []

        fam_desc_text = clean_kfbg_ocr("\n".join(re.sub(r"^##\s*", "", l) for l in fam_desc_lines if l.strip()))
        families_out[fsci.lower()] = {
            "num": fnum,
            "sci": fsci,
            "zh": fzh,
            "descZh": fam_desc_text,
            "keyZh": fam_key_leads,
        }

        # --- Parse each Genus inside this Family ---
        for g_idx, (g_start, g_head_end, g_code, g_zh_hint, g_sci) in enumerate(gen_hits):
            g_end = gen_hits[g_idx + 1][0] if g_idx + 1 < len(gen_hits) else len(f_lines)
            g_lines = _strip_plates_and_pages(f_lines[g_head_end + 1 : g_end])

            # Locate all species blocks inside this genus!
            # Reliable species anchor: citation line starting with `<Genus> <epithet>` (or `<G>. <epithet>`)
            # containing publication year / author / `in ` / `Fl.` / `Sp. Pl.` / `Check List` / `Ferns`
            sp_anchors = _find_species_blocks(g_lines, g_sci)

            # Genus intro is everything before the first species block
            gen_intro_end = sp_anchors[0]["blockStart"] if sp_anchors else len(g_lines)
            gen_intro_lines = g_lines[:gen_intro_end]

            skey_idx = next((i for i, l in enumerate(gen_intro_lines) if "分种检索表" in l), None)
            if skey_idx is not None:
                gen_desc_lines = gen_intro_lines[:skey_idx]
                gen_key_lines = gen_intro_lines[skey_idx + 1 :]
                # Some genera have a taxonomic note paragraph right after the key before species 1
                # Exclude trailing prose paragraphs that don't start with couplet/target markers
                clean_k_lines = []
                for kl in gen_key_lines:
                    if not kl.strip():
                        continue
                    if re.match(r"^(?:对|在|本属|香港|我国|关于|注意)", kl.strip()) and not re.search(r"\.\.\s*\d", kl):
                        break
                    clean_k_lines.append(kl)
                gen_key_leads = parse_indented_kfbg_key(clean_k_lines, level="species", genus_name=g_sci)
            else:
                gen_desc_lines = gen_intro_lines
                gen_key_leads = []

            gen_desc_text = clean_kfbg_ocr("\n".join(re.sub(r"^##\s*", "", l) for l in gen_desc_lines if l.strip()))

            genera_out[g_sci.lower()] = {
                "code": g_code,
                "famSci": fsci,
                "sci": g_sci,
                "zh": g_zh_hint,
                "descZh": gen_desc_text,
                "keyZh": gen_key_leads,
            }

            # Parse each species block
            for sp_blk in sp_anchors:
                parsed_sp = _parse_species_block(sp_blk, fsci, g_sci)
                if parsed_sp:
                    species_out.append(parsed_sp)

        # For 1-genus families whose family intro only says "现存仅 1 属。" (e.g. Lygodiaceae, Hypolepidaceae),
        # append the sole genus description so the family page displays full morphology!
        if len(gen_hits) == 1 and len(fam_desc_text) < 25:
            sole_key = gen_hits[0][4].lower()
            sole_desc = genera_out.get(sole_key, {}).get("descZh", "")
            if sole_desc:
                families_out[fsci.lower()]["descZh"] = (fam_desc_text + "\n" + sole_desc).strip()

    return {
        "topFernKey": {
            "id": "ferns",
            "parent": "root",
            "titleZh": "香港蕨類植物分科檢索表（KFBG 2003 原誌 · 47 科）",
            "titleEn": "Key to Hong Kong Pteridophyta Families (KFBG Flora of Hong Kong, 2003 · 47 Families)",
            "descZh": "完整收錄嘉道理農場暨植物園《香港植物志・蕨類植物門》（李添進、周錦超、吳兆洪 2003）原書 58 對二分檢索表，由葉形、孢子囊群位置與囊群蓋構造逐步檢索全港 47 個蕨類科，並無縫接駁各科分屬與各屬分種檢索表。",
            "couplets": top_fern_couplets,
        },
        "families": families_out,
        "genera": genera_out,
        "species": species_out,
    }


def _find_species_blocks(g_lines: list[str], g_sci: str) -> list[dict[str, Any]]:
    """
    Identifies every main native/recorded species entry inside a genus section.
    Skips cultivated/doubtful short notes without truncating real numbered species that follow!
    """
    lines = g_lines

    cit_marker_rx = re.compile(
        r"\b(17|18|19|20)\d\d\b|in\s+[A-Z]|Sp\.|Fl\.|Syn\.|Check\s*List|Ferns|Mem\.|Bull\.|Acta|Journ\.|Bot\.|Kew|Handb\.|Prodr\.|Spec\.|Icon\.|Index|Pterid\.|Fil\.|Encycl\.|Rev\.|Gen\.|Epim\.|Tent\.|Cat\."
    )

    g_prefix = g_sci[:4]
    # Matches either start-of-line citation OR inline `9. 镰叶铁角蕨 ... Asplenium falcatum Lam. ...`
    cit_rx = re.compile(
        rf"^(?:##\s*)?(?P<pre>.*?\s+)?(?P<gen>{re.escape(g_prefix)}[A-Za-z\-]*)\s+(?P<ep>[a-z][a-z\-\u2013]+(?:\s+(?:var\.|subsp\.|f\.)\s+[a-z][a-z\-\u2013]+)?)\s+(?P<rest>[A-Z\(].*)$"
    )
    var_rx = re.compile(
        rf"^(?:##\s*)?(?P<pre>.*?\s+)?(?P<gen>{re.escape(g_sci[0])}\.)\s+(?P<ep>[a-z][a-z\-\u2013]+\s+var\.\s+[a-z][a-z\-\u2013]+)\s+(?P<rest>[A-Z\(].*)$"
    )

    def next_nonempty(idx: int) -> str:
        for j in range(idx + 1, min(len(lines), idx + 4)):
            if lines[j].strip():
                return lines[j].strip()
        return ""

    # Track whether we are inside a short cultivated/doubtful list (ends if a real full species citation starts)
    in_skip_list = False
    cands: list[tuple[int, str, str, str]] = []  # (cit_idx, sci_short, inline_pre, full_cit)

    for i, l in enumerate(lines):
        s = l.strip()
        if not s:
            continue
        if re.match(r"^(?:##\s*)?(?:香港(?:地区)?有?栽培(?:记录|记载)?的种|存疑种|附[：:]?\s*栽培种)", s):
            in_skip_list = True
            continue
        # Key lines never start a species entry
        if ".." in s or "分种检索表" in s:
            continue

        m = cit_rx.match(s)
        mv = None if m else var_rx.match(s)
        if m or mv:
            mm = m or mv
            pre = (mm.group("pre") or "").strip()
            ep = mm.group("ep").replace("\u2013", "-")
            rest = mm.group("rest")
            # Reject prose mentions (e.g. `与华南马尾杉形体相近的为...` or `本种形体酷似...`)
            if pre and (len(pre) > 75 or "。" in pre or "，" in pre or "形体" in pre or "近似" in pre or "相似" in pre):
                continue
            # Reject brief cultivated/doubtful 1-liners like `Asplenium attenuatum R. Br. 1881 (HK)` (no publication citation, only year/HK)
            lookahead = rest + " " + next_nonempty(i)
            has_pub = bool(re.search(r"in\s+[A-Z]|Sp\.|Fl\.|Syn\.|Check\s*List|Ferns|Mem\.|Bull\.|Acta|Journ\.|Kew|Handb\.|Prodr\.|Spec\.|Icon\.|Index|Pterid\.|Fil\.|Encycl\.|Rev\.|Gen\.|Epim\.|Tent\.|Cat\.|Ber\.|Nat\.|Bot\.|Pflanz|Ann\.|Abh\.|Beitr\.", lookahead))
            if not has_pub:
                continue

            # If we were in a cultivated/doubtful block, a full species citation exits it!
            in_skip_list = False

            # Check if immediately preceded by another taxonomic citation line (synonym, not a new species)
            prev_is_cit = False
            if not pre:
                for p in range(i - 1, max(-1, i - 6), -1):
                    ps = lines[p].strip()
                    if not ps:
                        continue
                    if re.search(r"[\u4e00-\u9fff]", ps):
                        prev_is_cit = False
                        break
                    if cit_marker_rx.search(ps):
                        prev_is_cit = True
                        break
                    # Short English common name wrap (e.g., "Rainbow Moss", "Giant Sword Fern") -> keep looking up!
                    if len(ps) <= 45 and re.match(r"^[A-Za-z'’\-\s,;]+$", ps):
                        continue
                    break

            if not prev_is_cit:
                sci_short = f"{g_sci} {ep}"
                cands.append((i, sci_short, pre, s))

    # For each candidate citation, walk back to capture Chinese title / 别名 / 英文名 / 图版 lines
    blocks: list[dict[str, Any]] = []
    for idx_c, (cit_i, sci_short, inline_pre, cit_line) in enumerate(cands):
        prev_cit = cands[idx_c - 1][0] if idx_c > 0 else -1
        head_start = cit_i
        if not inline_pre:
            for k in range(cit_i - 1, max(prev_cit, cit_i - 8), -1):
                ks = lines[k].strip()
                if not ks:
                    continue
                # HARD stops: key lines, previous species endings, genus stats, doubtful/cultivated lists
                if (
                    "分种检索表" in ks
                    or ".." in ks
                    or "存疑种" in ks
                    or "栽培" in ks
                    or "未见标本" in ks
                    or ks.startswith(("香港：", "香港:", "分布：", "分布:", "全草", "根状茎入药", "产于"))
                    or re.search(r"约\s*\d+\s*种|仅\s*\d+\s*种|香港(?:现)?(?:仅)?产\s*\d+\s*种", ks)
                    or (len(ks) > 65 and not any(w in ks for w in ("别名", "英文名", "图版", "彩图")))
                ):
                    break
                if (
                    re.match(r"^(?:##\s*)?\d+[a-z]?\.", ks)
                    or any(w in ks for w in ("别名", "英文名", "图版", "彩图", "变种"))
                    or (len(ks) <= 45 and re.search(r"[\u4e00-\u9fff]", ks) and "。" not in ks)
                    or (len(ks) <= 40 and re.match(r"^[A-Za-z'’\-\s,;]+$", ks))
                ):
                    head_start = k
                else:
                    break

        blocks.append({
            "blockStart": head_start,
            "citIdx": cit_i,
            "inlinePre": inline_pre,
            "sciShort": sci_short,
            "lines": lines,
        })

    # Attach blockEnd for each block, and trim trailing `香港有栽培记录的种` / `存疑种` from the last species!
    for idx_b, blk in enumerate(blocks):
        raw_end = blocks[idx_b + 1]["blockStart"] if idx_b + 1 < len(blocks) else len(lines)
        clean_end = raw_end
        for k in range(blk["citIdx"] + 1, raw_end):
            if re.match(r"^(?:##\s*)?(?:香港(?:地区)?有?栽培(?:记录|记载)?的种|存疑种|附[：:]?\s*栽培种)", lines[k].strip()):
                clean_end = k
                break
        blk["blockEnd"] = clean_end

    return blocks


def _parse_species_block(blk: dict[str, Any], fsci: str, g_sci: str) -> dict[str, Any] | None:
    lines = blk["lines"]
    b_start = blk["blockStart"]
    cit_i = blk["citIdx"]
    b_end = blk["blockEnd"]
    sci_short = blk["sciShort"]

    # 1. Header lines (b_start .. cit_i - 1, plus inline prefix if Chinese title was on the citation line)
    header_parts = [
        re.sub(r"^##\s*", "", lines[i].strip())
        for i in range(b_start, cit_i)
        if lines[i].strip()
    ]
    inline_pre = blk.get("inlinePre", "")
    if inline_pre:
        header_parts.append(inline_pre)
    header_raw = " ".join(header_parts)
    header_clean = clean_kfbg_ocr(header_raw)

    # Extract English name if present
    en_name = ""
    m_en = re.search(r"英文名[：:]\s*([A-Za-z][A-Za-z\s'\-,]+?)(?=\s*(?:图版|彩图|$))", header_clean)
    if m_en:
        en_name = m_en.group(1).strip().rstrip(",;.")

    # Extract aliases if present
    aliases = ""
    m_al = re.search(r"别名[：:]\s*([^图彩英]+?)(?=\s*(?:英文名|图版|彩图|$))", header_clean)
    if m_al:
        aliases = m_al.group(1).strip().rstrip("，、;；")

    # Extract Chinese species name (strip leading number, 别名, 英文名, 图版, 彩图)
    zh_name = re.split(r"别名|英文名|图版|彩图", header_clean)[0]
    zh_name = re.sub(r"^\d+[a-z]?\s*[\.、．]?\s*", "", zh_name).strip()
    zh_name = re.sub(r"（[^）]{1,12}）", "", zh_name).strip()  # strip source tag like (本草纲目)
    zh_name = zh_name.strip("-–—•·X ")

    # 2. Citation & Synonyms (starting at cit_i until first Chinese morphology paragraph)
    syn_lines: list[str] = []
    body_start = cit_i + 1
    for i in range(cit_i, b_end):
        s = lines[i].strip()
        if not s:
            continue
        # First paragraph with >= 8 Chinese chars (and not just a citation note) starts the Chinese description!
        zh_chars = len(re.findall(r"[\u4e00-\u9fff]", s))
        if i > cit_i and zh_chars >= 6 and not s.startswith(("Syn.", "var.", "auct.")):
            body_start = i
            break
        syn_lines.append(re.sub(r"^##\s*", "", s))
    else:
        body_start = b_end

    # Build full scientific name (with author) from first citation line
    first_cit = syn_lines[0] if syn_lines else sci_short
    if inline_pre and first_cit.startswith(inline_pre):
        first_cit = first_cit[len(inline_pre):].strip()
    # Trim at first publication token (`in `, `Prodr.`, `Fl.`, `Sp.`, `Syn.`, `Handb.`, `Mem.`, `;`)
    sci_full = re.split(r";|\bin\s+[A-Z]|\b(?:Sp\.|Fl\.|Syn\.|Prodr\.|Handb\.|Ferns|Spec\.|Icon\.|Check|Pterid\.|Fil\.|Bot\.)", first_cit)[0].strip().rstrip(",.")
    if not sci_full or len(sci_full) < len(sci_short):
        sci_full = sci_short

    # Synonyms are subsequent citation lines (starting with capital Latin binomial)
    synonyms: list[str] = []
    for sl in syn_lines[1:]:
        sm = re.match(r"^([A-Z][a-z\.]+(?:\s+[a-z][a-z\-]+)+(?:\s+(?:var\.|subsp\.|f\.)\s+[a-z][a-z\-]+)?(?:\s+[^;,]{1,40})?)", sl)
        if sm:
            syn_txt = re.split(r";|\bin\s+[A-Z]|\b(?:Sp\.|Fl\.|Syn\.|Prodr\.|Handb\.|Ferns|Spec\.|Check)", sm.group(1))[0].strip().rstrip(",.")
            if syn_txt and syn_txt not in synonyms and len(syn_txt) <= 80:
                synonyms.append(syn_txt)

    # 3. Body paragraphs: Morphology vs 香港： vs 分布： vs Uses/Notes
    morph_paras: list[str] = []
    hk_loc_paras: list[str] = []
    dist_paras: list[str] = []
    notes_paras: list[str] = []

    section = "morph"
    cur_buf: list[str] = []

    def flush_buf(sec: str):
        if not cur_buf:
            return
        joined_p = clean_kfbg_ocr(" ".join(cur_buf))
        if not joined_p:
            cur_buf.clear()
            return
        if sec == "morph":
            morph_paras.append(joined_p)
        elif sec == "hk":
            hk_loc_paras.append(joined_p)
        elif sec == "dist":
            dist_paras.append(joined_p)
        else:
            notes_paras.append(joined_p)
        cur_buf.clear()

    for i in range(body_start, b_end):
        s = re.sub(r"^##\s*", "", lines[i].strip())
        if not s:
            continue
        # Detect section transitions
        if re.match(r"^香港[：:]", s):
            flush_buf(section)
            section = "hk"
            cur_buf.append(s)
        elif re.match(r"^(?:布。)?分布[：:]", s):
            flush_buf(section)
            section = "dist"
            cur_buf.append(re.sub(r"^布。", "", s))
        elif section == "hk" and re.match(r"^(?:IBSC|HK|HKU|CUHK|KFBG|PE|K|E|\))", s):
            # Continuation of herbarium voucher codes like `(HK, HKU, CUHK, KFBG)`
            cur_buf.append(s)
        elif section in ("hk", "dist") and re.match(r"^(?:全草|根状茎|叶|本种|产于|与|在|其|据|国内|经过|Dunn|H\.|模式|可供|药用|民间|经济|用途)", s):
            flush_buf(section)
            section = "notes"
            cur_buf.append(s)
        elif section == "morph":
            # Keep morphology paragraphs joined cleanly (handle mid-sentence line wraps)
            if cur_buf and not cur_buf[-1].endswith(("。", "！", "？")):
                cur_buf.append(s)
            else:
                flush_buf(section)
                cur_buf.append(s)
        else:
            # Continuation of hk/dist/notes
            if section == "hk" and "分布：" in s:
                idx_d = s.index("分布：")
                cur_buf.append(s[:idx_d].strip())
                flush_buf("hk")
                section = "dist"
                cur_buf.append(s[idx_d:].strip())
            else:
                cur_buf.append(s)

    flush_buf(section)

    morph_zh = "\n".join(morph_paras).strip()
    hk_loc = " ".join(hk_loc_paras).strip()
    dist_zh = " ".join(dist_paras).strip()
    notes_zh = "\n".join(notes_paras).strip()

    # Combine ecology / localities / distribution / uses cleanly
    eco_parts = []
    if aliases:
        eco_parts.append(f"別名：{aliases}")
    if hk_loc:
        eco_parts.append(hk_loc)
    if dist_zh:
        eco_parts.append(dist_zh)
    if notes_zh:
        eco_parts.append(notes_zh)

    if not morph_zh and not hk_loc:
        return None

        # For 1-genus families whose family intro only says "现存仅 1 属。" (e.g. Lygodiaceae, Hypolepidaceae),
        # append the sole genus description so the family page displays full morphology!
        if len(gen_hits) == 1 and len(fam_desc_text) < 25:
            sole_key = gen_hits[0][4].lower()
            sole_desc = genera_out.get(sole_key, {}).get("descZh", "")
            if sole_desc:
                families_out[fsci.lower()]["descZh"] = (fam_desc_text + "\n" + sole_desc).strip()

    return {
        "famSci": fsci,
        "genSci": g_sci,
        "sciShort": sci_short,
        "sciFull": sci_full,
        "zhName": zh_name,
        "aliases": aliases,
        "enName": en_name,
        "morphZh": morph_zh,
        "hkLoc": hk_loc,
        "distZh": dist_zh,
        "notesZh": notes_zh,
        "ecologyZh": "\n".join(eco_parts).strip(),
        "synonyms": synonyms,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    data = parse_kfbg_ferns(root / "Reference" / "KFBG蕨類植物門.md")
    print(f"Top Fern Key couplets: {len(data['topFernKey']['couplets'])}")
    print(f"Families parsed: {len(data['families'])}, with genus key: {sum(1 for f in data['families'].values() if f['keyZh'])}")
    print(f"Genera parsed: {len(data['genera'])}, with species key: {sum(1 for g in data['genera'].values() if g['keyZh'])}")
    print(f"Species parsed: {len(data['species'])}")
