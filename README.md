# 香港植物誌 · Hong Kong Field Flora（FOHK × FOSZ）

以**香港植物為主**的離線優先中英雙語植物辨認與學習 PWA 應用程式，結合《香港植物誌》（FOHK 英文版）與《深圳植物誌》（FOSZ 中文版），參考中大胡秀英植物標本館（CUHK Factsheet Pro）及柴娃娃植物網的器官分類架構打造。

## 主要功能

1. **香港植物分類查詢（科／屬／種）**：涵蓋 263 科、1,431 屬、3,347 種香港植物（含 233 種蕨類），其中 2,158 種自動配對《深圳植物誌》中文描述；支援繁簡通搜、學名／異名搜尋、**★ 香港重點大科／大屬**、原生／外來、Cap 96 / Cap 586 法例保護及開花月份篩選。
2. **獨立「植物中英雙語檢索表」**：由最上層（全港維管束植物 → 4 大類 → 全港 263 科 → 219 科分屬檢索 → 1,431 屬分種檢索）貫通到底，支援**「互動步進」↔「雙語全文表」一鍵切換**、路徑麵包屑回溯與快速切入指定科／屬。
3. **科屬野外學習卡 ＋ 物種 5 區一眼速認表與並排對比**：
   - 科／屬頁支援**「野外口訣與易混淆對比（73 大科 & 26 大屬）」↔「全港 263 科 / 1,431 屬一般形態自動歸納」**切換；
   - 物種頁頂部列出 5 區 15 項中英「野外速認特徵表（Growing Habits / Leaves / Flowers / Inflorescences / Fruits）」，並支援 **2–3 種植物並排對比（高亮差異項）**。
4. **器官分層 × 多特徵組合篩選**：按習性、莖與枝、葉、花序與花、果實與種子及 **★ 全株披毛 18 種總覽** 進行多條件篩選與香港科／屬／種反查。
5. **結構化植物術語詞典 & 閃卡測驗**：按器官與屬性結構系統學習中英植物詞彙，配 SVG 形態示意圖、野外貼士、真實香港植物例子與中英例句、遮蓋中／英自測模式，以及專題閃卡與多選題測驗。
6. **野外定位相片筆記 × 植物攝影紀錄雙向聯動 × 香港植物地圖**：上載相片自動讀 EXIF GPS 並標記拍攝部位，自動同步至「📷 攝影紀錄」總覽頁（統計已拍香港科／屬／種、篩選待補拍部位與本月開花可補影植物），並於互動香港地圖檢視位置與一鍵導航。

---

## 快速啟動（Windows 電腦）

直接雙擊資料夾內的 **`start.bat`**，會自動啟動本機伺服器並打開瀏覽器（`http://localhost:8765/`）。

---

## 帶手機去行山全離線使用（推薦 Synology NAS 或 GitHub Pages）

`app/` 資料夾是 **100% 純靜態離線 PWA**（無需後端伺服器），只需放到任何支援 **HTTPS** 的靜態空間，手機即可安裝成原生 App 並全離線使用：

### 方法 A：Synology NAS Web Station（最推薦）
1. 在 Synology DSM 安裝並開啟 **Web Station**，啟用 HTTPS（Let's Encrypt 或 QuickConnect / DDNS）。
2. 將整個 `app/` 資料夾複製到 NAS 的 `web/hkflora/`。
3. 用手機 Safari（iPhone）或 Chrome（Android）打開 `https://你的NAS網址/hkflora/`。
4. 按瀏覽器的 **「加入主畫面（Add to Home Screen）」**。
5. 打開主畫面圖示，進入 **「野外紀錄 → 📦 備份與行山離線包」**，按一下 **「⬇️ 下載全部行山離線資料包」**，等進度條去到 100% 後，行山開飛航模式都可以全功能離線查閱！

### 方法 B：GitHub Pages（免費 HTTPS）
1. 建立一個 GitHub repo，將 `app/` 入面的全部檔案推上去（或設為 Pages root）。
2. 啟用 GitHub Pages，用手機打開 `https://<username>.github.io/<repo>/` 並按「加入主畫面」＋下載離線資料包。

---

## 日後自行維護、版本記錄與一鍵回滾（Python）

本專案的資料處理完全使用純 Python 3 標準庫（免安裝任何第三方套件）：

- **查看修改記錄與隨時返回舊版**：詳見 `CHANGELOG.md`；雙擊 **`rollback.bat`** 並輸入版本號（如 `v1.0.0`）即可安全還原至該版本（還原前會先自動建立保護備份）。
- **新增或調整植物特徵詞／野外口訣／分科檢索**：直接編輯 `scripts/trait_config.py`、`scripts/family_guides_config.py` 或 `scripts/top_keys_config.py`
- **更新植物誌 CSV 後重新編譯**：
  ```powershell
  C:\ProgramData\anaconda3\python.exe scripts\build_data.py
  C:\ProgramData\anaconda3\python.exe scripts\verify_data.py
  ```
- 原始 `FOHK/` 與 `FOSZ/` 資料夾全程唯讀，不會被改動。
