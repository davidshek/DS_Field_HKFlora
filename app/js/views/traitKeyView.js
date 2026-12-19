/**
 * View 2: Multi-Trait Organ Identification Key & Reverse Lookup
 * Modeled after CUHK Factsheet Pro & HKCWW:
 *   Organ (Habit / Stem / Leaf / Flower / Fruit + Cross-Organ Indumentum Overview)
 *   -> Attribute Group -> Trait Chips with live remaining HK plant counts
 *   -> Results tabbed by HK Families (Direct vs Inferred + Examples) | HK Genera | HK Species (with organ tags)
 */
import { esc, isBookmarked, isKnown, isSeen, isVaultUnlocked, state, taxonDisplayZh } from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { traitSvg } from '../svgIcons.js';
import { navigate, taxonUrl } from '../router.js';

const ORGAN_LABELS = {
  habit: '整體/習性',
  stem: '莖枝',
  leaf: '葉',
  flower: '花',
  fruit: '果',
  fern: '蕨類',
};

const ui = {
  activeOrgan: 'leaf',      // 'habit' | 'stem' | 'leaf' | 'flower' | 'fruit' | 'indumentum'
  selected: [],             // array of trait IDs
  resultRank: 'species',    // 'family' | 'genus' | 'species'
  traitSearch: '',
  limit: 60,
  expandedGroup: null,      // familyId or genusId currently expanded to list all matching species
};

export function renderTraitKeyView(root, params) {
  // Sync from URL query params if passed (e.g. from Glossary or highlighted term click!)
  if (params && (params.has('sel') || params.has('organ'))) {
    const selParam = params.get('sel');
    if (selParam !== null) {
      ui.selected = selParam.split(',').filter((id) => state.traitById.has(id));
      ui.limit = 60;
      ui.expandedGroup = null;
    }
    const orgParam = params.get('organ');
    if (orgParam) ui.activeOrgan = orgParam;
    else if (ui.selected.length === 1) {
      const t = state.traitById.get(ui.selected[0]);
      if (t) ui.activeOrgan = t.organ;
    }
  }

  const hkOnly = state.prefs.hkOnly;
  const allBaseSpecies = hkOnly ? state.species.filter((s) => s.hk) : state.species;
  const isFernScope = ui.activeOrgan === 'fern' || ui.selected.some((tid) => state.traitById.get(tid)?.organ === 'fern');
  const baseSpecies = isFernScope ? allBaseSpecies.filter((s) => s.fern) : allBaseSpecies;
  const matchedSpecies = ui.selected.length
    ? baseSpecies.filter((s) => ui.selected.every((tid) => s._trSet.has(tid)))
    : baseSpecies;

  // Compute remaining facet counts for every trait under current intersection
  const facetCounts = new Map();
  for (const s of matchedSpecies) {
    for (const tid of s.tr || []) {
      facetCounts.set(tid, (facetCounts.get(tid) || 0) + 1);
    }
  }

  const singleTrait = ui.selected.length === 1 ? state.traitById.get(ui.selected[0]) : null;
  const qNorm = normalizeSearch(ui.traitSearch);
  const vaultOpen = isVaultUnlocked();
  const seedOrgans = state.organs.filter((o) => o.id !== 'fern');
  const fernOrgan = vaultOpen ? state.organs.find((o) => o.id === 'fern') : null;
  const fernTraitCount = fernOrgan ? state.traits.filter((t) => t.organ === 'fern').length : 0;

  root.innerHTML = `
    <div class="page-hero">
      <div>
        <h1>器官特徵多條件篩選</h1>
        <p>${fernOrgan ? '先揀植物器官（習性／莖／葉／花／果）、全株披毛總覽，或切換最右側「<strong>🌿 蕨類專屬</strong>」獨立篩選香港 259 種蕨類！' : '先揀植物器官（習性／莖／葉／花／果）或「全株披毛總覽」，單選可反查香港科屬種與例子，連選多項可作野外即時辨認！'}</p>
      </div>
      <div class="search-box" style="max-width:290px;">
        <input id="trait-q" class="search-input" style="min-height:38px; padding:6px 34px 6px 12px; font-size:0.88rem;"
          value="${esc(ui.traitSearch)}" placeholder="${fernOrgan ? '快搜特徵詞（如：星狀毛、囊群蓋、網狀脈、stellate）' : '快搜特徵詞（如：星狀毛、三出脈、stellate）'}" />
        ${ui.traitSearch ? `<button type="button" id="trait-q-clear" class="search-clear">×</button>` : ''}
      </div>
    </div>

    <!-- Organ Tabs -->
    <div class="organ-tabs" id="organ-tabs" role="tablist">
      ${seedOrgans.map((o) => `
        <button type="button" class="organ-tab ${ui.activeOrgan === o.id ? 'active' : ''}" data-organ="${o.id}">
          <span>${esc(o.zh)}</span>
          <span style="font-size:0.75rem; opacity:0.8;">${esc(o.en.split(' ')[0])}</span>
        </button>
      `).join('')}
      <button type="button" class="organ-tab special ${ui.activeOrgan === 'indumentum' ? 'active' : ''}" data-organ="indumentum">
        ★ 全株披毛總覽 (18種)
      </button>
      ${fernOrgan ? `
        <button type="button" class="organ-tab fern-tab ${ui.activeOrgan === 'fern' ? 'active' : ''}" data-organ="fern">
          <span>🌿 蕨類專屬</span>
          <span style="font-size:0.74rem; opacity:0.86;">(${fernTraitCount}項)</span>
        </button>` : ''}
    </div>

    ${ui.activeOrgan === 'fern' && !qNorm ? `
      <div class="fern-scope-banner">
        <strong>🌿 蕨類植物專屬辨識模式</strong>：此分頁獨立列出蕨類生境、根狀莖與鱗片、葉片羽裂與二型性、葉脈、孢子囊群與囊群蓋特徵，目前篩選範圍鎖定為 <strong>${baseSpecies.length} 種${hkOnly ? '香港' : '港深'}蕨類</strong>（依據 KFBG 2003 及香港植物誌，絕不混入種子植物）。
      </div>` : ''}

    <!-- Trait Selector Panel -->
    <div id="trait-selector">
      ${renderTraitSelector(facetCounts, qNorm)}
    </div>

    <!-- Sticky Active Filter Summary -->
    <div class="active-traits-bar" id="active-bar">
      <strong style="font-size:0.88rem; color:var(--primary);">已選特徵 (${ui.selected.length})：</strong>
      ${ui.selected.length ? ui.selected.map((tid) => {
        const t = state.traitById.get(tid);
        return `<button type="button" class="pill active" data-remove-trait="${tid}">${esc(t?.zh || tid)} ×</button>`;
      }).join('') + `<button type="button" class="btn btn-sm" id="btn-clear-traits">清除全部</button>`
      : `<span style="font-size:0.84rem; color:var(--ink-3);">請從上方勾選 1 個或多個特徵開始篩選（目前範圍：${baseSpecies.length} 種${hkOnly ? '香港' : '港深'}${isFernScope ? '蕨類植物' : '植物'}）</span>`}
    </div>

    ${singleTrait ? renderSingleTraitBanner(singleTrait) : ''}

    <!-- Results Section -->
    <div id="trait-results">
      ${ui.selected.length ? renderMatchResults(matchedSpecies, hkOnly) : renderStarterHints()}
    </div>
  `;

  // Bind events
  const qEl = root.querySelector('#trait-q');
  qEl.addEventListener('input', (e) => {
    ui.traitSearch = e.target.value;
    root.querySelector('#trait-selector').innerHTML = renderTraitSelector(facetCounts, normalizeSearch(ui.traitSearch));
    bindTraitChips(root);
  });
  root.querySelector('#trait-q-clear')?.addEventListener('click', () => {
    ui.traitSearch = '';
    renderTraitKeyView(root);
  });

  root.querySelector('#organ-tabs').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-organ]');
    if (!b) return;
    ui.activeOrgan = b.dataset.organ;
    ui.traitSearch = '';
    renderTraitKeyView(root);
  });

  bindTraitChips(root);

  root.querySelector('#active-bar').addEventListener('click', (e) => {
    const rm = e.target.closest('[data-remove-trait]');
    if (rm) {
      ui.selected = ui.selected.filter((x) => x !== rm.dataset.removeTrait);
      ui.limit = 60;
      ui.expandedGroup = null;
      renderTraitKeyView(root);
      return;
    }
    if (e.target.closest('#btn-clear-traits')) {
      ui.selected = [];
      ui.limit = 60;
      ui.expandedGroup = null;
      renderTraitKeyView(root);
    }
  });

  bindResultsEvents(root);
}

function bindTraitChips(root) {
  root.querySelectorAll('[data-toggle-trait]').forEach((el) => {
    el.addEventListener('click', () => {
      const tid = el.dataset.toggleTrait;
      if (ui.selected.includes(tid)) {
        ui.selected = ui.selected.filter((x) => x !== tid);
      } else {
        ui.selected = [...ui.selected, tid];
      }
      ui.limit = 60;
      ui.expandedGroup = null;
      renderTraitKeyView(root);
    });
  });
}

function renderTraitSelector(facetCounts, qNorm) {
  // If user typed a search keyword, search across ALL organs + indumentum!
  if (qNorm) {
    const allList = [...state.indumentum, ...state.traits].filter((t) => {
      const hay = normalizeSearch(`${t.zh} ${t.zhAlt} ${t.en} ${t.enVar} ${t.defZh}`);
      return hay.includes(qNorm);
    });
    if (!allList.length) {
      return `<div class="empty-state" style="padding:20px;">搵唔到「${esc(ui.traitSearch)}」相關特徵詞。</div>`;
    }
    return `
      <div class="trait-group-box">
        <div class="trait-group-head">
          <span class="trait-group-title">搜尋結果（${allList.length} 項特徵）</span>
        </div>
        <div class="trait-chip-grid">
          ${allList.map((t) => renderChip(t, facetCounts.get(t.id) || 0)).join('')}
        </div>
      </div>`;
  }

  if (ui.activeOrgan === 'indumentum') {
    return `
      <div class="trait-group-box">
        <div class="trait-group-head">
          <span class="trait-group-title">全株披毛與表面特徵（跨器官總覽）</span>
          <span class="trait-group-en">Indumentum & Surface across Stem, Leaf, Flower & Fruit</span>
        </div>
        <div class="trait-chip-grid">
          ${state.indumentum.map((t) => renderChip(t, facetCounts.get(t.id) || 0)).join('')}
        </div>
      </div>`;
  }

  const groups = state.groups.filter((g) => g.organ === ui.activeOrgan);
  return groups.map((g) => {
    const list = state.traits.filter((t) => t.group === g.id);
    if (!list.length) return '';
    return `
      <div class="trait-group-box">
        <div class="trait-group-head">
          <span class="trait-group-title">${esc(g.zh)}</span>
          <span class="trait-group-en">${esc(g.en)}</span>
        </div>
        <div class="trait-chip-grid">
          ${list.map((t) => renderChip(t, facetCounts.get(t.id) || 0)).join('')}
        </div>
      </div>`;
  }).join('');
}

function renderChip(t, count) {
  const active = ui.selected.includes(t.id);
  const zero = !active && count === 0;
  return `
    <button type="button" class="trait-chip ${active ? 'active' : ''} ${zero ? 'zero' : ''}" data-toggle-trait="${t.id}" title="${esc(t.defZh)}">
      ${traitSvg(t.svg, 'trait-chip-svg')}
      <span>${esc(t.zh)}</span>
      <span class="trait-chip-en">${esc(t.en.split('/')[0].trim())}</span>
      <span class="trait-chip-cnt">${count}</span>
    </button>`;
}

function renderSingleTraitBanner(t) {
  return `
    <div class="trait-info-banner">
      <div class="trait-info-svg">${traitSvg(t.svg, 'w100')}</div>
      <div class="trait-info-body">
        <h3>${esc(t.zh)} · <span class="sci-name">${esc(t.en)}</span></h3>
        ${t.enVar ? `<div class="en-var">常見英文寫法：${esc(t.enVar)} ${t.zhAlt ? `｜ 中文異稱：${esc(t.zhAlt)}` : ''}</div>` : ''}
        <p>${esc(t.defZh)}</p>
        ${t.tip ? `<p class="trait-tip">🥾 野外貼士：${esc(t.tip)}</p>` : ''}
      </div>
    </div>`;
}

const STARTER_COMBOS = [
  { label: '★ 星狀毛（全株總覽）', sel: ['ind_stellate'], organ: 'indumentum' },
  { label: '★ 腺毛（全株總覽）', sel: ['ind_glandular'], organ: 'indumentum' },
  { label: '★ 糙伏毛（野牡丹科經典）', sel: ['ind_strigose'], organ: 'indumentum' },
  { label: '★ 丁字毛（木藍/四照花）', sel: ['ind_medifixed'], organ: 'indumentum' },
  { label: '🌱 對生葉 ＋ 離基三出脈', sel: ['leaf_opposite', 'leaf_3veined'], organ: 'leaf' },
  { label: '🌱 互生葉 ＋ 透明油點（芸香/紫金牛）', sel: ['leaf_alternate', 'leaf_gland_dots'], organ: 'leaf' },
  { label: '🌱 莖四棱 ＋ 葉對生', sel: ['stem_quadrangular', 'leaf_opposite'], organ: 'stem' },
  { label: '🌱 具白色乳汁 ＋ 互生葉', sel: ['habit_latex', 'leaf_alternate'], organ: 'habit' },
  { label: '🌿 蕨類：網狀脈 ＋ 根狀莖橫走', sel: ['fern_vein_net', 'fern_rhiz_creeping'], organ: 'fern' },
  { label: '🌿 蕨類：葉柄黑亮 ＋ 孢子囊群沿葉緣', sel: ['fern_stipe_dark', 'fern_sori_marginal'], organ: 'fern' },
  { label: '🌿 蕨類：孢子囊群線形 ＋ 一回羽狀', sel: ['fern_sori_linear', 'fern_div_1pinnate'], organ: 'fern' },
  { label: '🌿 蕨類：具圓腎形囊群蓋 ＋ 孢子囊群圓形', sel: ['fern_ind_reniform', 'fern_sori_round'], organ: 'fern' },
];

function renderStarterHints() {
  const vaultOpen = isVaultUnlocked();
  const visible = STARTER_COMBOS.map((c, i) => ({ c, i })).filter(({ c }) => vaultOpen || c.organ !== 'fern');
  return `
    <div class="card">
      <h3 style="margin:0 0 8px; color:var(--primary); font-size:1rem;">${vaultOpen ? '試下常見野外辨認組合、毛被反查或蕨類專屬篩選：' : '試下常見野外辨認組合或毛被反查：'}</h3>
      <div class="pill-bar">
        ${visible.map(({ c, i }) => `<button type="button" class="pill" data-quick-combo="${i}">${esc(c.label)}</button>`).join('')}
      </div>
    </div>
  `;
}

function renderMatchResults(matchedSpecies, hkOnly) {
  // Group matched species by HK Family & HK Genus, PLUS merge direct-mention Families/Genera!
  const directFamSet = new Set();
  const directGenSet = new Set();

  // Direct mention intersection across all selected traits
  const allFams = hkOnly ? state.families.filter((f) => f.hk) : state.families;
  const allGens = hkOnly ? state.genera.filter((g) => g.hk) : state.genera;
  for (const f of allFams) {
    const fSet = new Set(f.tr || []);
    if (ui.selected.every((tid) => fSet.has(tid))) directFamSet.add(f.id);
  }
  for (const g of allGens) {
    const gSet = new Set(g.tr || []);
    if (ui.selected.every((tid) => gSet.has(tid))) directGenSet.add(g.id);
  }

  const famMap = new Map();
  for (const fid of directFamSet) famMap.set(fid, { id: fid, direct: true, sps: [] });
  for (const s of matchedSpecies) {
    if (!s.fid) continue;
    if (!famMap.has(s.fid)) famMap.set(s.fid, { id: s.fid, direct: false, sps: [] });
    famMap.get(s.fid).sps.push(s);
  }
  const famRows = Array.from(famMap.values())
    .filter((r) => state.famById.has(r.id))
    .sort((a, b) => (b.direct - a.direct) || (b.sps.length - a.sps.length));

  const genMap = new Map();
  for (const gid of directGenSet) genMap.set(gid, { id: gid, direct: true, sps: [] });
  for (const s of matchedSpecies) {
    if (!s.gid) continue;
    if (!genMap.has(s.gid)) genMap.set(s.gid, { id: s.gid, direct: false, sps: [] });
    genMap.get(s.gid).sps.push(s);
  }
  const genRows = Array.from(genMap.values())
    .filter((r) => state.genById.has(r.id))
    .sort((a, b) => (b.direct - a.direct) || (b.sps.length - a.sps.length));

  const headerHtml = `
    <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; margin-bottom:12px;">
      <div class="segmented" id="res-rank-seg">
        <button type="button" data-res-rank="family" class="${ui.resultRank === 'family' ? 'active' : ''}">符合嘅科 (${famRows.length})</button>
        <button type="button" data-res-rank="genus" class="${ui.resultRank === 'genus' ? 'active' : ''}">符合嘅屬 (${genRows.length})</button>
        <button type="button" data-res-rank="species" class="${ui.resultRank === 'species' ? 'active' : ''}">符合嘅種 (${matchedSpecies.length})</button>
      </div>
      <span style="font-size:0.82rem; color:var(--ink-3);">提示：★ 代表該科／屬嘅描述原文已直接提及此特徵</span>
    </div>
  `;

  const hlParam = ui.selected[0] || '';

  if (ui.resultRank === 'family') {
    if (!famRows.length) return headerHtml + `<div class="empty-state">未搵到同時符合全部特徵嘅科。</div>`;
    return headerHtml + famRows.slice(0, ui.limit).map((r) => {
      const f = state.famById.get(r.id);
      const isExp = ui.expandedGroup === r.id;
      const exList = isExp ? r.sps : r.sps.slice(0, 4);
      return `
        <div class="result-card">
          <div class="taxon-card-head">
            <div>
              <a href="${taxonUrl('family', f.id, hlParam)}" class="taxon-zh">${esc(taxonDisplayZh(f) || f.sci)}</a>
              <span class="taxon-sci" style="margin-left:8px;">${esc(f.sci)}</span>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              ${r.direct ? `<span class="badge badge-direct">★ 科描述直接提及</span>` : ''}
              <span class="badge badge-both">${r.sps.length} 種符合</span>
            </div>
          </div>
          ${exList.length ? `
            <div class="example-links">
              <span style="font-size:0.78rem; color:var(--ink-3); align-self:center;">代表例子：</span>
              ${exList.map((s) => `<a href="${taxonUrl('species', s.id, hlParam)}" class="example-chip">${esc(taxonDisplayZh(s) || s.sShort)} <span class="sci-name">${esc(s.sShort)}</span></a>`).join('')}
              ${r.sps.length > 4 ? `<button type="button" class="btn btn-sm" data-expand-group="${r.id}">${isExp ? '收合' : `展開全部 ${r.sps.length} 種`}</button>` : ''}
            </div>` : ''}
        </div>`;
    }).join('');
  }

  if (ui.resultRank === 'genus') {
    if (!genRows.length) return headerHtml + `<div class="empty-state">未搵到同時符合全部特徵嘅屬。</div>`;
    return headerHtml + genRows.slice(0, ui.limit).map((r) => {
      const g = state.genById.get(r.id);
      const f = state.famById.get(g.fid);
      const isExp = ui.expandedGroup === r.id;
      const exList = isExp ? r.sps : r.sps.slice(0, 4);
      return `
        <div class="result-card">
          <div class="taxon-card-head">
            <div>
              <a href="${taxonUrl('genus', g.id, hlParam)}" class="taxon-zh">${esc(taxonDisplayZh(g) || g.sci)}</a>
              <span class="taxon-sci" style="margin-left:8px;">${esc(g.sci)}</span>
              ${f ? `<span class="badge badge-sz" style="margin-left:6px;">${esc(taxonDisplayZh(f) || f.sci)}</span>` : ''}
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              ${r.direct ? `<span class="badge badge-direct">★ 屬描述直接提及</span>` : ''}
              <span class="badge badge-both">${r.sps.length} 種符合</span>
            </div>
          </div>
          ${exList.length ? `
            <div class="example-links">
              <span style="font-size:0.78rem; color:var(--ink-3); align-self:center;">代表例子：</span>
              ${exList.map((s) => `<a href="${taxonUrl('species', s.id, hlParam)}" class="example-chip">${esc(taxonDisplayZh(s) || s.sShort)} <span class="sci-name">${esc(s.sShort)}</span></a>`).join('')}
              ${r.sps.length > 4 ? `<button type="button" class="btn btn-sm" data-expand-group="${r.id}">${isExp ? '收合' : `展開全部 ${r.sps.length} 種`}</button>` : ''}
            </div>` : ''}
        </div>`;
    }).join('');
  }

  // Species results
  if (!matchedSpecies.length) return headerHtml + `<div class="empty-state">未搵到同時符合呢 ${ui.selected.length} 項特徵嘅物種。試下移除其中一項條件。</div>`;
  const shown = matchedSpecies.slice(0, ui.limit);
  return headerHtml + `
    <div class="taxon-grid">
      ${shown.map((s) => {
        const f = state.famById.get(s.fid);
        // Show which organs carry selected ind_* traits!
        const organBadges = ui.selected
          .filter((tid) => tid.startsWith('ind_') && s.io?.[tid]?.length)
          .flatMap((tid) => s.io[tid].map((o) => `<span class="badge badge-direct">部位：${ORGAN_LABELS[o] || o}</span>`));

        const saved = isBookmarked('species', s.id);
        const seen = isSeen(s.id);
        const known = isKnown(s.id);
        return `
          <article class="taxon-card" data-open="${taxonUrl('species', s.id, hlParam)}">
            <div class="taxon-card-head">
              <div>
                <div class="taxon-zh">${esc(taxonDisplayZh(s) || s.sShort)} ${saved ? '<span title="已收藏">★</span>' : ''} ${seen ? '<span title="已見過">✓</span>' : ''} ${known ? '<span class="known-logo" title="已認得">🎓</span>' : ''}</div>
                <div class="taxon-sci">${esc(s.sShort || s.sci)}</div>
                ${isVaultUnlocked() && s.zhTW ? `<div style="font-size:0.76rem; color:var(--ink-3);">🇹🇼 台灣名：${esc(s.zhTW)}</div>` : ''}
              </div>
              <span class="badge ${s.src === 'both' ? 'badge-both' : 'badge-hk'}">${s.src === 'both' ? '中英對照' : '僅香港'}</span>
            </div>
            <div class="taxon-meta">
              ${f ? `<span class="badge badge-sz">${esc(taxonDisplayZh(f) || f.sci)}</span>` : ''}
              ${s.nat === '原生' ? `<span class="badge badge-native">原生</span>` : ''}
              ${isVaultUnlocked() && s.isPoison ? `<span class="badge badge-poison">☠️ 有毒</span>` : ''}
              ${isVaultUnlocked() && s.isHerb ? `<span class="badge badge-herb">🌿 中草藥</span>` : ''}
              ${known ? `<span class="badge badge-known">🎓 已認得</span>` : ''}
              ${organBadges.join('')}
            </div>
          </article>`;
      }).join('')}
    </div>
    ${matchedSpecies.length > ui.limit ? `<div class="load-more-wrap"><button type="button" id="btn-more-trait" class="btn btn-soft">載入更多（剩餘 ${matchedSpecies.length - ui.limit} 種）</button></div>` : ''}
  `;
}

function bindResultsEvents(root) {
  root.querySelectorAll('[data-res-rank]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.resultRank = b.dataset.resRank;
      ui.limit = 60;
      renderTraitKeyView(root);
    });
  });

  root.querySelectorAll('[data-expand-group]').forEach((b) => {
    b.addEventListener('click', () => {
      const id = b.dataset.expandGroup;
      ui.expandedGroup = ui.expandedGroup === id ? null : id;
      renderTraitKeyView(root);
    });
  });

  root.querySelectorAll('[data-open]').forEach((el) => {
    el.addEventListener('click', () => navigate(el.dataset.open));
  });

  root.querySelector('#btn-more-trait')?.addEventListener('click', () => {
    ui.limit += 80;
    renderTraitKeyView(root);
  });

  root.querySelectorAll('[data-quick-combo]').forEach((b) => {
    b.addEventListener('click', () => {
      const c = STARTER_COMBOS[Number(b.dataset.quickCombo)];
      if (!c) return;
      ui.selected = [...c.sel];
      ui.activeOrgan = c.organ;
      ui.resultRank = c.organ === 'fern' ? 'species' : 'family';
      renderTraitKeyView(root);
    });
  });
}
