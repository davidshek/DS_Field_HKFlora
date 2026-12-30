/**
 * Shared Field Botany Trip Modals (v3.22.0, Phase 26):
 *   1. openQuickAddToTripModal(spDetail, onChanged) — 1-tap add species to active/any/new trip from Species Detail Page
 *   2. openTripEditorModal(initial, onSaved)        — Create or edit a field botany trip
 *   3. openTripImportModal(onImported)              — Multi-file JSON trip import & smart lossless merge preview
 */
import {
  addSpeciesToTrip,
  deleteTrip,
  esc,
  getActiveTrip,
  getAllTripTagStats,
  importTripsJson,
  normalizeTripTags,
  previewImportTripsJson,
  removeSpeciesFromTrip,
  saveLocal,
  saveTrip,
  showToast,
  state,
  taxonDisplayZh,
  TRIP_PHENOLOGY,
  TRIP_TAG_SUGGESTIONS,
} from './store.js';

function getTripTagSuggestions() {
  const used = getAllTripTagStats().map((s) => s.tag);
  const seen = new Set(used.map((x) => x.toLowerCase()));
  const merged = [...used];
  for (const s of TRIP_TAG_SUGGESTIONS) {
    if (!seen.has(s.toLowerCase())) {
      seen.add(s.toLowerCase());
      merged.push(s);
    }
  }
  return merged.slice(0, 14);
}

function wireTripTagPills(container, inputEl) {
  if (!container || !inputEl) return;
  const syncChips = () => {
    const activeSet = new Set(normalizeTripTags(inputEl.value).map((x) => x.toLowerCase()));
    container.querySelectorAll('[data-pick-trip-tag]').forEach((btn) => {
      const tg = btn.dataset.pickTripTag || '';
      btn.classList.toggle('active', activeSet.has(tg.toLowerCase()));
    });
  };
  syncChips();
  inputEl.addEventListener('input', syncChips);
  container.querySelectorAll('[data-pick-trip-tag]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const tg = btn.dataset.pickTripTag || '';
      if (!tg) return;
      const cur = normalizeTripTags(inputEl.value);
      const exists = cur.some((x) => x.toLowerCase() === tg.toLowerCase());
      const next = exists
        ? cur.filter((x) => x.toLowerCase() !== tg.toLowerCase())
        : [...cur, tg];
      inputEl.value = next.join(', ');
      syncChips();
    });
  });
}

/** Quick modal launched from any Species Detail Page's "🥾 加入行程" button. */
export function openQuickAddToTripModal(spDetail, onChanged = null) {
  const dlg = document.getElementById('trip-quick-dialog');
  const titleEl = document.getElementById('trip-quick-dialog-title');
  const body = document.getElementById('trip-quick-body');
  if (!dlg || !body || !spDetail) return;

  const spId = spDetail.id;
  const zhName = taxonDisplayZh(spDetail) || spDetail.sciShort || spDetail.sci || '';
  const sciName = spDetail.sciShort || spDetail.sShort || spDetail.sci || '';
  titleEl.textContent = `🥾 加入野外行程 · ${zhName}`;

  const draft = {
    phenology: [],
    note: '',
    observer: state.prefs.tripObserver || '',
    markSeen: true,
    showNewForm: state.trips.length === 0,
    newDate: new Date().toISOString().slice(0, 10),
    newTitle: '',
    newLocation: '',
    newCompanions: '',
    newTags: '',
  };

  const render = () => {
    const activeTrip = getActiveTrip();
    const inTripSet = new Set(
      state.trips.filter((t) => (t.items || []).some((it) => it.spId === spId)).map((t) => t.id)
    );
    const activeHasSp = activeTrip && inTripSet.has(activeTrip.id);
    const phenoSet = new Set(draft.phenology);

    body.innerHTML = `
      <div class="form-grid" style="gap:12px;">
        <div style="padding:8px 11px; border-radius:var(--radius-sm); background:var(--bg-alt); border:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
          <div>
            <strong style="color:var(--primary);">${esc(zhName)}</strong>
            <span class="sci-name" style="margin-left:6px; color:var(--ink-2); font-size:0.86rem;">${esc(sciName)}</span>
          </div>
          <span class="badge ${inTripSet.size ? 'badge-native' : 'badge-sz'}">已收錄於 ${inTripSet.size} 個行程</span>
        </div>

        ${activeTrip ? `
          <div class="trip-quick-active-box">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
              <div>
                <div style="font-size:0.74rem; font-weight:700; color:var(--primary);">
                  ${activeTrip.isActive ? '⭐ 當前進行中行程' : '🕒 最近野外行程'}
                </div>
                <div style="font-weight:800; font-size:0.95rem; color:var(--ink);">
                  ${esc(activeTrip.title)} <span style="font-weight:500; font-size:0.8rem; color:var(--ink-3);">(${esc(activeTrip.date)} · ${(activeTrip.items || []).length} 種)</span>
                </div>
              </div>
              <button type="button" id="tq-btn-quick-active" class="btn btn-primary btn-sm">
                ${activeHasSp ? '✓ 更新此行程物候／備註' : '⚡ 一鍵加入此行程'}
              </button>
            </div>
          </div>` : ''}

        <!-- Optional phenology + note + observer + auto mark seen -->
        <div class="field" style="background:var(--bg-alt); padding:10px 12px; border-radius:var(--radius-sm); border:1px solid var(--border);">
          <label style="font-size:0.82rem; font-weight:700; color:var(--primary); margin-bottom:5px;">選填：本次野外觀察物候與備註</label>
          <div class="pill-bar" style="gap:5px; margin-bottom:8px;">
            ${TRIP_PHENOLOGY.map((p) => `
              <button type="button" class="pill trip-pheno-pill ${phenoSet.has(p.key) ? 'active' : ''}" data-tq-pheno="${p.key}">
                ${p.icon} ${esc(p.zh)}
              </button>`).join('')}
          </div>
          <div class="trip-two-col">
            <input id="tq-note" type="text" value="${esc(draft.note)}" placeholder="單株觀察備註（例：溪邊大樹、盛花期、多株）" />
            <input id="tq-observer" type="text" value="${esc(draft.observer)}" placeholder="記錄人（選填）" />
          </div>
          <label style="display:inline-flex; align-items:center; gap:6px; font-size:0.8rem; color:var(--ink-2); margin-top:8px; cursor:pointer;">
            <input type="checkbox" id="tq-mark-seen" ${draft.markSeen ? 'checked' : ''} />
            <span>加入行程時自動同步標記本種為「✓ 已見過」</span>
          </label>
        </div>

        ${state.trips.length ? `
          <div class="field">
            <label style="font-size:0.84rem; font-weight:700; color:var(--primary);">點選加入／移除以下行程（${state.trips.length}）</label>
            <div class="trip-quick-list">
              ${state.trips.map((t) => {
                const checked = inTripSet.has(t.id);
                return `
                  <div class="trip-quick-row ${checked ? 'is-in' : ''}">
                    <label style="display:flex; align-items:center; gap:8px; flex:1; cursor:pointer; min-width:0;">
                      <input type="checkbox" data-tq-toggle="${esc(t.id)}" ${checked ? 'checked' : ''} />
                      <div style="min-width:0;">
                        <div style="font-weight:700; font-size:0.88rem; color:var(--ink);">
                          ${t.isActive ? '⭐ ' : ''}${esc(t.title)}
                        </div>
                        <div style="font-size:0.75rem; color:var(--ink-3);">
                          📅 ${esc(t.date)}${t.location ? ` · 📍 ${esc(t.location)}` : ''} · 🌿 ${(t.items || []).length} 種${(t.tags || []).length ? ` · ${t.tags.slice(0, 3).map((x) => `#${esc(x)}`).join(' ')}` : ''}
                        </div>
                      </div>
                    </label>
                    <a href="#/notebook?tab=trips&trip=${encodeURIComponent(t.id)}" class="btn btn-sm" data-tq-jump style="min-height:26px; padding:2px 8px; font-size:0.74rem;">查看 →</a>
                  </div>`;
              }).join('')}
            </div>
          </div>` : ''}

        <!-- Inline Quick New Trip Creator -->
        <div style="border-top:1px dashed var(--border); padding-top:10px;">
          <button type="button" id="tq-toggle-new" class="btn btn-sm btn-soft" style="width:100%;">
            ${draft.showNewForm ? '▾ 收起新增行程表單' : '＋ 即場開新野外行程並加入本種'}
          </button>
          ${draft.showNewForm ? `
            <div class="form-grid" style="margin-top:10px; padding:11px; border-radius:var(--radius-sm); background:var(--bg-alt); border:1px solid var(--border); gap:8px;">
              <div class="trip-date-title-row">
                <div class="field">
                  <label>日期</label>
                  <input id="tq-new-date" type="date" value="${esc(draft.newDate)}" />
                </div>
                <div class="field">
                  <label>行程名稱／路線 *</label>
                  <input id="tq-new-title" type="text" value="${esc(draft.newTitle)}" placeholder="例：大帽山南坡賞蕨與樹木" />
                </div>
              </div>
              <div class="form-row-2">
                <div class="field">
                  <label>地點（選填）</label>
                  <input id="tq-new-loc" type="text" value="${esc(draft.newLocation)}" placeholder="例：大帽山郊野公園" />
                </div>
                <div class="field">
                  <label>同行隊友（選填）</label>
                  <input id="tq-new-comp" type="text" value="${esc(draft.newCompanions)}" placeholder="例：David、Alex" />
                </div>
              </div>
              <div class="field">
                <label>🏷️ 行程標籤（選填，逗號分隔）</label>
                <input id="tq-new-tags" type="text" value="${esc(draft.newTags)}" placeholder="例：賞蕨, 郊野公園, 大帽山" />
                <div id="tq-new-tag-picks" class="pill-bar" style="gap:4px; margin-top:5px;">
                  ${getTripTagSuggestions().slice(0, 8).map((tg) => `
                    <button type="button" class="pill" data-pick-trip-tag="${esc(tg)}" style="min-height:24px; padding:1px 8px; font-size:0.73rem;">#${esc(tg)}</button>`).join('')}
                </div>
              </div>
              <button type="button" id="tq-btn-create-and-add" class="btn btn-primary btn-sm">
                🥾 建立新行程（設為進行中）並加入「${esc(zhName)}」
              </button>
            </div>` : ''}
        </div>
      </div>
    `;

    const syncInputs = () => {
      draft.note = body.querySelector('#tq-note')?.value || '';
      draft.observer = (body.querySelector('#tq-observer')?.value || '').trim();
      draft.markSeen = !!body.querySelector('#tq-mark-seen')?.checked;
      if (body.querySelector('#tq-new-date')) draft.newDate = body.querySelector('#tq-new-date').value || draft.newDate;
      if (body.querySelector('#tq-new-title')) draft.newTitle = body.querySelector('#tq-new-title').value || '';
      if (body.querySelector('#tq-new-loc')) draft.newLocation = body.querySelector('#tq-new-loc').value || '';
      if (body.querySelector('#tq-new-comp')) draft.newCompanions = body.querySelector('#tq-new-comp').value || '';
      if (body.querySelector('#tq-new-tags')) draft.newTags = body.querySelector('#tq-new-tags').value || '';
      if (draft.observer !== (state.prefs.tripObserver || '')) {
        state.prefs.tripObserver = draft.observer;
        saveLocal();
      }
    };

    wireTripTagPills(body.querySelector('#tq-new-tag-picks'), body.querySelector('#tq-new-tags'));

    body.querySelectorAll('[data-tq-pheno]').forEach((b) => {
      b.addEventListener('click', () => {
        syncInputs();
        const k = b.dataset.tqPheno;
        if (draft.phenology.includes(k)) draft.phenology = draft.phenology.filter((x) => x !== k);
        else draft.phenology = [...draft.phenology, k];
        render();
      });
    });

    body.querySelector('#tq-btn-quick-active')?.addEventListener('click', async () => {
      if (!activeTrip) return;
      syncInputs();
      await addSpeciesToTrip(
        activeTrip.id,
        { spId, sci: sciName, zh: zhName, phenology: draft.phenology, note: draft.note, observer: draft.observer },
        { markSeen: draft.markSeen }
      );
      showToast(`🥾 已加入「${activeTrip.title}」${draft.markSeen ? '（並標記已見過）' : ''}`, 2200);
      dlg.close();
      if (onChanged) onChanged();
    });

    body.querySelectorAll('[data-tq-toggle]').forEach((cb) => {
      cb.addEventListener('change', async () => {
        syncInputs();
        const tid = cb.dataset.tqToggle;
        if (cb.checked) {
          await addSpeciesToTrip(
            tid,
            { spId, sci: sciName, zh: zhName, phenology: draft.phenology, note: draft.note, observer: draft.observer },
            { markSeen: draft.markSeen }
          );
          showToast('✅ 已加入所選行程', 1600);
        } else {
          await removeSpeciesFromTrip(tid, spId);
          showToast('已從該行程移除', 1500);
        }
        render();
        if (onChanged) onChanged();
      });
    });

    body.querySelectorAll('[data-tq-jump]').forEach((a) => {
      a.addEventListener('click', () => dlg.close());
    });

    body.querySelector('#tq-toggle-new')?.addEventListener('click', () => {
      syncInputs();
      draft.showNewForm = !draft.showNewForm;
      render();
      if (draft.showNewForm) setTimeout(() => body.querySelector('#tq-new-title')?.focus(), 40);
    });

    body.querySelector('#tq-btn-create-and-add')?.addEventListener('click', async () => {
      syncInputs();
      const dt = body.querySelector('#tq-new-date')?.value || new Date().toISOString().slice(0, 10);
      const tt = (body.querySelector('#tq-new-title')?.value || '').trim();
      const loc = (body.querySelector('#tq-new-loc')?.value || '').trim();
      const comp = (body.querySelector('#tq-new-comp')?.value || '').trim();
      const tags = normalizeTripTags(body.querySelector('#tq-new-tags')?.value || '');
      if (!tt) {
        showToast('請填寫行程名稱或山徑路線');
        body.querySelector('#tq-new-title')?.focus();
        return;
      }
      const created = await saveTrip({
        date: dt,
        title: tt,
        location: loc,
        companions: comp,
        tags,
        isActive: true,
        items: [],
      });
      await addSpeciesToTrip(
        created.id,
        { spId, sci: sciName, zh: zhName, phenology: draft.phenology, note: draft.note, observer: draft.observer },
        { markSeen: draft.markSeen }
      );
      showToast(`🥾 已建立「${created.title}」並加入「${zhName}」！`, 2400);
      dlg.close();
      if (onChanged) onChanged();
    });
  };

  render();
  dlg.showModal();
}

/** Create or edit a Field Botany Trip metadata dialog. */
export function openTripEditorModal(initial = {}, onSaved = null) {
  const dlg = document.getElementById('trip-editor-dialog');
  const titleEl = document.getElementById('trip-editor-dialog-title');
  const body = document.getElementById('trip-editor-body');
  if (!dlg || !body) return;

  const isEdit = !!initial.id;
  titleEl.textContent = isEdit ? '✏️ 編輯野外行程資料' : '🥾 新增野外睇植物行程';

  body.innerHTML = `
    <form id="trip-editor-form" class="form-grid" style="gap:10px;">
      <div class="trip-date-title-row">
        <div class="field">
          <label>日期 *</label>
          <input id="te-date" type="date" value="${esc(initial.date || new Date().toISOString().slice(0, 10))}" required />
        </div>
        <div class="field">
          <label>行程名稱／山徑路線 *</label>
          <input id="te-title" type="text" value="${esc(initial.title || '')}" placeholder="例：梧桐寨瀑布賞蕨、大潭水塘樹木研習" required />
        </div>
      </div>

      <div class="form-row-2">
        <div class="field">
          <label>地點／區域</label>
          <input id="te-location" type="text" value="${esc(initial.location || '')}" placeholder="例：大帽山郊野公園、嘉道理農場" />
        </div>
        <div class="field">
          <label>同行隊友／觀察者</label>
          <input id="te-companions" type="text" value="${esc(initial.companions || '')}" placeholder="例：David、Alex、植物組" />
        </div>
      </div>

      <div class="field">
        <label>🏷️ 行程標籤（逗號或空白分隔，方便篩選與查找）</label>
        <input id="te-tags" type="text" value="${esc((initial.tags || []).join(', '))}" placeholder="例：賞蕨, 郊野公園, 大帽山, 導賞" />
        <div id="te-tag-picks" class="pill-bar" style="gap:5px; margin-top:6px;">
          ${getTripTagSuggestions().map((tg) => `
            <button type="button" class="pill" data-pick-trip-tag="${esc(tg)}" style="min-height:25px; padding:1px 9px; font-size:0.75rem;">#${esc(tg)}</button>`).join('')}
        </div>
      </div>

      <div class="field">
        <label>天氣與生境簡述</label>
        <input id="te-weather" type="text" value="${esc(initial.weather || '')}" placeholder="例：晴朗微涼 19°C · 溪谷次生林與濕潤石壁" />
      </div>

      <div class="field">
        <label>行程總結與備註</label>
        <textarea id="te-notes" rows="3" placeholder="記錄今次行程亮點、特別花期現象或下次跟進目標…">${esc(initial.notes || '')}</textarea>
      </div>

      <label style="display:inline-flex; align-items:center; gap:7px; font-size:0.86rem; font-weight:700; color:var(--primary); cursor:pointer;">
        <input type="checkbox" id="te-active" ${initial.isActive || !isEdit ? 'checked' : ''} style="width:auto; flex:0 0 auto; accent-color:var(--primary);" />
        <span>⭐ 設為「當前進行中行程」（喺任何植物種詳情頁按「加入行程」時排最頂一鍵加入）</span>
      </label>

      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-top:6px;">
        ${isEdit ? `<button type="button" id="te-delete" class="btn btn-sm" style="color:var(--danger);">🗑️ 刪除此行程</button>` : '<span></span>'}
        <div style="display:inline-flex; gap:8px;">
          <button type="button" class="btn" data-close-dialog>取消</button>
          <button type="submit" class="btn btn-primary">💾 儲存行程</button>
        </div>
      </div>
    </form>
  `;

  wireTripTagPills(body.querySelector('#te-tag-picks'), body.querySelector('#te-tags'));

  body.querySelector('#te-delete')?.addEventListener('click', async () => {
    if (!confirm(`確定刪除行程「${initial.title}」及當中 ${(initial.items || []).length} 項植物紀錄？`)) return;
    await deleteTrip(initial.id);
    dlg.close();
    showToast('已刪除野外行程');
    if (onSaved) onSaved(null);
  });

  body.querySelector('#trip-editor-form')?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const title = (body.querySelector('#te-title')?.value || '').trim();
    if (!title) {
      showToast('請填寫行程名稱');
      return;
    }
    const saved = await saveTrip({
      ...initial,
      date: body.querySelector('#te-date')?.value || new Date().toISOString().slice(0, 10),
      title,
      location: body.querySelector('#te-location')?.value || '',
      companions: body.querySelector('#te-companions')?.value || '',
      tags: normalizeTripTags(body.querySelector('#te-tags')?.value || ''),
      weather: body.querySelector('#te-weather')?.value || '',
      notes: body.querySelector('#te-notes')?.value || '',
      isActive: !!body.querySelector('#te-active')?.checked,
    });
    dlg.close();
    showToast(isEdit ? '✅ 已更新行程資料！' : `🥾 已建立新行程「${saved.title}」！`);
    if (onSaved) onSaved(saved);
  });

  dlg.showModal();
  setTimeout(() => body.querySelector('#te-title')?.focus(), 40);
}

/** Multi-file Trip JSON Import & Smart Lossless Merge Dialog. */
export function openTripImportModal(onImported = null) {
  const dlg = document.getElementById('trip-editor-dialog');
  const titleEl = document.getElementById('trip-editor-dialog-title');
  const body = document.getElementById('trip-editor-body');
  if (!dlg || !body) return;

  titleEl.textContent = '📥 匯入並整合野外行程記錄（支援多檔隊友 JSON）';
  let fileTexts = [];
  let fileNames = [];
  let mode = 'merge';
  let autoMarkSeen = false;

  const render = () => {
    let previewHtml = '';
    let parseErr = '';
    let preview = null;
    if (fileTexts.length) {
      try {
        preview = previewImportTripsJson(fileTexts, { mode });
        previewHtml = `
          <div class="trip-import-preview">
            <div style="font-weight:800; color:var(--primary); margin-bottom:6px;">
              📋 整合預覽（已選 ${fileNames.length} 個檔案 · 共讀到 ${preview.totalIncoming} 個行程）：
            </div>
            <div class="pill-bar" style="gap:6px; margin-bottom:8px;">
              ${preview.mergedTrips ? `<span class="badge badge-both">🔄 合併現有行程：${preview.mergedTrips}</span>` : ''}
              ${preview.newTrips ? `<span class="badge badge-native">🆕 新增獨立行程：${preview.newTrips}</span>` : ''}
              <span class="badge badge-hk">🌿 新增植物紀錄：+${preview.addedPlants}</span>
              ${preview.updatedPlants ? `<span class="badge badge-sz">✨ 合併重疊物種備註／物候：${preview.updatedPlants}</span>` : ''}
            </div>
            <div style="display:grid; gap:5px; max-height:190px; overflow-y:auto;">
              ${preview.details.map((d) => `
                <div style="font-size:0.8rem; padding:5px 8px; border-radius:6px; background:var(--surface); border:1px solid var(--border); display:flex; justify-content:space-between; gap:8px;">
                  <span>
                    <span class="badge ${d.action === 'merge' ? 'badge-both' : 'badge-native'}" style="font-size:0.7rem;">${d.action === 'merge' ? '合併' : '新增'}</span>
                    <strong>${esc(d.title)}</strong> <span style="color:var(--ink-3);">(${esc(d.date)})</span>
                  </span>
                  <span style="color:var(--ink-2); white-space:nowrap;">+${d.addCnt} 種${d.updCnt ? ` / 合拼 ${d.updCnt}` : ''}</span>
                </div>`).join('')}
            </div>
          </div>`;
      } catch (err) {
        parseErr = err?.message || '無法解析檔案';
      }
    }

    body.innerHTML = `
      <div class="form-grid" style="gap:12px;">
        <div style="font-size:0.84rem; color:var(--ink-2); line-height:1.55;">
          可一次選擇 <strong>1 個或多個</strong>由本 App 導出的行程 JSON（或整機備份檔），將不同裝置或隊友的野外植物觀察無損整合成一份完整記錄。
        </div>

        <div class="field">
          <label>選擇行程 JSON 檔案（可按 Ctrl / 多選同時匯入多位隊友檔案）</label>
          <input id="ti-files" type="file" accept=".json,application/json" multiple />
          ${fileNames.length ? `<div style="font-size:0.77rem; color:var(--primary); margin-top:4px;">已選檔案：${fileNames.map((n) => esc(n)).join('、')}</div>` : ''}
        </div>

        <div class="field">
          <label>整合方式</label>
          <div style="display:grid; gap:7px;">
            <label style="display:flex; align-items:flex-start; gap:7px; padding:8px 10px; border-radius:var(--radius-sm); background:var(--bg-alt); border:1px solid ${mode === 'merge' ? 'var(--primary)' : 'var(--border)'}; cursor:pointer;">
              <input type="radio" name="ti-mode" value="merge" ${mode === 'merge' ? 'checked' : ''} style="margin-top:3px;" />
              <div>
                <strong>🔄 智能無損合併同行程（推薦）</strong>
                <div style="font-size:0.77rem; color:var(--ink-3);">相同 ID 或「同日期＋相同名稱」的行程會自動合併，物種自動去重並同時保留雙方物候標籤、記錄人與備註（絕不遺失任何紀錄）。</div>
              </div>
            </label>
            <label style="display:flex; align-items:flex-start; gap:7px; padding:8px 10px; border-radius:var(--radius-sm); background:var(--bg-alt); border:1px solid ${mode === 'new' ? 'var(--primary)' : 'var(--border)'}; cursor:pointer;">
              <input type="radio" name="ti-mode" value="new" ${mode === 'new' ? 'checked' : ''} style="margin-top:3px;" />
              <div>
                <strong>🆕 一律匯入為獨立新行程</strong>
                <div style="font-size:0.77rem; color:var(--ink-3);">不與現有行程合併，所有匯入行程皆各自獨立保存。</div>
              </div>
            </label>
          </div>
        </div>

        <label style="display:inline-flex; align-items:center; gap:7px; font-size:0.82rem; color:var(--ink-2); cursor:pointer;">
          <input type="checkbox" id="ti-mark-seen" ${autoMarkSeen ? 'checked' : ''} />
          <span>同時將匯入行程中的植物標記為我的「✓ 已見過」（若只匯入隊友觀察，建議保留不勾選）</span>
        </label>

        ${parseErr ? `<div style="padding:9px 11px; border-radius:var(--radius-sm); background:rgba(185,28,28,0.08); color:var(--danger); font-size:0.83rem;">⚠️ ${esc(parseErr)}</div>` : ''}
        ${previewHtml}

        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
          <button type="button" class="btn" data-close-dialog>取消</button>
          <button type="button" id="ti-confirm" class="btn btn-primary" ${!preview ? 'disabled' : ''}>✅ 確認匯入整合</button>
        </div>
      </div>
    `;

    body.querySelector('#ti-files')?.addEventListener('change', async (ev) => {
      const files = Array.from(ev.target.files || []);
      if (!files.length) return;
      fileNames = files.map((f) => f.name);
      fileTexts = await Promise.all(files.map((f) => f.text()));
      render();
    });

    body.querySelectorAll('input[name="ti-mode"]').forEach((r) => {
      r.addEventListener('change', () => {
        mode = r.value;
        render();
      });
    });

    body.querySelector('#ti-mark-seen')?.addEventListener('change', (ev) => {
      autoMarkSeen = !!ev.target.checked;
    });

    body.querySelector('#ti-confirm')?.addEventListener('click', async () => {
      if (!fileTexts.length) return;
      try {
        const res = await importTripsJson(fileTexts, { mode, autoMarkSeen });
        dlg.close();
        showToast(
          `✅ 行程整合完成：新增 ${res.newTrips} 個行程、合併 ${res.mergedTrips} 個行程（+${res.addedPlants} 種植物${res.mergedPlants ? `、合拼 ${res.mergedPlants} 筆重疊備註` : ''}）`,
          3800
        );
        if (onImported) onImported(res);
      } catch (err) {
        showToast(`⚠️ 匯入失敗：${err?.message || err}`, 3200);
      }
    });
  };

  render();
  dlg.showModal();
}
