/**
 * View 7: Botany Course — "Botany for Gardeners" (Brian Capon, Revised Ed., Timber Press)
 * Vault-gated dedicated learning tab (#/botany).
 * Pure faithful original English chapters/sections + instant botanical dictionary word lookup
 * + personal reading progress tracking + random unread micro-lesson + Book Glossary (384 terms).
 */
import {
  esc,
  getBotanyCourse,
  isBotanyRead,
  saveLocal,
  showToast,
  state,
  toggleBotanyRead,
} from '../store.js';
import { openDictModal } from '../dictModal.js';

const ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');

const ui = {
  subTab: 'chapters', // 'chapters' | 'glossary'
  activeSecId: '',    // '' = Course Overview, non-empty = Reading view
  query: '',
  glossQuery: '',
  glossLetter: '',
  glossLimit: 60,
  expandedParts: null,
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

export async function renderBotanyView(root, params) {
  if (params?.get('tab')) {
    const t = params.get('tab');
    if (t === 'chapters' || t === 'glossary') ui.subTab = t;
  }
  if (params?.has('sec')) {
    ui.activeSecId = params.get('sec') || '';
    if (ui.activeSecId) ui.subTab = 'chapters';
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

function renderCourseOverview(root, course) {
  if (!ui.expandedParts) {
    const defPart = course.parts?.[1]?.id || course.parts?.[0]?.id;
    ui.expandedParts = new Set(defPart ? [defPart] : []);
  }
  const flat = course._flatSections || [];
  const totalSec = flat.length;
  const readCount = flat.filter((s) => isBotanyRead(s.id)).length;
  const pct = totalSec ? Math.round((readCount / totalSec) * 100) : 0;
  const glossCount = course.glossary?.length || 0;
  const qLow = (ui.query || '').trim().toLowerCase();

  let bodyHtml = '';
  if (qLow) {
    const hits = flat.filter((s) => s._q.includes(qLow));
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
                  <div>
                    <strong style="color:var(--primary); font-size:0.96rem;">${read ? '✅ ' : ''}${esc(s.t)}</strong>
                    <span style="font-size:0.78rem; color:var(--ink-3); margin-left:6px;">${esc(s.chapterTitle)} · p.${s.p}</span>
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
      <div style="display:grid; gap:14px;">
        ${(course.parts || []).map((part) => {
          const partSecs = part.chapters.flatMap((c) => c.sections);
          const partRead = partSecs.filter((s) => isBotanyRead(s.id)).length;
          const isOpen = ui.expandedParts.has(part.id);
          return `
            <details class="card botany-part-card" data-part-id="${esc(part.id)}" ${isOpen ? 'open' : ''}>
              <summary class="botany-part-summary">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <strong style="font-size:1.02rem; color:var(--primary);">${esc(part.t)}</strong>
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
      </div>`;
  }

  root.innerHTML = `
    ${renderMobileLearnSwitch()}
    <div class="page-hero">
      <div>
        <h1>🌱 植物課堂 · <em>Botany for Gardeners</em></h1>
        <p>Brian Capon 原著（Revised Edition, Timber Press）原汁原味英文植物學入門：全書 <strong>${course.stats?.parts || 6} 大單元 · ${course.stats?.chapters || 12} 章 · ${totalSec} 節</strong> ＋ <strong>${glossCount} 條書尾詞表</strong>，閱讀時雙擊或單點生字即時查離線植物詞典！</p>
      </div>
      <div class="segmented" id="botany-sub-tabs">
        <button type="button" data-btab="chapters" class="active">📖 課程章節 (${totalSec})</button>
        <button type="button" data-btab="glossary">📚 Book Glossary (${glossCount})</button>
      </div>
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
          placeholder="搜尋英文課程章節或關鍵字… 如：meristem, photosynthesis, xylem, auxin, dormancy, pollination" autocomplete="off" />
        ${ui.query ? `<button type="button" id="botany-search-clear" class="search-clear">×</button>` : ''}
      </div>
    </div>

    ${bodyHtml}
  `;

  root.querySelector('#botany-sub-tabs')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-btab]');
    if (!b) return;
    ui.subTab = b.dataset.btab;
    renderBotanyView(root);
  });

  root.querySelector('#btn-botany-random')?.addEventListener('click', () => {
    const unread = flat.filter((s) => !isBotanyRead(s.id));
    const pool = unread.length ? unread : flat;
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
          <span>${esc(sec.partTitle)}</span>
          <span>›</span>
          <span>${sec.chapterNum ? `Chapter ${sec.chapterNum}: ` : ''}${esc(sec.chapterTitle)}</span>
        </div>
        <h1 class="botany-reader-title">${esc(sec.t)}</h1>
        <div class="pill-bar" style="gap:6px; margin-top:6px;">
          <span class="badge badge-sz">Book p.${sec.p}</span>
          <span class="badge badge-hk">~${sec.min} min read (${sec.wc} words)</span>
          <span class="badge badge-both">Section ${sec._idx + 1} / ${flat.length}</span>
          ${read ? `<span class="badge badge-native">✅ 已讀</span>` : ''}
        </div>
        <div style="font-size:0.77rem; color:var(--ink-3); margin-top:7px;">
          💡 閱讀貼士：遇見不懂的英文植物術語，直接<strong>雙擊該英文字</strong>（或開啟上方「📖 點詞查字典」單點）即可即時彈出離線權威詞典解釋！
        </div>
      </header>

      <div class="botany-prose ${tapDict ? 'tap-dict-active' : ''}" id="botany-prose-box">
        ${paras.map((p) => `<p>${esc(p)}</p>`).join('')}
      </div>

      <footer class="botany-reader-foot">
        <div style="font-size:0.76rem; color:var(--ink-3); margin-bottom:12px;">
          Source: <em>Botany for Gardeners</em> (Brian Capon, Revised Edition, Timber Press, 2005), p.${sec.p}.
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
    showToast(state.prefs.tapDict ? '📖 已開啟單點查詞：點按任何英文字即查植物詞典！' : '已關閉單點查詞（仍可雙擊查詞）', 2000);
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

  const proseBox = root.querySelector('#botany-prose-box');
  if (proseBox) {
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
      <div class="segmented" id="botany-sub-tabs">
        <button type="button" data-btab="chapters">📖 課程章節 (${totalSec})</button>
        <button type="button" data-btab="glossary" class="active">📚 Book Glossary (${all.length})</button>
      </div>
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

  root.querySelector('#botany-sub-tabs')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-btab]');
    if (!b) return;
    ui.subTab = b.dataset.btab;
    renderBotanyView(root);
  });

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
