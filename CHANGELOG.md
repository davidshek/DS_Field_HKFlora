# 修改記錄（CHANGELOG）

本專案內建純 Python 版本快照與一鍵回滾系統（`versions/*.zip` + `rollback.bat`）。  
如需隨時返回任何舊版本，請雙擊 **`rollback.bat`** 並輸入版本號（例如 `v1.0.0`），系統會先自動備份當前狀態再安全還原。

---

## v3.22.1 (2026-12-30) — 野外行程自訂 Tag 篩選系統 × 手機窄屏行程卡排版修復
### 新增與修正
1. **野外行程自訂 Tag（篩選、查找、無損合併與多格式導出）**（`app/js/store.js`、`app/js/tripModal.js`、`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 行程資料結構新增 `tags` 陣列（`normalizeTripTags()` 自動去 `#`、去重，並提供 `getAllTripTagStats()` 統計）。
   - 於「新增／編輯行程彈窗」及「物種詳情頁即場開新行程表單」加入 **`🏷️ 行程標籤`** 輸入框與**一鍵點擊重用已有標籤／常用野外標籤快選**（`賞樹`、`賞蕨`、`郊野公園`、`濕地／紅樹林`、`導賞／帶隊`、`夜行` 等）。
   - 行程列表頂部新增 **`🏷️ 標籤篩選`** 列（支援單選及多標籤交集篩選與一鍵清除）；行程卡與行程詳情頁均顯示可點擊 **`#標籤`** 膠囊即時篩選；全域搜尋框同步支援搜尋行程標籤。
   - 多隊友 JSON 無損合併時自動聯集雙方 `tags`；導出 **JSON**、**Markdown 報告**（`**標籤**`）及 **CSV／Excel**（新增 `行程標籤` 欄）完整保留標籤。
2. **修復 iPhone／手機窄屏行程卡操作按鈕右側截斷與響應式優化**（`app/js/views/notebookView.js`、`app/js/tripModal.js`、`app/css/styles.css`）：
   - 移除 `.trip-card` 按鈕列 `flex-shrink: 0` 並改用 `.trip-card-actions`（窄屏自動滿寬換行，全部 6 粒按鈕 100% 完整顯示）；將行程詳情頁快速加入列（`.trip-add-row`）、單筆編輯列（`.trip-two-col`）及彈窗表單列（`.trip-date-title-row`／`.form-row-2`）改為響應式折疊，確保 390px 手機零水平溢出。
3. **快取與 390px 實機視口驗證**（`app/sw.js`、`app/data/meta.json`、`app/js/app.js`、`scripts/build_data.py`）：
   - Service Worker 升版至 **`hk-flora-v33`**；通過 `verify_app.py`（23 個 JS 模組＋65 端點 HTTP 200）及 Headless Edge CDP **390×844 手機視口** 4/4 自動化與截圖目視檢核（`docOverflow: 0`、`clippedBtns: []`、0 console errors）。

---

## v3.22.0 (2026-12-30) — Phase 26：野外植物行程記錄系統（詳細頁一鍵加入行程 × 多檔無損匯入整合 × 多格式導出）
### 新增與優化
1. **IndexedDB v3 野外行程資料層、多格式導出與多隊友無損合併引擎**（`app/js/store.js`）：
   - 升級瀏覽器本地離線資料庫至 **IndexedDB v3**（新增 `trips` object store，並備妥 `localStorage` 後備與自動併入系統全量備份 `exportUserBackup()`／`importUserBackup()`）。
   - 每次行程完整支援**日期、行程名稱／山徑路線、地點、同行隊友、天氣／生境、總結備註**及 **`⭐ 當前進行中行程`** 置頂標記；行程內每種植物記錄支援連結 App 物種 ID（或自訂名稱）、**6 種野外物候狀態**（`🌸 開花`、`🍒 結果`、`🌿 孢子囊`、`🌱 幼苗`、`🍂 落葉／換葉`、`🪵 樹皮觀察`）、單株觀察備註、記錄人及同日定位相片筆記一鍵同步（`syncSameDaySightingsToTrip`）。
   - **三格式導出**：便攜 **JSON（`hk-field-flora-trips` v1）**（支援單次或全部行程，供自己換機或隊友合併）、**Markdown 報告（`.md`，按親緣科序分組）** 及 **UTF-8 BOM CSV／Excel（`.csv`）**。
   - **多檔智能無損匯入整合**：支援一次過揀選多個隊友／裝置導出嘅行程 JSON 檔（亦相容整機備份檔），預覽合併摘要後提供**「智能無損整合」**（預設：同 ID 或同日期＋同路線名自動合併，同種植物去重並聯集物候、合併同行名單、以 `[記錄人]` 保留各方備註絕不覆蓋）或**「全部作為新行程匯入」**。
2. **任何植物詳細頁「🥾 加入行程」快速打卡按鈕與彈窗**（`app/js/views/detailView.js`、`app/js/tripModal.js`、`app/index.html`、`app/css/styles.css`）：
   - 每一個植物種詳細頁操作列新增 **`🥾 加入行程`**（已收錄於 N 個行程時即時亮起顯示 **`🥾 行程 (N)`**），並於物種標籤列渲染可點擊嘅 **`🥾 <日期> <行程名>`** 徽章，一點直達該行程清單頁。
   - 專屬快速彈窗（`#trip-quick-dialog`）頂部提供 **`⚡ 一鍵加入此行程`**（直對當前進行中／最近行程）、物候快選標籤、備註／記錄人輸入、預設勾選但可隨時取消嘅 **`✓ 自動同步標記本種為「已見過」`**、多行程勾選清單，以及即場 **`＋ 即場開新野外行程並加入本種`** 內聯表單。
3. **「野外紀錄」分頁新增專屬 `🥾 野外行程` 行程列表與清單管理介面**（`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 頁首新增 **`🥾 ＋ 新增野外行程`** 快捷按鈕及 **`🥾 野外行程`** 分頁（支援 `#/notebook?tab=trips` 與 `?trip=<id>` 深層連結及全域搜尋匹配行程名、地點、隊友與植物名）。
   - **行程詳情頁**支援內聯自動補全搜尋加入植物、同日定位相片筆記一鍵同步、**`🕒 加入先後`**／**`🌿 按親緣科序分組（GBIF × APG IV）`** 排序切換、單筆物候／備註即時編輯及三格式導出。
4. **快取與全套驗證**（`app/sw.js`、`app/data/meta.json`、`app/js/app.js`、`scripts/build_data.py`）：
   - Service Worker 升版至 **`hk-flora-v32`**（將 `./js/tripModal.js` 納入 `APP_SHELL` 共 54 項離線資源）；通過 `verify_data.py`（19 個加密金庫無損＋公開版 0 洩漏）、`verify_app.py`（23 個 JS ES 模組＋65 端點 HTTP 200）及 Headless Edge CDP 4/4 端到端測試與 4 張截圖目視檢核（0 console errors）。

---

## v3.21.0 (2026-12-29) — Phase 25：完整整合《Floral Diagrams (2022)》全書與科屬種花圖式專卡 × 分類頁 GBIF／APG IV 親緣關係排序
### 新增與優化
1. **整合《*Floral Diagrams: An Aid to Understanding Flower Morphology and Evolution*》（Louis P. Ronse De Craene, Cambridge Univ. Press, 2022 第 2 版）全書至植物課堂（第 7 本教材）與英文詞典**（`scripts/floral_diagrams_parser.py`、`scripts/build_data.py` → `vault_botany.enc`、`vault_floral_diagrams.enc` 101 KB、`vault_floral_imgs.enc` 4.29 MB、`vault_en_dict.enc`）：
   - 完整收錄全書 **3 大部 14 章 51 節**（106,403 字）為植物課堂 Book #7 **`🌸 Floral Diagrams (2022)`**，內嵌全部 **203 幅高清 WebP 花圖式與符號表**（含 Table 3.1 / Table 2.1，點擊燈箱全屏放大）、原書花程式排版（完整保留上位子房 $\underline{G}$、下位子房 $\overline{G}$、半下位子房與上標）及 App 香港植物連結。
   - 解析書尾 **280 條花形態學 Glossary**（`+115` 條新詞、`165` 條既有詞補充釋義）併入 `vault_en_dict.enc` 與全 App 查詞（新增 `🌸 Floral Diagrams 2022` 來源篩選）。
2. **科／屬／種詳細頁三級智能承繼「🌸 花圖式與花程式（Floral Diagram）」專卡**（`app/js/store.js`、`app/js/views/detailView.js`、`app/css/styles.css`）：
   - 結構化提取全書 **177 個科／亞科專節**（直接命中香港 **157 科 / 97 屬 / 31 種**，並透過 APG IV 對應及三級智能承繼覆蓋全港被子植物科屬種詳情頁）：
     - `✨ 本種原書實繪花圖式`（預設展開） → `🌿 本屬／同屬代表花圖式`（預設展開） → `🌸 本科代表花圖式與通式參考`（科頁預設展開；屬／種頁預設顯示花程式橫條並摺疊大圖，一鍵展開即睇）。
   - 多子圖共用同一圖版（如 Fig. 9.54 A/B/C、Fig. 9.15 A/B）自動合併去重僅繪製一次高清白底圖版，並附一鍵 **「📐 符號圖例 (Table 3.1)」** 燈箱彈窗及 **「📖 原書全文 →」** 直達課堂章節。
3. **`#/browse` 分類頁科／屬／種按親緣關係排序（GBIF Backbone × PPG I / Christenhusz / APG IV 線性演化序）**（`scripts/gbif_phylo_order.py`、`app/js/store.js`、`app/js/views/browseView.js`）：
   - 透過 GBIF Backbone Taxonomy API 核對並快取全 App **418 個科**（香港／深圳／全國 **0 個未定位科**），嚴格按 **PPG I 石松與蕨類 → Christenhusz 裸子植物 → APG IV 基部被子植物 (ANA) → 木蘭類 → 單子葉 → 真雙子葉（基部→薔薇類→石竹類→菊類）** 排列。
   - 預設啟用 **`🌿 親緣排序`**（可一鍵切換 **`🔤 A–Z`** 或 **`📊 物種數`**，自動記憶偏好），於列表自動顯示**演化支 · 目（科頁）**或**目 · 現代科（屬／種頁）**分組橫條，支援直接搜尋目名（如 `木蘭目`、`Lamiales`），並於詳情頁顯示可點擊的「目」徽章。
4. **快取與全套驗證**（`app/sw.js`、`app/js/app.js`、`scripts/verify_data.py`）：
   - Service Worker 升版至 **`hk-flora-v31`**（納入兩個新 `.enc` 檔共 53 項 `APP_SHELL`）；通過 `verify_data.py`（19 個加密金庫無損＋公開版 0 洩漏）、`verify_app.py`（64 端點 HTTP 200）及 Headless Edge CDP 4/4 端到端與 4 張截圖目視檢核（0 console errors）。

---

## v3.20.0 (2026-12-28) — Phase 24：新增全港 230 個離線三角網測站（標高柱 ▲）圖層 × 防 CSDI 限流（`Load failed`）優化與手機重試條修復
### 新增與優化
1. **整合地政總署《大地測量控制站數據庫》全港 230 個三角網測站／標高柱（100% 離線）**（`scripts/hk_outdoor_fetcher.py`、`scripts/build_data.py` → `app/data/vault_hk_outdoor.enc` 544.9 KB，`app/js/mapWidget.js`、`app/js/views/mapView.js`）：
   - 精選官方數據集（`landsd_rcd_1637226129981_91080`）Layer 2（`Trig_point`）全港 **230 座三角網測站／標高柱**（略過 6,000+ 路邊水準點及導線點保持地圖清爽），僅增 14.5 KB 完整離線打包至加密圖庫；`#/map` 政府開放空間圖層總數由 36 個升至 **37 個**（預設關閉，進階模式零公開洩漏）。
   - 於 `HKMapWidget` 新增經典測繪紅三角形 **`▲`（`shape: 'triangle'`）** 標記渲染器，地圖於 `z13+` 自動標示站名與海拔高度（例如 `▲ Robin's Nest 493m`）；支援於 `#/map` 搜尋欄直接以站號（如 `60`）或山名（如 `Robin's Nest`、`Tai Mo Shan`）一鍵定位，點擊彈窗顯示站號、地點、香港主水平基準海拔（`HKPD m`）、標誌類型（`Type A Beacon` 等）、HK1980 網格座標（`Easting / Northing`）及 Google Maps 導航。
2. **全面解決手機聯網掃描 CSDI 樹木觸發限流（`Load failed`）及窄屏重試掣被截斷問題**（`app/js/mapWidget.js`、`app/js/hkTreeApi.js`、`app/js/views/mapView.js`、`app/css/styles.css`）：
   - **防 Azure Front Door WAF 限流**：拖動／縮放防抖放寬至 **`900ms`**；視口掃描改為**串行逐個部門查詢（間隔 250ms）** 且取消自動重試（`retries = 0`）；一旦遇上 `Load failed`／HTTP 403/429 即刻中止後續排隊不重複撞牆，並提示明確建議（`建議只開 1–2 個聯網樹層`）；恢復 ~110 米街區記憶體快取（`step = 1000`，`z20–z21` 最小 65 米下限）令同區微調 0 額外請求，同時頂部計數繼續嚴格只統計螢幕可視範圍內樹木。
   - **修正 iPhone 390px 狀態提示條換行**：`.omap-status-chip` 改為 `white-space: normal; display: inline-flex; flex-wrap: wrap;` 圓角暗底卡片，確保 **`🔄 重試`** 按鈕於任何手機螢幕 100% 完整顯示可點。
3. **快取與全套驗證**（`app/sw.js`、`app/js/app.js`、`scripts/verify_data.py`）：
   - Service Worker 升版至 **`hk-flora-v30`**；通過 `verify_data.py`（31 個離線圖層＋230 座三角網測站＋公開版 0 洩漏）、`verify_app.py`（62 端點 HTTP 200）及 Headless Edge CDP 桌面（1360×920）＋手機（390×844）雙視口自動化與截圖目視檢核（0 console errors）。

---

## v3.19.2 (2026-12-27) — 補齊路政署負數樹種代碼（#-1/-2/-3）解碼 × 修正地圖狀態列只統計眼前螢幕內實際樹木
### 修正與優化
1. **補齊路政署（HyD）官方負數 `SPEC_TYPE` 代碼解碼**（`app/js/hkTreeApi.js`）：
   - 完整解碼官方 `-1`（`未能確認樹種`）、`-2`（`未能鑑別樹種`）、`-3`（`其他樹種`），不再出現 `樹種代碼 #-2` 原始數字標籤。
2. **收緊高倍縮放查詢框並只統計螢幕可視範圍內樹木**（`app/js/hkTreeApi.js`、`app/js/views/mapView.js`）：
   - `z18–z21` 查詢框格網收細至 ~25 米，避免郊野山林畫面因外擴過闊而拉入畫面外馬路邊數百棵無關樹木。
   - 地圖頂部狀態列改為嚴格計算落於眼前可視螢幕內的官樹數量；若山林畫面內確為 0 棵登記官樹，清晰顯示 `🌿 眼前畫面暫無政府登記樹（天然山林不屬市區／路旁樹庫）`。
3. **快取與驗證**（`app/sw.js`、`app/data/meta.json`、`app/js/app.js`、`scripts/build_data.py`）：
   - Service Worker 升版至 **`hk-flora-v29`**；通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 驗證（0 console errors）。

---

## v3.19.1 (2026-12-27) — 修正手機全開 5 聯網樹庫「未能連線」誤報 × 建築署／漁護署英文學名自動配對香港中文名顯示
### 修正與優化
1. **全地圖樹木「英文學名 → 香港中文名」毫秒級自動配對（種級＋屬級全支援）**（`app/js/store.js`、`app/js/views/mapView.js`）：
   - 新增 O(1) 雜湊索引 `resolveTreeDisplayName()`，自動識別建築署（ArchSD）、漁護署（AFCD）等只含英文學名的官方樹種（含異名、`(syn. ...)` 括弧異名及 `Eucalyptus spp.` 等屬級標記），地圖標籤直接顯示簡潔香港中文名（例如 `榕樹`、`木荷`、`台灣相思`、`黃葛樹`、`桉屬`），彈窗與重疊清單同步呈現「中文名主標 ＋ 拉丁學名副標」，屬級樹木另附「🌿 查看本屬雙語詳情 →」直達按鈕。
2. **徹底修正手機全開多層聯網樹庫時「暫時未能連線」誤報與限流問題**（`app/js/hkTreeApi.js`、`app/js/views/mapView.js`）：
   - 將視口聯網掃描由原本 `Promise.all`（任何 1 部門逾時或被限流即拋棄全部結果）改為**逐部門獨立容錯載入 ＋ 每次最多 2 條連線錯峰查詢（防 CSDI WAF 頻率限制）＋ 拖動／縮放自動取消舊掃描**。
   - 手機連線逾時由 12 秒放寬至 18 秒並加入瞬斷／限流（HTTP 403/429/5xx）自動重試 1 次；若個別部門仍逾時，其餘成功部門的樹木照樣即時呈現，並於狀態列清楚提示原因與提供一鍵 **`🔄 重試`** 按鈕（同步修正舊文案 `25 個` → `30 個離線圖層`）。
3. **快取與驗證**（`app/sw.js`、`app/data/meta.json`、`app/js/app.js`、`scripts/build_data.py`）：
   - Service Worker 升版至 **`hk-flora-v28`**；通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 3/3 實測與 `z19` 截圖目視檢核（0 console errors）。

---

## v3.19.0 (2026-12-27) — Phase 23：集齊全港 11 個 CSDI 官方樹木位置 API（＋100,114 棵 → 全港 54.3 萬棵樹 × 36 個政府空間圖層）
### 新增與優化
1. **整合香港政府空間數據共享平台（CSDI）最後 3 個尚未納入的官方樹木位置 API（合共 +100,114 棵官樹）**（`scripts/hk_outdoor_fetcher.py`、`scripts/build_data.py` → `app/data/vault_hk_outdoor.enc` 530.4 KB、`app/js/hkTreeApi.js`）：
   - **🌲 漁護署 AFCD《郊野公園其他康樂場地或設施樹木》（`afcd_rcd_1728898157872_63648`，3,563 棵，100% 離線）**：精準配對 **3,301 / 3,563 棵（92.6%）涵蓋 206 種香港植物**，補齊全港郊野公園次要場地、告示牌與燒烤場樹木，行山無網絡照常即查。
   - **🏢 房屋委員會 HA《公共屋邨內的大型樹木（胸徑 > 500mm）》（`housingauthority_rcd_1788331402958_44090`，4,371 棵，100% 離線）**：精準配對 **4,355 / 4,371 棵（99.6%）涵蓋 82 種香港植物**（含官方中文名與屋邨編號），將全港公共屋邨最具代表性的大型古樹離線收入地圖與物種頁。
   - **⛰️ 建築署 ArchSD《護養位於人造斜坡上的樹木》（`archsd_rcd_1629267205233_1276`，92,180 棵，聯網實時 CORS 查詢）**：併入 `app/js/hkTreeApi.js` 成為第 5 個大型實時樹庫，全港聯網官方樹庫由 **43.8 萬棵躍升至 530,651 棵**，支援物種詳情頁同步反查、單一物種專注模式及 `#/map` 縮放至 `z15+` 即時掃描可視範圍內人造斜坡樹木（附樹高、胸徑、樹冠與古樹編號）。
2. **雙向整合至物種詳情頁、`#/map` 36 圖層抽屜與單一物種專注模式**（`app/js/store.js`、`app/js/views/mapView.js`、`app/js/views/detailView.js`、`app/js/app.js`）：
   - `#/map` 政府開放空間數據圖層由 33 個升至 **36 個**（全部新層預設關閉，按需自由開關），離線登記官方樹木總計達 **11,262 棵**（漁護／房委／渠務／土拓）＋ 738 棵古樹名木 ＋ 213 塊解說牌 ＋ 530,651 棵聯網樹庫 ＝ **全港 54.3 萬棵官方樹全覆蓋**。
   - 物種詳情頁 **`🌳 香港實地賞樹與野外分佈位置`** 專卡自動列出離線漁護署郊野場地與房委會屋邨大樹地點（一鍵飛往地圖定位），按「聯網查全港實地種植分佈」同步查詢 5 大部門（含建築署斜坡樹）並於單一物種專注模式清晰繪製所有離線＋聯網實地座標。
3. **進階模式完全隔離（Zero Public Leakage）與全套驗證**（`app/sw.js`、`scripts/verify_data.py`）：
   - Service Worker 升版至 **`hk-flora-v27`**；通過 `verify_data.py`（全 17 金庫無損、30 離線圖層＋公開版 0 洩漏）、`verify_app.py`（62 端點 HTTP 200）及 Headless Edge CDP 5/5 端到端與 3 張截圖目視檢核（0 console errors）。

---

## v3.18.0 (2026-12-26) — Phase 22：整合 AFCD《香港昆蟲名錄（第二版，2025）》植物×昆蟲寄主生態與三級營養鏈 × 「🐛 寄主植物」與「🦋 蝴蝶寄主」標記 × 昆蟲反查寄主植物
### 新增與優化
1. **解析並封裝 AFCD《香港昆蟲名錄（第二版，2025）》Part 2 全部植物相關生態資料至獨立進階加密金庫**（`scripts/hk_insects_parser.py`、`scripts/build_data.py` → `app/data/vault_hk_insects.enc`，僅 **186.3 KB**）：
   - 整合 ① **`part2_plant_hosts.csv`**（活體寄主植物×食植昆蟲）、② **`part2_stored_products.csv`**（過濾出植物類儲藏製品／乾根／種子／木材／煙葉等）、③ **`part2_natural_enemies.csv`**（三級營養鏈天敵連結），並以 `taxonomic_list.csv` 自動補齊所有昆蟲目中英文全名；嚴格略過純脊椎動物寄生蟲的 `part2_vertebrate_parasites.csv`（0 條植物紀錄）。
   - 採嚴格 **「種歸種、屬歸屬」** 配對原則：精準配對 **1,759 種本 App 植物**（含 **521 種香港蝴蝶幼蟲寄主植物** 與 **33 種儲藏植物製品**）＋ **860 個屬的 `Genus sp.` 屬級紀錄**，涵蓋 **3,585 種香港昆蟲（含 270 種蝴蝶）** 及 **551 種捕食／寄生天敵**（連結至 574 種食植／儲藏昆蟲，共 1,830 條天敵關係）。
2. **新增內建「`🐛 寄主植物`」與「`🦋 蝴蝶寄主`」標記（Tag）及昆蟲反查寄主植物**（`app/js/store.js`、`app/js/views/browseView.js`、`app/css/styles.css`）：
   - 於 `#/browse` 種分頁與屬分頁加入 **`🐛 寄主植物 (N)`** 篩選掣（種分頁並列 **`🦋 蝴蝶寄主 (521)`**），支援搜尋 `#寄主植物`／`#蝴蝶寄主`，每張寄主植物卡片與詳情頁頂部均自動顯示 **`🐛 寄主植物 (N)`**（蝴蝶寄主並列 **`🦋 蝴蝶寄主 (N)`**）標章，且不佔用用戶個人自訂標籤空間。
   - **雙向昆蟲反查寄主**：於 `#/browse` 搜尋欄輸入任何香港昆蟲中英文名或學名（如「玉帶鳳蝶」、「綿蚜」、「Papilio」），即時呈現命中昆蟲膠囊；點擊即鎖定該昆蟲並列出其所有香港寄主植物（含可展開天敵名單與種／屬分頁切換）。
3. **物種頁與屬頁新增可摺疊「`🦋 香港昆蟲與寄主生態（AFCD 2025）`」專卡**（`app/js/views/detailView.js`）：
   - **蝴蝶幼蟲寄主置頂高亮**：若該植物為蝴蝶食草，專卡頂部自動以暖金區塊展示全部蝴蝶名單，點擊任一蝴蝶即可反查佢所食的其他香港植物。
   - **昆蟲目篩選 ＋ 卡內搜尋 ＋ 儲藏製品專區 ＋ 天敵三級營養鏈**：按昆蟲目（蝴蝶、蛾類、半翅目、鞘翅目、雙翅目、膜翅目等）即時篩選，每隻具天敵紀錄的昆蟲附 **`🛡️ 天敵 (k)`** 按鈕即時展開寄生蜂／寄生蠅／捕食者名單；屬級紀錄嚴格保留於屬頁，物種頁底部僅附跳轉提示防跨種污染。
4. **進階模式完全隔離（Zero Public Leakage）與全套驗證**（`app/js/app.js`、`app/sw.js`、`scripts/verify_data.py`）：
   - `vault_hk_insects.enc` 全數受進階加密模式保護，未解鎖公開版 0 洩漏；Service Worker 升版至 **`hk-flora-v26`**（51 項離線殼層資源）；通過 `verify_data.py`（全 17 個加密金庫無損）、`verify_app.py`（62 端點 HTTP 200）及 Headless Edge CDP 6/6 端到端與 5 張截圖目視檢核（0 console errors）。

---

## v3.17.0 (2026-12-22) — Phase 21：《Ferns: Lessons in Survival》66 幅原書圖版植物課堂第 6 本教材 × 地圖單一物種專注分佈模式 × 全 App 任意中英文字即時查植物詞典
### 新增與修正
1. **新增「🌱 植物課堂（`#/botany`）」第 6 本圖文教材：《*Ferns: Lessons in Survival from Earth's Most Adaptable Plants*》（Fay-Wei Li & Jacob S. Suissa，Hardie Grant 2025）**（`scripts/ferns_survival_parser.py`、`scripts/build_data.py` → `app/data/vault_botany.enc` 273.1 KB ＋ `app/data/vault_botany_ferns_imgs.enc` 3.42 MB、`app/js/store.js`、`app/js/views/botanyView.js`）：
   - 完整解析原書 `Introduction`、第 1–10 章及 `Further Reading`，共 **12 章 82 節（36,854 字）**，保留原書引言金句框（`[[QUOTE]]`）、物種聚焦卡（`[[SPOTLIGHT]]`）、子標題（`[[SUBHEAD]]`）與圖片說明；現時植物課堂合共涵蓋 **6 本權威植物教材（29 章 188 節）**。
   - **66 幅原書彩色植物圖版與科學圖解（按需懶解密零啟動負荷）**：自動排除裝飾線條，將全部 66 幅插畫與構造圖壓縮並獨立加密於 `vault_botany_ferns_imgs.enc`（3.42 MB），閱讀該章節時才按需解密載入，點擊即開啟全螢幕燈箱放大細看。
   - **自動交叉連結 91 個本 App 香港／台灣蕨類科屬種**：每節文末自動附上 **`🔗 本節提及的本 App 蕨類科屬種`** 標籤列，一鍵跳轉至對應科、屬或物種詳情頁。
2. **徹底修正物種頁「🌳 聯網查全港實地種植分佈 → 🗺️ 地圖檢視」顯示無關樹木問題，新增「🎯 單一物種實地分佈專注模式」**（`app/js/hkTreeApi.js`、`app/js/views/mapView.js`、`app/js/views/detailView.js`）：
   - 過往從物種詳情頁跳轉 `#/map?liveSp=...` 或 `#/map?sp=...` 時，地圖仍保留舊有背景樹圖層（渠務署 3,255 棵、古樹名木 738 棵等）並於放大時觸發「可視範圍全部官樹掃描」，導致畫面被其他無關樹種淹沒。
   - 升級後進入單一物種模式即自動暫時隱藏其他無關背景樹圖層及暫停全區掃描（**不修改**用戶原已儲存的圖層勾選設定），專注合併顯示該物種於**全港 4 大聯網官方樹庫（漁護署／康文署／路政署，每部門查詢上限提升至 500 棵）＋ 離線古樹／解說牌／渠務署／土拓署／河道名錄**的所有實地座標點，並自動縮放至全部點位範圍。
   - 地圖頂部新增清晰狀態卡顯示各部門棵數與 **`🌿 返回物種詳情`**、**`× 結束物種篩選（恢復圖層）`** 按鈕；一鍵退出或於圖層抽屜手動切換圖層即無縫恢復原本設定。另修正 CSDI 座標香港範圍防呆驗證與錯誤結果快取防護。
3. **全 App 任意中英文字即時查植物詞典（3 合 1 查詞體驗，進階模式專屬）**（`app/js/dictModal.js`、`app/js/app.js`、`app/index.html`、`app/css/styles.css`）：
   - **① 反白選字浮動查詞氣泡（`📖 查詞典「…」`）**：在 App 內任何頁面、文章、詳情頁或彈窗反白任何中文植物詞或英文／拉丁術語，立即於選取文字上方浮現一鍵查詞氣泡（兼容桌面滑鼠與手機長按選取）。
   - **② 全站雙擊查詞**：在任何非輸入區文字雙擊即可直接查詢該英文／拉丁詞或中文植物術語。
   - **③ 頂部工具列全域單點查詞開關（`👆`）**：點亮後在全 App 任何頁面單點一個英文詞或中文植物詞（自動最長詞組配對形態術語、詞典中文釋義與蕨類名詞）即彈出詞典，並與植物課堂內既有 `👆 點詞查典` 狀態即時同步。
   - **智慧中英混合全庫檢索**：查英文／拉丁自動偵測最佳分頁（`英文植物詞典` → `拉丁詞源` → `Mabberley`）；查中文直接呈獻整合結果面板，一次並列 **本 App 185 個雙語植物形態特徵釋義（附「篩選具此特徵植物 →」按鈕）**、**英文權威詞典中文對應詞條**、**郭城孟台灣蕨類《名詞解釋》原文** 及 **同名科／屬／種直達標籤**。
4. **進階模式完全隔離（Zero Public Leakage）與全套驗證**（`app/sw.js`、`scripts/verify_data.py`）：
   - 第 6 本教材、66 幅彩色圖版及全 App 查詞功能均嚴格受進階加密模式保護，未解鎖公開版 0 洩漏；Service Worker 升版至 `hk-flora-v25`（50 項離線殼層資源），通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 6/6 端到端與 5 張截圖目視檢核（0 console errors）。

---

## v3.16.0 (2026-12-21) — Phase 20：郭城孟《台灣蕨類圖鑑 1–2 冊》571 種全收錄 × 557 幅黑白手繪葉形／孢子囊圖 × 植物課堂第 5 本教材
### 新增與優化
1. **整合郭城孟《蕨類圖鑑：台灣三百多種蕨類生態圖鑑》（第 1 冊，426 頁）及《蕨類圖鑑2：進階珍稀篇》（第 2 冊，386 頁）共 571 種台灣蕨類**（`scripts/tw_ferns_ocr_parser.py`、`scripts/build_data.py` → `app/data/vault_tw_ferns.enc` 208.4 KB ＋ `app/data/vault_tw_fern_drawings.enc` 2.45 MB）：
   - 以 5 核本地 Windows WinRT OCR 掃描解析全兩冊 786 頁，精準識別奇偶頁左右排版及三欄寬圖排版，並與 `Reference/2019全圖鑑索引_蕨類.xlsx`（787 筆台灣官方蕨類名錄與紅皮書等級）交叉校對學名與中文名，全數收錄 **571 種蕨類（第 1 冊 301 種 ＋ 第 2 冊 270 種；含 156 種台灣紅皮書 `CR / EN / VU / NT` 物種）** 及 **32 個科總論導覽**。
   - **港台共有蕨類（121 種）**：於原有香港物種詳情頁自動疊加可摺疊 **`🇹🇼 台灣《蕨類圖鑑》（郭城孟 1–2 冊）`** 專卡，並列六格生態標籤（海拔、生態帶、地形、棲息地、習性、頻度）、`● 特徵`、`● 習性`、`● 分布`、`【附註・相似種對比】` 與原書圖說。
   - **台灣增補蕨類（450 種，`hk: 0, src: 'twfern'`）**：連結至現有蕨類科屬，平時在「只看香港植物」下不干擾香港清單；於 `#/browse` 種分頁點擊全新 **`🇹🇼 台灣蕨類 (571)`** 篩選掣即一次瀏覽全部港台 571 種蕨類（卡片另附 `🇹🇼 圖鑑1/2` 及 `🔴 CR/EN/VU/NT` 紅皮書標章）。
2. **裁切並內嵌 557 幅黑白手繪葉形與孢子囊結構圖（按需懶解密零啟動負荷）**（`app/js/store.js`、`app/js/views/detailView.js`、`app/css/styles.css`）：
   - 從每種物種頁右上角精準裁切葉形輪廓與孢子囊／孢膜放大手繪圖，轉為高對比 8 色自適應壓縮 PNG（每幅約 2–10 KB），獨立封裝於 `vault_tw_fern_drawings.enc`（2.45 MB）；僅在打開蕨類詳情頁時按需解密顯示於暖紙白框內（深色模式下依然清晰銳利），點擊即可全螢幕燈箱放大細看。
3. **新增「🌱 植物課堂」第 5 本教材：`🇹🇼 台灣《蕨類圖鑑》導論與名詞解釋`**（`scripts/build_data.py` → `app/data/vault_botany.enc`、`app/js/views/botanyView.js`）：
   - 收錄兩冊導讀文章與書末完整蕨類形態構造《名詞解釋》（2 章 4 節），現時植物課堂合共涵蓋 **5 本權威植物教材（106 節）**。
4. **進階模式完全隔離（Zero Public Leakage）與全套驗證**（`app/js/app.js`、`app/sw.js`、`scripts/verify_data.py`）：
   - 所有台灣蕨類文字、450 種台灣增補物種、557 幅黑白手繪圖及植物課堂第 5 本教材均受進階加密模式保護，未解鎖公開版 0 洩漏；Service Worker 升版至 `hk-flora-v24`，通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 5/5 端到端與 4 張截圖目視檢核（0 errors）。

---

## v3.15.0 (2026-12-21) — Phase 19：修正 z20–z21 樹木消失與星狀散開 × 渠務署 26 條生態河道植物名錄雙向連結 × 渠務署 3,255 棵＋土拓署 73 棵離線樹木 × 漁護署 9 個海岸公園
### 新增與修正
1. **徹底修正高倍縮放（`z20–z21`）與「🔍 再放大散開」後樹木消失問題 ＋ 新增同點樹木星狀散開（Spiderfy）**（`app/js/hkTreeApi.js`、`app/js/mapWidget.js`）：
   - 修正 `queryViewportLiveTrees()` 原本以四捨五入格網導致 `z20–z21` 查詢框上下左右座標重合（面積為 0 而回傳 0 棵樹）的缺陷，改為**外擴邊界量化（`floor`／`ceil` ＋ 最小 65 米緩衝）**，實測按「🔍 再放大散開」至 `z21` 穩定載入全數 309 棵眼前樹木且每棵樹名清晰分離。
   - 於 `HKMapWidget` 加入 **`z20–z21` 同點樹木星狀散開（Spiderfy）**：若多棵官方樹填寫了相同或極近座標（螢幕距離 < 10px），放大至 `z20–z21` 即以細引線環狀展開，逐棵獨立可點。
2. **新增 4 項高學習價值香港政府 CSDI 開放空間數據集（總圖層由 29 升至 33 個，全部預設關閉、進階模式零公開洩漏）**（`scripts/hk_outdoor_fetcher.py`、`scripts/build_data.py` → `vault_hk_outdoor.enc` 317.4 KB）：
   - **🏞️ 渠務署《識河惜生態 · 香港河道》（26 條）＋ 自動解析全部 26 份官方物種清單 PDF**：純 Python `PurePdfReader` 嚴格擷取 `List of Floral Species` 植物表（排除鳥魚兩棲頁），精準配對 **793 種香港植物（4,915 條「河道 ↔ 香港植物誌」雙向連結）**。地圖點擊河道即可在彈窗內即時篩選並點擊該河道錄得的全部香港植物跳轉雙語詳情頁，另附官方完整物種名錄 PDF 連結；在草本／蕨類／喬木等物種詳情頁亦可直接查閱曾錄得該物種的生態河道與調查年份並一鍵飛往地圖定位。
   - **🌊 渠務署《樹木》（3,255 棵，3,051 棵配對 128 種香港植物）**與 **🏗️ 土木工程拓展署《設施內密集使用區樹木》（73 棵，72 棵配對 27 種）**：100% 離線打包，無網絡時亦可查閱河道／泵房周邊樹種（附樹高、胸徑與樹冠），並雙向整合進物種詳情頁 **`🌳 香港實地賞樹與野外分佈位置`** 專卡。
   - **🏝️ 漁護署《海岸公園及海岸保護區》（9 處）**：離線標註香港海岸公園與海岸保護區位置，搭配離線陸地生境地圖（紅樹林／海草床／天然岩岸）方便海岸植物考察。
3. **快取、設定與全流程驗證**（`app/js/store.js`、`app/js/views/mapView.js`、`app/js/views/detailView.js`、`app/js/app.js`、`app/sw.js`、`scripts/verify_data.py`）：
   - Service Worker 升版至 `hk-flora-v23`；`⚙ 設定` 補齊 33 圖層與 26 條生態河道統計；通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 5/5 端到端與 4 張截圖目視檢核（0 errors）。

---

## v3.14.1 (2026-12-21) — Phase 18：精簡分類篩選 × 全螢幕地圖（iOS PWA 兼容）× z21 超近距離縮放 × 密集樹木自動聚合與多樹清單
### 新增與優化
1. **第一頁「香港植物分類查詢」（`#/browse`）移除「🏛️ 經典三書」總按鈕**（`app/js/views/browseView.js`）：
   - 保持篩選列清爽簡潔，移除「🏛️ 經典三書」聚合按鈕，完整保留 **`📜 1861`**、**`📜 1912`**、**`🌿 1978`** 三個獨立篩選按鈕及植物卡片年份小標章。
2. **全螢幕地圖模式（`⛶` / `✕`），全面支援 iOS Safari PWA 與桌面版**（`app/js/mapWidget.js`、`app/js/views/mapView.js`、`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 於 **`🗺️ 郊野地圖（#/map）`** 與 **`📓 野外紀錄 → 香港植物地圖（#/notebook?tab=map）`** 右上角新增 **`⛶`** 全螢幕切換掣（採用 CSS `100dvh` 滿版覆蓋與安全區域適配，按 `Esc` 或 `✕` 即退出）。
   - 在 `郊野地圖` 全螢幕模式下，頂部自動浮現精簡控制列（**「🗂️ 圖層 (N/29)」**、**「🔍 搜尋」**、**「✕ 退出全螢幕」**），無需退出全畫面即可隨時開關圖層或搜尋地點與樹種。
3. **開放超近距離縮放至 `z21`（+3 級放大）與跨圖源防空白補底**（`app/js/mapWidget.js`）：
   - 地圖縮放上限由 `z18` 提升至 **`z21`**（相隔 2–3 米的公園與路旁樹木亦可清晰分開），搭配各圖源原生上限超採樣放大（Overzoom）、多層父圖磚補底，以及在香港地政圖維護或無圖磚時自動以 OpenStreetMap 底圖無縫補底，確保任何縮放層級皆不留白。
4. **密集樹木清晰化：自動像素聚合（Clustering）＋ 2D 防重疊標籤 ＋ 同點多樹選擇清單**（`app/js/mapWidget.js`、`app/js/views/mapView.js`）：
   - 中距離（`z ≤ 18`）自動將重疊樹點兩階段合併為清爽**數字氣泡（如 `78`、`47`）**，點擊即平滑放大展開或直接列出群組內全部樹木。
   - 近距離（`z19–z21`）改用精準 2D 邊界框防重疊演算法繪製樹名標籤（零文字疊字），且點擊 20px 內仍相鄰重疊的多棵樹時自動彈出**「📍 此處重疊共 N 棵樹／項目」可捲動清單卡**（逐棵列出中英名、部門、一鍵 `🎯 聚焦` 及 `詳情 →` 跳轉）。
   - Service Worker 升版至 `hk-flora-v22`，通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP 5/5 端到端與截圖目視檢核（0 errors）。

---

## v3.14.0 (2026-12-20) — Phase 17：全港 29 項香港政府開放空間數據集 × 獨立郊野賞樹地圖（`#/map`）× 離線全港生境地圖 × 43.9 萬棵官方樹庫實時定位
### 新增與優化
1. **整合 29 項香港政府開放空間數據集（`data.gov.hk` / CSDI：漁護署 AFCD · 康文署 LCSD · 發展局 DEVB · 路政署 HyD）**（`scripts/hk_outdoor_fetcher.py`、`scripts/build_data.py` → `app/data/vault_hk_outdoor.enc` ＋ `app/data/vault_hk_habitat.enc`）：
   - **24 個離線／快照郊野與古樹圖層（`vault_hk_outdoor.enc`，210.2 KB）**：包含 **168 條郊野公園遠足徑**、**213 塊漁護署樹木研習徑解說牌（213/213 = 100% 精準連結 88 種香港植物）**、**738 棵發展局古樹名木及石牆樹（734/738 配對 72 種香港植物）**、**1,078 支 UTM 救援標距柱**、167 間洗手間、37 個加水站、293 座涼亭、41 個露營場地、80 個觀景台、53 個郊野公園景點、374 塊告示板、33 條具重要生態價值河溪、16 條地質公園路線、24 條越野單車徑、19 個晨運園地、8 座地質公園遊客中心、7 個小食亭、25 個郊野公園、124 個康文署公園、110 條緩跑徑、33 條健步行徑、24 個單車徑／場、以及支援聯網即時同步的封閉路徑與封閉設施，並內嵌**路政署官方 802 種樹木 `SPEC_TYPE` 編碼對照表**。
   - **離線全港性陸地生境地圖（`vault_hk_habitat.enc`，880.5 KB）**：由 AFCD 陸地生境地圖 16 個核心生態子圖層編譯為 **5,614 個簡化多邊形**（完整涵蓋林地、高灌叢、灌叢、灌草坡、草坡、郊區植林、紅樹林、海草床、沼澤／蘆葦床、天然河溪、水塘、人工池塘、農地、市區綠化地帶、泥灘／軟岸及天然岩岸），僅於開關打開時按需解密，行山飛航模式照樣流暢檢視。
   - **4 個超大官方樹庫聯網按需查詢（合共 438,471 棵樹，`app/js/hkTreeApi.js`）**：純前端 CORS 直連漁護署郊野公園康樂場地樹木（7,168）、康文署大型公園樹木（29,874）、康文署其他場地樹木（99,420）與路政署路旁樹木（302,009），支援「按物種反查全港實地種植分佈」及「縮放至 z15+ 即時掃描可視範圍內所有官方樹木」。
2. **全新獨立分頁 `🗺️ 郊野地圖`（`#/map`）與升級向量地圖引擎**（`app/js/mapWidget.js`、`app/js/views/mapView.js`、`app/css/styles.css`）：
   - **Canvas 多圖層向量引擎**：擴充 `HKMapWidget` 支援生境多邊形、山徑折線、多形狀縮放級別點位（`minZoom` 過濾防擠擁）、可視範圍邊界裁剪（bbox culling）、折線／多邊形精準點擊偵測、`fitBounds` 及防抖動視口回呼，同時完整保留 `🎯` 實時 GPS 定位追蹤。
   - **極簡預設 ＋ 29 圖層獨立開關抽屜**：預設只顯示個人野外植物發現，**全部 29 個政府圖層預設關閉**；按「🗂️ 圖層控制」展開 6 大分類獨立勾選開關（自動記憶至 `localStorage`），附 4 組一鍵情境預設（`🌿 賞樹精選`、`🥾 行山補給`、`🗺️ 全開離線層`、`🧹 全部關閉`）與分組全選／全關。
   - **全圖層即時統一搜尋列**：繁簡英通搜所有山徑、標距柱（如 `M050`）、樹木解說牌（如 `白桂木`）、古樹名木、觀景台、洗手間或公園，點選即自動開啟所屬圖層、飛移定位並彈出詳情卡（樹木牌與古樹卡片一鍵跳回植物雙語詳情頁）；另設「🌳 聯網查全港 43.9 萬棵樹」即時按樹種繪製全港分佈點。
3. **物種詳情頁「🌳 香港實地賞樹位置」專卡 ＋ 野外紀錄地點自動建議**（`app/js/views/detailView.js`、`app/js/views/notebookView.js`）：
   - 解鎖後在物種詳情頁新增可摺疊 **`🌳 香港實地賞樹位置`** 卡片：離線即顯示該物種的**樹木研習徑解說牌**與**古樹名木位置**（一按跳轉 `#/map` 精準定位），並可一按聯網查詢 43.9 萬棵官方樹庫各部門統計、常見公園／道路及跳轉地圖檢視全部點位（如細葉榕即時查獲 13,329 棵官方實地樹木）。
   - 於野外紀錄落釘／GPS／相片 EXIF 定位時，自動以離線座標偵測最近郊野公園、標距柱或山徑（900m 內），提供一鍵填入地點建議；野外紀錄地圖頁新增「🗺️ 開啟全港 29 圖層郊野與樹木地圖 →」捷徑。
4. **進階模式完全隔離（Zero Public Leakage）與離線快取更新**（`app/index.html`、`app/js/router.js`、`app/js/app.js`、`app/sw.js`、`scripts/verify_data.py`）：
   - 29 個政府圖層、生境地圖、實地賞樹位置專卡與 `#/map` 導航全面受加密解鎖狀態保護（未解鎖模式自動隱藏分頁、重導向 `#/browse` 且公開 JSON 零洩漏）。
   - Service Worker 升版至 `hk-flora-v21`，將 `vault_hk_outdoor.enc`、`vault_hk_habitat.enc`、`hkTreeApi.js` 與 `mapView.js` 納入離線快取；通過 `verify_data.py`、`verify_app.py` 與 Headless Edge CDP 6/6 全自動與 6 張截圖目視檢核（0 errors）。

---

## v3.13.0 (2026-12-20) — Phase 16：Kubitzki 15 冊《維管植物科屬誌》中英一鍵切換 × 1861／1912／1978 分類篩選 × 野外地圖實時 GPS 追蹤 × 植物課堂按書分類
### 新增與優化
1. **《The Families and Genera of Vascular Plants》（Klaus Kubitzki 主編，Springer，Vols. 1–15，1990–2018）全套 15 冊解析與中英權威參考一鍵切換**（`scripts/kubitzki_parser.py` → `app/data/vault_kubitzki.enc`、`app/js/store.js`、`app/js/views/detailView.js`）：
   - 純 Python 多核心兩欄座標排版解析全部 15 冊文字層 PDF（共 **7,052 頁**，完整處理 WinAnsi／MacRoman／`/Differences`／`/ToUnicode` 編碼與連字還原，0 亂碼），篩選並精準配對本 App 現有香港及中國全國維管植物科屬（含 FOHK ↔ APG IV / PPG I 異名對應）：涵蓋 **361 個科（香港 250 / 263 科 ＋ 全國 111 科，附 243 科英文分屬檢索表 `Key to the Genera`）**及 **2,428 個屬（香港 979 屬 ＋ 全國 1,449 屬）**。
   - 封裝為第 11 個獨立按需懶載入加密庫 `app/data/vault_kubitzki.enc`（1,986 KB），直接整合進科／屬詳情頁的 **`📚 中國維管植物與世界科屬權威參考`** 卡片內作為 **`🌍 Kubitzki (Vol.X)`** 頁籤，與《中國維管植物科屬誌》《生命之樹》《科屬詞典》一鍵即時切換中英對照，並支援科級英文分屬檢索表展開與雙擊英文術語即查離線植物詞典。
2. **1861／1912／1978 三部經典香港英文植物誌於 `香港分類`（`#/browse`）快速篩選與年份標章**（`scripts/build_data.py`、`app/js/store.js`、`app/js/views/browseView.js`）：
   - 於 `vault_kfbg.enc` 附加超輕量 `hkClassicsIndex`（僅 +9.8 KB），解鎖後在 `香港分類` 的**科（Family）、屬（Genus）、種（Species）**三層全面新增快捷篩選按鈕：**`🏛️ 經典三書`**、**`📜 1861`**（Bentham）、**`📜 1912`**（Dunn & Tutcher）、**`🌿 1978`**（Edie Ferns），並在列表卡片上顯示精簡年份小標章（`1861` `1912` `1978`），支援網址參數 `?classic=1861|1912|1978|any`；未解鎖公開版維持 100% 零痕跡。
3. **野外紀錄地圖「🎯 實時 GPS 定位與跟隨追蹤」按鈕**（`app/js/mapWidget.js`、`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 在**主野外紀錄地圖（`#/notebook?tab=map`）**及**新增／編輯發現落釘小地圖**右上角新增 **`🎯`** 實時 GPS 定位按鈕（以 `navigator.geolocation.watchPosition` 驅動，行山離線無訊號亦可使用手機 GPS）：
     - 一按即飛移至現時位置（縮放至 z15），於地圖即時繪製**脈動藍點**與依真實緯度／縮放比例計算的**半透明 GPS 精度圓圈**，並於左下角顯示實時精度與座標狀態膠囊（`🔵 實時跟隨 · ±Xm`）。
     - 手動拖曳地圖自動平滑轉為自由瀏覽（藍點繼續實時更新，可按「置中」或再按 `🎯` 回到跟隨），已跟隨下再按或按「停止」即關閉定位並釋放 GPS 資源（離開頁面時自動 `clearWatch` 絕不耗電）。
4. **「植物課堂（`#/botany`）」課程章節按書分類呈現**（`scripts/build_data.py`、`app/js/store.js`、`app/js/views/botanyView.js`）：
   - 將原本平鋪的 102 節課程章節按 4 本原著清晰分組（`📗 Botany for Gardeners` 90 節、`🌿 Ferns of Hong Kong · 蕨類生物學導論` 8 節、`📜 Flora Hongkongensis · 1861 序言與香港採集史` 2 節、`🪵 香港樹木彙編 · 樹皮辨識專題與術語` 2 節），每本書顯示獨立書目區塊、作者年份與個別閱讀進度條，頂部新增「按書篩選」膠囊列，搜尋結果與閱讀頁頂部麵包屑同步標示所屬書目。
5. **快取、設定與全流程驗證**（`app/sw.js`、`app/js/app.js`、`scripts/verify_data.py`、`scripts/verify_app.py`）：
   - Service Worker 升版至 `hk-flora-v20`，將 `data/vault_kubitzki.enc` 納入離線資料包；`⚙ 設定` 補齊 Kubitzki 15 冊覆蓋統計；通過 `verify_data.py`、`verify_app.py` 及 Headless Edge CDP（含模擬大帽山 GPS 定位與 5 張截圖目視檢核），0 errors、公開版零洩漏。

---

## v3.12.0 (2026-12-20) — Phase 15：四部香港經典植物專著（1861 · 1912 · 1978 · 市政局《香港樹木彙編》）× 全站樹皮辨識系統
### 新增與優化
1. **市政局《香港樹木彙編》（杜羅華 S. L. Thrower 著）全書 OCR 與全站「🪵 樹皮（Bark）」辨識系統**（`scripts/hk_tree_omnibus_ocr_parser.py` → 併入 `app/data/vault_hktrees.enc` ＋ `vault_botany.enc`）：
   - 以左右半頁自動切割 ＋ 4 執行緒本機 Windows WinRT（`zh-Hant-HK` ＋ `en-US`）完成全書 191 個高清跨頁辨識並永久快取（`.gitignore` 忽略），解析出 **309 種香港喬木（282 種配對既有香港植物 ＋ 25 種補建香港栽培喬木）**，其中 **148 種**成功抽出原著顯式 **樹皮專述（`bark`）**。
   - **三處整合樹皮與樹木專著內容**（`app/js/store.js`、`app/js/compareModal.js`、`app/js/views/detailView.js`）：
     - 物種 **`🌿 野外一眼速認特徵表（Field Quick-ID）`** 與 **`⚖️ 植物種並排詳細對比`** 同步新增 **`🪵 樹皮 Bark`** 專屬列，解鎖後即時顯示並對比各樹種樹皮顏色、光滑／縱裂／剝落、皮孔與氣味特徵（結合市政局《香港樹木彙編》與原誌樹皮記載，絕不杜撰）。
     - 物種詳情頁新增獨立可摺疊 **`🪵 香港樹木彙編（市政局經典版）`** 專卡，專卡頂部以醒目 **`🪵 樹皮與樹幹特徵（Bark & Trunk）`** 高亮框置頂呈現樹皮描述，下方完整列出習性、葉、花期、果實、香港分佈與原書頁碼。
     - 將原書開篇 **樹皮辨識原理導論** 與 **中文樹木與樹皮形態術語詞表**（如「眼印」、「環狀隆紋」等）收錄為 `🌱 植物課堂` 新增專題單元。
2. **三部香港經典英文植物誌（1861 × 1912 × 1978）合一三書頁籤專卡**（`scripts/hk_bentham1861_parser.py`、`scripts/hk_kwangtung1912_parser.py`、`scripts/hk_edie_ferns_parser.py` → `app/data/vault_hk_classics.enc`）：
   - **《Flora Hongkongensis》（George Bentham, 1861）**：純 Python 內嵌文字層解析與歷史異名／模糊配對，涵蓋 **102 科、439 屬、738 種香港植物**（保留 1861 維多利亞英文形態描述、早年採集者與香港島老地名），並將 **1841–1861 香港植物採集史 Preface（2 節）**併入 `🌱 植物課堂`。
   - **《Flora of Kwangtung and Hongkong》（S. T. Dunn & W. J. Tutcher, 1912）**：配對 **129 科、350 屬、1,390 種現有香港植物**（其中 **1,191 種**含 1912 年香港歷史地名分佈與花色花期標章 `🌸 Fl.`，附科屬英文檢索表），嚴守不新增純廣東省非香港物種原則。
   - **《Ferns of Hong Kong》（H. H. Edie, 1978，香港大學出版社）**：無損解碼 UTF-16BE 文字層，配對 **39 科、50 屬、133 種香港蕨類**（保留 `Rhizome / Stipes / Lamina / Sori / Distribution / 野外辨識評註` 與分屬／分種檢索表）；開篇 **8 節蕨類生物學導論**併入 `🌱 植物課堂`，書尾 **118 條蕨類術語詞表（Glossary）**併入 `📖 英文詞典`（`Edie Ferns 1978` 來源徽章與篩選）。
   - 三書封裝於第 10 個按需懶載入加密庫 `app/data/vault_hk_classics.enc`（579.1 KB），詳情頁整合為單張可摺疊 **`🏛️ 香港經典英文植物誌（1861 · 1912 · 1978）`** 三書頁籤專卡（蕨類預設優先 `Edie 1978`、開花植物優先 `Bentham 1861 / Dunn & Tutcher 1912`，支援雙擊英文查離線詞典）。
3. **快取、設定與安全驗證**（`app/sw.js`、`app/js/app.js`、`app/js/views/notebookView.js`、`scripts/verify_data.py`）：
   - Service Worker 升版至 `hk-flora-v19`，將 `data/vault_hk_classics.enc` 納入離線資料包；`⚙ 設定` 補齊四部專著與樹皮覆蓋數據；公開版維持零洩漏（263 科／1,433 屬／3,348 種不變）。

---

## v3.11.0 (2026-12-20) — Phase 14：《The Hong Kong Naturalist》（1930–1941，36 期 443 篇全文典藏）× 香港植物雙向連結
### 新增與優化
1. **《The Hong Kong Naturalist》（1930–1941，Vols. 1–10 ＋ Supplements 1, 2, 3, 6）全套 36 期 443 篇無損解析與雙向植物索引**（`scripts/hk_naturalist_parser.py` → `app/data/vault_hknat.enc`）：
   - 唯讀掃描 `Reference/The Hong Kong Naturalist/` 全部 **36 個期號、443 篇 PDF（3,240 頁、1,176,491 字）**：其中 **441 篇**直接自原內嵌文字層重建段落排版，其餘 **2 篇**純掃描 PDF（共 11 頁）自動以本機 Windows WinRT `en-US` OCR 補齊並永久快取（`.gitignore` 忽略），達成 **0 空白篇、0 亂碼**。
   - 自動歸納 6 大自然史主題（`🌿 植物 Botany` 96 篇、`🐦 鳥類 Birds` 119 篇、`🐟 魚類與海洋` 60 篇、`🦋 昆蟲` 30 篇、`🐍 爬行與哺乳` 13 篇、`🪨 綜合／地質／氣候` 125 篇），並以高精度詞界比對建立雙向香港植物索引，成功連結 **103 個香港科、325 個香港屬、265 個香港物種（共 1,303 條附上下文引文之歷史文獻關聯）**。
   - 封裝為第 9 個獨立 AES-256-CTR ＋ HMAC-SHA256 加密庫 `app/data/vault_hknat.enc`（2.43 MB，按需懶載入、與既有主密鑰共用，公開版零洩漏）。
2. **「植物課堂」新增第 3 子分頁 `📜 HK Naturalist (443)` 與文章閱讀器**（`app/js/views/botanyView.js`、`app/js/store.js`）：
   - 保持桌面頂部導覽列簡潔，於既有 `🌱 植物課堂` 內新增 **`📜 HK Naturalist (443)`** 子分頁（`#/botany?tab=hknat`），支援 **36 期時序目錄瀏覽**、**6 大主題篩選**、**卷期篩選**、**「🌿 只看連結香港植物」篩選**及 **443 篇全文關鍵字即時檢索**。
   - 文章閱讀器（`#/botany?tab=hknat&art=<id>`）頂部列出 **`🌿 本文提及之香港植物（科／屬／種）`** 可點擊標籤，並於英文內文將提及之香港植物拉丁學名自動加上可點擊虛線連結直達本 App 詳情頁；同時完整支援雙擊／「📖 點詞查字典」即時查閱離線植物詞典與同期刊上下篇切換。
3. **科／屬／種詳情頁雙向歷史文獻回連專卡**（`app/js/views/detailView.js`、`app/css/styles.css`）：
   - 解鎖後於已配對的香港植物科、屬、種詳情頁懶載入可摺疊 **`📜 香港自然學家（The Hong Kong Naturalist, 1930–1941）歷史文獻`** 專卡，顯示各相關文獻之卷期年份、主題標章、內文提及該植物的原始上下文摘錄，並可一鍵跳轉至全文閱讀器。
4. **快取、設定與安全驗證**（`app/sw.js`、`app/js/app.js`、`app/js/views/notebookView.js`、`scripts/verify_data.py`、`scripts/verify_app.py`）：
   - Service Worker 升版至 `hk-flora-v18`，將 `data/vault_hknat.enc` 納入離線資料包；`⚙ 設定` 補齊《The Hong Kong Naturalist》統計數據；公開版維持零洩漏。

---

## v3.10.0 (2026-12-20) — Phase 13：《香港有毒植物圖鑑》（117 篇）× 《香港中草藥》第 1–8 冊全套（793 篇）
### 新增與優化
1. **《Atlas of Poisonous Plants in Hong Kong》（醫管局毒理學參考化驗室，2018）雙語無損解析與整合**（`scripts/hk_poison_plants_parser.py` → 併入 `app/data/vault_hktrees.enc`）：
   - 唯讀解析 `Reference/Atlas of Poisonous Plants in Hong Kong.pdf`（1,074 頁雙語向量 PDF），完整無損收錄全書 **117 篇**專論（**115 種香港有毒植物** ＋ **2 種附錄本地毒菇**：*Amanita farinosa* 小托柄鵝膏菌、*Chlorophyllum molybdites* 綠褶菇；含 21 宗本地醫管局化驗室中毒個案、99 篇化驗分析、100 篇藥用說明，0 亂碼）。
   - **詳情頁雙語專卡與快捷篩選**：
     - 解鎖後於對應物種詳情頁顯示可摺疊 **`☠️ 香港有毒植物（醫管局毒理圖鑑）`** 專卡，提供 `繁體中文` ｜ `English` ｜ `中英對照` 即時切換，預設完整展開全部欄位（學名／別名、有毒部位、主要毒素、中毒機理、臨床表徵、治療原則、醫管局真實案例、藥用與防範、**化驗分析**及醫管局原書免責聲明）。
     - 同步為 11 種未載於原香港名錄的物種（含 2 種本地毒菇）建立完整物種詳情頁；列表與同屬區顯示 `☠️ 有毒` ／ `🍄 本地毒菇` 醒目標章，`香港分類` 新增 **`☠️ 有毒植物 (117)`** 一鍵篩選。
2. **《香港中草藥》第 1–8 冊全套本機 OCR 與雙語專卡整合**（`scripts/hk_herbs_ocr_parser.py` → 併入 `app/data/vault_hktrees.enc`）：
   - 以 4 執行緒本機 Windows WinRT OCR 完成商務印書館《香港中草藥》第 1–8 冊全套掃描頁辨識並永久快取（`.gitignore` 忽略，日後重建僅需 ~0.4 秒），結構化收錄 **793 篇香港中草藥條目（涵蓋 790 個獨特物種：740 種成功配對既有香港植物 ＋ 50 種新補物種）**，保留雙語對照、別名、生長環境、採集加工、性味功能、主治用法、**附方方例（617 篇）**與右頁形態辨識簡介（790 篇）。
   - 解鎖後於對應物種詳情頁顯示可摺疊 **`🌿 香港中草藥（第 1–8 冊）`** 專卡（支援 `繁體中文` ｜ `English` ｜ `中英對照` 即時切換與參考免責聲明）；列表與同屬區顯示 `🌿 中草藥` 標章，`香港分類` 新增 **`🌿 香港中草藥`** 一鍵篩選。
3. **快取、設定與安全驗證**（`app/sw.js`、`app/js/store.js`、`app/js/views/browseView.js`、`app/js/views/detailView.js`、`app/js/views/traitKeyView.js`、`app/js/views/notebookView.js`、`scripts/verify_data.py`）：
   - 兩套香港專著全數併入既有加密庫 `app/data/vault_hktrees.enc`（1,042.1 KB），未新增額外 `.enc` 檔；公開版 JSON 維持零洩漏（263 科／1,433 屬／3,348 種不變）。
   - Service Worker 升版至 `hk-flora-v17`；`⚙ 設定` 統計清單同步補齊有毒植物與香港中草藥數量。

---

## v3.9.0 (2026-12-17) — Phase 12：聖經植物詞典 × 《Botany for Gardeners》植物課堂 × 《香港有趣植物》第 1–2 冊生態故事
### 新增與優化
1. **《A Dictionary of Bible Plants》聖經植物詞典完整整合**（`scripts/bible_plants_parser.py` → 併入 `app/data/vault_latin_dict.enc`）：
   - 唯讀解析 `Reference/A Dictionary of Bible Plants.pdf`（Lytton John Musselman, Cambridge Univ. Press, 2012），修復 Palatino 字型 `/Encoding /Differences` 連字（`fi`/`fl`）並無損抽出全書 **87 種聖經植物**（`Acacia` 至 `Wormwood`，舊約 OT=78、新約 NT=38，0 亂碼、0 缺字），保留希伯來／希臘語原詞考據、聖經經文引用與完整英文專文。
   - **雙入口設計與中英文通搜**：
     - 解鎖後於對應科、屬、種詳情頁新增可摺疊 **`✝️ 聖經植物典故（A Dictionary of Bible Plants）`** 卡片（支援雙擊英文單字即時查植物詞典、點擊經卷標籤篩選）。
     - `術語詞典` 新增第 5 分頁 **`✝️ 聖經植物 (87)`**（提供 `全部`／`🌿 本 App 已有對應植物 (75)`／`📜 舊約 OT`／`✝️ 新約 NT` 篩選與 A–Z 索引），頂部 `📖` 快查彈窗同步升級為 4 模式；記憶體中自動關聯香港／全國植物中文名，輸入中文（如「無花果」「石榴」「沉香」）、英文名、拉丁學名或經卷名（如 `Song of Solomon`）均可命中。
2. **《Botany for Gardeners》獨立「植物課堂」分頁（`#/botany`）**（`scripts/botany_course_parser.py` → `app/data/vault_botany.enc`）：
   - 唯讀解析 `Reference/Botany for Gardeners.pdf`（Brian Capon, Revised Edition, Timber Press, 2005），完整抽出全書 **6 大單元（Preface & Introduction ＋ Part I–V）、12 章、90 節（49,244 字）** 以及書尾 **384 條 Book Glossary 詞表**（由 `abscisic acid` 至 `zygote`，0 印前雜訊、0 亂碼），封裝為第 8 個輕量 AES-256 加密庫 `app/data/vault_botany.enc`（122.5 KB，按需懶載入）。
   - 解鎖後於桌面頂部導覽列新增 **`植物課堂`** 分頁（手機版於「學習」子頁切換列提供 `📖 術語詞典` ｜ `🌱 植物課堂` ｜ `🃏 閃卡測驗`；未解鎖時完全隱藏且直接輸入 `#/botany` 自動導向首頁）。
   - 堅持**原汁原味英文原文閱讀**（不擅加杜撰中文大綱），支援 **`✅ 已讀進度`**（持久化於 `localStorage` 並納入 JSON 備份匯出／匯入）、**`🎲 隨手學一節（未讀優先）`**、全書英文關鍵字搜尋、閱讀頁雙擊／「📖 點詞查字典」即時查離線植物詞典，以及原書 384 條 Glossary 檢索。
3. **《香港有趣植物》第 1–2 冊全書本機 OCR 與物種詳情生態故事卡片**（`scripts/hk_fun_plants_ocr_parser.py` → 併入 `app/data/vault_hktrees.enc`）：
   - 以 4 執行緒本機 Windows WinRT（`zh-Hant-HK` ＋ `en-US`）完成兩冊全部 **358 頁**掃描頁辨識並永久快取（`.gitignore` 忽略），結構化比對並收錄 **155 種香港植物 ＋ 13 個香港屬（共 177 篇生態與趣味故事）**，併入既有香港專著加密庫 `vault_hktrees.enc`。
   - 依用戶確認**專注放於對應物種／屬／科詳情頁**（不另佔植物課堂分頁），解鎖後顯示可摺疊 **`✨ 香港有趣植物（生態與趣味故事）`** 卡片（標註冊數、頁碼、單元名與完整出處）。
4. **快取與設定更新**（`app/sw.js`、`app/js/app.js`、`app/js/router.js`、`app/js/views/notebookView.js`）：
   - Service Worker 升版至 `hk-flora-v16`，將 `js/views/botanyView.js` 與 `data/vault_botany.enc` 納入離線快取；`⚙ 設定` 統計清單補齊三本新書數據；公開版維持零洩漏。

---

## v3.8.0 (2026-12-16) — Phase 11：《Mabberley's Plant-Book (4th ed.)》世界維管植物科屬大詞典與命名人縮寫庫
### 新增與優化
1. **《Mabberley's Plant-Book (4th ed.)》純 Python 向量 PDF 無損解析器**（`scripts/mabberley_parser.py` → `app/data/vault_mabberley.enc`）：
   - 唯讀解析 `Reference/Mabberleys Plant-Book.pdf`（David J. Mabberley, 第 4 版, Cambridge Univ. Press, 2017，1,124 頁純文字向量 PDF，**0 OCR、0 亂碼、解析僅需 ~6 秒**）：
     - **主體 A–Z 世界植物科屬詞典**：完整收錄 **25,746 條**（**876 個拉丁科**、**15,648 個拉丁屬**、**4,963 條拉丁異名 `=` 對照**、**4,259 條英文／各國俗名對照**），保留原書頁碼、所屬科與異名跳轉目標。
     - **書尾植物命名人縮寫表（Authors' Names）**：完整解析 **4,097 位**植物學家標準命名人縮寫與生卒年（如 `L.`、`L.f.`、`Merr.`、`Benth.`、`Hook.f.`、`Hance`、`Aiton`、`Hassk.`、`Zucc.`，含括號變體展開）。
     - **書尾通用植物／地理縮寫表（General Abbreviations）**：完整解析 **607 條**英文縮寫（如 `cosmop.`、`dioec.`、`fls`、`fr.`、`lvs`、`stip.`、`trop.`、`vasc.`）。
   - 全數封裝為第 7 個獨立 AES-256-CTR ＋ HMAC-SHA256 加密庫 `app/data/vault_mabberley.enc`（2.02 MB，按需懶載入、與既有主密鑰共用，已解鎖手機更新後自動無縫解鎖；未解鎖公開版維持 0 洩漏）。
2. **科／屬詳情頁 Mabberley 權威卡片 ＋ 全站學名命名人縮寫自動解讀**（`app/js/store.js`、`app/js/views/detailView.js`、`app/css/styles.css`）：
   - 解鎖後於科、屬詳情頁新增可摺疊 **`📘 Mabberley's Plant-Book（4th ed. 權威科屬詞典）`** 卡片（支援經典科名如 `Leguminosae`/`Compositae` 及 APG IV 跨科對應、點擊異名／所屬科即時查詞、雙擊英文詞查字典，並自動偵測該條目內的縮寫提供 **`🔤 本條目常用英文縮寫速查`**）。
   - 於每個科、屬、種詳情頁的 **`🏛️ 拉丁學名詞源、命名人與花語典故`** 卡片內自動解析學名尾部所有命名人縮寫（支援單一命名人如 `Merr.`、`L. f.` 及括號基名組合作者如 `(Aiton) Hassk.`），嚴格有據可查，絕不杜撰。
3. **術語詞典 4 分頁 ＋ 頂部 `📖` 三模式即時查字典**（`app/js/views/glossaryView.js`、`app/js/dictModal.js`、`app/js/app.js`、`app/js/views/notebookView.js`、`app/sw.js`）：
   - `術語詞典` 新增第 4 分頁 **`📘 Mabberley (25,746)`**（7 類篩選：`全部`／`拉丁科`／`拉丁屬`／`＝ 異名對照`／`俗名`／`👤 命名人縮寫`／`🔤 書中縮寫` ＋ A–Z 索引 ＋ 一鍵直達本 App 科屬詳情頁）；頂部 `📖` 彈窗同步升級為 `英文詞典`｜`拉丁詞源`｜`Mabberley` 三模式。
   - Service Worker 升版至 `hk-flora-v15`，將 `data/vault_mabberley.enc` 納入行山離線包；`⚙ 設定` 新增 Mabberley 統計數據。

---

## v3.7.0 (2026-12-16) — Phase 10：中國維管植物三部權威科屬專著（生命之樹 × 科屬詞典 × 科屬誌 ＋ 分屬檢索表）與全國科屬擴充
### 新增與優化
1. **三部中國維管植物權威 PDF 全書本機 OCR 與結構化解析**（`scripts/cn_flora_ocr_parser.py` → `app/data/vault_cn_flora.enc`）：
   - 以 4 執行緒平行調用 Windows WinRT（`zh-Hant-HK` ＋ `en-US`）完整辨識 3 部掃描 PDF 全部 **4,219 頁**並本機永久快取（`.gitignore` 忽略，日後重建僅需 ~4 秒）：
     - 《中國維管植物生命之樹》（1,041 頁）：解析出 **339 科 ／ 2,601 屬**（附系統發育評述與形態摘要）。
     - 《中國維管植物科屬詞典》（703 頁）：解析出 **260 科 ／ 1,860 屬**（A–Z 雙欄懸掛縮排條目）。
     - 《中國維管植物科屬誌》（2,475 頁）：解析出 **270+ 科 ／ 3,135 屬**，並獨立抽出 **185 個科之全國分屬檢索表**（保留縮排階層與拉丁屬名）。
   - 依用戶確認跳過《中華大典·生物學典·植物分典》（古籍豎排文獻彙編，無現代拉丁學名分類系統）。
2. **全港 98.9% 覆蓋 ＋ 全國維管植物科屬加密庫**（`scripts/build_data.py`、`app/data/vault_cn_flora.enc`）：
   - 合併 3 書並支援 **APG IV / PPG I 跨科別名聯動**（如香港舊科名 `Aceraceae 槭樹科` 自動對照現代 `Sapindaceae 無患子科`，並標註 `APG IV 對應`），成功覆蓋 **260 / 263 個香港科（98.9%，涵蓋全部中國原生／歸化科）與 1,238 個香港屬**。
   - 同步增補 **140 個非香港全國維管植物科**（如五福花科 `Adoxaceae`、薰倒牛科 `Biebersteiniaceae` 等）與 **2,065 個非香港全國屬**（標記 `hk: 0, src: 'cn'`）：預設「只看香港植物」維持純香港介面，關閉後即可跨覽全中國維管植物科屬。
   - 全數以現有 AES-256-CTR ＋ HMAC-SHA256 主密鑰封裝至第 6 個加密庫 `app/data/vault_cn_flora.enc`（3.09 MB）；**已解鎖手機更新後自動無縫解鎖**，未解鎖公開版維持 0 條洩漏。
3. **科／屬詳情頁三書切換卡片、全國分屬檢索表與即時繁簡切換**（`app/js/store.js`、`app/js/views/detailView.js`、`app/js/views/browseView.js`、`app/js/app.js`、`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 解鎖後於科、屬詳情頁新增可摺疊 **`📚 中國維管植物科屬權威參考`** 卡片，內建三書頁籤（`📕 科屬誌詳述` ｜ `🌲 生命之樹` ｜ `📖 科屬詞典`）原地切換不跳頁，顯示精確原書頁碼並完全連動頂部 **`繁 / 简`** 即時轉換。
   - 科詳情頁遇《科屬誌》附分屬檢索表時，於原有香港互動檢索表下方獨立顯示可摺疊 **`🔑 中國分屬檢索表（參考閱讀）`**，原有香港檢索表 100% 維持獨立。
   - Service Worker 升版至 `hk-flora-v14`，將 `data/vault_cn_flora.enc` 納入行山離線包快取；`⚙ 設定` 統計新增中國維管植物三書覆蓋數據。

---

## v3.6.0 (2026-12-16) — Phase 9：香港蕨類名錄校準 × 台灣蕨類名稱 × 《香港觀賞樹木彙編》× 「🎓 認得」標記與返回原位
### 新增與優化
1. **香港蕨類名錄校準與台灣名稱整合**（`scripts/kfbg_fern_parser.py`、`scripts/fern_excel_enricher.py`、`scripts/build_data.py`）：
   - 以 `香港蕨類名錄20260127 ver.KFBG2003.xlsx`（242 種）為準，徹底清除舊版 KFBG 解析器誤抽之 **13 條 OCR 雜訊／註腳假種**，修復長連字號解析補回 `24-1-1 團羽鐵線蕨 (Adiantum capillus-junonis)`，補入 `46-1-2 人厭槐葉蘋 (Salvinia molesta)`、`10-2-4 闊片裏白`、`12-7-1 僅見標本`，同時保留 7 種 FOHK 標本室額外合法種並為名錄物種標註 `KFBG 2003 名錄 #編號`。
   - 以拉丁學名（含異名）對照 `2019全圖鑑索引_蕨類.xlsx`（786 種），成功配對 **136 種香港蕨類台灣名稱**（全數納入 `vault_kfbg.enc` 加密庫），解鎖後支援直接搜尋台灣名（如搜「長柄千層塔」即命中「蛇足石杉」）並於列表及詳情頁標示港台異名；同步於本機輸出已填好台灣名稱欄之新 Excel 檔 `Reference/香港蕨類名錄20260127_ver.KFBG2003_已補台灣名.xlsx`。
2. **《香港觀賞樹木彙編》第 1–3 冊本機離線 OCR 與結構化加密庫**（`scripts/hk_trees_ocr_parser.py` → `app/data/vault_hktrees.enc`）：
   - 自動區分高清頁與試閱模糊頁（跳過第 1 冊 325 頁及第 2 冊 458 頁模糊試閱頁，**絕不臆測內容**），以本機 Windows `zh-Hant-HK` ＋ `en-US` 雙引擎完整辨識全部 **734 頁高清內頁**（第 3 冊全書 553 頁 ＋ 第 1、2 冊 181 頁清晰頁）。
   - 結構化整理並加密輸出 **16 個科簡介、2 個屬簡介、263 個觀賞樹種詳情**（含 160 種匹配現有香港植物＋103 種新增香港栽培觀賞樹種），解鎖後於對應科、屬、種詳情頁顯示可摺疊 **`🌳 香港觀賞樹木彙編`** 卡片（附習性、分佈、原生與否、香港實拍地點、形態細節與冊頁出處）。
3. **新增「🎓 認得」植物標記與全方位進度統計**（`app/js/store.js`、`app/js/views/detailView.js`、`app/js/views/browseView.js`、`app/js/views/traitKeyView.js`、`app/js/views/notebookView.js`、`app/css/styles.css`）：
   - 於每個物種詳情頁操作列新增 **`○ 認得`／`🎓 已認得`** 按鈕（持久化於 `localStorage` 並納入 JSON 備份匯出／匯入）。
   - 點選後於**品種列表**、**特徵篩選結果**及**屬詳情頁下方「本屬收錄之物種」**均同步顯示 `🎓` 圖示與徽章（屬下物種卡片亦一併補齊 `★` 收藏與 `✓` 已見圖示）；`香港分類` 新增 `🎓 已認得` 快速篩選。
   - `野外紀錄 → 📊 進度統計` 全面納入 **`🎓 已認得`** 進度（頂部新增 `🎓 已認得物種` 進度卡含百分比與涵蓋科／屬數、類群與保育級別表新增「已認得」欄、各科進度表新增「已認得」欄並納入綜合覆蓋），「標籤／收藏／已見／🎓 認得」頁籤亦新增已認得植物清單。
4. **詳情頁新增「← 返回上頁」按鈕與精準滾動位置還原**（`app/js/router.js`、`app/js/app.js`、`app/js/views/detailView.js`）：
   - 科、屬、種詳情頁頂部新增 **`← 返回上頁`** 按鈕（自動標示來源頁如「返回分類列表」、「返回特徵篩選」、「返回所屬屬頁」），點擊返回或使用手機返回手勢時，自動維持原本的篩選條件與載入數量，並**精準恢復離開前的列表滾動位置**。
   - Service Worker 升版至 `hk-flora-v13`，納入 `data/vault_hktrees.enc` 離線快取；公開版維持零參考書洩漏。

---

## v3.5.0 (2026-12-15) — Phase 8：參考書內容 AES-256 加密屏蔽、筆記暗語解鎖與安全公開發佈
### 新增與架構升級
1. **公開資料與參考書加密庫徹底分離（真正加密防窺）**（`scripts/vault_crypto.py`、`scripts/build_data.py`）：
   - 公開 `app/data/*.json` 僅保留原版 FOHK × FOSZ 香港植物誌資料（263 科、1,433 屬、3,348 種、233 種香港蕨類、151 項基本器官特徵），徹底移除所有明文 KFBG 2003 蕨類資料、`fern_*` 專屬特徵、`botanical_dict.json` 及 `latin_dict.json`。
   - 所有參考書衍生資料於建置期以 **`PBKDF2-HMAC-SHA256`（60,000 iterations）＋ `AES-256-CTR` ＋ `HMAC-SHA256`（Encrypt-then-MAC）＋ `gzip`** 加密為 4 個二進位 `.enc` 檔案（`vault_check.enc`、`vault_kfbg.enc`、`vault_en_dict.enc`、`vault_latin_dict.enc`）；本機密鑰僅存於 `.gitignore` 忽略之 `Reference/.vault_key.txt`，程式碼與儲存庫零明文、零暗語、零雜湊。
2. **零相依瀏覽器解密引擎（同時支援 HTTPS 與內網 HTTP）**（`app/js/vault.js`、`app/js/store.js`）：
   - 於 HTTPS / `localhost` 優先使用原生 Web Crypto API，並內建完整純 JS `PBKDF2-HMAC-SHA256` ＋ `AES-256-CTR` 後備引擎，確保於 Synology NAS 區域網 HTTP 亦能正常解鎖與離線解密。
3. **未解鎖預設完全屏蔽 ＋ 野外筆記暗語觸發解鎖 ＋ 一鍵重新隱藏**（`app/index.html`、`app/css/styles.css`、`app/js/app.js`、`app/js/views/notebookView.js`、`app/js/views/detailView.js`、`app/js/views/traitKeyView.js`、`app/js/views/keyView.js`、`app/js/views/glossaryView.js`、`app/js/views/studyView.js`）：
   - 未解鎖時完全隱藏 **`術語詞典`** 分頁、頂部 **`📖`** 按鈕、詳情頁 **`📖 點詞查字典`／雙擊查字**、**`🏛️ 拉丁學名詞源與花語典故`** 卡片、`特徵篩選` 之 **`🌿 蕨類專屬`** 分頁及所有 KFBG 2003 蕨類覆蓋資料；直接訪問 `#/glossary` 自動導回 `#/browse`。
   - 於 `野外紀錄 → 野外筆記 → ＋ 新增筆記`（標題或內容、繁簡體皆支援）輸入個人專屬句子並儲存，系統於本機驗證並解鎖全部進階功能，**該句子絕不會寫入公開筆記清單**，亦不在 `localStorage` 留下明文密語。
   - 解鎖後狀態會保留於本機裝置；隨時可在 **`⚙ 設定`** 點擊 **「🔒 重新隱藏進階功能」** 立即恢復屏蔽狀態（100% 保留個人野外筆記、標籤與實拍相片）。
   - Service Worker 升版至 `hk-flora-v12`，將 `js/vault.js` 與 4 個 `vault_*.enc` 納入離線快取。

---

## v3.4.2 (2026-12-14) — Cloudflare Pages ＋ Zero Trust Access 私人門禁相容性加固
### 新增與優化
- **Service Worker 同源與內容類型嚴格檢核**（`app/sw.js`，升版至 `hk-flora-v11`）：新增 `isAuthenticAppResponse()`，阻擋任何非本站網域跳轉（如 `*.cloudflareaccess.com`）或 `.js`/`.css`/`.json` 回傳 `text/html` 門禁頁寫入快取，並支援 `?_reauth=` 故意繞過快取以便重新驗證登入。
- **手動檢查更新支援私人門禁過期辨識**（`app/js/store.js`、`app/js/app.js`、`app/js/views/notebookView.js`）：當 30 日 Cloudflare Access 登入期過期時，於手動檢查更新明確顯示 **「🔐 前往驗證登入」** 按鈕，絕不誤清現有離線快取與個人紀錄。
- **新增 Cloudflare Pages 原生標頭設定**（`app/_headers`）：於 HTTP 層加入 `X-Robots-Tag: noindex, nofollow, noarchive`，並設定 `/sw.js` 與 `/data/meta.json` `Cache-Control: no-cache`。

---

## v3.4.1 (2026-12-14) — 離線 404 容錯修復、改為純手動檢查更新與防搜尋引擎收錄
### 修復與優化
- **修復伺服器回傳 HTTP 404/5xx 時覆蓋離線快取的問題**（`app/sw.js`，升版至 `hk-flora-v10`）：凡同源請求（含首頁導覽、JS、CSS 與資料檔）遇伺服器回傳非 200（例如 GitHub Pages 暫時停用回 404），自動回退讀取本機離線快取，不再顯示 404 頁面。
- **取消開機／切前景自動檢查版本，改為純手動更新**（`app/js/app.js`、`app/js/store.js`）：移除開機與切前景自動探測 `meta.json` 及頂部自動橫幅，僅保留 `⚙ 設定` 與 `📦 備份與離線包` 內的手動 **「🔄 檢查並安全更新版本」** 按鈕；已安裝 SW 後不再於每次啟動主動背景重覆註冊 `sw.js`，並於 `performSafeAppUpdate()` 加入連線前檢（遠端 404 或離線時絕不清空現有離線快取）。
- **新增防搜尋引擎收錄設定**（`app/robots.txt`、`app/index.html`）：加入 `Disallow: /` 及 `<meta name="robots" content="noindex, nofollow, noarchive" />`。

---

## v3.4.0 (2026-12-13) — Phase 7：離線拉丁學名詞源與花語典故字典（19,842 詞 ＋ 954 花語）× 蕨類專屬特徵獨立分頁
### 新增功能
1. **四本權威拉丁詞源與花語 PDF 純標準庫解析器**（`scripts/latin_etymology_parser.py` → `app/data/latin_dict.json`）：
   - 唯讀解析 `Reference/` 內 4 本權威 PDF（支援 MacRoman、1-byte/2-byte `/ToUnicode` CMap、PDF 1.5 `/ObjStm` 與 Form XObjects 無損解碼，0 亂碼）：
     - *The Names of Plants*（David Gledhill, Cambridge Univ. Press）：**18,848** 個拉丁詞條
     - *Plant Names Simplified*（A. T. Johnson & H. A. Smith）：**4,050** 個發音與詞源條目
     - *A Portable Latin for Gardeners*（Lorraine Harrison）：**1,381** 個園藝拉丁詞條與音標
     - *The Complete Language of Flowers*（S. Theresa Dietz）：**954** 條花語象徵與民俗典故
   - 去重合併為 **19,842 個獨立拉丁學名詞條 ＋ 954 條花語典故**（約 3.19 MB，延遲載入並納入離線快取）。
2. **「術語詞典」升級 3 分頁 ＋ 全域 `📖` 雙字典切換**（`app/js/views/glossaryView.js`、`app/js/dictModal.js`）：
   - `術語詞典 (#/glossary)` 新增第 3 分頁 **`🏛️ 拉丁詞源 (19,842)`**，提供即時搜尋、4 書來源與「🌸 花語與典故」篩選膠囊及 A–Z 索引。
   - 頂部全域 **`📖`** 快捷查字視窗新增 **`📚 英文植物詞典 ↔ 🏛️ 拉丁學名詞源`** 一鍵切換，無命中時更提示切換至另一詞典。
3. **科／屬／種詳情頁新增「🏛️ 拉丁學名詞源與花語典故」可摺疊專區**（`app/js/store.js`、`app/js/views/detailView.js`）：
   - 每個 **科、屬、種** 詳情頁於「野外速認特徵／科屬辨識指南」正下方自動拆解拉丁學名（科名模式屬＋`-aceae`、屬名、種加詞及 `subsp.`/`var.`/`f.` 性別變格還原），並自動配對 *The Complete Language of Flowers* 花語典故；4 本參考書未收錄者誠實標示，**絕不杜撰**；點擊任一拉丁詞組可直接展開詞典深查。
4. **「特徵篩選 (`#/traits`)」與「術語詞典」獨立出「🌿 蕨類專屬」分頁**（`scripts/trait_config.py`、`scripts/build_data.py`、`app/js/views/traitKeyView.js`、`app/js/svgIcons.js`）：
   - 新增 **34 項香港蕨類專屬特徵**（涵蓋生境習性、根狀莖與鱗片／毛被、葉片羽裂與二型性、葉脈與葉柄、孢子囊群與囊群蓋）及 12 款蕨類向量圖示，僅對香港 259 種蕨類萃取（**0 個種子植物誤判**）。
   - 於 `特徵篩選` 器官分頁列最右側獨立顯示 **`🌿 蕨類專屬 (34項)`**（鎖定 259 種香港蕨類並附 4 組蕨類快試組合），並同步整合至 `術語詞典`、`閃卡測驗` 與蕨類詳情頁特徵高亮／快捷徽章。
   - Service Worker 升版至 `hk-flora-v9`，將 `latin_dict.json` 納入離線快取，支援手機安全熱更新（100% 保留個人紀錄）。

---

## v3.3.2 (2026-12-13) — iPhone / 手機 PWA 安全熱更新機制（永不刪書籤、100% 保留個人紀錄）
### 新增與修復
- **自動版本偵測與頂部安全更新橫幅**（`app/js/app.js`、`app/js/store.js`）：每次啟動 App 或 iPhone 主畫面 PWA 由背景切返前景時，自動以 `cache: 'no-store'` 探測最新 `meta.json`，偵測到新版本立即彈出頂部橫幅，一按即可安全更新並 100% 保留所有個人標籤、收藏、已見、攝影打卡、相片與筆記。
- **設定彈窗與離線分頁新增手動安全更新掣**（`app/js/app.js`、`app/js/views/notebookView.js`）：於 **`⚙ 設定`** 及 **`📦 備份與離線包`** 加入 **「🔄 檢查並安全更新版本」** 及 **「💾 先匯出 JSON 備份」** 快捷掣；更新程序僅清除 `hk-flora-v*` 程式快取並強制重載（完全零寫入 `localStorage` 與 `IndexedDB`）。
- **Service Worker 升版至 `hk-flora-v8`**（`app/sw.js`）：HTML/JS/CSS/`meta.json` 採用 Network-First 並完全繞過帶時間戳探測快取，支援 `SKIP_WAITING` 即時接管，解決舊版快取停滯與電腦版雙擊查字無反應問題。

---

## v3.3.0 (2026-12-13) — Phase 6：離線英文植物專用詞典（5,453 詞 · Kew × CSIRO × Botany Illustrated）與詳情頁點詞查字典
### 新增功能
1. **三本權威植物術語 PDF 純標準庫解析器**（`scripts/glossary_pdf_parser.py`）：
   - 唯讀讀取 `Reference/` 內三本英文植物詞典：`The Kew Plant Glossary`（邱園，3,912 條）、`Illustrated Plant Glossary`（CSIRO，3,071 條）與 `Botany Illustrated`（163 條）。
   - 依 PDF 字型與字級規則精準分離詞條與正文、排除插圖細字標註並修正 `fi`/`fl`/`ff`/`ffi` 連字編碼，去重合併為 **5,453 個獨立詞條**（輸出 `app/data/botanical_dict.json`，約 1.06 MB），其中 **252 個詞條**自動連結本 App 雙語特徵庫的已驗證中文譯名（不臆測翻譯）。
2. **「術語詞典」新增獨立「📚 英文植物詞典」全庫分頁**（`app/js/views/glossaryView.js`）：
   - 支援即時搜尋（涵蓋英文詞頭、複數／詞尾變形、別名、中文對照與釋義內文）、**A–Z 字母快速索引**、來源篩選（Kew / Illustrated Plant Glossary / Botany Illustrated / 附中文對照），以及同義詞（`＝`）、反義詞（`↔`）與參見（`↗`）一按互跳。
3. **全站快捷查詞視窗 ＋ 詳情頁「📖 點詞查字典」**（`app/js/dictModal.js`、`app/js/views/detailView.js`、`app/js/app.js`）：
   - 頂部工具列新增 **`📖`** 快捷查字按鈕，於任何頁面皆可即時彈出離線詞典查閱（自動處理英文／拉丁複數及詞尾變形，如 `stipules → stipule`、`petioles → petiole`）。
   - 植物詳情頁新增 **`📖 點詞查字典`** 切換掣（開啟後單點英文描述中任何生字即彈出釋義，非常適合手機單手閱讀；平時亦可雙擊任何英文詞即時查字典）。
   - Service Worker 快取升版至 `hk-flora-v6`，已將 `botanical_dict.json` 納入行山離線資料包，無網絡照常查字。

---

## v3.2.0 (2026-12-13) — Phase 5：整合嘉道理《香港植物志・蕨類植物門》（KFBG 2003）全套中文檢索表與科屬種內容
### 蕨類資料庫與檢索表全面升級
1. **建立 KFBG 蕨類解析與 OCR 淨化模組**（`scripts/kfbg_fern_parser.py`）：
   - 唯讀解析 `Reference/KFBG蕨類植物門.md`（李添進、周錦超、吳兆洪 2003），自動清除頁碼、圖版表格與系統性 OCR 誤字，並於編譯期套用增強版香港繁體轉換詞庫（含 `生于→生於`、`分布→分佈` 等 56 條補充規則，總字表增至 889 字）。
2. **補齊全部香港蕨類科、屬、種中文內容**（`scripts/build_data.py`、`scripts/apg4_config.py`）：
   - **47 個香港蕨類科**全數補入完整中文形態描述（並補齊原 FOHK 缺漏的第 47 科 **稀子蕨科 Monachosoraceae** 及其 PPG I 對應「碗蕨科 Dennstaedtiaceae」，全港總科數更新為 **264 科**）。
   - **96 個香港蕨類屬**全數補入中文形態描述；**246 個香港蕨類物種**（220 個配對現有 FOHK 蕨類 ＋ 26 個新增 KFBG 原生紀錄，保留 2003 年後 FOHK 新紀錄，全港物種總數更新為 **3,374 種**、香港蕨類 **259 種**）全數注入中文形態分段、香港具體產地（連同標本館憑證代號）、全球分佈、別名、用途與近緣種區別，並自動提取形態特徵與速認資料（嚴格屏蔽蕨類不適用的花／果速認欄）。
3. **全面接入 KFBG 三層官方二分檢索表**（`scripts/top_keys_config.py`、`app/js/views/keyView.js`）：
   - 頂層蕨類分科檢索表升級為 KFBG 原書完整 **58 對（116 條選項）分科檢索表**（100% 覆蓋全港 47 個蕨類科、0 斷鏈）。
   - 接駁 **19 個科內分屬檢索表**與 **54 個屬內分種檢索表**，於互動步進模式與全文對照表均支援直接點選跳入科／屬／種詳情頁。
4. **前端蕨類專屬顯示與出處標註**（`app/js/views/detailView.js`、`browseView.js`、`compareModal.js`、`sw.js`）：
   - 香港蕨類詳情頁自動以全寬繁體顯示 **`香港植物誌・蕨類植物門 (KFBG 2003)`**，器官分段標題適配為蕨類專業用語（`習性與植株`、`根狀莖與莖`、`葉柄、葉片與葉脈`、`孢子囊群、囊群蓋與孢子`），分類卡片與詳情頁標註 **`🌿 香港蕨類誌`** 徽章。
   - 另匯出 [ARCHITECTURE_AND_REUSE_GUIDE.md](ARCHITECTURE_AND_REUSE_GUIDE.md) 供快速複用至觀鳥或其他物種領域；Service Worker 快取升版至 `hk-flora-v5`。

---

## v3.1.0 (2026-12-12) — Phase 4：自訂個人植物標籤系統 × 通用 Markdown 野外辨識筆記 × 補入膜質線柱蘭（3,348 香港種）
### 新增功能與資料增補
1. **補齊 AFCD BIH 官方香港植物名單缺漏：膜質線柱蘭 *Zeuxine membranacea* Lindl.**（`scripts/build_data.py`）：
   - 實時比對漁護署香港生物多樣性資訊站（BIH `taxon_group_id=8`）全部 3,348 個香港植物種，確認原有 3,347 種與官方 100% 吻合（0 科別差異），並依官方紀錄（`SID=13421`, BIH `species_id=6128`, Orchidaceae 蘭科, 原生, Cap 96 & Cap 586, 花期 8–10 月及官方照片）補入第 3,348 種香港植物「膜質線柱蘭」（不改動原裝 `FOHK/` CSV）。
2. **個人自訂植物標籤系統（Custom Plant Tags）**（`app/js/store.js`、`app/js/tagModal.js`、`app/js/views/browseView.js`、`app/js/views/detailView.js`、`app/js/views/notebookView.js`）：
   - 瀏覽頁每張 **科／屬／種** 卡片直接提供 **`🏷️ +Tag`** 快速按鈕，詳情頁頂部提供 **`🏷️ 標籤`** 按鈕，支援逗號一次新增多個標籤、一按套用已有標籤或移除。
   - 瀏覽頁自動出現可點擊 **「🏷️ 我的標籤」篩選列**，搜尋欄亦支援輸入 `#標籤名` 與關鍵字組合篩選，點擊任何 `#標籤` 徽章即可跳轉至 `#/browse?tag=...` 查看同標籤所有植物。
   - 「野外紀錄 → 🏷️ 標籤／收藏／已見」分頁內建 **標籤管理器**，支援查看各標籤計數、一鍵跳轉篩選、**改名／合併標籤** 與批次刪除。
3. **通用野外植物辨識筆記（支援離線 Markdown）**（`app/js/markdown.js`、`app/js/store.js`、`app/js/views/notebookView.js`）：
   - 升級 IndexedDB（`hk_flora_field_db` v2）新增獨立 `field_notes` 儲存區，記錄不限於單一植物科屬的跨科屬辨識心法、易混淆種對比、山徑觀察或攝影技巧。
   - 內建零依賴防 XSS 離線 Markdown 引擎，支援標題、粗體／斜體、清單、野外核對清單（`- [ ]` / `- [x]`）、引用、分隔線、**一鍵插入香港植物詳情頁連結**、**可點擊 `#標籤`**、編輯／預覽切換、置頂、分類篩選與參考相片上載。
   - 完整整合進「野外紀錄」全域搜尋欄、「📊 進度統計」儀表板以及完整／輕量 JSON 匯出匯入備份；Service Worker 快取升版至 `hk-flora-v4`。

---

## v3.0.0 (2026-12-12) — Phase 3：實測修復 × 內容審核訂正 × APG IV 雙系統對比 × 口訣融合 × 進度統計
### 10 項功能升級與修復
1. **香港植物分類查詢新增果期篩選**（`app/js/views/browseView.js`）：新增 **「🍒 本月結果」** 快捷掣與 **「全部果期（1–12 月）」** 下拉選單，支援與花期同步組合篩選。
2. **全版面區塊可收合／恢復原狀**（`app/js/views/detailView.js`、`app/js/store.js`）：詳情頁每個區塊（速認特徵表、攝影打卡、習性、莖枝、葉、花、果、標本室插圖、野外筆記、檢索表、子分類）皆可單獨一按收埋／展開，頂部附 **「📁 一鍵全部收合／📂 全部展開」** 並自動記憶偏好。
3. **修復手機版香港植物標本室插圖無法顯示**（`app/sw.js`、`app/js/views/detailView.js`、`scripts/build_data.py`）：停止 Service Worker 攔截 `herbarium.gov.hk` 跨網域圖片（消除手機 WebKit/PWA opaque response 錯誤）、編碼 2 個雜交種網址空格、改用原生即時載入（`referrerpolicy="no-referrer"`），遇阻時自動嘗試 `www.herbarium.gov.hk` 並提供重試／直達原圖按鈕。
4. **修復中大胡秀英 & 柴娃娃權威連結**（`scripts/cuhk_urls_config.py`、`app/js/store.js`）：對照中大官方公開 sitemap 實證收錄 178 個香港物種直達專頁（零 404），其餘明確連結至中大館藏搜尋；柴娃娃植物網改為直達站內原生資料庫查詢端點 `readdb_photo_v7.php?f1=...`（不再依賴 Google 搜尋）。
5. **升級植物種並排詳細對比視窗**（`app/js/compareModal.js`）：同一視窗上半保留可收合「速認標籤差異表」，下半新增可收合 **「完整植物種詳細內容並排對比」**，直接引用原誌各部位全文（習性、莖枝、葉、花序與花、果實種子、花果期、產地生境）並支援中英雙語／僅中文／僅英文切換。
6. **融合 `Reference/科屬口訣.txt`**（`scripts/mnemonics_parser.py`、`app/js/views/detailView.js`）：原原本本解析 29 條香港經典一句分科口訣與 104 科完整「特徵歌」，與原有野外分辨要點及易混淆對比融合呈現並清楚標註出處，重點科覆蓋提升至 130 科。
7. **野外紀錄新增跨分頁全域搜尋欄**（`app/js/views/notebookView.js`）：支援以繁簡中文名、學名、科屬名、地點、日期、筆記與已拍部位即時篩選地圖、攝影紀錄、位置筆記、收藏／已見／速記與分科進度。
8. **FOHK（舊系統）↔ 國際 APG IV（含 PPG I 蕨類）雙系統分科對比**（`scripts/apg4_config.py`、`app/data/apg4_map.json`）：經 GBIF Backbone Taxonomy API 交叉核實全港 263 科與 1,431 屬（69 科涉及合併或屬級拆分，78 條屬級拆分規則）；「香港分類」頁新增 **「🔄 APG IV 對比」** 獨立分頁，每個物種／屬／科頁並排顯示 FOHK 與 APG IV 分科，並支援直接搜尋 APG IV 科名。
9. **修復行山離線資料包持久化狀態檢查**（`app/js/views/notebookView.js`、`app/sw.js`）：進入離線包分頁時實時掃描瀏覽器 Cache Storage 與版本號，已下載完成即顯示「✅ 已下載完成」而不再重複提示下載，並提供重新檢查／強制更新與清除快取選項；SW 升版至 `hk-flora-v3`。
10. **新增「📊 使用者進度統計」面板**（`app/js/views/notebookView.js`）：實時統計已見過、已影過（含 7 部位拍齊與各部位分布）、已寫個人筆記、已記地點相片、已收藏與綜合參與覆蓋百分比（`/ 3,347` 香港種），附四大植物類群／保育級別進度表與全港 263 科分科進度排行。

### 內容審核與嚴謹求證訂正（零臆測原則）
- **演算法誤判修復**：消除 50 筆菊科被「花序托」誤標為榕果、40 筆互生複葉被「小葉對生」誤標為葉對生、45/45 簕竹屬正確標記「竹類」並消除水蔥／高粱誤標；收緊 Quick-ID「單葉」與「植物性別」僅於原誌有據時顯示，絕不硬猜。
- **植物學事實訂正**：修復 `top_keys_config.py` 6 個斷鏈科 ID、補入松科油杉屬與修正拼字；訂正 `trait_config.py`（大花老鴉嘴、木荷屬、梭羅樹及 8 處語病）；訂正 `family_guides_config.py`（紅花荷葉脈、香港桫欏科 4 種正確學名與中文名、松科油杉屬與宮粉羊蹄甲花期）。

---

## v2.0.0 (2026-12-12) — Phase 2 重大升級：全階層檢索表 × 科屬野外口訣 × 物種速認對比 × 聯動攝影日誌
### 新增功能
- **獨立「植物中英雙語檢索表」專頁**（`app/js/views/keyView.js`、`scripts/top_keys_config.py`、`app/data/top_keys.json`）：
  - 補齊最上層「全港維管束植物 → 4 大類（蕨類/裸子/單子葉/雙子葉）→ 野外分支 → 全港 263 科」雙語檢索樹，無縫接駁 FOHK/FOSZ 原裝 219 科分屬檢索與 1,431 屬分種檢索。
  - 支援 **「🧭 互動步進」↔「📋 雙語全文表」** 一鍵切換、中英／僅英／僅中顯示、決策路徑麵包屑回溯與快速跳入指定科／屬。
- **「科、屬」野外辨認學習卡**（`scripts/family_guides_config.py`、`app/data/family_guides.json`、`app/js/views/detailView.js`、`app/js/views/browseView.js`）：
  - 科／屬詳情頁頂部支援 **「💡 野外口訣與易混淆對比」↔「📊 一般形態自動歸納」** 一鍵切換，收錄 73 個香港常見大科與 26 個重點大屬人工編寫野外口訣及易混淆科對比，並為全港 263 科 / 1,431 屬提供香港物種形態統計歸納。
  - 分類瀏覽頁科／屬分頁新增「★ 香港重點大科／大屬」快捷篩選與一口口訣預覽。
- **物種 5 區「野外一眼速認特徵表」＋「2–3 種並排對比工具」**（`scripts/quick_id_extractor.py`、`app/js/compareModal.js`）：
  - 每個物種頁頂部按 HK Herbarium / CUHK Factsheet Pro 結構列出 Growing Habits、Leaves (general)、Flowers (general)、Inflorescences、Fruits 共 15 項中英對照特徵。
  - 全站新增「⚖️ 加入對比」浮動工具列與並排對照視窗，可同時對比 2–3 種香港植物並支援「只看／高亮差異項」。
- **植物攝影特徵打卡 × 野外位置相片筆記雙向聯動**（`app/js/store.js`、`app/js/views/detailView.js`、`app/js/views/notebookView.js`）：
  - 每頁提供 7 個標準植物攝影部位（全株、莖樹皮、葉面葉序、葉背毛被托葉、花序、花朵、果實種子）一按打勾，物種速認表每個特徵標籤亦可獨立標記 `📷 已影`。
  - 上載相片記地點時可直接勾選本次拍攝部位，自動同步進「📷 攝影紀錄」總覽頁（統計已拍香港科／屬／種、按科屬種分類檢視、依欠影部位與本月開花／結果篩選待補拍清單、並納入 JSON 備份）。
- **導航與版本控制**：
  - 桌面頂部升級 6 格導航；手機底部保持 5 格大按鈕（分類｜檢索｜特徵｜學習［詞典＋閃卡］｜紀錄）。
  - 新增純 Python 版本快照與一鍵回滾工具（`scripts/version_mgr.py`、`rollback.bat`、`versions/v1.0.0.zip`、`versions/v2.0.0.zip`）；Service Worker 快取升級至 `hk-flora-v2`。

---

## v1.0.0 (2026-12-12) — 初始完成版（Baseline 快照）
- 建立純 Python 3 標準庫資料編譯管線（`scripts/trait_config.py`, `scripts/build_data.py`, `scripts/verify_data.py`, `scripts/verify_app.py`），覆蓋全港 263 科 / 1,431 屬 / 3,347 種（2,158 種雙語配對，110 列異常 `Plant Type` 修補，5,548 條檢索表連結）。
- 建置離線優先 PWA（`app/`）：
  - 香港植物分類查詢（科／屬／種、繁簡通搜、花期／原生／法例保護篩選）
  - 器官分層多特徵組合篩選＋全株 18 種披毛總覽
  - 器官對齊中英左右對照詳情頁（簡轉繁、特徵詞高亮、互動檢索表、標本館插圖、四大權威外部參考連結）
  - 結構化植物用語雙語詞典（遮蓋自測模式）＆ 閃卡測驗
  - 野外發現紀錄（EXIF GPS 自動解析相片上載、IndexedDB 離線存圖、零依賴互動香港植物地圖、行山全離線資料包）
- Windows 一鍵啟動檔 `start.bat`（ASCII + CRLF）。
