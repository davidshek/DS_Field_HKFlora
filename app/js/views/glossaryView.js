/**
 * View 4: Botanical Terminology Hub (術語詞典 — v3.4.0)
 * Three integrated offline tools:
 *   1. 🌿 形態特徵術語庫 (185 curated traits incl. 34 Fern-specific traits, SVG diagrams, HK examples & masking self-test)
 *   2. 📚 英文植物專用詞典 (5,453 authoritative terms from Kew, CSIRO Illustrated Plant Glossary & Botany Illustrated)
 *   3. 🏛️ 拉丁學名詞源與花語典故 (19,800+ Latin etymology entries + 954 flower lore entries from 4 authoritative books)
 */
import { esc, getBotanicalDict, getLatinDict, getMabberleyDict, saveLocal, state, taxonDisplayZh } from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { traitSvg } from '../svgIcons.js';
import { taxonUrl } from '../router.js';
import {
  openDictModal,
  renderBiblePlantCard,
  renderDictEntryCard,
  renderFlowerLoreCard,
  renderLatinEntryCard,
  renderMabberleyAbbrevCard,
  renderMabberleyAuthorCard,
  renderMabberleyEntryCard,
  searchBiblePlants,
  searchDictEntries,
  searchLatinEntries,
  searchMabberleyEntries,
} from '../dictModal.js';

const ui = {
  tab: 'traits',       // 'traits' | 'dict' | 'latin' | 'mabberley'
  organ: 'indumentum', // 'indumentum' | 'habit' | 'stem' | 'leaf' | 'flower' | 'fruit' | 'fern'
  query: '',
  // English Dictionary state
  dictQuery: '',
  dictSource: 'all',   // 'all' | 'Kew' | 'CSIRO' | 'BotanyIllus' | 'zh'
  dictLetter: '',      // '' | 'A'..'Z'
  dictLimit: 60,
  // Latin Etymology & Flower Lore state (v3.4.0)
  latinQuery: '',
  latinSource: 'all',  // 'all' | 'Gledhill' | 'JohnsonSmith' | 'Harrison' | 'Dietz'
  latinLetter: '',     // '' | 'A'..'Z'
  latinLimit: 60,
  // Mabberley's Plant-Book (4th ed.) state (v3.8.0)
  mabQuery: '',
  mabKind: 'all',      // 'all' | 'f' | 'g' | 's' | 'c' | 'authors' | 'abbrevs'
  mabLetter: '',       // '' | 'A'..'Z'
  mabLimit: 60,
  // A Dictionary of Bible Plants state (v3.9.0)
  bibleQuery: '',
  bibleFilter: 'all',  // 'all' | 'local' | 'OT' | 'NT'
  bibleLetter: '',     // '' | 'A'..'Z'
};

const ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');

function renderMainTabSwitcher(activeTab, dictCount, latinCount) {
  const mabCount = state.vaultStats?.mabEntries || state.mabberley?.stats?.totalEntries || 25746;
  const bibleCount = state.vaultStats?.biblePlants || state.biblePlants?.length || 87;
  return `
    <div class="segmented glossary-main-tabs" id="glossary-main-tab">
      <button type="button" data-gtab="traits" class="${activeTab === 'traits' ? 'active' : ''}">🌿 形態術語</button>
      <button type="button" data-gtab="dict" class="${activeTab === 'dict' ? 'active' : ''}">📚 英文詞典 (${dictCount.toLocaleString()})</button>
      <button type="button" data-gtab="latin" class="${activeTab === 'latin' ? 'active' : ''}">🏛️ 拉丁詞源 (${latinCount.toLocaleString()})</button>
      <button type="button" data-gtab="mabberley" class="${activeTab === 'mabberley' ? 'active' : ''}">📘 Mabberley (${mabCount.toLocaleString()})</button>
      <button type="button" data-gtab="bible" class="${activeTab === 'bible' ? 'active' : ''}">✝️ 聖經植物 (${bibleCount})</button>
    </div>`;
}

export async function renderGlossaryView(root, params) {
  if (params?.get('tab')) {
    const t = params.get('tab');
    if (t === 'dict' || t === 'traits' || t === 'latin' || t === 'mabberley' || t === 'bible') ui.tab = t;
  }
  if (params?.get('kind') && ui.tab === 'mabberley') {
    ui.mabKind = params.get('kind');
  }
  if (params?.get('organ')) {
    ui.organ = params.get('organ');
    ui.tab = 'traits';
  }
  if (params?.has('q')) {
    const qv = params.get('q') || '';
    if (ui.tab === 'dict') ui.dictQuery = qv;
    else if (ui.tab === 'latin') ui.latinQuery = qv;
    else if (ui.tab === 'mabberley') ui.mabQuery = qv;
    else if (ui.tab === 'bible') ui.bibleQuery = qv;
    else ui.query = qv;
  }

  const dictCount = state.vaultStats?.dictTerms || state.meta?.stats?.dictTerms || 5453;
  const latinCount = state.vaultStats?.latinTerms || state.meta?.stats?.latinTerms || 19842;

  if (ui.tab === 'dict') {
    if (!state.botanicalDict) {
      root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入離線英文植物專用詞典（${dictCount.toLocaleString()} 個術語）…</p></div>`;
    }
    const dict = await getBotanicalDict();
    renderEnglishDictView(root, dict, dictCount, latinCount);
    return;
  }

  if (ui.tab === 'latin') {
    if (!state.latinDict) {
      root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入離線拉丁學名詞源與花語典故（${latinCount.toLocaleString()} 個詞條）…</p></div>`;
    }
    const latinDict = await getLatinDict();
    renderLatinDictView(root, latinDict, dictCount, latinCount);
    return;
  }

  if (ui.tab === 'mabberley') {
    if (!state.mabberley) {
      const mc = state.vaultStats?.mabEntries || 25746;
      root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入《Mabberley's Plant-Book (4th ed.)》世界科屬與命名人詞典（${mc.toLocaleString()} 條）…</p></div>`;
    }
    const mab = await getMabberleyDict();
    renderMabberleyDictView(root, mab, dictCount, latinCount);
    return;
  }

  if (ui.tab === 'bible') {
    if (!state.latinDict) {
      root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入《A Dictionary of Bible Plants》聖經植物詞典（87 種）…</p></div>`;
    }
    const latinDict = await getLatinDict();
    renderBiblePlantsView(root, latinDict, dictCount, latinCount);
    return;
  }

  renderTraitsGlossaryView(root, dictCount, latinCount);
}

// ---------------- Tab 1: Structured Bilingual Trait Glossary ----------------
function renderTraitsGlossaryView(root, dictCount, latinCount) {
  const mask = state.prefs.glossaryMask || 'none';
  const qNorm = normalizeSearch(ui.query);
  const seedOrgans = state.organs.filter((o) => o.id !== 'fern');
  const fernOrgan = state.organs.find((o) => o.id === 'fern');
  const fernCount = state.traits.filter((t) => t.organ === 'fern').length;

  root.innerHTML = `
    <div class="mobile-learn-switch">
      <a href="#/glossary" class="active">📖 術語詞典</a>
      <a href="#/botany">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>
    <div class="page-hero">
      <div>
        <h1>植物用語詞典 · 英文專業字典 · 拉丁詞源</h1>
        <p>可按「器官 → 屬性（含全新 <strong>🌿 蕨類專屬</strong>）」配香港植物實例學習，或切換至 <strong>${dictCount.toLocaleString()} 詞</strong>英文植物詞典／<strong>${latinCount.toLocaleString()} 詞</strong>拉丁詞源字典！</p>
      </div>
      ${renderMainTabSwitcher('traits', dictCount, latinCount)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:center;">
        <div class="search-box" style="flex:1; min-width:220px;">
          <input id="glossary-search" class="search-input" type="search" value="${esc(ui.query)}"
            placeholder="搜尋形態特徵術語（中／英文皆可）… 例如：星狀毛、囊群蓋、網狀脈、stellate、serrate、蒴果" />
          ${ui.query ? `<button type="button" id="glossary-clear" class="search-clear">×</button>` : ''}
        </div>
        <div class="segmented" id="glossary-mask-seg" title="默背自測模式：遮蓋英文或中文，點一下即揭曉">
          <button type="button" data-mask="none" class="${mask === 'none' ? 'active' : ''}">完整顯示</button>
          <button type="button" data-mask="en" class="${mask === 'en' ? 'active' : ''}">遮蓋英文</button>
          <button type="button" data-mask="zh" class="${mask === 'zh' ? 'active' : ''}">遮蓋中文</button>
        </div>
      </div>
    </div>

    <!-- Organ Tabs matching Trait Key structure -->
    <div class="organ-tabs" id="glossary-organ-tabs">
      <button type="button" class="organ-tab special ${ui.organ === 'indumentum' ? 'active' : ''}" data-organ="indumentum">
        ★ 披毛與毛被 (18種)
      </button>
      ${seedOrgans.map((o) => `
        <button type="button" class="organ-tab ${ui.organ === o.id ? 'active' : ''}" data-organ="${o.id}">
          <span>${esc(o.zh)}</span>
          <span style="font-size:0.75rem; opacity:0.8;">${esc(o.en.split(' ')[0])}</span>
        </button>
      `).join('')}
      ${fernOrgan ? `
        <button type="button" class="organ-tab fern-tab ${ui.organ === 'fern' ? 'active' : ''}" data-organ="fern">
          <span>🌿 蕨類專屬</span>
          <span style="font-size:0.74rem; opacity:0.85;">(${fernCount}項)</span>
        </button>` : ''}
    </div>

    <div id="glossary-content">${renderGlossarySections(qNorm, mask)}</div>
  `;

  root.querySelector('#glossary-main-tab').addEventListener('click', (e) => {
    const b = e.target.closest('[data-gtab]');
    if (!b) return;
    ui.tab = b.dataset.gtab;
    renderGlossaryView(root);
  });

  let tmr = null;
  root.querySelector('#glossary-search').addEventListener('input', (e) => {
    ui.query = e.target.value;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      root.querySelector('#glossary-content').innerHTML = renderGlossarySections(normalizeSearch(ui.query), state.prefs.glossaryMask || 'none');
      bindGlossaryCardEvents(root);
    }, 100);
  });

  root.querySelector('#glossary-clear')?.addEventListener('click', () => {
    ui.query = '';
    renderGlossaryView(root);
  });

  root.querySelector('#glossary-organ-tabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-organ]');
    if (!b) return;
    ui.organ = b.dataset.organ;
    ui.query = '';
    renderGlossaryView(root);
  });

  root.querySelector('#glossary-mask-seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mask]');
    if (!b) return;
    state.prefs.glossaryMask = b.dataset.mask;
    saveLocal();
    renderGlossaryView(root);
  });

  bindGlossaryCardEvents(root);
}

// ---------------- Tab 2: Comprehensive Offline Botanical English Dictionary (v3.3.0) ----------------
function renderEnglishDictView(root, dict, dictCount, latinCount) {
  const stats = dict.stats || {};
  const { exact, items, total } = searchDictEntries(dict, ui.dictQuery, ui.dictLimit, ui.dictSource, ui.dictLetter);

  root.innerHTML = `
    <div class="mobile-learn-switch">
      <a href="#/glossary" class="active">📖 術語詞典</a>
      <a href="#/botany">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>
    <div class="page-hero">
      <div>
        <h1>📚 英文植物專用詞典（離線全庫）</h1>
        <p>整合 <strong>The Kew Plant Glossary</strong>（邱園）、<strong>Illustrated Plant Glossary</strong>（CSIRO）、<strong>Botany Illustrated</strong> 及 <strong>Edie (1978) Ferns of Hong Kong</strong> 共 <strong>${(stats.totalTerms || 0).toLocaleString()}</strong> 個權威植物學詞條，睇英文植物誌遇生字即時查閱！</p>
      </div>
      ${renderMainTabSwitcher('dict', dictCount, latinCount)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="dict-page-search" class="search-input" type="search" value="${esc(ui.dictQuery)}"
          placeholder="搜尋英文植物術語、詞根、反義詞或中文特徵名… 如：acuminate, puberulent, caducous, indusium, 星狀毛" autocomplete="off" />
        ${ui.dictQuery ? `<button type="button" id="dict-page-clear" class="search-clear">×</button>` : ''}
      </div>

      <div class="pill-bar" id="dict-src-bar" style="gap:6px;">
        <button type="button" class="pill ${ui.dictSource === 'all' ? 'active' : ''}" data-dsrc="all">全部來源 (${(stats.totalTerms || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.dictSource === 'Kew' ? 'active' : ''}" data-dsrc="Kew">Kew Glossary (${(stats.kewRaw || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.dictSource === 'CSIRO' ? 'active' : ''}" data-dsrc="CSIRO">Illustrated Plant Glossary (${(stats.csiroRaw || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.dictSource === 'BotanyIllus' ? 'active' : ''}" data-dsrc="BotanyIllus">Botany Illustrated (${stats.botanyIllusRaw || 0})</button>
        ${stats.edieFernTerms ? `<button type="button" class="pill ${ui.dictSource === 'Edie1978' ? 'active' : ''}" data-dsrc="Edie1978">🌿 Edie Ferns 1978 (${stats.edieFernTerms})</button>` : ''}
        ${stats.floralDiagramsTerms ? `<button type="button" class="pill ${ui.dictSource === 'FloralDiagrams2022' ? 'active' : ''}" data-dsrc="FloralDiagrams2022">🌸 Floral Diagrams 2022 (${stats.floralDiagramsTerms})</button>` : ''}
        <button type="button" class="pill ${ui.dictSource === 'zh' ? 'active' : ''}" data-dsrc="zh">🈶 附中文對照 (${stats.zhLinked || 0})</button>
      </div>

      <div class="dict-alpha-bar" id="dict-alpha-bar" aria-label="英文字母索引">
        <button type="button" class="dict-alpha-btn ${ui.dictLetter === '' ? 'active' : ''}" data-dlet="">全部</button>
        ${ALPHABET.map((ch) => `<button type="button" class="dict-alpha-btn ${ui.dictLetter === ch ? 'active' : ''}" data-dlet="${ch}">${ch}</button>`).join('')}
      </div>
    </div>

    <div class="stats-strip" style="margin-bottom:10px;">
      <span>
        ${ui.dictQuery
          ? `搜尋「<strong>${esc(ui.dictQuery)}</strong>」找到 <strong>${total.toLocaleString()}</strong> 個植物術語`
          : `共 <strong>${total.toLocaleString()}</strong> 個詞條${ui.dictLetter ? `（字首 ${ui.dictLetter}）` : ''} · 提示：喺任何植物詳情頁雙擊英文詞或開啟「📖 點詞查字典」即可隨點隨查！`}
      </span>
    </div>

    <div id="dict-page-list" style="display:grid; gap:10px;">
      ${(!exact && !items.length) ? `
        <div class="empty-state">
          目前條件下搵唔到「${esc(ui.dictQuery)}」相關詞條。<br/>
          <span style="font-size:0.82rem; color:var(--ink-3);">可試下清除字母篩選，或改往拉丁詞源字典查詢植物學名。</span><br/><br/>
          ${ui.dictQuery ? `<a href="#/glossary?tab=latin&q=${encodeURIComponent(ui.dictQuery)}" class="btn btn-soft">🏛️ 改於拉丁詞源字典搜尋「${esc(ui.dictQuery)}」→</a>` : ''}
        </div>
      ` : `
        ${exact ? `
          <div style="font-size:0.8rem; font-weight:700; color:var(--primary);">🎯 精準匹配：</div>
          ${renderDictEntryCard(exact)}
        ` : ''}
        ${items.map((e) => renderDictEntryCard(e)).join('')}
        ${total > (items.length + (exact ? 1 : 0)) ? `
          <div class="load-more-wrap">
            <button type="button" id="dict-load-more" class="btn btn-soft">載入更多（剩餘 ${(total - items.length - (exact ? 1 : 0)).toLocaleString()} 條）</button>
          </div>` : ''}
      `}
    </div>
  `;

  root.querySelector('#glossary-main-tab').addEventListener('click', (e) => {
    const b = e.target.closest('[data-gtab]');
    if (!b) return;
    ui.tab = b.dataset.gtab;
    renderGlossaryView(root);
  });

  const inp = root.querySelector('#dict-page-search');
  let tmr = null;
  inp.addEventListener('input', (e) => {
    ui.dictQuery = e.target.value;
    ui.dictLimit = 60;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderEnglishDictView(root, dict, dictCount, latinCount);
      const nextInp = root.querySelector('#dict-page-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#dict-page-clear')?.addEventListener('click', () => {
    ui.dictQuery = '';
    ui.dictLimit = 60;
    renderEnglishDictView(root, dict, dictCount, latinCount);
    root.querySelector('#dict-page-search')?.focus();
  });

  root.querySelector('#dict-src-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-dsrc]');
    if (!b) return;
    ui.dictSource = b.dataset.dsrc;
    ui.dictLimit = 60;
    renderEnglishDictView(root, dict, dictCount, latinCount);
  });

  root.querySelector('#dict-alpha-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-dlet]');
    if (!b) return;
    ui.dictLetter = b.dataset.dlet;
    ui.dictQuery = '';
    ui.dictLimit = 60;
    renderEnglishDictView(root, dict, dictCount, latinCount);
  });

  root.querySelector('#dict-load-more')?.addEventListener('click', () => {
    ui.dictLimit += 80;
    renderEnglishDictView(root, dict, dictCount, latinCount);
  });

  root.querySelectorAll('[data-dict-jump]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.dictQuery = btn.dataset.dictJump;
      ui.dictLetter = '';
      ui.dictSource = 'all';
      ui.dictLimit = 60;
      renderEnglishDictView(root, dict, dictCount, latinCount);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  });
}

// ---------------- Tab 3: Offline Botanical Latin Etymology & Flower Lore Dictionary (v3.4.0) ----------------
function renderLatinDictView(root, latinDict, dictCount, latinCount) {
  const stats = latinDict.stats || {};
  const bySrc = stats.bySource || {};
  const { exact, items, loreHits, total, isLoreOnly } = searchLatinEntries(
    latinDict,
    ui.latinQuery,
    ui.latinLimit,
    ui.latinSource,
    ui.latinLetter
  );

  root.innerHTML = `
    <div class="mobile-learn-switch">
      <a href="#/glossary" class="active">📖 術語詞典</a>
      <a href="#/botany">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>
    <div class="page-hero">
      <div>
        <h1>🏛️ 拉丁學名詞源與花語典故字典（離線全庫）</h1>
        <p>整合 <strong>The Names of Plants</strong>、<strong>Plant Names Simplified</strong>、<strong>A Portable Latin for Gardeners</strong> 及 <strong>The Complete Language of Flowers</strong>，收錄 <strong>${(stats.totalTerms || 0).toLocaleString()}</strong> 個拉丁學名詞源 ＋ <strong>${(stats.totalLore || 0).toLocaleString()}</strong> 條花語典故！</p>
      </div>
      ${renderMainTabSwitcher('latin', dictCount, latinCount)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="latin-page-search" class="search-input" type="search" value="${esc(ui.latinQuery)}"
          placeholder="搜尋拉丁屬名、種加詞、字根、發音、詞源意思或花語… 如：Ficus, microcarpa, sinensis, Nephrolepis, hongkongensis, kidney" autocomplete="off" />
        ${ui.latinQuery ? `<button type="button" id="latin-page-clear" class="search-clear">×</button>` : ''}
      </div>

      <div class="pill-bar" id="latin-src-bar" style="gap:6px;">
        <button type="button" class="pill ${ui.latinSource === 'all' ? 'active' : ''}" data-lsrc="all">全部拉丁詞源 (${(stats.totalTerms || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.latinSource === 'Gledhill' ? 'active' : ''}" data-lsrc="Gledhill">Names of Plants (${(bySrc.Gledhill || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.latinSource === 'JohnsonSmith' ? 'active' : ''}" data-lsrc="JohnsonSmith">Plant Names Simplified (${(bySrc.JohnsonSmith || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.latinSource === 'Harrison' ? 'active' : ''}" data-lsrc="Harrison">Latin for Gardeners (${(bySrc.Harrison || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.latinSource === 'Dietz' ? 'active' : ''}" data-lsrc="Dietz">🌸 花語與典故 (${(stats.totalLore || 0).toLocaleString()})</button>
      </div>

      <div class="dict-alpha-bar" id="latin-alpha-bar" aria-label="拉丁字母索引">
        <button type="button" class="dict-alpha-btn ${ui.latinLetter === '' ? 'active' : ''}" data-llet="">全部</button>
        ${ALPHABET.map((ch) => `<button type="button" class="dict-alpha-btn ${ui.latinLetter === ch ? 'active' : ''}" data-llet="${ch}">${ch}</button>`).join('')}
      </div>
    </div>

    <div class="stats-strip" style="margin-bottom:10px;">
      <span>
        ${ui.latinQuery
          ? `搜尋「<strong>${esc(ui.latinQuery)}</strong>」找到 <strong>${total.toLocaleString()}</strong> 條${isLoreOnly ? '花語典故' : '拉丁詞源'}${!isLoreOnly && loreHits.length ? `（另含 ${loreHits.length} 條花語典故）` : ''}`
          : `共 <strong>${total.toLocaleString()}</strong> 條${isLoreOnly ? '花語典故（The Complete Language of Flowers）' : '拉丁詞源'}${ui.latinLetter ? `（字首 ${ui.latinLetter}）` : ''} · 每個科、屬、種詳情頁均已自動拆解學名詞源！`}
      </span>
    </div>

    <div id="latin-page-list" style="display:grid; gap:10px;">
      ${isLoreOnly ? (
        !loreHits.length
          ? `<div class="empty-state">花語典故庫暫無與「${esc(ui.latinQuery)}」相符的條目。</div>`
          : `
            ${loreHits.map((x) => renderFlowerLoreCard(x)).join('')}
            ${total > loreHits.length ? `
              <div class="load-more-wrap">
                <button type="button" id="latin-load-more" class="btn btn-soft">載入更多花語（剩餘 ${(total - loreHits.length).toLocaleString()} 條）</button>
              </div>` : ''}`
      ) : (!exact && !items.length && !loreHits.length) ? `
        <div class="empty-state">
          4 本拉丁參考書暫無「${esc(ui.latinQuery)}」的直接詞條。<br/>
          <span style="font-size:0.82rem; color:var(--ink-3);">可試下清除字母篩選，或輸入較短字根（如 <code>phyll</code>、<code>carp</code>、<code>flor</code>、<code>sinen</code>）。</span>
        </div>
      ` : `
        ${exact ? `
          <div style="font-size:0.8rem; font-weight:700; color:var(--primary);">🎯 精準詞源匹配：</div>
          ${renderLatinEntryCard(exact)}
        ` : ''}
        ${loreHits.length ? `
          <div style="font-size:0.8rem; font-weight:700; color:var(--primary); margin-top:4px;">🌸 對應花語與文化典故（The Complete Language of Flowers）：</div>
          ${loreHits.map((x) => renderFlowerLoreCard(x)).join('')}
        ` : ''}
        ${items.map((e) => renderLatinEntryCard(e)).join('')}
        ${total > (items.length + (exact ? 1 : 0)) ? `
          <div class="load-more-wrap">
            <button type="button" id="latin-load-more" class="btn btn-soft">載入更多（剩餘 ${(total - items.length - (exact ? 1 : 0)).toLocaleString()} 條）</button>
          </div>` : ''}
      `}
    </div>
  `;

  root.querySelector('#glossary-main-tab').addEventListener('click', (e) => {
    const b = e.target.closest('[data-gtab]');
    if (!b) return;
    ui.tab = b.dataset.gtab;
    renderGlossaryView(root);
  });

  const inp = root.querySelector('#latin-page-search');
  let tmr = null;
  inp.addEventListener('input', (e) => {
    ui.latinQuery = e.target.value;
    ui.latinLimit = 60;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderLatinDictView(root, latinDict, dictCount, latinCount);
      const nextInp = root.querySelector('#latin-page-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#latin-page-clear')?.addEventListener('click', () => {
    ui.latinQuery = '';
    ui.latinLimit = 60;
    renderLatinDictView(root, latinDict, dictCount, latinCount);
    root.querySelector('#latin-page-search')?.focus();
  });

  root.querySelector('#latin-src-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-lsrc]');
    if (!b) return;
    ui.latinSource = b.dataset.lsrc;
    ui.latinLimit = 60;
    renderLatinDictView(root, latinDict, dictCount, latinCount);
  });

  root.querySelector('#latin-alpha-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-llet]');
    if (!b) return;
    ui.latinLetter = b.dataset.llet;
    ui.latinQuery = '';
    ui.latinLimit = 60;
    renderLatinDictView(root, latinDict, dictCount, latinCount);
  });

  root.querySelector('#latin-load-more')?.addEventListener('click', () => {
    ui.latinLimit += 80;
    renderLatinDictView(root, latinDict, dictCount, latinCount);
  });
}

// ---------------- Tab 4: Mabberley's Plant-Book (4th ed.) World Flora & Author Dictionary (v3.8.0) ----------------
function renderMabberleyDictView(root, mab, dictCount, latinCount) {
  if (!mab) {
    root.innerHTML = `<div class="empty-state">暫未能載入 Mabberley 科屬詞典。</div>`;
    return;
  }
  const st = mab.stats || {};
  const { exact, items, authorHits, total, mode } = searchMabberleyEntries(
    mab,
    ui.mabQuery,
    ui.mabLimit,
    ui.mabKind,
    ui.mabLetter
  );

  root.innerHTML = `
    <div class="mobile-learn-switch">
      <a href="#/glossary" class="active">📖 術語詞典</a>
      <a href="#/botany">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>
    <div class="page-hero">
      <div>
        <h1>📘 Mabberley's Plant-Book（4th ed.）科屬與命名人詞典</h1>
        <p>完整收錄 <strong>${(st.totalEntries || 0).toLocaleString()}</strong> 條世界維管植物拉丁科（${st.families || 0}）、屬（${(st.genera || 0).toLocaleString()}）、異名（${(st.synonyms || 0).toLocaleString()}）與俗名（${(st.common || 0).toLocaleString()}），另附 <strong>${(st.authors || 0).toLocaleString()}</strong> 位植物命名人縮寫及 <strong>${st.abbrevs || 0}</strong> 條縮寫對照！</p>
      </div>
      ${renderMainTabSwitcher('mabberley', dictCount, latinCount)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="mab-page-search" class="search-input" type="search" value="${esc(ui.mabQuery)}"
          placeholder="${ui.mabKind === 'authors'
            ? '搜尋植物命名人縮寫或全名… 如：Merr., L.f., Benth., Hook.f., Hance, Aiton, Hassk.'
            : ui.mabKind === 'abbrevs'
              ? '搜尋書中英文縮寫… 如：cosmop., dioec., fls, fr., Mal., Indomal., ed.'
              : '搜尋拉丁科名、屬名、異名 (=)、英文俗名或命名人縮寫… 如：Sapindaceae, Ficus, Fadyenia, Adoxa, banyan, Merr.'}" autocomplete="off" />
        ${ui.mabQuery ? `<button type="button" id="mab-page-clear" class="search-clear">×</button>` : ''}
      </div>

      <div class="pill-bar" id="mab-kind-bar" style="gap:6px;">
        <button type="button" class="pill ${ui.mabKind === 'all' ? 'active' : ''}" data-mkind="all">全部條目 (${(st.totalEntries || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.mabKind === 'f' ? 'active' : ''}" data-mkind="f">拉丁科 (${st.families || 0})</button>
        <button type="button" class="pill ${ui.mabKind === 'g' ? 'active' : ''}" data-mkind="g">拉丁屬 (${(st.genera || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.mabKind === 's' ? 'active' : ''}" data-mkind="s">＝ 異名對照 (${(st.synonyms || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.mabKind === 'c' ? 'active' : ''}" data-mkind="c">俗名／商業名 (${(st.common || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.mabKind === 'authors' ? 'active' : ''}" data-mkind="authors">👤 命名人縮寫 (${(st.authors || 0).toLocaleString()})</button>
        <button type="button" class="pill ${ui.mabKind === 'abbrevs' ? 'active' : ''}" data-mkind="abbrevs">🔤 書中縮寫 (${st.abbrevs || 0})</button>
      </div>

      <div class="dict-alpha-bar" id="mab-alpha-bar" aria-label="字母索引">
        <button type="button" class="dict-alpha-btn ${ui.mabLetter === '' ? 'active' : ''}" data-mlet="">全部</button>
        ${ALPHABET.map((ch) => `<button type="button" class="dict-alpha-btn ${ui.mabLetter === ch ? 'active' : ''}" data-mlet="${ch}">${ch}</button>`).join('')}
      </div>
    </div>

    <div class="stats-strip" style="margin-bottom:10px;">
      <span>
        ${ui.mabQuery
          ? `搜尋「<strong>${esc(ui.mabQuery)}</strong>」找到 <strong>${total.toLocaleString()}</strong> 項結果`
          : `共 <strong>${total.toLocaleString()}</strong> 項${ui.mabLetter ? `（字首 ${ui.mabLetter}）` : ''} · 來源：<em>Mabberley's Plant-Book</em>（4th ed., Cambridge Univ. Press, 2017）`}
      </span>
    </div>

    <div style="display:grid; gap:10px;">
      ${mode === 'authors' ? (
        !items.length
          ? `<div class="empty-state">命名人縮寫表暫無「${esc(ui.mabQuery)}」的紀錄。</div>`
          : `${items.map((a) => renderMabberleyAuthorCard(a)).join('')}
             ${total > items.length ? `<div class="load-more-wrap"><button type="button" id="mab-load-more" class="btn btn-soft">載入更多命名人（剩餘 ${(total - items.length).toLocaleString()} 位）</button></div>` : ''}`
      ) : mode === 'abbrevs' ? (
        !items.length
          ? `<div class="empty-state">書中縮寫表暫無「${esc(ui.mabQuery)}」的紀錄。</div>`
          : `${items.map((ab) => renderMabberleyAbbrevCard(ab)).join('')}
             ${total > items.length ? `<div class="load-more-wrap"><button type="button" id="mab-load-more" class="btn btn-soft">載入更多縮寫（剩餘 ${(total - items.length).toLocaleString()} 條）</button></div>` : ''}`
      ) : (!exact && !items.length && !authorHits.length) ? `
        <div class="empty-state">
          Mabberley's Plant-Book 暫無「${esc(ui.mabQuery)}」的直接條目。<br/>
          <span style="font-size:0.82rem; color:var(--ink-3);">可試下清除字母／類別篩選，或切換至「🏛️ 拉丁詞源」查閱種加詞字根！</span>
        </div>
      ` : `
        ${exact ? `<div style="font-size:0.8rem; font-weight:700; color:var(--primary);">🎯 精準科屬／條目匹配：</div>${renderMabberleyEntryCard(exact)}` : ''}
        ${authorHits.length ? `<div style="font-size:0.8rem; font-weight:700; color:var(--primary); margin-top:4px;">👤 匹配植物命名人縮寫（Mabberley Authors）：</div>${authorHits.map((a) => renderMabberleyAuthorCard(a)).join('')}` : ''}
        ${items.map((e) => renderMabberleyEntryCard(e)).join('')}
        ${total > (items.length + (exact ? 1 : 0)) ? `
          <div class="load-more-wrap">
            <button type="button" id="mab-load-more" class="btn btn-soft">載入更多（剩餘 ${(total - items.length - (exact ? 1 : 0)).toLocaleString()} 條）</button>
          </div>` : ''}
      `}
    </div>
  `;

  root.querySelector('#glossary-main-tab').addEventListener('click', (e) => {
    const b = e.target.closest('[data-gtab]');
    if (!b) return;
    ui.tab = b.dataset.gtab;
    renderGlossaryView(root);
  });

  const inp = root.querySelector('#mab-page-search');
  let tmr = null;
  inp.addEventListener('input', (e) => {
    ui.mabQuery = e.target.value;
    ui.mabLimit = 60;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderMabberleyDictView(root, mab, dictCount, latinCount);
      const nextInp = root.querySelector('#mab-page-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#mab-page-clear')?.addEventListener('click', () => {
    ui.mabQuery = '';
    ui.mabLimit = 60;
    renderMabberleyDictView(root, mab, dictCount, latinCount);
    root.querySelector('#mab-page-search')?.focus();
  });

  root.querySelector('#mab-kind-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mkind]');
    if (!b) return;
    ui.mabKind = b.dataset.mkind;
    ui.mabLimit = 60;
    renderMabberleyDictView(root, mab, dictCount, latinCount);
  });

  root.querySelector('#mab-alpha-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mlet]');
    if (!b) return;
    ui.mabLetter = b.dataset.mlet;
    ui.mabQuery = '';
    ui.mabLimit = 60;
    renderMabberleyDictView(root, mab, dictCount, latinCount);
  });

  root.querySelector('#mab-load-more')?.addEventListener('click', () => {
    ui.mabLimit += 80;
    renderMabberleyDictView(root, mab, dictCount, latinCount);
  });

  root.querySelectorAll('[data-dict-jump]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.mabQuery = btn.dataset.dictJump;
      ui.mabLetter = '';
      ui.mabKind = 'all';
      ui.mabLimit = 60;
      renderMabberleyDictView(root, mab, dictCount, latinCount);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  });
}

// ---------------- Tab 5: A Dictionary of Bible Plants (Musselman, 2012 — v3.9.0) ----------------
function renderBiblePlantsView(root, latinDict, dictCount, latinCount) {
  const all = latinDict?.biblePlants || [];
  const localCnt = all.filter((e) => (e._localLinks || []).length > 0).length;
  const otCnt = all.filter((e) => (e.tst || []).includes('OT')).length;
  const ntCnt = all.filter((e) => (e.tst || []).includes('NT')).length;
  const { items, total } = searchBiblePlants(all, ui.bibleQuery, 100, ui.bibleFilter, ui.bibleLetter);

  root.innerHTML = `
    <div class="mobile-learn-switch">
      <a href="#/glossary" class="active">📖 術語詞典</a>
      <a href="#/botany">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>
    <div class="page-hero">
      <div>
        <h1>✝️ 聖經植物詞典（<em>A Dictionary of Bible Plants</em>）</h1>
        <p>完整收錄 Lytton John Musselman 原著（Cambridge Univ. Press, 2012）全書 <strong>${all.length}</strong> 種聖經植物、希伯來／希臘語原詞考據與聖經經文引用；支援英文名、中文名（如「無花果」「石榴」「沉香」）、拉丁學名及經卷搜尋，雙擊英文詞亦可即時查詞典！</p>
      </div>
      ${renderMainTabSwitcher('bible', dictCount, latinCount)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="bible-page-search" class="search-input" type="search" value="${esc(ui.bibleQuery)}"
          placeholder="搜尋聖經植物英文名、中文名、拉丁學名或經卷… 如：Fig, Acacia, 石榴, 無花果, 沉香, Song of Solomon, Isaiah" autocomplete="off" />
        ${ui.bibleQuery ? `<button type="button" id="bible-page-clear" class="search-clear">×</button>` : ''}
      </div>

      <div class="pill-bar" id="bible-filter-bar" style="gap:6px;">
        <button type="button" class="pill ${ui.bibleFilter === 'all' ? 'active' : ''}" data-bflt="all">全部聖經植物 (${all.length})</button>
        <button type="button" class="pill ${ui.bibleFilter === 'local' ? 'active' : ''}" data-bflt="local">🌿 本 App 已有對應植物 (${localCnt})</button>
        <button type="button" class="pill ${ui.bibleFilter === 'OT' ? 'active' : ''}" data-bflt="OT">📜 舊約 OT (${otCnt})</button>
        <button type="button" class="pill ${ui.bibleFilter === 'NT' ? 'active' : ''}" data-bflt="NT">✝️ 新約 NT (${ntCnt})</button>
      </div>

      <div class="dict-alpha-bar" id="bible-alpha-bar" aria-label="英文字母索引">
        <button type="button" class="dict-alpha-btn ${ui.bibleLetter === '' ? 'active' : ''}" data-blet="">全部</button>
        ${ALPHABET.map((ch) => `<button type="button" class="dict-alpha-btn ${ui.bibleLetter === ch ? 'active' : ''}" data-blet="${ch}">${ch}</button>`).join('')}
      </div>
    </div>

    <div class="stats-strip" style="margin-bottom:10px;">
      <span>
        ${ui.bibleQuery
          ? `搜尋「<strong>${esc(ui.bibleQuery)}</strong>」找到 <strong>${total}</strong> 種聖經植物`
          : `共 <strong>${total}</strong> 種聖經植物${ui.bibleLetter ? `（字首 ${ui.bibleLetter}）` : ''} · 雙擊英文內文任何單字可即時查離線植物詞典`}
      </span>
    </div>

    <div id="bible-page-list" style="display:grid; gap:10px;">
      ${!items.length
        ? `<div class="empty-state">暫無與「${esc(ui.bibleQuery)}」相符的聖經植物。可試清除篩選條件或輸入英文／拉丁學名。</div>`
        : items.map((e) => renderBiblePlantCard(e)).join('')}
    </div>
  `;

  root.querySelector('#glossary-main-tab').addEventListener('click', (e) => {
    const b = e.target.closest('[data-gtab]');
    if (!b) return;
    ui.tab = b.dataset.gtab;
    renderGlossaryView(root);
  });

  const inp = root.querySelector('#bible-page-search');
  let tmr = null;
  inp.addEventListener('input', (e) => {
    ui.bibleQuery = e.target.value;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderBiblePlantsView(root, latinDict, dictCount, latinCount);
      const nextInp = root.querySelector('#bible-page-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#bible-page-clear')?.addEventListener('click', () => {
    ui.bibleQuery = '';
    renderBiblePlantsView(root, latinDict, dictCount, latinCount);
    root.querySelector('#bible-page-search')?.focus();
  });

  root.querySelector('#bible-filter-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-bflt]');
    if (!b) return;
    ui.bibleFilter = b.dataset.bflt;
    renderBiblePlantsView(root, latinDict, dictCount, latinCount);
  });

  root.querySelector('#bible-alpha-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-blet]');
    if (!b) return;
    ui.bibleLetter = b.dataset.blet;
    ui.bibleQuery = '';
    renderBiblePlantsView(root, latinDict, dictCount, latinCount);
  });

  root.querySelectorAll('[data-dict-jump]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.bibleQuery = btn.dataset.dictJump;
      ui.bibleLetter = '';
      ui.bibleFilter = 'all';
      renderBiblePlantsView(root, latinDict, dictCount, latinCount);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  });

  root.querySelectorAll('.bible-text-en').forEach((el) => {
    el.addEventListener('dblclick', (ev) => {
      if (ev.target.closest('a, button')) return;
      const w = (window.getSelection?.()?.toString?.() || '').trim().replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
      if (w && /^[A-Za-z][A-Za-z\-]{1,35}$/.test(w)) openDictModal(w, { mode: 'en' });
    });
  });
}

function bindGlossaryCardEvents(root) {
  root.querySelectorAll('.masked-text').forEach((el) => {
    el.addEventListener('click', () => el.classList.toggle('revealed'));
  });
}

function renderGlossarySections(qNorm, mask) {
  if (qNorm) {
    const pool = [...state.indumentum, ...state.traits.filter((t) => !t.indKey)];
    const hits = pool.filter((t) =>
      normalizeSearch(`${t.zh} ${t.zhAlt} ${t.en} ${t.enVar} ${t.defZh} ${t.tip}`).includes(qNorm)
    );
    if (!hits.length) {
      return `
        <div class="empty-state">
          形態特徵庫暫無與「${esc(ui.query)}」相關的條目。<br/><br/>
          <div style="display:flex; justify-content:center; gap:8px; flex-wrap:wrap;">
            <a href="#/glossary?tab=dict&q=${encodeURIComponent(ui.query)}" class="btn btn-primary">📚 於英文植物詞典搜尋「${esc(ui.query)}」→</a>
            <a href="#/glossary?tab=latin&q=${encodeURIComponent(ui.query)}" class="btn btn-soft">🏛️ 於拉丁詞源字典搜尋「${esc(ui.query)}」→</a>
          </div>
        </div>`;
    }
    return `<div class="glossary-grid">${hits.map((t) => renderGlossaryCard(t, mask)).join('')}</div>`;
  }

  if (ui.organ === 'indumentum') {
    return `
      <div style="margin-bottom:10px; font-size:0.88rem; color:var(--ink-2);">
        植物毛被（Indumentum）係辨認香港植物科屬嘅極重要線索。點擊任一術語嘅植物例子可直接睇中英左右對照，或一鍵跳去特徵篩選查全港物種。
      </div>
      <div class="glossary-grid">
        ${state.indumentum.map((t) => renderGlossaryCard(t, mask)).join('')}
      </div>`;
  }

  const groups = state.groups.filter((g) => g.organ === ui.organ);
  const intro = ui.organ === 'fern'
    ? `<div class="fern-scope-banner" style="margin-bottom:14px;"><strong>🌿 香港蕨類專屬術語庫</strong>：按生境、根狀莖鱗片、葉片羽裂二型性、葉脈葉柄、孢子囊群與囊群蓋分類，全部配以香港 KFBG 2003 真實蕨類例子與野外辨識貼士！</div>`
    : '';
  return intro + groups.map((g) => {
    const items = state.traits.filter((t) => t.group === g.id);
    if (!items.length) return '';
    return `
      <section style="margin-bottom:22px;">
        <div class="trait-group-head" style="margin-bottom:10px; border-bottom:1.5px solid var(--border); padding-bottom:6px;">
          <h2 style="margin:0; font-size:1.1rem; color:var(--primary);">${esc(g.zh)}</h2>
          <span class="trait-group-en">${esc(g.en)} · ${items.length} 個術語</span>
        </div>
        <div class="glossary-grid">
          ${items.map((t) => renderGlossaryCard(t, mask)).join('')}
        </div>
      </section>`;
  }).join('');
}

function renderGlossaryCard(t, mask) {
  const zhCls = mask === 'zh' ? 'masked-text' : '';
  const enCls = mask === 'en' ? 'masked-text' : '';

  const directFams = (t.directFamilies || [])
    .slice(0, 3)
    .map((fid) => state.famById.get(fid))
    .filter(Boolean);
  const examples = (t.examples || []).slice(0, 3);

  return `
    <article class="glossary-card">
      <div class="glossary-top">
        <div class="glossary-svg-box">${traitSvg(t.svg, 'w100')}</div>
        <div style="flex:1; min-width:0;">
          <div style="font-size:1.05rem; font-weight:800; color:var(--ink);">
            <span class="${zhCls}" title="${mask === 'zh' ? '按此揭曉中文' : ''}">${esc(t.zh)}</span>
          </div>
          <div class="sci-name" style="font-size:0.95rem; color:var(--primary); font-weight:600; margin-top:2px;">
            <span class="${enCls}" title="${mask === 'en' ? '按此揭曉英文' : ''}">${esc(t.en)}</span>
          </div>
          ${t.enVar ? `<div style="font-size:0.76rem; color:var(--ink-3); margin-top:2px;"><span class="${enCls}">${esc(t.enVar)}</span></div>` : ''}
        </div>
      </div>

      <p style="margin:0; font-size:0.87rem; color:var(--ink);">${esc(t.defZh)}</p>
      ${t.tip ? `<p style="margin:0; font-size:0.82rem; color:var(--ochre); font-weight:600;">🥾 ${esc(t.tip)}</p>` : ''}

      ${directFams.length ? `
        <div style="display:flex; flex-wrap:wrap; gap:5px; align-items:center;">
          <span style="font-size:0.75rem; color:var(--ink-3); font-weight:700;">典型科：</span>
          ${directFams.map((f) => `<a href="${taxonUrl('family', f.id, t.id)}" class="badge badge-direct">${esc(taxonDisplayZh(f) || f.sci)} ${esc(f.sci)}</a>`).join('')}
        </div>` : ''}

      ${examples.length ? `
        <div class="snippet-box">
          <div style="font-size:0.75rem; font-weight:700; color:var(--primary);">🌿 香港植物實例：</div>
          ${examples.map((ex) => `
            <div style="border-top:1px solid var(--border); padding-top:5px; margin-top:3px;">
              <a href="${taxonUrl('species', ex.id, t.id)}" style="font-weight:700; font-size:0.84rem;">
                ${esc(ex.zh || ex.sci)} <span class="sci-name" style="font-weight:400;">${esc(ex.sci)}</span>
              </a>
              ${ex.enSnip ? `<div class="snippet-en" style="font-size:0.77rem;">EN: ${esc(ex.enSnip)}</div>` : ''}
              ${ex.zhSnip ? `<div class="snippet-zh" style="font-size:0.78rem;">ZH: ${esc(ex.zhSnip)}</div>` : ''}
            </div>`).join('')}
        </div>` : ''}

      <div style="margin-top:auto; padding-top:6px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
        <span style="font-size:0.78rem; color:var(--ink-3);">香港 ${t.hkFamilyCount} 科 · ${t.hkGenusCount} 屬 · ${t.hkSpeciesCount} 種</span>
        <a href="#/traits?sel=${encodeURIComponent(t.id)}&organ=${t.organ}" class="btn btn-sm btn-soft">查看全部 ${t.hkSpeciesCount} 種 →</a>
      </div>
    </article>`;
}
