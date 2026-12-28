/**
 * View 8: Hong Kong Outdoor, Trails, Habitat & 439K Official Trees Map (#/map) — v3.14.0
 * Vault-Gated unified spatial explorer integrating 29 Hong Kong Government open datasets:
 *   - 24 offline/snapshot AFCD/LCSD/DEVB layers (vault_hk_outdoor.enc)
 *   - 1 offline simplified Territory-wide Terrestrial Habitat Map (vault_hk_habitat.enc, on-demand decrypt)
 *   - 4 live CORS CSDI massive tree inventories (438,471 trees, viewport z15+ scan + species lookup)
 *   - Personal field sightings overlay + real-time GPS tracking (🎯)
 * All 29 government layers default OFF (only personal sightings default ON); user toggles persist in localStorage.
 */
import {
  esc,
  getHkHabitat,
  getHkOutdoor,
  haversineMeters,
  matchSpeciesBySciOrZh,
  PHOTO_SHOTS,
  resolveTreeDisplayName,
  saveLocal,
  showToast,
  state,
  taxonDisplayZh,
} from '../store.js';
import { normalizeSearch } from '../s2t.js';
import { taxonUrl } from '../router.js';
import { HKMapWidget } from '../mapWidget.js';
import {
  fetchLiveClosures,
  getCachedLiveClosures,
  LIVE_TREE_SOURCES,
  querySpeciesInHkTreeApis,
  queryViewportLiveTrees,
} from '../hkTreeApi.js';
import { openLightbox, openSightingModal } from './notebookView.js';

export const LAYER_GROUPS = [
  {
    id: 'ecology',
    title: '🌟 植物與生態',
    layers: [
      { key: 'treewalks', label: '🌳 樹木研習徑解說牌', kind: 'point', color: '#16A34A', r: 6, shape: 'circle', minZoom: 9 },
      { key: 'ovt', label: '🏛️ 古樹名木及石牆樹', kind: 'point', color: '#B45309', r: 5.5, shape: 'diamond', minZoom: 9 },
      { key: 'parks_lcsd', label: '🏞️ 公園及動植物公園', kind: 'point', color: '#0D9488', r: 5, shape: 'circle', minZoom: 10 },
      { key: 'country_parks', label: '🏔️ 郊野公園', kind: 'point', color: '#15803D', r: 6.5, shape: 'square', minZoom: 9 },
      { key: 'dsd_eco_rivers', label: '🏞️ 渠務署生態河道 (附植物名錄)', kind: 'point', color: '#0369A1', r: 6.5, shape: 'square', minZoom: 9 },
      { key: 'marine_parks', label: '🏝️ 海岸公園及保護區', kind: 'point', color: '#0284C7', r: 6.2, shape: 'diamond', minZoom: 9 },
      { key: 'eco_streams', label: '🌊 具重要生態價值河溪', kind: 'polyline', color: '#0284C7', width: 2.8 },
      { key: 'habitat_map', label: '🗺️ 全港陸地生境地圖 (離線)', kind: 'polygon', color: '#65A30D' },
    ],
  },
  {
    id: 'live_trees',
    title: '🌲 全港 54.2 萬棵官方樹庫（離線＋聯網 · 聯網層建議每次開 1–2 個防限流）',
    layers: [
      { key: 'afcd_other_trees', label: '🌲 漁護署郊野其他場地樹木 (離線 3,563)', kind: 'point', color: '#16A34A', r: 4.8, shape: 'circle', minZoom: 12 },
      { key: 'ha_large_trees', label: '🏢 房委會公共屋邨大樹 (離線 4,371)', kind: 'point', color: '#D97706', r: 4.8, shape: 'diamond', minZoom: 12 },
      { key: 'dsd_trees', label: '🌊 渠務署樹木 (離線 3,255)', kind: 'point', color: '#0891B2', r: 4.8, shape: 'circle', minZoom: 12 },
      { key: 'cedd_trees', label: '🏗️ 土拓署設施樹木 (離線 73)', kind: 'point', color: '#EA580C', r: 5.2, shape: 'circle', minZoom: 10 },
      { key: 'live_afcd_trees', label: '🌲 郊野公園主要場地樹木 (7,168)', kind: 'live_point', color: '#15803D', r: 4.5, shape: 'circle', minZoom: 15 },
      { key: 'live_lcsd_major', label: '🏞️ 大型公園樹木 (29,874)', kind: 'live_point', color: '#0D9488', r: 4.5, shape: 'circle', minZoom: 15 },
      { key: 'live_lcsd_venues', label: '🏙️ 康文署其他場地樹 (99,420)', kind: 'live_point', color: '#0284C7', r: 4.2, shape: 'circle', minZoom: 15 },
      { key: 'live_hyd_trees', label: '🛣️ 路政署路旁樹木 (302,009)', kind: 'live_point', color: '#6366F1', r: 4, shape: 'circle', minZoom: 15 },
      { key: 'live_archsd_trees', label: '⛰️ 建築署人造斜坡樹木 (92,180)', kind: 'live_point', color: '#7C3AED', r: 4.2, shape: 'circle', minZoom: 15 },
    ],
  },
  {
    id: 'routes',
    title: '🥾 行山與遊覽路線',
    layers: [
      { key: 'hiking_trails', label: '🥾 郊野公園遠足徑', kind: 'polyline', color: '#C2410C', width: 2.8 },
      { key: 'geopark_routes', label: '🪨 地質公園陸路路線', kind: 'polyline', color: '#9333EA', width: 2.8 },
      { key: 'mtb_trails', label: '🚵 越野單車徑', kind: 'polyline', color: '#EA580C', width: 2.5 },
      { key: 'lcsd_jogging', label: '🏃 緩跑徑／健身徑', kind: 'point', color: '#2563EB', r: 4.5, shape: 'circle', minZoom: 11 },
      { key: 'lcsd_fitness_walk', label: '🚶 健步行徑', kind: 'point', color: '#0891B2', r: 5, shape: 'circle', minZoom: 10 },
      { key: 'lcsd_cycling', label: '🚴 單車徑／場', kind: 'point', color: '#4F46E5', r: 5, shape: 'circle', minZoom: 10 },
    ],
  },
  {
    id: 'attractions',
    title: '📸 景點與教育',
    layers: [
      { key: 'trig_stations', label: '📐 三角網測站／標高柱 (離線 230)', kind: 'point', color: '#DC2626', r: 6, shape: 'triangle', minZoom: 10 },
      { key: 'attractions', label: '📸 郊野公園景點', kind: 'point', color: '#D97706', r: 5.5, shape: 'circle', minZoom: 10 },
      { key: 'viewing_points', label: '🔭 郊野公園觀景台', kind: 'point', color: '#E11D48', r: 5, shape: 'diamond', minZoom: 11 },
      { key: 'geopark_vc', label: '🏛️ 地質公園遊客中心', kind: 'point', color: '#7C3AED', r: 6, shape: 'square', minZoom: 9 },
      { key: 'morning_gardens', label: '🌅 晨運園地', kind: 'point', color: '#DB2777', r: 4.8, shape: 'circle', minZoom: 11 },
      { key: 'info_boards', label: '🪧 告示板 (z13+)', kind: 'point', color: '#64748B', r: 3.8, shape: 'circle', minZoom: 13 },
    ],
  },
  {
    id: 'supplies',
    title: '⛺ 補給與救援',
    layers: [
      { key: 'distance_posts', label: '🔢 標距柱 UTM (z13+)', kind: 'point', color: '#DC2626', r: 4, shape: 'square', minZoom: 13 },
      { key: 'water', label: '💧 加水站', kind: 'point', color: '#0EA5E9', r: 5.5, shape: 'circle', minZoom: 10 },
      { key: 'toilets', label: '🚻 郊野公園洗手間', kind: 'point', color: '#2563EB', r: 4.8, shape: 'circle', minZoom: 11 },
      { key: 'shelters', label: '🛖 涼亭 (z12+)', kind: 'point', color: '#854D0E', r: 4.2, shape: 'circle', minZoom: 12 },
      { key: 'campsites', label: '⛺ 露營場地', kind: 'point', color: '#059669', r: 5.5, shape: 'diamond', minZoom: 10 },
      { key: 'kiosks', label: '🥤 小食亭', kind: 'point', color: '#F59E0B', r: 5.5, shape: 'circle', minZoom: 10 },
    ],
  },
  {
    id: 'closures',
    title: '⚠️ 實時封閉警示',
    layers: [
      { key: 'closed_trails', label: '🚧 封閉路徑 (實時)', kind: 'polyline', color: '#DC2626', width: 3.6, dash: [7, 5] },
      { key: 'closed_facilities', label: '🚫 封閉設施 (實時)', kind: 'point', color: '#DC2626', r: 5.5, shape: 'square', minZoom: 9 },
    ],
  },
];

const LAYER_BY_KEY = new Map();
for (const g of LAYER_GROUPS) {
  for (const l of g.layers) LAYER_BY_KEY.set(l.key, l);
}

const HABITAT_STYLES = {
  Woodland: { zh: '林地 Woodland', fill: 'rgba(22, 101, 52, 0.36)', stroke: 'rgba(22, 101, 52, 0.7)' },
  Woody_shrubland: { zh: '高灌叢 Woody Shrubland', fill: 'rgba(21, 128, 61, 0.30)', stroke: 'rgba(21, 128, 61, 0.65)' },
  Shrubland: { zh: '灌叢 Shrubland', fill: 'rgba(101, 163, 13, 0.28)', stroke: 'rgba(77, 124, 15, 0.6)' },
  Shrubby_grassland: { zh: '灌草坡 Shrubby Grassland', fill: 'rgba(163, 230, 53, 0.26)', stroke: 'rgba(101, 163, 13, 0.55)' },
  Grassland: { zh: '草坡 Grassland', fill: 'rgba(234, 179, 8, 0.24)', stroke: 'rgba(161, 98, 7, 0.5)' },
  Rural_plantation: { zh: '郊區植林 Plantation', fill: 'rgba(13, 148, 136, 0.30)', stroke: 'rgba(15, 118, 110, 0.6)' },
  Mangrove: { zh: '紅樹林 Mangrove', fill: 'rgba(6, 95, 70, 0.45)', stroke: 'rgba(4, 120, 87, 0.85)' },
  Seagrass_bed: { zh: '海草床 Seagrass Bed', fill: 'rgba(16, 185, 129, 0.42)', stroke: 'rgba(5, 150, 105, 0.8)' },
  Marsh_reed_bed: { zh: '沼澤／蘆葦床 Marsh', fill: 'rgba(8, 145, 178, 0.35)', stroke: 'rgba(14, 116, 144, 0.75)' },
  Natural_watercourse: { zh: '天然河溪 Natural Stream', fill: 'rgba(2, 132, 199, 0.38)', stroke: 'rgba(3, 105, 161, 0.8)' },
  Reservoirs: { zh: '水塘 Reservoir', fill: 'rgba(37, 99, 235, 0.32)', stroke: 'rgba(29, 78, 216, 0.7)' },
  Artificial_pond: { zh: '魚塘／人工池塘 Pond', fill: 'rgba(56, 189, 248, 0.30)', stroke: 'rgba(2, 132, 199, 0.65)' },
  Agricultural_land: { zh: '農地 Agricultural Land', fill: 'rgba(217, 119, 6, 0.25)', stroke: 'rgba(180, 83, 9, 0.55)' },
  Green_urban_area: { zh: '市區綠化地帶 Urban Green', fill: 'rgba(74, 222, 128, 0.26)', stroke: 'rgba(22, 163, 74, 0.55)' },
  Soft_shore: { zh: '泥灘／軟岸 Soft Shore', fill: 'rgba(180, 134, 84, 0.32)', stroke: 'rgba(146, 64, 14, 0.6)' },
  Natural_rocky_shoreline: { zh: '天然岩岸 Rocky Shore', fill: 'rgba(120, 113, 108, 0.34)', stroke: 'rgba(87, 83, 78, 0.7)' },
  Bare_rock_soil: { zh: '裸岩／裸土 Bare Rock', fill: 'rgba(168, 162, 158, 0.28)', stroke: 'rgba(120, 113, 108, 0.6)' },
  Mixed_barren_land: { zh: '混合荒地 Barren Land', fill: 'rgba(214, 211, 209, 0.28)', stroke: 'rgba(120, 113, 108, 0.55)' },
  Modified_watercourse: { zh: '人工河道 Channel', fill: 'rgba(96, 165, 250, 0.28)', stroke: 'rgba(37, 99, 235, 0.6)' },
};

function getHabitatStyle(clsName) {
  const norm = String(clsName || '').replace(/\s+/g, '_');
  if (HABITAT_STYLES[norm]) return HABITAT_STYLES[norm];
  for (const [k, v] of Object.entries(HABITAT_STYLES)) {
    if (k.toLowerCase() === norm.toLowerCase()) return v;
  }
  return { zh: clsName || '陸地生境', fill: 'rgba(101, 163, 13, 0.25)', stroke: 'rgba(77, 124, 15, 0.6)' };
}

let mapInst = null;
const viewState = {
  drawerOpen: false,
  searchQuery: '',
  highlightId: '',
  speciesFocus: null,        // v3.17.0: { spId, sci, zh, offlineDots, offlineSummary } — isolates map to 1 species!
  liveSpeciesResult: null,   // Active species overlay from 439K live tree query
  viewportLiveDots: {},      // { live_hyd_trees: [...], ... }
  liveClosures: null,        // Latest CSDI closures override
  liveLoadingMsg: '',
  searchIndex: null,         // Flat normalized search records for instant search
};

function collectOfflineDotsForSpecies(od, spId) {
  if (!od || !spId) return { offlineDots: [], offlineSummary: [] };
  const specs = [
    ['treewalks', '🌳 樹木研習徑', (x) => x.spId === spId],
    ['ovt', '🏛️ 古樹名木', (x) => x.spId === spId],
    ['dsd_trees', '🌊 渠務署離線樹', (x) => x.spId === spId],
    ['cedd_trees', '🏗️ 土拓署離線樹', (x) => x.spId === spId],
    ['afcd_other_trees', '🌲 漁護署郊野其他場地樹', (x) => x.spId === spId],
    ['ha_large_trees', '🏢 房委會屋邨大樹', (x) => x.spId === spId],
    ['dsd_eco_rivers', '🏞️ 生態河道紀錄', (x) => (x.flora || []).some((f) => f.id === spId)],
  ];
  const offlineDots = [];
  const offlineSummary = [];
  for (const [key, lbl, pred] of specs) {
    const def = LAYER_BY_KEY.get(key);
    const hits = (od.points?.[key] || []).filter(pred);
    if (!hits.length) continue;
    offlineSummary.push({ key, label: lbl, count: hits.length });
    for (const item of hits) {
      const isOvtStonewall = key === 'ovt' && /stone|石牆/i.test(item.tp || '');
      offlineDots.push({
        id: item.id,
        lat: item.lat,
        lng: item.lng,
        color: isOvtStonewall ? '#7C2D12' : (def?.color || '#16A34A'),
        r: Math.max(5.5, def?.r || 5.5),
        shape: def?.shape || 'circle',
        minZoom: 9,
        label: item.t,
        labelMinZoom: 16,
        data: { layerKey: key, item, fromSpeciesFocus: true },
      });
    }
  }
  return { offlineDots, offlineSummary };
}

function getLayerPrefs() {
  if (!state.prefs.mapLayers || typeof state.prefs.mapLayers !== 'object') {
    state.prefs.mapLayers = { sightings: true };
  }
  if (state.prefs.mapLayers.sightings === undefined) {
    state.prefs.mapLayers.sightings = true;
  }
  return state.prefs.mapLayers;
}

function isLayerOn(key) {
  return !!getLayerPrefs()[key];
}

function setLayerOn(key, val) {
  const mp = getLayerPrefs();
  if (val) mp[key] = true;
  else delete mp[key];
  if (key === 'sightings') mp.sightings = !!val;
  saveLocal();
}

function buildSearchIndex(od) {
  const rows = [];
  for (const [key, arr] of Object.entries(od.polylines || {})) {
    const def = LAYER_BY_KEY.get(key);
    if (!def) continue;
    for (const item of arr) {
      rows.push({
        layerKey: key,
        kind: 'polyline',
        id: item.id,
        title: item.t || item.en || '',
        sub: [def.label, item.sub, item.reg, item.diff].filter(Boolean).join(' · '),
        q: normalizeSearch(`${item.t || ''} ${item.en || ''} ${item.sub || ''} ${item.reg || ''} ${item.tp || ''} ${item.id || ''}`),
        item,
      });
    }
  }
  for (const [key, arr] of Object.entries(od.points || {})) {
    const def = LAYER_BY_KEY.get(key);
    if (!def) continue;
    for (const item of arr) {
      rows.push({
        layerKey: key,
        kind: 'point',
        id: item.id,
        title: item.t || item.en || '',
        sub: [def.label, item.en && item.en !== item.t ? item.en : '', item.sub].filter(Boolean).join(' · '),
        q: normalizeSearch(`${item.t || ''} ${item.en || ''} ${item.sub || ''} ${item.no || ''} ${item.ext || ''} ${item.id || ''}`),
        item,
      });
    }
  }
  return rows;
}

export function destroyMapView() {
  if (mapInst) {
    mapInst.destroy();
    mapInst = null;
  }
}

export async function renderMapView(root, params) {
  destroyMapView();
  root.innerHTML = `<div class="loading-screen"><div class="spinner"></div><p>載入全港 37 項郊野、三角網測站與樹木地圖資料…</p></div>`;

  const od = await getHkOutdoor();
  if (!od) {
    root.innerHTML = `<div class="empty-state">暫未能載入全港郊野地圖資料，請確認已解鎖並更新離線資料包。</div>`;
    return;
  }
  if (!viewState.searchIndex) {
    viewState.searchIndex = buildSearchIndex(od);
  }
  if (!viewState.liveClosures) {
    viewState.liveClosures = getCachedLiveClosures();
  }

  // Handle URL deep-links (#/map?sp=..., #/map?liveSp=..., #/map?layer=...&id=...)
  let initialFocus = null;
  const spParam = params?.get('sp') || '';
  const liveSpParam = params?.get('liveSp') || '';
  const layerParam = params?.get('layer') || '';
  const idParam = params?.get('id') || '';

  if (spParam) {
    // Enter clean Single-Species Focus Mode (NO unrelated background trees!)
    const spObj = state.spById.get(spParam);
    const { offlineDots, offlineSummary } = collectOfflineDotsForSpecies(od, spParam);
    viewState.liveSpeciesResult = null;
    viewState.speciesFocus = {
      spId: spParam,
      sci: spObj ? (spObj.sShort || spObj.sci || '') : '',
      zh: spObj ? taxonDisplayZh(spObj) : '',
      offlineDots,
      offlineSummary,
    };
    if (offlineDots.length) {
      viewState.highlightId = offlineDots[0].id;
      initialFocus = {
        items: offlineDots.map((d) => d.data.item),
        first: offlineDots[0].data.item,
        layerKey: offlineDots[0].data.layerKey,
      };
    }
  } else if (liveSpParam) {
    const spObj = state.spById.get(liveSpParam);
    const { offlineDots, offlineSummary } = collectOfflineDotsForSpecies(od, liveSpParam);
    viewState.speciesFocus = {
      spId: liveSpParam,
      sci: spObj ? (spObj.sShort || spObj.sci || '') : '',
      zh: spObj ? taxonDisplayZh(spObj) : '',
      offlineDots,
      offlineSummary,
    };
  } else if (layerParam && idParam) {
    viewState.speciesFocus = null;
    viewState.liveSpeciesResult = null;
    setLayerOn(layerParam, true);
    const foundPt = (od.points?.[layerParam] || []).find((x) => x.id === idParam);
    const foundPl = (od.polylines?.[layerParam] || []).find((x) => x.id === idParam);
    if (foundPt) {
      viewState.highlightId = foundPt.id;
      initialFocus = { items: [foundPt], first: foundPt, layerKey: layerParam };
    } else if (foundPl) {
      viewState.highlightId = foundPl.id;
      initialFocus = { poly: foundPl, layerKey: layerParam };
    }
  }

  const getActiveLayerCount = () => {
    let n = 0;
    for (const g of LAYER_GROUPS) {
      for (const l of g.layers) if (isLayerOn(l.key)) n++;
    }
    return n;
  };

  const getLayerCount = (key) => {
    if (key === 'habitat_map') return od.stats?.habitatPolygons || 4552;
    if (key === 'closed_trails') return (viewState.liveClosures?.closed_trails || od.polylines?.closed_trails || []).length;
    if (key === 'closed_facilities') return (viewState.liveClosures?.closed_facilities || od.points?.closed_facilities || []).length;
    if (LIVE_TREE_SOURCES[key]) return LIVE_TREE_SOURCES[key].totalHint;
    if (od.polylines?.[key]) return od.polylines[key].length;
    if (od.points?.[key]) return od.points[key].length;
    return 0;
  };

  const totalLayerCount = LAYER_GROUPS.reduce((acc, g) => acc + g.layers.length, 0);

  root.innerHTML = `
    <div class="page-hero" style="margin-bottom:10px;">
      <div>
        <h1>🗺️ 香港郊野與賞樹綜合地圖</h1>
        <p>整合 <strong>${totalLayerCount} 項</strong>香港政府開放空間數據（168 條遠足徑 · 📐 230 座三角網測站標高柱 · 213 塊樹木解說牌 · 738 棵古樹名木 · 26 條生態河道植物名錄 · 11,262 棵離線官樹［漁護／房委／渠務／土拓］· 9 海岸公園 · 離線生境地圖 · 聯網查 <strong>53.1 萬棵</strong>官方樹），預設極簡，按「🗂️ 圖層」自由開關！</p>
      </div>
      <div class="pill-bar" style="gap:7px;">
        <button type="button" id="btn-toggle-drawer" class="btn btn-primary btn-sm">🗂️ 圖層控制 (<span id="active-lyr-cnt">${getActiveLayerCount()}</span>/${totalLayerCount})</button>
        <button type="button" id="btn-sync-closures" class="btn btn-sm btn-soft" title="聯網更新漁護署最新封閉路徑與封閉設施">🔄 同步封閉通告</button>
        <a href="#/notebook?tab=map" class="btn btn-sm">📓 野外紀錄</a>
      </div>
    </div>

    <!-- Unified Map Search Bar -->
    <div id="omap-search-card" class="card map-search-card" style="padding:10px 13px; margin-bottom:10px; position:relative;">
      <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
        <div class="search-box" style="flex:1; min-width:220px;">
          <input id="omap-search" class="search-input" type="search" value="${esc(viewState.searchQuery)}"
            placeholder="🔍 搜尋遠足徑、三角網測站 (如 60 / Robin's Nest)、標距柱 (M050)、樹木解說牌、古樹名木、觀景台或公園…" autocomplete="off" />
          ${viewState.searchQuery ? `<button type="button" id="omap-search-clear" class="search-clear">×</button>` : ''}
        </div>
        <button type="button" id="btn-live-tree-search" class="btn btn-sm btn-soft" title="輸入中文樹名或拉丁學名，即時聯網查詢全港 53.1 萬棵政府登記樹木實地位置">
          🌳 聯網查全港 53.1 萬棵樹
        </button>
      </div>
      <div id="omap-search-results" class="map-search-dropdown" hidden></div>
      <div id="omap-live-banner" class="map-live-banner" hidden></div>
    </div>

    <!-- Collapsible 29-Layer Control Drawer -->
    <section id="omap-drawer" class="card map-layer-drawer" ${viewState.drawerOpen ? '' : 'hidden'}>
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; padding-bottom:8px; border-bottom:1px solid var(--border);">
        <div class="pill-bar" style="gap:6px;">
          <strong style="font-size:0.86rem; color:var(--primary);">一鍵情境預設：</strong>
          <button type="button" class="pill" data-preset="trees">🌿 賞樹精選</button>
          <button type="button" class="pill" data-preset="hiking">🥾 行山補給</button>
          <button type="button" class="pill" data-preset="all_offline">🗺️ 全開離線層</button>
          <button type="button" class="pill" data-preset="none">🧹 全部關閉</button>
        </div>
        <label style="display:inline-flex; align-items:center; gap:5px; font-size:0.82rem; font-weight:700; cursor:pointer; color:var(--primary);">
          <input type="checkbox" data-lyr="sightings" ${isLayerOn('sightings') ? 'checked' : ''} />
          📍 我的植物發現 (${state.sightings.filter((s) => s.lat != null && s.lng != null).length})
        </label>
      </div>

      <div class="map-drawer-groups">
        ${LAYER_GROUPS.map((grp) => `
          <div class="map-drawer-grp">
            <div class="map-drawer-grp-head">
              <strong>${esc(grp.title)}</strong>
              <div style="display:inline-flex; gap:5px;">
                <button type="button" class="map-grp-mini" data-grp-all="${grp.id}">全選</button>
                <button type="button" class="map-grp-mini" data-grp-none="${grp.id}">全關</button>
              </div>
            </div>
            <div class="map-drawer-items">
              ${grp.layers.map((l) => {
                const cnt = getLayerCount(l.key);
                const on = isLayerOn(l.key);
                return `
                  <label class="map-lyr-toggle ${on ? 'is-on' : ''}" data-lyr-wrap="${l.key}">
                    <input type="checkbox" data-lyr="${l.key}" ${on ? 'checked' : ''} />
                    <span class="map-lyr-swatch" style="background:${l.color};"></span>
                    <span class="map-lyr-lbl">${esc(l.label)}</span>
                    <span class="map-lyr-cnt">${cnt.toLocaleString()}</span>
                  </label>`;
              }).join('')}
            </div>
          </div>
        `).join('')}
      </div>
    </section>

    <!-- Map Canvas Container + Dynamic Status Strip + Fullscreen Floating HUD -->
    <div id="omap-stage-wrap" style="position:relative;">
      <div id="omap-fs-hud" class="omap-fs-hud" hidden>
        <button type="button" id="fs-btn-drawer" class="btn btn-sm btn-primary">🗂️ 圖層 (<span id="fs-active-lyr-cnt">${getActiveLayerCount()}</span>/${totalLayerCount})</button>
        <button type="button" id="fs-btn-search" class="btn btn-sm btn-soft">🔍 搜尋</button>
        <button type="button" id="fs-btn-exit" class="btn btn-sm">✕ 退出全螢幕</button>
      </div>
      <div id="omap-canvas-host" class="omap-tall-host"></div>
      <div id="omap-status-chip" class="omap-status-chip" hidden></div>
    </div>

    <!-- Habitat Map Legend (shown only when Habitat Map layer is ON) -->
    <div id="omap-habitat-legend" class="card" style="margin-top:10px; padding:10px 13px;" hidden></div>
  `;

  const hostEl = root.querySelector('#omap-canvas-host');
  const stageWrapEl = root.querySelector('#omap-stage-wrap');
  const fsHudEl = root.querySelector('#omap-fs-hud');
  const fsCntEl = root.querySelector('#fs-active-lyr-cnt');
  const searchCardEl = root.querySelector('#omap-search-card');
  const drawerEl = root.querySelector('#omap-drawer');
  const cntEl = root.querySelector('#active-lyr-cnt');
  const statusChip = root.querySelector('#omap-status-chip');
  const habLegendEl = root.querySelector('#omap-habitat-legend');
  const liveBannerEl = root.querySelector('#omap-live-banner');
  const searchInp = root.querySelector('#omap-search');
  const searchResEl = root.querySelector('#omap-search-results');
  let fsSearchOpen = false;

  const setStatusChip = (msg, opts = null) => {
    if (!statusChip) return;
    if (!msg) {
      statusChip.hidden = true;
      statusChip.innerHTML = '';
      statusChip.style.pointerEvents = '';
    } else {
      statusChip.hidden = false;
      if (opts?.retry) {
        statusChip.style.pointerEvents = 'auto';
        statusChip.innerHTML = `<span>${esc(msg)}</span><button type="button" id="omap-chip-retry" style="padding:2px 9px; border-radius:999px; border:1px solid rgba(255,255,255,0.5); background:rgba(255,255,255,0.2); color:#fff; font-size:0.75rem; font-weight:700; cursor:pointer; flex-shrink:0;">🔄 重試</button>`;
        statusChip.querySelector('#omap-chip-retry')?.addEventListener('click', (ev) => {
          ev.stopPropagation();
          opts.retry();
        });
      } else {
        statusChip.style.pointerEvents = '';
        statusChip.textContent = msg;
      }
    }
  };

  // v3.19.1: Automatically resolve Latin tree scientific names (ArchSD/AFCD/etc.) to HK Chinese names
  const TREE_LAYER_KEYS = new Set(['treewalks', 'ovt', 'dsd_trees', 'cedd_trees', 'afcd_other_trees', 'ha_large_trees', ...Object.keys(LIVE_TREE_SOURCES)]);
  const enrichTreeItem = (item, layerKey) => {
    if (!item || item._zhResolved || !TREE_LAYER_KEYS.has(layerKey)) return item;
    const res = resolveTreeDisplayName(item.en || item.t, item.t);
    if (res.sp) {
      if (!item.spId) item.spId = res.sp.id;
      if (!item.t || !/[\u4e00-\u9fff]/.test(item.t)) item.t = res.zhFull;
      item.tShort = res.zhShort;
    } else if (res.gen) {
      if (!item.genId) item.genId = res.gen.id;
      if (!item.t || !/[\u4e00-\u9fff]/.test(item.t)) item.t = res.zhFull;
      item.tShort = res.zhShort;
    } else if (item.t && /[\u4e00-\u9fff]/.test(item.t)) {
      item.tShort = item.t.split(/[、,，/；;（(]/)[0].trim() || item.t;
    }
    item._zhResolved = true;
    return item;
  };

  const renderLiveBanner = () => {
    const lr = viewState.liveSpeciesResult;
    const sf = viewState.speciesFocus;
    if (!lr && !sf) {
      liveBannerEl.hidden = true;
      liveBannerEl.innerHTML = '';
      return;
    }
    liveBannerEl.hidden = false;
    const spZh = lr?.zh || sf?.zh || '';
    const spSci = lr?.sci || sf?.sci || '';
    const spId = sf?.spId || '';
    const livePts = lr?.allPoints?.length || 0;
    const offPts = sf?.offlineDots?.length || 0;
    const liveBadges = (lr?.depts || [])
      .filter((d) => d.count > 0)
      .map((d) => `<span class="badge badge-sz">${d.icon} ${esc(d.label)}: <strong>${d.count.toLocaleString()}</strong></span>`)
      .join('');
    const offBadges = (sf?.offlineSummary || [])
      .map((s) => `<span class="badge badge-native">${esc(s.label)}: <strong>${s.count}</strong></span>`)
      .join('');
    const totalShown = livePts + offPts;
    const summaryLine = lr
      ? `官方樹庫登記共 <strong>${lr.totalCount.toLocaleString()}</strong> 棵（地圖專注顯示 <strong>${totalShown}</strong> 個實地座標點）`
      : `離線圖層共 <strong>${offPts}</strong> 個實地位置`;
    liveBannerEl.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">
        <div style="flex:1; min-width:220px;">
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
            <strong style="color:var(--primary);">🎯 單一物種實地分佈模式：${esc(spZh || spSci)}${spSci && spSci !== spZh ? ` <em>${esc(spSci)}</em>` : ''}</strong>
            <span class="badge badge-both">已自動隱藏其他無關樹種</span>
          </div>
          <div style="font-size:0.81rem; color:var(--ink-2); margin-top:3px;">${summaryLine}</div>
          <div class="pill-bar" style="gap:5px; margin-top:5px;">
            ${liveBadges}${offBadges}
            ${!liveBadges && !offBadges ? '<span style="font-size:0.78rem; color:var(--ink-3);">此物種暫無於 5 個大型樹庫找到紀錄</span>' : ''}
          </div>
        </div>
        <div style="display:inline-flex; gap:6px; flex-wrap:wrap; align-items:center;">
          ${spId ? `<a href="${taxonUrl('species', spId)}" class="btn btn-sm btn-soft">🌿 返回物種詳情</a>` : ''}
          ${(!lr && spSci) ? `<button type="button" id="btn-focus-query-live" class="btn btn-sm btn-primary">📡 同步查 53.1 萬棵官方樹庫</button>` : ''}
          <button type="button" id="btn-clear-live-sp" class="btn btn-sm">× 結束物種篩選（恢復圖層）</button>
        </div>
      </div>
    `;
    liveBannerEl.querySelector('#btn-focus-query-live')?.addEventListener('click', () => {
      runLiveSpeciesLookup(spSci, spZh, spId);
    });
    liveBannerEl.querySelector('#btn-clear-live-sp')?.addEventListener('click', () => {
      viewState.liveSpeciesResult = null;
      viewState.speciesFocus = null;
      viewState.highlightId = '';
      if (location.hash.includes('liveSp=') || location.hash.includes('sp=')) {
        history.replaceState(null, '', '#/map');
      }
      setStatusChip('');
      renderLiveBanner();
      syncAllMapLayers();
      refreshViewportLiveTrees(mapInst?.getBounds());
      showToast('已退出單一物種專注模式，恢復原本圖層設定', 1800);
    });
  };

  const syncDrawerCheckboxes = () => {
    const cntStr = String(getActiveLayerCount());
    if (cntEl) cntEl.textContent = cntStr;
    if (fsCntEl) fsCntEl.textContent = cntStr;
    drawerEl.querySelectorAll('input[data-lyr]').forEach((cb) => {
      const on = isLayerOn(cb.dataset.lyr);
      cb.checked = on;
      cb.closest('.map-lyr-toggle')?.classList.toggle('is-on', on);
    });
  };

  const renderHabitatLegend = (habData) => {
    if (!isLayerOn('habitat_map') || !habData) {
      habLegendEl.hidden = true;
      return;
    }
    habLegendEl.hidden = false;
    habLegendEl.innerHTML = `
      <div style="font-size:0.82rem; font-weight:700; color:var(--primary); margin-bottom:6px;">
        🗺️ 全港性陸地生境地圖圖例（離線共 ${habData.polygons.length.toLocaleString()} 個多邊形 · 點擊地圖區域可查看生境類別）
      </div>
      <div class="pill-bar" style="gap:6px;">
        ${(habData.classes || []).map((c) => {
          const st = getHabitatStyle(c);
          return `<span class="badge badge-sz" style="display:inline-flex; align-items:center; gap:5px;">
            <span style="width:10px; height:10px; border-radius:2px; background:${st.fill}; border:1px solid ${st.stroke}; display:inline-block;"></span>
            ${esc(st.zh)}
          </span>`;
        }).join('')}
      </div>
    `;
  };

  // Build & push all active vector overlays to HKMapWidget
  const syncAllMapLayers = async () => {
    if (!mapInst) return;
    syncDrawerCheckboxes();

    // 1. Personal sightings markers
    const markers = isLayerOn('sightings')
      ? state.sightings
        .filter((s) => s.lat != null && s.lng != null)
        .map((s) => ({ id: s.id, lat: s.lat, lng: s.lng, label: s.zh || s.sci, color: '#1E4D3B', data: s }))
      : [];
    mapInst.setMarkers(markers);

    // 2. Habitat polygons (lazy decrypt only when user turns habitat_map ON!)
    if (isLayerOn('habitat_map')) {
      if (!state.hkHabitat) setStatusChip('⏳ 正在離線解密全港陸地生境地圖…');
      const hab = await getHkHabitat();
      setStatusChip('');
      if (hab) {
        const clsArr = hab.classes || [];
        const polys = hab.polygons.map((pg, idx) => {
          const clsName = clsArr[pg.c] || 'Other';
          const st = getHabitatStyle(clsName);
          return {
            id: `hab_${idx}`,
            rings: pg.r,
            bb: pg.bb,
            fill: st.fill,
            stroke: st.stroke,
            data: { layerKey: 'habitat_map', clsName, zh: st.zh },
          };
        });
        mapInst.setPolygons(polys);
        renderHabitatLegend(hab);
      }
    } else {
      mapInst.setPolygons([]);
      habLegendEl.hidden = true;
    }

    // 3. Polylines
    const polylines = [];
    for (const key of ['hiking_trails', 'geopark_routes', 'mtb_trails', 'eco_streams', 'closed_trails']) {
      if (!isLayerOn(key)) continue;
      const def = LAYER_BY_KEY.get(key);
      const arr = key === 'closed_trails'
        ? (viewState.liveClosures?.closed_trails || od.polylines?.closed_trails || [])
        : (od.polylines?.[key] || []);
      for (const item of arr) {
        polylines.push({
          id: item.id,
          lines: item.pts,
          bb: item.bb,
          color: def.color,
          width: def.width,
          dash: def.dash || null,
          highlight: viewState.highlightId === item.id,
          data: { layerKey: key, item },
        });
      }
    }
    mapInst.setPolylines(polylines);

    // 4. POI Dots — In Single-Species Focus Mode, ONLY plot target species (live + offline) and isolate ALL unrelated trees!
    const dots = [];
    const inSpeciesFocus = !!(viewState.liveSpeciesResult || viewState.speciesFocus);

    if (inSpeciesFocus) {
      // Plot target species's offline points (Tree Walks, OVT, DSD/CEDD Trees, Eco-Rivers)
      for (const odot of viewState.speciesFocus?.offlineDots || []) {
        dots.push({ ...odot, highlight: viewState.highlightId === odot.id });
      }
      // Plot target species's live 439K CSDI tree points
      for (const item of viewState.liveSpeciesResult?.allPoints || []) {
        enrichTreeItem(item, item.layerKey);
        dots.push({
          id: item.id,
          lat: item.lat,
          lng: item.lng,
          color: item.color || '#16A34A',
          r: 5.8,
          shape: 'circle',
          minZoom: 9,
          label: item.tShort || item.t,
          labelMinZoom: 17,
          highlight: viewState.highlightId === item.id,
          data: { layerKey: item.layerKey, item, fromLiveSp: true },
        });
      }
    } else {
      for (const g of LAYER_GROUPS) {
        for (const def of g.layers) {
          if (def.kind !== 'point' || !isLayerOn(def.key)) continue;
          const arr = def.key === 'closed_facilities'
            ? (viewState.liveClosures?.closed_facilities || od.points?.closed_facilities || [])
            : (od.points?.[def.key] || []);
          for (const item of arr) {
            enrichTreeItem(item, def.key);
            const isOvtStonewall = def.key === 'ovt' && /stone|石牆/i.test(item.tp || '');
            dots.push({
              id: item.id,
              lat: item.lat,
              lng: item.lng,
              color: isOvtStonewall ? '#7C2D12' : def.color,
              r: def.r,
              shape: def.shape,
              minZoom: def.minZoom || 9,
              label: item.tShort || item.t,
              labelMinZoom: def.key === 'trig_stations' ? 13 : ((def.key === 'treewalks' || def.key === 'country_parks' || def.key === 'geopark_vc' || def.key === 'dsd_eco_rivers' || def.key === 'marine_parks') ? 14 : (def.key === 'dsd_trees' || def.key === 'cedd_trees' || def.key === 'afcd_other_trees' || def.key === 'ha_large_trees' ? 18 : 17)),
              highlight: viewState.highlightId === item.id,
              data: { layerKey: def.key, item },
            });
          }
        }
      }

      // Add viewport live trees (if any live tree layers are ON)
      for (const lk of Object.keys(LIVE_TREE_SOURCES)) {
        if (!isLayerOn(lk)) continue;
        const def = LAYER_BY_KEY.get(lk);
        for (const item of viewState.viewportLiveDots[lk] || []) {
          enrichTreeItem(item, lk);
          dots.push({
            id: item.id,
            lat: item.lat,
            lng: item.lng,
            color: def.color,
            r: def.r,
            shape: 'circle',
            minZoom: 14,
            label: item.tShort || item.t,
            labelMinZoom: 18,
            highlight: viewState.highlightId === item.id,
            data: { layerKey: lk, item },
          });
        }
      }
    }

    mapInst.setPoiDots(dots);
  };

  // v3.20.0: Serialized staggered viewport live-tree scanner (1 dept at a time + 250ms spacing)
  // Halts immediately on Azure Front Door WAF 403 / Load failed so we never hammer CSDI rate limits!
  // Paused automatically during Single-Species Focus Mode so unrelated trees NEVER flood the map!
  let viewportScanSeq = 0;
  const refreshViewportLiveTrees = async (bounds) => {
    if (viewState.liveSpeciesResult || viewState.speciesFocus) return;
    const activeLive = Object.keys(LIVE_TREE_SOURCES).filter((k) => isLayerOn(k));
    if (!activeLive.length) return;
    if (!bounds || bounds.zoom < 15) {
      setStatusChip('🔍 請放大地圖至街區層級（zoom ≥ 15）以聯網掃描附近官方樹木');
      return;
    }
    const mySeq = ++viewportScanSeq;
    setStatusChip(`📡 正在聯網掃描眼前範圍的官方樹木（0/${activeLive.length} 部門）…`);

    const failedDepts = [];
    let okCount = 0;
    let firstErrMsg = '';
    let wafBlocked = false;

    for (let i = 0; i < activeLive.length; i++) {
      if (mySeq !== viewportScanSeq) return;
      const lk = activeLive[i];
      try {
        const pts = await queryViewportLiveTrees(lk, bounds, od.hydSpecDomain);
        if (mySeq !== viewportScanSeq) return;
        for (const it of pts) enrichTreeItem(it, lk);
        viewState.viewportLiveDots[lk] = pts;
        okCount++;
        await syncAllMapLayers();
        if (mySeq === viewportScanSeq && i < activeLive.length - 1) {
          const partialShown = activeLive.reduce((acc, k) => acc + (viewState.viewportLiveDots[k]?.length || 0), 0);
          setStatusChip(`📡 掃描中（${okCount}/${activeLive.length} 部門 · 已載入 ${partialShown} 棵樹）…`);
        }
      } catch (err) {
        if (mySeq !== viewportScanSeq) return;
        failedDepts.push(LIVE_TREE_SOURCES[lk]?.dept || lk);
        const isWaf = !!(
          err?.isNetworkOrWaf
          || err?.status === 403
          || err?.status === 429
          || /load failed|failed to fetch|http 403|http 429/i.test(String(err?.message || ''))
        );
        if (!firstErrMsg) {
          if (err?.code === 'TIMEOUT') firstErrMsg = '伺服器回應逾時';
          else firstErrMsg = err?.message || '網絡暫時中斷';
        }
        if (isWaf) {
          wafBlocked = true;
          break;
        }
      }
      if (i < activeLive.length - 1 && mySeq === viewportScanSeq) {
        await new Promise((r) => setTimeout(r, 250));
      }
    }
    if (mySeq !== viewportScanSeq) return;

    const countVisibleLive = () => {
      const bb = mapInst?.getBounds() || bounds;
      let vis = 0;
      for (const k of activeLive) {
        for (const it of viewState.viewportLiveDots[k] || []) {
          if (bb && it.lat >= bb.minLat && it.lat <= bb.maxLat && it.lng >= bb.minLng && it.lng <= bb.maxLng) {
            vis++;
          }
        }
      }
      return vis;
    };

    const visibleShown = countVisibleLive();
    await syncAllMapLayers();
    if (!failedDepts.length) {
      if (visibleShown > 0) {
        setStatusChip(`🌳 眼前畫面已載入 ${visibleShown} 棵官方登記樹木（點擊任一點可查樹種詳情）`);
      } else {
        setStatusChip('🌿 眼前畫面暫無政府登記樹（天然山林不屬市區／路旁樹庫）');
      }
    } else if (wafBlocked) {
      const wafMsg = okCount > 0
        ? `🌳 眼前已載入 ${visibleShown} 棵官樹；政府樹庫暫時限流，請稍候再按重試（建議只開 1–2 個聯網樹層）`
        : '⚠️ 政府樹庫暫時限流，請稍候再按重試（建議只開 1–2 個聯網樹層）';
      setStatusChip(wafMsg, { retry: () => refreshViewportLiveTrees(mapInst?.getBounds() || bounds) });
    } else if (okCount > 0) {
      setStatusChip(
        `🌳 眼前已載入 ${visibleShown} 棵官樹（${failedDepts.join('、')} 暫時逾時）`,
        { retry: () => refreshViewportLiveTrees(mapInst?.getBounds() || bounds) }
      );
    } else {
      setStatusChip(
        `⚠️ 聯網掃描暫時受阻（${firstErrMsg || '未能連線'}；可繼續用 31 個離線圖層）`,
        { retry: () => refreshViewportLiveTrees(mapInst?.getBounds() || bounds) }
      );
    }
  };

  // Popup renderers
  const showFeaturePopup = (kind, feat) => {
    if (!mapInst || !feat) return;
    const d = feat.data || {};
    const def = LAYER_BY_KEY.get(d.layerKey);

    if (kind === 'polygon' && d.layerKey === 'habitat_map') {
      mapInst.popupSlot.innerHTML = `
        <div class="map-popup">
          <div style="flex:1;">
            <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
              <strong style="color:var(--primary); font-size:0.96rem;">🗺️ 陸地生境：${esc(d.zh)}</strong>
              <button type="button" class="btn-close" id="omp-close" style="width:24px; height:24px; font-size:1rem;">&times;</button>
            </div>
            <div style="font-size:0.8rem; color:var(--ink-3); margin-top:4px;">來源：漁農自然護理署《全港性陸地生境地圖》（離線多邊形圖層）</div>
          </div>
        </div>`;
      mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
      return;
    }

    const item = d.item || {};
    viewState.highlightId = item.id || '';
    syncAllMapLayers();

    if (kind === 'polyline') {
      const lenKm = item.len ? (item.len >= 1000 ? `${(item.len / 1000).toFixed(2)} km` : `${item.len} m`) : '';
      // Count user's personal sightings within 250m of this trail!
      let nearbySightings = 0;
      if (item.pts?.length && state.sightings.length) {
        const bb = item.bb;
        for (const sg of state.sightings) {
          if (sg.lat == null || sg.lng == null) continue;
          if (bb && (sg.lat < bb[0] - 0.005 || sg.lat > bb[2] + 0.005 || sg.lng < bb[1] - 0.005 || sg.lng > bb[3] + 0.005)) continue;
          let hit = false;
          for (const seg of item.pts) {
            for (const pt of seg) {
              if (haversineMeters(sg.lat, sg.lng, pt[0], pt[1]) <= 250) { hit = true; break; }
            }
            if (hit) break;
          }
          if (hit) nearbySightings++;
        }
      }
      const midLat = item.bb ? (item.bb[0] + item.bb[2]) / 2 : 22.355;
      const midLng = item.bb ? (item.bb[1] + item.bb[3]) / 2 : 114.145;
      mapInst.popupSlot.innerHTML = `
        <div class="map-popup">
          <div style="flex:1; min-width:0;">
            <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
              <div>
                <div style="font-weight:800; font-size:0.98rem; color:var(--primary);">${esc(item.t)}</div>
                ${item.en && item.en !== item.t ? `<div style="font-size:0.8rem; color:var(--ink-2);">${esc(item.en)}</div>` : ''}
              </div>
              <button type="button" class="btn-close" id="omp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
            </div>
            <div class="pill-bar" style="gap:5px; margin-top:5px;">
              ${def ? `<span class="badge badge-sz">${esc(def.label)}</span>` : ''}
              ${item.tp ? `<span class="badge badge-both">${esc(item.tp)}</span>` : ''}
              ${lenKm ? `<span class="badge badge-hk">📏 ${lenKm}</span>` : ''}
              ${item.diff ? `<span class="badge badge-ochre-soft">⛰️ ${esc(item.diff)}</span>` : ''}
              ${item.reg ? `<span class="badge badge-sz">${esc(item.reg)}</span>` : ''}
              ${nearbySightings ? `<span class="badge badge-native">🌿 沿途已記 ${nearbySightings} 筆發現</span>` : ''}
            </div>
            ${item.sub ? `<div style="font-size:0.82rem; color:var(--ink-2); margin-top:5px;">📍 ${esc(item.sub)}</div>` : ''}
            <div class="pill-bar" style="gap:6px; margin-top:8px;">
              ${item.url ? `<a href="${esc(item.url)}" target="_blank" rel="noopener" class="btn btn-sm btn-primary">官方路線詳情 ↗</a>` : ''}
              <a href="https://www.google.com/maps/search/?api=1&query=${midLat.toFixed(6)},${midLng.toFixed(6)}" target="_blank" rel="noopener" class="btn btn-sm btn-soft">Google Maps ↗</a>
            </div>
          </div>
        </div>`;
      mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
      return;
    }

    // Special rich popup for DSD Eco-Rivers (26 rivers + official surveyed HK Flora list!)
    if (d.layerKey === 'dsd_eco_rivers') {
      const floraEntries = (item.flora || [])
        .map((f) => {
          const sp = state.spById.get(f.id);
          if (!sp) return null;
          return {
            id: sp.id,
            zh: taxonDisplayZh(sp) || sp.sShort || sp.sci,
            sci: sp.sShort || sp.sci || '',
            yr: f.yr || '',
            q: normalizeSearch(`${taxonDisplayZh(sp)} ${sp.sShort || ''} ${sp.sci || ''}`),
          };
        })
        .filter(Boolean)
        .sort((a, b) => a.zh.localeCompare(b.zh, 'zh-Hant'));

      const renderChips = (list) =>
        list.slice(0, 80).map((fp) => `
          <a href="${taxonUrl('species', fp.id)}" class="river-flora-chip" title="調查年份：${esc(fp.yr || '官方紀錄')} — 按此開啟雙語植物詳情">
            <strong>${esc(fp.zh)}</strong>
            <em>${esc(fp.sci)}</em>
          </a>`).join('')
        + (list.length > 80 ? `<span style="font-size:0.74rem; color:var(--ink-3); padding:3px 6px;">…尚有 ${list.length - 80} 種，可用右上搜尋框篩選</span>` : '');

      mapInst.popupSlot.innerHTML = `
        <div class="map-popup map-popup-multi">
          <div style="flex:1; min-width:0;">
            <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
              <div>
                <div style="font-weight:800; font-size:0.98rem; color:var(--primary);">🏞️ ${esc(item.t)}</div>
                ${item.en && item.en !== item.t ? `<div style="font-size:0.8rem; color:var(--ink-2);">${esc(item.en)}</div>` : ''}
              </div>
              <button type="button" class="btn-close" id="omp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
            </div>
            <div class="pill-bar" style="gap:5px; margin-top:4px;">
              <span class="badge badge-both">渠務署《識河惜生態》河道</span>
              ${item.sub ? `<span class="badge badge-sz">📍 ${esc(item.sub)}</span>` : ''}
              <span class="badge badge-native">🌿 官方錄得 ${floraEntries.length} 種香港植物</span>
            </div>
            ${item.intro ? `<p style="margin:6px 0 4px; font-size:0.81rem; line-height:1.5; color:var(--ink-2);">${esc(item.intro)}</p>` : ''}
            ${floraEntries.length ? `
              <div class="river-flora-box">
                <div class="river-flora-head">
                  <strong style="font-size:0.8rem; color:var(--primary);">🌿 本河道實地調查錄得植物（點擊直達圖鑑）</strong>
                  <input type="search" id="omp-river-filter" class="river-flora-filter" placeholder="篩選河道植物名…" autocomplete="off" />
                </div>
                <div id="omp-river-list" class="river-flora-list">${renderChips(floraEntries)}</div>
              </div>` : ''}
            <div class="pill-bar" style="gap:6px; margin-top:8px;">
              ${item.url ? `<a href="${esc(item.url)}" target="_blank" rel="noopener" class="btn btn-sm btn-primary">📄 官方完整物種名錄 PDF ↗</a>` : ''}
              <a href="https://www.google.com/maps/search/?api=1&query=${item.lat},${item.lng}" target="_blank" rel="noopener" class="btn btn-sm btn-soft">Google Maps 導航 ↗</a>
            </div>
          </div>
        </div>`;
      mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
      const rfInp = mapInst.popupSlot.querySelector('#omp-river-filter');
      const rfList = mapInst.popupSlot.querySelector('#omp-river-list');
      rfInp?.addEventListener('input', () => {
        const q = normalizeSearch(rfInp.value);
        const sub = q ? floraEntries.filter((x) => x.q.includes(q)) : floraEntries;
        if (rfList) rfList.innerHTML = sub.length ? renderChips(sub) : `<span style="font-size:0.78rem; color:var(--ink-3); padding:4px;">無符合「${esc(rfInp.value)}」的河道植物</span>`;
      });
      return;
    }

    // POI dot popup (Tree Walk panel, OVT, DSD/CEDD/AFCD/HA Tree, Distance Post, Live Tree, Facility, etc.)
    enrichTreeItem(item, d.layerKey);
    let matchedSp = item.spId ? state.spById.get(item.spId) : null;
    let matchedGen = (!matchedSp && item.genId) ? state.genById.get(item.genId) : null;
    if (!matchedSp && !matchedGen && TREE_LAYER_KEYS.has(d.layerKey)) {
      const res = resolveTreeDisplayName(item.en, item.t);
      matchedSp = res.sp;
      matchedGen = res.gen;
    }

    mapInst.popupSlot.innerHTML = `
      <div class="map-popup">
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
            <div>
              <div style="font-weight:800; font-size:0.98rem; color:var(--primary);">${esc(item.t)}</div>
              ${item.en && item.en !== item.t ? `<div class="sci-name" style="font-size:0.82rem; color:var(--ink-2);">${esc(item.en)}</div>` : ''}
            </div>
            <button type="button" class="btn-close" id="omp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
          </div>
          <div class="pill-bar" style="gap:5px; margin-top:4px;">
            ${def ? `<span class="badge badge-sz">${esc(def.label)}</span>` : ''}
            ${item.tp ? `<span class="badge badge-ochre-soft">${esc(item.tp)}</span>` : ''}
            ${item.no ? `<span class="badge badge-hk">${esc(item.no)}</span>` : ''}
          </div>
          ${item.sub ? `<div style="font-size:0.82rem; color:var(--ink-2); margin-top:4px;">📍 ${esc(item.sub)}</div>` : ''}
          ${item.ext ? `<div style="font-size:0.78rem; color:var(--ink-3); margin-top:3px;">${esc(item.ext)}</div>` : ''}
          <div class="pill-bar" style="gap:6px; margin-top:8px;">
            ${matchedSp ? `<a href="${taxonUrl('species', matchedSp.id)}" class="btn btn-sm btn-primary">🌿 查看本植物雙語詳情 →</a>` : (matchedGen ? `<a href="${taxonUrl('genus', matchedGen.id)}" class="btn btn-sm btn-primary">🌿 查看本屬雙語詳情 →</a>` : '')}
            ${item.url ? `<a href="${esc(item.url)}" target="_blank" rel="noopener" class="btn btn-sm btn-soft">官方網頁 ↗</a>` : ''}
            <a href="https://www.google.com/maps/search/?api=1&query=${item.lat},${item.lng}" target="_blank" rel="noopener" class="btn btn-sm">Google Maps 導航 ↗</a>
          </div>
        </div>
      </div>`;
    mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
  };

  // Multi-tree overlap / dense cluster picker popup (v3.14.1)
  const showMultiPoiPopup = (dots, headingText = '') => {
    if (!mapInst || !dots?.length) return;
    // Summarize top species names inside this group for instant scanning
    const spCounts = new Map();
    for (const dt of dots) {
      const nm = dt.data?.item?.t || dt.label || '樹木';
      spCounts.set(nm, (spCounts.get(nm) || 0) + 1);
    }
    const summaryChips = Array.from(spCounts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 6)
      .map(([nm, cnt]) => `<span class="badge badge-sz">${esc(nm)}${cnt > 1 ? ` ×${cnt}` : ''}</span>`)
      .join('');

    const shown = dots.slice(0, 40);
    const avgLat = dots.reduce((acc, d) => acc + d.lat, 0) / dots.length;
    const avgLng = dots.reduce((acc, d) => acc + d.lng, 0) / dots.length;

    mapInst.popupSlot.innerHTML = `
      <div class="map-popup map-popup-multi">
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; gap:8px; align-items:center;">
            <div style="font-weight:800; font-size:0.95rem; color:var(--primary);">
              📍 ${esc(headingText || `此處附近共有 ${dots.length} 棵樹／項目`)}
            </div>
            <div style="display:inline-flex; gap:6px; align-items:center;">
              ${mapInst.zoom < 21 ? `<button type="button" class="btn btn-sm btn-soft" id="omp-zoom-in-cluster" style="min-height:24px; padding:1px 8px; font-size:0.74rem;">🔍 再放大散開</button>` : ''}
              <button type="button" class="btn-close" id="omp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
            </div>
          </div>
          ${dots.length > 3 ? `<div class="pill-bar" style="gap:4px; margin-top:5px;">${summaryChips}</div>` : ''}
          <div class="map-multi-list">
            ${shown.map((dt, idx) => {
              const item = dt.data?.item || {};
              const lk = dt.data?.layerKey || '';
              enrichTreeItem(item, lk);
              const def = LAYER_BY_KEY.get(lk);
              let matchedSp = item.spId ? state.spById.get(item.spId) : null;
              let matchedGen = (!matchedSp && item.genId) ? state.genById.get(item.genId) : null;
              if (!matchedSp && !matchedGen && TREE_LAYER_KEYS.has(lk)) {
                const res = resolveTreeDisplayName(item.en, item.t);
                matchedSp = res.sp;
                matchedGen = res.gen;
              }
              return `
                <div class="map-multi-row">
                  <span class="map-lyr-swatch" style="background:${dt.color || '#15803D'}; margin-top:4px;"></span>
                  <div style="flex:1; min-width:0;">
                    <div style="font-weight:700; font-size:0.86rem; color:var(--ink);">
                      ${esc(item.t || dt.label || '項目')}
                      ${item.en && item.en !== item.t ? `<span class="sci-name" style="font-weight:400; font-size:0.78rem; color:var(--ink-3); margin-left:4px;">${esc(item.en)}</span>` : ''}
                    </div>
                    <div style="font-size:0.75rem; color:var(--ink-3);">
                      ${def ? esc(def.label) : ''}${item.sub ? ` · ${esc(item.sub)}` : ''}${item.ext ? ` · ${esc(item.ext)}` : ''}
                    </div>
                  </div>
                  <div style="display:inline-flex; gap:4px; flex-shrink:0;">
                    <button type="button" class="btn btn-sm" data-multi-focus="${idx}" style="min-height:26px; padding:2px 7px; font-size:0.74rem;">🎯</button>
                    ${matchedSp ? `<a href="${taxonUrl('species', matchedSp.id)}" class="btn btn-sm btn-primary" style="min-height:26px; padding:2px 8px; font-size:0.74rem;">詳情 →</a>` : (matchedGen ? `<a href="${taxonUrl('genus', matchedGen.id)}" class="btn btn-sm btn-primary" style="min-height:26px; padding:2px 8px; font-size:0.74rem;">屬詳情 →</a>` : '')}
                  </div>
                </div>`;
            }).join('')}
            ${dots.length > shown.length ? `<div style="font-size:0.76rem; color:var(--ink-3); text-align:center; padding:6px;">尚有 ${dots.length - shown.length} 項，請按「🔍 再放大散開」細看個別位置。</div>` : ''}
          </div>
        </div>
      </div>`;

    mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
    mapInst.popupSlot.querySelector('#omp-zoom-in-cluster')?.addEventListener('click', () => {
      mapInst.popupSlot.innerHTML = '';
      mapInst.setCenter(avgLat, avgLng, Math.min(21, mapInst.zoom + 2));
    });
    mapInst.popupSlot.querySelectorAll('[data-multi-focus]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const dt = shown[Number(btn.dataset.multiFocus)];
        if (!dt) return;
        viewState.highlightId = dt.id;
        await syncAllMapLayers();
        mapInst.setCenter(dt.lat, dt.lng, Math.max(mapInst.zoom, 20));
        showFeaturePopup('poi', dt);
      });
    });
  };

  const showSightingPopup = (sg) => {
    if (!mapInst || !sg) return;
    mapInst.popupSlot.innerHTML = `
      <div class="map-popup">
        ${sg.photos?.[0] ? `<img src="${sg.photos[0]}" class="map-popup-img" id="omp-sg-img" alt="實拍相片" />` : ''}
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; gap:8px; align-items:flex-start;">
            <div>
              <div style="font-weight:800; font-size:0.98rem; color:var(--primary);">${esc(sg.zh || sg.sci)}</div>
              ${sg.sci ? `<div class="sci-name" style="font-size:0.82rem; color:var(--ink-2);">${esc(sg.sci)}</div>` : ''}
            </div>
            <button type="button" class="btn-close" id="omp-close" style="width:26px; height:26px; font-size:1rem;">&times;</button>
          </div>
          <div style="font-size:0.8rem; color:var(--ink-3); margin-top:3px;">📍 ${esc(sg.place || '我的植物發現')} · ${esc(sg.date)}</div>
          ${sg.shots?.length ? `<div class="pill-bar" style="gap:4px; margin-top:4px;">${sg.shots.map((sk) => {
            const sObj = PHOTO_SHOTS.find((x) => x.key === sk);
            return sObj ? `<span class="badge badge-native">${sObj.icon} ${sObj.zh}</span>` : '';
          }).join('')}</div>` : ''}
          <div class="pill-bar" style="gap:6px; margin-top:7px;">
            ${sg.taxonId ? `<a href="${taxonUrl(sg.rank || 'species', sg.taxonId)}" class="btn btn-sm btn-primary">植物詳情</a>` : ''}
            <a href="https://www.google.com/maps/search/?api=1&query=${sg.lat},${sg.lng}" target="_blank" rel="noopener" class="btn btn-sm btn-soft">導航 ↗</a>
            <button type="button" class="btn btn-sm" id="omp-sg-edit">編輯</button>
          </div>
        </div>
      </div>`;
    mapInst.popupSlot.querySelector('#omp-close')?.addEventListener('click', () => (mapInst.popupSlot.innerHTML = ''));
    mapInst.popupSlot.querySelector('#omp-sg-img')?.addEventListener('click', () => openLightbox(sg.photos[0], sg.zh || sg.sci));
    mapInst.popupSlot.querySelector('#omp-sg-edit')?.addEventListener('click', () => {
      openSightingModal(sg, () => syncAllMapLayers());
    });
  };

  const syncFullscreenOverlays = (isFs) => {
    if (fsHudEl) fsHudEl.hidden = !isFs;
    stageWrapEl?.classList.toggle('is-fs-active', isFs);
    drawerEl?.classList.toggle('is-fs-overlay', isFs);
    searchCardEl?.classList.toggle('is-fs-overlay', isFs);
    if (!isFs) {
      fsSearchOpen = false;
      searchCardEl?.classList.remove('is-fs-open');
    } else {
      viewState.drawerOpen = false;
      drawerEl.hidden = true;
      fsSearchOpen = false;
      searchCardEl?.classList.remove('is-fs-open');
    }
  };

  // Instantiate HKMapWidget with z21 zoom, fullscreen & automatic dense-tree clustering
  mapInst = new HKMapWidget(hostEl, {
    lat: 22.355,
    lng: 114.145,
    zoom: 11,
    allowFullscreen: true,
    enableClustering: true,
    clusterMaxZoom: 18,
    clusterRadiusPx: 34,
    onMarkerClick: (m) => showSightingPopup(m.data),
    onFeatureClick: (kind, feat) => showFeaturePopup(kind, feat),
    onClusterClick: (cl) => {
      const span = Math.max(cl.bb[2] - cl.bb[0], cl.bb[3] - cl.bb[1]);
      if (mapInst.zoom < 19 && span > 0.00018) {
        mapInst.popupSlot.innerHTML = '';
        mapInst.setCenter(cl.lat, cl.lng, Math.min(20, mapInst.zoom + 2));
      } else {
        showMultiPoiPopup(cl.items, `此區域群組共有 ${cl.count} 棵樹／項目`);
      }
    },
    onMultiPoiClick: (nearbyDots) => {
      showMultiPoiPopup(nearbyDots, `此處重疊共 ${nearbyDots.length} 棵樹／項目`);
    },
    onFullscreenChange: (isFs) => syncFullscreenOverlays(isFs),
    onViewportIdle: (bounds) => refreshViewportLiveTrees(bounds),
    onGpsError: (msg) => showToast(msg, 3400),
    onGpsStateChange: (mode, pos) => {
      if (mode === 'locating') showToast('📡 正在取得現時 GPS 定位（行山離線亦可用手機 GPS）…', 1800);
      else if (mode === 'follow' && pos) showToast(`🎯 已開啟實時 GPS 跟隨（±${Math.round(pos.accuracy)}m）`, 2200);
      else if (mode === 'off') showToast('已停止實時 GPS 定位追蹤', 1600);
    },
  });

  // Fullscreen HUD controls
  root.querySelector('#fs-btn-drawer')?.addEventListener('click', () => {
    fsSearchOpen = false;
    searchCardEl?.classList.remove('is-fs-open');
    viewState.drawerOpen = !viewState.drawerOpen;
    drawerEl.hidden = !viewState.drawerOpen;
  });
  root.querySelector('#fs-btn-search')?.addEventListener('click', () => {
    viewState.drawerOpen = false;
    drawerEl.hidden = true;
    fsSearchOpen = !fsSearchOpen;
    searchCardEl?.classList.toggle('is-fs-open', fsSearchOpen);
    if (fsSearchOpen) setTimeout(() => searchInp?.focus(), 40);
  });
  root.querySelector('#fs-btn-exit')?.addEventListener('click', () => {
    mapInst?.toggleFullscreen(false);
  });

  // Bind Drawer Toggle & Presets
  root.querySelector('#btn-toggle-drawer')?.addEventListener('click', () => {
    viewState.drawerOpen = !viewState.drawerOpen;
    drawerEl.hidden = !viewState.drawerOpen;
  });

  drawerEl.addEventListener('change', async (e) => {
    const cb = e.target.closest('input[data-lyr]');
    if (!cb) return;
    const key = cb.dataset.lyr;
    if (viewState.speciesFocus || viewState.liveSpeciesResult) {
      viewState.speciesFocus = null;
      viewState.liveSpeciesResult = null;
      renderLiveBanner();
    }
    setLayerOn(key, cb.checked);
    await syncAllMapLayers();
    if (cb.checked && LIVE_TREE_SOURCES[key]) {
      refreshViewportLiveTrees(mapInst.getBounds());
    } else if (cb.checked && (key === 'closed_trails' || key === 'closed_facilities') && navigator.onLine) {
      fetchLiveClosures(od.csdiIds).then((c) => {
        viewState.liveClosures = c;
        syncAllMapLayers();
      }).catch(() => {});
    }
  });

  drawerEl.addEventListener('click', async (e) => {
    const pre = e.target.closest('[data-preset]')?.dataset.preset;
    if (pre) {
      viewState.speciesFocus = null;
      viewState.liveSpeciesResult = null;
      renderLiveBanner();
      for (const g of LAYER_GROUPS) {
        for (const l of g.layers) setLayerOn(l.key, false);
      }
      if (pre === 'trees') {
        ['treewalks', 'ovt', 'hiking_trails', 'parks_lcsd', 'closed_trails', 'closed_facilities'].forEach((k) => setLayerOn(k, true));
        showToast('🌿 已切換「賞樹精選」圖層組合', 1800);
      } else if (pre === 'hiking') {
        ['hiking_trails', 'distance_posts', 'water', 'toilets', 'shelters', 'viewing_points', 'closed_trails', 'closed_facilities'].forEach((k) => setLayerOn(k, true));
        showToast('🥾 已切換「行山補給」圖層組合', 1800);
      } else if (pre === 'all_offline') {
        for (const g of LAYER_GROUPS) {
          for (const l of g.layers) {
            if (l.kind !== 'live_point' && l.key !== 'habitat_map') setLayerOn(l.key, true);
          }
        }
        showToast('🗺️ 已開啟全部離線郊野圖層（生境與聯網樹庫可按需另開）', 2200);
      } else if (pre === 'none') {
        setStatusChip('');
        showToast(`🧹 已關閉全部 ${totalLayerCount} 個政府圖層（保留個人發現）`, 1800);
      }
      await syncAllMapLayers();
      return;
    }

    const gAll = e.target.closest('[data-grp-all]')?.dataset.grpAll;
    const gNone = e.target.closest('[data-grp-none]')?.dataset.grpNone;
    if (gAll || gNone) {
      const grp = LAYER_GROUPS.find((x) => x.id === (gAll || gNone));
      if (grp) {
        for (const l of grp.layers) setLayerOn(l.key, !!gAll);
        await syncAllMapLayers();
        if (gAll === 'live_trees') refreshViewportLiveTrees(mapInst.getBounds());
      }
    }
  });

  // Live closures manual refresh button
  root.querySelector('#btn-sync-closures')?.addEventListener('click', async () => {
    showToast('🔄 正在聯網同步漁護署最新封閉路徑與設施…', 1600);
    try {
      const c = await fetchLiveClosures(od.csdiIds);
      viewState.liveClosures = c;
      setLayerOn('closed_trails', true);
      setLayerOn('closed_facilities', true);
      await syncAllMapLayers();
      showToast(`✅ 已同步最新封閉通告：封閉路徑 ${c.closed_trails.length} 條 · 封閉設施 ${c.closed_facilities.length} 處`, 2800);
    } catch (_) {
      showToast('⚠️ 暫未能連線 CSDI，目前顯示離線封閉快照', 2600);
    }
  });

  // Live 439K Tree Species Query Helper (activates clean Single-Species Focus Mode!)
  const runLiveSpeciesLookup = async (sciShort, zhName, spId = '') => {
    setStatusChip(`📡 正在聯網查詢全港 53.1 萬棵官方樹庫：${zhName || sciShort}…`);
    try {
      const res = await querySpeciesInHkTreeApis(sciShort, zhName, od.hydSpecDomain);
      viewState.liveSpeciesResult = res;
      if (spId) {
        const { offlineDots, offlineSummary } = collectOfflineDotsForSpecies(od, spId);
        viewState.speciesFocus = { spId, sci: sciShort, zh: zhName, offlineDots, offlineSummary };
      } else {
        viewState.speciesFocus = { spId: '', sci: sciShort, zh: zhName, offlineDots: [], offlineSummary: [] };
      }
      renderLiveBanner();
      await syncAllMapLayers();
      const allFocusPts = [
        ...(viewState.speciesFocus?.offlineDots || []),
        ...(res.allPoints || []),
      ].filter((p) => p.lat >= 22.10 && p.lat <= 22.58 && p.lng >= 113.80 && p.lng <= 114.48);
      if (allFocusPts.length) {
        let minLa = 99, minLn = 999, maxLa = -99, maxLn = -999;
        for (const p of allFocusPts) {
          if (p.lat < minLa) minLa = p.lat;
          if (p.lat > maxLa) maxLa = p.lat;
          if (p.lng < minLn) minLn = p.lng;
          if (p.lng > maxLn) maxLn = p.lng;
        }
        mapInst.fitBounds([minLa, minLn, maxLa, maxLn], 15);
        setStatusChip(`🎯 只顯示「${zhName || sciShort}」：共 ${res.totalCount.toLocaleString()} 棵官方樹（地圖繪製 ${allFocusPts.length} 點）`);
      } else {
        setStatusChip('');
        showToast(`未於 5 個大型官方樹庫找到「${zhName || sciShort}」的紀錄`, 2600);
      }
    } catch (_) {
      setStatusChip('');
      showToast('⚠️ 聯網查詢官方樹庫失敗，請檢查網絡連線', 2600);
    }
  };

  // Search Input Binding
  const renderSearchResults = (rawQ) => {
    const qNorm = normalizeSearch(rawQ);
    if (!qNorm) {
      searchResEl.hidden = true;
      searchResEl.innerHTML = '';
      return;
    }
    const terms = qNorm.split(/\s+/).filter(Boolean);
    const hits = [];
    // Include personal sightings
    for (const sg of state.sightings) {
      if (sg.lat == null || sg.lng == null) continue;
      const hay = normalizeSearch(`${sg.zh || ''} ${sg.sci || ''} ${sg.place || ''}`);
      if (terms.every((t) => hay.includes(t))) {
        hits.push({ kind: 'sighting', title: sg.zh || sg.sci, sub: `📍 我的植物發現 · ${sg.place || sg.date}`, sg });
        if (hits.length >= 4) break;
      }
    }
    // Search all 24 offline layers
    for (const r of viewState.searchIndex || []) {
      if (terms.every((t) => r.q.includes(t))) {
        hits.push(r);
        if (hits.length >= 24) break;
      }
    }
    if (!hits.length) {
      searchResEl.hidden = false;
      searchResEl.innerHTML = `<div style="padding:10px 12px; font-size:0.84rem; color:var(--ink-3);">離線圖層暫無符合「${esc(rawQ)}」的項目。可按右方「🌳 聯網查全港 53.1 萬棵樹」即時向政府樹庫反查！</div>`;
      return;
    }
    searchResEl.hidden = false;
    searchResEl.innerHTML = hits.map((h, i) => `
      <button type="button" class="map-search-hit" data-hit-idx="${i}">
        <strong>${esc(h.title)}</strong>
        <span>${esc(h.sub)}</span>
      </button>
    `).join('');

    searchResEl.querySelectorAll('[data-hit-idx]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const h = hits[Number(btn.dataset.hitIdx)];
        searchResEl.hidden = true;
        if (mapInst?.isFullscreen) {
          fsSearchOpen = false;
          searchCardEl?.classList.remove('is-fs-open');
        }
        if (!h) return;
        if (viewState.speciesFocus || viewState.liveSpeciesResult) {
          viewState.speciesFocus = null;
          viewState.liveSpeciesResult = null;
          renderLiveBanner();
        }
        if (h.kind === 'sighting') {
          setLayerOn('sightings', true);
          await syncAllMapLayers();
          mapInst.setCenter(h.sg.lat, h.sg.lng, 16);
          showSightingPopup(h.sg);
          return;
        }
        setLayerOn(h.layerKey, true);
        viewState.highlightId = h.id;
        await syncAllMapLayers();
        if (h.kind === 'polyline') {
          mapInst.fitBounds(h.item.bb, 15);
          showFeaturePopup('polyline', { data: { layerKey: h.layerKey, item: h.item } });
        } else {
          mapInst.setCenter(h.item.lat, h.item.lng, 16);
          showFeaturePopup('poi', { data: { layerKey: h.layerKey, item: h.item } });
        }
      });
    });
  };

  let sTimer = null;
  searchInp?.addEventListener('input', (e) => {
    viewState.searchQuery = e.target.value;
    clearTimeout(sTimer);
    sTimer = setTimeout(() => renderSearchResults(viewState.searchQuery), 100);
  });
  root.querySelector('#omap-search-clear')?.addEventListener('click', () => {
    viewState.searchQuery = '';
    searchInp.value = '';
    searchResEl.hidden = true;
    searchInp.focus();
  });
  root.querySelector('#btn-live-tree-search')?.addEventListener('click', () => {
    const q = (searchInp?.value || '').trim();
    if (!q) {
      showToast('請先於左方搜尋欄輸入中文樹名或拉丁學名（如：榕樹、藍花楹、Acacia confusa）', 2600);
      searchInp?.focus();
      return;
    }
    searchResEl.hidden = true;
    const sp = matchSpeciesBySciOrZh(q, q);
    runLiveSpeciesLookup(
      sp ? (sp.sShort || sp.sci) : (/^[A-Za-z]/.test(q) ? q : ''),
      sp ? taxonDisplayZh(sp) : q,
      sp ? sp.id : ''
    );
  });

  // Initial sync & deep-link focus
  renderLiveBanner();
  await syncAllMapLayers();

  if (initialFocus) {
    if (initialFocus.poly) {
      mapInst.fitBounds(initialFocus.poly.bb, 15);
      showFeaturePopup('polyline', { data: { layerKey: initialFocus.layerKey, item: initialFocus.poly } });
    } else if (initialFocus.items?.length === 1) {
      const it = initialFocus.first;
      mapInst.setCenter(it.lat, it.lng, 16);
      showFeaturePopup('poi', { data: { layerKey: initialFocus.layerKey, item: it } });
    } else if (initialFocus.items?.length > 1) {
      let minLa = 99, minLn = 999, maxLa = -99, maxLn = -999;
      for (const it of initialFocus.items) {
        if (it.lat < minLa) minLa = it.lat;
        if (it.lat > maxLa) maxLa = it.lat;
        if (it.lng < minLn) minLn = it.lng;
        if (it.lng > maxLn) maxLn = it.lng;
      }
      mapInst.fitBounds([minLa, minLn, maxLa, maxLn], 15);
      showFeaturePopup('poi', { data: { layerKey: initialFocus.layerKey, item: initialFocus.first } });
    }
  } else if (liveSpParam) {
    const sp = state.spById.get(liveSpParam);
    if (sp) {
      runLiveSpeciesLookup(sp.sShort || sp.sci, taxonDisplayZh(sp), liveSpParam);
    }
  }
}
