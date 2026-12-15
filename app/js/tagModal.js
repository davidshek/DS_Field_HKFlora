/**
 * Quick Custom Plant Tag Picker & Creator Dialog (v3.1.0)
 * Usable directly from Browse Cards (Family / Genus / Species) and Detail Pages!
 */
import {
  addTaxonTag,
  esc,
  getAllTagStats,
  getTaxonTags,
  removeTaxonTag,
  showToast,
  state,
  taxonDisplayZh,
  toggleTaxonTag,
} from './store.js';
import { navigate } from './router.js';

const STARTER_SUGGESTIONS = ['重點溫習', '易混淆', '有毒慎摸', '行山常見', '原生必認'];

export function openTagModal(rank, id, onChanged = null) {
  const dlg = document.getElementById('tag-dialog');
  const titleEl = document.getElementById('tag-dialog-title');
  const body = document.getElementById('tag-dialog-body');
  if (!dlg || !body) return;

  const item = rank === 'family'
    ? state.famById.get(id)
    : (rank === 'genus' ? state.genById.get(id) : state.spById.get(id));
  const label = item ? `${taxonDisplayZh(item) || item.sShort || item.sci}` : id;
  const sci = item ? (item.sShort || item.sci || '') : '';
  const rankZh = rank === 'family' ? '科' : rank === 'genus' ? '屬' : '種';

  titleEl.textContent = `🏷️ 管理植物標籤（${rankZh}）`;

  const render = () => {
    const curTags = getTaxonTags(rank, id);
    const curSet = new Set(curTags);
    const allStats = getAllTagStats();

    body.innerHTML = `
      <div style="margin-bottom:12px; padding:9px 12px; border-radius:8px; background:var(--bg-alt);">
        <strong style="font-size:0.98rem; color:var(--primary);">${esc(label)}</strong>
        ${sci ? `<span class="sci-name" style="margin-left:6px; font-size:0.84rem; color:var(--ink-2);">${esc(sci)}</span>` : ''}
      </div>

      <form id="tag-add-form" style="display:flex; gap:8px; margin-bottom:14px;">
        <input id="tag-new-input" class="search-input" type="text" style="min-height:38px; padding:6px 12px; font-size:0.9rem;"
          placeholder="輸入新標籤（可用逗號分隔多個）… 如：紅樹林、白乳汁家族" autocomplete="off" />
        <button type="submit" class="btn btn-primary" style="flex-shrink:0;">＋ 加入</button>
      </form>

      <div style="margin-bottom:14px;">
        <div style="font-size:0.82rem; font-weight:700; color:var(--ink-2); margin-bottom:6px;">
          此植物已加上嘅標籤（${curTags.length}）：
        </div>
        <div class="pill-bar" style="gap:6px;">
          ${curTags.length
            ? curTags.map((t) => `
                <span class="user-tag-chip active">
                  <a href="#/browse?tag=${encodeURIComponent(t)}" data-tag-jump="${esc(t)}" style="color:inherit; text-decoration:none;">#${esc(t)}</a>
                  <button type="button" class="chip-x" data-rm-tag="${esc(t)}" title="移除標籤" style="color:inherit;">×</button>
                </span>`).join('')
            : `<span style="font-size:0.82rem; color:var(--ink-3);">尚未加上任何標籤</span>`}
        </div>
      </div>

      ${allStats.length ? `
        <div style="margin-bottom:14px;">
          <div style="font-size:0.82rem; font-weight:700; color:var(--ink-2); margin-bottom:6px;">
            從已有標籤一按套用／取消：
          </div>
          <div class="pill-bar" style="gap:6px;">
            ${allStats.map((st) => {
              const on = curSet.has(st.tag);
              return `
                <button type="button" class="pill ${on ? 'active' : ''}" data-toggle-tag="${esc(st.tag)}" style="min-height:30px; padding:3px 10px; font-size:0.82rem;">
                  ${on ? '✓ ' : '＋ '}#${esc(st.tag)} <span class="cnt">(${st.count})</span>
                </button>`;
            }).join('')}
          </div>
        </div>` : `
        <div style="margin-bottom:14px;">
          <div style="font-size:0.82rem; font-weight:700; color:var(--ink-2); margin-bottom:6px;">
            💡 常用標籤靈感（點擊即可直接建立並套用）：
          </div>
          <div class="pill-bar" style="gap:6px;">
            ${STARTER_SUGGESTIONS.map((t) => `
              <button type="button" class="pill" data-toggle-tag="${esc(t)}" style="min-height:30px; padding:3px 10px; font-size:0.82rem;">
                ＋ #${esc(t)}
              </button>`).join('')}
          </div>
        </div>`}

      <div style="display:flex; justify-content:flex-end; gap:8px; padding-top:8px; border-top:1px solid var(--border);">
        <button type="button" class="btn btn-primary" data-close-dialog>完成</button>
      </div>
    `;

    const inp = body.querySelector('#tag-new-input');
    body.querySelector('#tag-add-form').addEventListener('submit', (e) => {
      e.preventDefault();
      const raw = inp.value.trim();
      if (!raw) return;
      const parts = raw.split(/[,，、;；]+/).map((x) => x.trim()).filter(Boolean);
      let added = 0;
      for (const p of parts) {
        if (addTaxonTag(rank, id, p)) added++;
      }
      if (added) {
        showToast(`🏷️ 已加上 ${added} 個標籤`, 1500);
        if (onChanged) onChanged();
      }
      render();
      body.querySelector('#tag-new-input')?.focus();
    });

    body.querySelectorAll('[data-rm-tag]').forEach((btn) => {
      btn.addEventListener('click', () => {
        removeTaxonTag(rank, id, btn.dataset.rmTag);
        if (onChanged) onChanged();
        render();
      });
    });

    body.querySelectorAll('[data-toggle-tag]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const added = toggleTaxonTag(rank, id, btn.dataset.toggleTag);
        showToast(added ? `🏷️ 已套用 #${btn.dataset.toggleTag}` : `已移除 #${btn.dataset.toggleTag}`, 1300);
        if (onChanged) onChanged();
        render();
      });
    });

    body.querySelectorAll('[data-tag-jump]').forEach((a) => {
      a.addEventListener('click', (e) => {
        e.preventDefault();
        dlg.close();
        navigate(`#/browse?tag=${encodeURIComponent(a.dataset.tagJump)}`);
      });
    });
  };

  render();
  dlg.showModal();
  setTimeout(() => body.querySelector('#tag-new-input')?.focus(), 60);
}
