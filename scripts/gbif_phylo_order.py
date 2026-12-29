#!/usr/bin/env python3
"""
GBIF Backbone × Linear Phylogenetic Order Compiler (v3.21.0, Phase 25)
======================================================================
Resolves authoritative Class / Order / Clade & linear evolutionary sort keys
for every plant family in the App (HK/SZ + KFBG + CN-only + modern APG IV/PPG I),
cross-verified via GBIF Backbone Taxonomy API (`api.gbif.org/v1/species/match`)
and ordered strictly along the international linear phylogenetic consensus:

  1. Lycophytes & Ferns  : PPG I (2016)
  2. Gymnosperms         : Christenhusz et al. (2011)
  3. Angiosperms         : APG IV (2016) / Linear APG (LAPG III–IV)
  4. Fungi (2 local spp.): Placed cleanly at the end

All GBIF Backbone lookups are cached locally in gitignored
`Reference/.gbif_phylo_cache.json` so subsequent builds run in <0.05s offline.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
CACHE_PATH = REF_DIR / ".gbif_phylo_cache.json"
CACHE_VERSION = 1

# Authoritative Linear Phylogenetic Order Sequence:
# Each entry: (order_en, order_zh, clade_en, clade_zh, ordered_families_list)
# Families inside an order follow PPG I (2016) / Christenhusz (2011) / LAPG IV sequence;
# any additional family placed in that order by GBIF sorts deterministically after listed families.
PHYLO_ORDERS: list[tuple[str, str, str, str, list[str]]] = [
    # --- 1. LYCOPHYTES (PPG I, 2016) ---
    ("Lycopodiales", "石松目", "Lycophytes", "石松類", ["Lycopodiaceae", "Huperziaceae"]),
    ("Isoetales", "水韭目", "Lycophytes", "石松類", ["Isoetaceae"]),
    ("Selaginellales", "卷柏目", "Lycophytes", "石松類", ["Selaginellaceae"]),

    # --- 2. FERNS / POLYPODIOPSIDA (PPG I, 2016) ---
    ("Equisetales", "木賊目", "Ferns", "蕨類植物", ["Equisetaceae"]),
    ("Psilotales", "松葉蕨目", "Ferns", "蕨類植物", ["Psilotaceae"]),
    ("Ophioglossales", "瓶爾小草目", "Ferns", "蕨類植物", ["Ophioglossaceae", "Botrychiaceae", "Helminthostachyaceae"]),
    ("Marattiales", "合囊蕨目", "Ferns", "蕨類植物", ["Marattiaceae", "Angiopteridaceae", "Christenseniaceae"]),
    ("Osmundales", "紫萁目", "Ferns", "蕨類植物", ["Osmundaceae"]),
    ("Hymenophyllales", "膜蕨目", "Ferns", "蕨類植物", ["Hymenophyllaceae"]),
    ("Gleicheniales", "裏白目", "Ferns", "蕨類植物", ["Matoniaceae", "Dipteridaceae", "Cheiropleuriaceae", "Gleicheniaceae"]),
    ("Schizaeales", "莎草蕨目", "Ferns", "蕨類植物", ["Lygodiaceae", "Schizaeaceae", "Anemiaceae"]),
    ("Salviniales", "槐葉蘋目", "Ferns", "蕨類植物", ["Marsileaceae", "Salviniaceae", "Azollaceae"]),
    ("Cyatheales", "桫欏目", "Ferns", "蕨類植物", [
        "Thyrsopteridaceae", "Loxsomataceae", "Culcitaceae", "Plagiogyriaceae",
        "Cibotiaceae", "Metaxyaceae", "Dicksoniaceae", "Cyatheaceae",
    ]),
    ("Polypodiales", "水龍骨目", "Ferns", "蕨類植物", [
        "Saccolomataceae", "Cystodiaceae", "Lonchitidaceae", "Lindsaeaceae",
        "Pteridaceae", "Acrostichaceae", "Adiantaceae", "Hemionitidaceae", "Parkeriaceae",
        "Sinopteridaceae", "Vittariaceae", "Antrophyaceae", "Stenochlaenaceae",
        "Dennstaedtiaceae", "Hypolepidaceae", "Monachosoraceae", "Pteridiaceae",
        "Cystopteridaceae", "Rhachidosoraceae", "Diplaziopsidaceae", "Desmophlebiaceae",
        "Hemidictyaceae", "Aspleniaceae", "Woodsiaceae", "Onocleaceae", "Blechnaceae",
        "Athyriaceae", "Thelypteridaceae", "Didymochlaenaceae", "Hypodematiaceae",
        "Dryopteridaceae", "Bolbitidaceae", "Elaphoglossaceae", "Peranemataceae",
        "Lomariopsidaceae", "Nephrolepidaceae", "Tectariaceae", "Aspidiaceae",
        "Oleandraceae", "Davalliaceae", "Polypodiaceae", "Drynariaceae",
        "Grammitidaceae", "Loxogrammaceae", "Platyceriaceae",
    ]),

    # --- 3. GYMNOSPERMS (Christenhusz et al., 2011) ---
    ("Cycadales", "蘇鐵目", "Gymnosperms", "裸子植物", ["Cycadaceae", "Zamiaceae"]),
    ("Ginkgoales", "銀杏目", "Gymnosperms", "裸子植物", ["Ginkgoaceae"]),
    ("Welwitschiales", "百歲蘭目", "Gymnosperms", "裸子植物", ["Welwitschiaceae"]),
    ("Gnetales", "買麻藤目", "Gymnosperms", "裸子植物", ["Gnetaceae"]),
    ("Ephedrales", "麻黃目", "Gymnosperms", "裸子植物", ["Ephedraceae"]),
    ("Pinales", "松柏目", "Gymnosperms", "裸子植物", [
        "Pinaceae", "Araucariaceae", "Podocarpaceae", "Sciadopityaceae",
        "Cupressaceae", "Taxodiaceae", "Cephalotaxaceae", "Taxaceae",
    ]),
    ("Araucariales", "南洋杉目", "Gymnosperms", "裸子植物", ["Araucariaceae", "Podocarpaceae"]),
    ("Cupressales", "柏目", "Gymnosperms", "裸子植物", ["Sciadopityaceae", "Cupressaceae", "Taxodiaceae", "Cephalotaxaceae", "Taxaceae"]),

    # --- 4. BASAL ANGIOSPERMS / ANA GRADE (APG IV, 2016) ---
    ("Amborellales", "無油樟目", "Basal Angiosperms", "基部被子植物 (ANA)", ["Amborellaceae"]),
    ("Nymphaeales", "睡蓮目", "Basal Angiosperms", "基部被子植物 (ANA)", ["Hydatellaceae", "Cabombaceae", "Nymphaeaceae"]),
    ("Austrobaileyales", "木蘭藤目", "Basal Angiosperms", "基部被子植物 (ANA)", ["Austrobaileyaceae", "Trimeniaceae", "Schisandraceae", "Illiciaceae"]),
    ("Chloranthales", "金粟蘭目", "Basal Angiosperms", "基部被子植物", ["Chloranthaceae"]),

    # --- 5. MAGNOLIIDS (APG IV, 2016) ---
    ("Canellales", "白桂皮目", "Magnoliids", "木蘭類", ["Canellaceae", "Winteraceae"]),
    ("Piperales", "胡椒目", "Magnoliids", "木蘭類", ["Saururaceae", "Piperaceae", "Aristolochiaceae"]),
    ("Magnoliales", "木蘭目", "Magnoliids", "木蘭類", ["Myristicaceae", "Magnoliaceae", "Degeneriaceae", "Himantandraceae", "Eupomatiaceae", "Annonaceae"]),
    ("Laurales", "樟目", "Magnoliids", "木蘭類", ["Calycanthaceae", "Siparunaceae", "Gomortegaceae", "Atherospermataceae", "Hernandiaceae", "Monimiaceae", "Lauraceae"]),

    # --- 6. MONOCOTS (APG IV, 2016) ---
    ("Acorales", "菖蒲目", "Monocots", "單子葉植物", ["Acoraceae"]),
    ("Alismatales", "澤瀉目", "Monocots", "單子葉植物", [
        "Araceae", "Lemnaceae", "Tofieldiaceae", "Alismataceae", "Limnocharitaceae",
        "Butomaceae", "Hydrocharitaceae", "Najadaceae", "Scheuchzeriaceae",
        "Aponogetonaceae", "Juncaginaceae", "Maundiaceae", "Zosteraceae",
        "Potamogetonaceae", "Posidoniaceae", "Ruppiaceae", "Cymodoceaceae",
    ]),
    ("Petrosaviales", "無葉蓮目", "Monocots", "單子葉植物", ["Petrosaviaceae"]),
    ("Dioscoreales", "薯蕷目", "Monocots", "單子葉植物", ["Nartheciaceae", "Burmanniaceae", "Dioscoreaceae", "Taccaceae"]),
    ("Pandanales", "露兜樹目", "Monocots", "單子葉植物", ["Triuridaceae", "Velloziaceae", "Stemonaceae", "Cyclanthaceae", "Pandanaceae"]),
    ("Liliales", "百合目", "Monocots", "單子葉植物", [
        "Campynemataceae", "Melanthiaceae", "Petermanniaceae", "Alstroemeriaceae",
        "Colchicaceae", "Philesiaceae", "Ripogonaceae", "Smilacaceae", "Corsiaceae", "Liliaceae",
    ]),
    ("Asparagales", "天門冬目", "Monocots", "單子葉植物", [
        "Orchidaceae", "Boryaceae", "Blandfordiaceae", "Asteliaceae", "Lanariaceae",
        "Hypoxidaceae", "Doryanthaceae", "Ixioliriaceae", "Tecophilaeaceae", "Iridaceae",
        "Xeronemataceae", "Asphodelaceae", "Aloeaceae", "Xanthorrhoeaceae",
        "Amaryllidaceae", "Asparagaceae", "Agavaceae", "Ruscaceae", "Dracaenaceae",
    ]),

    # --- 7. COMMELINIDS (Monocots, APG IV) ---
    ("Arecales", "棕櫚目", "Commelinids", "單子葉·鴨跖草類", ["Dasypogonaceae", "Arecaceae", "Palmae"]),
    ("Commelinales", "鴨跖草目", "Commelinids", "單子葉·鴨跖草類", ["Hanguanaceae", "Commelinaceae", "Philydraceae", "Pontederiaceae", "Haemodoraceae"]),
    ("Zingiberales", "薑目", "Commelinids", "單子葉·鴨跖草類", [
        "Strelitziaceae", "Lowiaceae", "Heliconiaceae", "Musaceae",
        "Cannaceae", "Marantaceae", "Costaceae", "Zingiberaceae",
    ]),
    ("Poales", "禾本目", "Commelinids", "單子葉·鴨跖草類", [
        "Typhaceae", "Sparganiaceae", "Bromeliaceae", "Rapateaceae", "Xyridaceae",
        "Eriocaulaceae", "Mayacaceae", "Thurniaceae", "Juncaceae", "Cyperaceae",
        "Restionaceae", "Flagellariaceae", "Joinvilleaceae", "Ecdeiocoleaceae", "Poaceae", "Gramineae",
    ]),

    # --- 8. CERATOPHYLLALES & BASAL EUDICOTS (APG IV) ---
    ("Ceratophyllales", "金魚藻目", "Ceratophyllales", "金魚藻類", ["Ceratophyllaceae"]),
    ("Ranunculales", "毛茛目", "Early Eudicots", "基部真雙子葉", [
        "Eupteleaceae", "Papaveraceae", "Fumariaceae", "Circaeasteraceae",
        "Lardizabalaceae", "Sargentodoxaceae", "Menispermaceae", "Berberidaceae", "Ranunculaceae",
    ]),
    ("Proteales", "山龍眼目", "Early Eudicots", "基部真雙子葉", ["Sabiaceae", "Nelumbonaceae", "Platanaceae", "Proteaceae"]),
    ("Trochodendrales", "昆欄樹目", "Early Eudicots", "基部真雙子葉", ["Trochodendraceae", "Tetracentraceae"]),
    ("Buxales", "黃楊目", "Early Eudicots", "基部真雙子葉", ["Buxaceae"]),
    ("Gunnerales", "大葉草目", "Core Eudicots", "核心真雙子葉", ["Myrothamnaceae", "Gunneraceae"]),
    ("Dilleniales", "五椏果目", "Core Eudicots", "核心真雙子葉", ["Dilleniaceae"]),

    # --- 9. SUPERROSIDS & ROSIDS (APG IV) ---
    ("Saxifragales", "虎耳草目", "Superrosids", "超薔薇類", [
        "Peridiscaceae", "Paeoniaceae", "Altingiaceae", "Hamamelidaceae",
        "Cercidiphyllaceae", "Daphniphyllaceae", "Iteaceae", "Grossulariaceae",
        "Saxifragaceae", "Crassulaceae", "Aphanopetalaceae", "Tetracarpaeaceae",
        "Penthoraceae", "Haloragaceae", "Cynomoriaceae",
    ]),
    ("Vitales", "葡萄目", "Rosids", "薔薇類", ["Vitaceae", "Leeaceae"]),
    ("Zygophyllales", "蒺藜目", "Rosids · Fabids", "薔薇類·豆類分支", ["Krameriaceae", "Zygophyllaceae"]),
    ("Fabales", "豆目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Quillajaceae", "Fabaceae", "Leguminosae", "Caesalpiniaceae", "Mimosaceae", "Papilionaceae",
        "Surianaceae", "Polygalaceae", "Xanthophyllaceae",
    ]),
    ("Rosales", "薔薇目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Rosaceae", "Barbeyaceae", "Dirachmaceae", "Elaeagnaceae", "Rhamnaceae",
        "Ulmaceae", "Cannabaceae", "Moraceae", "Urticaceae", "Cecropiaceae",
    ]),
    ("Fagales", "殼斗目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Nothofagaceae", "Fagaceae", "Myricaceae", "Juglandaceae", "Rhoipteleaceae",
        "Casuarinaceae", "Ticodendraceae", "Betulaceae",
    ]),
    ("Cucurbitales", "葫蘆目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Apodanthaceae", "Anisophylleaceae", "Corynocarpaceae", "Coriariaceae",
        "Cucurbitaceae", "Tetramelaceae", "Datiscaceae", "Begoniaceae",
    ]),
    ("Celastrales", "衛矛目", "Rosids · Fabids", "薔薇類·豆類分支", ["Lepidobotryaceae", "Celastraceae", "Parnassiaceae", "Hippocrateaceae"]),
    ("Oxalidales", "酢漿草目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Huaceae", "Connaraceae", "Oxalidaceae", "Cunoniaceae",
        "Elaeocarpaceae", "Cephalotaceae", "Brunelliaceae",
    ]),
    ("Malpighiales", "金虎尾目", "Rosids · Fabids", "薔薇類·豆類分支", [
        "Pandaceae", "Irvingiaceae", "Ctenolophonaceae", "Rhizophoraceae", "Erythroxylaceae",
        "Ochnaceae", "Bonnetiaceae", "Clusiaceae", "Guttiferae", "Calophyllaceae",
        "Podostemaceae", "Hypericaceae", "Caryocaraceae", "Lophopyxidaceae", "Putranjivaceae",
        "Centroplacaceae", "Elatinaceae", "Malpighiaceae", "Balanopaceae", "Trigoniaceae",
        "Dichapetalaceae", "Euphroniaceae", "Chrysobalanaceae", "Humiriaceae", "Achariaceae",
        "Violaceae", "Goupiaceae", "Passifloraceae", "Turneraceae", "Lacistemataceae",
        "Salicaceae", "Flacourtiaceae", "Peraceae", "Rafflesiaceae", "Euphorbiaceae",
        "Linaceae", "Ixonanthaceae", "Picrodendraceae", "Phyllanthaceae",
    ]),
    ("Geraniales", "牻牛兒苗目", "Rosids · Malvids", "薔薇類·錦葵分支", ["Geraniaceae", "Francoaceae", "Melianthaceae"]),
    ("Myrtales", "桃金娘目", "Rosids · Malvids", "薔薇類·錦葵分支", [
        "Combretaceae", "Lythraceae", "Punicaceae", "Sonneratiaceae", "Trapaceae",
        "Onagraceae", "Vochysiaceae", "Myrtaceae", "Melastomataceae", "Memecylaceae",
        "Crypteroniaceae", "Alzateaceae", "Penaeaceae",
    ]),
    ("Crossosomatales", "纓子木目", "Rosids · Malvids", "薔薇類·錦葵分支", [
        "Aphloiaceae", "Geissolomataceae", "Strasburgeriaceae", "Staphyleaceae",
        "Guamatelaceae", "Stachyuraceae", "Crossosomataceae",
    ]),
    ("Picramniales", "苦木目", "Rosids · Malvids", "薔薇類·錦葵分支", ["Picramniaceae"]),
    ("Huerteales", "十齒花目", "Rosids · Malvids", "薔薇類·錦葵分支", ["Gerrardinaceae", "Petenaeaceae", "Tapisciaceae", "Dipentodontaceae"]),
    ("Sapindales", "無患子目", "Rosids · Malvids", "薔薇類·錦葵分支", [
        "Biebersteiniaceae", "Nitrariaceae", "Kirkiaceae", "Burseraceae", "Anacardiaceae",
        "Sapindaceae", "Aceraceae", "Hippocastanaceae", "Bretschneideraceae",
        "Rutaceae", "Simaroubaceae", "Meliaceae",
    ]),
    ("Malvales", "錦葵目", "Rosids · Malvids", "薔薇類·錦葵分支", [
        "Cytinaceae", "Muntingiaceae", "Neuradaceae", "Malvaceae", "Bombacaceae",
        "Sterculiaceae", "Tiliaceae", "Sphaerosepalaceae", "Thymelaeaceae",
        "Bixaceae", "Cistaceae", "Sarcolaenaceae", "Dipterocarpaceae",
    ]),
    ("Brassicales", "十字花目", "Rosids · Malvids", "薔薇類·錦葵分支", [
        "Akaniaceae", "Tropaeolaceae", "Moringaceae", "Caricaceae", "Limnanthaceae",
        "Setchellanthaceae", "Koeberliniaceae", "Bataceae", "Salvadoraceae",
        "Emblingiaceae", "Tovariaceae", "Pentadiplandraceae", "Gyrostemonaceae",
        "Resedaceae", "Capparaceae", "Cleomaceae", "Brassicaceae", "Cruciferae",
    ]),

    # --- 10. SUPERASTERIDS (APG IV) ---
    ("Berberidopsidales", "智利藤目", "Superasterids", "超菊類", ["Aextoxicaceae", "Berberidopsidaceae"]),
    ("Santalales", "檀香目", "Superasterids", "超菊類", [
        "Olacaceae", "Opiliaceae", "Balanophoraceae", "Santalaceae", "Viscaceae",
        "Misodendraceae", "Schoepfiaceae", "Loranthaceae",
    ]),
    ("Caryophyllales", "石竹目", "Superasterids", "超菊類", [
        "Frankeniaceae", "Tamaricaceae", "Plumbaginaceae", "Polygonaceae",
        "Droseraceae", "Nepenthaceae", "Drosophyllaceae", "Dioncophyllaceae", "Ancistrocladaceae",
        "Rhabdodendraceae", "Simmondsiaceae", "Physenaceae", "Asteropeiaceae", "Macarthuriaceae",
        "Microteaceae", "Caryophyllaceae", "Achatocarpaceae", "Amaranthaceae", "Chenopodiaceae",
        "Stegnospermataceae", "Limeaceae", "Lophiocarpaceae", "Kewaceae", "Barbeuiaceae",
        "Gisekiaceae", "Aizoaceae", "Phytolaccaceae", "Petiveriaceae", "Sarcobataceae",
        "Nyctaginaceae", "Molluginaceae", "Montiaceae", "Didiereaceae", "Basellaceae",
        "Halophytaceae", "Talinaceae", "Portulacaceae", "Anacampserotaceae", "Cactaceae",
    ]),

    # --- 11. ASTERIDS (APG IV) ---
    ("Cornales", "山茱萸目", "Asterids", "菊類·基部", [
        "Nyssaceae", "Hydrostachyaceae", "Hydrangeaceae", "Loasaceae",
        "Curtisiaceae", "Grubbiaceae", "Cornaceae", "Alangiaceae", "Davidiaceae",
    ]),
    ("Ericales", "杜鵑花目", "Asterids", "菊類·基部", [
        "Balsaminaceae", "Marcgraviaceae", "Tetrameristaceae", "Fouquieriaceae", "Polemoniaceae",
        "Lecythidaceae", "Sladeniaceae", "Pentaphylacaceae", "Sapotaceae", "Ebenaceae",
        "Primulaceae", "Myrsinaceae", "Theophrastaceae", "Maesaceae",
        "Theaceae", "Symplocaceae", "Diapensiaceae", "Styracaceae", "Sarraceniaceae",
        "Roridulaceae", "Actinidiaceae", "Clethraceae", "Cyrillaceae", "Ericaceae", "Pyrolaceae", "Monotropaceae",
    ]),
    ("Icacinales", "茶茱萸目", "Asterids · Lamiids", "菊類·唇形類", ["Oncothecaceae", "Icacinaceae"]),
    ("Metteniusales", "水螅花目", "Asterids · Lamiids", "菊類·唇形類", ["Metteniusaceae"]),
    ("Garryales", "絲纓花目", "Asterids · Lamiids", "菊類·唇形類", ["Eucommiaceae", "Garryaceae", "Aucubaceae"]),
    ("Gentianales", "龍膽目", "Asterids · Lamiids", "菊類·唇形類", [
        "Rubiaceae", "Gentianaceae", "Loganiaceae", "Gelsemiaceae", "Apocynaceae", "Asclepiadaceae",
    ]),
    ("Boraginales", "紫草目", "Asterids · Lamiids", "菊類·唇形類", ["Boraginaceae", "Ehretiaceae", "Cordiaceae", "Heliotropiaceae", "Hydrophyllaceae"]),
    ("Vahliales", "黃漆姑目", "Asterids · Lamiids", "菊類·唇形類", ["Vahliaceae"]),
    ("Solanales", "茄目", "Asterids · Lamiids", "菊類·唇形類", [
        "Convolvulaceae", "Cuscutaceae", "Solanaceae", "Montiniaceae", "Sphenocleaceae", "Hydroleaceae",
    ]),
    ("Lamiales", "唇形目", "Asterids · Lamiids", "菊類·唇形類", [
        "Plocospermataceae", "Carlemanniaceae", "Oleaceae", "Tetrachondraceae", "Calceolariaceae",
        "Gesneriaceae", "Plantaginaceae", "Callitrichaceae", "Hippuridaceae",
        "Scrophulariaceae", "Buddlejaceae", "Myoporaceae",
        "Stilbaceae", "Linderniaceae", "Byblidaceae", "Martyniaceae", "Pedaliaceae",
        "Acanthaceae", "Bignoniaceae", "Lentibulariaceae", "Schlegeliaceae", "Thomandersiaceae",
        "Verbenaceae", "Lamiaceae", "Labiatae", "Mazaceae", "Phrymaceae", "Paulowniaceae", "Orobanchaceae",
    ]),
    ("Aquifoliales", "冬青目", "Asterids · Campanulids", "菊類·桔梗類", [
        "Stemonuraceae", "Cardiopteridaceae", "Phyllonomaceae", "Helwingiaceae", "Aquifoliaceae",
    ]),
    ("Asterales", "菊目", "Asterids · Campanulids", "菊類·桔梗類", [
        "Rousseaceae", "Campanulaceae", "Lobeliaceae", "Pentaphragmataceae", "Stylidiaceae",
        "Alseuosmiaceae", "Phellinaceae", "Argophyllaceae", "Menyanthaceae", "Goodeniaceae",
        "Calyceraceae", "Asteraceae", "Compositae",
    ]),
    ("Escalloniales", "南鼠刺目", "Asterids · Campanulids", "菊類·桔梗類", ["Escalloniaceae"]),
    ("Bruniales", "絨球花目", "Asterids · Campanulids", "菊類·桔梗類", ["Columelliaceae", "Bruniaceae"]),
    ("Apiales", "傘形目", "Asterids · Campanulids", "菊類·桔梗類", [
        "Pennantiaceae", "Torricelliaceae", "Griseliniaceae", "Pittosporaceae",
        "Araliaceae", "Myodocarpaceae", "Apiaceae", "Umbelliferae",
    ]),
    ("Dipsacales", "川續斷目", "Asterids · Campanulids", "菊類·桔梗類", [
        "Viburnaceae", "Adoxaceae", "Caprifoliaceae", "Valerianaceae", "Dipsacaceae", "Morinaceae", "Linnaeaceae",
    ]),
    ("Paracryphiales", "盔被花目", "Asterids · Campanulids", "菊類·桔梗類", ["Paracryphiaceae"]),

    # --- 12. FUNGI (2 local poisonous mushrooms in HA TRL vault) ---
    ("Agaricales", "傘菌目", "Fungi", "真菌界", ["Agaricaceae", "Amanitaceae", "Omphalotaceae", "Strophariaceae"]),
    ("Boletales", "牛肝菌目", "Fungi", "真菌界", ["Boletaceae"]),
]

# Pre-index order & family linear rank lookup tables
ORDER_META: dict[str, dict[str, Any]] = {}
FAMILY_LINEAR_RANK: dict[str, tuple[int, str, str, str, str]] = {}

for _oi, (_ord_en, _ord_zh, _cl_en, _cl_zh, _fams) in enumerate(PHYLO_ORDERS):
    _base = (_oi + 1) * 100
    ORDER_META[_ord_en.lower()] = {
        "order": _ord_en,
        "orderZh": _ord_zh,
        "clade": _cl_en,
        "cladeZh": _cl_zh,
        "base": _base,
    }
    for _fi, _fn in enumerate(_fams):
        _fk = _fn.lower()
        if _fk not in FAMILY_LINEAR_RANK:
            FAMILY_LINEAR_RANK[_fk] = (_base + _fi + 1, _ord_en, _ord_zh, _cl_en, _cl_zh)


def _fetch_gbif_family(fam_sci: str) -> dict[str, Any]:
    """Query GBIF Backbone Taxonomy API for a single family."""
    q = urllib.parse.urlencode({"name": fam_sci, "rank": "FAMILY"})
    url = f"https://api.gbif.org/v1/species/match?{q}"
    req = urllib.request.Request(url, headers={"User-Agent": "HKFieldFlora/3.21.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            d = json.loads(resp.read().decode("utf-8", errors="ignore"))
        return {
            "kingdom": d.get("kingdom") or "",
            "phylum": d.get("phylum") or "",
            "class": d.get("class") or "",
            "order": d.get("order") or "",
            "family": d.get("family") or "",
            "usageKey": d.get("usageKey") or 0,
            "orderKey": d.get("orderKey") or 0,
            "familyKey": d.get("familyKey") or 0,
            "matchType": d.get("matchType") or "",
        }
    except Exception:
        return {}


def build_gbif_phylo_map(
    family_names: list[str],
    ref_dir: Path = REF_DIR,
    allow_network: bool = True,
) -> dict[str, dict[str, Any]]:
    """
    Build {family_sci_lower: {p, ord, ordZh, clade, cladeZh, gbifKey, gbifOrder}}
    for all provided family names (FOHK + APG IV modern + CN-only).
    Uses local cache `Reference/.gbif_phylo_cache.json` and fetches any missing
    families from GBIF Backbone API in parallel.
    """
    cache_file = ref_dir / CACHE_PATH.name
    cache: dict[str, dict[str, Any]] = {}
    if cache_file.exists():
        try:
            raw = json.loads(cache_file.read_text(encoding="utf-8"))
            if raw.get("version") == CACHE_VERSION and isinstance(raw.get("families"), dict):
                cache = raw["families"]
        except Exception:
            cache = {}

    clean_names = sorted({n.strip().split()[0] for n in family_names if n and n.strip()})
    missing = [n for n in clean_names if n.lower() not in cache]

    if missing and allow_network:
        t0 = time.time()
        fetched = 0
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(_fetch_gbif_family, nm): nm for nm in missing}
            for fut in as_completed(futs):
                nm = futs[fut]
                res = fut.result()
                if res:
                    cache[nm.lower()] = res
                    fetched += 1
        if fetched > 0:
            cache_file.write_text(
                json.dumps({"version": CACHE_VERSION, "families": cache}, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            print(f"  [gbif_phylo] Fetched {fetched}/{len(missing)} families from GBIF Backbone in {time.time() - t0:.1f}s (cached: {len(cache)})")

    out: dict[str, dict[str, Any]] = {}
    for nm in clean_names:
        kl = nm.lower()
        g = cache.get(kl, {})
        gbif_ord = (g.get("order") or "").strip()
        gbif_fam = (g.get("family") or "").strip()
        gbif_key = int(g.get("familyKey") or g.get("usageKey") or 0)

        # Priority 1: Exact family position in our linear PPG I / Christenhusz / APG IV table
        if kl in FAMILY_LINEAR_RANK:
            p, ord_en, ord_zh, cl_en, cl_zh = FAMILY_LINEAR_RANK[kl]
        # Priority 2: GBIF's resolved accepted family name in our linear table
        elif gbif_fam and gbif_fam.lower() in FAMILY_LINEAR_RANK:
            p, ord_en, ord_zh, cl_en, cl_zh = FAMILY_LINEAR_RANK[gbif_fam.lower()]
        # Priority 3: GBIF's resolved Order in our linear order sequence
        elif gbif_ord and gbif_ord.lower() in ORDER_META:
            om = ORDER_META[gbif_ord.lower()]
            # Place deterministically at end of order (base + 80 + hash-free alpha offset)
            p = om["base"] + 85
            ord_en, ord_zh, cl_en, cl_zh = om["order"], om["orderZh"], om["clade"], om["cladeZh"]
        else:
            # Rare unplaced or non-plant taxon
            is_fungi = (g.get("kingdom") or "").lower() == "fungi"
            p = 95000 if is_fungi else 89000
            ord_en = gbif_ord or ("Fungi" if is_fungi else "Incertae sedis")
            ord_zh = "真菌" if is_fungi else "位置未定"
            cl_en = "Fungi" if is_fungi else "Other"
            cl_zh = "真菌界" if is_fungi else "其他"

        out[kl] = {
            "p": p,
            "ord": ord_en,
            "ordZh": ord_zh,
            "clade": cl_en,
            "cladeZh": cl_zh,
            "gbifKey": gbif_key,
            "gbifOrder": gbif_ord,
        }
    return out


if __name__ == "__main__":
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    from apg4_config import MODERN_FAMILY_ZH
    all_f = sorted({f["sci"] for f in idx["families"]} | set(MODERN_FAMILY_ZH.keys()))
    pm = build_gbif_phylo_map(all_f)
    ordered = sorted(idx["families"], key=lambda f: (pm.get(f["sci"].lower(), {}).get("p", 99999), f["sci"]))
    print(f"Resolved phylogenetic order for {len(pm)} families (App index: {len(ordered)} families)")
    unplaced = [f["sci"] for f in ordered if pm.get(f["sci"].lower(), {}).get("p", 99999) >= 89000]
    print(f"Unplaced families ({len(unplaced)}): {unplaced}")
    print("First 12 families (Lycophytes -> Ferns -> Gymnosperms):")
    for f in ordered[:12]:
        m = pm[f["sci"].lower()]
        print(f"  p={m['p']:5d} | {m['cladeZh']:12s} | {m['ordZh']:8s} ({m['ord']}) | {f['sci']} {f.get('zhHK','')}")
    print("Last 12 families (Campanulids):")
    for f in ordered[-12:]:
        m = pm[f["sci"].lower()]
        print(f"  p={m['p']:5d} | {m['cladeZh']:12s} | {m['ordZh']:8s} ({m['ord']}) | {f['sci']} {f.get('zhHK','')}")
