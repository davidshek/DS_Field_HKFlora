/**
 * Minimal Hash Router for pure static PWA hosting (Synology / GitHub Pages / localhost).
 * Supports per-route scroll-position memory & smart Back navigation so returning from a
 * species/genus/family detail page restores the exact scroll position of the previous list.
 */

const scrollByHash = new Map();
const navStack = []; // [{ hash: '#/browse', scrollY: 0 }]
let currentHash = '';
let pendingRestoreY = null;

function normHash(h) {
  const s = (h || '#/browse').trim();
  return s.startsWith('#') ? s : `#${s}`;
}

export function parseRoute(hashStr = window.location.hash) {
  const raw = (hashStr || '#/browse').replace(/^#/, '');
  const [pathPart, queryPart] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean);
  const params = new URLSearchParams(queryPart || '');

  if (segs[0] === 'taxon' && segs.length >= 3) {
    return {
      name: 'detail',
      tab: 'browse',
      rank: segs[1],
      id: decodeURIComponent(segs[2]),
      params,
    };
  }
  const tab = ['browse', 'keys', 'traits', 'glossary', 'botany', 'map', 'study', 'notebook'].includes(segs[0])
    ? segs[0]
    : 'browse';
  return { name: tab, tab, params };
}

/** Save the current page's scroll position before navigating away. */
export function recordCurrentScroll() {
  if (!currentHash) currentHash = normHash(window.location.hash);
  const y = window.scrollY || document.documentElement.scrollTop || 0;
  scrollByHash.set(currentHash, y);
  if (navStack.length && navStack[navStack.length - 1].hash === currentHash) {
    navStack[navStack.length - 1].scrollY = y;
  }
}

/** Called by app.js right when a route render begins; decides whether to restore scrollY or jump to top. */
export function onRouteEnter(nextHashRaw = window.location.hash) {
  const nextHash = normHash(nextHashRaw);
  let restoreY = null;

  if (pendingRestoreY !== null) {
    restoreY = pendingRestoreY;
    pendingRestoreY = null;
  } else if (navStack.length >= 2 && navStack[navStack.length - 2].hash === nextHash) {
    // User used browser/iOS Back button/swipe!
    navStack.pop();
    restoreY = navStack[navStack.length - 1].scrollY ?? scrollByHash.get(nextHash) ?? 0;
  } else if (currentHash && currentHash !== nextHash) {
    // Forward navigation: record leaving scrollY and push nextHash
    const leavingY = scrollByHash.get(currentHash) ?? (window.scrollY || 0);
    if (!navStack.length) {
      navStack.push({ hash: currentHash, scrollY: leavingY });
    } else if (navStack[navStack.length - 1].hash === currentHash) {
      navStack[navStack.length - 1].scrollY = leavingY;
    }
    navStack.push({ hash: nextHash, scrollY: 0 });
    if (navStack.length > 40) navStack.shift();
  } else if (!navStack.length) {
    navStack.push({ hash: nextHash, scrollY: 0 });
  }

  currentHash = nextHash;
  return restoreY;
}

/** Return the previous route target & friendly label for the detail-page Back button. */
export function getBackTarget() {
  if (navStack.length >= 2) {
    const prev = navStack[navStack.length - 2];
    const r = parseRoute(prev.hash);
    let label = '返回上頁';
    if (r.name === 'browse') label = '返回分類列表';
    else if (r.name === 'traits') label = '返回特徵篩選';
    else if (r.name === 'keys') label = '返回檢索表';
    else if (r.name === 'glossary') label = '返回術語詞典';
    else if (r.name === 'botany') label = '返回植物課堂';
    else if (r.name === 'map') label = '返回郊野地圖';
    else if (r.name === 'notebook') label = '返回野外紀錄';
    else if (r.name === 'study') label = '返回閃卡測驗';
    else if (r.name === 'detail') {
      label = r.rank === 'genus' ? '返回所屬屬頁' : r.rank === 'family' ? '返回所屬科頁' : '返回上一個物種';
    }
    return { hash: prev.hash, label, scrollY: prev.scrollY ?? scrollByHash.get(prev.hash) ?? 0 };
  }
  const fallbackHash = '#/browse';
  return { hash: fallbackHash, label: '返回分類列表', scrollY: scrollByHash.get(fallbackHash) ?? 0 };
}

/** Navigate back to the previous page while preserving its exact scroll position. */
export function goBack() {
  if (navStack.length >= 2) {
    navStack.pop();
    const prev = navStack[navStack.length - 1];
    pendingRestoreY = prev.scrollY ?? scrollByHash.get(prev.hash) ?? 0;
    currentHash = prev.hash;
    window.location.hash = prev.hash;
    return;
  }
  const fallback = '#/browse';
  pendingRestoreY = scrollByHash.get(fallback) ?? 0;
  currentHash = fallback;
  window.location.hash = fallback;
}

export function navigate(hashPath) {
  recordCurrentScroll();
  const target = normHash(hashPath);
  if (window.location.hash === target) {
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = target;
  }
}

export function taxonUrl(rank, id, hl = '') {
  const base = `#/taxon/${rank}/${encodeURIComponent(id)}`;
  return hl ? `${base}?hl=${encodeURIComponent(hl)}` : base;
}

// Keep live scrollY updated for the active route so even direct <a href="#/..."> clicks remember exact scroll!
if (typeof window !== 'undefined') {
  let scrollTick = false;
  window.addEventListener(
    'scroll',
    () => {
      if (scrollTick) return;
      scrollTick = true;
      requestAnimationFrame(() => {
        scrollTick = false;
        const h = normHash(window.location.hash);
        const y = window.scrollY || document.documentElement.scrollTop || 0;
        scrollByHash.set(h, y);
        if (navStack.length && navStack[navStack.length - 1].hash === h) {
          navStack[navStack.length - 1].scrollY = y;
        }
      });
    },
    { passive: true }
  );
}
