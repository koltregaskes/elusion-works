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
