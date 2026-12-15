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
  lookupDictEntry,
  lookupLatinEntry,
  state,
} from './store.js';
import { normalizeSearch } from './s2t.js';
import { navigate } from './router.js';

export const DICT_SOURCE_META = {
  Kew: { label: 'Kew Glossary', badge: 'badge-both', full: 'The Kew Plant Glossary (RBG Kew)' },
  CSIRO: { label: 'Illustrated Glossary', badge: 'badge-hk', full: 'Illustrated Plant Glossary (Enid Mayfield)' },
  BotanyIllus: { label: 'Botany Illustrated', badge: 'badge-direct', full: 'Botany Illustrated (Glimn-Lacy & Kaufman)' },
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

// ---------------- Global Quick-Lookup Modal (Switchable EN Glossary <-> Latin Etymology) ----------------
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

  let curMode = mode === 'latin' ? 'latin' : 'en';
  let query = (initialQuery || '').trim();
  let enDict = state.botanicalDict || null;
  let latinDict = state.latinDict || null;

  if (!dlg.open) dlg.showModal();

  const ensureLoaded = async () => {
    if (curMode === 'en' && !enDict) {
      body.innerHTML = `<div class="loading-screen" style="padding:30px;"><div class="spinner"></div><p>載入離線英文植物詞典…</p></div>`;
      enDict = await getBotanicalDict();
    } else if (curMode === 'latin' && !latinDict) {
      body.innerHTML = `<div class="loading-screen" style="padding:30px;"><div class="spinner"></div><p>載入離線拉丁學名詞源庫（19,800+ 詞條）…</p></div>`;
      latinDict = await getLatinDict();
    }
  };

  const renderBody = async () => {
    if (titleEl) {
      titleEl.textContent = curMode === 'latin'
        ? '🏛️ 拉丁學名詞源與花語典故（4 本權威參考書）'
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
            <span style="font-size:0.82rem; color:var(--ink-3);">如係植物拉丁屬名或種加詞，可一鍵切換至拉丁詞源庫查閱！</span><br/><br/>
            <button type="button" class="btn btn-soft btn-sm" data-switch-mode="latin">🏛️ 改於拉丁學名詞源庫查「${esc(query)}」→</button>
          </div>`;
      } else {
        resultsHtml = `
          ${exact ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary);">🎯 精準匹配：</div>${renderDictEntryCard(exact, { compact: true })}` : ''}
          ${items.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-3); margin-top:${exact ? '4px' : '0'};">${exact ? '相關／同字首詞條' : `共找到 ${total} 個符合詞條`}（顯示前 ${items.length} 項）：</div>${items.map((e) => renderDictEntryCard(e, { compact: true })).join('')}` : ''}`;
      }
    } else {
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
            <span style="font-size:0.82rem; color:var(--ink-3);">可試輸入較短拉丁字根（如 <code>micro</code>、<code>phyll</code>、<code>flori</code>），或切換查英文植物術語詞典。</span><br/><br/>
            <button type="button" class="btn btn-soft btn-sm" data-switch-mode="en">📚 改於英文植物詞典查「${esc(query)}」→</button>
          </div>`;
      } else {
        resultsHtml = `
          ${exact ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary);">🎯 精準詞源匹配：</div>${renderLatinEntryCard(exact, { compact: true })}` : ''}
          ${loreHits.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--primary); margin-top:4px;">🌸 花語與文化典故（Language of Flowers）：</div>${loreHits.map((x) => renderFlowerLoreCard(x, { compact: true })).join('')}` : ''}
          ${items.length ? `<div style="font-size:0.78rem; font-weight:700; color:var(--ink-3); margin-top:${exact || loreHits.length ? '4px' : '0'};">${exact ? '相關／同字首拉丁詞條' : `共找到 ${total} 個符合詞條`}（顯示前 ${items.length} 項）：</div>${items.map((e) => renderLatinEntryCard(e, { compact: true })).join('')}` : ''}`;
      }
    }

    const fullRoute = curMode === 'latin'
      ? `#/glossary?tab=latin${query ? `&q=${encodeURIComponent(query)}` : ''}`
      : `#/glossary?tab=dict${query ? `&q=${encodeURIComponent(query)}` : ''}`;

    body.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:11px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div class="segmented" id="dict-modal-mode-seg">
            <button type="button" data-dmode="en" class="${curMode === 'en' ? 'active' : ''}">📚 英文植物詞典 (${enCount.toLocaleString()})</button>
            <button type="button" data-dmode="latin" class="${curMode === 'latin' ? 'active' : ''}">🏛️ 拉丁學名詞源 (${latinCount.toLocaleString()})</button>
          </div>
          <a href="${fullRoute}" id="dict-open-full" class="btn btn-sm btn-soft">${curMode === 'latin' ? '🏛️ 開啟完整拉丁詞典 →' : '📚 開啟完整英文詞典 →'}</a>
        </div>

        <div class="search-box">
          <input id="dict-modal-input" class="search-input" type="search" value="${esc(query)}"
            placeholder="${curMode === 'latin' ? '輸入拉丁屬名、種加詞、字根或英文意思… 如：Ficus, microcarpa, sinensis, Nephrolepis, hongkongensis' : '輸入不懂的英文植物術語（支援複數／詞尾變形）… 如：acuminate, puberulent, caducous, stipules, indusium'}" autocomplete="off" />
          ${query ? `<button type="button" id="dict-modal-clear" class="search-clear" title="清除">×</button>` : ''}
        </div>

        <div style="font-size:0.78rem; color:var(--ink-3);">
          ${curMode === 'latin'
            ? `收錄 <strong>${latinCount.toLocaleString()}</strong> 個拉丁學名詞源 ＋ <strong>${(latinDict?.stats?.totalLore || 954).toLocaleString()}</strong> 條花語典故（Names of Plants · Plant Names Simplified · Latin for Gardeners · Language of Flowers）`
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
