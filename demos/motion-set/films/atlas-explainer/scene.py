#!/usr/bin/env python3
"""Picture for the News Atlas explainer. Every mark and number is computed from data/fixture.json.

    python scene.py -- --quality final --frames 0-1271 --scale 100 --out DIR

Writes 16-bit PNG frames f%04d.png and, beside them, labels.jsonl (every piece of text drawn, with its
box) and tracks.jsonl (the path of every story line), which the review reads. The frame number is the
only clock; nothing is random except one fixed-seed paper texture.
"""
import argparse, json, os, struct, sys, zlib
import numpy as np
import skia

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib"))
sys.path.insert(0, HERE)
import easing as E            # noqa: E402
import geo, lettering as L, proj, timeline as T   # noqa: E402

E.CURVES["bezier"].update(json.load(open(os.path.join(HERE, "easing.add.json")))["bezier"])
FX = T.FIXTURE
META = FX["meta"]
W, H = 1920, 1080
SS = 2                         # vector layers are drawn at twice the output size and averaged down


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


PAL = json.load(open(os.path.join(HERE, "palette.json")))
INK = {k: rgb(v) for k, v in PAL["inks"].items()}
LINK_COL = {k: rgb(v) for k, v in PAL["links"].items()}
LINKS = FX["links"]
C = FX["countries"]

# ---------------------------------------------------------------- layout (pixels at 1920 x 1080)
COL_X = 72
GLOBE_C = (1120.0, 506.0)
GLOBE_R = 450.0
HAMMER_C = (1225.0, 455.0)
HAMMER_R = 226.0
# where the globe comes to rest: chosen for the story, so that both ends of every line lie well inside the disc
# (the United States and China, the two farthest, are at 0.83 and 0.82 of the radius; at 52 N they were at 0.90)
REST = dict(lon0=20.0, lat0=70.0)
HAMMER_LON0, HAMMER_LAT0 = 11.0, 52.0         # oblique: the cut runs down the Pacific from 50 N, so the line over
                                              # the Arctic is not broken
LOC_C = (1538.0, 878.0); LOC_R = 112.0        # the world map as the locator under the chart
INSET = dict(x=1504.0, y=770.0, w=380.0, h=258.0, lon0=41.9, lat0=33.4, km=1950.0)
NEAR_MAG = 883.0 / INSET["h"]                 # the close view is the inset's map, this many times larger
WIN = dict(x=1872.0 - INSET["w"] * NEAR_MAG, y=72.0, w=INSET["w"] * NEAR_MAG, h=883.0)        # top on the cartouche's cap line, foot on the key's last line
ROW_Y0, ROW_DY = 344.0, 46.0
CHART_X0 = 520.0
CHART_PX = 1.25                               # pixels per event
BAR_W = 16.0
AXIS_Y = 300.0
TICKS = [0, 200, 400, 600, 800, 1000]
LINE_W = 9.0                                  # pixel width of the busiest line; others in proportion
CIRCLE_K = 0.60                               # circle radius = CIRCLE_K * sqrt(events) at the globe's scale
NAMES = {l["id"]: "%s \u00b7 %s" % tuple(sorted((C[l["a"]]["name"], C[l["b"]]["name"]))) for l in LINKS}


def row_y(i):
    return ROW_Y0 + i * ROW_DY


def fmt(n):
    return "{:,}".format(int(n))


# ---------------------------------------------------------------- data prepared once
CELLS = np.array([[c[0], c[1], c[2]] for c in FX["cells"]], float)
CELL_CUM = np.zeros((len(FX["cells"]), 97))
for _i, _c in enumerate(FX["cells"]):
    for _s, _n in _c[3]:
        CELL_CUM[_i, _s + 1:] += _n
LOCATED_CUM = CELL_CUM.sum(0)
assert int(LOCATED_CUM[-1]) == META["located"] and (CELL_CUM[:, -1] == CELLS[:, 2]).all()
EVENTS_CUM = np.concatenate([[0], np.cumsum(FX["steps"])])


def arc(a, b, n=384):
    lon, lat, km = proj.great_circle(C[a]["lon"], C[a]["lat"], C[b]["lon"], C[b]["lat"], n)
    return lon, lat, km


ARCS = [arc(l["a"], l["b"]) for l in LINKS]
CTX = [arc(a, b, 48) + (n,) for a, b, n in FX["context_links"]]


def frame_view(rect):
    """The enlarged map (Lambert azimuthal equal-area about its own centre) filling a rectangle."""
    R = rect["w"] / (INSET["km"] / proj.EARTH_KM)
    return proj.View(INSET["lon0"], INSET["lat0"], 1.0, 0.5, R, rect["x"] + rect["w"] / 2, rect["y"] + rect["h"] / 2)


IV = frame_view(INSET)
NEARV = frame_view(WIN)


def in_inset(lon, lat):
    x, y, _ = IV.pt(np.array([lon]), np.array([lat]))
    return INSET["x"] + 10 < x[0] < INSET["x"] + INSET["w"] - 10 and INSET["y"] + 10 < y[0] < INSET["y"] + INSET["h"] - 10


# a link is drawn in the enlarged inset when both its ends fall inside it, otherwise on the main map
IN_INSET = [in_inset(C[l["a"]]["lon"], C[l["a"]]["lat"]) and in_inset(C[l["b"]]["lon"], C[l["b"]]["lat"]) for l in LINKS]
assert tuple(i for i, v in enumerate(IN_INSET) if v) == T.REGIONAL, "timeline.NEAR_BOX and the enlarged map disagree about which pairs are close neighbours"


# ---------------------------------------------------------------- the animation: pure functions of the frame
def seg(f, a, b, name):
    return E.seg(f, a, b, name)


def rest_view():
    return proj.View(REST["lon0"], REST["lat0"], 1.0, 1.0, GLOBE_R, *GLOBE_C)


def main_view(f):
    a, b = T.UNROLL
    if f < a:
        t = seg(f, T.S["plate"][0], T.S["places"][0] + 20, "drift")
        return proj.View(-78.0 + (REST["lon0"] + 78.0) * t, 12.0 + (REST["lat0"] - 12.0) * t, 1.0, 1.0, GLOBE_R, *GLOBE_C)
    tau = seg(f, a, b, "unfurl")
    sh = seg(f, T.SHRINK[0], T.SHRINK[1], "carry")
    R = E.lerp(E.lerp(GLOBE_R, HAMMER_R, tau), LOC_R, sh)
    cx, cy = E.lerp(GLOBE_C[0], HAMMER_C[0], tau), E.lerp(GLOBE_C[1], HAMMER_C[1], tau)
    return proj.View(E.lerp(REST["lon0"], HAMMER_LON0, tau), E.lerp(REST["lat0"], HAMMER_LAT0, tau), 1 - 0.5 * tau, 1 - 0.5 * tau, R,
                     E.lerp(cx, LOC_C[0], sh), E.lerp(cy, LOC_C[1], sh))


INSET_OUT = (T.FOLD[0] + 112, T.FOLD[0] + 142)       # the inset leaves once its three lines have lifted


def region_edge():
    """The edge of the enlarged map's area as longitude and latitude, 24 points a side from its top left."""
    cs = [(INSET["x"] + xx * INSET["w"], INSET["y"] + yy * INSET["h"]) for xx, yy in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))]
    e = np.concatenate([np.linspace(cs[k], cs[k + 1], 24) for k in range(4)])
    lam, phi, ok = proj.inverse((e[:, 0] - IV.cx) / IV.R, -(e[:, 1] - IV.cy) / IV.R, IV.s, IV.kappa)
    lo, la = proj.unrotate(lam, phi, IV.lon0, IV.lat0)
    return e, lo, la


def box_rect():
    """The marked area on the globe at rest, as the rectangle that bounds it: where the plate opens from."""
    e, lo, la = region_edge()
    x, y, _ = rest_view().pt(lo, la)
    return dict(x=float(x.min()), y=float(y.min()), w=float(x.max() - x.min()), h=float(y.max() - y.min()))


def window_at(f):
    """The enlarged map as its own framed plate. It opens out of the marked box (the frame grows; the map inside
    is already in place and does not move), rests, then shrinks about a fixed point to the inset's place and
    stays there until its lines have lifted. Returns (rect, view, magnification) or None."""
    if f < T.OPEN[0] or f >= INSET_OUT[1]:
        return None
    if f < T.PULL[0]:
        k = seg(f, T.OPEN[0], T.OPEN[1], "carry")
        b = box_rect()
        return dict((q, E.lerp(b[q], WIN[q], k)) for q in "xywh"), NEARV, NEAR_MAG
    k = seg(f, T.PULL[0], T.PULL[1], "carry")
    m = E.lerp(NEAR_MAG, 1.0, k)                 # by equal steps, so every point travels at an even pace
    u = (NEAR_MAG - m) / (NEAR_MAG - 1.0)
    w, h = INSET["w"] * m, INSET["h"] * m
    cx = E.lerp(WIN["x"] + WIN["w"] / 2, INSET["x"] + INSET["w"] / 2, u); cy = E.lerp(WIN["y"] + WIN["h"] / 2, INSET["y"] + INSET["h"] / 2, u)
    rect = dict(x=cx - w / 2, y=cy - h / 2, w=w, h=h)
    return rect, frame_view(rect), m


def ltrb(r):
    return (r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])


def fine_weight(view):
    """How far the finer (1:10m) geometry has replaced the world's (1:50m): by scale, 2.8 to 1.8 km a pixel."""
    return float(np.clip((2.8 - proj.EARTH_KM / view.R) / 1.0, 0.0, 1.0))


def fade(f, a, b, n=10, m=10):
    """1 between a and b, with n frames in and m frames out."""
    return max(0.0, min(1.0, (f - a) / float(n), (b - f) / float(m)))


# ---------------------------------------------------------------- rendering helpers
def paint(col, alpha=1.0, width=None, cap=skia.Paint.kRound_Cap):
    p = skia.Paint(AntiAlias=True)
    p.setColor4f(skia.Color4f(col[0], col[1], col[2], float(alpha)))
    if width is not None:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(float(width)); p.setStrokeCap(cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def poly(path, pts, close=False):
    path.moveTo(float(pts[0, 0]), float(pts[0, 1]))
    for i in range(1, len(pts)):
        path.lineTo(float(pts[i, 0]), float(pts[i, 1]))
    if close:
        path.close()


def path_of(lines, close=False):
    p = skia.Path()
    for l in lines:
        if len(l) >= 2:
            poly(p, l, close)
    return p


def surface(scale):
    info = skia.ImageInfo.Make(int(W * scale * SS), int(H * scale * SS), skia.kRGBA_F16_ColorType, skia.kPremul_AlphaType)
    s = skia.Surface.MakeRaster(info)
    c = s.getCanvas(); c.clear(skia.Color4f(0, 0, 0, 0)); c.scale(scale * SS, scale * SS)
    return s, c


def grab(s):
    a = s.toarray(colorType=skia.kRGBA_F16_ColorType).astype(np.float32)      # comes back unpremultiplied
    a[..., :3] *= a[..., 3:4]
    h, w, _ = a.shape
    return a.reshape(h // SS, SS, w // SS, SS, 4).mean(axis=(1, 3))


def over(base, layer):
    return layer[..., :3] + base * (1.0 - layer[..., 3:4])


_static = {}


def plate_ground(scale):
    """The dark plate: a fixed, faintly mottled ground. Made once; identical on every frame."""
    k = ("plate", scale)
    if k not in _static:
        from scipy import ndimage
        w, h = int(W * scale), int(H * scale)
        r = np.random.default_rng(20261222)
        low = ndimage.gaussian_filter(r.standard_normal((h, w)), 90 * scale); low /= np.abs(low).max()
        mid = ndimage.gaussian_filter(r.standard_normal((h, w)), 2.2 * scale); mid /= np.abs(mid).max()
        yy, xx = np.mgrid[0:h, 0:w]
        vig = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2 * 0.6)
        g = np.array(INK["ground"], np.float32)[None, None] * (1.0 + 0.10 * low + 0.035 * mid - 0.55 * vig)[..., None]
        _static[k] = (g + (r.random((h, w, 3)) - 0.5) / 1023.0).astype(np.float32)     # fixed sub-step dither for the 10-bit master
    return _static[k]


def map_ground(view, scale, clip_rect=None):
    """Sea, land and waterlines for one projection state, painted per pixel through the inverse
    projection. Returns (rgb, alpha) for the bounding box only, with its origin."""
    from scipy import ndimage
    o = view.outline()
    if clip_rect is None:
        x0, y0, x1, y1 = o[:, 0].min() - 2, o[:, 1].min() - 2, o[:, 0].max() + 2, o[:, 1].max() + 2
    else:
        x0, y0, x1, y1 = clip_rect
    X0, Y0 = int(np.floor(max(0, x0) * scale)), int(np.floor(max(0, y0) * scale))
    X1, Y1 = int(np.ceil(min(W, x1) * scale)), int(np.ceil(min(H, y1) * scale))
    w, h = X1 - X0, Y1 - Y0
    v = proj.View(view.lon0, view.lat0, view.s, view.kappa, view.R, view.cx - X0 / scale, view.cy - Y0 / scale)
    lon, lat, ok = v.lonlat_grid(w, h, scale)
    land_t, km_t = geo.textures()
    land = geo.sample(land_t, lon, lat)
    km = geo.sample(km_t, lon, lat)
    wf = fine_weight(view)
    if wf > 0:                 # generalised by scale: the close view is painted from finer coasts and lakes
        fl, fk = geo.fine_textures()
        l2, wt = geo.sample_fine(fl, lon, lat); k2, _ = geo.sample_fine(fk, lon, lat)
        land = land + (l2 - land) * wt * wf; km = km + (k2 - km) * wt * wf
    px = km / (proj.EARTH_KM / (view.R * scale)) / scale         # distance offshore in output pixels at 1920 wide
    sea = 1.0 - land
    # generalised by scale: fewer waterlines as a pixel covers more ground
    kmpp = proj.EARTH_KM / view.R
    lines = np.zeros_like(px)
    for (d, a_), thr in zip(((3.2, 0.30), (7.0, 0.22), (11.6, 0.15), (17.0, 0.10), (23.2, 0.06)), (90.0, 45.0, 22.0, 11.0, 8.0)):
        wgt = float(np.clip((thr - kmpp) / (0.25 * thr), 0.0, 1.0))
        if wgt > 0:
            lines += wgt * a_ * np.exp(-((px - d) / 0.62) ** 2)
    # sea: deep offshore, building in tone and colour to the coast
    shelf = 0.62 * np.exp(-px / 10.0) + 0.38 * np.exp(-px / 46.0)
    sea_c = np.array(INK["sea"], np.float32) + (np.array(INK["sea_shelf"], np.float32) - np.array(INK["sea"], np.float32)) * shelf[..., None]
    # land: a lighter band along the coast falling to a deeper interior (screen-space, so it holds at any scale)
    inl = ndimage.gaussian_filter(land, 7.0 * scale)
    rim = np.clip((1.0 - inl) * 2.0, 0.0, 1.0)
    land_c = np.array(INK["land"], np.float32) + (np.array(INK["land_rim"], np.float32) - np.array(INK["land"], np.float32)) * rim[..., None]
    col = sea_c * sea[..., None] + land_c * land[..., None]
    col = col + (np.array(INK["waterline"], np.float32) - col) * (lines * sea)[..., None]
    # alpha: the visible world, anti-aliased from the outline polygon
    ms = skia.Surface(w, h); mc = ms.getCanvas(); mc.clear(skia.ColorTRANSPARENT)
    mc.translate(-X0, -Y0); mc.scale(scale, scale)
    if clip_rect is not None:
        mc.clipRect(skia.Rect.MakeLTRB(*clip_rect), doAntiAlias=True)
    mc.drawPath(path_of([o], True), skia.Paint(Color=skia.ColorWHITE, AntiAlias=True))
    a = ms.toarray()[:, :, 3].astype(np.float32) / 255.0
    return col.astype(np.float32), a * ok, (X0, Y0)


GRAT = geo.graticule(15)
_coast_arr = None


def coast_arr():
    global _coast_arr
    if _coast_arr is None:
        parts = []
        for l in geo.coast():
            parts += [l, np.full((1, 2), np.nan)]
        _coast_arr = np.concatenate(parts)
    return _coast_arr


_border_arr = None


def border_arr():
    global _border_arr
    if _border_arr is None:
        parts = []
        for l in geo.borders():
            parts += [l, np.full((1, 2), np.nan)]
        _border_arr = np.concatenate(parts)
    return _border_arr


_fine_arr = {}


def fine_arr(kind):
    if kind not in _fine_arr:
        def join(ls):
            parts = []
            for l in ls:
                parts += [l, np.full((1, 2), np.nan)]
            return np.concatenate(parts)
        _fine_arr["coast"] = join(geo.coast_fine())
        _fine_arr["settled"] = join([l for l, ok in geo.borders_fine() if ok])
        _fine_arr["unsettled"] = join([l for l, ok in geo.borders_fine() if not ok])
        _fine_arr["grat5"] = join([ll for kind_, val, ll in geo.graticule(5)])
    return _fine_arr[kind]


def draw_map_lines(c, view, strength=1.0, detail=True, coast=1.0, clip=None, edge=True):
    """Graticule, boundaries, coast and the edge of the world for one view. `clip` is a rectangle (l, t, r, b)
    the map is seen through. Finer coasts and boundaries replace the world's as the scale grows."""
    o = view.outline()
    wf = fine_weight(view)
    c.save()
    if clip is not None:
        c.clipRect(skia.Rect.MakeLTRB(*clip), doAntiAlias=True)
    c.save(); c.clipPath(path_of([o], True), doAntiAlias=True)
    g = skia.Path()
    for kind, val, ll in GRAT:
        for l in view.lines(ll[:, 0], ll[:, 1]):
            poly(g, l)
    c.drawPath(g, paint(INK["sepia"], 0.30 * strength, 0.8))
    eq = [l for kind, val, ll in GRAT if kind == "p" and val == 0 for l in view.lines(ll[:, 0], ll[:, 1])]
    c.drawPath(path_of(eq), paint(INK["sepia"], 0.32 * strength, 0.8))
    if wf > 0:
        g5 = fine_arr("grat5")
        c.drawPath(path_of(view.lines(g5[:, 0], g5[:, 1])), paint(INK["sepia"], 0.22 * strength * wf, 0.8))
    if detail:            # quiet, generalised boundaries: the film is about pairs of countries
        ba = border_arr()
        if wf < 1:
            c.drawPath(path_of(view.lines(ba[:, 0], ba[:, 1])), paint(INK["coast"], 0.34 * strength * coast * (1 - wf), 0.8))
        if wf > 0:
            fs, fu = fine_arr("settled"), fine_arr("unsettled")
            c.drawPath(path_of(view.lines(fs[:, 0], fs[:, 1])), paint(INK["coast"], 0.46 * strength * coast * wf, 1.0))
            pu = paint(INK["coast"], 0.55 * strength * coast * wf, 1.0, skia.Paint.kButt_Cap)
            pu.setPathEffect(skia.DashPathEffect.Make([5.0, 4.0], 0.0))      # disputed, indefinite or ceasefire lines
            c.drawPath(path_of(view.lines(fu[:, 0], fu[:, 1])), pu)
    ca = coast_arr()
    if wf < 1:
        c.drawPath(path_of(view.lines(ca[:, 0], ca[:, 1])), paint(INK["coast"], 0.9 * strength * coast * (1 - wf), 1.15 if detail else 0.9))
    if wf > 0:
        fc = fine_arr("coast")
        c.drawPath(path_of(view.lines(fc[:, 0], fc[:, 1])), paint(INK["coast"], 0.9 * strength * coast * wf, 1.15))
    c.restore()
    if edge:
        c.drawPath(path_of([o], True), paint(INK["bone"], 0.75 * strength, 1.6))
    c.restore()


_base = {}


def base_layer(view, scale, f, clip=None):
    """Plate, map ground, graticule and coast: cached while the projection does not change.
    In the opening the globe is drawn on: first its outline and graticule, then sea, land and coast.
    `clip` is the window the map is seen through during the push in."""
    g1 = seg(f, -30, 10, "drift"); g2 = seg(f, -10, 56, "drift")      # the globe is already there on the first frame; its land and coast come in
    k = (view.key(), scale, round(g1, 4), round(g2, 4), clip)
    if k not in _base:
        _base.clear()
        img = plate_ground(scale).copy()
        if g2 > 0:
            col, a, (x0, y0) = map_ground(view, scale, clip)
            h, w = a.shape
            sub = img[y0:y0 + h, x0:x0 + w]
            sub += (col - sub) * (a * g2)[..., None]
        if g1 > 0:
            s, c = surface(scale)
            draw_map_lines(c, view, g1, True, g2, clip)
            img = over(img, grab(s))
        _base[k] = img
    return _base[k]


# ---------------------------------------------------------------- story lines: map position, bar position, and the fold between
FAN = {}
FAN_WORLD = {}       # {link: (the middle link of its group, offset in px)}
FAN_NODE = "USA"


def _node_px(v):
    x, y, _ = v.pt(np.array([C[FAN_NODE]["lon"]]), np.array([C[FAN_NODE]["lat"]]))
    return np.array([x[0], y[0]])


def _fan_world():
    """The world lines that leave the busiest shared place within 25 degrees of one another (measured on the
    globe at rest): the middle one keeps its course, its neighbours sit beside it."""
    v = rest_view(); node = _node_px(v); g = []
    for i in range(len(LINKS)):
        if IN_INSET[i] or FAN_NODE not in (LINKS[i]["a"], LINKS[i]["b"]):
            continue
        x, y, _ = v.pt(*ARCS[i][:2]); p = np.stack([x, y], 1)
        if np.hypot(*(p[0] - node)) > np.hypot(*(p[-1] - node)):
            p = p[::-1]
        d = p[6] - p[0]; g.append((np.degrees(np.arctan2(d[1], d[0])), i))
    g.sort()
    runs = [[g[0]]]
    for a_ in g[1:]:
        (runs[-1] if a_[0] - runs[-1][-1][0] < 25.0 else runs.append([a_]) or runs[-1])
        if runs[-1][-1] is not a_:
            runs[-1].append(a_)
    for r in runs:
        if len(r) < 2:
            continue
        m = len(r) // 2; mid = r[m][1]
        for k_ in range(len(r)):
            if k_ == m:
                continue
            between = r[min(k_, m) + 1:max(k_, m)]
            off = link_width(r[k_][1]) / 2 + sum(link_width(q[1]) for q in between) + link_width(mid) / 2 + 1.5 * (abs(k_ - m))
            FAN_WORLD[r[k_][1]] = (mid, off)


def _fan():
    """Which close pairs are set beside another at a shared place: {link: (end 0 or 1, side, offset in px)}."""
    reg = [i for i in range(len(LINKS)) if IN_INSET[i]]
    P = {}
    for i in reg:
        x, y, _ = NEARV.pt(*ARCS[i][:2]); P[i] = np.stack([x, y], 1)
    for i in reg:
        for j in reg:
            if link_width(i) >= link_width(j):
                continue
            for ei in (0, 1):
                for ej in (0, 1):
                    a, b = P[i][-1 if ei else 0], P[j][-1 if ej else 0]
                    if np.hypot(*(a - b)) > 2.0:
                        continue
                    di = P[i][0 if ei else -1] - a; dj = P[j][0 if ej else -1] - b
                    cross = di[0] * dj[1] - di[1] * dj[0]
                    ang = np.degrees(np.arcsin(min(1.0, abs(cross) / (np.hypot(*di) * np.hypot(*dj)))))
                    if ang < 20.0 and di @ dj > 0:
                        d = P[i][-1] - P[i][0]; nrm = np.array([-d[1], d[0]]) / np.hypot(*d)
                        # to the side the thinner line already leans towards
                        side = 1.0 if (P[i][len(P[i]) // 2] - P[j][np.argmin(np.hypot(*(P[j] - P[i][len(P[i]) // 2]).T))]) @ nrm > 0 else -1.0
                        FAN[i] = (ei, side, (link_width(i) + link_width(j)) / 2 + 1.5)


def link_px(i, view, iv=None):
    """The line of link i as pixel points, west end first: on the main map, or, for a pair of close
    neighbours once the enlarged map `iv` is its own frame, in that frame."""
    lon, lat, _ = ARCS[i]
    v = iv if (IN_INSET[i] and iv is not None) else view
    x, y, m = v.pt(lon, lat)
    p = np.stack([x, y], 1)
    if i in FAN_WORLD and v is view and v is not NEARV:
        # the wide lines that leave one place in nearly one direction are set side by side there, in the order
        # their far ends lie, each tapering back to its true course: a line is a count, not a route
        j0, off = FAN_WORLD[i]
        end = 0 if np.hypot(*(p[0] - _node_px(v))) < np.hypot(*(p[-1] - _node_px(v))) else 1
        t = np.linspace(0.0, 1.0, len(p)) ** 2 if end else np.linspace(1.0, 0.0, len(p)) ** 2
        q = p[::-1] if end else p
        d = q[6] - q[0]
        xj, yj, _ = v.pt(*ARCS[j0][:2]); pj = np.stack([xj, yj], 1)
        if np.hypot(*(pj[0] - _node_px(v))) > np.hypot(*(pj[-1] - _node_px(v))):
            pj = pj[::-1]
        dj = pj[6] - pj[0]
        nrm = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-9)
        side = 1.0 if (d[0] * dj[1] - d[1] * dj[0]) < 0 else -1.0
        sc = v.R / HAMMER_R if (v.s < 1 and v.R < HAMMER_R) else 1.0
        p = p + nrm[None, :] * (side * off * sc * t)[:, None]
    if i in FAN and (v is iv or v is NEARV):
        # where two close pairs leave one place in nearly the same direction, the thinner is set beside the
        # wider at that end (and tapers back to its true course), so neither hides the other; the map says so
        end, side, off = FAN[i]
        d = p[-1] - p[0]; nrm = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-9)
        t = np.linspace(0.0, 1.0, len(p)) if end else np.linspace(1.0, 0.0, len(p))
        p = p + nrm[None, :] * (side * off * t)[:, None]
    if p[0, 0] > p[-1, 0]:
        p = p[::-1]; m = m[::-1]
    return p, m


def bar_px(i, n=96):
    u = np.linspace(0, 1, n)
    return np.stack([CHART_X0 + u * LINKS[i]["n"] * CHART_PX, np.full(n, row_y(i))], 1)


def fold_px(i, f, src):
    """Link i at frame f of the fold, in two separate beats.
    Lift: the line leaves the map, straightens and travels to its row. Its length stays the length it had on
    the map (measured along the line) and its width stays the width that stood for its count.
    Measure: with the axis in place, the length changes to count x scale while the width changes to the bar's.
    Returns the points, the stroke width, and how far through the whole move the line is. Named curves only."""
    t0 = T.fold_start(i); t1 = t0 + T.FOLD_TRAVEL
    w0 = link_width(i)
    if f <= t0:
        return src, w0, 0.0
    A = src[0]; d = src[-1] - src[0]
    ln = float(np.hypot(*d)); th = float(np.arctan2(d[1], d[0]))
    ux = np.array([np.cos(th), np.sin(th)]); uy = np.array([-np.sin(th), np.cos(th)])
    rel = src - A
    a = rel @ ux / max(ln, 1e-9); b = rel @ uy / max(ln, 1e-9)
    sl = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(src, axis=0).T))])
    arc_len = float(sl[-1]); u = sl / max(arc_len, 1e-9)           # position along the line, by length
    k_shape = seg(f, t0, t0 + 0.60 * T.FOLD_TRAVEL, "glide")
    k_move = seg(f, t0 + 0.04 * T.FOLD_TRAVEL, t1, "carry")
    k_meas = seg(f, T.MEASURE[0] + i, T.MEASURE[0] + i + 56, "drift")
    length = arc_len + (LINKS[i]["n"] * CHART_PX - arc_len) * k_meas
    A1 = np.array([CHART_X0, row_y(i)]); B1 = A1 + np.array([length, 0.0])
    A2 = A + (A1 - A) * k_move; B2 = src[-1] + (B1 - src[-1]) * k_move      # each end travels straight to its place
    d2 = B2 - A2; n2 = np.array([-d2[1], d2[0]]) / max(float(np.hypot(*d2)), 1e-9)
    a2 = a + (u - a) * k_shape; b2 = b * ln * (1 - k_shape)                  # the bend across the chord flattens
    return A2 + a2[:, None] * d2 + b2[:, None] * n2, w0 + (BAR_W - w0) * k_meas, 0.5 * seg(f, t0, t1, "even") + 0.5 * k_meas


def link_width(i):
    return LINE_W * LINKS[i]["n"] / LINKS[0]["n"]


# ---------------------------------------------------------------- label placement (computed for a view at rest)
def place(items, taken, size, style):
    """Greedy placement: items in order of importance, eight candidate positions each; an item that
    cannot be placed clear of everything already placed is left out, never overlapped."""
    out = []
    for it in items:
        rs = [L.run(style, t, size) for t in it["text"].split("\n")]
        extra = (len(rs) - 1) * size * 1.12
        w, asc, desc = max(r.width for r in rs), -rs[0].top, rs[0].bottom + extra
        g = it.get("gap", 6.0)
        if it["text"] in STAND_OFF:                         # a crowded place: the name stands off on the side it lies, with a leader
            ox, oy, al = STAND_OFF[it["text"]]
            x, y = it["x"] + ox, it["y"] + oy
            x0 = x - (w if al == "right" else w / 2 if al == "centre" else 0)
            box = (x0 - 5, y - asc - 4, x0 + w + 5, y + desc + 4)
            if all(box[2] < t[0] or box[0] > t[2] or box[3] < t[1] or box[1] > t[3] for t in taken):
                taken.append(box); out.append(dict(it, lx=x, ly=y, align=al, box=box, leader=True)); continue
        for mult in (1, 2, 3, 5, 8, 12):
          for dx, dy, al in ((1, 0.35, "left"), (-1, 0.35, "right"), (1, -0.9, "left"), (-1, -0.9, "right"), (0, -1.5, "centre"), (1, 1.5, "left"), (-1, 1.5, "right"), (0, 2.3, "centre")):
            x = it["x"] + dx * (g * mult + 2); y = it["y"] + dy * asc * (1 if mult == 1 else 0.6 * mult) + (0 if dx else np.sign(dy) * g) - (extra if dy < 0 else extra / 2 if dy < 1 else 0)
            x0 = x - (w if al == "right" else w / 2 if al == "centre" else 0)
            box = (x0 - 5, y - asc - 4, x0 + w + 5, y + desc + 4)
            if box[0] < 548 or box[2] > W - 30 or box[1] < 30 or box[3] > H - 60:
                continue
            # a name never goes below its place when another place lies just to the south: it would read as that one
            if dy > 1 and any(o is not it and 0 < o["y"] - it["y"] < 70 and abs(o["x"] - it["x"]) < 90 for o in items):
                continue
            if all(box[2] < t[0] or box[0] > t[2] or box[3] < t[1] or box[1] > t[3] for t in taken):
                taken.append(box); out.append(dict(it, lx=x, ly=y, align=al, box=box, leader=mult > 1)); break
          else:
            continue
          break
    return out


STAND_OFF = {"Beirut": (-30.0, -62.0, "right")}
LABEL_NEAR = 46.0        # a country's name lies on the country, or no farther than this from it (px)
LABEL_FAR = 110.0        # failing that, it stands off with a leader, still nearer to its own country than to any other named


def country_shape(code, view):
    """A country's mainland as a pixel path in this view, and its pixel outline points."""
    r = geo.country_ring(code)
    if r is None:
        return None, None
    ls = [l for l in view.lines(r[:, 0], r[:, 1]) if len(l) > 2]
    if not ls:
        return None, None
    return path_of(ls, True), np.concatenate(ls)


def place_on_countries(items, taken, view):
    """A country's name is set on the country: centred where it lies inside its own outline, clear of every
    line and every other name, as near as it can be to the middle of the outline. A country too small or too
    crowded for that has its name beside it, no farther than LABEL_NEAR from its outline and nearer to it than
    to any other named country. A name that cannot meet this stops the build."""
    shapes = dict((it["id"], country_shape(it["id"].split(":")[1], view)) for it in items)
    out = []
    for it in sorted(items, key=lambda q: -len(shapes[q["id"]][1]) if shapes[q["id"]][1] is not None else 0):
        path, pts = shapes[it["id"]]
        if path is None:
            raise SystemExit("no outline for %s" % it["id"])
        lines_ = it["text"].split("\n")
        rs = [L.run("caps", t, 24) for t in lines_]
        extra = (len(rs) - 1) * 24 * 1.12
        w, asc, desc = max(r.width for r in rs), -rs[0].top, rs[0].bottom + extra
        b = path.getBounds(); mid = np.array([pts[:, 0].mean(), pts[:, 1].mean()])
        best = None
        for near in (LABEL_NEAR, LABEL_FAR):
            if best is not None:
                break
            pad = near + w / 2
            for cy in np.arange(b.top() - pad, b.bottom() + pad, 6.0):
                for cx in np.arange(b.left() - pad, b.right() + pad, 6.0):
                    box = (cx - w / 2 - 5, cy - asc - 4, cx + w / 2 + 5, cy + desc + 4)
                    if box[0] < 548 or box[2] > W - 30 or box[1] < 30 or box[3] > H - 60:
                        continue
                    mx, my = cx, cy + (desc - asc) / 2
                    inside = sum(path.contains(float(px), float(py)) for px, py in ((mx, my), (box[0] + 5, my), (box[2] - 5, my), (mx, box[1] + 4), (mx, box[3] - 4)))
                    d_own = float(np.hypot(pts[:, 0] - mx, pts[:, 1] - my).min()) if not path.contains(float(mx), float(my)) else 0.0
                    if d_own > near:
                        continue
                    d_other = min([float(np.hypot(o[1][:, 0] - mx, o[1][:, 1] - my).min()) for k_, o in shapes.items() if k_ != it["id"] and o[1] is not None] or [1e9])
                    if d_own > 0 and d_other <= d_own:
                        continue
                    if not all(box[2] < t[0] or box[0] > t[2] or box[3] < t[1] or box[1] > t[3] for t in taken):
                        continue
                    foreign = 0.0
                    if inside < 5:      # a name that leaves its own country should lie on water, never on another country's land
                        qx = np.array([mx, box[0] + 8, box[2] - 8, (mx + box[0]) / 2, (mx + box[2]) / 2]); qy = np.full(5, my)
                        lam, phi, ok = proj.inverse((qx - view.cx) / view.R, -(qy - view.cy) / view.R, view.s, view.kappa)
                        lo, la = proj.unrotate(lam, phi, view.lon0, view.lat0)
                        on_land = (geo.sample(geo.textures()[0], lo, la) > 0.5) & ok
                        foreign = float(sum(bool(v_) and not path.contains(float(a_), float(my)) for v_, a_ in zip(on_land, qx)))
                    cost = -400.0 * inside + 300.0 * foreign + 6.0 * d_own + float(np.hypot(mx - mid[0], my - mid[1]))
                    if best is None or cost < best[0]:
                        best = (cost, cx, cy, box, d_own, inside)
        if best is None:
            raise SystemExit("could not set %s on or beside its own country" % it["id"])
        _, cx, cy, box, d_own, inside = best
        taken.append(box)
        out.append(dict(it, lx=cx, ly=cy, align="centre", box=box, leader=d_own > LABEL_NEAR, off_px=round(d_own, 1), inside=inside))
    return out


def circle_r(n, view):
    return CIRCLE_K * np.sqrt(n) * view.R / GLOBE_R


_place_cache = {}


def placed_labels(kind, view):
    k = (kind, view.key())
    if k in _place_cache:
        return _place_cache[k]
    taken = [(INSET["x"] - 8, INSET["y"] - 30, INSET["x"] + INSET["w"] + 8, INSET["y"] + INSET["h"] + 8)] if kind != "places" else []
    items = []
    if kind == "places":
        for p in FX["places"]:
            # the source codes some cities under two names (Delhi, New Delhi): one label, the busier name
            if any(q["n"] > p["n"] and abs(q["lat"] - p["lat"]) < 0.25 and abs(q["lon"] - p["lon"]) < 0.25 for q in FX["places"]):
                continue
            x, y, m = view.pt(np.array([p["lon"]]), np.array([p["lat"]]))
            if m[0] > 0.12:
                items.append(dict(id="place:" + p["name"], text=p["name"], n=p["n"], x=x[0], y=y[0], gap=circle_r(p["n"], view) * 0.72 + 5))
        res = place(items, taken, 25, "text")
    else:
        codes = []
        for i, l in enumerate(LINKS):
            if not IN_INSET[i]:
                codes += [c for c in (l["a"], l["b"]) if c not in codes]
        for cd in codes:
            if in_inset(C[cd]["lon"], C[cd]["lat"]) and not any(cd in (l["a"], l["b"]) and not IN_INSET[i] for i, l in enumerate(LINKS)):
                continue                                       # named inside the enlarged inset only: no line on this map ends there
            x, y, m = view.pt(np.array([C[cd]["lon"]]), np.array([C[cd]["lat"]]))
            if m[0] > 0.05:
                items.append(dict(id="country:" + cd, text=C[cd]["name"].replace(" ", "\n", 1) if len(C[cd]["name"]) > 11 else C[cd]["name"], x=x[0], y=y[0], gap=9.0))
        for i in range(len(LINKS)):
            if not IN_INSET[i]:
                pts, _ = link_px(i, view)
                taken += line_boxes(pts, link_width(i) / 2 + 3, 4.0)
        res = place_on_countries(items, taken, view)
    _place_cache[k] = res
    return res


WATER = [("Atlantic Ocean", 14.0, -52.0, -24.0)]      # on the globe at rest
WATER_MAP = [("Atlantic Ocean", -22.0, -34.0, -2.0), ("Indian Ocean", -32.0, 58.0, 100.0), ("Pacific Ocean", -30.0, -150.0, -100.0), ("Pacific Ocean", 14.0, 138.0, 178.0)]


def country_states(f):
    """Country names on the main map: (alpha, the frame whose view they were placed for), on the globe at rest
    until the push in, and on the flat map until the fold."""
    return ((fade(f, T.LINK0 - 4, T.OPEN[0] - 6, 14, 12), T.LINK0), (fade(f, T.UNROLL[1] + 4, T.FOLD[0] - 4, 14, 10), T.UNROLL[1]))


def line_boxes(pts, hw, step=5.0):
    """Small boxes all along a line (only where it is on the frame), for keeping lettering off it."""
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        if max(a[0], b[0]) < 0 or min(a[0], b[0]) > W or max(a[1], b[1]) < 0 or min(a[1], b[1]) > H:
            continue
        n = max(1, int(np.ceil(np.hypot(*(b - a)) / step)))
        for t in np.arange(n + 1) / n:
            q = a + (b - a) * t
            if -20 < q[0] < W + 20 and -20 < q[1] < H + 20:
                out.append((q[0] - hw, q[1] - hw, q[0] + hw, q[1] + hw))
    return out


# water named in the close view, each along the trend of its basin: (name, from lon, lat, to lon, lat)
NEAR_WATER = [("Mediterranean Sea", 31.5, 33.75, 34.3, 31.7), ("Caspian Sea", 49.75, 38.35, 52.3, 38.35), ("Persian Gulf", 48.85, 29.55, 50.6, 28.05)]


def water_path(w):
    name, lo0, la0, lo1, la1 = w
    x, y, _ = NEARV.pt(np.linspace(lo0, lo1, 60), np.linspace(la0, la1, 60))
    return np.stack([x, y], 1)
NEAR_KM = 250.0
_near = {}


def near_furniture():
    """Boxes of the close view's scale bar and projection note: (bar x, bar y, bar width, note x, note y)."""
    bw = NEAR_KM / (proj.EARTH_KM / NEARV.R)
    return WIN["x"] + WIN["w"] - bw - 26, WIN["y"] + WIN["h"] - 24, bw, WIN["x"] + 18, WIN["y"] + WIN["h"] - 46


def near_labels():
    """Lettering of the close view at rest. The four countries whose lines end here are named with the place
    each line ends at; a name that cannot be placed clear of every line is a build failure. Neighbours are
    named quietly at Natural Earth's own label points where there is room, and left out where there is not."""
    if "l" not in _near:
        taken = []
        for i in range(len(LINKS)):
            pts, _ = link_px(i, NEARV)
            taken += line_boxes(pts, link_width(i) / 2 + 5)
        bx, by, bw, nx, ny = near_furniture()
        taken.append((bx - 14, by - 36, bx + bw + 14, by + 12))
        taken.append((nx - 8, ny - 26, nx + 880, ny + 36))
        for w_ in NEAR_WATER:
            taken += line_boxes(water_path(w_), 16.0)
        story, codes = [], []
        for i in T.REGIONAL:
            codes += [cd for cd in (LINKS[i]["a"], LINKS[i]["b"]) if cd not in codes]
        for cd in codes:
            x, y, _ = NEARV.pt(np.array([C[cd]["lon"]]), np.array([C[cd]["lat"]]))
            story.append(dict(id="near:" + cd, code=cd, text=C[cd]["name"] + "\n" + C[cd]["place"], x=x[0], y=y[0], gap=10.0))
        res = place(story, taken, 24, "caps")
        if len(res) != len(story):
            raise SystemExit("close view: could not place %s clear of the lines" % sorted(set(c_["code"] for c_ in story) - set(r["code"] for r in res)))
        quiet = []
        names = set(C[cd]["name"] for cd in codes)
        for name, lon, lat in geo.country_labels():
            if name in names:
                continue
            x, y, _ = NEARV.pt(np.array([lon]), np.array([lat]))
            w = L.run("caps", name, 19).width
            box = (x[0] - w / 2 - 6, y[0] - 22, x[0] + w / 2 + 6, y[0] + 10)
            if box[0] < WIN["x"] + 16 or box[2] > WIN["x"] + WIN["w"] - 16 or box[1] < WIN["y"] + 16 or box[3] > WIN["y"] + WIN["h"] - 16:
                continue
            if all(box[2] < t[0] or box[0] > t[2] or box[3] < t[1] or box[1] > t[3] for t in taken):
                taken.append(box); quiet.append(dict(id="near:q:" + name, text=name, x=float(x[0]), y=float(y[0])))
        _near["l"] = (res, quiet)
    return _near["l"]


def leader_end(it):
    return min(max(it["x"], it["box"][0] + 5), it["box"][2] - 5), min(max(it["y"], it["box"][1] + 4), it["box"][3] - 4)


def share_words():
    r = META["top_links_events"] / META["cross_border"]
    return ", about a quarter" if 0.225 <= r <= 0.275 else ", about a third" if 0.31 <= r <= 0.36 else ", about half" if 0.47 <= r <= 0.53 else ""


WORDS = ["none", "one", "two", "three", "four", "five", "six", "seven", "eight"]


def finding():
    """The end card's sentence, worked out from the fixture: the three countries that appear in most of the
    busiest pairs, and how many of the pairs include at least one of them."""
    import collections
    cnt = collections.Counter(cd for l in LINKS for cd in (l["a"], l["b"]))
    top = [cd for cd, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], min(i for i, l in enumerate(LINKS) if kv[0] in (l["a"], l["b"]))))[:3]]
    k = sum(1 for l in LINKS if l["a"] in top or l["b"] in top)
    nm = [("the " if C[cd]["name"].startswith("United") else "") + C[cd]["name"] for cd in top]
    return ("%s of the %s busiest pairs include" % (WORDS[k].capitalize(), WORDS[len(LINKS)]), "%s, %s or %s." % tuple(nm))


# ---------------------------------------------------------------- one frame
_fan(); _fan_world()
ON_PLATE = set(i for i in range(len(LINKS)) if IN_INSET[i] or any(
    WIN["x"] < q[0] < WIN["x"] + WIN["w"] and WIN["y"] < q[1] < WIN["y"] + WIN["h"] for q in np.stack(NEARV.pt(*ARCS[i][:2])[:2], 1)))
WORDS_TO_TEN = WORDS + ["nine", "ten"]
TIMES = int(round((proj.EARTH_KM / GLOBE_R) / (proj.EARTH_KM / NEARV.R)))       # how many times larger the close view is
CAPTIONS = [
    # (first frame shown, last frame shown, line 1, line 2)
    (0, T.S["day"][0] - 14, "News Atlas explains the news", "with maps. Here is one day"),
    (T.S["day"][0] - 6, T.S["places"][0] - 10, "Each circle counts one area. It grows", "as events are reported there"),
    (T.S["places"][0] - 2, T.LINK0 - 34, "The busiest places", "of the day"),
    (T.LINK0 - 26, T.CTX0 + 12, "Each line joins two countries:", "the events between them"),
    (T.CTX0 + 20, T.OPEN[1] - 4, "Three more busy pairs share", "one small corner of this globe"),
    (T.OPEN[1] + 4, T.PULL[1] - 30, "About %s times larger," % WORDS_TO_TEN[TIMES], "each close pair is a clear line"),
    (T.PULL[1] - 22, T.S["map"][0] - 8, "The globe opens flat,", "so nothing is hidden"),
    (T.S["map"][0], T.FOLD[0] - 36, "One day of news", "on one equal-area map"),
    (T.FOLD[0] - 28, T.MEASURE[0] - 34, "Each line is lifted off the map", "and laid beside its own name"),
    (T.MEASURE[0] - 26, T.S["chart"][0] - 2, "Now the width becomes the length:", "each bar is as long as its count"),
]
PANEL = (CHART_X0, AXIS_Y + 8.0, CHART_X0 + TICKS[-1] * CHART_PX + 70.0, ROW_Y0 + (len(LINKS) - 1) * ROW_DY + 30.0)    # the chart's ground


def draw_frame(f, scale=1.0):
    view = main_view(f)
    win = window_at(f)
    img = base_layer(view, scale, f)
    s, c = surface(scale)
    log, tracks = [], []
    fa, fb = T.FOLD
    ch = T.S["chart"][0]
    in_fold = f >= fa
    sh = seg(f, T.SHRINK[0], T.SHRINK[1], "carry")
    step = T.step_at(f)
    # cumulative counts eased across the frames of each quarter-hour, exact on its last frame
    sub = min(1.0, max(0.0, (f - T.DAY0 - step * T.STEP + 1) / float(T.STEP))) if T.DAY0 <= f < T.DAY0 + 96 * T.STEP else 0.0
    cum = CELL_CUM[:, step] + (CELL_CUM[:, min(96, step + 1)] - CELL_CUM[:, step]) * sub
    outline = path_of([view.outline()], True)
    ins_a = (1.0 - seg(f, INSET_OUT[0], INSET_OUT[1], "drift")) if win else 0.0
    settled = seg(f, T.PULL[1], T.PULL[1] + 12, "drift")           # the inset's own lettering waits until it is at rest
    na = fade(f, T.OPEN[1] + 2, T.PULL[0] - 2, 12, 10)             # the enlarged plate's lettering
    # the enlarged map that a close pair's line is measured on: the plate while it is large or shrinking, the inset after
    iv_src = None if f < T.OPEN[0] else (win[1] if (win and f < T.PULL[1]) else IV)

    def map_clip():
        """The main map's marks are never drawn inside the enlarged map's frame, which lies over the main map."""
        c.save()
        if win:
            c.clipRect(skia.Rect.MakeLTRB(*ltrb(win[0])), skia.ClipOp.kDifference, True)

    # ---- context lines (grey): the next busiest links
    link_on = [seg(f, T.link_start(i), T.link_start(i) + T.LINK_DRAW, "glide") for i in range(len(LINKS))]
    ctx_a = seg(f, T.CTX0 - 4, T.CTX0 + 24, "drift") * (1 - sh)        # the parked locator carries the eight traces only
    if ctx_a > 0:
        map_clip(); c.clipPath(outline, doAntiAlias=True)
        p = skia.Path()
        for lon, lat, km, n in CTX:
            for l in view.lines(lon, lat):
                poly(p, l)
        c.drawPath(p, paint(INK["grey"], 0.8 * ctx_a, 1.2))
        c.restore()

    # ---- circles: events placed at a city or landmark, area in proportion
    circ_a = 1.0 - seg(f, T.LINK0 - 30, T.LINK0 - 10, "drift")
    if circ_a > 0.003 and cum.sum() > 0:
        x, y, m = view.pt(CELLS[:, 0], CELLS[:, 1])
        r = circle_r(cum, view)
        edge = np.clip(m / 0.10, 0, 1)
        fill = paint(INK["mark"], 1.0); ring = paint(INK["halo"], 1.0, 1.0)
        for j in np.argsort(-cum):
            if cum[j] <= 0 or m[j] <= 0:
                continue
            a = circ_a * edge[j] * min(1.0, float(cum[j]) / 1.5)      # a new place arrives over a few frames, never in one
            rr = float(r[j])
            # one continuous mark: a dot that grows into a disc; its ring of the ground's colour comes in as it grows
            fill.setAlphaf(float(a * (0.84 - 0.10 * min(1.0, max(0.0, (rr - 8.0) / 4.0)))))
            c.drawCircle(float(x[j]), float(y[j]), max(rr, 0.9), fill)
            ka = min(1.0, max(0.0, (rr - 1.6) / 2.0))
            if ka > 0:
                ring.setAlphaf(float(a * 0.95 * ka)); ring.setStrokeWidth(1.0 + 0.4 * min(1.0, max(0.0, (rr - 8.0) / 4.0)))
                c.drawCircle(float(x[j]), float(y[j]), rr, ring)

    # ---- where the enlarged map lies on the main map: marked before the plate opens, and kept to the end
    bx_a = seg(f, T.BOX[0], T.BOX[1], "glide")
    if bx_a > 0:
        edge_, lo, la = region_edge()
        map_clip(); c.clipPath(outline, doAntiAlias=True)
        pb = paint(INK["brass"], 0.95, 1.6)
        bl = view.lines(lo, la)
        if bx_a < 1 and len(bl) == 1:          # drawn on, once round
            per = float(np.hypot(*np.diff(bl[0], axis=0).T).sum())
            pb.setPathEffect(skia.DashPathEffect.Make([per * bx_a, per], 0.0))
        c.drawPath(path_of(bl), pb)
        c.restore()
        if win and settled > 0:        # leaders from the marked area to the enlarged map, as on a printed plate
            ex, ey, em = view.pt(lo, la)
            for j in (0, 72):
                if em[j] > 0.02:
                    c.drawLine(float(ex[j]), float(ey[j]), float(edge_[j, 0]), float(edge_[j, 1]), paint(INK["brass"], 0.55 * ins_a * settled * (1 - sh), 1.0))

    # ---- the enlarged map as its own frame: coast, boundaries, and the lines that pass through it
    if win:
        rect, iv, mag = win
        R_ = skia.Rect.MakeLTRB(*ltrb(rect))
        c.saveLayerAlpha(None, int(round(255 * ins_a)))
        draw_map_lines(c, iv, 1.0, True, 1.0, ltrb(rect), edge=False)
        c.save(); c.clipRect(R_, doAntiAlias=True)
        p = skia.Path()
        for lon, lat, km, n in CTX:
            for l in iv.lines(lon, lat):
                poly(p, l)
        c.drawPath(p, paint(INK["grey"], 0.8 * (1 - fine_weight(iv)) * ctx_a, 1.2))        # none on the large plate: its fine lines are borders
        for i in sorted(T.WORLD, key=lambda q: -ARCS[q][2]):
            pts, _ = link_px(i, iv)
            col = LINK_COL[LINKS[i]["id"]]
            if in_fold and f > T.fold_start(i):      # lifted: its trace stays, thinner
                thin = seg(f, T.fold_start(i), T.fold_start(i) + 40, "glide")
                c.drawPath(path_of([pts]), paint(col, 1 - 0.35 * thin, max(1.5, link_width(i) * (1 - 0.45 * thin)), skia.Paint.kButt_Cap))
            else:
                c.drawPath(path_of([pts]), paint(INK["halo"], 0.85, link_width(i) + 3, skia.Paint.kButt_Cap))
                c.drawPath(path_of([pts]), paint(col, 1.0, link_width(i), skia.Paint.kButt_Cap))
        c.restore()
        # the frame's rule is quiet while it travels and firm at rest: a bright hairline crossing the picture
        # at speed reads as a flash, not as an edge
        ko = seg(f, T.OPEN[0], T.OPEN[1], "carry"); kp = seg(f, T.PULL[0], T.PULL[1], "carry")
        c.drawRect(R_, paint(INK["bone"], 0.8 - 0.6 * max(4 * ko * (1 - ko), 4 * kp * (1 - kp)), 1.4))
        c.restore()
        ta_ = ins_a * settled
        if ta_ > 0:
            for q_, t_ in enumerate(("Enlarged:",
                                     "Lambert azimuthal equal-area.", "Each line ends at the place named.")):
                L.draw(c, log, "inset:title%d" % q_, "italic", t_, 20, INSET["x"] - 16, INSET["y"] + INSET["h"] - 52 + q_ * 24, INK["sepia_hi"], ta_, align="right")
            bw = 500.0 / (INSET["km"] / INSET["w"])          # scale bar: 500 km at the centre of the inset
            bx, by = INSET["x"] + INSET["w"] - bw - 14, INSET["y"] + INSET["h"] - 14
            c.drawRect(skia.Rect.MakeLTRB(bx - 10, by - 30, bx + bw + 10, by + 8), paint(INK["halo"], 0.92 * ta_))
            c.drawLine(bx, by, bx + bw, by, paint(INK["bone"], 0.9 * ta_, 1.4, skia.Paint.kButt_Cap))
            for xx in (bx, bx + bw):
                c.drawLine(xx, by - 5, xx, by, paint(INK["bone"], 0.9 * ta_, 1.4, skia.Paint.kButt_Cap))
            L.draw(c, log, "inset:scale", "small", "500 km", 20, bx + bw / 2, by - 9, INK["bone"], 0.9 * ta_, align="centre")

    # ---- the chart's ground, axis and grid lie under the bars, so a bar is never broken by a rule
    if in_fold:
        ax = seg(f, T.MEASURE[0] - 30, T.MEASURE[0] - 2, "glide")
        if ax > 0:
            # the plate's own surface under the bars: the map's deep water, lighter along the axis as along a coast
            pr = skia.Rect.MakeLTRB(*PANEL)
            c.drawRect(pr, paint(INK["sea"], 0.92 * ax))
            gp = skia.Paint(AntiAlias=True)
            sc_ = INK["sea_shelf"]
            gp.setShader(skia.GradientShader.MakeLinear([skia.Point(PANEL[0], 0), skia.Point(PANEL[0] + 150.0, 0)],
                                                        [skia.Color4f(sc_[0], sc_[1], sc_[2], 0.55 * ax), skia.Color4f(sc_[0], sc_[1], sc_[2], 0.0)]))
            c.drawRect(pr, gp)
            for tv in range(0, TICKS[-1] + 1, 50):                    # a faint ruled ground: every 50 events
                if tv % 200:
                    x = CHART_X0 + tv * CHART_PX
                    c.drawLine(x, PANEL[1], x, PANEL[3], paint(INK["waterline"], 0.10 * ax, 0.8, skia.Paint.kButt_Cap))
            c.drawRect(pr, paint(INK["bone"], 0.6 * ax, 1.2))
        for tv in TICKS:
            x = CHART_X0 + tv * CHART_PX
            c.drawLine(x, AXIS_Y, x, AXIS_Y + (PANEL[3] - AXIS_Y) * ax, paint(INK["sepia_hi"] if tv == 0 else INK["waterline"], 0.9 if tv == 0 else 0.30, 1.2 if tv == 0 else 0.8, skia.Paint.kButt_Cap))

    # ---- leaders from country names to their points lie under the story lines, so no line is broken by one
    for a_, fv in country_states(f):
        if a_ > 0:
            for it in placed_labels("countries", main_view(fv)):
                if it["leader"]:
                    bx_, by_ = leader_end(it)
                    c.drawLine(float(it["x"]), float(it["y"]), float(bx_), float(by_), paint(INK["bone"], 0.95 * a_, 1.3))
    if na > 0:
        for it in near_labels()[0]:
            if it["leader"]:
                bx_, by_ = leader_end(it)
                c.drawLine(float(it["x"]), float(it["y"]), float(bx_), float(by_), paint(INK["bone"], 0.95 * na, 1.3))

    # ---- story lines
    for i in sorted(range(len(LINKS)), key=lambda q: -ARCS[q][2]):
        l = LINKS[i]
        if link_on[i] <= 0:
            continue
        col = LINK_COL[l["id"]]
        src, m = link_px(i, main_view(min(f, fa)), iv_src)
        if not IN_INSET[i] and (m < 0).any():
            raise SystemExit("link %s is cut by the edge of the map at frame %d" % (l["id"], f))
        st = np.hypot(*np.diff(src, axis=0).T)
        if st.max() > 12 * max(np.median(st), 0.05) + 2:
            raise SystemExit("link %s jumps across the cut of the map at frame %d" % (l["id"], f))
        lifted = in_fold and f > T.fold_start(i)
        pts, wd, k = fold_px(i, f, src) if in_fold else (src, link_width(i), 0.0)
        kg = seg(f, T.fold_start(i), T.fold_start(i) + 5, "even") if in_fold else 0.0
        if kg > 0 and (not IN_INSET[i] or ins_a > 0):
            # the line's ghost is on the map from the instant the line lifts, and stays as the key to where the bar came from
            gp, gm = link_px(i, view, iv_src)
            c.save()
            if not IN_INSET[i]:
                c.clipPath(outline, doAntiAlias=True)
            thin = seg(f, T.fold_start(i), T.fold_start(i) + 40, "glide")
            gw = link_width(i) * (1 if IN_INSET[i] else view.R / HAMMER_R)
            c.drawPath(path_of([gp]), paint(col, kg * (1 - 0.35 * thin) * (ins_a if IN_INSET[i] else 1.0), max(2.6, gw * (1 - 0.45 * thin)), skia.Paint.kButt_Cap))
            c.restore()
        n = len(pts)
        cut = max(2, int(round(link_on[i] * (n - 1))) + 1)
        seen = pts[:cut]
        on_map = not lifted and win is not None and not IN_INSET[i]
        if on_map:
            map_clip()
        # a casing of the ground's colour under every line keeps it clear of the map and of the lines it crosses
        c.drawPath(path_of([seen]), paint(INK["halo"], 0.85, wd + (5 if lifted else 3), skia.Paint.kButt_Cap))
        c.drawPath(path_of([seen]), paint(col, 1.0, wd, skia.Paint.kButt_Cap))
        if on_map:
            c.restore()
        idx = np.linspace(0, n - 1, 33).round().astype(int)
        tr = dict(id=l["id"], colour=PAL["links"][l["id"]], drawn=round(float(link_on[i]), 4), w=round(float(wd), 2),
                  pts=[[round(float(v), 2) for v in pts[j]] for j in idx])
        if on_map:        # which tracked points can be seen: those not under the enlarged map's frame
            wr = ltrb(win[0])
            tr["vis"] = [not (wr[0] <= pts[j][0] <= wr[2] and wr[1] <= pts[j][1] <= wr[3]) for j in idx]
            tr["hide"] = [round(float(v), 2) for v in wr]
        tracks.append(tr)

    # ---- lettering on the map
    pa = fade(f, T.S["places"][0] + 22, T.LINK0 - 18, 14, 12)
    if pa > 0:
        for it in placed_labels("places", main_view(T.S["places"][0] + 30)):
            if it["leader"]:
                bx_ = min(max(it["x"], it["box"][0]), it["box"][2]); by_ = min(max(it["y"], it["box"][1] + 4), it["box"][3] - 4)
                c.drawLine(float(it["x"]), float(it["y"]), float(bx_), float(by_), paint(INK["bone"], 0.8 * pa, 1.0))
            L.draw(c, log, it["id"], "text", it["text"], 25, it["lx"], it["ly"], INK["bone"], pa, align=it["align"], halo=INK["halo"])
    for a_, fv in country_states(f):
        if a_ > 0:
            for it in placed_labels("countries", main_view(fv)):
                c.drawCircle(float(it["x"]), float(it["y"]), 3.6, paint(INK["bone"], a_))
                for k_, t_ in enumerate(it["text"].split("\n")):
                    L.draw(c, log, it["id"] + (":%d" % k_ if k_ else ""), "caps", t_, 24, it["lx"], it["ly"] + k_ * 24 * 1.12, INK["bone"], a_, align=it["align"], halo=INK["halo"])
    if na > 0:        # the close view: a plate of its own, with its own names, scale and projection
        story, quiet = near_labels()
        for it in quiet:
            L.draw(c, log, it["id"], "caps", it["text"], 19, it["x"], it["y"], INK["sepia_hi"], 0.9 * na, align="centre", halo=INK["halo"])
        for w_ in NEAR_WATER:
            L.draw_on_arc(c, log, "near:water:" + w_[0], "water", w_[0], 24, water_path(w_), INK["water"], 0.85 * na)
        for it in story:
            c.drawCircle(float(it["x"]), float(it["y"]), 4.2, paint(INK["bone"], na))
            t1, t2 = it["text"].split("\n")
            L.draw(c, log, it["id"], "caps", t1, 24, it["lx"], it["ly"], INK["bone"], na, align=it["align"], halo=INK["halo"])
            L.draw(c, log, it["id"] + ":p", "italic", t2, 23, it["lx"], it["ly"] + 27, INK["sepia_hi"], na, align=it["align"], halo=INK["halo"])
        bx, by, bw, nx, ny = near_furniture()
        c.drawRect(skia.Rect.MakeLTRB(bx - 12, by - 32, bx + bw + 12, by + 10), paint(INK["halo"], 0.9 * na))
        c.drawLine(bx, by, bx + bw, by, paint(INK["bone"], 0.9 * na, 1.4, skia.Paint.kButt_Cap))
        for xx in (bx, bx + bw / 2, bx + bw):
            c.drawLine(xx, by - 6, xx, by, paint(INK["bone"], 0.9 * na, 1.4, skia.Paint.kButt_Cap))
        L.draw(c, log, "near:scale", "small", "%d km" % NEAR_KM, 20, bx + bw / 2, by - 11, INK["bone"], 0.9 * na, align="centre")
        n1 = "Lambert azimuthal equal-area projection, centred %d\u00b0E %d\u00b0N" % (round(NEARV.lon0), round(NEARV.lat0))
        n2 = "Dashed boundaries are disputed or undefined. Lines that leave one place together are set side by side"
        wn = max(L.run("italic", n1, 20).width, L.run("italic", n2, 20).width)
        c.drawRect(skia.Rect.MakeLTRB(nx - 8, ny - 22, nx + wn + 10, ny + 34), paint(INK["halo"], 0.9 * na))
        L.draw(c, log, "near:projection", "italic", n1, 20, nx, ny, INK["sepia_hi"], na)
        L.draw(c, log, "near:bounds", "italic", n2, 20, nx, ny + 24, INK["sepia_hi"], na)
    if win and ins_a * settled > 0:
        ia = ins_a * settled
        done = set()
        for i, l in enumerate(LINKS):
            for cd in (l["a"], l["b"]):
                if cd in done or not in_inset(C[cd]["lon"], C[cd]["lat"]):
                    continue
                done.add(cd)
                x, y, _ = IV.pt(np.array([C[cd]["lon"]]), np.array([C[cd]["lat"]]))
                c.drawCircle(float(x[0]), float(y[0]), 3.4, paint(INK["bone"], ia))
                dx, dy, al = INSET_LABEL[cd]
                w1 = L.run("caps", C[cd]["name"], 20).width; w2 = L.run("italic", C[cd]["place"], 20).width
                if al == "stack":            # country over place, from the inset's left edge
                    L.draw(c, log, "inset:" + cd, "caps", C[cd]["name"], 20, INSET["x"] + 10, y[0] + dy, INK["bone"], ia, halo=INK["halo"])
                    L.draw(c, log, "inset:p:" + cd, "italic", C[cd]["place"], 20, INSET["x"] + 10, y[0] + dy + 23, INK["sepia_hi"], ia, halo=INK["halo"])
                else:
                    x0 = x[0] + dx - (w1 + 9 + w2 if al == "right" else (w1 + 9 + w2) / 2 if al == "centre" else 0)
                    L.draw(c, log, "inset:" + cd, "caps", C[cd]["name"], 20, x0, y[0] + dy, INK["bone"], ia, halo=INK["halo"])
                    L.draw(c, log, "inset:p:" + cd, "italic", C[cd]["place"], 20, x0 + w1 + 9, y[0] + dy, INK["sepia_hi"], ia, halo=INK["halo"])
    wa = max(fade(f, 36, T.OPEN[0] - 8, 24, 14), fade(f, T.UNROLL[1] + 6, fa - 2, 16, 10))
    if wa > 0:
        for name, lat, lo0, lo1 in (WATER if view.s == 1 else WATER_MAP):
            lo = np.linspace(lo0, lo1, 60)
            ls = view.lines(lo, np.full_like(lo, lat))
            if len(ls) == 1 and len(ls[0]) >= 58:
                pts = ls[0] if ls[0][0, 0] < ls[0][-1, 0] else ls[0][::-1]
                L.draw_on_arc(c, log, "water:%s:%d" % (name, lo0), "water", name, 24 * (view.R / GLOBE_R) ** 0.35, pts, INK["water"], 0.8 * wa)
    pn = view.name()
    if pn and not in_fold:
        a = fade(f, 36, T.OPEN[0] - 4, 20, 10) if view.s == 1 else fade(f, T.UNROLL[1] + 2, fa - 2, 12, 10)
        txt = pn + ", centred %d\u00b0E %d\u00b0N" % (round(view.lon0), round(view.lat0))
        if abs(view.lon0 - REST["lon0"]) < 1e-9 or view.s != 1:
            L.draw(c, log, "projection", "italic", txt, 20, W - 72, 86, INK["sepia_hi"], a, align="right")

    # ---- the plate's neatline: a fine rule inside a firmer one
    nl = seg(f, -40, 0, "glide")
    if nl > 0:
        for inset_, wd, al in ((26.0, 2.2, 0.55), (34.0, 0.8, 0.5)):
            r_ = skia.Path(); r_.addRect(skia.Rect.MakeLTRB(inset_, inset_, W - inset_, H - inset_))
            pm = paint(INK["brass"], al, wd, skia.Paint.kButt_Cap)
            per = 2 * (W + H - 4 * inset_)
            pm.setPathEffect(skia.DashPathEffect.Make([per * nl, per], 0.0))
            c.drawPath(r_, pm)

    # ---- left column: cartouche, caption, legend. On the end card the cartouche gives way to the finding.
    top = 1.0 - seg(f, ch + 4, ch + 18, "drift")
    if top > 0:
        L.draw(c, log, "brand", "brand", "News Atlas", 20, COL_X, 86, INK["brass"], seg(f, -20, 0, "drift") * top)
        c.drawLine(COL_X, 100, COL_X + 396 * seg(f, -40, 0, "glide"), 100, paint(INK["sepia"], 0.7 * top, 1.2, skia.Paint.kButt_Cap))
        L.draw(c, log, "title1", "title", "One day of", 50, COL_X, 152, INK["bone"], top, reveal=seg(f, -30, 0, "even"))
        L.draw(c, log, "title2", "title", "world news", 50, COL_X, 204, INK["bone"], top, reveal=seg(f, -30, 0, "even"))
        L.draw(c, log, "date", "text", META["day_long"] + ", UTC", 23, COL_X, 240, INK["sepia_hi"], seg(f, -20, 0, "drift") * top)
    for a0, b0, l1, l2 in CAPTIONS:
        a = fade(f, a0, b0, 8, 6)
        if a > 0:
            L.draw(c, log, "caption1:%d" % a0, "strong", l1, 26, COL_X, 284, INK["bone"], a)
            L.draw(c, log, "caption2:%d" % a0, "strong", l2, 26, COL_X, 316, INK["bone"], a)

    # the day's clock and count
    da = fade(f, T.DAY0 - 8, T.LINK0 - 24, 8, 10)
    if da > 0:
        hh, mm = divmod(step * 15, 60)
        L.draw(c, log, "clock", "figures", "%02d:%02d" % (hh, mm), 44, COL_X, 420, INK["bone"], da)
        L.draw(c, log, "unit:utc", "small", "UTC", 20, COL_X + 124, 420, INK["sepia_hi"], da)
        L.draw(c, log, "count", "figures", fmt(LOCATED_CUM[step]), 44, COL_X, 486, INK["bone"], da)
        L.draw(c, log, "sub:count1", "text", "events placed at a city or landmark", 20, COL_X, 516, INK["sepia_hi"], da)
        L.draw(c, log, "sub:count2", "text", "of %s coded %s" % (fmt(EVENTS_CUM[step]), "so far" if step < 96 else "in the day"), 20, COL_X, 542, INK["sepia_hi"], da)
        # the day as 96 quarter-hour ticks, each as tall as its count
        mx = max(FX["steps"])
        for q in range(96):
            hgt = 3 + 40 * FX["steps"][q] / mx if q < step else 3
            c.drawLine(COL_X + 2 + q * 4.1, 620, COL_X + 2 + q * 4.1, 620 - hgt, paint(INK["bone"] if q < step else INK["sepia"], da * (0.9 if q < step else 0.5), 2.0, skia.Paint.kButt_Cap))
        for hmark in (0, 6, 12, 18, 24):
            L.draw(c, log, "tick:%d" % hmark, "small", "%02d" % hmark, 20, COL_X + 2 + hmark * 16.4, 646, INK["sepia_hi"], da, align="centre")
        L.draw(c, log, "ticks:l", "small", "events coded each quarter-hour", 20, COL_X, 674, INK["sepia_hi"], da)

    # circle legend
    cl = fade(f, T.DAY0 - 8, T.LINK0 - 14, 10, 12)
    if cl > 0:
        lx, ly = COL_X, 950.0
        for n in (3000, 1000, 100):
            rr = float(circle_r(n, view))
            c.drawCircle(lx + 30, ly - rr, rr, paint(INK["mark"], 0.74 * cl)); c.drawCircle(lx + 30, ly - rr, rr, paint(INK["halo"], 0.95 * cl, 1.2))
            yy = ly - {3000: 56, 1000: 30, 100: 4}[n]
            c.drawLine(lx + 30, ly - 2 * rr, lx + 78, yy - 6, paint(INK["sepia"], 0.7 * cl, 0.8))
            L.draw(c, log, "cleg:%d" % n, "small", fmt(n), 20, lx + 84, yy, INK["sepia_hi"], cl)
        L.draw(c, log, "cleg:t", "small", "events in one square degree", 20, lx + 150, ly - 44, INK["sepia_hi"], cl)
        L.draw(c, log, "cleg:t2", "small", "(circle area), named for its busiest place", 20, lx + 150, ly - 20, INK["sepia_hi"], cl)

    # link legend: one row per story line; the rows are where the bars will land
    for i, l in enumerate(LINKS):
        a = seg(f, T.link_start(i) - 8, T.link_start(i) + 4, "drift")
        if a <= 0:
            continue
        y = row_y(i)
        if i not in ON_PLATE:        # while the enlarged plate fills the frame, only the lines on it are listed in full
            a *= 1.0 - 0.8 * fade(f, T.OPEN[0] + 8, T.PULL[0] + 30, 16, 24)
        c.drawLine(COL_X, y, COL_X + 40, y, paint(LINK_COL[l["id"]], a, max(3.0, link_width(i)), skia.Paint.kButt_Cap))
        L.draw(c, log, "legend:" + l["id"], "text", NAMES[l["id"]], 24, COL_X + 54, y + 8, INK["bone"], a)
        L.draw(c, log, "legend:n:" + l["id"], "figures", fmt(l["n"]), 24, CHART_X0 - 12, y + 8, INK["bone"],
               a * (1 - seg(f, T.MEASURE[0] + i + 42, T.MEASURE[0] + i + 54, "drift")), align="right")
    oa = seg(f, T.CTX0 - 4, T.CTX0 + 24, "drift") * (1 - seg(f, fa, fa + 24, "drift"))   # arrives with the grey lines
    oa *= 1.0 - 0.8 * fade(f, T.OPEN[0] + 8, T.PULL[0] + 30, 16, 24)       # no grey lines on the enlarged plate
    if oa > 0:
        y = row_y(len(LINKS)) + 4
        c.drawLine(COL_X, y, COL_X + 40, y, paint(INK["grey"], 0.8 * oa, 1.2, skia.Paint.kButt_Cap))
        L.draw(c, log, "key:other", "text", "Grey lines: the next %d pairs," % len(FX["context_links"]), 20, COL_X + 54, y + 7, INK["sepia_hi"], oa)
        L.draw(c, log, "key:other2", "text", "of %s others" % fmt(META["other_links_pairs"]), 20, COL_X + 54, y + 33, INK["sepia_hi"], oa)
    lw = fade(f, T.LINK0 + 2, T.MEASURE[0] - 8, 12, 16)
    if lw > 0:
        kx = COL_X
        L.draw(c, log, "key:w", "small", "Line width", 20, kx, 872, INK["sepia_hi"], lw)
        for q, n in enumerate((800, 400, 200)):
            yy = 898.0 + q * 25
            c.drawLine(kx, yy, kx + 40, yy, paint(INK["bone"], 0.85 * lw, LINE_W * n / LINKS[0]["n"], skia.Paint.kButt_Cap))
            L.draw(c, log, "key:w:%d" % n, "small", "%d events" % n if q == 0 else "%d" % n, 20, kx + 54, yy + 7, INK["sepia_hi"], lw)

    # ---- chart furniture: axis and values arrive with the bars; then the end card, read from the top down
    if in_fold:
        axa = seg(f, T.MEASURE[0] + 40, T.MEASURE[0] + 58, "drift")      # the scale is named only once the bars are true to it
        for tv in TICKS:
            x = CHART_X0 + tv * CHART_PX
            L.draw(c, log, "axis:%d" % tv, "figures", fmt(tv), 20, x, AXIS_Y - 10, INK["sepia_hi"], axa, align="centre")
        L.draw(c, log, "axis:t", "small", "events", 20, CHART_X0 + TICKS[-1] * CHART_PX + 30, AXIS_Y - 10, INK["sepia_hi"], axa)
        for i, l in enumerate(LINKS):
            va = seg(f, T.MEASURE[0] + i + 50, T.MEASURE[0] + i + 62, "drift")
            L.draw(c, log, "value:" + l["id"], "figures", fmt(l["n"]), 24, CHART_X0 + l["n"] * CHART_PX + 12, row_y(i) + 8, INK["bone"], va)
        # 1 the finding, at title size
        f1, f2 = finding()
        L.draw(c, log, "tag1", "title", f1, 50, COL_X, 122, INK["bone"], 1.0, reveal=seg(f, ch + 20, ch + 46, "even"))
        L.draw(c, log, "tag2", "title", f2, 50, COL_X, 176, INK["bone"], 1.0, reveal=seg(f, ch + 30, ch + 54, "even"))
        # 2 what the chart shows: the film's title, now a line under the finding
        na_ = seg(f, ch + 8, ch + 26, "drift")
        L.draw(c, log, "kicker", "text", "One day of world news, %s, UTC. Events coded between two countries." % META["day_long"],
               23, COL_X, 218, INK["sepia_hi"], seg(f, ch + 40, ch + 56, "drift"))
        # 3 under the chart: how much of the day these pairs are, and where each bar lay
        L.draw(c, log, "note1", "small", "The %s busiest of %s pairs of countries:" % (WORDS[len(LINKS)], fmt(META["cross_border_pairs"])), 20, COL_X, 746, INK["sepia_hi"], na_)
        L.draw(c, log, "note2", "small", "%s of the day\u2019s %s events" % (fmt(META["top_links_events"]), fmt(META["cross_border"])), 20, COL_X, 772, INK["sepia_hi"], na_)
        L.draw(c, log, "note3", "small", "between two countries" + share_words() + ".", 20, COL_X, 798, INK["sepia_hi"], na_)
        lx_ = LOC_C[0] - 2 * np.sqrt(2) * LOC_R - 22
        L.draw(c, log, "loc:t", "italic", "Where each bar lay on the map", 22, lx_, LOC_C[1] - 6, INK["sepia_hi"], na_, align="right")
        L.draw(c, log, "loc:t2", "italic", "(oblique Hammer equal-area projection).", 22, lx_, LOC_C[1] + 22, INK["sepia_hi"], na_, align="right")
        # 4 the foot: the mark and what it is for
        so = seg(f, ch + 44, ch + 60, "drift")
        L.draw(c, log, "sign:brand", "brand", "News Atlas", 20, COL_X, 934, INK["brass"], so)
        L.draw(c, log, "sign:line", "italic", "A daily map of where the news happened and which countries it joined.", 24, COL_X + L.run("brand", "News Atlas", 20).width + 22, 934, INK["sepia_hi"], so)

    # ---- credit: one line on screen from the first second; the whole of it on the end card
    fo = seg(f, -30, 0, "drift")
    full = seg(f, ch + 8, ch + 26, "drift")
    L.draw(c, log, "credit0", "small", "Data: The GDELT Project. Events read by machine from news reports: coverage, not verified fact.", 20, COL_X, 1032, INK["sepia_hi"], fo * (1 - seg(f, ch - 4, ch + 8, "drift")))
    L.draw(c, log, "credit1", "small", "Data: The GDELT Project, gdeltproject.org. Events are read by machine from news reports: a measure", 20, COL_X, 1006, INK["sepia_hi"], full)
    L.draw(c, log, "credit2", "small", "of coverage, not verified; one event can be counted twice. Map data: Natural Earth. A line is a count, not a route.", 20, COL_X, 1032, INK["sepia_hi"], full)

    base = img
    if win and ins_a > 0:      # the enlarged map's own ground goes under its lines
        col, a, (x0, y0) = window_ground(win, scale)
        base = img.copy(); h, w = a.shape
        sub = base[y0:y0 + h, x0:x0 + w]; sub += (col - sub) * (a * ins_a)[..., None]
    out = over(base, grab(s))
    return np.clip(out, 0, 1), log, tracks


INSET_LABEL = {"ISR": (0, -50, "stack"), "PSE": (0, 30, "stack"), "IRQ": (10, 30, "centre"), "IRN": (8, -16, "right")}


def window_ground(win, scale):
    """Sea and land of the enlarged map for its current frame. Kept while the map inside does not change (the
    plate at full size, where only the frame grows, and the inset at rest); painted afresh while it shrinks.
    It shows no edge of the world, so its ground is whole."""
    rect, iv, mag = win
    if mag not in (1.0, NEAR_MAG):
        return map_ground(iv, scale, ltrb(rect))
    k = ("win", scale, mag)
    if k not in _static:
        _static[k] = map_ground(iv, scale, ltrb(WIN if mag == NEAR_MAG else INSET))
    col, a, (x0, y0) = _static[k]
    l, t, r, b = [int(round(v * scale)) for v in ltrb(rect)]
    l, t = max(l, x0), max(t, y0); r, b = min(r, x0 + a.shape[1]), min(b, y0 + a.shape[0])
    return col[t - y0:b - y0, l - x0:r - x0], a[t - y0:b - y0, l - x0:r - x0], (l, t)


def write_png16(path, img):
    a = (np.clip(img, 0, 1) * 65535.0 + 0.5).astype(">u2")
    h, w, _ = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), np.ascontiguousarray(a).view(np.uint8).reshape(h, w * 6)], axis=1).tobytes()

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path + ".part", "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 3)) + chunk(b"IEND", b""))
    os.replace(path + ".part", path)


def main():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="preview"); ap.add_argument("--frames", default="")
    ap.add_argument("--scale", type=int, default=100); ap.add_argument("--out", required=True)
    ap.add_argument("--part", default="0/1")
    a = ap.parse_args(argv)
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    k, n = [int(v) for v in a.part.split("/")]
    os.makedirs(a.out, exist_ok=True)
    hold = dict(T.HOLDS)
    logs = open(os.path.join(a.out, "labels.%d.jsonl" % k), "a"); trk = open(os.path.join(a.out, "tracks.%d.jsonl" % k), "a")
    allf = list(range(first, last + 1))
    todo = allf[k * len(allf) // n:(k + 1) * len(allf) // n]
    for f in todo:
        if os.path.exists(os.path.join(a.out, "f%04d.png" % f)) and os.environ.get("ATLAS_RESUME"):
            continue
        img, log, tracks = draw_frame(hold.get(f, f), a.scale / 100.0)
        write_png16(os.path.join(a.out, "f%04d.png" % f), img)
        logs.write(json.dumps(dict(frame=f, labels=log)) + "\n"); trk.write(json.dumps(dict(frame=f, tracks=tracks)) + "\n")
    logs.close(); trk.close()


if __name__ == "__main__":
    main()
