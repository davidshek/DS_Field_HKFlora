/**
 * Quick Offline Dual Dictionary Modal (v3.4.0)
 * Switchable between:
 *   1. 📚 English Botanical Glossary (Kew × CSIRO Illustrated Plant Glossary × Botany Illustrated)
 *   2. 🏛️ Botanical Latin Etymology & Flower Lore (The Names of Plants × Plant Names Simplified ×
 *      A Portable Latin for Gardeners × The Complete Language of Flowers)
 *
 * Accessible from ANY page via topbar 📖 button, double-clicking English words in FOHK,
 * or clicking any Latin name component on Family/Genus/Species pages!
 */
import {
  esc,
  getBotanicalDict,
  getLatinDict,
  getMabberleyDict,
  lookupDictEntry,
  lookupLatinEntry,
  lookupMabberleyEntry,
  state,
} from './store.js';
import { normalizeSearch } from './s2t.js';
import { navigate, taxonUrl } from './router.js';

export const DICT_SOURCE_META = {
  Kew: { label: 'Kew Glossary', badge: 'badge-both', full: 'The Kew Plant Glossary (RBG Kew)' },
  CSIRO: { label: 'Illustrated Glossary', badge: 'badge-hk', full: 'Illustrated Plant Glossary (Enid Mayfield)' },
  BotanyIllus: { label: 'Botany Illustrated', badge: 'badge-direct', full: 'Botany Illustrated (Glimn-Lacy & Kaufman)' },
  Edie1978: { label: 'Edie Ferns 1978', badge: 'badge-fern', full: 'Ferns of Hong Kong (H. H. Edie, HKU Press, 1978)' },
};

export const LATIN_SOURCE_META = {
  Gledhill: { label: 'Names of Plants', badge: 'badge-both', full: 'The Names of Plants (David Gledhill, Cambridge Univ. Press)' },
  JohnsonSmith: { label: 'Plant Names Simplified', badge: 'badge-hk', full: 'Plant Names Simplified (A. T. Johnson & H. A. Smith)' },
  Harrison: { label: 'Latin for Gardeners', badge: 'badge-direct', full: 'A Portable Latin for Gardeners (Lorraine Harrison)' },
  Dietz: { label: 'Language of Flowers', badge: 'badge-native', full: 'The Complete Language of Flowers (S. Theresa Dietz)' },
};

// ---------------- English Botanical Dictionary Card & Search ----------------
export function renderDictEntryCard(entry, { compact = false } = {}) {
  return `
    <article class="dict-entry-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword">${esc(entry.t)}</h3>
          ${entry.a?.length ? `<span class="dict-aliases">(${esc(entry.a.join(', '))})</span>` : ''}
          ${entry.zh ? `<span class="badge badge-native" title="對應本 App 雙語特徵庫中文譯名">${esc(entry.zh)}</span>` : ''}
        </div>
        <div class="pill-bar" style="gap:4px;">
          ${(entry.defs || []).map((d) => {
            const meta = DICT_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
            return `<span class="badge ${meta.badge}" title="${esc(meta.full || d.s)}">${esc(meta.label)}</span>`;
          }).join('')}
        </div>
      </div>

      <div class="dict-defs-list">
        ${(entry.defs || []).map((d) => {
          const meta = DICT_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
          return `
            <div class="dict-def-item">
              ${(entry.defs.length > 1) ? `<span class="dict-def-src">${esc(meta.label)}:</span> ` : ''}
              <span>${esc(d.d)}</span>
            </div>`;
        }).join('')}
      </div>

      ${(entry.syn?.length || entry.opp?.length || entry.see?.length) ? `
        <div class="dict-xrefs">
          ${entry.syn?.length ? `
            <div class="dict-xref-row">
              <span class="dict-xref-lbl">＝ 同義：</span>
              ${entry.syn.map((x) => `<button type="button" class="example-chip" data-dict-jump="${esc(x)}">${esc(x)}</button>`).join('')}
            </div>` : ''}
          ${entry.opp?.length ? `
            <div class="dict-xref-row">
              <span class="dict-xref-lbl">↔ 反義：</span>
              ${entry.opp.map((x) => `<button type="button" class="example-chip" data-dict-jump="${esc(x)}">${esc(x)}</button>`).join('')}
            </div>` : ''}
          ${entry.see?.length ? `
            <div class="dict-xref-row">
              <span class="dict-xref-lbl">↗ 參見：</span>
              ${entry.see.map((x) => `<button type="button" class="example-chip" data-dict-jump="${esc(x)}">${esc(x)}</button>`).join('')}
            </div>` : ''}
        </div>` : ''}
    </article>
  `;
}

export function searchDictEntries(dict, rawQuery, limit = 30, sourceFilter = 'all', letterFilter = '') {
  const entries = dict?.entries || [];
  let pool = entries;
  if (sourceFilter === 'zh') {
    pool = pool.filter((e) => !!e.zh);
  } else if (sourceFilter && sourceFilter !== 'all') {
    pool = pool.filter((e) => e.defs.some((d) => d.s === sourceFilter));
  }
  if (letterFilter) {
    const lf = letterFilter.toLowerCase();
    pool = pool.filter((e) => e._k.startsWith(lf));
  }

  const qRaw = (rawQuery || '').trim();
  if (!qRaw) return { exact: null, items: pool.slice(0, limit), total: pool.length };

  const qLow = qRaw.toLowerCase();
  const qNorm = normalizeSearch(qRaw);
  const exact = lookupDictEntry(qRaw);

  const prefixHits = [];
  const subHits = [];
  const defHits = [];

  for (const e of pool) {
    if (exact && e._k === exact._k) continue;
    if (e._k.startsWith(qLow) || (e.a || []).some((a) => a.toLowerCase().startsWith(qLow))) {
      prefixHits.push(e);
    } else if (e._q.includes(qLow) || (qNorm && e._q.includes(qNorm))) {
      subHits.push(e);
    } else if (qLow.length >= 3 && e._d.includes(qLow)) {
      defHits.push(e);
    }
  }

  const combined = [...prefixHits, ...subHits, ...defHits];
  const exactOk = exact && pool.includes(exact) ? exact : null;
  const total = combined.length + (exactOk ? 1 : 0);
  return {
    exact: exactOk,
    items: combined.slice(0, exactOk ? Math.max(0, limit - 1) : limit),
    total,
  };
}

// ---------------- Botanical Latin Etymology & Flower Lore Cards & Search (v3.4.0) ----------------
export function renderLatinEntryCard(entry, { compact = false } = {}) {
  return `
    <article class="dict-entry-card latin-entry-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword sci-name">${esc(entry.t)}</h3>
          ${entry.p ? `<span class="etym-pron" title="英語植物學發音指南">[${esc(entry.p)}]</span>` : ''}
          ${entry.v?.length ? `<span class="etym-variants">${esc(entry.v.join(', '))}</span>` : ''}
        </div>
        <div class="pill-bar" style="gap:4px;">
          ${(entry.defs || []).map((d) => {
            const meta = LATIN_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
            return `<span class="badge ${meta.badge}" title="${esc(meta.full || d.s)}">${esc(meta.label)}</span>`;
          }).join('')}
        </div>
      </div>

      <div class="dict-defs-list">
        ${(entry.defs || []).map((d) => {
          const meta = LATIN_SOURCE_META[d.s] || { label: d.s, badge: 'badge-sz' };
          return `
            <div class="dict-def-item">
              ${(entry.defs.length > 1) ? `<span class="dict-def-src">${esc(meta.label)}:</span> ` : ''}
              <span>${esc(d.d)}</span>
            </div>`;
        }).join('')}
      </div>
    </article>
  `;
}

export function renderFlowerLoreCard(item, { compact = false, matchLabel = '' } = {}) {
  return `
    <article class="dict-entry-card flower-lore-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword sci-name">🌸 ${esc(item.sci)}</h3>
          ${item.no ? `<span class="etym-variants">No. ${esc(item.no)}</span>` : ''}
          ${matchLabel ? `<span class="badge badge-sz">${esc(matchLabel)}</span>` : ''}
        </div>
        <span class="badge badge-native" title="The Complete Language of Flowers (S. Theresa Dietz)">Language of Flowers</span>
      </div>
      ${item.cn?.length ? `<div style="font-size:0.79rem; color:var(--ink-3); margin-bottom:5px;">俗名：${esc(item.cn.join(' · '))}</div>` : ''}
      ${item.m ? `<div class="dict-def-item"><span class="dict-def-src">花語象徵 (Symbolic Meanings)：</span>${esc(item.m)}</div>` : ''}
      ${item.pw ? `<div class="dict-def-item"><span class="dict-def-src">傳統寓意 (Possible Powers)：</span>${esc(item.pw)}</div>` : ''}
      ${item.f ? `<div class="dict-def-item"><span class="dict-def-src">民俗與典故 (Folklore & Facts)：</span>${esc(item.f)}</div>` : ''}
    </article>
  `;
}

export function searchLatinEntries(dict, rawQuery, limit = 30, sourceFilter = 'all', letterFilter = '') {
  const qRaw = (rawQuery || '').trim();
  const qLow = qRaw.toLowerCase();

  // Flower lore only mode
  if (sourceFilter === 'Dietz') {
    let lpool = dict?.lore || [];
    if (letterFilter) {
      const lf = letterFilter.toLowerCase();
      lpool = lpool.filter((x) => x._k.startsWith(lf));
    }
    if (!qLow) return { exact: null, items: [], loreHits: lpool.slice(0, limit), total: lpool.length, isLoreOnly: true };
    const hits = [];
    for (const x of lpool) {
      if (x._k.startsWith(qLow) || x._q.includes(qLow)) hits.push(x);
    }
    return { exact: null, items: [], loreHits: hits.slice(0, limit), total: hits.length, isLoreOnly: true };
  }

  let pool = dict?.entries || [];
  if (sourceFilter && sourceFilter !== 'all') {
    pool = pool.filter((e) => e.defs.some((d) => d.s === sourceFilter));
  }
  if (letterFilter) {
    const lf = letterFilter.toLowerCase();
    pool = pool.filter((e) => e._k.startsWith(lf));
  }

  if (!qLow) {
    return { exact: null, items: pool.slice(0, limit), loreHits: [], total: pool.length, isLoreOnly: false };
  }

  const exact = lookupLatinEntry(qRaw);
  const prefixHits = [];
  const subHits = [];
  const defHits = [];

  for (const e of pool) {
    if (exact && e._k === exact._k) continue;
    if (e._k.startsWith(qLow) || (e.v || []).some((v) => v.toLowerCase().startsWith(qLow))) {
      prefixHits.push(e);
    } else if (e._q.includes(qLow)) {
      subHits.push(e);
    } else if (qLow.length >= 3 && e._d.includes(qLow)) {
      defHits.push(e);
    }
  }

  // Also find matching Flower Lore items when sourceFilter === 'all'
  const loreHits = [];
  if (sourceFilter === 'all' && qLow.length >= 3) {
    for (const x of dict?.lore || []) {
      if (x._k === qLow || x._k.startsWith(qLow + ' ') || x._k.startsWith(qLow)) {
        loreHits.push(x);
        if (loreHits.length >= 4) break;
      }
    }
  }

  const combined = [...prefixHits, ...subHits, ...defHits];
  const exactOk = exact && pool.includes(exact) ? exact : null;
  const total = combined.length + (exactOk ? 1 : 0);
  return {
    exact: exactOk,
    items: combined.slice(0, exactOk ? Math.max(0, limit - 1) : limit),
    loreHits,
    total,
    isLoreOnly: false,
  };
}

export const MAB_KIND_META = {
  f: { label: '拉丁科 Family', badge: 'badge-both' },
  g: { label: '拉丁屬 Genus', badge: 'badge-hk' },
  s: { label: '異名 Synonym =', badge: 'badge-protected' },
  c: { label: '俗名／商業名', badge: 'badge-sz' },
};

/** Resolve a Mabberley headword to an internal Family/Genus link in this App if available! */
export function findLocalTaxonForMabberley(entry) {
  if (!entry || !entry.t) return null;
  const k = entry.t.toLowerCase().replace(/[^a-z]/g, '');
  if (!k) return null;
  if (entry.k === 'f') {
    const f = state.famById.get(`F_${k}`);
    if (f) return { rank: 'family', id: f.id, item: f };
  } else if (entry.k === 'g') {
    const g = state.genById.get(`G_${k}`);
    if (g) return { rank: 'genus', id: g.id, item: g };
  }
  return null;
}

export function renderMabberleyEntryCard(entry, { compact = false, showLocalLink = true } = {}) {
  const meta = MAB_KIND_META[entry.k] || { label: '條目', badge: 'badge-sz' };
  const local = showLocalLink ? findLocalTaxonForMabberley(entry) : null;
  return `
    <article class="dict-entry-card mab-entry-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword ${entry.k !== 'c' ? 'sci-name' : ''}">${esc(entry.t)}</h3>
          ${entry.fam ? `<button type="button" class="badge badge-sz" data-dict-jump="${esc(entry.fam)}" title="按此查閱所屬科 ${esc(entry.fam)}" style="cursor:pointer;">${esc(entry.fam)}</button>` : ''}
          ${entry.p ? `<span class="etym-variants">p.${esc(entry.p)}</span>` : ''}
        </div>
        <div class="pill-bar" style="gap:4px;">
          <span class="badge ${meta.badge}">${meta.label}</span>
          ${local ? `<a href="${taxonUrl(local.rank, local.id)}" class="btn btn-sm btn-soft" data-mab-local style="min-height:22px; padding:1px 7px; font-size:0.72rem;">本 App 詳情 →</a>` : ''}
        </div>
      </div>

      <div class="dict-defs-list">
        <div class="dict-def-item" style="line-height:1.6;">${esc(entry.d)}</div>
      </div>

      ${entry.eq?.length ? `
        <div class="dict-xrefs">
          <div class="dict-xref-row">
            <span class="dict-xref-lbl">＝ 現歸入／同義：</span>
            ${entry.eq.map((x) => `<button type="button" class="example-chip" data-dict-jump="${esc(x)}">${esc(x)} →</button>`).join('')}
          </div>
        </div>` : ''}
    </article>
  `;
}

export function renderMabberleyAuthorCard(a, { compact = false } = {}) {
  return `
    <article class="dict-entry-card mab-author-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword">${esc(a.a)}</h3>
          ${a.v?.length ? `<span class="etym-variants">變體：${esc(a.v.join(', '))}</span>` : ''}
        </div>
        <span class="badge badge-direct">👤 植物命名人 Author</span>
      </div>
      <div class="dict-def-item" style="margin-top:4px;">${esc(a.n)}</div>
    </article>
  `;
}

export function renderMabberleyAbbrevCard(ab, { compact = false } = {}) {
  return `
    <article class="dict-entry-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <h3 class="dict-headword" style="font-family:ui-monospace,Consolas,monospace;">${esc(ab.a)}</h3>
        <span class="badge badge-sz">🔤 書中縮寫</span>
      </div>
      <div class="dict-def-item" style="margin-top:4px;">${esc(ab.d)}</div>
    </article>
  `;
}

export function searchMabberleyEntries(mab, rawQuery, limit = 40, kindFilter = 'all', letterFilter = '') {
  const qRaw = (rawQuery || '').trim();
  const qLow = qRaw.toLowerCase();
  const lf = (letterFilter || '').toLowerCase();

  if (kindFilter === 'authors') {
    let pool = mab?.authors || [];
    if (lf) pool = pool.filter((a) => a._k.startsWith(lf));
    if (!qLow) return { exact: null, items: pool.slice(0, limit), authorHits: [], total: pool.length, mode: 'authors' };
    const pref = [];
    const sub = [];
    for (const a of pool) {
      if (a._k === qLow || a._k.startsWith(qLow)) pref.push(a);
      else if (a._q.includes(qLow)) sub.push(a);
    }
    const all = [...pref, ...sub];
    return { exact: null, items: all.slice(0, limit), authorHits: [], total: all.length, mode: 'authors' };
  }

  if (kindFilter === 'abbrevs') {
    let pool = mab?.abbrevs || [];
    if (lf) pool = pool.filter((a) => a._k.startsWith(lf));
    if (!qLow) return { exact: null, items: pool.slice(0, limit), authorHits: [], total: pool.length, mode: 'abbrevs' };
    const pref = [];
    const sub = [];
    for (const a of pool) {
      if (a._k === qLow || a._k.startsWith(qLow)) pref.push(a);
      else if (a._q.includes(qLow)) sub.push(a);
    }
    const all = [...pref, ...sub];
    return { exact: null, items: all.slice(0, limit), authorHits: [], total: all.length, mode: 'abbrevs' };
  }

  let pool = mab?.entries || [];
  if (kindFilter && kindFilter !== 'all') {
    pool = pool.filter((e) => e.k === kindFilter);
  }
  if (lf) {
    pool = pool.filter((e) => e._k.replace(/^[×x]\s*/, '').startsWith(lf));
  }

  if (!qLow) {
    return { exact: null, items: pool.slice(0, limit), authorHits: [], total: pool.length, mode: 'entries' };
  }

  const exactHit = lookupMabberleyEntry(qRaw)?.entry || null;
  const exactOk = exactHit && (!kindFilter || kindFilter === 'all' || exactHit.k === kindFilter) && (!lf || exactHit._k.replace(/^[×x]\s*/, '').startsWith(lf)) ? exactHit : null;

  const pref = [];
  const sub = [];
  const bodyHits = [];
  for (const e of pool) {
    if (exactOk && e === exactOk) continue;
    if (e._k.startsWith(qLow)) {
      pref.push(e);
    } else if (e._q.includes(qLow)) {
      sub.push(e);
    } else if (qLow.length >= 3 && bodyHits.length < 150 && e._d.includes(qLow)) {
      bodyHits.push(e);
    }
  }

  // When searching 'all', also surface exact/prefix Author abbreviation matches (e.g. user types "Merr." or "Hance")
  const authorHits = [];
  if (kindFilter === 'all' && qLow.length >= 2) {
    for (const a of mab?.authors || []) {
      if (a._k === qLow || a._k === qLow.replace(/\s+/g, '') || (qLow.length >= 3 && a._k.startsWith(qLow))) {
        authorHits.push(a);
        if (authorHits.length >= 4) break;
      }
    }
  }

  const combined = [...pref, ...sub, ...bodyHits];
  const total = combined.length + (exactOk ? 1 : 0);
  return {
    exact: exactOk,
    items: combined.slice(0, exactOk ? Math.max(0, limit - 1) : limit),
    authorHits,
    total,
    mode: 'entries',
  };
}

// ---------------- A Dictionary of Bible Plants (Musselman, 2012) Cards & Bilingual Search (v3.9.0) ----------------
export function renderBiblePlantCard(entry, { compact = false, matchLabel = '', showLocalLinks = true } = {}) {
  const paras = String(entry.d || '').split('\n').map((p) => p.trim()).filter(Boolean);
  const links = showLocalLinks ? (entry._localLinks || []) : [];
  const tsts = entry.tst || [];
  return `
    <article class="dict-entry-card bible-entry-card ${compact ? 'compact' : ''}">
      <div class="dict-entry-head">
        <div style="display:flex; align-items:baseline; flex-wrap:wrap; gap:6px 10px;">
          <h3 class="dict-headword">✝️ ${esc(entry.t)}</h3>
          ${entry.sci ? `<span class="sci-name" style="font-size:0.86rem; color:var(--primary); font-weight:600;">${esc(entry.sci)}</span>` : ''}
          ${entry.p ? `<span class="etym-variants">p.${esc(entry.p)}</span>` : ''}
        </div>
        <div class="pill-bar" style="gap:4px;">
          ${matchLabel ? `<span class="badge badge-direct">${esc(matchLabel)}</span>` : ''}
          ${tsts.includes('OT') ? `<span class="badge badge-ochre-soft">📜 舊約 OT</span>` : ''}
          ${tsts.includes('NT') ? `<span class="badge badge-both">✝️ 新約 NT</span>` : ''}
        </div>
      </div>

      ${entry.q ? `<div class="bible-scripture-box">${esc(entry.q)}</div>` : ''}

      ${paras.length ? `
        <div class="bible-text-en" style="display:grid; gap:7px; font-size:${compact ? '0.85rem' : '0.9rem'}; line-height:1.66; color:var(--ink); margin-top:6px;">
          ${paras.map((p) => `<p style="margin:0;">${esc(p)}</p>`).join('')}
        </div>` : ''}

      ${entry.bk?.length ? `
        <div class="pill-bar" style="gap:4px; margin-top:8px;">
          <span style="font-size:0.74rem; color:var(--ink-3); font-weight:700;">📖 提及經卷：</span>
          ${entry.bk.map((b) => `<button type="button" class="example-chip" data-dict-jump="${esc(b)}" title="按此篩選提及 ${esc(b)} 的聖經植物">${esc(b)}</button>`).join('')}
        </div>` : ''}

      ${links.length ? `
        <div class="pill-bar" style="gap:5px; margin-top:8px; padding-top:7px; border-top:1px dashed var(--border);">
          <span style="font-size:0.75rem; color:var(--primary); font-weight:700;">🌿 本 App 對應植物：</span>
          ${links.slice(0, 6).map((lk) => `
            <a href="${taxonUrl(lk.rank, lk.id)}" class="badge ${lk.exact ? 'badge-native' : 'badge-hk'}" data-mab-local style="text-decoration:none;">
              ${esc(lk.zh)} <span class="sci-name" style="opacity:0.85;">${esc(lk.sci)}</span>${lk.rank === 'genus' ? ' (同屬)' : ''} →
            </a>`).join('')}
        </div>` : ''}
    </article>
  `;
}

export function searchBiblePlants(bibleEntries, rawQuery, limit = 90, filter = 'all', letterFilter = '') {
  let pool = bibleEntries || [];
  if (filter === 'local') {
    pool = pool.filter((e) => (e._localLinks || []).length > 0);
  } else if (filter === 'OT' || filter === 'NT') {
    pool = pool.filter((e) => (e.tst || []).includes(filter));
  }
  if (letterFilter) {
    const lf = letterFilter.toLowerCase();
    pool = pool.filter((e) => e._k.startsWith(lf));
  }

  const qRaw = (rawQuery || '').trim();
  if (!qRaw) {
    return { items: pool.slice(0, limit), total: pool.length };
  }
  const qLow = qRaw.toLowerCase();
  const qNorm = normalizeSearch(qRaw);

  const exactHits = [];
  const metaHits = [];
  const bodyHits = [];
  for (const e of pool) {
    if (e._k === qLow || e._k.startsWith(qLow)) {
      exactHits.push(e);
    } else if ((qNorm && e._q.includes(qNorm)) || e._q.includes(qLow)) {
      metaHits.push(e);
    } else if (qLow.length >= 2 && e._d.includes(qLow)) {
      bodyHits.push(e);
    }
  }
  const combined = [...exactHits, ...metaHits, ...bodyHits];
  return { items: combined.slice(0, limit), total: combined.length };
}

// ---------------- Global Quick-Lookup Modal (EN Glossary <-> Latin Etymology <-> Mabberley <-> Bible Plants) ----------------
function ensureDictDialog() {
  let dlg = document.getElementById('dict-dialog');
  if (!dlg) {
    dlg = document.createElement('dialog');
    dlg.id = 'dict-dialog';
    dlg.className = 'modal-dialog modal-wide';
    dlg.innerHTML = `
      <div class="modal-card">
        <div class="modal-head">
          <h2 id="dict-dialog-title">📖 離線植物詞典與拉丁詞源</h2>
          <button type="button" class="btn-close" data-close-dialog>&times;</button>
        </div>
        <div class="modal-body" id="dict-dialog-body"></div>
      </div>
    `;
    document.body.appendChild(dlg);
  }
  return {
    dlg,
    titleEl: dlg.querySelector('#dict-dialog-title'),
    body: dlg.querySelector('#dict-dialog-body'),
  };
}

export async function openDictModal(initialQuery = '', { mode = 'en' } = {}) {
  const { dlg, titleEl, body } = ensureDictDialog();
  if (!dlg || !body) return;

  let curMode = mode === 'latin' ? 'latin' : mode === 'mabberley' ? 'mabberley' : mode === 'bible' ? 'bible' : 'en';
  let query = (initialQuery || '').trim();
  let enDict = state.botanicalDict || null;
  let latinDict = state.latinDict || null;
  let mabDict = state.mabberley || null;

  if (!dlg.open) dlg.showModal();

  const ensureLoaded = async () => {
    if (curMode === 'en' && !enDict) {
      body.innerHTML = `<div class="loading-screen" style="padding:30px;"><div class="spinner"></div><p>載入離線英文植物詞典…</p></div>`;
      enDict = await getBotanicalDict();
    } else if ((curMode === 'latin' || curMode === 'bible') && !latinDict) {
      body.innerHTML = `<div class="loading-screen" style="padding:30px;"><div class="spinner"></div><p>載入離線拉丁詞源與聖經植物詞典…</p></div>`;
      latinDict = await getLatinDict();
    } else if (curMode === 'mabberley' && !mabDict) {
      body.innerHTML = `<div class="loading-screen" style="padding:30px;"><div class="spinner"></div><p>載入《Mabberley's Plant-Book (4th ed.)》世界科屬大詞典（25,700+ 條）…</p></div>`;
      mabDict = await getMabberleyDict();
    }
  };

  const renderBody = async () => {
    if (titleEl) {
      titleEl.textContent = curMode === 'latin'
        ? '🏛️ 拉丁學名詞源與花語典故（4 本權威參考書）'
        : curMode === 'mabberley'
          ? "📘 Mabberley's Plant-Book（4th ed.）世界維管植物科屬與命名人詞典"
          : curMode === 'bible'
            ? '✝️ 聖經植物詞典（A Dictionary of Bible Plants）'
            : '📖 英文植物專用詞典（Kew × CSIRO × Botany Illustrated）';
    }
    try {
      await ensureLoaded();
    } catch (err) {
      body.innerHTML = `<div class="empty-state">暫時未能載入詞典（${esc(err?.message || '網絡或快取異常')}）。<br/><span style="font-size:0.82rem; color:var(--ink-3);">請確認已重新整理頁面或到「野外紀錄 → 備份與離線包」更新離線包。</span></div>`;
      return;
    }

    const enCount = state.vaultStats?.dictTerms || enDict?.stats?.totalTerms || 5453;
    const latinCount = state.vaultStats?.latinTerms || latinDict?.stats?.totalTerms || 19842;
    const mabCount = state.vaultStats?.mabEntries || mabDict?.stats?.totalEntries || 25746;
    const bibleCount = state.vaultStats?.biblePlants || latinDict?.biblePlants?.length || 87;

    let resultsHtml = '';
    if (curMode === 'en') {
      const { exact, items, total } = searchDictEntries(enDict, query, 18);
      if (!query) {
        resultsHtml = `
          <div class="card" style="background:var(--bg-alt); padding:12px 14px;">
            <div style="font-size:0.84rem; font-weight:700; color:var(--primary); margin-bottom:7px;">💡 常見 FOHK 植物誌英文術語（點擊試查）：</div>
            <div class="pill-bar" style="gap:6px;">
              ${['acuminate', 'cuneate', 'glabrous', 'puberulent', 'stellate', 'stipule', 'petiole', 'caducous', 'chartaceous', 'coriaceous', 'actinomorphic', 'indusium', 'rhizome', 'panicle', 'corymb', 'pneumatophore'].map((w) =>
                `<button type="button" class="example-chip" data-dict-jump="${w}">${w}</button>`
              ).join('')}
            </div>
          </div>`;
      } else if (!exact && !items.length) {
        resultsHtml = `
          <div class="empty-state">
            英文植物詞典暫無「${esc(query)}」的直接條目。<br/>
            <span style="font-size:0.82rem; color:var(--ink-3);">如係植物拉丁科屬名、異名或命名人縮寫，可一鍵切換查詢！</span><br/><br/>
            <div style="display:flex; justify-content:center; gap:8px; flex-wrap:wrap;">
              <button type="button" class="btn btn-soft btn-sm" data-switch-mode="latin">🏛️ 改查拉丁詞源「${esc(query)}」→</button>
              <button type="button" class="btn btn-soft btn-sm" data-switch-mode="mabberley">📘 改查 Mabberley「${esc(query)}」→</button>
            </div>
          </div>`;
      } else {
        resultsHtml = `
          ${exact ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary);">🎯 精準匹配：</div>${renderDictEntryCard(exact, { compact: true })}` : ''}
          ${items.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-3); margin-top:${exact ? '4px' : '0'};">${exact ? '相關／同字首詞條' : `共找到 ${total} 個符合詞條`}（顯示前 ${items.length} 項）：</div>${items.map((e) => renderDictEntryCard(e, { compact: true })).join('')}` : ''}`;
      }
    } else if (curMode === 'latin') {
      const { exact, items, loreHits, total } = searchLatinEntries(latinDict, query, 18);
      if (!query) {
        resultsHtml = `
          <div class="card" style="background:var(--bg-alt); padding:12px 14px;">
            <div style="font-size:0.84rem; font-weight:700; color:var(--primary); margin-bottom:7px;">🏛️ 常見香港植物拉丁學名詞根（點擊試查）：</div>
            <div class="pill-bar" style="gap:6px;">
              ${['Ficus', 'microcarpa', 'Acacia', 'confusa', 'Adiantum', 'Camellia', 'sinensis', 'Bauhinia', 'variegata', 'Melastoma', 'Nephrolepis', 'Blechnum', 'hongkongensis', 'tomentosa', 'axillaris', 'Morus'].map((w) =>
                `<button type="button" class="example-chip" data-dict-jump="${w}">${w}</button>`
              ).join('')}
            </div>
          </div>`;
      } else if (!exact && !items.length && !loreHits.length) {
        resultsHtml = `
          <div class="empty-state">
            4 本拉丁詞源參考書暫無「${esc(query)}」的直接條目。<br/>
            <span style="font-size:0.82rem; color:var(--ink-3);">可試輸入較短拉丁字根，或切換至 Mabberley 查閱科屬分類、異名與命名人！</span><br/><br/>
            <div style="display:flex; justify-content:center; gap:8px; flex-wrap:wrap;">
              <button type="button" class="btn btn-soft btn-sm" data-switch-mode="mabberley">📘 改查 Mabberley「${esc(query)}」→</button>
              <button type="button" class="btn btn-soft btn-sm" data-switch-mode="en">📚 改查英文植物詞典 →</button>
            </div>
          </div>`;
      } else {
        resultsHtml = `
          ${exact ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary);">🎯 精準詞源匹配：</div>${renderLatinEntryCard(exact, { compact: true })}` : ''}
          ${loreHits.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary); margin-top:4px;">🌸 花語與文化典故（Language of Flowers）：</div>${loreHits.map((x) => renderFlowerLoreCard(x, { compact: true })).join('')}` : ''}
          ${items.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-3); margin-top:${exact || loreHits.length ? '4px' : '0'};">${exact ? '相關／同字首拉丁詞條' : `共找到 ${total} 個符合詞條`}（顯示前 ${items.length} 項）：</div>${items.map((e) => renderLatinEntryCard(e, { compact: true })).join('')}` : ''}`;
      }
    } else if (curMode === 'mabberley') {
      const { exact, items, authorHits, total } = searchMabberleyEntries(mabDict, query, 18, 'all');
      if (!query) {
        resultsHtml = `
          <div class="card" style="background:var(--bg-alt); padding:12px 14px;">
            <div style="font-size:0.84rem; font-weight:700; color:var(--primary); margin-bottom:7px;">📘 Mabberley 世界科屬、異名與命名人快查（點擊試查）：</div>
            <div class="pill-bar" style="gap:6px;">
              ${['Sapindaceae', 'Ficus', 'Acacia', 'Fadyenia', 'Adoxa', 'Camellia', 'Bauhinia', 'banyan', 'Merr.', 'Hance', 'Benth.', 'Hook.f.'].map((w) =>
                `<button type="button" class="example-chip" data-dict-jump="${w}">${w}</button>`
              ).join('')}
            </div>
          </div>`;
      } else if (!exact && !items.length && !authorHits.length) {
        resultsHtml = `
          <div class="empty-state">
            Mabberley's Plant-Book 暫無「${esc(query)}」的直接條目。<br/>
            <span style="font-size:0.82rem; color:var(--ink-3);">如查詢種加詞字根（如 <code>microcarpa</code>）請切換至拉丁詞源庫！</span><br/><br/>
            <button type="button" class="btn btn-soft btn-sm" data-switch-mode="latin">🏛️ 改查拉丁學名詞源「${esc(query)}」→</button>
          </div>`;
      } else {
        resultsHtml = `
          ${exact ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary);">🎯 精準科屬／條目匹配：</div>${renderMabberleyEntryCard(exact, { compact: true })}` : ''}
          ${authorHits.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary); margin-top:4px;">👤 匹配植物命名人縮寫：</div>${authorHits.map((a) => renderMabberleyAuthorCard(a, { compact: true })).join('')}` : ''}
          ${items.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-3); margin-top:${exact || authorHits.length ? '4px' : '0'};">${exact ? '相關／同字首條目' : `共找到 ${total} 個符合條目`}（顯示前 ${items.length} 項）：</div>${items.map((e) => renderMabberleyEntryCard(e, { compact: true })).join('')}` : ''}`;
      }
    } else if (curMode === 'bible') {
      const { items, total } = searchBiblePlants(latinDict?.biblePlants || [], query, 15, 'all', '');
      if (!query) {
        resultsHtml = `
          <div class="card" style="background:var(--bg-alt); padding:12px 14px;">
            <div style="font-size:0.84rem; font-weight:700; color:var(--primary); margin-bottom:7px;">✝️ 聖經植物中英文及經卷快查（點擊試查）：</div>
            <div class="pill-bar" style="gap:6px;">
              ${['Fig', 'Acacia', 'Pomegranate', 'Olive', 'Mustard', 'Cedar of Lebanon', 'Aloes', 'Saffron', '無花果', '石榴', '沉香', 'Song of Solomon'].map((w) =>
                `<button type="button" class="example-chip" data-dict-jump="${w}">${w}</button>`
              ).join('')}
            </div>
          </div>`;
      } else if (!items.length) {
        resultsHtml = `
          <div class="empty-state">
            《A Dictionary of Bible Plants》暫無與「${esc(query)}」相符的植物。<br/>
            <span style="font-size:0.82rem; color:var(--ink-3);">可試用植物拉丁屬名（如 <code>Ficus</code>, <code>Acacia</code>, <code>Punica</code>）、英文名、對應中文名或經卷名（如 <code>Isaiah</code>）。</span>
          </div>`;
      } else {
        resultsHtml = `
          <div style="font-size:0.78rem; font-weight:700; color:var(--ink-3);">共找到 ${total} 種聖經植物（顯示前 ${items.length} 項）：</div>
          ${items.map((e) => renderBiblePlantCard(e, { compact: true })).join('')}`;
      }
    }

    const fullRoute = curMode === 'latin'
      ? `#/glossary?tab=latin${query ? `&q=${encodeURIComponent(query)}` : ''}`
      : curMode === 'mabberley'
        ? `#/glossary?tab=mabberley${query ? `&q=${encodeURIComponent(query)}` : ''}`
        : curMode === 'bible'
          ? `#/glossary?tab=bible${query ? `&q=${encodeURIComponent(query)}` : ''}`
          : `#/glossary?tab=dict${query ? `&q=${encodeURIComponent(query)}` : ''}`;

    body.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:11px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div class="segmented" id="dict-modal-mode-seg" style="flex-wrap:wrap;">
            <button type="button" data-dmode="en" class="${curMode === 'en' ? 'active' : ''}">📚 英文詞典 (${enCount.toLocaleString()})</button>
            <button type="button" data-dmode="latin" class="${curMode === 'latin' ? 'active' : ''}">🏛️ 拉丁詞源 (${latinCount.toLocaleString()})</button>
            <button type="button" data-dmode="mabberley" class="${curMode === 'mabberley' ? 'active' : ''}">📘 Mabberley (${mabCount.toLocaleString()})</button>
            <button type="button" data-dmode="bible" class="${curMode === 'bible' ? 'active' : ''}">✝️ 聖經植物 (${bibleCount})</button>
          </div>
          <a href="${fullRoute}" id="dict-open-full" class="btn btn-sm btn-soft">${curMode === 'latin' ? '🏛️ 完整拉丁詞典 →' : curMode === 'mabberley' ? '📘 完整 Mabberley →' : curMode === 'bible' ? '✝️ 完整聖經植物 →' : '📚 完整英文詞典 →'}</a>
        </div>

        <div class="search-box">
          <input id="dict-modal-input" class="search-input" type="search" value="${esc(query)}"
            placeholder="${curMode === 'latin'
              ? '輸入拉丁屬名、種加詞、字根或英文意思… 如：Ficus, microcarpa, sinensis, hongkongensis'
              : curMode === 'mabberley'
                ? '輸入拉丁科名、屬名、異名、英文俗名或命名人縮寫… 如：Sapindaceae, Ficus, Fadyenia, banyan, Merr., Hance'
                : curMode === 'bible'
                  ? '輸入聖經植物英文名、中文名、拉丁學名或經卷… 如：Fig, 石榴, 無花果, Acacia, Song of Solomon'
                  : '輸入不懂的英文植物術語（支援複數／詞尾變形）… 如：acuminate, puberulent, caducous, stipules, indusium'}" autocomplete="off" />
          ${query ? `<button type="button" id="dict-modal-clear" class="search-clear" title="清除">×</button>` : ''}
        </div>

        <div style="font-size:0.78rem; color:var(--ink-3);">
          ${curMode === 'latin'
            ? `收錄 <strong>${latinCount.toLocaleString()}</strong> 個拉丁學名詞源 ＋ <strong>${(latinDict?.stats?.totalLore || 954).toLocaleString()}</strong> 條花語典故（Names of Plants · Plant Names Simplified · Latin for Gardeners · Language of Flowers）`
            : curMode === 'mabberley'
              ? `收錄 <strong>${mabCount.toLocaleString()}</strong> 條世界植物科屬／異名／俗名 ＋ <strong>${(mabDict?.stats?.authors || state.vaultStats?.mabAuthors || 4097).toLocaleString()}</strong> 位植物命名人（<em>Mabberley's Plant-Book</em>, 4th ed. · 100% 離線）`
              : curMode === 'bible'
                ? `收錄 <strong>${bibleCount}</strong> 種聖經植物完整原著考據、希伯來／希臘語詞源與經文引用（<em>A Dictionary of Bible Plants</em>, Lytton John Musselman, Cambridge Univ. Press · 支援中英文及經卷搜尋）`
                : `收錄 <strong>${enCount.toLocaleString()}</strong> 個權威植物術語（Kew · CSIRO Illustrated · Botany Illustrated · 100% 離線）`}
        </div>

        <div id="dict-modal-results" style="display:grid; gap:10px; max-height:54vh; overflow-y:auto; padding-right:2px;">
          ${resultsHtml}
        </div>
      </div>
    `;

    body.querySelector('#dict-modal-mode-seg')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-dmode]');
      if (!b || b.dataset.dmode === curMode) return;
      curMode = b.dataset.dmode;
      renderBody();
    });

    body.querySelectorAll('[data-switch-mode]').forEach((b) => {
      b.addEventListener('click', () => {
        curMode = b.dataset.switchMode;
        renderBody();
      });
    });

    const inp = body.querySelector('#dict-modal-input');
    let tmr = null;
    inp.addEventListener('input', (e) => {
      query = e.target.value;
      clearTimeout(tmr);
      tmr = setTimeout(async () => {
        const pos = inp.selectionStart;
        await renderBody();
        const nextInp = body.querySelector('#dict-modal-input');
        if (nextInp) {
          nextInp.focus();
          try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
        }
      }, 110);
    });

    body.querySelector('#dict-modal-clear')?.addEventListener('click', async () => {
      query = '';
      await renderBody();
      body.querySelector('#dict-modal-input')?.focus();
    });

    body.querySelector('#dict-open-full')?.addEventListener('click', (e) => {
      e.preventDefault();
      dlg.close();
      navigate(fullRoute);
    });

    body.querySelectorAll('[data-dict-jump]').forEach((btn) => {
      btn.addEventListener('click', () => {
        query = btn.dataset.dictJump;
        renderBody();
      });
    });

    body.querySelectorAll('[data-mab-local]').forEach((a) => {
      a.addEventListener('click', () => dlg.close());
    });
  };

  await renderBody();
  setTimeout(() => {
    const inp = body.querySelector('#dict-modal-input');
    if (inp) {
      inp.focus();
      if (query) inp.select();
    }
  }, 50);
}
