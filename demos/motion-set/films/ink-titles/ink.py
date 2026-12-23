"""Ink engine: a pen, a flat brush and a camera.

Everything is vector. Geometry is projected with our own camera, hidden surfaces are removed by
back-face culling and a far-to-near paint order, and every line is a filled ribbon with a hand in
it: a fixed wobble that sticks to the object, a small boil that is re-seeded every two frames, a
width that breathes, and ends that lift. Skia rasterises the ribbons analytically at twice the
delivery size and the result is box-filtered down, so there is no stair-stepping.

Units are delivery pixels (1920x1080) on screen and metres in the world. The frame number is the
only clock; every random choice is an integer hash of a stroke key, so renders are reproducible."""
import math
import numpy as np
import skia

W, H = 1920, 1080
MIN_W = 1.5                      # floor: no line thinner than this at 1080p
STATS = dict(min_w=9.0, strokes=0, culled_small=0)


# ---------------------------------------------------------------- deterministic noise
def _hash(i, seed):
    i = (np.asarray(i, np.int64) & 0xFFFFFFFF).astype(np.uint32)
    with np.errstate(over="ignore"):
        x = i * np.uint32(0x9E3779B1) + np.uint32((int(seed) * 0x85EBCA6B + 0x1B873593) & 0xFFFFFFFF)
        x ^= x >> np.uint32(15); x *= np.uint32(0x2C1B3C6D)
        x ^= x >> np.uint32(12); x *= np.uint32(0x297A2D39)
        x ^= x >> np.uint32(15)
    return x.astype(np.float64) / 4294967295.0


def rnd(key, k=0):
    """One uniform number in 0..1 from an integer key (pure integer hash, fast)."""
    x = (int(k) * 0x9E3779B1 + int(key) * 0x85EBCA6B + 0x1B873593) & 0xFFFFFFFF
    x ^= x >> 15; x = (x * 0x2C1B3C6D) & 0xFFFFFFFF
    x ^= x >> 12; x = (x * 0x297A2D39) & 0xFFFFFFFF
    x ^= x >> 15
    return x / 4294967295.0


def vnoise(x, seed):
    """Smooth value noise in -1..1 along x."""
    x = np.asarray(x, np.float64)
    i = np.floor(x); f = x - i
    a = _hash(i, seed); b = _hash(i + 1, seed)
    s = f * f * (3 - 2 * f)
    return (a + (b - a) * s) * 2 - 1


def key(*parts):
    """Stable integer key from names and numbers."""
    h = 2166136261
    for p in parts:
        for ch in str(p).encode():
            h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
        h = ((h ^ 0x2F) * 16777619) & 0xFFFFFFFF
    return h


# ---------------------------------------------------------------- colour
def rgb(hexs):
    hexs = hexs.lstrip("#")
    return np.array([int(hexs[i:i + 2], 16) for i in (0, 2, 4)], np.float64) / 255.0


def mix(a, b, t):
    return a + (b - a) * t


def sk(c, a=1.0):
    c = np.clip(c, 0, 1)
    return skia.Color4f(float(c[0]), float(c[1]), float(c[2]), float(a))


# ---------------------------------------------------------------- camera
class Cam:
    def __init__(self, pos, target, fov=40.0, roll=0.0, shift=(0.0, 0.0), near=0.5):
        self.pos = np.asarray(pos, np.float64)
        f = np.asarray(target, np.float64) - self.pos
        f /= np.linalg.norm(f)
        up = np.array([0.0, 1.0, 0.0])
        r = np.cross(f, up); r /= np.linalg.norm(r)
        u = np.cross(r, f)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            r, u = c * r + s * u, -s * r + c * u
        self.R = np.stack([r, u, f])                      # world -> camera rows
        self.focal = (H / 2) / math.tan(math.radians(fov) / 2)
        self.shift = shift
        self.near = near

    def to_cam(self, P):
        return (np.asarray(P, np.float64) - self.pos) @ self.R.T

    def proj(self, Pc):
        z = np.maximum(Pc[..., 2], 1e-6)
        x = W / 2 + self.shift[0] + self.focal * Pc[..., 0] / z
        y = H / 2 + self.shift[1] - self.focal * Pc[..., 1] / z
        return np.stack([x, y], -1)

    def px_per_m(self, z):
        return self.focal / max(z, 1e-6)


def clip_poly_near(Pc, near):
    """Sutherland-Hodgman against z = near, in camera space."""
    out = []
    n = len(Pc)
    for i in range(n):
        a, b = Pc[i], Pc[(i + 1) % n]
        ia, ib = a[2] >= near, b[2] >= near
        if ia:
            out.append(a)
        if ia != ib:
            t = (near - a[2]) / (b[2] - a[2])
            out.append(a + t * (b - a))
    return np.array(out) if len(out) >= 3 else None


def clip_seg_near(a, b, near):
    """Returns (a, b, t0, t1) with the part in front of the near plane, or None."""
    ia, ib = a[2] >= near, b[2] >= near
    if ia and ib:
        return a, b, 0.0, 1.0
    if not ia and not ib:
        return None
    t = (near - a[2]) / (b[2] - a[2])
    p = a + t * (b - a)
    return (a, p, 0.0, t) if ia else (p, b, t, 1.0)


# ---------------------------------------------------------------- canvas
class Page:
    """A Skia surface at SS times delivery size; drawing calls use delivery pixels."""

    def __init__(self, ss=2, w=W, h=H):
        self.ss = ss; self.w = w; self.h = h
        self.surface = skia.Surface(w * ss, h * ss)
        self.c = self.surface.getCanvas()
        self.c.scale(ss, ss)
        self.c.clear(skia.ColorTRANSPARENT)
        self.boil = 0

    def clear(self, col=None):
        self.c.clear(skia.ColorTRANSPARENT if col is None else sk(col).toColor())

    def array(self):
        """Premultiplied RGBA float image at delivery size."""
        a = self.surface.toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.float32) / 255.0
        a[..., :3] *= a[..., 3:4]                # the read-back is straight alpha; without this every soft edge over the
                                                 # sky was added on top of it and came out brighter than both its colours
        s = self.ss
        if s > 1:
            a = a.reshape(self.h, s, self.w, s, 4).mean(axis=(1, 3))
        return a

    # -- flat brush
    def fill(self, pts, col, alpha=1.0, seal=0.6, holes=()):
        p = skia.Path()
        p.addPoly([skia.Point(float(x), float(y)) for x, y in pts], True)
        for h in holes:
            p.addPoly([skia.Point(float(x), float(y)) for x, y in h], True)
        if holes:
            p.setFillType(skia.PathFillType.kEvenOdd)
        paint = skia.Paint(AntiAlias=True, Color4f=sk(col, alpha))
        self.c.drawPath(p, paint)
        if seal and alpha >= 1.0:
            paint.setStyle(skia.Paint.kStroke_Style); paint.setStrokeWidth(seal)
            paint.setStrokeJoin(skia.Paint.kRound_Join)
            self.c.drawPath(p, paint)

    def disc(self, x, y, r, col, alpha=1.0):
        self.c.drawCircle(float(x), float(y), float(r), skia.Paint(AntiAlias=True, Color4f=sk(col, alpha)))

    # -- pen
    def line(self, pts, w, col, k, u=None, cyc=None, wob=1.0, taper=(0.72, 0.58), over=(0.0, 0.0), boil=None,
             alpha=1.0, closed=False, lift=0.0, press=0.14):
        """Ink one stroke through pts (N,2). lift: share of the stroke where the pen leaves the paper
        (anchored to the object, so the gaps travel with it); press: how much the pressure varies.
        u: object parameter per point (0..1 along the whole edge) so wobble sticks to the object when
        the edge is clipped or the camera moves; cyc: wobble cycles along the whole edge."""
        pts = np.asarray(pts, np.float64)
        if len(pts) < 2:
            return
        seg = np.diff(pts, axis=0)
        sl = np.hypot(seg[:, 0], seg[:, 1])
        L = float(sl.sum())
        if L < 0.75:
            STATS["culled_small"] += 1
            return
        s = np.concatenate([[0.0], np.cumsum(sl)])
        if u is None:
            u = s / L
        u = np.asarray(u, np.float64)
        Lfull = L / max(abs(u[-1] - u[0]), 1e-6)
        if cyc is None:
            cyc = max(1.0, Lfull / 85.0)
        # resample evenly along the stroke
        n = int(max(2, min(400, L / 5.0 + 2)))
        ss_ = np.linspace(0, L, n)
        x = np.interp(ss_, s, pts[:, 0]); y = np.interp(ss_, s, pts[:, 1]); uu = np.interp(ss_, s, u)
        # overshoot: the pen does not stop exactly on the corner
        tx = np.gradient(x, ss_); ty = np.gradient(y, ss_)
        nrm = np.hypot(tx, ty) + 1e-9; tx /= nrm; ty /= nrm
        if not closed and (over[0] or over[1]):
            o0 = over[0] * (0.3 + rnd(k, 5)) * (u[0] <= 1e-6); o1 = over[1] * (0.3 + rnd(k, 6)) * (u[-1] >= 1 - 1e-6)
            x[0] -= tx[0] * o0; y[0] -= ty[0] * o0; x[-1] += tx[-1] * o1; y[-1] += ty[-1] * o1
        # the hand: a fixed wobble plus a small boil, both along the object parameter
        wl = Lfull / cyc                                   # wobble wavelength in pixels
        amp = min(1.0, 0.016 * wl) * wob
        b = self.boil if boil is None else boil
        d = amp * (0.75 * vnoise(uu * cyc + 3.1, k) + 0.35 * vnoise(uu * cyc * 2.7 + 9.2, k + 17))
        d += min(0.30, 0.006 * wl) * wob * vnoise(uu * cyc * 1.9 + 1.7, k * 7 + 131 * b + 5)
        if not closed:                                     # keep the ends where they belong
            e = np.clip(np.minimum(uu, 1 - uu) * cyc * 2.0, 0, 1)
            d *= 0.35 + 0.65 * e
        x = x - ty * d; y = y + tx * d
        # width: breathes along the line and lifts at the true ends of the edge
        ww = w * (1.0 - press / 2 + press * vnoise(uu * cyc * 0.8 + 4.4, k + 29) + 0.03 * vnoise(uu * 3.0, k * 3 + b))
        if not closed:
            tl = np.clip(8.0 / max(Lfull, 1e-6), 0.02, 0.5)   # taper length as a fraction of the edge
            a0 = np.clip(uu / tl, 0, 1); a1 = np.clip((1 - uu) / tl, 0, 1)
            ww = ww * (taper[0] + (1 - taper[0]) * a0 ** 0.7) * (taper[1] + (1 - taper[1]) * a1 ** 0.7)
        runs = [(0, n)]
        if lift > 0 and not closed and n >= 8:
            up = vnoise(uu * cyc * 0.55 + 7.7, k + 53) > 1.0 - 1.15 * lift       # where the pen is off the paper
            up[:2] = False; up[-2:] = False                                       # corners stay joined
            runs = []; i0 = None
            for i in range(n):
                if not up[i] and i0 is None:
                    i0 = i
                if (up[i] or i == n - 1) and i0 is not None:
                    i1 = i if up[i] else n
                    if i1 - i0 >= 3:
                        runs.append((i0, i1))
                    i0 = None
        paint = skia.Paint(AntiAlias=True, Color4f=sk(col, alpha))
        for i0, i1 in runs:
            wr = ww[i0:i1].copy()
            if (i0, i1) != (0, n):                              # the pen lands and leaves lightly
                m = len(wr); ramp = np.minimum(np.arange(m), np.arange(m)[::-1]) / 2.0
                wr *= np.clip(0.55 + 0.45 * ramp, 0, 1)
            wr = np.maximum(wr, MIN_W)
            STATS["min_w"] = min(STATS["min_w"], float(wr.min())); STATS["strokes"] += 1
            xr, yr = x[i0:i1], y[i0:i1]
            hx = -ty[i0:i1] * wr / 2; hy = tx[i0:i1] * wr / 2
            left = np.stack([xr + hx, yr + hy], 1); right = np.stack([xr - hx, yr - hy], 1)
            poly = np.concatenate([left, right[::-1]])
            p = skia.Path()
            p.addPoly([skia.Point(float(a), float(c)) for a, c in poly], True)
            p.setFillType(skia.PathFillType.kWinding)
            if not closed:
                p.addCircle(float(xr[0]), float(yr[0]), float(wr[0] / 2))
                p.addCircle(float(xr[-1]), float(yr[-1]), float(wr[-1] / 2))
            self.c.drawPath(p, paint)

    def dot(self, x, y, r, col, k=0):
        """A stipple dot: never smaller than the minimum line weight."""
        r = max(r, MIN_W / 2)
        self.c.drawCircle(float(x), float(y), float(r), skia.Paint(AntiAlias=True, Color4f=sk(col)))


# ---------------------------------------------------------------- solids
class Solid:
    """A closed or open polyhedral object. faces: lists of vertex indices, counter-clockwise seen
    from outside. tone/mat per face are resolved by the scene's shading function."""

    def __init__(self, name, verts, faces, mat="stone", smooth=(), order=0.0, decals=None, tags=None):
        self.name = name
        self.v = np.asarray(verts, np.float64)
        self.faces = [list(f) for f in faces]
        self.mat = mat
        self.order = order
        self.smooth = set(tuple(sorted(e)) for e in smooth)
        self.decals = decals or []                # (face index, kind, data)
        self.tags = tags or {}
        self.n = np.array([self._normal(f) for f in self.faces])
        self.cen = np.array([self.v[f].mean(axis=0) for f in self.faces])
        self.edges = {}
        for fi, f in enumerate(self.faces):
            for a, b in zip(f, f[1:] + f[:1]):
                self.edges.setdefault(tuple(sorted((a, b))), []).append(fi)
        self.centroid = self.v.mean(axis=0)

    def _normal(self, f):
        p = self.v[f]
        n = np.zeros(3)
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            n += np.cross(a, b)
        l = np.linalg.norm(n)
        return n / l if l else n


def box(name, lo, hi, **kw):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)]
    return Solid(name, v, f, **kw)


def prism(name, outline, z0, z1, axis="z", smooth_runs=(), **kw):
    """Extrude a 2D outline (counter-clockwise, list of (a, b)) along an axis between z0 and z1.
    axis 'z': (a,b)->(x,y); axis 'x': (a,b)->(z,y); axis 'y': (a,b)->(x,z)."""
    n = len(outline)

    def P(a, b, c):
        return {"z": (a, b, c), "x": (c, b, a), "y": (a, c, b)}[axis]
    v = [P(a, b, z1) for a, b in outline] + [P(a, b, z0) for a, b in outline]
    front = list(range(n)); back = list(range(2 * n - 1, n - 1, -1))
    sides = [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    faces = [front, back] + sides
    if axis in ("x", "y"):                       # mirrored mapping flips the winding
        faces = [list(reversed(f)) for f in faces]
    smooth = []
    for a, b in smooth_runs:                     # outline vertex index runs whose side faces blend
        i = a
        while i != b:
            i = (i + 1) % n
            if i != b:
                smooth.append((i, i + n))
    s = Solid(name, v, faces, smooth=smooth, **kw)
    s.tags.setdefault("n_outline", n)
    return s


# ---------------------------------------------------------------- style and drawing of solids
class Style:
    """Palette and pen rules for one panel. mats: name -> [lit, half, shade] colours.
    Depth is shown by hue and value shift towards `haze`, never by blur."""

    def __init__(self, mats, ink, haze, light, fog_d=900.0, fog_max=0.85, w_sil=4.1, w_form=2.1, w_det=1.5,
                 ref_z=120.0, line_fog=0.8):
        self.mats = {k: [rgb(c) if isinstance(c, str) else c for c in v] for k, v in mats.items()}
        self.ink = rgb(ink); self.haze = rgb(haze)
        self.light = np.asarray(light, np.float64) / np.linalg.norm(light)
        self.fog_d = fog_d; self.fog_max = fog_max
        self.w = dict(sil=w_sil, form=w_form, det=w_det)
        self.ref_z = ref_z; self.line_fog = line_fog
        self.wscale = 1.0

    def fog(self, z):
        return self.fog_max * (1 - math.exp(-max(z, 0) / self.fog_d))

    def tone(self, n):
        d = float(n @ self.light)
        return 0 if d > 0.55 else (1 if d > 0.15 else 2)

    def fill(self, mat, n, z, tone=None):
        t = self.tone(n) if tone is None else tone
        return mix(self.mats[mat][t], self.haze, self.fog(z))

    def pen(self, cls, z, fillcol=None):
        """Width and colour of a line of class cls at depth z. Near lines are heavier; far lines
        thin towards the floor weight and are held in colour so they sit back."""
        k = min(1.75, max(0.0, (self.ref_z / max(z, 1e-3)) ** 0.5))        # heavy near, hairline far
        w = max(MIN_W, self.w[cls] * k * self.wscale)
        f = self.fog(z) * self.line_fog
        return w, mix(self.ink, self.haze * 0.55, f)


def _run_groups(idx):
    """Split a sorted list of integers into runs of consecutive values."""
    runs, cur = [], []
    for i in idx:
        if cur and i != cur[-1] + 1:
            runs.append(cur); cur = []
        cur.append(i)
    if cur:
        runs.append(cur)
    return runs


def draw_solid(page, cam, s, st, lines=True, fills=True):
    Vc = cam.to_cam(s.v)
    Nc = s.n @ cam.R.T
    Cc = cam.to_cam(s.cen)
    two_sided = s.tags.get("two_sided", False)
    vis = np.array([(Nc[i] @ Cc[i]) < 0 or two_sided for i in range(len(s.faces))])
    if not vis.any():
        return
    order = sorted([i for i in range(len(s.faces)) if vis[i]], key=lambda i: -np.linalg.norm(Cc[i]))
    chains = s.tags.get("chains", [])
    chain_of = s.tags.get("_chain_of")
    if chain_of is None:
        chain_of = {}
        for ci, ch in enumerate(chains):
            for j in range(len(ch) - 1):
                chain_of[tuple(sorted((ch[j], ch[j + 1])))] = (ci, j)
        s.tags["_chain_of"] = chain_of
    held = s.tags.get("tone_k")
    alpha = s.tags.get("alpha", 1.0)
    if alpha < 0.01:
        return
    nomat = s.tags.get("face_mat", {})
    tones = s.tags.get("face_tone", {})
    noline = s.tags.get("no_line_faces", ())
    for fi in order:
        f = s.faces[fi]
        pc = clip_poly_near(Vc[f], cam.near)
        if pc is None:
            continue
        zc = float(Cc[fi][2])
        fillcol = st.fill(nomat.get(fi, s.mat), s.n[fi], max(zc, cam.near), tones.get(fi))
        if held is not None:                        # a repeat the eye cannot follow is held as one tone (see scene.held_k)
            fillcol = mix(s.tags["tone_to"], fillcol, held)
        if fills:
            P2 = cam.proj(pc)
            page.fill(P2, fillcol, alpha=alpha)
            mine = [d for d in s.decals if d[0] == fi]
            if mine:                                # what is drawn on a face stays on that face
                clip = skia.Path(); clip.addPoly([skia.Point(float(x), float(y)) for x, y in P2], True)
                page.c.save(); page.c.clipPath(clip, skia.ClipOp.kIntersect, True)
                for d in mine:
                    draw_decal(page, cam, s, st, d, fillcol, fi)
                page.c.restore()
        if not lines or fi in noline:
            continue
        touched = {}
        for a, b in zip(f, f[1:] + f[:1]):
            e = tuple(sorted((a, b)))
            adj = s.edges[e]
            nv = sum(1 for x in adj if vis[x])
            if len(adj) == 1 or nv == 1:
                cls = "sil"
            elif e in s.smooth:
                continue
            else:
                cls = "form"
            if s.tags.get("edge_cls", {}).get(e) == "none":
                continue
            if e in chain_of:
                ci, j = chain_of[e]
                touched.setdefault((ci, cls), []).append(j)
                continue
            r = clip_seg_near(Vc[e[0]], Vc[e[1]], cam.near)
            if r is None:
                continue
            a2, b2, t0, t1 = r
            z = 0.5 * (a2[2] + b2[2])
            w, col = st.pen(cls, z)
            wl = float(np.linalg.norm(s.v[e[0]] - s.v[e[1]]))
            p2 = cam.proj(np.array([a2, b2]))
            ln = float(np.hypot(*(p2[1] - p2[0])))
            if ln < 1.5:
                continue
            vk = min(1.0, max(0.0, (ln - 2.0) / 9.0))       # small edges sink into the flat: no clutter, no pops
            if s.tags.get("fine"):                          # fine repeated work (posts, beams) is a flat tone at distance,
                vk = min(1.0, max(0.0, (ln - 14.0) / 34.0)) # its lines held in colour until it is near enough to count
                if vk < 0.02:
                    continue
            elif cls == "sil":
                vk = max(vk, 0.5)
            vk *= s.tags.get("line_k", 1.0) * (1.0 if held is None else held)                 # crowded repeats far away are a held tone, not a thicket of lines
            if vk < 0.02:
                continue
            col = mix(fillcol, col, vk)
            lit = tones.get(fi, st.tone(s.n[fi])) == 0
            page.line(p2, w, col, key(s.name, e[0], e[1]), u=[t0, t1],
                      cyc=max(1.0, wl / s.tags.get("wob_unit", 9.0)), over=(1.6, 1.6),
                      lift=0.0 if cls == "sil" else (0.42 if lit else 0.14), press=0.14 if cls == "sil" else 0.34)
        for (ci, cls), js in touched.items():
            ch = chains[ci]
            P3 = s.v[ch]
            cl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P3, axis=0), axis=1))])
            for run in _run_groups(sorted(js)):
                idx = list(range(run[0], run[-1] + 2))
                pc2 = Vc[[ch[i] for i in idx]]
                if (pc2[:, 2] < cam.near).any():
                    keep = pc2[:, 2] >= cam.near
                    if keep.sum() < 2:
                        continue
                    pc2 = pc2[keep]; idx = [i for i, k_ in zip(idx, keep) if k_]
                w, col = st.pen(cls, float(pc2[:, 2].mean()))
                page.line(cam.proj(pc2), w, col, key(s.name, "chain", ci), u=cl[idx] / cl[-1],
                          cyc=max(1.0, cl[-1] / s.tags.get("wob_unit", 9.0)), over=(1.2, 1.2))


def draw_decal(page, cam, s, st, d, fillcol, fi):
    kind = d[1]
    if kind == "poly":                              # (fi, 'poly', pts3d, colour or (mat, tone), outline?)
        pc = clip_poly_near(cam.to_cam(d[2]), cam.near)
        if pc is None:
            return
        z = float(pc[:, 2].mean())
        c = d[3]
        col = mix(c, st.haze, st.fog(z)) if not isinstance(c, tuple) else st.fill(c[0], s.n[fi], z, c[1])
        page.fill(cam.proj(pc), col)
        if len(d) > 4 and d[4]:
            w, lc = st.pen(d[4], z)
            P = cam.proj(pc)
            page.line(np.vstack([P, P[:1]]), w, lc, key(s.name, "dp", d[5] if len(d) > 5 else 0), closed=False)
    elif kind == "lines":                           # (fi, 'lines', array (N,2,3), cls, id)
        segs = d[2]
        A = cam.to_cam(segs[:, 0]); B = cam.to_cam(segs[:, 1])
        ok = (A[:, 2] > cam.near) | (B[:, 2] > cam.near)
        if not ok.any():
            return
        A = A.copy(); B = B.copy()
        for i in np.where(ok & ((A[:, 2] <= cam.near) | (B[:, 2] <= cam.near)))[0]:      # clip at the near plane
            r = clip_seg_near(A[i], B[i], cam.near + 1e-3)
            if r is None:
                ok[i] = False
                continue
            A[i], B[i] = r[0], r[1]
        a2 = cam.proj(A); b2 = cam.proj(B)
        ln = np.hypot(*(a2 - b2).T)
        base = key(s.name, "dl", d[4])
        for i in np.where(ok)[0]:
            if ln[i] < 2.5:
                continue
            z = 0.5 * (A[i, 2] + B[i, 2])
            w, col = st.pen(d[3], z)
            vis_k = min(1.0, (ln[i] - 2.5) / 7.0)    # short marks sink into the flat instead of popping
            col = mix(fillcol, col, vis_k * (d[5] if len(d) > 5 else 1.0))
            page.line(np.array([a2[i], b2[i]]), w, col, base + i * 7919, cyc=max(1.0, ln[i] / 60.0), taper=(0.6, 0.45), press=0.36)
    elif kind == "dots":                            # (fi, 'dots', array (N,3), radius in metres, id)
        P = cam.to_cam(d[2])
        ok = P[:, 2] > cam.near
        p2 = cam.proj(P)
        for i in np.where(ok)[0]:
            r = d[3] * cam.focal / P[i, 2]
            if r < 0.45:
                continue
            w, col = st.pen("det", P[i, 2])
            col = mix(fillcol, col, min(1.0, (r - 0.45) / 0.5))
            page.dot(p2[i, 0], p2[i, 1], r, col)


def draw_scene(page, cam, solids, st):
    """Far to near by each solid's order key, then by distance."""
    def dist(s):
        return float(np.linalg.norm(cam.to_cam(s.centroid[None])[0]))
    for s in sorted(solids, key=lambda s: (s.order, -dist(s))):
        draw_solid(page, cam, s, st)


# ---------------------------------------------------------------- marks on faces (built once, in the world)
def hatch(p0, eu, ev, su, sv, spacing, length, k, angle=0.0, drop=0.25, jitter=0.35, inside=None, density=None):
    """Short parallel pen marks on a planar patch p0 + a*eu + b*ev, a in 0..su, b in 0..sv.
    Returns (N,2,3) segments in world space. inside(a,b)->bool masks the patch."""
    eu = np.asarray(eu, float); ev = np.asarray(ev, float); p0 = np.asarray(p0, float)
    ca, sa = math.cos(angle), math.sin(angle)
    segs = []
    diag = math.hypot(su, sv)
    nrow = int(2 * diag / spacing) + 1
    i = 0
    for r in range(nrow):
        off = -diag + r * spacing
        pos = -diag + rnd(k, r) * length
        while pos < diag:
            L = length * (0.55 + 0.9 * rnd(k, 1000 + i))
            gap = length * (0.25 + 0.8 * rnd(k, 5000 + i))
            j = (rnd(k, 9000 + i) - 0.5) * jitter * spacing
            i += 1
            a0 = (pos) * ca - (off + j) * sa + su / 2; b0 = (pos) * sa + (off + j) * ca + sv / 2
            a1 = (pos + L) * ca - (off + j) * sa + su / 2; b1 = (pos + L) * sa + (off + j) * ca + sv / 2
            pos += L + gap
            if rnd(k, 13000 + i) < drop:
                continue
            if not (0 <= a0 <= su and 0 <= a1 <= su and 0 <= b0 <= sv and 0 <= b1 <= sv):
                continue
            if inside is not None and not (inside(a0, b0) and inside(a1, b1)):
                continue
            A = p0 + a0 * eu + b0 * ev; B = p0 + a1 * eu + b1 * ev
            if density is not None and rnd(k, 17000 + i) > density(0.5 * (A + B)):   # tone: marks gather where it is dark
                continue
            segs.append((A, B))
    return np.array(segs) if segs else np.zeros((0, 2, 3))


def stipple(p0, eu, ev, su, sv, n, k, density=None):
    """Dots on a planar patch; density(a,b) in 0..1 thins them (rejection)."""
    pts = []
    i = 0
    while len(pts) < n and i < n * 20:
        a = rnd(k, 2 * i) * su; b = rnd(k, 2 * i + 1) * sv
        i += 1
        if density is not None and rnd(k, 70000 + i) > density(a, b):
            continue
        pts.append(np.asarray(p0, float) + a * np.asarray(eu, float) + b * np.asarray(ev, float))
    return np.array(pts) if pts else np.zeros((0, 3))


def face_frame(s, fi):
    """A drawing frame on a face: origin, horizontal and upward unit vectors in the plane, extents,
    and a point-in-face test in those coordinates."""
    n = s.n[fi]
    up = np.array([0.0, 1.0, 0.0])
    eu = np.cross(up, n)
    if np.linalg.norm(eu) < 1e-6:
        eu = np.array([1.0, 0.0, 0.0])
    eu /= np.linalg.norm(eu)
    ev = np.cross(n, eu)
    P = s.v[s.faces[fi]]
    a = P @ eu; b = P @ ev
    p0 = P[0] + (a.min() - a[0]) * eu + (b.min() - b[0]) * ev
    poly = np.stack([a - a.min(), b - b.min()], 1)

    def inside(x, y, poly=poly):
        c = False
        m = len(poly)
        for i in range(m):
            x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % m]
            if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-12) + x0:
                c = not c
        return c
    return p0 + n * 0.0, eu, ev, float(a.max() - a.min()), float(b.max() - b.min()), inside


def add_hatch(s, fi, spacing, length, k, angle=0.0, cls="det", strength=1.0, band=None, **kw):
    """Hatch a face. band=(b0,b1) limits it to a height range of the face frame."""
    p0, eu, ev, su, sv, inside = face_frame(s, fi)
    ins = inside if band is None else (lambda a, b: inside(a, b) and band[0] <= b <= band[1])
    segs = hatch(p0, eu, ev, su, sv, spacing, length, k, angle=angle, inside=ins, **kw)
    if len(segs):
        s.decals.append((fi, "lines", segs, cls, k, strength))


def add_poly(s, fi, pts_ab, col, outline=None, did=0):
    """A flat shape on a face, given in the face frame."""
    p0, eu, ev, su, sv, inside = face_frame(s, fi)
    P = np.array([p0 + a * eu + b * ev for a, b in pts_ab])
    s.decals.append((fi, "poly", P, col, outline, did))


def add_lines(s, fi, segs_ab, cls="det", did=0, strength=1.0):
    p0, eu, ev, su, sv, inside = face_frame(s, fi)
    S = np.array([[p0 + a0 * eu + b0 * ev, p0 + a1 * eu + b1 * ev] for (a0, b0), (a1, b1) in segs_ab])
    s.decals.append((fi, "lines", S, cls, key("al", did), strength))
