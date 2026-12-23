"""Sound for the ink titles. Every cue time comes from timeline.py, in frames; nothing is sampled.

Usage: python sound.py OUT.wav [first_frame last_frame] [--mix A|B|C]
Writes OUT.wav (48 kHz, 32-bit, stereo), OUT.transients.wav (only the hard-onset cues, dry, for
the sync check) and OUT.cues.json (what was placed, where).

The idea: the sound says how big the place is. Inside the corridor every footfall comes back as a
row of echoes. Outside, the air opens and something very large answers from far away. When the
picture becomes a page the space collapses to a dry room: pencil and paper, close. When the border
runs out and becomes the horizon, the space opens wider than it has been.

Three mixes of the same cues: A is the score (bells, pad, horns), B is the place alone (no music),
C is A with a slow pulse on the beat."""
import json, os, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
sys.path.insert(0, HERE)
import synth as S          # noqa: E402
import timeline as T       # noqa: E402

SR = S.SR
F = 1.0 / T.FPS
BEAT = T.BEAT * F
D = dict(D1=36.71, A1=55.0, D2=73.42, A2=110.0, D3=146.83, F3=174.61, A3=220.0, C4=261.63, D4=293.66, E4=329.63, F4=349.23,
         A4=440.0, C5=523.25, D5=587.33, E5=659.26, F5=698.46, A5=880.0, D6=1174.66)
HARD_STEP_UNTIL = 240


def auto(n, pts):
    """Automation curve over n samples from (frame, value) points."""
    t = np.arange(n) / SR / F
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])


def noise(n, seed, ch=2):
    return S.rng(seed).standard_normal((n, ch) if ch > 1 else n)


def air(dur, seed, lo, hi, gust=0.11):
    n = int(dur * SR)
    x = S.bp(noise(n, seed), lo, hi)
    t = np.arange(n) / SR
    r = S.rng(seed + 1)
    g = np.ones(n)
    for k in range(5):
        g += 0.22 * np.sin(2 * np.pi * gust * (0.6 + 0.55 * k) * t + r.uniform(0, 6.28))
    return x * np.clip(g, 0.15, None)[:, None] / np.abs(x).max()


def tone(f, dur, partials=((1, 1.0),), detune=0.0, seed=0):
    t = S.secs(dur)
    r = S.rng(seed)
    out = np.zeros((len(t), 2))
    for h, g in partials:
        for c, dt in ((0, -detune), (1, detune)):
            out[:, c] += g * np.sin(2 * np.pi * (f * h + dt * h) * t + r.uniform(0, 6.28))
    return out


def drone(dur):
    n = int(dur * SR)
    # the bed is carried by its second to sixth harmonics, so it is still there on a small speaker;
    # the fundamentals are kept low for weight on a large one
    x = (tone(D["D1"], dur, ((1, 0.42), (2, 0.5), (3, 0.34), (4, 0.3), (6, 0.16), (8, 0.07)), 0.07, 1)
         + tone(D["A1"], dur, ((1, 0.2), (2, 0.26), (4, 0.16), (6, 0.06)), 0.11, 2)
         + tone(D["D2"], dur, ((1, 0.3), (2, 0.2), (3, 0.14), (5, 0.06)), 0.19, 3))
    t = np.arange(n) / SR
    x *= (0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * t))[:, None]
    return x[:n] * 0.16


def step(n, close=True):
    """A boot on a stone floor. close: dry and present; otherwise small."""
    r = S.rng(900 + n)
    t = S.secs(0.16)
    f0 = 82.0 * (1 + 0.06 * (n % 2)) * (1 + 0.03 * r.uniform(-1, 1))
    thump = np.sin(2 * np.pi * f0 * t * (1 + 0.8 * np.exp(-t / 0.012))) * np.exp(-t / 0.045)
    k = int(0.012 * SR)
    click = S.bp(r.standard_normal(len(t)), 1400.0, 5200.0) * np.exp(-t / 0.006) * 0.9
    scuff = S.bp(r.standard_normal(len(t)), 700.0, 2600.0) * np.exp(-((t - 0.035) / 0.022) ** 2) * 0.22
    knock = np.sin(2 * np.pi * 410.0 * (1 + 0.05 * (n % 2)) * t) * np.exp(-t / 0.014) * 0.55      # the heel: the part a phone can play
    x = thump * 0.6 + click * 1.5 + scuff * 1.4 + knock
    x[:24] *= np.linspace(0, 1, 24)
    return S.stereo(x * 0.8, 0.12 * (1 if n % 2 else -1), 0.2)


def nib(soft=False, seed=1):
    """The pen touching down and scratching a short line."""
    r = S.rng(300 + seed)
    t = S.secs(0.13)
    scratch = S.bp(r.standard_normal(len(t)), 2400.0, 7500.0) * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 71 * t + 1))) * np.exp(-t / 0.05)
    tick = S.modal([2100, 3300, 5200], [0.02, 0.014, 0.008], [0.5, 0.4, 0.3], 0.13, 310 + seed)[: len(t)]
    x = scratch * 0.3 + tick * 0.5
    x[:16] *= np.linspace(0, 1, 16)
    return S.stereo(x * (0.28 if soft else 0.5), 0.0, 0.2)


def cut():
    t = S.secs(1.6)
    sub = np.sin(2 * np.pi * 41.2 * t * (1 + 0.7 * np.exp(-t / 0.03))) * np.exp(-t / 0.5) * 0.7
    sub[:48] *= np.linspace(0, 1, 48)
    whoosh = S.bp(noise(len(t), 41), 300.0, 5000.0) * (np.exp(-t / 0.5) * (1 - np.exp(-t / 0.004)))[:, None] * 0.12
    return S.stereo(sub) + whoosh


def pad(notes, dur, attack, release, bright=1400.0, seed=0, shimmer=0.0):
    t = S.secs(dur)
    x = np.zeros((len(t), 2))
    for i, nme in enumerate(notes):
        x += tone(D[nme], dur, [(h, 1.0 / h ** 1.5) for h in range(1, 7)], 0.12 + 0.05 * i, seed + i) / (1 + 0.35 * i)
    x = S.lp(x, bright)
    e = np.clip(t / attack, 0, 1) ** 1.6 * np.clip((dur - t) / release, 0, 1) ** 1.2
    return x * e[:, None] * 0.11


def horn(low=False):
    """Something very large, far off: two low voices a fifth apart, slow to speak, slower to stop."""
    f = D["A1"] if low else D["D2"]
    dur = 5.2
    t = S.secs(dur)
    x = np.zeros(len(t))
    bend = 1 - 0.018 * np.clip((t - 2.6) / 2.0, 0, 1) ** 2
    ph = 2 * np.pi * np.cumsum(f * bend) / SR
    for h in range(1, 12):
        bloom = np.clip(t / (0.35 + 0.16 * h), 0, 1)
        x += np.sin(h * ph + 0.3 * h) / h ** 1.15 * bloom
    v2 = np.zeros(len(t))
    for h in range(1, 8):
        v2 += np.sin(1.5 * h * ph + h) / h ** 1.3 * np.clip((t - 0.9) / (0.5 + 0.1 * h), 0, 1)
    x = S.lp(x + 0.55 * v2, 620.0 if low else 760.0)
    e = np.clip(t / 0.5, 0, 1) ** 1.3 * np.clip((dur - t) / 2.2, 0, 1) ** 1.6
    return S.stereo(x * e * 0.16, -0.25 if not low else 0.2, 1.0)


def paper():
    t = S.secs(0.5)
    sw = S.bp(noise(len(t), 61), 900.0, 6000.0) * (np.exp(-((t - 0.11) / 0.07) ** 2))[:, None] * 0.16
    th = np.sin(2 * np.pi * 120 * t) * np.exp(-((t - 0.0) / 0.03)) * 0.3
    th[:32] *= np.linspace(0, 1, 32)
    return sw + S.stereo(th)


def scratch(dur, seed, rise=True, lo=1800.0, hi=6500.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    r = S.rng(seed)
    g = S.lp(np.abs(r.standard_normal(n)), 90.0); g /= g.max()
    x = S.bp(r.standard_normal(n), lo, hi) * (0.35 + 0.65 * g)
    e = (t / dur) ** 1.5 if rise else np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.6
    return x * e


def line_onset():
    """The pen leaves: one hard tick with a low knock under it."""
    x = S.modal([3100, 4700, 6200, 9100], [0.05, 0.035, 0.02, 0.012], [0.6, 0.5, 0.35, 0.2], 0.3, 71)
    t = S.secs(0.3)
    x = x[: len(t)] * 0.45 + np.sin(2 * np.pi * 110 * t * (1 + 0.5 * np.exp(-t / 0.01))) * np.exp(-t / 0.06) * 0.6
    return S.stereo(x, 0.0, 0.1)


def run(length_f):
    """The line travelling: pen noise that slides outward to both sides, and a note drawn with it."""
    dur = length_f * F + 2.4
    n = int(dur * SR)
    t = np.arange(n) / SR
    tr = length_f * F
    s = scratch(dur, 73, rise=False, lo=1500.0, hi=7000.0) * np.clip(1 - (t - tr) / 0.25, 0, 1) * np.clip(t / 0.03, 0, 1)
    spread = np.clip(t / tr, 0, 1)                        # centre to hard left and hard right
    L = s * (0.5 + 0.5 * spread); R = S.bp(S.rng(74).standard_normal(n), 1500.0, 7000.0) * np.abs(s) / (np.abs(s).max() + 1e-9) * 0.0 + s[::-1] * 0
    s2 = scratch(dur, 75, rise=False, lo=1500.0, hi=7000.0) * np.clip(1 - (t - tr) / 0.25, 0, 1) * np.clip(t / 0.03, 0, 1)
    R = s2 * (0.5 + 0.5 * spread)
    mid = (s + s2) * 0.5 * (1 - spread)
    out = np.stack([L * spread + mid, R * spread + mid], 1) * 0.16
    note = tone(D["A4"], dur, ((1, 1.0), (2, 0.25), (3, 0.08)), 0.4, 76) + 0.6 * tone(D["D5"], dur, ((1, 1.0), (2, 0.2)), 0.5, 77)
    e = np.clip(t / tr, 0, 1) ** 1.4 * np.exp(-np.clip(t - tr, 0, None) / 0.9)
    return out + note[:n] * e[:, None] * 0.035


def fall(length_f):
    """The page falling away below us: a long descending breath and a rising floor."""
    dur = length_f * F
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 620.0 * 2 ** (-2.6 * (t / dur) ** 0.8)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.4 * np.sin(2.01 * ph)) * np.sin(np.pi * t / dur) ** 1.2 * 0.035
    w = S.bp(noise(n, 81), 200.0, 3200.0) * (np.sin(np.pi * (t / dur) ** 1.6) ** 2)[:, None] * 0.07
    sub = np.sin(2 * np.pi * D["D1"] * t) * (t / dur) ** 2 * 0.18
    return S.stereo(x, 0.0, 0.8) + w + S.stereo(sub)


def letter(n, total=15):
    """A letter set down whole: a small stamped knock, each a little firmer than the last."""
    t = S.secs(0.11)
    f = 150.0 * 2 ** (n / 36.0)
    x = np.sin(2 * np.pi * f * t * (1 + 0.6 * np.exp(-t / 0.008))) * np.exp(-t / 0.03)
    x += S.bp(S.rng(500 + n).standard_normal(len(t)), 1800.0, 5600.0) * np.exp(-t / 0.005) * 0.5
    x[:16] *= np.linspace(0, 1, 16)
    return S.stereo(x * (0.2 + 0.25 * n / total), -0.5 + n / total, 0.1)


def impact():
    t = S.secs(6.0)
    boom = np.sin(2 * np.pi * D["D1"] * t * (1 + 1.1 * np.exp(-t / 0.035))) * np.exp(-t / 0.9) * 0.85
    boom[:48] *= np.linspace(0, 1, 48)
    crash = S.lp(noise(len(t), 91), 3600.0) * (np.exp(-t / 0.55))[:, None] * 0.10
    clang = S.modal([D["D3"], D["D3"] * 2.76, D["D3"] * 5.4, D["D3"] * 8.93, D["A3"] * 2.0], [3.2, 2.2, 1.2, 0.6, 2.6], [0.5, 0.25, 0.12, 0.06, 0.2], 6.0, 92)
    return S.stereo(boom) + crash + S.stereo(clang * 0.16, 0.0, 0.9)


def bell(note, g=1.0, seed=0):
    f = D[note]
    x = S.modal([f, f * 2.0, f * 2.76, f * 5.4], [2.4, 1.3, 0.9, 0.35], [0.6, 0.12, 0.2, 0.06], 3.2, 600 + seed, strike=0.0008)
    return S.stereo(x * 0.085 * g, 0.3 * np.sin(seed * 1.7), 0.7)


def pulse(g=1.0):
    t = S.secs(0.5)
    x = np.sin(2 * np.pi * 49.0 * t * (1 + 0.9 * np.exp(-t / 0.02))) * np.exp(-t / 0.16)
    x[:48] *= np.linspace(0, 1, 48)
    return S.stereo(x * 0.42 * g)


# bells: (bar, beat, note), bars and beats from 1. Nothing during the page (bar 6): that bar is dry.
MOTIF = [(1, 1, "D4"), (1, 3, "A4"), (2, 1, "D4"), (2, 3, "C5"), (3, 1, "D4"), (3, 2, "A4"), (3, 3, "F5"), (4, 1, "E4"), (4, 3, "A4"),
         (4, 4, "D5"), (5, 1, "D4"), (5, 2, "A4"), (5, 3, "E5"), (8, 1, "D5"), (8, 2, "A5"), (8, 3, "E5"), (8, 4, "A5"), (9, 2, "D6"), (9, 3, "A5")]


def echoes(x, n, delay, decay, darken=0.72):
    """A row of discrete returns: the far end of a long room answering."""
    out = np.zeros((len(x) + int(n * delay * SR) + 1, 2))
    out[: len(x)] += x
    y = x
    for k in range(1, n + 1):
        y = S.lp(y, 5200.0 * darken ** k) * decay
        i = int(k * delay * SR)
        out[i:i + len(y)] += y[:, ::-1] if k % 2 else y
    return out


def build(first=0, last=T.DURATION - 1, mix="A"):
    dur = T.DURATION * F
    N = int(round(dur * SR))
    m = S.Mix(dur + 8.0)
    placed = []
    for c in T.CUES:
        t = c["frame"] * F
        k = c["kind"]
        hard = False
        if k == "air":
            n = m.n
            m.add("air_in", air(dur + 8, 11, 160.0, 1400.0) * 0.05, 0.0)       # the corridor: a boxed, mid hum of wind
            m.add("air_out", air(dur + 8, 12, 60.0, 5200.0, gust=0.07) * 0.09, 0.0)   # outside: wide, with a floor to it
            m.add("air_page", air(dur + 8, 13, 300.0, 2400.0) * 0.012, 0.0)    # the room the page is in
        elif k == "drone":
            m.add("drone", drone(dur + 8), 0.0)
        elif k == "step":
            close = c["shot"] == "corridor"
            g = float(np.interp(c["frame"], [0, 150, 160, 200, 300, 380], [1.0, 0.8, 0.55, 0.32, 0.08, 0.0]))
            if g > 0:
                hard = c["frame"] < HARD_STEP_UNTIL
                s = step(c["n"], close) * g
                m.add("steps_in" if close else "steps_out", s, t)
                if hard:
                    m.add("hits", s, t)
        elif k == "nib":
            hard = not c.get("soft")
            s = nib(c.get("soft", False), seed=c["frame"])
            m.add("fx_in" if c["frame"] < 160 else "fx_out", s, t)
            if hard:
                m.add("hits", s, t)
        elif k == "cut":
            hard = True
            s = cut()
            m.add("fx_out", s, t); m.add("hits", s[: int(0.2 * SR)], t)
        elif k == "swell":
            L = c["length"] * F
            m.add("music", pad(["D2", "A2", "D3", "F3", "A3"], L + 1.0, L * 0.9, 1.0, bright=900.0, seed=20), t)
        elif k == "horn":
            m.add("horn", horn(c.get("low", False)), t)
        elif k == "paper":
            m.add("dry", paper(), t)
        elif k == "draw":
            m.add("dry", S.stereo(scratch(c["length"] * F, 66) * 0.12, 0.0, 0.3), t)
        elif k == "line":
            hard = True
            s = line_onset()
            m.add("fx_world", s, t); m.add("hits", s, t)
        elif k == "run":
            m.add("fx_world", run(c["length"]), t)
        elif k == "fall":
            m.add("fx_world", fall(c["length"]), t)
        elif k == "letter":
            hard = c["n"] == 0
            s = letter(c["n"])
            m.add("fx_world", s, t)
            if hard:
                m.add("hits", s, t)
        elif k == "impact":
            hard = True
            s = impact()
            m.add("impact", s, t); m.add("hits", s[: int(0.25 * SR)], t)
        elif k == "chord":
            L = c["length"] * F
            m.add("music", pad(["D2", "A2", "D3", "F3", "A3", "E4"], L + 5.0, 0.25, 4.5, bright=1700.0, seed=40) * 1.5, t)
        else:
            raise ValueError("no patch for cue kind %r" % k)       # an unplaced cue is an error, never silence
        placed.append(dict(c, seconds=round(t, 6), hard=hard))
    for i, (bar, beat, note) in enumerate(MOTIF):
        fr = (bar - 1) * T.BAR + (beat - 1) * T.BEAT
        m.add("bells", bell(note, 1.0 if bar < 8 else 1.25, i), fr * F)
        placed.append(dict(frame=fr, kind="bell", note=note, seconds=round(fr * F, 6), hard=False))
    for fr in range(160, T.DURATION, T.BEAT):
        if 400 <= fr < 480:
            continue
        g = float(np.interp(fr, [160, 400, 480, 640, 700], [0.35, 0.8, 0.6, 1.0, 0.7]))
        m.add("pulse", pulse(g), fr * F)
        if 520 <= fr < 640:
            m.add("pulse", pulse(g * 0.5), (fr + T.BEAT // 2) * F)

    n = m.n
    B = m.bus
    # --- the spaces. Each zone has its own room; the zone envelopes switch them with the picture.
    z_in = auto(n, [(0, 1), (158, 1), (160, 0)])
    z_out = auto(n, [(158, 0), (160, 1), (399, 1), (400.5, 0)])
    z_page = auto(n, [(399, 0), (400.5, 1), (480, 1), (492, 0)])
    z_world = auto(n, [(478, 0), (480, 0.25), (520, 0.6), (604, 1.0), (720, 1.0)])
    corridor = echoes(B("steps_in") + B("fx_in") * 0.6, 5, BEAT / 2, 0.5)[:n]
    corridor = S.reverb(corridor, seconds=3.2, mix=0.3, seed=7, bright=3800.0, pre=0.03)
    outside = S.reverb(echoes(B("steps_out") + B("fx_out"), 2, BEAT, 0.3)[:n], seconds=6.5, mix=0.45, seed=8, bright=3000.0, pre=0.09)
    hornv = S.reverb(echoes(B("horn"), 2, BEAT * 2, 0.4, darken=0.6)[:n], seconds=8.0, mix=0.55, seed=9, bright=1600.0, pre=0.14)
    world = S.reverb(B("fx_world"), seconds=7.5, mix=0.4, seed=10, bright=4200.0, pre=0.06)
    imp = S.reverb(B("impact"), seconds=9.0, mix=0.4, seed=11, bright=2600.0, pre=0.05)
    bells = S.reverb(B("bells"), seconds=6.0, mix=0.5, seed=12, bright=5000.0, pre=0.05)
    music = S.reverb(B("music"), seconds=5.0, mix=0.3, seed=13, bright=2400.0)
    dr = B("drone") * auto(n, [(0, 0.45), (150, 0.55), (160, 0.8), (380, 1.0), (399, 1.0), (400.5, 0.0), (480, 0.0), (520, 0.5), (640, 1.15), (720, 1.0)])[:, None]
    gate = (1.0 - z_page * 0.97)[:, None]              # when it becomes a page the big rooms shut
    place = (corridor * z_in[:, None] + B("air_in") * z_in[:, None]
             + (outside + B("air_out")) * z_out[:, None]
             + (B("dry") + B("air_page")) * z_page[:, None]
             + B("air_out") * (z_world * 1.25)[:, None] + world + imp
             + hornv * gate + dr)
    score = bells * gate + music * gate
    if mix == "A":
        full = place + score
    elif mix == "B":
        full = place + music * gate * auto(n, [(0, 0), (630, 0), (640, 0.6), (720, 0.6)])[:, None]
    elif mix == "C":
        full = place + score + S.reverb(B("pulse"), seconds=2.5, mix=0.18, seed=14, bright=900.0) * gate
    else:
        raise ValueError(mix)
    full = S.hp(full, 24.0)
    a = int(first * F * SR); b = int((last + 1) * F * SR)
    return full[a:b], B("hits")[a:b], placed


def write_wav(path, x):
    y = np.clip(x, -1, 1)
    wavfile.write(path, SR, (y * (2 ** 31 - 1)).astype(np.int32))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    mix = "A"
    if "--mix" in args:
        i = args.index("--mix"); mix = args[i + 1]; del args[i:i + 2]
    out = args[0]
    first = int(args[1]) if len(args) > 1 else 0
    last = int(args[2]) if len(args) > 2 else T.DURATION - 1
    full, hits, placed = build(first, last, mix)
    pk = np.abs(full).max()
    if pk > 0.89:
        full = full * (0.89 / pk)
    full = S.fade(full, 0.02 if first else 0.0, 0.35 if last >= T.DURATION - 1 else 0.05)
    write_wav(out, full)
    write_wav(out.replace(".wav", ".transients.wav"), hits)
    json.dump(dict(first=first, last=last, fps=T.FPS, mix=mix, cues=placed), open(out.replace(".wav", ".cues.json"), "w"), indent=1)
    print("wrote", out, "%.2fs" % (len(full) / SR), "mix", mix)
