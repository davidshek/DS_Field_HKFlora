/**
 * 2-3 Species Side-by-Side Comparison Drawer & Modal (v3.0.0)
 * Phase 3 Upgraded (Item #5):
 * - Top collapsible block: Field Quick-ID Tag Diff Table (with diff-only toggle)
 * - Bottom collapsible block: FULL Detailed Organ-by-Organ Species Descriptions side-by-side
 *   (Habit, Stem, Leaf, Flower, Fruit, Flowering/Fruiting, Locality & Ecology)
 *   with Bilingual (EN+ZH) / ZH-only / EN-only toggle!
 */
import {
  clearCompare,
  esc,
  fmtZh,
  getSpeciesBarkSummary,
  getSpeciesDetail,
  saveLocal,
  state,
  taxonDisplayZh,
  toggleCompare,
} from './store.js';
import { taxonUrl } from './router.js';

export const QUICK_ID_SCHEMA = [
  {
    sectionEn: 'Growing Habits',
    sectionZh: '生長習性',
    rows: [
      { key: 'growthForm', en: 'Growth form', zh: '生長型' },
      { key: 'bark', en: 'Bark', zh: '🪵 樹皮' },
      { key: 'climbingMethod', en: 'Climbing method', zh: '攀緣方式' },
      { key: 'habitats', en: 'Habitats', zh: '生境' },
    ],
  },
  {
    sectionEn: 'Leaves (general)',
    sectionZh: '葉部特徵',
    rows: [
      { key: 'leafArrangement', en: 'Leaf arrangement', zh: '葉序' },
      { key: 'leafType', en: 'Leaf type', zh: '葉型' },
      { key: 'leafIndumentum', en: 'Indumentum', zh: '毛被' },
      { key: 'leafShape', en: 'Shape', zh: '葉形' },
      { key: 'leafMargin', en: 'Margin', zh: '葉緣' },
      { key: 'leafTexture', en: 'Texture', zh: '質地' },
    ],
  },
  {
    sectionEn: 'Flowers (general)',
    sectionZh: '花部特徵',
    rows: [
      { key: 'plantSex', en: 'Plant sex', zh: '植物性別' },
      { key: 'flowerColor', en: 'Major Color', zh: '主顏色' },
    ],
  },
  {
    sectionEn: 'Inflorescences',
    sectionZh: '花序',
    rows: [
      { key: 'inflPosition', en: 'Position', zh: '位置' },
      { key: 'inflType', en: 'Type', zh: '類型' },
    ],
  },
  {
    sectionEn: 'Fruits',
    sectionZh: '果實',
    rows: [
      { key: 'fruitType', en: 'Fruit type', zh: '果型' },
      { key: 'fruitColor', en: 'Color', zh: '果色' },
      { key: 'fruitShape', en: 'Shape', zh: '形狀' },
    ],
  },
];

const DETAIL_COMPARE_ROWS = [
  { id: 'habit', zh: '習性與整體', en: 'Habit', get: (d) => ({ en: d.fohk?.organs?.habit || '', zh: d.fosz?.organs?.habit || '' }) },
  {
    id: 'bark',
    zh: '🪵 樹皮特徵',
    en: 'Bark',
    get: (d) => {
      const b = getSpeciesBarkSummary(d);
      return { en: b, zh: b, singleLang: true };
    },
  },
  { id: 'stem', zh: '莖與枝幹', en: 'Stem & Branches', get: (d) => ({ en: d.fohk?.organs?.stem || '', zh: d.fosz?.organs?.stem || '' }) },
  { id: 'leaf', zh: '葉', en: 'Leaf', get: (d) => ({ en: d.fohk?.organs?.leaf || '', zh: d.fosz?.organs?.leaf || '' }) },
  { id: 'flower', zh: '花序與花', en: 'Inflorescence & Flower', get: (d) => ({ en: d.fohk?.organs?.flower || '', zh: d.fosz?.organs?.flower || '' }) },
  { id: 'fruit', zh: '果實與種子', en: 'Fruit & Seed', get: (d) => ({ en: d.fohk?.organs?.fruit || '', zh: d.fosz?.organs?.fruit || '' }) },
  {
    id: 'phenology',
    zh: '花期與果期',
    en: 'Flowering & Fruiting',
    get: (d) => {
      const parts = [];
      if (d.flText) parts.push(`🌸 花期：${d.flText}`);
      if (d.frText) parts.push(`🍒 果期：${d.frText}`);
      const s = parts.join('\n');
      return { en: s, zh: s, singleLang: true };
    },
  },
  {
    id: 'ecology',
    zh: '產地與生境',
    en: 'Locality & Ecology',
    get: (d) => ({
      en: [d.fohk?.loc, d.fohk?.eco, d.fohk?.dist].filter(Boolean).join('\n'),
      zh: [d.fosz?.loc, d.fosz?.eco, d.fosz?.dist].filter(Boolean).join('\n'),
    }),
  },
];

let diffOnly = false;
let quickOpen = true;
let detailOpen = true;

export function renderFloatingCompareBar() {
  const bar = document.getElementById('compare-bar');
  if (!bar) return;
  const ids = state.compareList;
  if (!ids.length) {
    bar.classList.remove('visible');
    bar.innerHTML = '';
    return;
  }
  bar.classList.add('visible');
  bar.innerHTML = `
    <div class="compare-bar-inner">
      <div class="compare-bar-items">
        <strong style="font-size:0.84rem; color:var(--primary);">⚖️ 並排對比 (${ids.length}/3)：</strong>
        ${ids.map((id) => {
          const s = state.spById.get(id);
          if (!s) return '';
          return `<span class="example-chip">${esc(taxonDisplayZh(s) || s.sShort)} <button type="button" class="chip-x" data-cmp-rm="${id}" title="移除">×</button></span>`;
        }).join('')}
      </div>
      <div class="pill-bar" style="gap:6px;">
        <button type="button" id="btn-open-cmp" class="btn btn-sm btn-primary" ${ids.length < 2 ? 'disabled' : ''}>
          ${ids.length < 2 ? '再加 1 種開始對比' : `立即詳細對比 (${ids.length} 種)`}
        </button>
        <button type="button" id="btn-clear-cmp" class="btn btn-sm">清空</button>
      </div>
    </div>
  `;
  bar.querySelectorAll('[data-cmp-rm]').forEach((b) => {
    b.addEventListener('click', () => toggleCompare(b.dataset.cmpRm));
  });
  bar.querySelector('#btn-clear-cmp')?.addEventListener('click', clearCompare);
  bar.querySelector('#btn-open-cmp')?.addEventListener('click', openCompareModal);
}

export async function openCompareModal() {
  const dlg = document.getElementById('compare-dialog');
  const body = document.getElementById('compare-body');
  if (!dlg || !body) return;
  const ids = state.compareList;
  if (ids.length < 2) return;

  body.innerHTML = `<div class="loading-screen" style="padding:36px;"><div class="spinner"></div><p>載入物種速認表與詳細形態描述…</p></div>`;
  dlg.showModal();

  const details = (await Promise.all(ids.map((id) => getSpeciesDetail(id)))).filter(Boolean);
  renderCompareTable(body, details, dlg);
}

function renderSpeciesHeaderCells(details) {
  return details.map((d) => {
    const fam = state.famById.get(d.familyId);
    return `
      <th>
        <a href="${taxonUrl('species', d.id)}" data-close-cmp style="font-size:1rem; font-weight:800;">${esc(taxonDisplayZh(d) || d.sciShort)}</a>
        <div class="sci-name" style="font-size:0.82rem; color:var(--primary); font-weight:400;">${esc(d.sciShort || d.sci)}</div>
        <div style="margin-top:4px; display:flex; gap:4px; flex-wrap:wrap;">
          ${fam ? `<span class="badge badge-sz">FOHK: ${esc(taxonDisplayZh(fam) || fam.sci)}</span>` : ''}
          ${d.apgChanged && d.apgFamZh ? `<span class="badge badge-protected">APG: ${esc(d.apgFamZh)}</span>` : ''}
          ${d.flText ? `<span class="badge badge-both">🌸 ${esc(d.flText)}</span>` : ''}
          ${d.frText ? `<span class="badge badge-sz">🍒 ${esc(d.frText)}</span>` : ''}
        </div>
      </th>`;
  }).join('');
}

function renderCompareTable(body, details, dlg) {
  const cols = details.length;
  const langMode = state.prefs.compareDetailLang || 'both'; // 'both' | 'zh' | 'en'
  const spHeaderCells = renderSpeciesHeaderCells(details);

  // 1. Top block: Quick-ID Diff Rows
  const quickRowsHtml = QUICK_ID_SCHEMA.map((sec) => {
    const innerRows = sec.rows.map((r) => {
      const vals = details.map((d) => (d.quickId?.[r.key] || []));
      const allEmpty = vals.every((v) => v.length === 0);
      if (allEmpty) return '';
      const normStrings = vals.map((v) => [...v].sort().join('|'));
      const isDiff = new Set(normStrings).size > 1;
      if (diffOnly && !isDiff) return '';

      return `
        <tr class="${isDiff ? 'cmp-diff-row' : ''}">
          <th class="cmp-attr-col">
            <div>${esc(r.zh)}</div>
            <div class="cmp-attr-en">${esc(r.en)}</div>
            ${isDiff ? `<span class="badge badge-direct" style="margin-top:3px;">有差異</span>` : ''}
          </th>
          ${vals.map((arr) => `
            <td>
              ${arr.length
                ? `<div class="cmp-val-list">${arr.map((v) => `<span class="cmp-pill">${esc(v)}</span>`).join('')}</div>`
                : `<span class="missing-col">—</span>`}
            </td>`).join('')}
        </tr>`;
    }).filter(Boolean).join('');

    if (!innerRows) return '';
    return `
      <tr class="cmp-sec-row"><td colspan="${cols + 1}">${esc(sec.sectionZh)} · ${esc(sec.sectionEn)}</td></tr>
      ${innerRows}`;
  }).join('');

  // 2. Bottom block: FULL Detailed Organ-by-Organ Species Descriptions
  const detailRowsHtml = DETAIL_COMPARE_ROWS.map((row) => {
    const cells = details.map((d) => row.get(d));
    const allEmpty = cells.every((c) => !c.en && !c.zh);
    if (allEmpty) return '';

    return `
      <tr>
        <th class="cmp-attr-col">
          <div>${esc(row.zh)}</div>
          <div class="cmp-attr-en">${esc(row.en)}</div>
        </th>
        ${cells.map((c, ci) => {
          const spObj = details[ci];
          const zhSrcLbl = spObj?.zhSrc === 'kfbg' ? '香港蕨類誌 (KFBG)' : '深圳誌';
          if (c.singleLang) {
            return `<td class="cmp-detail-cell">${c.zh ? esc(c.zh).replace(/\n/g, '<br/>') : '<span class="missing-col">—</span>'}</td>`;
          }
          const zhHtml = c.zh ? `<div class="cmp-detail-zh">${esc(fmtZh(c.zh)).replace(/\n/g, '<br/>')}</div>` : '';
          const enHtml = c.en ? `<div class="cmp-detail-en">${esc(c.en).replace(/\n/g, '<br/>')}</div>` : '';
          let content = '';
          if (langMode === 'zh') {
            content = zhHtml || `<span class="missing-col">（暫無此項中文描述）</span>${enHtml ? `<div style="margin-top:4px; opacity:0.8;">${enHtml}</div>` : ''}`;
          } else if (langMode === 'en') {
            content = enHtml || `<span class="missing-col">（《香港植物誌》暫無此項英文描述）</span>${zhHtml ? `<div style="margin-top:4px; opacity:0.8;">${zhHtml}</div>` : ''}`;
          } else {
            content = (zhHtml ? `<div class="cmp-lang-lbl">中文（${zhSrcLbl}）</div>${zhHtml}` : '')
              + (enHtml ? `<div class="cmp-lang-lbl" style="margin-top:${zhHtml ? '8px' : '0'};">English (FOHK)</div>${enHtml}` : '');
            if (!content) content = '<span class="missing-col">—</span>';
          }
          return `<td class="cmp-detail-cell">${content}</td>`;
        }).join('')}
      </tr>`;
  }).filter(Boolean).join('');

  body.innerHTML = `
    <div style="display:flex; flex-direction:column; gap:14px;">
      <!-- Top Collapsible Block: Quick-ID Diff Summary -->
      <details id="cmp-sec-quick" class="cmp-block" ${quickOpen ? 'open' : ''}>
        <summary class="cmp-block-summary">
          <span>🌿 速認標籤差異表（一眼捉重點）</span>
          <span style="font-size:0.78rem; color:var(--ink-3); font-weight:500;">點擊收合／展開</span>
        </summary>
        <div class="cmp-block-body">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <label style="display:inline-flex; align-items:center; gap:6px; font-size:0.85rem; font-weight:700; cursor:pointer;">
              <input type="checkbox" id="cmp-diff-only" ${diffOnly ? 'checked' : ''} />
              只顯示有差異嘅特徵
            </label>
            <span style="font-size:0.78rem; color:var(--ink-3);">琥珀色底色＝物種間差異項</span>
          </div>
          <div class="cmp-table-wrap">
            <table class="cmp-table">
              <thead>
                <tr>
                  <th style="width:140px;">速認項目</th>
                  ${spHeaderCells}
                </tr>
              </thead>
              <tbody>
                ${quickRowsHtml || `<tr><td colspan="${cols + 1}" class="empty-state">所選植物在此篩選下無差異項。</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </details>

      <!-- Bottom Collapsible Block: Full Detailed Organ-by-Organ Comparison -->
      <details id="cmp-sec-detail" class="cmp-block" ${detailOpen ? 'open' : ''}>
        <summary class="cmp-block-summary">
          <span>📖 完整植物種詳細內容並排對比（直接引用原誌各部位全文）</span>
          <span style="font-size:0.78rem; color:var(--ink-3); font-weight:500;">點擊收合／展開</span>
        </summary>
        <div class="cmp-block-body">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <span style="font-size:0.8rem; color:var(--ink-2);">逐個部位直接對照《香港植物誌》及《深圳植物誌》仔細形態描述：</span>
            <div class="segmented" id="cmp-lang-seg">
              <button type="button" data-cmplang="both" class="${langMode === 'both' ? 'active' : ''}">中英雙語</button>
              <button type="button" data-cmplang="zh" class="${langMode === 'zh' ? 'active' : ''}">僅中文</button>
              <button type="button" data-cmplang="en" class="${langMode === 'en' ? 'active' : ''}">僅英文</button>
            </div>
          </div>
          <div class="cmp-table-wrap">
            <table class="cmp-table cmp-detail-table">
              <thead>
                <tr>
                  <th style="width:130px;">植物部位</th>
                  ${spHeaderCells}
                </tr>
              </thead>
              <tbody>
                ${detailRowsHtml || `<tr><td colspan="${cols + 1}" class="empty-state">所選物種暫無詳細形態文字可供對照。</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </details>
    </div>
  `;

  body.querySelector('#cmp-sec-quick')?.addEventListener('toggle', (e) => {
    quickOpen = e.target.open;
  });
  body.querySelector('#cmp-sec-detail')?.addEventListener('toggle', (e) => {
    detailOpen = e.target.open;
  });

  body.querySelector('#cmp-diff-only')?.addEventListener('change', (e) => {
    diffOnly = e.target.checked;
    renderCompareTable(body, details, dlg);
  });
  body.querySelector('#cmp-lang-seg')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cmplang]');
    if (!b) return;
    state.prefs.compareDetailLang = b.dataset.cmplang;
    saveLocal();
    renderCompareTable(body, details, dlg);
  });
  body.querySelectorAll('[data-close-cmp]').forEach((a) => {
    a.addEventListener('click', () => dlg.close());
  });
}
