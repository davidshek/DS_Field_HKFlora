/**
 * Hong Kong CSDI Live Open-Data Client (v3.14.0)
 * ================================================
 * Zero-dependency CORS client for Hong Kong Government CSDI ArcGIS REST APIs:
 *   1. Live AFCD Closed Trails & Closed Facilities (cached to localStorage for offline resilience)
 *   2. On-demand species search across 5 massive official tree inventories (530,651 trees total):
 *      - AFCD Trees in Major Country Park Recreational Sites (7,168)
 *      - LCSD Trees in Major Parks (29,874)
 *      - LCSD Trees in Other Venues (99,420)
 *      - HyD Roadside Trees (302,009; decoded via official 805-species SPEC_TYPE domain)
 *      - ArchSD Trees on Registered Man-made Slopes (92,180)
 *   3. Viewport bounding-box live tree scanning on #/map at zoom >= 15.
 */

const CSDI_BASE = 'https://portal.csdi.gov.hk/server/rest/services/common';
const CLOSURE_LS_KEY = 'hk_flora_live_closures_v1';

export const LIVE_TREE_SOURCES = {
  live_afcd_trees: {
    key: 'live_afcd_trees',
    csdiId: 'afcd_rcd_1728897424022_55263',
    label: '郊野公園場地樹木',
    dept: '漁護署 AFCD',
    color: '#15803D',
    icon: '🌲',
    totalHint: 7168,
    sciField: 'Tree_Species',
    zhField: '',
    locField: 'Location_Chinese',
    locEnField: 'Location_English',
  },
  live_lcsd_major: {
    key: 'live_lcsd_major',
    csdiId: 'lcsd_rcd_1730101435734_98947',
    label: '大型公園樹木',
    dept: '康文署 LCSD',
    color: '#0D9488',
    icon: '🏞️',
    totalHint: 29874,
    sciField: 'Scientific_Name',
    zhField: 'Chinese_Name',
    locField: 'Location_in_Chinese',
    locEnField: 'Location_in_English',
  },
  live_lcsd_venues: {
    key: 'live_lcsd_venues',
    csdiId: 'lcsd_rcd_1760154188966_59086',
    label: '康文署其他場地樹木',
    dept: '康文署 LCSD',
    color: '#0284C7',
    icon: '🏙️',
    totalHint: 99420,
    sciField: 'Scientific_Name',
    zhField: 'Chinese_Name',
    locField: 'Location_in_Chinese',
    locEnField: 'Location_in_English',
  },
  live_hyd_trees: {
    key: 'live_hyd_trees',
    csdiId: 'hyd_rcd_1632210213867_60179',
    label: '路政署路旁樹木',
    dept: '路政署 HyD',
    color: '#6366F1',
    icon: '🛣️',
    totalHint: 302009,
    sciField: 'SPEC_TYPE',
    zhField: '',
    locField: 'ROAD_NAME',
    locEnField: 'ROAD_NAME',
  },
  live_archsd_trees: {
    key: 'live_archsd_trees',
    csdiId: 'archsd_rcd_1629267205233_1276',
    label: '建築署人造斜坡樹木',
    dept: '建築署 ArchSD',
    color: '#7C3AED',
    icon: '⛰️',
    totalHint: 92180,
    sciField: 'SPECIES',
    zhField: '',
    locField: 'LOCATION',
    locEnField: 'LOCATION',
  },
};

const _speciesQueryCache = new Map();
const _viewportCache = new Map();

function isValidHkCoord(lat, lng) {
  return Number.isFinite(lat) && Number.isFinite(lng) && lat >= 22.10 && lat <= 22.58 && lng >= 113.80 && lng <= 114.48;
}

async function fetchJsonWithTimeout(url, timeoutMs = 18000, retries = 1) {
  let lastErr = null;
  for (let attempt = 0; attempt <= retries; attempt++) {
    if (attempt > 0) {
      await new Promise((r) => setTimeout(r, 650 * attempt));
    }
    const ctrl = new AbortController();
    const tid = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { signal: ctrl.signal });
      if (!res.ok) {
        const err = new Error(`HTTP ${res.status}`);
        err.status = res.status;
        if (res.status === 403 || res.status === 429) err.isNetworkOrWaf = true;
        // Retry once on transient rate-limit / gateway / server hiccups (when retries > 0)
        if (attempt < retries && (res.status === 403 || res.status === 429 || res.status >= 500)) {
          lastErr = err;
          continue;
        }
        throw err;
      }
      return await res.json();
    } catch (e) {
      if (e?.name === 'AbortError') {
        const err = new Error('連線逾時');
        err.code = 'TIMEOUT';
        lastErr = err;
      } else {
        if (e && (e.name === 'TypeError' || /load failed|failed to fetch|networkerror/i.test(String(e.message || '')))) {
          e.isNetworkOrWaf = true;
        }
        lastErr = e;
      }
      if (attempt >= retries) throw lastErr;
    } finally {
      clearTimeout(tid);
    }
  }
  throw lastErr || new Error('連線失敗');
}

function sqlQuote(str) {
  return String(str || '').replace(/'/g, "''").trim();
}

/** Match species binomial or Chinese name against HyD's 805-species SPEC_TYPE coded-value domain. */
export function findHydCodesForSpecies(sciShort, zhName, hydSpecDomain) {
  if (!hydSpecDomain) return [];
  const bi = String(sciShort || '').trim().split(/\s+/).slice(0, 2).join(' ').toLowerCase();
  const zhTokens = String(zhName || '')
    .split(/[、,，/；;\s（）()]+/)
    .map((x) => x.trim())
    .filter((x) => x.length >= 2);
  const codes = [];
  for (const [code, label] of Object.entries(hydSpecDomain)) {
    const low = label.toLowerCase();
    if (bi && bi.length >= 5 && low.includes(bi)) {
      codes.push(Number(code));
      continue;
    }
    if (zhTokens.some((zt) => label.includes(zt))) {
      codes.push(Number(code));
    }
  }
  return codes.filter((n) => Number.isFinite(n) && n > 0).slice(0, 12);
}

const HYD_SPECIAL_CODES = {
  '-1': { sci: '', zh: '未能確認樹種', raw: 'Undefined 未能確認' },
  '-2': { sci: '', zh: '未能鑑別樹種', raw: 'Unidentified 未能鑑別' },
  '-3': { sci: '', zh: '其他樹種', raw: 'Others 其他' },
};

/** Decode a HyD SPEC_TYPE integer code to { sci, zh, raw }. */
export function decodeHydSpecCode(code, hydSpecDomain) {
  const key = code == null ? '' : String(code).trim();
  if (!key) return { sci: '', zh: '未填寫樹種', raw: '' };
  if (HYD_SPECIAL_CODES[key]) return HYD_SPECIAL_CODES[key];
  const raw = hydSpecDomain?.[key] || '';
  if (!raw) return { sci: '', zh: `樹種代碼 #${key}`, raw: '' };
  const m = raw.match(/^([A-Za-z][A-Za-z\s.\-×x]+?)(?:\s+([\u4e00-\u9fff].*))?$/);
  if (m) {
    return { sci: (m[1] || '').trim(), zh: (m[2] || '').trim() || (m[1] || '').trim(), raw };
  }
  return { sci: '', zh: raw, raw };
}

/** Load cached live closures from localStorage (if any). */
export function getCachedLiveClosures() {
  try {
    const raw = localStorage.getItem(CLOSURE_LS_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

/** Fetch live AFCD closed trails & closed facilities from CSDI and cache to localStorage. */
export async function fetchLiveClosures(csdiIds = {}) {
  const trailId = csdiIds.closed_trails || 'afcd_rcd_1665568684369_98033';
  const facId = csdiIds.closed_facilities || 'afcd_rcd_1665568523407_65521';
  const [trRes, fcRes] = await Promise.all([
    fetchJsonWithTimeout(`${CSDI_BASE}/${trailId}/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`),
    fetchJsonWithTimeout(`${CSDI_BASE}/${facId}/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`),
  ]);

  const trails = (trRes.features || []).map((ft, idx) => {
    const p = ft.properties || {};
    const g = ft.geometry || {};
    const rawLines = g.type === 'LineString' ? [g.coordinates] : (g.type === 'MultiLineString' ? g.coordinates : []);
    const pts = [];
    let minLa = 99, minLn = 999, maxLa = -99, maxLn = -999;
    for (const seg of rawLines) {
      const arr = [];
      for (const c of seg || []) {
        if (c.length < 2) continue;
        const la = Number(c[1].toFixed(5));
        const ln = Number(c[0].toFixed(5));
        arr.push([la, ln]);
        if (la < minLa) minLa = la;
        if (la > maxLa) maxLa = la;
        if (ln < minLn) minLn = ln;
        if (ln > maxLn) maxLn = ln;
      }
      if (arr.length >= 2) pts.push(arr);
    }
    if (!pts.length) return null;
    return {
      id: p.TRAIL_ID || `live_clt_${idx}`,
      t: p.TRAIL_NAME_TC || p.TRAIL_NAME_EN || p.LOCATION_TC || '封閉路徑',
      en: p.TRAIL_NAME_EN || p.LOCATION_EN || '',
      sub: [p.LOCATION_TC, p.STATUS_TC || p.REMARK_TC || p.REASON_TC].filter(Boolean).join(' · '),
      pts,
      bb: [minLa, minLn, maxLa, maxLn],
    };
  }).filter(Boolean);

  const facilities = (fcRes.features || []).map((ft, idx) => {
    const p = ft.properties || {};
    const c = ft.geometry?.coordinates;
    if (!Array.isArray(c) || c.length < 2) return null;
    return {
      id: `live_clf_${p.FAC_ID || idx}`,
      lat: Number(c[1].toFixed(6)),
      lng: Number(c[0].toFixed(6)),
      t: p.FACILITY_TYPE_TC || p.FACILITY_TYPE_EN || '封閉設施',
      en: p.FACILITY_TYPE_EN || '',
      sub: [p.LOCATION_TC, p.STATUS_TC || p.STATUS_EN].filter(Boolean).join(' · '),
    };
  }).filter(Boolean);

  const payload = {
    fetchedAt: new Date().toISOString(),
    closed_trails: trails,
    closed_facilities: facilities,
  };
  try {
    localStorage.setItem(CLOSURE_LS_KEY, JSON.stringify(payload));
  } catch (_) {}
  return payload;
}

/**
 * Query a single tree species across all 4 live CSDI tree inventories (438,471 trees!).
 * Returns exact per-department counts, grouped top locations, and up to ~200 plottable points per dept.
 */
export async function querySpeciesInHkTreeApis(sciShort, zhName, hydSpecDomain) {
  const bi = String(sciShort || '').trim().split(/\s+/).slice(0, 2).join(' ');
  const cacheKey = `${bi.toLowerCase()}|${(zhName || '').trim()}`;
  if (_speciesQueryCache.has(cacheKey)) return _speciesQueryCache.get(cacheKey);

  const biEsc = sqlQuote(bi);
  const zhPrimary = String(zhName || '').split(/[、,，/；;\s（）()]+/)[0]?.trim() || '';
  const zhEsc = sqlQuote(zhPrimary);
  const hydCodes = findHydCodesForSpecies(bi, zhName, hydSpecDomain);

  const queryDept = async (src) => {
    let where = '';
    if (src.key === 'live_hyd_trees') {
      if (!hydCodes.length) return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [] };
      where = `SPEC_TYPE IN (${hydCodes.join(',')})`;
    } else if (src.key === 'live_afcd_trees') {
      if (!biEsc) return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [] };
      where = `UPPER(Tree_Species) LIKE '${biEsc.toUpperCase()}%'`;
    } else if (src.key === 'live_archsd_trees') {
      if (!biEsc) return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [] };
      where = `UPPER(SPECIES) LIKE '${biEsc.toUpperCase()}%'`;
    } else {
      const clauses = [];
      if (biEsc) clauses.push(`UPPER(Scientific_Name) LIKE '${biEsc.toUpperCase()}%'`);
      if (zhEsc && zhEsc.length >= 2) clauses.push(`Chinese_Name LIKE '%${zhEsc}%'`);
      if (!clauses.length) return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [] };
      where = clauses.join(' OR ');
    }

    const base = `${CSDI_BASE}/${src.csdiId}/MapServer/0/query`;
    const encW = encodeURIComponent(where);
    const cntData = await fetchJsonWithTimeout(`${base}?where=${encW}&returnCountOnly=true&f=json`, 12000);
    const totalCount = Number(cntData.count || 0);
    if (!totalCount) {
      return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [] };
    }

    // Fetch up to 500 points with geometry for map display & top-location grouping (CSDI maxRecordCount=3000)
    const outFlds = src.key === 'live_hyd_trees'
      ? 'TREE_ID,ROAD_NAME,SPEC_TYPE,DBH,HEIGHT,SPREAD,MAINT_DIST'
      : (src.key === 'live_afcd_trees'
        ? 'Department_Tree_ID,Tree_Species,Location_Chinese,Location_English'
        : (src.key === 'live_archsd_trees'
          ? 'TMCP_ID,SPECIES,LOCATION,HEIGHT,DBH,CROWN,OVT_NO'
          : 'Scientific_Name,Chinese_Name,Location_in_Chinese,Location_in_English'));
    const geo = await fetchJsonWithTimeout(
      `${base}?where=${encW}&outFields=${encodeURIComponent(outFlds)}&outSR=4326&resultRecordCount=500&f=geojson`,
      16000
    );
    if (geo?.error) {
      throw new Error(geo.error.message || 'CSDI GeoJSON error');
    }

    const placeCounts = new Map();
    const points = [];
    for (const ft of geo.features || []) {
      const p = ft.properties || {};
      const c = ft.geometry?.coordinates;
      if (!Array.isArray(c) || c.length < 2) continue;
      const lat = Number(c[1].toFixed(6));
      const lng = Number(c[0].toFixed(6));
      if (!isValidHkCoord(lat, lng)) continue;
      let loc = '';
      let t = '';
      let sci = '';
      let ext = '';
      if (src.key === 'live_hyd_trees') {
        loc = (p.ROAD_NAME || p.MAINT_DIST || '路政署路旁').trim();
        const dec = decodeHydSpecCode(p.SPEC_TYPE, hydSpecDomain);
        t = dec.zh;
        sci = dec.sci;
        ext = [
          p.TREE_ID ? `樹號：${p.TREE_ID}` : '',
          p.HEIGHT ? `樹高 ${p.HEIGHT}m` : '',
          p.DBH ? `胸徑 ${p.DBH}mm` : '',
          p.SPREAD ? `樹冠 ${p.SPREAD}m` : '',
        ].filter(Boolean).join(' · ');
      } else if (src.key === 'live_afcd_trees') {
        loc = (p.Location_Chinese || p.Location_English || '郊野公園康樂場地').trim();
        sci = (p.Tree_Species || '').trim();
        t = zhPrimary || sci;
        ext = p.Department_Tree_ID ? `樹號：${p.Department_Tree_ID}` : '';
      } else if (src.key === 'live_archsd_trees') {
        loc = (p.LOCATION || '建築署人造斜坡').trim();
        sci = (p.SPECIES || '').trim();
        t = zhPrimary || sci;
        ext = [
          p.TMCP_ID ? `樹號：${p.TMCP_ID}` : '',
          p.HEIGHT ? `樹高 ${p.HEIGHT}m` : '',
          p.DBH ? `胸徑 ${p.DBH}mm` : '',
          p.CROWN ? `樹冠 ${p.CROWN}m` : '',
          p.OVT_NO && p.OVT_NO !== 'N/A' ? `古樹：${p.OVT_NO}` : '',
        ].filter(Boolean).join(' · ');
      } else {
        loc = (p.Location_in_Chinese || p.Location_in_English || '康文署場地').trim();
        t = (p.Chinese_Name || zhPrimary || p.Scientific_Name || '').trim();
        sci = (p.Scientific_Name || '').trim();
      }

      if (loc) {
        const cur = placeCounts.get(loc) || { loc, count: 0, lat, lng };
        cur.count++;
        placeCounts.set(loc, cur);
      }
      points.push({
        id: `${src.key}_${points.length}`,
        layerKey: src.key,
        dept: src.dept,
        color: src.color,
        lat,
        lng,
        t: t || sci,
        en: sci,
        sub: `${src.dept} · ${loc}`,
        ext,
      });
    }

    const places = Array.from(placeCounts.values()).sort((a, b) => b.count - a.count).slice(0, 12);
    return {
      key: src.key,
      label: src.label,
      dept: src.dept,
      icon: src.icon,
      color: src.color,
      count: totalCount,
      sampled: points.length,
      places,
      points,
    };
  };

  const settled = await Promise.allSettled(Object.values(LIVE_TREE_SOURCES).map(queryDept));
  const depts = settled.map((r, i) => {
    const src = Object.values(LIVE_TREE_SOURCES)[i];
    if (r.status === 'fulfilled') return r.value;
    return { key: src.key, label: src.label, dept: src.dept, icon: src.icon, color: src.color, count: 0, places: [], points: [], error: true };
  });
  const totalCount = depts.reduce((acc, d) => acc + (d.count || 0), 0);
  const allPoints = depts.flatMap((d) => d.points || []);
  const result = {
    sci: bi,
    zh: zhName || '',
    totalCount,
    depts,
    allPoints,
    queriedAt: Date.now(),
  };
  // Never permanently cache partial errors/timeouts or empty-geometry failures
  const hasErr = depts.some((d) => d.error) || (totalCount > 0 && !allPoints.length);
  if (!hasErr) {
    _speciesQueryCache.set(cacheKey, result);
  }
  return result;
}

/**
 * Query live CSDI trees inside the current visible map viewport bbox (called when zoom >= 15).
 */
export async function queryViewportLiveTrees(layerKey, bounds, hydSpecDomain) {
  const src = LIVE_TREE_SOURCES[layerKey];
  if (!src || !bounds) return [];
  // v3.20.0: ~110m regional quantization (step=1000, >=0.0006 deg min span at z20-z21)
  // so small pans/zooms inside a park or promenade hit in-memory cache with ZERO extra CSDI calls,
  // while mapView.js strictly filters status-chip counts to trees inside the visible screen!
  const step = 1000;
  let minLat = Math.floor(bounds.minLat * step) / step;
  let maxLat = Math.ceil(bounds.maxLat * step) / step;
  let minLng = Math.floor(bounds.minLng * step) / step;
  let maxLng = Math.ceil(bounds.maxLng * step) / step;
  if (maxLat - minLat < 0.0006) {
    const mid = (bounds.minLat + bounds.maxLat) / 2;
    minLat = Number((mid - 0.0003).toFixed(5));
    maxLat = Number((mid + 0.0003).toFixed(5));
  }
  if (maxLng - minLng < 0.0006) {
    const mid = (bounds.minLng + bounds.maxLng) / 2;
    minLng = Number((mid - 0.0003).toFixed(5));
    maxLng = Number((mid + 0.0003).toFixed(5));
  }
  const cKey = `${layerKey}|${minLat},${minLng},${maxLat},${maxLng}`;
  if (_viewportCache.has(cKey)) return _viewportCache.get(cKey);

  const env = encodeURIComponent(`${minLng},${minLat},${maxLng},${maxLat}`);
  const outFlds = layerKey === 'live_hyd_trees'
    ? 'TREE_ID,ROAD_NAME,SPEC_TYPE,DBH,HEIGHT,SPREAD'
    : (layerKey === 'live_afcd_trees'
      ? 'Department_Tree_ID,Tree_Species,Location_Chinese,Location_English'
      : (layerKey === 'live_archsd_trees'
        ? 'TMCP_ID,SPECIES,LOCATION,HEIGHT,DBH,CROWN,OVT_NO'
        : 'Scientific_Name,Chinese_Name,Location_in_Chinese,Location_in_English'));

  const url = `${CSDI_BASE}/${src.csdiId}/MapServer/0/query?where=1%3D1&geometry=${env}&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=${encodeURIComponent(outFlds)}&outSR=4326&resultRecordCount=350&f=geojson`;
  // retries=0: never auto-retry straight into Azure Front Door WAF 403 / Load failed
  const geo = await fetchJsonWithTimeout(url, 18000, 0);
  if (geo?.error) {
    throw new Error(geo.error.message || `CSDI 錯誤 (${geo.error.code || ''})`);
  }
  const items = [];
  for (const ft of geo.features || []) {
    const p = ft.properties || {};
    const c = ft.geometry?.coordinates;
    if (!Array.isArray(c) || c.length < 2) continue;
    const lat = Number(c[1].toFixed(6));
    const lng = Number(c[0].toFixed(6));
    if (!isValidHkCoord(lat, lng)) continue;
    let t = '', en = '', sub = '', ext = '';
    if (layerKey === 'live_hyd_trees') {
      const dec = decodeHydSpecCode(p.SPEC_TYPE, hydSpecDomain);
      t = dec.zh;
      en = dec.sci;
      sub = `路政署 · ${(p.ROAD_NAME || '路旁').trim()}`;
      ext = [
        p.TREE_ID ? `樹號：${p.TREE_ID}` : '',
        p.HEIGHT ? `樹高 ${p.HEIGHT}m` : '',
        p.DBH ? `胸徑 ${p.DBH}mm` : '',
        p.SPREAD ? `樹冠 ${p.SPREAD}m` : '',
      ].filter(Boolean).join(' · ');
    } else if (layerKey === 'live_afcd_trees') {
      en = (p.Tree_Species || '').trim();
      t = en;
      sub = `漁護署 · ${(p.Location_Chinese || p.Location_English || '').trim()}`;
      ext = p.Department_Tree_ID ? `樹號：${p.Department_Tree_ID}` : '';
    } else if (layerKey === 'live_archsd_trees') {
      en = (p.SPECIES || '').trim();
      t = en;
      sub = `建築署斜坡 · ${(p.LOCATION || '人造斜坡').trim()}`;
      ext = [
        p.TMCP_ID ? `樹號：${p.TMCP_ID}` : '',
        p.HEIGHT ? `樹高 ${p.HEIGHT}m` : '',
        p.DBH ? `胸徑 ${p.DBH}mm` : '',
        p.CROWN ? `樹冠 ${p.CROWN}m` : '',
        p.OVT_NO && p.OVT_NO !== 'N/A' ? `古樹：${p.OVT_NO}` : '',
      ].filter(Boolean).join(' · ');
    } else {
      t = (p.Chinese_Name || p.Scientific_Name || '').trim();
      en = (p.Scientific_Name || '').trim();
      sub = `康文署 · ${(p.Location_in_Chinese || p.Location_in_English || '').trim()}`;
    }
    items.push({ id: `${layerKey}_vp_${items.length}`, layerKey, lat, lng, t, en, sub, ext });
  }
  if (_viewportCache.size > 40) _viewportCache.clear();
  _viewportCache.set(cKey, items);
  return items;
}
