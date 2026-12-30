/* Hong Kong Field Flora — Offline-First Service Worker (v3.22.1) */
const CACHE_NAME = 'hk-flora-v33';
const TILE_CACHE = 'hk-flora-tiles-v1';

const APP_SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon.svg',
  './css/styles.css',
  './js/app.js',
  './js/store.js',
  './js/s2t.js',
  './js/router.js',
  './js/svgIcons.js',
  './js/exif.js',
  './js/mapWidget.js',
  './js/hkTreeApi.js',
  './js/compareModal.js',
  './js/markdown.js',
  './js/tagModal.js',
  './js/tripModal.js',
  './js/dictModal.js',
  './js/vault.js',
  './js/views/browseView.js',
  './js/views/keyView.js',
  './js/views/traitKeyView.js',
  './js/views/detailView.js',
  './js/views/glossaryView.js',
  './js/views/botanyView.js',
  './js/views/mapView.js',
  './js/views/studyView.js',
  './js/views/notebookView.js',
  './data/meta.json',
  './data/index.json',
  './data/traits.json',
  './data/s2t.json',
  './data/top_keys.json',
  './data/family_guides.json',
  './data/apg4_map.json',
  './data/vault_check.enc',
  './data/vault_kfbg.enc',
  './data/vault_en_dict.enc',
  './data/vault_latin_dict.enc',
  './data/vault_hktrees.enc',
  './data/vault_cn_flora.enc',
  './data/vault_mabberley.enc',
  './data/vault_botany.enc',
  './data/vault_hknat.enc',
  './data/vault_hk_classics.enc',
  './data/vault_kubitzki.enc',
  './data/vault_hk_outdoor.enc',
  './data/vault_hk_habitat.enc',
  './data/vault_tw_ferns.enc',
  './data/vault_tw_fern_drawings.enc',
  './data/vault_botany_ferns_imgs.enc',
  './data/vault_hk_insects.enc',
  './data/vault_floral_diagrams.enc',
  './data/vault_floral_imgs.enc',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => ![CACHE_NAME, TILE_CACHE].includes(k))
          .map((k) => caches.delete(k))
      )
    ).then(() => self.clients.claim())
  );
});

/**
 * Verify that a network response is genuinely from our app origin and matches the expected type.
 * Prevents Cloudflare Zero Trust Access login redirects (*.cloudflareaccess.com / HTML gate)
 * from ever overwriting cached offline HTML, JS, CSS, or JSON bundles!
 */
function isAuthenticAppResponse(req, res, pathname) {
  if (!res || !res.ok) return false;
  if (res.type === 'opaqueredirect' || res.type === 'opaque') return false;
  if (res.url) {
    try {
      if (new URL(res.url).origin !== self.location.origin) return false;
    } catch (_) {
      return false;
    }
  }
  const ct = (res.headers.get('content-type') || '').toLowerCase();
  if ((pathname.endsWith('.js') || pathname.endsWith('.css') || pathname.endsWith('.json')) && ct.includes('text/html')) {
    return false;
  }
  return true;
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // 1. Same-origin files:
  //    - Intentional Cloudflare Access re-login (?_reauth=): bypass SW completely so browser follows Access login redirect!
  //    - Cache-busted update probes (?_t= / ?_u=): Go straight to network!
  //    - HTML / JS / CSS / meta.json: Network-first with strict authentic-response guard + Cache fallback
  //    - Large compiled JSON bundles (data/*.json): Cache-first with safe background refresh.
  if (url.origin === self.location.origin) {
    if (url.searchParams.has('_reauth')) {
      return;
    }
    if (url.searchParams.has('_t') || url.searchParams.has('_u')) {
      event.respondWith(fetch(req, { cache: 'no-store' }).catch(() => caches.match(url.pathname)));
      return;
    }

    const p = url.pathname;
    const isCodeOrMeta =
      p.endsWith('/') ||
      p.endsWith('.html') ||
      p.endsWith('.js') ||
      p.endsWith('.css') ||
      p.endsWith('/meta.json');

    if (isCodeOrMeta) {
      event.respondWith(
        fetch(req, { cache: 'no-cache' })
          .then(async (res) => {
            if (isAuthenticAppResponse(req, res, p)) {
              const clone = res.clone();
              caches.open(CACHE_NAME).then((c) => c.put(req, clone));
              return res;
            }
            // Server returned HTTP 404/5xx or Cloudflare Access login redirect: fallback to cached offline app!
            const cached = await caches.match(req);
            if (cached) return cached;
            if (req.mode === 'navigate' || p.endsWith('/') || p.endsWith('.html')) {
              const shell = (await caches.match('./index.html')) || (await caches.match('./'));
              if (shell) return shell;
            }
            return res;
          })
          .catch(async () => {
            const cached = await caches.match(req);
            if (cached) return cached;
            if (req.mode === 'navigate' || p.endsWith('/') || p.endsWith('.html')) {
              const shell = (await caches.match('./index.html')) || (await caches.match('./'));
              if (shell) return shell;
            }
            return new Response('', { status: 504 });
          })
      );
      return;
    }

    event.respondWith(
      caches.match(req).then((cached) => {
        const fetchPromise = fetch(req)
          .then((res) => {
            if (isAuthenticAppResponse(req, res, p)) {
              const clone = res.clone();
              caches.open(CACHE_NAME).then((c) => c.put(req, clone));
              return res;
            }
            return cached || res;
          })
          .catch(() => cached || new Response('', { status: 504 }));
        return cached || fetchPromise;
      })
    );
    return;
  }

  // Note: Do NOT intercept cross-origin herbarium.gov.hk images in SW —
  // letting mobile browsers load cross-origin <img> natively prevents WebKit/iOS opaque-response errors.

  // 2. Map tiles (OSM / OpenTopoMap / HK LandsD): Cache-first once fetched
  if (
    url.hostname.includes('openstreetmap.org') ||
    url.hostname.includes('opentopomap.org') ||
    url.hostname.includes('geodata.gov.hk')
  ) {
    event.respondWith(
      caches.match(req).then((cached) => {
        if (cached) return cached;
        return fetch(req)
          .then((res) => {
            if (res && (res.ok || res.type === 'opaque')) {
              const clone = res.clone();
              caches.open(TILE_CACHE).then((c) => c.put(req, clone));
            }
            return res;
          })
          .catch(() => new Response('', { status: 404 }));
      })
    );
  }
});

// Support 1-click full offline data pre-caching & cache clearing from Notebook/Offline Manager
self.addEventListener('message', (event) => {
  const data = event.data;
  if (!data) return;

  if (data.type === 'SKIP_WAITING') {
    self.skipWaiting();
    return;
  }

  if (data.type === 'PRECACHE_ALL') {
    const assets = Array.isArray(data.assets) ? data.assets : [];
    const force = !!data.force;
    event.waitUntil(
      (async () => {
        const cache = await caches.open(CACHE_NAME);
        const total = assets.length;
        let done = 0;
        let cachedOk = 0;
        for (const relPath of assets) {
          const url = new URL(relPath, self.location.href).href;
          try {
            const existing = force ? null : await cache.match(url);
            if (existing) {
              cachedOk++;
            } else {
              const res = await fetch(url, { cache: force ? 'reload' : 'default' });
              if (res && res.ok) {
                await cache.put(url, res);
                cachedOk++;
              }
            }
          } catch (_) {
            // Continue best-effort
          }
          done++;
          const clients = await self.clients.matchAll();
          for (const client of clients) {
            client.postMessage({ type: 'PRECACHE_PROGRESS', done, total, cachedOk });
          }
        }
        const clients = await self.clients.matchAll();
        for (const client of clients) {
          client.postMessage({ type: 'PRECACHE_DONE', total, cachedOk });
        }
      })()
    );
  }
});
