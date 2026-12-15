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

const TILE_LAYERS = {
  osm: {
    label: '標準地圖',
    attrib: '© OpenStreetMap contributors',
    url: (z, x, y) => `https://tile.openstreetmap.org/${z}/${x}/${y}.png`,
  },
  topo: {
    label: '行山等高線',
    attrib: '© OpenTopoMap (CC-BY-SA)',
    url: (z, x, y) => `https://a.tile.opentopomap.org/${z}/${x}/${y}.png`,
  },
  hk: {
    label: '香港地政圖',
    attrib: '© Hong Kong Lands Department',
    url: (z, x, y) => `https://mapapi.geodata.gov.hk/gs/api/v1.0.0/xyz/basemap/wgs84/${z}/${x}/${y}.png`,
  },
  offline: {
    label: '純離線輪廓',
    attrib: 'HK Vector Offline Grid',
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
    this.pickMode = !!opts.pickMode;
    this.picked = opts.picked || null; // { lat, lng }
    this.onPick = opts.onPick || null;
    this.onMarkerClick = opts.onMarkerClick || null;
    this.tileCache = new Map();
    this._dragging = false;
    this._moved = false;
    this._pinchDist = null;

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

    // Zoom & Reset controls
    const ctrl = document.createElement('div');
    ctrl.className = 'map-controls';
    ctrl.innerHTML = `
      <button type="button" class="map-btn" data-act="in" title="放大">+</button>
      <button type="button" class="map-btn" data-act="out" title="縮小">−</button>
      <button type="button" class="map-btn" data-act="hk" title="回到全香港視野">🇭🇰</button>
    `;
    ctrl.addEventListener('click', (e) => {
      const act = e.target.closest('button')?.dataset.act;
      if (!act) return;
      e.stopPropagation();
      if (act === 'in') this.setZoom(this.zoom + 1);
      else if (act === 'out') this.setZoom(this.zoom - 1);
      else if (act === 'hk') {
        this.center = { lat: 22.355, lng: 114.145 };
        this.zoom = 11;
        this.render();
      }
    });
    this.shell.appendChild(ctrl);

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

  setZoom(z) {
    this.zoom = Math.max(9, Math.min(17, Math.round(z)));
    this.render();
  }

  setCenter(lat, lng, zoom) {
    this.center = { lat, lng };
    if (typeof zoom === 'number') this.zoom = Math.max(9, Math.min(17, zoom));
    this.render();
  }

  setMarkers(markers) {
    this.markers = markers || [];
    this.render();
  }

  setPicked(lat, lng) {
    this.picked = (typeof lat === 'number' && typeof lng === 'number') ? { lat, lng } : null;
    this.render();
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
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) this._moved = true;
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
    // Check marker hits first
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

  _drawTiles(ctx) {
    const layerCfg = TILE_LAYERS[this.layer];
    if (!layerCfg || !layerCfg.url) return;
    const cw = latLngToWorld(this.center.lat, this.center.lng, this.zoom);
    const minX = Math.floor((cw.x - this.w / 2) / 256);
    const maxX = Math.floor((cw.x + this.w / 2) / 256);
    const minY = Math.floor((cw.y - this.h / 2) / 256);
    const maxY = Math.floor((cw.y + this.h / 2) / 256);
    const maxTile = Math.pow(2, this.zoom);

    for (let tx = minX; tx <= maxX; tx++) {
      for (let ty = minY; ty <= maxY; ty++) {
        if (ty < 0 || ty >= maxTile) continue;
        const wx = ((tx % maxTile) + maxTile) % maxTile;
        const key = `${this.layer}/${this.zoom}/${wx}/${ty}`;
        const dx = Math.round(this.w / 2 + (tx * 256 - cw.x));
        const dy = Math.round(this.h / 2 + (ty * 256 - cw.y));

        let img = this.tileCache.get(key);
        if (!img) {
          img = new Image();
          img.crossOrigin = 'anonymous';
          img._loaded = false;
          img.onload = () => {
            img._loaded = true;
            this.render();
          };
          img.src = layerCfg.url(this.zoom, wx, ty);
          this.tileCache.set(key, img);
        }
        if (img._loaded) {
          ctx.drawImage(img, dx, dy, 256, 256);
        }
      }
    }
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

  render() {
    if (!this.ctx) return;
    const ctx = this.ctx;
    this._drawOfflineHK(ctx);
    this._drawTiles(ctx);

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
  }

  destroy() {
    if (this._ro) this._ro.disconnect();
  }
}
