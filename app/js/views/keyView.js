/**
 * View: Dedicated Bilingual Dichotomous Key Page (植物檢索表)
 * Seamless top-down identification:
 *   Root (All HK Vascular Plants) -> Major Group (Ferns / Gymno / Monocots / Dicots)
 *   -> Field Branches -> All 263 HK Families
 *   -> 219 Family-to-Genus Keys (FOHK EN + FOSZ ZH)
 *   -> 1,431 Genus-to-Species Keys (FOHK EN + FOSZ ZH)
 *   -> Species Bilingual Detail / Quick-ID Compare
 *
 * Switchable between:
 *   1. Interactive Step-by-Step Key (Stepper) with Decision History Breadcrumb
 *   2. Full Bilingual Parallel Key Table (Traditional 1a/1b view)
 */
import {
  esc,
  fmtZh,
  getFamilyDetail,
  getGenusDetail,
  getTopKeys,
  isInCompare,
  saveLocal,
  state,
  taxonDisplayZh,
  toggleCompare,
} from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { navigate, taxonUrl } from '../router.js';
import { isVaultUnlocked } from '../vault.js';

const ui = {
  level: 'top',         // 'top' | 'family' | 'genus'
  sectionId: 'root',    // top_keys section ID OR familyId OR genusId
  curStep: '1',         // current couplet number in Stepper mode
  familyChoices: null,  // when a top_keys couplet narrows to a small group of HK families
  history: [],          // [{ label, level, sectionId, curStep, familyChoices }]
  jumpQuery: '',
};

function pushHistory(label) {
  ui.history.push({
    label,
    level: ui.level,
    sectionId: ui.sectionId,
    curStep: ui.curStep,
    familyChoices: ui.familyChoices ? [...ui.familyChoices] : null,
  });
}

function resetToTop() {
  ui.level = 'top';
  ui.sectionId = 'root';
  ui.curStep = '1';
  ui.familyChoices = null;
  ui.history = [];
}

function firstStepOf(rows) {
  if (!rows || !rows.length) return '1';
  return (rows[0].step || '1').replace(/[ab]$/i, '');
}

function groupCoupletsByStep(rows) {
  const map = new Map();
  for (const r of rows || []) {
    const base = (r.step || '1').replace(/[ab]$/i, '').trim() || '1';
    if (!map.has(base)) map.set(base, []);
    map.get(base).push(r);
  }
  return map;
}

export async function renderKeyView(root, params) {
  // Deep-link support: #/keys?level=family&id=F_moraceae or #/keys?level=genus&id=G_ficus
  if (params && (params.has('level') || params.has('id'))) {
    const lv = params.get('level') || 'top';
    const id = params.get('id') || 'root';
    if (lv !== ui.level || id !== ui.sectionId) {
      ui.level = lv;
      ui.sectionId = id;
      ui.curStep = '1';
      ui.familyChoices = null;
      ui.history = [];
    }
  }

  root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入中英雙語植物檢索表…</p></div>`;

  const topKeys = await getTopKeys();
  let famDetail = null;
  let genDetail = null;
  if (ui.level === 'family') famDetail = await getFamilyDetail(ui.sectionId);
  if (ui.level === 'genus') genDetail = await getGenusDetail(ui.sectionId);

  const viewMode = state.prefs.keyViewMode || 'stepper'; // 'stepper' | 'table'
  const langMode = state.prefs.keyLangMode || 'both';    // 'both' | 'en' | 'zh'

  let titleZh = '';
  let titleEn = '';
  let subtitle = '';
  if (ui.level === 'top') {
    const sec = topKeys[ui.sectionId] || topKeys.root;
    titleZh = sec.titleZh;
    titleEn = sec.titleEn;
    subtitle = sec.descZh || '按左右中英對照特徵逐步揀選，直至鎖定香港植物科並自動接駁科→屬→種檢索表。';
  } else if (ui.level === 'family' && famDetail) {
    titleZh = `${taxonDisplayZh(famDetail) || famDetail.sci} · 分屬檢索表`;
    titleEn = `Key to Genera of ${famDetail.sci}`;
    const zhLbl = famDetail.zhSrc === 'kfbg' ? 'KFBG 香港蕨類誌中文' : 'FOSZ 中文';
    subtitle = `已進入本科分屬檢索（FOHK 英文 ${famDetail.keyEn?.length || 0} 條 · ${zhLbl} ${famDetail.keyZh?.length || 0} 條）。`;
  } else if (ui.level === 'genus' && genDetail) {
    titleZh = `${taxonDisplayZh(genDetail) || genDetail.sci} · 分種檢索表`;
    titleEn = `Key to Species of ${genDetail.sci}`;
    const zhLbl = genDetail.zhSrc === 'kfbg' ? 'KFBG 香港蕨類誌中文' : 'FOSZ 中文';
    subtitle = `已進入本屬分種檢索（FOHK 英文 ${genDetail.keyEn?.length || 0} 條 · ${zhLbl} ${genDetail.keyZh?.length || 0} 條）。`;
  }

  root.innerHTML = `
    <div class="page-hero">
      <div>
        <h1>🔑 植物中英雙語檢索表</h1>
        <p>由最上層（全港維管束植物 → 四大類 → 香港 ${state.meta?.stats?.hkFamilies || 263} 科 → 科內分屬 → 屬內分種）逐步檢索${isVaultUnlocked() ? '（蕨類採用 KFBG 2003 原誌檢索表）' : ''}，亦支援直接切入任意科或屬。</p>
      </div>
      <div class="segmented" id="key-mode-seg">
        <button type="button" data-kmode="stepper" class="${viewMode === 'stepper' ? 'active' : ''}">🧭 互動步進</button>
        <button type="button" data-kmode="table" class="${viewMode === 'table' ? 'active' : ''}">📋 雙語全文表</button>
      </div>
    </div>

    <!-- Quick-Jump Bar & Language Switch -->
    <div class="card" style="margin-bottom:12px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between;">
      <div style="display:flex; flex-wrap:wrap; gap:8px; align-items:center; flex:1; min-width:240px;">
        <button type="button" id="key-reset-root" class="btn btn-sm ${ui.level === 'top' && ui.sectionId === 'root' && !ui.familyChoices ? 'btn-primary' : 'btn-soft'}">🏠 最上層總檢索</button>
        <div class="search-box" style="flex:1; min-width:200px; max-width:340px;">
          <input id="key-jump-input" class="search-input" style="min-height:36px; padding:5px 12px; font-size:0.86rem;"
            value="${esc(ui.jumpQuery)}" placeholder="或直接輸入科／屬名切入檢索（如：桑科、Ficus、樟科）" autocomplete="off" />
        </div>
      </div>
      <div class="segmented" id="key-lang-seg">
        <button type="button" data-klang="both" class="${langMode === 'both' ? 'active' : ''}">中英並排</button>
        <button type="button" data-klang="en" class="${langMode === 'en' ? 'active' : ''}">僅英文</button>
        <button type="button" data-klang="zh" class="${langMode === 'zh' ? 'active' : ''}">僅中文</button>
      </div>
      <div id="key-jump-suggest" class="pill-bar" style="width:100%;"></div>
    </div>

    <!-- Decision Path History Breadcrumb -->
    ${ui.history.length ? `
      <div class="key-trail card" style="margin-bottom:12px; padding:10px 14px;">
        <div style="display:flex; flex-wrap:wrap; align-items:center; gap:6px;">
          <strong style="font-size:0.82rem; color:var(--primary);">📍 檢索路徑：</strong>
          ${ui.history.map((h, i) => `
            <button type="button" class="example-chip" data-rewind="${i}" title="退回此步重新揀選">${esc(h.label)}</button>
            <span style="color:var(--ink-3);">›</span>
          `).join('')}
          <span class="badge badge-both">${esc(titleZh)}</span>
          <button type="button" id="key-undo" class="btn btn-sm" style="margin-left:auto;">↩ 返回上一步</button>
        </div>
      </div>` : ''}

    <!-- Current Level Header -->
    <div class="card" style="margin-bottom:12px; padding:14px 16px;">
      <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">
        <div>
          <h2 style="margin:0; font-size:1.18rem; color:var(--primary);">${esc(titleZh)}</h2>
          <div class="sci-name" style="font-size:0.9rem; color:var(--ink-2);">${esc(titleEn)}</div>
          <p style="margin:4px 0 0; font-size:0.84rem; color:var(--ink-3);">${esc(subtitle)}</p>
        </div>
        <div class="pill-bar" style="gap:6px;">
          ${ui.level === 'family' && famDetail ? `<a href="${taxonUrl('family', famDetail.id)}" class="btn btn-sm btn-soft">📖 查看本科野外特徵與詳情</a>` : ''}
          ${ui.level === 'genus' && genDetail ? `<a href="${taxonUrl('genus', genDetail.id)}" class="btn btn-sm btn-soft">📖 查看本屬野外特徵與詳情</a>` : ''}
        </div>
      </div>
    </div>

    <!-- Key Workspace -->
    <div id="key-workspace">
      ${renderWorkspace(topKeys, famDetail, genDetail, viewMode, langMode)}
    </div>
  `;

  // Bind top controls
  root.querySelector('#key-mode-seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-kmode]');
    if (!b) return;
    state.prefs.keyViewMode = b.dataset.kmode;
    saveLocal();
    renderKeyView(root);
  });

  root.querySelector('#key-lang-seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-klang]');
    if (!b) return;
    state.prefs.keyLangMode = b.dataset.klang;
    saveLocal();
    renderKeyView(root);
  });

  root.querySelector('#key-reset-root').addEventListener('click', () => {
    resetToTop();
    renderKeyView(root);
  });

  root.querySelector('#key-undo')?.addEventListener('click', () => {
    const prev = ui.history.pop();
    if (!prev) return;
    ui.level = prev.level;
    ui.sectionId = prev.sectionId;
    ui.curStep = prev.curStep;
    ui.familyChoices = prev.familyChoices;
    renderKeyView(root);
  });

  root.querySelectorAll('[data-rewind]').forEach((b) => {
    b.addEventListener('click', () => {
      const idx = Number(b.dataset.rewind);
      const snap = ui.history[idx];
      if (!snap) return;
      ui.history = ui.history.slice(0, idx);
      ui.level = snap.level;
      ui.sectionId = snap.sectionId;
      ui.curStep = snap.curStep;
      ui.familyChoices = snap.familyChoices;
      renderKeyView(root);
    });
  });

  // Quick jump search for any HK Family or Genus
  const jInput = root.querySelector('#key-jump-input');
  const jBox = root.querySelector('#key-jump-suggest');
  jInput.addEventListener('input', () => {
    ui.jumpQuery = jInput.value;
    const q = normalizeSearch(ui.jumpQuery);
    if (!q) {
      jBox.innerHTML = '';
      return;
    }
    const fHits = state.families.filter((f) => f.hk && f._q.includes(q)).slice(0, 5);
    const gHits = state.genera.filter((g) => g.hk && g._q.includes(q)).slice(0, 6);
    jBox.innerHTML = [
      ...fHits.map((f) => `<button type="button" class="example-chip" data-j-fam="${f.id}"><strong>科</strong> ${esc(taxonDisplayZh(f) || f.sci)} <span class="sci-name">${esc(f.sci)}</span> (${f.gCnt}屬)</button>`),
      ...gHits.map((g) => `<button type="button" class="example-chip" data-j-gen="${g.id}"><strong>屬</strong> ${esc(taxonDisplayZh(g) || g.sci)} <span class="sci-name">${esc(g.sci)}</span> (${g.sCnt}種)</button>`),
    ].join('');
    jBox.querySelectorAll('[data-j-fam]').forEach((b) => {
      b.addEventListener('click', () => {
        ui.jumpQuery = '';
        enterFamilyKey(b.dataset.jFam, root, false);
      });
    });
    jBox.querySelectorAll('[data-j-gen]').forEach((b) => {
      b.addEventListener('click', () => {
        ui.jumpQuery = '';
        enterGenusKey(b.dataset.jGen, root, false);
      });
    });
  });

  bindWorkspaceEvents(root, topKeys, famDetail, genDetail);
}

function enterFamilyKey(fid, root, recordHistory = true) {
  const f = state.famById.get(fid);
  if (recordHistory) pushHistory(f ? (taxonDisplayZh(f) || f.sci) : fid);
  else ui.history = [];
  ui.level = 'family';
  ui.sectionId = fid;
  ui.curStep = '1';
  ui.familyChoices = null;
  renderKeyView(root);
}

function enterGenusKey(gid, root, recordHistory = true) {
  const g = state.genById.get(gid);
  if (recordHistory) pushHistory(g ? (taxonDisplayZh(g) || g.sci) : gid);
  else ui.history = [];
  ui.level = 'genus';
  ui.sectionId = gid;
  ui.curStep = '1';
  ui.familyChoices = null;
  renderKeyView(root);
}

function renderWorkspace(topKeys, famDetail, genDetail, viewMode, langMode) {
  // Case A: User narrowed down in top_keys to a candidate group of HK Families
  if (ui.level === 'top' && ui.familyChoices && ui.familyChoices.length) {
    return renderFamilyChoiceCards(ui.familyChoices);
  }

  // Case B: Top-Level Key (Root / Major Group / Dicot Branch)
  if (ui.level === 'top') {
    const sec = topKeys[ui.sectionId] || topKeys.root;
    const couplets = sec.couplets || [];
    const otherFams = sec.otherFamilies || [];
    if (viewMode === 'stepper') {
      const grouped = groupCoupletsByStep(couplets);
      const stepKey = grouped.has(ui.curStep) ? ui.curStep : firstStepOf(couplets);
      const pair = grouped.get(stepKey) || [];
      return `
        <div class="stepper-stage">
          <div style="font-size:0.86rem; font-weight:700; color:var(--primary); margin-bottom:10px;">
            第 ${esc(stepKey)} 步：請選擇較符合你手上植物嘅描述（中英對照）
          </div>
          <div class="stepper-grid">
            ${pair.map((cp, idx) => renderTopCoupletCard(cp, idx, langMode)).join('')}
          </div>
        </div>
        ${otherFams.length ? renderOtherFamiliesPanel(otherFams) : ''}
      `;
    }
    // Full Table Mode for Top Key
    return `
      <div class="card">
        ${couplets.map((cp, idx) => renderTopCoupletRow(cp, idx, langMode)).join('')}
      </div>
      ${otherFams.length ? renderOtherFamiliesPanel(otherFams) : ''}
    `;
  }

  // Case C: Family -> Genus Key OR Genus -> Species Key (from FOHK & FOSZ!)
  const detail = ui.level === 'family' ? famDetail : genDetail;
  if (!detail) return `<div class="empty-state">搵唔到此分類群嘅資料。</div>`;

  const keyEn = detail.keyEn || [];
  const keyZh = detail.keyZh || [];
  const childrenIds = ui.level === 'family'
    ? (detail.genera || []).filter((gid) => state.genById.get(gid)?.hk)
    : (detail.species || []).filter((sid) => state.spById.get(sid)?.hk);

  // If this family has only 1 genus or genus has 1 species (no key needed)
  if (!keyEn.length && !keyZh.length) {
    return `
      <div class="card">
        <p style="margin:0 0 12px; font-size:0.9rem; color:var(--ink-2);">
          此${ui.level === 'family' ? '科' : '屬'}喺香港僅收錄 ${childrenIds.length} 個下層分類群（無需再二分檢索），可直接點選進入：
        </p>
        ${renderDirectChildrenGrid(ui.level === 'family' ? 'genus' : 'species', childrenIds)}
      </div>`;
  }

  const zhKeyTitle = detail.zhSrc === 'kfbg' ? 'KFBG 香港蕨類誌中文' : 'FOSZ 中文';
  if (viewMode === 'stepper') {
    // In stepper mode, show FOHK EN & FOSZ/KFBG ZH side-by-side steppers (fallback to ZH when EN absent!)
    const showEn = (langMode === 'both' || langMode === 'en') && keyEn.length > 0;
    const showZh = ((langMode === 'both' || langMode === 'zh') || !keyEn.length) && keyZh.length > 0;
    const enMap = groupCoupletsByStep(keyEn);
    const zhMap = groupCoupletsByStep(keyZh);
    const enStep = enMap.has(ui.curStep) ? ui.curStep : firstStepOf(keyEn);
    const zhStep = zhMap.has(ui.curStep) ? ui.curStep : firstStepOf(keyZh);

    const colsCls = showEn && showZh ? 'compare-cols' : 'compare-cols mode-stack';
    return `
      <div class="organ-compare-card">
        <div class="${colsCls}">
          ${showEn ? `
            <div class="compare-col col-en">
              <div class="col-lang-tag">FOHK 英文互動檢索（第 ${esc(enStep)} 步）</div>
              <div class="stepper-grid" style="grid-template-columns:1fr;">
                ${(enMap.get(enStep) || []).map((r) => renderFloraStepCard(r, false)).join('')}
              </div>
              <div style="margin-top:10px; display:flex; flex-wrap:wrap; gap:5px;">
                <span style="font-size:0.76rem; color:var(--ink-3); align-self:center;">快速跳步：</span>
                ${Array.from(enMap.keys()).slice(0, 18).map((sk) => `<button type="button" class="btn btn-sm ${sk === enStep ? 'btn-primary' : ''}" data-set-step="${esc(sk)}">${esc(sk)}</button>`).join('')}
              </div>
            </div>` : ''}
          ${showZh ? `
            <div class="compare-col col-zh">
              <div class="col-lang-tag">${zhKeyTitle}互動檢索（第 ${esc(zhStep)} 步）</div>
              <div class="stepper-grid" style="grid-template-columns:1fr;">
                ${(zhMap.get(zhStep) || []).map((r) => renderFloraStepCard(r, true)).join('')}
              </div>
              <div style="margin-top:10px; display:flex; flex-wrap:wrap; gap:5px;">
                <span style="font-size:0.76rem; color:var(--ink-3); align-self:center;">快速跳步：</span>
                ${Array.from(zhMap.keys()).slice(0, 18).map((sk) => `<button type="button" class="btn btn-sm ${sk === zhStep ? 'btn-primary' : ''}" data-set-step="${esc(sk)}">${esc(sk)}</button>`).join('')}
              </div>
            </div>` : ''}
        </div>
      </div>
      <details class="card" style="margin-top:12px;">
        <summary style="cursor:pointer; font-weight:700; color:var(--primary);">直接瀏覽此${ui.level === 'family' ? '科全部香港屬' : '屬全部香港種'}（${childrenIds.length}）</summary>
        <div style="margin-top:10px;">${renderDirectChildrenGrid(ui.level === 'family' ? 'genus' : 'species', childrenIds)}</div>
      </details>
    `;
  }

  // Full Bilingual Table Mode for Family / Genus Key
  const showEn = (langMode === 'both' || langMode === 'en') && keyEn.length > 0;
  const showZh = ((langMode === 'both' || langMode === 'zh') || !keyEn.length) && keyZh.length > 0;
  const colsCls = showEn && showZh ? 'compare-cols' : 'compare-cols mode-stack';

  const renderRows = (rows, isZh, prefix) => rows.map((r) => `
    <div class="key-row" data-key-step="${prefix}-${esc((r.step || '').replace(/[ab]$/i, ''))}">
      <span class="key-num">${esc(r.step)}</span>
      <span class="key-desc">${esc(isZh ? fmtZh(r.text) : r.text)}</span>
      <span class="key-target">${renderFloraTargetAction(r, isZh, prefix)}</span>
    </div>`).join('');

  return `
    <div class="organ-compare-card">
      <div class="${colsCls}">
        ${showEn ? `<div class="compare-col col-en"><div class="col-lang-tag">FOHK 英文檢索表（${keyEn.length} 條）</div>${renderRows(keyEn, false, 'en')}</div>` : ''}
        ${showZh ? `<div class="compare-col col-zh"><div class="col-lang-tag">${zhKeyTitle}檢索表（${keyZh.length} 條）</div>${renderRows(keyZh, true, 'zh')}</div>` : ''}
      </div>
    </div>
  `;
}

function renderTopCoupletCard(cp, idx, langMode) {
  let actionLabel = '';
  if (cp.next) actionLabel = `下一步（第 ${cp.next} 題）→`;
  else if (cp.nextSection) actionLabel = `進入「${cp.toZh || cp.nextSection}」→`;
  else if (cp.targetFamily) {
    const f = state.famById.get(cp.targetFamily);
    actionLabel = `鎖定：${f ? taxonDisplayZh(f) : cp.targetFamily}（進入分屬檢索）→`;
  } else if (cp.familyChoices) {
    actionLabel = `檢視候選 ${cp.familyChoices.length} 個香港科 →`;
  }

  return `
    <button type="button" class="stepper-card" data-top-pick="${esc(cp.step)}" data-top-idx="${idx}">
      <div style="display:flex; justify-content:space-between; align-items:center; width:100%; margin-bottom:8px;">
        <span class="badge badge-both" style="font-size:0.84rem;">選項 ${esc(cp.step)}</span>
        <span style="font-size:0.82rem; font-weight:700; color:var(--primary);">${esc(actionLabel)}</span>
      </div>
      ${(langMode !== 'en' || !cp.en) && cp.zh ? `<div style="font-size:0.98rem; font-weight:600; color:var(--ink); text-align:left; margin-bottom:6px;">${esc(cp.zh)}</div>` : ''}
      ${langMode !== 'zh' && cp.en ? `<div style="font-size:0.86rem; color:var(--ink-2); text-align:left; line-height:1.5;">${esc(cp.en)}</div>` : ''}
    </button>
  `;
}

function renderTopCoupletRow(cp, idx, langMode) {
  let actionBtn = '';
  if (cp.next) {
    actionBtn = `<button type="button" class="btn btn-sm btn-soft" data-table-jump="top-${esc(cp.next)}">跳至第 ${esc(cp.next)} 步 ↓</button>`;
  } else if (cp.nextSection) {
    actionBtn = `<button type="button" class="btn btn-sm btn-primary" data-top-pick="${esc(cp.step)}" data-top-idx="${idx}">${esc(cp.toZh || '進入')} →</button>`;
  } else if (cp.targetFamily) {
    const f = state.famById.get(cp.targetFamily);
    actionBtn = `<button type="button" class="btn btn-sm btn-primary" data-top-pick="${esc(cp.step)}" data-top-idx="${idx}">${esc(f ? `${taxonDisplayZh(f)} ${f.sci}` : cp.targetFamily)} →</button>`;
  } else if (cp.familyChoices) {
    actionBtn = `<button type="button" class="btn btn-sm btn-ochre" data-top-pick="${esc(cp.step)}" data-top-idx="${idx}">${esc(cp.toZh || `查看 ${cp.familyChoices.length} 科`)} →</button>`;
  }
  return `
    <div class="key-row" data-key-step="top-${esc((cp.step || '').replace(/[ab]$/i, ''))}">
      <span class="key-num">${esc(cp.step)}</span>
      <div class="key-desc">
        ${(langMode !== 'en' || !cp.en) && cp.zh ? `<div style="font-weight:600;">${esc(cp.zh)}</div>` : ''}
        ${langMode !== 'zh' && cp.en ? `<div style="font-size:0.84rem; color:var(--ink-2); margin-top:2px;">${esc(cp.en)}</div>` : ''}
      </div>
      <span class="key-target">${actionBtn}</span>
    </div>`;
}

function renderFamilyChoiceCards(fids) {
  const fams = fids.map((fid) => state.famById.get(fid)).filter(Boolean);
  return `
    <div class="card">
      <h3 style="margin:0 0 6px; color:var(--primary);">已收窄至以下 ${fams.length} 個候選香港科（請核對一口認科口訣並進入該科分屬檢索）：</h3>
      <div class="taxon-grid" style="margin-top:12px;">
        ${fams.map((f) => `
          <article class="taxon-card" style="cursor:default;">
            <div class="taxon-card-head">
              <div>
                <div class="taxon-zh">${esc(taxonDisplayZh(f) || f.sci)}</div>
                <div class="taxon-sci">${esc(f.sci)}</div>
              </div>
              <span class="badge badge-both">${f.gCnt} 屬 · ${f.sCnt} 種</span>
            </div>
            ${f.tagZh ? `<div style="font-size:0.82rem; color:var(--ochre); font-weight:600;">💡 ${esc(f.tagZh)}</div>` : ''}
            <div class="taxon-actions-row">
              <button type="button" class="btn btn-sm btn-primary" data-enter-fam="${f.id}">🔑 進入分屬檢索 →</button>
              <a href="${taxonUrl('family', f.id)}" class="btn btn-sm">本科詳情</a>
            </div>
          </article>`).join('')}
      </div>
    </div>
  `;
}

function renderOtherFamiliesPanel(fids) {
  const fams = fids.map((fid) => state.famById.get(fid)).filter(Boolean);
  if (!fams.length) return '';
  return `
    <details class="card" style="margin-top:12px;">
      <summary style="cursor:pointer; font-weight:700; color:var(--ink-2);">本大類其餘較少見之香港科（${fams.length} 科，點擊直接進入分屬檢索）</summary>
      <div class="pill-bar" style="margin-top:10px;">
        ${fams.map((f) => `<button type="button" class="example-chip" data-enter-fam="${f.id}">${esc(taxonDisplayZh(f) || f.sci)} <span class="sci-name">${esc(f.sci)}</span> (${f.sCnt}種)</button>`).join('')}
      </div>
    </details>
  `;
}

function renderFloraStepCard(r, isZh) {
  const txt = isZh ? fmtZh(r.text) : r.text;
  const toLbl = isZh ? fmtZh(r.to) : r.to;
  let btnHtml = '';
  if (r.targetId && r.targetRank === 'genus') {
    const g = state.genById.get(r.targetId);
    btnHtml = `
      <div class="pill-bar" style="margin-top:8px; gap:6px;">
        <button type="button" class="btn btn-sm btn-primary" data-enter-gen="${r.targetId}">🔑 鎖定 ${esc(g ? taxonDisplayZh(g) : toLbl)} · 進入分種檢索 →</button>
        <a href="${taxonUrl('genus', r.targetId)}" class="btn btn-sm">本屬詳情</a>
      </div>`;
  } else if (r.targetId && r.targetRank === 'species') {
    const s = state.spById.get(r.targetId);
    const inCmp = isInCompare(r.targetId);
    btnHtml = `
      <div class="pill-bar" style="margin-top:8px; gap:6px;">
        <a href="${taxonUrl('species', r.targetId)}" class="btn btn-sm btn-primary">🌿 鎖定物種：${esc(s ? taxonDisplayZh(s) : toLbl)}（開啟雙語詳情）→</a>
        <button type="button" class="btn btn-sm ${inCmp ? 'btn-ochre' : ''}" data-key-cmp="${r.targetId}">${inCmp ? '✓ 已在對比' : '⚖️ 加入對比'}</button>
      </div>`;
  } else if (r.next) {
    btnHtml = `<div style="margin-top:8px;"><button type="button" class="btn btn-sm btn-soft" data-set-step="${esc(r.next)}" data-step-label="${esc(r.step + ' ' + txt.slice(0, 18))}">選擇此項 → 跳至第 ${esc(r.next)} 步</button></div>`;
  } else if (toLbl) {
    btnHtml = `<div style="margin-top:6px;"><span class="badge badge-sz">${esc(toLbl)}</span></div>`;
  }

  return `
    <div class="stepper-card" style="cursor:default; align-items:flex-start;">
      <span class="badge badge-both" style="margin-bottom:6px;">${esc(r.step)}</span>
      <div style="font-size:0.92rem; line-height:1.55; text-align:left;">${esc(txt)}</div>
      ${btnHtml}
    </div>`;
}

function renderFloraTargetAction(r, isZh, prefix) {
  const toLbl = isZh ? fmtZh(r.to || '前往') : (r.to || 'Open');
  if (r.targetId && r.targetRank === 'genus') {
    return `<button type="button" class="btn btn-sm btn-primary" data-enter-gen="${r.targetId}">${esc(toLbl)}（分種檢索）→</button>`;
  }
  if (r.targetId && r.targetRank === 'species') {
    return `<a href="${taxonUrl('species', r.targetId)}" class="btn btn-sm btn-primary">${esc(toLbl)} →</a>`;
  }
  if (r.next) {
    return `<button type="button" class="btn btn-sm btn-soft" data-table-jump="${prefix}-${esc(r.next)}">跳至第 ${esc(r.next)} 步 ↓</button>`;
  }
  return r.to ? `<span class="badge badge-sz">${esc(toLbl)}</span>` : '';
}

function renderDirectChildrenGrid(rank, ids) {
  if (rank === 'genus') {
    return `<div class="taxon-grid">${ids.map((gid) => {
      const g = state.genById.get(gid);
      if (!g) return '';
      return `<article class="taxon-card" style="cursor:default;">
        <div class="taxon-zh">${esc(taxonDisplayZh(g) || g.sci)}</div>
        <div class="taxon-sci">${esc(g.sci)}</div>
        <div class="taxon-actions-row">
          <button type="button" class="btn btn-sm btn-primary" data-enter-gen="${gid}">🔑 分種檢索 (${g.sCnt}種)</button>
          <a href="${taxonUrl('genus', gid)}" class="btn btn-sm">詳情</a>
        </div>
      </article>`;
    }).join('')}</div>`;
  }
  return `<div class="taxon-grid">${ids.map((sid) => {
    const s = state.spById.get(sid);
    if (!s) return '';
    return `<article class="taxon-card" style="cursor:default;">
      <div class="taxon-zh">${esc(taxonDisplayZh(s) || s.sShort)}</div>
      <div class="taxon-sci">${esc(s.sShort || s.sci)}</div>
      <div class="taxon-actions-row">
        <a href="${taxonUrl('species', sid)}" class="btn btn-sm btn-primary">雙語詳情</a>
        <button type="button" class="btn btn-sm" data-key-cmp="${sid}">⚖️ 對比</button>
      </div>
    </article>`;
  }).join('')}</div>`;
}

function bindWorkspaceEvents(root, topKeys) {
  const ws = root.querySelector('#key-workspace');
  if (!ws) return;

  ws.querySelectorAll('[data-top-pick]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const sec = topKeys[ui.sectionId] || topKeys.root;
      const cp = sec.couplets[Number(btn.dataset.topIdx)];
      if (!cp) return;
      pushHistory(`${cp.step} ${cp.toZh || cp.zh.slice(0, 14)}`);
      if (cp.next) {
        ui.curStep = cp.next;
        renderKeyView(root);
      } else if (cp.nextSection) {
        ui.sectionId = cp.nextSection;
        ui.curStep = '1';
        ui.familyChoices = null;
        renderKeyView(root);
      } else if (cp.targetFamily) {
        enterFamilyKey(cp.targetFamily, root, false);
      } else if (cp.familyChoices) {
        ui.familyChoices = cp.familyChoices;
        renderKeyView(root);
      }
    });
  });

  ws.querySelectorAll('[data-enter-fam]').forEach((b) => {
    b.addEventListener('click', () => enterFamilyKey(b.dataset.enterFam, root, true));
  });
  ws.querySelectorAll('[data-enter-gen]').forEach((b) => {
    b.addEventListener('click', () => enterGenusKey(b.dataset.enterGen, root, true));
  });
  ws.querySelectorAll('[data-set-step]').forEach((b) => {
    b.addEventListener('click', () => {
      if (b.dataset.stepLabel) pushHistory(b.dataset.stepLabel);
      ui.curStep = b.dataset.setStep;
      renderKeyView(root);
    });
  });
  ws.querySelectorAll('[data-table-jump]').forEach((b) => {
    b.addEventListener('click', () => {
      const target = b.dataset.tableJump;
      ws.querySelectorAll('.key-row.highlight-step').forEach((x) => x.classList.remove('highlight-step'));
      const hits = ws.querySelectorAll(`.key-row[data-key-step="${CSS.escape(target)}"]`);
      hits.forEach((h) => h.classList.add('highlight-step'));
      if (hits[0]) hits[0].scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  });
  ws.querySelectorAll('[data-key-cmp]').forEach((b) => {
    b.addEventListener('click', () => {
      toggleCompare(b.dataset.keyCmp);
      renderKeyView(root);
    });
  });
}
