/**
 * View 5: Botanical Study Flashcards & Multiple-Choice Quiz
 * Focused on Hong Kong flora terminology (Indumentum, Leaf, Habit, Stem, Flower, Fruit).
 */
import { esc, isVaultUnlocked, state } from '../store.js';
import { traitSvg } from '../svgIcons.js';
import { taxonUrl } from '../router.js';

const ui = {
  mode: 'flashcard', // 'flashcard' | 'quiz'
  topic: 'indumentum', // 'all' | 'indumentum' | 'habit' | 'stem' | 'leaf' | 'flower' | 'fruit'
  direction: 'zh2en', // 'zh2en' | 'en2zh'
  deck: [],
  idx: 0,
  flipped: false,
  // Quiz state
  quizQ: null,
  quizAnswered: false,
  quizChoice: -1,
  score: 0,
  total: 0,
};

function getPool(topic) {
  if (topic === 'indumentum') return [...state.indumentum];
  if (topic === 'all') return [...state.indumentum, ...state.traits.filter((t) => !t.indKey)];
  return state.traits.filter((t) => t.organ === topic && !t.indKey);
}

function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function resetDeck() {
  ui.deck = shuffle(getPool(ui.topic));
  ui.idx = 0;
  ui.flipped = false;
  nextQuizQuestion();
}

function nextQuizQuestion() {
  const pool = getPool(ui.topic);
  if (pool.length < 4) {
    ui.quizQ = null;
    return;
  }
  const picked = shuffle(pool).slice(0, 4);
  const target = picked[0];
  const options = shuffle(picked);
  const qType = Math.random() < 0.45 ? 'zh2en' : (Math.random() < 0.7 ? 'en2zh' : 'def2term');
  ui.quizQ = { target, options, qType };
  ui.quizAnswered = false;
  ui.quizChoice = -1;
}

export function renderStudyView(root) {
  if (!ui.deck.length) resetDeck();

  root.innerHTML = `
    ${isVaultUnlocked() ? `
      <div class="mobile-learn-switch">
        <a href="#/glossary">📖 術語詞典</a>
        <a href="#/botany">🌱 植物課堂</a>
        <a href="#/study" class="active">🃏 閃卡測驗</a>
      </div>` : ''}
    <div class="page-hero">
      <div>
        <h1>植物術語閃卡與測驗</h1>
        <p>專為溫習香港植物誌英文術語（如星狀毛 stellate、糙伏毛 strigose、三出脈 triplinerved）而設，全離線隨時練！</p>
      </div>
      <div class="segmented" id="study-mode-seg">
        <button type="button" data-smode="flashcard" class="${ui.mode === 'flashcard' ? 'active' : ''}">🃏 術語閃卡</button>
        <button type="button" data-smode="quiz" class="${ui.mode === 'quiz' ? 'active' : ''}">📝 多選題測驗</button>
      </div>
    </div>

    <div class="pill-bar" id="study-topic-bar" style="margin-bottom:14px;">
      <button type="button" class="pill ${ui.topic === 'indumentum' ? 'active' : ''}" data-topic="indumentum">★ 專攻 18 種披毛</button>
      <button type="button" class="pill ${ui.topic === 'leaf' ? 'active' : ''}" data-topic="leaf">葉部術語</button>
      <button type="button" class="pill ${ui.topic === 'flower' ? 'active' : ''}" data-topic="flower">花序與花</button>
      <button type="button" class="pill ${ui.topic === 'fruit' ? 'active' : ''}" data-topic="fruit">果實與種子</button>
      <button type="button" class="pill ${ui.topic === 'habit' ? 'active' : ''}" data-topic="habit">習性與莖</button>
      <button type="button" class="pill ${ui.topic === 'all' ? 'active' : ''}" data-topic="all">全部綜合</button>
    </div>

    <div id="study-stage">
      ${ui.mode === 'flashcard' ? renderFlashcard() : renderQuiz()}
    </div>
  `;

  root.querySelector('#study-mode-seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-smode]');
    if (!b) return;
    ui.mode = b.dataset.smode;
    if (ui.mode === 'quiz' && !ui.quizQ) nextQuizQuestion();
    renderStudyView(root);
  });

  root.querySelector('#study-topic-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-topic]');
    if (!b) return;
    ui.topic = b.dataset.topic;
    resetDeck();
    renderStudyView(root);
  });

  if (ui.mode === 'flashcard') {
    root.querySelector('#fc-card')?.addEventListener('click', (e) => {
      if (e.target.closest('a')) return;
      ui.flipped = !ui.flipped;
      renderStudyView(root);
    });
    root.querySelector('#fc-prev')?.addEventListener('click', () => {
      ui.idx = (ui.idx - 1 + ui.deck.length) % ui.deck.length;
      ui.flipped = false;
      renderStudyView(root);
    });
    root.querySelector('#fc-next')?.addEventListener('click', () => {
      ui.idx = (ui.idx + 1) % ui.deck.length;
      ui.flipped = false;
      renderStudyView(root);
    });
    root.querySelector('#fc-shuffle')?.addEventListener('click', () => {
      resetDeck();
      renderStudyView(root);
    });
    root.querySelector('#fc-dir')?.addEventListener('click', () => {
      ui.direction = ui.direction === 'zh2en' ? 'en2zh' : 'zh2en';
      ui.flipped = false;
      renderStudyView(root);
    });
  } else {
    root.querySelectorAll('[data-qopt]').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (ui.quizAnswered) return;
        const choiceIdx = Number(btn.dataset.qopt);
        ui.quizChoice = choiceIdx;
        ui.quizAnswered = true;
        ui.total++;
        if (ui.quizQ.options[choiceIdx].id === ui.quizQ.target.id) ui.score++;
        renderStudyView(root);
      });
    });
    root.querySelector('#quiz-next')?.addEventListener('click', () => {
      nextQuizQuestion();
      renderStudyView(root);
    });
  }
}

function renderFlashcard() {
  const card = ui.deck[ui.idx];
  if (!card) return `<div class="empty-state">此分類暫無詞卡。</div>`;
  const frontIsZh = ui.direction === 'zh2en';

  return `
    <div class="flashcard-stage">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; font-size:0.86rem; color:var(--ink-2);">
        <span>進度：<strong>${ui.idx + 1} / ${ui.deck.length}</strong></span>
        <div class="pill-bar" style="gap:6px;">
          <button type="button" id="fc-dir" class="btn btn-sm">${frontIsZh ? '正面：中文 → 考英文' : '正面：英文 → 考中文'}</button>
          <button type="button" id="fc-shuffle" class="btn btn-sm">🔀 洗牌</button>
        </div>
      </div>

      <div class="flashcard" id="fc-card" role="button" tabindex="0">
        <div class="flashcard-svg">${traitSvg(card.svg, 'w100')}</div>
        ${!ui.flipped ? `
          <div style="font-size:0.78rem; color:var(--ink-3); text-transform:uppercase; letter-spacing:0.06em;">點擊卡片翻面睇答案</div>
          <div style="font-size:1.6rem; font-weight:800; color:var(--primary);" class="${frontIsZh ? '' : 'sci-name'}">
            ${esc(frontIsZh ? card.zh : card.en)}
          </div>
          ${!frontIsZh && card.enVar ? `<div style="font-size:0.85rem; color:var(--ink-3);">${esc(card.enVar)}</div>` : ''}
        ` : `
          <div style="font-size:1.35rem; font-weight:800; color:var(--ink);">${esc(card.zh)}</div>
          <div class="sci-name" style="font-size:1.25rem; font-weight:700; color:var(--primary);">${esc(card.en)}</div>
          ${card.enVar ? `<div style="font-size:0.82rem; color:var(--ink-3);">${esc(card.enVar)}</div>` : ''}
          <p style="margin:6px 0 0; font-size:0.9rem; max-width:500px;">${esc(card.defZh)}</p>
          ${card.tip ? `<p style="margin:2px 0 0; font-size:0.84rem; color:var(--ochre); font-weight:600;">🥾 ${esc(card.tip)}</p>` : ''}
          ${card.examples?.length ? `
            <div class="example-links" style="justify-content:center; margin-top:6px;">
              ${card.examples.slice(0, 3).map((ex) => `<a href="${taxonUrl('species', ex.id, card.id)}" class="example-chip">${esc(ex.zh || ex.sci)} <span class="sci-name">${esc(ex.sci)}</span></a>`).join('')}
            </div>` : ''}
        `}
      </div>

      <div style="display:flex; justify-content:center; gap:12px; margin-top:14px;">
        <button type="button" id="fc-prev" class="btn">← 上一張</button>
        <button type="button" id="fc-next" class="btn btn-primary">下一張 →</button>
      </div>
    </div>`;
}

function renderQuiz() {
  if (!ui.quizQ) return `<div class="empty-state">此分類題目不足 4 題，請揀另一個分類。</div>`;
  const { target, options, qType } = ui.quizQ;
  let promptHtml = '';
  if (qType === 'zh2en') {
    promptHtml = `<div style="font-size:0.84rem; color:var(--ink-3);">以下邊個英文術語對應呢個中文特徵？</div>
      <h2 style="margin:6px 0 0; color:var(--primary); font-size:1.45rem;">${esc(target.zh)}</h2>`;
  } else if (qType === 'en2zh') {
    promptHtml = `<div style="font-size:0.84rem; color:var(--ink-3);">以下邊個中文特徵對應呢個英文植物術語？</div>
      <h2 style="margin:6px 0 0; color:var(--primary); font-size:1.45rem;" class="sci-name">${esc(target.en)}</h2>`;
  } else {
    promptHtml = `<div style="font-size:0.84rem; color:var(--ink-3);">睇形態描述估對應術語：</div>
      <p style="margin:8px 0 0; font-size:1rem; font-weight:600;">${esc(target.defZh)}</p>`;
  }

  return `
    <div class="flashcard-stage">
      <div style="display:flex; justify-content:space-between; margin-bottom:10px; font-size:0.88rem;">
        <span>累計答對：<strong>${ui.score} / ${ui.total}</strong>${ui.total ? `（${Math.round((ui.score / ui.total) * 100)}%）` : ''}</span>
      </div>
      <div class="card">
        <div style="display:flex; gap:14px; align-items:center;">
          ${qType !== 'def2term' ? `<div class="glossary-svg-box">${traitSvg(target.svg, 'w100')}</div>` : ''}
          <div>${promptHtml}</div>
        </div>

        <div class="quiz-options">
          ${options.map((opt, idx) => {
            let cls = 'quiz-opt';
            if (ui.quizAnswered) {
              if (opt.id === target.id) cls += ' correct';
              else if (idx === ui.quizChoice) cls += ' wrong';
            }
            const lbl = qType === 'zh2en'
              ? `<span class="sci-name">${esc(opt.en)}</span>`
              : qType === 'en2zh'
                ? esc(opt.zh)
                : `${esc(opt.zh)} · <span class="sci-name">${esc(opt.en)}</span>`;
            return `<button type="button" class="${cls}" data-qopt="${idx}" ${ui.quizAnswered ? 'disabled' : ''}>${lbl}</button>`;
          }).join('')}
        </div>

        ${ui.quizAnswered ? `
          <div style="margin-top:14px; padding-top:12px; border-top:1px solid var(--border);">
            <p style="margin:0 0 6px; font-size:0.88rem;"><strong>解析：</strong>${esc(target.zh)}（${esc(target.en)}）— ${esc(target.defZh)}</p>
            ${target.examples?.[0] ? `<p style="margin:0 0 10px; font-size:0.83rem; color:var(--ink-2);">香港例子：<a href="${taxonUrl('species', target.examples[0].id, target.id)}">${esc(target.examples[0].zh)} <span class="sci-name">${esc(target.examples[0].sci)}</span></a></p>` : ''}
            <button type="button" id="quiz-next" class="btn btn-primary">下一題 →</button>
          </div>` : ''}
      </div>
    </div>`;
}
