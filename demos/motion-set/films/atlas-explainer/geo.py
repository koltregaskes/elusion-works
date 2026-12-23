"""Natural Earth geometry for the plate: coastlines as polylines, and two world textures
(a land mask and distance-to-coast in kilometres) that the ground is painted from per pixel.
Textures are derived once and cached under out/cache; nothing here is random."""
import json, os
import numpy as np
import skia
from scipy.spatial import cKDTree
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get("ATLAS_CACHE", os.path.join(SET, "out", "cache"))
NE = os.path.join(CACHE, "ne")
TW, TH = 8192, 4096          # land mask
DW, DH = 4096, 2048          # distance field
LAKE_MIN_RANK = 1            # lakes drawn: Natural Earth scalerank 0 and 1 (the Caspian, the Great Lakes, ...)


def _load(name):
    p = os.path.join(NE, name + ".geojson")
    if not os.path.exists(p):
        raise SystemExit("missing %s: run data/build_fixture.py first, it fetches Natural Earth" % p)
    return json.load(open(p))["features"]


def _rings(features, keep=lambda p: True):
    out = []
    for f in features:
        if not keep(f["properties"]):
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            out.append([np.array(r, float)[:, :2] for r in poly])
    return out


_cache = {}


def coast():
    """Coastline and large-lake shore polylines, as a list of (N, 2) lon/lat arrays."""
    if "coast" not in _cache:
        lines = []
        for f in _load("ne_50m_coastline"):
            g = f["geometry"]
            parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
            lines += [np.array(p, float)[:, :2] for p in parts]
        for poly in _rings(_load("ne_50m_lakes"), lambda p: p.get("scalerank", 9) <= LAKE_MIN_RANK):
            lines.append(poly[0])
        _cache["coast"] = lines
    return _cache["coast"]


def borders():
    """Land boundaries between countries, generalised (Natural Earth 1:110m), as lon/lat lines."""
    out = []
    for f in _load("ne_110m_admin_0_boundary_lines_land"):
        g = f["geometry"]
        for l in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]):
            out.append(np.array(l, float))
    return out


def country_labels():
    """Natural Earth's own label point for every country: (name, lon, lat)."""
    out = []
    for f in _load("ne_110m_admin_0_countries"):
        p = f["properties"]
        if p.get("LABEL_X") is not None and "." not in p["NAME"]:
            out.append((p["NAME"], float(p["LABEL_X"]), float(p["LABEL_Y"])))
    return out


def country_ring(code):
    """The largest ring (the mainland) of a country by its three-letter code: an (n, 2) array of lon, lat,
    with a point at least every half degree."""
    best = None
    for f in _load("ne_110m_admin_0_countries"):
        p = f["properties"]
        if code not in (p.get("ADM0_A3"), p.get("ISO_A3"), p.get("ISO_A3_EH"), p.get("GU_A3")):
            continue
        for poly in _rings([f]):
            r = poly[0]
            x = r[:, 0] * np.cos(np.radians(r[:, 1])); y = r[:, 1]
            area = abs(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
            if best is None or area > best[0]:
                best = (area, r)
    if best is None:
        return None
    r = best[1]; out = []
    for a_, b_ in zip(r[:-1], r[1:]):
        n = max(1, int(np.ceil(np.abs(b_ - a_).max() / 0.5)))
        out.append(a_ + (b_ - a_) * (np.arange(n) / n)[:, None])
    return np.concatenate(out + [r[-1:]])


def _mask():
    p = os.path.join(CACHE, "land_%d.npy" % TW)
    if os.path.exists(p):
        return np.load(p)
    surf = skia.Surface(TW, TH)
    c = surf.getCanvas(); c.clear(skia.ColorBLACK)

    def draw(polys, colour):
        path = skia.Path(); path.setFillType(skia.PathFillType.kEvenOdd)
        for poly in polys:
            for r in poly:
                x = (r[:, 0] + 180) / 360 * TW; y = (90 - r[:, 1]) / 180 * TH
                path.moveTo(float(x[0]), float(y[0]))
                for i in range(1, len(x)):
                    path.lineTo(float(x[i]), float(y[i]))
                path.close()
        c.drawPath(path, skia.Paint(Color=colour, AntiAlias=True))
    draw(_rings(_load("ne_50m_land")), skia.ColorWHITE)
    draw(_rings(_load("ne_50m_lakes"), lambda p: p.get("scalerank", 9) <= LAKE_MIN_RANK), skia.ColorBLACK)
    m = surf.toarray()[:, :, 0].astype(np.float32) / 255.0
    np.save(p, m)
    return m


def _dist():
    p = os.path.join(CACHE, "coastkm_%d.npy" % DW)
    if os.path.exists(p):
        return np.load(p)
    pts = []
    for l in coast():
        d = np.hypot(np.diff(l[:, 0]) * np.cos(np.radians(l[:-1, 1])), np.diff(l[:, 1]))
        n = np.maximum(1, np.ceil(d / 0.05).astype(int))          # a vertex at least every 0.05 degrees (about 5 km)
        for i in range(len(l) - 1):
            t = np.arange(n[i])[:, None] / n[i]
            pts.append(l[i] + (l[i + 1] - l[i]) * t)
    pts = np.concatenate(pts)

    def xyz(lon, lat):
        lo = np.radians(lon); la = np.radians(lat)
        return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)
    tree = cKDTree(xyz(pts[:, 0], pts[:, 1]))
    lon = (np.arange(DW) + 0.5) / DW * 360 - 180; lat = 90 - (np.arange(DH) + 0.5) / DH * 180
    LO, LA = np.meshgrid(lon, lat)
    chord, _ = tree.query(xyz(LO.ravel(), LA.ravel()), workers=-1)
    km = (2 * np.arcsin(np.clip(chord / 2, 0, 1)) * 6371.0088).reshape(DH, DW).astype(np.float32)
    np.save(p, km)
    return km


# ---------------------------------------------------------------- finer geometry for the enlarged map
FINE = (22.0, 20.0, 64.0, 46.0)      # lon0, lat0, lon1, lat1 of the region drawn from Natural Earth 1:10m
FINE_STEP = 0.0125                   # degrees per texel of its land mask (about 1.2 km)
FINE_DSTEP = 0.025                   # degrees per texel of its distance field
FINE_LAKE_RANK = 5                   # lakes drawn there: scalerank up to 5 (the Dead Sea, Galilee, Urmia, Van, ...)
SKIP_BOUNDARY = ("Sovereign Base", "No Mans")      # too fine for this scale


def _in_fine(a, pad=0.0):
    return (a[:, 0] >= FINE[0] - pad) & (a[:, 0] <= FINE[2] + pad) & (a[:, 1] >= FINE[1] - pad) & (a[:, 1] <= FINE[3] + pad)


def _clip_runs(line, pad=1.0):
    """The parts of a polyline that lie inside the fine region (with a margin), as separate runs."""
    ok = _in_fine(line, pad)
    out, i = [], 0
    while i < len(line):
        if ok[i]:
            j = i
            while j + 1 < len(line) and ok[j + 1]:
                j += 1
            a, b = max(0, i - 1), min(len(line), j + 2)
            if b - a >= 2:
                out.append(line[a:b])
            i = j + 1
        else:
            i += 1
    return out


def _fine_lakes():
    return _rings(_load("ne_10m_lakes"), lambda p: (p.get("scalerank") or 9) <= FINE_LAKE_RANK)


def coast_fine():
    """Coast and lake shores of the fine region from Natural Earth 1:10m."""
    if "coast_fine" not in _cache:
        lines = []
        for f in _load("ne_10m_coastline"):
            g = f["geometry"]
            for p in (g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]):
                lines += _clip_runs(np.array(p, float)[:, :2])
        for poly in _fine_lakes():
            if _in_fine(poly[0]).any():
                lines.append(poly[0])
        _cache["coast_fine"] = lines
    return _cache["coast_fine"]


def borders_fine():
    """Land boundaries of the fine region from Natural Earth 1:10m, as (line, settled). settled is False
    where Natural Earth classes the line as disputed, indefinite, a ceasefire line or a buffer zone."""
    if "borders_fine" not in _cache:
        out = []
        for f in _load("ne_10m_admin_0_boundary_lines_land"):
            p = f["properties"]
            if any(k in " ".join(str(p.get(q) or "") for q in ("ADM0_LEFT", "ADM0_RIGHT", "NAME")) for k in SKIP_BOUNDARY):
                continue
            settled = str(p.get("FEATURECLA") or "").startswith("International boundary")
            g = f["geometry"]
            for l in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]):
                for run in _clip_runs(np.array(l, float)[:, :2]):
                    out.append((run, settled))
        _cache["borders_fine"] = out
    return _cache["borders_fine"]


def _fine_mask():
    p = os.path.join(CACHE, "land_fine_%s.npy" % FINE_STEP)
    if os.path.exists(p):
        return np.load(p)
    w = int(round((FINE[2] - FINE[0]) / FINE_STEP)); h = int(round((FINE[3] - FINE[1]) / FINE_STEP))
    surf = skia.Surface(w, h)
    c = surf.getCanvas(); c.clear(skia.ColorBLACK)

    def draw(polys, colour):
        path = skia.Path(); path.setFillType(skia.PathFillType.kEvenOdd)
        for poly in polys:
            if not ((poly[0][:, 0].max() > FINE[0] - 1) and (poly[0][:, 0].min() < FINE[2] + 1) and (poly[0][:, 1].max() > FINE[1] - 1) and (poly[0][:, 1].min() < FINE[3] + 1)):
                continue
            for r in poly:
                x = (r[:, 0] - FINE[0]) / FINE_STEP; y = (FINE[3] - r[:, 1]) / FINE_STEP
                path.moveTo(float(x[0]), float(y[0]))
                for i in range(1, len(x)):
                    path.lineTo(float(x[i]), float(y[i]))
                path.close()
        c.drawPath(path, skia.Paint(Color=colour, AntiAlias=True))
    draw(_rings(_load("ne_10m_land")), skia.ColorWHITE)
    draw(_fine_lakes(), skia.ColorBLACK)
    m = surf.toarray()[:, :, 0].astype(np.float32) / 255.0
    np.save(p, m)
    return m


def _fine_dist():
    p = os.path.join(CACHE, "coastkm_fine_%s.npy" % FINE_DSTEP)
    if os.path.exists(p):
        return np.load(p)
    pts = []
    for l in coast_fine():
        d = np.hypot(np.diff(l[:, 0]) * np.cos(np.radians(l[:-1, 1])), np.diff(l[:, 1]))
        n = np.maximum(1, np.ceil(d / 0.01).astype(int))           # a vertex at least every 0.01 degrees (about 1 km)
        for i in range(len(l) - 1):
            t = np.arange(n[i])[:, None] / n[i]
            pts.append(l[i] + (l[i + 1] - l[i]) * t)
    pts = np.concatenate(pts)

    def xyz(lon, lat):
        lo = np.radians(lon); la = np.radians(lat)
        return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)
    tree = cKDTree(xyz(pts[:, 0], pts[:, 1]))
    w = int(round((FINE[2] - FINE[0]) / FINE_DSTEP)); h = int(round((FINE[3] - FINE[1]) / FINE_DSTEP))
    lon = FINE[0] + (np.arange(w) + 0.5) * FINE_DSTEP; lat = FINE[3] - (np.arange(h) + 0.5) * FINE_DSTEP
    LO, LA = np.meshgrid(lon, lat)
    chord, _ = tree.query(xyz(LO.ravel(), LA.ravel()), workers=-1)
    km = (2 * np.arcsin(np.clip(chord / 2, 0, 1)) * 6371.0088).reshape(h, w).astype(np.float32)
    np.save(p, km)
    return km


def fine_textures():
    if "fine" not in _cache:
        _cache["fine"] = (_fine_mask(), _fine_dist())
    return _cache["fine"]


def sample_fine(tex, lon, lat):
    """Sample a texture of the fine region. Returns the values and a weight that is 1 well inside the
    region and falls to 0 over its outer 1.5 degrees, so it can be laid over the world texture with no edge."""
    h, w = tex.shape
    x = (lon - FINE[0]) / (FINE[2] - FINE[0]) * w - 0.5
    y = (FINE[3] - lat) / (FINE[3] - FINE[1]) * h - 0.5
    v = ndimage.map_coordinates(tex, [y, x], order=1, mode="nearest", prefilter=False)
    edge = np.minimum(np.minimum(lon - FINE[0], FINE[2] - lon), np.minimum(lat - FINE[1], FINE[3] - lat))
    return v, np.clip(edge / 1.5, 0.0, 1.0)


def textures():
    if "tex" not in _cache:
        _cache["tex"] = (_mask(), _dist())
    return _cache["tex"]


def sample(tex, lon, lat, order=1):
    """Sample an equirectangular texture at lon/lat degrees (wraps in longitude)."""
    h, w = tex.shape
    x = (lon + 180.0) / 360.0 * w - 0.5
    y = (90.0 - lat) / 180.0 * h - 0.5
    return ndimage.map_coordinates(tex, [y, x % w], order=order, mode="grid-wrap", prefilter=False)


def graticule(step=15, dense=1.0):
    """Meridians and parallels every `step` degrees as lon/lat polylines. Meridians stop at 80 degrees
    so they do not crowd into the poles, apart from every 90 degrees."""
    lines = []
    for lon in range(-180, 180, step):
        top = 90 if lon % 90 == 0 else 75
        la = np.arange(-top, top + 1e-9, dense)
        lines.append(("m", lon, np.stack([np.full_like(la, lon), la], 1)))
    for lat in range(-90 + step, 90, step):
        lo = np.arange(-180, 180 + 1e-9, dense)
        lines.append(("p", lat, np.stack([lo, np.full_like(lo, lat)], 1)))
    return lines
