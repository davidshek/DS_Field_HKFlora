/**
 * View 7: Botany Course & Historical Archive (#/botany)
 * Vault-gated dedicated learning & archive tab:
 *   1. 📖 課程章節 — "Botany for Gardeners" (Brian Capon, Revised Ed., Timber Press)
 *   2. 📚 Book Glossary — Original 384 botanical terms
 *   3. 📜 HK Naturalist (443) — "The Hong Kong Naturalist" (1930–1941, 36 Issues, 443 Articles)
 *      with full-text search, 6-topic filter, and bidirectional links to HK Flora Family/Genus/Species!
 */
import {
  esc,
  formatFloralFormulaHtml,
  getBotanyCourse,
  getBotanyFernsImage,
  getFloralDiagramImage,
  getHkNaturalist,
  isBotanyRead,
  saveLocal,
  showToast,
  state,
  taxonDisplayZh,
  toggleBotanyRead,
} from '../store.js';
import { taxonUrl } from '../router.js';
import { openDictModal } from '../dictModal.js';
import { openLightbox } from './notebookView.js';

const ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');

export const HKNAT_TOPIC_META = {
  botany: { label: '🌿 植物 Botany', short: '🌿 植物', badge: 'badge-native' },
  birds: { label: '🐦 鳥類 Birds', short: '🐦 鳥類', badge: 'badge-hk' },
  fishes: { label: '🐟 魚類與海洋', short: '🐟 魚類／海洋', badge: 'badge-both' },
  insects: { label: '🦋 昆蟲 Insects', short: '🦋 昆蟲', badge: 'badge-sz' },
  herps_mammals: { label: '🐍 爬行與哺乳', short: '🐍 爬行／哺乳', badge: 'badge-exotic' },
  general: { label: '🪨 綜合／地質／氣候', short: '🪨 綜合／書評', badge: 'badge-sz' },
};

const ui = {
  subTab: 'chapters', // 'chapters' | 'glossary' | 'hknat'
  selectedBook: 'all', // 'all' | 'capon' | 'edie1978' | 'bentham1861' | 'omnibus' (v3.13.0)
  activeSecId: '',    // '' = Course Overview, non-empty = Reading view
  query: '',
  glossQuery: '',
  glossLetter: '',
  glossLimit: 60,
  expandedParts: null,
  // HK Naturalist sub-tab state
  activeArtId: '',
  hknatQuery: '',
  hknatTopic: 'all',
  hknatVol: 'all',
  hknatLinkedOnly: false,
  hknatLimit: 60,
  hknatExpandedIssues: null,
  hknatShowAllTaxa: false,
};

function extractWordAtEvent(ev) {
  const rawSel = (window.getSelection?.()?.toString?.() || '').trim();
  const cleanedSel = rawSel.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
  if (cleanedSel && /^[A-Za-z][A-Za-z\-]{1,35}$/.test(cleanedSel)) return cleanedSel;

  let node = null;
  let offset = 0;
  if (document.caretPositionFromPoint) {
    const pos = document.caretPositionFromPoint(ev.clientX, ev.clientY);
    if (pos) { node = pos.offsetNode; offset = pos.offset; }
  } else if (document.caretRangeFromPoint) {
    const range = document.caretRangeFromPoint(ev.clientX, ev.clientY);
    if (range) { node = range.startContainer; offset = range.startOffset; }
  }
  if (node && node.nodeType === Node.TEXT_NODE) {
    const text = node.textContent || '';
    let s = offset;
    let e = offset;
    while (s > 0 && /[A-Za-z\-]/.test(text[s - 1])) s--;
    while (e < text.length && /[A-Za-z\-]/.test(text[e])) e++;
    const word = text.slice(s, e).replace(/^-+|-+$/g, '');
    if (word.length >= 2) return word;
  }
  return '';
}

function renderMobileLearnSwitch() {
  return `
    <div class="mobile-learn-switch">
      <a href="#/glossary">📖 術語詞典</a>
      <a href="#/botany" class="active">🌱 植物課堂</a>
      <a href="#/study">🃏 閃卡測驗</a>
    </div>`;
}

function renderSubTabs(activeTab, totalSec, glossCount) {
  const hknatCount = state.hkNaturalist?.stats?.articles || state.vaultStats?.hkNatArticles || 443;
  return `
    <div class="segmented" id="botany-sub-tabs">
      <button type="button" data-btab="chapters" class="${activeTab === 'chapters' ? 'active' : ''}">📖 課程章節 (${totalSec})</button>
      <button type="button" data-btab="glossary" class="${activeTab === 'glossary' ? 'active' : ''}">📚 Book Glossary (${glossCount})</button>
      <button type="button" data-btab="hknat" class="${activeTab === 'hknat' ? 'active' : ''}">📜 HK Naturalist (${hknatCount})</button>
    </div>`;
}

function bindSubTabSwitch(root) {
  root.querySelector('#botany-sub-tabs')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-btab]');
    if (!b) return;
    const next = b.dataset.btab;
    ui.subTab = next;
    if (next !== 'hknat') ui.activeArtId = '';
    if (next !== 'chapters') ui.activeSecId = '';
    const targetHash = next === 'chapters' ? '#/botany' : `#/botany?tab=${next}`;
    if (location.hash !== targetHash) {
      history.replaceState(null, '', targetHash);
    }
    renderBotanyView(root);
  });
}

export async function renderBotanyView(root, params) {
  if (params?.get('tab')) {
    const t = params.get('tab');
    if (t === 'chapters' || t === 'glossary' || t === 'hknat') ui.subTab = t;
  }
  if (params?.has('art')) {
    ui.activeArtId = params.get('art') || '';
    if (ui.activeArtId) {
      ui.subTab = 'hknat';
      ui.hknatShowAllTaxa = false;
    }
  } else if (params?.get('tab') === 'hknat') {
    ui.activeArtId = '';
  }
  if (params?.has('sec')) {
    ui.activeSecId = params.get('sec') || '';
    if (ui.activeSecId) ui.subTab = 'chapters';
  }

  // Sub-tab 3: The Hong Kong Naturalist (1930–1941, 36 Issues / 443 Articles)
  if (ui.subTab === 'hknat') {
    if (!state.hkNaturalist) {
      root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入《The Hong Kong Naturalist》(1930–1941) 36 期全文文獻庫…</p></div>`;
    }
    const archive = await getHkNaturalist();
    if (!archive) {
      root.innerHTML = `<div class="empty-state">暫未能載入《The Hong Kong Naturalist》文獻庫，請確認已解鎖並更新離線資料包。</div>`;
      return;
    }
    if (ui.activeArtId && archive._artById.has(ui.activeArtId)) {
      renderHkNatArticleReader(root, archive, archive._artById.get(ui.activeArtId));
      return;
    }
    ui.activeArtId = '';
    renderHkNatArchive(root, archive);
    return;
  }

  if (!state.botanyCourse) {
    root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入《Botany for Gardeners》離線植物課堂…</p></div>`;
  }
  const course = await getBotanyCourse();
  if (!course) {
    root.innerHTML = `<div class="empty-state">暫未能載入植物課堂內容，請確認已解鎖並更新離線資料包。</div>`;
    return;
  }

  if (ui.subTab === 'glossary') {
    renderBotanyGlossary(root, course);
    return;
  }

  if (ui.activeSecId && course._secById.has(ui.activeSecId)) {
    renderSectionReader(root, course, course._secById.get(ui.activeSecId));
    return;
  }
  ui.activeSecId = '';
  renderCourseOverview(root, course);
}

// ============================================================================
// Sub-tab 1 & 2: Botany for Gardeners (Brian Capon)
// ============================================================================
function renderCourseOverview(root, course) {
  const books = course._books || [];
  if (!ui.expandedParts) {
    const defIds = [];
    const caponPart = course.parts?.[1]?.id || course.parts?.[0]?.id;
    if (caponPart) defIds.push(caponPart);
    // Keep compact 1-part HK reference books expanded so their sections are immediately visible
    for (const bk of books) {
      if (bk.parts.length === 1 && bk.parts[0]?.id) defIds.push(bk.parts[0].id);
    }
    ui.expandedParts = new Set(defIds);
  }
  const flat = course._flatSections || [];
  const totalSec = flat.length;
  const readCount = flat.filter((s) => isBotanyRead(s.id)).length;
  const pct = totalSec ? Math.round((readCount / totalSec) * 100) : 0;
  const glossCount = course.glossary?.length || 0;
  const qLow = (ui.query || '').trim().toLowerCase();
  const visibleBooks = ui.selectedBook === 'all' ? books : books.filter((b) => b.id === ui.selectedBook);
  const scopedFlat = ui.selectedBook === 'all' ? flat : flat.filter((s) => s.bookId === ui.selectedBook);

  let bodyHtml = '';
  if (qLow) {
    const hits = scopedFlat.filter((s) => s._q.includes(qLow));
    if (!hits.length) {
      bodyHtml = `<div class="empty-state">課堂原文暫無包含「${esc(ui.query)}」的章節。</div>`;
    } else {
      bodyHtml = `
        <div class="stats-strip" style="margin-bottom:10px;">
          <span>搜尋「<strong>${esc(ui.query)}</strong>」找到 <strong>${hits.length}</strong> 節相關課程：</span>
        </div>
        <div style="display:grid; gap:9px;">
          ${hits.map((s) => {
            const read = isBotanyRead(s.id);
            const idx = s.d.toLowerCase().indexOf(qLow);
            let snip = '';
            if (idx >= 0) {
              const start = Math.max(0, idx - 60);
              const end = Math.min(s.d.length, idx + qLow.length + 140);
              snip = (start > 0 ? '…' : '') + s.d.slice(start, end).replace(/\n/g, ' ') + (end < s.d.length ? '…' : '');
            } else {
              snip = s.d.slice(0, 180).replace(/\n/g, ' ') + (s.d.length > 180 ? '…' : '');
            }
            return `
              <article class="card botany-search-hit" data-open-sec="${esc(s.id)}" style="cursor:pointer; padding:12px 14px;">
                <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                  <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                    <span class="badge badge-both" style="font-size:0.72rem;">${esc(s.bookIcon || '📘')} ${esc(s.bookTitle || '')}</span>
                    <strong style="color:var(--primary); font-size:0.96rem;">${read ? '✅ ' : ''}${esc(s.t)}</strong>
                    <span style="font-size:0.78rem; color:var(--ink-3);">${esc(s.chapterTitle)} · p.${s.p}</span>
                  </div>
                  <span class="badge badge-sz">~${s.min} min · ${s.wc} words</span>
                </div>
                <p style="margin:6px 0 0; font-size:0.84rem; color:var(--ink-2); line-height:1.55;">${esc(snip)}</p>
              </article>`;
          }).join('')}
        </div>`;
    }
  } else {
    bodyHtml = `
      <div style="display:grid; gap:18px;">
        ${visibleBooks.map((bk) => {
          const bkSecs = bk.sections || [];
          const bkRead = bkSecs.filter((s) => isBotanyRead(s.id)).length;
          const bkPct = bkSecs.length ? Math.round((bkRead / bkSecs.length) * 100) : 0;
          return `
            <section class="botany-book-group" data-book-id="${esc(bk.id)}">
              <div class="botany-book-header">
                <div style="min-width:0; flex:1;">
                  <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <h2 style="margin:0; font-size:1.06rem; color:var(--primary);">${esc(bk.icon)} ${esc(bk.title)}</h2>
                    <span class="badge badge-sz">${bk.parts.length > 1 ? `${bk.parts.length} 單元 · ` : ''}${bkSecs.length} 節</span>
                  </div>
                  <div style="font-size:0.78rem; color:var(--ink-3); margin-top:2px;">${esc(bk.author)}</div>
                </div>
                <div class="botany-book-prog">
                  <span class="badge ${bkRead === bkSecs.length && bkSecs.length > 0 ? 'badge-native' : 'badge-hk'}">${bkRead} / ${bkSecs.length} 已讀 (${bkPct}%)</span>
                  <div class="prog-bar-wrap" style="width:110px; height:6px; margin-top:4px;">
                    <div class="prog-bar-fill" style="width:${bkPct}%;"></div>
                  </div>
                </div>
              </div>

              <div style="display:grid; gap:11px;">
                ${bk.parts.map((part) => {
                  const partSecs = part.chapters.flatMap((c) => c.sections);
                  const partRead = partSecs.filter((s) => isBotanyRead(s.id)).length;
                  const isOpen = ui.expandedParts.has(part.id);
                  return `
                    <details class="card botany-part-card" data-part-id="${esc(part.id)}" ${isOpen ? 'open' : ''}>
                      <summary class="botany-part-summary">
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                          <strong style="font-size:0.98rem; color:var(--primary);">${esc(part.t)}</strong>
                          <span class="badge badge-sz">${part.chapters.length} ${part.chapters.length === 1 ? 'Chapter' : 'Chapters'} · ${partSecs.length} ${partSecs.length === 1 ? 'Section' : 'Sections'}</span>
                        </div>
                        <span class="badge ${partRead === partSecs.length && partSecs.length > 0 ? 'badge-native' : 'badge-hk'}">
                          ${partRead} / ${partSecs.length} 已讀
                        </span>
                      </summary>
                      <div class="botany-chapters-wrap">
                        ${part.chapters.map((ch) => {
                          const chRead = ch.sections.filter((s) => isBotanyRead(s.id)).length;
                          return `
                            <div class="botany-chapter-block">
                              <div class="botany-chapter-head">
                                <span class="botany-chapter-title">${ch.num ? `Chapter ${ch.num} · ` : ''}${esc(ch.t)}</span>
                                <span style="font-size:0.76rem; color:var(--ink-3);">p.${ch.p} · ${chRead}/${ch.sections.length} 已讀</span>
                              </div>
                              <div class="botany-sec-list">
                                ${ch.sections.map((sec) => {
                                  const done = isBotanyRead(sec.id);
                                  return `
                                    <button type="button" class="botany-sec-item ${done ? 'is-read' : ''}" data-open-sec="${esc(sec.id)}">
                                      <span class="botany-sec-status" aria-hidden="true">${done ? '✅' : '○'}</span>
                                      <span class="botany-sec-name">${esc(sec.t)}</span>
                                      <span class="botany-sec-meta">p.${sec.p} · ~${sec.min} min</span>
                                    </button>`;
                                }).join('')}
                              </div>
                            </div>`;
                        }).join('')}
                      </div>
                    </details>`;
                }).join('')}
              </div>
            </section>`;
        }).join('')}
      </div>`;
  }

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div class="page-hero">
      <div>
        <h1>🌱 植物課堂 · <em>Botany for Gardeners</em> &amp; 香港植物專題</h1>
        <p>收錄 Brian Capon《<em>Botany for Gardeners</em>》、<strong>🌸 <em>Floral Diagrams</em> (Ronse De Craene, 2022 · 14 章 203 幅花圖式)</strong>、<strong><em>Ferns: Lessons in Survival</em> (2025 圖解蕨類演化)</strong>、<strong>Edie (1978) 蕨類導論</strong>、<strong>Bentham (1861) 香港採集史</strong>、<strong>市政局《香港樹木彙編》🪵 樹皮專題</strong>、<strong>🇹🇼 郭城孟《台灣蕨類圖鑑 1–2 冊》導論與名詞解釋</strong>（共 <strong>${books.length} 本教材 · ${totalSec} 節</strong>），以及《<strong>The Hong Kong Naturalist</strong>》(1930–1941) 36 期全文庫！</p>
      </div>
      ${renderSubTabs('chapters', totalSec, glossCount)}
    </div>

    <div class="card" style="margin-bottom:14px; padding:13px 15px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:8px;">
        <div>
          <strong style="color:var(--primary); font-size:0.95rem;">📊 學習進度：已讀 ${readCount} / ${totalSec} 節（${pct}%）</strong>
          <span style="font-size:0.78rem; color:var(--ink-3); margin-left:6px;">空閒時每日睇 1–2 節，進度自動儲於本機並隨 JSON 備份同步</span>
        </div>
        <button type="button" id="btn-botany-random" class="btn btn-primary btn-sm">🎲 隨手學一節${readCount < totalSec ? '（未讀優先）' : ''}</button>
      </div>
      <div class="prog-bar-wrap" style="margin-bottom:12px;">
        <div class="prog-bar-fill" style="width:${pct}%;"></div>
      </div>

      <div class="search-box">
        <input id="botany-search" class="search-input" type="search" value="${esc(ui.query)}"
          placeholder="搜尋課程章節或關鍵字… 如：meristem, photosynthesis, 樹皮, rhizome, Bentham" autocomplete="off" />
        ${ui.query ? `<button type="button" id="botany-search-clear" class="search-clear">×</button>` : ''}
      </div>

      ${books.length > 1 ? `
        <div class="pill-bar botany-book-bar" id="botany-book-bar" style="margin-top:10px;">
          <button type="button" class="pill ${ui.selectedBook === 'all' ? 'active' : ''}" data-bbook="all">📚 全部書籍 (${books.length} 本 · ${totalSec} 節)</button>
          ${books.map((bk) => `
            <button type="button" class="pill ${ui.selectedBook === bk.id ? 'active' : ''}" data-bbook="${esc(bk.id)}">
              ${esc(bk.icon)} ${esc(bk.title)} (${bk.sections.length})
            </button>`).join('')}
        </div>` : ''}
    </div>

    ${bodyHtml}
  `;

  bindSubTabSwitch(root);

  root.querySelector('#botany-book-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-bbook]');
    if (!b) return;
    ui.selectedBook = b.dataset.bbook;
    renderCourseOverview(root, course);
  });

  root.querySelector('#btn-botany-random')?.addEventListener('click', () => {
    const unread = scopedFlat.filter((s) => !isBotanyRead(s.id));
    const pool = unread.length ? unread : scopedFlat;
    if (!pool.length) return;
    const picked = pool[Math.floor(Math.random() * pool.length)];
    ui.activeSecId = picked.id;
    ui.expandedParts.add(picked.partId);
    renderBotanyView(root);
    window.scrollTo({ top: 0, behavior: 'instant' });
  });

  const inp = root.querySelector('#botany-search');
  let tmr = null;
  inp?.addEventListener('input', (e) => {
    ui.query = e.target.value;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderCourseOverview(root, course);
      const nextInp = root.querySelector('#botany-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#botany-search-clear')?.addEventListener('click', () => {
    ui.query = '';
    renderCourseOverview(root, course);
    root.querySelector('#botany-search')?.focus();
  });

  root.querySelectorAll('details[data-part-id]').forEach((det) => {
    det.addEventListener('toggle', () => {
      if (det.open) ui.expandedParts.add(det.dataset.partId);
      else ui.expandedParts.delete(det.dataset.partId);
    });
  });

  root.querySelectorAll('[data-open-sec]').forEach((el) => {
    el.addEventListener('click', () => {
      ui.activeSecId = el.dataset.openSec;
      const sec = course._secById.get(ui.activeSecId);
      if (sec) ui.expandedParts.add(sec.partId);
      renderBotanyView(root);
      window.scrollTo({ top: 0, behavior: 'instant' });
    });
  });
}

function renderSectionReader(root, course, sec) {
  const flat = course._flatSections || [];
  const read = isBotanyRead(sec.id);
  const prevSec = sec._prevId ? course._secById.get(sec._prevId) : null;
  const nextSec = sec._nextId ? course._secById.get(sec._nextId) : null;
  const paras = String(sec.d || '').split('\n').map((p) => p.trim()).filter(Boolean);
  const tapDict = !!state.prefs.tapDict;
  const wcDisplay = sec.wc || sec.w || 0;

  const renderRichBlock = (line) => {
    if (line.startsWith('[[QUOTE:') && line.endsWith(']]')) {
      const inner = line.slice(8, -2);
      const sep = inner.indexOf('|');
      const qt = sep >= 0 ? inner.slice(0, sep).trim() : inner.trim();
      const attr = sep >= 0 ? inner.slice(sep + 1).trim() : '';
      return `
        <blockquote class="botany-epigraph">
          ${qt ? `<p class="botany-epigraph-text">${esc(qt)}</p>` : ''}
          ${attr ? `<footer class="botany-epigraph-attr">— ${esc(attr)}</footer>` : ''}
        </blockquote>`;
    }
    if (line.startsWith('[[SPOTLIGHT:') && line.endsWith(']]')) {
      const parts = line.slice(12, -2).split('|');
      const sci = (parts[0] || '').trim();
      const common = (parts[1] || '').trim();
      const body = parts.slice(2).join('|').trim();
      return `
        <aside class="botany-spotlight">
          <div class="botany-spotlight-head">
            <span class="badge badge-fern">🌿 物種特寫 Species Spotlight</span>
            ${sci ? `<strong class="sci-name">${esc(sci)}</strong>` : ''}
            ${common ? `<span style="color:var(--ink-2); font-size:0.88rem;">· ${esc(common)}</span>` : ''}
          </div>
          ${body ? `<p style="margin:6px 0 0;">${esc(body)}</p>` : ''}
        </aside>`;
    }
    if (line.startsWith('[[SUBHEAD:') && line.endsWith(']]')) {
      return `<h3 class="botany-subhead">${esc(line.slice(10, -2).trim())}</h3>`;
    }
    if (line.startsWith('[[SPEC:') && line.endsWith(']]')) {
      return `<div class="fd-spec-line">${esc(line.slice(7, -2).trim())}</div>`;
    }
    if (line.startsWith('[[FORMULA:') && line.endsWith(']]')) {
      return `<div class="fd-formula-line">${formatFloralFormulaHtml(line.slice(10, -2).trim())}</div>`;
    }
    if (line.startsWith('[[CAPTION:') && line.endsWith(']]')) {
      return `<p class="botany-caption">${esc(line.slice(10, -2).trim())}</p>`;
    }
    if (line.startsWith('[[FDIMG:') && line.endsWith(']]')) {
      const inner = line.slice(8, -2);
      const sep = inner.indexOf('|');
      const imgKey = (sep >= 0 ? inner.slice(0, sep) : inner).trim();
      const cap = (sep >= 0 ? inner.slice(sep + 1) : '').trim();
      return `
        <figure class="botany-figure-box fd-classroom-fig" data-fd-img="${esc(imgKey)}" data-fd-cap="${esc(cap)}">
          <div class="botany-figure-loading">⏳ 正在載入高清花圖式／符號圖表…</div>
          ${cap ? `<figcaption class="botany-figure-cap">${esc(cap)}</figcaption>` : ''}
        </figure>`;
    }
    if (line.startsWith('[[IMG:') && line.endsWith(']]')) {
      const inner = line.slice(6, -2);
      const sep = inner.indexOf('|');
      const imgKey = (sep >= 0 ? inner.slice(0, sep) : inner).trim();
      const cap = (sep >= 0 ? inner.slice(sep + 1) : '').trim();
      return `
        <figure class="botany-figure-box" data-bf-img="${esc(imgKey)}" data-bf-cap="${esc(cap)}">
          <div class="botany-figure-loading">⏳ 正在載入書中植物圖版／構造圖解…</div>
          ${cap ? `<figcaption class="botany-figure-cap">${esc(cap)}</figcaption>` : ''}
        </figure>`;
    }
    return `<p>${esc(line)}</p>`;
  };

  const linkedTaxaHtml = (sec.taxa && sec.taxa.length) ? `
    <section class="botany-taxa-strip" aria-label="本節提及的本 App 植物科屬種">
      <div class="botany-taxa-head">
        <strong>🔗 本節提及的本 App 植物科屬種（${sec.taxa.length}）</strong>
        <span style="font-size:0.75rem; color:var(--ink-3);">點擊直達圖鑑雙語詳情頁</span>
      </div>
      <div class="pill-bar" style="gap:6px; margin-top:7px;">
        ${sec.taxa.map((t) => {
          const rkLbl = t.r === 'family' ? '科' : (t.r === 'genus' ? '屬' : '種');
          const liveItem = t.r === 'species' ? state.spById.get(t.id) : (t.r === 'genus' ? state.genById.get(t.id) : state.famById.get(t.id));
          const zh = (liveItem ? taxonDisplayZh(liveItem) : '') || t.zh || '';
          return `
            <a href="${taxonUrl(t.r, t.id)}" class="river-flora-chip" title="前往 ${esc(zh || t.sci)} 詳情頁">
              <span style="opacity:0.72; font-size:0.7rem;">${rkLbl}</span>
              <strong>${esc(zh || t.sci)}</strong>
              <em>${esc(t.sci)}</em>
            </a>`;
        }).join('')}
      </div>
    </section>` : '';

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
      <button type="button" id="btn-botany-back" class="btn btn-sm btn-soft">← 返回課程目錄</button>
      <div class="pill-bar" style="gap:6px;">
        <button type="button" id="btn-botany-tapdict" class="btn btn-sm ${tapDict ? 'btn-primary' : 'btn-soft'}" title="開啟後單點任何英文字即開植物詞典（平時雙擊亦可）">📖 點詞查字典${tapDict ? '：開' : ''}</button>
        <button type="button" id="btn-botany-read" class="btn btn-sm ${read ? 'btn-primary' : ''}">${read ? '✅ 已讀完' : '○ 標記已讀'}</button>
      </div>
    </div>

    <article class="card botany-reader">
      <header class="botany-reader-head">
        <div class="botany-reader-crumb">
          <span class="badge badge-both" style="font-size:0.72rem; margin-right:2px;">${esc(sec.bookIcon || '📘')} ${esc(sec.bookTitle || '')}</span>
          <span>›</span>
          <span>${esc(sec.partTitle)}</span>
          <span>›</span>
          <span>${sec.chapterNum ? `Chapter ${sec.chapterNum}: ` : ''}${esc(sec.chapterTitle)}</span>
        </div>
        <h1 class="botany-reader-title">${esc(sec.t)}</h1>
        <div class="pill-bar" style="gap:6px; margin-top:6px;">
          <span class="badge badge-sz">Book p.${sec.p}</span>
          <span class="badge badge-hk">~${sec.min} min read${wcDisplay ? ` (${wcDisplay} words)` : ''}</span>
          <span class="badge badge-both">Section ${sec._idx + 1} / ${flat.length}</span>
          ${read ? `<span class="badge badge-native">✅ 已讀</span>` : ''}
        </div>
        <div style="font-size:0.77rem; color:var(--ink-3); margin-top:7px;">
          💡 閱讀貼士：遇見不懂的英文或中文植物術語，直接<strong>反白選字</strong>、<strong>雙擊英文字</strong>，或開啟上方「📖 點詞查字典」即可即時彈出離線權威詞典解釋！
        </div>
      </header>

      <div class="botany-prose ${tapDict ? 'tap-dict-active' : ''}" id="botany-prose-box">
        ${paras.map(renderRichBlock).join('')}
      </div>

      ${linkedTaxaHtml}

      <footer class="botany-reader-foot">
        <div style="font-size:0.76rem; color:var(--ink-3); margin-bottom:12px;">
          Source: ${sec.partSrc ? esc(sec.partSrc) : '<em>Botany for Gardeners</em> (Brian Capon, Revised Edition, Timber Press, 2005)'}, p.${sec.p}.
        </div>
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          ${prevSec
            ? `<button type="button" class="btn btn-sm" data-nav-sec="${esc(prevSec.id)}">← 上一節：${esc(prevSec.t)}</button>`
            : `<span></span>`}
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button type="button" id="btn-botany-read-bottom" class="btn btn-sm ${read ? 'btn-soft' : 'btn-primary'}">${read ? '✅ 已標記已讀（點擊取消）' : '✅ 讀完此節並標記已讀'}</button>
            ${nextSec
              ? `<button type="button" class="btn btn-sm btn-primary" data-nav-sec="${esc(nextSec.id)}">下一節：${esc(nextSec.t)} →</button>`
              : ''}
          </div>
        </div>
      </footer>
    </article>
  `;

  root.querySelector('#btn-botany-back')?.addEventListener('click', () => {
    ui.activeSecId = '';
    renderBotanyView(root);
    window.scrollTo({ top: 0, behavior: 'instant' });
  });

  root.querySelector('#btn-botany-tapdict')?.addEventListener('click', () => {
    state.prefs.tapDict = !state.prefs.tapDict;
    saveLocal();
    window.dispatchEvent(new CustomEvent('flora:tapdict-changed'));
    showToast(state.prefs.tapDict ? '📖 已開啟全站單點查詞：點按任何中英文植物詞即查字典！' : '已關閉單點查詞（仍可隨時反白選字或雙擊查詞）', 2000);
    renderSectionReader(root, course, sec);
  });

  const handleToggleRead = (autoNext = false) => {
    const nowRead = toggleBotanyRead(sec.id);
    showToast(nowRead ? `✅ 已標記已讀：${sec.t}` : `已取消已讀標記`, 1500);
    if (autoNext && nowRead && nextSec) {
      ui.activeSecId = nextSec.id;
      ui.expandedParts.add(nextSec.partId);
      renderBotanyView(root);
      window.scrollTo({ top: 0, behavior: 'instant' });
    } else {
      renderSectionReader(root, course, sec);
    }
  };
  root.querySelector('#btn-botany-read')?.addEventListener('click', () => handleToggleRead(false));
  root.querySelector('#btn-botany-read-bottom')?.addEventListener('click', () => handleToggleRead(false));

  root.querySelectorAll('[data-nav-sec]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.activeSecId = b.dataset.navSec;
      const target = course._secById.get(ui.activeSecId);
      if (target) ui.expandedParts.add(target.partId);
      renderBotanyView(root);
      window.scrollTo({ top: 0, behavior: 'instant' });
    });
  });

  bindProseDictLookup(root.querySelector('#botany-prose-box'), tapDict);

  // Lazy-decrypt & display compressed WebP floral diagrams inside Book #7 (Floral Diagrams 2022)
  const fdFigEls = Array.from(root.querySelectorAll('figure[data-fd-img]'));
  if (fdFigEls.length) {
    for (const fig of fdFigEls) {
      const key = fig.dataset.fdImg;
      const cap = fig.dataset.fdCap || sec.t;
      getFloralDiagramImage(key).then((src) => {
        if (!fig.isConnected) return;
        const loadEl = fig.querySelector('.botany-figure-loading');
        if (!src) {
          if (loadEl) loadEl.remove();
          return;
        }
        const img = document.createElement('img');
        img.src = src;
        img.alt = cap;
        img.className = 'botany-figure-img fd-figure-img';
        img.loading = 'lazy';
        img.addEventListener('click', () => openLightbox(src, cap));
        if (loadEl) loadEl.replaceWith(img);
        else fig.prepend(img);
      });
    }
  }

  // Lazy-decrypt & display compressed botanical plates/diagrams inside Book #6 (Ferns: Lessons in Survival)
  const figEls = Array.from(root.querySelectorAll('figure[data-bf-img]'));
  if (figEls.length) {
    for (const fig of figEls) {
      const key = fig.dataset.bfImg;
      const cap = fig.dataset.bfCap || sec.t;
      getBotanyFernsImage(key).then((src) => {
        if (!fig.isConnected) return;
        const loadEl = fig.querySelector('.botany-figure-loading');
        if (!src) {
          if (loadEl) loadEl.remove();
          return;
        }
        const img = document.createElement('img');
        img.src = src;
        img.alt = cap;
        img.className = 'botany-figure-img';
        img.loading = 'lazy';
        img.addEventListener('click', () => openLightbox(src, cap));
        if (loadEl) loadEl.replaceWith(img);
        else fig.prepend(img);
      });
    }
  }
}

function bindProseDictLookup(proseBox, tapDict) {
  if (!proseBox) return;
  proseBox.addEventListener('dblclick', (ev) => {
    if (ev.target.closest('a, button')) return;
    const w = extractWordAtEvent(ev);
    if (w) openDictModal(w, { mode: 'en' });
  });
  if (tapDict) {
    proseBox.addEventListener('click', (ev) => {
      if (ev.target.closest('a, button')) return;
      const w = extractWordAtEvent(ev);
      if (w) {
        ev.stopPropagation();
        openDictModal(w, { mode: 'en' });
      }
    });
  }
}

function renderBotanyGlossary(root, course) {
  const all = course.glossary || [];
  const totalSec = course._flatSections?.length || 90;
  let pool = all;
  if (ui.glossLetter) {
    const lf = ui.glossLetter.toLowerCase();
    pool = pool.filter((g) => g._k.startsWith(lf));
  }
  const qLow = (ui.glossQuery || '').trim().toLowerCase();
  if (qLow) {
    pool = pool.filter((g) => g._q.includes(qLow));
  }
  const shown = pool.slice(0, ui.glossLimit);

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div class="page-hero">
      <div>
        <h1>📚 <em>Botany for Gardeners</em> · Book Glossary</h1>
        <p>原書附錄 <strong>${all.length}</strong> 條簡明植物學術語定義（由 <code>abscisic acid</code> 至 <code>zygote</code>），點擊詞頭可即時延伸查閱完整 Kew × CSIRO 英文植物詞典！</p>
      </div>
      ${renderSubTabs('glossary', totalSec, all.length)}
    </div>

    <div class="browse-controls card" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="bg-search" class="search-input" type="search" value="${esc(ui.glossQuery)}"
          placeholder="搜尋原書詞表術語… 如：abscisic acid, cambium, cotyledon, meristem, phloem, xylem" autocomplete="off" />
        ${ui.glossQuery ? `<button type="button" id="bg-clear" class="search-clear">×</button>` : ''}
      </div>
      <div class="dict-alpha-bar" id="bg-alpha-bar" aria-label="字母索引">
        <button type="button" class="dict-alpha-btn ${ui.glossLetter === '' ? 'active' : ''}" data-blet="">全部</button>
        ${ALPHABET.map((ch) => `<button type="button" class="dict-alpha-btn ${ui.glossLetter === ch ? 'active' : ''}" data-blet="${ch}">${ch}</button>`).join('')}
      </div>
    </div>

    <div class="stats-strip" style="margin-bottom:10px;">
      <span>共 <strong>${pool.length}</strong> 條原書詞表定義${ui.glossLetter ? `（字首 ${ui.glossLetter}）` : ''}</span>
    </div>

    <div style="display:grid; gap:9px;">
      ${!shown.length
        ? `<div class="empty-state">原書詞表暫無符合「${esc(ui.glossQuery)}」的條目。</div>`
        : shown.map((g) => `
          <article class="dict-entry-card compact">
            <div class="dict-entry-head">
              <h3 class="dict-headword">${esc(g.t)}</h3>
              <button type="button" class="btn btn-sm btn-soft" data-en-lookup="${esc(g.t)}" style="min-height:22px; padding:1px 8px; font-size:0.74rem;">📖 查完整詞典</button>
            </div>
            <div class="dict-def-item" style="margin-top:4px; line-height:1.58;">${esc(g.d)}</div>
          </article>`).join('')}
      ${pool.length > shown.length ? `
        <div class="load-more-wrap">
          <button type="button" id="bg-load-more" class="btn btn-soft">載入更多（剩餘 ${pool.length - shown.length} 條）</button>
        </div>` : ''}
    </div>
  `;

  bindSubTabSwitch(root);

  const inp = root.querySelector('#bg-search');
  let tmr = null;
  inp?.addEventListener('input', (e) => {
    ui.glossQuery = e.target.value;
    ui.glossLimit = 60;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderBotanyGlossary(root, course);
      const nextInp = root.querySelector('#bg-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 120);
  });

  root.querySelector('#bg-clear')?.addEventListener('click', () => {
    ui.glossQuery = '';
    ui.glossLimit = 60;
    renderBotanyGlossary(root, course);
    root.querySelector('#bg-search')?.focus();
  });

  root.querySelector('#bg-alpha-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-blet]');
    if (!b) return;
    ui.glossLetter = b.dataset.blet;
    ui.glossQuery = '';
    ui.glossLimit = 60;
    renderBotanyGlossary(root, course);
  });

  root.querySelector('#bg-load-more')?.addEventListener('click', () => {
    ui.glossLimit += 80;
    renderBotanyGlossary(root, course);
  });

  root.querySelectorAll('[data-en-lookup]').forEach((b) => {
    b.addEventListener('click', () => openDictModal(b.dataset.enLookup, { mode: 'en' }));
  });
}

// ============================================================================
// Sub-tab 3: The Hong Kong Naturalist (1930–1941, 36 Issues / 443 Articles)
// ============================================================================
function _buildSnippet(text, qLow) {
  if (!text) return '';
  if (!qLow) return text.slice(0, 175).replace(/\s+/g, ' ').trim() + (text.length > 175 ? '…' : '');
  const idx = text.toLowerCase().indexOf(qLow);
  if (idx < 0) return text.slice(0, 175).replace(/\s+/g, ' ').trim() + (text.length > 175 ? '…' : '');
  const s = Math.max(0, idx - 65);
  const e = Math.min(text.length, idx + qLow.length + 135);
  return (s > 0 ? '…' : '') + text.slice(s, e).replace(/\s+/g, ' ').trim() + (e < text.length ? '…' : '');
}

function renderHkNatArchive(root, archive) {
  const totalSec = state.botanyCourse?._flatSections?.length || state.vaultStats?.botanySections || 90;
  const glossCount = state.botanyCourse?.glossary?.length || state.vaultStats?.botanyGlossary || 384;
  const st = archive.stats || {};
  const issues = archive.issues || [];
  const allArts = archive.articles || [];
  const topics = st.topics || {};

  if (!ui.hknatExpandedIssues) {
    ui.hknatExpandedIssues = new Set(issues.length ? [issues[0].id] : []);
  }

  const qRaw = (ui.hknatQuery || '').trim();
  const qLow = qRaw.toLowerCase();
  const volFilter = ui.hknatVol;
  const topicFilter = ui.hknatTopic;
  const linkedOnly = ui.hknatLinkedOnly;

  const isFiltering = Boolean(qLow || topicFilter !== 'all' || volFilter !== 'all' || linkedOnly);

  // Build Volume options (Vol 1..10 + Supplements)
  const volGroups = [];
  const seenVol = new Set();
  for (const iss of issues) {
    const vk = iss.sup ? 'sup' : `v${iss.vol}`;
    if (!seenVol.has(vk)) {
      seenVol.add(vk);
      volGroups.push({
        key: vk,
        label: iss.sup ? 'Supplements 1–6 (1932–1938)' : `Vol. ${iss.vol} (${iss.yr})`,
      });
    }
  }

  let bodyHtml = '';

  if (isFiltering) {
    const terms = qLow ? qLow.split(/\s+/).filter(Boolean) : [];
    const hits = allArts.filter((a) => {
      if (topicFilter !== 'all' && a.tp !== topicFilter) return false;
      if (linkedOnly && a._taxaCount === 0) return false;
      if (volFilter !== 'all') {
        const iss = issues[a.ii];
        const vk = iss?.sup ? 'sup' : `v${iss?.vol}`;
        if (vk !== volFilter) return false;
      }
      if (terms.length) {
        return terms.every((tm) => a._qTitle.includes(tm) || a._qText.includes(tm));
      }
      return true;
    });

    // When searching, rank title matches above body-only matches
    if (qLow) {
      hits.sort((a, b) => {
        const at = a._qTitle.includes(qLow) ? 1 : 0;
        const bt = b._qTitle.includes(qLow) ? 1 : 0;
        if (bt !== at) return bt - at;
        return a._idx - b._idx;
      });
    }

    const shown = hits.slice(0, ui.hknatLimit);
    bodyHtml = `
      <div class="stats-strip" style="margin-bottom:10px;">
        <span>符合條件共 <strong>${hits.length}</strong> 篇歷史文章${qRaw ? `（搜尋「<strong>${esc(qRaw)}</strong>」）` : ''}</span>
        ${isFiltering ? `<button type="button" id="hknat-reset-filters" class="btn btn-sm btn-soft" style="min-height:24px; padding:1px 10px; font-size:0.76rem;">重設篩選</button>` : ''}
      </div>
      ${!shown.length
        ? `<div class="empty-state">找不到符合條件的《The Hong Kong Naturalist》文章，請嘗試其他英文關鍵字（如 <code>Orchid</code>、<code>Rhododendron</code>、<code>Ficus</code>、<code>Fern</code>、<code>Ma On Shan</code>）。</div>`
        : `<div style="display:grid; gap:9px;">
            ${shown.map((a) => {
              const tm = HKNAT_TOPIC_META[a.tp] || HKNAT_TOPIC_META.general;
              const snip = _buildSnippet(a.tx, terms[0] || '');
              return `
                <article class="card hknat-hit-card" data-open-art="${esc(a.id)}" style="cursor:pointer; padding:12px 14px;">
                  <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap;">
                    <div style="flex:1; min-width:220px;">
                      <strong style="color:var(--primary); font-size:0.96rem;">${esc(a.t)}</strong>
                      <div class="pill-bar" style="gap:5px; margin-top:5px;">
                        <span class="badge badge-hk">${esc(a._issueLabel)} · ${esc(a._issueDate)}</span>
                        <span class="badge ${tm.badge}">${esc(tm.short)}</span>
                        <span class="badge badge-sz">${a.p} pp. · ${a.wc.toLocaleString()} words</span>
                        ${a._taxaCount > 0 ? `<span class="badge badge-fern">🌿 連結 ${a._taxaCount} 個香港植物</span>` : ''}
                      </div>
                    </div>
                    <span class="btn btn-sm btn-soft" style="pointer-events:none; min-height:26px; font-size:0.76rem;">閱讀全文 →</span>
                  </div>
                  ${snip ? `<p style="margin:7px 0 0; font-size:0.83rem; color:var(--ink-2); line-height:1.55;">${esc(snip)}</p>` : ''}
                </article>`;
            }).join('')}
            ${hits.length > shown.length ? `
              <div class="load-more-wrap">
                <button type="button" id="hknat-load-more" class="btn btn-soft">載入更多（剩餘 ${hits.length - shown.length} 篇）</button>
              </div>` : ''}
          </div>`}
    `;
  } else {
    // Full 36-issue chronological archive browser
    bodyHtml = `
      <div class="stats-strip" style="margin-bottom:10px;">
        <span>依出版時序收錄全部 <strong>${issues.length} 期</strong>（1930–1941，含 4 期特刊 Supplement）· 共 <strong>${allArts.length} 篇</strong>全文 · <strong>${(st.pages || 3240).toLocaleString()} 頁</strong></span>
        <div class="pill-bar" style="gap:6px;">
          <button type="button" id="hknat-expand-all" class="btn btn-sm btn-soft" style="min-height:24px; padding:1px 9px; font-size:0.76rem;">展開全部期號</button>
          <button type="button" id="hknat-collapse-all" class="btn btn-sm btn-soft" style="min-height:24px; padding:1px 9px; font-size:0.76rem;">全部收合</button>
        </div>
      </div>
      <div style="display:grid; gap:11px;">
        ${issues.map((iss) => {
          const isOpen = ui.hknatExpandedIssues.has(iss.id);
          const issArts = (iss.arts || []).map((aid) => archive._artById.get(aid)).filter(Boolean);
          const botCnt = issArts.filter((a) => a.tp === 'botany').length;
          const linkedCnt = issArts.filter((a) => a._taxaCount > 0).length;
          return `
            <details class="card hknat-issue-card" data-issue-id="${esc(iss.id)}" ${isOpen ? 'open' : ''}>
              <summary class="botany-part-summary">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <strong style="font-size:0.98rem; color:var(--primary);">${iss.sup ? '📕 ' : '📜 '}${esc(iss.lb)}</strong>
                  <span class="badge badge-sz">${esc(iss.dt)}</span>
                  <span class="badge badge-hk">${issArts.length} 篇</span>
                  ${botCnt > 0 ? `<span class="badge badge-native">🌿 ${botCnt} 篇植物</span>` : ''}
                </div>
                ${linkedCnt > 0 ? `<span style="font-size:0.76rem; color:var(--ink-3);">${linkedCnt} 篇連結香港植物</span>` : ''}
              </summary>
              <div class="hknat-art-list">
                ${issArts.map((a) => {
                  const tm = HKNAT_TOPIC_META[a.tp] || HKNAT_TOPIC_META.general;
                  return `
                    <button type="button" class="hknat-art-row" data-open-art="${esc(a.id)}">
                      <span class="hknat-art-num">${a.num < 999 ? `${a.num}.` : '·'}</span>
                      <span class="hknat-art-title">${esc(a.t)}</span>
                      <span class="hknat-art-badges">
                        <span class="badge ${tm.badge}">${esc(tm.short)}</span>
                        ${a._taxaCount > 0 ? `<span class="badge badge-fern" title="本文提及 ${a._taxaCount} 個香港植物科／屬／種">🌿 ${a._taxaCount}</span>` : ''}
                        <span class="hknat-art-meta">${a.p}p</span>
                      </span>
                    </button>`;
                }).join('')}
              </div>
            </details>`;
        }).join('')}
      </div>`;
  }

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div class="page-hero">
      <div>
        <h1>📜 香港自然學家 · <em>The Hong Kong Naturalist</em> (1930–1941)</h1>
        <p>G. A. C. Herklots &amp; A. H. Crook 主編之戰前香港自然史權威季刊：完整收錄 <strong>${st.issues || 36} 期 · ${st.articles || 443} 篇全文（${(st.words || 0).toLocaleString()} 字）</strong>，自動雙向連結 <strong>${st.linkedTaxaTotal || 693} 個香港植物科／屬／種</strong>（${(st.totalBacklinks || 1303).toLocaleString()} 條文獻索引）！</p>
      </div>
      ${renderSubTabs('hknat', totalSec, glossCount)}
    </div>

    <div class="card browse-controls" style="margin-bottom:12px;">
      <div class="search-box">
        <input id="hknat-search" class="search-input" type="search" value="${esc(ui.hknatQuery)}"
          placeholder="全文搜尋 443 篇歷史期刊（支援植物學名、香港地名、作者）… 如：Orchidaceae, Rhododendron, Ma On Shan, Herklots, Ficus" autocomplete="off" />
        ${ui.hknatQuery ? `<button type="button" id="hknat-search-clear" class="search-clear">×</button>` : ''}
      </div>

      <div class="pill-bar" id="hknat-topic-bar" style="gap:6px; margin-top:10px;">
        <button type="button" class="chip ${topicFilter === 'all' ? 'active' : ''}" data-htopic="all">全部 (${allArts.length})</button>
        ${Object.entries(HKNAT_TOPIC_META).map(([k, meta]) => `
          <button type="button" class="chip ${topicFilter === k ? 'active' : ''}" data-htopic="${k}">${esc(meta.label)} (${topics[k] || 0})</button>`).join('')}
      </div>

      <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-top:10px;">
        <div class="pill-bar" style="gap:8px;">
          <label style="font-size:0.82rem; color:var(--ink-2); display:inline-flex; align-items:center; gap:6px;">
            卷期篩選：
            <select id="hknat-vol-sel" style="min-height:30px; padding:2px 8px; border-radius:8px; border:1px solid var(--border); background:var(--surface); color:var(--ink); font-size:0.82rem;">
              <option value="all" ${volFilter === 'all' ? 'selected' : ''}>全部 36 期（1930–1941）</option>
              ${volGroups.map((vg) => `<option value="${esc(vg.key)}" ${volFilter === vg.key ? 'selected' : ''}>${esc(vg.label)}</option>`).join('')}
            </select>
          </label>
          <button type="button" id="hknat-linked-toggle" class="chip ${linkedOnly ? 'active' : ''}">🌿 只看連結香港植物</button>
        </div>
        <span style="font-size:0.76rem; color:var(--ink-3);">註：全文文字來自香港大學圖書館數碼典藏（純文字離線可搜，不含高容量掃描圖版）</span>
      </div>
    </div>

    ${bodyHtml}
  `;

  bindSubTabSwitch(root);

  const inp = root.querySelector('#hknat-search');
  let tmr = null;
  inp?.addEventListener('input', (e) => {
    ui.hknatQuery = e.target.value;
    ui.hknatLimit = 60;
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      const pos = inp.selectionStart;
      renderHkNatArchive(root, archive);
      const nextInp = root.querySelector('#hknat-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 180);
  });

  root.querySelector('#hknat-search-clear')?.addEventListener('click', () => {
    ui.hknatQuery = '';
    ui.hknatLimit = 60;
    renderHkNatArchive(root, archive);
    root.querySelector('#hknat-search')?.focus();
  });

  root.querySelector('#hknat-topic-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-htopic]');
    if (!b) return;
    ui.hknatTopic = b.dataset.htopic;
    ui.hknatLimit = 60;
    renderHkNatArchive(root, archive);
  });

  root.querySelector('#hknat-vol-sel')?.addEventListener('change', (e) => {
    ui.hknatVol = e.target.value;
    ui.hknatLimit = 60;
    renderHkNatArchive(root, archive);
  });

  root.querySelector('#hknat-linked-toggle')?.addEventListener('click', () => {
    ui.hknatLinkedOnly = !ui.hknatLinkedOnly;
    ui.hknatLimit = 60;
    renderHkNatArchive(root, archive);
  });

  root.querySelector('#hknat-reset-filters')?.addEventListener('click', () => {
    ui.hknatQuery = '';
    ui.hknatTopic = 'all';
    ui.hknatVol = 'all';
    ui.hknatLinkedOnly = false;
    ui.hknatLimit = 60;
    renderHkNatArchive(root, archive);
  });

  root.querySelector('#hknat-expand-all')?.addEventListener('click', () => {
    ui.hknatExpandedIssues = new Set(issues.map((i) => i.id));
    renderHkNatArchive(root, archive);
  });

  root.querySelector('#hknat-collapse-all')?.addEventListener('click', () => {
    ui.hknatExpandedIssues = new Set();
    renderHkNatArchive(root, archive);
  });

  root.querySelectorAll('details[data-issue-id]').forEach((det) => {
    det.addEventListener('toggle', () => {
      if (det.open) ui.hknatExpandedIssues.add(det.dataset.issueId);
      else ui.hknatExpandedIssues.delete(det.dataset.issueId);
    });
  });

  root.querySelector('#hknat-load-more')?.addEventListener('click', () => {
    ui.hknatLimit += 80;
    renderHkNatArchive(root, archive);
  });

  root.querySelectorAll('[data-open-art]').forEach((el) => {
    el.addEventListener('click', () => {
      ui.activeArtId = el.dataset.openArt;
      ui.hknatShowAllTaxa = false;
      history.replaceState(null, '', `#/botany?tab=hknat&art=${encodeURIComponent(ui.activeArtId)}`);
      renderBotanyView(root);
      window.scrollTo({ top: 0, behavior: 'instant' });
    });
  });
}

function _resolveTaxonChip(rank, id) {
  const obj = rank === 'family' ? state.famById.get(id)
    : (rank === 'genus' ? state.genById.get(id) : state.spById.get(id));
  if (!obj) return null;
  const zh = taxonDisplayZh(obj);
  const sci = obj.sShort || obj.sci || '';
  return { rank, id, zh, sci, url: taxonUrl(rank, id) };
}

function _linkifyParagraphsWithTaxa(paras, linkedChips) {
  // Build map of Latin names to linkify (first occurrence per taxon across the article, longest-first!)
  const targets = [];
  const seenName = new Set();
  for (const c of linkedChips) {
    const clean = (c.sci || '').trim();
    if (!clean || clean.length < 4) continue;
    const low = clean.toLowerCase();
    if (seenName.has(low)) continue;
    seenName.add(low);
    targets.push({ name: clean, low, chip: c });
  }
  if (!targets.length) {
    return paras.map((p) => `<p>${esc(p)}</p>`).join('');
  }
  targets.sort((a, b) => b.name.length - a.name.length);
  const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const pattern = new RegExp(`\\b(${targets.map((t) => escRe(t.name)).join('|')})\\b`, 'gi');
  const byLow = new Map(targets.map((t) => [t.low, t.chip]));
  const linkedOnce = new Set();

  return paras.map((p) => {
    let out = '';
    let lastIdx = 0;
    pattern.lastIndex = 0;
    let m;
    while ((m = pattern.exec(p)) !== null) {
      const matchedText = m[0];
      const low = matchedText.toLowerCase();
      const chip = byLow.get(low);
      if (!chip || linkedOnce.has(chip.id)) continue;
      // For single-word genus, require capitalized match in prose
      if (chip.rank === 'genus' && matchedText[0] !== matchedText[0].toUpperCase()) continue;
      linkedOnce.add(chip.id);
      out += esc(p.slice(lastIdx, m.index));
      const tip = chip.zh ? `${chip.zh} (${chip.sci}) — 點擊查看香港植物詳情` : `${chip.sci} — 點擊查看香港植物詳情`;
      out += `<a href="${chip.url}" class="hknat-inline-link" title="${esc(tip)}">${esc(matchedText)}</a>`;
      lastIdx = m.index + matchedText.length;
    }
    out += esc(p.slice(lastIdx));
    return `<p>${out}</p>`;
  }).join('');
}

function renderHkNatArticleReader(root, archive, art) {
  const tm = HKNAT_TOPIC_META[art.tp] || HKNAT_TOPIC_META.general;
  const prevArt = art._prevInIssue ? archive._artById.get(art._prevInIssue) : null;
  const nextArt = art._nextInIssue ? archive._artById.get(art._nextInIssue) : null;
  const tapDict = !!state.prefs.tapDict;

  const spChips = (art.s || []).map((id) => _resolveTaxonChip('species', id)).filter(Boolean);
  const genChips = (art.g || []).map((id) => _resolveTaxonChip('genus', id)).filter(Boolean);
  const famChips = (art.f || []).map((id) => _resolveTaxonChip('family', id)).filter(Boolean);
  const allChips = [...spChips, ...genChips, ...famChips];

  const MAX_DEFAULT_CHIPS = 18;
  const visibleChips = ui.hknatShowAllTaxa ? allChips : allChips.slice(0, MAX_DEFAULT_CHIPS);

  const paras = String(art.tx || '')
    .split(/\n{2,}/)
    .map((p) => p.replace(/\s+/g, ' ').trim())
    .filter(Boolean);

  const proseHtml = _linkifyParagraphsWithTaxa(paras, allChips);

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
      <button type="button" id="btn-hknat-back" class="btn btn-sm btn-soft">← 返回期刊目錄</button>
      <div class="pill-bar" style="gap:6px;">
        <button type="button" id="btn-hknat-tapdict" class="btn btn-sm ${tapDict ? 'btn-primary' : 'btn-soft'}" title="開啟後單點任何英文字即開植物詞典（平時雙擊亦可）">📖 點詞查字典${tapDict ? '：開' : ''}</button>
      </div>
    </div>

    <article class="card botany-reader">
      <header class="botany-reader-head">
        <div class="botany-reader-crumb">
          <span>The Hong Kong Naturalist</span>
          <span>›</span>
          <span>${esc(art._issueLabel)} (${esc(art._issueDate)})</span>
        </div>
        <h1 class="botany-reader-title">${esc(art.t)}</h1>
        <div class="pill-bar" style="gap:6px; margin-top:6px;">
          <span class="badge ${tm.badge}">${esc(tm.label)}</span>
          <span class="badge badge-hk">${esc(art._issueLabel)} · ${esc(art._issueDate)}</span>
          <span class="badge badge-sz">${art.p} pages · ${art.wc.toLocaleString()} words</span>
          ${allChips.length ? `<span class="badge badge-fern">🌿 連結 ${allChips.length} 個香港植物</span>` : ''}
        </div>
        <div style="font-size:0.77rem; color:var(--ink-3); margin-top:7px;">
          💡 閱讀貼士：綠色虛線底線的拉丁學名可直接點擊跳轉至本 App 對應植物詳情頁；雙擊任何其他英文詞彙（或開啟上方「📖 點詞查字典」）即可查離線植物詞典！
        </div>
      </header>

      ${allChips.length ? `
        <section class="hknat-taxa-box">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
            <strong style="color:var(--primary); font-size:0.88rem;">🌿 本文提及之香港植物（${spChips.length ? `${spChips.length} 種` : ''}${spChips.length && genChips.length ? ' · ' : ''}${genChips.length ? `${genChips.length} 屬` : ''}${(spChips.length || genChips.length) && famChips.length ? ' · ' : ''}${famChips.length ? `${famChips.length} 科` : ''}）</strong>
            <span style="font-size:0.74rem; color:var(--ink-3);">點擊直達本 App 雙語植物詳情頁</span>
          </div>
          <div class="pill-bar" style="gap:6px;">
            ${visibleChips.map((c) => {
              const rkTag = c.rank === 'family' ? '科' : (c.rank === 'genus' ? '屬' : '種');
              const cls = c.rank === 'species' ? 'badge-native' : (c.rank === 'genus' ? 'badge-hk' : 'badge-both');
              return `<a href="${c.url}" class="badge ${cls} hknat-taxon-chip" title="跳轉至 ${esc(c.zh || c.sci)} 詳情頁">
                <span style="opacity:0.72; font-size:0.7rem;">[${rkTag}]</span>
                ${c.zh ? `<strong>${esc(c.zh)}</strong> ` : ''}<em class="sci-name">${esc(c.sci)}</em>
              </a>`;
            }).join('')}
            ${allChips.length > MAX_DEFAULT_CHIPS ? `
              <button type="button" id="btn-hknat-toggle-taxa" class="btn btn-sm btn-soft" style="min-height:24px; padding:1px 10px; font-size:0.75rem;">
                ${ui.hknatShowAllTaxa ? '收合部分植物標籤' : `展開全部 ${allChips.length} 個香港植物`}
              </button>` : ''}
          </div>
        </section>` : ''}

      <div class="botany-prose ${tapDict ? 'tap-dict-active' : ''}" id="hknat-prose-box">
        ${proseHtml || `<p style="color:var(--ink-3);">（此篇無可抽取文字內容）</p>`}
      </div>

      <footer class="botany-reader-foot">
        <div style="font-size:0.76rem; color:var(--ink-3); margin-bottom:12px;">
          Source: <em>The Hong Kong Naturalist</em>, ${esc(art._issueLabel)} (${esc(art._issueDate)}), Article #${art.num} (${art.p} pp.). Historical OCR text archived from HKU Libraries.
        </div>
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          ${prevArt
            ? `<button type="button" class="btn btn-sm" data-nav-art="${esc(prevArt.id)}">← 上一篇：${esc(prevArt.t.slice(0, 38))}${prevArt.t.length > 38 ? '…' : ''}</button>`
            : `<span></span>`}
          ${nextArt
            ? `<button type="button" class="btn btn-sm btn-primary" data-nav-art="${esc(nextArt.id)}">下一篇：${esc(nextArt.t.slice(0, 38))}${nextArt.t.length > 38 ? '…' : ''} →</button>`
            : ''}
        </div>
      </footer>
    </article>
  `;

  root.querySelector('#btn-hknat-back')?.addEventListener('click', () => {
    ui.activeArtId = '';
    history.replaceState(null, '', '#/botany?tab=hknat');
    renderBotanyView(root);
    window.scrollTo({ top: 0, behavior: 'instant' });
  });

  root.querySelector('#btn-hknat-tapdict')?.addEventListener('click', () => {
    state.prefs.tapDict = !state.prefs.tapDict;
    saveLocal();
    showToast(state.prefs.tapDict ? '📖 已開啟單點查詞：點按任何英文字即查植物詞典！' : '已關閉單點查詞（仍可雙擊查詞）', 2000);
    renderHkNatArticleReader(root, archive, art);
  });

  root.querySelector('#btn-hknat-toggle-taxa')?.addEventListener('click', () => {
    ui.hknatShowAllTaxa = !ui.hknatShowAllTaxa;
    renderHkNatArticleReader(root, archive, art);
  });

  root.querySelectorAll('[data-nav-art]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.activeArtId = b.dataset.navArt;
      ui.hknatShowAllTaxa = false;
      history.replaceState(null, '', `#/botany?tab=hknat&art=${encodeURIComponent(ui.activeArtId)}`);
      renderBotanyView(root);
      window.scrollTo({ top: 0, behavior: 'instant' });
    });
  });

  bindProseDictLookup(root.querySelector('#hknat-prose-box'), tapDict);
}
