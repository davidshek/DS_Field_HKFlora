/**
 * View 6: Field Notebook, Sightings with Photo EXIF GPS Upload, Interactive HK Plant Map,
 * Bidirectionally Linked Plant Photography Log, Generic Markdown Field Notes, Custom Tag Manager,
 * User Progress Dashboard & Persistent Offline Manager (v3.1.0)
 */
import {
  addSpeciesToTrip,
  checkForAppUpdate,
  deleteFieldNote,
  deleteSighting,
  deleteTagEverywhere,
  deleteTrip,
  esc,
  exportTripMarkdown,
  exportTripsCsv,
  exportTripsJson,
  exportUserBackup,
  FIELD_NOTE_CATEGORIES,
  findNearestOutdoorLandmark,
  getAllPhotographedTaxonKeys,
  getAllTagStats,
  getAllTripTagStats,
  getEffectivePhotoRecord,
  getHkOutdoor,
  getTaxonTags,
  getTripItemKey,
  getTripsForSpecies,
  importUserBackup,
  isVaultUnlocked,
  loadAndApplyKfbgVault,
  performSafeAppUpdate,
  PHOTO_SHOTS,
  removeSpeciesFromTrip,
  renameTag,
  saveFieldNote,
  saveLocal,
  saveSighting,
  setActiveTrip,
  showToast,
  state,
  syncSameDaySightingsToTrip,
  taxonDisplayZh,
  togglePhotoShot,
  togglePinFieldNote,
  TRIP_PHENOLOGY,
  updateTripItem,
} from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { compressImageFile, extractPhotoExif } from '../exif.js';
import { HKMapWidget } from '../mapWidget.js';
import { taxonUrl } from '../router.js';
import { renderMarkdown } from '../markdown.js';
import { tryUnlockWithNoteText } from '../vault.js';
import { openTripEditorModal, openTripImportModal } from '../tripModal.js';

const ui = {
  tab: 'map',             // 'map' | 'trips' | 'photos' | 'sightings' | 'notes' | 'progress' | 'saved' | 'offline'
  searchQuery: '',        // Unified global Notebook keyword filter across all tabs
  focusSightingId: '',
  activeTripId: '',       // Selected trip ID inside 'trips' tab ('' = list view)
  tripSort: 'recent',     // 'recent' | 'phylo'
  tripTags: [],           // Selected tag filter(s) on Trips list (AND match)
  editingTripItemKey: '', // Inline note/phenology editor inside a trip
  // Generic Field Notes filter
  noteCategory: 'all',    // 'all' | 'pinned' | <category>
  // Photo Log filters
  photoGroupMode: 'tree', // 'tree' (科->屬->種) | 'list'
  photoStatusFilter: 'all', // 'all' | 'missing' | 'complete' | 'fl_now' | 'fr_now'
  photoMissingShot: '',
  // Progress Family filter
  progFamFilter: 'active', // 'active' (已開始紀錄的科) | 'all' (全部 263 科)
};

let activeMap = null;

// ---------------- Shared Lightbox ----------------
export function openLightbox(src, caption = '') {
  const dlg = document.getElementById('lightbox-dialog');
  const img = document.getElementById('lightbox-img');
  const cap = document.getElementById('lightbox-cap');
  if (!dlg || !img) return;
  img.src = src;
  cap.textContent = caption || '';
  dlg.showModal();
}

// ---------------- Shared Sighting Modal (EXIF GPS + Phone GPS + Tap-on-Map + Photo Shots Tagging!) ----------------
export function openSightingModal(initial = {}, onSaved = null) {
  const dlg = document.getElementById('sighting-dialog');
  const titleEl = document.getElementById('sighting-dialog-title');
  const body = document.getElementById('sighting-body');
  if (!dlg || !body) return;

  const isEdit = !!initial.id;
  titleEl.textContent = isEdit ? '編輯植物發現地點與相片' : '記錄植物發現地點與實拍相片';

  const draft = {
    id: initial.id || '',
    taxonId: initial.taxonId || '',
    rank: initial.rank || 'species',
    sci: initial.sci || '',
    zh: initial.zh || '',
    lat: typeof initial.lat === 'number' ? initial.lat : null,
    lng: typeof initial.lng === 'number' ? initial.lng : null,
    place: initial.place || '',
    date: initial.date || new Date().toISOString().slice(0, 10),
    note: initial.note || '',
    photos: Array.isArray(initial.photos) ? [...initial.photos] : [],
    shots: Array.isArray(initial.shots) ? [...initial.shots] : [],
    traits: Array.isArray(initial.traits) ? [...initial.traits] : [],
  };

  let pickerMap = null;

  const renderModal = () => {
    const shotSet = new Set(draft.shots);
    body.innerHTML = `
      <form id="sighting-form" class="form-grid">
        <div class="field">
          <label>對應植物（可搜尋選取香港植物，或自由填寫）</label>
          <input id="sg-plant-search" type="text" value="${esc(draft.zh ? `${draft.zh} (${draft.sci})` : draft.sci)}"
            placeholder="輸入中文名或學名搜尋並點選… 例如：台灣相思、Ficus microcarpa" autocomplete="off" />
          <div id="sg-plant-suggest" class="pill-bar" style="margin-top:6px;"></div>
        </div>

        <div class="field">
          <label>📷 上載植物／位置實拍相片（自動讀取相片內嵌 EXIF GPS 座標與拍攝日期！）</label>
          <input id="sg-photo-input" type="file" accept="image/*" multiple />
          <div id="sg-photos" class="sighting-photos-grid">
            ${draft.photos.map((src, i) => `
              <div class="sighting-photo-item">
                <img src="${src}" data-lb="${i}" alt="相片 ${i + 1}" />
                <button type="button" class="sighting-photo-rm" data-rm-photo="${i}" title="移除">×</button>
              </div>`).join('')}
          </div>
        </div>

        <div class="field" style="background:var(--bg-alt); padding:10px 12px; border-radius:8px;">
          <label style="color:var(--primary);">🏷️ 今次影咗邊啲植物部位？（儲存後自動同步進該植物嘅「📷 攝影紀錄」）</label>
          <div class="pill-bar" style="gap:6px; margin-top:4px;">
            ${PHOTO_SHOTS.map((sh) => {
              const on = shotSet.has(sh.key);
              return `
                <button type="button" class="photo-shot-pill ${on ? 'done' : ''}" data-sg-shot="${sh.key}">
                  <span>${on ? '✅' : sh.icon}</span>
                  <span>${sh.zh}</span>
                </button>`;
            }).join('')}
          </div>
        </div>

        <div class="form-row-2">
          <div class="field">
            <label for="sg-place">地點名稱（山徑／郊野公園）</label>
            <input id="sg-place" type="text" value="${esc(draft.place)}" placeholder="例如：大帽山扶輪公園、龍脊步道" />
            <div id="sg-near-landmark" style="margin-top:5px;"></div>
          </div>
          <div class="field">
            <label for="sg-date">發現日期</label>
            <input id="sg-date" type="date" value="${esc(draft.date)}" />
          </div>
        </div>

        <div class="field">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:6px;">
            <label style="margin:0;">📍 GPS 位置座標（點擊下方地圖即可落釘／微調）</label>
            <button type="button" id="sg-btn-gps" class="btn btn-sm btn-soft">🛰️ 取得目前手機 GPS</button>
          </div>
          <div class="form-row-2" style="margin-bottom:8px;">
            <input id="sg-lat" type="number" step="0.000001" placeholder="緯度 Lat（如 22.4117）" value="${draft.lat != null ? draft.lat : ''}" />
            <input id="sg-lng" type="number" step="0.000001" placeholder="經度 Lng（如 114.1239）" value="${draft.lng != null ? draft.lng : ''}" />
          </div>
          <div id="sg-picker-map"></div>
        </div>

        <div class="field">
          <label for="sg-note">野外觀察筆記（例如生境、花果狀況、周邊地標方便日後搵返）</label>
          <textarea id="sg-note" rows="3" placeholder="例如：石級旁向陽灌叢，開花中，葉背有明顯星狀毛…">${esc(draft.note)}</textarea>
        </div>

        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
          ${isEdit ? `<button type="button" id="sg-delete" class="btn btn-danger" style="margin-right:auto;">刪除此紀錄</button>` : ''}
          <button type="button" class="btn" data-close-dialog>取消</button>
          <button type="submit" class="btn btn-primary">儲存發現與攝影紀錄</button>
        </div>
      </form>
    `;

    const updateNearestLandmarkHint = async (lat, lng) => {
      const slot = body.querySelector('#sg-near-landmark');
      if (!slot || !isVaultUnlocked() || lat == null || lng == null || Number.isNaN(lat) || Number.isNaN(lng)) return;
      try {
        if (!state.hkOutdoor) await getHkOutdoor();
        const hit = findNearestOutdoorLandmark(lat, lng, 900);
        if (!hit || !slot.isConnected) {
          if (slot.isConnected) slot.innerHTML = '';
          return;
        }
        slot.innerHTML = `
          <button type="button" class="example-chip" id="sg-apply-near" style="font-size:0.76rem; color:var(--primary); border-color:var(--primary);">
            📍 鄰近：${esc(hit.label)}（${hit.distM}m）· 一鍵填入
          </button>`;
        slot.querySelector('#sg-apply-near')?.addEventListener('click', () => {
          draft.place = hit.label;
          const placeEl = body.querySelector('#sg-place');
          if (placeEl) placeEl.value = hit.label;
          showToast(`已自動填入地點：${hit.label}`, 1600);
        });
      } catch (_) {}
    };

    const mapHost = body.querySelector('#sg-picker-map');
    if (pickerMap) pickerMap.destroy();
    pickerMap = new HKMapWidget(mapHost, {
      compact: true,
      lat: draft.lat ?? 22.355,
      lng: draft.lng ?? 114.145,
      zoom: draft.lat != null ? 14 : 11,
      pickMode: true,
      picked: draft.lat != null ? { lat: draft.lat, lng: draft.lng } : null,
      onPick: ({ lat, lng }) => {
        draft.lat = lat;
        draft.lng = lng;
        body.querySelector('#sg-lat').value = lat;
        body.querySelector('#sg-lng').value = lng;
        showToast(`已選定地圖位置：${lat.toFixed(5)}, ${lng.toFixed(5)}`, 1600);
        updateNearestLandmarkHint(lat, lng);
      },
      onGpsError: (msg) => showToast(msg, 3400),
      onGpsStateChange: (mode, pos) => {
        if (mode === 'locating') showToast('📡 正在定位現時位置（行山無網亦可用手機 GPS）…', 1800);
        else if (mode === 'follow' && pos) {
          showToast(`🎯 GPS 實時定位成功（±${Math.round(pos.accuracy)}m）`, 2000);
          updateNearestLandmarkHint(pos.lat, pos.lng);
        }
        else if (mode === 'off') showToast('已停止實時 GPS 定位追蹤', 1500);
      },
    });
    if (draft.lat != null && draft.lng != null) {
      updateNearestLandmarkHint(draft.lat, draft.lng);
    }

    body.querySelectorAll('[data-sg-shot]').forEach((b) => {
      b.addEventListener('click', () => {
        const k = b.dataset.sgShot;
        if (draft.shots.includes(k)) draft.shots = draft.shots.filter((x) => x !== k);
        else draft.shots = [...draft.shots, k];
        renderModal();
      });
    });

    const plantInput = body.querySelector('#sg-plant-search');
    const suggestBox = body.querySelector('#sg-plant-suggest');
    plantInput.addEventListener('input', () => {
      const q = normalizeSearch(plantInput.value);
      if (!q || q.length < 1) {
        suggestBox.innerHTML = '';
        return;
      }
      const hits = state.species.filter((s) => s.hk && s._q.includes(q)).slice(0, 6);
      suggestBox.innerHTML = hits.map((s) => `
        <button type="button" class="example-chip" data-pick-sp="${s.id}">
          ${esc(taxonDisplayZh(s) || s.sShort)} <span class="sci-name">${esc(s.sShort)}</span>
        </button>`).join('');
      suggestBox.querySelectorAll('[data-pick-sp]').forEach((b) => {
        b.addEventListener('click', () => {
          const s = state.spById.get(b.dataset.pickSp);
          if (!s) return;
          draft.taxonId = s.id;
          draft.rank = 'species';
          draft.sci = s.sShort || s.sci;
          draft.zh = taxonDisplayZh(s);
          plantInput.value = `${draft.zh} (${draft.sci})`;
          suggestBox.innerHTML = '';
        });
      });
    });

    body.querySelector('#sg-place').addEventListener('input', (e) => (draft.place = e.target.value));
    body.querySelector('#sg-date').addEventListener('input', (e) => (draft.date = e.target.value));
    body.querySelector('#sg-note').addEventListener('input', (e) => (draft.note = e.target.value));
    const syncLatLng = () => {
      const la = parseFloat(body.querySelector('#sg-lat').value);
      const ln = parseFloat(body.querySelector('#sg-lng').value);
      if (!Number.isNaN(la) && !Number.isNaN(ln)) {
        draft.lat = la;
        draft.lng = ln;
        pickerMap.setPicked(la, ln);
        pickerMap.setCenter(la, ln, Math.max(pickerMap.zoom, 14));
      }
    };
    body.querySelector('#sg-lat').addEventListener('change', syncLatLng);
    body.querySelector('#sg-lng').addEventListener('change', syncLatLng);

    body.querySelector('#sg-photo-input').addEventListener('change', async (e) => {
      const files = Array.from(e.target.files || []);
      if (!files.length) return;
      let gpsFound = false;
      for (const file of files.slice(0, 6)) {
        const exif = await extractPhotoExif(file);
        if (exif.lat != null && exif.lng != null && !gpsFound) {
          draft.lat = exif.lat;
          draft.lng = exif.lng;
          gpsFound = true;
        }
        if (exif.date && !isEdit) draft.date = exif.date;
        try {
          const dataUrl = await compressImageFile(file, 1280, 0.82);
          draft.photos.push(dataUrl);
        } catch (err) {
          showToast(err.message || '圖片處理失敗');
        }
      }
      if (gpsFound) {
        showToast(`✅ 已從相片 EXIF 自動讀取 GPS（${draft.lat.toFixed(5)}, ${draft.lng.toFixed(5)}）！`, 3400);
      } else {
        showToast('已加入相片（相片無 EXIF GPS，可直接點下方地圖落釘）', 2800);
      }
      renderModal();
    });

    body.querySelectorAll('[data-rm-photo]').forEach((b) => {
      b.addEventListener('click', () => {
        draft.photos.splice(Number(b.dataset.rmPhoto), 1);
        renderModal();
      });
    });
    body.querySelectorAll('[data-lb]').forEach((img) => {
      img.addEventListener('click', () => openLightbox(draft.photos[Number(img.dataset.lb)], draft.place || draft.zh));
    });

    body.querySelector('#sg-btn-gps').addEventListener('click', () => {
      if (!navigator.geolocation) {
        showToast('此瀏覽器不支援 GPS 定位');
        return;
      }
      showToast('正在定位（行山無訊號亦可用手機 GPS）…');
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          draft.lat = Number(pos.coords.latitude.toFixed(6));
          draft.lng = Number(pos.coords.longitude.toFixed(6));
          body.querySelector('#sg-lat').value = draft.lat;
          body.querySelector('#sg-lng').value = draft.lng;
          pickerMap.setPicked(draft.lat, draft.lng);
          pickerMap.setCenter(draft.lat, draft.lng, 15);
          updateNearestLandmarkHint(draft.lat, draft.lng);
          showToast(`GPS 定位成功（精準度 ±${Math.round(pos.coords.accuracy)}m）`);
        },
        () => showToast('無法取得定位，請檢查瀏覽器位置權限或直接點地圖落釘'),
        { enableHighAccuracy: true, timeout: 12000 }
      );
    });

    body.querySelector('#sg-delete')?.addEventListener('click', async () => {
      if (!confirm('確定刪除此植物發現地點紀錄？')) return;
      await deleteSighting(draft.id);
      if (pickerMap) pickerMap.destroy();
      dlg.close();
      showToast('已刪除發現紀錄');
      if (onSaved) onSaved();
    });

    body.querySelector('#sighting-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!draft.zh && !draft.sci) {
        const typed = plantInput.value.trim();
        if (typed) draft.zh = typed;
        else {
          showToast('請輸入或選取植物名稱');
          return;
        }
      }
      const la = parseFloat(body.querySelector('#sg-lat').value);
      const ln = parseFloat(body.querySelector('#sg-lng').value);
      draft.lat = !Number.isNaN(la) ? la : null;
      draft.lng = !Number.isNaN(ln) ? ln : null;

      await saveSighting(draft);
      if (pickerMap) pickerMap.destroy();
      dlg.close();
      showToast('✅ 已儲存發現地點、相片並同步攝影打卡！');
      if (onSaved) onSaved();
    });
  };

  renderModal();
  dlg.showModal();
  dlg.addEventListener('close', () => {
    if (pickerMap) {
      pickerMap.destroy();
      pickerMap = null;
    }
  }, { once: true });
}

// ---------------- Generic Markdown Field Note Modal (v3.1.0) ----------------
export function openFieldNoteModal(initial = {}, onSaved = null) {
  const dlg = document.getElementById('field-note-dialog');
  const titleEl = document.getElementById('field-note-dialog-title');
  const body = document.getElementById('field-note-body');
  if (!dlg || !body) return;

  const isEdit = !!initial.id;
  titleEl.textContent = isEdit ? '編輯野外學習筆記（支援 Markdown）' : '新增野外學習筆記（支援 Markdown）';

  const draft = {
    id: initial.id || '',
    title: initial.title || '',
    category: initial.category || FIELD_NOTE_CATEGORIES[0],
    tags: Array.isArray(initial.tags) ? [...initial.tags] : [],
    content: initial.content || '',
    photos: Array.isArray(initial.photos) ? [...initial.photos] : [],
    pinned: !!initial.pinned,
    createdAt: initial.createdAt || Date.now(),
  };

  let mode = 'edit'; // 'edit' | 'preview'
  let pickerOpen = ''; // '' | 'plant' | 'tag'

  const insertAtCursor = (ta, before, after = '', placeholder = '') => {
    const start = ta.selectionStart ?? ta.value.length;
    const end = ta.selectionEnd ?? ta.value.length;
    const selected = ta.value.slice(start, end) || placeholder;
    const nextVal = ta.value.slice(0, start) + before + selected + after + ta.value.slice(end);
    draft.content = nextVal;
    ta.value = nextVal;
    const caret = start + before.length + selected.length + after.length;
    ta.focus();
    try { ta.setSelectionRange(caret, caret); } catch (_) {}
  };

  const renderModal = () => {
    const knownCats = new Set(FIELD_NOTE_CATEGORIES);
    if (draft.category) knownCats.add(draft.category);
    const allTagStats = getAllTagStats();

    body.innerHTML = `
      <form id="fnote-form" class="form-grid">
        <div class="form-row-2">
          <div class="field">
            <label for="fn-title">筆記標題 *</label>
            <input id="fn-title" type="text" value="${esc(draft.title)}"
              placeholder="例如：野外快速分辨大戟科 vs 桑科 vs 夾竹桃科" />
          </div>
          <div class="field">
            <label for="fn-cat">分類</label>
            <div style="display:flex; gap:6px;">
              <select id="fn-cat" style="flex:1;">
                ${Array.from(knownCats).map((c) => `<option value="${esc(c)}" ${draft.category === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}
                <option value="__custom__">＋ 自訂分類…</option>
              </select>
              <label style="display:inline-flex; align-items:center; gap:5px; font-size:0.84rem; margin:0; white-space:nowrap; cursor:pointer; padding:0 8px; border:1px solid var(--border); border-radius:8px; background:var(--bg);">
                <input id="fn-pin" type="checkbox" ${draft.pinned ? 'checked' : ''} style="width:auto;" />
                📌 置頂
              </label>
            </div>
          </div>
        </div>

        <div class="field">
          <label for="fn-tags">相關標籤（逗號分隔，可與植物標籤互通）</label>
          <input id="fn-tags" type="text" value="${esc(draft.tags.join(', '))}"
            placeholder="例如：白乳汁, 葉序分辨, 冬季落葉" />
          ${allTagStats.length ? `
            <div class="pill-bar" style="gap:5px; margin-top:5px;">
              <span style="font-size:0.75rem; color:var(--ink-3);">快速套用植物標籤：</span>
              ${allTagStats.slice(0, 12).map((st) => `
                <button type="button" class="pill" data-fn-addtag="${esc(st.tag)}" style="min-height:24px; padding:1px 8px; font-size:0.75rem;">＋ #${esc(st.tag)}</button>`).join('')}
            </div>` : ''}
        </div>

        <div class="field">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
            <label style="margin:0;">筆記內容（支援 Markdown 語法、內部植物連結與 #標籤）</label>
            <div class="segmented" id="fn-mode-seg">
              <button type="button" data-fnmode="edit" class="${mode === 'edit' ? 'active' : ''}">✏️ 編輯</button>
              <button type="button" data-fnmode="preview" class="${mode === 'preview' ? 'active' : ''}">👁️ Markdown 預覽</button>
            </div>
          </div>

          ${mode === 'edit' ? `
            <div class="md-toolbar" id="fn-md-bar">
              <button type="button" class="btn btn-sm" data-md="h2" title="小標題">## 標題</button>
              <button type="button" class="btn btn-sm" data-md="bold" title="粗體"><strong>B</strong></button>
              <button type="button" class="btn btn-sm" data-md="italic" title="斜體"><em>I</em></button>
              <button type="button" class="btn btn-sm" data-md="ul" title="項目清單">• 清單</button>
              <button type="button" class="btn btn-sm" data-md="chk" title="野外核對清單">☑ 核對</button>
              <button type="button" class="btn btn-sm" data-md="quote" title="重點引用">❝ 重點</button>
              <button type="button" class="btn btn-sm btn-soft" data-md="pick-plant">🌿 插入植物連結</button>
              <button type="button" class="btn btn-sm btn-soft" data-md="pick-tag">🏷️ 插入 #標籤</button>
            </div>

            ${pickerOpen === 'plant' ? `
              <div class="card" style="padding:10px 12px; margin-bottom:8px; background:var(--bg-alt);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                  <strong style="font-size:0.82rem; color:var(--primary);">🌿 搜尋並插入香港植物（科／屬／種）連結</strong>
                  <button type="button" class="btn btn-sm" id="fn-close-picker" style="min-height:24px; padding:1px 7px;">關閉</button>
                </div>
                <input id="fn-plant-q" type="text" placeholder="輸入中文名或學名… 如：榕樹、桑科、Ficus" autocomplete="off" />
                <div id="fn-plant-hits" class="pill-bar" style="margin-top:6px; gap:5px;"></div>
              </div>` : ''}

            ${pickerOpen === 'tag' ? `
              <div class="card" style="padding:10px 12px; margin-bottom:8px; background:var(--bg-alt);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                  <strong style="font-size:0.82rem; color:var(--primary);">🏷️ 點擊插入 #標籤（點擊可直達植物篩選頁）</strong>
                  <button type="button" class="btn btn-sm" id="fn-close-picker" style="min-height:24px; padding:1px 7px;">關閉</button>
                </div>
                <div class="pill-bar" style="gap:5px;">
                  ${allTagStats.length
                    ? allTagStats.map((st) => `<button type="button" class="user-tag-chip" data-ins-tag="${esc(st.tag)}">#${esc(st.tag)} (${st.count})</button>`).join('')
                    : `<span style="font-size:0.8rem; color:var(--ink-3);">尚未建立植物標籤，直接輸入 <code>#標籤名</code> 亦會自動轉成可點擊標籤！</span>`}
                </div>
              </div>` : ''}

            <textarea id="fn-content" rows="10" style="font-family:var(--font-sans); line-height:1.65;"
              placeholder="支援 Markdown 排版：&#10;## 野外三步判斷&#10;1. 折葉柄睇**有無白色乳汁**&#10;2. 睇葉基有無腺體或環狀托葉痕&#10;- [ ] 記得影葉背與托葉特寫&#10;> 貼士：可按上方「🌿 插入植物連結」直接連去植物詳情頁，或輸入 #白乳汁 連結個人標籤">${esc(draft.content)}</textarea>
          ` : `
            <div class="card" style="min-height:210px; background:var(--bg); padding:14px 16px;">
              ${draft.content.trim()
                ? renderMarkdown(draft.content)
                : `<p style="color:var(--ink-3); font-size:0.86rem; margin:0;">（尚無筆記內容可預覽）</p>`}
            </div>
          `}
        </div>

        <div class="field">
          <label>📷 附加參考圖／野外對照相片（選填，最多 6 張）</label>
          <input id="fn-photo-input" type="file" accept="image/*" multiple />
          ${draft.photos.length ? `
            <div class="sighting-photos-grid">
              ${draft.photos.map((src, i) => `
                <div class="sighting-photo-item">
                  <img src="${src}" data-fn-lb="${i}" alt="筆記參考圖 ${i + 1}" />
                  <button type="button" class="sighting-photo-rm" data-fn-rmphoto="${i}" title="移除">×</button>
                </div>`).join('')}
            </div>` : ''}
        </div>

        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
          ${isEdit ? `<button type="button" id="fn-delete" class="btn btn-danger" style="margin-right:auto;">刪除此筆記</button>` : ''}
          <button type="button" class="btn" data-close-dialog>取消</button>
          <button type="submit" class="btn btn-primary">儲存筆記</button>
        </div>
      </form>
    `;

    body.querySelector('#fn-title').addEventListener('input', (e) => (draft.title = e.target.value));
    body.querySelector('#fn-pin').addEventListener('change', (e) => (draft.pinned = e.target.checked));
    body.querySelector('#fn-cat').addEventListener('change', (e) => {
      if (e.target.value === '__custom__') {
        const custom = prompt('請輸入自訂筆記分類名稱（例如：蘭科專題、山徑觀察）：');
        if (custom && custom.trim()) {
          draft.category = custom.trim().slice(0, 20);
        }
        renderModal();
      } else {
        draft.category = e.target.value;
      }
    });

    const tagsInp = body.querySelector('#fn-tags');
    tagsInp.addEventListener('input', (e) => {
      draft.tags = e.target.value.split(/[,，、;；]+/).map((x) => x.replace(/^#+/, '').trim()).filter(Boolean);
    });
    body.querySelectorAll('[data-fn-addtag]').forEach((b) => {
      b.addEventListener('click', () => {
        const t = b.dataset.fnAddtag;
        if (!draft.tags.includes(t)) {
          draft.tags.push(t);
          tagsInp.value = draft.tags.join(', ');
        }
      });
    });

    const ta = body.querySelector('#fn-content');
    if (ta) {
      ta.addEventListener('input', (e) => (draft.content = e.target.value));
    }

    body.querySelector('#fn-mode-seg').addEventListener('click', (e) => {
      const b = e.target.closest('[data-fnmode]');
      if (!b) return;
      mode = b.dataset.fnmode;
      pickerOpen = '';
      renderModal();
    });

    body.querySelector('#fn-md-bar')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-md]');
      if (!b || !ta) return;
      const act = b.dataset.md;
      if (act === 'h2') insertAtCursor(ta, '\n## ', '\n', '小標題');
      else if (act === 'bold') insertAtCursor(ta, '**', '**', '重點詞');
      else if (act === 'italic') insertAtCursor(ta, '*', '*', '學名或補充');
      else if (act === 'ul') insertAtCursor(ta, '\n- ', '', '觀察要點');
      else if (act === 'chk') insertAtCursor(ta, '\n- [ ] ', '', '野外檢查項目');
      else if (act === 'quote') insertAtCursor(ta, '\n> ', '', '野外記憶貼士');
      else if (act === 'pick-plant') {
        pickerOpen = pickerOpen === 'plant' ? '' : 'plant';
        renderModal();
        body.querySelector('#fn-plant-q')?.focus();
      } else if (act === 'pick-tag') {
        pickerOpen = pickerOpen === 'tag' ? '' : 'tag';
        renderModal();
      }
    });

    body.querySelector('#fn-close-picker')?.addEventListener('click', () => {
      pickerOpen = '';
      renderModal();
    });

    const plantQ = body.querySelector('#fn-plant-q');
    const plantHits = body.querySelector('#fn-plant-hits');
    if (plantQ && plantHits) {
      plantQ.addEventListener('input', () => {
        const q = normalizeSearch(plantQ.value);
        if (!q) {
          plantHits.innerHTML = '';
          return;
        }
        const famH = state.families.filter((f) => f.hk && f._q.includes(q)).slice(0, 3).map((x) => ({ rank: 'family', x }));
        const genH = state.genera.filter((g) => g.hk && g._q.includes(q)).slice(0, 3).map((x) => ({ rank: 'genus', x }));
        const spH = state.species.filter((s) => s.hk && s._q.includes(q)).slice(0, 6).map((x) => ({ rank: 'species', x }));
        const all = [...famH, ...genH, ...spH];
        plantHits.innerHTML = all.map(({ rank, x }) => {
          const rLbl = rank === 'family' ? '科' : rank === 'genus' ? '屬' : '種';
          const name = taxonDisplayZh(x) || x.sShort || x.sci;
          return `
            <button type="button" class="example-chip" data-ins-taxon="${rank}|${x.id}">
              <span style="opacity:0.7;">[${rLbl}]</span> ${esc(name)} <span class="sci-name">${esc(x.sShort || x.sci)}</span>
            </button>`;
        }).join('');
        plantHits.querySelectorAll('[data-ins-taxon]').forEach((btn) => {
          btn.addEventListener('click', () => {
            const [r, tid] = btn.dataset.insTaxon.split('|');
            const obj = r === 'family' ? state.famById.get(tid) : (r === 'genus' ? state.genById.get(tid) : state.spById.get(tid));
            if (!obj) return;
            const zh = taxonDisplayZh(obj);
            const sci = obj.sShort || obj.sci || '';
            const mdLink = `[${zh ? `${zh} (${sci})` : sci}](${taxonUrl(r, tid)})`;
            draft.content = (draft.content ? `${draft.content} ` : '') + mdLink;
            pickerOpen = '';
            renderModal();
            showToast(`🌿 已插入連結：${zh || sci}`, 1400);
          });
        });
      });
    }

    body.querySelectorAll('[data-ins-tag]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const tg = btn.dataset.insTag;
        draft.content = (draft.content ? `${draft.content} ` : '') + `#${tg}`;
        if (!draft.tags.includes(tg)) draft.tags.push(tg);
        pickerOpen = '';
        renderModal();
        showToast(`🏷️ 已插入 #${tg}`, 1300);
      });
    });

    body.querySelector('#fn-photo-input')?.addEventListener('change', async (e) => {
      const files = Array.from(e.target.files || []);
      if (!files.length) return;
      for (const file of files.slice(0, Math.max(0, 6 - draft.photos.length))) {
        try {
          const dataUrl = await compressImageFile(file, 1280, 0.82);
          draft.photos.push(dataUrl);
        } catch (err) {
          showToast(err.message || '圖片處理失敗');
        }
      }
      renderModal();
    });

    body.querySelectorAll('[data-fn-rmphoto]').forEach((b) => {
      b.addEventListener('click', () => {
        draft.photos.splice(Number(b.dataset.fnRmphoto), 1);
        renderModal();
      });
    });
    body.querySelectorAll('[data-fn-lb]').forEach((img) => {
      img.addEventListener('click', () => openLightbox(draft.photos[Number(img.dataset.fnLb)], draft.title || '野外筆記相片'));
    });

    body.querySelector('#fn-delete')?.addEventListener('click', async () => {
      if (!confirm('確定刪除此篇野外學習筆記？')) return;
      await deleteFieldNote(draft.id);
      dlg.close();
      showToast('已刪除野外學習筆記');
      if (onSaved) onSaved();
    });

    body.querySelector('#fnote-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      // Check if user entered their personal unlock phrase (works in title or content, Traditional or Simplified)
      if (!isVaultUnlocked()) {
        const unlockedNow = await tryUnlockWithNoteText(draft.title, draft.content);
        if (unlockedNow) {
          await loadAndApplyKfbgVault();
          dlg.close();
          window.dispatchEvent(new CustomEvent('flora:vault-changed'));
          showToast('🔓 已解鎖進階功能（KFBG 蕨類、香港樹木／樹皮／有毒圖鑑／中草藥 1–8 冊、經典香港植物誌 1861–1978、中國三書、Mabberley、聖經植物、植物課堂、HK Naturalist）！', 3800);
          return;
        }
      }
      const titleClean = draft.title.trim();
      if (!titleClean) {
        showToast('請填寫筆記標題');
        return;
      }
      await saveFieldNote({
        ...draft,
        title: titleClean,
        tags: [...new Set(draft.tags)],
      });
      dlg.close();
      showToast('✅ 已儲存野外學習筆記！');
      if (onSaved) onSaved();
    });
  };

  renderModal();
  dlg.showModal();
  setTimeout(() => body.querySelector('#fn-title')?.focus(), 50);
}

// ---------------- Search Matching Helpers (Item #7) ----------------
function getSearchTerms() {
  const qNorm = normalizeSearch(ui.searchQuery);
  return qNorm ? qNorm.split(/\s+/).filter(Boolean) : [];
}

function matchesFieldNote(n, terms) {
  if (!terms.length) return true;
  const hay = normalizeSearch(
    `${n.title || ''} ${n.category || ''} ${(n.tags || []).join(' ')} ${n.content || ''}`
  );
  return terms.every((t) => hay.includes(t));
}

function matchesSighting(sg, terms) {
  if (!terms.length) return true;
  const sp = sg.taxonId ? state.spById.get(sg.taxonId) : null;
  const fam = sp ? state.famById.get(sp.fid) : null;
  const shotLabels = (sg.shots || []).map((k) => PHOTO_SHOTS.find((x) => x.key === k)?.zh || k).join(' ');
  const hay = normalizeSearch(
    `${sg.zh || ''} ${sg.sci || ''} ${sg.place || ''} ${sg.date || ''} ${sg.note || ''} ${shotLabels} ${fam ? `${taxonDisplayZh(fam)} ${fam.sci}` : ''} ${sp ? `${sp.apg || ''} ${sp.apgZh || ''}` : ''}`
  );
  return terms.every((t) => hay.includes(t));
}

function matchesPhotoRecord(r, terms) {
  if (!terms.length) return true;
  const fam = state.famById.get(r.fid);
  const gen = state.genById.get(r.gid);
  const shotLabels = (r.rec.shots || []).map((k) => PHOTO_SHOTS.find((x) => x.key === k)?.zh || k).join(' ');
  const placeNotes = (r.rec.linkedSightings || []).map((sg) => `${sg.place || ''} ${sg.date || ''} ${sg.note || ''}`).join(' ');
  const hay = normalizeSearch(
    `${r.item._q || ''} ${taxonDisplayZh(r.item)} ${r.item.sci || ''} ${fam ? `${taxonDisplayZh(fam)} ${fam.sci}` : ''} ${gen ? `${taxonDisplayZh(gen)} ${gen.sci}` : ''} ${shotLabels} ${(r.rec.traits || []).join(' ')} ${placeNotes}`
  );
  return terms.every((t) => hay.includes(t));
}

function matchesTaxonItem(item, extraText, terms) {
  if (!terms.length) return true;
  if (!item) return false;
  const fam = item.fid ? state.famById.get(item.fid) : null;
  const hay = normalizeSearch(`${item._q || ''} ${taxonDisplayZh(item)} ${item.sci || ''} ${fam ? `${taxonDisplayZh(fam)} ${fam.sci}` : ''} ${extraText || ''}`);
  return terms.every((t) => hay.includes(t));
}

function matchesTrip(t, terms) {
  if (!terms.length) return true;
  const plantText = (t.items || [])
    .map((it) => `${it.zh || ''} ${it.sci || ''} ${it.note || ''} ${it.observer || ''}`)
    .join(' ');
  const tagText = (t.tags || []).map((tg) => `${tg} #${tg}`).join(' ');
  const hay = normalizeSearch(
    `${t.date || ''} ${t.title || ''} ${t.location || ''} ${t.companions || ''} ${t.weather || ''} ${t.notes || ''} ${tagText} ${plantText}`
  );
  return terms.every((tok) => hay.includes(tok));
}

// ---------------- Main Notebook View ----------------
export function renderNotebookView(root, params) {
  if (params?.get('tab')) ui.tab = params.get('tab');
  if (params?.get('trip')) {
    ui.tab = 'trips';
    ui.activeTripId = params.get('trip');
  } else if (params?.get('tab') === 'trips' && !params?.has('trip')) {
    ui.activeTripId = '';
  }
  if (params?.get('focus')) ui.focusSightingId = params.get('focus');
  if (activeMap) {
    activeMap.destroy();
    activeMap = null;
  }

  const terms = getSearchTerms();
  const mappedCount = state.sightings.filter((s) => s.lat != null && s.lng != null && matchesSighting(s, terms)).length;
  const tripsCount = (state.trips || []).filter((t) => matchesTrip(t, terms)).length;
  const sightingsCount = state.sightings.filter((s) => matchesSighting(s, terms)).length;
  const fieldNotesCount = state.fieldNotes.filter((n) => matchesFieldNote(n, terms)).length;
  const photoEntries = getAllPhotographedTaxonKeys();
  const bmCount = Object.keys(state.bookmarks).length;
  const seenCount = Object.keys(state.seen).length;
  const knownCount = Object.keys(state.known).length;
  const tagCount = getAllTagStats().length;

  root.innerHTML = `
    <div class="page-hero">
      <div>
        <h1>我的野外紀錄、行程清單與學習筆記</h1>
        <p>每次出野外睇植物行程打卡與匯入整合、位置相片筆記、通用 Markdown 筆記、標籤管理與進度統計一站式整理！</p>
      </div>
      <div class="pill-bar" style="gap:8px;">
        <button type="button" id="nb-add-trip-btn" class="btn btn-primary">🥾 ＋ 新增野外行程</button>
        <button type="button" id="nb-add-fnote-btn" class="btn btn-soft">📝 ＋ 學習筆記</button>
        <button type="button" id="nb-add-btn" class="btn btn-soft">📍 ＋ 位置相片</button>
      </div>
    </div>

    <!-- Phase 3 Item #7: Unified Global Field Notebook Search Bar -->
    <div class="card" style="padding:10px 14px; margin-bottom:12px;">
      <div class="search-box">
        <input id="nb-global-search" class="search-input" type="search" style="min-height:40px; padding:7px 38px 7px 14px; font-size:0.92rem;"
          value="${esc(ui.searchQuery)}"
          placeholder="🔍 搜尋野外行程、植物名、科屬名、山徑地點、隊友、野外學習筆記、標籤或日期…" />
        ${ui.searchQuery ? `<button type="button" id="nb-search-clear" class="search-clear" title="清除搜尋">×</button>` : ''}
      </div>
      ${terms.length ? `
        <div style="font-size:0.8rem; color:var(--primary); margin-top:6px; font-weight:600;">
          🔎 正在篩選關鍵字「${esc(ui.searchQuery)}」：野外行程 ${tripsCount} 次 · 地圖 ${mappedCount} 點 · 位置筆記 ${sightingsCount} 筆 · 學習筆記 ${fieldNotesCount} 篇
        </div>` : ''}
    </div>

    <div class="organ-tabs" id="nb-tabs">
      <button type="button" class="organ-tab special ${ui.tab === 'trips' ? 'active' : ''}" data-nbtab="trips">🥾 野外行程 (${tripsCount})</button>
      <button type="button" class="organ-tab ${ui.tab === 'map' ? 'active' : ''}" data-nbtab="map">🗺️ 香港植物地圖 (${mappedCount})</button>
      <button type="button" class="organ-tab ${ui.tab === 'photos' ? 'active' : ''}" data-nbtab="photos">📷 攝影紀錄 (${photoEntries.length})</button>
      <button type="button" class="organ-tab ${ui.tab === 'sightings' ? 'active' : ''}" data-nbtab="sightings">📍 位置相片筆記 (${sightingsCount})</button>
      <button type="button" class="organ-tab ${ui.tab === 'notes' ? 'active' : ''}" data-nbtab="notes">📝 野外學習筆記 (${fieldNotesCount})</button>
      <button type="button" class="organ-tab ${ui.tab === 'progress' ? 'active' : ''}" data-nbtab="progress">📊 進度統計</button>
      <button type="button" class="organ-tab ${ui.tab === 'saved' ? 'active' : ''}" data-nbtab="saved">🏷️ 標籤 (${tagCount}) ／ ★ 收藏 (${bmCount}) ／ 已見 (${seenCount}) ／ 🎓 認得 (${knownCount})</button>
      <button type="button" class="organ-tab ${ui.tab === 'offline' ? 'active' : ''}" data-nbtab="offline">📦 備份與離線包</button>
    </div>

    <div id="nb-body"></div>
  `;

  root.querySelector('#nb-add-trip-btn')?.addEventListener('click', () => {
    openTripEditorModal({}, (saved) => {
      ui.tab = 'trips';
      if (saved?.id) ui.activeTripId = saved.id;
      renderNotebookView(root);
    });
  });
  root.querySelector('#nb-add-btn').addEventListener('click', () => {
    openSightingModal({}, () => renderNotebookView(root));
  });
  root.querySelector('#nb-add-fnote-btn').addEventListener('click', () => {
    openFieldNoteModal({}, () => {
      ui.tab = 'notes';
      renderNotebookView(root);
    });
  });

  const searchInput = root.querySelector('#nb-global-search');
  let searchTimer = null;
  searchInput.addEventListener('input', (e) => {
    ui.searchQuery = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      const pos = searchInput.selectionStart;
      renderNotebookView(root);
      const nextInp = root.querySelector('#nb-global-search');
      if (nextInp) {
        nextInp.focus();
        try { nextInp.setSelectionRange(pos, pos); } catch (_) {}
      }
    }, 180);
  });

  root.querySelector('#nb-search-clear')?.addEventListener('click', () => {
    ui.searchQuery = '';
    renderNotebookView(root);
    root.querySelector('#nb-global-search')?.focus();
  });

  root.querySelector('#nb-tabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-nbtab]');
    if (!b) return;
    ui.tab = b.dataset.nbtab;
    ui.focusSightingId = '';
    if (ui.tab !== 'trips') ui.activeTripId = '';
    renderNotebookView(root);
  });

  const body = root.querySelector('#nb-body');
  if (ui.tab === 'trips') renderTripsTab(body, root);
  else if (ui.tab === 'map') renderMapTab(body, root);
  else if (ui.tab === 'photos') renderPhotoLogTab(body, root);
  else if (ui.tab === 'sightings') renderSightingsTab(body, root);
  else if (ui.tab === 'notes') renderFieldNotesTab(body, root);
  else if (ui.tab === 'progress') renderProgressTab(body, root);
  else if (ui.tab === 'saved') renderSavedTab(body, root);
  else renderOfflineBackupTab(body, root);
}

function downloadBlobFile(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------- v3.22.0: 🥾 Field Botany Trips Tab (List + Detail Checklist + Multi-Format Export & Merge) ----------------
function renderTripsTab(body, root) {
  const allTrips = state.trips || [];
  const activeTrip = ui.activeTripId ? allTrips.find((t) => t.id === ui.activeTripId) : null;
  if (activeTrip) {
    renderTripDetailView(body, root, activeTrip);
    return;
  }
  ui.activeTripId = '';
  const terms = getSearchTerms();
  const tripTagStats = getAllTripTagStats();
  const validTagSet = new Set(tripTagStats.map((s) => s.tag));
  ui.tripTags = (ui.tripTags || []).filter((tg) => validTagSet.has(tg));
  const selectedTagSet = new Set(ui.tripTags);
  const filtered = allTrips.filter((t) => {
    if (!matchesTrip(t, terms)) return false;
    if (ui.tripTags.length) {
      const tTags = new Set(t.tags || []);
      if (!ui.tripTags.every((tg) => tTags.has(tg))) return false;
    }
    return true;
  });
  const totalObs = allTrips.reduce((acc, t) => acc + (t.items?.length || 0), 0);
  const uniqSp = new Set();
  for (const t of allTrips) {
    for (const it of t.items || []) uniqSp.add(getTripItemKey(it));
  }

  body.innerHTML = `
    <div class="card" style="margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">
        <div>
          <h3 style="margin:0; color:var(--primary); font-size:1.05rem;">🥾 野外睇植物行程記錄（共 ${allTrips.length} 次行程 · ${totalObs} 筆觀察 · ${uniqSp.size} 種不同植物）</h3>
          <p style="margin:4px 0 0; font-size:0.81rem; color:var(--ink-3);">
            每次出野外建一個行程，隨時喺任何植物種詳情頁按「🥾 加入行程」快速打卡；亦支援加標籤分類篩選、導出 JSON／Markdown／CSV，或一次匯入多份隊友行程 JSON 無損整合！
          </p>
        </div>
        <div class="pill-bar" style="gap:6px;">
          <button type="button" id="trp-btn-new" class="btn btn-primary btn-sm">＋ 新增行程</button>
          <button type="button" id="trp-btn-import" class="btn btn-soft btn-sm">📥 匯入整合 (JSON)</button>
          ${allTrips.length ? `<button type="button" id="trp-btn-exp-all-json" class="btn btn-sm">📤 導出全部 JSON</button>` : ''}
          ${allTrips.length ? `<button type="button" id="trp-btn-exp-all-csv" class="btn btn-sm">📊 導出全部 CSV</button>` : ''}
        </div>
      </div>
    </div>

    ${tripTagStats.length ? `
      <div class="card trip-tag-filter-bar" style="margin-bottom:12px; padding:9px 12px;">
        <div class="pill-bar" style="gap:6px;">
          <span style="font-size:0.79rem; font-weight:700; color:var(--primary);">🏷️ 標籤篩選：</span>
          <button type="button" class="pill ${ui.tripTags.length === 0 ? 'active' : ''}" id="trp-tag-clear">全部 (${allTrips.length})</button>
          ${tripTagStats.map((st) => `
            <button type="button" class="pill ${selectedTagSet.has(st.tag) ? 'active' : ''}" data-trp-tag-filter="${esc(st.tag)}">
              #${esc(st.tag)} (${st.count})
            </button>`).join('')}
        </div>
      </div>` : ''}

    ${!allTrips.length ? `
      <div class="empty-state">
        尚未建立任何野外行程記錄。<br/>
        按上方「<strong>＋ 新增行程</strong>」（或於任何植物種詳情頁按「<strong>🥾 加入行程</strong>」即場開新行程），行山離線都可以逐種標記睇過嘅植物與花果物候！<br/><br/>
        <button type="button" id="trp-empty-import" class="btn btn-soft btn-sm">📥 或直接匯入隊友／舊裝置行程 JSON</button>
      </div>
    ` : !filtered.length ? `
      <div class="empty-state">
        目前搜尋關鍵字或所選標籤暫無符合嘅野外行程。
        ${ui.tripTags.length ? `<div style="margin-top:8px;"><button type="button" id="trp-empty-clear-tags" class="btn btn-sm btn-soft">清除標籤篩選</button></div>` : ''}
      </div>
    ` : `
      <div style="display:grid; gap:12px;">
        ${filtered.map((t) => {
          const items = t.items || [];
          const famSet = new Set();
          for (const it of items) {
            const sp = it.spId ? state.spById.get(it.spId) : null;
            if (sp?.apg || sp?.fid) famSet.add(sp.apg || sp.fid);
          }
          const previewPlants = items.slice(0, 6).map((it) => it.zh || it.sci).filter(Boolean);
          return `
            <article class="card trip-card ${t.isActive ? 'is-active' : ''}">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">
                <div style="flex:1; min-width:min(220px, 100%); cursor:pointer;" data-open-trip="${esc(t.id)}">
                  <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap;">
                    ${t.isActive ? `<span class="badge badge-native">⭐ 進行中行程</span>` : ''}
                    <span class="badge badge-hk">📅 ${esc(t.date)}</span>
                    <strong style="font-size:1.05rem; color:var(--primary);">${esc(t.title)}</strong>
                  </div>
                  <div style="font-size:0.81rem; color:var(--ink-2); margin-top:5px; display:flex; flex-wrap:wrap; gap:6px 12px;">
                    ${t.location ? `<span>📍 ${esc(t.location)}</span>` : ''}
                    ${t.companions ? `<span>👥 ${esc(t.companions)}</span>` : ''}
                    ${t.weather ? `<span>🌤️ ${esc(t.weather)}</span>` : ''}
                  </div>
                  ${(t.tags || []).length ? `
                    <div class="pill-bar" style="gap:5px; margin-top:6px;">
                      ${t.tags.map((tg) => `
                        <button type="button" class="trip-tag-chip ${selectedTagSet.has(tg) ? 'active' : ''}" data-card-trip-tag="${esc(tg)}" title="點擊篩選「#${esc(tg)}」行程">#${esc(tg)}</button>`).join('')}
                    </div>` : ''}
                  ${t.notes ? `<div style="font-size:0.8rem; color:var(--ink-3); margin-top:5px; line-height:1.45;">${esc(t.notes.length > 140 ? t.notes.slice(0, 140) + '…' : t.notes)}</div>` : ''}
                  <div class="pill-bar" style="gap:5px; margin-top:8px;">
                    <span class="badge badge-both">🌿 ${items.length} 種植物</span>
                    ${famSet.size ? `<span class="badge badge-sz">📚 ${famSet.size} 科</span>` : ''}
                    ${previewPlants.map((nm) => `<span class="badge badge-phylo" style="font-size:0.72rem;">${esc(nm)}</span>`).join('')}
                    ${items.length > previewPlants.length ? `<span style="font-size:0.74rem; color:var(--ink-3);">…等 ${items.length} 種</span>` : ''}
                  </div>
                </div>
                <div class="pill-bar trip-card-actions">
                  <button type="button" class="btn btn-primary btn-sm" data-open-trip="${esc(t.id)}">進入植物清單 →</button>
                  <button type="button" class="btn btn-sm ${t.isActive ? 'btn-soft' : ''}" data-pin-trip="${esc(t.id)}" title="設為當前進行中行程，喺物種詳情頁一鍵加入">${t.isActive ? '⭐ 進行中' : '☆ 設為進行中'}</button>
                  <button type="button" class="btn btn-sm" data-exp-trip-json="${esc(t.id)}" title="導出此行程 JSON 俾隊友整合">📤 JSON</button>
                  <button type="button" class="btn btn-sm" data-exp-trip-md="${esc(t.id)}" title="導出 Markdown 行程報告">📄 MD</button>
                  <button type="button" class="btn btn-sm" data-exp-trip-csv="${esc(t.id)}" title="導出 Excel/CSV 清單">📊 CSV</button>
                  <button type="button" class="btn btn-sm" data-edit-trip="${esc(t.id)}">✏️</button>
                </div>
              </div>
            </article>`;
        }).join('')}
      </div>
    `}
  `;

  const clearTags = () => {
    ui.tripTags = [];
    renderNotebookView(root);
  };
  body.querySelector('#trp-tag-clear')?.addEventListener('click', clearTags);
  body.querySelector('#trp-empty-clear-tags')?.addEventListener('click', clearTags);
  body.querySelectorAll('[data-trp-tag-filter]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const tg = btn.dataset.trpTagFilter;
      if (ui.tripTags.includes(tg)) ui.tripTags = ui.tripTags.filter((x) => x !== tg);
      else ui.tripTags = [...ui.tripTags, tg];
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-card-trip-tag]').forEach((btn) => {
    btn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      const tg = btn.dataset.cardTripTag;
      if (ui.tripTags.includes(tg)) ui.tripTags = ui.tripTags.filter((x) => x !== tg);
      else ui.tripTags = [...ui.tripTags, tg];
      renderNotebookView(root);
    });
  });

  body.querySelector('#trp-btn-new')?.addEventListener('click', () => {
    openTripEditorModal({}, (saved) => {
      if (saved?.id) ui.activeTripId = saved.id;
      renderNotebookView(root);
    });
  });
  const doImport = () => openTripImportModal(() => renderNotebookView(root));
  body.querySelector('#trp-btn-import')?.addEventListener('click', doImport);
  body.querySelector('#trp-empty-import')?.addEventListener('click', doImport);

  body.querySelector('#trp-btn-exp-all-json')?.addEventListener('click', () => {
    const d = new Date().toISOString().slice(0, 10);
    downloadBlobFile(exportTripsJson(), `hk-flora-trips-all-${d}.json`, 'application/json');
    showToast(`📤 已導出全部 ${allTrips.length} 次行程 JSON！`);
  });
  body.querySelector('#trp-btn-exp-all-csv')?.addEventListener('click', () => {
    const d = new Date().toISOString().slice(0, 10);
    downloadBlobFile(exportTripsCsv(allTrips), `hk-flora-trips-all-${d}.csv`, 'text/csv;charset=utf-8');
    showToast(`📊 已導出全部行程 Excel/CSV 清單！`);
  });

  body.querySelectorAll('[data-open-trip]').forEach((el) => {
    el.addEventListener('click', () => {
      ui.activeTripId = el.dataset.openTrip;
      ui.editingTripItemKey = '';
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-pin-trip]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const saved = await setActiveTrip(btn.dataset.pinTrip);
      showToast(saved?.isActive ? `⭐ 已設「${saved.title}」為當前進行中行程` : '已取消進行中行程標記', 1800);
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-edit-trip]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const t = allTrips.find((x) => x.id === btn.dataset.editTrip);
      if (t) openTripEditorModal(t, () => renderNotebookView(root));
    });
  });
  body.querySelectorAll('[data-exp-trip-json]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const t = allTrips.find((x) => x.id === btn.dataset.expTripJson);
      if (!t) return;
      const safe = (t.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
      downloadBlobFile(exportTripsJson([t.id]), `hk-flora-trip-${t.date}-${safe}.json`, 'application/json');
      showToast(`📤 已導出「${t.title}」JSON（可發俾隊友匯入整合）`);
    });
  });
  body.querySelectorAll('[data-exp-trip-md]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const t = allTrips.find((x) => x.id === btn.dataset.expTripMd);
      if (!t) return;
      const safe = (t.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
      downloadBlobFile(exportTripMarkdown(t), `hk-flora-trip-${t.date}-${safe}.md`, 'text/markdown;charset=utf-8');
      showToast(`📄 已導出「${t.title}」Markdown 行程報告！`);
    });
  });
  body.querySelectorAll('[data-exp-trip-csv]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const t = allTrips.find((x) => x.id === btn.dataset.expTripCsv);
      if (!t) return;
      const safe = (t.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
      downloadBlobFile(exportTripsCsv(t), `hk-flora-trip-${t.date}-${safe}.csv`, 'text/csv;charset=utf-8');
      showToast(`📊 已導出「${t.title}」Excel/CSV 植物清單！`);
    });
  });
}

function renderTripDetailView(body, root, trip) {
  const items = trip.items || [];
  const sameDaySightings = (state.sightings || []).filter((sg) => sg.date === trip.date);
  const terms = getSearchTerms();
  const filteredItems = items.filter((it) => {
    if (!terms.length) return true;
    const sp = it.spId ? state.spById.get(it.spId) : null;
    const fam = sp?.fid ? state.famById.get(sp.fid) : null;
    const hay = normalizeSearch(`${it.zh || ''} ${it.sci || ''} ${it.note || ''} ${it.observer || ''} ${sp?.apg || ''} ${sp?.apgZh || ''} ${fam ? `${taxonDisplayZh(fam)} ${fam.sci}` : ''}`);
    return terms.every((tok) => hay.includes(tok));
  });

  // Sort items either by added order (recent) or phylogenetic Family order (GBIF x APG IV / PPG I)
  const enriched = filteredItems.map((it) => {
    const sp = it.spId ? state.spById.get(it.spId) : null;
    const fam = sp?.fid ? state.famById.get(sp.fid) : null;
    return {
      it,
      key: getTripItemKey(it),
      sp,
      fam,
      p: typeof sp?.p === 'number' ? sp.p : 89000,
      ordZh: sp?.ordZh || '',
      famZh: sp?.apgZh || (fam ? taxonDisplayZh(fam) : '') || '其他／自訂',
      famSci: sp?.apg || fam?.sci || '',
    };
  });
  if (ui.tripSort === 'phylo') {
    enriched.sort((a, b) => (a.p - b.p) || a.famSci.localeCompare(b.famSci, 'en') || (a.it.sci || '').localeCompare(b.it.sci || '', 'en'));
  } else {
    enriched.sort((a, b) => (b.it.addedAt || 0) - (a.it.addedAt || 0));
  }

  let draftPheno = [];
  let selectedSp = null;

  const renderPlantRow = (row) => {
    const { it, key, sp, fam } = row;
    const isEditing = ui.editingTripItemKey === key;
    const phenoBadges = (it.phenology || []).map((pk) => {
      const po = TRIP_PHENOLOGY.find((x) => x.key === pk);
      return po ? `<span class="badge badge-both">${po.icon} ${esc(po.zh)}</span>` : '';
    }).join('');

    if (isEditing) {
      const pSet = new Set(it.phenology || []);
      return `
        <div class="trip-plant-row is-editing" data-edit-row="${esc(key)}">
          <div style="flex:1; display:grid; gap:7px;">
            <div style="font-weight:800; color:var(--primary);">${esc(it.zh || it.sci)} <span class="sci-name" style="font-weight:500;">${esc(it.sci)}</span></div>
            <div class="pill-bar" style="gap:5px;">
              ${TRIP_PHENOLOGY.map((p) => `
                <button type="button" class="pill trip-pheno-pill ${pSet.has(p.key) ? 'active' : ''}" data-er-pheno="${p.key}">${p.icon} ${esc(p.zh)}</button>`).join('')}
            </div>
            <div class="trip-two-col">
              <input type="text" class="er-note trip-inline-input" value="${esc(it.note || '')}" placeholder="觀察備註…" />
              <input type="text" class="er-obs trip-inline-input" value="${esc(it.observer || '')}" placeholder="記錄人…" />
            </div>
            <div style="display:flex; gap:6px; justify-content:flex-end;">
              <button type="button" class="btn btn-sm" data-er-cancel>取消</button>
              <button type="button" class="btn btn-primary btn-sm" data-er-save="${esc(key)}">💾 儲存修改</button>
            </div>
          </div>
        </div>`;
    }

    return `
      <div class="trip-plant-row">
        <div style="flex:1; min-width:0;">
          <div style="display:flex; align-items:baseline; gap:6px; flex-wrap:wrap;">
            ${sp
              ? `<a href="${taxonUrl('species', sp.id)}" style="font-weight:800; font-size:0.94rem; color:var(--primary);">${esc(it.zh || taxonDisplayZh(sp) || it.sci)}</a>`
              : `<strong style="font-size:0.94rem; color:var(--ink);">${esc(it.zh || it.sci)}</strong>`}
            ${it.sci ? `<span class="sci-name" style="font-size:0.82rem; color:var(--ink-2);">${esc(it.sci)}</span>` : ''}
            ${fam ? `<span class="badge badge-sz" style="font-size:0.71rem;">${esc(taxonDisplayZh(fam) || fam.sci)}</span>` : ''}
            ${phenoBadges}
            ${it.observer ? `<span class="badge badge-phylo" style="font-size:0.7rem;">👤 ${esc(it.observer)}</span>` : ''}
          </div>
          ${it.note ? `<div style="font-size:0.8rem; color:var(--ink-2); margin-top:3px; line-height:1.45;">📝 ${esc(it.note)}</div>` : ''}
        </div>
        <div style="display:inline-flex; gap:5px; flex-shrink:0;">
          <button type="button" class="btn btn-sm" data-edit-item="${esc(key)}" title="編輯物候與備註" style="min-height:26px; padding:2px 7px; font-size:0.74rem;">✏️</button>
          <button type="button" class="btn btn-sm" data-rm-item="${esc(key)}" title="從行程移除" style="min-height:26px; padding:2px 7px; font-size:0.74rem; color:var(--danger);">×</button>
        </div>
      </div>`;
  };

  let listHtml = '';
  if (!enriched.length) {
    listHtml = `<div class="empty-state" style="padding:20px;">此行程尚未標記任何植物；用上方搜尋欄即時加入，或喺任何植物詳情頁按「🥾 加入行程」！</div>`;
  } else if (ui.tripSort === 'phylo') {
    let lastFam = '';
    const chunks = [];
    for (const row of enriched) {
      const fh = row.famSci ? `${row.ordZh ? `${row.ordZh} · ` : ''}${row.famZh} (${row.famSci})` : row.famZh;
      if (fh !== lastFam) {
        lastFam = fh;
        chunks.push(`<div class="phylo-group-head" style="margin-top:8px;"><span class="phylo-group-title">🌿 ${esc(fh)}</span></div>`);
      }
      chunks.push(renderPlantRow(row));
    }
    listHtml = chunks.join('');
  } else {
    listHtml = enriched.map(renderPlantRow).join('');
  }

  body.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
      <button type="button" id="trp-back-list" class="btn btn-sm btn-soft">← 返回全部野外行程 (${state.trips.length})</button>
      <div class="pill-bar" style="gap:6px;">
        <button type="button" id="trp-det-pin" class="btn btn-sm ${trip.isActive ? 'btn-primary' : 'btn-soft'}">${trip.isActive ? '⭐ 當前進行中行程' : '☆ 設為進行中行程'}</button>
        <button type="button" id="trp-det-edit" class="btn btn-sm">✏️ 編輯行程</button>
        <button type="button" id="trp-det-exp-json" class="btn btn-sm">📤 導出 JSON</button>
        <button type="button" id="trp-det-exp-md" class="btn btn-sm">📄 Markdown</button>
        <button type="button" id="trp-det-exp-csv" class="btn btn-sm">📊 CSV</button>
      </div>
    </div>

    <section class="card trip-card ${trip.isActive ? 'is-active' : ''}" style="margin-bottom:12px;">
      <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
        <span class="badge badge-hk">📅 ${esc(trip.date)}</span>
        <h2 style="margin:0; font-size:1.18rem; color:var(--primary);">${esc(trip.title)}</h2>
        <span class="badge badge-both">🌿 共 ${items.length} 種植物</span>
      </div>
      <div style="font-size:0.84rem; color:var(--ink-2); margin-top:6px; display:flex; flex-wrap:wrap; gap:6px 14px;">
        ${trip.location ? `<span>📍 ${esc(trip.location)}</span>` : ''}
        ${trip.companions ? `<span>👥 同行：${esc(trip.companions)}</span>` : ''}
        ${trip.weather ? `<span>🌤️ ${esc(trip.weather)}</span>` : ''}
      </div>
      <div class="pill-bar" style="gap:5px; margin-top:7px;">
        ${(trip.tags || []).map((tg) => `
          <button type="button" class="trip-tag-chip" data-det-trip-tag="${esc(tg)}" title="返回行程列表並篩選「#${esc(tg)}」">#${esc(tg)}</button>`).join('')}
        <button type="button" id="trp-det-quick-tags" class="trip-tag-chip is-add" title="新增或編輯行程標籤">🏷️ ${(trip.tags || []).length ? '編輯標籤' : '＋ 加行程標籤'}</button>
      </div>
      ${trip.notes ? `<p style="margin:8px 0 0; font-size:0.85rem; color:var(--ink-2); line-height:1.55; padding:8px 10px; background:var(--bg-alt); border-radius:var(--radius-sm);">${esc(trip.notes).replace(/\n/g, '<br/>')}</p>` : ''}
      ${sameDaySightings.length ? `
        <div style="margin-top:9px;">
          <button type="button" id="trp-sync-sightings" class="btn btn-sm btn-soft">
            📍 一鍵同步同日（${esc(trip.date)}）位置相片筆記（${sameDaySightings.length} 筆）
          </button>
        </div>` : ''}
    </section>

    <!-- Fast Inline Species Adder inside Trip -->
    <section class="card" style="margin-bottom:12px; padding:12px 14px;">
      <div style="font-weight:800; font-size:0.9rem; color:var(--primary); margin-bottom:7px;">➕ 快速搜尋並標記今次看到的植物</div>
      <div style="display:grid; gap:8px;">
        <div style="position:relative;">
          <input id="trp-add-search" class="search-input" type="search" style="min-height:38px; padding:6px 12px; font-size:0.9rem;"
            placeholder="輸入中文名或學名搜尋（如：榕樹、Ficus、桃金娘、桫欏）或直接輸入自訂名稱…" autocomplete="off" />
          <div id="trp-add-suggest" class="pill-bar" style="gap:5px; margin-top:6px;"></div>
        </div>
        <div class="pill-bar" id="trp-add-pheno-bar" style="gap:5px;">
          ${TRIP_PHENOLOGY.map((p) => `<button type="button" class="pill trip-pheno-pill" data-add-pheno="${p.key}">${p.icon} ${esc(p.zh)}</button>`).join('')}
        </div>
        <div class="trip-add-row">
          <input id="trp-add-note" class="trip-inline-input" type="text" placeholder="單筆觀察備註（選填）" />
          <input id="trp-add-obs" class="trip-inline-input" type="text" value="${esc(state.prefs.tripObserver || '')}" placeholder="記錄人（選填）" />
          <button type="button" id="trp-add-submit" class="btn btn-primary btn-sm">＋ 加入清單</button>
        </div>
        <label style="display:inline-flex; align-items:center; gap:6px; font-size:0.79rem; color:var(--ink-3); cursor:pointer;">
          <input type="checkbox" id="trp-add-seen" checked />
          <span>加入時自動同步標記為「✓ 已見過」</span>
        </label>
      </div>
    </section>

    <!-- Observed Plants Checklist -->
    <section class="card" style="padding:12px 14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
        <strong style="color:var(--primary); font-size:0.95rem;">📋 本次行程植物清單（${filteredItems.length}${filteredItems.length !== items.length ? ` / ${items.length}` : ''} 種）</strong>
        <div class="pill-bar" style="gap:5px;">
          <button type="button" class="pill ${ui.tripSort === 'recent' ? 'active' : ''}" data-trpsort="recent">🕒 加入先後</button>
          <button type="button" class="pill ${ui.tripSort === 'phylo' ? 'active' : ''}" data-trpsort="phylo">🌿 按親緣科序分組</button>
        </div>
      </div>
      <div style="display:grid; gap:7px;">
        ${listHtml}
      </div>
    </section>
  `;

  body.querySelector('#trp-back-list')?.addEventListener('click', () => {
    ui.activeTripId = '';
    ui.editingTripItemKey = '';
    renderNotebookView(root);
  });
  body.querySelectorAll('[data-det-trip-tag]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ui.activeTripId = '';
      ui.editingTripItemKey = '';
      ui.tripTags = [btn.dataset.detTripTag];
      renderNotebookView(root);
    });
  });
  body.querySelector('#trp-det-quick-tags')?.addEventListener('click', () => {
    openTripEditorModal(trip, (saved) => {
      if (!saved) ui.activeTripId = '';
      renderNotebookView(root);
    });
  });
  body.querySelector('#trp-det-pin')?.addEventListener('click', async () => {
    const saved = await setActiveTrip(trip.id);
    showToast(saved?.isActive ? `⭐ 已設「${saved.title}」為當前進行中行程` : '已取消進行中標記', 1800);
    renderNotebookView(root);
  });
  body.querySelector('#trp-det-edit')?.addEventListener('click', () => {
    openTripEditorModal(trip, (saved) => {
      if (!saved) ui.activeTripId = '';
      renderNotebookView(root);
    });
  });
  body.querySelector('#trp-det-exp-json')?.addEventListener('click', () => {
    const safe = (trip.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
    downloadBlobFile(exportTripsJson([trip.id]), `hk-flora-trip-${trip.date}-${safe}.json`, 'application/json');
    showToast(`📤 已導出「${trip.title}」JSON`);
  });
  body.querySelector('#trp-det-exp-md')?.addEventListener('click', () => {
    const safe = (trip.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
    downloadBlobFile(exportTripMarkdown(trip), `hk-flora-trip-${trip.date}-${safe}.md`, 'text/markdown;charset=utf-8');
    showToast(`📄 已導出「${trip.title}」Markdown 報告`);
  });
  body.querySelector('#trp-det-exp-csv')?.addEventListener('click', () => {
    const safe = (trip.title || 'trip').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 40);
    downloadBlobFile(exportTripsCsv(trip), `hk-flora-trip-${trip.date}-${safe}.csv`, 'text/csv;charset=utf-8');
    showToast(`📊 已導出「${trip.title}」Excel/CSV 清單`);
  });
  body.querySelector('#trp-sync-sightings')?.addEventListener('click', async () => {
    const res = await syncSameDaySightingsToTrip(trip.id);
    showToast(res.added ? `✅ 已從同日位置筆記同步 +${res.added} 種植物！` : '同日位置筆記的植物已全部在此行程內', 2200);
    renderNotebookView(root);
  });

  body.querySelectorAll('[data-trpsort]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.tripSort = b.dataset.trpsort;
      renderNotebookView(root);
    });
  });

  // Inline phenology selector for quick add
  body.querySelector('#trp-add-pheno-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-add-pheno]');
    if (!b) return;
    const k = b.dataset.addPheno;
    if (draftPheno.includes(k)) draftPheno = draftPheno.filter((x) => x !== k);
    else draftPheno = [...draftPheno, k];
    b.classList.toggle('active', draftPheno.includes(k));
  });

  const searchInp = body.querySelector('#trp-add-search');
  const sugBox = body.querySelector('#trp-add-suggest');
  const doAddPlant = async (spObj = null) => {
    const rawTxt = (searchInp?.value || '').trim();
    const note = (body.querySelector('#trp-add-note')?.value || '').trim();
    const obs = (body.querySelector('#trp-add-obs')?.value || '').trim();
    const markSeen = !!body.querySelector('#trp-add-seen')?.checked;
    if (obs !== (state.prefs.tripObserver || '')) {
      state.prefs.tripObserver = obs;
      saveLocal();
    }
    const targetSp = spObj || selectedSp;
    if (!targetSp && !rawTxt) {
      showToast('請先搜尋或輸入植物名稱');
      return;
    }
    const entry = targetSp
      ? { spId: targetSp.id, sci: targetSp.sShort || targetSp.sci, zh: taxonDisplayZh(targetSp), phenology: draftPheno, note, observer: obs }
      : { spId: '', sci: /^[A-Za-z]/.test(rawTxt) ? rawTxt : '', zh: /^[A-Za-z]/.test(rawTxt) ? '' : rawTxt, phenology: draftPheno, note, observer: obs };
    const res = await addSpeciesToTrip(trip.id, entry, { markSeen });
    showToast(res?.added ? `🥾 已加入「${entry.zh || entry.sci}」` : `✓ 已更新「${entry.zh || entry.sci}」備註／物候`, 1800);
    renderNotebookView(root);
    setTimeout(() => root.querySelector('#trp-add-search')?.focus(), 40);
  };

  searchInp?.addEventListener('input', () => {
    selectedSp = null;
    const q = normalizeSearch(searchInp.value);
    if (!q || q.length < 1) {
      sugBox.innerHTML = '';
      return;
    }
    const toks = q.split(/\s+/).filter(Boolean);
    const hits = state.species.filter((s) => toks.every((tk) => s._q.includes(tk))).slice(0, 8);
    sugBox.innerHTML = hits.map((s) => `
      <button type="button" class="example-chip" data-pick-sp="${esc(s.id)}">
        <strong>${esc(taxonDisplayZh(s) || s.sShort)}</strong> <span class="sci-name">${esc(s.sShort || s.sci)}</span>
      </button>`).join('');
    sugBox.querySelectorAll('[data-pick-sp]').forEach((b) => {
      b.addEventListener('click', () => {
        const sp = state.spById.get(b.dataset.pickSp);
        if (sp) doAddPlant(sp);
      });
    });
  });
  searchInp?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const firstPick = sugBox.querySelector('[data-pick-sp]');
      if (firstPick) firstPick.click();
      else doAddPlant(null);
    }
  });
  body.querySelector('#trp-add-submit')?.addEventListener('click', () => doAddPlant(null));

  // Inline item edit / delete
  body.querySelectorAll('[data-edit-item]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.editingTripItemKey = b.dataset.editItem;
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-rm-item]').forEach((b) => {
    b.addEventListener('click', async () => {
      await removeSpeciesFromTrip(trip.id, b.dataset.rmItem);
      showToast('已從行程清單移除', 1500);
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-er-pheno]').forEach((b) => {
    b.addEventListener('click', () => b.classList.toggle('active'));
  });
  body.querySelector('[data-er-cancel]')?.addEventListener('click', () => {
    ui.editingTripItemKey = '';
    renderNotebookView(root);
  });
  body.querySelector('[data-er-save]')?.addEventListener('click', async (e) => {
    const key = e.currentTarget.dataset.erSave;
    const rowEl = body.querySelector(`[data-edit-row="${CSS.escape(key)}"]`);
    if (!rowEl) return;
    const phenology = Array.from(rowEl.querySelectorAll('[data-er-pheno].active')).map((b) => b.dataset.erPheno);
    const note = rowEl.querySelector('.er-note')?.value || '';
    const observer = rowEl.querySelector('.er-obs')?.value || '';
    await updateTripItem(trip.id, key, { phenology, note, observer });
    ui.editingTripItemKey = '';
    showToast('✅ 已更新植物觀察紀錄', 1500);
    renderNotebookView(root);
  });
}

// ---------------- v3.1.0: 📝 Generic Markdown Field Identification Notes Tab ----------------
function renderFieldNotesTab(body, root) {
  const terms = getSearchTerms();
  const allNotes = state.fieldNotes || [];
  const catSet = new Set(FIELD_NOTE_CATEGORIES);
  for (const n of allNotes) {
    if (n.category) catSet.add(n.category);
  }
  const pinnedCnt = allNotes.filter((n) => n.pinned).length;

  const filtered = allNotes.filter((n) => {
    if (!matchesFieldNote(n, terms)) return false;
    if (ui.noteCategory === 'pinned' && !n.pinned) return false;
    if (ui.noteCategory !== 'all' && ui.noteCategory !== 'pinned' && n.category !== ui.noteCategory) return false;
    return true;
  });

  body.innerHTML = `
    <div class="card" style="margin-bottom:14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:10px;">
        <div>
          <h3 style="margin:0; color:var(--primary); font-size:1.02rem;">📝 通用野外植物辨識筆記（支援 Markdown、植物連結與 #標籤）</h3>
          <span style="font-size:0.8rem; color:var(--ink-3);">記錄跨科屬嘅野外辨識心法、易混淆種對比、山徑觀察備忘或攝影技巧，完全獨立且支援離線瀏覽。</span>
        </div>
        <button type="button" id="fn-new-inline" class="btn btn-primary btn-sm">＋ 新增野外學習筆記</button>
      </div>

      <div class="pill-bar" id="fn-cat-bar" style="gap:6px;">
        <button type="button" class="pill ${ui.noteCategory === 'all' ? 'active' : ''}" data-fncat="all">全部 (${allNotes.length})</button>
        ${pinnedCnt ? `<button type="button" class="pill ${ui.noteCategory === 'pinned' ? 'active' : ''}" data-fncat="pinned">📌 已置頂 (${pinnedCnt})</button>` : ''}
        ${Array.from(catSet).map((c) => {
          const cnt = allNotes.filter((n) => n.category === c).length;
          return `<button type="button" class="pill ${ui.noteCategory === c ? 'active' : ''}" data-fncat="${esc(c)}">${esc(c)}${cnt ? ` (${cnt})` : ''}</button>`;
        }).join('')}
      </div>
    </div>

    ${!allNotes.length ? `
      <div class="empty-state">
        尚未有任何通用野外學習筆記。<br/>
        按上方「＋ 新增野外學習筆記」，用 Markdown 寫低你嘅野外辨識心法（例如：「點分大戟科 vs 桑科白色乳汁」、「葉軸有翼點認」），仲可以一按插入香港植物詳情頁連結同 <code>#標籤</code>，行山無網絡都可以隨時翻查！
      </div>
    ` : !filtered.length ? `
      <div class="empty-state">目前搜尋或分類條件下暫無符合嘅野外學習筆記。</div>
    ` : `
      <div style="display:grid; gap:12px;">
        ${filtered.map((n) => {
          const updatedStr = n.updatedAt ? new Date(n.updatedAt).toLocaleDateString('zh-HK') : '';
          return `
            <article class="card fnote-card ${n.pinned ? 'pinned' : ''}">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap; margin-bottom:8px;">
                <div>
                  <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                    ${n.pinned ? `<span title="已置頂">📌</span>` : ''}
                    <h3 style="margin:0; font-size:1.08rem; color:var(--primary);">${esc(n.title)}</h3>
                    <span class="badge badge-both">${esc(n.category || '其他')}</span>
                  </div>
                  <div style="font-size:0.76rem; color:var(--ink-3); margin-top:3px;">
                    更新於 ${esc(updatedStr)}
                  </div>
                </div>
                <div class="pill-bar" style="gap:5px;">
                  <button type="button" class="btn btn-sm ${n.pinned ? 'btn-soft' : ''}" data-fn-pin="${n.id}" title="${n.pinned ? '取消置頂' : '置頂筆記'}">${n.pinned ? '📌 已置頂' : '📌 置頂'}</button>
                  <button type="button" class="btn btn-sm" data-fn-edit="${n.id}">✏️ 編輯</button>
                  <button type="button" class="btn btn-sm" data-fn-del="${n.id}" style="color:var(--danger);">🗑️</button>
                </div>
              </div>

              ${n.tags?.length ? `
                <div class="pill-bar" style="gap:5px; margin-bottom:10px;">
                  ${n.tags.map((t) => `<a href="#/browse?tag=${encodeURIComponent(t)}" class="user-tag-chip">#${esc(t)}</a>`).join('')}
                </div>` : ''}

              ${n.content?.trim() ? renderMarkdown(n.content) : ''}

              ${n.photos?.length ? `
                <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:10px;">
                  ${n.photos.map((src, i) => `<img src="${src}" class="map-popup-img" data-fnote-lb="${n.id}:${i}" alt="${esc(n.title)} 附圖 ${i + 1}" />`).join('')}
                </div>` : ''}
            </article>`;
        }).join('')}
      </div>
    `}
  `;

  body.querySelector('#fn-new-inline')?.addEventListener('click', () => {
    openFieldNoteModal(
      ui.noteCategory !== 'all' && ui.noteCategory !== 'pinned' ? { category: ui.noteCategory } : {},
      () => renderNotebookView(root)
    );
  });

  body.querySelector('#fn-cat-bar')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-fncat]');
    if (!b) return;
    ui.noteCategory = b.dataset.fncat;
    renderFieldNotesTab(body, root);
  });

  body.querySelectorAll('[data-fn-pin]').forEach((b) => {
    b.addEventListener('click', async () => {
      await togglePinFieldNote(b.dataset.fnPin);
      renderFieldNotesTab(body, root);
    });
  });

  body.querySelectorAll('[data-fn-edit]').forEach((b) => {
    b.addEventListener('click', () => {
      const rec = state.fieldNotes.find((x) => x.id === b.dataset.fnEdit);
      if (rec) openFieldNoteModal(rec, () => renderNotebookView(root));
    });
  });

  body.querySelectorAll('[data-fn-del]').forEach((b) => {
    b.addEventListener('click', async () => {
      if (!confirm('確定刪除此篇野外學習筆記？')) return;
      await deleteFieldNote(b.dataset.fnDel);
      showToast('已刪除野外學習筆記');
      renderNotebookView(root);
    });
  });

  body.querySelectorAll('[data-fnote-lb]').forEach((img) => {
    img.addEventListener('click', () => {
      const [id, idx] = img.dataset.fnoteLb.split(':');
      const rec = state.fieldNotes.find((x) => x.id === id);
      if (rec?.photos?.[Number(idx)]) openLightbox(rec.photos[Number(idx)], rec.title);
    });
  });
}

// ---------------- Phase 3 Item #10: 📊 User Field Progress & Coverage Statistics Dashboard ----------------
function pctStr(num, den) {
  if (!den || !num) return '0%';
  const p = (num / den) * 100;
  return p >= 10 ? `${p.toFixed(1)}%` : `${p.toFixed(2)}%`;
}

function pctNum(num, den) {
  if (!den || !num) return 0;
  return Math.min(100, (num / den) * 100);
}

function renderProgressTab(body, root) {
  const hkSpecies = state.species.filter((s) => s.hk);
  const hkFamilies = state.families.filter((f) => f.hk);
  const hkGenera = state.genera.filter((g) => g.hk);
  const totalSp = hkSpecies.length || 3348;
  const totalGen = hkGenera.length || 1431;
  const totalFam = hkFamilies.length || 263;

  // Compute exact sets of HK species across every user action
  const seenSpSet = new Set();
  const knownSpSet = new Set();
  const photoSpSet = new Set();
  const completePhotoSpSet = new Set();
  const noteSpSet = new Set();
  const sightingSpSet = new Set();
  const bookmarkSpSet = new Set();
  const taggedSpSet = new Set();
  const anyEngagedSpSet = new Set();

  const seenFamSet = new Set();
  const seenGenSet = new Set();
  const knownFamSet = new Set();
  const knownGenSet = new Set();
  const photoFamSet = new Set();
  const photoGenSet = new Set();

  // Per-shot counts across all photographed HK species
  const shotCounts = {};
  for (const sh of PHOTO_SHOTS) shotCounts[sh.key] = 0;

  // Per-family & per-group counters
  const famStats = new Map();
  for (const f of hkFamilies) {
    famStats.set(f.id, { fam: f, total: f.sCnt || 0, seen: 0, known: 0, photo: 0, note: 0, sighting: 0 });
  }

  const groupDefs = [
    { key: 'dicot', label: '雙子葉植物', test: (s) => (s.pt || '').includes('雙子葉') },
    { key: 'monocot', label: '單子葉植物', test: (s) => (s.pt || '').includes('單子葉') },
    { key: 'fern', label: '🌿 蕨類植物', test: (s) => !!s.fern || (s.pt || '').includes('蕨類') },
    { key: 'gymno', label: '🌲 裸子植物', test: (s) => (s.pt || '').includes('裸子') },
    { key: 'native', label: '🇭🇰 香港原生植物', test: (s) => s.nat === '原生' },
    { key: 'protected', label: '⚖️ 法例受保護 (Cap 96/586)', test: (s) => !!(s.c96 || s.c586) },
  ];
  const groupStats = groupDefs.map((g) => ({ ...g, total: 0, seen: 0, known: 0, photo: 0, note: 0 }));

  const sightingBySp = new Set(
    state.sightings.filter((sg) => sg.taxonId && (sg.rank || 'species') === 'species').map((sg) => sg.taxonId)
  );
  const totalPhotosUploaded = state.sightings.reduce((acc, sg) => acc + (sg.photos?.length || 0), 0);

  for (const s of hkSpecies) {
    const isS = !!state.seen[s.id];
    const isK = !!state.known[s.id];
    const pr = getEffectivePhotoRecord('species', s.id);
    const isP = pr.hasAny;
    const isN = !!state.notes[`species:${s.id}`];
    const isSg = sightingBySp.has(s.id);
    const isBm = !!state.bookmarks[`species:${s.id}`];
    const isTg = getTaxonTags('species', s.id).length > 0;

    if (isS) {
      seenSpSet.add(s.id);
      if (s.fid) seenFamSet.add(s.fid);
      if (s.gid) seenGenSet.add(s.gid);
    }
    if (isK) {
      knownSpSet.add(s.id);
      if (s.fid) knownFamSet.add(s.fid);
      if (s.gid) knownGenSet.add(s.gid);
    }
    if (isP) {
      photoSpSet.add(s.id);
      if (s.fid) photoFamSet.add(s.fid);
      if (s.gid) photoGenSet.add(s.gid);
      if (pr.missingShots.length === 0) completePhotoSpSet.add(s.id);
      for (const sk of pr.shots) {
        if (shotCounts[sk] != null) shotCounts[sk]++;
      }
    }
    if (isN) noteSpSet.add(s.id);
    if (isSg) sightingSpSet.add(s.id);
    if (isBm) bookmarkSpSet.add(s.id);
    if (isTg) taggedSpSet.add(s.id);
    if (isS || isK || isP || isN || isSg || isBm || isTg) anyEngagedSpSet.add(s.id);

    const fs = famStats.get(s.fid);
    if (fs) {
      if (isS) fs.seen++;
      if (isK) fs.known++;
      if (isP) fs.photo++;
      if (isN) fs.note++;
      if (isSg) fs.sighting++;
    }

    for (const gs of groupStats) {
      if (gs.test(s)) {
        gs.total++;
        if (isS) gs.seen++;
        if (isK) gs.known++;
        if (isP) gs.photo++;
        if (isN) gs.note++;
      }
    }
  }

  // Count total notes across all ranks + generic field notes + custom tags
  const allNoteEntries = Object.entries(state.notes).filter(([, v]) => (v || '').trim().length > 0);
  const famGenNoteCount = allNoteEntries.filter(([k]) => !k.startsWith('species:')).length;
  const genericNoteCount = (state.fieldNotes || []).length;
  const allTagStats = getAllTagStats();

  // Family progress table with search filter
  const terms = getSearchTerms();
  let famRows = Array.from(famStats.values());
  if (ui.progFamFilter === 'active' && !terms.length) {
    famRows = famRows.filter((r) => r.seen > 0 || r.known > 0 || r.photo > 0 || r.note > 0 || r.sighting > 0);
  }
  if (terms.length) {
    famRows = famRows.filter((r) => matchesTaxonItem(r.fam, '', terms));
  }
  famRows.sort((a, b) => {
    const scoreA = a.known * 3 + a.photo * 3 + a.seen * 2 + a.note + a.sighting;
    const scoreB = b.known * 3 + b.photo * 3 + b.seen * 2 + b.note + b.sighting;
    if (scoreB !== scoreA) return scoreB - scoreA;
    return b.total - a.total;
  });

  const renderProgCard = (icon, title, count, den, sub, colorVar = 'var(--primary)') => `
    <div class="prog-card">
      <div style="display:flex; justify-content:space-between; align-items:baseline; gap:6px;">
        <span style="font-size:0.86rem; font-weight:700; color:var(--ink-2);">${icon} ${title}</span>
        <strong style="font-size:1.18rem; color:${colorVar};">${pctStr(count, den)}</strong>
      </div>
      <div class="prog-bar-wrap" style="margin:7px 0 6px;">
        <div class="prog-bar-fill" style="width:${pctNum(count, den)}%; background:${colorVar};"></div>
      </div>
      <div style="font-size:0.8rem; color:var(--ink-3);">
        <strong>${count}</strong> / ${den} 香港種${sub ? ` · ${sub}` : ''}
      </div>
    </div>
  `;

  body.innerHTML = `
    <div style="display:grid; gap:14px;">
      <!-- 1. Overall HK Flora Coverage Cards -->
      <section class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
          <div>
            <h3 style="margin:0; color:var(--primary);">📊 全港植物個人探索與紀錄進度（共 ${totalSp} 香港種）</h3>
            <span style="font-size:0.8rem; color:var(--ink-3);">所有百分比均實時根據你本機紀錄精準計算</span>
          </div>
          <span class="badge badge-both" style="font-size:0.84rem; padding:4px 10px;">
            🌿 綜合覆蓋：${anyEngagedSpSet.size} / ${totalSp} 種（${pctStr(anyEngagedSpSet.size, totalSp)}）
          </span>
        </div>

        <div class="prog-cards-grid">
          ${renderProgCard('🎓', '已認得物種', knownSpSet.size, totalSp, `涵蓋 ${knownFamSet.size}/${totalFam} 科 · ${knownGenSet.size}/${totalGen} 屬`, '#0E7490')}
          ${renderProgCard('✓', '已見過物種', seenSpSet.size, totalSp, `涵蓋 ${seenFamSet.size}/${totalFam} 科 · ${seenGenSet.size}/${totalGen} 屬`, 'var(--primary)')}
          ${renderProgCard('📷', '已攝影打卡物種', photoSpSet.size, totalSp, `7 部位拍齊 ${completePhotoSpSet.size} 種 · ${photoFamSet.size} 科`, 'var(--ochre)')}
          ${renderProgCard('📝', '已寫個人筆記', noteSpSet.size, totalSp, `另含 ${famGenNoteCount} 筆科屬速記 · ${genericNoteCount} 篇通用野外筆記`, '#2B6CB0')}
          ${renderProgCard('📍', '已記發現地點／相片', sightingSpSet.size, totalSp, `共 ${state.sightings.length} 筆紀錄 · ${totalPhotosUploaded} 張實拍相`, '#2F855A')}
          ${renderProgCard('🏷️', '已加自訂標籤物種', taggedSpSet.size, totalSp, `共建立 ${allTagStats.length} 個個人標籤`, '#6B46C1')}
          ${renderProgCard('★', '已收藏物種', bookmarkSpSet.size, totalSp, `全部收藏共 ${Object.keys(state.bookmarks).length} 項（含科／屬）`, '#B7791F')}
          ${renderProgCard('🌿', '綜合參與覆蓋', anyEngagedSpSet.size, totalSp, '認得、見過、影過、記地點、筆記、標籤或收藏其一', 'var(--primary)')}
        </div>
      </section>

      <!-- 2. 7-Angle Photography Breakdown -->
      <section class="card">
        <h3 style="margin:0 0 10px; color:var(--primary); font-size:1rem;">📷 7 大攝影部位累積進度（以已影物種 ${photoSpSet.size} 種為基準）</h3>
        <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(175px, 1fr)); gap:8px;">
          ${PHOTO_SHOTS.map((sh) => {
            const c = shotCounts[sh.key] || 0;
            const den = Math.max(photoSpSet.size, 1);
            return `
              <div style="padding:8px 10px; border:1px solid var(--border); border-radius:8px; background:var(--bg);">
                <div style="display:flex; justify-content:space-between; font-size:0.82rem; font-weight:700;">
                  <span>${sh.icon} ${sh.zh}</span>
                  <span style="color:var(--primary);">${c} 種 (${photoSpSet.size ? pctStr(c, den) : '0%'})</span>
                </div>
                <div class="prog-bar-wrap" style="margin-top:5px; height:6px;">
                  <div class="prog-bar-fill" style="width:${photoSpSet.size ? pctNum(c, den) : 0}%;"></div>
                </div>
              </div>`;
          }).join('')}
        </div>
      </section>

      <!-- 3. Plant Groups & Conservation Progress -->
      <section class="card">
        <h3 style="margin:0 0 10px; color:var(--primary); font-size:1rem;">🌱 按植物類群與保育級別進度</h3>
        <div class="apg-table-wrap" style="overflow-x:auto;">
          <table class="prog-fam-table">
            <thead>
              <tr>
                <th>植物類群</th>
                <th>全港種數</th>
                <th>🎓 已認得</th>
                <th>✓ 已見過</th>
                <th>📷 已影過</th>
                <th>📝 已寫筆記</th>
              </tr>
            </thead>
            <tbody>
              ${groupStats.map((g) => `
                <tr>
                  <td><strong>${esc(g.label)}</strong></td>
                  <td>${g.total}</td>
                  <td>
                    <div style="font-weight:700; color:#0E7490;">${g.known} <span style="font-weight:400; color:var(--ink-3);">(${pctStr(g.known, g.total)})</span></div>
                    <div class="prog-bar-wrap" style="height:5px; margin-top:3px;"><div class="prog-bar-fill" style="width:${pctNum(g.known, g.total)}%; background:#0E7490;"></div></div>
                  </td>
                  <td>
                    <div style="font-weight:700; color:var(--primary);">${g.seen} <span style="font-weight:400; color:var(--ink-3);">(${pctStr(g.seen, g.total)})</span></div>
                    <div class="prog-bar-wrap" style="height:5px; margin-top:3px;"><div class="prog-bar-fill" style="width:${pctNum(g.seen, g.total)}%;"></div></div>
                  </td>
                  <td>
                    <div style="font-weight:700; color:var(--ochre);">${g.photo} <span style="font-weight:400; color:var(--ink-3);">(${pctStr(g.photo, g.total)})</span></div>
                    <div class="prog-bar-wrap" style="height:5px; margin-top:3px;"><div class="prog-bar-fill" style="width:${pctNum(g.photo, g.total)}%; background:var(--ochre);"></div></div>
                  </td>
                  <td>${g.note} <span style="color:var(--ink-3);">(${pctStr(g.note, g.total)})</span></td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </section>

      <!-- 4. Per-Family Progress Breakdown -->
      <section class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
          <h3 style="margin:0; color:var(--primary); font-size:1rem;">📚 按香港植物科進度排行（點擊科名直接進入補齊）</h3>
          <div class="segmented" id="prog-fam-seg">
            <button type="button" data-pfam="active" class="${ui.progFamFilter === 'active' ? 'active' : ''}">已有紀錄嘅科</button>
            <button type="button" data-pfam="all" class="${ui.progFamFilter === 'all' ? 'active' : ''}">全部 ${totalFam} 科</button>
          </div>
        </div>

        ${famRows.length ? `
          <div class="apg-table-wrap" style="overflow-x:auto;">
            <table class="prog-fam-table">
              <thead>
                <tr>
                  <th>香港植物誌科</th>
                  <th>種數</th>
                  <th>🎓 已認得</th>
                  <th>✓ 已見過</th>
                  <th>📷 已影過</th>
                  <th>📝 筆記</th>
                  <th>📍 地點</th>
                </tr>
              </thead>
              <tbody>
                ${famRows.slice(0, 80).map((r) => `
                  <tr>
                    <td>
                      <a href="${taxonUrl('family', r.fam.id)}" style="font-weight:700;">${esc(taxonDisplayZh(r.fam) || r.fam.sci)}</a>
                      <span class="sci-name" style="font-size:0.8rem; color:var(--ink-3); margin-left:4px;">${esc(r.fam.sci)}</span>
                    </td>
                    <td>${r.total}</td>
                    <td><strong style="color:#0E7490;">${r.known}</strong> <span style="font-size:0.78rem; color:var(--ink-3);">(${pctStr(r.known, r.total)})</span></td>
                    <td><strong>${r.seen}</strong> <span style="font-size:0.78rem; color:var(--ink-3);">(${pctStr(r.seen, r.total)})</span></td>
                    <td><strong style="color:var(--ochre);">${r.photo}</strong> <span style="font-size:0.78rem; color:var(--ink-3);">(${pctStr(r.photo, r.total)})</span></td>
                    <td>${r.note}</td>
                    <td>${r.sighting}</td>
                  </tr>`).join('')}
              </tbody>
            </table>
          </div>
          ${famRows.length > 80 ? `<p style="font-size:0.8rem; color:var(--ink-3); margin:8px 0 0;">僅顯示前 80 科，可於上方搜尋欄輸入科名（如「樟科」、「蘭科」）精準查看該科進度。</p>` : ''}
        ` : `<div class="empty-state">尚未有任何已開始紀錄嘅科。喺任何植物詳情頁按「✓ 見過」、勾選「📷 攝影打卡」、寫低筆記或上載地點相片，呢度就會即時累計你嘅進度！</div>`}
      </section>
    </div>
  `;

  body.querySelector('#prog-fam-seg')?.addEventListener('click', (e) => {
    const b = e.target.closest('[data-pfam]');
    if (!b) return;
    ui.progFamFilter = b.dataset.pfam;
    renderProgressTab(body, root);
  });
}

// ---------------- 📷 Plant Photography Log & Missing Shots Dashboard ----------------
function renderPhotoLogTab(body, root) {
  const curMonth = new Date().getMonth() + 1;
  const rawKeys = getAllPhotographedTaxonKeys();
  const terms = getSearchTerms();

  const records = rawKeys.map(({ rank, id }) => {
    const rec = getEffectivePhotoRecord(rank, id);
    let item = null;
    let fid = '';
    let gid = '';
    if (rank === 'species') {
      item = state.spById.get(id);
      fid = item?.fid || '';
      gid = item?.gid || '';
    } else if (rank === 'genus') {
      item = state.genById.get(id);
      fid = item?.fid || '';
      gid = id;
    } else {
      item = state.famById.get(id);
      fid = id;
    }
    return { rank, id, item, fid, gid, rec };
  }).filter((x) => x.item);

  const famSet = new Set(records.map((r) => r.fid).filter(Boolean));
  const genSet = new Set(records.map((r) => r.gid).filter(Boolean));
  const spList = records.filter((r) => r.rank === 'species');
  const fullComplete = records.filter((r) => r.rec.missingShots.length === 0).length;
  const needMore = records.length - fullComplete;

  const filtered = records.filter((r) => {
    if (!matchesPhotoRecord(r, terms)) return false;
    if (ui.photoStatusFilter === 'missing' && r.rec.missingShots.length === 0) return false;
    if (ui.photoStatusFilter === 'complete' && r.rec.missingShots.length > 0) return false;
    if (ui.photoStatusFilter === 'fl_now') {
      const fl = r.item?.fl || [];
      const missFl = r.rec.missingShots.some((m) => m.key === 'flower' || m.key === 'infl');
      if (!fl.includes(curMonth) || !missFl) return false;
    }
    if (ui.photoStatusFilter === 'fr_now') {
      const fr = r.item?.fr || [];
      const missFr = r.rec.missingShots.some((m) => m.key === 'fruit');
      if (!fr.includes(curMonth) || !missFr) return false;
    }
    if (ui.photoMissingShot) {
      if (!r.rec.missingShots.some((m) => m.key === ui.photoMissingShot)) return false;
    }
    return true;
  });

  const stats = state.meta?.stats || {};
  body.innerHTML = `
    <div class="photo-stats-grid" style="margin-bottom:14px;">
      <div class="photo-stat-box">
        <div class="photo-stat-num">${famSet.size} <small>/ ${stats.hkFamilies || 263}</small></div>
        <div class="photo-stat-lbl">已拍攝香港科</div>
      </div>
      <div class="photo-stat-box">
        <div class="photo-stat-num">${genSet.size} <small>/ ${stats.hkGenera || 1431}</small></div>
        <div class="photo-stat-lbl">已拍攝香港屬</div>
      </div>
      <div class="photo-stat-box">
        <div class="photo-stat-num">${spList.length} <small>/ ${stats.hkSpecies || 3348}</small></div>
        <div class="photo-stat-lbl">已拍攝香港種</div>
      </div>
      <div class="photo-stat-box">
        <div class="photo-stat-num" style="color:var(--ochre);">${needMore}</div>
        <div class="photo-stat-lbl">待補拍其他部位</div>
      </div>
    </div>

    <div class="card" style="margin-bottom:14px; display:flex; flex-direction:column; gap:10px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div class="pill-bar" id="pl-status-bar">
          <button type="button" class="pill ${ui.photoStatusFilter === 'all' ? 'active' : ''}" data-pstat="all">全部 (${records.length})</button>
          <button type="button" class="pill ${ui.photoStatusFilter === 'missing' ? 'active' : ''}" data-pstat="missing">⏳ 尚有待補拍 (${needMore})</button>
          <button type="button" class="pill ${ui.photoStatusFilter === 'complete' ? 'active' : ''}" data-pstat="complete">✅ 7 部位拍齊 (${fullComplete})</button>
          <button type="button" class="pill ${ui.photoStatusFilter === 'fl_now' ? 'active' : ''}" data-pstat="fl_now">🌸 本月開花可補影花 (${curMonth}月)</button>
          <button type="button" class="pill ${ui.photoStatusFilter === 'fr_now' ? 'active' : ''}" data-pstat="fr_now">🍒 本月結果可補影果 (${curMonth}月)</button>
        </div>
        <div class="segmented" id="pl-mode-seg">
          <button type="button" data-pmode="tree" class="${ui.photoGroupMode === 'tree' ? 'active' : ''}">🌳 按科屬種分類</button>
          <button type="button" data-pmode="list" class="${ui.photoGroupMode === 'list' ? 'active' : ''}">📋 全部卡片</button>
        </div>
      </div>

      <div class="pill-bar" id="pl-missing-bar">
        <span style="font-size:0.82rem; font-weight:700; color:var(--ink-2);">篩選欠影部位：</span>
        <button type="button" class="pill ${ui.photoMissingShot === '' ? 'active' : ''}" data-pmiss="">不限</button>
        ${PHOTO_SHOTS.map((sh) => `<button type="button" class="pill ${ui.photoMissingShot === sh.key ? 'active' : ''}" data-pmiss="${sh.key}">欠${sh.zh}</button>`).join('')}
      </div>
    </div>

    <div id="pl-list">
      ${!records.length
        ? `<div class="empty-state">
            尚未有任何植物攝影打卡紀錄！<br/>
            你可以喺任何植物詳情頁嘅「📷 植物攝影打卡」直接勾選已影部位／特徵，或者按右上角「＋ 記錄新發現／上載相片」上載實拍並勾選拍攝部位，資料會即時同步顯示喺度！
          </div>`
        : !filtered.length
          ? `<div class="empty-state">目前搜尋／篩選條件下無符合嘅攝影紀錄。</div>`
          : ui.photoGroupMode === 'tree'
            ? renderPhotoTree(filtered)
            : `<div style="display:grid; gap:10px;">${filtered.map((r) => renderPhotoRecordCard(r)).join('')}</div>`}
    </div>
  `;

  body.querySelector('#pl-status-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-pstat]');
    if (!b) return;
    ui.photoStatusFilter = b.dataset.pstat;
    renderPhotoLogTab(body, root);
  });
  body.querySelector('#pl-mode-seg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-pmode]');
    if (!b) return;
    ui.photoGroupMode = b.dataset.pmode;
    renderPhotoLogTab(body, root);
  });
  body.querySelector('#pl-missing-bar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-pmiss]');
    if (!b) return;
    ui.photoMissingShot = b.dataset.pmiss;
    renderPhotoLogTab(body, root);
  });

  body.querySelectorAll('[data-pl-toggle]').forEach((b) => {
    b.addEventListener('click', () => {
      const [rank, id, sk] = b.dataset.plToggle.split('|');
      togglePhotoShot(rank, id, sk);
      renderPhotoLogTab(body, root);
    });
  });

  body.querySelectorAll('[data-pl-shoot]').forEach((b) => {
    b.addEventListener('click', () => {
      const [rank, id] = b.dataset.plShoot.split('|');
      const item = rank === 'species' ? state.spById.get(id) : (rank === 'genus' ? state.genById.get(id) : state.famById.get(id));
      const rec = getEffectivePhotoRecord(rank, id);
      openSightingModal(
        {
          taxonId: id,
          rank,
          sci: item?.sShort || item?.sci || '',
          zh: taxonDisplayZh(item),
          shots: rec.missingShots.slice(0, 3).map((m) => m.key),
        },
        () => renderNotebookView(root)
      );
    });
  });

  body.querySelectorAll('[data-pl-lb]').forEach((img) => {
    img.addEventListener('click', () => openLightbox(img.src, img.alt));
  });
}

function renderPhotoTree(records) {
  const byFam = new Map();
  for (const r of records) {
    const fKey = r.fid || '_other';
    if (!byFam.has(fKey)) byFam.set(fKey, new Map());
    const gKey = r.gid || '_fam';
    const gMap = byFam.get(fKey);
    if (!gMap.has(gKey)) gMap.set(gKey, []);
    gMap.get(gKey).push(r);
  }

  return Array.from(byFam.entries()).map(([fid, gMap]) => {
    const fam = state.famById.get(fid);
    const totalInFam = Array.from(gMap.values()).reduce((a, b) => a + b.length, 0);
    return `
      <details class="card" open style="margin-bottom:12px;">
        <summary style="cursor:pointer; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; padding-bottom:8px; border-bottom:1px solid var(--border); margin-bottom:10px; list-style:none;">
          <div>
            ${fam
              ? `<a href="${taxonUrl('family', fam.id)}" style="font-size:1.05rem; font-weight:800;">${esc(taxonDisplayZh(fam) || fam.sci)}</a> <span class="sci-name" style="color:var(--primary); font-size:0.9rem;">${esc(fam.sci)}</span>`
              : `<strong>其他分類</strong>`}
          </div>
          <span class="badge badge-both">已拍 ${totalInFam} 項 ▾</span>
        </summary>
        ${Array.from(gMap.entries()).map(([gid, arr]) => {
          const gen = state.genById.get(gid);
          return `
            <div style="margin-bottom:10px;">
              ${gen ? `<div style="font-size:0.86rem; font-weight:700; color:var(--ink-2); margin-bottom:6px;">
                ↳ <a href="${taxonUrl('genus', gen.id)}">${esc(taxonDisplayZh(gen) || gen.sci)} (<span class="sci-name">${esc(gen.sci)}</span>)</a>
              </div>` : ''}
              <div style="display:grid; gap:8px; padding-left:${gen ? '12px' : '0'};">
                ${arr.map((r) => renderPhotoRecordCard(r)).join('')}
              </div>
            </div>`;
        }).join('')}
      </details>`;
  }).join('');
}

function renderPhotoRecordCard({ rank, id, item, rec }) {
  const zh = taxonDisplayZh(item) || item.sShort || item.sci;
  const sci = item.sShort || item.sci || '';
  const shotSet = new Set(rec.shots);

  return `
    <article style="padding:11px 13px; border:1px solid var(--border); border-radius:10px; background:var(--bg); display:flex; gap:12px; flex-wrap:wrap; align-items:flex-start;">
      ${rec.photos[0] ? `<img src="${rec.photos[0].src}" class="map-popup-img" style="width:70px; height:70px;" data-pl-lb alt="${esc(zh)}" />` : ''}
      <div style="flex:1; min-width:220px;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap;">
          <div>
            <a href="${taxonUrl(rank, id)}" style="font-weight:800; font-size:0.98rem;">${esc(zh)}</a>
            <span class="sci-name" style="margin-left:6px; font-size:0.84rem; color:var(--primary);">${esc(sci)}</span>
          </div>
          <div class="pill-bar" style="gap:5px;">
            <span class="badge ${rec.missingShots.length ? 'badge-direct' : 'badge-native'}">已影 ${rec.shots.length}/${PHOTO_SHOTS.length}</span>
            <button type="button" class="btn btn-sm btn-soft" data-pl-shoot="${rank}|${id}">📍 補影上載</button>
          </div>
        </div>

        <div class="pill-bar" style="gap:5px; margin-top:7px;">
          ${PHOTO_SHOTS.map((sh) => {
            const on = shotSet.has(sh.key);
            return `
              <button type="button" class="photo-shot-pill ${on ? 'done' : 'missing'}"
                data-pl-toggle="${rank}|${id}|${sh.key}" title="${on ? '已影（點擊取消）' : '待補拍（點擊即補勾）'}">
                <span>${on ? '✅' : '⏳'}</span>
                <span>${sh.zh}</span>
              </button>`;
          }).join('')}
        </div>

        ${rec.traits.length ? `
          <div style="margin-top:6px; display:flex; flex-wrap:wrap; gap:4px; align-items:center;">
            <span style="font-size:0.75rem; color:var(--ink-3); font-weight:700;">已影特定特徵：</span>
            ${rec.traits.map((t) => `<span class="badge badge-both">✅ ${esc(t)}</span>`).join('')}
          </div>` : ''}

        ${rec.linkedSightings.length ? `
          <div style="margin-top:6px; font-size:0.78rem; color:var(--ink-3);">
            📍 已關聯發現地點：${rec.linkedSightings.map((sg) => `${esc(sg.place || '已標記座標')} (${esc(sg.date)})`).join('、')}
          </div>` : ''}
      </div>
    </article>
  `;
}

// ---------------- Map, Sightings, Saved & Persistent Offline Tabs ----------------
function renderMapTab(body, root) {
  const terms = getSearchTerms();
  const filtered = state.sightings.filter((s) => s.lat != null && s.lng != null && matchesSighting(s, terms));

  body.innerHTML = `
    <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:center; justify-content:space-between; margin-bottom:10px;">
      <span style="font-size:0.84rem; color:var(--ink-2);">共顯示 <strong>${filtered.length}</strong> 個植物座標標記點</span>
      <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
        ${isVaultUnlocked() ? `<a href="#/map" class="btn btn-sm btn-primary">🗺️ 開啟全港 29 圖層郊野與樹木地圖 →</a>` : ''}
        <span style="font-size:0.8rem; color:var(--ink-3);">按右上角 <strong>⛶</strong> 全螢幕 · <strong>🎯</strong> 實時 GPS 定位</span>
      </div>
    </div>
    <div id="hk-main-map"></div>
    ${!filtered.length ? `
      <div class="empty-state" style="margin-top:12px;">
        ${terms.length
          ? `搜尋「${esc(ui.searchQuery)}」暫無符合嘅地圖座標標記。`
          : '地圖上暫未有植物座標標記。按右上角「＋ 記錄新發現／上載相片」，上載以前影嘅植物相（自動讀 EXIF GPS）或點地圖落釘，即可建立屬於你嘅香港植物地圖並自動同步攝影紀錄！'}
      </div>` : ''}
  `;

  const focusRec = ui.focusSightingId ? filtered.find((s) => s.id === ui.focusSightingId) : null;
  const markers = filtered.map((s) => ({
    id: s.id,
    lat: s.lat,
    lng: s.lng,
    label: s.zh || s.sci,
    color: s.id === ui.focusSightingId ? '#B86B1F' : '#1E4D3B',
    data: s,
  }));

  const mapEl = body.querySelector('#hk-main-map');
  activeMap = new HKMapWidget(mapEl, {
    lat: focusRec ? focusRec.lat : (filtered[0]?.lat ?? 22.355),
    lng: focusRec ? focusRec.lng : (filtered[0]?.lng ?? 114.145),
    zoom: focusRec ? 15 : 11,
    markers,
    onMarkerClick: (m) => showPopup(activeMap, m.data, root),
    onGpsError: (msg) => showToast(msg, 3400),
    onGpsStateChange: (mode, pos) => {
      if (mode === 'locating') showToast('📡 正在取得現時 GPS 定位（行山離線亦可用手機 GPS）…', 1800);
      else if (mode === 'follow' && pos) showToast(`🎯 已開啟實時 GPS 跟隨（精準度 ±${Math.round(pos.accuracy)}m）`, 2200);
      else if (mode === 'off') showToast('已停止實時 GPS 定位追蹤', 1600);
    },
  });

  if (focusRec) showPopup(activeMap, focusRec, root);
}

function showPopup(mapInst, sg, root) {
  if (!mapInst || !sg) return;
  mapInst.popupSlot.innerHTML = `
    <div class="map-popup">
      ${sg.photos?.[0] ? `<img src="${sg.photos[0]}" class="map-popup-img" id="mp-img" alt="實拍相片" />` : ''}
      <div style="flex:1; min-width:0;">
        <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
          <div>
            <div style="font-weight:800; font-size:0.98rem; color:var(--primary);">${esc(sg.zh || sg.sci)}</div>
            ${sg.sci ? `<div class="sci-name" style="font-size:0.82rem; color:var(--ink-2);">${esc(sg.sci)}</div>` : ''}
          </div>
          <button type="button" class="btn-close" id="mp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
        </div>
        <div style="font-size:0.8rem; color:var(--ink-3); margin-top:3px;">📍 ${esc(sg.place || '已標記座標')} · ${esc(sg.date)}</div>
        ${sg.shots?.length ? `<div class="pill-bar" style="gap:4px; margin-top:4px;">${sg.shots.map((sk) => {
          const sObj = PHOTO_SHOTS.find((x) => x.key === sk);
          return sObj ? `<span class="badge badge-native">${sObj.icon} ${sObj.zh}</span>` : '';
        }).join('')}</div>` : ''}
        ${sg.note ? `<p style="margin:5px 0 7px; font-size:0.82rem;">${esc(sg.note)}</p>` : ''}
        <div class="pill-bar" style="gap:6px; margin-top:6px;">
          ${sg.taxonId ? `<a href="${taxonUrl(sg.rank || 'species', sg.taxonId)}" class="btn btn-sm btn-primary">植物詳情</a>` : ''}
          <a href="https://www.google.com/maps/search/?api=1&query=${sg.lat},${sg.lng}" target="_blank" rel="noopener" class="btn btn-sm btn-soft">Google Maps 導航 ↗</a>
          <button type="button" class="btn btn-sm" id="mp-edit">編輯</button>
        </div>
      </div>
    </div>
  `;
  mapInst.popupSlot.querySelector('#mp-close').addEventListener('click', () => {
    mapInst.popupSlot.innerHTML = '';
  });
  mapInst.popupSlot.querySelector('#mp-img')?.addEventListener('click', () => {
    openLightbox(sg.photos[0], `${sg.zh || sg.sci} — ${sg.place || sg.date}`);
  });
  mapInst.popupSlot.querySelector('#mp-edit').addEventListener('click', () => {
    openSightingModal(sg, () => renderNotebookView(root));
  });
}

function renderSightingsTab(body, root) {
  const terms = getSearchTerms();
  const list = state.sightings.filter((sg) => matchesSighting(sg, terms));

  if (!state.sightings.length) {
    body.innerHTML = `<div class="empty-state">尚未有任何位置與相片紀錄。點擊右上角「＋ 記錄新發現／上載相片」開始建立你的行山植物日誌！</div>`;
    return;
  }
  if (!list.length) {
    body.innerHTML = `<div class="empty-state">搜尋「${esc(ui.searchQuery)}」暫無符合嘅位置相片筆記。</div>`;
    return;
  }
  body.innerHTML = `
    <div style="display:grid; gap:12px;">
      ${list.map((sg) => `
        <article class="card" style="display:flex; gap:14px; flex-wrap:wrap; align-items:flex-start;">
          ${sg.photos?.length ? `
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              ${sg.photos.slice(0, 3).map((p, i) => `<img src="${p}" class="map-popup-img" data-sg-lb="${sg.id}:${i}" alt="相片" />`).join('')}
            </div>` : ''}
          <div style="flex:1; min-width:220px;">
            <div style="display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap;">
              <div>
                ${sg.taxonId
                  ? `<a href="${taxonUrl(sg.rank || 'species', sg.taxonId)}" style="font-size:1.05rem; font-weight:800;">${esc(sg.zh || sg.sci)}</a>`
                  : `<strong style="font-size:1.05rem;">${esc(sg.zh || sg.sci)}</strong>`}
                ${sg.sci ? `<span class="sci-name" style="margin-left:6px; color:var(--primary); font-size:0.88rem;">${esc(sg.sci)}</span>` : ''}
              </div>
              <span class="badge badge-sz">${esc(sg.date)}</span>
            </div>
            <div style="font-size:0.84rem; color:var(--ink-2); margin-top:4px;">
              📍 ${esc(sg.place || '未填地點名')}
              ${sg.lat != null ? ` · <span style="color:var(--primary);">${sg.lat.toFixed(5)}, ${sg.lng.toFixed(5)}</span>` : ' · （未設座標）'}
            </div>
            ${sg.shots?.length ? `<div class="pill-bar" style="gap:4px; margin-top:5px;">${sg.shots.map((sk) => {
              const sObj = PHOTO_SHOTS.find((x) => x.key === sk);
              return sObj ? `<span class="badge badge-native">${sObj.icon} ${sObj.zh}</span>` : '';
            }).join('')}</div>` : ''}
            ${sg.note ? `<p style="margin:6px 0 8px; font-size:0.88rem;">${esc(sg.note)}</p>` : ''}
            <div class="pill-bar" style="gap:6px; margin-top:8px;">
              ${sg.lat != null ? `<button type="button" class="btn btn-sm btn-soft" data-show-map="${sg.id}">🗺️ 在地圖顯示</button>` : ''}
              ${sg.lat != null ? `<a href="https://www.google.com/maps/search/?api=1&query=${sg.lat},${sg.lng}" target="_blank" rel="noopener" class="btn btn-sm">Google Maps ↗</a>` : ''}
              <button type="button" class="btn btn-sm" data-edit-sg="${sg.id}">編輯</button>
            </div>
          </div>
        </article>`).join('')}
    </div>
  `;

  body.querySelectorAll('[data-show-map]').forEach((b) => {
    b.addEventListener('click', () => {
      ui.tab = 'map';
      ui.focusSightingId = b.dataset.showMap;
      renderNotebookView(root);
    });
  });
  body.querySelectorAll('[data-edit-sg]').forEach((b) => {
    b.addEventListener('click', () => {
      const rec = state.sightings.find((x) => x.id === b.dataset.editSg);
      if (rec) openSightingModal(rec, () => renderNotebookView(root));
    });
  });
  body.querySelectorAll('[data-sg-lb]').forEach((img) => {
    img.addEventListener('click', () => {
      const [id, idx] = img.dataset.sgLb.split(':');
      const rec = state.sightings.find((x) => x.id === id);
      if (rec?.photos?.[Number(idx)]) openLightbox(rec.photos[Number(idx)], `${rec.zh || rec.sci} — ${rec.place || rec.date}`);
    });
  });
}

function renderSavedTab(body, root) {
  const terms = getSearchTerms();
  const lookup = (rank, id) => {
    if (rank === 'family') return state.famById.get(id);
    if (rank === 'genus') return state.genById.get(id);
    return state.spById.get(id);
  };

  const allTagStats = getAllTagStats().filter((st) => {
    if (!terms.length) return true;
    const hay = normalizeSearch(st.tag);
    return terms.every((t) => hay.includes(t));
  });

  const bms = Object.values(state.bookmarks)
    .sort((a, b) => (b.ts || 0) - (a.ts || 0))
    .filter((b) => matchesTaxonItem(lookup(b.rank, b.id), '', terms));

  const seenIds = Object.keys(state.seen).filter((sid) =>
    matchesTaxonItem(state.spById.get(sid), state.seen[sid]?.date || '', terms)
  );
  const knownIds = Object.keys(state.known).filter((sid) =>
    matchesTaxonItem(state.spById.get(sid), state.known[sid]?.date || '', terms)
  );

  const noteItems = Object.entries(state.notes)
    .filter(([, text]) => (text || '').trim().length > 0)
    .map(([key, text]) => {
      const [rank, id] = key.split(':');
      return { rank, id, text, item: lookup(rank, id) };
    })
    .filter((n) => n.item && matchesTaxonItem(n.item, n.text, terms));

  body.innerHTML = `
    <div style="display:grid; gap:16px;">
      <section class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
          <h3 style="margin:0; color:var(--primary);">🏷️ 我的自訂標籤管理（${allTagStats.length}）</h3>
          <span style="font-size:0.78rem; color:var(--ink-3);">在瀏覽頁或詳情頁按「🏷️ +Tag」為任何科／屬／種加上標籤，點擊即可篩選同標籤植物</span>
        </div>
        ${allTagStats.length ? `
          <div style="display:grid; gap:8px;">
            ${allTagStats.map((st) => `
              <div class="tag-mgr-row">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <a href="#/browse?tag=${encodeURIComponent(st.tag)}" class="user-tag-chip active" style="font-size:0.86rem;">#${esc(st.tag)}</a>
                  <span style="font-size:0.82rem; color:var(--ink-2);">
                    共 <strong>${st.count}</strong> 項（${st.familyCount} 科 · ${st.genusCount} 屬 · ${st.speciesCount} 種）
                  </span>
                </div>
                <div class="pill-bar" style="gap:6px;">
                  <a href="#/browse?tag=${encodeURIComponent(st.tag)}" class="btn btn-sm btn-soft">🔍 查看植物</a>
                  <button type="button" class="btn btn-sm" data-rename-tag="${esc(st.tag)}">✏️ 改名／合併</button>
                  <button type="button" class="btn btn-sm" data-del-tag="${esc(st.tag)}" style="color:var(--danger);">🗑️ 刪除</button>
                </div>
              </div>`).join('')}
          </div>` : `<p style="font-size:0.86rem; color:var(--ink-3); margin:0;">${terms.length ? '搜尋無符合嘅自訂標籤。' : '尚未建立任何自訂標籤。你可以喺「瀏覽」頁每張植物卡片按「🏷️ +Tag」開始標註你嘅個人植物分類（例如 #紅樹林、#白乳汁家族、#重點溫習）！'}</p>`}
      </section>

      <section class="card">
        <h3 style="margin:0 0 10px; color:var(--primary);">★ 重點收藏清單（${bms.length}）</h3>
        ${bms.length ? `
          <div class="pill-bar">
            ${bms.map((b) => {
              const item = lookup(b.rank, b.id);
              if (!item) return '';
              return `<a href="${taxonUrl(b.rank, b.id)}" class="example-chip">${esc(taxonDisplayZh(item) || item.sci)} <span class="sci-name">${esc(item.sShort || item.sci)}</span></a>`;
            }).join('')}
          </div>` : `<p style="font-size:0.86rem; color:var(--ink-3); margin:0;">${terms.length ? '搜尋無符合嘅收藏項目。' : '尚未有收藏項目。於任何科／屬／種詳情頁按「☆ 收藏」即可加入。'}</p>`}
      </section>

      <section class="card">
        <h3 style="margin:0 0 10px; color:#0E7490;">🎓 已認得植物清單（${knownIds.length}）</h3>
        ${knownIds.length ? `
          <div class="pill-bar">
            ${knownIds.map((sid) => {
              const s = state.spById.get(sid);
              if (!s) return '';
              return `<a href="${taxonUrl('species', sid)}" class="example-chip">🎓 ${esc(taxonDisplayZh(s) || s.sShort)} <span class="sci-name">${esc(s.sShort)}</span> <span style="opacity:0.65; font-size:0.74rem;">${esc(state.known[sid]?.date || '')}</span></a>`;
            }).join('')}
          </div>` : `<p style="font-size:0.86rem; color:var(--ink-3); margin:0;">${terms.length ? '搜尋無符合嘅已認得物種。' : '尚未有「🎓 已認得」紀錄。於任何植物種詳情頁點按「○ 認得」即可加入！'}</p>`}
      </section>

      <section class="card">
        <h3 style="margin:0 0 10px; color:var(--primary);">✓ 行山已見過物種（${seenIds.length}）</h3>
        ${seenIds.length ? `
          <div class="pill-bar">
            ${seenIds.map((sid) => {
              const s = state.spById.get(sid);
              if (!s) return '';
              return `<a href="${taxonUrl('species', sid)}" class="example-chip">${esc(taxonDisplayZh(s) || s.sShort)} <span class="sci-name">${esc(s.sShort)}</span> <span style="opacity:0.65; font-size:0.74rem;">${esc(state.seen[sid]?.date || '')}</span></a>`;
            }).join('')}
          </div>` : `<p style="font-size:0.86rem; color:var(--ink-3); margin:0;">${terms.length ? '搜尋無符合嘅已見物種。' : '未有「已見過」紀錄。新增位置紀錄、攝影打卡或按「標記見過」都會自動累計！'}</p>`}
      </section>

      <section class="card">
        <h3 style="margin:0 0 10px; color:var(--primary);">📝 我的單一植物速記（${noteItems.length}）</h3>
        ${noteItems.length ? `
          <div style="display:grid; gap:8px;">
            ${noteItems.map((n) => `
              <div style="padding:10px 12px; border:1px solid var(--border); border-radius:8px; background:var(--bg);">
                <div style="margin-bottom:4px;">
                  <a href="${taxonUrl(n.rank, n.id)}" style="font-weight:800;">${esc(taxonDisplayZh(n.item) || n.item.sShort || n.item.sci)}</a>
                  <span class="sci-name" style="margin-left:6px; font-size:0.82rem; color:var(--primary);">${esc(n.item.sShort || n.item.sci)}</span>
                </div>
                <div style="font-size:0.86rem; color:var(--ink-2); white-space:pre-wrap;">${esc(n.text)}</div>
              </div>`).join('')}
          </div>` : `<p style="font-size:0.86rem; color:var(--ink-3); margin:0;">${terms.length ? '搜尋無符合嘅個人速記。' : '尚未有單一植物速記。可於任何植物詳情頁底部的「個人速記」寫低辨認心得！'}</p>`}
      </section>
    </div>
  `;

  body.querySelectorAll('[data-rename-tag]').forEach((b) => {
    b.addEventListener('click', () => {
      const oldTag = b.dataset.renameTag;
      const next = prompt(`將標籤「#${oldTag}」改名為（若輸入已有標籤名將自動合併）：`, oldTag);
      if (!next || !next.trim() || next.trim() === oldTag) return;
      const changed = renameTag(oldTag, next.trim());
      showToast(`🏷️ 已更新 ${changed} 項植物嘅標籤`);
      renderNotebookView(root);
    });
  });

  body.querySelectorAll('[data-del-tag]').forEach((b) => {
    b.addEventListener('click', () => {
      const tag = b.dataset.delTag;
      if (!confirm(`確定從所有植物移除標籤「#${tag}」？`)) return;
      const removed = deleteTagEverywhere(tag);
      showToast(`已刪除標籤 #${tag}（共更新 ${removed} 項）`);
      renderNotebookView(root);
    });
  });
}

// ---------------- Phase 3 Item #9: Persistent Offline Pack Verification ----------------
async function inspectOfflineCache(assets) {
  const total = assets.length;
  const curVer = state.meta?.version || '';
  const saved = state.prefs.offlinePack || {};
  const hasCacheApi = typeof caches !== 'undefined';

  if (hasCacheApi && total > 0) {
    try {
      const keys = await caches.keys();
      const floraCaches = keys.filter((k) => k.startsWith('hk-flora-v'));
      let cachedCount = 0;
      for (const rel of assets) {
        const absUrl = new URL(`./${rel}`, location.href).href;
        let found = false;
        for (const ck of floraCaches) {
          const c = await caches.open(ck);
          if (await c.match(absUrl)) {
            found = true;
            break;
          }
        }
        if (found) cachedCount++;
      }
      if (cachedCount >= total) {
        return { ready: true, cachedCount, total, via: 'cache', versionMatches: !saved.version || saved.version === curVer, saved };
      }
      return { ready: false, cachedCount, total, via: 'cache', versionMatches: saved.version === curVer, saved };
    } catch (_) {
      // Fall through to localStorage record
    }
  }

  // Fallback when Cache Storage API unavailable (e.g. non-SW HTTP environment)
  if (saved.version && saved.version === curVer && saved.total >= total && total > 0) {
    return { ready: true, cachedCount: total, total, via: 'pref', versionMatches: true, saved };
  }
  return { ready: false, cachedCount: 0, total, via: 'none', versionMatches: false, saved };
}

function renderOfflineBackupTab(body, root) {
  const assets = state.meta?.offlineAssets || [];
  const curVer = state.meta?.version || '';
  const appVer = state.meta?.appVersion || '3.3.2';
  const hkSpTotal = state.meta?.stats?.hkSpecies || 3374;

  body.innerHTML = `
    <div style="display:grid; gap:14px;">
      <section class="card">
        <h3 style="margin:0 0 6px; color:var(--primary);">🔄 App 版本安全更新（iPhone 主畫面適用 · 目前 v${esc(appVer)}）</h3>
        <p style="font-size:0.86rem; color:var(--ink-2); margin:0 0 10px;">
          發佈新版本後只需按下方按鈕即可拉取最新程式與資料庫，<strong>完全不需要刪除手機主畫面圖示</strong>，你的所有個人標籤、收藏、已見、攝影打卡、實拍相片與筆記會 100% 保留！
        </p>
        <div class="pill-bar" style="gap:8px; align-items:center;">
          <button type="button" id="btn-safe-app-update" class="btn btn-primary btn-sm">🔄 檢查並安全更新至最新版</button>
          <button type="button" id="btn-force-app-reload" class="btn btn-sm">強制重載最新 App（保留紀錄）</button>
          <span id="nb-update-status" style="font-size:0.8rem; color:var(--ink-3);"></span>
        </div>
      </section>

      <section class="card">
        <h3 style="margin:0 0 6px; color:var(--primary);">🥾 行山離線資料包（Offline PWA Cache · v${esc(appVer)}）</h3>
        <p style="font-size:0.88rem; color:var(--ink-2); margin:0 0 12px;">
          出發去行山前下載一次，會將全部 ${hkSpTotal} 種香港植物雙語${isVaultUnlocked() ? '／KFBG 蕨類' : ''}詳情、頂層與科屬檢索表、經典口訣與特徵歌、以及 APG IV 對比表預載到手機離線快取，開飛航模式都照樣查到！
        </p>
        <div class="progress-bar" style="margin-bottom:8px;"><div class="progress-fill" id="offline-prog"></div></div>
        <div id="offline-status" style="font-size:0.85rem; color:var(--ink-2); margin-bottom:12px;">
          ⏳ 正在檢查本機離線快取狀態…
        </div>
        <div class="pill-bar" id="offline-actions" style="gap:8px;">
          <button type="button" id="btn-precache" class="btn btn-primary">⬇️ 下載全部行山離線資料包</button>
        </div>
      </section>

      <section class="card">
        <h3 style="margin:0 0 6px; color:var(--primary);">💾 備份與跨裝置同步（收藏、攝影打卡、筆記、位置與相片）</h3>
        <p style="font-size:0.88rem; color:var(--ink-2); margin:0 0 12px;">
          所有野外位置、相片、攝影打卡與筆記都安全保存喺本機裝置。你可以隨時匯出 JSON 備份檔，方便喺電腦與手機之間同步。
        </p>
        <div class="pill-bar">
          <button type="button" id="btn-exp-full" class="btn btn-soft">匯出完整備份（含實拍相片）</button>
          <button type="button" id="btn-exp-lite" class="btn">匯出輕量備份（僅文字、攝影打卡與座標）</button>
          <label class="btn" style="cursor:pointer;">
            匯入 JSON 備份
            <input type="file" id="inp-imp-backup" accept="application/json" style="display:none;" />
          </label>
        </div>
      </section>
    </div>
  `;

  const progEl = body.querySelector('#offline-prog');
  const stEl = body.querySelector('#offline-status');
  const actEl = body.querySelector('#offline-actions');

  const runPrecache = async (force = false) => {
    stEl.textContent = `正在預載離線資料… 0 / ${assets.length}`;
    progEl.style.width = '5%';

    const markSuccess = (count) => {
      state.prefs.offlinePack = { version: curVer, at: Date.now(), total: count };
      saveLocal();
      refreshOfflineUi();

  body.querySelector('#btn-safe-app-update')?.addEventListener('click', async () => {
    const sEl = body.querySelector('#nb-update-status');
    if (sEl) sEl.textContent = '⏳ 正在檢查新版本…';
    const info = await checkForAppUpdate();
    if (info.authRequired) {
      if (sEl) sEl.innerHTML = '🔐 私人門禁登入已過期，請點此 <a href="' + `${location.origin}${location.pathname}?_reauth=${Date.now()}#/notebook?tab=offline` + '" style="font-weight:700;">重新驗證登入</a> 後再檢查更新。';
      return;
    }
    if (info.offline) {
      if (sEl) sEl.textContent = '📡 目前離線，請連網後再檢查。';
      return;
    }
    if (info.hasUpdate) {
      if (sEl) sEl.textContent = `🆕 發現新版本 v${info.remoteAppVer || info.remoteVer}，正在安全更新…`;
      setTimeout(() => performSafeAppUpdate(), 300);
    } else {
      if (sEl) sEl.textContent = `✅ 已是最新版本（v${info.localAppVer}）`;
      showToast(`✅ 目前已是最新版本 v${info.localAppVer}`);
    }
  });
  body.querySelector('#btn-force-app-reload')?.addEventListener('click', () => {
    showToast('🔄 正在重載最新程式（100% 保留個人紀錄）…');
    setTimeout(() => performSafeAppUpdate(), 250);
  });
      showToast('✅ 全部行山離線資料包已下載就緒！');
    };

    // Prefer Service Worker if active, otherwise write directly to Cache Storage (works even on first load before SW claims!)
    if ('serviceWorker' in navigator && navigator.serviceWorker.controller) {
      const onMsg = (ev) => {
        if (ev.data?.type === 'PRECACHE_PROGRESS') {
          const pct = Math.round((ev.data.done / ev.data.total) * 100);
          progEl.style.width = `${pct}%`;
          stEl.textContent = `正在預載離線資料… ${ev.data.done} / ${ev.data.total} (${pct}%)`;
        } else if (ev.data?.type === 'PRECACHE_DONE') {
          navigator.serviceWorker.removeEventListener('message', onMsg);
          markSuccess(ev.data.total);
        }
      };
      navigator.serviceWorker.addEventListener('message', onMsg);
      navigator.serviceWorker.controller.postMessage({ type: 'PRECACHE_ALL', assets, force });
    } else {
      let cache = null;
      if (typeof caches !== 'undefined') {
        try { cache = await caches.open('hk-flora-v19'); } catch (_) {}
      }
      let done = 0;
      for (const a of assets) {
        const url = new URL(`./${a}`, location.href).href;
        try {
          const existing = (!force && cache) ? await cache.match(url) : null;
          if (!existing) {
            const res = await fetch(url, { cache: force ? 'reload' : 'default' });
            if (res && res.ok && cache) await cache.put(url, res.clone());
          }
        } catch (_) {}
        done++;
        const pct = Math.round((done / assets.length) * 100);
        progEl.style.width = `${pct}%`;
        stEl.textContent = `正在預載離線資料… ${done} / ${assets.length} (${pct}%)`;
      }
      markSuccess(assets.length);
    }
  };

  const refreshOfflineUi = async () => {
    const status = await inspectOfflineCache(assets);
    if (!body.isConnected) return;

    if (status.ready && status.versionMatches) {
      progEl.style.width = '100%';
      const when = status.saved?.at ? new Date(status.saved.at).toLocaleString('zh-HK', { hour12: false }) : '已完成快取';
      stEl.innerHTML = `<strong style="color:var(--primary);">✅ 已下載完成（v${esc(appVer)} · 全部 ${status.cachedCount} / ${status.total} 個離線資料檔已就緒）</strong><br/><span style="font-size:0.78rem; color:var(--ink-3);">最後驗證：${esc(when)} · 可以放心開飛航模式去行山，無需重複下載！</span>`;
      actEl.innerHTML = `
        <button type="button" class="btn btn-soft" disabled style="opacity:0.85; cursor:default;">✅ 離線資料庫已就緒</button>
        <button type="button" id="btn-force-update" class="btn btn-sm">🔄 重新檢查／強制更新</button>
        <button type="button" id="btn-clear-cache" class="btn btn-sm">🗑️ 清除快取</button>
      `;
      actEl.querySelector('#btn-force-update')?.addEventListener('click', () => runPrecache(true));
      actEl.querySelector('#btn-clear-cache')?.addEventListener('click', async () => {
        if (!confirm('確定清除已下載嘅行山離線快取？（不會刪除你的個人筆記、收藏、攝影紀錄與相片）')) return;
        if (typeof caches !== 'undefined') {
          const keys = await caches.keys();
          await Promise.all(keys.filter((k) => k.startsWith('hk-flora-v')).map((k) => caches.delete(k)));
        }
        state.prefs.offlinePack = { version: '', at: 0, total: 0 };
        saveLocal();
        showToast('已清除離線資料快取');
        refreshOfflineUi();

  body.querySelector('#btn-safe-app-update')?.addEventListener('click', async () => {
    const sEl = body.querySelector('#nb-update-status');
    if (sEl) sEl.textContent = '⏳ 正在檢查新版本…';
    const info = await checkForAppUpdate();
    if (info.authRequired) {
      if (sEl) sEl.innerHTML = '🔐 私人門禁登入已過期，請點此 <a href="' + `${location.origin}${location.pathname}?_reauth=${Date.now()}#/notebook?tab=offline` + '" style="font-weight:700;">重新驗證登入</a> 後再檢查更新。';
      return;
    }
    if (info.offline) {
      if (sEl) sEl.textContent = '📡 目前離線，請連網後再檢查。';
      return;
    }
    if (info.hasUpdate) {
      if (sEl) sEl.textContent = `🆕 發現新版本 v${info.remoteAppVer || info.remoteVer}，正在安全更新…`;
      setTimeout(() => performSafeAppUpdate(), 300);
    } else {
      if (sEl) sEl.textContent = `✅ 已是最新版本（v${info.localAppVer}）`;
      showToast(`✅ 目前已是最新版本 v${info.localAppVer}`);
    }
  });
  body.querySelector('#btn-force-app-reload')?.addEventListener('click', () => {
    showToast('🔄 正在重載最新程式（100% 保留個人紀錄）…');
    setTimeout(() => performSafeAppUpdate(), 250);
  });
      });
    } else if (status.saved?.version && status.saved.version !== curVer) {
      const pct = status.total ? Math.round((status.cachedCount / status.total) * 100) : 0;
      progEl.style.width = `${pct}%`;
      stEl.innerHTML = `<strong style="color:var(--ochre);">🆕 偵測到新版資料庫（v${esc(appVer)}），請更新離線資料包</strong>（目前已快取 ${status.cachedCount} / ${status.total} 個檔案）`;
      actEl.innerHTML = `<button type="button" id="btn-precache" class="btn btn-primary">🔄 更新至最新離線資料包</button>`;
      actEl.querySelector('#btn-precache')?.addEventListener('click', () => runPrecache(true));
    } else {
      const pct = status.total ? Math.round((status.cachedCount / status.total) * 100) : 0;
      progEl.style.width = `${pct}%`;
      stEl.innerHTML = `狀態：已快取 <strong>${status.cachedCount} / ${status.total}</strong> 個離線資料檔（${pct}%）${'serviceWorker' in navigator ? ' · 支援離線 PWA' : ''}`;
      actEl.innerHTML = `<button type="button" id="btn-precache" class="btn btn-primary">⬇️ 下載全部行山離線資料包（${status.total} 個檔案）</button>`;
      actEl.querySelector('#btn-precache')?.addEventListener('click', () => runPrecache(false));
    }
  };

  refreshOfflineUi();

  body.querySelector('#btn-safe-app-update')?.addEventListener('click', async () => {
    const sEl = body.querySelector('#nb-update-status');
    if (sEl) sEl.textContent = '⏳ 正在檢查新版本…';
    const info = await checkForAppUpdate();
    if (info.authRequired) {
      if (sEl) sEl.innerHTML = '🔐 私人門禁登入已過期，請點此 <a href="' + `${location.origin}${location.pathname}?_reauth=${Date.now()}#/notebook?tab=offline` + '" style="font-weight:700;">重新驗證登入</a> 後再檢查更新。';
      return;
    }
    if (info.offline) {
      if (sEl) sEl.textContent = '📡 目前離線，請連網後再檢查。';
      return;
    }
    if (info.hasUpdate) {
      if (sEl) sEl.textContent = `🆕 發現新版本 v${info.remoteAppVer || info.remoteVer}，正在安全更新…`;
      setTimeout(() => performSafeAppUpdate(), 300);
    } else {
      if (sEl) sEl.textContent = `✅ 已是最新版本（v${info.localAppVer}）`;
      showToast(`✅ 目前已是最新版本 v${info.localAppVer}`);
    }
  });
  body.querySelector('#btn-force-app-reload')?.addEventListener('click', () => {
    showToast('🔄 正在重載最新程式（100% 保留個人紀錄）…');
    setTimeout(() => performSafeAppUpdate(), 250);
  });

  const downloadJson = (text, filename) => {
    const blob = new Blob([text], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  body.querySelector('#btn-exp-full').addEventListener('click', () => {
    const d = new Date().toISOString().slice(0, 10);
    downloadJson(exportUserBackup(true), `hk-flora-backup-full-${d}.json`);
    showToast('已匯出完整備份檔（含相片與攝影紀錄）');
  });
  body.querySelector('#btn-exp-lite').addEventListener('click', () => {
    const d = new Date().toISOString().slice(0, 10);
    downloadJson(exportUserBackup(false), `hk-flora-backup-lite-${d}.json`);
    showToast('已匯出輕量備份檔');
  });
  body.querySelector('#inp-imp-backup').addEventListener('change', async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      await importUserBackup(await f.text());
      showToast('✅ 備份匯入成功！');
      renderNotebookView(root);
    } catch (err) {
      showToast(`匯入失敗：${err.message}`);
    }
  });
}
