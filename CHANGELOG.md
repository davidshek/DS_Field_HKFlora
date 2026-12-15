# 修改記錄（CHANGELOG）

本專案內建純 Python 版本快照與一鍵回滾系統（`versions/*.zip` + `rollback.bat`）。  
如需隨時返回任何舊版本，請雙擊 **`rollback.bat`** 並輸入版本號（例如 `v1.0.0`），系統會先自動備份當前狀態再安全還原。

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
