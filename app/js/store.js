/**
 * Central App Store:
 * - Loads core offline JSON indexes (meta, index, traits, s2t)
 * - Lazy-loads & caches family, genus, and species chunk detail files
 * - Persists settings, bookmarks & seen list in localStorage
 * - Persists Field Sightings (GPS coords, location name, date, notes & compressed photos) in IndexedDB
 */
import { initS2T, normalizeSearch, toTraditional } from './s2t.js';
import { decryptVaultAsset, isVaultUnlocked, lockVault } from './vault.js';

export { isVaultUnlocked, lockVault };

const LS_KEY = 'hk_flora_user_v1';
const IDB_NAME = 'hk_flora_field_db';
const IDB_VERSION = 3;
const IDB_STORE = 'sightings';
const IDB_NOTES_STORE = 'field_notes';
const IDB_TRIPS_STORE = 'trips';
const LS_TRIPS_FALLBACK = 'hk_flora_trips_fallback_v1';

export const TRIP_PHENOLOGY = [
  { key: 'flowering', icon: '🌸', zh: '開花' },
  { key: 'fruiting', icon: '🍒', zh: '結果' },
  { key: 'spores', icon: '🌿', zh: '孢子囊' },
  { key: 'seedling', icon: '🌱', zh: '幼苗' },
  { key: 'deciduous', icon: '🍂', zh: '落葉／換葉' },
  { key: 'bark', icon: '🪵', zh: '樹皮觀察' },
];

export const FIELD_NOTE_CATEGORIES = ['辨識技巧', '科屬對比', '行山路線', '攝影心得', '其他'];

export const PHOTO_SHOTS = [
  { key: 'whole', icon: '🌳', zh: '全株習性', en: 'Habit' },
  { key: 'stem', icon: '🪵', zh: '莖幹樹皮', en: 'Stem / Bark' },
  { key: 'leaf_up', icon: '🍃', zh: '葉面葉序', en: 'Leaf Adaxial' },
  { key: 'leaf_down', icon: '🔎', zh: '葉背毛被托葉', en: 'Abaxial / Hairs' },
  { key: 'infl', icon: '💐', zh: '花序', en: 'Inflorescence' },
  { key: 'flower', icon: '🌸', zh: '花朵近鏡', en: 'Flower' },
  { key: 'fruit', icon: '🍒', zh: '果實種子', en: 'Fruit / Seed' },
];

export const state = {
  ready: false,
  meta: null,
  families: [],
  genera: [],
  species: [],
  famById: new Map(),
  genById: new Map(),
  spById: new Map(),

  organs: [],
  groups: [],
  traits: [],
  indumentum: [],
  traitById: new Map(),

  // Lazy-loaded detail caches
  familiesDetail: null,
  generaDetail: null,
  topKeys: null,
  familyGuides: null,
  apg4Map: null,
  botanicalDict: null,
  dictByKey: null,
  latinDict: null,
  latinByKey: null,
  flowerLoreBySci: null,
  flowerLoreByGenus: null,
  biblePlants: null,
  bibleBySpecies: null,
  bibleByGenus: null,
  botanyCourse: null,
  botanyFernsImgs: null,
  floralDiagrams: null,
  floralImgs: null,
  hkNaturalist: null,
  hkClassics: null,
  kubitzki: null,
  hkOutdoor: null,
  hkHabitat: null,
  mabberley: null,
  mabByKey: null,
  mabAuthorByKey: null,
  mabAbbrevByKey: null,
  vaultUnlocked: false,
  vaultKfbg: null,
  vaultHkTrees: null,
  vaultCnFlora: null,
  vaultTwFerns: null,
  twFernDrawings: null,
  vaultHkInsects: null,
  hkInsectHostMap: null,
  hkInsectSearchIdx: null,
  vaultStats: null,
  speciesChunks: new Map(),

  // User preferences & personal data
  prefs: {
    theme: 'light',
    s2t: true,            // Default ON: read FOSZ in HK Traditional Chinese
    hkOnly: true,         // Default ON: Hong Kong plants primary
    browseSort: 'phylo',  // v3.21.0: 'phylo' (GBIF × APG IV / PPG I) | 'alpha' (A-Z) | 'count'
    compareLayout: 'side',// 'side' | 'stack' | 'en' | 'zh'
    compareMode: 'organ', // 'organ' (CUHK Factsheet style) | 'full'
    swapCols: false,
    highlightTraits: true,
    tapDict: false,        // Tap English word in FOHK descriptions to look up in botanical dictionary
    glossaryMask: 'none', // 'none' | 'en' | 'zh'
    familyCardTab: 'mnemonic', // 'mnemonic' | 'auto'
    keyViewMode: 'stepper',    // 'stepper' | 'table'
    keyLangMode: 'both',       // 'both' | 'en' | 'zh'
    compareDetailLang: 'both', // 'both' | 'zh' | 'en'
    collapsedSections: {},     // { sectionKey: true } — default expanded (false)
    mapLayers: { sightings: true }, // v3.14.0: All 29 gov layers default OFF; user toggles persisted
    offlinePack: { version: '', at: 0, total: 0 },
  },
  bookmarks: {},          // { 'species:S_HK_7924': { rank, id, ts } }
  seen: {},               // { 'S_HK_7924': { date, note } }
  known: {},              // { 'S_HK_7924': { date } } — 「🎓 認得」標記
  notes: {},              // { 'species:S_HK_7924': 'my study notes' }
  tags: {},               // { 'species:S_HK_7924': ['紅樹林', '海邊必認'] }
  photoLog: {},           // { 'species:S_HK_7924': { shots: ['whole',...], traits: ['leafMargin:Entire 全緣',...], updatedAt } }
  botanyRead: {},         // { 'ch01_s1': { ts } } — Botany for Gardeners reading progress
  compareList: [],        // up to 3 species IDs for side-by-side field comparison
  sightings: [],          // Loaded from IndexedDB: [{ id, taxonId, rank, sci, zh, lat, lng, place, date, note, photos: [dataUrl], shots: [], traits: [] }]
  fieldNotes: [],         // Loaded from IndexedDB v2: [{ id, title, category, tags, content, photos, pinned, createdAt, updatedAt }]
  trips: [],              // Loaded from IndexedDB v3 (v3.22.0): [{ id, date, title, location, companions, weather, notes, isActive, items: [...] }]
};

// ---------------- Utility Helpers ----------------
export function esc(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function fmtZh(text) {
  if (!text) return '';
  return state.prefs.s2t ? toTraditional(text) : text;
}

export function taxonDisplayZh(item) {
  if (!item) return '';
  if (item.zhHK) return item.zhHK;
  if (item.zhSZ) return fmtZh(item.zhSZ);
  if (item.zhTW) return item.zhTW;
  return '';
}

export function showToast(msg, ms = 2400) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove('show'), ms);
}

/** Build verified external authority deep-links for a Hong Kong taxon (zero guessed 404s). */
export function buildExternalLinks(rank, detail) {
  const links = [];
  const shortSci = (detail.sciShort || detail.sci || '').trim();
  const encSci = encodeURIComponent(shortSci);

  // 1. HK Herbarium (exact official page using CSV FID/GID/SID!)
  if (detail.fohkId) {
    links.push({
      label: '香港植物標本室',
      url: `https://www.herbarium.gov.hk/tc/hk-plant-database/plant-detail/index.html?pType=${rank}&oID=${encodeURIComponent(detail.fohkId)}`,
    });
  } else {
    links.push({
      label: '香港植物標本室搜尋',
      url: `https://www.herbarium.gov.hk/tc/hk-plant-database/search-result/index.html?quick_search=${encSci}`,
    });
  }

  // 2. CUHK Shiu-Ying Hu Herbarium (verified live sitemap URL or direct collections search — zero 404s!)
  if (rank === 'species' && detail.cuhkUrl) {
    const kindLabels = {
      pro: '中大胡秀英 Factsheet Pro',
      std: '中大胡秀英 Factsheet',
      lcf: '中大胡秀英 LCF 專頁',
      sci: '中大胡秀英植物繪圖',
    };
    links.push({
      label: kindLabels[detail.cuhkKind] || '中大胡秀英專頁',
      url: detail.cuhkUrl,
      verified: true,
    });
  } else {
    links.push({
      label: '搜尋中大胡秀英標本館',
      url: `https://syhuherbarium.sls.cuhk.edu.hk/collections/?s=${encSci}`,
    });
  }

  // 3. HKCWW 柴娃娃植物網 (native direct database query endpoint — no broken Google wrapper!)
  links.push({
    label: '柴娃娃植物網 HKCWW',
    url: `https://hkcww.org/hkplant/readdb_photo_v7.php?f1=${encSci}&f2=any&f2b=apg&f3=any&f4=any&f5=any&f6=any&f7=any&f8=any&f8a=any&f9=any&f10=10&f11=any`,
  });

  // 4. iPlant 中國植物智 (FOC / FRPS)
  links.push({
    label: '中國植物智 iPlant (FOC)',
    url: `https://www.iplant.cn/info/${encSci}?t=focn`,
  });

  return links;
}

export function isSectionCollapsed(key) {
  return !!(state.prefs.collapsedSections && state.prefs.collapsedSections[key]);
}

export function toggleSectionCollapsed(key) {
  if (!state.prefs.collapsedSections) state.prefs.collapsedSections = {};
  const next = !state.prefs.collapsedSections[key];
  if (next) state.prefs.collapsedSections[key] = true;
  else delete state.prefs.collapsedSections[key];
  saveLocal();
  return next;
}

export function setManySectionsCollapsed(keys, collapsed) {
  if (!state.prefs.collapsedSections) state.prefs.collapsedSections = {};
  for (const k of keys) {
    if (collapsed) state.prefs.collapsedSections[k] = true;
    else delete state.prefs.collapsedSections[k];
  }
  saveLocal();
}

// ---------------- LocalStorage Persistence ----------------
function loadLocal() {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return;
    const saved = JSON.parse(raw);
    if (saved.prefs) Object.assign(state.prefs, saved.prefs);
    if (saved.bookmarks) state.bookmarks = saved.bookmarks;
    if (saved.seen) state.seen = saved.seen;
    if (saved.known) state.known = saved.known;
    if (saved.notes) state.notes = saved.notes;
    if (saved.tags) state.tags = saved.tags;
    if (saved.photoLog) state.photoLog = saved.photoLog;
    if (saved.botanyRead) state.botanyRead = saved.botanyRead;
  } catch (_) {}
}

export function saveLocal() {
  try {
    localStorage.setItem(
      LS_KEY,
      JSON.stringify({
        prefs: state.prefs,
        bookmarks: state.bookmarks,
        seen: state.seen,
        known: state.known,
        notes: state.notes,
        tags: state.tags,
        photoLog: state.photoLog,
        botanyRead: state.botanyRead,
      })
    );
  } catch (_) {}
}

export function applyTheme() {
  document.documentElement.dataset.theme = state.prefs.theme === 'dark' ? 'dark' : 'light';
  const s2tBtn = document.getElementById('btn-s2t-global');
  if (s2tBtn) {
    s2tBtn.classList.toggle('active', !!state.prefs.s2t);
    s2tBtn.textContent = state.prefs.s2t ? '繁' : '简';
    s2tBtn.title = state.prefs.s2t ? '目前：深圳植物誌自動轉繁體（按此切換原裝簡體）' : '目前：顯示原裝簡體（按此切換簡轉繁）';
  }
}

export function toggleBookmark(rank, id) {
  const key = `${rank}:${id}`;
  if (state.bookmarks[key]) {
    delete state.bookmarks[key];
    saveLocal();
    showToast('已取消收藏');
    return false;
  }
  state.bookmarks[key] = { rank, id, ts: Date.now() };
  saveLocal();
  showToast('已加入收藏清單');
  return true;
}

export function isBookmarked(rank, id) {
  return !!state.bookmarks[`${rank}:${id}`];
}

export function toggleSeen(spId) {
  if (state.seen[spId]) {
    delete state.seen[spId];
    saveLocal();
    showToast('已取消「已見過」標記');
    return false;
  }
  state.seen[spId] = { date: new Date().toISOString().slice(0, 10) };
  saveLocal();
  showToast('已標記為行山見過！');
  return true;
}

export function isSeen(spId) {
  return !!state.seen[spId];
}

export function toggleKnown(spId) {
  if (state.known[spId]) {
    delete state.known[spId];
    saveLocal();
    showToast('已取消「🎓 認得」標記');
    return false;
  }
  state.known[spId] = { date: new Date().toISOString().slice(0, 10) };
  saveLocal();
  showToast('🎓 已標記為「認得」此植物！');
  return true;
}

export function isKnown(spId) {
  return !!state.known[spId];
}

export function isBotanyRead(secId) {
  return !!state.botanyRead[secId];
}

export function toggleBotanyRead(secId) {
  if (!secId) return false;
  if (state.botanyRead[secId]) {
    delete state.botanyRead[secId];
    saveLocal();
    return false;
  }
  state.botanyRead[secId] = { ts: Date.now() };
  saveLocal();
  return true;
}

export function saveTaxonNote(rank, id, text) {
  const key = `${rank}:${id}`;
  const clean = (text || '').trim();
  if (!clean) delete state.notes[key];
  else state.notes[key] = clean;
  saveLocal();
}

export function getTaxonNote(rank, id) {
  return state.notes[`${rank}:${id}`] || '';
}

// ---------------- Custom Personal Plant Tags (v3.1.0) ----------------
export function normalizeTag(raw) {
  return String(raw || '')
    .trim()
    .replace(/^[#＃]+/, '')
    .replace(/\s+/g, ' ')
    .slice(0, 32);
}

export function getTaxonTags(rank, id) {
  return state.tags[`${rank}:${id}`] || [];
}

export function addTaxonTag(rank, id, rawTag) {
  const tag = normalizeTag(rawTag);
  if (!tag) return false;
  const key = `${rank}:${id}`;
  const cur = state.tags[key] || [];
  if (cur.includes(tag)) return false;
  state.tags[key] = [...cur, tag];
  saveLocal();
  return true;
}

export function removeTaxonTag(rank, id, rawTag) {
  const tag = normalizeTag(rawTag);
  const key = `${rank}:${id}`;
  const cur = state.tags[key] || [];
  if (!cur.includes(tag)) return false;
  const next = cur.filter((t) => t !== tag);
  if (next.length) state.tags[key] = next;
  else delete state.tags[key];
  saveLocal();
  return true;
}

export function toggleTaxonTag(rank, id, rawTag) {
  const tag = normalizeTag(rawTag);
  if (!tag) return false;
  const cur = getTaxonTags(rank, id);
  if (cur.includes(tag)) {
    removeTaxonTag(rank, id, tag);
    return false;
  }
  addTaxonTag(rank, id, tag);
  return true;
}

export function getAllTagStats() {
  const map = new Map();
  for (const [key, arr] of Object.entries(state.tags || {})) {
    if (!Array.isArray(arr) || !arr.length) continue;
    const [rank, id] = key.split(':');
    if (!rank || !id) continue;
    for (const raw of arr) {
      const tag = normalizeTag(raw);
      if (!tag) continue;
      if (!map.has(tag)) {
        map.set(tag, { tag, count: 0, speciesCount: 0, genusCount: 0, familyCount: 0, items: [] });
      }
      const rec = map.get(tag);
      rec.count++;
      if (rank === 'species') rec.speciesCount++;
      else if (rank === 'genus') rec.genusCount++;
      else if (rank === 'family') rec.familyCount++;
      rec.items.push({ rank, id });
    }
  }
  return Array.from(map.values()).sort((a, b) => b.count - a.count || a.tag.localeCompare(b.tag, 'zh-Hant'));
}

export function renameTag(oldRaw, newRaw) {
  const oldTag = normalizeTag(oldRaw);
  const newTag = normalizeTag(newRaw);
  if (!oldTag || !newTag || oldTag === newTag) return 0;
  let changed = 0;
  for (const [key, arr] of Object.entries(state.tags || {})) {
    if (!Array.isArray(arr) || !arr.includes(oldTag)) continue;
    const merged = Array.from(new Set(arr.map((t) => (t === oldTag ? newTag : t))));
    state.tags[key] = merged;
    changed++;
  }
  if (changed) saveLocal();
  return changed;
}

export function deleteTagEverywhere(rawTag) {
  const tag = normalizeTag(rawTag);
  if (!tag) return 0;
  let removed = 0;
  for (const [key, arr] of Object.entries(state.tags || {})) {
    if (!Array.isArray(arr) || !arr.includes(tag)) continue;
    const next = arr.filter((t) => t !== tag);
    if (next.length) state.tags[key] = next;
    else delete state.tags[key];
    removed++;
  }
  if (removed) saveLocal();
  return removed;
}

// ---------------- Photography Shot Checklist (Bidirectionally Linked with Sightings!) ----------------
export function getEffectivePhotoRecord(rank, id) {
  const key = `${rank}:${id}`;
  const direct = state.photoLog[key] || { shots: [], traits: [], updatedAt: 0 };
  const shotSet = new Set(direct.shots || []);
  const traitSet = new Set(direct.traits || []);
  const linkedSightings = state.sightings.filter((s) => s.taxonId === id && (s.rank || 'species') === rank);
  let latestTs = direct.updatedAt || 0;
  const photos = [];
  for (const sg of linkedSightings) {
    for (const sh of sg.shots || []) shotSet.add(sh);
    for (const tr of sg.traits || []) traitSet.add(tr);
    if (sg.ts && sg.ts > latestTs) latestTs = sg.ts;
    for (const ph of sg.photos || []) photos.push({ src: ph, place: sg.place, date: sg.date, sightingId: sg.id });
  }
  const shots = PHOTO_SHOTS.map((p) => p.key).filter((k) => shotSet.has(k));
  const missingShots = PHOTO_SHOTS.filter((p) => !shotSet.has(p.key));
  return {
    shots,
    traits: Array.from(traitSet),
    missingShots,
    photos,
    linkedSightings,
    updatedAt: latestTs,
    hasAny: shots.length > 0 || traitSet.size > 0 || photos.length > 0,
  };
}

export function togglePhotoShot(rank, id, shotKey) {
  const key = `${rank}:${id}`;
  const cur = state.photoLog[key] || { shots: [], traits: [], updatedAt: 0 };
  const set = new Set(cur.shots || []);
  let added = false;
  if (set.has(shotKey)) set.delete(shotKey);
  else {
    set.add(shotKey);
    added = true;
  }
  state.photoLog[key] = {
    shots: Array.from(set),
    traits: cur.traits || [],
    updatedAt: Date.now(),
  };
  if (added && rank === 'species' && !state.seen[id]) {
    state.seen[id] = { date: new Date().toISOString().slice(0, 10) };
  }
  saveLocal();
  return added;
}

export function togglePhotoTrait(rank, id, traitLabel) {
  const key = `${rank}:${id}`;
  const cur = state.photoLog[key] || { shots: [], traits: [], updatedAt: 0 };
  const set = new Set(cur.traits || []);
  let added = false;
  if (set.has(traitLabel)) set.delete(traitLabel);
  else {
    set.add(traitLabel);
    added = true;
  }
  state.photoLog[key] = {
    shots: cur.shots || [],
    traits: Array.from(set),
    updatedAt: Date.now(),
  };
  saveLocal();
  return added;
}

export function getAllPhotographedTaxonKeys() {
  const map = new Map();
  for (const key of Object.keys(state.photoLog)) {
    const [rank, id] = key.split(':');
    if (rank && id) map.set(key, { rank, id });
  }
  for (const sg of state.sightings) {
    if (!sg.taxonId) continue;
    const rank = sg.rank || 'species';
    if ((sg.photos && sg.photos.length) || (sg.shots && sg.shots.length) || (sg.traits && sg.traits.length)) {
      map.set(`${rank}:${sg.taxonId}`, { rank, id: sg.taxonId });
    }
  }
  return Array.from(map.values()).filter(({ rank, id }) => getEffectivePhotoRecord(rank, id).hasAny);
}

// ---------------- Side-by-Side Species Compare List (up to 3 HK species) ----------------
export function isInCompare(spId) {
  return state.compareList.includes(spId);
}

export function toggleCompare(spId) {
  if (state.compareList.includes(spId)) {
    state.compareList = state.compareList.filter((x) => x !== spId);
    showToast('已從對比清單移除');
  } else {
    if (state.compareList.length >= 3) {
      showToast('最多同時並排對比 3 種植物（請先移除其中一種）');
      return false;
    }
    state.compareList = [...state.compareList, spId];
    showToast(`已加入並排對比（${state.compareList.length}/3）`);
  }
  window.dispatchEvent(new CustomEvent('flora:compare-changed'));
  return true;
}

export function clearCompare() {
  state.compareList = [];
  window.dispatchEvent(new CustomEvent('flora:compare-changed'));
}

// ---------------- IndexedDB for Field Sightings & Photos ----------------
function openDb() {
  return new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    let settled = false;
    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        reject(new Error('IndexedDB open timeout'));
      }
    }, 1500);
    const req = indexedDB.open(IDB_NAME, IDB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(IDB_STORE)) {
        db.createObjectStore(IDB_STORE, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(IDB_NOTES_STORE)) {
        db.createObjectStore(IDB_NOTES_STORE, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(IDB_TRIPS_STORE)) {
        db.createObjectStore(IDB_TRIPS_STORE, { keyPath: 'id' });
      }
    };
    req.onsuccess = () => {
      if (!settled) { settled = true; clearTimeout(timer); resolve(req.result); }
    };
    req.onerror = () => {
      if (!settled) { settled = true; clearTimeout(timer); reject(req.error); }
    };
    req.onblocked = () => {
      if (!settled) { settled = true; clearTimeout(timer); reject(new Error('IndexedDB blocked')); }
    };
  });
}

export async function loadSightings() {
  try {
    const db = await openDb();
    const list = await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, 'readonly');
      const req = tx.objectStore(IDB_STORE).getAll();
      req.onsuccess = () => resolve(req.result || []);
      req.onerror = () => reject(req.error);
    });
    state.sightings = list.sort((a, b) => (b.ts || 0) - (a.ts || 0));
  } catch (_) {
    state.sightings = [];
  }
  return state.sightings;
}

export async function saveSighting(record) {
  const item = {
    id: record.id || `sight_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    taxonId: record.taxonId || '',
    rank: record.rank || 'species',
    sci: record.sci || '',
    zh: record.zh || '',
    lat: typeof record.lat === 'number' && !Number.isNaN(record.lat) ? record.lat : null,
    lng: typeof record.lng === 'number' && !Number.isNaN(record.lng) ? record.lng : null,
    place: (record.place || '').trim(),
    date: record.date || new Date().toISOString().slice(0, 10),
    note: (record.note || '').trim(),
    photos: Array.isArray(record.photos) ? record.photos : [],
    shots: Array.isArray(record.shots) ? record.shots : [],
    traits: Array.isArray(record.traits) ? record.traits : [],
    ts: record.ts || Date.now(),
  };

  // Auto-mark species as seen & sync tagged shots/traits into photoLog
  if (item.taxonId) {
    const rank = item.rank || 'species';
    if (rank === 'species' && !state.seen[item.taxonId]) {
      state.seen[item.taxonId] = { date: item.date };
    }
    if (item.shots.length || item.traits.length) {
      const pKey = `${rank}:${item.taxonId}`;
      const cur = state.photoLog[pKey] || { shots: [], traits: [], updatedAt: 0 };
      const sSet = new Set([...(cur.shots || []), ...item.shots]);
      const tSet = new Set([...(cur.traits || []), ...item.traits]);
      state.photoLog[pKey] = {
        shots: Array.from(sSet),
        traits: Array.from(tSet),
        updatedAt: Date.now(),
      };
    }
    saveLocal();
  }

  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, 'readwrite');
      tx.objectStore(IDB_STORE).put(item);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (e) {
    console.error('Failed saving sighting to IndexedDB:', e);
  }
  const idx = state.sightings.findIndex((s) => s.id === item.id);
  if (idx >= 0) state.sightings[idx] = item;
  else state.sightings.unshift(item);
  return item;
}

export async function deleteSighting(id) {
  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, 'readwrite');
      tx.objectStore(IDB_STORE).delete(id);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (_) {}
  state.sightings = state.sightings.filter((s) => s.id !== id);
}

export function getSightingsForTaxon(taxonId) {
  return state.sightings.filter((s) => s.taxonId === taxonId);
}

// ---------------- Generic Field Identification Notes (IndexedDB v2 + LS Fallback) ----------------
const LS_FIELD_NOTES_FALLBACK = 'hk_flora_field_notes_fallback_v1';

function sortFieldNotes(list) {
  return list.sort((a, b) => {
    if (!!b.pinned !== !!a.pinned) return b.pinned ? 1 : -1;
    return (b.updatedAt || b.createdAt || 0) - (a.updatedAt || a.createdAt || 0);
  });
}

export async function loadFieldNotes() {
  try {
    const db = await openDb();
    const list = await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_NOTES_STORE, 'readonly');
      const req = tx.objectStore(IDB_NOTES_STORE).getAll();
      req.onsuccess = () => resolve(req.result || []);
      req.onerror = () => reject(req.error);
    });
    state.fieldNotes = sortFieldNotes(list);
  } catch (_) {
    try {
      const raw = localStorage.getItem(LS_FIELD_NOTES_FALLBACK);
      state.fieldNotes = raw ? sortFieldNotes(JSON.parse(raw)) : [];
    } catch (__) {
      state.fieldNotes = [];
    }
  }
  return state.fieldNotes;
}

export async function saveFieldNote(record) {
  const now = Date.now();
  const cleanTags = Array.from(
    new Set((Array.isArray(record.tags) ? record.tags : []).map(normalizeTag).filter(Boolean))
  );
  const item = {
    id: record.id || `fnote_${now}_${Math.random().toString(36).slice(2, 7)}`,
    title: (record.title || '').trim() || '未命名野外筆記',
    category: (record.category || '辨識技巧').trim() || '辨識技巧',
    tags: cleanTags,
    content: (record.content || '').trim(),
    photos: Array.isArray(record.photos) ? record.photos : [],
    pinned: !!record.pinned,
    createdAt: record.createdAt || now,
    updatedAt: now,
  };

  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_NOTES_STORE, 'readwrite');
      tx.objectStore(IDB_NOTES_STORE).put(item);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (_) {
    // Fallback to localStorage (text-only safe copy if quota tight)
    try {
      const next = [...state.fieldNotes.filter((n) => n.id !== item.id), item];
      localStorage.setItem(LS_FIELD_NOTES_FALLBACK, JSON.stringify(next));
    } catch (__) {}
  }

  const idx = state.fieldNotes.findIndex((n) => n.id === item.id);
  if (idx >= 0) state.fieldNotes[idx] = item;
  else state.fieldNotes.unshift(item);
  sortFieldNotes(state.fieldNotes);
  return item;
}

export async function deleteFieldNote(id) {
  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_NOTES_STORE, 'readwrite');
      tx.objectStore(IDB_NOTES_STORE).delete(id);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (_) {}
  state.fieldNotes = state.fieldNotes.filter((n) => n.id !== id);
  try {
    if (localStorage.getItem(LS_FIELD_NOTES_FALLBACK)) {
      localStorage.setItem(LS_FIELD_NOTES_FALLBACK, JSON.stringify(state.fieldNotes));
    }
  } catch (_) {}
}

export async function togglePinFieldNote(id) {
  const cur = state.fieldNotes.find((n) => n.id === id);
  if (!cur) return false;
  await saveFieldNote({ ...cur, pinned: !cur.pinned });
  return !cur.pinned;
}

// ---------------- v3.22.0: Field Botany Trip Log (IndexedDB v3 + Portable JSON/MD/CSV + Lossless Merge) ----------------
function sortTrips(arr) {
  return arr.sort((a, b) => {
    if (!!a.isActive !== !!b.isActive) return a.isActive ? -1 : 1;
    const dc = String(b.date || '').localeCompare(String(a.date || ''));
    if (dc !== 0) return dc;
    return (b.updatedAt || b.createdAt || 0) - (a.updatedAt || a.createdAt || 0);
  });
}

function normalizeTripItem(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const spId = String(raw.spId || '').trim();
  const spObj = spId ? state.spById.get(spId) : null;
  const sci = String(raw.sci || (spObj ? (spObj.sShort || spObj.sci) : '') || '').trim();
  const zh = String(raw.zh || (spObj ? taxonDisplayZh(spObj) : '') || '').trim();
  if (!spId && !sci && !zh) return null;
  const validPheno = new Set(TRIP_PHENOLOGY.map((p) => p.key));
  const phenology = Array.from(
    new Set((Array.isArray(raw.phenology) ? raw.phenology : []).filter((k) => validPheno.has(k)))
  );
  return {
    spId,
    sci,
    zh,
    phenology,
    note: String(raw.note || '').trim(),
    observer: String(raw.observer || '').trim(),
    sightingId: String(raw.sightingId || '').trim(),
    addedAt: Number(raw.addedAt) || Date.now(),
  };
}

export function getTripItemKey(item) {
  if (!item) return '';
  if (item.spId) return `sp:${item.spId}`;
  const s = normalizeSearch(item.sci || '');
  if (s) return `sci:${s}`;
  return `zh:${normalizeSearch(item.zh || '')}`;
}

export const TRIP_TAG_SUGGESTIONS = [
  '賞樹',
  '賞蕨',
  '郊野公園',
  '濕地／紅樹林',
  '導賞／帶隊',
  '夜行',
  '香港島',
  '新界',
  '大嶼山',
];

export function normalizeTripTags(raw) {
  const arr = Array.isArray(raw)
    ? raw
    : String(raw || '').split(/[,，、;；\s]+/);
  const seen = new Set();
  const out = [];
  for (const part of arr) {
    const clean = String(part || '').trim().replace(/^#+/, '').trim();
    if (!clean) continue;
    const key = clean.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(clean);
  }
  return out;
}

export function getAllTripTagStats() {
  const counts = new Map();
  for (const t of state.trips || []) {
    for (const tag of t.tags || []) {
      counts.set(tag, (counts.get(tag) || 0) + 1);
    }
  }
  return Array.from(counts.entries())
    .map(([tag, count]) => ({ tag, count }))
    .sort((a, b) => (b.count - a.count) || a.tag.localeCompare(b.tag, 'zh-Hant'));
}

function normalizeTripRecord(record) {
  const now = Date.now();
  const rawItems = Array.isArray(record.items) ? record.items : [];
  const itemMap = new Map();
  for (const r of rawItems) {
    const it = normalizeTripItem(r);
    if (!it) continue;
    const k = getTripItemKey(it);
    if (k && !itemMap.has(k)) itemMap.set(k, it);
  }
  return {
    id: record.id || `trip_${now}_${Math.random().toString(36).slice(2, 7)}`,
    date: String(record.date || new Date().toISOString().slice(0, 10)).slice(0, 10),
    title: String(record.title || '').trim() || '未命名野外行程',
    location: String(record.location || '').trim(),
    companions: String(record.companions || '').trim(),
    weather: String(record.weather || '').trim(),
    notes: String(record.notes || '').trim(),
    tags: normalizeTripTags(record.tags),
    isActive: !!record.isActive,
    items: Array.from(itemMap.values()),
    createdAt: Number(record.createdAt) || now,
    updatedAt: Number(record.updatedAt) || now,
  };
}

function persistTripsFallback() {
  try {
    localStorage.setItem(LS_TRIPS_FALLBACK, JSON.stringify(state.trips));
  } catch (_) {}
}

export async function loadTrips() {
  try {
    const db = await openDb();
    const list = await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_TRIPS_STORE, 'readonly');
      const req = tx.objectStore(IDB_TRIPS_STORE).getAll();
      req.onsuccess = () => resolve(req.result || []);
      req.onerror = () => reject(req.error);
    });
    state.trips = sortTrips(list.map(normalizeTripRecord));
    if (!state.trips.length) {
      const raw = localStorage.getItem(LS_TRIPS_FALLBACK);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length) {
          state.trips = sortTrips(parsed.map(normalizeTripRecord));
        }
      }
    }
  } catch (_) {
    try {
      const raw = localStorage.getItem(LS_TRIPS_FALLBACK);
      state.trips = raw ? sortTrips(JSON.parse(raw).map(normalizeTripRecord)) : [];
    } catch (__) {
      state.trips = [];
    }
  }
  return state.trips;
}

export async function saveTrip(record) {
  const item = normalizeTripRecord({ ...record, updatedAt: Date.now() });
  // If marked active, clear isActive on all other trips cleanly
  if (item.isActive) {
    for (const t of state.trips) {
      if (t.id !== item.id && t.isActive) {
        t.isActive = false;
        try {
          const db = await openDb();
          await new Promise((resolve, reject) => {
            const tx = db.transaction(IDB_TRIPS_STORE, 'readwrite');
            tx.objectStore(IDB_TRIPS_STORE).put(t);
            tx.oncomplete = () => resolve();
            tx.onerror = () => reject(tx.error);
          });
        } catch (_) {}
      }
    }
  }

  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_TRIPS_STORE, 'readwrite');
      tx.objectStore(IDB_TRIPS_STORE).put(item);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (_) {}

  const idx = state.trips.findIndex((t) => t.id === item.id);
  if (idx >= 0) state.trips[idx] = item;
  else state.trips.unshift(item);
  sortTrips(state.trips);
  persistTripsFallback();
  return item;
}

export async function deleteTrip(id) {
  try {
    const db = await openDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_TRIPS_STORE, 'readwrite');
      tx.objectStore(IDB_TRIPS_STORE).delete(id);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch (_) {}
  state.trips = state.trips.filter((t) => t.id !== id);
  persistTripsFallback();
}

export async function setActiveTrip(id) {
  const target = state.trips.find((t) => t.id === id);
  if (!target) return null;
  return saveTrip({ ...target, isActive: !target.isActive });
}

export function getActiveTrip() {
  if (!state.trips.length) return null;
  return state.trips.find((t) => t.isActive) || state.trips[0];
}

export function getTripsForSpecies(spId) {
  if (!spId) return [];
  return state.trips.filter((t) => (t.items || []).some((it) => it.spId === spId));
}

export async function addSpeciesToTrip(tripId, entry, { markSeen = true } = {}) {
  const trip = state.trips.find((t) => t.id === tripId);
  if (!trip) return null;
  const norm = normalizeTripItem(entry);
  if (!norm) return null;
  const key = getTripItemKey(norm);
  const nextItems = [...(trip.items || [])];
  const existIdx = nextItems.findIndex((it) => getTripItemKey(it) === key);
  let added = false;
  if (existIdx >= 0) {
    const cur = nextItems[existIdx];
    nextItems[existIdx] = {
      ...cur,
      phenology: Array.from(new Set([...(cur.phenology || []), ...(norm.phenology || [])])),
      note: norm.note ? (cur.note && !cur.note.includes(norm.note) ? `${cur.note}；${norm.note}` : norm.note) : cur.note,
      observer: norm.observer || cur.observer,
      sightingId: norm.sightingId || cur.sightingId,
    };
  } else {
    nextItems.unshift(norm);
    added = true;
  }
  const saved = await saveTrip({ ...trip, items: nextItems });
  if (markSeen && norm.spId && !state.seen[norm.spId]) {
    state.seen[norm.spId] = { date: trip.date || new Date().toISOString().slice(0, 10) };
    saveLocal();
  }
  return { trip: saved, added };
}

export async function updateTripItem(tripId, itemKey, patch) {
  const trip = state.trips.find((t) => t.id === tripId);
  if (!trip) return null;
  const nextItems = (trip.items || []).map((it) => {
    if (getTripItemKey(it) !== itemKey) return it;
    return normalizeTripItem({ ...it, ...patch });
  }).filter(Boolean);
  return saveTrip({ ...trip, items: nextItems });
}

export async function removeSpeciesFromTrip(tripId, itemKey) {
  const trip = state.trips.find((t) => t.id === tripId);
  if (!trip) return null;
  const nextItems = (trip.items || []).filter((it) => getTripItemKey(it) !== itemKey && it.spId !== itemKey);
  return saveTrip({ ...trip, items: nextItems });
}

export async function syncSameDaySightingsToTrip(tripId) {
  const trip = state.trips.find((t) => t.id === tripId);
  if (!trip) return { added: 0, totalMatched: 0 };
  const sameDay = (state.sightings || []).filter((sg) => sg.date === trip.date && (sg.taxonId || sg.sci || sg.zh));
  let added = 0;
  const nextItems = [...(trip.items || [])];
  const existKeys = new Set(nextItems.map(getTripItemKey));
  for (const sg of sameDay) {
    const it = normalizeTripItem({
      spId: sg.rank === 'species' ? (sg.taxonId || '') : '',
      sci: sg.sci || '',
      zh: sg.zh || '',
      note: [sg.place ? `📍${sg.place}` : '', sg.note || ''].filter(Boolean).join(' · '),
      sightingId: sg.id,
      addedAt: sg.ts || Date.now(),
    });
    if (!it) continue;
    const k = getTripItemKey(it);
    if (!existKeys.has(k)) {
      existKeys.add(k);
      nextItems.unshift(it);
      added++;
      if (it.spId && !state.seen[it.spId]) {
        state.seen[it.spId] = { date: trip.date };
      }
    }
  }
  if (added > 0) {
    saveLocal();
    await saveTrip({ ...trip, items: nextItems });
  }
  return { added, totalMatched: sameDay.length };
}

function mergeDelimitedNames(a, b) {
  const parts = `${a || ''},${b || ''}`
    .split(/[,，、;；]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  return Array.from(new Set(parts)).join('、');
}

function mergeNotesSmart(noteA, obsA, noteB, obsB) {
  const a = String(noteA || '').trim();
  const b = String(noteB || '').trim();
  if (!a) return b;
  if (!b) return a;
  if (a.includes(b)) return a;
  if (b.includes(a)) return b;
  const tagB = obsB && obsB !== obsA ? `[${obsB}] ` : '';
  return `${a} ｜ ${tagB}${b}`;
}

function parseTripPayloadFromJson(jsonText) {
  const parsed = JSON.parse(jsonText);
  if (!parsed || typeof parsed !== 'object') throw new Error('無效的 JSON 檔案');
  if (parsed.app === 'hk-field-flora-trips' && Array.isArray(parsed.trips)) {
    return parsed.trips;
  }
  if (parsed.app === 'hk-field-flora' && Array.isArray(parsed.trips)) {
    return parsed.trips;
  }
  if (Array.isArray(parsed)) {
    return parsed;
  }
  if (parsed.title && Array.isArray(parsed.items)) {
    return [parsed];
  }
  throw new Error('檔案並非香港植物誌行程記錄 JSON 格式');
}

function findMatchingLocalTrip(incoming, localTrips) {
  const byId = localTrips.find((t) => t.id === incoming.id);
  if (byId) return byId;
  const inDate = String(incoming.date || '').slice(0, 10);
  const inTitle = normalizeSearch(incoming.title || '').replace(/\s+/g, '');
  if (!inDate || !inTitle) return null;
  return localTrips.find(
    (t) => String(t.date || '').slice(0, 10) === inDate
      && normalizeSearch(t.title || '').replace(/\s+/g, '') === inTitle
  ) || null;
}

export function previewImportTripsJson(jsonTextList, { mode = 'merge' } = {}) {
  const rawTrips = [];
  for (const txt of jsonTextList || []) {
    const arr = parseTripPayloadFromJson(txt);
    for (const r of arr) rawTrips.push(normalizeTripRecord(r));
  }
  const simLocal = state.trips.map((t) => ({ ...t, items: [...(t.items || [])] }));
  let newTrips = 0;
  let mergedTrips = 0;
  let addedPlants = 0;
  let updatedPlants = 0;
  const details = [];

  for (const inc of rawTrips) {
    const match = mode === 'merge' ? findMatchingLocalTrip(inc, simLocal) : null;
    if (match) {
      mergedTrips++;
      const existMap = new Map(match.items.map((it) => [getTripItemKey(it), it]));
      let addCnt = 0;
      let updCnt = 0;
      for (const it of inc.items) {
        const k = getTripItemKey(it);
        if (existMap.has(k)) {
          updCnt++;
        } else {
          existMap.set(k, it);
          match.items.push(it);
          addCnt++;
        }
      }
      addedPlants += addCnt;
      updatedPlants += updCnt;
      details.push({ action: 'merge', date: inc.date, title: inc.title, addCnt, updCnt, totalIn: inc.items.length });
    } else {
      newTrips++;
      addedPlants += inc.items.length;
      const copy = { ...inc, id: mode === 'new' ? `trip_new_${Math.random()}` : inc.id, items: [...inc.items] };
      simLocal.push(copy);
      details.push({ action: 'new', date: inc.date, title: inc.title, addCnt: inc.items.length, updCnt: 0, totalIn: inc.items.length });
    }
  }
  return { totalIncoming: rawTrips.length, newTrips, mergedTrips, addedPlants, updatedPlants, details };
}

export async function importTripsJson(jsonTextList, { mode = 'merge', autoMarkSeen = false } = {}) {
  const rawTrips = [];
  for (const txt of jsonTextList || []) {
    const arr = parseTripPayloadFromJson(txt);
    for (const r of arr) rawTrips.push(normalizeTripRecord(r));
  }
  let newTrips = 0;
  let mergedTrips = 0;
  let addedPlants = 0;
  let mergedPlants = 0;

  for (const inc of rawTrips) {
    const match = mode === 'merge' ? findMatchingLocalTrip(inc, state.trips) : null;
    if (match) {
      mergedTrips++;
      const mergedItems = [...(match.items || [])];
      const byKey = new Map(mergedItems.map((it, idx) => [getTripItemKey(it), idx]));
      for (const it of inc.items) {
        const k = getTripItemKey(it);
        if (byKey.has(k)) {
          const idx = byKey.get(k);
          const cur = mergedItems[idx];
          mergedItems[idx] = {
            ...cur,
            phenology: Array.from(new Set([...(cur.phenology || []), ...(it.phenology || [])])),
            observer: mergeDelimitedNames(cur.observer, it.observer),
            note: mergeNotesSmart(cur.note, cur.observer, it.note, it.observer),
            sightingId: cur.sightingId || it.sightingId,
          };
          mergedPlants++;
        } else {
          byKey.set(k, mergedItems.length);
          mergedItems.push(it);
          addedPlants++;
        }
        if (autoMarkSeen && it.spId && !state.seen[it.spId]) {
          state.seen[it.spId] = { date: inc.date || match.date };
        }
      }
      await saveTrip({
        ...match,
        location: match.location || inc.location,
        weather: match.weather || inc.weather,
        companions: mergeDelimitedNames(match.companions, inc.companions),
        notes: mergeNotesSmart(match.notes, '', inc.notes, inc.companions),
        tags: normalizeTripTags([...(match.tags || []), ...(inc.tags || [])]),
        items: mergedItems,
      });
    } else {
      newTrips++;
      const freshId = mode === 'new' || state.trips.some((t) => t.id === inc.id)
        ? `trip_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`
        : inc.id;
      addedPlants += inc.items.length;
      if (autoMarkSeen) {
        for (const it of inc.items) {
          if (it.spId && !state.seen[it.spId]) {
            state.seen[it.spId] = { date: inc.date };
          }
        }
      }
      await saveTrip({ ...inc, id: freshId, isActive: false });
    }
  }
  if (autoMarkSeen) saveLocal();
  return { totalIncoming: rawTrips.length, newTrips, mergedTrips, addedPlants, mergedPlants };
}

export function exportTripsJson(tripIds = null) {
  const idSet = Array.isArray(tripIds) && tripIds.length ? new Set(tripIds) : null;
  const list = idSet ? state.trips.filter((t) => idSet.has(t.id)) : state.trips;
  return JSON.stringify(
    {
      app: 'hk-field-flora-trips',
      schemaVersion: 1,
      exportedAt: new Date().toISOString(),
      tripCount: list.length,
      trips: list,
    },
    null,
    2
  );
}

export function exportTripMarkdown(tripsInput) {
  const list = Array.isArray(tripsInput) ? tripsInput : [tripsInput].filter(Boolean);
  const phenoLbl = (keys) => (keys || [])
    .map((k) => {
      const p = TRIP_PHENOLOGY.find((x) => x.key === k);
      return p ? `${p.icon}${p.zh}` : k;
    })
    .join(' ');
  const lines = [];
  for (const t of list) {
    lines.push(`# 🥾 ${t.title}（${t.date}）`);
    const meta = [
      t.location ? `**地點／路線**：${t.location}` : '',
      t.companions ? `**同行觀察者**：${t.companions}` : '',
      t.weather ? `**天氣／生境**：${t.weather}` : '',
      t.tags?.length ? `**標籤**：${t.tags.map((x) => `#${x}`).join(' ')}` : '',
      `**共記錄植物**：${(t.items || []).length} 種`,
    ].filter(Boolean);
    if (meta.length) lines.push(meta.join(' ｜ '));
    if (t.notes) lines.push('', `> ${t.notes.replace(/\n/g, '\n> ')}`);
    lines.push('');

    // Group observed species by phylogenetic Family order!
    const enriched = (t.items || []).map((it) => {
      const sp = it.spId ? state.spById.get(it.spId) : null;
      const fam = sp?.fid ? state.famById.get(sp.fid) : null;
      return {
        it,
        p: typeof sp?.p === 'number' ? sp.p : 89000,
        ordZh: sp?.ordZh || '',
        famZh: sp?.apgZh || (fam ? taxonDisplayZh(fam) : '') || '其他／自訂',
        famSci: sp?.apg || fam?.sci || '',
      };
    }).sort((a, b) => (a.p - b.p) || a.famSci.localeCompare(b.famSci, 'en') || (a.it.sci || '').localeCompare(b.it.sci || '', 'en'));

    let lastFam = '';
    for (const row of enriched) {
      const famHdr = row.famSci ? `${row.famZh} (${row.famSci})` : row.famZh;
      if (famHdr !== lastFam) {
        lastFam = famHdr;
        lines.push(`### 🌿 ${row.ordZh ? `${row.ordZh} · ` : ''}${famHdr}`);
      }
      const ph = phenoLbl(row.it.phenology);
      const tail = [
        ph ? `[${ph}]` : '',
        row.it.note ? row.it.note : '',
        row.it.observer ? `（記錄：${row.it.observer}）` : '',
      ].filter(Boolean).join(' — ');
      lines.push(`- **${row.it.zh || row.it.sci}** *${row.it.sci || ''}*${tail ? `：${tail}` : ''}`);
    }
    lines.push('', '---', '');
  }
  return lines.join('\n');
}

export function exportTripsCsv(tripsInput) {
  const list = Array.isArray(tripsInput) ? tripsInput : [tripsInput].filter(Boolean);
  const csvEsc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const headers = ['行程日期', '行程名稱', '地點／路線', '同行者', '行程標籤', '演化目', '科中文名', '科拉丁名', '植物中文名', '拉丁學名', '原生／外來', '物候狀態', '備註', '記錄人'];
  const rows = [headers.map(csvEsc).join(',')];
  for (const t of list) {
    for (const it of t.items || []) {
      const sp = it.spId ? state.spById.get(it.spId) : null;
      const fam = sp?.fid ? state.famById.get(sp.fid) : null;
      const ph = (it.phenology || [])
        .map((k) => TRIP_PHENOLOGY.find((x) => x.key === k)?.zh || k)
        .join('、');
      rows.push([
        t.date,
        t.title,
        t.location,
        t.companions,
        (t.tags || []).join('、'),
        sp?.ordZh ? `${sp.ordZh} (${sp.ord || ''})` : '',
        sp?.apgZh || (fam ? taxonDisplayZh(fam) : ''),
        sp?.apg || fam?.sci || '',
        it.zh || (sp ? taxonDisplayZh(sp) : ''),
        it.sci || sp?.sShort || sp?.sci || '',
        sp?.nat || '',
        ph,
        it.note || '',
        it.observer || '',
      ].map(csvEsc).join(','));
    }
  }
  return '\uFEFF' + rows.join('\r\n');
}

export function exportUserBackup(includePhotos = true) {
  const sightingsExport = state.sightings.map((s) => ({
    ...s,
    photos: includePhotos ? s.photos : [],
  }));
  const fieldNotesExport = state.fieldNotes.map((n) => ({
    ...n,
    photos: includePhotos ? n.photos : [],
  }));
  return JSON.stringify(
    {
      app: 'hk-field-flora',
      exportedAt: new Date().toISOString(),
      bookmarks: state.bookmarks,
      seen: state.seen,
      known: state.known,
      notes: state.notes,
      tags: state.tags,
      photoLog: state.photoLog,
      botanyRead: state.botanyRead,
      sightings: sightingsExport,
      fieldNotes: fieldNotesExport,
      trips: state.trips,
    },
    null,
    2
  );
}

export async function importUserBackup(jsonText) {
  const parsed = JSON.parse(jsonText);
  if (!parsed || parsed.app !== 'hk-field-flora') {
    throw new Error('無效的備份檔格式');
  }
  if (parsed.bookmarks) Object.assign(state.bookmarks, parsed.bookmarks);
  if (parsed.seen) Object.assign(state.seen, parsed.seen);
  if (parsed.known) Object.assign(state.known, parsed.known);
  if (parsed.notes) Object.assign(state.notes, parsed.notes);
  if (parsed.tags) {
    for (const [k, arr] of Object.entries(parsed.tags)) {
      if (!Array.isArray(arr)) continue;
      state.tags[k] = Array.from(new Set([...(state.tags[k] || []), ...arr.map(normalizeTag).filter(Boolean)]));
    }
  }
  if (parsed.photoLog) Object.assign(state.photoLog, parsed.photoLog);
  if (parsed.botanyRead) Object.assign(state.botanyRead, parsed.botanyRead);
  saveLocal();
  if (Array.isArray(parsed.sightings)) {
    for (const s of parsed.sightings) {
      await saveSighting(s);
    }
  }
  if (Array.isArray(parsed.fieldNotes)) {
    for (const n of parsed.fieldNotes) {
      await saveFieldNote(n);
    }
  }
  if (Array.isArray(parsed.trips) && parsed.trips.length) {
    await importTripsJson([JSON.stringify({ app: 'hk-field-flora-trips', trips: parsed.trips })], { mode: 'merge' });
  }
}

// ---------------- Data Loading ----------------
export async function initStore() {
  loadLocal();
  applyTheme();

  const [meta, idx, traitsData, s2tData] = await Promise.all([
    fetch('./data/meta.json').then((r) => r.json()),
    fetch('./data/index.json').then((r) => r.json()),
    fetch('./data/traits.json').then((r) => r.json()),
    fetch('./data/s2t.json').then((r) => r.json()),
  ]);

  initS2T(s2tData);
  state.meta = meta;
  state.organs = traitsData.organs;
  state.groups = traitsData.groups;
  state.traits = traitsData.traits;
  state.indumentum = traitsData.indumentum;
  state.traitById = new Map();
  for (const t of [...state.traits, ...state.indumentum]) {
    state.traitById.set(t.id, t);
  }

  // Pre-build search keys (normalized Traditional->Simplified + lowercase, incl. APG IV / PPG I & GBIF Order!)
  state.families = idx.families.map((f) => ({
    ...f,
    _q: normalizeSearch(`${f.sci} ${f.zhHK} ${f.zhSZ} ${(f.apgList || []).join(' ')} ${(f.apgZhList || []).join(' ')} ${f.ord || ''} ${f.ordZh || ''} ${f.cladeZh || ''}`),
  }));
  state.genera = idx.genera.map((g) => ({
    ...g,
    _q: normalizeSearch(`${g.sci} ${g.zhHK} ${g.zhSZ} ${g.apg || ''} ${g.apgZh || ''} ${g.ord || ''} ${g.ordZh || ''}`),
  }));
  state.species = idx.species.map((s) => ({
    ...s,
    _q: normalizeSearch(`${s.sci} ${s.zhHK} ${s.zhSZ} ${s.en} ${s.apg || ''} ${s.apgZh || ''} ${s.ord || ''} ${s.ordZh || ''} ${(s.syns || []).join(' ')}`),
    _trSet: new Set(s.tr || []),
  }));

  state.famById = new Map(state.families.map((f) => [f.id, f]));
  state.genById = new Map(state.genera.map((g) => [g.id, g]));
  state.spById = new Map(state.species.map((s) => [s.id, s]));

  await Promise.all([loadSightings(), loadFieldNotes(), loadTrips()]);
  if (isVaultUnlocked()) {
    await loadAndApplyKfbgVault();
  }
  state.ready = true;
}

/**
 * Decrypt `vault_kfbg.enc` and merge all KFBG 2003 fern families/genera/species,
 * 58-couplet fern key, and 34 fern-specific traits cleanly into live in-memory state.
 */
export async function loadAndApplyKfbgVault() {
  if (state.vaultKfbg) {
    state.vaultUnlocked = true;
    return true;
  }
  const kfbg = await decryptVaultAsset('./data/vault_kfbg.enc');
  if (!kfbg) {
    state.vaultUnlocked = false;
    return false;
  }
  state.vaultKfbg = kfbg;
  state.vaultStats = kfbg.stats || null;
  state.vaultUnlocked = true;

  // 1. Merge Fern organ, groups, and 34 fern-specific traits
  const ft = kfbg.fernTraits;
  if (ft?.organ && !state.organs.some((o) => o.id === ft.organ.id)) {
    state.organs.push(ft.organ);
  }
  for (const g of ft?.groups || []) {
    if (!state.groups.some((x) => x.id === g.id)) state.groups.push(g);
  }
  for (const t of ft?.traits || []) {
    if (!state.traitById.has(t.id)) {
      state.traits.push(t);
      state.traitById.set(t.id, t);
    }
  }

  // 2. Merge KFBG fern families index (47 fams incl. F_monachosoraceae)
  for (const fRaw of kfbg.familiesIndex || []) {
    const prev = state.famById.get(fRaw.id);
    const merged = { ...(prev ? { p: prev.p, ord: prev.ord, ordZh: prev.ordZh, clade: prev.clade, cladeZh: prev.cladeZh } : {}), ...fRaw };
    const fObj = {
      ...merged,
      _q: normalizeSearch(`${merged.sci} ${merged.zhHK} ${merged.zhSZ} ${(merged.apgList || []).join(' ')} ${(merged.apgZhList || []).join(' ')} ${merged.ord || ''} ${merged.ordZh || ''} ${merged.cladeZh || ''}`),
    };
    const pos = state.families.findIndex((x) => x.id === fObj.id);
    if (pos >= 0) state.families[pos] = fObj;
    else state.families.push(fObj);
    state.famById.set(fObj.id, fObj);
  }

  // 3. Merge KFBG fern genera index (96 genera)
  for (const gRaw of kfbg.generaIndex || []) {
    const prev = state.genById.get(gRaw.id);
    const merged = { ...(prev ? { p: prev.p, ord: prev.ord, ordZh: prev.ordZh, clade: prev.clade, cladeZh: prev.cladeZh } : {}), ...gRaw };
    const gObj = {
      ...merged,
      _q: normalizeSearch(`${merged.sci} ${merged.zhHK} ${merged.zhSZ} ${merged.apg || ''} ${merged.apgZh || ''} ${merged.ord || ''} ${merged.ordZh || ''}`),
    };
    const pos = state.genera.findIndex((x) => x.id === gObj.id);
    if (pos >= 0) state.genera[pos] = gObj;
    else state.genera.push(gObj);
    state.genById.set(gObj.id, gObj);
  }

  // 4. Merge KFBG fern species index (220 matched FOHK + KFBG Excel species, incl. Taiwan names!)
  for (const sRaw of kfbg.speciesIndex || []) {
    const prev = state.spById.get(sRaw.id);
    const merged = { ...(prev ? { p: prev.p, ord: prev.ord, ordZh: prev.ordZh, clade: prev.clade, cladeZh: prev.cladeZh } : {}), ...sRaw };
    const sObj = {
      ...merged,
      _q: normalizeSearch(`${merged.sci} ${merged.zhHK} ${merged.zhSZ} ${merged.zhTW || ''} ${merged.en} ${merged.apg || ''} ${merged.apgZh || ''} ${merged.ord || ''} ${merged.ordZh || ''} ${(merged.syns || []).join(' ')}`),
      _trSet: new Set(merged.tr || []),
    };
    const pos = state.species.findIndex((x) => x.id === sObj.id);
    if (pos >= 0) state.species[pos] = sObj;
    else state.species.push(sObj);
    state.spById.set(sObj.id, sObj);
  }

  // 4B. Apply encrypted fern metadata (zhTW, twSci, kfbgNo, inKfbgExcel) onto ALL HK ferns (incl. non-KFBG FOHK ferns!)
  for (const [sid, fMeta] of Object.entries(kfbg.fernMetaById || {})) {
    const sp = state.spById.get(sid);
    if (!sp || !fMeta) continue;
    Object.assign(sp, fMeta);
    if (fMeta.zhTW) {
      sp._q = normalizeSearch(`${sp.sci} ${sp.zhHK} ${sp.zhSZ} ${sp.zhTW || ''} ${sp.en} ${sp.apg || ''} ${sp.apgZh || ''} ${sp.ord || ''} ${sp.ordZh || ''} ${(sp.syns || []).join(' ')}`);
    }
  }

  // 5. Merge fern_* trait IDs for the remaining non-KFBG FOHK ferns
  for (const [sid, tids] of Object.entries(kfbg.extraFernTraits || {})) {
    const sp = state.spById.get(sid);
    if (sp && Array.isArray(tids)) {
      const merged = Array.from(new Set([...(sp.tr || []), ...tids]));
      sp.tr = merged;
      sp._trSet = new Set(merged);
    }
  }

  // 5B. Decrypt & merge 《香港觀賞樹木彙編》 vault (vault_hktrees.enc)
  if (!state.vaultHkTrees) {
    try {
      const hkt = await decryptVaultAsset('./data/vault_hktrees.enc');
      if (hkt) {
        state.vaultHkTrees = hkt;
        // Tag matched existing species with hasHkTree & enrich search with HK viewing locations
        for (const [sid, card] of Object.entries(hkt.speciesOverlay || {})) {
          const sp = state.spById.get(sid);
          if (sp) {
            sp.hasHkTree = 1;
            const extraQ = `${card.zh || ''} ${(card.locations || []).join(' ')}`;
            if (extraQ.trim()) sp._q = `${sp._q} ${normalizeSearch(extraQ)}`;
          }
        }
        // Add ornamental tree species not in FOHK CSV into in-memory species list
        for (const sRaw of hkt.newSpeciesIndex || []) {
          if (state.spById.has(sRaw.id)) continue;
          const card = hkt.newSpeciesDetail?.[sRaw.id]?.hkTree;
          const sObj = {
            ...sRaw,
            _q: normalizeSearch(`${sRaw.sci} ${sRaw.zhHK} ${sRaw.apg || ''} ${sRaw.apgZh || ''} ${(card?.locations || []).join(' ')}`),
            _trSet: new Set(sRaw.tr || []),
          };
          state.species.push(sObj);
          state.spById.set(sObj.id, sObj);
          // Also attach to parent genus detail if already loaded
          if (sObj.gid && state.generaDetail?.[sObj.gid]) {
            const gList = state.generaDetail[sObj.gid].species || [];
            if (!gList.includes(sObj.id)) gList.push(sObj.id);
          }
        }
        // Merge 《香港有毒植物圖鑑》 (117 monographs: 115 plants + 2 HK poisonous fungi)
        const hkp = hkt.hkPoison;
        if (hkp) {
          for (const [sid, pCard] of Object.entries(hkp.speciesOverlay || {})) {
            const sp = state.spById.get(sid);
            if (sp) {
              sp.isPoison = 1;
              if (pCard.isFungus) sp.isFungus = 1;
              const toxTerms = (pCard.zhData?.toxicity || []).map((x) => x.v).join(' ');
              const extraQ = `${pCard.zh || ''} ${pCard.zhAliases || ''} ${pCard.enCommon || ''} ${pCard.zhData?.parts || ''} ${toxTerms.slice(0, 180)}`;
              if (extraQ.trim()) sp._q = `${sp._q} ${normalizeSearch(extraQ)}`;
            }
          }
          for (const sRaw of hkp.newSpeciesIndex || []) {
            if (state.spById.has(sRaw.id)) continue;
            const pCard = hkp.newSpeciesDetail?.[sRaw.id]?.hkPoison;
            const toxTerms = (pCard?.zhData?.toxicity || []).map((x) => x.v).join(' ');
            const sObj = {
              ...sRaw,
              _q: normalizeSearch(
                `${sRaw.sci} ${sRaw.zhHK} ${sRaw.en || ''} ${pCard?.zhAliases || ''} ${pCard?.enCommon || ''} ${sRaw.apg || ''} ${sRaw.apgZh || ''} ${toxTerms.slice(0, 180)}`
              ),
              _trSet: new Set(sRaw.tr || []),
            };
            state.species.push(sObj);
            state.spById.set(sObj.id, sObj);
            if (sObj.gid && state.generaDetail?.[sObj.gid]) {
              const gList = state.generaDetail[sObj.gid].species || [];
              if (!gList.includes(sObj.id)) gList.push(sObj.id);
            }
          }
        }
        // Merge 《香港中草藥》第 1–8 冊 (~800 HK medicinal herbs)
        const hkh = hkt.hkHerbs;
        if (hkh) {
          for (const [sid, hArr] of Object.entries(hkh.speciesOverlay || {})) {
            const sp = state.spById.get(sid);
            if (sp && Array.isArray(hArr) && hArr.length) {
              sp.isHerb = 1;
              const extraQ = hArr.map((h) => `${h.zh || ''} ${h.zhData?.aliases || ''} ${(h.zhData?.props || '').slice(0, 80)}`).join(' ');
              if (extraQ.trim()) sp._q = `${sp._q} ${normalizeSearch(extraQ)}`;
            }
          }
          for (const sRaw of hkh.newSpeciesIndex || []) {
            if (state.spById.has(sRaw.id)) continue;
            const hArr = hkh.newSpeciesDetail?.[sRaw.id]?.hkHerbs || [];
            const extraQ = hArr.map((h) => `${h.zh || ''} ${h.zhData?.aliases || ''} ${(h.zhData?.props || '').slice(0, 80)}`).join(' ');
            const sObj = {
              ...sRaw,
              _q: normalizeSearch(`${sRaw.sci} ${sRaw.zhHK} ${sRaw.apg || ''} ${sRaw.apgZh || ''} ${extraQ}`),
              _trSet: new Set(sRaw.tr || []),
            };
            state.species.push(sObj);
            state.spById.set(sObj.id, sObj);
            if (sObj.gid && state.generaDetail?.[sObj.gid]) {
              const gList = state.generaDetail[sObj.gid].species || [];
              if (!gList.includes(sObj.id)) gList.push(sObj.id);
            }
          }
        }
        // Merge 市政局《香港樹木彙編》(Thrower, ~340 HK trees + dedicated Bark descriptions!)
        const hko = hkt.hkOmnibus;
        if (hko) {
          for (const [sid, om] of Object.entries(hko.speciesOverlay || {})) {
            const sp = state.spById.get(sid);
            if (sp && om) {
              sp.hasOmnibus = 1;
              const extraQ = `${om.zh || ''} ${om.bark || ''}`;
              if (extraQ.trim()) sp._q = `${sp._q} ${normalizeSearch(extraQ)}`;
            }
          }
          for (const sRaw of hko.newSpeciesIndex || []) {
            if (state.spById.has(sRaw.id)) continue;
            const om = hko.newSpeciesDetail?.[sRaw.id]?.hkOmnibus;
            const sObj = {
              ...sRaw,
              hasOmnibus: 1,
              _q: normalizeSearch(`${sRaw.sci} ${sRaw.zhHK} ${om?.bark || ''}`),
              _trSet: new Set(sRaw.tr || []),
            };
            state.species.push(sObj);
            state.spById.set(sObj.id, sObj);
            if (sObj.gid && state.generaDetail?.[sObj.gid]) {
              const gList = state.generaDetail[sObj.gid].species || [];
              if (!gList.includes(sObj.id)) gList.push(sObj.id);
            }
          }
        }
      }
    } catch (_) {}
  }

  // 5C. Decrypt & merge 3 Chinese Vascular Plant Authorities vault (vault_cn_flora.enc)
  if (!state.vaultCnFlora) {
    try {
      const cnf = await decryptVaultAsset('./data/vault_cn_flora.enc');
      if (cnf) {
        state.vaultCnFlora = cnf;
        // Tag matched existing HK/SZ families & genera with hasCnFlora / hasCnKey
        for (const [fid, info] of Object.entries(cnf.familyInfo || {})) {
          const fam = state.famById.get(fid);
          if (fam) {
            fam.hasCnFlora = 1;
            if (info?.flora?.k) fam.hasCnKey = 1;
          }
        }
        for (const gid of Object.keys(cnf.genusInfo || {})) {
          const gen = state.genById.get(gid);
          if (gen) gen.hasCnFlora = 1;
        }
        // Merge China-only families (hk: 0, src: 'cn') into in-memory index
        for (const fRaw of cnf.newFamiliesIndex || []) {
          if (state.famById.has(fRaw.id)) continue;
          const fObj = {
            ...fRaw,
            hasCnKey: cnf.familyInfo?.[fRaw.id]?.flora?.k ? 1 : 0,
            _q: normalizeSearch(`${fRaw.sci} ${fRaw.zhHK || ''} ${fRaw.zhSZ || ''} ${(fRaw.apgList || []).join(' ')} ${(fRaw.apgZhList || []).join(' ')}`),
          };
          state.families.push(fObj);
          state.famById.set(fObj.id, fObj);
        }
        // Merge China-only genera (hk: 0, src: 'cn') into in-memory index
        for (const gRaw of cnf.newGeneraIndex || []) {
          if (state.genById.has(gRaw.id)) continue;
          const gObj = {
            ...gRaw,
            _q: normalizeSearch(`${gRaw.sci} ${gRaw.zhHK || ''} ${gRaw.zhSZ || ''} ${gRaw.apg || ''} ${gRaw.apgZh || ''}`),
          };
          state.genera.push(gObj);
          state.genById.set(gObj.id, gObj);
        }
        // If lazy detail caches are already in memory (mid-session unlock), attach new China-only details
        if (state.familiesDetail && cnf.newFamiliesDetail) {
          Object.assign(state.familiesDetail, cnf.newFamiliesDetail);
        }
        if (state.generaDetail && cnf.newGeneraDetail) {
          Object.assign(state.generaDetail, cnf.newGeneraDetail);
        }
      }
    } catch (_) {}
  }

  // 5D. Tag HK Classics (1861 Bentham, 1912 Dunn & Tutcher, 1978 Edie Ferns) onto in-memory index for instant #/browse filtering (v3.13.0)
  const clsIdx = kfbg.hkClassicsIndex;
  if (clsIdx) {
    const applyCls = (bookObj, flag) => {
      if (!bookObj) return;
      for (const fid of bookObj.f || []) {
        const f = state.famById.get(fid);
        if (f) { f[flag] = 1; f.clsAny = 1; }
      }
      for (const gid of bookObj.g || []) {
        const g = state.genById.get(gid);
        if (g) { g[flag] = 1; g.clsAny = 1; }
      }
      for (const sid of bookObj.s || []) {
        const s = state.spById.get(sid);
        if (s) { s[flag] = 1; s.clsAny = 1; }
      }
    };
    applyCls(clsIdx.bentham, 'cls1861');
    applyCls(clsIdx.kwangtung, 'cls1912');
    applyCls(clsIdx.edie, 'cls1978');
  }

  // 5E. Decrypt & merge Guo Cheng-Meng 《台灣蕨類圖鑑 1–2 冊》 (vault_tw_ferns.enc, v3.16.0)
  if (!state.vaultTwFerns) {
    try {
      const twf = await decryptVaultAsset('./data/vault_tw_ferns.enc');
      if (twf) {
        state.vaultTwFerns = twf;
        for (const [sid, card] of Object.entries(twf.speciesOverlay || {})) {
          const sp = state.spById.get(sid);
          if (sp && card) {
            sp.hasTwFern = 1;
            sp.twVol = card.vol || 1;
            if (card.redList) sp.twRedList = card.redList;
            if (!sp.zhTW && card.zhTW) sp.zhTW = card.zhTW;
            const ecoTxt = Object.values(card.eco || {}).join(' ');
            const extraQ = `${card.zhTW || ''} ${card.group || ''} ${ecoTxt}`;
            if (extraQ.trim()) sp._q = `${sp._q} ${normalizeSearch(extraQ)}`;
          }
        }
        for (const sRaw of twf.newSpeciesIndex || []) {
          if (state.spById.has(sRaw.id)) continue;
          const card = twf.newSpeciesDetail?.[sRaw.id]?.twFern;
          const ecoTxt = Object.values(card?.eco || {}).join(' ');
          const sObj = {
            ...sRaw,
            _q: normalizeSearch(`${sRaw.sci} ${sRaw.zhTW || ''} ${sRaw.apg || ''} ${sRaw.apgZh || ''} ${card?.group || ''} ${ecoTxt}`),
            _trSet: new Set(sRaw.tr || []),
          };
          state.species.push(sObj);
          state.spById.set(sObj.id, sObj);
          if (sObj.gid && state.generaDetail?.[sObj.gid]) {
            const gList = state.generaDetail[sObj.gid].species || [];
            if (!gList.includes(sObj.id)) gList.push(sObj.id);
          }
        }
      }
    } catch (_) {}
  }

  // 5F. Decrypt & merge AFCD 《香港昆蟲名錄（第二版，2025）》植物×昆蟲寄主與天敵鏈 (vault_hk_insects.enc, v3.18.0)
  if (!state.vaultHkInsects) {
    try {
      const ins = await decryptVaultAsset('./data/vault_hk_insects.enc');
      if (ins && Array.isArray(ins.insects)) {
        state.vaultHkInsects = ins;
        const hostMap = new Map();
        const ensureHost = (iid) => {
          let h = hostMap.get(iid);
          if (!h) {
            h = { spIds: [], genIds: [], stSpIds: [], stGenIds: [] };
            hostMap.set(iid, h);
          }
          return h;
        };

        for (const [sid, rec] of Object.entries(ins.speciesHosts || {})) {
          const sp = state.spById.get(sid);
          const liveIds = rec.h || [];
          const stPairs = rec.st || [];
          const uniq = new Set(liveIds);
          for (const [iid] of stPairs) uniq.add(iid);
          if (sp && uniq.size) {
            sp.hasInsect = uniq.size;
            if (rec.b) sp.hasButterfly = rec.b;
            const extraTag = rec.b ? ' 寄主植物 蝴蝶寄主' : ' 寄主植物';
            sp._q = `${sp._q} ${normalizeSearch(extraTag)}`;
          }
          for (const iid of liveIds) ensureHost(iid).spIds.push(sid);
          for (const [iid] of stPairs) ensureHost(iid).stSpIds.push(sid);
        }

        for (const [gid, rec] of Object.entries(ins.genusHosts || {})) {
          const gen = state.genById.get(gid);
          const liveIds = rec.sp || [];
          const stPairs = rec.st || [];
          const uniq = new Set(liveIds);
          for (const [iid] of stPairs) uniq.add(iid);
          if (gen && uniq.size) {
            gen.hasInsect = uniq.size;
            if (rec.b) gen.hasButterfly = rec.b;
            const extraTag = rec.b ? ' 寄主植物 蝴蝶寄主' : ' 寄主植物';
            gen._q = `${gen._q} ${normalizeSearch(extraTag)}`;
          }
          for (const iid of liveIds) ensureHost(iid).genIds.push(gid);
          for (const [iid] of stPairs) ensureHost(iid).stGenIds.push(gid);
        }

        state.hkInsectHostMap = hostMap;
        const ordMap = ins.orders || {};
        state.hkInsectSearchIdx = ins.insects.map((row, iid) => {
          const [sci, zh, en, ord, fam, famZh, bf] = row;
          const ordInfo = ordMap[ord] || ['', ''];
          const h = hostMap.get(iid);
          const spSet = new Set([...(h?.spIds || []), ...(h?.stSpIds || [])]);
          const genSet = new Set([...(h?.genIds || []), ...(h?.stGenIds || [])]);
          return {
            id: iid,
            sci,
            zh,
            en,
            ord,
            fam,
            famZh,
            bf: !!bf,
            hostSpCnt: spSet.size,
            hostGenCnt: genSet.size,
            totalHosts: spSet.size + genSet.size,
            _q: normalizeSearch(`${zh} ${sci} ${en} ${famZh} ${fam} ${ordInfo[0]} ${ordInfo[1]} ${bf ? '蝴蝶 butterfly' : ''}`),
          };
        });

        if (state.vaultStats && ins.stats) {
          state.vaultStats.hkInsectsSpecies = ins.stats.matchedSpecies || 0;
          state.vaultStats.hkInsectsGenera = ins.stats.matchedGenera || 0;
          state.vaultStats.hkInsectsButterflies = ins.stats.butterflyHostSpecies || 0;
          state.vaultStats.hkInsectsUnique = ins.stats.uniqueInsects || 0;
          state.vaultStats.hkInsectsUniqueBf = ins.stats.uniqueButterflies || 0;
          state.vaultStats.hkInsectsEnemies = ins.stats.uniqueEnemies || 0;
          state.vaultStats.hkInsectsStoredSpp = ins.stats.storedProductSpecies || 0;
        }
      }
    } catch (_) {}
  }

  // 6. Overlay already-loaded lazy caches if user unlocked mid-session
  if (state.familiesDetail && kfbg.familiesDetail) {
    Object.assign(state.familiesDetail, kfbg.familiesDetail);
  }
  if (state.generaDetail && kfbg.generaDetail) {
    Object.assign(state.generaDetail, kfbg.generaDetail);
  }
  if (state.topKeys && kfbg.fernTopKey) {
    state.topKeys.ferns = kfbg.fernTopKey;
  }
  if (state.familyGuides && kfbg.familyGuides) {
    Object.assign(state.familyGuides.families, kfbg.familyGuides.families || {});
    Object.assign(state.familyGuides.genera, kfbg.familyGuides.genera || {});
  }
  if (state.apg4Map && kfbg.apg4Rows?.length) {
    const existingIds = new Set(state.apg4Map.rows.map((r) => r.fid));
    for (const r of kfbg.apg4Rows) {
      if (!existingIds.has(r.fid)) state.apg4Map.rows.push(r);
    }
    state.apg4Map.totalFamilies = state.apg4Map.rows.length;
  }
  // Clear species chunks cache so KFBG details load cleanly via overlay
  state.speciesChunks.clear();
  return true;
}

export async function getFamilyDetail(id) {
  if (!state.familiesDetail) {
    state.familiesDetail = await fetch('./data/families.json').then((r) => r.json());
    if (state.vaultKfbg?.familiesDetail) {
      Object.assign(state.familiesDetail, state.vaultKfbg.familiesDetail);
    }
    if (state.vaultCnFlora?.newFamiliesDetail) {
      Object.assign(state.familiesDetail, state.vaultCnFlora.newFamiliesDetail);
    }
  }
  return state.familiesDetail[id] || state.vaultCnFlora?.newFamiliesDetail?.[id] || null;
}

export async function getGenusDetail(id) {
  if (!state.generaDetail) {
    state.generaDetail = await fetch('./data/genera.json').then((r) => r.json());
    if (state.vaultKfbg?.generaDetail) {
      Object.assign(state.generaDetail, state.vaultKfbg.generaDetail);
    }
    if (state.vaultCnFlora?.newGeneraDetail) {
      Object.assign(state.generaDetail, state.vaultCnFlora.newGeneraDetail);
    }
    if (state.vaultHkTrees?.newSpeciesIndex) {
      for (const sRaw of state.vaultHkTrees.newSpeciesIndex) {
        if (sRaw.gid && state.generaDetail[sRaw.gid]) {
          const arr = state.generaDetail[sRaw.gid].species || [];
          if (!arr.includes(sRaw.id)) arr.push(sRaw.id);
          state.generaDetail[sRaw.gid].species = arr;
        }
      }
    }
    for (const extraList of [
      state.vaultHkTrees?.hkPoison?.newSpeciesIndex,
      state.vaultHkTrees?.hkHerbs?.newSpeciesIndex,
      state.vaultHkTrees?.hkOmnibus?.newSpeciesIndex,
      state.vaultTwFerns?.newSpeciesIndex,
    ]) {
      for (const sRaw of extraList || []) {
        if (sRaw.gid && state.generaDetail[sRaw.gid]) {
          const arr = state.generaDetail[sRaw.gid].species || [];
          if (!arr.includes(sRaw.id)) arr.push(sRaw.id);
          state.generaDetail[sRaw.gid].species = arr;
        }
      }
    }
  }
  return state.generaDetail[id] || state.vaultCnFlora?.newGeneraDetail?.[id] || null;
}

export function getCnFloraInfo(rank, id) {
  if (!isVaultUnlocked() || !state.vaultCnFlora) return null;
  if (rank === 'family') return state.vaultCnFlora.familyInfo?.[id] || null;
  if (rank === 'genus') return state.vaultCnFlora.genusInfo?.[id] || null;
  return null;
}

export function getHkTreeGuide(rank, id) {
  if (!isVaultUnlocked() || !state.vaultHkTrees) return null;
  if (rank === 'family') return state.vaultHkTrees.familyGuides?.[id] || null;
  if (rank === 'genus') return state.vaultHkTrees.genusGuides?.[id] || null;
  if (rank === 'species') {
    return state.vaultHkTrees.speciesOverlay?.[id] || state.vaultHkTrees.newSpeciesDetail?.[id]?.hkTree || null;
  }
  return null;
}

export function getHkFunStories(rank, id) {
  if (!isVaultUnlocked() || !state.vaultHkTrees?.hkFun) return [];
  const hf = state.vaultHkTrees.hkFun;
  if (rank === 'species') return hf.species?.[id] || [];
  if (rank === 'genus') return hf.genera?.[id] || [];
  if (rank === 'family') return hf.families?.[id] || [];
  return [];
}

export function getHkPoisonInfo(spId) {
  if (!isVaultUnlocked() || !state.vaultHkTrees?.hkPoison) return null;
  const hkp = state.vaultHkTrees.hkPoison;
  const entry = hkp.speciesOverlay?.[spId] || hkp.newSpeciesDetail?.[spId]?.hkPoison || null;
  if (!entry) return null;
  return {
    entry,
    disclaimerZh: hkp.disclaimerZh || '',
    disclaimerEn: hkp.disclaimerEn || '',
  };
}

export function getHkHerbInfo(spId) {
  if (!isVaultUnlocked() || !state.vaultHkTrees?.hkHerbs) return null;
  const hkh = state.vaultHkTrees.hkHerbs;
  const entries = hkh.speciesOverlay?.[spId] || hkh.newSpeciesDetail?.[spId]?.hkHerbs || null;
  if (!entries || !entries.length) return null;
  return {
    entries,
    disclaimerZh: hkh.disclaimerZh || '',
    disclaimerEn: hkh.disclaimerEn || '',
  };
}

/** v3.12.0: Urban Council 《香港樹木彙編》(Thrower) tree + bark info */
export function getHkTreeOmnibus(spId) {
  if (!isVaultUnlocked() || !state.vaultHkTrees?.hkOmnibus) return null;
  const hko = state.vaultHkTrees.hkOmnibus;
  return hko.speciesOverlay?.[spId] || hko.newSpeciesDetail?.[spId]?.hkOmnibus || null;
}

/** v3.16.0: Guo Cheng-Meng 《台灣蕨類圖鑑 1–2 冊》 species or family overview */
export function getTwFernInfo(rank, id) {
  if (!isVaultUnlocked() || !state.vaultTwFerns || !id) return null;
  if (rank === 'family') return state.vaultTwFerns.familyGuides?.[id] || null;
  if (rank === 'species') {
    return state.vaultTwFerns.speciesOverlay?.[id] || state.vaultTwFerns.newSpeciesDetail?.[id]?.twFern || null;
  }
  return null;
}

let _twDrawingsPromise = null;
let _floralDiagPromise = null;
let _floralImgsPromise = null;

/** v3.21.0: Lazy-decrypt 《Floral Diagrams》(2nd Ed., 2022) structured 177-family index & floral formulas */
export async function getFloralDiagrams() {
  if (!isVaultUnlocked()) return null;
  if (state.floralDiagrams) return state.floralDiagrams;
  if (!_floralDiagPromise) {
    _floralDiagPromise = decryptVaultAsset('./data/vault_floral_diagrams.enc')
      .then((raw) => {
        if (!raw) return null;
        state.floralDiagrams = raw;
        return raw;
      })
      .catch(() => null)
      .finally(() => {
        _floralDiagPromise = null;
      });
  }
  return _floralDiagPromise;
}

/** v3.21.0: Lazy-decrypt compressed WebP floral diagram plate or Table 3.1 symbol key (vault_floral_imgs.enc) */
export async function getFloralDiagramImage(imgKey) {
  if (!isVaultUnlocked() || !imgKey) return '';
  if (!state.floralImgs) {
    if (!_floralImgsPromise) {
      _floralImgsPromise = decryptVaultAsset('./data/vault_floral_imgs.enc')
        .then((raw) => {
          state.floralImgs = raw?.images || {};
          return state.floralImgs;
        })
        .catch(() => ({}))
        .finally(() => {
          _floralImgsPromise = null;
        });
    }
    await _floralImgsPromise;
  }
  return state.floralImgs?.[imgKey] || '';
}

/** Format encoded floral formula text (preserving superior/inferior/half-inferior ovary styling) into safe HTML. */
export function formatFloralFormulaHtml(raw) {
  if (!raw) return '';
  let h = esc(String(raw));
  h = h.replace(/\[\[SUP:([^\]]+)\]\]/g, '<span class="fd-ovary-sup" title="上位子房 Superior ovary">$1</span>');
  h = h.replace(/\[\[INF:([^\]]+)\]\]/g, '<span class="fd-ovary-inf" title="下位子房 Inferior ovary">$1</span>');
  h = h.replace(/\[\[HALF:([^\]]+)\]\]/g, '<span class="fd-ovary-half" title="半下位子房 Half-inferior ovary">$1</span>');
  h = h.replace(/\^([0-9o°*∞−\-]+)/g, '<sup>$1</sup>');
  h = h.replace(/_([0-9o°∞]+)/g, '<sub>$1</sub>');
  return h;
}

/**
 * v3.21.0: 3-tier Floral Diagram resolver for Family / Genus / Species detail pages:
 *   1) Direct Species illustration (`matchLevel: 'species'`)
 *   2) Direct Genus illustration (`matchLevel: 'genus'`)
 *   3) Family / APG IV modern family reference (`matchLevel: 'family'`)
 */
export function resolveFloralDiagramForTaxon(rank, detail) {
  const fd = state.floralDiagrams;
  if (!fd || !detail) return null;
  const monos = fd.monographs || {};

  const collectFromRefs = (refs) => {
    const out = [];
    const monoSet = new Map();
    for (const ref of refs || []) {
      const m = monos[ref.mid];
      if (!m) continue;
      if (!monoSet.has(m.id)) monoSet.set(m.id, m);
      const dg = m.diagrams?.[ref.dIdx];
      if (dg) out.push({ monograph: m, diagram: dg });
    }
    return { items: out, monographs: Array.from(monoSet.values()) };
  };

  // Tier 1: Exact Species match
  if (rank === 'species') {
    const spRefs = fd.bySpId?.[detail.id];
    if (spRefs?.length) {
      const { items, monographs } = collectFromRefs(spRefs);
      if (items.length) {
        return {
          matchLevel: 'species',
          badge: '✨ 本種原書實繪花圖式',
          badgeCls: 'badge-native',
          defaultExpanded: true,
          matchedDiagrams: items,
          monographs,
          primaryMonograph: monographs[0],
          symbolTables: fd.symbolTables || {},
        };
      }
    }
  }

  // Tier 2: Direct Genus match (for Genus page OR Species's parent genus)
  const targetGid = rank === 'genus' ? detail.id : (rank === 'species' ? detail.genusId : '');
  if (targetGid && fd.byGenId?.[targetGid]?.length) {
    const { items, monographs } = collectFromRefs(fd.byGenId[targetGid]);
    if (items.length) {
      return {
        matchLevel: 'genus',
        badge: rank === 'genus' ? '🌿 本屬原書實繪花圖式' : '🌿 同屬代表花圖式',
        badgeCls: 'badge-both',
        defaultExpanded: true,
        matchedDiagrams: items,
        monographs,
        primaryMonograph: monographs[0],
        symbolTables: fd.symbolTables || {},
      };
    }
  }

  // Tier 3: Family match (direct fid OR APG IV modern family sci lookup!)
  const candMids = [];
  const addMids = (arr) => {
    for (const mid of arr || []) {
      if (monos[mid] && !candMids.includes(mid)) candMids.push(mid);
    }
  };
  const targetFid = rank === 'family' ? detail.id : (detail.familyId || '');
  // On Species/Genus pages, prefer the taxon's modern APG IV family first (handles split families cleanly!)
  if (rank !== 'family' && detail.apgFam) {
    addMids(fd.byFamSci?.[detail.apgFam.toLowerCase()]);
  }
  if (targetFid) addMids(fd.byFamId?.[targetFid]);
  if (rank === 'family') {
    if (detail.sci) addMids(fd.byFamSci?.[detail.sci.toLowerCase()]);
    for (const t of detail.apgTargets || []) {
      if (t.apgSci) addMids(fd.byFamSci?.[t.apgSci.toLowerCase()]);
    }
  } else {
    const famObj = state.famById.get(targetFid);
    if (famObj?.sci) addMids(fd.byFamSci?.[famObj.sci.toLowerCase()]);
  }

  if (!candMids.length) return null;
  const matchedMonos = candMids.map((mid) => monos[mid]).filter(Boolean);
  const allDiags = [];
  for (const m of matchedMonos) {
    for (const dg of m.diagrams || []) {
      allDiags.push({ monograph: m, diagram: dg });
    }
  }
  if (!allDiags.length && !matchedMonos.some((m) => m.generalFormula)) return null;

  return {
    matchLevel: 'family',
    badge: rank === 'family' ? '🌸 本科花圖式與花程式' : '🌸 本科代表花圖式與通式參考',
    badgeCls: 'badge-hk',
    defaultExpanded: rank === 'family',
    matchedDiagrams: allDiags,
    monographs: matchedMonos,
    primaryMonograph: matchedMonos[0],
    symbolTables: fd.symbolTables || {},
  };
}

/** v3.16.0: Lazy-decrypt crisp B&W botanical frond + sori line drawing (vault_tw_fern_drawings.enc) */
export async function getTwFernDrawing(drawKey) {
  if (!isVaultUnlocked() || !drawKey) return '';
  if (!state.twFernDrawings) {
    if (!_twDrawingsPromise) {
      _twDrawingsPromise = decryptVaultAsset('./data/vault_tw_fern_drawings.enc')
        .then((raw) => {
          state.twFernDrawings = raw?.drawings || {};
          return state.twFernDrawings;
        })
        .catch(() => ({}))
        .finally(() => {
          _twDrawingsPromise = null;
        });
    }
    await _twDrawingsPromise;
  }
  return state.twFernDrawings?.[drawKey] || '';
}

/** v3.18.0: AFCD Checklist of Insects of Hong Kong 2nd Ed. (2025) helpers */
export function getInsectById(iid) {
  if (!isVaultUnlocked() || !state.vaultHkInsects) return null;
  const row = state.vaultHkInsects.insects?.[iid];
  if (!row) return null;
  const [sci, zh, en, ord, fam, famZh, bf, auth, enemyIds] = row;
  const ordInfo = state.vaultHkInsects.orders?.[ord] || [ord || '', ord || ''];
  const enemiesArr = state.vaultHkInsects.enemies || [];
  const enemies = Array.isArray(enemyIds)
    ? enemyIds
        .map((eid) => {
          const er = enemiesArr[eid];
          if (!er) return null;
          const eOrd = state.vaultHkInsects.orders?.[er[3]] || [er[3] || '', er[3] || ''];
          return {
            id: eid,
            sci: er[0],
            zh: er[1],
            en: er[2],
            ord: er[3],
            ordEn: eOrd[0],
            ordZh: eOrd[1],
            fam: er[4],
            famZh: er[5],
          };
        })
        .filter(Boolean)
    : [];
  return {
    id: iid,
    sci,
    zh,
    en,
    ord,
    ordEn: ordInfo[0] || ord || '',
    ordZh: ordInfo[1] || ord || '',
    fam,
    famZh,
    bf: !!bf,
    auth: auth || '',
    enemies,
  };
}

export function getTaxonInsectInfo(rank, id) {
  if (!isVaultUnlocked() || !state.vaultHkInsects || !id) return null;
  const ins = state.vaultHkInsects;

  if (rank === 'species') {
    const rec = ins.speciesHosts?.[id] || null;
    const sp = state.spById.get(id);
    const gid = sp?.gid || '';
    const genRec = gid ? ins.genusHosts?.[gid] : null;
    const genObj = gid ? state.genById.get(gid) : null;
    const genUniq = new Set([...(genRec?.sp || []), ...((genRec?.st || []).map((x) => x[0]))]);
    if (!rec && !genUniq.size) return null;

    const live = (rec?.h || []).map((iid) => getInsectById(iid)).filter(Boolean);
    const stored = (rec?.st || [])
      .map(([iid, part]) => {
        const obj = getInsectById(iid);
        return obj ? { ...obj, part: part || '' } : null;
      })
      .filter(Boolean);
    const butterflies = live.filter((x) => x.bf);
    const uniqIds = new Set([...live.map((x) => x.id), ...stored.map((x) => x.id)]);
    return {
      rank: 'species',
      hasDirect: uniqIds.size > 0,
      totalDirect: uniqIds.size,
      live,
      butterflies,
      stored,
      genusId: gid,
      genusSci: genObj?.sci || '',
      genusZh: genObj ? taxonDisplayZh(genObj) : '',
      genusSpCount: genUniq.size,
      genusBfCount: genRec?.b || 0,
    };
  }

  if (rank === 'genus') {
    const rec = ins.genusHosts?.[id] || null;
    const childSps = state.species.filter((s) => s.gid === id && s.hasInsect);
    const childBfSps = childSps.filter((s) => s.hasButterfly);
    if (!rec && !childSps.length) return null;

    const live = (rec?.sp || []).map((iid) => getInsectById(iid)).filter(Boolean);
    const stored = (rec?.st || [])
      .map(([iid, part]) => {
        const obj = getInsectById(iid);
        return obj ? { ...obj, part: part || '' } : null;
      })
      .filter(Boolean);
    const butterflies = live.filter((x) => x.bf);
    const uniqIds = new Set([...live.map((x) => x.id), ...stored.map((x) => x.id)]);
    return {
      rank: 'genus',
      hasDirect: uniqIds.size > 0,
      totalDirect: uniqIds.size,
      live,
      butterflies,
      stored,
      childSpCount: childSps.length,
      childBfSpCount: childBfSps.length,
    };
  }

  return null;
}

export function searchInsects(query, limit = 14) {
  if (!isVaultUnlocked() || !state.hkInsectSearchIdx || !query) return [];
  const qNorm = normalizeSearch(query);
  const terms = qNorm.split(/\s+/).filter(Boolean);
  if (!terms.length) return [];
  // Require at least 2 chars for ASCII-only queries to avoid noisy single-letter matches
  if (terms.length === 1 && /^[a-z0-9]+$/i.test(terms[0]) && terms[0].length < 2) return [];

  const scored = [];
  for (const item of state.hkInsectSearchIdx) {
    if (!item.totalHosts) continue;
    if (!terms.every((t) => item._q.includes(t))) continue;
    let score = item.totalHosts;
    if (item.bf) score += 120;
    const zhNorm = normalizeSearch(item.zh || '');
    const sciNorm = (item.sci || '').toLowerCase();
    if (zhNorm === qNorm || sciNorm === qNorm) score += 2000;
    else if (zhNorm.startsWith(qNorm) || sciNorm.startsWith(qNorm)) score += 400;
    scored.push({ item, score });
  }
  scored.sort((a, b) => b.score - a.score || a.item.sci.localeCompare(b.item.sci));
  return scored.slice(0, limit).map((x) => x.item);
}

export function getInsectHostTaxa(iid) {
  if (!isVaultUnlocked() || !state.hkInsectHostMap) return { species: [], genera: [], stSpSet: new Set(), stGenSet: new Set() };
  const h = state.hkInsectHostMap.get(Number(iid));
  if (!h) return { species: [], genera: [], stSpSet: new Set(), stGenSet: new Set() };
  const spIdSet = new Set([...h.spIds, ...h.stSpIds]);
  const genIdSet = new Set([...h.genIds, ...h.stGenIds]);
  const species = [...spIdSet].map((sid) => state.spById.get(sid)).filter(Boolean);
  const genera = [...genIdSet].map((gid) => state.genById.get(gid)).filter(Boolean);
  species.sort((a, b) => (b.hk - a.hk) || (a.sci || '').localeCompare(b.sci || ''));
  genera.sort((a, b) => (b.hk - a.hk) || (a.sci || '').localeCompare(b.sci || ''));
  return {
    species,
    genera,
    stSpSet: new Set(h.stSpIds),
    stGenSet: new Set(h.stGenIds),
  };
}

/**
 * v3.12.0: Extract verbatim bark summary for Quick-ID & Side-by-Side Comparison (vault-gated).
 * Priority: 1) Urban Council 《香港樹木彙編》 dedicated bark text,
 *           2) FOHK/FOSZ/HKTrees verbatim bark sentence (never fabricated).
 */
export function getSpeciesBarkSummary(detail) {
  if (!isVaultUnlocked() || !detail) return '';
  const omni = getHkTreeOmnibus(detail.id);
  if (omni?.bark) return omni.bark;

  const stemZh = detail.fosz?.organs?.stem || '';
  if (stemZh && /(树皮|樹皮|外皮|皮孔|纵裂|縱裂|剥落|剝落|板根)/.test(stemZh)) {
    const sents = stemZh.split(/(?<=[。；;])/).filter((s) => /(树皮|樹皮|外皮|皮孔|纵裂|縱裂|剥落|剝落|板根)/.test(s));
    if (sents.length) return fmtZh(sents.join('').trim());
  }
  const stemEn = detail.fohk?.organs?.stem || detail.fohk?.organs?.habit || '';
  if (stemEn && /\bbark\b/i.test(stemEn)) {
    const sents = stemEn.split(/(?<=[.;])\s+/).filter((s) => /\bbark\b/i.test(s));
    if (sents.length) return sents.join(' ').trim();
  }
  return '';
}

let _hkClassicsPromise = null;

/** v3.12.0: Lazy-decrypt 3 Classic English HK Floras (Bentham 1861, Dunn & Tutcher 1912, Edie Ferns 1978) */
export async function getHkClassics() {
  if (!isVaultUnlocked()) return null;
  if (state.hkClassics) return state.hkClassics;
  if (!_hkClassicsPromise) {
    _hkClassicsPromise = decryptVaultAsset('./data/vault_hk_classics.enc')
      .then((raw) => {
        if (!raw) return null;
        state.hkClassics = raw;
        return raw;
      })
      .finally(() => {
        _hkClassicsPromise = null;
      });
  }
  return _hkClassicsPromise;
}

/** Lookup matched entries across Bentham (1861), Dunn & Tutcher (1912), and Edie Ferns (1978) for a taxon. */
export function lookupHkClassicsForTaxon(rank, id) {
  const cls = state.hkClassics;
  if (!cls || !id) return null;
  const bucket = rank === 'family' ? 'families' : (rank === 'genus' ? 'genera' : 'species');
  const edie = cls.edie1978?.[bucket]?.[id] || null;
  const kwangtung = cls.kwangtung1912?.[bucket]?.[id] || null;
  const bentham = cls.bentham1861?.[bucket]?.[id] || null;
  if (!edie && !kwangtung && !bentham) return null;
  return { edie, kwangtung, bentham };
}

let _kubitzkiPromise = null;

/** v3.13.0: Lazy-decrypt Kubitzki 15-Vol 《The Families and Genera of Vascular Plants》 (vault_kubitzki.enc) */
export async function getKubitzki() {
  if (!isVaultUnlocked()) return null;
  if (state.kubitzki) return state.kubitzki;
  if (!_kubitzkiPromise) {
    _kubitzkiPromise = decryptVaultAsset('./data/vault_kubitzki.enc')
      .then((raw) => {
        if (!raw) return null;
        state.kubitzki = raw;
        return raw;
      })
      .finally(() => {
        _kubitzkiPromise = null;
      });
  }
  return _kubitzkiPromise;
}

/** Lookup Kubitzki Vols. 1–15 entry for a Family or Genus (with volMeta). */
export function lookupKubitzkiForTaxon(rank, id) {
  const kb = state.kubitzki;
  if (!kb || !id) return null;
  const rec = rank === 'family' ? kb.families?.[id] : (rank === 'genus' ? kb.genera?.[id] : null);
  if (!rec) return null;
  const vm = kb.volMeta?.[String(rec.v)] || null;
  return { rec, volMeta: vm, source: kb.source || '' };
}

let _hkOutdoorPromise = null;
let _hkHabitatPromise = null;

/** v3.14.0: Lazy-decrypt 24 offline HK Outdoor, Trail, Tree Walk & OVT datasets (vault_hk_outdoor.enc) */
export async function getHkOutdoor() {
  if (!isVaultUnlocked()) return null;
  if (state.hkOutdoor) return state.hkOutdoor;
  if (!_hkOutdoorPromise) {
    _hkOutdoorPromise = decryptVaultAsset('./data/vault_hk_outdoor.enc')
      .then((raw) => {
        if (!raw) return null;
        state.hkOutdoor = raw;
        return raw;
      })
      .finally(() => {
        _hkOutdoorPromise = null;
      });
  }
  return _hkOutdoorPromise;
}

/** v3.14.0: On-demand lazy-decrypt offline Territory-wide Terrestrial Habitat Map (vault_hk_habitat.enc) */
export async function getHkHabitat() {
  if (!isVaultUnlocked()) return null;
  if (state.hkHabitat) return state.hkHabitat;
  if (!_hkHabitatPromise) {
    _hkHabitatPromise = decryptVaultAsset('./data/vault_hk_habitat.enc')
      .then((raw) => {
        if (!raw) return null;
        state.hkHabitat = raw;
        return raw;
      })
      .finally(() => {
        _hkHabitatPromise = null;
      });
  }
  return _hkHabitatPromise;
}

/** Instant 0-latency lookup of AFCD Tree Walk panels for a species (from vault_kfbg.enc). */
export function getTreeWalkPanelsForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return [];
  return state.vaultKfbg?.treeWalkBySp?.[spId] || [];
}

/** Instant 0-latency lookup of DEVB Old & Valuable Trees / Stonewall Trees for a species (from vault_kfbg.enc). */
export function getOvtTreesForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return [];
  return state.vaultKfbg?.ovtBySp?.[spId] || [];
}

/** v3.15.0: Instant lookup of DSD Eco-Rivers where this species was officially surveyed (26 rivers / 783 HK spp.). */
export function getEcoRiversForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return [];
  return state.vaultKfbg?.ecoRiverBySp?.[spId] || [];
}

/** v3.15.0: Instant lookup of offline DSD Trees (3,255 trees / 122 spp.) for a species. */
export function getDsdTreesForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return null;
  return state.vaultKfbg?.dsdTreeBySp?.[spId] || null;
}

/** v3.15.0: Instant lookup of offline CEDD Trees (73 trees / 27 spp.) for a species. */
export function getCeddTreesForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return null;
  return state.vaultKfbg?.ceddTreeBySp?.[spId] || null;
}

/** v3.19.0: Instant lookup of offline AFCD Other Country Park Sites Trees (3,563 trees / 203 spp.) for a species. */
export function getAfcdOtherTreesForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return null;
  return state.vaultKfbg?.afcdOtherTreeBySp?.[spId] || null;
}

/** v3.19.0: Instant lookup of offline Housing Authority Large Trees (4,371 trees / DBH>500mm / 82 spp.) for a species. */
export function getHaLargeTreesForSpecies(spId) {
  if (!isVaultUnlocked() || !spId) return null;
  return state.vaultKfbg?.haLargeTreeBySp?.[spId] || null;
}

let _treeLookupVer = -1;
let _treeSpByBi = new Map();
let _treeSpBySyn = new Map();
let _treeGenByLat = new Map();

function _normTreeBinomial(sci) {
  const s = String(sci || '').replace(/\([^)]*\)/g, ' ').replace(/^[×x]\s+/i, '').trim();
  const toks = s.match(/[A-Za-z][A-Za-z-]*/g) || [];
  if (toks.length >= 2) {
    const p1 = toks[1].toLowerCase();
    if (p1 === 'sp' || p1 === 'spp' || p1 === 'var' || p1 === 'subsp' || p1 === 'ssp' || p1 === 'cv') {
      return toks[0].toLowerCase();
    }
    return `${toks[0].toLowerCase()} ${p1}`;
  }
  return toks[0] ? toks[0].toLowerCase() : '';
}

function _ensureTreeLookup() {
  const ver = state.species.length * 10000 + state.genera.length;
  if (_treeLookupVer === ver && _treeSpByBi.size > 0) return;
  _treeLookupVer = ver;
  _treeSpByBi = new Map();
  _treeSpBySyn = new Map();
  _treeGenByLat = new Map();

  for (const s of state.species) {
    const bi = _normTreeBinomial(s.sShort || s.sci);
    if (bi && bi.includes(' ')) {
      const prev = _treeSpByBi.get(bi);
      if (!prev || (s.hk && !prev.hk)) _treeSpByBi.set(bi, s);
    }
    for (const syn of s.syns || []) {
      const sbi = _normTreeBinomial(syn);
      if (sbi && sbi.includes(' ') && !_treeSpBySyn.has(sbi)) {
        _treeSpBySyn.set(sbi, s);
      }
    }
  }
  for (const g of state.genera) {
    const lat = String(g.sci || '').trim().split(/\s+/)[0]?.toLowerCase();
    if (!lat) continue;
    const prev = _treeGenByLat.get(lat);
    if (!prev || (g.hk && !prev.hk)) _treeGenByLat.set(lat, g);
  }
}

/**
 * v3.19.1: Ultra-fast O(1) resolver mapping Latin tree species/genus names
 * (including ArchSD/AFCD "(syn. ...)" & "Genus spp.") to Hong Kong Chinese names!
 */
export function resolveTreeDisplayName(sciRaw, zhRaw = '') {
  _ensureTreeLookup();
  const sci = String(sciRaw || '').trim();
  const zhIn = String(zhRaw || '').trim();
  let sp = null;
  let gen = null;

  const bi = _normTreeBinomial(sci);
  if (bi && bi.includes(' ')) {
    sp = _treeSpByBi.get(bi) || _treeSpBySyn.get(bi) || null;
  }
  // Check parenthetical synonym like "Ficus virens (syn. Ficus virens var. sublanceolata)"
  if (!sp && sci.includes('(')) {
    const re = /\((?:syn\.?\s*)?([^)]+)\)/gi;
    let m;
    while ((m = re.exec(sci)) !== null) {
      const sbi = _normTreeBinomial(m[1]);
      if (sbi && sbi.includes(' ')) {
        sp = _treeSpByBi.get(sbi) || _treeSpBySyn.get(sbi) || null;
        if (sp) break;
      }
    }
  }
  if (!sp && zhIn && /[\u4e00-\u9fff]/.test(zhIn)) {
    const zhTokens = zhIn.split(/[、,，/；;\s（）()]+/).map((x) => x.trim()).filter((x) => x.length >= 2);
    for (const zt of zhTokens) {
      const hit = state.species.find((s) => s.hk && (s.zhHK === zt || (s.zhHK && s.zhHK.split(/[、,，/]+/).includes(zt))));
      if (hit) { sp = hit; break; }
    }
  }

  if (sp) {
    const zhFull = taxonDisplayZh(sp) || zhIn || sci;
    const zhShort = zhFull.split(/[、,，/；;（(]/)[0].trim() || zhFull;
    return { sp, gen: null, zhFull, zhShort, sci: sci || sp.sShort || sp.sci || '' };
  }

  // Genus fallback (e.g. "Eucalyptus spp.", "Ficus sp.", or non-HK species of a known genus)
  const gWord = bi ? bi.split(' ')[0] : '';
  if (gWord) {
    gen = _treeGenByLat.get(gWord) || null;
  }
  if (gen) {
    const gZh = taxonDisplayZh(gen);
    if (gZh) {
      const isGenusOnly = !bi.includes(' ') || /\bspp?\.?\b/i.test(sci);
      if (isGenusOnly) {
        return { sp: null, gen, zhFull: gZh, zhShort: gZh, sci };
      }
      if (zhIn && /[\u4e00-\u9fff]/.test(zhIn)) {
        const zhShort = zhIn.split(/[、,，/；;（(]/)[0].trim() || zhIn;
        return { sp: null, gen, zhFull: zhIn, zhShort, sci };
      }
      return { sp: null, gen, zhFull: `${gZh}（${sci}）`, zhShort: gZh, sci };
    }
  }

  const fallback = zhIn || sci;
  return { sp: null, gen: null, zhFull: fallback, zhShort: fallback, sci };
}

/** Match an arbitrary live tree's scientific or Chinese name to an HK Flora species record. */
export function matchSpeciesBySciOrZh(sciRaw, zhRaw) {
  return resolveTreeDisplayName(sciRaw, zhRaw).sp;
}

/** Haversine distance in meters between two WGS84 points. */
export function haversineMeters(lat1, lng1, lat2, lng2) {
  const R = 6371000;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLng = ((lng2 - lng1) * Math.PI) / 180;
  const a = Math.sin(dLat / 2) ** 2
    + Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

/**
 * Find the nearest official HK hiking trail, distance post, or country park to a GPS point
 * (used in Sighting Editor auto-suggest place name!).
 */
export async function findNearestOutdoorLandmark(lat, lng) {
  if (!isVaultUnlocked() || typeof lat !== 'number' || typeof lng !== 'number') return null;
  const od = await getHkOutdoor();
  if (!od) return null;

  let bestTrail = null;
  let bestTrailDist = 350; // within 350m
  for (const tr of od.polylines?.hiking_trails || []) {
    const bb = tr.bb;
    if (bb && (lat < bb[0] - 0.005 || lat > bb[2] + 0.005 || lng < bb[1] - 0.005 || lng > bb[3] + 0.005)) continue;
    for (const seg of tr.pts || []) {
      for (let i = 0; i < seg.length; i++) {
        const d = haversineMeters(lat, lng, seg[i][0], seg[i][1]);
        if (d < bestTrailDist) {
          bestTrailDist = d;
          bestTrail = tr;
        }
      }
    }
  }

  let bestPost = null;
  let bestPostDist = 250; // within 250m
  for (const dp of od.points?.distance_posts || []) {
    if (Math.abs(dp.lat - lat) > 0.004 || Math.abs(dp.lng - lng) > 0.004) continue;
    const d = haversineMeters(lat, lng, dp.lat, dp.lng);
    if (d < bestPostDist) {
      bestPostDist = d;
      bestPost = dp;
    }
  }

  let bestPark = null;
  let bestParkDist = 2500;
  for (const pk of [
    ...(od.points?.parks_lcsd || []),
    ...(od.points?.country_parks || []),
    ...(od.points?.dsd_eco_rivers || []),
    ...(od.points?.marine_parks || []),
  ]) {
    if (Math.abs(pk.lat - lat) > 0.03 || Math.abs(pk.lng - lng) > 0.03) continue;
    const d = haversineMeters(lat, lng, pk.lat, pk.lng);
    if (d < bestParkDist) {
      bestParkDist = d;
      bestPark = pk;
    }
  }

  if (!bestTrail && !bestPost && !bestPark) return null;
  const parts = [];
  if (bestTrail) parts.push(bestTrail.t);
  else if (bestPark) parts.push(bestPark.t);
  if (bestPost) parts.push(`標距柱 ${bestPost.t}`);
  return {
    suggestedPlace: parts.join(' · '),
    trail: bestTrail ? { name: bestTrail.t, dist: Math.round(bestTrailDist) } : null,
    post: bestPost ? { name: bestPost.t, dist: Math.round(bestPostDist) } : null,
    park: bestPark ? { name: bestPark.t, dist: Math.round(bestParkDist) } : null,
  };
}

export async function getTopKeys() {
  if (!state.topKeys) {
    state.topKeys = await fetch('./data/top_keys.json').then((r) => r.json());
    if (state.vaultKfbg?.fernTopKey) {
      state.topKeys.ferns = state.vaultKfbg.fernTopKey;
    }
  }
  return state.topKeys;
}

export async function getFamilyGuides() {
  if (!state.familyGuides) {
    state.familyGuides = await fetch('./data/family_guides.json').then((r) => r.json());
    if (state.vaultKfbg?.familyGuides) {
      Object.assign(state.familyGuides.families, state.vaultKfbg.familyGuides.families || {});
      Object.assign(state.familyGuides.genera, state.vaultKfbg.familyGuides.genera || {});
    }
  }
  return state.familyGuides;
}

export async function getApg4Map() {
  if (!state.apg4Map) {
    state.apg4Map = await fetch('./data/apg4_map.json').then((r) => r.json());
    if (state.vaultKfbg?.apg4Rows?.length) {
      const existingIds = new Set(state.apg4Map.rows.map((r) => r.fid));
      for (const r of state.vaultKfbg.apg4Rows) {
        if (!existingIds.has(r.fid)) state.apg4Map.rows.push(r);
      }
      state.apg4Map.totalFamilies = state.apg4Map.rows.length;
    }
  }
  return state.apg4Map;
}

export async function getBotanicalDict() {
  if (!isVaultUnlocked()) return null;
  if (!state.botanicalDict) {
    const raw = await decryptVaultAsset('./data/vault_en_dict.enc');
    if (!raw) return null;
    const byKey = new Map();
    const entries = (raw.entries || []).map((e) => {
      const k = e.t.toLowerCase();
      const rec = {
        ...e,
        _k: k,
        _q: `${k} ${(e.a || []).join(' ').toLowerCase()} ${normalizeSearch(e.zh || '')}`,
        _d: (e.defs || []).map((x) => x.d.toLowerCase()).join(' '),
      };
      if (!byKey.has(k)) byKey.set(k, rec);
      for (const al of e.a || []) {
        const ak = al.toLowerCase();
        if (ak && !byKey.has(ak)) byKey.set(ak, rec);
      }
      return rec;
    });
    state.botanicalDict = { ...raw, entries };
    state.dictByKey = byKey;
  }
  return state.botanicalDict;
}

/** Inflection-aware O(1) lookup for an English botanical word (e.g. stipules -> stipule, petioles -> petiole). */
export function lookupDictEntry(rawWord) {
  if (!state.dictByKey || !rawWord) return null;
  const w = String(rawWord).trim().toLowerCase().replace(/^[^a-z]+|[^a-z]+$/g, '');
  if (!w) return null;
  const map = state.dictByKey;
  if (map.has(w)) return map.get(w);

  // Common English & Latin botanical inflection fallbacks
  const cands = [];
  if (w.endsWith('ies') && w.length > 4) cands.push(w.slice(0, -3) + 'y');
  if (w.endsWith('ae') && w.length > 3) cands.push(w.slice(0, -1));
  if (w.endsWith('es') && w.length > 4) {
    cands.push(w.slice(0, -2));
    cands.push(w.slice(0, -1));
  }
  if (w.endsWith('s') && w.length > 3) cands.push(w.slice(0, -1));
  if (w.endsWith('i') && w.length > 3) cands.push(w.slice(0, -1) + 'us');
  if (w.endsWith('a') && w.length > 4) cands.push(w.slice(0, -1) + 'um');
  if (w.endsWith('ed') && w.length > 4) {
    cands.push(w.slice(0, -2));
    cands.push(w.slice(0, -1));
  }
  if (w.endsWith('ing') && w.length > 5) {
    cands.push(w.slice(0, -3));
    cands.push(w.slice(0, -3) + 'e');
  }
  if (w.endsWith('ly') && w.length > 4) {
    cands.push(w.slice(0, -2));
    if (w.endsWith('ally')) cands.push(w.slice(0, -2));
    if (w.endsWith('ily')) cands.push(w.slice(0, -3) + 'y');
  }
  if (w.includes('-')) cands.push(w.replace(/-/g, ' '));
  for (const c of cands) {
    if (map.has(c)) return map.get(c);
  }
  return null;
}

// ---------------- Botanical Latin Etymology & Flower Lore Engine (v3.4.0) ----------------
export async function getLatinDict() {
  if (!isVaultUnlocked()) return null;
  if (!state.latinDict) {
    const raw = await decryptVaultAsset('./data/vault_latin_dict.enc');
    if (!raw) return null;
    const byKey = new Map();
    const entries = (raw.entries || []).map((e) => {
      const k = e.t.toLowerCase();
      const rec = {
        ...e,
        _k: k,
        _q: `${k} ${(e.v || []).join(' ').toLowerCase()} ${(e.p || '').toLowerCase()}`,
        _d: (e.defs || []).map((x) => x.d.toLowerCase()).join(' '),
      };
      // Exact headword always takes priority over variant alias
      byKey.set(k, rec);
      return rec;
    });
    for (const rec of entries) {
      for (const v of rec.v || []) {
        const vk = v.toLowerCase();
        if (vk && !byKey.has(vk)) byKey.set(vk, rec);
      }
    }

    const loreBySci = new Map();
    const loreByGenus = new Map();
    const lore = (raw.lore || []).map((item) => {
      const sciL = (item.sci || '').toLowerCase().trim();
      const rec = {
        ...item,
        _k: sciL,
        _q: `${sciL} ${(item.cn || []).join(' ').toLowerCase()} ${(item.m || '').toLowerCase()} ${(item.f || '').toLowerCase()}`,
      };
      if (sciL && !loreBySci.has(sciL)) loreBySci.set(sciL, rec);
      const firstWord = sciL.split(/\s+/)[0];
      if (firstWord && firstWord.length >= 3) {
        if (!loreByGenus.has(firstWord)) loreByGenus.set(firstWord, []);
        loreByGenus.get(firstWord).push(rec);
      }
      return rec;
    });

    // Build A Dictionary of Bible Plants (87 entries) + attach matching HK/China Chinese taxon names for bilingual search
    const spByBi = new Map();
    for (const s of state.species) {
      const bi = (s.sShort || s.sci || '').trim().split(/\s+/).slice(0, 2).join(' ').toLowerCase();
      if (bi && (!spByBi.has(bi) || s.hk)) spByBi.set(bi, s);
    }
    const genByLow = new Map();
    for (const g of state.genera) {
      const gl = (g.sci || '').trim().split(/\s+/)[0].toLowerCase();
      if (gl && (!genByLow.has(gl) || g.hk)) genByLow.set(gl, g);
    }

    const bibleBySpecies = new Map();
    const bibleByGenus = new Map();
    const biblePlants = (raw.biblePlants || []).map((bp) => {
      const localLinks = [];
      const seenLink = new Set();
      const matchedGenSet = new Set();
      const zhNames = [];
      for (const spName of bp.sp || []) {
        const bi = spName.toLowerCase();
        const hitSp = spByBi.get(bi);
        if (hitSp && !seenLink.has(`s:${hitSp.id}`)) {
          seenLink.add(`s:${hitSp.id}`);
          matchedGenSet.add(bi.split(/\s+/)[0]);
          const zh = taxonDisplayZh(hitSp);
          if (zh) zhNames.push(zh);
          if (hitSp.zhSZ) zhNames.push(hitSp.zhSZ);
          localLinks.push({ rank: 'species', id: hitSp.id, zh: zh || hitSp.sShort, sci: hitSp.sShort || hitSp.sci, exact: true, hk: !!hitSp.hk });
        }
      }
      for (const gName of bp.gen || []) {
        const gl = gName.toLowerCase();
        const hitGen = genByLow.get(gl);
        if (hitGen && !seenLink.has(`g:${hitGen.id}`)) {
          const zh = taxonDisplayZh(hitGen);
          if (zh) zhNames.push(zh);
          if (hitGen.zhSZ) zhNames.push(hitGen.zhSZ);
          if (!matchedGenSet.has(gl)) {
            seenLink.add(`g:${hitGen.id}`);
            localLinks.push({ rank: 'genus', id: hitGen.id, zh: zh || hitGen.sci, sci: hitGen.sci, exact: false, hk: !!hitGen.hk });
          }
        }
      }
      localLinks.sort((a, b) => Number(b.exact) - Number(a.exact) || Number(b.hk) - Number(a.hk));

      const rec = {
        ...bp,
        _k: (bp.t || '').toLowerCase(),
        _localLinks: localLinks,
        _q: normalizeSearch(
          `${bp.t || ''} ${bp.sci || ''} ${(bp.sp || []).join(' ')} ${(bp.gen || []).join(' ')} ${(bp.bk || []).join(' ')} ${zhNames.join(' ')}`
        ),
        _d: `${(bp.q || '').toLowerCase()} ${(bp.d || '').toLowerCase()}`,
      };
      for (const spName of bp.sp || []) {
        const bi = spName.toLowerCase();
        if (!bibleBySpecies.has(bi)) bibleBySpecies.set(bi, []);
        if (!bibleBySpecies.get(bi).includes(rec)) bibleBySpecies.get(bi).push(rec);
      }
      for (const gName of bp.gen || []) {
        const gl = gName.toLowerCase();
        if (!bibleByGenus.has(gl)) bibleByGenus.set(gl, []);
        if (!bibleByGenus.get(gl).includes(rec)) bibleByGenus.get(gl).push(rec);
      }
      return rec;
    });

    state.latinDict = { ...raw, entries, lore, biblePlants };
    state.latinByKey = byKey;
    state.flowerLoreBySci = loreBySci;
    state.flowerLoreByGenus = loreByGenus;
    state.biblePlants = biblePlants;
    state.bibleBySpecies = bibleBySpecies;
    state.bibleByGenus = bibleByGenus;
  }
  return state.latinDict;
}

/** Match a Species, Genus, or Family against A Dictionary of Bible Plants (87 entries). */
export function lookupBiblePlants(rank, sciRaw, familyId = '') {
  if (!state.biblePlants) return [];
  const results = [];
  const seen = new Set();
  const push = (entry, matchType, matchLabel) => {
    if (!entry || seen.has(entry.id)) return;
    seen.add(entry.id);
    results.push({ entry, matchType, matchLabel });
  };

  const clean = (sciRaw || '').trim().replace(/^[×x]\s+/i, '');
  const toks = clean.split(/\s+/).filter(Boolean);
  const genus = (toks[0] || '').toLowerCase();

  if (rank === 'species') {
    const ep = toks[1] && /^[a-z][a-z-]+$/.test(toks[1]) ? toks[1].toLowerCase() : '';
    const bi = ep ? `${genus} ${ep}` : '';
    if (bi && state.bibleBySpecies?.has(bi)) {
      for (const bp of state.bibleBySpecies.get(bi)) push(bp, 'species', '精準對應本種');
    }
    if (genus && state.bibleByGenus?.has(genus)) {
      for (const bp of state.bibleByGenus.get(genus)) push(bp, 'genus', `同屬聖經植物 (${toks[0]})`);
    }
    return results;
  }

  if (rank === 'genus') {
    if (genus && state.bibleByGenus?.has(genus)) {
      for (const bp of state.bibleByGenus.get(genus)) push(bp, 'genus', '本屬收錄');
    }
    return results;
  }

  if (rank === 'family' && familyId) {
    for (const g of state.genera) {
      if (g.fid !== familyId) continue;
      const gl = (g.sci || '').trim().split(/\s+/)[0].toLowerCase();
      if (gl && state.bibleByGenus?.has(gl)) {
        for (const bp of state.bibleByGenus.get(gl)) {
          push(bp, 'family', `本科屬：${g.sci}`);
          if (results.length >= 8) return results;
        }
      }
    }
  }
  return results;
}

// ---------------- Botany for Gardeners (Brian Capon) Lazy Course Engine (v3.9.0) ----------------
export async function getBotanyCourse() {
  if (!isVaultUnlocked()) return null;
  if (!state.botanyCourse) {
    const raw = await decryptVaultAsset('./data/vault_botany.enc');
    if (!raw) return null;
    const flatSections = [];
    const secById = new Map();
    const bookMap = new Map();
    for (const part of raw.parts || []) {
      const bookId = part.bookId || 'capon';
      const bookTitle = part.bookTitle || 'Botany for Gardeners';
      const bookAuthor = part.bookAuthor || 'Brian Capon (Revised Ed., Timber Press, 2005)';
      const bookIcon = part.bookIcon || '📗';
      if (!bookMap.has(bookId)) {
        bookMap.set(bookId, { id: bookId, title: bookTitle, author: bookAuthor, icon: bookIcon, parts: [], sections: [] });
      }
      const bkObj = bookMap.get(bookId);
      bkObj.parts.push(part);
      for (const ch of part.chapters || []) {
        for (const sec of ch.sections || []) {
          const rec = {
            ...sec,
            bookId,
            bookTitle,
            bookAuthor,
            bookIcon,
            partId: part.id,
            partTitle: part.t,
            partSrc: part.src || '',
            chapterId: ch.id,
            chapterNum: ch.num,
            chapterTitle: ch.t,
            _q: `${sec.t || ''} ${ch.t || ''} ${part.t || ''} ${bookTitle} ${sec.d || ''}`.toLowerCase(),
          };
          flatSections.push(rec);
          bkObj.sections.push(rec);
          secById.set(rec.id, rec);
        }
      }
    }
    flatSections.forEach((sec, idx) => {
      sec._idx = idx;
      sec._prevId = idx > 0 ? flatSections[idx - 1].id : '';
      sec._nextId = idx < flatSections.length - 1 ? flatSections[idx + 1].id : '';
    });
    const glossary = (raw.glossary || []).map((g) => ({
      ...g,
      _k: (g.t || '').toLowerCase(),
      _q: `${(g.t || '').toLowerCase()} ${(g.d || '').toLowerCase()}`,
    }));
    state.botanyCourse = {
      ...raw,
      _books: Array.from(bookMap.values()),
      _flatSections: flatSections,
      _secById: secById,
      glossary,
    };
  }
  return state.botanyCourse;
}

let _botanyFernsImgsPromise = null;

/** v3.17.0: Lazy-decrypt compressed botanical plates & diagrams for Book #6 (Ferns: Lessons in Survival) */
export async function getBotanyFernsImage(imgKey) {
  if (!isVaultUnlocked() || !imgKey) return '';
  if (!state.botanyFernsImgs) {
    if (!_botanyFernsImgsPromise) {
      _botanyFernsImgsPromise = decryptVaultAsset('./data/vault_botany_ferns_imgs.enc')
        .then((raw) => {
          state.botanyFernsImgs = raw?.images || {};
          return state.botanyFernsImgs;
        })
        .catch(() => ({}))
        .finally(() => {
          _botanyFernsImgsPromise = null;
        });
    }
    await _botanyFernsImgsPromise;
  }
  return state.botanyFernsImgs?.[imgKey] || '';
}

// ---------------- The Hong Kong Naturalist (1930–1941) Lazy Archive Engine (v3.11.0) ----------------
let _hknatLoadPromise = null;

export async function getHkNaturalist() {
  if (!isVaultUnlocked()) return null;
  if (state.hkNaturalist) return state.hkNaturalist;
  if (!_hknatLoadPromise) {
    _hknatLoadPromise = decryptVaultAsset('./data/vault_hknat.enc')
      .then((raw) => {
        if (!raw) return null;
        const issues = raw.issues || [];
        const artById = new Map();
        const articles = (raw.articles || []).map((a, idx) => {
          const iss = issues[a.ii] || {};
          const rec = {
            ...a,
            _idx: idx,
            _issueLabel: iss.lb || '',
            _issueDate: iss.dt || '',
            _issueYear: iss.yr || 0,
            _issueId: iss.id || '',
            _isSup: !!iss.sup,
            _taxaCount: (a.f?.length || 0) + (a.g?.length || 0) + (a.s?.length || 0),
            _qTitle: `${a.t || ''} ${iss.lb || ''} ${iss.dt || ''}`.toLowerCase(),
            _qText: (a.tx || '').toLowerCase(),
          };
          artById.set(rec.id, rec);
          return rec;
        });
        // Wire prev/next article inside each issue
        for (const iss of issues) {
          const ids = iss.arts || [];
          ids.forEach((aid, i) => {
            const rec = artById.get(aid);
            if (!rec) return;
            rec._prevInIssue = i > 0 ? ids[i - 1] : '';
            rec._nextInIssue = i < ids.length - 1 ? ids[i + 1] : '';
          });
        }
        state.hkNaturalist = { ...raw, issues, articles, _artById: artById };
        return state.hkNaturalist;
      })
      .finally(() => {
        _hknatLoadPromise = null;
      });
  }
  return _hknatLoadPromise;
}

/**
 * Look up all Hong Kong Naturalist (1930–1941) articles mentioning a HK Family, Genus, or Species.
 * Returns array of { art, snip } sorted with botany articles first, then chronologically.
 */
export function lookupHkNaturalistForTaxon(rank, id) {
  const archive = state.hkNaturalist;
  if (!archive || !id) return [];
  const rk = rank === 'family' ? 'f' : (rank === 'genus' ? 'g' : 's');
  const rows = archive.taxonIndex?.[rk]?.[id];
  if (!rows || !rows.length) return [];
  const out = [];
  for (const r of rows) {
    const art = archive._artById.get(r.a);
    if (!art) continue;
    out.push({ art, snip: r.q || '' });
  }
  out.sort((a, b) => {
    const bBot = (b.art.tp === 'botany' ? 1 : 0) - (a.art.tp === 'botany' ? 1 : 0);
    if (bBot) return bBot;
    return a.art._idx - b.art._idx;
  });
  return out;
}

/**
 * Evidence-only lookup in latin_dict.json (4 authoritative reference PDFs).
 * Supports exact headword, gender variants, and standard Latin declension endings
 * (-a/-us/-um, -e/-is, -ra/-rum/-er, -ii/-i). Never fabricates meanings.
 */
export function lookupLatinEntry(rawWord) {
  if (!state.latinByKey || !rawWord) return null;
  const raw = String(rawWord).trim().toLowerCase();
  const map = state.latinByKey;
  if (map.has(raw)) return map.get(raw);
  const w = raw.replace(/^[^a-z-]+|[^a-z-]+$/g, '');
  if (!w) return null;
  if (map.has(w)) return map.get(w);

  const cands = [];
  if (w.endsWith('a') && w.length > 3) {
    const stem = w.slice(0, -1);
    cands.push(stem + 'us', stem + 'um', stem + 'is');
    if (w.endsWith('ra') && w.length > 4) cands.push(w.slice(0, -2) + 'er');
  } else if (w.endsWith('um') && w.length > 4) {
    const stem = w.slice(0, -2);
    cands.push(stem + 'us', stem + 'a', stem + 'is');
    if (w.endsWith('rum') && w.length > 5) cands.push(w.slice(0, -3) + 'er');
  } else if (w.endsWith('e') && w.length > 3) {
    cands.push(w.slice(0, -1) + 'is', w.slice(0, -1) + 'us');
  } else if (w.endsWith('is') && w.length > 4) {
    cands.push(w.slice(0, -2) + 'us', w.slice(0, -2) + 'e');
  } else if (w.endsWith('us') && w.length > 4) {
    cands.push(w.slice(0, -2) + 'a', w.slice(0, -2) + 'um', w.slice(0, -2) + 'is');
  }
  if (w.endsWith('ii') && w.length > 4) cands.push(w.slice(0, -1), w.slice(0, -2) + 'iae');
  else if (w.endsWith('i') && w.length > 4) cands.push(w + 'i', w.slice(0, -1) + 'us');
  else if (w.endsWith('ae') && w.length > 4) cands.push(w.slice(0, -1), w.slice(0, -2) + 'ii');
  if (w.endsWith('ense') && w.length > 6) cands.push(w.slice(0, -1) + 'is');
  if (w.endsWith('ensis') && w.length > 7) cands.push(w.slice(0, -2) + 'e');

  for (const c of cands) {
    if (map.has(c)) return map.get(c);
  }
  return null;
}

/** Resolve a botanical family name (e.g. Moraceae -> Morus, Melastomataceae -> Melastoma, Orchidaceae -> Orchis) to its dictionary type-genus entry. */
function resolveFamilyTypeGenus(famSci) {
  const fl = (famSci || '').trim().toLowerCase();
  const map = state.latinByKey;
  if (!map || !fl) return null;

  // 1. Direct entry (e.g. Gramineae, Compositae, Leguminosae, Palmae, Cruciferae, Labiatae, Umbelliferae)
  if (map.has(fl)) return { token: famSci, entry: map.get(fl), direct: true };

  if (!fl.endsWith('aceae')) return null;
  const stem = fl.slice(0, -5); // e.g. 'mor', 'melastomat', 'orchid', 'polypodi', 'adiant', 'fab'
  const cands = [];

  // Special Greek/Latin consonant stems first (e.g. Melastomataceae -> Melastoma, Orchidaceae -> Orchis, Juglandaceae -> Juglans)
  if (stem.endsWith('mat')) cands.push(stem.slice(0, -1));
  if (stem.endsWith('id')) cands.push(stem.slice(0, -1) + 's', stem.slice(0, -2) + 'is');
  if (stem.endsWith('in')) cands.push(stem.slice(0, -1) + 's', stem + 'e', stem + 'a', stem + 'us');
  if (stem.endsWith('and')) cands.push(stem.slice(0, -1) + 's');
  if (stem.endsWith('nt')) cands.push(stem.slice(0, -1) + 's');
  if (stem.endsWith('od')) cands.push(stem.slice(0, -1) + 's');
  if (stem.endsWith('it')) cands.push(stem.slice(0, -1) + 'is');
  if (stem.endsWith('at')) cands.push(stem.slice(0, -1));
  if (stem.endsWith('i')) cands.push(stem + 'um', stem + 'a', stem + 'us', stem + 's');

  // Standard Latin nominative endings from stem
  cands.push(stem, stem + 'a', stem + 'us', stem + 'um', stem + 'is', stem + 'ia', stem + 'es', stem + 'e', stem + 'on', stem + 'o', stem + 'as');
  // Special classical family bases where stem drops 'e' or 'i' (e.g. Theaceae -> Thea, Cactaceae -> Cactus)
  if (stem === 'the') cands.unshift('thea');
  if (stem === 'po') cands.unshift('poa');
  if (stem === 'cycad') cands.unshift('cycas');
  if (stem === 'styrac') cands.unshift('styrax');
  if (stem === 'salic') cands.unshift('salix');
  if (stem === 'eric') cands.unshift('erica');
  if (stem === 'ar') cands.unshift('arum');
  if (stem === 'irid') cands.unshift('iris');
  if (stem === 'tax') cands.unshift('taxus');
  if (stem === 'pin') cands.unshift('pinus');
  if (stem === 'ros') cands.unshift('rosa');
  if (stem === 'vit') cands.unshift('vitis');
  if (stem === 'rut') cands.unshift('ruta');
  if (stem === 'mor') cands.unshift('morus');
  if (stem === 'fag') cands.unshift('fagus');
  if (stem === 'laur') cands.unshift('laurus');
  if (stem === 'myrt') cands.unshift('myrtus');
  if (stem === 'apocyn') cands.unshift('apocynum');
  if (stem === 'rubi') cands.unshift('rubia');
  if (stem === 'fab') cands.unshift('faba');
  if (stem === 'aster') cands.unshift('aster');
  if (stem === 'adiant') cands.unshift('adiantum');
  if (stem === 'pterid') cands.unshift('pteris');
  if (stem === 'aspleni') cands.unshift('asplenium');
  if (stem === 'polypodi') cands.unshift('polypodium');
  if (stem === 'blechn') cands.unshift('blechnum');
  if (stem === 'dryopterid') cands.unshift('dryopteris');
  if (stem === 'thelypterid') cands.unshift('thelypteris');
  if (stem === 'nephrolepid') cands.unshift('nephrolepis');
  if (stem === 'athyri') cands.unshift('athyrium');
  if (stem === 'davalli') cands.unshift('davallia');
  if (stem === 'cyathe') cands.unshift('cyathea');
  if (stem === 'gleicheni') cands.unshift('gleichenia');
  if (stem === 'lygodi') cands.unshift('lygodium');
  if (stem === 'selaginell') cands.unshift('selaginella');
  if (stem === 'lycopodi') cands.unshift('lycopodium');
  if (stem === 'equiset') cands.unshift('equisetum');
  if (stem === 'psilot') cands.unshift('psilotum');
  if (stem === 'osmund') cands.unshift('osmunda');

  for (const c of cands) {
    if (c.length < 2) continue;
    const hit = map.get(c);
    // Prefer capitalized Genus headword when resolving a family type genus!
    if (hit && hit.t[0] === hit.t[0].toUpperCase()) {
      return { token: hit.t, entry: hit, direct: false };
    }
  }
  for (const c of cands) {
    if (c.length < 3) continue;
    const hit = map.get(c);
    if (hit) return { token: hit.t, entry: hit, direct: false };
  }
  return null;
}

/**
 * Deconstruct a Family, Genus, or Species scientific name into verified Latin dictionary entries
 * + any matched flower symbolism/folklore from 'The Complete Language of Flowers'.
 * Strictly evidence-only: returns entry: null for any component absent from the 4 reference books.
 */
export function explainLatinName(rank, sciRaw) {
  const sci = (sciRaw || '').trim();
  if (!sci || !state.latinByKey) return { parts: [], lore: null, loreMatch: '' };

  const parts = [];
  let lore = null;
  let loreMatch = '';

  if (rank === 'family') {
    const cleanFam = sci.split(/\s+/)[0];
    const resolved = resolveFamilyTypeGenus(cleanFam);
    if (resolved?.direct) {
      parts.push({ role: '科名（Family）', token: cleanFam, entry: resolved.entry });
    } else {
      parts.push({
        role: '模式屬詞根（Type Genus）',
        token: resolved ? resolved.token : cleanFam.replace(/aceae$/i, ''),
        entry: resolved ? resolved.entry : null,
      });
      if (/aceae$/i.test(cleanFam)) {
        const sufEntry = state.latinByKey.get('-aceae') || state.latinByKey.get('aceae') || null;
        parts.push({
          role: '科名標準後綴（Suffix）',
          token: '-aceae',
          entry: sufEntry,
          note: sufEntry ? '' : '植物分類學規定科名以模式屬詞幹加拉丁後綴 -aceae 構成。',
        });
      }
    }
    return { parts, lore: null, loreMatch: '' };
  }

  // Clean out hybrid '×' marker when tokenizing
  const tokens = sci.replace(/^[×x]\s+/i, '').split(/\s+/).filter(Boolean);
  const genus = tokens[0] || '';

  if (rank === 'genus') {
    if (genus) {
      parts.push({ role: '屬名（Genus）', token: genus, entry: lookupLatinEntry(genus) });
      const gKey = genus.toLowerCase();
      if (state.flowerLoreBySci?.has(gKey)) {
        lore = state.flowerLoreBySci.get(gKey);
        loreMatch = 'genus-exact';
      } else if (state.flowerLoreByGenus?.has(gKey)) {
        lore = state.flowerLoreByGenus.get(gKey)[0];
        loreMatch = 'genus-example';
      }
    }
    return { parts, lore, loreMatch };
  }

  // Species (binomial + optional subsp./var./f.)
  if (genus) {
    parts.push({ role: '屬名（Genus）', token: genus, entry: lookupLatinEntry(genus) });
  }
  // Find specific epithet (skip hybrid × between genus & epithet)
  let epIdx = 1;
  if (tokens[epIdx] === '×' || tokens[epIdx] === 'x') epIdx += 1;
  const epithet = tokens[epIdx] && /^[a-z][a-z-]+$/.test(tokens[epIdx]) ? tokens[epIdx] : '';
  if (epithet) {
    const epEntry = lookupLatinEntry(epithet);
    parts.push({ role: '種加詞（Specific Epithet）', token: epithet, entry: epEntry });
    // If compound hyphenated epithet (e.g. 'filix-mas' or 'rosa-sinensis') had no whole entry, check parts
    if (!epEntry && epithet.includes('-')) {
      for (const seg of epithet.split('-')) {
        if (seg.length >= 2) {
          const segHit = lookupLatinEntry(seg);
          if (segHit) parts.push({ role: '複合詞根（Component）', token: seg, entry: segHit });
        }
      }
    }
  }

  // Check for infraspecific rank (var., subsp., ssp., f.)
  for (let i = epIdx + 1; i < tokens.length - 1; i++) {
    const rk = tokens[i].toLowerCase();
    if (rk === 'var.' || rk === 'subsp.' || rk === 'ssp.' || rk === 'f.') {
      const infra = tokens[i + 1];
      if (infra && /^[a-z][a-z-]+$/.test(infra) && infra !== epithet) {
        parts.push({ role: `種下加詞（${tokens[i]}）`, token: infra, entry: lookupLatinEntry(infra) });
      }
      break;
    }
  }

  // Match flower symbolism/folklore from 'The Complete Language of Flowers'
  const biKey = `${genus} ${epithet}`.trim().toLowerCase();
  const gKey = genus.toLowerCase();
  if (biKey && state.flowerLoreBySci?.has(biKey)) {
    lore = state.flowerLoreBySci.get(biKey);
    loreMatch = 'species';
  } else if (gKey && state.flowerLoreBySci?.has(gKey)) {
    lore = state.flowerLoreBySci.get(gKey);
    loreMatch = 'genus';
  } else if (gKey && state.flowerLoreByGenus?.has(gKey)) {
    lore = state.flowerLoreByGenus.get(gKey)[0];
    loreMatch = 'genus-related';
  }

  return { parts, lore, loreMatch };
}

// ---------------- Mabberley's Plant-Book (4th ed.) Lazy Engine (v3.8.0) ----------------
const _MAB_KIND_PRIO = { f: 0, g: 1, s: 2, c: 3 };

function _normAuthorKey(raw) {
  return String(raw || '')
    .trim()
    .toLowerCase()
    .replace(/\s+/g, ' ');
}

export async function getMabberleyDict() {
  if (!isVaultUnlocked()) return null;
  if (!state.mabberley) {
    const raw = await decryptVaultAsset('./data/vault_mabberley.enc');
    if (!raw) return null;

    const byKey = new Map();
    const entries = (raw.entries || []).map((e) => {
      const k = (e.t || '').toLowerCase();
      const rec = {
        ...e,
        _k: k,
        _q: `${k} ${(e.fam || '').toLowerCase()} ${(e.eq || []).join(' ').toLowerCase()}`,
        _d: (e.d || '').toLowerCase(),
      };
      const prev = byKey.get(k);
      if (!prev || (_MAB_KIND_PRIO[e.k] ?? 9) < (_MAB_KIND_PRIO[prev.k] ?? 9)) {
        byKey.set(k, rec);
      }
      return rec;
    });

    const authorByKey = new Map();
    const authors = (raw.authors || []).map((a) => {
      const rec = {
        ...a,
        _k: _normAuthorKey(a.a),
        _q: `${(a.a || '').toLowerCase()} ${(a.v || []).join(' ').toLowerCase()} ${(a.n || '').toLowerCase()}`,
      };
      const keys = [a.a, ...(a.v || [])];
      for (const kk of keys) {
        const nk = _normAuthorKey(kk);
        if (!nk) continue;
        if (!authorByKey.has(nk)) authorByKey.set(nk, rec);
        const noSp = nk.replace(/\s+/g, '');
        if (noSp && !authorByKey.has(noSp)) authorByKey.set(noSp, rec);
        const noDot = nk.replace(/\./g, '');
        if (noDot && noDot.length >= 3 && !authorByKey.has(noDot)) authorByKey.set(noDot, rec);
      }
      return rec;
    });

    const abbrevByKey = new Map();
    const abbrevs = (raw.abbrevs || []).map((ab) => {
      const rec = {
        ...ab,
        _k: (ab.a || '').toLowerCase(),
        _q: `${(ab.a || '').toLowerCase()} ${(ab.d || '').toLowerCase()}`,
      };
      if (rec._k && !abbrevByKey.has(rec._k)) abbrevByKey.set(rec._k, rec);
      return rec;
    });

    state.mabberley = { ...raw, entries, authors, abbrevs };
    state.mabByKey = byKey;
    state.mabAuthorByKey = authorByKey;
    state.mabAbbrevByKey = abbrevByKey;
  }
  return state.mabberley;
}

/** O(1) lookup for a Latin family, genus, synonym, or common name in Mabberley's Plant-Book (4th ed.). */
export function lookupMabberleyEntry(rawTerm, apgFallback = '') {
  if (!state.mabByKey || !rawTerm) return null;
  const k = String(rawTerm).trim().toLowerCase().replace(/^[×x]\s+/, '');
  if (!k) return null;
  if (state.mabByKey.has(k)) return { entry: state.mabByKey.get(k), viaApg: '' };

  // Classic alternative family names (Mabberley uses Leguminosae, Compositae, Gramineae, Palmae, Umbelliferae, Labiatae, Cruciferae, Guttiferae!)
  const altFam = {
    fabaceae: 'leguminosae',
    asteraceae: 'compositae',
    poaceae: 'gramineae',
    arecaceae: 'palmae',
    apiaceae: 'umbelliferae',
    lamiaceae: 'labiatae',
    brassicaceae: 'cruciferae',
    clusiaceae: 'guttiferae',
  };
  if (altFam[k] && state.mabByKey.has(altFam[k])) {
    return { entry: state.mabByKey.get(altFam[k]), viaApg: '' };
  }
  if (apgFallback) {
    const ak = String(apgFallback).trim().toLowerCase();
    if (state.mabByKey.has(ak)) return { entry: state.mabByKey.get(ak), viaApg: apgFallback };
    if (altFam[ak] && state.mabByKey.has(altFam[ak])) {
      return { entry: state.mabByKey.get(altFam[ak]), viaApg: apgFallback };
    }
  }
  return null;
}

/**
 * Extract & resolve verified botanical author abbreviations from a full scientific name
 * (e.g. "Acacia confusa Merr." -> Merr.; "Rhodomyrtus tomentosa (Aiton) Hassk." -> Aiton, Hassk.;
 * "Ficus microcarpa L. f." -> L.f.). Strictly evidence-only against Mabberley Authors' Names!
 */
export function lookupMabberleyAuthors(rank, fullSci) {
  if (!state.mabAuthorByKey || !fullSci) return [];
  const raw = String(fullSci).trim();
  if (!raw) return [];

  // Strip leading taxon name (Family / Genus / Species binomial / infraspecific rank + epithet)
  let authStr = raw.replace(/^[×x]\s+/i, '');
  if (rank === 'family' || rank === 'genus') {
    const sp = authStr.indexOf(' ');
    if (sp < 0) return [];
    authStr = authStr.slice(sp + 1).trim();
  } else {
    // Remove Genus [×] epithet, plus any `subsp./var./f. <infra>`
    const toks = authStr.split(/\s+/);
    let idx = 1;
    if (toks[idx] === '×' || toks[idx] === 'x') idx++;
    if (toks[idx] && /^[a-z][a-z-]+$/.test(toks[idx])) idx++;
    const kept = [];
    for (let i = idx; i < toks.length; i++) {
      const low = toks[i].toLowerCase();
      if (low === 'var.' || low === 'subsp.' || low === 'ssp.' || low === 'f.' || low === 'cv.') {
        // Distinguish infraspecific rank `f. <lowercase>` from filius `L. f.` / `Hook. f.`!
        if (low === 'f.' && (!toks[i + 1] || !/^[a-z][a-z-]+$/.test(toks[i + 1]))) {
          kept.push(toks[i]);
        } else {
          i++; // skip infraspecific epithet
        }
        continue;
      }
      kept.push(toks[i]);
    }
    authStr = kept.join(' ').trim();
  }
  if (!authStr) return [];

  // Split into individual author candidates across `( ) & , ex in et ;`
  const chunks = authStr
    .replace(/[()\[\];]/g, ' | ')
    .replace(/\s+(?:&|and|ex|in|et|emend\.?|sensu|auct\.?|non)\s+/gi, ' | ')
    .replace(/\s*&\s*/g, ' | ')
    .replace(/,\s+/g, ' | ')
    .split('|')
    .map((s) => s.trim())
    .filter(Boolean);

  const map = state.mabAuthorByKey;
  const results = [];
  const seenKey = new Set();

  const tryHit = (candRaw) => {
    const c = candRaw.replace(/^[,.;:\s]+|[,;:\s]+$/g, '').trim();
    if (!c || c.length < 2) return null;
    const low = _normAuthorKey(c);
    // Try exact, compact (`L. f.` -> `l.f.`), and reversed initials (`G. Don` -> `don, g.`)
    const probes = [low, low.replace(/\s+/g, '')];
    // Handle `R. Br.` -> `br., r.` or `J. E. Smith` -> `smith, j.e.` / `smith, j.`
    const mInit = c.match(/^((?:[A-Z]\.\s*)+)([A-Z][a-zÀ-ÿ'\-]+\.?)$/);
    if (mInit) {
      const inits = mInit[1].replace(/\s+/g, '').toLowerCase();
      const sur = mInit[2].toLowerCase();
      probes.push(`${sur}, ${inits}`, `${sur},${inits}`, `${sur}, ${inits[0]}.`, sur);
    }
    for (const p of probes) {
      if (map.has(p)) return map.get(p);
    }
    return null;
  };

  for (const ch of chunks) {
    let hit = tryHit(ch);
    if (!hit && ch.includes(' ')) {
      // Fallback: check surname token if full `Initials Surname` wasn't listed separately
      const words = ch.split(/\s+/);
      const last = words[words.length - 1];
      if (last && last.length >= 3 && /^[A-Z]/.test(last)) {
        hit = tryHit(last);
      }
    }
    if (hit && !seenKey.has(hit.a)) {
      seenKey.add(hit.a);
      results.push({ token: ch, author: hit });
    }
  }
  return results;
}

export async function getSpeciesDetail(id) {
  let det = null;
  if (state.vaultHkTrees?.newSpeciesDetail?.[id]) {
    det = state.vaultHkTrees.newSpeciesDetail[id];
  } else if (state.vaultHkTrees?.hkPoison?.newSpeciesDetail?.[id]) {
    det = state.vaultHkTrees.hkPoison.newSpeciesDetail[id];
  } else if (state.vaultHkTrees?.hkHerbs?.newSpeciesDetail?.[id]) {
    det = state.vaultHkTrees.hkHerbs.newSpeciesDetail[id];
  } else if (state.vaultHkTrees?.hkOmnibus?.newSpeciesDetail?.[id]) {
    det = state.vaultHkTrees.hkOmnibus.newSpeciesDetail[id];
  } else if (state.vaultTwFerns?.newSpeciesDetail?.[id]) {
    det = state.vaultTwFerns.newSpeciesDetail[id];
  } else if (state.vaultKfbg?.speciesDetail?.[id]) {
    det = state.vaultKfbg.speciesDetail[id];
  } else {
    const spIdx = state.spById.get(id);
    if (!spIdx) return null;
    const c = spIdx.c;
    if (!state.speciesChunks.has(c)) {
      const chunk = await fetch(`./data/species_chunks/sp_${c}.json`).then((r) => r.json());
      state.speciesChunks.set(c, chunk);
    }
    det = state.speciesChunks.get(c)[id] || null;
  }
  if (!det) return null;
  const fMeta = state.vaultKfbg?.fernMetaById?.[id];
  const hkTree = state.vaultHkTrees?.speciesOverlay?.[id] || det.hkTree || null;
  const twFern = state.vaultTwFerns?.speciesOverlay?.[id] || det.twFern || null;
  const barkSum = getSpeciesBarkSummary(det);
  if (fMeta || hkTree || twFern || barkSum) {
    const merged = {
      ...det,
      ...(fMeta || {}),
      ...(hkTree ? { hkTree } : {}),
      ...(twFern ? { twFern } : {}),
    };
    if (!merged.zhTW && twFern?.zhTW) merged.zhTW = twFern.zhTW;
    if (barkSum) {
      merged.quickId = { ...(det.quickId || {}), bark: [barkSum] };
    }
    return merged;
  }
  return det;
}

// ---------------- Safe iOS/Android PWA In-App Update Helpers (v3.3.2) ----------------
/**
 * Probes the server for a newer meta.json bypassing all SW and HTTP caches.
 * Returns { hasUpdate, localAppVer, remoteAppVer, localVer, remoteVer, offline }.
 */
export async function checkForAppUpdate() {
  const localAppVer = state.meta?.appVersion || '';
  const localVer = state.meta?.version || '';
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { hasUpdate: false, offline: true, authRequired: false, localAppVer, localVer };
  }
  try {
    const res = await fetch(`./data/meta.json?_t=${Date.now()}`, { cache: 'no-store' });
    // Detect Cloudflare Zero Trust Access login redirect (302 -> *.cloudflareaccess.com or HTML gate)
    const ct = (res.headers.get('content-type') || '').toLowerCase();
    const crossOrigin = res.url && new URL(res.url).origin !== location.origin;
    if (res.status === 401 || res.status === 403 || crossOrigin || ct.includes('text/html')) {
      return { hasUpdate: false, offline: false, authRequired: true, localAppVer, localVer };
    }
    if (!res.ok) return { hasUpdate: false, offline: true, authRequired: false, localAppVer, localVer };
    const remote = await res.json();
    if (!remote || typeof remote !== 'object' || !remote.version) {
      return { hasUpdate: false, offline: false, authRequired: true, localAppVer, localVer };
    }
    const remoteAppVer = remote?.appVersion || '';
    const remoteVer = remote?.version || '';
    const hasUpdate = Boolean(
      (remoteAppVer && localAppVer && remoteAppVer !== localAppVer) ||
      (remoteVer && localVer && remoteVer !== localVer)
    );
    return { hasUpdate, offline: false, authRequired: false, localAppVer, remoteAppVer, localVer, remoteVer };
  } catch (_) {
    return { hasUpdate: false, offline: true, authRequired: false, localAppVer, localVer };
  }
}

/**
 * Safely updates the PWA shell & compiled flora caches WITHOUT EVER deleting
 * localStorage (tags, bookmarks, seen, photoLog, notes) or IndexedDB (sightings, photos, fieldNotes)!
 * Designed specifically so iPhone Home Screen PWA users never need to delete & re-add the icon.
 */
export async function performSafeAppUpdate() {
  // 0. Safety pre-flight: ensure remote host is reachable AND authenticated (valid JSON, not Access login HTML)
  //    BEFORE touching caches/SW!
  try {
    const probe = await fetch(`./data/meta.json?_t=${Date.now()}`, { cache: 'no-store' });
    const ct = (probe.headers.get('content-type') || '').toLowerCase();
    const crossOrigin = probe.url && new URL(probe.url).origin !== location.origin;
    if (probe.status === 401 || probe.status === 403 || crossOrigin || ct.includes('text/html')) {
      showToast('🔐 Cloudflare 門禁登入已過期，請先重新驗證登入再更新（已保留所有離線資料）', 3600);
      return false;
    }
    if (!probe || !probe.ok) {
      showToast('⚠️ 遠端伺服器離線或已停用（HTTP ' + (probe?.status || 'ERR') + '），已安全保留現有離線快取', 3200);
      return false;
    }
    const j = await probe.json();
    if (!j || !j.version) {
      showToast('🔐 遠端驗證未完成，已安全保留現有離線快取', 3200);
      return false;
    }
  } catch (_) {
    showToast('📡 無法連線伺服器，已安全保留現有離線快取', 3000);
    return false;
  }

  // 1. Clear ONLY app/flora Cache Storage buckets (never touch localStorage, IndexedDB, or map tiles)
  if (typeof caches !== 'undefined') {
    try {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((k) => k.startsWith('hk-flora-v'))
          .map((k) => caches.delete(k))
      );
    } catch (_) {}
  }

  // 2. Ask any waiting Service Worker to activate, or unregister stale SW so fresh sw.js registers on reload
  if ('serviceWorker' in navigator) {
    try {
      const regs = await navigator.serviceWorker.getRegistrations();
      for (const reg of regs) {
        if (reg.waiting) {
          reg.waiting.postMessage({ type: 'SKIP_WAITING' });
        }
        await reg.unregister();
      }
    } catch (_) {}
  }

  // 3. Force iOS Safari / Android PWA cache-busting reload preserving current hash route
  //    (NEVER writes to or touches localStorage / IndexedDB — 100% zero-risk to user data!)
  const base = `${location.origin}${location.pathname}`;
  const hash = location.hash || '#/browse';
  location.replace(`${base}?_u=${Date.now()}${hash}`);
}
