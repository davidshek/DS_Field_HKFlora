/**
 * Hong Kong Field Flora (FOHK × FOSZ) — Main Entry Point
 */
import {
  applyTheme,
  checkForAppUpdate,
  esc,
  exportUserBackup,
  initStore,
  isVaultUnlocked,
  lockVault,
  performSafeAppUpdate,
  saveLocal,
  showToast,
  state,
} from './store.js';
import { navigate, onRouteEnter, parseRoute } from './router.js';
import { renderBrowseView } from './views/browseView.js';
import { renderKeyView } from './views/keyView.js';
import { renderTraitKeyView } from './views/traitKeyView.js';
import { renderDetailView } from './views/detailView.js';
import { renderGlossaryView } from './views/glossaryView.js';
import { renderBotanyView } from './views/botanyView.js';
import { destroyMapView, renderMapView } from './views/mapView.js';
import { renderStudyView } from './views/studyView.js';
import { renderNotebookView } from './views/notebookView.js';
import { renderFloatingCompareBar } from './compareModal.js';
import { initUniversalDictLookup, openDictModal } from './dictModal.js';

const mainEl = document.getElementById('main-view');

function updateNavActive(tab) {
  document.querySelectorAll('[data-tab]').forEach((a) => {
    const t = a.dataset.tab;
    const isMatch = t === tab || (t === 'learn' && (tab === 'glossary' || tab === 'botany' || tab === 'study'));
    a.classList.toggle('active', isMatch);
  });
}

function syncTapDictUi() {
  const on = isVaultUnlocked() && !!state.prefs.tapDict;
  document.body.classList.toggle('global-tap-dict', on);
  const btn = document.getElementById('btn-tapdict-global');
  if (btn) {
    btn.classList.toggle('active', on);
    btn.title = on
      ? '全 App 單點查詞典：已開啟（點擊任何中英文植物詞即查，再按關閉）'
      : '開／關全 App 單點查詞典（平時亦可反白選字或雙擊任何詞查詢）';
  }
}

function syncVaultChrome() {
  const unlocked = isVaultUnlocked();
  document.querySelectorAll('[data-vault-only]').forEach((el) => {
    el.hidden = !unlocked;
  });
  syncTapDictUi();
  const mLearn = document.getElementById('mnav-learn-link');
  if (mLearn) {
    mLearn.setAttribute('href', unlocked ? '#/glossary' : '#/study');
    const ico = mLearn.querySelector('.mnav-ico');
    const lbl = mLearn.querySelector('.mnav-lbl');
    if (ico) ico.textContent = unlocked ? '📖' : '🃏';
    if (lbl) lbl.textContent = unlocked ? '學習' : '測驗';
  }
}

async function renderCurrentRoute() {
  if (!state.ready) return;
  syncVaultChrome();
  const route = parseRoute();
  // Block direct navigation to vault-only routes while locked
  if ((route.name === 'glossary' || route.name === 'botany' || route.name === 'map') && !isVaultUnlocked()) {
    navigate('#/browse');
    return;
  }
  if (route.name !== 'map') {
    destroyMapView();
  }
  updateNavActive(route.tab);
  const restoreY = onRouteEnter(window.location.hash);
  if (restoreY === null) {
    window.scrollTo({ top: 0, behavior: 'instant' });
  }

  try {
    if (route.name === 'browse') {
      await renderBrowseView(mainEl, route.params);
    } else if (route.name === 'keys') {
      await renderKeyView(mainEl, route.params);
    } else if (route.name === 'traits') {
      renderTraitKeyView(mainEl, route.params);
    } else if (route.name === 'glossary') {
      await renderGlossaryView(mainEl, route.params);
    } else if (route.name === 'botany') {
      await renderBotanyView(mainEl, route.params);
    } else if (route.name === 'map') {
      await renderMapView(mainEl, route.params);
    } else if (route.name === 'study') {
      renderStudyView(mainEl);
    } else if (route.name === 'notebook') {
      renderNotebookView(mainEl, route.params);
    } else if (route.name === 'detail') {
      await renderDetailView(mainEl, route.rank, route.id, route.params);
    }
    if (restoreY !== null && restoreY > 0) {
      requestAnimationFrame(() => {
        window.scrollTo({ top: restoreY, behavior: 'instant' });
        requestAnimationFrame(() => {
          window.scrollTo({ top: restoreY, behavior: 'instant' });
        });
      });
    }
  } catch (err) {
    console.error('View render error:', err);
    mainEl.innerHTML = `<div class="empty-state">載入畫面時發生錯誤：${String(err.message || err)}</div>`;
  }
}

function openSettingsDialog() {
  const dlg = document.getElementById('settings-dialog');
  const body = document.getElementById('settings-body');
  const st = state.meta?.stats || {};
  const vs = state.vaultStats;
  const unlocked = isVaultUnlocked() && !!vs;
  const displayFams = unlocked ? vs.hkFamiliesTotal : st.hkFamilies;
  const displayGens = unlocked ? vs.hkGeneraTotal : st.hkGenera;
  const displaySps = unlocked ? vs.hkSpeciesTotal : st.hkSpecies;
  const displayFerns = unlocked ? vs.hkFerns : st.hkFerns;
  const displayTraits = state.traits.length || st.totalTraits;
  body.innerHTML = `
    <div class="form-grid">
      <label style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:8px 0; border-bottom:1px solid var(--border);">
        <div>
          <strong>只顯示香港植物（預設）</strong>
          <div style="font-size:0.8rem; color:var(--ink-3);">以香港植物誌 ${displaySps || 3348} 種為主；關閉可同時瀏覽 ${st.szOnlySpecies || 654} 種深圳參考物種${unlocked && vs.cnFloraNewFams ? `及全國增補 ${vs.cnFloraNewFams} 科 / ${vs.cnFloraNewGens} 屬` : ''}。</div>
        </div>
        <input type="checkbox" id="set-hkonly" ${state.prefs.hkOnly ? 'checked' : ''} style="width:20px; height:20px;" />
      </label>

      <label style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:8px 0; border-bottom:1px solid var(--border);">
        <div>
          <strong>深圳植物誌自動簡轉繁</strong>
          <div style="font-size:0.8rem; color:var(--ink-3);">將《深圳植物誌》簡體原文即時轉為香港繁體閱讀（不影響搜尋，繁簡一律通搜）。</div>
        </div>
        <input type="checkbox" id="set-s2t" ${state.prefs.s2t ? 'checked' : ''} style="width:20px; height:20px;" />
      </label>

      <label style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:8px 0; border-bottom:1px solid var(--border);">
        <div>
          <strong>夜間深色模式（Dark Forest）</strong>
          <div style="font-size:0.8rem; color:var(--ink-3);">適合晚上於電腦或手機溫習；白天行山建議用日間高對比暖紙模式。</div>
        </div>
        <input type="checkbox" id="set-dark" ${state.prefs.theme === 'dark' ? 'checked' : ''} style="width:20px; height:20px;" />
      </label>

      <div style="background:var(--bg-alt); padding:12px; border-radius:8px; font-size:0.83rem;">
        <strong>資料庫統計（v${state.meta?.appVersion || '3.22.1'} · ${state.meta?.version || ''}）</strong><br/>
        • 香港植物：${displayFams} 科（${st.hkFamiliesBoth} 科雙語） · ${displayGens} 屬（${st.hkGeneraBoth} 屬雙語） · ${displaySps} 種（${st.hkSpeciesBoth} 種雙語）<br/>
        ${unlocked ? `
        • 🌿 香港蕨類誌 (KFBG 2003 核對版)：${vs.kfbgExcelSpecies || vs.kfbgFernSpecies} 種名錄 · 🇹🇼 台灣蕨類名對照 ${vs.taiwanFernMatched || 0} 種 · 58 對分科檢索 ＋ ${vs.kfbgFernFamKeys} 科分屬 ＋ ${vs.kfbgFernGenKeys} 屬分種檢索<br/>
        • 🇹🇼 台灣《蕨類圖鑑》第 1–2 冊（郭城孟）：收錄 ${vs.twFernsTotal || 0} 種（港台共有 ${vs.twFernsMatchedHk || 0} 種 ＋ 台灣增補 ${vs.twFernsNew || 0} 種 · ${vs.twFernsFamilies || 0} 科導覽 · ${vs.twFernsDrawings || 0} 幅黑白手繪葉形／孢子囊圖）<br/>
        • 🌳 香港觀賞樹木彙編 (第 1–3 冊清晰頁)：${vs.hkTreesFamilies || 0} 科簡介 · ${vs.hkTreesGenera || 0} 屬簡介 · ${vs.hkTreesSpecies || 0} 種觀賞樹木詳情（含 ${vs.hkTreesNewSpecies || 0} 種新增栽培樹種）<br/>
        • 🪵 香港樹木彙編 (市政局杜羅華經典版)：${vs.hkOmnibusTrees || 0} 種香港喬木（${vs.hkOmnibusBark || 0} 種附專屬樹皮描述 ＋ ${vs.hkOmnibusNewSpecies || 0} 種補建栽培喬木）<br/>
        • 🏛️ 香港經典英文植物誌 (1861 · 1912 · 1978)：Bentham 1861 (${vs.bentham1861Species || 0} 種) · Dunn &amp; Tutcher 1912 (${vs.kwangtung1912Species || 0} 種) · Edie Ferns 1978 (${vs.edieFernsSpecies || 0} 種蕨類)<br/>
        • ☠️ 香港有毒植物圖鑑 (醫管局 HA TRL 2018)：${vs.hkPoisonTotal || 117} 篇雙語毒理專文（${vs.hkPoisonPlants || 115} 種植物 ＋ ${vs.hkPoisonFungi || 2} 種本地毒菇 · ${vs.hkPoisonTrlCases || 21} 宗 TRL 本地案例）<br/>
        • 🌿 香港中草藥 (第 1–8 冊)：收錄 ${vs.hkHerbsTotal || 0} 種香港中草藥雙語詳情（涵蓋全部 ${vs.hkHerbsVols || 8} 冊）<br/>
        • ✨ 香港有趣植物 (第 1–2 冊)：涵蓋 ${vs.hkFunSpecies || 0} 種香港植物 ＋ ${vs.hkFunGenera || 0} 屬（共 ${vs.hkFunStories || 0} 篇生態故事）<br/>
        • 📚 中國維管植物科屬三書（生命之樹・詞典・科屬誌）：涵蓋香港 ${vs.cnFloraHkFams || 0} 科 / ${vs.cnFloraHkGens || 0} 屬 ＋ 全國增補 ${vs.cnFloraNewFams || 0} 科 / ${vs.cnFloraNewGens || 0} 屬 · ${vs.cnFloraKeys || 0} 科分屬檢索表<br/>
        • 🌍 Kubitzki 15 冊《The Families and Genera of Vascular Plants》：涵蓋 ${vs.kubitzkiFamilies || 0} 科（香港 ${vs.kubitzkiHkFamilies || 0} 科 · ${vs.kubitzkiKeys || 0} 科英文分屬檢索表）及 ${vs.kubitzkiGenera || 0} 屬（香港 ${vs.kubitzkiHkGenera || 0} 屬）<br/>
        • 📘 Mabberley's Plant-Book (4th ed.)：${(vs.mabEntries || 0).toLocaleString()} 條世界科屬／異名／俗名 ＋ ${(vs.mabAuthors || 0).toLocaleString()} 位命名人縮寫 ＋ ${vs.mabAbbrevs || 0} 條縮寫<br/>
        • ✝️ 聖經植物詞典 (A Dictionary of Bible Plants)：${vs.biblePlants || 87} 種聖經植物原著考據、希伯來／希臘詞源與經文引用<br/>
        • 🌱 植物課堂（${vs.botanyBooks || 7} 本教材）：${vs.botanyChapters || 43} 章 ${vs.botanySections || 239} 節（含 <em>Botany for Gardeners</em> · 🌸 <em>Floral Diagrams</em> 2022 [${vs.floralDiagramsImages || 203} 幅花圖式] · <em>Ferns: Lessons in Survival</em> 2025 [${vs.fernsSurvivalImages || 66} 幅圖版] · Edie 1978 · Bentham 1861 · 市政局樹皮 · 台灣蕨類導論）＋ ${vs.botanyGlossary || 384} 條書尾詞表<br/>
        • 🌸 《Floral Diagrams》(Ronse De Craene, CUP 2022 第 2 版)：${vs.floralDiagramsMonographs || 177} 個科／亞科花圖式專節（直接配對香港 ${vs.floralDiagramsHkFams || 157} 科 · ${vs.floralDiagramsHkGens || 97} 屬 · ${vs.floralDiagramsHkSps || 29} 種，並三級承繼覆蓋全港被子植物科屬種詳情頁 ＋ Table 3.1 符號圖例 ＋ ${vs.floralDiagramsGlossary || 280} 條花形態術語併入詞典）<br/>
        • 📜 The Hong Kong Naturalist (1930–1941)：${vs.hkNatIssues || 36} 期 ${vs.hkNatArticles || 443} 篇全文（${vs.hkNatBotanyArticles || 96} 篇植物 · 連結 ${vs.hkNatLinkedTaxa || 693} 個香港植物）<br/>
        • 🗺️ 香港郊野與官方樹木圖資（${vs.hkOutdoorLayers || 37} 個政府空間數據集 · 集齊全港 11 個 CSDI 樹木 API）：${vs.hkHikingTrails || 168} 條遠足徑 · 📐 ${vs.hkTrigStations || 230} 座三角網測站（標高柱） · ${vs.hkTreeWalkPanels || 213} 塊樹木研習徑解說牌（${vs.hkTreeWalkSpecies || 88} 種） · ${vs.hkOvtTotal || 738} 棵古樹名木（${vs.hkOvtSpecies || 72} 種） · 🏞️ ${vs.hkDsdEcoRivers || 26} 條渠務署生態河道（雙向連結 ${vs.hkDsdEcoRiverSpecies || 783} 種河岸植物） · 🌲 ${(vs.hkAfcdOtherTreesTotal || 3563).toLocaleString()} 棵漁護署郊野其他場地樹 ＋ 🏢 ${(vs.hkHaLargeTreesTotal || 4371).toLocaleString()} 棵房委會公共屋邨大樹 ＋ 🌊 ${(vs.hkDsdTreesTotal || 3255).toLocaleString()} 棵渠務署樹 ＋ ${vs.hkCeddTreesTotal || 73} 棵土拓署樹（全部離線） · 🏝️ ${vs.hkMarineParks || 9} 個海岸公園 · ${(vs.hkDistancePosts || 1078).toLocaleString()} 支 UTM 標距柱 · 全港 ${vs.hkHabitatClasses || 16} 類離線生境地圖（${(vs.hkHabitatPolygons || 5614).toLocaleString()} 多邊形） · 聯網即查 ${(vs.hkLiveTreesTotal || 530651).toLocaleString()} 棵官方樹庫（含 ⛰️ 建築署人造斜坡 92,180 棵）<br/>
        • 🦋 香港昆蟲名錄（AFCD 2025 第二版 · 植物寄主生態）：涵蓋 ${vs.hkInsectsSpecies || 0} 種寄主植物（含 ${vs.hkInsectsButterflies || 0} 種蝴蝶幼蟲寄主 · ${vs.hkInsectsStoredSpp || 0} 種儲藏植物製品）＋ ${vs.hkInsectsGenera || 0} 個屬（Genus sp.）· ${(vs.hkInsectsUnique || 0).toLocaleString()} 種昆蟲（${vs.hkInsectsUniqueBf || 0} 種蝴蝶）· ${vs.hkInsectsEnemies || 0} 種天敵三級營養鏈<br/>
        • 📖 英文植物詞典：${(vs.dictTerms || 0).toLocaleString()} 詞（Kew · CSIRO · Botany Illustrated）<br/>
        • 🏛️ 拉丁學名詞源：${(vs.latinTerms || 0).toLocaleString()} 詞 ＋ ${(vs.latinLore || 0).toLocaleString()} 條花語典故（4 本權威參考書）<br/>
        ` : ''}
        • APG IV / PPG I 雙系統對照：${displayFams} 科（其中 ${st.apg4ChangedFamilies || 70} 科涉及合併或屬級拆分）<br/>
        • 經典科口訣／特徵歌：${st.mnemonicFamilies || 113} 科 · 中大驗證專頁：${st.cuhkVerifiedSpecies || 178} 種<br/>
        • 蕨類物種：${displayFerns} 種 · 標本館插圖：${st.hkIllus} 種 · 形態特徵：${displayTraits} 項${unlocked ? `（含 ${vs.fernTraits} 項蕨類專屬）` : ''}<br/>
        <div class="pill-bar" style="margin-top:10px; gap:8px;">
          <button type="button" class="btn btn-sm btn-primary" id="set-check-update">🔄 檢查並安全更新版本</button>
          <button type="button" class="btn btn-sm btn-soft" id="set-quick-backup">💾 先匯出 JSON 備份</button>
          <a href="#/notebook?tab=offline" class="btn btn-sm" id="set-goto-offline">離線包與還原 →</a>
          ${unlocked ? `<button type="button" class="btn btn-sm" id="set-lock-vault" style="color:var(--ochre);">🔒 重新隱藏進階功能</button>` : ''}
        </div>
        <div id="set-update-msg" style="font-size:0.78rem; color:var(--ink-3); margin-top:6px;">
          💡 手機主畫面 App 更新時請按上方「檢查並安全更新」，<strong>切勿刪除主畫面圖示</strong>，所有筆記、相片與標籤會 100% 保留。
        </div>
      </div>
    </div>
  `;

  body.querySelector('#set-hkonly').addEventListener('change', (e) => {
    state.prefs.hkOnly = e.target.checked;
    saveLocal();
    renderCurrentRoute();
  });
  body.querySelector('#set-s2t').addEventListener('change', (e) => {
    state.prefs.s2t = e.target.checked;
    saveLocal();
    applyTheme();
    renderCurrentRoute();
  });
  body.querySelector('#set-dark').addEventListener('change', (e) => {
    state.prefs.theme = e.target.checked ? 'dark' : 'light';
    saveLocal();
    applyTheme();
  });
  body.querySelector('#set-goto-offline').addEventListener('click', () => dlg.close());

  body.querySelector('#set-lock-vault')?.addEventListener('click', () => {
    lockVault();
    dlg.close();
    showToast('🔒 已重新隱藏進階功能，正在重新載入…', 1500);
    setTimeout(() => location.reload(), 300);
  });

  body.querySelector('#set-quick-backup')?.addEventListener('click', () => {
    const d = new Date().toISOString().slice(0, 10);
    const blob = new Blob([exportUserBackup(true)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `hk-flora-backup-full-${d}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast('💾 已匯出完整備份檔（含相片、標籤與筆記）');
  });

  body.querySelector('#set-check-update')?.addEventListener('click', async () => {
    const msgEl = body.querySelector('#set-update-msg');
    if (msgEl) msgEl.textContent = '⏳ 正在連線檢查最新版本…';
    const info = await checkForAppUpdate();
    if (info.authRequired) {
      if (msgEl) {
        msgEl.innerHTML = `
          <span style="color:var(--ochre); font-weight:700;">🔐 私人門禁登入已過期，請重新驗證以檢查更新（個人紀錄 100% 保留）：</span>
          <button type="button" id="set-reauth-btn" class="btn btn-sm btn-soft" style="margin-left:6px; min-height:24px; padding:1px 8px; font-size:0.74rem;">🔐 前往驗證登入</button>
        `;
        msgEl.querySelector('#set-reauth-btn')?.addEventListener('click', () => {
          location.href = `${location.origin}${location.pathname}?_reauth=${Date.now()}${location.hash || '#/browse'}`;
        });
      }
      return;
    }
    if (info.offline) {
      if (msgEl) msgEl.innerHTML = `<span style="color:var(--ochre);">📡 目前處於離線或未能連線伺服器，請連網後再試。</span>`;
      return;
    }
    if (info.hasUpdate) {
      if (msgEl) msgEl.innerHTML = `<strong style="color:var(--primary);">🆕 發現新版本 v${esc(info.remoteAppVer || info.remoteVer)}！正在安全更新（保留所有個人紀錄）…</strong>`;
      setTimeout(() => performSafeAppUpdate(), 350);
    } else {
      if (msgEl) {
        msgEl.innerHTML = `
          <span style="color:var(--primary); font-weight:700;">✅ 目前已是最新版本（v${esc(info.localAppVer)}）</span>
          <button type="button" id="set-force-reload" class="btn btn-sm" style="margin-left:6px; min-height:24px; padding:1px 8px; font-size:0.74rem;">仍要強制重載新版快取</button>
        `;
        msgEl.querySelector('#set-force-reload')?.addEventListener('click', () => performSafeAppUpdate());
      }
    }
  });

  dlg.showModal();
}

function bindGlobalChrome() {
  document.getElementById('btn-tapdict-global')?.addEventListener('click', () => {
    if (!isVaultUnlocked()) return;
    state.prefs.tapDict = !state.prefs.tapDict;
    saveLocal();
    syncTapDictUi();
    showToast(
      state.prefs.tapDict
        ? '👆 全 App 單點查詞已開啟：點按頁面任何中英文植物詞即可查字典！'
        : '已關閉全 App 單點查詞（仍可隨時反白選字或雙擊查詞）',
      2400
    );
    window.dispatchEvent(new CustomEvent('flora:tapdict-changed'));
  });

  document.getElementById('btn-dict-global')?.addEventListener('click', () => {
    if (!isVaultUnlocked()) return;
    openDictModal('');
  });

  document.getElementById('btn-theme').addEventListener('click', () => {
    state.prefs.theme = state.prefs.theme === 'dark' ? 'light' : 'dark';
    saveLocal();
    applyTheme();
    showToast(state.prefs.theme === 'dark' ? '已切換深色模式' : '已切換日間高對比模式', 1400);
  });

  document.getElementById('btn-s2t-global').addEventListener('click', () => {
    state.prefs.s2t = !state.prefs.s2t;
    saveLocal();
    applyTheme();
    showToast(state.prefs.s2t ? '已開啟：簡轉繁閱讀' : '已切換：原裝簡體閱讀', 1500);
    renderCurrentRoute();
  });

  document.getElementById('btn-settings').addEventListener('click', openSettingsDialog);

  // Close buttons & backdrop click for all native <dialog> modals
  document.addEventListener('click', (e) => {
    const closeBtn = e.target.closest('[data-close-dialog]');
    if (closeBtn) {
      closeBtn.closest('dialog')?.close();
      return;
    }
    if (e.target.tagName === 'DIALOG') {
      e.target.close();
    }
  });

  window.addEventListener('hashchange', renderCurrentRoute);
  window.addEventListener('flora:compare-changed', renderFloatingCompareBar);
  window.addEventListener('flora:vault-changed', () => {
    syncVaultChrome();
    renderCurrentRoute();
  });
  window.addEventListener('flora:tapdict-changed', () => {
    syncTapDictUi();
  });
  initUniversalDictLookup();
}

async function bootstrap() {
  // Clean cache-busting ?_u=... or ?_reauth=... param from URL bar cleanly
  if (location.search.includes('_u=') || location.search.includes('_reauth=')) {
    try {
      const u = new URL(location.href);
      u.searchParams.delete('_u');
      u.searchParams.delete('_reauth');
      history.replaceState(null, '', `${u.pathname}${u.search}${u.hash}`);
    } catch (_) {}
  }

  bindGlobalChrome();
  try {
    await initStore();
    await renderCurrentRoute();
  } catch (err) {
    console.error('Init failed:', err);
    mainEl.innerHTML = `
      <div class="empty-state">
        <h3>未能載入離線資料庫</h3>
        <p>${String(err.message || err)}</p>
        <p style="font-size:0.85rem; color:var(--ink-3);">請透過 <code>start.bat</code> 啟動本機伺服器（http://localhost:8765）或於 Synology / GitHub Pages 打開，請勿直接以 <code>file://</code> 開啟。</p>
      </div>`;
  }

  // Register Service Worker on initial install (skip background re-register when already controlled
  // so disabling the host won't trigger automatic SW 404 unregistration; updates are strictly manual via Settings/Offline).
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
    let swRefreshing = false;
    const hadController = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (hadController && !swRefreshing) {
        swRefreshing = true;
        window.location.reload();
      }
    });
    if (!hadController) {
      navigator.serviceWorker.register('./sw.js', { updateViaCache: 'none' }).then((reg) => {
        if (reg.waiting) reg.waiting.postMessage({ type: 'SKIP_WAITING' });
      }).catch(() => {});
    }
  }
}

bootstrap();
