"""Sound for the Rooms OS launch film. Every event is placed from timeline.CUES, in frames.

Usage: python sound.py OUT.wav [first_frame last_frame] [--mix A|B|C]
Writes OUT.wav (48 kHz stereo, 32-bit integer PCM), OUT.transients.wav (the first 16 ms of every
hard cue, exactly as it sits in the mix, for the sync check) and OUT.cues.json (what was placed).

The whole built timeline is always rendered, then cut to the range asked for, so the tail of an
earlier cue is still ringing at the head of a clip. Seeds are fixed: same bytes every run.

Mixes (same events, same timing): A balanced. B drier and more tactile, interface forward, less pad.
C warmer and more musical, pad and room forward, softer transients."""
import json, os, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
sys.path.insert(0, HERE)
import synth as S          # noqa: E402
import soundkit as K       # noqa: E402
import timeline as T       # noqa: E402

SR = S.SR
F = 1.0 / T.FPS
LAST = T.BUILT[1] if hasattr(T, "BUILT") else T.DURATION - 1
TOTAL = (LAST + 1) * F + 2.0                    # seconds rendered before the cut

# ---- pitch: the one table. Nine rooms, one chord: D major 6/9 with the major seventh.
# Daily Brief is the root because it is the first door opened. The film ends with all nine sounding.
ROOM_PITCH = {
    "brief": "D3", "library": "F#3", "attention": "A3", "schedules": "B3", "status": "D4",
    "news": "E4", "studio": "F#4", "create": "A4", "games": "C#5",
}
DRONE = ("D1", "D2")                            # under everything from frame 0
DOMINANT = ("A1", "A2", "E3")                   # the dolly leans on the fifth; the landing resolves it to D
LAND_SUB = "D2"                                 # the landing's low note (and its octave below)
LAND_COLOUR = ("F#4", "A4")                     # the third arrives only when the camera does
WRITE_RESOLVE = dict(title="D5", h="A5", b=("D5", "F#5", "D6"))

# ---- which cues carry a transient the eye can check, and how the sync stem is made
TRANSIENT = {"tile", "press", "latch", "land"}
HEAD = 0.016                                    # seconds of each hard cue copied to the transient stem
SYNC_GUARD = 8                                  # frames: lib/review.sync_checks searches 4 frames either side of a cue
                                                # and takes its noise floor from the 3 frames before that, so two onsets
                                                # closer than 8 frames cannot both be told apart by that check

# ---- the chain
SEND = dict(ui=0.30, tone=0.45, fx=0.35, pad=0.32)   # how much of each bus the room hears (the tail returns at unity)
UI_KNEE = 0.36                                  # soft clip on each interface hit: shaves the peak, keeps the weight
PAD_KNEE = 0.45                                 # soft-saturation knee on the pad bus (linear full scale)

# Bus gains in dB. master trims each mix to about -14 LUFS over the built range with the true peak under
# -1.5 dBTP, so lib/finish.normalise has next to nothing to do. Retune master when more of the film is built.
MIXES = {
    "A": dict(ui=0.0, tone=0.0, pad=0.0, fx=0.0, bed=0.0, room=0.0, soften=None, master=2.4),
    "B": dict(ui=0.5, tone=0.5, pad=-2.5, fx=0.5, bed=-1.0, room=-4.0, soften=None, master=5.0),
    "C": dict(ui=-1.5, tone=2.0, pad=2.5, fx=1.0, bed=0.5, room=3.0, soften=4200.0, master=-0.8),
}

try:
    import layout as _L
    _TILE_X = {k: (r["x"] + r["w"] / 2.0) / _L.W for k, r in _L.TILES.items()}
except Exception:                               # no layout: everything sits in the middle
    _TILE_X = {}
try:
    _B = json.load(open(os.path.join(HERE, "content.json")))["brief_room"]
    _LINES = dict(title=_B["title"])
    for _i, _it in enumerate(_B["items"]):
        _LINES["h%d" % _i] = _it["head"]; _LINES["b%d" % _i] = _it["body"]
except Exception:
    _LINES = {}


def room_hz(room):
    if room not in ROOM_PITCH:
        raise ValueError("no pitch for room %r: add it to ROOM_PITCH" % (room,))
    return K.hz(ROOM_PITCH[room])


def room_pan(room, spread=0.55):
    return (2.0 * _TILE_X.get(room, 0.5) - 1.0) * spread


# ---- patches. Each returns layers: (bus, stereo clip, offset in seconds from the cue's frame).

def p_air(c):
    """The bed: dark room tone and a very low D. From frame 0 to the end; never silent."""
    n = int(TOTAL * SR)
    t = np.arange(n) / SR
    raw = K.noise(n, 11, 2)
    air = S.lp(S.hp(raw, 70.0), 620.0) * 0.030 + S.bp(raw, 2400.0, 6000.0) * 0.0020
    wander = np.stack([1 + 0.16 * np.sin(2 * np.pi * 0.071 * t + 0.4), 1 + 0.16 * np.sin(2 * np.pi * 0.053 * t + 2.1)], axis=1)
    drone = np.zeros(n)
    for name, g, lfo in zip(DRONE, (0.55, 0.30), (0.07, 0.05)):
        f = K.hz(name)
        drone += g * np.sin(2 * np.pi * f * t + 0.6 * np.sin(2 * np.pi * lfo * t)) * (0.8 + 0.2 * np.sin(2 * np.pi * lfo * 0.5 * t + f))
    drone += 0.035 * np.sin(2 * np.pi * K.hz(DRONE[1]) * 2 * t + 0.4 * np.sin(2 * np.pi * 0.09 * t))   # a trace an octave up, for small speakers
    return [("bed", S.fade(air * wander + K.wide(drone * 0.08, 0.0, 0.4, 1), 0.03, 0.0), 0.0)]


def p_tile(c):
    """A tile lands: one soft felt tick on hardwood, pitched to its room."""
    f = room_hz(c["room"])
    i = c.get("index", 0)
    seed = 100 + i
    lift = 0.78 + 0.22 * min(i, 8) / 8.0                      # the figure leans gently towards its last note
    p = room_pan(c["room"])
    strike = K.felt(seed, 500.0, 2100.0, tau=0.0035, dur=0.04) * 0.32
    knock = S.modal([f * 2.76, 870.0 + 35 * i], [0.012, 0.009], [0.10, 0.12], 0.08, seed + 1, strike=0.0004)
    hit = np.zeros(len(knock)); hit[: len(strike)] += strike; hit += knock
    ring = K.mallet(f, 0.9, seed + 2, ring=0.62, bright=0.9)
    return [("ui", K.pan(hit * 0.34 * lift, p), 0.0), ("tone", K.pan(ring * 0.115 * lift, p), 0.0)]


def p_enter(c):
    """The cursor arrives: a breath of moved air, nearly subliminal."""
    dur = c["length"] * F + 0.25
    n = int(dur * SR)
    u = np.arange(n) / n
    x = K.moving_band(K.noise(n, 31), 650.0 * (1 + 1.9 * np.sin(np.pi * u) ** 2), octaves=1.2)
    e = np.sin(np.pi * u) ** 1.6
    x0 = getattr(T, "CURSOR_START", (1660.0, 0))[0] / 1920.0
    x1 = T.CURSOR_MOVES[0]["to"][0] / 1920.0 if hasattr(T, "CURSOR_MOVES") else 0.65
    path = (2 * (x0 + (x1 - x0) * K.smoothstep(u)) - 1) * 0.7
    return [("fx", K.pan(x * e * 0.025, path), 0.0)]


def p_hover(c):
    """The cursor over a tile: a fingertip of felt and a trace of the room's pitch. Barely there."""
    f = room_hz(c["room"])
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    brush = np.zeros(n)
    b = K.felt(40 + int(f), 400.0, 1500.0, tau=0.012, attack=0.008, dur=0.09)
    brush[: len(b)] = b
    tone = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2 * f * t)) * K.ar(n, 0.03, 0.14)
    return [("ui", K.pan(brush * 0.036, room_pan(c["room"])), 0.0), ("tone", K.pan(tone * 0.009, room_pan(c["room"])), 0.0)]


def p_press(c):
    """The click. Fingertip contact, a short low body, hardwood under it, and the room's own note
    answering quietly. If the timeline gives a release, the button comes back up, lighter."""
    f = room_hz(c["room"]) if c.get("room") else K.hz("D3")
    n = int(0.30 * SR)
    t = np.arange(n) / SR
    contact = np.zeros(n)
    k = K.felt(51, 1500.0, 5200.0, tau=0.0011, attack=0.0002, dur=0.02); contact[: len(k)] = k
    body = np.sin(2 * np.pi * (128.0 * t + 82.0 * 0.011 * (1 - np.exp(-t / 0.011)))) * K.ar(n, 0.0006, 0.030)
    wood = S.modal([486.0, 892.0, 1437.0, 2210.0], [0.034, 0.020, 0.012, 0.007], [0.55, 0.34, 0.22, 0.10], 0.30, 52, strike=0.0008)
    hit = contact * 0.62 + body * 0.80 + wood * 0.55
    answer = K.mallet(f, 1.1, 53, ring=0.9, bright=0.6) + 0.35 * K.mallet(2 * f, 1.1, 54, ring=0.7, bright=0.4)
    p = room_pan(c["room"], 0.3) if c.get("room") else 0.0
    layers = [("ui", K.pan(hit * 0.52, p), 0.0), ("tone", K.pan(answer * 0.10, p), 0.0)]
    rel = c.get("release")
    if rel is None and hasattr(T, "RELEASE") and c["frame"] == getattr(T, "CLICK", None):
        rel = T.RELEASE - T.CLICK
    if rel:
        m = int(0.15 * SR)
        tt = np.arange(m) / SR
        up = np.zeros(m)
        k2 = K.felt(55, 2100.0, 6000.0, tau=0.0009, attack=0.0002, dur=0.02); up[: len(k2)] = k2 * 0.5
        up += np.sin(2 * np.pi * (215.0 * tt + 60.0 * 0.008 * (1 - np.exp(-tt / 0.008)))) * K.ar(m, 0.0006, 0.013) * 0.30
        up += S.modal([705.0, 1290.0, 2050.0], [0.016, 0.010, 0.006], [0.4, 0.3, 0.15], 0.15, 56, strike=0.0006) * 0.34
        layers.append(("ui", K.pan(up * 0.22, p), rel * F))
    return layers


def p_latch(c):
    """A brass latch letting go of a wooden door: the bolt leaves the keep, slides, meets its stop.
    Dry and close. The door panel speaks under both contacts."""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    gap = 0.036                                               # the bolt's travel, in seconds
    g = int(gap * SR)
    x = np.zeros(n)
    a = S.modal([1870.0, 3140.0, 4720.0, 6350.0], [0.020, 0.014, 0.009, 0.006], [0.50, 0.42, 0.28, 0.14], 0.2, 61, strike=0.0012)
    b = S.modal([1410.0, 2385.0, 3660.0, 5210.0], [0.026, 0.017, 0.010, 0.006], [0.46, 0.36, 0.20, 0.10], 0.2, 62, strike=0.0010)
    x[: len(a)] += a * 0.62
    x[g: g + len(b)] += b * 0.46
    slide = S.bp(K.noise(g + 256, 63), 900.0, 3400.0)[256:] * np.linspace(0.3, 1.0, g) ** 2 * np.hanning(2 * g)[:g] ** 0.3
    x[:g] += slide * 0.05
    panel = S.modal([168.0, 287.0, 452.0, 731.0], [0.075, 0.052, 0.032, 0.020], [0.85, 0.52, 0.30, 0.14], 0.45, 64, strike=0.0015)
    x[: len(panel)] += panel * 0.36
    x[g: g + len(panel)] += panel[: n - g] * 0.22
    x += np.sin(2 * np.pi * 92.0 * t) * K.ar(n, 0.002, 0.042) * 0.24                      # the door's weight coming off the frame
    spring = (np.sin(2 * np.pi * 2640.0 * t * (1 + 0.002 * np.sin(2 * np.pi * 31 * t))) + 0.6 * np.sin(2 * np.pi * 3990.0 * t)) * K.ar(n, 0.002, 0.07)
    x[g:] += spring[: n - g] * 0.014
    x = S.lp(x, 8500.0)
    return [("ui", K.pan(x * 0.44, 0.0), 0.0)]


def _door_speed(n):
    """How fast a sprung door moves: quick off the latch, then a long easing arrival. 0..1."""
    u = np.arange(n) / n
    v = (u / 0.17) * np.exp(1 - u / 0.17)
    return v * np.clip((1 - u) / 0.25, 0, 1) ** 0.7


def p_swing(c):
    """The door through air: a soft moved-air band that follows its speed, and the low turn of
    weight on a hinge. No creak."""
    dur = c["length"] * F + 0.35
    n = int(dur * SR)
    v = _door_speed(n)
    air = K.moving_band(K.noise(n, 71), 190.0 * (1 + 2.0 * v), octaves=1.5) * v ** 1.2
    hush = S.bp(K.noise(n, 72), 1400.0, 3600.0) * v ** 2 * 0.10
    turn = S.bp(K.noise(n + 4800, 73), 62.0, 150.0)[4800:] * v ** 0.8
    t = np.arange(n) / SR
    weight = np.sin(2 * np.pi * (64.0 - 7.0 * np.arange(n) / n) * t) * v ** 0.9
    path = 0.18 - 0.5 * K.smoothstep(np.cumsum(v) / v.sum())          # hinged on the left: the free edge swings away to the left
    return [("fx", K.pan((air + hush) * 0.20, path) + K.pan(turn * 0.15 + weight * 0.055, -0.1), 0.0)]


def p_warmth(c):
    """Warm light spilling out: the room's tone blooming. A soft, slightly detuned, breathing pad on
    the room's pitch and its fifth, rising over the cue's length and then staying as the room's tone."""
    f0 = room_hz(c["room"])
    rise = c["length"] * F
    dur = TOTAL - c["frame"] * F
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = np.clip(t / rise, 0, 1)
    level = K.smoothstep(u) ** 0.7 * (1 + 0.06 * np.sin(2 * np.pi * 0.13 * t - 1.2))          # breathing
    cutoff = 300.0 + 1500.0 * K.smoothstep(u) * (1 + 0.10 * np.sin(2 * np.pi * 0.13 * t - 0.6))  # the light opens the tone
    out = np.zeros((n, 2))
    r = S.rng(81)
    notes = [(f0, 1.0, 0.0), (f0 * 1.5, 0.72, 0.10), (f0 * 0.5, 0.26, 0.0), (f0 * 2.0, 0.22, 0.45)]   # root, fifth, octave below, octave above (late)
    for f, g, late in notes:
        gate = K.smoothstep((u - late) / max(1e-6, 1 - late)) if late else 1.0
        for cents, p in ((-6.0, -0.65), (0.8, 0.0), (5.2, 0.65)):
            ff = f * 2.0 ** (cents / 1200.0)
            drift = 0.5 * np.sin(2 * np.pi * r.uniform(0.07, 0.19) * t + r.uniform(0, 6.28))
            v = np.zeros(n)
            for h in range(1, 9):
                if ff * h > 5000:
                    break
                v += np.sin(2 * np.pi * ff * h * t + h * drift + r.uniform(0, 6.28)) / h ** 1.1 / np.sqrt(1 + (ff * h / cutoff) ** 4)
            out += K.pan(v * g * gate, p)
    return [("pad", out * level[:, None] * 0.115, 0.0)]


def p_dolly(c):
    """Travelling through the doorway: a low swell of air that opens out as the frame passes either
    side, over the fifth in the bass, which the landing resolves."""
    L = c["length"] * F
    n = int((L + 0.8) * SR)
    t = np.arange(n) / SR
    u = t / L
    e = np.sin(np.pi * np.clip(u, 0, 1) ** 1.25) ** 1.5 * np.clip((1.12 - u) / 0.12, 0, 1)
    centre = 150.0 * (1 + 1.7 * np.sin(np.pi * np.clip(u, 0, 1) ** 1.2) ** 2)
    mid = K.moving_band(K.noise(n, 91), centre, octaves=1.6)
    side = K.moving_band(K.noise(n, 92), centre * 1.4, octaves=1.6)
    width = 0.25 + 0.75 * np.exp(-((u - 0.58) / 0.20) ** 2)       # the doorway passing: the air opens to the sides
    air = np.stack([mid + side * width, mid - side * width], axis=1) * e[:, None] * 0.075
    bass = np.zeros(n)
    for name, g in zip(DOMINANT, (1.0, 0.42, 0.10)):
        f = K.hz(name)
        bass += g * np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.21 * t))
    be = K.smoothstep(u / 0.72) * K.smoothstep((1.04 - u) / 0.30)   # swells, then hands over to the landing
    return [("fx", air, 0.0), ("pad", K.wide(bass * be * 0.14, 0.0, 0.3, 9), 0.0)]


def p_land(c):
    """The camera settles in the room: a soft, deep, felt arrival. A low D, a felt thump, and the
    warm note of the room with the third of the chord heard for the first time."""
    f = room_hz(c["room"]) if c.get("room") else K.hz("D3")
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    fs = K.hz(LAND_SUB)
    sub = np.sin(2 * np.pi * (fs * t + fs * 0.55 * 0.024 * (1 - np.exp(-t / 0.024)))) * K.ar(n, 0.004, 0.42) * 0.55
    sub += np.sin(2 * np.pi * fs * 0.5 * t) * K.ar(n, 0.010, 0.75) * 0.40
    thump = np.zeros(n)
    k1 = S.lp(K.noise(4096, 95), 330.0)[: 4096] * K.ar(4096, 0.002, 0.020) * 4.0
    k2 = K.felt(96, 380.0, 1500.0, tau=0.007, attack=0.0012, dur=0.06)
    thump[: 4096] += k1 * 0.30; thump[: len(k2)] += k2 * 0.22
    hit = sub + thump
    chord = K.epiano(f, 4.5, 97, tau=2.0) * 0.50
    for name, g, p in zip(LAND_COLOUR, (0.30, 0.20), (-0.3, 0.3)):
        chord += K.epiano(K.hz(name), 4.5, 98 + int(p * 10), tau=1.7) * g * np.array([1 - p, 1 + p]) / 1.3
    return [("ui", K.pan(hit * 0.40, 0.0), 0.0), ("tone", chord * 0.13, 0.0)]


def p_write(c):
    """A line of text typed on the wall panel: a flurry of very quiet paper ticks at the picture's
    rate, one per glyph, gaps at the spaces, and a tiny pitched resolve as the line completes."""
    key = c.get("key", "")
    text = c.get("text") or _LINES.get(key) or ("x" * 36)
    rate = c.get("rate") or getattr(T, "PANEL_CHARS_PER_FRAME", 0.9)             # glyphs a frame
    seed = 500 + sum(ord(ch) for ch in key) * 7 + c["frame"]
    r = S.rng(seed)
    step = F / rate
    n = int((len(text) * step + 0.08) * SR)
    x = np.zeros(n)
    grains = [K.felt(seed + j, 1700.0 + 260 * j, 4300.0 + 420 * j, tau=0.0016 + 0.0003 * j, attack=0.0004, dur=0.016) for j in range(5)]
    start = True
    for i, ch in enumerate(text):
        if ch == " ":
            start = True
            continue
        if not start and r.random() < 0.10:
            continue                                                             # a glyph that makes no sound: breaks the machine rhythm
        ti = (i + (0.0 if i == 0 else r.uniform(-0.32, 0.32))) * step
        g = grains[int(r.integers(0, 5))] * (0.55 + 0.45 * r.random()) * (1.35 if start else 1.0)
        j = int(ti * SR)
        x[j: j + len(g)] += g[: n - j]
        start = False
    kind = "title" if key == "title" else key[:1]
    spec = WRITE_RESOLVE.get(kind, WRITE_RESOLVE["title"])
    if isinstance(spec, tuple):
        idx = int("".join(ch for ch in key if ch.isdigit()) or 0)
        spec = spec[idx % len(spec)]
    note = K.mallet(K.hz(spec), 0.7, seed + 9, ring=1.6, bright=0.5, soft=0.003)
    return [("ui", K.pan(x * 0.045, 0.22), 0.0), ("tone", K.pan(note * 0.019, 0.22), len(text) * step)]


PATCH = dict(air=p_air, tile=p_tile, enter=p_enter, hover=p_hover, press=p_press, latch=p_latch, swing=p_swing,
             warmth=p_warmth, dolly=p_dolly, land=p_land, write=p_write)


def hard_flags(cues):
    """A cue is hard when its kind has a real transient and no other hard cue sits in the SYNC_GUARD
    frames before it. Every transient cue starts on its frame by construction; this only decides
    which ones go to the stem that lib/review.sync_checks can resolve."""
    flags, last = {}, None
    for i in sorted(range(len(cues)), key=lambda j: (cues[j]["frame"], j)):
        c = cues[i]
        ok = c["kind"] in TRANSIENT and (last is None or c["frame"] - last >= SYNC_GUARD)
        flags[i] = ok
        if ok:
            last = c["frame"]
    return flags


def space_curve(n):
    """0 while the interface is a flat page, 1 once the door has opened: how much of the room is heard.
    It opens from the latch cue over the length of the swing."""
    latch = [c for c in T.CUES if c["kind"] == "latch"]
    if not latch:
        return np.zeros(n)
    f0 = latch[0]["frame"]
    swing = [c for c in T.CUES if c["kind"] == "swing" and c["frame"] >= f0]
    length = swing[0]["length"] if swing else T.BEAT
    return K.smoothstep((np.arange(n) / SR - f0 * F) / (length * F))


def build(first=0, last=LAST, mix="A", solo=None):
    """Render the built timeline and cut it to first..last. solo: index into T.CUES to render alone
    (same chain, same gains) for measuring a single cue."""
    if mix not in MIXES:
        raise ValueError("no mix %r: choose from %s" % (mix, ", ".join(sorted(MIXES))))
    P = MIXES[mix]
    m = S.Mix(TOTAL)
    for b in ("bed", "ui", "tone", "pad", "fx"):
        m.bus(b)
    stem = np.zeros((m.n, 2))
    head = np.ones(int(HEAD * SR))
    k = int(0.006 * SR)
    head[-k:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(k) / k)
    flags = hard_flags(T.CUES)
    placed = []
    for i, c in enumerate(T.CUES):
        kind = c["kind"]
        if kind not in PATCH:
            raise ValueError("no patch for cue kind %r at frame %d: add one to PATCH in sound.py" % (kind, c["frame"]))
        t = c["frame"] * F
        if solo is None or solo == i:
            for bus, clip, off in PATCH[kind](c):
                if bus == "ui":
                    clip = UI_KNEE * np.tanh(clip / UI_KNEE)
                clip = clip * K.db(P[bus] + P["master"])
                if bus == "ui" and P["soften"]:
                    clip = S.lp(clip, P["soften"])
                m.add(bus, clip, t + off)
                if flags[i] and off == 0.0:
                    j = int(round(t * SR)); h = min(len(head), len(clip), m.n - j)
                    stem[j: j + h] += clip[:h] * head[:h, None]
        placed.append(dict(c, seconds=round(t, 6), hard=bool(flags[i]), transient=kind in TRANSIENT))
    bed, ui, tone, pad, fx = (m.buses[b] for b in ("bed", "ui", "tone", "pad", "fx"))
    space = space_curve(m.n)[:, None]
    wet = K.convolve((ui * SEND["ui"] + tone * SEND["tone"] + fx * SEND["fx"]) * space + pad * SEND["pad"], K.room_ir()) * K.db(P["room"])
    # the bed and the pad give a little under the hits, so a transient reads without being turned up
    duck = 1.0 / (1.0 + 1.3 * K.smooth(np.abs(ui).max(axis=1), 0.09))
    pad = PAD_KNEE * np.tanh(pad / PAD_KNEE)       # the pad's peaks fold over softly: warmth, and room for the hits
    full = ui + tone + fx + wet + (bed + pad) * duck[:, None]
    a = int(round(first * F * SR)); b = int(round((last + 1) * F * SR))
    return full[a:b], stem[a:b], placed


def write_wav(path, x):
    y = np.clip(x, -1, 1)
    wavfile.write(path, SR, (y * (2 ** 31 - 1)).astype(np.int32))


def main(argv):
    args = list(argv)
    mix = "A"
    if "--mix" in args:
        i = args.index("--mix")
        mix = args[i + 1]
        del args[i: i + 2]
    if not args or len(args) not in (1, 3):
        raise SystemExit(__doc__)
    if mix not in MIXES:
        raise SystemExit("no mix %r: choose from %s" % (mix, ", ".join(sorted(MIXES))))
    out = args[0]
    first = int(args[1]) if len(args) == 3 else 0
    last = int(args[2]) if len(args) == 3 else LAST
    if not 0 <= first <= last <= LAST:
        raise SystemExit("frame range %d..%d is outside the built frames 0..%d" % (first, last, LAST))
    full, stem, placed = build(first, last, mix)
    full = S.fade(full, 0.02 if first else 0.0, 0.25)
    write_wav(out, full)
    write_wav(out.replace(".wav", ".transients.wav"), stem)
    json.dump(dict(first=first, last=last, fps=T.FPS, mix=mix, cues=placed), open(out.replace(".wav", ".cues.json"), "w"), indent=1)
    skipped = [c for c in placed if c["transient"] and not c["hard"]]
    if skipped:
        print("note: %d transient cues are within %d frames of another and are left out of the sync stem: %s"
              % (len(skipped), SYNC_GUARD, ", ".join("%s@%d" % (c["kind"], c["frame"]) for c in skipped)), file=sys.stderr)
    print("wrote", out, "%.2fs" % (len(full) / SR), "mix", mix)


if __name__ == "__main__":
    main(sys.argv[1:])
