"""Choreography: where every piece and the frame are at any instant, from timeline.py and named curves.

state(t) is a pure function of the (fractional) frame number. The frame's hunting is a spring that
chases a target, integrated once from frame 0 at eight steps a frame and cached; everything else is
closed form. Nothing here knows about pixels on a surface or about sound."""
import functools, math
import numpy as np
import skia
from scipy.interpolate import CubicSpline

import ease as E
import glyphs as G
import timeline as T

EDGE_X, EDGE_Y = 170.0, 110.0             # how far from the screen edge the frame aims to stay
SUB = 8                                   # integration steps per frame for the frame's springs


# ------------------------------------------------------------------ the lock-up at rest
@functools.lru_cache(maxsize=1)
def layout():
    """Pieces left to right: the mark, then the twelve letters. Each: dict(name, path (local, origin
    at the piece's anchor on the centre line), off (anchor x relative to the lock-up's centre),
    left, right (ink bounds relative to the anchor), top, bottom)."""
    cap = T.CAP
    g1, w1 = G.shape("ELUSION", T.WGHT, cap, T.TRACKING)
    g2, w2 = G.shape("WORKS", T.WGHT, cap, T.TRACKING)
    trk = T.TRACKING * G.metrics(T.WGHT)["upm"] * cap / G.metrics(T.WGHT)["cap"]
    w1 -= trk; w2 -= trk                                       # no tracking after a word's last letter
    mh = T.MARK_H * cap; ms = mh / 310.0; mw = 380.0 * ms       # the mark is 380 x 310 in its own units (x 86..466, y 102..412)
    total = mw + T.MARK_GAP * cap + w1 + T.WORD_GAP * cap + w2
    x = -total / 2.0
    out = []
    mp = skia.Path()
    for p in G.mark_paths():
        m = skia.Matrix(); m.setScale(ms, ms); m.postTranslate(-(86 + 190) * ms, -(102 + 155) * ms)
        q = skia.Path(); p.transform(m, q); mp.addPath(q)
    mp.setFillType(skia.PathFillType.kEvenOdd)
    out.append(dict(name="mark", path=mp, off=x + mw / 2))
    x += mw + T.MARK_GAP * cap
    for word, wd in ((g1, w1), (g2, w2)):
        for g in word:
            b = g["path"].getBounds()
            ax = (b.left() + b.right()) / 2.0                   # anchor: centre of the ink, on the centre line
            q = skia.Path(); g["path"].transform(skia.Matrix.Translate(-ax, cap / 2.0), q)
            out.append(dict(name=g["ch"], path=q, off=x + g["x"] + ax, ax=ax, first=(g is word[0])))
        x += wd + T.WORD_GAP * cap
    for o in out:
        b = o["path"].getBounds()
        o.update(left=b.left(), right=b.right(), top=b.top(), bottom=b.bottom())
    mid = (min(o["off"] + o["left"] for o in out) + max(o["off"] + o["right"] for o in out)) / 2.0
    for o in out:
        o["off"] -= mid                                        # centre the ink, not the advance widths
    return out, total


def lockup_box():
    """Ink bounds of the lock-up and the gate that holds it: (ink l, t, r, b), (gate l, t, r, b)."""
    pcs, total = layout()
    cx, cy = T.CENTRE
    l = min(cx + p["off"] + p["left"] for p in pcs); r = max(cx + p["off"] + p["right"] for p in pcs)
    capt, capb = cy - T.CAP / 2, cy + T.CAP / 2
    pad = T.PAD * T.CAP
    return (l, capt, r, capb), (l - pad, capt - pad, r + pad, capb + pad)


# ------------------------------------------------------------------ tracks
class Track:
    def __init__(self, pts):
        xs = np.array([p[0] for p in pts], float); ys = np.array([p[1] for p in pts], float)
        self.f = CubicSpline(xs, ys, bc_type="natural") if len(pts) > 2 else None
        self.x0, self.x1, self.y0, self.y1 = xs[0], xs[-1], ys[0], ys[-1]
        self.xx = np.linspace(xs[0], xs[-1], 20001)
        yy = self.y(self.xx)
        self.ss = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(self.xx), np.diff(yy)))])

    def y(self, x):
        return self.f(x) if self.f is not None else self.y0 + (self.y1 - self.y0) * (np.asarray(x) - self.x0) / (self.x1 - self.x0)

    def slope(self, x):
        return self.f(x, 1) if self.f is not None else (self.y1 - self.y0) / (self.x1 - self.x0)

    def s_of_x(self, x):
        return float(np.interp(x, self.xx, self.ss))

    def at(self, s):
        x = float(np.interp(s, self.ss, self.xx))
        return x, float(self.y(x)), math.atan(float(self.slope(x)))


TRACKS = {k: Track(v) for k, v in T.TRACKS.items()}


def _run(t):
    for a, b, trk, xa, xb, curve in T.WORD:
        if a <= t < b:
            tr = TRACKS[trk]
            return tr, tr.s_of_x(xa) + (tr.s_of_x(xb) - tr.s_of_x(xa)) * E.seg(t, a, b, curve)
    return None, 0.0


def _speed(t):
    """Speed along the track in pixels a frame, smoothed over a few frames so tracking breathes."""
    tot, n = 0.0, 0
    for k in (-3, -2, -1, 0, 1, 2):
        a = _run(t + k); b = _run(t + k + 1)
        if a[0] is not None and a[0] is b[0]:
            tot += b[1] - a[1]; n += 1
    return tot / n if n else 0.0


def _g(tau):
    """Distance still to go, tau frames before a piece lands (the run-in sheds speed all the way)."""
    return T.RUN_IN_SPEED * tau + 0.5 * T.RUN_IN_DECEL * tau * tau


def landing(i):
    return T.CATCH - T.STAGGER * i            # the far end lands first, the mark last, on the downbeat


def pieces(t):
    """[(x, y, angle, height_px, depth)] for the thirteen pieces at frame t, or None while off stage."""
    pcs, total = layout()
    cx, cy = T.CENTRE
    if t >= T.RUN_FROM:
        out = []
        for i, p in enumerate(pcs):
            Ti = landing(i); rest = cx + p["off"]
            if t >= T.STILL_FROM:
                out.append((rest, cy, 0.0, T.LIFT_REST, 0.0)); continue
            if t < Ti:
                out.append((rest - _g(Ti - t), cy, 0.0, T.LIFT_FLY, T.DEPTH_FLY))
            else:
                sec = (t - Ti) / T.FPS
                dx = E.ring("stop", sec, 0.0, T.RUN_IN_SPEED * T.FPS)      # stopped dead by the piece before it: a few pixels of recoil
                h = T.LIFT_FLY + (T.LIFT_REST - T.LIFT_FLY) * E.step("seat", sec)
                d = T.DEPTH_FLY * (1.0 - E.seg(t, Ti, Ti + 5, "press"))
                out.append((rest + dx, cy, 0.0, h, d))
        return out
    tr, sc = _run(t)
    if tr is None:
        return None
    st = 1.0 + T.STRETCH * abs(_speed(t))
    out = []
    for p in pcs:
        x, y, a = tr.at(sc + p["off"] * st)
        out.append((x, y, a, T.LIFT_FLY, T.DEPTH_FLY))
    return out


def on_screen(t, margin=60.0):
    ps = pieces(t)
    if ps is None:
        return False
    return any(-margin - 80 < x < T.W + margin + 80 and -margin - 80 < y < T.H + margin + 80 for x, y, *_ in ps)


def _word_point(t, along):
    pcs, total = layout()
    if t >= T.RUN_FROM:
        ps = pieces(t)
        i = min(len(ps) - 1, max(0, int(round((along + 0.5) * (len(ps) - 1)))))
        return ps[i][0], ps[i][1]
    tr, sc = _run(t)
    if tr is None:
        return None
    st = 1.0 + T.STRETCH * abs(_speed(t))
    x, y, _ = tr.at(sc + along * total * st)
    return x, y


# ------------------------------------------------------------------ the frame
@functools.lru_cache(maxsize=1)
def _frame_sim():
    """Integrate the frame's centre and size as springs chasing their targets. Returns an array
    [step] -> (cx, cy, w, h) at SUB steps a frame."""
    (il, it, ir, ib), (gl, gt, gr, gb) = lockup_box()
    n = T.DURATION * SUB + 1
    out = np.zeros((n, 4))
    pos = np.array([T.FRAME[0][2][1], T.FRAME[0][2][2], T.FRAME[0][3][0], T.FRAME[0][3][1]], float)
    vel = np.zeros(4)
    tgt = pos.copy()
    dt = 1.0 / (T.FPS * SUB)
    seg_i = 0
    for stp in range(n):
        t = stp / SUB
        while seg_i + 1 < len(T.FRAME) and t >= T.FRAME[seg_i + 1][0]:
            seg_i += 1
        _, spring, target, size = T.FRAME[seg_i]
        k, c = E.params(spring)
        if target[0] == "at":
            tgt[0], tgt[1] = target[1], target[2]
        elif target[0] == "wait":
            w = size[0]
            tgt[0], tgt[1] = gr - w / 2.0, (gt + gb) / 2.0
        else:
            along, lead = target[1], target[2]
            p = _word_point(t + min(lead, 0), along)
            if p is not None:
                if lead > 0:
                    q = _word_point(t - 1.0, along)
                    if q is not None:
                        p = (p[0] + (p[0] - q[0]) * lead, p[1] + (p[1] - q[1]) * lead)
                tgt[0], tgt[1] = p
        tgt[2] = size[0]; tgt[3] = size[1] if size[1] is not None else (gb - gt)
        # it is a frame on this screen: when it chases, it keeps clear of the edges so that even its
        # overshoot stays whole
        if target[0] != "wait":
            tgt[0] = min(max(tgt[0], tgt[2] / 2 + EDGE_X), T.W - tgt[2] / 2 - EDGE_X)
            tgt[1] = min(max(tgt[1], tgt[3] / 2 + EDGE_Y), T.H - tgt[3] / 2 - EDGE_Y)
        out[stp] = pos
        acc = k * (tgt - pos) - c * vel
        vel = vel + acc * dt
        pos = pos + vel * dt
    return out


def frame(t):
    """The gate at frame t: (l, top, r, bottom)."""
    (il, it, ir, ib), (gl, gt, gr, gb) = lockup_box()
    if t >= T.STILL_FROM:
        return gl, gt, gr, gb
    sim = _frame_sim()
    u = min(max(t, 0.0), T.DURATION) * SUB
    i = min(int(u), len(sim) - 2); f = u - i
    cx, cy, w, h = sim[i] * (1 - f) + sim[i + 1] * f
    l, r, tp, bt = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    if t < T.GATE_OPENS + 40:                                   # the gate lights: opens from a slit
        o = max(0.0, E.step("gate", (t - T.GATE_OPENS) / T.FPS))
        tp, bt = cy - h / 2 * o, cy + h / 2 * o
        l, r = cx - w / 2 * (0.25 + 0.75 * min(1.0, o)), cx + w / 2 * (0.25 + 0.75 * min(1.0, o))
    if t >= T.FIRST_LANDS:
        pcs, _ = layout()
        pad = T.PAD * T.CAP
        cxl = T.CENTRE[0]
        # the left edge unrolls along the word as each piece lands, then snaps shut on the last
        ts = [landing(i) for i in range(len(pcs) - 1, -1, -1)]
        xs = [cxl + pcs[i]["off"] + pcs[i]["left"] - pad for i in range(len(pcs) - 1, -1, -1)]
        zip_l = float(np.interp(t, ts, xs))
        # ...until it stops waiting: it lunges over the rest of the train, runs past, and corrects once
        if t >= T.LUNGE_FROM:
            x_from = float(np.interp(T.LUNGE_FROM, ts, xs))
            zip_l = min(zip_l, x_from + (gl - T.LUNGE_PAST - x_from) * E.seg(t, T.LUNGE_FROM, T.CATCH, "launch"))
        if t >= T.CATCH:
            zip_l = gl + E.ring("gate", (t - T.CATCH) / T.FPS, -T.LUNGE_PAST, 0.0)
        l = min(l, zip_l)
        r = gr + E.ring("gate", (t - T.FIRST_LANDS) / T.FPS, 0.0, 520.0)          # the first letter's knock
        if t >= T.CATCH:
            sq = E.ring("gate", (t - T.CATCH) / T.FPS, 0.0, 900.0)                   # the gate flexes shut
            tp, bt = gt + sq, gb - sq
    return l, tp, r, bt


def scalars(t):
    """Light and matte at frame t."""
    gate = min(1.0, max(0.0, E.step("gate", (t - T.GATE_OPENS) / T.FPS))) if t < T.GATE_OPENS + 60 else 1.0
    flash = 0.0
    if t >= T.CATCH:
        flash = 0.42 * (1.0 - E.seg(t, T.CATCH, T.CATCH + 44, "settle-out"))
    return dict(gate=gate, flash=flash)


def state(t):
    pcs, _ = layout()
    ps = pieces(t)
    out = []
    if ps is not None:
        for p, (x, y, a, h, d) in zip(pcs, ps):
            m = skia.Matrix(); m.setRotate(math.degrees(a)); m.postTranslate(x, y)
            out.append((p["path"], m, h, d))
    l, tp, r, bt = frame(t)
    st = dict(pieces=out, frame=((l + r) / 2, (tp + bt) / 2, max(r - l, 0.0), max(bt - tp, 0.0)))
    st.update(scalars(t))
    return st


def max_speed(t, dt=0.25):
    """Fastest screen motion of anything visible around frame t, pixels a frame (for motion-blur sampling)."""
    a, b = state(t), state(t + dt)
    v = 0.0
    pa, pb = pieces(t), pieces(t + dt)
    if pa is not None and pb is not None:
        for (x0, y0, a0, *_), (x1, y1, a1, *_) in zip(pa, pb):
            if -300 < x0 < T.W + 300 and -300 < y0 < T.H + 300:
                v = max(v, math.hypot(x1 - x0, y1 - y0) + abs(a1 - a0) * 90.0)
    fa, fb = frame(t), frame(t + dt)
    v = max(v, max(abs(q - p) for p, q in zip(fa, fb)))
    return v / dt
