#!/usr/bin/env python3
"""
Hong Kong Government Outdoor, Trail, Habitat & Tree Inventory Fetcher/Compiler (v3.14.0)
========================================================================================
Pure-Python stdlib compiler for 29 official Hong Kong Government (data.gov.hk / CSDI / LCSD / DEVB / HyD)
open spatial datasets:
  - 24 offline/snapshot outdoor & heritage-tree layers -> `app/data/vault_hk_outdoor.enc`
    (incl. 168 hiking trails, 213 AFCD Tree Walk panels, 738 DEVB Old & Valuable / Stonewall Trees,
     1,078 distance posts with UTM grids, toilets, water dispensers, shelters, campsites, viewing points,
     attractions, ecological streams, geopark routes, parks, closed trails/facilities snapshots,
     plus HyD's 805-species `SPEC_TYPE` code table for live queries against 302,009 roadside trees!)
  - 1 offline simplified Territory-wide Terrestrial Habitat Map (4,552 polygons)
    -> `app/data/vault_hk_habitat.enc`
  - 4 live on-demand massive CSDI tree layers (438,471 trees total) wired via metadata for live
    CORS queries from the browser (`app/js/hkTreeApi.js`).

Caches fetched & simplified datasets in gitignored:
  - `Reference/.hk_outdoor_cache.json`
  - `Reference/.hk_habitat_cache.json`
so subsequent `build_data.py` runs take <0.3s completely offline.
"""
from __future__ import annotations

import json
import math
import re
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from latin_etymology_parser import PurePdfReader, decode_bytes_with_cmap, unescape_pdf_lit

ROOT_DIR = Path(__file__).resolve().parent.parent
REF_DIR = ROOT_DIR / "Reference"
OUTDOOR_CACHE = ".hk_outdoor_cache.json"
OUTDOOR_V2_CACHE = ".hk_outdoor_v2_cache.json"
HABITAT_CACHE = ".hk_habitat_cache.json"
OUTDOOR_V3_CACHE = ".hk_outdoor_v3_cache.json"
CACHE_VERSION = 1
V2_CACHE_VERSION = 1
V3_CACHE_VERSION = 2
HABITAT_CACHE_VERSION = 2

# Phase 23 (v3.19.0) + Phase 24 (v3.20.0) offline CSDI datasets (+7,934 official trees + 230 LandsD Trig Stations)
OFFLINE_V3_DATASETS: list[dict[str, Any]] = [
    {"key": "afcd_other_trees", "csdiId": "afcd_rcd_1728898157872_63648", "layerId": 0, "kind": "point"},
    {"key": "ha_large_trees", "csdiId": "housingauthority_rcd_1788331402958_44090", "layerId": 0, "kind": "point"},
    {"key": "trig_stations", "csdiId": "landsd_rcd_1637226129981_91080", "layerId": 2, "kind": "point"},
]

# Phase 19 (v3.15.0) 4 high-value offline CSDI datasets
OFFLINE_V2_DATASETS: list[dict[str, Any]] = [
    {"key": "dsd_eco_rivers", "pkg": "hk-dsd-dsd_psi_1-ecodms-river-channels", "rid": "a4ddf7ae-e497-434d-ab19-1487689f97e6", "kind": "point"},
    {"key": "dsd_trees", "pkg": "hk-dsd-dsd_psi_1-tree-dsd", "rid": "5543824b-2363-4bb7-8c87-d72363a55d39", "kind": "point"},
    {"key": "cedd_trees", "pkg": "hk-cedd-csu-cedd-tree", "rid": "8c882fe1-1d83-4cc7-a2ae-f4282e1515cb", "kind": "point"},
    {"key": "marine_parks", "pkg": "hk-afcd-afcdlist-marineparksreserve", "rid": "3915478d-d675-483e-9095-e91406c5c78a", "kind": "point"},
]

# 16 key ecological sub-layers of AFCD Territory-wide Terrestrial Habitat Map (MapServer 0-20)
# Smart SHAPE_Area thresholds (m2) keep 100% of rare habitats (Mangrove, Seagrass, Natural streams, Reservoirs)
# and all major ecological patches (~5,741 polygons total) so offline vault stays compact (<1 MB) and crisp.
HABITAT_SUBLAYERS: list[tuple[int, str, int]] = [
    (19, "Woodland", 25000),
    (20, "Woody_shrubland", 30000),
    (17, "Shrubland", 25000),
    (16, "Shrubby_grassland", 25000),
    (4, "Grassland", 25000),
    (14, "Rural_plantation", 25000),
    (6, "Mangrove", 0),
    (15, "Seagrass_bed", 0),
    (7, "Marsh_reed_bed", 3000),
    (11, "Natural_watercourse", 0),
    (13, "Reservoirs", 0),
    (2, "Artificial_pond", 8000),
    (0, "Agricultural_land", 15000),
    (5, "Green_urban_area", 20000),
    (18, "Soft_shore", 3000),
    (10, "Natural_rocky_shoreline", 5000),
]

# Complete registry of all 29 datasets (data.gov.hk package_id, resource_id, internal layer key)
OFFLINE_DATASETS: list[dict[str, Any]] = [
    # Group 1: Plant & Ecology
    {"key": "treewalks", "pkg": "hk-afcd-afcdlist-treewalks", "rid": "b8d30bb5-2db4-4df2-9f83-9a16e65ea88a", "kind": "point"},
    {"key": "ovt", "pkg": "hk-devb-ovt-ovt-and-stonewall", "rid": "f4be2370-dbb8-48f7-8fea-54f703a001c2", "kind": "point"},
    {"key": "parks_lcsd", "pkg": "hk-lcsd-csdi-parks-zoos-gardens", "rid": "66c735bc-e013-4a1a-ad1c-7f36da056429", "kind": "point"},
    {"key": "country_parks", "pkg": "hk-afcd-afcdlist-countrypark", "rid": "fa5da5be-f89f-4cfb-9a15-a00a34e5c456", "kind": "point"},
    {"key": "eco_streams", "pkg": "hk-afcd-afcdlist-ecological", "rid": "42a8e9d6-8fbb-48e5-b62f-942ea2490dae", "kind": "polyline"},
    # Group 3: Hiking & Routes
    {"key": "hiking_trails", "pkg": "hk-afcd-afcdlist-hikingtrailscp", "rid": "3676dd5e-3f71-45c8-b85d-27e3a12ec220", "kind": "polyline"},
    {"key": "geopark_routes", "pkg": "hk-afcd-afcdlist-lergeopark", "rid": "f2f580f3-495c-4986-b279-2830561a23b0", "kind": "polyline"},
    {"key": "mtb_trails", "pkg": "hk-afcd-afcdlist-mountainbiketrail", "rid": "b1a5d117-f95b-4397-b08d-6c4450fa7714", "kind": "polyline"},
    {"key": "lcsd_jogging", "pkg": "hk-lcsd-facility-facility-jtft", "rid": "dd7eeb41-045b-4ddb-97d6-1f3cf0f0a0f8", "kind": "point"},
    {"key": "lcsd_fitness_walk", "pkg": "hk-lcsd-facility-facility-fw", "rid": "14d9c535-3469-4ac9-ab4d-815080cde30d", "kind": "json_point"},
    {"key": "lcsd_cycling", "pkg": "hk-lcsd-facility-facility-ctg", "rid": "29eea9e1-f964-42d9-8a37-1739c0977011", "kind": "json_point"},
    # Group 4: Attractions & Education
    {"key": "attractions", "pkg": "hk-afcd-afcdlist-cpattractioncsdi", "rid": "a707b289-4060-41f8-a0bb-3e633651e064", "kind": "point"},
    {"key": "viewing_points", "pkg": "hk-afcd-afcdlist-viewingpoint", "rid": "9edadbd1-2ffc-4084-9dcb-24a0e31a8b21", "kind": "point"},
    {"key": "geopark_vc", "pkg": "hk-afcd-afcdlist-visitor-centres-geopark", "rid": "9db25036-180b-4f85-a486-5ac67626f993", "kind": "point"},
    {"key": "morning_gardens", "pkg": "hk-afcd-afcdlist-morning-walker-garden", "rid": "de4bbecb-2d82-4f01-9bbd-f15ab79b9f11", "kind": "point"},
    {"key": "info_boards", "pkg": "hk-afcd-afcdlist-cpinfoboardcsdi", "rid": "bf07cfed-05e0-43d1-867e-9c7081525a91", "kind": "point"},
    # Group 5: Supplies & Safety
    {"key": "distance_posts", "pkg": "hk-afcd-afcdlist-distance-trails", "rid": "1bdae799-de0b-44cf-9c1d-273796da301b", "kind": "point"},
    {"key": "water", "pkg": "hk-afcd-afcdlist-water-dispenser", "rid": "826e5478-3b1c-42d2-9c35-93f976feab44", "kind": "point"},
    {"key": "toilets", "pkg": "hk-afcd-afcdlist-toilet", "rid": "821ab71e-63f3-4497-978a-e9d048649ec5", "kind": "point"},
    {"key": "shelters", "pkg": "hk-afcd-afcdlist-shelter-country-park", "rid": "8e126779-e3be-47d1-ab39-a7edfb54b8e7", "kind": "point"},
    {"key": "campsites", "pkg": "hk-afcd-afcdlist-campsite", "rid": "e9c829c9-8215-4ac3-8196-3fc501b0d55e", "kind": "point"},
    {"key": "kiosks", "pkg": "hk-afcd-afcdlist-refreshmentkiosk", "rid": "70d26f43-f708-4de7-bceb-9d26f30a02af", "kind": "point"},
    # Group 6: Live Closures (also bundled with offline snapshot!)
    {"key": "closed_trails", "pkg": "hk-afcd-afcdlist-cpclosedtrailcsdi", "rid": "2e351138-eaad-4287-8952-249dfeaedf76", "kind": "polyline"},
    {"key": "closed_facilities", "pkg": "hk-afcd-afcdlist-cpclosedfacilitiescsdi", "rid": "3a3395b3-6203-4547-82a9-a1a82dcf030f", "kind": "point"},
]

HABITAT_DATASET = {
    "key": "habitat_map",
    "pkg": "hk-afcd-afcdlist-habitatmap",
    "rid": "19986e44-85a0-427f-849f-23d07a7fd6ad",
}

HYD_TREE_CSDI = "hyd_rcd_1632210213867_60179"

# 5 massive live-query tree APIs (530,651 trees total, queried directly from browser via CORS)
LIVE_TREE_META = [
    {"key": "live_afcd_trees", "csdiId": "afcd_rcd_1728897424022_55263", "count": 7168, "title": "郊野公園康樂場地樹木"},
    {"key": "live_lcsd_major", "csdiId": "lcsd_rcd_1730101435734_98947", "count": 29874, "title": "大型公園樹木（康文署）"},
    {"key": "live_lcsd_venues", "csdiId": "lcsd_rcd_1760154188966_59086", "count": 99420, "title": "康文署其他場地樹木"},
    {"key": "live_hyd_trees", "csdiId": "hyd_rcd_1632210213867_60179", "count": 302009, "title": "路政署路旁樹木"},
    {"key": "live_archsd_trees", "csdiId": "archsd_rcd_1629267205233_1276", "count": 92180, "title": "建築署人造斜坡樹木"},
]


def _get_json(url: str, retries: int = 4, delay: float = 0.45) -> Any:
    last_err: Exception | None = None
    for attempt in range(retries):
        if delay > 0:
            time.sleep(delay if attempt == 0 else delay * (2 ** attempt))
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HKFieldFlora/3.14"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8-sig", "replace"))
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Failed GET {url[:90]}: {last_err}")


def _resolve_resource(pkg_id: str, res_id: str) -> tuple[str, str]:
    """Return (resource_url, csdi_dataset_id_or_empty)."""
    pkg = _get_json(f"https://data.gov.hk/tc-data/api/3/action/package_show?id={pkg_id}", delay=0.35)["result"]
    res = next((r for r in pkg.get("resources", []) if r.get("id") == res_id), None)
    if not res and pkg.get("resources"):
        res = pkg["resources"][0]
    url = (res or {}).get("url", "")
    m = re.search(r"datasetId=([A-Za-z0-9_]+)", url)
    return url, (m.group(1) if m else "")


def _fetch_all_csdi_geojson(csdi_id: str, page_size: int = 1000, layer_id: int = 0) -> list[dict[str, Any]]:
    """Fetch ALL features from a CSDI MapServer/<layer_id> layer in WGS84 GeoJSON with pagination."""
    base = f"https://portal.csdi.gov.hk/server/rest/services/common/{csdi_id}/MapServer/{layer_id}/query"
    cnt_d = _get_json(f"{base}?where=1%3D1&returnCountOnly=true&f=json", delay=0.35)
    total = int(cnt_d.get("count") or 0)
    if total == 0:
        return []
    feats: list[dict[str, Any]] = []
    offset = 0
    while offset < total:
        q = (
            f"{base}?where=1%3D1&outFields=*&outSR=4326&f=geojson"
            f"&resultOffset={offset}&resultRecordCount={page_size}"
        )
        d = _get_json(q, delay=0.45)
        batch = d.get("features") or []
        if not batch:
            break
        feats.extend(batch)
        offset += len(batch)
        if len(batch) < page_size:
            break
    return feats


def _dp_simplify(pts: list[tuple[float, float]], eps: float) -> list[tuple[float, float]]:
    """Iterative Douglas-Peucker polyline simplification (in degrees)."""
    n = len(pts)
    if n <= 2:
        return pts
    keep = [False] * n
    keep[0] = True
    keep[-1] = True
    stack = [(0, n - 1)]
    eps2 = eps * eps
    while stack:
        s, e = stack.pop()
        x1, y1 = pts[s]
        x2, y2 = pts[e]
        dx, dy = x2 - x1, y2 - y1
        denom = dx * dx + dy * dy
        max_d2 = -1.0
        idx = -1
        for i in range(s + 1, e):
            px, py = pts[i]
            if denom < 1e-18:
                d2 = (px - x1) ** 2 + (py - y1) ** 2
            else:
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / denom))
                cx, cy = x1 + t * dx, y1 + t * dy
                d2 = (px - cx) ** 2 + (py - cy) ** 2
            if d2 > max_d2:
                max_d2 = d2
                idx = i
        if max_d2 > eps2 and idx != -1:
            keep[idx] = True
            stack.append((s, idx))
            stack.append((idx, e))
    return [pts[i] for i in range(n) if keep[i]]


def _round_pt(lat: float, lng: float, dp: int = 5) -> list[float]:
    return [round(lat, dp), round(lng, dp)]


def _extract_lines_from_geom(geom: dict[str, Any] | None, eps: float = 0.00011) -> tuple[list[list[list[float]]], list[float]]:
    """Convert GeoJSON LineString/MultiLineString ([lng,lat]) -> simplified [[[lat,lng],...]] + bbox."""
    if not geom:
        return [], []
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    raw_lines = []
    if gtype == "LineString":
        raw_lines = [coords]
    elif gtype == "MultiLineString":
        raw_lines = coords
    out_lines: list[list[list[float]]] = []
    min_lat, min_lng, max_lat, max_lng = 99.0, 999.0, -99.0, -999.0
    for line in raw_lines:
        pts = [(float(c[1]), float(c[0])) for c in line if isinstance(c, (list, tuple)) and len(c) >= 2]
        if len(pts) < 2:
            continue
        simp = _dp_simplify(pts, eps)
        r_line = [_round_pt(la, ln, 5) for la, ln in simp]
        out_lines.append(r_line)
        for la, ln in r_line:
            if la < min_lat: min_lat = la
            if la > max_lat: max_lat = la
            if ln < min_lng: min_lng = ln
            if ln > max_lng: max_lng = ln
    bb = [round(min_lat, 5), round(min_lng, 5), round(max_lat, 5), round(max_lng, 5)] if out_lines else []
    return out_lines, bb


def _extract_point_from_geom(geom: dict[str, Any] | None) -> tuple[float, float] | None:
    if not geom:
        return None
    gtype = geom.get("type")
    c = geom.get("coordinates")
    if gtype == "Point" and isinstance(c, (list, tuple)) and len(c) >= 2:
        lng, lat = float(c[0]), float(c[1])
        if 21.8 <= lat <= 22.7 and 113.7 <= lng <= 114.6:
            return round(lat, 6), round(lng, 6)
    elif gtype == "MultiPoint" and c and len(c[0]) >= 2:
        lng, lat = float(c[0][0]), float(c[0][1])
        if 21.8 <= lat <= 22.7 and 113.7 <= lng <= 114.6:
            return round(lat, 6), round(lng, 6)
    return None


def _clean_html(s: Any) -> str:
    if s is None:
        return ""
    txt = str(s)
    txt = re.sub(r"<br\s*/?>", " · ", txt, flags=re.I)
    txt = re.sub(r"</?(?:li|p|div|ul|ol|span|b|strong|em|a)[^>]*>", " ", txt, flags=re.I)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def _p(props: dict[str, Any], *keys: str) -> str:
    for k in keys:
        v = props.get(k)
        if v is not None and str(v).strip() and str(v).strip().lower() not in ("null", "none", "n.a.", "na"):
            return _clean_html(v)
    return ""


def _parse_dms_or_float(val: Any) -> float | None:
    """Parse LCSD decimal or DMS coordinate string (e.g. '22-17-34' or '22.2928')."""
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        pass
    m = re.match(r"^(\d+)[\-\s°]+(\d+)[\-\s']+(\d+(?:\.\d+)?)", s)
    if m:
        d, mn, sc = float(m.group(1)), float(m.group(2)), float(m.group(3))
        return round(d + mn / 60.0 + sc / 3600.0, 6)
    return None


def _normalize_record(key: str, idx: int, props: dict[str, Any], geom: dict[str, Any] | None, kind: str) -> dict[str, Any] | None:
    if kind == "polyline":
        lines, bb = _extract_lines_from_geom(geom, eps=0.00011)
        if not lines:
            return None
        if key == "hiking_trails":
            name_zh = _p(props, "TRAIL_NAME_TC")
            sec = _p(props, "SECTION_NO")
            if sec and sec != "0" and sec not in name_zh:
                name_zh = f"{name_zh}（第{sec}段）"
            name_en = _p(props, "TRAIL_NAME_EN")
            if sec and sec != "0" and f"Section {sec}" not in name_en:
                name_en = f"{name_en} (Sec. {sec})"
            st_zh = _p(props, "STARTpt_TC")
            fi_zh = _p(props, "FINISHpt_TC")
            sub = f"{st_zh} → {fi_zh}" if (st_zh or fi_zh) else ""
            raw_len = _p(props, "MEASURE_LEN")
            ln_m = int(float(raw_len)) if raw_len and raw_len.replace(".", "").isdigit() else int(float(props.get("Shape_Length") or 0))
            return {
                "id": _p(props, "TRAIL_ID") or f"ht_{idx}",
                "t": name_zh or name_en,
                "en": name_en,
                "sub": sub,
                "tp": _p(props, "TYPE_TC"),
                "diff": _p(props, "DIFFICULTY_TC"),
                "reg": _p(props, "REGION_TC"),
                "len": ln_m,
                "url": _p(props, "WEBSITE"),
                "pts": lines,
                "bb": bb,
            }
        if key == "geopark_routes":
            return {
                "id": f"geo_{idx}",
                "t": _p(props, "Route_ch", "Route_en"),
                "en": _p(props, "Route_en"),
                "sub": " · ".join(x for x in [_p(props, "Dist_ch"), _p(props, "Visit_T_c")] if x),
                "url": _p(props, "Web_ch", "Website", "URL"),
                "pts": lines,
                "bb": bb,
            }
        if key == "mtb_trails":
            raw_len = _p(props, "MEASURE_LEN")
            ln_m = int(float(raw_len)) if raw_len and raw_len.replace(".", "").isdigit() else int(float(props.get("Shape_Length") or 0))
            return {
                "id": f"mtb_{idx}",
                "t": _p(props, "TRAIL_NAME_TC", "TRAIL_NAME_EN"),
                "en": _p(props, "TRAIL_NAME_EN"),
                "sub": _p(props, "COUNTRY_PARK_TC", "COUNTRY_PARK_EN"),
                "len": ln_m,
                "pts": lines,
                "bb": bb,
            }
        if key == "eco_streams":
            return {
                "id": f"eco_{idx}",
                "t": _p(props, "TITLE_CHIN", "TITLE"),
                "en": _p(props, "TITLE"),
                "sub": "具重要生態價值河溪（EIS）",
                "len": int(float(props.get("SHAPE_Length") or props.get("Shape_Length") or 0)),
                "pts": lines,
                "bb": bb,
            }
        if key == "closed_trails":
            return {
                "id": _p(props, "TRAIL_ID") or f"clt_{idx}",
                "t": _p(props, "TRAIL_NAME_TC", "TRAIL_NAME_EN", "LOCATION_TC"),
                "en": _p(props, "TRAIL_NAME_EN", "LOCATION_EN"),
                "sub": " · ".join(x for x in [_p(props, "LOCATION_TC"), _p(props, "STATUS_TC", "REMARK_TC", "REASON_TC")] if x),
                "pts": lines,
                "bb": bb,
            }
        return None

    # Point records (CSDI GeoJSON or LCSD direct JSON)
    if kind == "json_point":
        lat = _parse_dms_or_float(props.get("Latitude"))
        lng = _parse_dms_or_float(props.get("Longitude"))
        if lat is None or lng is None or not (21.8 <= lat <= 22.7 and 113.7 <= lng <= 114.6):
            return None
        pt = (round(lat, 6), round(lng, 6))
    else:
        pt = _extract_point_from_geom(geom)
        if not pt:
            return None

    lat, lng = pt
    if key == "treewalks":
        walk = _p(props, "Tree_Walk_Ch", "Tree_Walk")
        zh = _p(props, "Panel_Ch")
        sci = _p(props, "Panel")
        return {
            "id": f"tw_{props.get('OBJECTID', idx)}",
            "lat": lat, "lng": lng,
            "t": zh or sci,
            "en": sci,
            "sub": walk,
            "walkEn": _p(props, "Tree_Walk"),
        }
    if key == "ovt":
        ovt_no = _p(props, "OVTNo", "Department_Ref__No_")
        zh = _p(props, "Species_CHT", "Species_CHS")
        sci = _p(props, "Species_EN")
        tp = _p(props, "Type")
        dist = _p(props, "District_CHT")
        loc = _p(props, "Location_CHT", "Location_EN")
        dept = _p(props, "Responsible_Department_CHT")
        insp = _p(props, "Last_Inspection_Date")
        cond = _p(props, "Condition_CHT")
        return {
            "id": f"ovt_{ovt_no or idx}",
            "lat": lat, "lng": lng,
            "t": zh or sci,
            "en": sci,
            "no": ovt_no,
            "tp": tp,
            "dist": dist,
            "sub": f"{dist} · {loc}".strip(" ·"),
            "ext": " | ".join(x for x in [
                f"編號：{ovt_no}" if ovt_no else "",
                f"類別：{tp}" if tp else "",
                f"部門：{dept}" if dept else "",
                f"巡查：{insp[:10]}" if insp else "",
                cond[:120] if cond else "",
            ] if x),
        }
    if key == "distance_posts":
        fid = _p(props, "FAC_ID", "POST_NO", "DISTANCE_POST_NO")
        utm = _p(props, "UTM_GRID")
        tid = _p(props, "TRAIL_ID", "TRAIL_NAME_TC")
        return {
            "id": f"dp_{fid or idx}",
            "lat": lat, "lng": lng,
            "t": fid or f"標距柱 #{idx}",
            "en": tid,
            "sub": f"UTM 格網：{utm}" if utm else "",
            "ext": " · ".join(x for x in [f"路徑代碼：{tid}" if tid else "", f"UTM：{utm}" if utm else ""] if x),
        }
    if key == "toilets":
        cp = _p(props, "COUNTRY_PARK_TC", "COUNTRY_PARK_EN")
        tp = _p(props, "TYPE_TC", "TYPE_EN")
        bf = _p(props, "BARRIER_FREE_FAC")
        name = _p(props, "FACILITY_NAME_TC", "LOCATION_TC") or f"{cp} {tp or '洗手間'}".strip()
        return {
            "id": f"wc_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": name or "郊野公園洗手間",
            "en": _p(props, "COUNTRY_PARK_EN"),
            "sub": " · ".join(x for x in [cp, tp, "♿ 設無障礙洗手間" if bf.upper() in ("Y", "YES", "是") else ""] if x),
        }
    if key == "water":
        cp = _p(props, "COUNTRY_PARK_TC")
        fn = _p(props, "FACILITY_NAME_TC", "FACILITY_NAME_EN")
        return {
            "id": f"wt_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": fn or f"{cp}加水站",
            "en": _p(props, "FACILITY_NAME_EN", "COUNTRY_PARK_EN"),
            "sub": cp,
        }
    if key == "shelters":
        cp = _p(props, "COUNTRY_PARK_TC")
        fn = _p(props, "FACILITY_NAME_TC", "SITE_NAME_TC")
        return {
            "id": f"sh_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": fn or f"{cp}涼亭",
            "en": _p(props, "COUNTRY_PARK_EN"),
            "sub": cp,
        }
    if key == "campsites":
        return {
            "id": f"cp_{_p(props, 'SITE_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "SITE_NAME_TC", "SITE_NAME_EN"),
            "en": _p(props, "SITE_NAME_EN"),
            "sub": _p(props, "COUNTRY_PARK_TC", "COUNTRY_PARK_EN"),
            "url": _p(props, "WEBSITE", "URL"),
        }
    if key == "kiosks":
        cp = _p(props, "COUNTRY_PARK_TC")
        return {
            "id": f"ks_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "FACILITY_NAME_TC") or f"{cp}小食亭",
            "en": _p(props, "COUNTRY_PARK_EN"),
            "sub": cp,
        }
    if key == "country_parks":
        return {
            "id": f"park_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "NAME_TC", "NAME_EN"),
            "en": _p(props, "NAME_EN"),
            "sub": "香港郊野公園",
        }
    if key == "parks_lcsd":
        return {
            "id": f"lp_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "NameTC", "Name_cn", "NameEN"),
            "en": _p(props, "NameEN", "Name_en"),
            "sub": _p(props, "AddressTC", "AddressEN"),
        }
    if key == "attractions":
        return {
            "id": f"att_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "NAME_TC", "NAME_EN"),
            "en": _p(props, "NAME_EN"),
            "sub": _p(props, "LOCATION_TC", "LOCATION_EN"),
            "url": _p(props, "WEBSITE"),
        }
    if key == "viewing_points":
        cp = _p(props, "COUNTRY_PARK_TC")
        fn = _p(props, "FACILITY_NAME_TC", "FACILITY_NAME_EN")
        return {
            "id": f"vp_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": fn or f"{cp}觀景台",
            "en": _p(props, "FACILITY_NAME_EN", "COUNTRY_PARK_EN"),
            "sub": cp,
        }
    if key == "geopark_vc":
        return {
            "id": f"gvc_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "FACILITY_NAME_TC", "FACILITY_NAME_EN"),
            "en": _p(props, "FACILITY_NAME_EN"),
            "sub": _p(props, "SERVICE_HOUR_TC", "SERVICE_HOUR_EN"),
            "ext": _p(props, "REMARK_TC", "REMARK_EN"),
        }
    if key == "morning_gardens":
        return {
            "id": f"mg_{_p(props, 'SITE_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "SITE_NAME_TC", "SITE_NAME_EN"),
            "en": _p(props, "SITE_NAME_EN"),
            "sub": _p(props, "COUNTRY_PARK_TC", "COUNTRY_PARK_EN"),
        }
    if key == "info_boards":
        fid = _p(props, "FAC_ID")
        return {
            "id": f"ib_{fid or idx}",
            "lat": lat, "lng": lng,
            "t": f"郊野公園告示板 {fid}".strip(),
            "en": fid,
            "sub": _p(props, "COUNTRY_PARK_TC"),
        }
    if key == "closed_facilities":
        return {
            "id": f"clf_{_p(props, 'FAC_ID') or idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "FACILITY_TYPE_TC", "FACILITY_TYPE_EN") or "封閉設施",
            "en": _p(props, "FACILITY_TYPE_EN"),
            "sub": " · ".join(x for x in [_p(props, "LOCATION_TC"), _p(props, "STATUS_TC", "STATUS_EN")] if x),
        }
    if key == "lcsd_jogging":
        return {
            "id": f"jog_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "Name_cn", "Name_en"),
            "en": _p(props, "Name_en"),
            "sub": " · ".join(x for x in [_p(props, "District_cn"), _p(props, "Address_cn")] if x),
        }
    if key == "lcsd_fitness_walk":
        return {
            "id": f"fw_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "Title_tc", "Title_en"),
            "en": _p(props, "Title_en"),
            "sub": " · ".join(x for x in [_p(props, "District_tc"), _p(props, "Route_tc")[:90]] if x),
            "ext": _p(props, "HowToAccess_tc")[:140],
            "url": _p(props, "MapURL_tc", "MapURL_en"),
        }
    if key == "lcsd_cycling":
        return {
            "id": f"cyc_{idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "Name_cn", "Name_en"),
            "en": _p(props, "Name_en"),
            "sub": " · ".join(x for x in [_p(props, "District_cn"), _p(props, "Address_cn")] if x),
            "ext": _p(props, "Opening_hours_cn")[:100],
        }
    if key == "dsd_eco_rivers":
        rid = _p(props, "RECORD_ID") or str(idx + 1)
        return {
            "id": f"dsdriv_{rid}",
            "lat": lat, "lng": lng,
            "t": _p(props, "CHANNEL_NAME_TC", "CHANNEL_NAME_EN"),
            "en": _p(props, "CHANNEL_NAME_EN"),
            "dist": _p(props, "DISTRICT_TC", "DISTRICT_EN"),
            "sub": " · ".join(x for x in [_p(props, "DISTRICT_TC"), _p(props, "LOCATION_TC", "LOCATION_EN")] if x),
            "intro": _p(props, "INTRO_TC", "INTRO_EN"),
            "introEn": _p(props, "INTRO_EN"),
            "url": _p(props, "PDF_FILE"),
        }
    if key == "dsd_trees":
        # Note: official DSD CSDI attribute spells Species as `Tree_Speices`
        sci = _p(props, "Tree_Speices", "Tree_Species", "Scientific_Name")
        loc = _p(props, "Location_TC", "Location_EN")
        tid = _p(props, "Department_Tree_ID", "TMCP_Tree_ID") or str(idx + 1)
        h_val = _p(props, "Height_M")
        dbh_val = _p(props, "DBH_MM")
        spr_val = _p(props, "Crown_Spread_M")
        ext_parts = [f"樹號：{tid}"]
        if h_val and h_val != "0": ext_parts.append(f"樹高 {h_val}m")
        if dbh_val and dbh_val != "0": ext_parts.append(f"胸徑 {dbh_val}mm")
        if spr_val and spr_val != "0": ext_parts.append(f"樹冠 {spr_val}m")
        return {
            "id": f"dsdt_{idx}",
            "lat": lat, "lng": lng,
            "t": sci,
            "en": sci,
            "loc": loc,
            "sub": f"渠務署 · {loc}" if loc else "渠務署設施樹木",
            "ext": " · ".join(ext_parts),
        }
    if key == "cedd_trees":
        sci = _p(props, "Tree_Species", "Scientific_Name")
        tid = _p(props, "Tree_ID") or f"T{idx + 1}"
        return {
            "id": f"ceddt_{idx}",
            "lat": lat, "lng": lng,
            "t": sci,
            "en": sci,
            "sub": "土木工程拓展署設施樹木",
            "ext": f"樹號：{tid}",
        }
    if key == "marine_parks":
        return {
            "id": f"mp_{_p(props, 'OBJECTID') or idx}",
            "lat": lat, "lng": lng,
            "t": _p(props, "NAME_TC", "NAME_EN"),
            "en": _p(props, "NAME_EN"),
            "sub": "香港海岸公園及海岸保護區（漁護署）",
        }
    if key == "afcd_other_trees":
        sci = _p(props, "Tree_Species", "Scientific_Name")
        loc_zh = _p(props, "Location_Chinese", "Location_English")
        dist = _p(props, "District")
        tid = _p(props, "Department_Tree_ID", "TMCP_Tree_ID") or str(idx + 1)
        h_val = _p(props, "Height_m")
        dbh_val = _p(props, "DBH_mm")
        spr_val = _p(props, "Crown_Spread_m")
        ext_parts = [f"樹號：{tid}"]
        if h_val and h_val != "0": ext_parts.append(f"樹高 {h_val}m")
        if dbh_val and dbh_val != "0": ext_parts.append(f"胸徑 {dbh_val}mm")
        if spr_val and spr_val != "0": ext_parts.append(f"樹冠 {spr_val}m")
        sub_parts = ["漁護署郊野場地"]
        if loc_zh: sub_parts.append(loc_zh)
        elif dist: sub_parts.append(dist)
        return {
            "id": f"afcdot_{idx}",
            "lat": lat, "lng": lng,
            "t": sci,
            "en": sci,
            "loc": loc_zh or dist or "郊野公園場地",
            "sub": " · ".join(sub_parts),
            "ext": " · ".join(ext_parts),
        }
    if key == "ha_large_trees":
        sci = _p(props, "Species_EN", "Scientific_Name")
        zh = _p(props, "Species_CH")
        tid = _p(props, "TMCP_ID", "ETrMS_ID") or str(idx + 1)
        est = tid.split("-")[0].strip() if "-" in tid else ""
        return {
            "id": f"hat_{idx}",
            "lat": lat, "lng": lng,
            "t": zh or sci,
            "en": sci,
            "loc": f"屋邨編號 {est}" if est else "公共屋邨",
            "sub": f"房委會公共屋邨大樹（胸徑 >500mm）" + (f" · {tid}" if tid else ""),
            "ext": f"樹號：{tid} · 胸徑 > 500mm",
        }
    if key == "trig_stations":
        stn_no = _p(props, "STN_NO")
        raw_name = _p(props, "STN_NAME")
        loc_raw = _p(props, "LOCALITY")
        monu = _p(props, "MONU_TYPE")
        hkpd_raw = props.get("HKPD_m")
        hkpd_f: float | None = None
        try:
            if hkpd_raw is not None and str(hkpd_raw).strip() != "":
                val = float(hkpd_raw)
                if val > 0:
                    hkpd_f = round(val, 1)
        except Exception:
            pass
        # Readable Title Case for ALL-CAPS LandsD names (preserving apostrophes like Robin's Nest)
        def _tc(s: str) -> str:
            return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), s)
        name_tc = _tc(raw_name) if raw_name else (f"Trig #{stn_no}" if stn_no else f"Trig {idx + 1}")
        loc_tc = _tc(loc_raw) if loc_raw else ""
        h_lbl = f"{int(round(hkpd_f))}m" if hkpd_f is not None else ""
        short_lbl = f"▲ {name_tc}" + (f" {h_lbl}" if h_lbl else "")
        e_val = props.get("Easting_m")
        n_val = props.get("Northing_m")
        ext_parts = []
        if hkpd_f is not None:
            ext_parts.append(f"海拔：{hkpd_f} m (HKPD)")
        if monu:
            ext_parts.append(f"標誌：{_tc(monu)}")
        if e_val and n_val:
            try:
                ext_parts.append(f"HK1980 網格：E {float(e_val):.1f} · N {float(n_val):.1f}")
            except Exception:
                pass
        return {
            "id": f"trig_{stn_no or idx}",
            "lat": lat, "lng": lng,
            "t": f"▲ {name_tc}" + (f" ({hkpd_f}m)" if hkpd_f is not None else ""),
            "tShort": short_lbl,
            "en": name_tc,
            "no": f"三角網測站 #{stn_no}" if stn_no else "三角網測站",
            "tp": f"⛰️ {hkpd_f} m" if hkpd_f is not None else "標高柱",
            "sub": f"地政總署三角網測站 · {loc_tc}" if loc_tc else "地政總署三角網測站（標高柱）",
            "ext": " · ".join(ext_parts),
        }
    return None


def _fetch_habitat_map(ref_dir: Path) -> dict[str, Any]:
    cache_path = ref_dir / HABITAT_CACHE
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("cacheVersion") == HABITAT_CACHE_VERSION and c.get("polygons") and len(c.get("classes", [])) >= 10:
                return c
        except Exception:
            pass

    t0 = time.time()
    _, ds_id = _resolve_resource(HABITAT_DATASET["pkg"], HABITAT_DATASET["rid"])
    base_ms = f"https://portal.csdi.gov.hk/server/rest/services/common/{ds_id}/MapServer"
    print(f"  [Habitat] Fetching 16 ecological habitat classes from {ds_id}...")

    class_to_idx: dict[str, int] = {}
    classes: list[str] = []
    polygons: list[dict[str, Any]] = []
    raw_total = 0

    for lid, fallback_cls, min_area in HABITAT_SUBLAYERS:
        where_enc = "1%3D1" if min_area <= 0 else f"SHAPE_Area%3E%3D{min_area}"
        offset = 0
        sub_feats: list[dict[str, Any]] = []
        while True:
            q = (
                f"{base_ms}/{lid}/query?where={where_enc}&outFields=Class"
                f"&outSR=4326&geometryPrecision=4&maxAllowableOffset=0.00015&f=geojson"
                f"&resultOffset={offset}&resultRecordCount=1500"
            )
            d = _get_json(q, delay=0.4)
            batch = d.get("features") or []
            if not batch:
                break
            sub_feats.extend(batch)
            offset += len(batch)
            if len(batch) < 1500:
                break

        raw_total += len(sub_feats)
        added_here = 0
        for ft in sub_feats:
            cls = _p(ft.get("properties") or {}, "Class", "CLASS", "HABITAT", "Habitat") or fallback_cls
            if cls not in class_to_idx:
                class_to_idx[cls] = len(classes)
                classes.append(cls)
            ci = class_to_idx[cls]
            geom = ft.get("geometry") or {}
            gtype = geom.get("type")
            coords = geom.get("coordinates") or []
            raw_polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
            rings_out: list[list[list[float]]] = []
            min_lat, min_lng, max_lat, max_lng = 99.0, 999.0, -99.0, -999.0
            for poly in raw_polys:
                if not poly:
                    continue
                outer = poly[0]  # Outer ring only (sufficient for regional habitat map overlay)
                pts = [(float(c[1]), float(c[0])) for c in outer if isinstance(c, (list, tuple)) and len(c) >= 2]
                if len(pts) < 4:
                    continue
                # ~20m Douglas-Peucker tolerance keeps coastlines/woodland boundaries crisp while staying compact
                simp = _dp_simplify(pts, eps=0.00020)
                if len(simp) < 3:
                    continue
                r_ring = [_round_pt(la, ln, 4) for la, ln in simp]
                dedup = [r_ring[0]]
                for p in r_ring[1:]:
                    if p != dedup[-1]:
                        dedup.append(p)
                if len(dedup) < 3:
                    continue
                rings_out.append(dedup)
                for la, ln in dedup:
                    if la < min_lat: min_lat = la
                    if la > max_lat: max_lat = la
                    if ln < min_lng: min_lng = ln
                    if ln > max_lng: max_lng = ln
            if rings_out:
                polygons.append({
                    "c": ci,
                    "bb": [round(min_lat, 4), round(min_lng, 4), round(max_lat, 4), round(max_lng, 4)],
                    "r": rings_out,
                })
                added_here += 1
        print(f"    [{lid:2d}] {fallback_cls:24s}: {len(sub_feats):4d} raw -> {added_here:4d} polygons")

    out = {
        "cacheVersion": HABITAT_CACHE_VERSION,
        "source": "AFCD Territory-wide Terrestrial Habitat Map (CSDI / data.gov.hk)",
        "csdiId": ds_id,
        "classes": classes,
        "polygons": polygons,
        "stats": {
            "rawFeatures": raw_total,
            "polygons": len(polygons),
            "classes": len(classes),
            "fetchSeconds": round(time.time() - t0, 1),
        },
    }
    cache_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


def _fetch_outdoor_bundle(ref_dir: Path) -> dict[str, Any]:
    cache_path = ref_dir / OUTDOOR_CACHE
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("cacheVersion") == CACHE_VERSION and c.get("polylines") and c.get("points"):
                return c
        except Exception:
            pass

    t0 = time.time()
    polylines: dict[str, list[dict[str, Any]]] = {}
    points: dict[str, list[dict[str, Any]]] = {}
    csdi_ids: dict[str, str] = {}

    for spec in OFFLINE_DATASETS:
        key = spec["key"]
        kind = spec["kind"]
        url, ds_id = _resolve_resource(spec["pkg"], spec["rid"])
        if ds_id:
            csdi_ids[key] = ds_id
        print(f"  [Outdoor] Fetching {key:18s} ({ds_id or 'JSON'})...")
        items: list[dict[str, Any]] = []
        if kind == "json_point":
            arr = _get_json(url, delay=0.35)
            for idx, rec in enumerate(arr if isinstance(arr, list) else []):
                norm = _normalize_record(key, idx, rec, None, kind)
                if norm:
                    items.append(norm)
        else:
            feats = _fetch_all_csdi_geojson(ds_id, page_size=1000)
            for idx, ft in enumerate(feats):
                norm = _normalize_record(key, idx, ft.get("properties") or {}, ft.get("geometry"), kind)
                if norm:
                    items.append(norm)
        if kind == "polyline":
            polylines[key] = items
        else:
            points[key] = items
        print(f"            -> {len(items)} items")

    # Fetch HyD official 805-species SPEC_TYPE coded-value domain for live 302,009-tree queries
    print(f"  [Outdoor] Fetching HyD SPEC_TYPE 805-species domain ({HYD_TREE_CSDI})...")
    hyd_meta = _get_json(
        f"https://portal.csdi.gov.hk/server/rest/services/common/{HYD_TREE_CSDI}/MapServer/0?f=pjson",
        delay=0.35,
    )
    hyd_domain: dict[str, str] = {}
    for f in hyd_meta.get("fields") or []:
        if f.get("name") == "SPEC_TYPE":
            for cv in (f.get("domain") or {}).get("codedValues") or []:
                code = cv.get("code")
                name = (cv.get("name") or "").strip()
                if code is not None and int(code) > 0 and name:
                    hyd_domain[str(code)] = name
            break

    out = {
        "cacheVersion": CACHE_VERSION,
        "fetchedAt": time.strftime("%Y-%m-%d"),
        "source": "Hong Kong Government Open Data (data.gov.hk / CSDI: AFCD · LCSD · DEVB · HyD · DSD · CEDD)",
        "csdiIds": csdi_ids,
        "liveTreeApis": LIVE_TREE_META,
        "hydSpecDomain": hyd_domain,
        "polylines": polylines,
        "points": points,
        "stats": {
            "offlineLayers": len(OFFLINE_DATASETS),
            "polylineTotal": sum(len(v) for v in polylines.values()),
            "pointTotal": sum(len(v) for v in points.values()),
            "hydSpeciesCodes": len(hyd_domain),
            "fetchSeconds": round(time.time() - t0, 1),
        },
    }
    cache_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


_PDF_TOKEN_RE = re.compile(
    rb"/([A-Za-z0-9_+-]+)\s+[\d.+-]+\s+Tf"
    rb"|(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>)\s*Tj"
    rb"|\[(.*?)\]\s*TJ"
    rb"|\b(T\*|TD|Td|Tm)\b",
    re.S,
)
_LATIN_BINOMIAL_RE = re.compile(
    r"^([A-Z][a-z]{2,}\s+[a-z][a-z\-]{1,}(?:\s+(?:var\.|subsp\.|ssp\.|f\.)\s+[a-z][a-z\-]{1,})?)\b"
)
_SURVEY_YR_RE = re.compile(r"\b(20\d{2}(?:\s*[-–]\s*20\d{2})?)\b")


def _extract_dsd_pdf_floral_rows(pdf_bytes: bytes) -> list[dict[str, str]]:
    """
    Pure-Python extraction of ALL Latin plant scientific names & survey years from
    the `List of Floral Species` pages of an official DSD Eco-River Species List PDF.
    Strictly skips all Faunal (Birds/Fish/Amphibians/Reptiles/Butterflies/Odonates) pages.
    """
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        tf.write(pdf_bytes)
        tp = Path(tf.name)
    try:
        rows: dict[str, str] = {}
        in_flora = False
        with PurePdfReader(tp) as rdr:
            for pid in rdr.get_ordered_pages():
                pb = rdr.get_obj(pid)
                fmaps, _, _ = rdr.resolve_resources(pb)
                st = rdr.get_page_contents(pid)
                cur_f = ""
                parts: list[str] = []
                for m in _PDF_TOKEN_RE.finditer(st):
                    if m.group(1):
                        cur_f = m.group(1).decode("latin1", "ignore")
                    elif m.group(2):
                        tok = m.group(2)
                        raw = (
                            bytes.fromhex(re.sub(rb"\s+", b"", tok[1:-1]).decode("ascii"))
                            if tok.startswith(b"<")
                            else unescape_pdf_lit(tok[1:-1])
                        )
                        parts.append(decode_bytes_with_cmap(raw, fmaps.get(cur_f)))
                    elif m.group(3):
                        for sub in re.finditer(rb"(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>)|([-+]?\d+(?:\.\d+)?)", m.group(3)):
                            if sub.group(1):
                                tok = sub.group(1)
                                raw = (
                                    bytes.fromhex(re.sub(rb"\s+", b"", tok[1:-1]).decode("ascii"))
                                    if tok.startswith(b"<")
                                    else unescape_pdf_lit(tok[1:-1])
                                )
                                parts.append(decode_bytes_with_cmap(raw, fmaps.get(cur_f)))
                            elif sub.group(2) and float(sub.group(2)) < -180:
                                parts.append(" ")
                    elif m.group(4):
                        parts.append("\n")

                page_txt = "".join(parts)
                if re.search(r"List\s+of\s+Flora(?:l)?\s+Species", page_txt, re.I):
                    in_flora = True
                elif re.search(r"List\s+of\s+Fauna(?:l)?\s+Species", page_txt, re.I):
                    in_flora = False
                    continue
                if not in_flora:
                    continue

                lines = [ln.strip() for ln in page_txt.splitlines() if ln.strip()]
                cur_sci = ""
                for ln in lines:
                    if ln.startswith(("Scientific Name", "Chinese Name", "Survey Year", "Updated by", "Page ", "List of ")):
                        continue
                    m_sci = _LATIN_BINOMIAL_RE.match(ln)
                    if m_sci:
                        cand = re.sub(r"\s+", " ", m_sci.group(1)).strip()
                        # Skip generic headings like "Survey Year" or "Deep Water"
                        if cand.split()[0] not in ("Survey", "Scientific", "Chinese", "Common", "Updated", "Page", "List", "During", "Deep", "Hong", "River", "Stream"):
                            cur_sci = cand
                            rows.setdefault(cur_sci, "")
                            my = _SURVEY_YR_RE.search(ln)
                            if my:
                                rows[cur_sci] = my.group(1).replace(" ", "")
                            continue
                    if cur_sci:
                        my = _SURVEY_YR_RE.search(ln)
                        if my:
                            yr = my.group(1).replace(" ", "")
                            # Prefer latest survey year if species recorded across multiple surveys
                            if not rows.get(cur_sci) or yr > rows[cur_sci]:
                                rows[cur_sci] = yr
        return [{"sci": k, "yr": v} for k, v in sorted(rows.items())]
    finally:
        tp.unlink(missing_ok=True)


def _fetch_outdoor_v2_bundle(ref_dir: Path) -> dict[str, Any]:
    """Fetch & cache Phase 19 (v3.15.0) 4 datasets + 26 DSD Eco-River PDF flora lists."""
    cache_path = ref_dir / OUTDOOR_V2_CACHE
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            if c.get("cacheVersion") == V2_CACHE_VERSION and c.get("points") and c.get("riverPdfFlora"):
                return c
        except Exception:
            pass

    t0 = time.time()
    points: dict[str, list[dict[str, Any]]] = {}
    csdi_ids: dict[str, str] = {}

    for spec in OFFLINE_V2_DATASETS:
        key = spec["key"]
        kind = spec["kind"]
        _, ds_id = _resolve_resource(spec["pkg"], spec["rid"])
        if ds_id:
            csdi_ids[key] = ds_id
        print(f"  [Outdoor v2] Fetching {key:16s} ({ds_id})...")
        feats = _fetch_all_csdi_geojson(ds_id, page_size=1000)
        items: list[dict[str, Any]] = []
        for idx, ft in enumerate(feats):
            norm = _normalize_record(key, idx, ft.get("properties") or {}, ft.get("geometry"), kind)
            if norm:
                items.append(norm)
        points[key] = items
        print(f"               -> {len(items)} items")

    # Download & parse all 26 official DSD Eco-River Species List PDFs
    river_pdf_flora: dict[str, list[dict[str, str]]] = {}
    rivers = points.get("dsd_eco_rivers", [])
    print(f"  [Outdoor v2] Parsing official Flora PDFs for {len(rivers)} DSD Eco-Rivers...")
    for rv in rivers:
        pdf_url = rv.get("url") or ""
        if not pdf_url:
            continue
        try:
            time.sleep(0.25)
            req = urllib.request.Request(
                pdf_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HKFieldFlora/3.15"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                pdf_bytes = r.read()
            fl_rows = _extract_dsd_pdf_floral_rows(pdf_bytes)
            river_pdf_flora[rv["id"]] = fl_rows
            print(f"               {rv['t']:14s}: {len(fl_rows):3d} floral names extracted")
        except Exception as e:
            print(f"               {rv['t']:14s}: WARN failed PDF parse ({e})")
            river_pdf_flora[rv["id"]] = []

    out = {
        "cacheVersion": V2_CACHE_VERSION,
        "fetchedAt": time.strftime("%Y-%m-%d"),
        "csdiIds": csdi_ids,
        "points": points,
        "riverPdfFlora": river_pdf_flora,
        "fetchSeconds": round(time.time() - t0, 1),
    }
    cache_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


def _fetch_outdoor_v3_bundle(ref_dir: Path) -> dict[str, Any]:
    """Fetch Phase 23 (v3.19.0) + Phase 24 (v3.20.0) offline CSDI datasets incrementally."""
    cache_path = ref_dir / OUTDOOR_V3_CACHE
    existing_pts: dict[str, list[dict[str, Any]]] = {}
    existing_ids: dict[str, str] = {}
    if cache_path.exists():
        try:
            c = json.loads(cache_path.read_text(encoding="utf-8"))
            existing_pts = c.get("points") or {}
            existing_ids = c.get("csdiIds") or {}
            if c.get("cacheVersion") == V3_CACHE_VERSION and all(s["key"] in existing_pts for s in OFFLINE_V3_DATASETS):
                return c
        except Exception:
            pass

    t0 = time.time()
    points: dict[str, list[dict[str, Any]]] = dict(existing_pts)
    csdi_ids: dict[str, str] = dict(existing_ids)

    for spec in OFFLINE_V3_DATASETS:
        key = spec["key"]
        ds_id = spec["csdiId"]
        lid = int(spec.get("layerId", 0))
        csdi_ids[key] = ds_id
        if key in points and points[key]:
            continue
        print(f"  [HKOutdoorV3] Fetching {key:20s} ({ds_id} L{lid}) ...")
        feats = _fetch_all_csdi_geojson(ds_id, layer_id=lid)
        pts = []
        for idx, ft in enumerate(feats):
            rec = _normalize_record(key, idx, ft.get("properties") or {}, ft.get("geometry"), "point")
            if rec:
                pts.append(rec)
        points[key] = pts
        print(f"               -> {len(pts)} points")

    out = {
        "cacheVersion": V3_CACHE_VERSION,
        "fetchedAt": time.strftime("%Y-%m-%d"),
        "csdiIds": csdi_ids,
        "points": points,
        "fetchSeconds": round(time.time() - t0, 1),
    }
    cache_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


def _norm_bi(sci: str) -> str:
    if not sci:
        return ""
    s = re.sub(r"\([^)]*\)", " ", sci).strip()
    s = re.sub(r"^[×x]\s+", "", s, flags=re.I)
    toks = re.findall(r"[A-Za-z][A-Za-z\-]*", s)
    if len(toks) >= 2:
        return f"{toks[0].lower()} {toks[1].lower()}"
    return toks[0].lower() if toks else ""


def compile_hk_outdoor_and_habitat(
    species_all: list[dict[str, Any]],
    ref_dir: Path = REF_DIR,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """
    Build encrypted payloads:
      1) `outdoor_payload` -> `app/data/vault_hk_outdoor.enc`
      2) `habitat_payload` -> `app/data/vault_hk_habitat.enc`
      3) `kfbg_tree_links` -> lightweight `{treeWalkBySp, ovtBySp}` for `vault_kfbg.enc`
    """
    raw_out = _fetch_outdoor_bundle(ref_dir)
    raw_v2 = _fetch_outdoor_v2_bundle(ref_dir)
    raw_v3 = _fetch_outdoor_v3_bundle(ref_dir)
    raw_hab = _fetch_habitat_map(ref_dir)

    # Build fast HK species lookup (binomial + synonyms + Chinese name) + id -> zhHK map
    sp_by_bi: dict[str, str] = {}
    sp_by_syn: dict[str, str] = {}
    sp_by_zh: dict[str, str] = {}
    sp_zh_by_id: dict[str, str] = {}
    for s in species_all:
        if not (s.get("isHK") or s.get("hk")):
            continue
        sid = s["id"]
        zh_primary = (s.get("zhHK") or s.get("zhSZ") or "").strip()
        if zh_primary:
            sp_zh_by_id[sid] = zh_primary
        bi = _norm_bi(s.get("sciShort") or s.get("sShort") or s.get("sci") or "")
        if bi and bi not in sp_by_bi:
            sp_by_bi[bi] = sid
        for syn in s.get("synonyms") or s.get("syns") or []:
            sbi = _norm_bi(syn)
            if sbi and sbi not in sp_by_syn:
                sp_by_syn[sbi] = sid
        for zf in (s.get("zhHK"), s.get("zhSZ")):
            if not zf:
                continue
            for part in re.split(r"[、,，/；;\s（）()]+", zf):
                part = part.strip()
                if len(part) >= 2 and part not in sp_by_zh:
                    sp_by_zh[part] = sid

    def _match_sp(sci: str, zh: str) -> str:
        bi = _norm_bi(sci)
        if bi:
            if bi in sp_by_bi:
                return sp_by_bi[bi]
            if bi in sp_by_syn:
                return sp_by_syn[bi]
        # Also check parenthetical synonym like "(syn. Ficus virens var. sublanceolata)"
        if sci and "(" in sci:
            for m in re.finditer(r"\((?:syn\.?\s*)?([^)]+)\)", sci, re.I):
                sbi = _norm_bi(m.group(1))
                if sbi in sp_by_bi:
                    return sp_by_bi[sbi]
                if sbi in sp_by_syn:
                    return sp_by_syn[sbi]
        if zh:
            for part in re.split(r"[、,，/；;\s（）()]+", zh):
                part = part.strip()
                if part in sp_by_zh:
                    return sp_by_zh[part]
        return ""

    # Deep copy points & merge Phase 19 (v3.15.0) + Phase 23 (v3.19.0) datasets
    outdoor = json.loads(json.dumps(raw_out, ensure_ascii=False))
    outdoor.pop("cacheVersion", None)
    outdoor["source"] = "Hong Kong Government Open Data (data.gov.hk / CSDI: AFCD · LCSD · DEVB · HyD · DSD · CEDD · HA · ArchSD)"
    outdoor["liveTreeMeta"] = LIVE_TREE_META
    outdoor["csdiIds"].update(raw_v2.get("csdiIds") or {})
    outdoor["csdiIds"].update(raw_v3.get("csdiIds") or {})
    for k, arr in (raw_v2.get("points") or {}).items():
        outdoor["points"][k] = json.loads(json.dumps(arr, ensure_ascii=False))
    for k, arr in (raw_v3.get("points") or {}).items():
        outdoor["points"][k] = json.loads(json.dumps(arr, ensure_ascii=False))

    treewalk_by_sp: dict[str, list[dict[str, Any]]] = {}
    tw_matched = 0
    for item in outdoor["points"].get("treewalks", []):
        sid = _match_sp(item.get("en", ""), item.get("t", ""))
        if sid:
            item["spId"] = sid
            tw_matched += 1
            treewalk_by_sp.setdefault(sid, []).append({
                "id": item["id"],
                "walk": item.get("sub", ""),
                "zh": item.get("t", ""),
                "sci": item.get("en", ""),
                "lat": item["lat"],
                "lng": item["lng"],
            })

    ovt_by_sp: dict[str, list[dict[str, Any]]] = {}
    ovt_matched = 0
    for item in outdoor["points"].get("ovt", []):
        sid = _match_sp(item.get("en", ""), item.get("t", ""))
        if sid:
            item["spId"] = sid
            ovt_matched += 1
            ovt_by_sp.setdefault(sid, []).append({
                "id": item["id"],
                "no": item.get("no", ""),
                "tp": item.get("tp", ""),
                "dist": item.get("dist", ""),
                "loc": item.get("sub", ""),
                "lat": item["lat"],
                "lng": item["lng"],
            })

    # Match DSD 26 Eco-Rivers official PDF floral lists <-> HK Flora species!
    river_pdf_flora = raw_v2.get("riverPdfFlora") or {}
    eco_river_by_sp: dict[str, list[dict[str, Any]]] = {}
    eco_river_links_total = 0
    for rv in outdoor["points"].get("dsd_eco_rivers", []):
        raw_fl = river_pdf_flora.get(rv["id"]) or []
        matched_map: dict[str, str] = {}  # spId -> latest yr
        for row in raw_fl:
            sid = _match_sp(row.get("sci", ""), "")
            if not sid:
                continue
            yr = row.get("yr", "")
            if sid not in matched_map or (yr and yr > matched_map[sid]):
                matched_map[sid] = yr
        flora_list = [{"id": sid, "yr": yr} for sid, yr in sorted(matched_map.items())]
        rv["flora"] = flora_list
        rv["floraCnt"] = len(flora_list)
        eco_river_links_total += len(flora_list)
        for sid, yr in matched_map.items():
            eco_river_by_sp.setdefault(sid, []).append({
                "id": rv["id"],
                "name": rv.get("t", ""),
                "dist": rv.get("dist", ""),
                "yr": yr,
                "lat": rv["lat"],
                "lng": rv["lng"],
            })

    # Match DSD Trees (3,255) <-> HK Flora species & upgrade display label to Chinese name when matched!
    dsd_tree_by_sp_raw: dict[str, dict[str, Any]] = {}
    dsd_matched = 0
    for item in outdoor["points"].get("dsd_trees", []):
        sid = _match_sp(item.get("en", ""), "")
        if sid:
            item["spId"] = sid
            zh = sp_zh_by_id.get(sid)
            if zh:
                item["t"] = zh.split("、")[0].strip()
            dsd_matched += 1
            slot = dsd_tree_by_sp_raw.setdefault(sid, {"cnt": 0, "locs": {}})
            slot["cnt"] += 1
            loc = item.get("loc") or "渠務署設施"
            if loc not in slot["locs"]:
                slot["locs"][loc] = {"loc": loc, "cnt": 0, "id": item["id"], "lat": item["lat"], "lng": item["lng"]}
            slot["locs"][loc]["cnt"] += 1
    dsd_tree_by_sp: dict[str, dict[str, Any]] = {
        sid: {
            "cnt": d["cnt"],
            "locs": sorted(d["locs"].values(), key=lambda x: -x["cnt"])[:6],
        }
        for sid, d in dsd_tree_by_sp_raw.items()
    }

    # Match CEDD Trees (73) <-> HK Flora species
    cedd_tree_by_sp: dict[str, dict[str, Any]] = {}
    cedd_matched = 0
    for item in outdoor["points"].get("cedd_trees", []):
        sid = _match_sp(item.get("en", ""), "")
        if sid:
            item["spId"] = sid
            zh = sp_zh_by_id.get(sid)
            if zh:
                item["t"] = zh.split("、")[0].strip()
            cedd_matched += 1
            slot = cedd_tree_by_sp.setdefault(sid, {"cnt": 0, "firstId": item["id"], "lat": item["lat"], "lng": item["lng"]})
            slot["cnt"] += 1

    # Match AFCD Other Country Park Recreational Sites Trees (3,563) <-> HK Flora species
    afcd_other_by_sp_raw: dict[str, dict[str, Any]] = {}
    afcd_other_matched = 0
    for item in outdoor["points"].get("afcd_other_trees", []):
        sid = _match_sp(item.get("en", ""), "")
        if sid:
            item["spId"] = sid
            zh = sp_zh_by_id.get(sid)
            if zh:
                item["t"] = zh.split("、")[0].strip()
            afcd_other_matched += 1
            slot = afcd_other_by_sp_raw.setdefault(sid, {"cnt": 0, "locs": {}})
            slot["cnt"] += 1
            loc = item.get("loc") or "郊野公園場地"
            if loc not in slot["locs"]:
                slot["locs"][loc] = {"loc": loc, "cnt": 0, "id": item["id"], "lat": item["lat"], "lng": item["lng"]}
            slot["locs"][loc]["cnt"] += 1
    afcd_other_tree_by_sp: dict[str, dict[str, Any]] = {
        sid: {
            "cnt": d["cnt"],
            "locs": sorted(d["locs"].values(), key=lambda x: -x["cnt"])[:6],
        }
        for sid, d in afcd_other_by_sp_raw.items()
    }

    # Match Housing Authority Large Trees in Public Housing Estates (4,371) <-> HK Flora species
    ha_large_by_sp_raw: dict[str, dict[str, Any]] = {}
    ha_large_matched = 0
    for item in outdoor["points"].get("ha_large_trees", []):
        sid = _match_sp(item.get("en", ""), item.get("t", ""))
        if sid:
            item["spId"] = sid
            zh = sp_zh_by_id.get(sid)
            if zh:
                item["t"] = zh.split("、")[0].strip()
            ha_large_matched += 1
            slot = ha_large_by_sp_raw.setdefault(sid, {"cnt": 0, "locs": {}})
            slot["cnt"] += 1
            loc = item.get("loc") or "公共屋邨"
            if loc not in slot["locs"]:
                slot["locs"][loc] = {"loc": loc, "cnt": 0, "id": item["id"], "lat": item["lat"], "lng": item["lng"]}
            slot["locs"][loc]["cnt"] += 1
    ha_large_tree_by_sp: dict[str, dict[str, Any]] = {
        sid: {
            "cnt": d["cnt"],
            "locs": sorted(d["locs"].values(), key=lambda x: -x["cnt"])[:6],
        }
        for sid, d in ha_large_by_sp_raw.items()
    }

    outdoor["stats"]["offlineLayers"] = len(OFFLINE_DATASETS) + len(OFFLINE_V2_DATASETS) + len(OFFLINE_V3_DATASETS)
    outdoor["stats"]["pointTotal"] = sum(len(v) for v in outdoor["points"].values())
    outdoor["stats"]["treeWalkPanels"] = len(outdoor["points"].get("treewalks", []))
    outdoor["stats"]["treeWalkMatched"] = tw_matched
    outdoor["stats"]["treeWalkSpecies"] = len(treewalk_by_sp)
    outdoor["stats"]["ovtTotal"] = len(outdoor["points"].get("ovt", []))
    outdoor["stats"]["ovtMatched"] = ovt_matched
    outdoor["stats"]["ovtSpecies"] = len(ovt_by_sp)
    outdoor["stats"]["dsdEcoRivers"] = len(outdoor["points"].get("dsd_eco_rivers", []))
    outdoor["stats"]["dsdEcoRiverSpecies"] = len(eco_river_by_sp)
    outdoor["stats"]["dsdEcoRiverLinks"] = eco_river_links_total
    outdoor["stats"]["dsdTreesTotal"] = len(outdoor["points"].get("dsd_trees", []))
    outdoor["stats"]["dsdTreesMatched"] = dsd_matched
    outdoor["stats"]["dsdTreesSpecies"] = len(dsd_tree_by_sp)
    outdoor["stats"]["ceddTreesTotal"] = len(outdoor["points"].get("cedd_trees", []))
    outdoor["stats"]["ceddTreesMatched"] = cedd_matched
    outdoor["stats"]["ceddTreesSpecies"] = len(cedd_tree_by_sp)
    outdoor["stats"]["afcdOtherTreesTotal"] = len(outdoor["points"].get("afcd_other_trees", []))
    outdoor["stats"]["afcdOtherTreesMatched"] = afcd_other_matched
    outdoor["stats"]["afcdOtherTreesSpecies"] = len(afcd_other_tree_by_sp)
    outdoor["stats"]["haLargeTreesTotal"] = len(outdoor["points"].get("ha_large_trees", []))
    outdoor["stats"]["haLargeTreesMatched"] = ha_large_matched
    outdoor["stats"]["haLargeTreesSpecies"] = len(ha_large_tree_by_sp)
    outdoor["stats"]["archsdTreesTotal"] = 92180
    outdoor["stats"]["trigStations"] = len(outdoor["points"].get("trig_stations", []))
    outdoor["stats"]["marineParks"] = len(outdoor["points"].get("marine_parks", []))
    outdoor["stats"]["hikingTrails"] = len(outdoor["polylines"].get("hiking_trails", []))
    outdoor["stats"]["distancePosts"] = len(outdoor["points"].get("distance_posts", []))
    outdoor["stats"]["habitatPolygons"] = raw_hab["stats"]["polygons"]
    outdoor["stats"]["habitatClasses"] = raw_hab["stats"]["classes"]

    habitat = dict(raw_hab)
    habitat.pop("cacheVersion", None)

    kfbg_tree_links = {
        "treeWalkBySp": treewalk_by_sp,
        "ovtBySp": ovt_by_sp,
        "ecoRiverBySp": eco_river_by_sp,
        "dsdTreeBySp": dsd_tree_by_sp,
        "ceddTreeBySp": cedd_tree_by_sp,
        "afcdOtherTreeBySp": afcd_other_tree_by_sp,
        "haLargeTreeBySp": ha_large_tree_by_sp,
    }
    return outdoor, habitat, kfbg_tree_links


if __name__ == "__main__":
    import gzip
    idx = json.loads((ROOT_DIR / "app" / "data" / "index.json").read_text(encoding="utf-8"))
    outdoor, habitat, links = compile_hk_outdoor_and_habitat(idx["species"], REF_DIR)
    gz_out = gzip.compress(json.dumps(outdoor, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    gz_hab = gzip.compress(json.dumps(habitat, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    gz_lnk = gzip.compress(json.dumps(links, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("\n=== HK Outdoor & Tree Compilation Summary ===")
    for k, v in outdoor["stats"].items():
        print(f"  {k:20s}: {v}")
    print(f"  Gzipped outdoor enc : {len(gz_out)/1024:.1f} KB")
    print(f"  Gzipped habitat enc : {len(gz_hab)/1024:.1f} KB")
    print(f"  Gzipped kfbg links  : {len(gz_lnk)/1024:.1f} KB")
    print(f"  Habitat classes ({len(habitat['classes'])}): {habitat['classes']}")
