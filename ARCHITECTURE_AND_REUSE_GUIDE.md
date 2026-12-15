# 野外物種辨識 PWA 通用架構與跨領域複用指南
> **範本來源**：香港植物誌 · Hong Kong Field Flora（`FOHK × FOSZ`, `v3.1.0`）  
> **適用目標**：快速複製並改裝至 **觀鳥（Birds）、蝴蝶／昆蟲、兩棲爬行、海洋魚類、真菌／蕈類、地質礦物** 等任何具備「分類階層 ＋ 形態特徵 ＋ 野外實地記錄」需求的學習與辨識 App。

---

## 1. 核心設計哲學（為什麼這套寫法特別適合野外物種 App？）

這套 App 並非傳統的「資料庫伺服器 + 後端 API + 前端框架」，而是採用 **「離線編譯期 ETL（Python）＋ 零依賴純靜態前端 PWA（Vanilla ES Modules）」** 架構：

1. **零伺服器成本、永久免費託管**：所有資料在電腦端用 Python 標準庫（零 `pip` 套件）一次編譯成靜態 JSON，整個 `app/` 資料夾直接推送到 GitHub Pages（或 Synology NAS / 本機 `start.bat`）即可在電腦與手機運行。
2. **真正離線可用（行山／觀鳥無訊號照常查）**：透過 Service Worker + Cache Storage 預載 JSON 與 App Shell；個人筆記、GPS 座標、壓縮實拍相片全數存於手機本地 `localStorage` 與 `IndexedDB`，支援一鍵 JSON 匯出／匯入跨裝置同步。
3. **極致好維護（零 `npm` / 零打包工具 / 零框架鎖定）**：瀏覽器原生支援 ES Modules（`import`/`export`）、`<dialog>`、CSS 變數與 Canvas API，完全不需要 `webpack` / `vite` / `React` / `Node.js`，打開 `.js` 檔改完重新整理即生效。
4. **原始資料唯讀 × 嚴謹求證（Evidence-Only）**：絕不手動修改原始權威 CSV／文字檔，所有清洗、配對、特徵提取與增補全部寫在 `scripts/build_data.py`（可重複重建、有據可查），並搭配自動化測試（`verify_data.py` + `verify_app.py`）防誤判與防斷鏈。

---

## 2. 現有 App（v3.1.0）核心功能完整總覽

| 模組 | 路由 | 功能重點 | 對應檔案 |
|---|---|---|---|
| **① 分類瀏覽與多維篩選** | `#/browse` | 支援 **科／屬／種** 切換、繁簡／學名／別名／`#自訂標籤` 即時模糊搜尋、原生／保育法例／類群／花期與果期（含本月快捷掣）篩選、**雙分類系統對比表**（FOHK 舊系統 ↔ APG IV），每張卡片直接提供 **`🏷️ +Tag`** 與 **`⚖️ 加入對比`**。 | `app/js/views/browseView.js`<br>`app/js/tagModal.js` |
| **② 階層互動檢索表** | `#/keys` | 由最上層（全類群 → 大類 → 科 → 屬 → 種）逐級二分檢索；支援 **「🧭 互動步進」↔「📋 雙語全文表」** 切換、決策麵包屑回溯、中英／僅英／僅中切換。 | `app/js/views/keyView.js` |
| **③ 部位 × 多特徵反查** | `#/traits` | 按生物部位分頁（如全株、莖、葉、花、果、特殊毛被），勾選多項特徵交集反查符合的科／屬／種，並自動列出高區分度例種與 SVG 形態示意圖。 | `app/js/views/traitKeyView.js`<br>`app/js/svgIcons.js` |
| **④ 物種詳情、速認卡與並排對比** | `#/taxon/:rank/:id` | **雙分類系統對照框**；**科／屬野外口訣卡**（經典口訣／特徵歌 ↔ 形態自動歸納）；**物種 5 區野外一眼速認表**；**左右／上下中英對照**（按器官段落對齊，支援簡轉繁、特徵詞高亮、左右對調）；**全區塊可單獨或一鍵收合**；**2–3 種並排詳細對比視窗**（速認差異 ＋ 原誌全文）；**驗證外部權威連結**與官方插圖。 | `app/js/views/detailView.js`<br>`app/js/compareModal.js` |
| **⑤ 專業術語詞典與閃卡測驗** | `#/glossary`<br>`#/study` | 按部位分類的中英雙語術語庫（附遮字自測模式與例種直達連結）；互動閃卡與四選一測驗（考中文名／學名／分科／特徵辨識）。 | `app/js/views/glossaryView.js`<br>`app/js/views/studyView.js` |
| **⑥ 野外紀錄、攝影日誌、筆記與進度** | `#/notebook` | **跨分頁全域搜尋欄**；**🗺️ 互動地圖**（支援 OSM／等高線／香港地政署圖磚）；**📍 發現地點與相片**（自動讀相片 EXIF GPS 與拍攝日期、手機 GPS、點地圖落釘、Canvas 壓縮）；**📷 7 部位攝影打卡**（與地點相片雙向聯動，按欠影部位／當月花果篩選待補拍清單）；**📝 通用 Markdown 野外學習筆記**（不綁單一物種，支援插入物種連結與 `#標籤`、置頂、預覽、附圖）；**🏷️ 自訂標籤管理**（改名／合併／刪除）；**📊 個人覆蓋進度統計**（見過／影過／筆記／地點／標籤／收藏百分比與分科排行）。 | `app/js/views/notebookView.js`<br>`app/js/exif.js`<br>`app/js/mapWidget.js`<br>`app/js/markdown.js` |
| **⑦ 離線資料包、備份與版本回滾** | `#/notebook?tab=offline` | 真實檢查瀏覽器 Cache Storage 狀態（已下載即持久顯示就緒）；完整（含相片）／輕量 JSON 匯出匯入；電腦端內建純 Python 版本快照 `versions/*.zip` 與 `rollback.bat` 一鍵回滾。 | `app/sw.js`<br>`scripts/version_mgr.py`<br>`rollback.bat` |

---

## 3. 系統架構與檔案分工（哪些可直接照搬？哪些要改裝？）

### 3.1 整體資料流

```mermaid
flowchart LR
  subgraph Raw["1. 原始唯讀資料（更換領域時替換）"]
    R1["官方名錄 / 描述 CSV / JSON"]
    R2["口訣 / 檢索 / 專家對照表"]
  end

  subgraph ETL["2. Python 編譯層（scripts/）"]
    B["build_data.py<br/>清洗・對齊・特徵提取・分片"]
    V["verify_data.py / verify_app.py<br/>自動化完整性與端點測試"]
  end

  subgraph Data["3. 靜態編譯產物（app/data/）"]
    D1["meta.json & index.json<br/>（首頁秒開輕量索引）"]
    D2["species_chunks/sp_0..N.json<br/>（按需懶載入詳情分片）"]
    D3["traits / top_keys / guides / map .json"]
  end

  subgraph App["4. 純靜態 PWA 前端（app/）"]
    UI["7 大 View + 通用模組<br/>(ES Modules + CSS)"]
    SW["sw.js<br/>離線快取引擎"]
    LS["localStorage<br/>設定/標籤/收藏/已見/攝影打卡"]
    IDB["IndexedDB v2<br/>sightings(含相片) + field_notes"]
  end

  Raw --> B --> Data --> UI
  B --> V
  UI <--> SW
  UI <--> LS
  UI <--> IDB
```

### 3.2 檔案複用程度分類表（遷移新領域必看）

| 類別 | 檔案清單 | 跨領域複用策略 |
|---|---|---|
| **🟢 100% 直接照搬（完全無領域耦合）** | `app/js/router.js`<br>`app/js/s2t.js`<br>`app/js/exif.js`<br>`app/js/mapWidget.js`<br>`app/js/markdown.js`<br>`app/css/styles.css`<br>`scripts/serve.py`<br>`scripts/version_mgr.py`<br>`scripts/verify_app.py`<br>`.github/workflows/deploy-pages.yml`<br>`start.bat` / `rollback.bat` | **幾乎一字不改即可複製到新專案**（只需改網站標題、品牌主色 CSS 變數 `--primary`、`CACHE_NAME` 與 `LS_KEY`/`IDB_NAME`）。 |
| **🟡 80% 通用（只需改常數／欄位標籤）** | `app/index.html`<br>`app/manifest.webmanifest`<br>`app/sw.js`<br>`app/js/store.js`<br>`app/js/tagModal.js`<br>`app/js/compareModal.js`<br>`app/js/views/notebookView.js`<br>`app/js/views/glossaryView.js`<br>`app/js/views/studyView.js`<br>`app/js/views/keyView.js` | 修改常數即可套用：<br>• `PHOTO_SHOTS`（改為鳥類 7 角度／昆蟲角度等）<br>• `FIELD_NOTE_CATEGORIES`（筆記分類）<br>• `buildExternalLinks()`（改為 eBird / HKBWS / iNaturalist 等權威連結）<br>• `compareModal.js` 的速認欄位鍵名與器官列表 |
| **🟠 領域定制層（依新物種資料重新編寫）** | `scripts/build_data.py`<br>`scripts/trait_config.py`<br>`scripts/quick_id_extractor.py`<br>`scripts/top_keys_config.py`<br>`scripts/family_guides_config.py`<br>`scripts/apg4_config.py`（可改名如 `taxonomy_map.py`）<br>`scripts/verify_data.py`<br>`app/js/svgIcons.js`<br>`app/js/views/browseView.js`（篩選條件）<br>`app/js/views/detailView.js`（速認區塊與段落） | **新領域開發 80% 的精力放在這裡**：定義新物種的原始資料解析規則、部位／特徵詞庫、野外一眼速認結構與領域專屬篩選器（例如觀鳥的「留鳥／冬候鳥／過境鳥」與「出現月份」）。 |

---

## 4. 核心資料模型（JSON Schema 速查）

只要你的 Python 編譯腳本輸出以下約定好的 JSON 結構，前端絕大部分畫面都能無縫運作：

### 4.1 輕量總索引 `app/data/index.json`（決定首頁載入速度）
只放列表渲染與搜尋所需的最精簡欄位（每筆幾十至百餘 bytes），讓 3,000+ 物種也能在手機毫秒級搜尋：
```json
{
  "families": [
    { "id": "F_HK_1", "sci": "Orchidaceae", "zhHK": "蘭科", "zhSZ": "兰科", "hk": 1, "src": "both", "gCnt": 64, "sCnt": 141, "apg": "Orchidaceae", "apgDiff": 0 }
  ],
  "genera": [
    { "id": "G_HK_10", "fid": "F_HK_1", "sci": "Zeuxine", "zhHK": "線柱蘭屬", "hk": 1, "src": "both", "sCnt": 8 }
  ],
  "species": [
    {
      "id": "S_HK_7924", "fid": "F_HK_189", "gid": "G_HK_523",
      "sci": "Ficus microcarpa L. f.", "sShort": "Ficus microcarpa",
      "zhHK": "榕樹、細葉榕", "zhSZ": "榕树", "en": "Chinese Banyan",
      "hk": 1, "src": "both", "nat": "原生", "c96": 0, "c586": 0,
      "fl": [5, 6], "fr": [5, 6, 7], "illus": 1,
      "apg": "Moraceae", "apgDiff": 0,
      "ch": 2, "t": ["habit_tree", "leaf_entire", "fruit_syconium"]
    }
  ]
}
```
> **關鍵技巧**：`ch` 指出該物種詳情位於哪一個分片（`species_chunks/sp_2.json`）；前端啟動時於記憶體預先計算每筆的繁簡合一正規化搜尋鍵 `_q = normalizeSearch(...)`，令即時搜尋不卡頓。

### 4.2 物種詳情分片 `app/data/species_chunks/sp_<0..7>.json`
每 400–500 個物種切一個檔（每檔約 1–4 MB），用戶點入某個物種時才 `fetch` 對應分片並緩存於 `state.speciesChunks` Map 中：
```json
{
  "S_HK_7924": {
    "id": "S_HK_7924", "fohkId": "7924", "sci": "Ficus microcarpa L. f.", "sciShort": "Ficus microcarpa",
    "zhHK": "榕樹、細葉榕", "zhSZ": "榕树", "enName": "Chinese Banyan",
    "enOrgans": { "habit": "...", "stem": "...", "leaf": "...", "flower": "...", "fruit": "..." },
    "zhOrgans": { "habit": "...", "stem": "...", "leaf": "...", "flower": "...", "fruit": "..." },
    "quickId": {
      "growthForm": ["Tree 喬木"],
      "habitats": ["Forests 林中"],
      "leafMargin": ["Entire 全緣"]
    },
    "phenology": { "fl": [5, 6], "fr": [5, 6, 7] },
    "ecology": { "en": "...", "zh": "..." },
    "synonyms": ["..."],
    "illusUrl": "https://...",
    "cuhkUrl": "https://...",
    "apg4": { "fohkFam": "Moraceae", "apgFam": "Moraceae", "changed": false, "note": "" }
  }
}
```

### 4.3 特徵倒排索引 `app/data/traits.json`
由 `organs`（部位定義）＋ `traits`（每個特徵包含 `id`, `organ`, `zh`, `en`, `defZh`, `defEn`, `hkSpIds`, `hkFamDirect`, `hkGenDirect`, `examples`）組成。特徵篩選頁做多選交集時，只需直接對 `hkSpIds` 陣列取交集即可，完全無需掃描全文！

### 4.4 使用者本機雙層儲存（`app/js/store.js`）
- **`localStorage`（鍵 `LS_KEY`）**：體積小、同步讀寫快，存 `prefs`、`bookmarks`、`seen`、`notes`（單一物種速記）、`tags`（自訂標籤）、`photoLog`（部位攝影勾選）。
- **`IndexedDB`（資料庫 `IDB_NAME` v2）**：容量大（支援數百 MB 圖片），存兩個 Object Store：
  1. `sightings`：野外發現紀錄（`taxonId`, `lat`, `lng`, `place`, `date`, `note`, `photos: [base64]`, `shots: []`）。
  2. `field_notes`：通用 Markdown 野外筆記（`title`, `category`, `tags`, `content`, `photos`, `pinned`, `createdAt`, `updatedAt`）。
- **JSON 備份／還原**：`exportUserBackup(includePhotos)` 一次打包 `localStorage` ＋ 兩個 `IndexedDB` Store，方便跨裝置遷移。

---

## 5. 關鍵工程寫法與實戰避坑經驗

這些是在本專案四個版本迭代中實測驗證過的細節，複用到新領域時強烈建議保留：

1. **Service Worker 切勿攔截跨網域官方圖片（`app/sw.js`）**：
   - 同源檔案（HTML/CSS/JS/JSON）走 **Cache-First + 背景更新**；地圖圖磚存獨立 `TILE_CACHE`。
   - **但外部官網圖片（如標本館、eBird 照片）必須讓瀏覽器原生 `<img>` 直接載入**，加上 `referrerpolicy="no-referrer"` 並對網址空格做 `%20` 編碼，否則 iOS Safari / 手機 PWA 會因 opaque response 引發圖片無法顯示。
2. **離線資料包要真實檢查 Cache Storage（不可只靠 `localStorage` flag）**：
   - 每次升版改動 `CACHE_NAME`（如 `hk-flora-v4`）並列出所有檔案在 `meta.json["offlineAssets"]`。前端打開離線頁時實時用 `caches.match()` 核對已快取數量與版本號，已下載即顯示「✅ 已下載完成」。
3. **相片上傳必經前端壓縮 + 純 JS EXIF GPS 解析（`app/js/exif.js`）**：
   - 手機原圖 5–12 MB，直接存 IndexedDB 很快爆容量；先用 `DataView` 解析原始 JPEG Binary 取出 GPS 經緯度與 `DateTimeOriginal`，再用 `<canvas>` 壓縮至長邊 1280px JPEG（約 150–250 KB）才儲存。
4. **雙向聯動的攝影日誌設計**：
   - 單一物種的「有效已拍部位」= `手動勾選 (photoLog)` ∪ `所有關聯地點相片紀錄勾選的部位 (sightings[].shots)`，因此在詳情頁打勾或上載實拍相片都會自動同步，資料永不打架。
5. **零依賴防 XSS Markdown（`app/js/markdown.js`）**：
   - 先把全部輸入做 `esc()` HTML 轉義，再以正則轉換標題、粗斜體、清單、核對清單、引用、白名單連結（僅允許 `#/` 站內路由與 `https://`）以及可點擊 `#標籤` 徽章，絕對安全且 0 KB 外部依賴。
6. **避免演算法假陽性（Content Audit 教訓）**：
   - 做正則自動提取特徵時（如從英文／中文描述抓顏色、大小、部位特徵），**必須先切分段落再比對對應器官**（例如只喺葉段搵葉形，只喺翼段搵翼斑），且絕不在缺乏證據時給預設值（寧缺勿濫）。
7. **Windows 批次檔編碼坑**：
   - `start.bat`、`rollback.bat` 必須存成 **純 ASCII + CRLF**（不要寫中文訊息），否則在繁體 Windows Big5/CP950 CMD 下執行會把變數截斷報錯。

---

## 6. 跨領域遷移實戰藍圖：改裝成「香港觀鳥誌（HK Field Birds）」

如果你想將這套 App 快速複製來做 **學習辨認香港鳥類**，只需按以下對照表替換領域配置，其餘 80% 程式碼直接沿用！

| 植物誌現有概念 | 觀鳥誌（HK Field Birds）對應改法 | 修改位置 |
|---|---|---|
| **分類階層**<br>科 Family → 屬 Genus → 種 Species | **目 Order → 科 Family → 種 Species**（觀鳥實戰通常直接「目 → 科 → 種」或保留「科 → 屬 → 種」，直接沿用 3 層 `rank` 即可！） | `build_data.py`<br>`browseView.js` 標籤字眼 |
| **原始資料來源**<br>FOHK（英）× FOSZ（中） | **香港觀鳥會（HKBWS）官方鳥類名錄**（中英文名、學名、留居狀況、香港級別）× **維基百科／《中國鳥類野外手冊》／AFCD BIH 鳥類庫**（`taxon_group_id` 對應鳥類） | `build_data.py` |
| **雙分類系統對比**<br>FOHK 舊分科 ↔ APG IV | **IOC World Bird List ↔ Clements / eBird 分類對照**（例如鶯科拆分為柳鶯科、樹鶯科、葦鶯科，或雀科／鵐科的學名與分科變動！） | `taxonomy_map.py`（取代 `apg4_config.py`） |
| **季節／物候篩選**<br>🌸 本月開花 / 🍒 本月結果 | **🗓️ 本月可見（1–12 月）** ＋ **居留類型篩選**（留鳥 Resident / 冬候鳥 Winter Visitor / 過境遷徙鳥 Passage Migrant / 夏候鳥 Summer Visitor / 迷鳥 Vagrant） | `index.json`（`fl`/`fr` 改為 `months: [10,11,12,1,2,3]` + `status`）<br>`browseView.js` |
| **器官分段雙語對照**<br>習性 / 莖 / 葉 / 花 / 果 | **體型姿態（Size & Jizz）/ 頭頸與喙（Head & Bill）/ 上體與翼（Upperparts & Wings）/ 下體與尾（Underparts & Tail）/ 腿足（Legs）/ 叫聲（Voice）/ 行為生境（Behaviour & Habitat）** | `build_data.py`（`enOrgans`/`zhOrgans` 鍵名）<br>`detailView.js` |
| **野外一眼速認卡（5 區）**<br>習性・葉・花・花序・果 | **1. 體型與生態**：體長級別（麻雀大／鵯大／鴿大／鴉大／鷺大）、生境（濕地泥灘／林地／市區公園／海面）<br>**2. 關鍵色塊**：主羽色、眼眉紋／過眼線、翼帶（Wing bar）<br>**3. 喙與足形**：喙形（尖細食蟲／粗錐食籽／鈎狀猛禽／長直涉禽／扁平游禽）、腳色<br>**4. 羽衣變化**：雌雄異色、繁殖羽／非繁殖羽、亞成鳥<br>**5. 聲音與行為**：鳴叫特徵、覓食方式（懸停／潛水／樹冠跳躍） | `quick_id_extractor.py`<br>`detailView.js`<br>`compareModal.js` |
| **特徵反查（`#/traits`）**<br>18 種毛被 ＋ 器官特徵 | **觀鳥視覺速查器**：<br>• 體型級別（極小→大型）<br>• 喙形分類（10 種典型鳥喙 SVG 圖示！）<br>• 頭紋特徵（眉紋／貫眼紋／頂冠／眼圈／羽冠）<br>• 尾形（平尾／叉尾／楔尾／長尾）<br>• 翼斑與飛行剪影（寬翼盤旋／尖翼疾飛／波浪飛行） | `trait_config.py`<br>`svgIcons.js` |
| **攝影打卡 7 部位（`PHOTO_SHOTS`）**<br>全株／莖／葉面／葉背／花序／花／果 | 改為觀鳥人最愛的 **7 種生態紀錄狀態**：<br>`stand` 停棲全身 · `flight` 飛版展翅 · `breeding` 繁殖羽（夏羽）· `nonbreed` 非繁殖羽（冬羽）· `female` 雌鳥 · `juvenile` 幼鳥／亞成鳥 · `behaviour` 覓食／築巢／叫聲 | `app/js/store.js`（只需改 7 行陣列！） |
| **權威外部連結**<br>標本室 / 中大 / 柴娃娃 / iPlant | **HKBWS 香港觀鳥會** · **eBird 物種頁** · **Xeno-canto 鳥聲錄音庫**（`xeno-canto.org/explore?query=...` 聽叫聲超實用！）· **Birds of the World / iNaturalist** | `store.js` `buildExternalLinks()` |
| **觀鳥可選升級亮點** | 1. **鳥聲對照**：在詳情頁內嵌 Xeno-canto 直連或精選常見鳥類短音檔（`.mp3`）作「聽聲辨鳥」閃卡測驗。<br>2. **eBird Life List 匯入**：支援匯入 eBird 匯出的 CSV，自動勾選全港已見鳥種（`state.seen`）與進度統計！ | `studyView.js`<br>`notebookView.js` |

---

## 7. 其他物種領域快速對應表

| 目標領域 | 分類 3 層 | 詳情分段（Organs） | 速認核心特徵（Quick-ID） | 攝影打卡清單（`PHOTO_SHOTS`） | 權威外部連結建議 |
|---|---|---|---|---|---|
| **🦋 香港蝴蝶** | 科 → 屬 → 種 | 成蟲翅面、翅底、雌雄異型、幼蟲與寄主植物、生境飛翔習性 | 展翅大小、翅面主色、眼斑、尾突、季節型（乾季／濕季）、幼蟲寄主植物 | 翅面展翅、翅底停棲、雄蝶、雌蝶、卵、幼蟲、蛹 | AFCD BIH、香港鱗翅目學會、iNaturalist |
| **🐸 兩棲爬行** | 目／科 → 屬 → 種 | 體型頭形、皮膚鱗片、體色斑紋、鳴聲（蛙類）、生境與活動時段（日／夜） | 活動時段（晝／夜）、生境（溪流／林地／牆壁）、毒性警示（毒蛇／無毒）、特徵斑紋 | 全身背面、頭部側面（唇鱗／鼓膜）、腹部、足趾（吸盤／蹼）、鳴囊／生境 | AFCD BIH、Reptile Database、iNaturalist |
| **🍄 真菌／菇類** | 目／科 → 屬 → 種 | 菌蓋、菌褶／菌管、菌柄與菌環／菌托、孢子印、傷口變色與氣味、基質（木生／土生） | 子實體型態（傘菌／多孔／珊瑚／腹菌）、菌褶著生方式、孢子印顏色、毒性警示、生長基質 | 菌蓋正面、菌褶／菌孔底面、菌柄與基部菌托、縱切面、傷口變色、生長基質 | iNaturalist、MushroomExpert、Index Fungorum |
| **🐠 珊瑚魚／魚類** | 科 → 屬 → 種 | 體型口位、鰭條特徵、體色條紋、生境水深、行為（群居／獨居） | 體型剪影、尾鰭形狀、主要斑紋（橫帶／縱紋／眼斑）、活動水層、珊瑚礁／河口 | 側面全身、頭部特寫、尾鰭、幼魚體色、雌雄差異、生境行為 | FishBase、AFCD BIH、iNaturalist |

---

## 8. 複製並改裝新領域 Step-by-Step 實作清單

1. **複製範本資料夾**：
   - 複製整個專案（不含 `FOHK/`、`FOSZ/`、`Reference/`、`versions/`、`app/data/`、`.git/`）到新資料夾（例如 `HK_Field_Birds`）。
2. **準備新領域唯讀原始資料**：
   - 放入新資料夾（例如 `RAW_DATA/`），並在 `.gitignore` 忽略大型版權原始檔（只提交編譯後的 `app/` 與 `scripts/`）。
3. **修改命名空間與品牌設定（5 分鐘）**：
   - `app/index.html` & `app/manifest.webmanifest`：改 App 名稱、副標題與圖示 `app/icons/icon.svg`。
   - `app/css/styles.css`：調整 `:root` 主色（例如觀鳥用深海藍 `#1B4965`、蝴蝶用暖橘棕 `#8C4A19`）。
   - `app/js/store.js`：更改 `LS_KEY`（如 `hk_birds_user_v1`）、`IDB_NAME`（如 `hk_birds_field_db`）、`PHOTO_SHOTS`、`FIELD_NOTE_CATEGORIES` 及 `buildExternalLinks()`。
   - `app/sw.js`：更改 `CACHE_NAME`（如 `hk-birds-v1`）。
4. **改寫 Python 編譯層（`scripts/`）**：
   - `build_data.py`：讀取你的 CSV/JSON，輸出符合第 4 節 Schema 的 `meta.json`、`index.json`、`species_chunks/`、`traits.json`、`top_keys.json`、`family_guides.json`。
   - `trait_config.py` & `quick_id_extractor.py`：換成新物種的特徵詞庫與速認抽取規則（只根據原文證據，不猜測）。
   - `verify_data.py`：寫入新領域的物種數、關鍵特徵抽查與防假陽性斷言。
5. **微調 3 個前端檢視檔**：
   - `browseView.js`：把花期／果期篩選改成新領域篩選器（如觀鳥的居留類型與出現月份）。
   - `detailView.js` & `compareModal.js`：更新速認卡的 5 大區塊標題與分段器官鍵名。
6. **驗證與發布**：
   - 執行 `python scripts/build_data.py` → `verify_data.py` → `verify_app.py`。
   - 建立新 GitHub Repo → Push → 在 GitHub Settings → Pages 啟用 **GitHub Actions**，1 分鐘內即有專屬線上版 PWA！

---

## 9. 附錄：快速啟動新物種 App 的 AI 開發 Prompt 範本

日後你想用 AI 助手快速複製這套 App 到新領域（例如香港觀鳥），只需把這份文檔放進新資料夾，然後直接貼上以下提示詞即可：

```text
我想參考同目錄下的 ARCHITECTURE_AND_REUSE_GUIDE.md（原版為香港植物誌 v3.1.0），
沿用同一套「Python 零依賴編譯 ＋ 純靜態離線 PWA（ES Modules + IndexedDB + Service Worker）」架構，
建立一個全新的【香港觀鳥誌（HK Field Birds）】App。

我的原始資料放在 RAW_DATA/ 資料夾中（請先檢查欄位結構，切勿修改原始檔）。
請保留以下所有通用模組功能：
1. 輕量 index.json ＋ 分片懶載入 species_chunks/
2. 繁簡通搜、自訂 #標籤系統與標籤管理
3. 器官／部位分段中英對照、可收合區塊、2–3 種並排詳細對比
4. 頂層互動檢索表（步進 ↔ 全文表）與科屬野外口訣卡
5. 部位 × 多特徵反查器（含 SVG 示意圖）
6. 術語詞典與閃卡測驗
7. 野外紀錄（互動地圖、EXIF GPS 相片壓縮上載、7 角度攝影打卡聯動、通用 Markdown 學習筆記、個人進度統計、離線資料包與 JSON 備份）
8. 嚴謹求證原則（所有物種資料與外部連結必須有據可查，不臆測不杜撰）＋ 自動化驗證腳本與版本回滾機制。

請先讀取我的原始資料，並參考指南第 6 節提出針對鳥類領域的實作計劃給我確認。
```
