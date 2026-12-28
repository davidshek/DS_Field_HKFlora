/**
 * Zero-Dependency Interactive Hong Kong Map Widget
 * - Online: renders slippy-map tiles from OpenStreetMap, OpenTopoMap (contours!),
 *   or Hong Kong Lands Department Open Basemap (geodata.gov.hk), cached via SW.
 * - Offline fallback: draws Hong Kong coastline/islands vector outline & major
 *   hiking peaks (Tai Mo Shan, Victoria Peak, Lion Rock, Lantau Peak, Sai Kung, etc.)
 *   so GPS plant pins remain 100% readable in Airplane Mode!
 * - Supports mouse drag/wheel zoom, touch drag & pinch-zoom, tap-to-pick coords,
 *   and marker click callbacks.
 */

const MAX_ZOOM = 21;

const TILE_LAYERS = {
  osm: {
    label: '標準地圖',
    attrib: '© OpenStreetMap contributors',
    maxNativeZoom: 19,
    url: (z, x, y) => `https://tile.openstreetmap.org/${z}/${x}/${y}.png`,
  },
  topo: {
    label: '行山等高線',
    attrib: '© OpenTopoMap (CC-BY-SA)',
    maxNativeZoom: 17,
    url: (z, x, y) => `https://a.tile.opentopomap.org/${z}/${x}/${y}.png`,
  },
  hk: {
    label: '香港地政圖',
    attrib: '© Hong Kong Lands Department',
    maxNativeZoom: 20,
    url: (z, x, y) => `https://mapapi.geodata.gov.hk/gs/api/v1.0.0/xyz/basemap/wgs84/${z}/${x}/${y}.png`,
  },
  offline: {
    label: '純離線輪廓',
    attrib: 'HK Vector Offline Grid',
    maxNativeZoom: 21,
    url: null,
  },
};

// Simplified Hong Kong polygons (NT/Kowloon, HK Island, Lantau Island) for offline vector fallback
const HK_OUTLINES = [
  // New Territories + Kowloon mainland
  [
    [22.52, 113.89], [22.56, 114.12], [22.55, 114.23], [22.46, 114.37],
    [22.37, 114.38], [22.27, 114.30], [22.29, 114.24], [22.31, 114.17],
    [22.33, 114.11], [22.37, 114.02], [22.39, 113.92], [22.46, 113.98],
    [22.52, 113.89],
  ],
  // Hong Kong Island
  [
    [22.28, 114.12], [22.29, 114.20], [22.27, 114.25], [22.21, 114.23],
    [22.22, 114.15], [22.25, 114.12], [22.28, 114.12],
  ],
  // Lantau Island
  [
    [22.24, 113.84], [22.31, 113.94], [22.34, 114.05], [22.27, 114.04],
    [22.22, 113.97], [22.20, 113.85], [22.24, 113.84],
  ],
  // Lamma Island
  [
    [22.24, 114.11], [22.22, 114.14], [22.19, 114.14], [22.21, 114.10], [22.24, 114.11],
  ],
];

const HK_PEAKS = [
  { name: '大帽山', lat: 22.4117, lng: 114.1239 },
  { name: '太平山', lat: 22.2759, lng: 114.1455 },
  { name: '獅子山', lat: 22.3526, lng: 114.1869 },
  { name: '馬鞍山', lat: 22.4094, lng: 114.2528 },
  { name: '鳳凰山', lat: 22.2512, lng: 113.9212 },
  { name: '西貢', lat: 22.3814, lng: 114.2705 },
  { name: '嘉道理', lat: 22.4328, lng: 114.1178 },
  { name: '大潭', lat: 22.2544, lng: 114.2122 },
  { name: '米埔', lat: 22.4955, lng: 114.0397 },
];

function latLngToWorld(lat, lng, zoom) {
  const n = Math.pow(2, zoom) * 256;
  const x = ((lng + 180) / 360) * n;
  const rad = (lat * Math.PI) / 180;
  const y = ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * n;
  return { x, y };
}

function worldToLatLng(wx, wy, zoom) {
  const n = Math.pow(2, zoom) * 256;
  const lng = (wx / n) * 360 - 180;
  const latRad = Math.atan(Math.sinh(Math.PI * (1 - (2 * wy) / n)));
  const lat = (latRad * 180) / Math.PI;
  return { lat, lng };
}

export class HKMapWidget {
  constructor(container, opts = {}) {
    this.container = container;
    this.center = { lat: opts.lat ?? 22.355, lng: opts.lng ?? 114.145 };
    this.zoom = opts.zoom ?? 11;
    this.layer = opts.layer || (navigator.onLine ? 'hk' : 'offline');
    this.markers = opts.markers || []; // [{ id, lat, lng, label, color, data }]
    this.polygons = opts.polygons || [];   // [{ id, rings, bb, fill, stroke, data }]
    this.polylines = opts.polylines || []; // [{ id, lines, bb, color, width, dash, highlight, data }]
    this.poiDots = opts.poiDots || [];     // [{ id, lat, lng, color, r, minZoom, label, highlight, shape, data }]
    this.pickMode = !!opts.pickMode;
    this.picked = opts.picked || null; // { lat, lng }
    this.onPick = opts.onPick || null;
    this.onMarkerClick = opts.onMarkerClick || null;
    this.onFeatureClick = opts.onFeatureClick || null;
    this.onClusterClick = opts.onClusterClick || null;
    this.onMultiPoiClick = opts.onMultiPoiClick || null;
    this.onViewportIdle = opts.onViewportIdle || null;
    this.onFullscreenChange = opts.onFullscreenChange || null;
    this.onGpsUpdate = opts.onGpsUpdate || null;
    this.onGpsError = opts.onGpsError || null;
    this.onGpsStateChange = opts.onGpsStateChange || null;
    this.allowFullscreen = opts.allowFullscreen ?? !opts.compact;
    this.isFullscreen = false;
    this.enableClustering = !!opts.enableClustering;
    this.clusterMaxZoom = opts.clusterMaxZoom ?? 18;
    this.clusterRadiusPx = opts.clusterRadiusPx ?? 34;
    this._renderedClusters = [];
    this._renderedDots = [];
    this.tileCache = new Map();
    this._dragging = false;
    this._moved = false;
    this._pinchDist = null;
    this._idleTimer = null;
    this.userPos = null;       // { lat, lng, accuracy, heading, ts }
    this._gpsMode = 'off';     // 'off' | 'locating' | 'follow' | 'passive'
    this._watchId = null;
    this._pulseTimer = null;
    this._pulseStep = 0;
    this._onKeyDown = (e) => {
      if (e.key === 'Escape' && this.isFullscreen) {
        this.toggleFullscreen(false);
      }
    };

    this._buildDom(opts.compact);
    this._bindEvents();
    this.render();
  }

  _buildDom(compact) {
    this.container.innerHTML = '';
    this.shell = document.createElement('div');
    this.shell.className = `map-shell${compact ? ' compact' : ''}`;

    this.canvas = document.createElement('canvas');
    this.canvas.className = 'map-canvas';
    this.shell.appendChild(this.canvas);

    // Layer switcher
    const layerBar = document.createElement('div');
    layerBar.className = 'map-layer-bar';
    for (const [key, cfg] of Object.entries(TILE_LAYERS)) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = `map-layer-btn${this.layer === key ? ' active' : ''}`;
      b.textContent = cfg.label;
      b.dataset.layer = key;
      b.addEventListener('click', (e) => {
        e.stopPropagation();
        this.layer = key;
        layerBar.querySelectorAll('.map-layer-btn').forEach((x) => x.classList.toggle('active', x.dataset.layer === key));
        this.attribEl.textContent = cfg.attrib;
        this.render();
      });
      layerBar.appendChild(b);
    }
    this.shell.appendChild(layerBar);

    // Zoom, Reset, Fullscreen & Real-Time GPS Locate controls
    const ctrl = document.createElement('div');
    ctrl.className = 'map-controls';
    ctrl.innerHTML = `
      ${this.allowFullscreen ? `<button type="button" class="map-btn map-btn-fs" data-act="fs" title="全螢幕地圖（Esc 退出）" aria-label="全螢幕地圖">⛶</button>` : ''}
      <button type="button" class="map-btn" data-act="in" title="放大（最高 z21）">+</button>
      <button type="button" class="map-btn" data-act="out" title="縮小">−</button>
      <button type="button" class="map-btn" data-act="hk" title="回到全香港視野">🇭🇰</button>
      <button type="button" class="map-btn map-btn-gps" data-act="gps" title="定位現時位置（再按開／關實時 GPS 追蹤）" aria-label="定位現時位置">🎯</button>
    `;
    this.fsBtn = ctrl.querySelector('[data-act="fs"]');
    this.gpsBtn = ctrl.querySelector('[data-act="gps"]');
    ctrl.addEventListener('click', (e) => {
      const act = e.target.closest('button')?.dataset.act;
      if (!act) return;
      e.stopPropagation();
      if (act === 'fs') this.toggleFullscreen();
      else if (act === 'in') this.setZoom(this.zoom + 1);
      else if (act === 'out') this.setZoom(this.zoom - 1);
      else if (act === 'hk') {
        if (this._gpsMode === 'follow') {
          this._gpsMode = 'passive';
          this._syncGpsUi();
        }
        this.center = { lat: 22.355, lng: 114.145 };
        this.zoom = 11;
        this.render();
      } else if (act === 'gps') {
        this.toggleGpsTracking();
      }
    });
    this.shell.appendChild(ctrl);
    if (this.allowFullscreen) {
      window.addEventListener('keydown', this._onKeyDown);
    }

    this.gpsStatusEl = document.createElement('div');
    this.gpsStatusEl.className = 'map-gps-pill';
    this.gpsStatusEl.hidden = true;
    this.gpsStatusEl.addEventListener('click', (e) => {
      e.stopPropagation();
      const act = e.target.closest('[data-gps-act]')?.dataset.gpsAct;
      if (act === 'recenter' && this.userPos) {
        this._gpsMode = 'follow';
        this.setCenter(this.userPos.lat, this.userPos.lng, Math.max(this.zoom, 15));
        this._syncGpsUi();
      } else if (act === 'stop') {
        this.stopGpsTracking(false);
      }
    });
    this.shell.appendChild(this.gpsStatusEl);

    this.attribEl = document.createElement('div');
    this.attribEl.className = 'map-attrib';
    this.attribEl.textContent = TILE_LAYERS[this.layer].attrib;
    this.shell.appendChild(this.attribEl);

    this.popupSlot = document.createElement('div');
    this.shell.appendChild(this.popupSlot);

    this.container.appendChild(this.shell);
    this._resize();
    this._ro = new ResizeObserver(() => {
      this._resize();
      this.render();
    });
    this._ro.observe(this.shell);
  }

  _resize() {
    const rect = this.shell.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    this.w = Math.max(200, Math.round(rect.width));
    this.h = Math.max(200, Math.round(rect.height));
    this.canvas.width = Math.round(this.w * dpr);
    this.canvas.height = Math.round(this.h * dpr);
    this.ctx = this.canvas.getContext('2d');
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  toggleFullscreen(force) {
    if (!this.allowFullscreen) return;
    const next = typeof force === 'boolean' ? force : !this.isFullscreen;
    if (next === this.isFullscreen) return;
    this.isFullscreen = next;
    this.shell.classList.toggle('is-fullscreen', next);
    document.body.classList.toggle('has-map-fullscreen', next);
    if (this.fsBtn) {
      this.fsBtn.textContent = next ? '✕' : '⛶';
      this.fsBtn.classList.toggle('is-active', next);
      this.fsBtn.title = next ? '退出全螢幕（Esc）' : '全螢幕地圖（Esc 退出）';
      this.fsBtn.setAttribute('aria-label', next ? '退出全螢幕' : '全螢幕地圖');
    }
    if (this.onFullscreenChange) this.onFullscreenChange(next);
    requestAnimationFrame(() => {
      this._resize();
      this.render();
      this._scheduleIdle();
    });
  }

  setZoom(z) {
    this.zoom = Math.max(9, Math.min(MAX_ZOOM, Math.round(z)));
    this.render();
    this._scheduleIdle();
  }

  setCenter(lat, lng, zoom) {
    this.center = { lat, lng };
    if (typeof zoom === 'number') this.zoom = Math.max(9, Math.min(MAX_ZOOM, Math.round(zoom)));
    this.render();
    this._scheduleIdle();
  }

  setMarkers(markers) {
    this.markers = markers || [];
    this.render();
  }

  setPolygons(polygons) {
    this.polygons = polygons || [];
    this.render();
  }

  setPolylines(polylines) {
    this.polylines = polylines || [];
    this.render();
  }

  setPoiDots(poiDots) {
    this.poiDots = poiDots || [];
    this.render();
  }

  getBounds() {
    const tl = this._screenToLatLng(0, 0);
    const br = this._screenToLatLng(this.w || 400, this.h || 400);
    return {
      minLat: Math.min(tl.lat, br.lat),
      maxLat: Math.max(tl.lat, br.lat),
      minLng: Math.min(tl.lng, br.lng),
      maxLng: Math.max(tl.lng, br.lng),
      zoom: this.zoom,
    };
  }

  fitBounds(bb, maxZoom = 20) {
    if (!Array.isArray(bb) || bb.length < 4) return;
    const [minLat, minLng, maxLat, maxLng] = bb;
    const lat = (minLat + maxLat) / 2;
    const lng = (minLng + maxLng) / 2;
    const span = Math.max(maxLat - minLat, maxLng - minLng, 0.00025);
    let z = 11;
    if (span < 0.0005) z = 20;
    else if (span < 0.0012) z = 19;
    else if (span < 0.0025) z = 18;
    else if (span < 0.005) z = 17;
    else if (span < 0.01) z = 16;
    else if (span < 0.02) z = 15;
    else if (span < 0.045) z = 14;
    else if (span < 0.09) z = 13;
    else if (span < 0.19) z = 12;
    this.setCenter(lat, lng, Math.min(maxZoom, z));
  }

  _scheduleIdle() {
    if (!this.onViewportIdle) return;
    clearTimeout(this._idleTimer);
    this._idleTimer = setTimeout(() => {
      if (this.onViewportIdle) this.onViewportIdle(this.getBounds());
    }, 900);
  }

  setPicked(lat, lng) {
    this.picked = (typeof lat === 'number' && typeof lng === 'number') ? { lat, lng } : null;
    this.render();
  }

  _syncGpsUi() {
    if (this.gpsBtn) {
      this.gpsBtn.classList.toggle('is-locating', this._gpsMode === 'locating');
      this.gpsBtn.classList.toggle('is-follow', this._gpsMode === 'follow');
      this.gpsBtn.classList.toggle('is-passive', this._gpsMode === 'passive');
      this.gpsBtn.title =
        this._gpsMode === 'follow'
          ? '實時 GPS 跟隨中（再按停止追蹤）'
          : this._gpsMode === 'passive'
            ? 'GPS 定位中（按此回到現時位置）'
            : this._gpsMode === 'locating'
              ? '正在取得 GPS 定位…（按此取消）'
              : '定位現時位置（開／關實時 GPS 追蹤）';
    }
    if (!this.gpsStatusEl) return;
    if (this._gpsMode === 'off') {
      this.gpsStatusEl.hidden = true;
      this.gpsStatusEl.innerHTML = '';
      return;
    }
    this.gpsStatusEl.hidden = false;
    if (this._gpsMode === 'locating') {
      this.gpsStatusEl.innerHTML = `
        <span>📡 正在搜尋 GPS 定位…</span>
        <button type="button" class="map-gps-mini" data-gps-act="stop">取消</button>
      `;
      return;
    }
    const acc = this.userPos?.accuracy ? `±${Math.round(this.userPos.accuracy)}m` : '';
    const coords = this.userPos ? `${this.userPos.lat.toFixed(5)}, ${this.userPos.lng.toFixed(5)}` : '';
    if (this._gpsMode === 'follow') {
      this.gpsStatusEl.innerHTML = `
        <span>🔵 實時跟隨${acc ? ` · ${acc}` : ''} <small style="opacity:0.8;">(${coords})</small></span>
        <button type="button" class="map-gps-mini" data-gps-act="stop">停止</button>
      `;
    } else {
      this.gpsStatusEl.innerHTML = `
        <span>📍 實時定位中${acc ? ` · ${acc}` : ''}</span>
        <button type="button" class="map-gps-mini primary" data-gps-act="recenter">置中</button>
        <button type="button" class="map-gps-mini" data-gps-act="stop">停止</button>
      `;
    }
  }

  toggleGpsTracking() {
    if (this._gpsMode === 'off') {
      this.startGpsTracking();
    } else if (this._gpsMode === 'passive' && this.userPos) {
      this._gpsMode = 'follow';
      this.setCenter(this.userPos.lat, this.userPos.lng, Math.max(this.zoom, 15));
      this._syncGpsUi();
      if (this.onGpsStateChange) this.onGpsStateChange('follow', this.userPos);
    } else {
      this.stopGpsTracking(false);
    }
  }

  startGpsTracking() {
    if (!navigator.geolocation) {
      if (this.onGpsError) this.onGpsError('此瀏覽器不支援 GPS 定位功能');
      return;
    }
    this._gpsMode = 'locating';
    this._syncGpsUi();
    if (this.onGpsStateChange) this.onGpsStateChange('locating', null);

    let firstFix = true;
    const onPos = (pos) => {
      const lat = Number(pos.coords.latitude.toFixed(6));
      const lng = Number(pos.coords.longitude.toFixed(6));
      const accuracy = typeof pos.coords.accuracy === 'number' ? pos.coords.accuracy : 30;
      const heading = typeof pos.coords.heading === 'number' && !Number.isNaN(pos.coords.heading) ? pos.coords.heading : null;
      this.userPos = { lat, lng, accuracy, heading, ts: Date.now() };

      if (firstFix) {
        firstFix = false;
        this._gpsMode = 'follow';
        this.center = { lat, lng };
        this.zoom = Math.max(this.zoom, 15);
        if (this.pickMode) {
          this.picked = { lat, lng };
          if (this.onPick) this.onPick(this.picked);
        }
        if (this.onGpsStateChange) this.onGpsStateChange('follow', this.userPos);
      } else if (this._gpsMode === 'follow') {
        this.center = { lat, lng };
      }

      if (!this._pulseTimer) {
        this._pulseTimer = setInterval(() => {
          this._pulseStep = (this._pulseStep + 1) % 16;
          this.render();
        }, 140);
      }
      this._syncGpsUi();
      this.render();
      if (this.onGpsUpdate) this.onGpsUpdate(this.userPos);
    };

    const onErr = (err) => {
      const code = err?.code;
      let msg = '無法取得現時 GPS 定位，請檢查裝置位置權限';
      if (code === 1) msg = '瀏覽器未獲授權存取位置，請於網址列或系統設定允許定位權限';
      else if (code === 2) msg = '暫時偵測唔到 GPS 訊號，請移至較空曠位置再試';
      else if (code === 3) msg = 'GPS 定位逾時，請稍後再按 🎯 重試';
      if (location.protocol === 'http:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
        msg = '⚠️ 手機瀏覽器要求 HTTPS 安全連線方可使用實時 GPS 定位（GitHub Pages 支援）';
      }
      this.stopGpsTracking(true);
      if (this.onGpsError) this.onGpsError(msg);
    };

    this._watchId = navigator.geolocation.watchPosition(onPos, onErr, {
      enableHighAccuracy: true,
      maximumAge: 5000,
      timeout: 15000,
    });
  }

  stopGpsTracking(silent = false) {
    if (this._watchId != null && navigator.geolocation) {
      try { navigator.geolocation.clearWatch(this._watchId); } catch (_) {}
    }
    this._watchId = null;
    if (this._pulseTimer) {
      clearInterval(this._pulseTimer);
      this._pulseTimer = null;
    }
    const prev = this._gpsMode;
    this._gpsMode = 'off';
    this.userPos = null;
    this._syncGpsUi();
    this.render();
    if (!silent && prev !== 'off' && this.onGpsStateChange) {
      this.onGpsStateChange('off', null);
    }
  }

  _screenToLatLng(sx, sy) {
    const cw = latLngToWorld(this.center.lat, this.center.lng, this.zoom);
    const wx = cw.x + (sx - this.w / 2);
    const wy = cw.y + (sy - this.h / 2);
    return worldToLatLng(wx, wy, this.zoom);
  }

  _latLngToScreen(lat, lng) {
    const cw = latLngToWorld(this.center.lat, this.center.lng, this.zoom);
    const pt = latLngToWorld(lat, lng, this.zoom);
    return { x: this.w / 2 + (pt.x - cw.x), y: this.h / 2 + (pt.y - cw.y) };
  }

  _bindEvents() {
    const startDrag = (x, y) => {
      this._dragging = true;
      this._moved = false;
      this._lastX = x;
      this._lastY = y;
    };
    const moveDrag = (x, y) => {
      if (!this._dragging) return;
      const dx = x - this._lastX;
      const dy = y - this._lastY;
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
        this._moved = true;
        if (this._gpsMode === 'follow') {
          this._gpsMode = 'passive';
          this._syncGpsUi();
        }
      }
      this._lastX = x;
      this._lastY = y;
      const cw = latLngToWorld(this.center.lat, this.center.lng, this.zoom);
      this.center = worldToLatLng(cw.x - dx, cw.y - dy, this.zoom);
      this.render();
    };
    const endDrag = (clientX, clientY) => {
      if (!this._dragging) return;
      this._dragging = false;
      if (!this._moved) {
        const rect = this.canvas.getBoundingClientRect();
        this._handleTap(clientX - rect.left, clientY - rect.top);
      } else {
        this._scheduleIdle();
      }
    };

    this.canvas.addEventListener('mousedown', (e) => startDrag(e.clientX, e.clientY));
    window.addEventListener('mousemove', (e) => moveDrag(e.clientX, e.clientY));
    window.addEventListener('mouseup', (e) => endDrag(e.clientX, e.clientY));
    this.canvas.addEventListener('wheel', (e) => {
      e.preventDefault();
      this.setZoom(this.zoom + (e.deltaY < 0 ? 1 : -1));
    }, { passive: false });

    // Touch drag & pinch-to-zoom
    this.canvas.addEventListener('touchstart', (e) => {
      if (e.touches.length === 1) {
        startDrag(e.touches[0].clientX, e.touches[0].clientY);
      } else if (e.touches.length === 2) {
        this._dragging = false;
        this._pinchDist = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
      }
    }, { passive: true });

    this.canvas.addEventListener('touchmove', (e) => {
      if (e.touches.length === 1 && this._dragging) {
        e.preventDefault();
        moveDrag(e.touches[0].clientX, e.touches[0].clientY);
      } else if (e.touches.length === 2 && this._pinchDist) {
        e.preventDefault();
        const d = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
        if (d / this._pinchDist > 1.32) {
          this.setZoom(this.zoom + 1);
          this._pinchDist = d;
        } else if (d / this._pinchDist < 0.75) {
          this.setZoom(this.zoom - 1);
          this._pinchDist = d;
        }
      }
    }, { passive: false });

    this.canvas.addEventListener('touchend', (e) => {
      if (e.changedTouches.length === 1 && this._dragging) {
        endDrag(e.changedTouches[0].clientX, e.changedTouches[0].clientY);
      }
      if (e.touches.length < 2) this._pinchDist = null;
    });
  }

  _handleTap(sx, sy) {
    // 1. Check personal sighting pin markers first
    if (this.onMarkerClick && this.markers.length) {
      let best = null;
      let bestDist = 26;
      for (const m of this.markers) {
        if (typeof m.lat !== 'number' || typeof m.lng !== 'number') continue;
        const p = this._latLngToScreen(m.lat, m.lng);
        const d = Math.hypot(sx - p.x, sy - (p.y - 10));
        if (d < bestDist) {
          bestDist = d;
          best = m;
        }
      }
      if (best) {
        this.onMarkerClick(best);
        return;
      }
    }

    // 2. Check rendered Clusters & vector POI dots, polylines, and habitat polygons (v3.14.1)
    if (this.onFeatureClick || this.onClusterClick || this.onMultiPoiClick) {
      // 2a. Cluster bubbles first
      if (this._renderedClusters.length) {
        let bestCl = null;
        let bestClD = 999;
        for (const cl of this._renderedClusters) {
          const d = Math.hypot(sx - cl.x, sy - cl.y);
          if (d <= cl.r + 7 && d < bestClD) {
            bestClD = d;
            bestCl = cl;
          }
        }
        if (bestCl) {
          if (this.onClusterClick) {
            this.onClusterClick(bestCl);
          } else {
            this.setCenter(bestCl.lat, bestCl.lng, Math.min(MAX_ZOOM, this.zoom + 2));
          }
          return;
        }
      }

      // 2b. Individual rendered POI dots — collect ALL nearby dots within 20px so overlapping trees are always selectable!
      if (this._renderedDots.length) {
        const nearby = [];
        for (const rd of this._renderedDots) {
          const d = Math.hypot(sx - rd.x, sy - rd.y);
          if (d <= 20) nearby.push({ dot: rd.dot, d });
        }
        if (nearby.length) {
          nearby.sort((a, b) => a.d - b.d);
          if (nearby.length >= 2 && this.onMultiPoiClick) {
            this.onMultiPoiClick(nearby.map((x) => x.dot));
            return;
          }
          if (this.onFeatureClick) {
            this.onFeatureClick('poi', nearby[0].dot);
            return;
          }
        }
      }

      if (this.polylines.length) {
        let bestLine = null;
        let bestDist = 11;
        const tapLL = this._screenToLatLng(sx, sy);
        for (const pl of this.polylines) {
          const bb = pl.bb;
          if (bb && (tapLL.lat < bb[0] - 0.02 || tapLL.lat > bb[2] + 0.02 || tapLL.lng < bb[1] - 0.02 || tapLL.lng > bb[3] + 0.02)) {
            continue;
          }
          for (const seg of pl.lines || []) {
            for (let i = 1; i < seg.length; i++) {
              const p1 = this._latLngToScreen(seg[i - 1][0], seg[i - 1][1]);
              const p2 = this._latLngToScreen(seg[i][0], seg[i][1]);
              const d = _distToSegment(sx, sy, p1.x, p1.y, p2.x, p2.y);
              if (d < bestDist) {
                bestDist = d;
                bestLine = pl;
              }
            }
          }
        }
        if (bestLine) {
          this.onFeatureClick('polyline', bestLine);
          return;
        }
      }

      if (this.polygons.length) {
        const tapLL = this._screenToLatLng(sx, sy);
        for (const pg of this.polygons) {
          const bb = pg.bb;
          if (bb && (tapLL.lat < bb[0] || tapLL.lat > bb[2] || tapLL.lng < bb[1] || tapLL.lng > bb[3])) {
            continue;
          }
          for (const ring of pg.rings || []) {
            if (_pointInRing(tapLL.lat, tapLL.lng, ring)) {
              this.onFeatureClick('polygon', pg);
              return;
            }
          }
        }
      }
    }

    if (this.pickMode) {
      const ll = this._screenToLatLng(sx, sy);
      this.picked = {
        lat: Number(ll.lat.toFixed(6)),
        lng: Number(ll.lng.toFixed(6)),
      };
      this.render();
      if (this.onPick) this.onPick(this.picked);
    }
  }

  _drawOfflineHK(ctx) {
    const dark = document.documentElement.dataset.theme === 'dark';
    ctx.fillStyle = dark ? '#142428' : '#CFE3E6';
    ctx.fillRect(0, 0, this.w, this.h);

    // Subtle lat/lng grid
    ctx.strokeStyle = dark ? 'rgba(255,255,255,0.06)' : 'rgba(26,36,32,0.08)';
    ctx.lineWidth = 1;
    for (let lat = 22.15; lat <= 22.6; lat += 0.05) {
      const p1 = this._latLngToScreen(lat, 113.8);
      const p2 = this._latLngToScreen(lat, 114.45);
      ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); ctx.stroke();
    }
    for (let lng = 113.85; lng <= 114.45; lng += 0.05) {
      const p1 = this._latLngToScreen(22.15, lng);
      const p2 = this._latLngToScreen(22.6, lng);
      ctx.beginPath(); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); ctx.stroke();
    }

    // Draw Hong Kong land polygons
    ctx.fillStyle = dark ? '#243A30' : '#E7E4D5';
    ctx.strokeStyle = dark ? '#4F7765' : '#8A9689';
    ctx.lineWidth = 1.5;
    for (const poly of HK_OUTLINES) {
      ctx.beginPath();
      poly.forEach(([lat, lng], i) => {
        const p = this._latLngToScreen(lat, lng);
        if (i === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      });
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }

    // Draw HK hiking reference peaks
    ctx.font = '600 11px sans-serif';
    ctx.textAlign = 'center';
    for (const pk of HK_PEAKS) {
      const p = this._latLngToScreen(pk.lat, pk.lng);
      if (p.x < -30 || p.x > this.w + 30 || p.y < -20 || p.y > this.h + 20) continue;
      ctx.fillStyle = dark ? '#79B694' : '#3B6E52';
      ctx.beginPath();
      ctx.moveTo(p.x, p.y - 5);
      ctx.lineTo(p.x - 4, p.y + 3);
      ctx.lineTo(p.x + 4, p.y + 3);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = dark ? '#B7C5BC' : '#3C4A42';
      ctx.fillText(pk.name, p.x, p.y + 14);
    }
  }

  _getOrLoadTile(layerKey, layerCfg, z, wx, ty) {
    const key = `${layerKey}/${z}/${wx}/${ty}`;
    let img = this.tileCache.get(key);
    if (!img) {
      img = new Image();
      img.crossOrigin = 'anonymous';
      img._loaded = false;
      img._failed = false;
      img.onload = () => {
        if (img.naturalWidth > 0 && img.naturalHeight > 0) {
          img._loaded = true;
        } else {
          img._failed = true;
        }
        this.render();
      };
      img.onerror = () => {
        img._failed = true;
        this.render();
      };
      img.src = layerCfg.url(z, wx, ty);
      this.tileCache.set(key, img);
    }
    return img;
  }

  _drawParentFallback(ctx, layerKey, layerCfg, tileZ, wx, ty, dx, dy, tileSpan, triggerLoad) {
    for (let pz = tileZ - 1; pz >= Math.max(10, tileZ - 4); pz--) {
      const shift = tileZ - pz;
      const factor = 1 << shift;
      const px = Math.floor(wx / factor);
      const py = Math.floor(ty / factor);
      const pKey = `${layerKey}/${pz}/${px}/${py}`;
      let pImg = this.tileCache.get(pKey);
      if (!pImg && triggerLoad && pz === tileZ - 1) {
        pImg = this._getOrLoadTile(layerKey, layerCfg, pz, px, py);
      }
      if (pImg && pImg._loaded && !pImg._failed && pImg.naturalWidth > 0) {
        const subX = wx - px * factor;
        const subY = ty - py * factor;
        const sw = pImg.naturalWidth / factor;
        const sh = pImg.naturalHeight / factor;
        ctx.drawImage(pImg, subX * sw, subY * sh, sw, sh, dx, dy, tileSpan, tileSpan);
        return true;
      }
    }
    return false;
  }

  _drawTiles(ctx) {
    const layerCfg = TILE_LAYERS[this.layer];
    if (!layerCfg || !layerCfg.url) return;
    const nativeMax = layerCfg.maxNativeZoom || 19;
    const tileZ = Math.min(this.zoom, nativeMax);
    const overScale = Math.pow(2, this.zoom - tileZ);
    const tileSpan = 256 * overScale;

    const cwFull = latLngToWorld(this.center.lat, this.center.lng, this.zoom);
    const minX = Math.floor((cwFull.x - this.w / 2) / tileSpan);
    const maxX = Math.floor((cwFull.x + this.w / 2) / tileSpan);
    const minY = Math.floor((cwFull.y - this.h / 2) / tileSpan);
    const maxY = Math.floor((cwFull.y + this.h / 2) / tileSpan);
    const maxTile = Math.pow(2, tileZ);

    ctx.save();
    ctx.imageSmoothingEnabled = true;
    for (let tx = minX; tx <= maxX; tx++) {
      for (let ty = minY; ty <= maxY; ty++) {
        if (ty < 0 || ty >= maxTile) continue;
        const wx = ((tx % maxTile) + maxTile) % maxTile;
        const dx = Math.floor(this.w / 2 + (tx * tileSpan - cwFull.x));
        const dy = Math.floor(this.h / 2 + (ty * tileSpan - cwFull.y));
        const dw = Math.ceil(tileSpan) + 1;

        const img = this._getOrLoadTile(this.layer, layerCfg, tileZ, wx, ty);
        if (img._loaded && !img._failed && img.naturalWidth > 0) {
          ctx.drawImage(img, dx, dy, dw, dw);
        } else {
          const drewParent = this._drawParentFallback(ctx, this.layer, layerCfg, tileZ, wx, ty, dx, dy, dw, img._failed);
          // Resilient fallback to OSM when HK LandsD / OpenTopoMap returns HTTP 204/error (e.g. maintenance window)
          if (!drewParent && img._failed && this.layer !== 'osm' && TILE_LAYERS.osm?.url) {
            const fbCfg = TILE_LAYERS.osm;
            const fbZ = Math.min(this.zoom, fbCfg.maxNativeZoom || 19);
            const fbShift = this.zoom - fbZ;
            const fbSpan = 256 * Math.pow(2, fbShift);
            const fbMax = Math.pow(2, fbZ);
            // Map current tile center into OSM tile space & draw exact cropped tile
            const tileMidX = (tx + 0.5) * tileSpan;
            const tileMidY = (ty + 0.5) * tileSpan;
            const fbTx = ((Math.floor(tileMidX / fbSpan) % fbMax) + fbMax) % fbMax;
            const fbTy = Math.floor(tileMidY / fbSpan);
            if (fbTy >= 0 && fbTy < fbMax) {
              const fbImg = this._getOrLoadTile('osm', fbCfg, fbZ, fbTx, fbTy);
              const fbDx = Math.floor(this.w / 2 + (Math.floor(tileMidX / fbSpan) * fbSpan - cwFull.x));
              const fbDy = Math.floor(this.h / 2 + (fbTy * fbSpan - cwFull.y));
              const fbDw = Math.ceil(fbSpan) + 1;
              if (fbImg._loaded && !fbImg._failed && fbImg.naturalWidth > 0) {
                ctx.drawImage(fbImg, fbDx, fbDy, fbDw, fbDw);
              } else {
                this._drawParentFallback(ctx, 'osm', fbCfg, fbZ, fbTx, fbTy, fbDx, fbDy, fbDw, fbImg._failed);
              }
            }
          }
        }
      }
    }
    ctx.restore();
  }

  _drawPin(ctx, x, y, color, label = '') {
    ctx.save();
    ctx.translate(x, y);
    // Drop shadow
    ctx.fillStyle = 'rgba(0,0,0,0.22)';
    ctx.beginPath();
    ctx.ellipse(0, 1, 7, 3, 0, 0, Math.PI * 2);
    ctx.fill();
    // Pin body
    ctx.fillStyle = color;
    ctx.strokeStyle = '#FFFDF9';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.bezierCurveTo(-11, -12, -12, -24, 0, -26);
    ctx.bezierCurveTo(12, -24, 11, -12, 0, 0);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    // Center dot
    ctx.fillStyle = '#FFFDF9';
    ctx.beginPath();
    ctx.arc(0, -16, 4, 0, Math.PI * 2);
    ctx.fill();
    if (label) {
      ctx.font = '700 11px sans-serif';
      const tw = ctx.measureText(label).width;
      ctx.fillStyle = 'rgba(26, 36, 32, 0.85)';
      ctx.fillRect(-tw / 2 - 5, -46, tw + 10, 17);
      ctx.fillStyle = '#FFFDF9';
      ctx.textAlign = 'center';
      ctx.fillText(label, 0, -34);
    }
    ctx.restore();
  }

  _drawUserLocation(ctx) {
    if (!this.userPos) return;
    const { lat, lng, accuracy } = this.userPos;
    const p = this._latLngToScreen(lat, lng);
    if (p.x < -120 || p.x > this.w + 120 || p.y < -120 || p.y > this.h + 120) return;

    // Metric-accurate GPS accuracy radius at current latitude & zoom
    const mPerPx = (156543.03392 * Math.cos((lat * Math.PI) / 180)) / Math.pow(2, this.zoom);
    const accPx = Math.min(180, Math.max(14, (accuracy || 25) / Math.max(mPerPx, 0.01)));

    ctx.save();
    // Translucent accuracy circle
    ctx.beginPath();
    ctx.arc(p.x, p.y, accPx, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(29, 111, 232, 0.14)';
    ctx.fill();
    ctx.strokeStyle = 'rgba(29, 111, 232, 0.42)';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Animated pulsing halo ring
    const t = this._pulseStep / 16;
    const haloR = 8 + t * 16;
    const haloAlpha = Math.max(0, 0.55 * (1 - t));
    ctx.beginPath();
    ctx.arc(p.x, p.y, haloR, 0, Math.PI * 2);
    ctx.strokeStyle = `rgba(29, 111, 232, ${haloAlpha.toFixed(2)})`;
    ctx.lineWidth = 2;
    ctx.stroke();

    // Crisp white-bordered solid blue dot
    ctx.shadowColor = 'rgba(0, 0, 0, 0.28)';
    ctx.shadowBlur = 5;
    ctx.beginPath();
    ctx.arc(p.x, p.y, 7, 0, Math.PI * 2);
    ctx.fillStyle = '#1D6FE8';
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.strokeStyle = '#FFFFFF';
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.restore();
  }

  _drawVectorOverlays(ctx) {
    const vp = this.getBounds();
    const padLat = (vp.maxLat - vp.minLat) * 0.08;
    const padLng = (vp.maxLng - vp.minLng) * 0.08;
    const vMinLa = vp.minLat - padLat;
    const vMaxLa = vp.maxLat + padLat;
    const vMinLn = vp.minLng - padLng;
    const vMaxLn = vp.maxLng + padLng;

    // 1. Polygons (Terrestrial Habitat Map)
    if (this.polygons.length) {
      ctx.save();
      for (const pg of this.polygons) {
        const bb = pg.bb;
        if (bb && (bb[2] < vMinLa || bb[0] > vMaxLa || bb[3] < vMinLn || bb[1] > vMaxLn)) continue;
        ctx.fillStyle = pg.fill || 'rgba(45, 138, 86, 0.28)';
        ctx.strokeStyle = pg.stroke || 'rgba(30, 77, 59, 0.45)';
        ctx.lineWidth = this.zoom >= 13 ? 1 : 0.6;
        for (const ring of pg.rings || []) {
          if (ring.length < 3) continue;
          ctx.beginPath();
          for (let i = 0; i < ring.length; i++) {
            const p = this._latLngToScreen(ring[i][0], ring[i][1]);
            if (i === 0) ctx.moveTo(p.x, p.y);
            else ctx.lineTo(p.x, p.y);
          }
          ctx.closePath();
          ctx.fill();
          if (this.zoom >= 12) ctx.stroke();
        }
      }
      ctx.restore();
    }

    // 2. Polylines (Hiking Trails, Geopark Routes, Eco Streams, MTB, Closed Trails)
    if (this.polylines.length) {
      ctx.save();
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      for (const pl of this.polylines) {
        const bb = pl.bb;
        if (bb && (bb[2] < vMinLa || bb[0] > vMaxLa || bb[3] < vMinLn || bb[1] > vMaxLn)) continue;
        const w = (pl.width || 2.5) + (pl.highlight ? 2.5 : 0);
        // Subtle white halo for trail readability over topographic basemap
        ctx.setLineDash([]);
        ctx.strokeStyle = pl.highlight ? 'rgba(255, 255, 255, 0.96)' : 'rgba(255, 255, 255, 0.72)';
        ctx.lineWidth = w + 2.2;
        for (const seg of pl.lines || []) {
          if (seg.length < 2) continue;
          ctx.beginPath();
          for (let i = 0; i < seg.length; i++) {
            const p = this._latLngToScreen(seg[i][0], seg[i][1]);
            if (i === 0) ctx.moveTo(p.x, p.y);
            else ctx.lineTo(p.x, p.y);
          }
          ctx.stroke();
        }
        // Main colored stroke
        ctx.strokeStyle = pl.color || '#C2410C';
        ctx.lineWidth = w;
        if (pl.dash) ctx.setLineDash(pl.dash);
        for (const seg of pl.lines || []) {
          if (seg.length < 2) continue;
          ctx.beginPath();
          for (let i = 0; i < seg.length; i++) {
            const p = this._latLngToScreen(seg[i][0], seg[i][1]);
            if (i === 0) ctx.moveTo(p.x, p.y);
            else ctx.lineTo(p.x, p.y);
          }
          ctx.stroke();
        }
      }
      ctx.restore();
    }

    // 3. POI Dots (Tree Walks, OVT, Distance Posts, Facilities, Live Trees) with smart Clustering!
    this._renderedClusters = [];
    this._renderedDots = [];
    if (this.poiDots.length) {
      ctx.save();
      const drawnLabelBoxes = [];
      const shouldCluster = this.enableClustering && this.zoom <= this.clusterMaxZoom;
      const cellPx = Math.max(28, this.clusterRadiusPx || 36);
      const singles = [];
      const highlighted = [];
      const buckets = new Map();

      for (const dot of this.poiDots) {
        if (this.zoom < (dot.minZoom || 9)) continue;
        if (dot.lat < vMinLa || dot.lat > vMaxLa || dot.lng < vMinLn || dot.lng > vMaxLn) continue;
        const p = this._latLngToScreen(dot.lat, dot.lng);
        if (p.x < -30 || p.x > this.w + 30 || p.y < -30 || p.y > this.h + 30) continue;

        if (dot.highlight) {
          highlighted.push({ dot, x: p.x, y: p.y });
          continue;
        }
        if (shouldCluster && dot.clusterable !== false) {
          const bk = `${Math.floor(p.x / cellPx)},${Math.floor(p.y / cellPx)}`;
          let b = buckets.get(bk);
          if (!b) {
            b = {
              items: [],
              sumX: 0,
              sumY: 0,
              sumLat: 0,
              sumLng: 0,
              minLat: 99,
              maxLat: -99,
              minLng: 999,
              maxLng: -999,
              colorCounts: new Map(),
            };
            buckets.set(bk, b);
          }
          b.items.push(dot);
          b.sumX += p.x;
          b.sumY += p.y;
          b.sumLat += dot.lat;
          b.sumLng += dot.lng;
          if (dot.lat < b.minLat) b.minLat = dot.lat;
          if (dot.lat > b.maxLat) b.maxLat = dot.lat;
          if (dot.lng < b.minLng) b.minLng = dot.lng;
          if (dot.lng > b.maxLng) b.maxLng = dot.lng;
          const col = dot.color || '#15803D';
          b.colorCounts.set(col, (b.colorCounts.get(col) || 0) + 1);
        } else {
          singles.push({ dot, x: p.x, y: p.y });
        }
      }

      // Separate 1-item buckets into singles, keep 2+ buckets as clusters
      const rawClusters = [];
      for (const b of buckets.values()) {
        if (b.items.length === 1) {
          singles.push({ dot: b.items[0], x: b.sumX, y: b.sumY });
        } else {
          rawClusters.push(b);
        }
      }

      // 2nd-pass merge: merge any adjacent-cell cluster bubbles whose circles would overlap!
      const mergedBuckets = [];
      for (const b of rawClusters) {
        const bx = b.sumX / b.items.length;
        const by = b.sumY / b.items.length;
        const br = Math.min(22, Math.max(12, Math.round(10.5 + Math.log10(b.items.length) * 4.8)));
        let mergedInto = null;
        for (const mb of mergedBuckets) {
          const mx = mb.sumX / mb.items.length;
          const my = mb.sumY / mb.items.length;
          const mr = Math.min(22, Math.max(12, Math.round(10.5 + Math.log10(mb.items.length) * 4.8)));
          if (Math.hypot(bx - mx, by - my) < br + mr + 6) {
            mergedInto = mb;
            break;
          }
        }
        if (mergedInto) {
          for (const it of b.items) mergedInto.items.push(it);
          mergedInto.sumX += b.sumX;
          mergedInto.sumY += b.sumY;
          mergedInto.sumLat += b.sumLat;
          mergedInto.sumLng += b.sumLng;
          if (b.minLat < mergedInto.minLat) mergedInto.minLat = b.minLat;
          if (b.maxLat > mergedInto.maxLat) mergedInto.maxLat = b.maxLat;
          if (b.minLng < mergedInto.minLng) mergedInto.minLng = b.minLng;
          if (b.maxLng > mergedInto.maxLng) mergedInto.maxLng = b.maxLng;
          for (const [col, cnt] of b.colorCounts.entries()) {
            mergedInto.colorCounts.set(col, (mergedInto.colorCounts.get(col) || 0) + cnt);
          }
        } else {
          mergedBuckets.push(b);
        }
      }

      const clusters = mergedBuckets.map((b) => {
        const n = b.items.length;
        let domColor = '#15803D';
        let bestC = 0;
        for (const [col, cnt] of b.colorCounts.entries()) {
          if (cnt > bestC) { bestC = cnt; domColor = col; }
        }
        const cr = Math.min(22, Math.max(12, Math.round(10.5 + Math.log10(n) * 4.8)));
        return {
          x: b.sumX / n,
          y: b.sumY / n,
          r: cr,
          lat: b.sumLat / n,
          lng: b.sumLng / n,
          count: n,
          items: b.items,
          color: domColor,
          bb: [b.minLat, b.minLng, b.maxLat, b.maxLng],
        };
      });

      const drawSingleDot = (entry) => {
        const { dot, x, y } = entry;
        this._renderedDots.push(entry);
        const r = (dot.r || 5) + (dot.highlight ? 3.5 : (this.zoom >= 19 ? 1.5 : 0));
        ctx.fillStyle = dot.color || '#15803D';
        ctx.strokeStyle = dot.highlight ? '#F59E0B' : '#FFFFFF';
        ctx.lineWidth = dot.highlight ? 2.6 : 1.6;
        ctx.beginPath();
        if (dot.shape === 'diamond') {
          ctx.moveTo(x, y - r - 1);
          ctx.lineTo(x + r + 1, y);
          ctx.lineTo(x, y + r + 1);
          ctx.lineTo(x - r - 1, y);
          ctx.closePath();
        } else if (dot.shape === 'square') {
          ctx.rect(x - r, y - r, r * 2, r * 2);
        } else if (dot.shape === 'triangle') {
          const hr = r + 2.2;
          ctx.moveTo(x, y - hr);
          ctx.lineTo(x + hr * 0.96, y + hr * 0.78);
          ctx.lineTo(x - hr * 0.96, y + hr * 0.78);
          ctx.closePath();
        } else {
          ctx.arc(x, y, r, 0, Math.PI * 2);
        }
        ctx.fill();
        ctx.stroke();

        // Exact 2D bounding-box collision check: ZERO overlapping text labels at any zoom!
        const lblMinZ = dot.labelMinZoom ?? 15;
        const maxLblLen = dot.shape === 'triangle' ? 26 : 16;
        const showLbl = dot.label && (dot.highlight || (this.zoom >= lblMinZ && dot.label.length <= maxLblLen));
        if (showLbl) {
          ctx.font = dot.highlight ? '700 11px sans-serif' : '600 10px sans-serif';
          const tw = ctx.measureText(dot.label).width;
          const bx1 = x - tw / 2 - 4;
          const by1 = y - r - 18;
          const bx2 = x + tw / 2 + 4;
          const by2 = by1 + 15;
          const pad = 5;
          const collides = !dot.highlight && drawnLabelBoxes.some(
            (b) => !(bx2 + pad < b.x1 || bx1 - pad > b.x2 || by2 + pad < b.y1 || by1 - pad > b.y2)
          );
          if (!collides) {
            drawnLabelBoxes.push({ x1: bx1, y1: by1, x2: bx2, y2: by2 });
            ctx.fillStyle = dot.highlight ? 'rgba(20, 34, 28, 0.92)' : 'rgba(255, 253, 249, 0.92)';
            ctx.fillRect(bx1, by1, bx2 - bx1, 15);
            ctx.fillStyle = dot.highlight ? '#FFFDF9' : '#1A2420';
            ctx.textAlign = 'center';
            ctx.fillText(dot.label, x, y - r - 7);
          }
        }
      };

      // z20-z21 Spiderfy: fan out identical/near-identical GPS dots into a neat mini-ring with spokes
      // so clicking '🔍 再放大散開' visibly separates overlapping trees into individually clickable dots!
      if (!shouldCluster && this.zoom >= 20 && singles.length >= 2) {
        const microCells = new Map();
        for (const s of singles) {
          const mk = `${Math.round(s.x / 10)},${Math.round(s.y / 10)}`;
          let g = microCells.get(mk);
          if (!g) { g = []; microCells.set(mk, g); }
          g.push(s);
        }
        ctx.save();
        for (const grp of microCells.values()) {
          if (grp.length < 2) continue;
          const ax = grp.reduce((acc, s) => acc + s.x, 0) / grp.length;
          const ay = grp.reduce((acc, s) => acc + s.y, 0) / grp.length;
          const n = grp.length;
          for (let i = 0; i < n; i++) {
            const ringIdx = i < 10 ? 0 : 1;
            const ringCount = ringIdx === 0 ? Math.min(n, 10) : (n - 10);
            const posInRing = ringIdx === 0 ? i : (i - 10);
            const rad = ringIdx === 0 ? Math.min(28, 15 + ringCount * 1.4) : 36;
            const ang = (posInRing / ringCount) * Math.PI * 2 - Math.PI / 2 + ringIdx * 0.3;
            const fx = ax + Math.cos(ang) * rad;
            const fy = ay + Math.sin(ang) * rad;
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(fx, fy);
            ctx.strokeStyle = 'rgba(26, 36, 32, 0.48)';
            ctx.lineWidth = 1.25;
            ctx.stroke();
            grp[i].x = fx;
            grp[i].y = fy;
          }
          // Subtle true-position center anchor pin
          ctx.beginPath();
          ctx.arc(ax, ay, 3, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(26, 36, 32, 0.55)';
          ctx.fill();
        }
        ctx.restore();
      }

      // Draw singles first, then clusters, then highlighted dot always on top
      for (const s of singles) drawSingleDot(s);

      for (const cl of clusters) {
        this._renderedClusters.push(cl);
        // Translucent outer halo
        ctx.beginPath();
        ctx.arc(cl.x, cl.y, cl.r + 4, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.45)';
        ctx.fill();
        // Solid cluster bubble
        ctx.beginPath();
        ctx.arc(cl.x, cl.y, cl.r, 0, Math.PI * 2);
        ctx.fillStyle = cl.color;
        ctx.fill();
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 2.2;
        ctx.stroke();
        // Centered count label
        ctx.fillStyle = '#FFFFFF';
        ctx.font = `800 ${cl.count >= 100 ? 10 : 11}px sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(cl.count > 999 ? '999+' : String(cl.count), cl.x, cl.y + 0.5);
        ctx.textBaseline = 'alphabetic';
      }

      for (const h of highlighted) drawSingleDot(h);
      ctx.restore();
    }
  }

  render() {
    if (!this.ctx) return;
    const ctx = this.ctx;
    this._drawOfflineHK(ctx);
    this._drawTiles(ctx);
    this._drawVectorOverlays(ctx);
    this._drawUserLocation(ctx);

    for (const m of this.markers) {
      if (typeof m.lat !== 'number' || typeof m.lng !== 'number') continue;
      const p = this._latLngToScreen(m.lat, m.lng);
      if (p.x < -40 || p.x > this.w + 40 || p.y < -50 || p.y > this.h + 40) continue;
      this._drawPin(ctx, p.x, p.y, m.color || '#1E4D3B', this.zoom >= 12 ? (m.label || '') : '');
    }

    if (this.picked) {
      const p = this._latLngToScreen(this.picked.lat, this.picked.lng);
      this._drawPin(ctx, p.x, p.y, '#B86B1F', '選定位置');
    }
    if (this.attribEl) {
      const cfg = TILE_LAYERS[this.layer];
      this.attribEl.textContent = `${cfg?.attrib || ''} · z${this.zoom}`;
    }
  }

  destroy() {
    clearTimeout(this._idleTimer);
    if (this.isFullscreen) {
      this.isFullscreen = false;
      document.body.classList.remove('has-map-fullscreen');
    }
    window.removeEventListener('keydown', this._onKeyDown);
    this.stopGpsTracking(true);
    if (this._ro) this._ro.disconnect();
  }
}

function _distToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return Math.hypot(px - x1, py - y1);
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / len2));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

function _pointInRing(lat, lng, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    const intersect = ((yi > lng) !== (yj > lng)) && (lat < ((xj - xi) * (lng - yi)) / (yj - yi + 1e-12) + xi);
    if (intersect) inside = !inside;
  }
  return inside;
}
