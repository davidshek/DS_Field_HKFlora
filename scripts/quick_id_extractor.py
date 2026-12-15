"""
Field Quick-ID Extractor (CUHK Factsheet Pro / HK Herbarium 5-Section Schema)
=============================================================================
Extracts concise, scannable bilingual field traits for every species:
  1. Growing Habits : growthForm, climbingMethod, habitats
  2. Leaves         : arrangement, leafType, indumentum, shape, margin, texture
  3. Flowers        : plantSex, majorColor
  4. Inflorescences : position, type
  5. Fruits         : fruitType, color, shape

Also aggregates statistical Family & Genus Field Profiles across all 263 HK
families and 1,431 HK genera.
"""
from __future__ import annotations

import re
from collections import Counter

NEG_ZH = re.compile(r"(?:无|無|不具|缺|非|未见|未見)")
NEG_EN = re.compile(r"\b(?:without|not|no|never|lacking|absent|unarmed|exstipulate)\b", re.I)


def _hit(en_text: str, zh_text: str, en_re: str | None, zh_re: str | None, skip_neg: bool = False) -> bool:
    if en_text and en_re:
        rx = re.compile(en_re, re.I)
        for cl in re.split(r"[.;\n]+", en_text):
            m = rx.search(cl)
            if m:
                if skip_neg or not NEG_EN.search(cl[max(0, m.start() - 22): m.start()]):
                    return True
    if zh_text and zh_re:
        rx = re.compile(zh_re)
        for cl in re.split(r"[。；;，,！？\n]+", zh_text):
            m = rx.search(cl)
            if m:
                if skip_neg or not NEG_ZH.search(cl[max(0, m.start() - 5): m.start()]):
                    return True
    return False


def _collect(en_text: str, zh_text: str, specs: list[tuple[str, str | None, str | None, bool]]) -> list[str]:
    out = []
    for label, en_re, zh_re, skip_neg in specs:
        if _hit(en_text, zh_text, en_re, zh_re, skip_neg):
            out.append(label)
    return out


# Known Bamboo genera in Hong Kong Poaceae (for exact Bamboo tagging without false positives on sedges/grasses)
BAMBOO_GENERA = {
    "acidosasa", "arundinaria", "bambusa", "chimonobambusa", "dendrocalamus",
    "gigantochloa", "indocalamus", "indosasa", "lingnania", "oligostachyum",
    "phyllostachys", "pleioblastus", "pseudosasa", "schizostachyum",
    "shibataea", "sinobambusa", "thyrsostachys",
}

# Strip leaflet/pinna-level opposite/alternate clauses before extracting whole-leaf arrangement
LEAFLET_ARR_EN_RE = re.compile(
    r"\b(?:leaflets?|pinnae?|pinnules?|stipules?|bracts?|sepals?|petals?|stamens?)\b[^.;\n]{0,45}",
    re.I,
)
LEAFLET_ARR_ZH_RE = re.compile(
    r"(?:小[叶葉]|羽片|裂片|托[叶葉]|苞片|萼片|花瓣|雄蕊)[^。；;，,\n]{0,18}"
)


def strip_leaflet_clauses(en_text: str, zh_text: str) -> tuple[str, str]:
    clean_en = LEAFLET_ARR_EN_RE.sub(" ", en_text or "")
    clean_zh = LEAFLET_ARR_ZH_RE.sub(" ", zh_text or "")
    return clean_en, clean_zh


GROWTH_FORMS = [
    ("Tree 喬木", r"\btrees?\b", r"乔木|喬木", False),
    ("Shrub 灌木", r"\bshrubs?\b", r"(?<!亚)(?<!亞)灌木", False),
    ("Subshrub 亞灌木", r"\b(?:subshrubs?|undershrubs?|suffruticose)\b", r"亚灌木|亞灌木|半灌木", False),
    ("Herb 草本", r"\b(?:herbs?|herbaceous)\b", r"草本", False),
    ("Climber / Liana 藤本", r"\b(?:climbers?|climbing|lianas?|vines?|scandent)\b", r"藤本|攀援|攀缘|攀緣", False),
    ("Bamboo 竹類", r"\bbamboos?\b", r"竹类|竹類|竹秆|竹稈|丛生竹|散生竹", False),
    ("Palm 棕櫚", r"\bpalms?\b", r"棕榈|棕櫚", False),
]

CLIMBING_METHODS = [
    ("Twining 纏繞", r"\btwin(?:ing|ers?)\b", r"缠绕|纏繞", False),
    ("Tendrils 捲鬚攀援", r"\btendrils?\b", r"卷须|捲鬚", False),
    ("Aerial roots 氣生根攀附", r"\b(?:aerial roots?|root[- ]climbing|clinging roots?)\b", r"气生根|氣生根|气根|氣根|攀援根", False),
    ("Prickles / Hooks 鉤刺攀援", r"\b(?:hooked|prickles?|spines?|scrambling|scandent)\b", r"钩刺|鉤刺|倒刺|皮刺|攀援灌木", False),
]

HABITATS = [
    ("Forests 林中", r"\b(?:forests?|woods?|woodlands?)\b", r"林中|林下|林缘|林緣|密林|疏林|阔叶林|常绿林", False),
    ("Shrublands 灌叢", r"\b(?:shrublands?|thickets?|scrubs?)\b", r"灌丛|灌叢|灌木丛", False),
    ("Grasslands 草坡／草地", r"\b(?:grasslands?|meadows?|hillsides?|slopes?)\b", r"草坡|草地|山坡草", False),
    ("Streamsides & Valleys 溪旁／山谷", r"\b(?:streams?|ravines?|valleys?|gullies?|banks?)\b", r"溪旁|溪边|溪邊|山谷|沟谷|溝谷|水旁", False),
    ("Roadsides 路旁", r"\b(?:roadsides?|waysides?|trails?)\b", r"路旁|路边|路邊|村旁|村边", False),
    ("Wastelands 荒地", r"\b(?:wastelands?|waste places?|open places?|fields?)\b", r"荒地|旷野|曠野|田边|田邊", False),
    ("Wetlands & Marshes 濕地／沼澤", r"\b(?:marshes?|swamps?|wet places?|bogs?|ponds?|aquatic)\b", r"湿地|濕地|沼泽|沼澤|水田|水沟|潮湿", False),
    ("Coastal & Mangroves 濱海／紅樹林", r"\b(?:mangroves?|coastal|seashores?|beaches?|littoral)\b", r"红树林|紅樹林|海滨|海濱|海边|海邊|沙滩|沙灘", False),
    ("Rocks & Cliffs 岩壁／石縫", r"\b(?:rocks?|cliffs?|crevices?|lithophytic)\b", r"岩石|石缝|石縫|石上|石壁", False),
    ("Cultivated 栽培／公園", r"\b(?:cultivated|planted|gardens?|parks?)\b", r"栽培|种植|種植|公园|公園|庭园", False),
]

LEAF_ARR = [
    ("Alternate 互生的", r"\b(?:alternate|spirally arranged|distichous)\b", r"互生|螺旋[状狀]排列|二列", False),
    ("Opposite 對生的", r"\b(?:opposite|decussate)\b", r"对生|對生", False),
    ("Whorled 輪生的", r"\b(?:whorled|verticillate|pseudoverticillate)\b", r"轮生|輪生", False),
    ("Basal 基生的", r"\b(?:basal leaves|leaves basal|rosulate|rosette)\b", r"基生|莲座[状狀]|蓮座", False),
    ("Fascicled 簇生的", r"\b(?:fascicled|fasciculate|clustered)\b", r"簇生", False),
]

LEAF_TYPE = [
    ("Bipinnate 二回羽狀複葉", r"\b(?:bipinnate|2-pinnate|twice[- ]pinnate)\b", r"(?:二回|2回|两回|兩回)羽[状狀]", False),
    ("Pinnate 羽狀複葉", r"\b(?:imparipinnate|paripinnate|odd-pinnate|even-pinnate|pinnately compound|1-pinnate|leaves pinnate)\b", r"(?<!二回)(?<!2回)羽[状狀][复複][叶葉]|奇数羽[状狀]|偶数羽[状狀]", False),
    ("Trifoliolate 三出複葉", r"\b(?:trifoliolate|3-foliolate|ternate)\b", r"三出[复複][叶葉]|3出[复複][叶葉]|具3小[叶葉]|三小[叶葉]", False),
    ("Palmate 掌狀複葉", r"\b(?:palmately compound|palmately \d+-foliolate|digitate)\b", r"掌[状狀][复複][叶葉]", False),
    ("Phyllode 葉狀柄", r"\b(?:phyllodi(?:a|um)|phyllodes?)\b", r"叶状柄|葉狀柄", False),
    ("Simple 單葉", r"\bsimple\b", r"单叶|單葉", False),
]

LEAF_SHAPES = [
    # Compound shapes first for higher precision!
    ("Ovate-lanceolate 卵狀披針形", r"\bovate[- ]lanceolate\b", r"卵[状狀]披[针針]形", False),
    ("Oblong-lanceolate 長圓狀披針形", r"\boblong[- ]lanceolate\b", r"[长長矩][圆圓][状狀]披[针針]形", False),
    ("Ovate-elliptic 卵狀橢圓形", r"\bovate[- ]elliptic\b", r"卵[状狀][椭橢][圆圓]形", False),
    ("Elliptic-lanceolate 橢圓狀披針形", r"\belliptic[- ]lanceolate\b", r"[椭橢][圆圓][状狀]披[针針]形", False),
    ("Obovate-oblong 倒卵狀長圓形", r"\bobovate[- ]oblong\b", r"倒卵[状狀][长長矩][圆圓]形", False),
    ("Linear-lanceolate 線狀披針形", r"\blinear[- ]lanceolate\b", r"[线線条條][状狀]披[针針]形", False),
    ("Oblanceolate 倒披針形", r"\boblanceolate\b", r"倒披[针針]形", False),
    # Base shapes
    ("Lanceolate 披針形", r"(?<!-)\blanceolate\b", r"(?<!卵状)(?<!长圆状)(?<!椭圆状)(?<!线状)(?<!条状)(?<!倒)披[针針]形", False),
    ("Ovate 卵形", r"\bovate\b(?!-(?:lanceolate|elliptic))", r"(?<!倒)卵形", False),
    ("Obovate 倒卵形", r"\bobovate\b(?!-oblong)", r"倒卵形", False),
    ("Elliptic 橢圓形", r"(?<!ovate-)\belliptic(?:al)?\b(?!-lanceolate)", r"(?<!卵状)[椭橢][圆圓]形", False),
    ("Oblong 長圓形", r"(?<!obovate-)\boblong\b(?!-lanceolate)", r"[长長矩][圆圓]形", False),
    ("Linear 線形／條形", r"\b(?:linear|lorate)\b(?!-lanceolate)", r"[线線条條]形|[带帶][状狀]", False),
    ("Cordate 心形", r"\b(?:cordate|heart-shaped)\b", r"心形", False),
    ("Orbicular 圓形", r"\b(?:orbicular|suborbicular)\b", r"(?<!长)(?<!長)(?<!椭)(?<!橢)(?<!矩)[圆圓]形", False),
    ("Peltate 盾狀", r"\bpeltate\b", r"盾[状狀形]", False),
    ("Falcate 鐮刀狀", r"\bfalcate\b", r"[镰鐮][刀状狀形]", False),
    ("Spatulate 匙形", r"\b(?:spatulate|spathulate)\b", r"匙形", False),
    ("Triangular 三角形", r"\b(?:triangular|deltoid)\b", r"三角形", False),
    ("Reniform 腎形", r"\breniform\b", r"[肾腎]形", False),
]

LEAF_MARGINS = [
    ("Entire 全緣", r"\bentire\b", r"全[缘緣]", False),
    ("Serrate 鋸齒狀", r"\b(?:serrate|serrulate)\b", r"[锯鋸][齿齒]|[细細锐銳][齿齒]", False),
    ("Dentate 齒狀", r"\b(?:dentate|denticulate|toothed)\b", r"[齿齒]裂|具[齿齒]", False),
    ("Crenate 鈍齒狀", r"\b(?:crenate|crenulate)\b", r"[钝鈍圆圓][齿齒]", False),
    ("Undulate 波狀", r"\b(?:undulate|repand|sinuate)\b", r"波[状狀]|波浪[状狀]", False),
    ("Spinose 具刺齒", r"\b(?:spinous[- ]?toothed|spinose[- ]?serrate|spiny[- ]?toothed)\b", r"刺[状狀]?[齿齒]|具[锐銳]刺", False),
    ("Pinnatifid 羽狀分裂", r"\b(?:pinnatifid|pinnatipartite|pinnatisect|pinnately lobed)\b", r"羽[状狀][浅淺深半全]?裂", False),
    ("Palmatifid 掌狀分裂", r"\b(?:palmatifid|palmatipartite|palmatisect|palmately lobed)\b", r"掌[状狀][浅淺深半全]?裂", False),
]

LEAF_TEXTURES = [
    ("Papery 紙質", r"\b(?:papery|chartaceous)\b", r"[纸紙][质質]", False),
    ("Leathery 革質", r"\b(?:leathery|coriaceous|subcoriaceous)\b", r"革[质質]", False),
    ("Membranous 膜質", r"\b(?:membranous|membranaceous)\b", r"膜[质質]", False),
    ("Fleshy / Succulent 肉質", r"\b(?:fleshy|succulent)\b", r"肉[质質]", False),
]

LEAF_HAIRS_DETAIL = [
    ("Stellate 星狀毛", r"\bstellate(?:-|\b)", r"星[状狀]毛", False),
    ("Glandular 腺毛", r"\bglandular[- ]?(?:hair|pubescen|puberul|villous|pilose)", r"腺毛", False),
    ("Tomentose 絨毛", r"\b(?:tomentose|tomentulose|velutinous)\b", r"[绒絨茸]毛", False),
    ("Pubescent 短柔毛", r"\b(?:pubescent|puberulent|puberulous|softly hairy|soft hairy)\b", r"[短微细細]?柔毛", False),
    ("Villous 長柔毛", r"\b(?:villous|villose|pilose)\b", r"[长長]柔毛", False),
    ("Strigose 糙伏毛", r"\b(?:strigose|strigillose)\b", r"糙伏毛|伏毛", False),
    ("Hispid 硬毛／粗毛", r"\b(?:hispid|hirsute|scabrous|scabrid)\b", r"硬毛|粗毛|糙毛", False),
    ("Sericeous 絹毛", r"\b(?:sericeous|silky)\b", r"[绢絹]毛", False),
    ("Ciliate 緣毛／纖毛", r"\b(?:ciliate|ciliolate)\b", r"[纤纖缘緣]毛", False),
    ("Lepidote 鱗片", r"\b(?:lepidote|scaly)\b", r"[鳞鱗]片|[鳞鱗]毛", False),
]

PLANT_SEX = [
    ("Dioecious 雌雄異株", r"\bdioecious\b", r"雌雄[异異]株", False),
    ("Monoecious 雌雄同株", r"\bmonoecious\b", r"雌雄同株", False),
    ("Polygamous 雜性", r"\bpolygamous\b", r"[杂雜]性", False),
    ("Bisexual 兩性花", r"\b(?:bisexual|hermaphrodit)\b", r"[两兩]性", False),
    ("Unisexual 單性花", r"\bunisexual\b", r"[单單]性", False),
]

FLOWER_COLORS = [
    ("White 白", r"\b(?:white|whitish|creamy[- ]white)\b", r"白色|乳白|[洁潔]白", False),
    ("Yellow 黃", r"\b(?:yellow|yellowish|golden)\b", r"[黄黃]色|金[黄黃]|淡[黄黃]|[鲜鮮][黄黃]", False),
    ("Red 紅", r"\b(?:red|scarlet|crimson)\b", r"(?<!粉)(?<!紫)[红紅]色|朱[红紅]|深[红紅]|[鲜鮮][红紅]", False),
    ("Orange 橙", r"\borange\b", r"橙色|橙[红紅]|橙[黄黃]", False),
    ("Pink 粉紅", r"\b(?:pink|pinkish|rose(?:[- ]red)?)\b", r"粉[红紅]|玫瑰[红紅]|淡[红紅]|桃[红紅]", False),
    ("Purple 紫", r"\b(?:purple|purplish|violet|lilac|magenta)\b", r"紫色|紫[红紅]|淡紫|[蓝藍]紫", False),
    ("Blue 藍", r"\b(?:blue|bluish)\b", r"[蓝藍]色|淡[蓝藍]|天[蓝藍]", False),
    ("Green 綠", r"\b(?:green|greenish|yellow-green)\b", r"[绿綠]色|[黄黃][绿綠]|[绿綠]白", False),
]

INFL_POS = [
    ("Terminal 頂生", r"\bterminal\b", r"[顶頂]生", False),
    ("Axillary 腋生", r"\b(?:axillary|leaf axils?)\b", r"腋生|生[于於][叶葉]腋", False),
    ("Cauliflorous 老莖生花", r"\b(?:cauliflorous|on old (?:stems?|branches)|on trunks?)\b", r"老[茎莖]生花|[干幹]生花|生[于於]老[茎莖树樹]", False),
    ("Leaf-opposed 與葉對生", r"\bleaf[- ]opposed\b", r"[与與][叶葉][对對]生", False),
]

INFL_TYPE = [
    ("Solitary 單生", r"\bsolitary\b", r"(?:花|花序)[^。；;]{0,6}[单單]生|[单單]生[于於]", False),
    ("Spike 穗狀花序", r"\b(?:spikes?|spicate)\b", r"穗[状狀]花序", False),
    ("Raceme 總狀花序", r"\b(?:racemes?|racemose)\b", r"[总總][状狀]花序", False),
    ("Panicle 圓錐花序", r"\b(?:panicles?|paniculate)\b", r"[圆圓][锥錐]花序", False),
    ("Cyme 聚傘花序", r"\b(?:cymes?|cymose)\b", r"聚[伞傘]花序", False),
    ("Umbel 傘形花序", r"\b(?:umbels?|umbellate)\b", r"[伞傘]形花序", False),
    ("Corymb 傘房花序", r"\b(?:corymbs?|corymbose)\b", r"[伞傘]房花序", False),
    ("Head 頭狀花序", r"\b(?:capitul(?:um|a)|flower heads?|globose heads?|in heads)\b", r"[头頭][状狀]花序", False),
    ("Catkin 葇荑花序", r"\b(?:catkins?|aments?)\b", r"葇荑花序", False),
    ("Syconium 隱頭花序", r"\b(?:syconi(?:um|a)|figs?)\b", r"[隐隱][头頭]花序|榕果", False),
    ("Spadix 肉穗花序", r"\b(?:spadix|spathe)\b", r"肉穗花序|佛焰苞", False),
]

FRUIT_TYPES = [
    ("Capsule 蒴果", r"\bcapsul(?:es?|ar)\b", r"蒴果", False),
    ("Berry 漿果", r"\b(?:berry|berries|baccate)\b", r"[浆漿]果", False),
    ("Drupe 核果", r"\b(?:drupes?|drupaceous)\b", r"核果", False),
    ("Legume / Pod 莢果", r"\b(?:legumes?|pods?|loments?)\b", r"[荚莢]果|[节節][荚莢]", False),
    ("Achene 瘦果", r"\b(?:achenes?|cypsel(?:a|ae))\b", r"瘦果", False),
    ("Follicle 蓇葖果", r"\bfollicles?\b", r"蓇葖", False),
    ("Samara 翅果", r"\b(?:samaras?|samaroid)\b", r"翅果", False),
    ("Nut / Acorn 堅果／殼斗", r"\b(?:nuts?|nutlets?|acorns?|cupules?)\b", r"[坚堅]果|[壳殼]斗", False),
    ("Aggregate 聚合果", r"\baggregate fruits?\b", r"聚合果", False),
    ("Multiple / Syncarp 聚花果", r"\b(?:syncarps?|multiple fruits?)\b", r"聚花果|[复複]果", False),
    ("Caryopsis 穎果", r"\bcaryops(?:is|es)\b", r"[颖穎]果", False),
    ("Syconium 榕果", r"\b(?:syconi(?:um|a)|figs?)\b", r"榕果|[隐隱]花果", False),
    ("Schizocarp 分果／雙懸果", r"\bschizocarps?\b", r"分果|[双雙][悬懸]果", False),
]

FRUIT_COLORS = [
    ("Green 綠", r"\b(?:green|greenish|yellow-green)\b", r"[绿綠]色|[黄黃][绿綠]|青[绿綠]", False),
    ("Red 紅", r"\b(?:red|scarlet|crimson|reddish)\b", r"(?<!紫)[红紅]色|[鲜鮮][红紅]|朱[红紅]", False),
    ("Orange 橙", r"\borange\b", r"橙色|橙[红紅]|橙[黄黃]", False),
    ("Black / Purple-black 黑／紫黑", r"\b(?:black|purplish[- ]?black|blue[- ]?black|blackish|dark purple)\b", r"黑色|紫黑|[蓝藍]黑|黑紫", False),
    ("Yellow 黃", r"\b(?:yellow|yellowish|golden)\b", r"[黄黃]色|金[黄黃]", False),
    ("Brown 褐", r"\b(?:brown|brownish|dark brown|reddish-brown)\b", r"褐色|棕色|黑褐|[黄黃]褐|灰褐", False),
    ("White 白", r"\b(?:white|whitish)\b", r"白色|乳白", False),
]

FRUIT_SHAPES = [
    ("Globose 球形", r"\bglobose\b", r"(?<!近)(?<!扁)(?<!卵)球形", False),
    ("Subglobose 近球形", r"\b(?:subglobose|depressed[- ]globose)\b", r"近球形|扁球形", False),
    ("Ovoid 卵球形", r"\b(?:ovoid|ovate)\b", r"卵球形|卵形|卵[状狀]", False),
    ("Obovoid 倒卵狀", r"\b(?:obovoid|obovate)\b", r"倒卵[球状狀形]", False),
    ("Ellipsoid 橢圓體形", r"\b(?:ellipsoid(?:al)?|elliptic)\b", r"[椭橢][圆圓][体體状狀形]", False),
    ("Oblong 長圓形", r"\boblong\b", r"[长長矩][圆圓][体體状狀形]", False),
    ("Linear 條形／線形", r"\blinear\b", r"[条條线線]形|[带帶][状狀]", False),
    ("Compressed 扁平", r"\b(?:compressed|flattened)\b", r"扁平|压扁|壓扁", False),
    ("Cylindric 圓柱形", r"\bcylindric(?:al)?\b", r"[圆圓]柱[状狀形]", False),
    ("Conical 圓錐形", r"\bconic(?:al)?\b", r"[圆圓][锥錐][状狀形]", False),
    ("Pyriform 梨形", r"\bpyriform\b", r"梨形", False),
    ("Trigonous 三棱形", r"\b(?:trigonous|triquetrous|3-angled)\b", r"三[棱稜]形|3[棱稜]", False),
]


def extract_plant_sex(en_text: str, zh_text: str) -> list[str]:
    return _collect(en_text, zh_text, PLANT_SEX)


def extract_species_quick_id(
    org_en: dict[str, str],
    org_zh: dict[str, str],
    eco_en: str,
    loc_zh: str,
    is_fern: bool,
    inherited_sex: list[str] | None = None,
    genus_key: str = "",
    family_key: str = "",
    parent_simple_confirmed: bool = False,
) -> dict:
    """Build the 5-section 15-field Field Quick-ID dictionary for a species (strict evidence-only)."""
    hab_en = org_en.get("habit", "")
    hab_zh = org_zh.get("habit", "")
    stem_en = org_en.get("stem", "")
    stem_zh = org_zh.get("stem", "")
    leaf_en = org_en.get("leaf", "")
    leaf_zh = org_zh.get("leaf", "")
    fl_en = org_en.get("flower", "")
    fl_zh = org_zh.get("flower", "")
    fr_en = org_en.get("fruit", "")
    fr_zh = org_zh.get("fruit", "")

    # 1. Growing Habits
    gforms = _collect(hab_en, hab_zh, GROWTH_FORMS)
    if is_fern and "Fern 蕨類" not in gforms:
        gforms.insert(0, "Fern 蕨類")
    if genus_key in BAMBOO_GENERA and "Bamboo 竹類" not in gforms:
        gforms.insert(0, "Bamboo 竹類")
    # Remove any accidental 'Bamboo 竹類' outside Poaceae
    if family_key and family_key != "poaceae":
        gforms = [g for g in gforms if g != "Bamboo 竹類"]

    climbing = []
    if any("Climber" in g for g in gforms) or _hit(hab_en + " " + stem_en, hab_zh + stem_zh, r"\b(?:twining|tendrils?)\b", r"缠绕|纏繞|卷须|捲鬚"):
        climbing = _collect(hab_en + " " + stem_en + " " + leaf_en, hab_zh + stem_zh + leaf_zh, CLIMBING_METHODS)
    habitats = _collect(eco_en, loc_zh, HABITATS)

    # 2. Leaves (general) — guard against 'leaflets opposite' false positives!
    arr_en, arr_zh = strip_leaflet_clauses(leaf_en, leaf_zh)
    l_arr = _collect(arr_en, arr_zh, LEAF_ARR)
    l_type = _collect(leaf_en, leaf_zh, LEAF_TYPE)
    # If compound leaf type detected, remove spurious 'Simple' unless truly stated
    if any(x for x in l_type if not x.startswith("Simple")):
        l_type = [x for x in l_type if not x.startswith("Simple")]
    elif not l_type and parent_simple_confirmed and (leaf_en or leaf_zh) and not is_fern:
        # Strict evidence-only: only inherit 'Simple 單葉' when parent genus/family explicitly confirms simple leaves
        # AND species leaf text mentions no leaflets/compound/pinnae
        if not re.search(r"\b(?:leaflets?|pinnae?|compound)\b", leaf_en, re.I) and not re.search(r"小[叶葉]|羽片|[复複][叶葉]", leaf_zh):
            l_type = ["Simple 單葉"]

    l_hairs = _collect(leaf_en, leaf_zh, LEAF_HAIRS_DETAIL)
    l_glab = _hit(leaf_en, leaf_zh, r"\bglabrous\b", r"无毛|無毛", skip_neg=True)
    l_glabres = _hit(leaf_en, leaf_zh, r"\b(?:glabrescent|glabrate)\b", r"[变變渐漸]无毛|老[时時]无毛", skip_neg=True)
    l_ind = []
    if l_hairs:
        l_ind.append("Hairy 被毛（" + "、".join(h.split(" ")[-1] for h in l_hairs[:4]) + "）")
    if l_glabres:
        l_ind.append("Glabrescent 變無毛")
    if l_glab and not l_hairs:
        l_ind.append("Glabrous 無毛")
    elif l_glab and l_hairs:
        l_ind.append("Partly glabrous 局部無毛")

    l_shape = _collect(leaf_en, leaf_zh, LEAF_SHAPES)[:5]
    l_margin = _collect(leaf_en, leaf_zh, LEAF_MARGINS)
    l_tex = _collect(leaf_en, leaf_zh, LEAF_TEXTURES)

    # 3–5. Flowers, Inflorescences & Fruits: ferns reproduce by spores (NO flowers or fruits!)
    if is_fern:
        sex, fl_col, infl_pos, infl_type = [], [], [], []
        fr_type, fr_col, fr_shape = [], [], []
    else:
        # 3. Flowers (general) — strict evidence-only (direct species text, or unambiguous single-sex genus text only)
        sex = extract_plant_sex(hab_en + " " + fl_en, hab_zh + fl_zh)
        if not sex and inherited_sex and len(inherited_sex) == 1:
            sex = [f"{inherited_sex[0]}（同屬原誌記載）"]
        fl_col = _collect(fl_en, fl_zh, FLOWER_COLORS)

        # 4. Inflorescences
        infl_pos = _collect(fl_en, fl_zh, INFL_POS)
        infl_type = _collect(fl_en, fl_zh, INFL_TYPE)
        if family_key and family_key != "moraceae":
            infl_type = [x for x in infl_type if not x.startswith("Syconium")]

        # 5. Fruits
        fr_type = _collect(fr_en, fr_zh, FRUIT_TYPES)
        if family_key and family_key != "moraceae":
            fr_type = [x for x in fr_type if not x.startswith("Syconium")]
        fr_col = _collect(fr_en, fr_zh, FRUIT_COLORS)
        fr_shape = _collect(fr_en, fr_zh, FRUIT_SHAPES)[:4]

    return {
        "growthForm": gforms,
        "climbingMethod": climbing,
        "habitats": habitats,
        "leafArrangement": l_arr,
        "leafType": l_type,
        "leafIndumentum": l_ind,
        "leafShape": l_shape,
        "leafMargin": l_margin,
        "leafTexture": l_tex,
        "plantSex": sex,
        "flowerColor": fl_col,
        "inflPosition": infl_pos,
        "inflType": infl_type,
        "fruitType": fr_type,
        "fruitColor": fr_col,
        "fruitShape": fr_shape,
    }


def aggregate_taxon_profile(child_qids: list[dict], own_org_en: dict[str, str], own_org_zh: dict[str, str]) -> dict:
    """
    Auto-aggregate a clean Field Profile for ANY HK Family or Genus from its own
    description + all its child HK species' Quick-ID records.
    """
    n = len(child_qids)
    fields = [
        ("growthForm", "習性 Growth Form"),
        ("leafArrangement", "葉序 Leaf Arrangement"),
        ("leafType", "葉型 Leaf Type"),
        ("leafMargin", "葉緣 Leaf Margin"),
        ("leafTexture", "葉質 Leaf Texture"),
        ("leafIndumentum", "葉毛被 Indumentum"),
        ("plantSex", "植物性別 Plant Sex"),
        ("inflType", "花序 Inflorescence"),
        ("flowerColor", "常見花色 Flower Color"),
        ("fruitType", "果實類型 Fruit Type"),
        ("fruitColor", "常見果色 Fruit Color"),
    ]
    summary = {}
    if n > 0:
        for fk, _ in fields:
            cnt = Counter()
            for q in child_qids:
                for val in q.get(fk, []):
                    # Normalize detailed hairy text & inherited suffix for clean aggregation
                    clean_v = re.sub(r"（.*?）", "", val).strip()
                    if clean_v:
                        cnt[clean_v] += 1
            if cnt:
                top = [
                    {"label": lbl, "count": c, "pct": round((c / n) * 100)}
                    for lbl, c in cnt.most_common(4)
                ]
                summary[fk] = top
    else:
        # Fallback: extract directly from own Family/Genus description
        own_q = extract_species_quick_id(own_org_en, own_org_zh, "", "", False)
        for fk, _ in fields:
            vals = own_q.get(fk, [])
            if vals:
                summary[fk] = [{"label": v, "count": 1, "pct": 100} for v in vals[:4]]

    return {
        "speciesSampled": n,
        "summary": summary,
    }
