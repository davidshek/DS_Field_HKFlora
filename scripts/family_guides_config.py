"""
Hong Kong Field Identification Guides for Major Families (60+) & Key Genera (24+)
=================================================================================
Curated bilingual field mnemonics, 3-5 diagnostic bullet points, and look-alike
comparisons designed specifically for learning Hong Kong plants in the wild.
Combined in build_data.py with auto-aggregated species profiles for ALL 263 HK
families and 1,431 HK genera!
"""

FAMILY_GUIDES = {
    # ==================== TOP DICOT FAMILIES ====================
    "F_fabaceae": {
        "core": True,
        "tagZh": "蝶形花冠（旗瓣＋翼瓣＋龍骨瓣）＋ 莢果 ＋ 羽狀／三出複葉（葉枕）",
        "tagEn": "Papilionaceous corolla (standard, wings, keel) + Legume pod + Compound leaves with pulvinus",
        "keys": [
            ("複葉與葉枕", "多為三出複葉或奇數羽狀複葉，總葉柄及小葉柄基部常膨大成「葉枕」，具托葉與小托葉。"),
            ("蝶形花冠", "花兩側對稱，上方 1 枚最大「旗瓣」、兩側 2 枚「翼瓣」、下方 2 枚合包花蕊的「龍骨瓣」。"),
            ("果實", "典型莢果（沿背腹兩縫開裂），部分屬如山螞蝗呈一節節帶鉤毛的節莢。"),
        ],
        "lookalikes": "與蘇木科（花冠非蝶形，5 瓣較展開）及含羞草科（球形／穗狀小花、多數長雄蕊、二回羽狀複葉）合稱豆目三科。",
    },
    "F_caesalpiniaceae": {
        "core": True,
        "tagZh": "非蝶形 5 瓣展開花 ＋ 偶數／二回羽狀複葉（或羊蹄甲雙裂葉）＋ 莢果",
        "tagEn": "Spreading non-papilionaceous 5-petal flowers + Even-pinnate/bipinnate/2-lobed leaves + Pod",
        "keys": [
            ("葉型", "多為偶數羽狀複葉（決明屬）、二回羽狀複葉（鳳凰木、雲實屬）或先端二裂單葉（羊蹄甲屬）。"),
            ("花型", "5 枚花瓣常大而鮮豔展開（黃／紅／粉紫），不像蝶形花般緊合，雄蕊多 10 枚分離。"),
            ("果實", "長扁平或圓柱形莢果，種子常成列排列。"),
        ],
        "lookalikes": "決明屬無蝶形花冠；羊蹄甲屬（Bauhinia）雙裂葉極易認，常為香港市區與郊野代表樹種。",
    },
    "F_mimosaceae": {
        "core": True,
        "tagZh": "絨球／毛刷狀頭狀花序（雄蕊極多長伸出）＋ 二回羽狀複葉（或相思葉狀柄）＋ 莢果",
        "tagEn": "Fluffy globose heads/spikes with long stamens + Bipinnate leaves (or phyllodes) + Pod",
        "keys": [
            ("花序", "小花極細密集成金黃／白色／粉紅絨球狀頭狀花序或穗狀花序，視覺主體為大量伸出的長雄蕊。"),
            ("葉型", "絕大多數為細緻的二回羽狀複葉（銀合歡、楹樹、含羞草），葉柄常具蜜腺；台灣相思與耳果相思則特化為鐮刀狀「葉狀柄」。"),
            ("果實", "扁平帶狀莢果，常成束懸掛。"),
        ],
        "lookalikes": "極易憑「毛球花＋二回羽狀複葉＋莢果」跟其他豆科分開。",
    },
    "F_asteraceae": {
        "core": True,
        "tagZh": "頭狀花序（總苞包圍多朵小花似一朵花）＋ 瘦果頂端常具冠毛",
        "tagEn": "Involucrate capitulum (head mimicking 1 flower) + Achene often topped with pappus",
        "keys": [
            ("頭狀花序", "外圍由多片綠色總苞片包圍，內含大量管狀花與／或舌狀花，外觀似單朵花。"),
            ("果實與冠毛", "單種子瘦果，成熟時頂端常具白色毛狀冠毛（如蒲公英、飛機草）或倒刺（鬼針草）。"),
            ("習性", "香港 162 種絕大多數為路旁、草坡草本或攀援草質藤本（如薇甘菊）。"),
        ],
        "lookalikes": "不要把頭狀花序誤當成單朵花！掰開一朵看是否由數十朵獨立小花組成即可秒判。",
    },
    "F_euphorbiaceae": {
        "core": True,
        "tagZh": "單性花 ＋ 葉柄頂端常有 2 腺體 ＋ 3 室蒴果（部分具乳汁／星狀毛）",
        "tagEn": "Unisexual flowers + Often 2 petiole glands + 3-lobed schizocarpic capsule",
        "keys": [
            ("葉柄腺體與毛被", "香港木本大戟科（烏桕、山烏桕、野桐、白背葉、血桐）極常在葉柄頂端或葉基具 1 對明顯腺體，或葉背密被星狀毛／腺鱗。"),
            ("三室蒴果", "最穩陣鎖科特徵：果實幾乎全是 3 室（偶 2 或多室，如算盤子）分裂蒴果，熟時彈裂。"),
            ("花與汁液", "花小而單性（常無花瓣）；部分屬（大戟屬、烏桕、海漆）具白色乳汁，注意多數有毒。"),
        ],
        "lookalikes": "大戟科部分有乳汁物種易與桑科混淆，但大戟科無「環狀托葉痕」，且果為 3 室蒴果而非榕果。",
    },
    "F_rubiaceae": {
        "core": True,
        "tagZh": "單葉對生 ＋ 全緣 ＋ 葉柄間托葉（兩葉柄之間夾住或留橫線痕）＋ 子房下位",
        "tagEn": "Opposite simple entire leaves + Interpetiolar stipules + Inferior ovary",
        "keys": [
            ("野外黃金三寶", "記住「對生 ＋ 全緣 ＋ 葉柄間托葉」！雙手撥開對生葉節點，見到中間夾住一塊三角形托葉（或脫落橫痕）九成係茜草科。"),
            ("無乳汁", "折斷葉柄汁液清澈透明（與夾竹桃科相反）。"),
            ("花與果", "花冠合瓣管狀 4–5 裂（如龍船花、玉葉金花、梔子），果頂端常保留宿存萼片（子房下位證據）。"),
        ],
        "lookalikes": "與夾竹桃科對比：夾竹桃科無葉柄間托葉、常具白色乳汁；與桃金娘科對比：桃金娘科無托葉且葉具透明油點與邊脈。",
    },
    "F_lamiaceae": {
        "core": True,
        "tagZh": "四棱形莖 ＋ 對生葉（常芳香）＋ 二唇形花冠 ＋ 4 小堅果",
        "tagEn": "4-angled stem + Opposite aromatic leaves + 2-lipped corolla + 4 nutlets",
        "keys": [
            ("莖與葉", "幼莖橫切面明顯方形（四棱），單葉對生，搓揉常散發薄荷／羅勒／草本芳香。"),
            ("花序與花冠", "輪傘花序或總狀花序；花冠二唇形（上唇 2 裂、下唇 3 裂），雄蕊 4 枚（二強）或 2 枚。"),
            ("果實", "宿存花萼內藏 4 枚分離小堅果（子房 4 深裂）。"),
        ],
        "lookalikes": "與爵床科（無芳香、節膨大、葉具鐘乳體、彈裂蒴果）及馬鞭草科（多為木本灌木／喬木、漿果狀核果）區分。",
    },
    "F_verbenaceae": {
        "core": True,
        "tagZh": "木本灌木／喬木 ＋ 四棱嫩枝 ＋ 對生葉（常被星狀毛或臭味）＋ 核果",
        "tagEn": "Woody shrubs/trees + 4-angled twigs + Opposite leaves (often stellate-hairy) + Drupe",
        "keys": [
            ("代表大屬", "香港極常見紫珠屬（Callicarpa，紫色小果成團＋星狀毛）、大青屬（Clerodendrum，宿存紅萼襯藍黑果）、牡荊屬（Vitex，掌狀複葉）及馬櫻丹。"),
            ("莖葉", "嫩枝常四棱形，單葉對生（牡荊屬掌狀複葉），葉緣常鋸齒或全緣，搓揉常帶獨特草腥味。"),
            ("果實", "多為鮮豔漿果狀核果（紫、藍黑、紅或橙色）。"),
        ],
        "lookalikes": "現代 APG 將紫珠、大青、牡荊歸入唇形科，但《香港植物誌》維持於馬鞭草科；野外與傳統唇形科最大分別是本類多為木本並結肉質核果。",
    },
    "F_acanthaceae": {
        "core": True,
        "tagZh": "莖節膨大 ＋ 單葉對生 ＋ 葉面具細線狀鐘乳體 ＋ 顯眼苞片 ＋ 彈裂蒴果",
        "tagEn": "Swollen stem nodes + Opposite leaves with cystoliths + Conspicuous bracts + Elastic capsule",
        "keys": [
            ("微觀指紋", "放大鏡或對光細看葉面，常見極細白色短線紋（鐘乳體），莖節常明顯膨大微彎。"),
            ("苞片與花", "花常包藏在顯眼覆瓦狀苞片內（如老鼠簕、九頭獅子草、蝦衣花），花冠二唇形或漏斗狀。"),
            ("果實", "棒狀或橢圓形 2 瓣彈裂蒴果，內具小鉤（珠柄鉤）彈射種子。"),
        ],
        "lookalikes": "與唇形科對比：爵床科無薄荷香氣、具鐘乳體與 2 瓣蒴果而非 4 小堅果。",
    },
    "F_lauraceae": {
        "core": True,
        "tagZh": "常綠芳香木本 ＋ 互生全緣革質葉（常離基三出脈或葉背白粉）＋ 樟樹味",
        "tagEn": "Aromatic evergreen trees/shrubs + Alternate entire leathery leaves (often 3-veined/glaucous)",
        "keys": [
            ("搓葉聞香", "香港森林辨認樟科最快絕招：輕搓一片老葉聞到樟腦、肉桂或清辛香氣！"),
            ("葉片特徵", "單葉互生（偶近對生）、全緣、無托葉；樟屬（陰香／樟樹）具「離基三出脈」，潤楠／木薑子屬葉背常帶灰白粉。"),
            ("花與果", "花小黃綠色 3 基數，花藥瓣裂；果為黑紫色球形／橢圓形漿果狀核果，基部常托宿存果托或反折花被片。"),
        ],
        "lookalikes": "香港山林三大優勢樹科之一（樟科、殼斗科、山茶科）；樟科葉全緣有香氣，殼斗科與山茶科多無芳香且常見鋸齒。",
    },
    "F_moraceae": {
        "core": True,
        "tagZh": "白色乳汁 ＋ 頂芽大托葉（脫落留一圈環狀托葉痕）＋ 隱頭花序（榕果）／聚花果",
        "tagEn": "White milky latex + Terminal stipule leaving complete ring-scar + Fig (syconium) / Syncarp",
        "keys": [
            ("野外必殺三特徵", "1. 折葉有「白乳汁」；2. 枝頂有尖錐形大托葉包住嫩芽，甩落後枝條有一圈清晰「環狀托葉痕」；3. 葉多互生（對葉榕對生）。"),
            ("榕屬（Ficus）", "香港有 35 種！花藏於球形或梨形「榕果」內部，外表看不到花瓣，常成對生於葉腋或簇生老樹幹（老莖生花）。"),
            ("其他屬", "構樹、波羅蜜、柘樹等則結球狀肉質聚花果。"),
        ],
        "lookalikes": "木蘭科也有環狀托葉痕但「無白色乳汁」且搓揉具香氣；大戟科有白乳汁但「無環狀托葉痕」。",
    },
    "F_rosaceae": {
        "core": True,
        "tagZh": "互生鋸齒葉（或複葉）＋ 托葉 ＋ 5 瓣輻射對稱花 ＋ 多數雄蕊",
        "tagEn": "Alternate serrate/compound leaves + Stipules + 5-petaled regular flowers + Numerous stamens",
        "keys": [
            ("葉與刺", "單葉（春花、石斑木、山楂）或羽狀／掌狀複葉（懸鉤子屬、薔薇屬常具倒鉤皮刺），葉緣鋸齒明顯，具托葉。"),
            ("花型", "經典梅花／玫瑰型：5 枚離生花瓣（白／粉紅）配搭大量雄蕊，花托呈杯狀。"),
            ("果實", "多樣化：梨果（春花／石楠）、核果（梅／桃）或聚合小核果（懸鉤子／野莓）。"),
        ],
        "lookalikes": "香港郊野春花（Rhaphiolepis indica）與懸鉤子屬（Rubus）係行山最常見成員。",
    },
    "F_myrtaceae": {
        "core": True,
        "tagZh": "單葉對生（桉屬成年互生）＋ 全緣 ＋ 透明油點 ＋ 邊脈 ＋ 雄蕊多數如煙花",
        "tagEn": "Opposite entire leaves + Translucent oil dots + Intramarginal vein + Numerous stamens",
        "keys": [
            ("對光看葉", "將葉片對向天空，見到密集針孔狀透明油點，而且側脈在近葉緣處連成一條平行於葉緣的「邊脈」！"),
            ("代表種", "香港常見蒲桃屬（Syzygium，水翁／赤楠／海南蒲桃）、桃金娘（崗棯，三出脈＋葉背絨毛）、崗松（細針葉芳香）及紅膠木／桉樹。"),
            ("花與果", "雄蕊極多且長伸出（白色／粉紅／黃色），子房下位，果實多為紫黑／紅色漿果或木質蒴果。"),
        ],
        "lookalikes": "與茜草科區分：桃金娘科「無托葉」、搓揉有淡淡桉油／果香且葉有透明油點；與芸香科區分：芸香科多為互生複葉。",
    },
    "F_theaceae": {
        "core": True,
        "tagZh": "常綠互生革質鋸齒葉 ＋ 無托葉 ＋ 5 瓣白／紅大花配多數雄蕊 ＋ 木質蒴果",
        "tagEn": "Evergreen alternate leathery serrate leaves + Exstipulate + Many stamens + Woody capsule",
        "keys": [
            ("香港森林主角", "木荷（Schima）、香港大頭茶（Polyspora）、山茶屬（Camellia）、柃木屬（Eurya）與厚皮香皆係香港山頭最常見原生木本！"),
            ("葉片", "單葉互生、革質、無托葉、葉緣具細鋸齒（厚皮香全緣），老葉常在枯落前轉為鮮紅色（如木荷、大頭茶）。"),
            ("果實", "典型 5 瓣木質裂果（蒴果），大頭茶與木荷種子具膜質翅；柃木屬則結細小黑紫色漿果。"),
        ],
        "lookalikes": "與山礬科區分：山礬科多結藍／黑色核果且葉乾後泛黃綠色；與杜英科區分：杜英科葉柄兩端常膨大。",
    },
    "F_fagaceae": {
        "core": True,
        "tagZh": "常綠喬木 ＋ 互生革質葉（常有鋸齒）＋ 葇荑花序 ＋ 殼斗包橡果",
        "tagEn": "Evergreen forest trees + Alternate leathery leaves + Catkins + Acorn in cupule",
        "keys": [
            ("果實一秒鎖科", "地下拾到帶碗狀鱗片「殼斗」（柯屬、櫟屬／青岡）或帶刺毛殼斗（錐屬，如華南錐、羅浮錐）包住嘅橡果，100% 係殼斗科！"),
            ("葉片與樹皮", "單葉互生、厚革質，葉緣常上半部具粗鋸齒或全緣，葉背常有銀白或黃褐色鱗片／短毛。"),
            ("花序", "直立穗狀或下垂葇荑花序，春季滿山淡黃色極壯觀（帶特殊腥香氣）。"),
        ],
        "lookalikes": "無果時易與樟科混淆，但殼斗科搓葉「無樟腦香氣」，芽常被多片覆瓦狀鱗片包圍。",
    },
    "F_apocynaceae": {
        "core": True,
        "tagZh": "白色乳汁 ＋ 對生或輪生全緣葉（無托葉）＋ 風車狀旋轉花冠 ＋ 雙生蓇葖果",
        "tagEn": "White latex + Opposite/whorled entire exstipulate leaves + Contorted corolla + Paired follicles",
        "keys": [
            ("野外鎖科組合", "「對生或輪生全緣葉 ＋ 豐富白乳汁 ＋ 無托葉」！（香港代表：羊角拗、糖膠樹、夾竹桃、狗牙花、長春花、軟枝黃蟬）。"),
            ("花冠與果實", "5 裂花冠在花蕾期呈風車般旋轉排列；果實常成對張開呈牛角狀「雙生蓇葖果」，內含具銀白種毛的種子。"),
            ("安全提示", "全科多含強心苷類生物鹼，切勿誤食或讓乳汁沾眼。"),
        ],
        "lookalikes": "與茜草科對比：夾竹桃科無葉柄間托葉且具大量白乳汁；與蘿藦科極近（蘿藦科多為纏繞藤本且具花粉塊與明顯副花冠）。",
    },
    "F_asclepiadaceae": {
        "core": True,
        "tagZh": "白色乳汁 ＋ 纏繞藤本 ＋ 對生全緣葉 ＋ 具星狀副花冠 ＋ 雙生蓇葖果",
        "tagEn": "Milky latex + Twining vines + Opposite entire leaves + Corona + Paired follicles",
        "keys": [
            ("習性", "香港 23 種絕大多數為纏繞草質或木質藤本（如球蘭、匙羹藤、馬利筋、娃兒藤），折斷流出白色乳汁。"),
            ("花部特色", "多呈傘形聚傘花序，花冠內側具精緻「副花冠」，花粉聚成花粉塊。"),
            ("果實", "雙生或單生蓇葖果，成熟裂開釋出帶白色長絲毛的種子隨風飛散。"),
        ],
        "lookalikes": "現代 APG 已併入夾竹桃科，但《香港植物誌》獨立成科；野外多見為具乳汁之對生葉纏繞藤。",
    },
    "F_convolvulaceae": {
        "core": True,
        "tagZh": "纏繞草質藤本（常具少量乳汁）＋ 互生心形／掌裂葉 ＋ 大喇叭漏斗花冠",
        "tagEn": "Twining herbaceous vines + Alternate cordate/lobed leaves + Funnelform corolla",
        "keys": [
            ("花型最易認", "典型牽牛花式合瓣漏斗狀／鐘狀花冠（5 瓣癒合成整片喇叭，芽時扭旋），朝開午謝。"),
            ("葉與莖", "互生心形、箭形或掌狀裂葉（番薯屬、魚黃草、五爪金龍、馬鞍藤）；菟絲子屬則退化為黃色無葉寄生絲藤。"),
            ("果實", "球形蒴果，常包於宿存增大花萼內。"),
        ],
        "lookalikes": "與葫蘆科對比：旋花科靠「莖身纏繞」而「無捲鬚」；葫蘆科則必有捲鬚。",
    },
    "F_solanaceae": {
        "core": True,
        "tagZh": "互生葉（常被星狀毛或具刺）＋ 5 裂輻射花冠配聚藥雄蕊 ＋ 宿存萼漿果",
        "tagEn": "Alternate leaves (often stellate/prickly) + 5-lobed corolla & connivent anthers + Berry",
        "keys": [
            ("花部招牌", "花冠常星狀 5 裂或鐘狀（白／紫／黃），5 枚鮮黃色花藥常緊靠聚成圓錐狀（如水茄、龍葵、假煙葉樹）。"),
            ("毛被與刺", "茄屬常密被星狀毛並具皮刺，搓揉常帶獨特茄青味。"),
            ("果實", "球形漿果（紅、黃、黑或綠），基部緊貼 5 裂宿存花萼。"),
        ],
        "lookalikes": "假煙葉樹（Solanum erianthum）密被厚絨星狀毛極似野桐，但葉無腺體且結黃色球形漿果。",
    },
    "F_polygonaceae": {
        "core": True,
        "tagZh": "莖節具膜質筒狀「托葉鞘（Ochrea）」＋ 互生葉 ＋ 穗狀小花 ＋ 三棱瘦果",
        "tagEn": "Tubular stipule sheath (ochrea) at nodes + Alternate leaves + Spikes + 3-angled achene",
        "keys": [
            ("一秒鎖科神技", "低頭看莖節！葉柄基部有一圈包住莖幹的紙質／膜質「筒狀托葉鞘」（邊緣常具纖毛），見到即 100% 鎖定蓼科！"),
            ("生境與代表", "香港常見於溪旁濕地與路旁：火炭母（白肉質萼包黑果）、頭花蓼、杠板歸（三角形葉＋倒刺）及各種春蓼。"),
            ("花與果", "無真正花瓣，花被 5 裂呈白／粉紅色，果為黑褐色三棱形或扁平小瘦果。"),
        ],
        "lookalikes": "鴨跖草科也有閉合葉鞘但係平行脈單子葉；蓼科為網狀脈雙子葉且托葉鞘多乾膜質。",
    },
    "F_rutaceae": {
        "core": True,
        "tagZh": "透明油點 ＋ 強烈柑橘／花椒香氣 ＋ 多為羽狀／三出複葉（或單身複葉有翼柄）",
        "tagEn": "Translucent oil dots + Strong citrus/peppery scent + Pinnate/3-foliolate leaves",
        "keys": [
            ("對光聞香", "對天照葉見密布透明油點，輕揉散發檸檬、柑橘或花椒香氣！"),
            ("葉型與刺", "多為羽狀複葉（兩面針、簕欓花椒、九里香、黃皮）或三出複葉（三椏苦、山油柑），常具皮刺或枝刺。"),
            ("果實", "柑果、漿果或成熟開裂露亮黑種子的蓇葖／蒴果（花椒屬）。"),
        ],
        "lookalikes": "與桃金娘科區分：桃金娘科為對生單葉；芸香科除山油柑外多為互生複葉（三椏苦雖對生但為三出複葉）。",
    },
    "F_malvaceae": {
        "core": True,
        "tagZh": "星狀毛 ＋ 掌狀脈／掌裂互生葉 ＋ 韌皮纖維 ＋ 單體雄蕊管（柱狀花蕊）",
        "tagEn": "Stellate hairs + Palmate-veined/lobed leaves + Fibrous bark + Monadelphous stamen column",
        "keys": [
            ("花部無敵特徵", "無數雄蕊的花絲連合成一條長管包住花柱（單體雄蕊柱），如大紅花、黃槿、木芙蓉、磨盤草、肖梵天花！"),
            ("葉與毛被", "單葉互生、掌狀基出脈，常心形或掌狀裂，全株普遍被星狀毛，花萼外常具副萼。"),
            ("果實", "5 室蒴果或分果（磨盤草形似小磨盤，梵天花具鉤刺黏人）。"),
        ],
        "lookalikes": "與梧桐科、椴樹科近緣（皆具星狀毛與掌狀脈），但錦葵科花藥 1 室且單體雄蕊管最明顯。",
    },
    "F_urticaceae": {
        "core": True,
        "tagZh": "林下陰濕草本／灌木 ＋ 三出脈鋸齒葉 ＋ 鐘乳體（部分具刺毛）＋ 細小綠色花團",
        "tagEn": "Shade-loving herbs/shrubs + 3-veined serrate leaves + Cystoliths + Tiny green flower clusters",
        "keys": [
            ("葉片特色", "多為三出脈（或離基三出脈）粗鋸齒葉，乾時葉面可見細點或短線狀鐘乳體（苧麻、糯米團、冷水花、赤車使者）。"),
            ("刺毛警示", "部分屬（如蕁麻、蠍子草）具中空毒刺毛，行山林蔭溪旁遇見勿徒手摸！"),
            ("花序", "腋生極細小綠色單性花團，無花瓣。"),
        ],
        "lookalikes": "桑科多有白色乳汁；蕁麻科汁液清澈透明、絕無乳汁。",
    },
    "F_myrsinaceae": {
        "core": True,
        "tagZh": "林下常綠灌木 ＋ 互生革質葉具透明／黑色腺點 ＋ 葉緣常波狀鈍齒 ＋ 球形紅／黑核果",
        "tagEn": "Understory evergreen shrubs + Alternate gland-dotted leaves + Globose red/black berries",
        "keys": [
            ("香港林下常客", "硃砂根、羅傘樹、紫金牛、九管血、密花樹（打鐵樹）及酸藤子（藤本）皆屬本科！"),
            ("葉片特徵", "單葉互生（無托葉），葉片特別是葉緣波狀齒凹處常見明顯黑色或透明腺點／腺條。"),
            ("花與果", "花小星狀 5 裂（白／粉紅），雄蕊與花瓣對生；秋冬結成串亮紅或紫黑色球形核果狀漿果。"),
        ],
        "lookalikes": "與芸香科對比：紫金牛科為單葉、搓揉無柑橘香；與冬青科對比：紫金牛科葉片與花瓣皆有明顯腺點。",
    },
    "F_cucurbitaceae": {
        "core": True,
        "tagZh": "草質藤本 ＋ 葉腋側生捲鬚 ＋ 互生掌狀裂粗糙葉 ＋ 單性 5 裂黃／白花 ＋ 瓠果",
        "tagEn": "Herbaceous vines + Lateral tendrils + Rough palmately lobed leaves + Unisexual flowers + Pepo",
        "keys": [
            ("捲鬚位置", "捲鬚生於葉柄基部一側（常分叉螺旋捲曲），莖多粗糙被硬毛。"),
            ("花與果", "單性花，花冠 5 裂多呈黃色或白色（如栝樓絲狀流蘇白瓣、老鼠拉冬瓜、木鱉子），結肉質瓜狀瓠果。"),
        ],
        "lookalikes": "葡萄科捲鬚「與葉對生」且多為木質藤本；西番蓮科捲鬚生於葉腋正中且花具醒目絲狀副花冠。",
    },
    "F_oleaceae": {
        "core": True,
        "tagZh": "對生葉（單葉或羽狀／三出複葉）＋ 4 裂星狀花冠 ＋ 雄蕊僅 2 枚",
        "tagEn": "Opposite leaves (simple or compound) + 4-lobed corolla + Strictly 2 stamens",
        "keys": [
            ("雄蕊 2 枚鐵律", "打開花冠見到整齊 4 裂（偶多裂如素馨）而雄蕊只有「2 枚」，幾乎必中木犀科！"),
            ("代表植物", "香港常見女貞（Ligustrum）、桂花（木犀）、素馨／茉莉類木質藤本（Jasminum）及白蠟樹／流蘇樹。"),
            ("無托葉無乳汁", "對生葉無托葉、無乳汁，常具芳香白花，結藍黑色核果或雙生漿果。"),
        ],
        "lookalikes": "與茜草科對比：木犀科「無托葉」且雄蕊 2 枚（茜草科有托葉且雄蕊 4–5 枚）。",
    },
    "F_aquifoliaceae": {
        "core": True,
        "tagZh": "香港極常見常綠喬灌木（冬青屬）＋ 互生革質葉 ＋ 細小 4–6 瓣白花 ＋ 成簇亮紅／黑球果",
        "tagEn": "Evergreen trees/shrubs (Ilex) + Alternate leathery leaves + Tiny 4-6-merous flowers + Red/black drupes",
        "keys": [
            ("香港單屬大科", "香港冬青科全屬冬青屬（Ilex，21 種！如鐵冬青、梅葉冬青、毛冬青、榕葉冬青、灰冬青）。"),
            ("野外識別", "常綠（梅葉冬青落葉），單葉互生、具微小早落黑點托葉；雌雄異株，葉腋簇生細小 4–6 數白／綠白花。"),
            ("果實", "鮮紅色（或黑色）球形核果，內含 4–6 枚分核，頂端保留扁盤狀宿存柱頭。"),
        ],
        "lookalikes": "無花果時易與山茶科／紫金牛科混淆，留意冬青屬葉面中脈常明顯下凹、嫩枝常灰白帶縱稜、果內有多枚分核。",
    },
    "F_apiaceae": {
        "core": True,
        "tagZh": "芳香草本 ＋ 中空莖 ＋ 葉柄基部膨大成鞘 ＋ 複傘形花序 ＋ 雙懸果",
        "tagEn": "Aromatic herbs + Hollow stems + Sheathing petiole base + Compound umbels + Schizocarp",
        "keys": [
            ("花序與氣味", "典型雨傘骨狀「複傘形花序」（天胡荽／積雪草為單傘形），搓揉具芹菜／胡蘿蔔香味。"),
            ("葉柄鞘", "葉多細裂複葉（天胡荽／積雪草圓腎形單葉），葉柄基部擴大成鞘抱莖。"),
            ("果實", "乾雙懸果，成熟分裂為 2 枚具縱稜分果。"),
        ],
        "lookalikes": "與木本的五加科係姊妹科（同樣傘形花序＋抱莖葉柄基），區別在於傘形科為草本且結乾雙懸果。",
    },
    "F_bignoniaceae": {
        "core": True,
        "tagZh": "對生羽狀／掌狀複葉（喬木或木質藤）＋ 大型鮮豔鐘狀／喇叭花 ＋ 長蒴果含膜質翅籽",
        "tagEn": "Opposite compound leaves + Large showy trumpet flowers + Long capsule with winged seeds",
        "keys": [
            ("葉序與葉型", "木本喬木（菜豆樹、火焰木、藍花楹、風鈴木、木蝴蝶）或木質藤（凌霄、炮仗花），絕大多數為「對生」羽狀或掌狀複葉。"),
            ("花與果", "極醒目大型兩側對稱漏斗／鐘狀花；長條形或刀鞘狀 2 瓣裂蒴果，內藏大量極薄透明雙翅種子。"),
        ],
        "lookalikes": "香港市區與村邊觀花喬木常客，憑「對生複葉＋大喇叭花＋長豆莢狀裂果內有透明翅籽」極易辨認。",
    },
    "F_celastraceae": {
        "core": True,
        "tagZh": "喬灌木或木質藤 ＋ 鋸齒葉 ＋ 顯眼肉質花盤 ＋ 裂果露出鮮紅／橙紅假種皮",
        "tagEn": "Trees/shrubs/lianas + Serrate leaves + Prominent fleshy disc + Capsule with red/orange aril",
        "keys": [
            ("花盤與假種皮", "花小黃綠色 4–5 數，中央有極顯眼扁平肉質花盤；成熟蒴果開裂後露出鮮橙紅或紅色肉質假種皮（南蛇藤、衛矛、美登木）！"),
            ("葉序", "衛矛屬對生、南蛇藤／美登木屬互生，多革質或紙質具細鋸齒，枝條常呈四棱或具皮孔。"),
        ],
        "lookalikes": "開裂果露出橙紅假種皮係秋冬行山最醒目特徵。",
    },
    "F_sterculiaceae": {
        "core": True,
        "tagZh": "星狀毛 ＋ 掌狀脈互生葉 ＋ 葉柄兩端常膨大（葉枕）＋ 鮮紅蓇葖果／蒴果",
        "tagEn": "Stellate hairs + Palmate-veined leaves + Swollen petiole ends + Red follicles / Capsules",
        "keys": [
            ("葉柄膨大＋星狀毛", "葉片多掌狀脈或分裂，葉柄上下兩端常明顯膨大（如假蘋婆、銀葉樹、梭羅樹），嫩枝及花果常密被星狀毛。"),
            ("代表種", "香港極易認：假蘋婆（Sterculia lanceolata，鮮紅五星裂開蓇葖果掛黑籽）、山芝麻（兩側對稱花＋長筒星毛果）、銀葉樹（濱海大板根＋葉背銀鱗）。"),
        ],
        "lookalikes": "與錦葵科極近（現代併入廣義錦葵科），但梧桐科花藥 2 室且多具離生蓇葖果。",
    },
    "F_vitaceae": {
        "core": True,
        "tagZh": "木質／草質藤本 ＋ 捲鬚（或花序）與葉「對生」＋ 漿果",
        "tagEn": "Climbers + Tendrils (or inflorescences) STRICTLY OPPOSITE the leaves + Berries",
        "keys": [
            ("一秒鎖科鐵律", "睇清楚捲鬚生喺邊：葡萄科（蛇葡萄、烏蘞莓、白粉藤、崖爬藤）嘅捲鬚永遠生喺「葉片嘅正對面（與葉對生）」！"),
            ("葉型", "單葉掌狀脈／裂葉、三出複葉或鳥足狀 5 小葉複葉，葉緣常有銳鋸齒。"),
            ("果實", "球形多汁漿果，熟時常紫黑、藍紫或橙紅色。"),
        ],
        "lookalikes": "葫蘆科捲鬚生於葉腋側面、西番蓮科生於葉腋正中、菝葜科成對生於葉柄基部——唯獨葡萄科與葉對生！",
    },
    "F_symplocaceae": {
        "core": True,
        "tagZh": "香港常見常綠喬灌木（山礬屬）＋ 互生鋸齒葉乾後常泛黃綠 ＋ 5 瓣白花多雄蕊 ＋ 壺形藍黑核果",
        "tagEn": "Evergreen trees/shrubs (Symplocos) + Leaves drying yellowish-green + White many-stamen flowers + Urn-shaped drupe",
        "keys": [
            ("單屬大科（16 種）", "香港山林極常見（如華山礬、老鼠矢、羊舌樹、光葉山礬），因體內累積鋁離子，葉片老化或壓成標本常泛「黃綠色」！"),
            ("花與果", "腋生總狀／穗狀花序，細小芳香 5 瓣白花配一團多數雄蕊；成熟結壺形或卵球形藍紫／黑色核果，頂端留宿存萼齒。"),
        ],
        "lookalikes": "與山茶科對比：山礬科花小成串且結漿果狀核果（山茶科多單生大花與木質蒴果）。",
    },
    "F_melastomataceae": {
        "core": True,
        "tagZh": "對生葉 ＋ 3–7 條弧形基出脈（三至五出脈）＋ 糙伏毛 ＋ 鮮紫紅 5 瓣花配異型彎曲雄蕊",
        "tagEn": "Opposite leaves + 3-7 curved basal veins + Strigose hairs + Purple/pink flowers with curved anthers",
        "keys": [
            ("行山最易認大科之一", "見到「對生葉 ＋ 3 至 5 條從葉基直弧至葉尖嘅明顯主脈 ＋ 摸落刮手嘅糙伏毛」，幾乎 100% 係野牡丹科（野牡丹、毛菍、地菍、桃金娘除外）！"),
            ("花蕊奇觀", "5 瓣紫紅／粉紅花中央有長短兩組彎曲如鐮刀嘅黃／紫色雄蕊（花藥頂孔開裂）。"),
            ("果實", "壺形肉質蒴果或漿果，外被鱗片狀糙伏毛。"),
        ],
        "lookalikes": "桃金娘（桃金娘科）亦對生三出脈，但桃金娘葉背係「柔軟灰白絨毛」且無糙伏毛，雄蕊直立極多數。",
    },
    "F_magnoliaceae": {
        "core": True,
        "tagZh": "大型頂芽托葉留完整「環狀托葉痕」＋ 無乳汁 ＋ 芳香全緣革質葉 ＋ 聚合蓇葖果",
        "tagEn": "Complete stipule ring-scars + NO latex + Aromatic entire leaves + Cone-like aggregate follicles",
        "keys": [
            ("環狀托葉痕＋無乳汁", "枝條每節一圈完整托葉環痕，折斷無白色乳汁，搓揉樹皮與葉片常具清香（香港木蘭、香港含笑、大葉木蘭、白蘭）。"),
            ("花與果", "單生大型芳香花（6–12 枚花被片、多數螺旋排列雄蕊與雌蕊），果為長穗狀或球狀聚合蓇葖果，熟時開裂露出鮮紅假種皮種子。"),
        ],
        "lookalikes": "桑科榕屬同樣有環狀托葉痕，但桑科「必定有白色乳汁」，木蘭科完全無乳汁！",
    },
    "F_hamamelidaceae": {
        "core": True,
        "tagZh": "星狀毛 ＋ 互生葉（常掌裂或三出脈）＋ 頭狀／穗狀花序 ＋ 木質 2 瓣尖喙蒴果",
        "tagEn": "Stellate hairs + Alternate leaves + Heads/spikes + Woody 2-valved beaked capsules",
        "keys": [
            ("香港賞花賞葉名種雲集", "楓香（3 裂紅葉＋刺球聚花果）、吊鐘以外嘅紅花荷（吊鐘王，粉紅鐘狀大花）、檵木（白流蘇帶狀花瓣）、蚊母樹！"),
            ("果實特徵", "木質 2 室蒴果，成熟頂端 2 瓣開裂並帶 2 枚宿存尖喙（花柱）。"),
        ],
        "lookalikes": "紅花荷常被誤認作杜鵑花科吊鐘，但紅花荷為大型頭狀花序包被粉紅總苞片，葉厚革質長柄、葉背灰白、具羽狀側脈 7–9 對（基部偶具不明顯三出脈）。",
    },
    "F_ericaceae": {
        "core": True,
        "tagZh": "香港春季山頭賞花主角（杜鵑屬、吊鐘花、烏飯樹）＋ 互生常綠革質葉 ＋ 花藥頂孔開裂",
        "tagEn": "HK spring mountain flora (Rhododendron, Enkianthus, Vaccinium) + Alternate leathery leaves + Poricidal anthers",
        "keys": [
            ("代表種", "香港 6 種原生杜鵑（映山紅、華麗杜鵑、羊角杜鵑、香港杜鵑、南華杜鵑、毛葉杜鵑）、香港吊鐘花（Enkianthus quinqueflorus，農曆新年名花）及米飯花（烏飯樹）。"),
            ("花部特色", "鐘狀或漏斗狀合瓣花冠，花藥頂端開小孔散粉；杜鵑屬常於枝頂假輪生並被扁平糙毛或鱗片。"),
        ],
        "lookalikes": "吊鐘花屬全株無毛、嫩枝常紅、葉集生枝頂且為鐘狀垂懸粉紅花。",
    },
    "F_araliaceae": {
        "core": True,
        "tagZh": "掌狀複葉／羽狀複葉（葉柄基部膨大抱莖）＋ 圓錐狀傘形花序 ＋ 球形漿果狀核果",
        "tagEn": "Palmate/pinnate compound leaves (clasping petiole base) + Panicled umbels + Globose drupes",
        "keys": [
            ("香港郊野極常見", "鵝掌柴／鴨腳木（Schefflera heptaphylla，香港冬天重要蜜源大樹！）、五加屬（帶刺）、楤木屬（多刺二回羽狀複葉）及樹參（變異裂葉）。"),
            ("葉柄與花序", "小葉常呈手掌狀排列，葉柄基部擴大微抱莖；冬季開大量由小傘形花序組成的大型圓錐花序，結紫黑色圓果。"),
        ],
        "lookalikes": "鴨腳木掌狀複葉易與木棉或牡荊混淆，但木棉樹幹具瘤刺、牡荊為對生葉且葉背灰白。",
    },
    "F_annonaceae": {
        "core": True,
        "tagZh": "互生二列全緣葉（無托葉、搓揉有清辛味）＋ 3 萼 6 厚花瓣 ＋ 念珠狀／聚生漿果",
        "tagEn": "2-ranked alternate entire exstipulate leaves + 3 sepals & 6 thick petals + Moniliform apocarpous berries",
        "keys": [
            ("二列葉＋韌樹皮", "單葉互生排成平整兩列（如羽毛般左右分開），全緣無托葉，嫩枝樹皮可撕成長條纖維，常有清香（紫玉盤、假鷹爪、瓜馥木、香港鷹爪花）。"),
            ("花與果", "花常下垂具 3 枚萼片＋內外兩輪共 6 枚肥厚花瓣；多心皮離生，結成串似念珠或佛手狀的聚合漿果！"),
        ],
        "lookalikes": "枝葉二列外觀似大戟科算盤子屬或葉下珠屬，但番荔枝科樹皮極韌有清香、花大而厚肉且果為聚合果。",
    },
    "F_caprifoliaceae": {
        "core": True,
        "tagZh": "木質藤本或灌木 ＋ 對生單葉（無托葉）＋ 成對二唇形／傘房白花 ＋ 漿果／核果",
        "tagEn": "Woody vines/shrubs + Opposite exstipulate leaves + Paired bilabiate/corymbose flowers + Berries",
        "keys": [
            ("香港代表", "華南忍冬（金銀花 Lonicera，纏繞藤本、花成對生於葉腋、初開白色後轉金黃！）及莢蒾屬（Viburnum，如呂宋莢蒾／蝴蝶戲珠花，頂生傘房花序結鮮紅扁核果）。"),
            ("葉序", "單葉對生，絕無葉柄間托葉（與茜草科區別）。"),
        ],
        "lookalikes": "與茜草科對比：忍冬科沒有夾在對生葉柄之間的托葉。",
    },
    "F_ulmaceae": {
        "core": True,
        "tagZh": "互生單葉 ＋ 三出脈 ＋ 葉基明顯偏斜歪斜 ＋ 粗糙葉面 ＋ 小核果",
        "tagEn": "Alternate simple leaves + 3-veined + Strongly oblique base + Rough surface + Small drupe",
        "keys": [
            ("野外必殺特徵", "香港常見朴樹（Celtis）、山黃麻（Trema，先鋒速生樹）及糙葉樹：見到「互生二列葉 ＋ 基出三出脈 ＋ 葉基明顯左右唔對稱（歪斜）＋ 葉面粗糙」即中！"),
            ("果實", "細小單生或成簇球形核果（橙紅／黑紫），極受雀鳥喜愛。"),
        ],
        "lookalikes": "山黃麻葉面極粗糙且葉背灰白短毛，常生長於香港新闢路旁或山火後先鋒林地。",
    },
    "F_elaeocarpaceae": {
        "core": True,
        "tagZh": "常綠喬木 ＋ 互生鋸齒葉 ＋ 葉柄兩端膨大（老葉轉鮮紅）＋ 流蘇撕裂白花瓣 ＋ 藍／綠核果",
        "tagEn": "Evergreen trees + Alternate serrate leaves + Swollen petiole ends + Fringed white petals + Blue drupes",
        "keys": [
            ("老葉轉紅＋膨大葉柄", "香港常見水石榕、山杜英、杜英與猴歡喜：葉片常集生枝端，葉柄頂端與基部膨大，樹冠中零星夾雜鮮紅色老葉極易遠認！"),
            ("花與果", "白色倒吊花瓣先端呈精緻「流蘇狀細裂」；成熟結橄欖狀藍紫色核果（猴歡喜則結帶長刺木質蒴果）。"),
        ],
        "lookalikes": "與山茶科同會零星紅老葉，但杜英科葉柄兩端膨大、總狀花序白流蘇花瓣及藍橄欖果極具辨識度。",
    },
    "F_tiliaceae": {
        "core": True,
        "tagZh": "星狀毛 ＋ 互生三出脈鋸齒葉 ＋ 5 瓣黃／白花多雄蕊 ＋ 梨形核果／刺果",
        "tagEn": "Stellate hairs + Alternate 3-veined serrate leaves + Many stamens + Pear-shaped drupes/burrs",
        "keys": [
            ("香港郊野極常見", "破布葉／布渣葉（Microcos paniculata，涼茶原料，葉三出脈＋梨形果）、刺蒴麻（帶鉤刺圓果）及扁擔杆。"),
            ("特徵", "樹皮富纖維，嫩枝與花序被星狀毛，單葉互生具托葉，雄蕊多數分離。"),
        ],
        "lookalikes": "破布葉（布渣葉）在香港山坡極普遍，三出脈＋倒卵狀長圓形葉＋頂生圓錐花序黃白花極好認。",
    },
    "F_clusiaceae": {
        "core": True,
        "tagZh": "對生革質全緣葉（無托葉）＋ 細密平行側脈 ＋ 黃色／乳白色樹脂汁液",
        "tagEn": "Opposite leathery entire leaves + Fine parallel lateral veins + Yellow/milky resinous sap",
        "keys": [
            ("香港代表", "嶺南山竹子（Garcinia oblongifolia，山桔仔，香港森林極常見，小枝四棱、切枝有淡黃樹液）、紅厚殼（瓊崖海棠，側脈極細密如梳齒！）及黃牛木。"),
            ("果實", "球形肉質漿果（似迷你山竹），頂端保留盾狀柱頭（黃牛木則為開裂蒴果含翅籽）。"),
        ],
        "lookalikes": "對生全緣革質葉易與夾竹桃科／桃金娘科混淆，但山竹子科汁液多呈「黃色」且無油點。",
    },
    "F_anacardiaceae": {
        "core": True,
        "tagZh": "互生羽狀複葉（芒果單葉）＋ 樹脂樹皮（部分漆樹致敏！）＋ 圓錐小花 ＋ 核果",
        "tagEn": "Alternate pinnate leaves (simple in Mango) + Resinous bark (some allergenic!) + Panicles + Drupes",
        "keys": [
            ("香港常見種", "野漆樹（Toxicodendron succedaneum，秋季全樹鮮紅極美，但樹液接觸會引起嚴重過敏！）、鹽膚木（葉軸具翅）、人面子、嶺南酸棗及芒果。"),
            ("特徵", "枝皮具樹脂道，無托葉，常為奇數羽狀複葉；果實為歪斜扁球形核果。"),
        ],
        "lookalikes": "行山欣賞紅葉見到奇數羽狀複葉全緣小葉的野漆樹時，切記「眼看手勿動」！",
    },
    "F_meliaceae": {
        "core": True,
        "tagZh": "互生羽狀／二回羽狀複葉 ＋ 無透明油點 ＋ 雄蕊連合成管狀（雄蕊管）",
        "tagEn": "Alternate pinnate/bipinnate leaves + No oil dots + Stamens fused into a staminal tube",
        "keys": [
            ("香港代表", "苦楝（Melia azedarach，二回羽狀複葉、春天淡紫花、黃色圓果）、米仔蘭（樹蘭，黃色米粒清香小花）、香港樫木與非洲桃花心木。"),
            ("花部指紋", "花小 4–5 數，雄蕊花絲連合成杯狀或筒狀「雄蕊管」包住雌蕊。"),
        ],
        "lookalikes": "與芸香科對比：楝科葉片對光「無透明油點」，亦無柑橘香氣。",
    },
    "F_sapindaceae": {
        "core": True,
        "tagZh": "偶數羽狀複葉（先端常有小尖突）＋ 圓錐小花 ＋ 肉質假種皮果／氣囊蒴果",
        "tagEn": "Even-pinnate leaves (often with tiny rachis tip) + Panicles + Arillate fruits / Inflated capsules",
        "keys": [
            ("香港代表", "龍眼、荔枝、台灣欒樹、無患子、車桑子（單葉具黏液）及倒地鈴（草質藤本具燈籠狀氣囊果）。"),
            ("偶數羽狀複葉", "多為偶數羽狀複葉（頂小葉常退化為一細小尖尾），小葉常互生或近對生，無托葉。"),
        ],
        "lookalikes": "偶數羽狀複葉與蘇木科相似，但無患子科果實絕非莢果，花小而帶明顯花盤。",
    },
    "F_scrophulariaceae": {
        "core": True,
        "tagZh": "草本 ＋ 對生或互生葉 ＋ 兩側對稱二唇形花冠（常帶喉部斑紋）＋ 多籽 2 室蒴果",
        "tagEn": "Herbs + Opposite/alternate leaves + Bilabiate corolla + Many-seeded 2-locular capsule",
        "keys": [
            ("香港常見屬", "母草屬（Lindernia）、蝴蝶草／藍豬耳屬（Torenia）、通泉草、毛麝香（全株腺毛強香）、野甘草及獨腳金。"),
            ("特徵", "無薄荷芳香、無鐘乳體；果為球形至長圓形蒴果，內含數十至上百粒細小種子。"),
        ],
        "lookalikes": "與唇形科對比：玄參科結多籽蒴果（非 4 小堅果）；與爵床科對比：無鐘乳體與彈裂珠柄鉤。",
    },
    "F_rhamnaceae": {
        "core": True,
        "tagZh": "常具鉤刺／托葉刺之攀援灌木 ＋ 三出脈或平行弧狀側脈 ＋ 雄蕊與小花瓣對生",
        "tagEn": "Often spiny/scrambling shrubs + 3-veined or arcuate veins + Stamens opposite tiny petals",
        "keys": [
            ("香港常見代表", "雀梅藤（Sageretia thea，對生細齒葉＋枝刺）、馬甲子（三出脈＋成對托葉刺＋飛碟翅果）、鐵包金（Berchemia，側脈極整齊平行弧伸＋黑紫長核果）與勾兒茶。"),
            ("花部特色", "花極小黃綠色，5 枚兜狀小花瓣恰好包住與其對生的 5 枚雄蕊。"),
        ],
        "lookalikes": "鐵包金葉脈整齊平行極似茶葉或紅背山麻桿，但葉全緣且常呈藤本狀攀援。",
    },
    "F_piperaceae": {
        "core": True,
        "tagZh": "膨大莖節 ＋ 互生掌狀／基出脈葉（具辛辣胡椒香）＋ 細長「鼠尾狀」肉穗花序",
        "tagEn": "Swollen stem nodes + Alternate basal-veined spicy leaves + Rat-tail fleshy spikes",
        "keys": [
            ("一秒認出", "香港林下常見假蒟（山蔞）、毛蒟、山蒟（氣生根攀樹）與草胡椒：見到與葉對生嘅白色／綠色「鼠尾狀細長花穗」，搓葉有胡椒辛香味即中！"),
            ("果實", "密集細小漿果（紅或綠色）嵌於花序軸上。"),
        ],
        "lookalikes": "莖節膨大且常有攀援氣根，極易憑鼠尾穗與辛辣氣味區分。",
    },
    "F_begoniaceae": {
        "core": True,
        "tagZh": "陰濕溪谷肉質草本 ＋ 極度「偏斜不對稱」心形葉 ＋ 單性花 ＋ 三翅蒴果",
        "tagEn": "Shade-loving succulent herbs + Strongly asymmetric/oblique leaves + Unisexual flowers + 3-winged capsule",
        "keys": [
            ("辨認超直覺", "香港溪旁石壁常見香港秋海棠、裂葉秋海棠與紫背天葵：葉基極度一高一低偏斜如蝴蝶單翼！"),
            ("花與果", "雌雄同株，粉紅或白色花瓣，雌花子房下位具 3 條不等長薄膜翅（熟為三翅蒴果）。"),
        ],
        "lookalikes": "憑肉質偏斜葉＋三翅子房／蒴果，在野外幾乎零混淆可能。",
    },
    "F_brassicaceae": {
        "core": True,
        "tagZh": "草本（具芥末／白菜味）＋ 十字形 4 花瓣 ＋ 四強雄蕊（4 長 2 短）＋ 角果",
        "tagEn": "Herbs (mustard scent) + Cross-shaped 4 petals + Tetradynamous stamens (4+2) + Silique",
        "keys": [
            ("十字花＋角果", "4 枚離生花瓣排成標準「十」字形（黃／白色），雄蕊 4 長 2 短，結細長由假隔膜分隔的長角果或短角果（蔊菜、碎米薺、蕓薹類）。"),
        ],
        "lookalikes": "白花菜科花瓣常 4 枚但雄蕊常長伸出且具長雌蕊柄，花非標準四強雄蕊。",
    },
    "F_amaranthaceae": {
        "core": True,
        "tagZh": "草本 ＋ 乾膜質尖銳苞片與小苞片（常帶刺感）＋ 穗狀／頭狀花序",
        "tagEn": "Herbs + Dry scarious/chaffy pointed bracts + Dense spikes or heads",
        "keys": [
            ("香港路旁常見", "牛膝（Achyranthes，果實反折貼軸黏褲腳）、空心蓮子草、青葙（雞冠花近親，銀白粉紅乾膜花穗）、野莧與千日紅。"),
            ("觸感", "花序摸落乾燥帶紙質感，苞片乾膜質宿存不凋。"),
        ],
        "lookalikes": "與藜科極近（現代 APG 合併），傳統上莧科苞片更顯眼乾膜質且常帶光澤。",
    },

    # ==================== TOP MONOCOT FAMILIES ====================
    "F_poaceae": {
        "core": True,
        "tagZh": "空心圓柱稈＋明顯腫脹節 ＋ 葉二列具「葉舌」＋ 開裂葉鞘 ＋ 小穗穎果（含竹類）",
        "tagEn": "Hollow cylindrical jointed culms + 2-ranked leaves with ligule + Open sheath + Caryopsis",
        "keys": [
            ("口訣：Grasses are hollow", "稈圓柱形（多中空）、節極明顯；葉片與葉鞘交界處必具膜質或毛狀「葉舌（Ligule）」。"),
            ("香港第一大科（293 種）", "涵蓋全港 45+ 種竹類（簕竹屬、剛竹屬等）、芒草（五節芒）、蘆葦、狗尾草、馬唐與淡竹葉。"),
        ],
        "lookalikes": "與莎草科對比：禾本科「圓稈、有節、有葉舌、葉二列」；莎草科「三棱實心稈、無節、無葉舌、葉三列」。",
    },
    "F_cyperaceae": {
        "core": True,
        "tagZh": "「Sedges have edges」實心三棱形稈 ＋ 無膨大節 ＋ 閉合葉鞘（無葉舌）＋ 葉三列",
        "tagEn": "Solid 3-angled stems (no swollen nodes) + Closed sheaths + 3-ranked leaves + Nutlet",
        "keys": [
            ("手指一搓即中", "用手指轉一下花稈：感覺到清晰「三條稜角（三角形截面）」且實心無節，九成九係莎草科！"),
            ("香港第二大單子葉科（148 種）", "常見莎草屬（Cyperus）、薹草屬（Carex）、飄拂草屬（Fimbristylis）、荸薺屬及珍珠茅。"),
        ],
        "lookalikes": "與禾本科最易混淆，緊記口訣「Sedges have edges（莎草有三棱），Rushes are round（燈心草圓實心），Grasses have knees（禾草有節）」。",
    },
    "F_orchidaceae": {
        "core": True,
        "tagZh": "花兩側對稱 ＋ 特化「唇瓣（Labellum）」＋ 雄蕊與花柱癒合為「合蕊柱」＋ 粉塵狀種子",
        "tagEn": "Zygomorphic flowers + Specialized lip (labellum) + Central column + Dust-like seeds",
        "keys": [
            ("香港全部原生蘭受 Cap 96 法例保護", "香港有 133 種蘭科（地生如苞舌蘭、竹葉蘭、鶴頂蘭、綬草、斑葉蘭；附生如石豆蘭、石斛、石仙桃），極具保育價值，嚴禁採摘！"),
            ("花部構造", "3 萼片＋2 側花瓣＋1 枚形狀色彩最獨特的「唇瓣」，中央雄蕊與雌蕊合生為合蕊柱，子房下位扭轉 180°。"),
        ],
        "lookalikes": "無花時附生蘭可憑肥厚「假鱗莖（Pseudobulb）」及肉質氣生根辨認。",
    },
    "F_araceae": {
        "core": True,
        "tagZh": "「佛焰苞」包圍棒狀「肉穗花序」＋ 闊大箭形／心形／羽裂網脈葉（常具毒性草酸鈣針晶）",
        "tagEn": "Spathe enclosing fleshy spadix + Broad cordate/sagittate/lobed net-veined leaves",
        "keys": [
            ("單子葉中的網脈異類", "香港林內極常見海芋（野芋頭，汁液有毒！）、石柑子（Pothos，葉柄寬扁如第二片葉攀樹）、崖角藤（爬樹大裂葉）、天南星及半夏。"),
            ("花序一秒認出", "肉質圓柱花穗（肉穗花序）外包一塊形如火炬或兜帽的大苞片（佛焰苞）。"),
        ],
        "lookalikes": "海芋切忌誤當芋頭食用；爬樹天南星科具氣生根與闊網脈葉。",
    },
    "F_arecaceae": {
        "core": True,
        "tagZh": "棕櫚樹／帶刺省藤 ＋ 大型褶扇狀（羽狀或掌狀）葉 ＋ 肉穗圓錐花序 ＋ 核果／鱗果",
        "tagEn": "Palms & spiny rattans + Large plicate pinnate/fan leaves + Drupes / Scaly fruits",
        "keys": [
            ("香港原生代表", "蒲葵、散尾葵、山棕（Arenga，葉背灰白）、刺葵（Phoenix）、石山棕（棕竹），以及林內帶倒鉤鞭刺的「省藤屬（Calamus）」！"),
            ("葉片摺痕", "無論羽狀或掌狀，小葉皆呈 V 形或倒 V 形手風琴褶疊。"),
        ],
        "lookalikes": "蘇鐵科雖亦羽狀大葉，但蘇鐵屬裸子植物、小葉無褶疊且嫩葉拳捲。",
    },
    "F_zingiberaceae": {
        "core": True,
        "tagZh": "具強烈薑香根狀莖 ＋ 假莖二列葉（具明顯葉舌）＋ 鮮豔唇瓣花（1 枚能育雄蕊）",
        "tagEn": "Aromatic ginger rhizomes + 2-ranked leaves with ligule + Showy labellum (1 fertile stamen)",
        "keys": [
            ("搓葉聞薑味", "香港郊野林下與溪谷極常見豔山薑、華山薑、草豆蔻、距花山薑及土田七：二列長葉具葉鞘與葉舌，搓揉即散發濃郁薑香！"),
            ("花與果", "大型鮮豔色彩斑紋唇瓣其實由退化雄蕊特化而成；結球形紅／橙色蒴果。"),
        ],
        "lookalikes": "閉鞘薑葉呈螺旋狀排列而非二列，亦無強烈薑香味。",
    },
    "F_commelinaceae": {
        "core": True,
        "tagZh": "多汁具節草本 ＋ 閉合筒狀葉鞘 ＋ 3 綠萼片配 3 嬌嫩藍／白／粉花瓣（朝開午謝）",
        "tagEn": "Succulent jointed herbs + Closed tubular leaf sheaths + 3 green sepals & 3 delicate petals",
        "keys": [
            ("香港常見路旁溪邊草本", "鴨跖草（Commelina，佛焰苞狀總苞＋2 片寶藍大花瓣如米奇耳朵！）、水竹葉、杜若（林下大白花串＋亮藍球果）及吊竹梅。"),
            ("特徵", "葉平行脈，基部為完整閉合膜質葉鞘（口部常具長緣毛），花朵多早上開放中午凋謝。"),
        ],
        "lookalikes": "與禾本科／蓼科對比：鴨跖草科莖肉質多汁且花具 3 枚嬌嫩彩色花瓣。",
    },
    "F_liliaceae": {
        "core": True,
        "tagZh": "6 枚花瓣狀花被片（3+3）＋ 6 雄蕊 ＋ 平行脈草本（多具球莖／根狀莖）",
        "tagEn": "6 petal-like tepals (3+3) + 6 stamens + Parallel-veined herbs with bulbs/rhizomes",
        "keys": [
            ("香港野外明星", "山菅蘭（Dianella ensifolia，香港山坡極常見，劍狀二列葉＋藍花＋超搶眼「亮紫藍色」漿果！）、野百合、天門冬、麥冬、沿階草及萬壽竹。"),
            ("花部規則", "3 的倍數極工整（6 枚同色花被片＋6 雄蕊＋3 室子房）。"),
        ],
        "lookalikes": "現代分類已拆分為天門冬科、阿福花科等，但《香港植物誌》維持廣義百合科。",
    },
    "F_smilacaceae": {
        "core": True,
        "tagZh": "帶刺木質藤本 ＋ 互生 3–5 弧形主脈網脈葉 ＋ 葉柄基部具「成對捲鬚」＋ 傘形花序紅／黑漿果",
        "tagEn": "Often prickly vines + Alternate 3-5-veined net-veined leaves + Paired petiole tendrils + Umbels",
        "keys": [
            ("捲鬚位置絕招", "菝葜屬（Smilax，如土茯苓／光葉菝葜、菝葜、肖菝葜）的捲鬚係「成對（左右 2 條）從葉柄基部葉鞘頂端長出」，香港山徑超常見！"),
            ("葉與果", "單子葉中罕見的闊革質網脈葉，具 3–5 條弧形主脈；球形傘形花序，結亮紅或黑紫色球形漿果。"),
        ],
        "lookalikes": "與薯蕷科區分：薯蕷科靠主莖纏繞而「無捲鬚」，且果為三翅乾蒴果（菝葜為球形漿果）。",
    },
    "F_dioscoreaceae": {
        "core": True,
        "tagZh": "纏繞藤本（無捲鬚）＋ 心形／掌狀複葉具弧形主脈與網脈 ＋ 膨大葉枕 ＋ 三翅乾蒴果",
        "tagEn": "Twining vines (no tendrils) + Cordate/compound arcuate-veined leaves + 3-winged capsules",
        "keys": [
            ("葉與果", "薯蕷屬（山藥、黃獨、白薯莨、薯莨）葉柄上下兩端常具明顯膨大葉枕，多心形葉（偶掌狀 3–5 小葉），單性細花成穗，結 3 條寬膜質翅的倒卵形乾蒴果。"),
            ("珠芽", "部分種（如黃獨）葉腋會長出馬鈴薯狀「零餘子（珠芽）」幫助無性繁殖。"),
        ],
        "lookalikes": "無捲鬚、葉柄兩端膨大且結三翅乾蒴果，可輕易與菝葜科和旋花科區分。",
    },

    # ==================== TOP FERN & GYMNOSPERM FAMILIES ====================
    "F_gleicheniaceae": {
        "core": True,
        "tagZh": "香港向陽山坡霸主（芒萁／裏白）＋ 葉軸反覆「假二叉分枝」（叉口有休眠芽）",
        "tagEn": "Sunny HK hillside fern (Dicranopteris) + Repeated pseudo-dichotomous forking with dormant bud",
        "keys": [
            ("一秒認出", "香港山坡最常見大片翠綠蕨海「芒萁（Dicranopteris pedata）」！葉柄分叉成 Y 字形再分叉，每次分叉正中央藏有一粒毛茸茸休眠芽，葉背灰白。"),
            ("孢子囊群", "圓形、無囊群蓋，僅含少數孢子囊排成行。"),
        ],
        "lookalikes": "「假二叉分枝＋休眠芽」係裏白科在香港幾乎獨一無二的標誌！",
    },
    "F_polypodiaceae": {
        "core": True,
        "tagZh": "附生／石生蕨 ＋ 橫走密被鱗片根狀莖 ＋ 多為單葉或羽裂 ＋ 圓形「無蓋」孢子囊群",
        "tagEn": "Epiphytic/lithophytic + Creeping scaly rhizome + Simple/pinnatifid fronds + Naked round sori",
        "keys": [
            ("香港林內樹幹石面常客", "抱石蓮、瓦韋、線蕨、星蕨、伏石蕨及石韋（星狀毛葉背）皆屬本科！"),
            ("特徵", "葉柄基部常具明顯關節，葉脈多網狀，背面著生鮮黃或紅褐色圓形（偶條形）「無囊群蓋」孢子囊群。"),
        ],
        "lookalikes": "石韋屬（Pyrrosia）葉背密被星狀毛，係蕨類中極少數具星狀毛的類群！",
    },
    "F_pteridaceae": {
        "core": True,
        "tagZh": "陸生常見蕨（鳳尾蕨屬）＋ 孢子囊群沿「葉緣連續著生」並被反捲葉緣（假蓋）包覆",
        "tagEn": "Terrestrial ferns (Pteris) + Continuous marginal sori covered by reflexed leaf margin",
        "keys": [
            ("香港市區牆縫至林下最常見", "蜈蚣草（Pteris vittata）、半邊旗（單側羽裂超易認！）、劍葉鳳尾蕨與井欄邊草。"),
            ("假囊群蓋", "翻轉葉背見孢子囊群沿著羽片邊緣排成一條連續金褐／深褐色長帶，由葉緣反捲覆蓋。"),
        ],
        "lookalikes": "鐵線蕨科葉柄漆黑發亮且葉緣假蓋成「不連續」腎形／長方形小瓣；鳳尾蕨科多呈連續長條。",
    },
    "F_aspleniaceae": {
        "core": True,
        "tagZh": "鐵角蕨屬（含鳥巢蕨）＋ 孢子囊群呈斜行「長線形」沿側脈著生 ＋ 同形線形囊群蓋",
        "tagEn": "Asplenium (incl. Bird's-nest Fern) + Oblique linear sori along veins with linear indusia",
        "keys": [
            ("香港代表", "巢蕨／山蘇花（Asplenium nidus，大型蓮座單葉附生樹幹）、長葉鐵角蕨與華南鐵角蕨。"),
            ("孢子囊群", "葉背側脈單側著生整齊斜排的「長條形」孢子囊群，具同形薄膜囊群蓋向一側打開。"),
        ],
        "lookalikes": "烏毛蕨科的條形孢子囊群則「緊貼平行於中脈」而非沿側脈斜行。",
    },
    "F_thelypteridaceae": {
        "core": True,
        "tagZh": "香港種數最多蕨科（22 種）＋ 陸生一回羽狀深裂 ＋ 灰白色單細胞針毛 ＋ 圓腎形囊群",
        "tagEn": "Largest HK fern family (22 spp.) + 1-pinnate-pinnatifid + Acicular white hairs + Round sori",
        "keys": [
            ("林緣溪谷最常見", "華南毛蕨、華南新月蕨、齒牙毛蕨、聖蕨等；多為一回羽狀羽片深裂，最下方一對羽片常向下反折或縮小成耳狀。"),
            ("微觀指紋", "葉軸、葉脈與葉片常被透明白色「針狀單細胞毛」，基部一對側脈常在裂片缺刻下連接。"),
        ],
        "lookalikes": "與鱗毛蕨科區分：鱗毛蕨科多被大片膜質鱗片而較少白色針狀毛，葉軸溝不互通。",
    },
    "F_selaginellaceae": {
        "core": True,
        "tagZh": "擬蕨類（卷柏屬 16 種）＋ 細小鱗片葉排成 4 列（二型葉）＋ 枝頂四棱形孢子囊穗",
        "tagEn": "Spikemosses (Selaginella) + Tiny dimorphic leaves in 4 ranks + 4-angled terminal strobili",
        "keys": [
            ("林下苔蘚狀地被", "常見深綠卷柏（Doederlein's Spikemoss，香港林下超普遍！）、翠雲草（帶金屬藍光澤！）及薄葉卷柏。"),
            ("辨認", "小枝扁平似蕨葉，由兩側平展側葉＋上面緊貼細小中葉組成，枝端生四棱形孢子囊穗。"),
        ],
        "lookalikes": "外貌常被誤當苔蘚或小蕨，近看 4 列二型鱗葉＋根托（Rhizophore）即可一眼分清。",
    },
    "F_blechnaceae": {
        "core": True,
        "tagZh": "大型一回羽狀地生蕨（烏毛蕨）＋ 幼葉鮮紅色 ＋ 條形孢子囊群「緊貼中脈兩側」",
        "tagEn": "Large 1-pinnate terrestrial ferns (Blechnum) + Bright red young fronds + Linear sori along midrib",
        "keys": [
            ("香港山坡溪邊超常見", "烏毛蕨（Blechnum orientale，幼葉鮮豔酒紅色超搶眼！）、蘇鐵蕨（樹幹狀粗根狀莖，常生向陽山坡）及狗脊蕨。"),
            ("孢子囊群", "長條形孢子囊群緊貼平行於主脈兩側成兩條長帶，囊群蓋向中脈開口。"),
        ],
        "lookalikes": "幼葉鮮紅＋一回羽狀全緣長羽片＋緊貼中脈條形孢子囊群係烏毛蕨嘅招牌組合。",
    },
    "F_cyatheaceae": {
        "core": True,
        "tagZh": "高大樹蕨（全部 4 種受 Cap 586 保護！）＋ 直立木質黑褐樹幹 ＋ 大型三回羽狀葉",
        "tagEn": "Tree ferns (All 4 HK spp. Cap 586 protected!) + Erect woody trunk + Huge 3-pinnate fronds",
        "keys": [
            ("活化石樹蕨", "《香港植物誌》收錄 4 種：刺桫欏（Alsophila spinulosa）、細齒黑桫欏（Gymnosphaera hancockii）、黑桫欏（Gymnosphaera podophylla）及筆筒樹（Sphaeropteris lepifera），全屬 Cap 586 瀕危受保護物種。"),
            ("特徵", "主幹密留菱形葉柄痕，葉柄基部密被深褐色狹長鱗片，葉背具圓形孢子囊群。"),
        ],
        "lookalikes": "金毛狗（蚌殼蕨科）無高大直立樹幹，且根狀莖密被金黃色長毛而非褐色鱗片。",
    },
    "F_pinaceae": {
        "core": True,
        "tagZh": "裸子植物（松屬＋油杉屬）＋ 針葉 2–5 針成束（或油杉單生扁條形）＋ 木質毬果",
        "tagEn": "Pines & Keteleeria + Needles in bundles of 2–5 (or solitary flat linear in Keteleeria) + Woody cones",
        "keys": [
            ("香港常見成員", "馬尾松（香港原生，2 針一束、針葉細軟長 12–20 cm）、濕地松（外來植林，2–3 針一束、針葉較粗硬），以及香港原生珍貴的油杉（Keteleeria fortunei，扁平條形葉單生、毬果直立圓柱形）。"),
            ("辨認", "松屬針葉基部具膜質葉鞘將 2–5 針綁成一束；油杉則為扁平單生條形葉並具直立大毬果。"),
        ],
        "lookalikes": "羅漢松屬結肉質種托而非木質毬果；木麻黃實為被子植物，綠色細枝有節輪生極小鱗葉。",
    },
    "F_podocarpaceae": {
        "core": True,
        "tagZh": "香港原生裸子大科（羅漢松／竹柏）＋ 條形／闊披針形常綠葉 ＋ 肉質紅紫種托配綠種子",
        "tagEn": "Podocarps (Podocarpus / Nageia) + Linear/broad evergreen leaves + Fleshy red/purple receptacle",
        "keys": [
            ("香港代表", "羅漢松、短葉羅漢松、百日青（單中脈條形葉）及竹柏／長葉竹柏（闊革質對生葉具多條平行細脈，極似被子植物！）。"),
            ("果實", "種子球形綠色似光頭羅漢，坐於肥厚熟轉紅紫色的肉質種托上（似袈裟），因而得名「羅漢松」。"),
        ],
        "lookalikes": "竹柏屬葉闊大對生常被誤當雙子葉植物，但折葉見多條平行縱脈而無網脈！",
    },
}

# ==================== TOP 26 ICONIC HONG KONG GENERA ====================
GENUS_GUIDES = {
    "G_ficus": {
        "core": True,
        "tagZh": "香港 35 種！白乳汁 ＋ 頂芽大托葉留環痕 ＋ 隱頭花序（榕果）",
        "tagEn": "35 HK species! Milky latex + Ring stipule scar + Figs (syconia)",
        "keys": [
            ("野外分組快速認榕", "香港榕屬可分四大組：① 大喬木帶氣根（細葉榕、高山榕、筆管榕）；② 粗毛／掌裂灌木（粗葉榕／五指毛桃、掌葉榕、琴葉榕）；③ 老莖生花（對葉榕、水同木、青果榕、木瓜榕）；④ 攀石攀樹爬藤（薜荔、珍珠蓮、蔓榕）。"),
            ("葉片差異", "細葉榕全緣光滑具明顯基出三脈；粗葉榕葉面如砂紙粗糙且常 3–5 裂；對葉榕葉對生具細齒。"),
        ],
        "lookalikes": "區分細葉榕 vs 垂葉榕：細葉榕葉尖鈍短、果熟紅紫；垂葉榕枝下垂、葉尖長尾尖、果熟橙紅。",
    },
    "G_bambusa": {
        "core": True,
        "tagZh": "香港最大竹屬（45 種）＋ 叢生竹（稈密集簇生）＋ 稈環與籜鞘耳毛係分種關鍵",
        "tagEn": "Largest HK bamboo genus (45 spp.) + Clumping sympodial culms",
        "keys": [
            ("辨認竹種必看部位", "睇「稈籜（筍殼）」：籜耳大細、籜舌形狀、籜片直立定反折，以及主枝一節分幾枝、有冇枝刺（如簕竹具硬刺）。"),
        ],
        "lookalikes": "剛竹屬（Phyllostachys）為散生竹，節間一側具明顯縱溝（雙溝狀）且每節僅分 2 枝；簕竹屬為叢生竹、每節分多枝。",
    },
    "G_ilex": {
        "core": True,
        "tagZh": "香港 21 種冬青！常綠互生革質葉 ＋ 4–6 瓣細白花 ＋ 簇生紅／黑球形多核果",
        "tagEn": "21 HK Ilex species! Alternate leathery leaves + Tiny 4-6-merous flowers + Clustered red/black drupes",
        "keys": [
            ("香港代表種速分", "鐵冬青（全緣革質亮葉、大喬木、滿樹紅果）；梅葉冬青／崗梅（落葉、紙質細鋸齒葉、黑果、涼茶原料）；毛冬青（枝葉密被粗短毛、葉緣具硬尖齒）；榕葉冬青（葉似榕但無乳汁與環痕）。"),
        ],
        "lookalikes": "記得檢查葉面中脈是否下凹、小枝是否常具細小黑色托葉點。",
    },
    "G_symplocos": {
        "core": True,
        "tagZh": "香港 16 種山礬！互生鋸齒葉（老化泛黃綠）＋ 芳香白花多雄蕊 ＋ 壺形藍／黑核果",
        "tagEn": "16 HK Symplocos species! Serrate leaves drying yellow-green + Fragrant white flowers + Blue/black urn drupes",
        "keys": [
            ("香港常見種", "華山礬（總狀花序白花＋紫黑果）、老鼠矢（葉背被毛＋頂端尾尖）、光葉山礬（全株光滑）及羊舌樹（全緣或波狀葉）。"),
        ],
        "lookalikes": "葉片泛黃綠色調與腋生多雄蕊小白花穗係本屬最快線索。",
    },
    "G_ardisia": {
        "core": True,
        "tagZh": "香港 14 種紫金牛！林下常綠小灌木 ＋ 葉緣波狀齒含黑腺點 ＋ 鮮紅圓果掛枝下",
        "tagEn": "14 HK Ardisia species! Understory shrubs + Gland-dotted crenate margins + Bright red berries",
        "keys": [
            ("經典三種區分", "硃砂根（葉緣明顯波狀圓齒具大腺點、果垂懸枝下）；羅傘樹（葉較大近全緣、花序多頂生特化側枝）；紫金牛／矮地茶（矮小匍匐灌木、葉近輪生具銳細鋸齒）。"),
        ],
        "lookalikes": "對光看葉緣齒凹處的圓形黑／透明腺點，一眼辨認紫金牛屬！",
    },
    "G_camellia": {
        "core": True,
        "tagZh": "香港 14 種山茶！多數為香港原生珍貴花樹（香港茶、大苞山茶、油茶等）＋ 木質蒴果",
        "tagEn": "14 HK Camellia species! Showy white/red winter flowers + Woody capsules",
        "keys": [
            ("香港原生明星", "香港茶（紅花、香港首次發現並以香港命名！）、大苞山茶（大型白花配厚絨宿存苞片）、毛葉山茶、油茶與柃葉連蕊茶。"),
            ("冬季賞花", "多在 11 月至翌年 3 月開花，花單生枝頂或葉腋，全部原生山茶均受 Cap 96 法例保護！"),
        ],
        "lookalikes": "大頭茶（Polyspora）花亦似白山茶，但大頭茶為 5 瓣長圓柱形木質蒴果且種子具長翅，山茶屬為球形／梨形無翅大種子。",
    },
    "G_lithocarpus": {
        "core": True,
        "tagZh": "香港 14 種柯屬（石櫟）！常綠大喬木 ＋ 全緣革質葉 ＋ 碗狀無刺鱗片殼斗包橡果",
        "tagEn": "14 HK Lithocarpus species! Entire leathery leaves + Scaly non-spiny cupule acorns",
        "keys": [
            ("辨認柯屬 vs 錐屬 vs 青岡", "柯屬：多「全緣葉」、殼斗具瓦片狀或線狀鱗片（不帶尖刺）；錐屬（Castanopsis）：殼斗密被「尖刺」似板栗；青岡屬（Cyclobalanopsis）：殼斗具整齊「同心環紋」且葉上部常有鋸齒！"),
        ],
        "lookalikes": "香港山林橡果三劍客（柯／錐／青岡），睇一眼地下個殼斗花紋就即分！",
    },
    "G_machilus": {
        "core": True,
        "tagZh": "香港 13 種潤楠（楠木類）！常綠樟科大喬木 ＋ 羽狀脈全緣葉（常倒卵披針形）＋ 果基部反折 6 枚宿存花被片",
        "tagEn": "13 HK Machilus species! Pinnate entire leaves + 6 reflexed persistent tepals beneath berry",
        "keys": [
            ("一秒鎖定潤楠屬", "果實球形熟黑紫色，基部保留「6 枚明顯向外反折的宿存花被片」，且頂芽碩大由多層覆瓦狀芽鱗包裹（香港潤楠、刨花潤楠、短序潤楠、華潤楠）。"),
        ],
        "lookalikes": "樟屬（Cinnamomum）多離基三出脈且果托呈杯狀無反折花被片；潤楠屬為羽狀脈且花被片全數宿存反折。",
    },
    "G_cinnamomum": {
        "core": True,
        "tagZh": "樟屬（樟樹、陰香、土肉桂）＋ 強烈樟腦／肉桂香氣 ＋ 離基三出脈 ＋ 杯狀果托",
        "tagEn": "Camphor & Cinnamon trees + Strong aroma + Triplinerved leaves + Cup-shaped fruit receptacle",
        "keys": [
            ("陰香 vs 樟樹速分", "陰香（香港山林最常見）：葉多近對生、葉柄微紅、葉脈腋無小窩（腺窩）、搓揉為清甜肉桂香；樟樹（古樹常見）：葉互生、葉背脈腋有明顯小凸起「腺窩」、搓揉為強烈樟腦丸味！"),
        ],
        "lookalikes": "兩者均為離基三出脈，靠「聞香（肉桂 vs 樟腦）」＋「葉腋有無腺窩」3 秒分清。",
    },
    "G_syzygium": {
        "core": True,
        "tagZh": "香港 12 種蒲桃屬！對生革質全緣葉 ＋ 透明油點與邊脈 ＋ 白色多雄蕊花 ＋ 紫黑／粉紅漿果",
        "tagEn": "12 HK Syzygium species! Opposite leathery entire oil-dotted leaves + White fluffy flowers + Berries",
        "keys": [
            ("香港郊野代表", "水翁（Cleistocalyx 近親，花萼帽狀脫落）、赤楠（細小革質對生葉、嫩葉泛紅）、海南蒲桃、輪葉蒲桃與香港蒲桃（溪邊窄葉）。"),
        ],
        "lookalikes": "全部對生全緣葉＋透明油點＋邊脈＋無托葉。",
    },
    "G_callicarpa": {
        "core": True,
        "tagZh": "香港 11 種紫珠屬！對生鋸齒葉 ＋ 星狀毛 ＋ 腋生聚傘花序 ＋ 鮮紫色成團小珠果",
        "tagEn": "11 HK Callicarpa species! Opposite serrate leaves + Stellate hairs + Clustered bright purple drupes",
        "keys": [
            ("秋冬行山最搶眼紫果", "裸花紫珠（大型灌木、葉背厚灰白絨毛）、紅紫珠（葉基心形近無柄抱莖！）、白棠子樹（葉細光滑）與杜虹花。"),
        ],
        "lookalikes": "見到對生葉＋星狀毛＋葉腋一團粉紅小花或亮紫色珍珠果即中紫珠屬！",
    },
    "G_clerodendrum": {
        "core": True,
        "tagZh": "香港 13 種大青屬！四棱枝 ＋ 對生葉（搓葉有獨特腥味）＋ 鮮紅宿存花萼襯藍黑果",
        "tagEn": "13 HK Clerodendrum species! 4-angled twigs + Opposite odorous leaves + Red calyx framing blue-black drupe",
        "keys": [
            ("紅萼黑果招牌配搭", "龍船花（Clerodendrum kaempferi，火紅塔狀圓錐花序）、苦郎樹（濱海全緣肉質葉）、白花燈籠（白花配燈籠狀增大花萼）與大青（紅星宿萼托亮藍果）。"),
        ],
        "lookalikes": "花絲常極長伸出花冠管外，果實成熟時宿存花萼轉鮮紅展開，極具辨識度。",
    },
    "G_bauhinia": {
        "core": True,
        "tagZh": "香港 10 種羊蹄甲屬（含市花洋紫荊！）＋ 先端二裂羊蹄形單葉 ＋ 掌狀脈 ＋ 扁平莢果",
        "tagEn": "10 HK Bauhinia species (incl. HK Emblem Orchid Tree!) + 2-lobed hoof-shaped leaves + Pods",
        "keys": [
            ("香港市花三姊妹區分", "洋紫荊（B. × blakeana，紫紅花、花期 11–3 月、不結莢果、5 枚能育雄蕊）；紅花羊蹄甲（10–12 月、3(–4) 枚能育雄蕊、結長莢果）；宮粉羊蹄甲（FOHK 記花期 3 月、粉白紅斑、5 枚能育雄蕊）。"),
            ("郊野藤本羊蹄甲", "香港山林另有龍鬚藤（首冠藤，帶捲鬚木質大藤＋白花）及紅背羊蹄甲（葉背銅紅絹毛）。"),
        ],
        "lookalikes": "「先端二裂成羊蹄／心形雙翼葉」在全港植物中獨樹一幟！",
    },
    "G_rubus": {
        "core": True,
        "tagZh": "香港懸鉤子屬（野莓）＋ 莖葉具倒鉤皮刺 ＋ 5 瓣白／粉紅花 ＋ 覆盆子狀紅／橙聚合果",
        "tagEn": "HK Brambles / Wild Raspberries + Recurved prickles + 5-petaled flowers + Red/orange aggregate berries",
        "keys": [
            ("香港山徑代表", "粗葉懸鉤子／紅梅消（單葉 3–5 裂、葉背密被鏽黃絨毛、全港最常見！）、蛇泡簕（羽狀複葉＋密刺）、茅莓（三出複葉、葉背雪白絨毛）與空心泡。"),
        ],
        "lookalikes": "見到帶倒鉤皮刺灌木＋托葉＋5 瓣花＋紅橙色覆盆子野莓，100% 係懸鉤子屬。",
    },
    "G_euphorbia": {
        "core": True,
        "tagZh": "香港 14 種大戟屬！豐富白乳汁 ＋ 杯狀聚傘花序（Cyathium，小杯帶蜜腺似一朵花）＋ 3 室小蒴果",
        "tagEn": "14 HK Euphorbia species! Milky latex + Cyathium flower cups + 3-lobed capsules",
        "keys": [
            ("常見種", "飛揚草（路旁匍匐草本、歪斜對生小葉）、千根草、猩猩草、白苞猩猩草及觀賞聖誕紅（一品紅）。"),
        ],
        "lookalikes": "全屬具大量白色乳汁＋獨特杯狀花序＋3 裂小果。",
    },
    "G_phyllanthus": {
        "core": True,
        "tagZh": "香港 12 種葉下珠屬！小枝二列排滿細小單葉（外觀極似羽狀複葉！）＋ 細小花果掛葉下",
        "tagEn": "12 HK Phyllanthus species! 2-ranked branchlets mimicking pinnate leaves + Tiny flowers/fruits beneath",
        "keys": [
            ("野外必學防騙陷阱", "葉下珠、油甘子（餘甘子，香港常見喬木，果實酸甜回甘！）、青灰葉下珠與龍眼睛嘅「假羽狀複葉」其實係生滿二列單葉嘅小枝——見到枝下垂掛一排細花細果就即刻識破！"),
        ],
        "lookalikes": "與豆科羽狀複葉最大區別：葉下珠小枝末端常繼續生長或直接於葉腋開花結果。",
    },
    "G_desmodium": {
        "core": True,
        "tagZh": "香港 13 種山螞蝗屬（豆科）＋ 三出複葉（偶單葉）＋ 具小鉤毛「黏褲腳」節莢果",
        "tagEn": "13 HK Desmodium species! Mostly 3-foliolate leaves + Hooked-hairy sticky loments",
        "keys": [
            ("行山黐褲腳元兇", "三點金草、假地豆、廣東金錢草、大葉拿身草與葫蘆茶（葉柄具寬翅單葉！）：果實呈串珠狀節莢，密被微小鉤狀毛極易黏附衣物傳播。"),
        ],
        "lookalikes": "憑三出複葉＋蝶形小花＋串珠狀帶鉤毛節莢極易辨認。",
    },
    "G_crotalaria": {
        "core": True,
        "tagZh": "香港 14 種豬屎豆屬（響鈴豆）＋ 鮮黃色蝶形花 ＋ 膨大中空「響鈴狀」圓筒莢果",
        "tagEn": "14 HK Crotalaria species (Rattlepods)! Bright yellow pea flowers + Inflated rattling pods",
        "keys": [
            ("搖一搖有聲！", "豬屎豆（三出複葉）、假大青藍、大豬屎豆與響鈴豆：成熟圓筒形膨大莢果乾枯後，用手輕搖會聽到種子在裡面沙沙作響！"),
        ],
        "lookalikes": "多為向陽草坡與路旁草本／亞灌木，黃色蝶形花配充氣鼓脹莢果係招牌特徵。",
    },
    "G_solanum": {
        "core": True,
        "tagZh": "香港 14 種茄屬！星狀毛／皮刺 ＋ 5 裂星狀花配黃色聚合花藥錐 ＋ 球形漿果",
        "tagEn": "14 HK Solanum species! Stellate hairs/prickles + Star corolla & yellow anther cone + Berry",
        "keys": [
            ("香港代表", "少花龍葵／龍葵（無刺光滑草本、黑紫小漿果）、水茄（白花、大刺、綠球果）、假煙葉樹（大喬灌木、厚絨星狀毛、黃果）與牛茄子（全株長刺、黃橙果）。"),
        ],
        "lookalikes": "黃色 5 枚花藥靠合成錐狀立於花心係茄屬最直觀辨認點。",
    },
    "G_persicaria": {
        "core": True,
        "tagZh": "香港 23 種春蓼屬（濕地溪旁主力）＋ 膜質筒狀托葉鞘（常帶緣毛）＋ 粉紅／白穗狀花序",
        "tagEn": "23 HK Persicaria species! Tubular ciliate ochrea + Pink/white spikes in wetlands",
        "keys": [
            ("香港常見代表", "火炭母（P. chinensis，葉面常有 V 形紫黑斑、白肉萼包黑果！）、杠板歸（倒刺＋圓盾狀托葉鞘＋亮藍果）、辣蓼與毛蓼。"),
        ],
        "lookalikes": "睇葉面有冇 V 形黑斑、托葉鞘口有冇長纖毛即可極速鎖定春蓼屬。",
    },
    "G_hedyotis": {
        "core": True,
        "tagZh": "香港 22 種耳草屬（茜草科草本／亞灌木主力）＋ 對生全緣葉 ＋ 撕裂毛狀葉柄間托葉 ＋ 細小 4 瓣白／紫花",
        "tagEn": "22 HK Hedyotis species! Opposite entire leaves + Bristly interpetiolar stipules + Tiny 4-merous capsules",
        "keys": [
            ("香港涼茶與山坡草本", "白花蛇舌草、牛白藤（藤本、果熟白亮）、金毛耳草（密被金黃毛）與耳草：具茜草科對生葉＋剛毛狀托葉，結細小雙球狀蒴果。"),
        ],
        "lookalikes": "與九節屬（木本結紅果）區別在於耳草屬多為草本／亞灌木且結細小乾蒴果。",
    },
    "G_ipomoea": {
        "core": True,
        "tagZh": "香港 19 種番薯屬（牽牛花類）＋ 纏繞／匍匐藤本 ＋ 大型鮮豔漏斗花冠",
        "tagEn": "19 HK Ipomoea species (Morning Glories)! Twining/creeping vines + Showy funnel flowers",
        "keys": [
            ("香港代表", "五爪金龍（掌狀 5–7 深裂葉＋滿山淡紫喇叭花！）、馬鞍藤（香港沙灘霸主、厚肉先端凹裂馬鞍形葉＋紫紅花）、蕹菜（通菜）及番薯。"),
        ],
        "lookalikes": "花冠大而鮮豔、無捲鬚靠莖纏繞或匍匐，柱頭多球形 2 裂。",
    },
    "G_alpinia": {
        "core": True,
        "tagZh": "香港 11 種山薑屬（薑科主力）＋ 芳香二列長葉 ＋ 頂生總狀／圓錐花序 ＋ 紅／橙球形果",
        "tagEn": "11 HK Alpinia species! Aromatic 2-ranked leaves + Terminal panicles/racemes + Red/orange capsules",
        "keys": [
            ("香港郊野常見", "豔山薑（下垂花序如白玉瓷珠＋黃紅條紋唇瓣！）、華山薑（直立密毛花序、唇瓣白帶紅紋）、草豆蔻與山薑。"),
        ],
        "lookalikes": "花序生於「帶葉假莖頂端」（非另從地下根狀莖單獨抽出花葶），係山薑屬重要特徵。",
    },
    "G_asplenium": {
        "core": True,
        "tagZh": "香港 14 種鐵角蕨屬（含鳥巢蕨）＋ 斜行長條形孢子囊群",
        "tagEn": "14 HK Asplenium species (incl. Bird's-nest Fern) + Oblique linear sori",
        "keys": [
            ("代表種", "巢蕨（大型蓮座單葉附生樹幹）、長葉鐵角蕨（一回羽狀、葉軸末端常生不定芽著地生根！）與切邊鐵角蕨。"),
        ],
        "lookalikes": "沿側脈斜排的單側長條形孢子囊群係最準確辨認點。",
    },
    "G_pteris": {
        "core": True,
        "tagZh": "香港 14 種鳳尾蕨屬 ＋ 葉緣連續長條孢子囊群",
        "tagEn": "14 HK Pteris species + Continuous marginal sori",
        "keys": [
            ("超易認明星種", "半邊旗（羽片僅下半側梳齒狀深裂、上半側平直全緣，極具設計感！）、蜈蚣草（石灰牆磚縫最常見、一回羽狀）、劍葉鳳尾蕨（營養葉與孢子葉二型）。"),
        ],
        "lookalikes": "翻開葉背見連續邊緣長條孢子囊帶即中鳳尾蕨屬。",
    },
    "G_selaginella": {
        "core": True,
        "tagZh": "香港 16 種卷柏屬（林下擬蕨地被）＋ 4 列二型鱗葉 ＋ 四棱孢子囊穗",
        "tagEn": "16 HK Selaginella species + 4-ranked dimorphic microphylls + 4-angled strobili",
        "keys": [
            ("香港林蔭常見", "深綠卷柏（近直立或上升、全港林下極普遍）、翠雲草（攀援或匍匐、逆光呈現夢幻金屬藍光！）與江南卷柏。"),
        ],
        "lookalikes": "細看枝條是否由兩排展開側葉＋兩排小中葉組成，並常見無葉細絲狀「根托」向下紮土。",
    },
}
