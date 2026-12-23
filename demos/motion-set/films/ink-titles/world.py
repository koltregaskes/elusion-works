"""The world of the film: one endless viaduct carrying a roofed corridor across a dusk sea.
Everything is built once, in metres, from the functions here. x runs along the viaduct, y is up,
z comes towards the camera side; the camera never crosses to the far side.

Paint order is by rank (what stands in front of what in section) and then far to near along x."""
import math
import numpy as np
import ink
from ink import Solid, box, prism, key, rnd

BAY = 120.0          # pier spacing
DECK = 300.0         # underside of the corridor floor
FLOOR = DECK + 6.0   # walking surface
GAL_H = 16.0         # clear height of the corridor
POST = 10.0          # spacing of the corridor posts
HALF = 24.0          # half width of the corridor
WALL_Z = 17.0        # the long wall is 34 m thick
LIGHT = np.array([-0.70, 0.45, 0.35]); LIGHT /= np.linalg.norm(LIGHT)
SPOT = ink.rgb("#0b0a1a")
LAMP = ink.rgb("#ffd66b")


def frustum(name, x, y0, y1, wb, wt, zb0, zb1, zt0, zt1, **kw):
    v = [(x - wb / 2, y0, zb0), (x + wb / 2, y0, zb0), (x + wt / 2, y1, zt0), (x - wt / 2, y1, zt0),
         (x - wb / 2, y0, zb1), (x + wb / 2, y0, zb1), (x + wt / 2, y1, zt1), (x - wt / 2, y1, zt1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)]
    return Solid(name, v, f, **kw)   # faces: 0 back, 1 front, 2 bottom, 3 top, 4 right(+x), 5 left(-x)


# buttress profile: half width and front z as functions of height
BUT_TOP = 286.0
def but_w(y): return 54.0 + (30.0 - 54.0) * (y + 6) / (BUT_TOP + 6)
def but_z(y): return 66.0 + (38.0 - 66.0) * (y + 6) / (BUT_TOP + 6)


def buttress(i):
    x = i * BAY
    out = []
    T = dict(wob_unit=14.0, bay=i)
    p = frustum("but%d" % i, x, -6.0, BUT_TOP, but_w(-6), but_w(BUT_TOP), WALL_Z, but_z(-6), WALL_Z, but_z(BUT_TOP), mat="stone", tags=dict(T, rank=2.0))
    k = key("but", i)
    # the right flank is in shade. Hatching builds the tone: packed at the corner where the light
    # stops, running down the plane, thinning towards the wall; a second, sparser family follows the courses.
    front = lambda P: but_z(min(P[1], BUT_TOP)) - P[2]
    ink.add_hatch(p, 4, 1.7, 15.0, k + 1, angle=math.radians(82), drop=0.1, density=lambda P: 0.95 * math.exp(-front(P) / 6.5) + 0.05)
    ink.add_hatch(p, 4, 7.0, 9.0, k + 2, angle=0.0, drop=0.3, strength=0.8, density=lambda P: 0.5 * math.exp(-front(P) / 14.0))
    # front, in the light: almost bare. A few course lines, and stipple gathering under each belt and at the foot.
    ink.add_hatch(p, 1, 26.0, 15.0, k + 3, angle=0.0, drop=0.7, strength=0.7)
    f0, eu, ev, su, sv, inside = ink.face_frame(p, 1)
    def grime(a, b):
        y = b - 6.0
        g = max(math.exp(-max(100.0 - y, 0) / 7.0) if y < 100 else 0.0, math.exp(-max(240.0 - y, 0) / 6.0) if y < 240 else 0.0, math.exp(-(y + 6) / 9.0))
        return g if inside(a, b) else 0.0
    dots = ink.stipple(f0, eu, ev, su, sv, 150, k + 4, density=grime)
    if len(dots):
        p.decals.append((1, "dots", dots, 0.26, k + 4))
    wm = but_w(-6) / 2
    ink.add_poly(p, 1, [(wm - 2.2, 112), (wm + 2.2, 112), (wm + 2.2, 226), (wm, 233), (wm - 2.2, 226)], SPOT, outline="det", did=1)
    wi = 0                                          # every pier has its own pattern of windows
    rows = 3 + int(rnd(k + 70, 1) * 5); cols = (-2, -1, 1, 2) if rnd(k + 70, 2) < 0.6 else ((-1, 1) if rnd(k + 70, 3) < 0.6 else (-2, -1, 0, 1, 2))
    plit = 0.08 + 0.32 * rnd(k + 70, 4)
    for row in range(rows):
        yy = 40.0 + 9.0 * row + (9.0 if rows < 5 else 0.0)
        for col in cols:
            wi += 1
            if rnd(k + 78, wi) < 0.12:
                continue
            lit = rnd(k + 77, wi) < plit
            a = wm + col * 5.2
            ink.add_poly(p, 1, [(a - 0.9, yy), (a + 0.9, yy), (a + 0.9, yy + 4.2), (a - 0.9, yy + 4.2)], LAMP if lit else SPOT, did=10 + wi)
    if rnd(k + 90, 1) < 0.13:                       # now and then a pier has been rebuilt in another stone
        p.mat = "stone2"
    out.append(p)
    # belts that give the eye something to count
    for j, (y, g) in enumerate([(100.0, 3.0), (240.0, 2.2)]):
        if j == 1 and rnd(k + 91, 1) < 0.14:        # a coping lost and never replaced
            continue
        w = but_w(y) + 2 * g
        b = box("belt%d_%d" % (i, j), (x - w / 2, y, WALL_Z), (x + w / 2, y + 4.0, but_z(y) + g), mat="stone", tags=dict(T, rank=2.2))
        out.append(b)
    # cap: a stepped block under the corridor floor
    out.append(frustum("cap%d" % i, x, BUT_TOP, DECK, but_w(BUT_TOP) + 5, but_w(BUT_TOP) + 12, WALL_Z, but_z(BUT_TOP) + 2.5, WALL_Z, HALF + 9.0,
                       mat="stone", tags=dict(T, rank=2.4)))
    return out


def shadow_on_wall(i, xa):
    """Shadow of buttress i on the wall to its right, as a polygon in the wall's face frame
    (origin at the wall's left end, sea level)."""
    lx, ly, lz = LIGHT
    pts_edge, pts_proj = [], []
    for y in np.linspace(-6, BUT_TOP + 14, 9):
        yy = min(y, BUT_TOP)
        xr = i * BAY + but_w(yy) / 2 + (6 if y > BUT_TOP else 0)
        dz = (but_z(yy) if y <= BUT_TOP else HALF + 9.0) - WALL_Z
        pts_edge.append((xr - xa, y))
        yp = y - ly / lz * dz
        cut = 1.0 if yp >= -6 else (y + 6) / max(y - yp, 1e-6)      # stop the shadow at the foot of the wall
        pts_proj.append((xr - xa - lx / lz * dz * cut, max(yp, -6.0)))
    return pts_edge + pts_proj[::-1]


def arch_wall(i):
    """The wall between buttress i and i+1: one great arch, a blind arcade above it, small windows."""
    xa = i * BAY; xb = xa + BAY
    xm = 0.5 * (xa + xb)
    ys = 150.0; R = 0.5 * BAY - 30.0
    n = 44
    rise = 1.25
    arc = [(xm - R * math.cos(math.pi * j / n), ys + rise * R * math.sin(math.pi * j / n)) for j in range(n + 1)]
    outline = [(xa, DECK), (xa, -6.0), (xm - R, -6.0)] + arc + [(xm + R, -6.0), (xb, -6.0), (xb, DECK)]
    s = prism("wall%d" % i, outline, -WALL_Z, WALL_Z, axis="z", smooth_runs=[(3, 3 + n)], mat="stone",
              tags=dict(wob_unit=14.0, bay=i + 0.5, rank=1.0))
    nn = len(outline)
    s.tags["chains"] = [list(range(3, 4 + n)), [nn + j for j in range(3, 4 + n)]]
    for e in list(s.edges):                         # the wall is continuous: no line where bays meet
        p, q = s.v[e[0]], s.v[e[1]]
        if abs(p[0] - q[0]) < 1e-6 and (abs(p[0] - xa) < 1e-6 or abs(p[0] - xb) < 1e-6):
            s.tags.setdefault("edge_cls", {})[e] = "none"
    k = key("wall", i)
    # cast shadows first, so the pen marks sit on top of them
    ink.add_poly(s, 0, shadow_on_wall(i, xa), ("stone", 2), did=1)
    dz = HALF + 5.0 - WALL_Z
    ink.add_poly(s, 0, [(0, DECK + 6), (BAY, DECK + 6), (BAY, DECK + 6 - LIGHT[1] / LIGHT[2] * dz), (0, DECK + 6 - LIGHT[1] / LIGHT[2] * dz)], ("stone", 2), did=2)
    # the shadow's edge is feathered into the light with strokes that run along it
    sp = shadow_on_wall(i, xa); half = len(sp) // 2
    proj = sorted([(y, x) for x, y in sp[half:]])
    py = np.array([q[0] for q in proj]); px = np.array([q[1] for q in proj])
    slope = math.atan2(py[-1] - py[0], px[-1] - px[0] + 1e-9)
    def feather(P):
        if P[1] < py[0] or P[1] > py[-1] - 4:
            return 0.0
        d = (P[0] - xa) - float(np.interp(P[1], py, px))
        return 0.9 * math.exp(-d / 5.0) if 0.0 <= d < 26 else 0.0
    ink.add_hatch(s, 0, 2.3, 11.0, k + 6, angle=slope, drop=0.05, density=feather)
    # voussoirs: drawn where the mason's joints still show, never the same on two arches
    mode = rnd(k + 9, 1)
    j0, j1 = (1, n) if mode < 0.3 else ((0, 0) if mode > 0.82 else sorted((int(1 + rnd(k + 9, 2) * n), int(1 + rnd(k + 9, 3) * n))))
    segs = []
    for j in range(1, n, 2):
        if not (j0 <= j <= j1) or rnd(k + 9, 10 + j) < 0.25:
            continue
        a = math.pi * j / n
        x0, y0 = xm - R * math.cos(a), ys + rise * R * math.sin(a)
        L = 4.0 + 7.0 * rnd(k, j)
        nx, ny = -math.cos(a) * rise, math.sin(a); m = math.hypot(nx, ny); nx /= m; ny /= m
        segs.append(((x0 - xa + 0.6 * nx, y0 + 6 + 0.6 * ny), (x0 - xa + L * nx, y0 + 6 + L * ny)))
    if segs:
        ink.add_lines(s, 0, segs, did=k)
    # a stain run from the arcade sill on some bays
    for q in range(2):
        if rnd(k + 11, q) < 0.22:
            a0 = 12.0 + rnd(k + 12, q) * (BAY - 24.0); L = 40.0 + 70.0 * rnd(k + 13, q); wd = 1.2 + 1.6 * rnd(k + 14, q)
            ink.add_poly(s, 0, [(a0 - wd, 264.0), (a0 + wd, 264.0), (a0 + 0.5 * wd, 264.0 - 0.6 * L), (a0 + 0.2, 264.0 - L)], ("stone", 2), did=60 + q)
    # blind arcade: a row of small dark niches under the deck, a few of them lit
    wi = 0
    for a in np.arange(9.0, BAY - 6.0, 6.0):
        wi += 1
        if abs(a - BAY / 2) < 0:
            continue
        y0 = 262.0 + 6
        lit = rnd(k + 5, wi) < 0.16
        ink.add_poly(s, 0, [(a - 1.3, y0), (a + 1.3, y0), (a + 1.3, y0 + 7.5), (a, y0 + 9.2), (a - 1.3, y0 + 7.5)], LAMP if lit else SPOT, did=20 + wi)
    ink.add_lines(s, 0, [((2, 258 + 6), (BAY - 2, 258 + 6)), ((2, 276 + 6), (BAY - 2, 276 + 6))], cls="det", did=k + 3)
    # course marks, sparse
    ink.add_hatch(s, 0, 30.0, 16.0, k + 4, angle=0.0, drop=0.6, strength=0.65, band=(0, 250))
    for fi in range(2 + 3, 2 + 3 + n):              # the soffit of the arch is deep in shade
        s.tags.setdefault("face_tone", {})[fi] = 2
        s.tags.setdefault("face_mat", {})[fi] = "black"    # spotted black: the inside of every arch
    return [s]


def deck(i):
    """Corridor floor slab, posts and roof for the bay centred on buttress i."""
    out = []
    y0 = DECK; y1 = FLOOR; y2 = y1 + GAL_H; y3 = y2 + 5
    a = i * BAY - BAY / 2; b = a + BAY
    T = dict(wob_unit=14.0, bay=i)
    fl = box("floor%d" % i, (a, y0, -HALF - 5), (b, y1, HALF + 5), mat="stone", tags=dict(T, rank=4.0))
    rf = box("roof%d" % i, (a, y2, -HALF - 7), (b, y3, HALF + 7), mat="stone", tags=dict(T, rank=4.6))
    for s in (fl, rf):                                    # no seam lines between bays
        for e in s.edges:
            p, q = s.v[e[0]], s.v[e[1]]
            if abs(p[0] - q[0]) < 1e-6:
                s.tags.setdefault("edge_cls", {})[e] = "none"
        s.tags["no_line_faces"] = (4, 5)
    k = key("deck", i)
    ink.add_lines(fl, 1, [((u, 0.4), (u, 2.6)) for u in np.arange(1.5, BAY, 3.0)], did=k + 2)       # dentils
    ink.add_lines(rf, 1, [((u, 1.2), (u + 4.5 + 3 * rnd(k, int(u)), 1.2)) for u in np.arange(2, BAY - 8, 13.0)], did=k + 3)
    zb_ = lambda z: (HALF + 5) - z
    ink.add_lines(fl, 3, [((0.0, zb_(z)), (BAY, zb_(z))) for z in (-18.0, -9.0, 0.0, 9.0, 16.5)], did=k + 5, strength=0.9)     # long joints
    ink.add_lines(fl, 3, [((u, zb_(-HALF + 1.5)), (u, zb_(16.5))) for u in np.arange(POST / 2, BAY, POST * 2)], did=k + 6, strength=0.7)
    ink.add_hatch(fl, 3, 3.0, 5.0, k + 7, angle=0.0, drop=0.82, strength=0.6)
    # paving: each course between the long joints is cut into slabs, the cuts staggered course to course,
    # so the floor carries its perspective right to the bottom of the frame
    zs = (-HALF - 5.0, -18.0, -9.0, 0.0, 9.0, 16.5)
    cuts = []
    for r in range(len(zs) - 1):
        for u in np.arange(1.5 + 3.5 * (r % 2), BAY, 7.0):
            if rnd(k + 8, int(u) * 7 + r) < 0.18:                # a long slab now and then
                continue
            cuts.append(((u, zb_(zs[r])), (u + 0.5 * (rnd(k + 9, int(u) + r) - 0.5), zb_(zs[r + 1]))))
    ink.add_lines(fl, 3, cuts, did=k + 8, strength=0.62)
    out += [fl, rf]
    for j in range(int(BAY / POST)):
        px = a + POST / 2 + j * POST
        for z, nm, rk in ((HALF, "f", 4.4), (-HALF, "b", 4.1)):
            out.append(box("post%s%d_%d" % (nm, i, j), (px - 1.0, y1, z - 1.0), (px + 1.0, y2, z + 1.0), mat="stone",
                           tags=dict(wob_unit=6.0, bay=i + (j + 0.5) * POST / BAY - 0.5, rank=rk, fine=True)))
    # a pane behind the posts: clear when the posts are drawn, filled in when they are held as one tone
    out.append(Solid("pane%d" % i, [(a, y1, HALF + 1.0), (b, y1, HALF + 1.0), (b, y2, HALF + 1.0), (a, y2, HALF + 1.0)], [(0, 1, 2, 3)], mat="stone",
                     tags=dict(wob_unit=6.0, bay=i, rank=4.45, two_sided=True, no_line_faces=(0,), face_tone={0: 2}, alpha=0.0)))
    # the far row of posts never sees the sun
    for s in out:
        if s.name.startswith("postb"):
            s.tags["face_tone"] = {fi: 2 for fi in range(6)}
    # beams across the corridor, and a lamp hung from every third
    for j in range(int(BAY / POST)):
        px = a + POST / 2 + j * POST
        bm = box("beam%d_%d" % (i, j), (px - 0.7, y2 - 1.8, -HALF + 1), (px + 0.7, y2, HALF - 1), mat="stone",
                 tags=dict(wob_unit=6.0, bay=i + (j + 0.5) * POST / BAY - 0.5, rank=4.2, fine=True, face_tone={fi: 2 for fi in range(6)}))
        out.append(bm)
        if j % 3 == 1:
            lp = box("lamp%d_%d" % (i, j), (px - 0.32, y2 - 5.0, -0.32), (px + 0.32, y2 - 4.1, 0.32), mat="lamp",
                     tags=dict(wob_unit=3.0, bay=i + (j + 0.5) * POST / BAY - 0.5, rank=4.25))
            out.append(lp)
            out.append(box("cord%d_%d" % (i, j), (px - 0.045, y2 - 4.1, -0.045), (px + 0.045, y2 - 1.8, 0.045), mat="black",
                           tags=dict(wob_unit=3.0, bay=i + (j + 0.5) * POST / BAY - 0.5, rank=4.24)))
    # sunlight on the floor: it comes in under the roof edge and between the posts
    fl.tags["face_tone"] = {3: 2}
    fl.tags["face_mat"] = {2: "black"}                    # spotted black under the deck
    rf.tags.setdefault("face_tone", {})[2] = 2
    zc = (HALF + 7) - GAL_H * LIGHT[2] / LIGHT[1]
    sh = (HALF - zc) * (-LIGHT[0] / LIGHT[2])
    zb = lambda z: (HALF + 5) - z
    for j in range(int(BAY / POST)):
        px = POST / 2 + j * POST
        ink.add_poly(fl, 3, [(px + 1, zb(HALF + 5)), (px + POST - 1, zb(HALF + 5)), (px + POST - 1, zb(HALF)), (px + POST - 1 + sh, zb(zc)),
                             (px + 1 + sh, zb(zc)), (px + 1, zb(HALF))], ("stone", 0), did=100 + j)
    # mast above the roof on every buttress
    out.append(box("mastfoot%d" % i, (i * BAY - 4, y3, -4), (i * BAY + 4, y3 + 4, 4), mat="stone", tags=dict(T, rank=5.0)))
    out.append(frustum("mast%d" % i, i * BAY, y3 + 4, y3 + 62.0, 2.6, 0.9, -1.3, 1.3, -0.45, 0.45, mat="stone", tags=dict(T, rank=5.2)))
    return out


def viaduct(i0, i1):
    out = []
    for i in range(i0, i1 + 1):
        out += buttress(i) + deck(i)
    for i in range(i0, i1):
        out += arch_wall(i)
    return out


def cable_points(i, n=28, sag=22.0):
    """Catenary between the mast tops of buttress i and i+1 (world points)."""
    y = FLOOR + GAL_H + 5 + 60.0
    t = np.linspace(0, 1, n)
    return np.stack([i * BAY + t * BAY, y - sag * 4 * t * (1 - t), np.zeros(n)], 1)


def viaduct_far(i0, i1, skip=(), detail=False):
    """The viaduct as seen from kilometres away: one buttress, one arched wall and a deck per bay."""
    out = []
    y1 = FLOOR; y2 = y1 + GAL_H; y3 = y2 + 5
    for i in range(i0, i1 + 1):
        if i in skip:
            continue
        x = i * BAY
        T = dict(wob_unit=30.0, bay=i)
        fb = frustum("fb%d" % i, x, -6.0, DECK, but_w(-6), but_w(BUT_TOP) + 6, WALL_Z, but_z(-6), WALL_Z, but_z(BUT_TOP), mat="stone", tags=dict(T, rank=2.0))
        if detail:                                  # middle distance: the slot and the two belts, nothing finer
            wm = but_w(-6) / 2
            ink.add_poly(fb, 1, [(wm - 2.2, 112), (wm + 2.2, 112), (wm + 2.2, 226), (wm, 233), (wm - 2.2, 226)], SPOT, did=1)
            ink.add_lines(fb, 1, [((wm - but_w(y) / 2 - 1.5, y + dy), (wm + but_w(y) / 2 + 1.5, y + dy)) for y in (100.0, 240.0) for dy in (0.0, 4.0)], did=key("fbd", i))
        out.append(fb)
        xa = x; xm = xa + BAY / 2; ys = 150.0; R = 0.5 * BAY - 30.0; n = 10
        arc = [(xm - R * math.cos(math.pi * j / n), ys + 1.25 * R * math.sin(math.pi * j / n)) for j in range(n + 1)]
        outline = [(xa, DECK), (xa, -6.0), (xm - R, -6.0)] + arc + [(xm + R, -6.0), (xa + BAY, -6.0), (xa + BAY, DECK)]
        s = prism("fw%d" % i, outline, -WALL_Z, WALL_Z, axis="z", smooth_runs=[(3, 3 + n)], mat="stone", tags=dict(wob_unit=30.0, bay=i + 0.5, rank=1.0))
        nn = len(outline)
        s.tags["chains"] = [list(range(3, 4 + n))]
        for e in list(s.edges):
            p, q = s.v[e[0]], s.v[e[1]]
            if abs(p[0] - q[0]) < 1e-6 and (abs(p[0] - xa) < 1e-6 or abs(p[0] - xa - BAY) < 1e-6):
                s.tags.setdefault("edge_cls", {})[e] = "none"
        ink.add_poly(s, 0, shadow_on_wall(i, xa), ("stone", 2), did=1)
        for fi in range(2 + 3, 2 + 3 + n):
            s.tags.setdefault("face_tone", {})[fi] = 2
        out.append(s)
        a = x - BAY / 2; b = a + BAY
        for nm, lo, hi, rk in (("ff", (a, DECK, -HALF - 5), (b, y1, HALF + 5), 4.0), ("fr", (a, y2, -HALF - 7), (b, y3, HALF + 7), 4.6)):
            d = box("%s%d" % (nm, i), lo, hi, mat="stone", tags=dict(T, rank=rk))
            for e in d.edges:
                p, q = d.v[e[0]], d.v[e[1]]
                if abs(p[0] - q[0]) < 1e-6:
                    d.tags.setdefault("edge_cls", {})[e] = "none"
            d.tags["no_line_faces"] = (4, 5)
            out.append(d)
        # the far row of posts as one dark band, the near posts as marks on a clear pane
        back = Solid("fp%d" % i, [(a, y1, -HALF), (b, y1, -HALF), (b, y2, -HALF), (a, y2, -HALF)], [(0, 1, 2, 3)], mat="stone",
                     tags=dict(T, rank=4.1, two_sided=True, no_line_faces=(0,), face_tone={0: 2}))
        out.append(back)
        out.append(frustum("fm%d" % i, x, y3, y3 + 62.0, 2.6, 0.9, -1.3, 1.3, -0.45, 0.45, mat="stone", tags=dict(T, rank=5.2)))
    return out


def far_strip(xa, xb, name="strip"):
    """Beyond the last drawn bay the viaduct is a single mass running to the vanishing point."""
    lo, hi = min(xa, xb), max(xa, xb)
    T = dict(wob_unit=400.0, bay=0.5 * (lo + hi) / BAY)
    w = box(name + "w", (lo, -6, -WALL_Z), (hi, DECK, 0.85 * but_z(-6)), mat="stone", tags=dict(T, rank=0.5, no_line_faces=(4, 5), face_tone={1: 1}))
    d = box(name + "d", (lo, FLOOR + GAL_H, -HALF - 7), (hi, FLOOR + GAL_H + 5, HALF + 7), mat="stone", tags=dict(T, rank=0.6, no_line_faces=(4, 5)))
    f = box(name + "f", (lo, DECK, -HALF - 5), (hi, FLOOR, HALF + 5), mat="stone", tags=dict(T, rank=0.6, no_line_faces=(4, 5)))
    return [w, f, d]


def mirror(s):
    """The reflection of a solid in the sea: flat shapes only, no pen."""
    m = Solid(s.name + "~", s.v * np.array([1.0, -1.0, 1.0]), [list(reversed(f)) for f in s.faces], mat="refl",
              tags=dict(bay=s.tags.get("bay", 0), rank=s.tags.get("rank", 0), wob_unit=s.tags.get("wob_unit", 9.0)))
    tones = s.tags.get("face_tone", {})
    def tone(n):
        d = float(n @ LIGHT)
        return 0 if d > 0.55 else (1 if d > 0.15 else 2)
    m.tags["face_tone"] = {fi: (1 if s.n[fi][1] < -0.25 else tones.get(fi, tone(s.n[fi]))) for fi in range(len(s.faces))}
    return m


class Sprite:
    """Something drawn by a function at a place in the paint order (the walker)."""
    def __init__(self, x, rank, fn):
        self.tags = dict(bay=x / BAY, rank=rank)
        self.fn = fn


def paint_order(items, cam):
    """Rank first (what stands in front of what in section), then far to near along the viaduct.
    The corridor's own parts are ordered by where the camera is: below it, level with it or above."""
    y = cam.pos[1]
    below = y < DECK
    inside = FLOOR < y < FLOOR + GAL_H and abs(cam.pos[2]) < HALF
    def k(s):
        r = s.tags.get("rank", 0)
        far = -abs(s.tags.get("bay", 0) * BAY - cam.pos[0])
        if r < 4.0:
            return (0, r, far, 0)
        if inside:
            grp = {4.0: 0, 4.6: 1}.get(r, 2 if r < 5 else 3)
            return (1, grp, far, r)
        if below:
            r = 4.0 + (4.9 - r) if r < 5 else r
        return (1, 0, far if r in (4.0, 4.6) or r >= 5 else 0, 0) if False else (1, r, far, 0)
    return sorted(items, key=k)
