"""Picture for the ink titles. Renders frames f%04d.png (16-bit) from timeline.py.

    python scene.py -- --quality final --frames 0-719 --scale 100 --out DIR [--jobs 4]

Layers and their clocks: the camera, the page transform and the sky move on every frame
(ones). Everything drawn by the pen (line boil, the walker, drawn-on reveals, type reveals) reads
T.drawn(frame) and so changes only every second frame (twos). --freeze camera|drawn holds one of
the two clocks still so the other can be counted on its own."""
import argparse, json, math, os, struct, sys, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ink, world, figure, sky, typeset      # noqa: E402
import timeline as T                          # noqa: E402
from ease import ease, seg, lerp, spring      # noqa: E402

W, H = ink.W, ink.H
CREAM = ink.rgb("#f6e7c4")
NIGHT = ink.rgb("#15123c")           # the page, and the top of the sky: the same colour
SPOT = ink.rgb("#0b0a1a")
SEA = [ink.rgb(c) for c in ("#131a4d", "#3b2468", "#8a2f6e")]
MATS = dict(stone=["#f0703c", "#8c2a62", "#2c1d56"], stone2=["#f29a5c", "#a23a5e", "#33205a"], black=["#0b0a1a"] * 3, lamp=["#ffd66b"] * 3, refl=["#5a2a66", "#2b1f5c", "#0f1338"])
WALK_Z = 26.6
WALK_X0 = 60.0
SPEED = 0.8 / (T.STEP / T.FPS)       # metres a second: 0.8 m a step
FREEZE = dict(camera=None, drawn=None)


def style(**kw):
    a = dict(ink="#0a0a16", haze="#7a2f78", light=world.LIGHT, fog_d=1500.0, ref_z=260.0, fog_max=0.8)
    a.update(kw)
    return ink.Style(MATS, **a)


def fc(f):
    """Camera clock."""
    return f if FREEZE["camera"] is None else FREEZE["camera"]


def fd(f):
    """Drawing clock: on twos."""
    return T.drawn(f if FREEZE["drawn"] is None else FREEZE["drawn"])


def walker_x(f):
    return WALK_X0 + SPEED * fd(f) / T.FPS


def pose(f):
    return (fd(f) // 2) % figure.POSES


_W = {}


def solids(kind):
    if kind not in _W:
        if kind == "near":
            _W[kind] = world.viaduct(-5, 10) + world.viaduct_far(11, 64, detail=True) + world.far_strip(64.5 * world.BAY, 420 * world.BAY)
        elif kind == "far":
            _W[kind] = (world.viaduct(-14, 8) + world.arch_wall(8) + world.viaduct_far(9, 30, detail=True) + world.viaduct_far(31, 60)
                         + world.far_strip(60.5 * world.BAY, 560 * world.BAY))   # full drawing near the camera, thinning by rule to one held tone
        elif kind == "refl":
            _W[kind] = [world.mirror(s_) for s_ in solids("near") if s_.name.startswith(("but", "wall", "fb", "fw"))]
        elif kind == "refl_far":
            _W[kind] = [world.mirror(s_) for s_ in solids("far") if s_.name.startswith(("fb", "fw", "but", "wall")) and s_.tags["bay"] < 70]
        elif kind == "clouds":
            cl = []
            for i in range(46):
                az = ink.rnd(801, i) * 360.0; el = 0.7 + 10.5 * ink.rnd(802, i) ** 1.6
                wd = (5.0 + 15.0 * ink.rnd(803, i)) * (0.6 + el / 12.0); ht = 0.22 + 0.5 * ink.rnd(804, i) * (0.5 + el / 8.0)
                cl.append((az, el, wd, ht))
            _W[kind] = cl
        elif kind == "waves":
            n = 3200
            r = [ink.rnd(9001, i) for i in range(4 * n)]
            x = np.array(r[0:n]) * 5200 - 900; z = 40 + np.array(r[n:2 * n]) ** 1.7 * 3200
            L = (5 + 22 * np.array(r[2 * n:3 * n])) * (1 + z / 500.0)
            dz = (np.array([ink.rnd(9002, i) for i in range(n)]) - 0.5) * L * 0.5          # each dash at its own slant
            _W[kind] = np.stack([np.stack([x, 0 * x, z], 1), np.stack([x + L, 0 * x, z + dz], 1)], 1)
        elif kind == "swell":                             # rows of dark water at fixed distances from the wall, each broken into lengths
            rows = []
            for j in range(64):
                z = world.WALL_Z + 55.0 * 1.10 ** j
                segs = []; x = -1400.0 - 300.0 * ink.rnd(6200 + j, 0); i = 0
                sc = 1.0 + z / 700.0
                while x < 5600.0:
                    L = (60.0 + 330.0 * ink.rnd(6200 + j, 2 * i + 1)) * sc; g = (10.0 + 50.0 * ink.rnd(6200 + j, 2 * i + 2)) * sc
                    segs.append((x, x + L)); x += L + g; i += 1
                rows.append((z, np.array(segs)))
            _W[kind] = rows
        elif kind == "stars":
            n = 170
            az = np.array([ink.rnd(77, i) for i in range(n)]) * 2 * math.pi
            el = np.radians(9 + 55 * np.array([ink.rnd(78, i) for i in range(n)]) ** 1.3)
            _W[kind] = (np.stack([np.cos(el) * np.cos(az), np.sin(el), np.cos(el) * np.sin(az)], 1),
                        np.array([0.8 + 0.9 * ink.rnd(79, i) ** 3 for i in range(n)]))
    return _W[kind]


# ---------------------------------------------------------------- cameras
CORR = dict(lead0=15.0, lead1=18.0, eye=2.3, z=12.0, aim_y=5.2, aim_z=33.0, fov=52.0)
CARD1_POS = (120.0, 830.0)
CARD2_POS = (W - 120.0, 850.0)


def cam_corridor(f):
    """The camera walks with him, a little behind and inside the colonnade, and falls back slowly:
    posts pass between us and him, he never leaves the frame."""
    e = ease("drift", fc(f) / 159.0)
    x = WALK_X0 + SPEED * fc(f) / T.FPS - lerp(CORR["lead0"], CORR["lead1"], e)
    return ink.Cam((x, world.FLOOR + CORR["eye"], CORR["z"]), (x + 100.0, world.FLOOR + CORR["aim_y"], CORR["aim_z"]), fov=CORR["fov"])


def walker_point(f, h=0.0):
    return np.array([walker_x(f), world.FLOOR + h, WALK_Z])


OUT = dict(s0=62.0, match=(1532.0, 631.0), fov0=30.0, fov1=40.0)
_OUT = {}


def _outside_rig():
    """The pull-back never turns the camera: it backs away along one fixed line of sight and slides
    sideways. A turning camera sweeps every post across the screen by the same amount, and far posts
    a few pixels apart then land on their neighbours from one frame to the next and seem to run."""
    if not _OUT:
        xw = WALK_X0 + SPEED * 160 / T.FPS
        p1 = np.array([xw - 380.0, 96.0, 800.0]); t1 = np.array([xw + 210.0, 176.0, 0.0])
        s1 = float(np.linalg.norm(t1 - p1)); dv = (t1 - p1) / s1
        wp = np.array([WALK_X0 + SPEED * 159 / T.FPS, world.FLOOR + 1.0, WALK_Z])
        a0 = wp.copy()
        for _ in range(6):                                # the aim that puts him where the last shot left him on the screen
            q = ink.Cam(a0 - dv * OUT["s0"], a0, fov=OUT["fov0"]).proj(ink.Cam(a0 - dv * OUT["s0"], a0, fov=OUT["fov0"]).to_cam(wp[None]))[0]
            J = []
            for ax in (0, 1):
                a1 = a0.copy(); a1[ax] += 0.5
                c = ink.Cam(a1 - dv * OUT["s0"], a1, fov=OUT["fov0"])
                J.append((c.proj(c.to_cam(wp[None]))[0] - q) / 0.5)
            J = np.array(J).T
            a0[:2] += np.linalg.solve(J, np.array(OUT["match"]) - q)
        _OUT.update(a0=a0, t1=t1, dv=dv, s1=s1)
    return _OUT


def cam_outside(f):
    ff = min(fc(f), 399)
    r = _outside_rig()
    e = seg(ff, T.OUTSIDE_PULL[0], T.OUTSIDE_PULL[1], "long-pull")
    d = (ff - 160) / 239.0
    aim = lerp(r["a0"], r["t1"], e) + np.array([-26.0, 3.0, 34.0]) * d
    return ink.Cam(aim - r["dv"] * lerp(OUT["s0"], r["s1"], e), aim, fov=lerp(OUT["fov0"], OUT["fov1"], e))


LINE_Y = 790.0


END = dict(back=2300.0, off=700.0, eye=24.0, yaw=12.0, fov=27.0, sky=0.3)


def cam_world(f):
    """The wide view looks down the line of the viaduct: its vanishing point is inside the frame, so the
    horizon runs clear to one side of it and the near piers stand tall on the other."""
    ff = min(fc(f), T.HOLD[0])
    e = seg(ff, T.SHRINK[0], T.HOLD[0], "ritardando")
    xw = WALK_X0 + SPEED * 400 / T.FPS
    pos = np.array([xw - END["back"], END["eye"], END["off"]]) + np.array([-60.0, 4.0, 40.0]) * (e - 1.0)
    fov = END["fov"]
    focal = (H / 2) / math.tan(math.radians(fov) / 2)
    pitch = math.atan((LINE_Y - H / 2) / focal)
    yaw = math.radians(END["yaw"])
    d = np.array([math.cos(yaw), 0.0, -math.sin(yaw)])   # the way the walker is going: the sunlit faces of the piers are towards us
    return ink.Cam(pos, pos + d * math.cos(pitch) + np.array([0, 1.0, 0]) * math.sin(pitch), fov=fov)


def sub_cam(cam, rect, s, crop=(0.0, 0.0)):
    """The same camera seen through a panel: the native 1920x1080 frame scaled by s, with native
    point `crop` at the panel's top left corner."""
    c = ink.Cam.__new__(ink.Cam)
    c.__dict__.update(cam.__dict__)
    c.focal = cam.focal * s
    c.shift = (rect[0] + s * (W / 2 - crop[0]) - W / 2 + cam.shift[0] * s, rect[1] + s * (H / 2 - crop[1]) - H / 2 + cam.shift[1] * s)
    return c


# ---------------------------------------------------------------- pieces of a view
def draw_stars(page, cam, amount=1.0, f=0):
    D, R = solids("stars")
    pc = D @ cam.R.T
    ok = pc[:, 2] > 0.05
    p2 = cam.proj(pc * 1e6)
    n = int(len(D) * amount)
    for i in np.where(ok)[0]:
        if i < n and -5 < p2[i, 0] < W + 5 and -5 < p2[i, 1] < H + 5:
            if i % 6:                                         # a deliberate handful, not dust
                continue
            r = 1.5 + 1.3 * ink.rnd(791, i)
            page.dot(p2[i, 0], p2[i, 1], r, CREAM)
            if ink.rnd(792, i) < 0.4:                         # a few are drawn as a small cross of the pen
                for dx, dy in ((1, 0), (0, 1)):
                    L = 3.2 * r
                    page.line(np.array([(p2[i, 0] - dx * L, p2[i, 1] - dy * L), (p2[i, 0] + dx * L, p2[i, 1] + dy * L)]), ink.MIN_W, CREAM, 7900 + i * 2 + dx, taper=(0.3, 0.3))


def draw_clouds(page, cam, amount=1.0, k=1.0):
    """Long flat clouds low in the sky. Each takes its colour from lower down the sky than it sits,
    so it reads as lit from beneath without a new hue. They are infinitely far: they turn with the
    camera and never slide."""
    cl = solids("clouds")
    t = np.linspace(0, 1, 26)
    for i, (az, el, wd, ht) in enumerate(cl):
        g = min(1.0, max(0.0, amount * len(cl) - i))        # each cloud is brushed on from one end, never popped in whole
        if g <= 0.0:
            break
        if g < 1.0:
            g = g * g * (3 - 2 * g)
            az, wd, ht = az - 0.5 * wd * (1 - g), wd * g, ht * g ** 0.5
        top = el + ht * np.sin(np.pi * t) ** 0.55 * (1 + 0.35 * ink.vnoise(t * 5 + i, 810 + i))
        bot = el - 0.10 * ht * (1 + ink.vnoise(t * 3 + i, 830 + i)) * np.sin(np.pi * t) ** 0.4
        a = np.radians(az + (t - 0.5) * wd)
        def dirs(e):
            e = np.radians(e)
            return np.stack([np.cos(e) * np.cos(a), np.sin(e), np.cos(e) * np.sin(a)], 1)
        D = np.concatenate([dirs(top), dirs(bot)[::-1]])
        pc = D @ cam.R.T
        if (pc[:, 2] < 0.2).any():
            continue
        p2 = cam.proj(pc * 1e6)
        if p2[:, 0].max() < -20 or p2[:, 0].min() > W + 20 or p2[:, 1].min() > H + 20:
            continue
        page.fill(p2, sky.at(el * 0.30 * k - 0.3), seal=0)


def draw_sea(page, cam, k=1.0, waves=True, st=None, x0=-10, x1=None, refl=None, keep=None):
    """Flat sea in three bands that tighten towards the horizon; pen marks for the swell."""
    x1 = W + 10 if x1 is None else x1
    yh = sky.horizon_y(cam)
    ys = [yh, yh + cam.focal * math.tan(math.radians(0.32 * k)), yh + cam.focal * math.tan(math.radians(1.15 * k))]
    # far band first, each one laid right down to the bottom and the next painted over it: two soft edges
    # that only meet would let the sky behind show through as a bright line one pixel high
    yb = max(H, ys[2]) + 4000
    if k > 0.02:
        page.fill([(x0, ys[0]), (x1, ys[0]), (x1, yb), (x0, yb)], SEA[2], seal=0)
        page.fill([(x0, ys[1]), (x1, ys[1]), (x1, yb), (x0, yb)], SEA[1], seal=0)
    page.fill([(x0, ys[2] - (1 if k <= 0.02 else 0)), (x1, ys[2] - (1 if k <= 0.02 else 0)), (x1, yb), (x0, yb)], SEA[0], seal=0)
    if refl:
        rs = style(); rs.fog_max = 0.0
        for s_ in world.paint_order(solids(refl), cam):
            if keep is None or keep(s_):
                ink.draw_solid(page, cam, s_, rs, lines=False)
    if refl:                                              # the reflections are broken by the swell into bands that thin with distance
        rows = solids("swell")                            # fixed on the water: they travel with it under any camera
        for j, (z, segs) in enumerate(rows):
            if ink.rnd(6000, j) < 0.34:                   # the swell is not a ruled grid
                continue
            zn = rows[j + 1][0] if j + 1 < len(rows) else z * 1.1
            P = cam.to_cam(np.array([[cam.pos[0], 0.0, z], [cam.pos[0], 0.0, zn]]))
            if P[0, 2] < cam.near + 1 or P[1, 2] < cam.near + 1:
                continue
            py = cam.proj(P)[:, 1]
            if max(py) < ys[2] + 1 or min(py) > H + 20:
                continue
            th = min(6.5, max(ink.MIN_W, (0.16 + 0.30 * ink.rnd(6001, j)) * abs(py[0] - py[1])))
            A = cam.to_cam(np.stack([segs[:, 0], 0 * segs[:, 0], 0 * segs[:, 0] + z], 1))
            B = cam.to_cam(np.stack([segs[:, 1], 0 * segs[:, 1], 0 * segs[:, 1] + z], 1))
            ok = (A[:, 2] > cam.near + 1) & (B[:, 2] > cam.near + 1)
            a2 = cam.proj(A); b2 = cam.proj(B)
            for i in np.where(ok)[0]:
                if max(a2[i, 0], b2[i, 0]) < x0 or min(a2[i, 0], b2[i, 0]) > x1 or abs(b2[i, 0] - a2[i, 0]) < 6:
                    continue
                page.line(np.array([a2[i], b2[i]]), th, SEA[0], 6100 + j * 131 + i, cyc=max(1.0, abs(b2[i, 0] - a2[i, 0]) / 70.0), taper=(0.12, 0.12), press=0.6)
    if waves:
        S = solids("waves")
        A = cam.to_cam(S[:, 0]); B = cam.to_cam(S[:, 1])
        ok = (A[:, 2] > 5) & (B[:, 2] > 5)
        a2 = cam.proj(A); b2 = cam.proj(B)
        ln = np.hypot(*(a2 - b2).T)
        mark = ink.rgb("#4a56b8")
        for i in np.where(ok & (ln > 3.0) & (a2[:, 1] > ys[2] + 2))[0]:
            if max(a2[i, 0], b2[i, 0]) < -20 or min(a2[i, 0], b2[i, 0]) > W + 20 or a2[i, 1] > H + 10:
                continue
            col = ink.mix(SEA[0], mark, min(1.0, (ln[i] - 3.0) / 10.0) * 0.9)
            page.line(np.array([a2[i], b2[i]]), max(ink.MIN_W, 1.7 * (st.wscale if st else 1)), col, 4000 + i, cyc=max(1.0, ln[i] / 45.0), taper=(0.55, 0.45))


def draw_items(page, cam, st, items):
    for s in world.paint_order(items, cam):
        if isinstance(s, world.Sprite):
            s.fn()
        else:
            if s.tags.get("rank", 0) >= 1 and s.tags.get("bay") is not None:      # cheap cull: far behind the camera
                pass
            ink.draw_solid(page, cam, s, st)


def walker_sprite(page, cam, f, st, halo=True):
    def fn():
        p = cam.to_cam(np.array([walker_point(f), walker_point(f, 2.3)]))
        if p[0, 2] < cam.near:
            return
        q = cam.proj(p)
        h = q[0, 1] - q[1, 1]
        # which way the walk reads on screen
        ahead = cam.proj(cam.to_cam(walker_point(f)[None] + np.array([[1.0, 0, 0]])))[0]
        facing = 1 if ahead[0] >= q[0, 0] else -1
        lx, ly = q[0, 0] + 0.42 * max(h, 9.0) * facing, q[0, 1] - 0.72 * max(h, 9.0)
        if h < 7.0 and halo:                          # small in frame: the lamp is drawn as a point with pen rays, no glow disc
            r = 2.2 + 0.05 * h
            for j in range(8):
                an = j * math.pi / 4 + 0.2
                L0, L1 = r * 1.7, r * (3.6 if j % 2 == 0 else 2.6)
                page.line(np.array([(lx + L0 * math.cos(an), ly + L0 * math.sin(an)), (lx + L1 * math.cos(an), ly + L1 * math.sin(an))]),
                          ink.MIN_W, figure.LAMP, 8800 + j, taper=(0.2, 0.6))
        if h < 7.0:                                   # too small to draw in full: a stroke of cloak, a head and his lamp
            hh = 9.0
            page.line(np.array([(q[0, 0], q[0, 1]), (q[0, 0], q[0, 1] - hh)]), 0.42 * hh, ink.rgb("#19c7b5"), 880, boil=0, taper=(0.9, 0.6))
            page.disc(q[0, 0], q[0, 1] - hh - 1.2, 0.2 * hh, ink.rgb("#0a0a16"))
            page.disc(lx, ly, 2.4, figure.LAMP)
            return
        figure.walker(page, q[0, 0], q[0, 1], h, pose(f), facing=facing, lamp_halo=figure.LAMP if (halo and h < 40.0) else None)
    # he walks the ledge outside the colonnade: seen from outside at deck level or above he is in front of the posts
    # and seen from below he is in front of everything in the corridor except the edge of the floor
    if cam.pos[2] > WALK_Z and cam.pos[1] >= world.DECK:
        rank = 4.45
    elif cam.pos[2] > WALK_Z:
        rank = 4.05
    else:
        rank = 4.25
    return world.Sprite(walker_x(f), rank, fn)


HELD = dict(on=True, full=0.27, none=1.0 / 3.0)
GALLERY = ("post", "beam", "lamp", "cord")


def bay_share(cam_a, cam_b, bay):
    """How far the corridor posts of one bay move on screen between two cameras, as a share of the
    spacing between them. Past a third, a post lands nearer its neighbour's old place than its own."""
    n = int(world.BAY / world.POST) + 2                  # the bay's own posts and one neighbour each side
    xs = (bay - 0.5) * world.BAY + world.POST * (np.arange(n) - 0.5)
    P = np.stack([xs, np.full(n, world.FLOOR + 8.0), np.full(n, world.HALF)], 1)
    A = cam_a.to_cam(P); B = cam_b.to_cam(P)
    if min(A[:, 2].min(), B[:, 2].min()) < cam_b.near + 1:
        return 0.0
    a = cam_a.proj(A); b = cam_b.proj(B)
    pitch = np.hypot(*(b[1:] - b[:-1]).T).min()          # the worst post decides for the whole bay
    return float(np.hypot(*(b - a).T).max() / max(pitch, 1e-6))


def held_k(share):
    """1: the posts are drawn one by one. 0: they are one held tone. The rule, not a taste: separate
    marks only where the eye can follow them from frame to frame."""
    if not HELD["on"]:
        return 1.0
    return min(1.0, max(0.0, (HELD["none"] - share) / (HELD["none"] - HELD["full"])))


def hold_gallery(items, cam, cam_prev, st):
    """Set, for this frame, how much of each bay's fine repeating work is drawn."""
    ks = {}
    for s_ in items:
        if not s_.name.startswith(GALLERY + ("pane",)):
            continue
        bay = int(round(s_.tags["bay"]))
        if bay not in ks:
            ks[bay] = 1.0 if cam_prev is None else held_k(bay_share(cam_prev, cam, bay))
        k = ks[bay]
        z = max(cam.near, float(cam.to_cam(s_.cen[:1])[0, 2]))
        band = 0.5 * (st.fill("stone", s_.n[0], z, 1) + st.fill("stone", s_.n[0], z, 2))   # posts and gaps, averaged
        if s_.name.startswith("pane"):
            s_.tags["alpha"] = 1.0 - k
            s_.tags["tone_k"] = 0.0; s_.tags["tone_to"] = band
        else:
            s_.tags["tone_k"] = k
            s_.tags["tone_to"] = band
    return ks


def view_outside(page, bg, cam, f, st, rect=None, detail="near", sky_k=1.0, cam_prev=None):
    """The viaduct from outside, through `cam`, optionally inside a clip rectangle."""
    hold_gallery(solids(detail), cam, cam_prev, st)
    paste_sky(bg, cam, rect, sky_k)
    draw_stars(page, cam, f=f)
    draw_clouds(page, cam)
    draw_sea(page, cam, st=st, refl="refl")
    draw_items(page, cam, st, solids(detail) + [walker_sprite(page, cam, f, st)])
    # cables between the mast tops: the thinnest line in the picture, in front of the sky
    if detail == "near":
        for i in range(-5, 10):
            P = world.cable_points(i)
            pc = cam.to_cam(P)
            if (pc[:, 2] < cam.near).any():
                continue
            w, col = st.pen("det", float(pc[:, 2].mean()))
            p2 = cam.proj(pc)
            if np.hypot(*(p2[-1] - p2[0])) > 30:
                page.line(p2, w, col, ink.key("cable", i), cyc=3.0, wob=0.6, taper=(1, 1))


def view_corridor(page, bg, cam, f, st, rect=None):
    paste_sky(bg, cam, rect, 1.0)
    draw_stars(page, cam, f=f)
    draw_clouds(page, cam)
    draw_sea(page, cam, waves=False, st=st)
    hold_gallery(solids("near"), cam, None, st)            # from inside, every post is drawn
    inside = [s_ for s_ in solids("near") if 4.0 <= s_.tags.get("rank", 0) < 5.0 and s_.name[:2] not in ("ff", "fr", "fp")]
    draw_items(page, cam, st, inside + [walker_sprite(page, cam, f, st)])


def paste_sky(bg, cam, rect, k=1.0):
    g = sky.gradient(cam, yh=sky.horizon_y(cam))
    if rect is None:
        bg[:] = g
    else:
        x0, y0, x1, y1 = [int(round(v)) for v in rect]
        x0 = max(0, x0); y0 = max(0, y0); x1 = min(W, x1); y1 = min(H, y1)
        if x1 > x0 and y1 > y0:
            bg[y0:y1, x0:x1] = g[y0:y1, x0:x1]


# ---------------------------------------------------------------- cards
def caption(page, f, span, lines, x, y, align="left", rect_only=False):
    """A caption box in the panel, lettered in the same hand as the picture. The pen rules the border
    (two sides, then the other two, on twos); the ground and the first line arrive together as the
    border closes, so the box is never empty. Still from then on."""
    a, b = span
    d = fd(f)
    if not (a <= f <= b) and not rect_only:
        return
    sizes = (50.0, 38.0)
    tr = (0.10, 0.16)
    lay = [typeset.layout(t, "hand", sz, k)[1] for t, sz, k in zip(lines, sizes, tr)]
    bw = max(lay) + 68; bh = 150.0
    if align == "right":
        x = x - bw
    if rect_only:
        return (x, y, x + bw, y + bh)
    # a hand-cut ground: corners a little out of square, fixed for the life of the card
    k = ink.key("cap", lines[0])
    j = lambda i: (ink.rnd(k, i) - 0.5) * 5.0
    Q = np.array([(x + j(1), y + j(2)), (x + bw + j(3), y + j(4)), (x + bw + j(5), y + bh + j(6)), (x + j(7), y + bh + j(8))])
    sides = [(0, 1), (3, 0), (1, 2), (2, 3)]
    n_sides = 2 if d < a + 2 else 4
    if d >= a + 4:
        page.fill(Q, SPOT, seal=0)
    for i in range(n_sides):
        p, q = sides[i]
        page.line(Q[[p, q]], 3.2, CREAM, k + i, over=(4.0, 4.0), boil=0, press=0.3)
    if d >= a + 4:
        typeset.draw(page, lines[0], "hand", sizes[0], x + 34, y + 70, CREAM, tr[0], weight=1.1)
    if d >= a + 8:
        typeset.draw(page, lines[1], "hand", sizes[1], x + 34, y + 120, ink.rgb("#ffb347"), tr[1], weight=0.9)


# ---------------------------------------------------------------- the three shots
def shot_corridor(page, bg, f):
    st = style(fog_d=420.0, ref_z=40.0, fog_max=0.86)
    view_corridor(page, bg, cam_corridor(f), f, st)
    caption(page, f, T.CARD1, T.CARD1_TEXT, *CARD1_POS)


def shot_outside(page, bg, f):
    st = style()
    view_outside(page, bg, cam_outside(f), f, st, cam_prev=cam_outside(f - 1 if f > 160 else f + 1))
    caption(page, f, T.CARD2, T.CARD2_TEXT, *CARD2_POS, align="right")


PANELS = dict(                       # page coordinates; the live panel is the native frame
    live=(0, 0, 1920, 1080),
    left=(-1010, 0, -70, 1080),
    right=(1990, 0, 2930, 1080),
    top1=(-1010, -1160, 760, -70),
    top2=(830, -1160, 2930, -70),
)
S_PAGE = 0.46
S_END = 0.0035


def page_xf(f):
    """Scale of the page and where its anchor (bottom centre of the live panel) sits on screen."""
    ff = fc(f)
    e1 = seg(ff, T.PAGE_OUT[0], T.PAGE_OUT[1], "glide")
    e2 = seg(ff, T.SHRINK[0], T.SHRINK[1], "pull-back")
    u = min(1.0, max(0.0, (ff - 448.0) / 52.0))          # the camera never quite stops: a slow creep while the page rests
    s = math.exp(lerp(0.0, math.log(S_PAGE), e1) + lerp(0.0, math.log(S_END / S_PAGE), e2) - 0.03 * u * u)
    cw = cam_world(f)
    foot = cw.proj(cw.to_cam(np.array([[walker_x(400), 0.0, world.but_z(0)]])))[0]
    ax = lerp(W / 2, foot[0], e2)
    ay = lerp(H, LINE_Y, e1)
    return s, ax, ay


def to_screen(xf, x, y):
    s, ax, ay = xf
    return ax + s * (x - 960.0), ay + s * (y - 1080.0)


def shot_world(page, bg, f):
    ff = fc(f); d = fd(f)
    xf = page_xf(f)
    s = xf[0]
    st = style(fog_d=26000.0, ref_z=4200.0, fog_max=0.6, haze="#6a2a72")
    cw = cam_world(f)
    # --- the wide world, behind the page
    kf = seg(ff, T.FLOOD[0], T.FLOOD[1], "glide")
    if ff >= T.FLOOD[0]:
        k = max(kf, 1e-3)
        bg[:] = sky.gradient(cw, scale=k * END["sky"])  # the sky rises out of the line band by band; no colour ever fades.
    else:                                             # It stops low: a strip of last light under a large dark sky.
        bg[:] = NIGHT.astype(np.float32)
    if ff >= T.FLOOD[0]:
        draw_stars(page, cw, amount=seg(d, T.FLOOD[0] + 20, T.FLOOD[1], "even"))
        if kf > 0.35:
            draw_clouds(page, cw, amount=0.45 * seg(d, T.FLOOD[0] + 36, T.FLOOD[1], "even"), k=kf * END["sky"])
        rr = ease("gather-in", min(1.0, max(0.0, (d - T.WORLD_INK[0]) / float(T.WORLD_INK[1] - T.WORLD_INK[0]))))
        iw0 = walker_x(400) / world.BAY                   # the water takes each pier's reflection as the pier is inked
        draw_sea(page, cw, k=max(kf, 1e-3), waves=False, refl="refl_far" if d >= T.WORLD_INK[0] else None,
                 keep=lambda s_: -(2 + rr * 60) <= s_.tags.get("bay", 0) - iw0 <= 2 + rr * 640)
    # the line: it was the border of a panel, and it is the horizon
    if ff >= T.LINE_ANT[0]:
        x0, _ = to_screen(xf if ff < T.SHRINK[0] else page_xf(T.SHRINK[0]), 0, 1080)
        x1, _ = to_screen(xf if ff < T.SHRINK[0] else page_xf(T.SHRINK[0]), 1920, 1080)
        back = 46.0 * ease("recoil", min(1.0, (ff - T.LINE_ANT[0]) / float(T.LINE_ANT[1] - T.LINE_ANT[0])))
        run = seg(ff, T.LINE_RUN[0], T.LINE_RUN[1], "ink-run")
        xl = lerp(x0 + back, -60.0, run); xr = lerp(x1 - back, W + 60.0, run)
        xs = np.linspace(xl, xr, 60)
        page.line(np.stack([xs, np.full_like(xs, LINE_Y)], 1), 3.0, CREAM, 424242, u=np.clip((xs + 60) / (W + 120), 0, 1), cyc=22.0,
                  taper=(0.8, 0.8), boil=d // 2)
    # the far viaduct inks itself outward from the walker, a bay at a time, on twos
    if d >= T.WORLD_INK[0]:
        r = ease("gather-in", min(1.0, (d - T.WORLD_INK[0]) / float(T.WORLD_INK[1] - T.WORLD_INK[0])))
        iw = walker_x(400) / world.BAY
        near_n = 2 + r * 60; far_n = 2 + r * 640
        items = [s_ for s_ in solids("far") if -near_n <= s_.tags["bay"] - iw <= far_n]
        for s_ in items:                                  # lines thin out by a rule: by the width a bay has on screen
            bx = s_.tags["bay"] * world.BAY
            P = cw.to_cam(np.array([[bx, 0.0, 0.0], [bx + world.BAY, 0.0, 0.0]]))
            gap = abs(np.diff(cw.proj(P)[:, 0])[0]) if P[:, 2].min() > cw.near + 1 else 99.0
            s_.tags["line_k"] = min(1.0, max(0.0, (gap - 5.0) / 13.0))
            if s_.name.startswith(("fb", "fw", "but", "wall", "pier", "arch")):
                # closer together than a pen can separate, the piers become one flat tone that runs on to the horizon
                s_.tags["tone_k"] = min(1.0, max(0.0, (gap - 7.0) / 14.0))
                s_.tags["tone_to"] = st.fill("stone", s_.n[0], max(cw.near, float(cw.to_cam(s_.cen[:1])[0, 2])), 1)
        draw_items(page, cw, st, items + ([walker_sprite(page, cw, f, st)] if s < 0.02 else []))
        draw_lamps(page, cw, seg(d, T.LAMPS[0], T.LAMPS[1], "gather-in"), d)
    # --- the page, in front
    if s > S_END * 1.05:
        draw_page(page, bg, f, xf)
    # --- the title
    title(page, f)


def draw_lamps(page, cam, amount, d):
    """Lamps under the edge of the gallery come on one bay at a time, outward from the walker, on twos.
    Near ones are a point and a broken stroke in the water; far ones close up into a single thread."""
    if amount <= 0.0:
        return
    iw = int(round(walker_x(400) / world.BAY))
    n = int(amount * 420)
    b = d // 2
    y = world.FLOOR - 5.0; z = world.HALF + 8.0
    far = []
    for i in range(iw - min(n, 44), iw + n + 1):
        P = cam.to_cam(np.array([[(i + 0.5) * world.BAY, y, z], [(i + 1.5) * world.BAY, y, z], [(i + 0.5) * world.BAY, -y, z]]))
        if P[:, 2].min() < cam.near + 1:
            continue
        q = cam.proj(P)
        gap = abs(q[1, 0] - q[0, 0])
        if not (-20 < q[0, 0] < W + 20):
            continue
        if gap < 7.0:                                  # too close together to be points: one thread of light
            far.append(q[0])
            continue
        r = min(4.2, max(1.5, 0.11 * gap))
        page.dot(q[0, 0], q[0, 1], r, figure.LAMP)
        if q[2, 1] < H + 10 and ink.rnd(6400, i) < 0.8:
            L = max(4.0, 0.42 * gap) * (0.6 + 0.8 * ink.rnd(6401 + b, i))
            x = q[2, 0] + 2.0 * (ink.rnd(6402 + b, i) - 0.5)
            page.line(np.array([(x - L / 2, q[2, 1]), (x + L / 2, q[2, 1])]), max(ink.MIN_W, 0.5 * r), ink.rgb("#ff8f3a"), 6500 + i, cyc=1.0, taper=(0.5, 0.5), boil=b)
    if len(far) > 1:
        far = np.array(sorted(far, key=lambda p: p[0]))
        page.line(far, ink.MIN_W, figure.LAMP, 6600, cyc=max(1.0, len(far) / 6.0), boil=0, press=0.5)


def draw_page(page, bg, f, xf):
    s = xf[0]
    d = fd(f)
    views = dict(
        live=(lambda pg, c, st: view_outside(pg, bg, c, f, st, rect=R), cam_outside(399), (0.0, 0.0), 1.0, None),
        left=(lambda pg, c, st: view_corridor(pg, bg, c, 158, st, rect=R), cam_corridor(159), (640.0, 0.0), 1.0, dict(fog_d=420.0, ref_z=40.0, fog_max=0.86)),
        top1=(lambda pg, c, st: view_outside(pg, bg, c, 398, st, rect=R), ink.Cam((walker_x(400) + 90, 10.0, 460.0), (walker_x(400) - 160, 250.0, 0.0), fov=58.0), (75.0, 0.0), 1.0, None),
        top2=(lambda pg, c, st: view_outside(pg, bg, c, 398, st, rect=R), ink.Cam((walker_x(400) - 150, 470.0, 150.0), (walker_x(400) + 500, 300.0, 0.0), fov=46.0), (0.0, 0.0), 1920.0 / 2100.0 * 1.0938, None),
    )
    for name, rect in PANELS.items():
        x0, y0 = to_screen(xf, rect[0], rect[1]); x1, y1 = to_screen(xf, rect[2], rect[3])
        R = (x0, y0, x1, y1)
        if x1 < 0 or x0 > W or y1 < 0 or y0 > H:
            continue
        wpx = x1 - x0
        page.c.save()
        page.c.clipRect(__import__("skia").Rect(float(x0), float(y0), float(x1), float(y1)), True)
        if wpx < 46.0 or name == "right":
            if name == "right" and wpx >= 46.0:
                lamp_closeup(page, bg, R, s)
            else:
                page.fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ink.rgb("#2c1d56"), seal=0)
        else:
            fn, cam, crop, z, stkw = views[name]
            st = style(**(stkw or {}))
            st.wscale = max(0.5, (s * z) ** 0.5)
            saved = page.boil
            if name != "live":
                page.boil = 0                      # a printed panel: a held cel
            fn(page, sub_cam(cam, R, s * z, crop), st)
            page.boil = saved
        page.c.restore()
        if wpx >= 9.0:
            P = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
            for i in range(4):
                page.line(P[i:i + 2], 3.0, CREAM, ink.key("border", name, i), over=(2.0, 2.0), boil=0, cyc=max(1.0, 3 * s / S_PAGE))
        else:
            page.disc(0.5 * (x0 + x1), 0.5 * (y0 + y1), max(1.6, wpx / 2), figure.LAMP)


def lamp_closeup(page, bg, R, s):
    """The third panel is a story panel: the walker close, from behind his shoulder, stopped at the
    edge with the lamp raised against the evening. Large dark shapes, one lit thing."""
    x0, y0, x1, y1 = R
    w = x1 - x0; h = y1 - y0
    xi0, yi0, xi1, yi1 = [int(round(v)) for v in R]
    bg[max(0, yi0):max(0, min(H, yi1)), max(0, xi0):max(0, min(W, xi1))] = ink.rgb("#231a55").astype(np.float32)
    def band(ya, yb, col, wob, key):                    # flat bands of sky with a wandering upper edge
        xs = np.linspace(x0 - 4, x1 + 4, 9)
        top = [(x, y0 + ya * h + wob * h * math.sin(1.7 * i + key)) for i, x in enumerate(xs)]
        page.fill(top + [(x1 + 4, y0 + yb * h), (x0 - 4, y0 + yb * h)], ink.rgb(col), seal=0)
    band(0.34, 1.0, "#4a2070", 0.012, 1.0)
    band(0.52, 1.0, "#8c2a62", 0.010, 2.0)
    band(0.63, 1.0, "#f0703c", 0.006, 3.0)
    band(0.68, 1.0, "#151a4a", 0.0, 4.0)                # the sea
    lw = max(ink.MIN_W, 0.012 * w)
    page.line(np.array([(x0, y0 + 0.68 * h), (x1, y0 + 0.68 * h)]), lw, SPOT, 30, boil=0, cyc=3)
    # the ledge he stands on, a black wedge across the bottom, and one post at the left edge
    page.fill([(x0 - 4, y0 + 0.86 * h), (x1 + 4, y0 + 0.92 * h), (x1 + 4, y1 + 4), (x0 - 4, y1 + 4)], SPOT, seal=0)
    page.fill([(x0 - 4, y0 - 4), (x0 + 0.17 * w, y0 - 4), (x0 + 0.13 * w, y0 + 0.88 * h), (x0 - 4, y0 + 0.87 * h)], ink.rgb("#2c1d56"), seal=0)
    page.line(np.array([(x0 + 0.17 * w, y0), (x0 + 0.13 * w, y0 + 0.88 * h)]), lw * 1.8, SPOT, 31, boil=0, cyc=3)
    figure.walker(page, x0 + 0.60 * w, y0 + 0.905 * h, 0.62 * h, 0, facing=1, lamp_halo=None)


TITLE_BOX = (1010.0, 110.0)


def title(page, f):
    """The title is lettered by the same hand as the credits, in the same ruled box, only larger:
    a small first line, a large second. The box is ruled, filled, then the letters land on twos."""
    d = fd(f)
    a = T.TITLE_BOX_ON
    if d < a:
        return
    x, y = TITLE_BOX
    s1, s2 = 50.0, 132.0
    w2 = typeset.layout(T.TITLE[1], "hand", s2, 0.05)[1]
    w0 = typeset.layout(T.TITLE[0], "hand", s1, 0.0)[1]
    tr1 = 0.55                                             # the small line is spaced wide and centred on the large one
    w1 = typeset.layout(T.TITLE[0], "hand", s1, tr1)[1]
    bw = max(w1, w2) + 84.0; bh = 262.0
    k = ink.key("cap", "title")
    j = lambda i: (ink.rnd(k, i) - 0.5) * 6.0
    Q = np.array([(x + j(1), y + j(2)), (x + bw + j(3), y + j(4)), (x + bw + j(5), y + bh + j(6)), (x + j(7), y + bh + j(8))])
    sides = [(0, 1), (3, 0), (1, 2), (2, 3)]
    if d >= a + 4:
        page.fill(Q, SPOT, seal=0)
    for i in range(2 if d < a + 2 else 4):
        p, q = sides[i]
        page.line(Q[[p, q]], 3.4, CREAM, k + i, over=(5.0, 5.0), boil=0, press=0.3)
    if d < T.TITLE_LETTERS[0]:
        return
    n = (d - T.TITLE_LETTERS[0]) // 2 + 1
    n0 = typeset.count(T.TITLE[0]); total = n0 + typeset.count(T.TITLE[1])
    n = total if d >= T.TITLE_ON else min(n, total)
    typeset.draw(page, T.TITLE[0], "hand", s1, x + 44 + 0.5 * (w2 - w1), y + 78, ink.rgb("#ffb347"), tr1, upto=min(n, n0), weight=1.0)
    if n > n0:
        typeset.draw(page, T.TITLE[1], "hand", s2, x + 40, y + 212, CREAM, 0.05, upto=n - n0, weight=2.2)


CARD_RECTS = dict(card1=caption(None, 0, T.CARD1, T.CARD1_TEXT, *CARD1_POS, rect_only=True),
                  card2=caption(None, 0, T.CARD2, T.CARD2_TEXT, *CARD2_POS, align="right", rect_only=True))
SHOT_FN = dict(corridor=shot_corridor, outside=shot_outside, world=shot_world)


def render(f, ss=2):
    """One frame as float RGB (H, W, 3)."""
    page = ink.Page(ss)
    page.boil = fd(f) // 2
    bg = np.zeros((H, W, 3), np.float32)
    f_src = dict(T.HOLDS).get(f, f)
    name = T.shot_at(f_src)[0]
    page.boil = fd(f_src) // 2
    SHOT_FN[name](page, bg, f_src)
    a = page.array()
    return a[..., :3] + bg * (1.0 - a[..., 3:4])


def write_png16(path, img):
    """Minimal 16-bit RGB PNG writer (no extra dependency)."""
    a = (np.clip(img, 0, 1) * 65535.0 + 0.5).astype(">u2")
    h, w, _ = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), np.ascontiguousarray(a).view(np.uint8).reshape(h, w * 6)], axis=1).tobytes()

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 3)) + chunk(b"IEND", b""))


def _job(args):
    f, out, ss, scale, frz = args
    FREEZE.update(frz)
    path = os.path.join(out, "f%04d.png" % f)
    if os.path.exists(path):
        return f
    img = render(f, ss)
    if scale != 100:
        k = 100 // scale
        img = img.reshape(H // k, k, W // k, k, 3).mean(axis=(1, 3))
    write_png16(path + ".tmp", img)
    os.replace(path + ".tmp", path)
    json.dump(dict(frame=f, min_line_width=ink.STATS["min_w"], strokes=ink.STATS["strokes"]), open(os.path.join(out, "f%04d.json" % f), "w"))
    ink.STATS.update(min_w=9.0, strokes=0)
    return f


def main():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default="0-%d" % (T.DURATION - 1))
    ap.add_argument("--scale", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--freeze", default="", help="camera:FRAME or drawn:FRAME, to count one clock on its own")
    a = ap.parse_args(argv)
    if a.freeze:
        k, v = a.freeze.split(":"); FREEZE[k] = int(v)
    first, last = [int(v) for v in a.frames.split("-")]
    scale = a.scale or (100 if a.quality == "final" else 50)
    ss = 2 if a.quality == "final" else 1
    os.makedirs(a.out, exist_ok=True)
    jobs = [(f, a.out, ss, scale, dict(FREEZE)) for f in range(first, last + 1)]
    n = a.jobs or min(4, os.cpu_count() or 1)
    if n > 1 and len(jobs) > 1:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(n) as pool:
            for i, f in enumerate(pool.imap_unordered(_job, jobs, chunksize=2)):
                if i % 24 == 0:
                    print("frame", f, "(%d of %d)" % (i + 1, len(jobs)), flush=True)
    else:
        for j in jobs:
            _job(j)


if __name__ == "__main__":
    main()
