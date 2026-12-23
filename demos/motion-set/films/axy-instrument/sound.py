"""Sound for the Axy Lusion object film. Every cue time comes from timeline.py, in frames.

Usage: python sound.py OUT.wav [first_frame last_frame]
Writes OUT.wav (48 kHz, 24-bit, stereo), OUT.transients.wav (only the hard-onset cues, for the
sync check) and OUT.cues.json (what was placed, where)."""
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
# D minor 9, low to high: one pitch per part as it seats, so the build plays a slow arpeggio
SCALE = [73.42, 110.0, 146.83, 174.61, 220.0, 261.63, 329.63, 440.0]
HARD = {"tick", "seat", "click", "impact", "sub", "glass"}     # cues with a transient the eye can check


def room(dur):
    """Room tone and a low drone: a dark space with air in it, never silent."""
    r = S.rng(11)
    n = int(dur * SR)
    air = S.lp(S.hp(r.standard_normal((n, 2)), 120.0), 900.0) * 0.012
    air += S.bp(r.standard_normal((n, 2)), 3000.0, 7000.0) * 0.0016
    t = np.arange(n) / SR
    drone = np.zeros(n)
    for f, g, lfo in [(36.71, 0.5, 0.07), (73.42, 0.28, 0.05), (110.0, 0.10, 0.11), (146.83, 0.05, 0.13)]:
        drone += g * np.sin(2 * np.pi * f * t + 0.6 * np.sin(2 * np.pi * lfo * t)) * (0.75 + 0.25 * np.sin(2 * np.pi * lfo * 0.5 * t + f))
    swell = 0.55 + 0.45 * np.clip(t / dur, 0, 1) ** 1.5
    return S.fade(air + S.stereo(drone * 0.06 * swell, 0.0, 0.6), 0.6, 1.2)


def sweep(length_f, seed=3, bright=1.0):
    """A softbox sliding past: air moved by a large surface, rising then easing off."""
    dur = length_f * F + 0.4
    r = S.rng(seed)
    n = int(dur * SR)
    x = r.standard_normal(n)
    y = S.swept_bp(x, 240.0, 2600.0 * bright, q=1.6)
    t = np.arange(n) / SR
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    shimmer = np.zeros(n)
    for k, f in enumerate([1174.7, 1760.0, 2349.3, 3520.0]):
        shimmer += np.sin(2 * np.pi * f * t + k) * (0.5 + 0.5 * np.sin(2 * np.pi * (0.7 + 0.31 * k) * t)) / (k + 2)
    out = y * e * 0.20 + shimmer * e ** 2 * 0.012 * bright
    pan = np.linspace(0.6, -0.5, n)
    th = (pan + 1) * np.pi / 4
    return np.stack([out * np.cos(th), out * np.sin(th)], axis=1)


def rack(length_f):
    """Focus pull: glass partials blooming in as the image resolves."""
    dur = length_f * F + 1.2
    t = S.secs(dur)
    e = np.clip(t / (length_f * F), 0, 1) ** 2.2 * np.exp(-np.clip(t - length_f * F, 0, None) / 0.5)
    x = np.zeros(len(t))
    for k, (f, g) in enumerate([(587.33, 1.0), (880.0, 0.7), (1318.5, 0.45), (1760.0, 0.3), (2637.0, 0.16)]):
        x += g * np.sin(2 * np.pi * f * t * (1 + 0.0015 * np.sin(2 * np.pi * (3.1 + k) * t)))
    return S.stereo(x * e * 0.035, 0.1, 1.0)


def tick(seed=1, pitch=1.0):
    """A small precise metal contact."""
    x = S.modal([2950 * pitch, 4410 * pitch, 6230 * pitch, 8900 * pitch], [0.035, 0.025, 0.018, 0.01], [0.6, 0.5, 0.35, 0.2], 0.25, seed)
    return x * 0.22


def seat(i):
    """A part seating: body thunk, contact click and a tuned ring from the brass."""
    f = SCALE[i % len(SCALE)]
    t = S.secs(0.5)
    thunk = np.sin(2 * np.pi * (f * 0.5 if f > 120 else f) * t * (1 + 0.5 * np.exp(-t / 0.012))) * np.exp(-t / 0.09) * 0.55
    click = tick(seed=20 + i, pitch=0.8 + 0.05 * i)
    ring = S.modal([f * 2, f * 2 * 2.76, f * 2 * 5.40, f * 2 * 8.93], [1.6, 0.9, 0.45, 0.25], [0.5, 0.22, 0.12, 0.06], 2.6, 40 + i)
    n = len(ring)
    out = ring * 0.16
    out[: len(thunk)] += thunk
    out[: len(click)] += click * 0.8
    return S.stereo(out, -0.35 + 0.1 * i, 0.5)


def whirr(length_f, turns, seed=5):
    """A fine thread turning: a ratchet of tiny contacts that slows as the part arrives."""
    dur = length_f * F
    n = int(dur * SR)
    r = S.rng(seed)
    out = np.zeros(n + int(0.05 * SR))
    if turns > 0:
        clicks = int(36 * turns) + 6
        for k in range(clicks):
            u = (k + 0.5) / clicks
            tt = dur * (1 - (1 - u) ** 1.9)            # bunched early, spreading out: it decelerates
            c = tick(seed=seed * 100 + k, pitch=1.5 + 0.3 * r.random())[: int(0.03 * SR)]
            i = int(tt * SR)
            out[i:i + len(c)] += c[: len(out) - i] * (0.10 + 0.08 * r.random())
    hiss = S.bp(r.standard_normal(len(out)), 1800.0, 5200.0) * 0.02
    t = np.arange(len(out)) / SR
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.8
    return S.stereo((out + hiss * e) * 0.8, 0.0, 0.4)


def iris(length_f):
    """Nine blades sliding over each other, closing."""
    dur = length_f * F
    r = S.rng(77)
    n = int(dur * SR)
    x = S.swept_bp(r.standard_normal(n), 5200.0, 1300.0, q=2.4)
    t = np.arange(n) / SR
    e = (np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7) * (0.6 + 0.4 * np.sin(2 * np.pi * 27 * t) ** 2)
    return S.stereo(x * e * 0.10, 0.0, 0.7)


def sub():
    t = S.secs(1.4)
    x = np.sin(2 * np.pi * 36.71 * t * (1 + 0.9 * np.exp(-t / 0.03))) * np.exp(-t / 0.42)
    x[: 96] *= np.linspace(0, 1, 96)
    return x * 0.6


def impact():
    """The finished object arriving: sub, a low brass-like chord and air."""
    t = S.secs(4.5)
    x = np.sin(2 * np.pi * 36.71 * t * (1 + 0.8 * np.exp(-t / 0.03))) * np.exp(-t / 0.7) * 0.6
    chord = np.zeros(len(t))
    for k, f in enumerate([73.42, 110.0, 146.83, 174.61, 220.0, 329.63]):
        for h in range(1, 7):
            chord += np.sin(2 * np.pi * f * h * t * (1 + 0.0009 * np.sin(2 * np.pi * (0.3 + 0.07 * k) * t + h))) / (h ** 1.7) / (k + 2)
    chord = S.lp(chord, 1800.0) * (1 - np.exp(-t / 0.06)) * np.exp(-t / 1.9) * 0.16
    r = S.rng(5)
    air = S.bp(r.standard_normal(len(t)), 900.0, 6000.0) * np.exp(-t / 0.18) * 0.05
    x[:96] *= np.linspace(0, 1, 96)
    return S.stereo(x, 0, 0) + S.stereo(chord, 0.0, 1.0) + S.stereo(air, 0.0, 1.0)


def glass():
    x = S.modal([1567.98, 2349.3, 4186.0, 5587.7, 7040.0], [1.3, 0.9, 0.5, 0.3, 0.2], [0.5, 0.4, 0.25, 0.14, 0.08], 2.2, 9)
    return S.stereo(x * 0.10, 0.3, 0.8)


def build(first=0, last=T.DURATION - 1):
    dur = T.DURATION * F
    m = S.Mix(dur + 2.0)
    placed = []
    seat_i = 0
    for c in T.CUES:
        t = c["frame"] * F
        k = c["kind"]
        if k == "room":
            m.add("bed", room(dur + 1.5), 0.0)
        elif k == "sweep":
            m.add("fx", sweep(c["length"], seed=3 + c["frame"]), t)
        elif k == "rack":
            m.add("fx", rack(c["length"]), t)
        elif k == "tick":
            m.add("hits", S.stereo(tick(seed=c["frame"]), 0.15, 0.3), t)
        elif k == "click":
            m.add("hits", S.stereo(tick(seed=c["frame"], pitch=0.7) * 1.3, 0.0, 0.3), t)
        elif k == "seat":
            m.add("hits", seat(seat_i), t); seat_i += 1
        elif k == "whirr":
            m.add("fx", whirr(c["length"], c.get("turns", 0.3), seed=c["frame"]), t)
        elif k == "iris":
            m.add("fx", iris(c["length"]), t)
        elif k == "sub":
            m.add("hits", S.stereo(sub()), t)
        elif k == "impact":
            m.add("hits", impact(), t)
        elif k == "glass":
            m.add("hits", glass(), t)
        else:
            raise ValueError("no patch for cue kind %r" % k)       # an unplaced cue is an error, never silence
        placed.append(dict(c, seconds=round(t, 6), hard=k in HARD))
    hits = m.bus("hits"); fx = m.bus("fx"); bed = m.bus("bed")
    # the bed ducks under hard hits (sidechain), so transients read without raising the peak level
    env = np.abs(hits).max(axis=1)
    k = int(0.12 * SR)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    duck = 1.0 / (1.0 + 6.0 * env)
    wet = S.reverb(hits * 0.9 + fx * 0.8, seconds=2.2, mix=0.22)
    full = wet + bed * duck[:, None]
    a = int(first * F * SR); b = int((last + 1) * F * SR)
    return full[a:b], hits[a:b], placed


def write_wav(path, x):
    y = np.clip(x, -1, 1)
    wavfile.write(path, SR, (y * (2 ** 31 - 1)).astype(np.int32))


if __name__ == "__main__":
    out = sys.argv[1]
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    last = int(sys.argv[3]) if len(sys.argv) > 3 else T.DURATION - 1
    full, hits, placed = build(first, last)
    full = S.fade(full, 0.02 if first else 0.0, 0.25)
    write_wav(out, full)
    write_wav(out.replace(".wav", ".transients.wav"), hits)
    json.dump(dict(first=first, last=last, fps=T.FPS, cues=placed), open(out.replace(".wav", ".cues.json"), "w"), indent=1)
    print("wrote", out, "%.2fs" % (len(full) / SR))
