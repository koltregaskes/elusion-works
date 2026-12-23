"""Everything that moves, as a pure function of the (fractional) frame number.

state(t) returns the whole picture state at time t: the page's tiles and chrome, the cursor, the
camera, the door and the wall panel. The page and the 3D scene only draw what this says. Easing is
by name only (ease.py); numbers are rounded so that a hold is exactly the same state, frame after frame."""
import json, math, os
import ease as E
import layout as L
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = json.load(open(os.path.join(HERE, "content.json")))
X0, X1, Z0, Z1 = L.door_world("brief")
DOOR_CX = 0.5 * (X0 + X1)
FLOOR = Z0
CAM_START = (0.0, -L.CAM_D0, 0.0)
CAM_END = (DOOR_CX + T.CAM_END["dx"], T.CAM_END["y"], FLOOR + T.CAM_END["up"])


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def r3(v):
    return round(float(v), 3)


# ------------------------------------------------------------------ cursor
def _arc(p0, p1, bow, u):
    """Point on a bowed path from p0 to p1 (quadratic curve), and the unit tangent at its end."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d, dx / d
    cx, cy = 0.5 * (p0[0] + p1[0]) + nx * bow * d, 0.5 * (p0[1] + p1[1]) + ny * bow * d
    x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * cx + u * u * p1[0]
    y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * cy + u * u * p1[1]
    tx, ty = p1[0] - cx, p1[1] - cy
    tl = math.hypot(tx, ty) or 1.0
    sx, sy = cx - p0[0], cy - p0[1]
    sl = math.hypot(sx, sy) or 1.0
    return (x, y), (tx / tl, ty / tl), (sx / sl, sy / sl), d


def cursor_pos(t):
    """Where the cursor's tip is. Long moves get anticipation (a small pull back before leaving), every
    move is an arc, and arrivals run a little past the target and are pulled back by a spring."""
    pos = T.CURSOR_START
    for m in T.CURSOR_MOVES:
        start = m["arrive"] - m["travel"]
        to = m["to"]
        (_, tend, tstart, dist) = _arc(pos, to, m["bow"], 1.0)
        amp = min(12.0, 0.028 * dist) if dist > 220 else 0.0
        back = (pos[0] - tstart[0] * amp, pos[1] - tstart[1] * amp)
        over = (to[0] + tend[0] * m["over"], to[1] + tend[1] * m["over"])
        if t < start - T.ANTIC:
            return pos
        if t < start:
            a = E.seg(t, start - T.ANTIC, start, "anticipate")
            return (E.lerp(pos[0], back[0], a), E.lerp(pos[1], back[1], a))
        if t < m["arrive"]:
            u = E.seg(t, start, m["arrive"], "cursor-travel")
            return _arc(back, over, m["bow"], u)[0]
        k = 1.0 - E.spring("cursor-set", t, m["arrive"])
        if abs(k) < 0.002:
            k = 0.0                                  # settled: from here the cursor is exactly on its target
        here = (to[0] + tend[0] * m["over"] * k, to[1] + tend[1] * m["over"] * k)
        nxt = T.CURSOR_MOVES[T.CURSOR_MOVES.index(m) + 1] if m is not T.CURSOR_MOVES[-1] else None
        if nxt is None or t < nxt["arrive"] - nxt["travel"] - T.ANTIC:
            return here
        pos = to
    return pos


def cursor_state(t):
    if t < T.CURSOR_IN:
        return None
    x, y = cursor_pos(t)
    x0, y0 = cursor_pos(t - 0.5)
    x1, y1 = cursor_pos(t + 0.5)
    vx, vy = x1 - x0, y1 - y0                      # pixels a frame
    lean = clamp(-vx * 0.42, -15.0, 15.0) + clamp(vy * 0.10, -4.0, 4.0)   # leans into the move
    press = E.spring("press", t, T.CLICK) - E.spring("press", t, T.RELEASE) if t >= T.CLICK else 0.0
    vis = E.seg(t, T.CURSOR_IN, T.CURSOR_IN + 6, "arrive") * (1.0 - E.seg(t, T.CURSOR_OUT[0], T.CURSOR_OUT[1], "settle-out"))
    if vis <= 0.0:
        return None                                # its job ends as the door opens; it belongs to the page, not the room
    sp = clamp(math.hypot(vx, vy) / 46.0)
    return dict(x=r3(x), y=r3(y), rot=r3(lean), sx=r3(1.0 - 0.13 * press - 0.035 * sp), sy=r3(1.0 - 0.13 * press + 0.05 * sp),
                vis=r3(vis), lift=r3(1.0 - 0.8 * clamp(press)))


# ------------------------------------------------------------------ page
def hover_amount(name, t):
    h = 0.0
    for n, a, b in T.HOVER:
        if n == name and t >= a:
            h = E.spring("hover", t, a) - (E.spring("hover", t, b) if (b is not None and t >= b) else 0.0)
    return h


def press_amount(t):
    """The Daily Brief tile under the click: it gives, and as the door starts to swing it recovers."""
    if t < T.CLICK:
        return 0.0
    return E.spring("press", t, T.CLICK) * (1.0 - E.seg(t, T.DOOR_START, T.DOOR_START + 12, "settle-out"))


def tiles_state(t):
    out = {}
    for name in L.ORDER:
        s0 = T.TILE_START[name]
        a = E.seg(t, s0, s0 + T.TILE_FADE, "arrive") if t >= s0 else 0.0
        y = 18.0 * (1.0 - E.spring("tile-in", t, s0)) if t >= s0 else 18.0
        d = dict(a=r3(a), y=r3(y), hover=r3(clamp(hover_amount(name, t))))
        if name == "brief" and t >= T.CLICK:
            d["press"] = round(press_amount(t), 5)
        out[name] = d
    return out


def ui_state(t):
    return dict(ground=r3(E.seg(t, *T.GROUND_IN, "arrive")), paper=r3(E.seg(t, *T.PAPER_IN, "drift")),
                bar=r3(E.seg(t, *T.BAR_IN, "arrive")), foot=r3(E.seg(t, *T.FOOT_IN, "arrive")), vig=1.0)


# ------------------------------------------------------------------ the hinge
def cam_pos(t):
    e = E.seg(t, T.DOLLY[0], T.DOLLY[1], "dolly-in")
    return tuple(E.lerp(a, b, e) for a, b in zip(CAM_START, CAM_END))


def door_deg(t):
    return T.DOOR_OPEN_DEG * E.spring("door", t, T.DOOR_START) if t > T.DOOR_START else 0.0


def panel_state(t):
    B = CONTENT["brief_room"]
    texts = dict(title=B["title"])
    for i, it in enumerate(B["items"]):
        texts["h%d" % i] = it["head"]; texts["b%d" % i] = it["body"]
    prog, caret, done_at = {k: 1.0 for k in T.PANEL_READY}, None, 0.0
    for key, start in T.PANEL_SEQ:
        n = len(texts[key])
        shown = clamp((t - start) * T.PANEL_CHARS_PER_FRAME / n) if t >= start else 0.0
        prog[key] = round(math.floor(shown * n + 1e-6) / n, 4)       # whole glyphs only
        if t >= start:
            caret = key                                              # one writing head: the latest line begun
        done_at = max(done_at, start + n / T.PANEL_CHARS_PER_FRAME)
    if t > done_at + 30:
        caret = None
    starts = dict(T.PANEL_SEQ)
    items = [dict(n=1.0 if ("h%d" % i) in T.PANEL_READY else r3(E.seg(t, starts["h%d" % i] - 10, starts["h%d" % i] + 2, "arrive")),
                  head=prog["h%d" % i], body=prog["b%d" % i]) for i in range(3)]
    return dict(title=prog["title"], items=items, stats=[1.0, 1.0, 1.0], caret=caret, foot=r3(E.seg(t, done_at + 6, done_at + 24, "arrive")))


def state(t):
    mode = "3d" if t > T.HANDOVER else "2d"      # the page itself stays on screen until the door moves
    st = dict(t=r3(t), mode=mode, ui=ui_state(t), tiles=tiles_state(t), cursor=cursor_state(t))
    if mode == "3d":
        cam = cam_pos(t)
        s, tx, ty, vis = L.wall_transform(cam)
        # the wall leaves view once the frame is wholly inside the opening
        hw = -cam[1] * L.TAN_H; hh = hw * L.H / L.W
        inside = (cam[0] - hw >= X0 and cam[0] + hw <= X1 and cam[2] - hh >= Z0 and cam[2] + hh <= Z1)
        st["wall"] = dict(s=round(s, 6), tx=r3(tx), ty=r3(ty), visible=bool(vis and not inside))
        st["cam"] = [round(v, 5) for v in cam]
        st["door"] = round(door_deg(t), 4)
        st["door_scale"] = round(1.0 - 0.014 * press_amount(t), 5)
        st["panel"] = panel_state(t)
        st["tiles"]["brief"]["hidden"] = True
    return st


def page_state(st, layer):
    """The part of a state the page needs for one layer."""
    if layer == "overlay":
        return dict(layer="overlay", cursor=st["cursor"])
    d = dict(layer="wall", ui=st["ui"], tiles=st["tiles"])
    if "wall" in st:
        d["wall"] = dict(s=st["wall"]["s"], tx=st["wall"]["tx"], ty=st["wall"]["ty"])
    return d
