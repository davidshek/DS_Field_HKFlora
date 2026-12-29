/**
 * View 1: Hong Kong Flora Taxonomy Browser & Universal Search (v3.0.0)
 * Phase 3 Upgraded:
 * - Flowering AND Fruiting month quick pills + dropdowns (🌸 本月開花 / 全部花期 + 🍒 本月結果 / 全部果期)
 * - Dedicated "🔄 APG IV 對比" tab comparing all 263 HK FOHK families vs APG IV / PPG I with 1-click drilldown
 * - Search supports APG IV family names (EN & ZH) directly!
 */
import {
  esc,
  getAllTagStats,
  getApg4Map,
  getEffectivePhotoRecord,
  getInsectById,
  getInsectHostTaxa,
  getTaxonTags,
  isBookmarked,
  isInCompare,
  isKnown,
  isSeen,
  PHOTO_SHOTS,
  saveLocal,
  searchInsects,
  state,
  taxonDisplayZh,
  toggleCompare,
} from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { navigate, taxonUrl } from '../router.js';
import { openTagModal } from '../tagModal.js';
import { isVaultUnlocked } from '../vault.js';

const ui = {
  query: '',
  rank: 'species',   // 'family' | 'genus' | 'species' | 'apg4'
  src: 'all',        // 'all' | 'both' | 'hk' | 'sz'
  native: 'all',     // 'all' | '原生' | '外來'
  coreOnly: false,
  protectedOnly: false,
  fernOnly: false,
  twFernOnly: false,
  knownOnly: false,
  poisonOnly: false,
  herbOnly: false,
  hostOnly: false,
  butterflyOnly: false,
  insectId: null,    // v3.18.0: Reverse lookup host plants for a specific AFCD insect ID (vault-only)
  classicBook: '',   // '' | 'any' | '1861' | '1912' | '1978' (v3.13.0, vault-only)
  flowerMonth: 0,    // 0 = all, 1..12
  fruitMonth: 0,     // 0 = all, 1..12
  apgFilter: '',     // Exact APG IV family filter when drilled down from comparison table
  selectedTags: [],  // Custom user tag filters (v3.1.0)
  apgTableFilter: 'changed', // 'changed' | 'all' | 'split' | 'merged' | 'APG IV' | 'PPG I' | 'gymno'
  limit: 60,
};

function srcBadge(src, isHK) {
  if (src === 'both') return `<span class="badge badge-both">中英對照</span>`;
  if (src === 'kfbg') return `<span class="badge badge-fern">🌿 香港蕨類誌</span>`;
  if (src === 'hktree') return `<span class="badge badge-native">🌳 觀賞樹木彙編</span>`;
  if (src === 'hkomni') return `<span class="badge badge-native">🪵 樹木彙編</span>`;
  if (src === 'poison') return `<span class="badge badge-poison">☠️ 毒理圖鑑</span>`;
  if (src === 'hkherb') return `<span class="badge badge-herb">🌿 香港中草藥</span>`;
  if (src === 'twfern') return `<span class="badge badge-twfern">🇹🇼 台灣蕨類圖鑑</span>`;
  if (src === 'cn') return `<span class="badge badge-sz">🇨🇳 全國科屬</span>`;
  if (isHK) return `<span class="badge badge-hk">僅香港英誌</span>`;
  return `<span class="badge badge-sz">僅深圳中誌</span>`;
}

export async function renderBrowseView(root, params) {
  if (params) {
    if (params.get('rank')) {
      ui.rank = params.get('rank');
      ui.apgFilter = '';
    }
    if (params.get('apg')) {
      ui.rank = 'species';
      ui.apgFilter = params.get('apg');
      ui.query = '';
    }
    if (params.get('tag')) {
      const t = params.get('tag').trim();
      if (t) {
        ui.selectedTags = [t];
        ui.apgFilter = '';
        ui.query = '';
        // Auto-select the rank that actually contains items with this tag
        const st = getAllTagStats().find((x) => x.tag === t);
        if (st) {
          if (ui.rank === 'apg4') ui.rank = 'species';
          const curHas = (ui.rank === 'species' && st.speciesCount > 0)
            || (ui.rank === 'genus' && st.genusCount > 0)
            || (ui.rank === 'family' && st.familyCount > 0);
          if (!curHas) {
            if (st.speciesCount > 0) ui.rank = 'species';
            else if (st.genusCount > 0) ui.rank = 'genus';
            else if (st.familyCount > 0) ui.rank = 'family';
          }
        }
      }
    }
    if (params.get('q')) {
      ui.query = params.get('q');
    }
    if (params.get('poison') === '1' && isVaultUnlocked()) {
      ui.rank = 'species';
      ui.poisonOnly = true;
    }
    if (params.get('herb') === '1' && isVaultUnlocked()) {
      ui.rank = 'species';
      ui.herbOnly = true;
    }
    if (params.get('twfern') === '1' && isVaultUnlocked()) {
      ui.rank = 'species';
      ui.twFernOnly = true;
    }
    if (params.get('host') === '1' && isVaultUnlocked()) {
      if (ui.rank === 'apg4' || ui.rank === 'family') ui.rank = 'species';
      ui.hostOnly = true;
      ui.butterflyOnly = false;
      ui.insectId = null;
      ui.query = '';
      ui.apgFilter = '';
    }
    if (params.get('butterfly') === '1' && isVaultUnlocked()) {
      ui.rank = 'species';
      ui.butterflyOnly = true;
      ui.hostOnly = false;
      ui.insectId = null;
      ui.query = '';
      ui.apgFilter = '';
    }
    if (params.get('insect') != null && params.get('insect') !== '' && isVaultUnlocked()) {
      const iid = Number(params.get('insect'));
      if (Number.isInteger(iid) && iid >= 0 && getInsectById(iid)) {
        ui.insectId = iid;
        ui.query = '';
        ui.apgFilter = '';
        const ht = getInsectHostTaxa(iid);
        ui.rank = ht.species.length ? 'species' : (ht.genera.length ? 'genus' : 'species');
      }
    }
    if (params.get('classic') && isVaultUnlocked()) {
      const c = params.get('classic').trim();
      if (['any', '1861', '1912', '1978'].includes(c)) ui.classicBook = c;
    }
  }

  const curMonth = new Date().getMonth() + 1;
  const stats = state.meta?.stats || {};
  const coreFamCount = state.families.filter((f) => f.hk && f.core).length;
  const coreGenCount = state.genera.filter((g) => g.hk && g.core).length;
  const unlocked = isVaultUnlocked();
  const rankPool = ui.rank === 'family' ? state.families : (ui.rank === 'genus' ? state.genera : state.species);
  const clsCntAny = unlocked ? rankPool.filter((x) => x.clsAny).length : 0;
  const clsCnt1861 = unlocked ? rankPool.filter((x) => x.cls1861).length : 0;
  const clsCnt1912 = unlocked ? rankPool.filter((x) => x.cls1912).length : 0;
  const clsCnt1978 = unlocked ? rankPool.filter((x) => x.cls1978).length : 0;
  const allTagStats = getAllTagStats();
  // Prune any selected tag that no longer exists
  const existingTagSet = new Set(allTagStats.map((x) => x.tag));
  ui.selectedTags = ui.selectedTags.filter((t) => existingTagSet.has(t));

  let apg4Data = null;
  if (ui.rank === 'apg4') {
    apg4Data = await getApg4Map();
  }

  root.innerHTML = `
    <div class="page-hero">
      <div>
        <h1>香港植物分類查詢</h1>
        <p>以香港植物為主（${stats.hkFamilies || 263} 科 · ${stats.hkGenera || 1431} 屬 · ${stats.hkSpecies || 3347} 種），配對《深圳植物誌》雙語描述（${stats.hkSpeciesBoth || 2158} 種）並附 <strong>FOHK ↔ 國際 APG IV</strong> 分科對照</p>
      </div>
      <div class="segmented" id="rank-seg" role="tablist">
        <button type="button" data-rank="family" class="${ui.rank === 'family' ? 'active' : ''}">科 Family</button>
        <button type="button" data-rank="genus" class="${ui.rank === 'genus' ? 'active' : ''}">屬 Genus</button>
        <button type="button" data-rank="species" class="${ui.rank === 'species' ? 'active' : ''}">種 Species</button>
        <button type="button" data-rank="apg4" class="${ui.rank === 'apg4' ? 'active' : ''}">🔄 APG IV 對比</button>
      </div>
    </div>

    <div class="browse-controls card">
      <div class="search-box">
        <input id="browse-search" class="search-input" type="search" value="${esc(ui.query)}"
          placeholder="${ui.rank === 'apg4'
            ? '搜尋香港舊科名（FOHK）、國際 APG IV／PPG I 科名或代表屬… 例如：大戟科、葉下珠科、Callicarpa、五列木科'
            : (unlocked
              ? '搜尋植物名、學名、APG IV 科名、目名 (如 豆目 / Lamiales)、#標籤或香港昆蟲名…'
              : '搜尋中文名（繁／簡皆可）、學名、APG IV 科名、目名 (如 木蘭目 / Fabales) 或 #標籤…')}" />
        ${ui.query ? `<button type="button" id="browse-clear" class="search-clear" title="清除">×</button>` : ''}
      </div>

      ${ui.apgFilter && ui.rank !== 'apg4' ? `
        <div class="pill-bar" style="gap:6px;">
          <span class="badge badge-direct" style="font-size:0.82rem; padding:4px 10px;">
            🔄 已鎖定國際標準科 (APG IV / PPG I)：${esc(ui.apgFilter)}
          </span>
          <button type="button" id="btn-clear-apg-filter" class="btn btn-sm">× 解除 APG 科篩選</button>
          <button type="button" id="btn-back-apg-table" class="btn btn-sm btn-soft">← 返回分科對比表</button>
        </div>` : ''}

      <div class="pill-bar" id="browse-filters">
        ${ui.rank === 'apg4' ? `
          <button type="button" class="pill ${ui.apgTableFilter === 'changed' ? 'active' : ''}" data-apgf="changed">🔄 只看有變動嘅科 (${apg4Data?.changedCount || 69})</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'all' ? 'active' : ''}" data-apgf="all">全部香港科 (${apg4Data?.totalFamilies || 263})</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'split' ? 'active' : ''}" data-apgf="split">✂️ 依屬拆分</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'merged' ? 'active' : ''}" data-apgf="merged">🔗 整科併入／更名</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'APG IV' ? 'active' : ''}" data-apgf="APG IV">被子植物 (APG IV)</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'PPG I' ? 'active' : ''}" data-apgf="PPG I">🌿 蕨類 (PPG I)</button>
          <button type="button" class="pill ${ui.apgTableFilter === 'gymno' ? 'active' : ''}" data-apgf="gymno">🌲 裸子植物</button>
        ` : `
          <button type="button" class="pill ${ui.src === 'both' ? 'active' : ''}" data-filter="both">雙語齊全</button>
          <button type="button" class="pill ${state.prefs.hkOnly ? 'active' : ''}" data-filter="hkOnly" title="${isVaultUnlocked() ? '關閉可瀏覽深圳物種及全國維管植物科屬' : '關閉可瀏覽深圳鄰近參考物種'}">${state.prefs.hkOnly ? '只看香港植物' : (isVaultUnlocked() && ui.rank !== 'species' ? '顯示港深＋全國科屬' : '顯示港深全部')}</button>
          <span class="pill-divider" aria-hidden="true"></span>
          <span class="browse-sort-group" role="group" aria-label="排序方式">
            <button type="button" class="pill ${(state.prefs.browseSort || 'phylo') === 'phylo' ? 'active' : ''}" data-bsort="phylo" title="按 GBIF Backbone × APG IV / PPG I 系統發育親緣演化順序排列（石松→蕨類→裸子→基部被子→木蘭類→單子葉→真雙子葉）">🌿 親緣排序</button>
            <button type="button" class="pill ${state.prefs.browseSort === 'alpha' ? 'active' : ''}" data-bsort="alpha" title="按拉丁學名字母 A–Z 順序排列">🔤 A–Z</button>
            ${ui.rank !== 'species' ? `<button type="button" class="pill ${state.prefs.browseSort === 'count' ? 'active' : ''}" data-bsort="count" title="按香港物種數目由多至少排列">📊 物種數</button>` : ''}
          </span>
          <span class="pill-divider" aria-hidden="true"></span>
          ${ui.rank === 'family' ? `<button type="button" class="pill ${ui.coreOnly ? 'active' : ''}" data-filter="core">★ 香港重點大科（附口訣／特徵歌 · ${coreFamCount}）</button>` : ''}
          ${ui.rank === 'genus' ? `<button type="button" class="pill ${ui.coreOnly ? 'active' : ''}" data-filter="core">★ 香港重點大屬（附野外口訣 · ${coreGenCount}）</button>` : ''}
          ${ui.rank === 'genus' && unlocked ? `<button type="button" class="pill ${ui.hostOnly ? 'active' : ''}" data-filter="host" title="AFCD《香港昆蟲名錄（2025）》記載有屬級（Genus sp.）昆蟲寄主紀錄的屬">🐛 寄主植物 (${state.genera.filter((g) => g.hasInsect).length})</button>` : ''}
          ${ui.rank === 'species' ? `
            <button type="button" class="pill ${ui.native === '原生' ? 'active' : ''}" data-filter="native">原生植物</button>
            <button type="button" class="pill ${ui.protectedOnly ? 'active' : ''}" data-filter="protected">⚖️ 法例保護 (Cap 96/586)</button>
            <button type="button" class="pill ${ui.fernOnly ? 'active' : ''}" data-filter="fern">🌿 蕨類</button>
            ${isVaultUnlocked() ? `<button type="button" class="pill ${ui.twFernOnly ? 'active' : ''}" data-filter="twfern" title="郭城孟《台灣蕨類圖鑑 1–2 冊》全收錄（含香港共有＋台灣特有種）">🇹🇼 台灣蕨類 (${state.species.filter((s) => s.hasTwFern).length})</button>` : ''}
            <button type="button" class="pill ${ui.knownOnly ? 'active' : ''}" data-filter="known">🎓 已認得</button>
            ${isVaultUnlocked() ? `<button type="button" class="pill ${ui.hostOnly ? 'active' : ''}" data-filter="host" title="AFCD《香港昆蟲名錄（2025）》記載有香港昆蟲寄主的植物">🐛 寄主植物 (${state.species.filter((s) => s.hasInsect).length})</button>` : ''}
            ${isVaultUnlocked() ? `<button type="button" class="pill ${ui.butterflyOnly ? 'active' : ''}" data-filter="butterfly" title="AFCD《香港昆蟲名錄（2025）》記載的香港蝴蝶幼蟲寄主植物">🦋 蝴蝶寄主 (${state.species.filter((s) => s.hasButterfly).length})</button>` : ''}
            ${isVaultUnlocked() ? `<button type="button" class="pill ${ui.poisonOnly ? 'active' : ''}" data-filter="poison">☠️ 有毒植物 (${state.species.filter((s) => s.isPoison).length})</button>` : ''}
            ${isVaultUnlocked() ? `<button type="button" class="pill ${ui.herbOnly ? 'active' : ''}" data-filter="herb">🌿 香港中草藥 (${state.species.filter((s) => s.isHerb).length})</button>` : ''}
            <button type="button" class="pill ${ui.flowerMonth === curMonth ? 'active' : ''}" data-filter="curFlowerMonth">🌸 本月開花 (${curMonth}月)</button>
            <select id="browse-month" class="pill" aria-label="篩選開花月份">
              <option value="0" ${ui.flowerMonth === 0 ? 'selected' : ''}>全部花期</option>
              ${Array.from({ length: 12 }, (_, i) => i + 1)
                .map((m) => `<option value="${m}" ${ui.flowerMonth === m ? 'selected' : ''}>${m}月開花</option>`)
                .join('')}
            </select>
            <button type="button" class="pill ${ui.fruitMonth === curMonth ? 'active' : ''}" data-filter="curFruitMonth">🍒 本月結果 (${curMonth}月)</button>
            <select id="browse-fruit-month" class="pill" aria-label="篩選結果月份">
              <option value="0" ${ui.fruitMonth === 0 ? 'selected' : ''}>全部果期</option>
              ${Array.from({ length: 12 }, (_, i) => i + 1)
                .map((m) => `<option value="${m}" ${ui.fruitMonth === m ? 'selected' : ''}>${m}月結果</option>`)
                .join('')}
            </select>
          ` : ''}
          ${unlocked && (clsCnt1861 || clsCnt1912 || clsCnt1978) ? `
            <span class="pill-divider" aria-hidden="true"></span>
            ${clsCnt1861 ? `<button type="button" class="pill pill-classic ${ui.classicBook === '1861' ? 'active' : ''}" data-filter="cls_1861" title="Bentham (1861) Flora Hongkongensis">📜 1861 (${clsCnt1861})</button>` : ''}
            ${clsCnt1912 ? `<button type="button" class="pill pill-classic ${ui.classicBook === '1912' ? 'active' : ''}" data-filter="cls_1912" title="Dunn & Tutcher (1912) Flora of Kwangtung and Hongkong">📜 1912 (${clsCnt1912})</button>` : ''}
            ${clsCnt1978 ? `<button type="button" class="pill pill-classic ${ui.classicBook === '1978' ? 'active' : ''}" data-filter="cls_1978" title="H. H. Edie (1978) Ferns of Hong Kong">🌿 1978 (${clsCnt1978})</button>` : ''}
          ` : ''}
        `}
      </div>

      ${ui.rank !== 'apg4' && allTagStats.length ? `
        <div class="tag-filter-bar" id="browse-tag-bar">
          <span style="font-size:0.8rem; font-weight:700; color:var(--primary);">🏷️ 我的標籤：</span>
          ${allTagStats.map((st) => {
            const on = ui.selectedTags.includes(st.tag);
            const rankCnt = ui.rank === 'family' ? st.familyCount : (ui.rank === 'genus' ? st.genusCount : st.speciesCount);
            return `
              <button type="button" class="user-tag-chip ${on ? 'active' : ''}" data-btag="${esc(st.tag)}"
                title="此標籤共標註 ${st.count} 項（${st.familyCount}科 / ${st.genusCount}屬 / ${st.speciesCount}種）">
                #${esc(st.tag)} <span style="opacity:0.75;">(${rankCnt || st.count})</span>
              </button>`;
          }).join('')}
          ${ui.selectedTags.length ? `<button type="button" id="btn-clear-btags" class="btn btn-sm" style="min-height:24px; padding:1px 8px; font-size:0.74rem;">× 清除標籤</button>` : ''}
          <a href="#/notebook?tab=saved" style="font-size:0.76rem; color:var(--ink-3); margin-left:auto;">管理標籤 →</a>
        </div>` : ''}
    </div>

    <div id="browse-results-meta" class="stats-strip"></div>
    <div id="browse-results"></div>
  `;

  const searchEl = root.querySelector('#browse-search');
  let timer = null;
  searchEl.addEventListener('input', (e) => {
    ui.query = e.target.value;
    ui.limit = 60;
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (ui.rank === 'apg4') renderApg4Table(root, apg4Data);
      else renderResults(root);
    }, 110);
  });

  root.querySelector('#browse-clear')?.addEventListener('click', () => {
    ui.query = '';
    ui.limit = 60;
    renderBrowseView(root);
    root.querySelector('#browse-search')?.focus();
  });

  root.querySelector('#btn-clear-apg-filter')?.addEventListener('click', () => {
    ui.apgFilter = '';
    renderBrowseView(root);
  });
  root.querySelector('#btn-back-apg-table')?.addEventListener('click', () => {
    ui.apgFilter = '';
    ui.rank = 'apg4';
    renderBrowseView(root);
  });

  root.querySelector('#rank-seg').addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-rank]');
    if (!btn) return;
    ui.rank = btn.dataset.rank;
    ui.coreOnly = false;
    ui.limit = 60;
    if (ui.rank === 'apg4') ui.apgFilter = '';
    renderBrowseView(root);
  });

  root.querySelector('#browse-filters').addEventListener('click', (e) => {
    const apgBtn = e.target.closest('button[data-apgf]');
    if (apgBtn) {
      ui.apgTableFilter = apgBtn.dataset.apgf;
      renderBrowseView(root);
      return;
    }
    const sortBtn = e.target.closest('button[data-bsort]');
    if (sortBtn) {
      state.prefs.browseSort = sortBtn.dataset.bsort;
      saveLocal();
      ui.limit = 60;
      renderBrowseView(root);
      return;
    }
    const btn = e.target.closest('button[data-filter]');
    if (!btn) return;
    const f = btn.dataset.filter;
    if (f === 'both') ui.src = ui.src === 'both' ? 'all' : 'both';
    else if (f === 'hkOnly') {
      state.prefs.hkOnly = !state.prefs.hkOnly;
      saveLocal();
    } else if (f === 'core') ui.coreOnly = !ui.coreOnly;
    else if (f === 'native') ui.native = ui.native === '原生' ? 'all' : '原生';
    else if (f === 'protected') ui.protectedOnly = !ui.protectedOnly;
    else if (f === 'fern') ui.fernOnly = !ui.fernOnly;
    else if (f === 'twfern') ui.twFernOnly = !ui.twFernOnly;
    else if (f === 'known') ui.knownOnly = !ui.knownOnly;
    else if (f === 'host') ui.hostOnly = !ui.hostOnly;
    else if (f === 'butterfly') ui.butterflyOnly = !ui.butterflyOnly;
    else if (f === 'poison') ui.poisonOnly = !ui.poisonOnly;
    else if (f === 'herb') ui.herbOnly = !ui.herbOnly;
    else if (f === 'cls_any') ui.classicBook = ui.classicBook === 'any' ? '' : 'any';
    else if (f === 'cls_1861') ui.classicBook = ui.classicBook === '1861' ? '' : '1861';
    else if (f === 'cls_1912') ui.classicBook = ui.classicBook === '1912' ? '' : '1912';
    else if (f === 'cls_1978') ui.classicBook = ui.classicBook === '1978' ? '' : '1978';
    else if (f === 'curFlowerMonth') ui.flowerMonth = ui.flowerMonth === curMonth ? 0 : curMonth;
    else if (f === 'curFruitMonth') ui.fruitMonth = ui.fruitMonth === curMonth ? 0 : curMonth;
    ui.limit = 60;
    renderBrowseView(root);
  });

  root.querySelector('#browse-month')?.addEventListener('change', (e) => {
    ui.flowerMonth = Number(e.target.value) || 0;
    ui.limit = 60;
    renderBrowseView(root);
  });

  root.querySelector('#browse-fruit-month')?.addEventListener('change', (e) => {
    ui.fruitMonth = Number(e.target.value) || 0;
    ui.limit = 60;
    renderBrowseView(root);
  });

  root.querySelector('#browse-tag-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-btag]');
    if (!b) return;
    const t = b.dataset.btag;
    if (ui.selectedTags.includes(t)) ui.selectedTags = ui.selectedTags.filter((x) => x !== t);
    else ui.selectedTags = [...ui.selectedTags, t];
    ui.limit = 60;
    renderBrowseView(root);
  });
  root.querySelector('#btn-clear-btags')?.addEventListener('click', () => {
    ui.selectedTags = [];
    ui.limit = 60;
    renderBrowseView(root);
  });

  if (ui.rank === 'apg4') {
    renderApg4Table(root, apg4Data);
  } else {
    renderResults(root);
  }
}

function renderApg4Table(root, apg4Data) {
  const metaEl = root.querySelector('#browse-results-meta');
  const boxEl = root.querySelector('#browse-results');
  if (!apg4Data || !apg4Data.rows) {
    boxEl.innerHTML = `<div class="empty-state">未能載入 APG IV 分科對比資料。</div>`;
    return;
  }

  const qNorm = normalizeSearch(ui.query);
  const terms = qNorm ? qNorm.split(/\s+/).filter(Boolean) : [];

  const filtered = apg4Data.rows.filter((r) => {
    if (ui.apgTableFilter === 'changed' && r.status === 'same') return false;
    if (ui.apgTableFilter === 'split' && r.status !== 'split') return false;
    if (ui.apgTableFilter === 'merged' && r.status !== 'merged') return false;
    if (ui.apgTableFilter === 'APG IV' && r.system !== 'APG IV') return false;
    if (ui.apgTableFilter === 'PPG I' && r.system !== 'PPG I') return false;
    if (ui.apgTableFilter === 'gymno' && !r.system.includes('裸子')) return false;
    if (terms.length) {
      const hay = normalizeSearch(
        `${r.fohkSci} ${r.fohkZh} ${r.targets.map((t) => `${t.apgSci} ${t.apgZh} ${t.genera.join(' ')}`).join(' ')}`
      );
      if (!terms.every((t) => hay.includes(t))) return false;
    }
    return true;
  });

  metaEl.innerHTML = `
    <span>顯示 <strong>${filtered.length}</strong> / ${apg4Data.totalFamilies} 個香港植物誌科（其中 <strong>${apg4Data.changedCount}</strong> 科喺國際現代系統有合併或拆分）</span>
    <span>· 依據：${esc(apg4Data.standard)}</span>
  `;

  if (!filtered.length) {
    boxEl.innerHTML = `<div class="empty-state">搵唔到符合條件嘅分科紀錄，試下切換「全部香港科」或清空關鍵詞。</div>`;
    return;
  }

  const statusBadge = (st) => {
    if (st === 'split') return `<span class="badge badge-direct">✂️ 依屬拆分</span>`;
    if (st === 'merged') return `<span class="badge badge-protected">🔗 併入／更名</span>`;
    return `<span class="badge badge-native">✓ 系統一致</span>`;
  };

  boxEl.innerHTML = `
    <div class="card" style="padding:12px 14px; margin-bottom:12px; background:var(--bg-alt); font-size:0.84rem; color:var(--ink-2);">
      <strong>💡 點解香港植物誌（FOHK）同國際 APG IV 分科會唔同？</strong><br/>
      《香港植物誌》沿用較傳統形態分類系統（如將豆科分三科、大戟科含葉下珠類、馬鞭草科含紫珠／大青、山茶科含柃木類）；國際學界現採用分子親緣系統（被子植物 <strong>APG IV</strong>、蕨類 <strong>PPG I</strong>）。點擊下表任何 APG IV 科名即可直接篩選該現代科喺香港嘅全部物種！
    </div>

    <div class="apg-table-wrap card" style="padding:0; overflow-x:auto;">
      <table class="apg-table">
        <thead>
          <tr>
            <th style="min-width:165px;">香港植物誌分科 (FOHK 舊系統)</th>
            <th style="width:110px;">變動狀態</th>
            <th style="min-width:260px;">國際標準分科 (APG IV / PPG I) 與對應香港屬</th>
          </tr>
        </thead>
        <tbody>
          ${filtered.map((r) => `
            <tr class="${r.status !== 'same' ? 'apg-changed-row' : ''}">
              <td>
                <a href="${taxonUrl('family', r.fid)}" style="font-weight:800; font-size:0.95rem;">${esc(r.fohkZh || r.fohkSci)}</a>
                <div class="sci-name" style="font-size:0.82rem; color:var(--primary);">${esc(r.fohkSci)}</div>
                <div style="font-size:0.74rem; color:var(--ink-3); margin-top:2px;">${r.hkGenera} 屬 · ${r.hkSpecies} 香港種 · ${esc(r.system)}</div>
              </td>
              <td>${statusBadge(r.status)}</td>
              <td>
                <div style="display:flex; flex-direction:column; gap:6px;">
                  ${r.targets.map((t) => `
                    <div class="apg-target-item">
                      <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                        <button type="button" class="example-chip" data-filter-apg="${esc(t.apgSci)}" title="按此檢視此 APG IV 科在港全部物種">
                          <strong>${esc(t.apgZh)}</strong> <span class="sci-name">${esc(t.apgSci)}</span> (${t.speciesCount}種) →
                        </button>
                      </div>
                      ${r.status === 'split' && t.genera?.length ? `
                        <div style="font-size:0.78rem; color:var(--ink-2); margin-top:3px; line-height:1.45;">
                          包含香港屬 (${t.genera.length})：<span class="sci-name">${esc(t.genera.slice(0, 10).join(', '))}${t.genera.length > 10 ? ` 等 ${t.genera.length} 屬` : ''}</span>
                        </div>` : ''}
                    </div>`).join('')}
                </div>
              </td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>
  `;

  boxEl.querySelectorAll('[data-filter-apg]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.apgFilter = btn.dataset.filterApg;
      ui.rank = 'species';
      ui.query = '';
      ui.limit = 60;
      renderBrowseView(root);
    });
  });
}

function renderResults(root) {
  const metaEl = root.querySelector('#browse-results-meta');
  const boxEl = root.querySelector('#browse-results');
  // Parse optional #tag tokens from search query alongside normal terms
  const rawTokens = (ui.query || '').trim().split(/\s+/).filter(Boolean);
  const queryTagTokens = [];
  const plainTokens = [];
  for (const tok of rawTokens) {
    if ((tok.startsWith('#') || tok.startsWith('＃')) && tok.length > 1) {
      queryTagTokens.push(normalizeSearch(tok.slice(1)));
    } else {
      plainTokens.push(tok);
    }
  }
  const qNorm = normalizeSearch(plainTokens.join(' '));
  const terms = qNorm ? qNorm.split(/\s+/).filter(Boolean) : [];
  const hkOnly = state.prefs.hkOnly;

  const matchesItemTagsAndTerms = (rank, item) => {
    const itemTags = getTaxonTags(rank, item.id);
    if (ui.selectedTags.length) {
      if (!ui.selectedTags.every((t) => itemTags.includes(t))) return false;
    }
    if (queryTagTokens.length) {
      const normTags = itemTags.map((t) => normalizeSearch(t));
      if (isVaultUnlocked() && item.hasInsect) normTags.push(normalizeSearch('寄主植物'));
      if (isVaultUnlocked() && item.hasButterfly) normTags.push(normalizeSearch('蝴蝶寄主'));
      if (!queryTagTokens.every((qt) => normTags.some((nt) => nt.includes(qt)))) return false;
    }
    if (terms.length) {
      const hay = itemTags.length ? `${item._q} ${normalizeSearch(itemTags.join(' '))}` : item._q;
      if (!terms.every((t) => hay.includes(t))) return false;
    }
    return true;
  };

  const unlockedNow = isVaultUnlocked();
  let insectBannerHtml = '';
  let lockedInsectHostData = null;

  if (unlockedNow && ui.insectId != null) {
    const insObj = getInsectById(ui.insectId);
    if (insObj) {
      lockedInsectHostData = getInsectHostTaxa(ui.insectId);
      const spCnt = lockedInsectHostData.species.length;
      const genCnt = lockedInsectHostData.genera.length;
      const enemies = insObj.enemies || [];
      insectBannerHtml = `
        <div class="card insect-reverse-card" id="browse-insect-lock-card">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">
            <div>
              <div style="font-size:0.78rem; font-weight:700; color:#B45309;">${insObj.bf ? '🦋 香港蝴蝶寄主植物反查' : '🐛 香港昆蟲寄主植物反查'}（AFCD 2025）</div>
              <div style="font-size:1.05rem; font-weight:800; color:var(--ink); margin-top:2px;">
                ${esc(insObj.zh || insObj.sci)}
                ${insObj.zh ? `<span class="sci-name" style="font-weight:500; font-size:0.9rem; color:var(--ink-2); margin-left:6px;">${esc(insObj.sci)}</span>` : ''}
              </div>
              <div style="font-size:0.8rem; color:var(--ink-3); margin-top:2px;">
                ${insObj.en ? `${esc(insObj.en)} · ` : ''}${esc(insObj.ordZh || insObj.ord)}${insObj.famZh || insObj.fam ? ` · ${esc(insObj.famZh || '')} ${esc(insObj.fam || '')}` : ''}
              </div>
            </div>
            <div class="pill-bar" style="gap:6px;">
              ${spCnt > 0 ? `<button type="button" class="btn btn-sm ${ui.rank === 'species' ? 'btn-primary' : 'btn-soft'}" data-ins-rank="species">寄主物種 (${spCnt})</button>` : ''}
              ${genCnt > 0 ? `<button type="button" class="btn btn-sm ${ui.rank === 'genus' ? 'btn-primary' : 'btn-soft'}" data-ins-rank="genus">屬級紀錄 Genus sp. (${genCnt})</button>` : ''}
              <button type="button" class="btn btn-sm" id="btn-clear-insect-lock">× 清除昆蟲篩選</button>
            </div>
          </div>
          ${enemies.length ? `
            <details style="margin-top:8px; font-size:0.8rem;">
              <summary style="cursor:pointer; font-weight:700; color:#15803D;">🛡️ 查看此昆蟲的已知天敵（共 ${enemies.length} 種 · AFCD 天敵名錄）</summary>
              <div class="insect-enemies-box" style="margin-top:6px;">
                ${enemies.map((e) => `
                  <div><strong>${esc(e.zh || e.sci)}</strong>${e.zh ? ` <span class="sci-name">${esc(e.sci)}</span>` : ''}${e.en ? ` (${esc(e.en)})` : ''} <span class="badge badge-sz" style="font-size:0.7rem;">${esc(e.famZh || e.fam || e.ordZh)}</span></div>
                `).join('')}
              </div>
            </details>
          ` : ''}
        </div>
      `;
    } else {
      ui.insectId = null;
    }
  } else if (unlockedNow && plainTokens.length) {
    const insHits = searchInsects(plainTokens.join(' '), 12);
    if (insHits.length) {
      insectBannerHtml = `
        <div class="card insect-reverse-card" id="browse-insect-suggest-card">
          <div style="font-size:0.82rem; font-weight:700; color:#B45309; margin-bottom:7px;">
            🦋 昆蟲寄主反查命中（共 ${insHits.length}${insHits.length >= 12 ? '+' : ''} 種香港昆蟲 · 點選查看佢食邊啲香港植物）：
          </div>
          <div class="pill-bar" style="gap:6px;">
            ${insHits.map((x) => `
              <button type="button" class="insect-reverse-chip" data-pick-insect="${x.id}">
                <span>${x.bf ? '🦋' : '🐛'} <strong>${esc(x.zh || x.sci)}</strong></span>
                ${x.zh ? `<span class="sci-name" style="font-size:0.74rem; color:var(--ink-3);">${esc(x.sci)}</span>` : ''}
                <span class="badge badge-host" style="font-size:0.7rem;">${x.totalHosts} 寄主</span>
              </button>
            `).join('')}
          </div>
        </div>
      `;
    }
  }

  let crossRankHtml = '';
  if (terms.length && ui.rank === 'species' && !ui.apgFilter) {
    const matchFams = state.families
      .filter((f) => (!hkOnly || f.hk) && terms.every((t) => f._q.includes(t)))
      .slice(0, 6);
    const matchGens = state.genera
      .filter((g) => (!hkOnly || g.hk) && terms.every((t) => g._q.includes(t)))
      .slice(0, 8);
    if (matchFams.length || matchGens.length) {
      crossRankHtml = `
        <div class="card" style="margin-bottom:12px; padding:12px 14px;">
          <div style="font-size:0.82rem; font-weight:700; color:var(--primary); margin-bottom:7px;">直接符合搜尋的科／屬（含 APG IV 科名）：</div>
          <div class="pill-bar">
            ${matchFams.map((f) => `<a href="${taxonUrl('family', f.id)}" class="example-chip"><strong>科</strong> ${esc(taxonDisplayZh(f))} <span class="sci-name">${esc(f.sci)}</span></a>`).join('')}
            ${matchGens.map((g) => `<a href="${taxonUrl('genus', g.id)}" class="example-chip"><strong>屬</strong> ${esc(taxonDisplayZh(g))} <span class="sci-name">${esc(g.sci)}</span></a>`).join('')}
          </div>
        </div>
      `;
    }
  }

  const matchesClassic = (item) => {
    if (!ui.classicBook || !isVaultUnlocked()) return true;
    if (ui.classicBook === 'any') return !!item.clsAny;
    if (ui.classicBook === '1861') return !!item.cls1861;
    if (ui.classicBook === '1912') return !!item.cls1912;
    if (ui.classicBook === '1978') return !!item.cls1978;
    return true;
  };

  const sortMode = state.prefs.browseSort || 'phylo';
  const getPhyloRank = (x) => (typeof x.p === 'number' ? x.p : 89000);
  const cmpAlpha = (a, b) => (a.sci || '').localeCompare(b.sci || '', 'en');

  let items = [];
  if (ui.rank === 'family') {
    items = state.families.filter((f) => {
      if (hkOnly && !f.hk) return false;
      if (ui.src === 'both' && f.src !== 'both') return false;
      if (ui.coreOnly && !f.core) return false;
      if (!matchesClassic(f)) return false;
      if (!matchesItemTagsAndTerms('family', f)) return false;
      return true;
    });
    if (sortMode === 'count' || (ui.coreOnly && sortMode === 'alpha')) {
      items = [...items].sort((a, b) => (b.sCnt - a.sCnt) || cmpAlpha(a, b));
    } else if (sortMode === 'phylo') {
      items = [...items].sort((a, b) => (getPhyloRank(a) - getPhyloRank(b)) || cmpAlpha(a, b));
    } else {
      items = [...items].sort(cmpAlpha);
    }
  } else if (ui.rank === 'genus') {
    const genPool = lockedInsectHostData ? lockedInsectHostData.genera : state.genera;
    items = genPool.filter((g) => {
      if (hkOnly && !g.hk && !lockedInsectHostData) return false;
      if (ui.src === 'both' && g.src !== 'both') return false;
      if (ui.coreOnly && !g.core) return false;
      if (ui.hostOnly && (!unlockedNow || !g.hasInsect)) return false;
      if (!matchesClassic(g)) return false;
      if (!matchesItemTagsAndTerms('genus', g)) return false;
      return true;
    });
    if (sortMode === 'count' || (ui.coreOnly && sortMode === 'alpha')) {
      items = [...items].sort((a, b) => (b.sCnt - a.sCnt) || cmpAlpha(a, b));
    } else if (sortMode === 'phylo') {
      items = [...items].sort((a, b) => (getPhyloRank(a) - getPhyloRank(b)) || (a.apg || '').localeCompare(b.apg || '', 'en') || cmpAlpha(a, b));
    } else {
      items = [...items].sort(cmpAlpha);
    }
  } else {
    const spPool = lockedInsectHostData ? lockedInsectHostData.species : state.species;
    items = spPool.filter((s) => {
      if (hkOnly && !s.hk && !ui.twFernOnly && !lockedInsectHostData) return false;
      if (ui.src === 'both' && s.src !== 'both') return false;
      if (ui.native !== 'all' && s.nat !== ui.native) return false;
      if (ui.protectedOnly && !s.c96 && !s.c586) return false;
      if (ui.fernOnly && !s.fern) return false;
      if (ui.twFernOnly && (!unlockedNow || !s.hasTwFern)) return false;
      if (ui.knownOnly && !isKnown(s.id)) return false;
      if (ui.hostOnly && (!unlockedNow || !s.hasInsect)) return false;
      if (ui.butterflyOnly && (!unlockedNow || !s.hasButterfly)) return false;
      if (ui.poisonOnly && (!unlockedNow || !s.isPoison)) return false;
      if (ui.herbOnly && (!unlockedNow || !s.isHerb)) return false;
      if (!matchesClassic(s)) return false;
      if (ui.flowerMonth && !(s.fl && s.fl.includes(ui.flowerMonth))) return false;
      if (ui.fruitMonth && !(s.fr && s.fr.includes(ui.fruitMonth))) return false;
      if (ui.apgFilter && (s.apg || '').toLowerCase() !== ui.apgFilter.toLowerCase()) return false;
      if (!matchesItemTagsAndTerms('species', s)) return false;
      return true;
    });
    if (sortMode === 'phylo') {
      items = [...items].sort((a, b) => (getPhyloRank(a) - getPhyloRank(b)) || (a.apg || '').localeCompare(b.apg || '', 'en') || cmpAlpha(a, b));
    } else {
      items = [...items].sort(cmpAlpha);
    }
  }

  const rankLabel = ui.rank === 'family' ? '科' : ui.rank === 'genus' ? '屬' : '種';
  const scopeLabel = (ui.rank === 'species' && ui.twFernOnly && isVaultUnlocked())
    ? '港台'
    : (hkOnly ? '香港' : (isVaultUnlocked() && ui.rank !== 'species' ? '港深／全國' : '港深'));
  const activeDesc = [];
  if (isVaultUnlocked() && ui.twFernOnly) activeDesc.push('🇹🇼 台灣《蕨類圖鑑 1–2 冊》');
  if (isVaultUnlocked() && ui.classicBook) {
    const clsMap = { any: '🏛️ 經典三書 (1861/1912/1978)', '1861': '📜 Bentham (1861)', '1912': '📜 Dunn & Tutcher (1912)', '1978': '🌿 Edie Ferns (1978)' };
    activeDesc.push(clsMap[ui.classicBook] || ui.classicBook);
  }
  if (unlockedNow && ui.hostOnly) activeDesc.push('🐛 寄主植物');
  if (unlockedNow && ui.butterflyOnly) activeDesc.push('🦋 蝴蝶寄主');
  if (unlockedNow && ui.poisonOnly) activeDesc.push('☠️ 有毒植物');
  if (isVaultUnlocked() && ui.herbOnly) activeDesc.push('🌿 香港中草藥');
  if (ui.flowerMonth) activeDesc.push(`🌸 ${ui.flowerMonth}月開花`);
  if (ui.fruitMonth) activeDesc.push(`🍒 ${ui.fruitMonth}月結果`);
  if (ui.apgFilter) activeDesc.push(`APG IV: ${ui.apgFilter}`);
  if (ui.selectedTags.length) activeDesc.push(`🏷️ ${ui.selectedTags.map((t) => '#' + t).join(' ＋ ')}`);
  const sortDesc = sortMode === 'phylo' ? '🌿 親緣關係排序 (GBIF × APG IV / PPG I)' : (sortMode === 'count' ? '📊 按香港物種數' : '🔤 字母 A–Z');
  metaEl.innerHTML = `<span>共搵到 <strong>${items.length}</strong> 個${scopeLabel}${rankLabel}</span><span>· ${sortDesc}</span>${activeDesc.length ? `<span>· ${esc(activeDesc.join(' ＋ '))}</span>` : ''}${terms.length || queryTagTokens.length ? `<span>· 關鍵詞：「${esc(ui.query)}」</span>` : ''}`;

  if (!items.length) {
    boxEl.innerHTML = insectBannerHtml + crossRankHtml + `<div class="empty-state">${insectBannerHtml ? '上面已搵到同名香港昆蟲，點擊膠囊即可查看其寄主植物；或嘗試簡化植物搜尋關鍵詞。' : '搵唔到符合條件嘅植物。試下簡化搜尋關鍵詞或放寬篩選條件。'}</div>`;
    wireBrowseInsectBanner(root, boxEl);
    return;
  }

  const shown = items.slice(0, ui.limit);
  const renderCardTagsHtml = (rank, id) => {
    const tags = getTaxonTags(rank, id);
    if (!tags.length) return '';
    return tags.map((t) => `<button type="button" class="user-tag-chip card-tag-chip" data-card-tag="${esc(t)}" title="按此篩選全部 #${esc(t)}">#${esc(t)}</button>`).join('');
  };

  const renderClassicYearBadges = (item, unlocked) => {
    if (!unlocked || !item.clsAny) return '';
    let out = '';
    if (item.cls1861) out += `<span class="badge badge-cls-yr" title="收錄於 Bentham (1861) Flora Hongkongensis">1861</span>`;
    if (item.cls1912) out += `<span class="badge badge-cls-yr" title="收錄於 Dunn & Tutcher (1912) Flora of Kwangtung and Hongkong">1912</span>`;
    if (item.cls1978) out += `<span class="badge badge-cls-yr badge-cls-1978" title="收錄於 H. H. Edie (1978) Ferns of Hong Kong">1978</span>`;
    return out;
  };

  const renderOneCard = (item) => {
    const zh = taxonDisplayZh(item);
    const saved = isBookmarked(ui.rank, item.id);
    const cardTags = renderCardTagsHtml(ui.rank, item.id);
    const unlocked = isVaultUnlocked();
    const clsBadges = renderClassicYearBadges(item, unlocked);
    if (ui.rank === 'family') {
      const apgDiffBadge = item.apgStatus && item.apgStatus !== 'same' && item.apgZhList?.length
        ? `<span class="badge badge-protected" title="國際 APG IV / PPG I 分科">APG: ${esc(item.apgZhList.slice(0, 2).join('/'))}${item.apgZhList.length > 2 ? '…' : ''}</span>`
        : '';
      return `
        <article class="taxon-card" data-open="${taxonUrl('family', item.id)}">
          <div class="taxon-card-head">
            <div>
              <div class="taxon-zh">${esc(zh || item.sci)} ${saved ? '★' : ''}</div>
              <div class="taxon-sci">${esc(item.sci)}</div>
            </div>
            ${srcBadge(item.src, item.hk)}
          </div>
          ${item.tagZh ? `<div style="font-size:0.8rem; color:var(--ochre); font-weight:600; line-height:1.4;">💡 ${esc(item.tagZh)}</div>` : ''}
          <div class="taxon-meta">
            ${item.ordZh ? `<span class="badge badge-phylo" title="GBIF / APG IV 演化分目：${esc(item.cladeZh || '')} · ${esc(item.ord || '')}">${esc(item.ordZh)}</span>` : ''}
            ${item.src === 'cn'
              ? (item.gCnt ? `<span class="badge badge-sz">${item.gCnt} 全國屬</span>` : '')
              : `<span class="badge badge-sz">${item.gCnt} 屬 · ${item.sCnt} 香港種</span>`}
            ${item.hasPoem ? `<span class="badge badge-direct">📜 特徵歌</span>` : item.core ? `<span class="badge badge-direct">★ 口訣</span>` : ''}
            ${apgDiffBadge}
            ${item.hasKey ? `<span class="badge badge-both">檢索表</span>` : ''}
            ${unlocked && item.hasCnFlora ? `<span class="badge badge-native" title="收錄於中國維管植物三部權威專著">📚 科屬誌</span>` : ''}
            ${unlocked && item.hasCnKey ? `<span class="badge badge-both" title="附《中國維管植物科屬誌》分屬檢索表">🔑 分屬表</span>` : ''}
            ${clsBadges}
            ${cardTags}
            <button type="button" class="btn btn-sm" style="margin-left:auto; min-height:24px; padding:1px 8px; font-size:0.74rem;" data-browse-tag="family|${item.id}">🏷️ +Tag</button>
          </div>
        </article>`;
    }
    if (ui.rank === 'genus') {
      const fam = state.famById.get(item.fid);
      return `
        <article class="taxon-card" data-open="${taxonUrl('genus', item.id)}">
          <div class="taxon-card-head">
            <div>
              <div class="taxon-zh">${esc(zh || item.sci)} ${saved ? '★' : ''}</div>
              <div class="taxon-sci">${esc(item.sci)}</div>
            </div>
            ${srcBadge(item.src, item.hk)}
          </div>
          <div class="taxon-meta">
            ${fam ? `<span class="badge badge-sz">${esc(taxonDisplayZh(fam) || fam.sci)}</span>` : (item.apg ? `<span class="badge badge-sz">${esc(item.apg)}</span>` : '')}
            ${item.apgDiff && item.apgZh ? `<span class="badge badge-protected">APG: ${esc(item.apgZh)}</span>` : ''}
            ${item.src !== 'cn' ? `<span class="badge badge-sz">${item.sCnt} 香港種</span>` : ''}
            ${item.core ? `<span class="badge badge-direct">★ 重點大屬</span>` : ''}
            ${item.hasKey ? `<span class="badge badge-both">檢索表</span>` : ''}
            ${unlocked && item.hasCnFlora ? `<span class="badge badge-native" title="收錄於中國維管植物三部權威專著">📚 科屬誌</span>` : ''}
            ${unlocked && item.hasInsect ? `<span class="badge badge-host" title="AFCD 2025 記載 ${item.hasInsect} 種屬級（Genus sp.）香港昆蟲">🐛 寄主植物 (${item.hasInsect})</span>` : ''}
            ${unlocked && item.hasButterfly ? `<span class="badge badge-butterfly" title="AFCD 2025 記載 ${item.hasButterfly} 種香港蝴蝶幼蟲寄主">🦋 蝴蝶寄主 (${item.hasButterfly})</span>` : ''}
            ${clsBadges}
            ${cardTags}
            <button type="button" class="btn btn-sm" style="margin-left:auto; min-height:24px; padding:1px 8px; font-size:0.74rem;" data-browse-tag="genus|${item.id}">🏷️ +Tag</button>
          </div>
        </article>`;
    }
    const fam = state.famById.get(item.fid);
    const seen = isSeen(item.id);
    const known = isKnown(item.id);
    const inCmp = isInCompare(item.id);
    const pr = getEffectivePhotoRecord('species', item.id);
    const twDiff = unlocked && item.zhTW && item.zhTW !== zh;
    return `
      <article class="taxon-card" data-open="${taxonUrl('species', item.id)}">
        <div class="taxon-card-head">
          <div>
            <div class="taxon-zh">${esc(zh || item.sShort)} ${saved ? '<span title="已收藏">★</span>' : ''} ${seen ? '<span title="已見過">✓</span>' : ''} ${known ? '<span class="known-logo" title="已認得">🎓</span>' : ''}</div>
            <div class="taxon-sci">${esc(item.sShort || item.sci)}</div>
            ${item.en ? `<div class="taxon-en">${esc(item.en)}</div>` : ''}
            ${unlocked && item.zhTW ? `<div class="taxon-tw-sub" style="font-size:0.78rem; color:${twDiff ? 'var(--ochre)' : 'var(--ink-3)'}; margin-top:2px;">🇹🇼 台灣名：<strong>${esc(item.zhTW)}</strong>${twDiff ? '（港台異名）' : ''}</div>` : ''}
          </div>
          ${srcBadge(item.src, item.hk)}
        </div>
        <div class="taxon-meta">
          ${fam ? `<span class="badge badge-sz">${esc(taxonDisplayZh(fam) || fam.sci)}</span>` : ''}
          ${item.apgDiff && item.apgZh ? `<span class="badge badge-protected" title="國際標準 APG IV / PPG I 分科">APG: ${esc(item.apgZh)}</span>` : ''}
          ${item.nat === '原生' ? `<span class="badge badge-native">原生</span>` : item.nat ? `<span class="badge badge-exotic">${esc(item.nat)}</span>` : ''}
          ${item.c96 ? `<span class="badge badge-protected">Cap 96</span>` : ''}
          ${item.c586 ? `<span class="badge badge-protected">Cap 586</span>` : ''}
          ${item.fern ? `<span class="badge badge-fern">蕨類${unlocked && item.kfbgNo ? ` · KFBG ${esc(item.kfbgNo)}` : ''}</span>` : ''}
          ${unlocked && item.hasTwFern && item.src !== 'twfern' ? `<span class="badge badge-twfern" title="收錄於郭城孟《台灣蕨類圖鑑》第 ${item.twVol || 1} 冊">🇹🇼 圖鑑${item.twVol || 1}</span>` : ''}
          ${unlocked && item.twRedList ? `<span class="badge badge-redlist" title="台灣維管束植物紅皮書等級 (${esc(item.twRedList)})">🔴 ${esc(item.twRedList)}</span>` : ''}
          ${unlocked && item.isFungus ? `<span class="badge badge-poison">🍄 本地毒菇</span>` : (unlocked && item.isPoison ? `<span class="badge badge-poison" title="收錄於醫管局《香港有毒植物圖鑑》">☠️ 有毒</span>` : '')}
          ${unlocked && item.isHerb ? `<span class="badge badge-herb" title="收錄於《香港中草藥》第 1–8 冊">🌿 中草藥</span>` : ''}
          ${unlocked && item.hasHkTree && item.src !== 'hktree' ? `<span class="badge badge-native" title="收錄於《香港觀賞樹木彙編》">🌳 觀賞樹木</span>` : ''}
          ${unlocked && item.hasInsect ? `<span class="badge badge-host" title="AFCD 2025 記載 ${item.hasInsect} 種相關香港昆蟲">🐛 寄主植物 (${item.hasInsect})</span>` : ''}
          ${unlocked && item.hasButterfly ? `<span class="badge badge-butterfly" title="AFCD 2025 記載 ${item.hasButterfly} 種香港蝴蝶幼蟲寄主">🦋 蝴蝶寄主 (${item.hasButterfly})</span>` : ''}
          ${clsBadges}
          ${known ? `<span class="badge badge-known">🎓 已認得</span>` : ''}
          ${pr.hasAny ? `<span class="badge badge-native">📷 ${pr.shots.length}/${PHOTO_SHOTS.length}</span>` : ''}
          ${item.img ? `<span class="badge badge-sz" title="備有香港標本館插圖">🖼️</span>` : ''}
          ${cardTags}
          <div style="margin-left:auto; display:inline-flex; gap:5px; align-items:center;">
            <button type="button" class="btn btn-sm" style="min-height:24px; padding:1px 7px; font-size:0.74rem;" data-browse-tag="species|${item.id}">🏷️ +Tag</button>
            <button type="button" class="btn btn-sm ${inCmp ? 'btn-ochre' : ''}" style="min-height:24px; padding:1px 8px; font-size:0.74rem;" data-browse-cmp="${item.id}">${inCmp ? '✓ 對比中' : '⚖️ 對比'}</button>
          </div>
        </div>
      </article>`;
  };

  let gridInnerHtml = '';
  if (sortMode === 'phylo') {
    let lastGroupKey = '';
    const chunks = [];
    for (const item of shown) {
      let gKey = '';
      let gPrimary = '';
      let gSub = '';
      if (ui.rank === 'family') {
        gKey = `${item.cladeZh || ''}|${item.ord || ''}`;
        gPrimary = `${item.cladeZh || '植物界'} · ${item.ordZh || item.ord || '位置未定'}`;
        gSub = item.ord || '';
      } else {
        const famObj = state.famById.get(item.fid);
        const modSci = item.apg || famObj?.sci || '';
        const modZh = item.apgZh || (famObj ? taxonDisplayZh(famObj) : '') || modSci;
        gKey = `${item.ord || ''}|${modSci}`;
        gPrimary = `${item.ordZh || item.ord || ''} · ${modZh || modSci}`;
        gSub = [item.cladeZh, item.ord, modSci].filter(Boolean).join(' › ');
      }
      if (gKey !== lastGroupKey) {
        lastGroupKey = gKey;
        chunks.push(`
          <div class="phylo-group-head" role="heading" aria-level="2">
            <span class="phylo-group-title">🌿 ${esc(gPrimary)}</span>
            ${gSub ? `<span class="phylo-group-sub">${esc(gSub)}</span>` : ''}
          </div>`);
      }
      chunks.push(renderOneCard(item));
    }
    gridInnerHtml = chunks.join('');
  } else {
    gridInnerHtml = shown.map(renderOneCard).join('');
  }

  boxEl.innerHTML = `
    ${insectBannerHtml}
    ${crossRankHtml}
    <div class="taxon-grid">${gridInnerHtml}</div>
    ${items.length > ui.limit ? `
      <div class="load-more-wrap">
        <button type="button" id="btn-load-more" class="btn btn-soft">載入更多（剩餘 ${items.length - ui.limit} 筆）</button>
      </div>` : ''}
  `;

  wireBrowseInsectBanner(root, boxEl);

  boxEl.querySelectorAll('[data-open]').forEach((el) => {
    el.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      navigate(el.dataset.open);
    });
  });
  boxEl.querySelectorAll('[data-browse-cmp]').forEach((b) => {
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      toggleCompare(b.dataset.browseCmp);
      renderResults(root);
    });
  });
  boxEl.querySelectorAll('[data-browse-tag]').forEach((b) => {
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      const [rk, tid] = b.dataset.browseTag.split('|');
      openTagModal(rk, tid, () => renderBrowseView(root));
    });
  });
  boxEl.querySelectorAll('[data-card-tag]').forEach((b) => {
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      const t = b.dataset.cardTag;
      if (!ui.selectedTags.includes(t)) ui.selectedTags = [...ui.selectedTags, t];
      ui.limit = 60;
      renderBrowseView(root);
    });
  });
  boxEl.querySelector('#btn-load-more')?.addEventListener('click', () => {
    ui.limit += 80;
    renderResults(root);
  });
}

function wireBrowseInsectBanner(root, boxEl) {
  boxEl.querySelectorAll('[data-pick-insect]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const iid = Number(btn.dataset.pickInsect);
      if (!Number.isInteger(iid)) return;
      ui.insectId = iid;
      ui.query = '';
      ui.apgFilter = '';
      ui.limit = 60;
      const ht = getInsectHostTaxa(iid);
      ui.rank = ht.species.length ? 'species' : (ht.genera.length ? 'genus' : 'species');
      renderBrowseView(root);
    });
  });
  boxEl.querySelector('#btn-clear-insect-lock')?.addEventListener('click', () => {
    ui.insectId = null;
    ui.limit = 60;
    renderBrowseView(root);
  });
  boxEl.querySelectorAll('[data-ins-rank]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.rank = btn.dataset.insRank;
      ui.limit = 60;
      renderBrowseView(root);
    });
  });
}
