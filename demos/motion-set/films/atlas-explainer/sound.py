"""Sound for the News Atlas explainer. Synthesised here; every cue time comes from timeline.py and
every data-bearing sound is computed from data/fixture.json by the rules below.

Usage: python sound.py OUT.wav [first_frame last_frame] [--mix A|B|C]
Writes OUT.wav (48 kHz, stereo), OUT.transients.wav (the hard onsets only, for the sync check) and
OUT.cues.json (what was placed, where, and the data behind each data-bearing sound).

The rules (sonification)
  The day    One pulse for each hour of the day (half a beat apart). The world is cut into six bands of
             60 degrees of longitude. Each band has its own fixed note (low in the west, high in the east)
             and its own place between the loudspeakers (west on the left, east on the right). In each hour
             a band sounds at a level in proportion to the square root of the events placed in that band in
             that hour, relative to the busiest band-hour of the day. A band with no events is silent.
             So you hear where the day was busiest, and when.
  The lines  Each of the eight story lines has one note, fixed by its count: the eight are spread over a
             scale, the more events the lower the note. The note sounds when the line is drawn, and
             again when the line lands as a bar, where it lasts in proportion to the count
             (the busiest lasts 1.6 seconds). A line keeps its note, as it keeps its colour.
Everything else (room tone, pen, air of the unrolling, the closing chord) is atmosphere, not data.
"""
import json, os, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
sys.path.insert(0, HERE)
import synth as S          # noqa: E402
import timeline as T       # noqa: E402

SR = S.SR
F = 1.0 / T.FPS
FX = T.FIXTURE
HARD = {"hour", "rest", "land"}
D = 146.83                                                      # D3
PENTA = [0, 3, 5, 7, 10]                                        # D minor pentatonic, in semitones


def note(k):
    """k-th step of the D minor pentatonic above D3."""
    return D * 2 ** ((PENTA[k % 5] + 12 * (k // 5)) / 12.0)


BAND_NOTE = [note(k) for k in range(6)]                         # west to east: D3 F3 G3 A3 C4 D4
BAND_PAN = [-0.8, -0.48, -0.16, 0.16, 0.48, 0.8]


def band_hours():
    """events placed in each of six 60-degree longitude bands in each UTC hour: shape (24, 6)."""
    m = np.zeros((24, 6))
    for lon, lat, n, by_step in FX["cells"]:
        b = min(5, int((lon + 180.0) // 60.0))
        for s, c in by_step:
            m[s // 4, b] += c
    return m


BANDS = band_hours()
# story lines: fewer events = higher note. Rank is used only to pick the note; the count sets the rank.
_order = sorted(range(len(FX["links"])), key=lambda i: -FX["links"][i]["n"])
LINK_NOTE = {FX["links"][i]["id"]: note(r + 1) * 2 for r, i in enumerate(_order)}
_nmax = max(l["n"] for l in FX["links"])


def mallet(f, dur, seed, bright=1.0):
    """A struck wooden bar with a soft felt head: warm, a clear onset, no metal."""
    x = S.modal([f, f * 3.93, f * 9.2, f * 2.0], [dur * 0.55, dur * 0.12, dur * 0.05, dur * 0.3], [1.0, 0.22 * bright, 0.07 * bright, 0.12], dur, seed, strike=0.0015)
    return S.fade(x, 0.0, 0.03)


def bowed(f, dur, seed):
    """A held, slightly breathing tone for a line being drawn."""
    t = S.secs(dur + 0.6)
    x = np.zeros(len(t))
    for h, g in ((1, 1.0), (2, 0.42), (3, 0.2), (4, 0.09), (5, 0.05)):
        x += g * np.sin(2 * np.pi * f * h * t * (1 + 0.0012 * np.sin(2 * np.pi * (4.3 + 0.2 * h) * t + seed)))
    e = np.clip(t / (dur * 0.6), 0, 1) ** 1.4 * np.exp(-np.clip(t - dur, 0, None) / 0.22)
    r = S.rng(seed)
    air = S.bp(r.standard_normal(len(t)), f * 2, f * 6) * 0.05
    return (S.lp(x, 2400.0) * 0.22 + air) * e


def room(dur, warm=1.0):
    r = S.rng(31)
    n = int(dur * SR)
    air = S.lp(S.hp(r.standard_normal((n, 2)), 150.0), 1100.0) * 0.010
    t = np.arange(n) / SR
    drone = np.zeros(n)
    for f, g, lfo in [(D / 4, 0.5, 0.06), (D / 2, 0.34, 0.05), (D * 0.75, 0.10, 0.09), (D, 0.06, 0.12)]:
        drone += g * np.sin(2 * np.pi * f * t + 0.5 * np.sin(2 * np.pi * lfo * t)) * (0.78 + 0.22 * np.sin(2 * np.pi * lfo * 0.6 * t + f))
    return S.fade(air + S.stereo(drone * 0.05 * warm, 0.0, 0.6), 0.5, 1.5)


def engrave(length_f):
    """A fine point drawing on a plate: thin scratch in short strokes."""
    dur = length_f * F
    n = int(dur * SR)
    r = S.rng(5)
    x = S.bp(r.standard_normal(n), 2600.0, 7800.0)
    t = np.arange(n) / SR
    strokes = (0.5 + 0.5 * np.sin(2 * np.pi * 7.5 * t - 1.2)) ** 3
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.6
    pan = np.linspace(-0.2, 0.5, n); th = (pan + 1) * np.pi / 4
    y = x * strokes * e * 0.05
    return np.stack([y * np.cos(th), y * np.sin(th)], 1)


def unroll(length_f):
    """The globe opening: a broad breath of air that widens, with a slow rise underneath."""
    dur = length_f * F + 0.5
    n = int(dur * SR)
    r = S.rng(9)
    y = S.swept_bp(r.standard_normal(n), 320.0, 1500.0, q=1.2)
    t = np.arange(n) / SR
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.3
    tone = np.zeros(n)
    for k, f in enumerate([D / 2, D * 0.75, D, D * 1.5]):
        tone += np.sin(2 * np.pi * f * t * (1 + 0.02 * np.clip(t / dur, 0, 1))) / (k + 1.5)
    L = y * e * 0.11 + tone * e ** 2 * 0.035
    wide = np.clip(t / dur, 0, 1)
    return np.stack([L * (0.7 + 0.3 * wide), np.roll(L, int(0.011 * SR)) * (0.7 + 0.3 * wide)], 1)


def rest():
    t = S.secs(0.9)
    x = np.sin(2 * np.pi * (D / 4) * t * (1 + 0.6 * np.exp(-t / 0.02))) * np.exp(-t / 0.22)
    x[:64] *= np.linspace(0, 1, 64)
    return x * 0.5


def close():
    t = S.secs(5.0)
    x = np.zeros(len(t))
    for k, f in enumerate([D / 2, D * 0.75, D, D * 2 ** (3 / 12), D * 1.5, D * 2 ** (14 / 12)]):
        for h in range(1, 6):
            x += np.sin(2 * np.pi * f * h * t * (1 + 0.0008 * np.sin(2 * np.pi * (0.31 + 0.05 * k) * t + h))) / (h ** 1.8) / (k + 2)
    x = S.lp(x, 1500.0) * (1 - np.exp(-t / 0.5)) * np.exp(-np.clip(t - 2.2, 0, None) / 1.1) * 0.20
    return S.stereo(x, 0.0, 1.0)


MIXES = {
    # tones: data-bearing notes; fx: pen and air; bed: room and drone; verb: reverb send
    "A": dict(tones=1.0, fx=1.0, bed=1.0, verb=0.22, bright=1.0, label="balanced: data notes forward, room and air behind"),
    "B": dict(tones=1.15, fx=0.35, bed=0.55, verb=0.10, bright=1.25, label="dry and close: almost only the data notes"),
    "C": dict(tones=0.85, fx=1.25, bed=1.6, verb=0.36, bright=0.75, label="warm and roomy: more drone, air and reverb"),
}


def build(first=0, last=T.DURATION - 1, mix="A"):
    M = MIXES[mix]
    dur = T.DURATION * F
    m = S.Mix(dur + 3.0)
    placed = []
    bmax = BANDS.max()
    for c in T.CUES:
        t = c["frame"] * F
        k = c["kind"]
        info = {}
        if k == "room":
            m.add("bed", room(dur + 2.5), 0.0)
        elif k == "engrave":
            m.add("fx", engrave(c["length"]), t)
        elif k == "hour":
            h = c["hour"]
            levels = np.sqrt(BANDS[h] / bmax)
            for b in range(6):
                if BANDS[h, b] <= 0:
                    continue
                x = mallet(BAND_NOTE[b], 0.9, 100 + h * 6 + b, M["bright"]) * 0.30 * levels[b]
                m.add("tones", S.stereo(x, BAND_PAN[b], 0.2), t)
                m.add("hits", S.stereo(x[: int(0.05 * SR)] * np.linspace(1, 0, int(0.05 * SR)), BAND_PAN[b]), t)
            info = dict(band_events=[int(v) for v in BANDS[h]], band_level=[round(float(v), 4) for v in levels])
        elif k == "line":
            l = FX["links"][c["link"]]
            x = bowed(LINK_NOTE[l["id"]], c["length"] * F, 40 + c["link"]) * (0.45 + 0.55 * l["n"] / _nmax)
            m.add("tones", S.stereo(x, -0.25 + 0.07 * c["link"], 0.5), t)
            info = dict(link=l["id"], hz=round(LINK_NOTE[l["id"]], 2), events=l["n"])
        elif k == "lift":
            x = mallet(LINK_NOTE[FX["links"][c["link"]]["id"]] * 2, 0.18, 70 + c["link"], 0.6) * 0.05
            m.add("tones", S.stereo(x, 0.3, 0.2), t)
        elif k == "land":
            l = FX["links"][c["link"]]
            d = 1.6 * l["n"] / _nmax
            x = mallet(LINK_NOTE[l["id"]], max(d, 0.25), 80 + c["link"], M["bright"]) * 0.34
            m.add("tones", S.stereo(x, -0.2 + 0.05 * c["link"], 0.3), t)
            m.add("hits", S.stereo(x[: int(0.05 * SR)] * np.linspace(1, 0, int(0.05 * SR)), 0.0), t)
            info = dict(link=l["id"], hz=round(LINK_NOTE[l["id"]], 2), events=l["n"], seconds_long=round(d, 3))
        elif k == "unroll":
            m.add("fx", unroll(c["length"]), t)
        elif k == "rest":
            x = S.stereo(rest())
            m.add("tones", x * 0.8, t); m.add("hits", x[: int(0.06 * SR)], t)
        elif k == "close":
            m.add("bed", close(), t)
        else:
            raise ValueError("no patch for cue kind %r" % k)       # an unplaced cue is an error, never silence
        placed.append(dict(c, seconds=round(t, 6), hard=k in HARD, **info))
    tones = m.bus("tones"); fx = m.bus("fx"); bed = m.bus("bed"); hits = m.bus("hits")
    wet = S.reverb(tones * M["tones"] + fx * M["fx"] * 0.9, seconds=1.9, mix=M["verb"], bright=5200.0)
    full = wet + bed * M["bed"]
    a = int(first * F * SR); b = int((last + 1) * F * SR)
    return full[a:b], hits[a:b], placed


def write_wav(path, x):
    wavfile.write(path, SR, (np.clip(x, -1, 1) * (2 ** 31 - 1)).astype(np.int32))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    mix = sys.argv[sys.argv.index("--mix") + 1] if "--mix" in sys.argv else "A"
    args = [a for a in args if a != mix or a.endswith(".wav")]
    out = args[0]
    first = int(args[1]) if len(args) > 1 else 0
    last = int(args[2]) if len(args) > 2 else T.DURATION - 1
    full, hits, placed = build(first, last, mix)
    full = S.fade(full, 0.02 if first else 0.0, 0.25)
    write_wav(out, full)
    write_wav(out.replace(".wav", ".transients.wav"), hits)
    json.dump(dict(first=first, last=last, fps=T.FPS, mix=mix, mix_label=MIXES[mix]["label"], cues=placed),
              open(out.replace(".wav", ".cues.json"), "w"), indent=1)
    print("wrote", out, "%.2fs" % (len(full) / SR), "mix", mix)
