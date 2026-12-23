"""Sound for the Elusion Works ident (the reflection). Every cue comes from timeline.cues(), in frames;
nothing is placed by hand. All of it is synthesised here (numpy, scipy, the set's lib/synth.py): no samples.

    python sound.py OUT.wav [film|sting|test [A|B|C]]

Writes OUT.wav (48 kHz, 32-bit, stereo), OUT.transients.wav (hard-onset cues only, for the sync check)
and OUT.cues.json. A, B and C are three alternative signatures, different in notes, rhythm and voice:
  A  struck tine: four notes, long, long, short-long
  B  bowed glass: silence, then four notes climbing into the catch
  C  plucked wire: five notes, falling pairs that come home low"""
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
HARD = {"note", "seat", "catch", "near"}


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


SIGNATURES = {
    #      the notes (MIDI), the last is the resolution; root and chord for the catch
    "A": dict(notes=[62, 69, 71, 78], root=38, chord=[50, 57, 62, 66, 69]),          # D4 A4 B4 -> F#5 over D: open fifth, a step, home on the bright third
    "B": dict(notes=[57, 60, 64, 73], root=33, chord=[45, 52, 57, 61, 64]),          # A3 C4 E4 -> C#5: a minor climb that turns major as it lands
    "C": dict(notes=[76, 71, 74, 69, 67], root=43, chord=[55, 62, 67, 71, 74]),      # E5 B4 D5 A4 -> G4 over G: falling pairs that come to rest low
}


def tine(f, dur=2.4, seed=0, gain=1.0):
    part = [1.0, 2.76, 5.40, 8.93]
    x = S.modal([f * p for p in part], [1.5, 0.55, 0.22, 0.10], [1.0, 0.34, 0.16, 0.07], dur, seed, strike=0.0015)
    body = S.modal([f * 0.5, f * 1.003], [0.5, 1.9], [0.35, 0.5], dur, seed + 1, strike=0.0005)
    return (x * 0.20 + body * 0.14) * gain


def bowed(f, dur=2.8, seed=0, gain=1.0):
    t = S.secs(dur); r = S.rng(seed)
    x = np.zeros(len(t))
    for h, g in [(1, 1.0), (2, 0.42), (3, 0.30), (4.01, 0.12), (5.02, 0.10), (6.98, 0.05)]:
        x += g * np.sin(2 * np.pi * f * h * t * (1 + 0.0022 * np.sin(2 * np.pi * (4.6 + 0.2 * h) * t)) + r.uniform(0, 6.28))
    breath = S.bp(r.standard_normal(len(t)), f * 1.8, f * 5.5) * 0.5
    e = (1 - np.exp(-t / 0.045)) * np.exp(-t / (dur * 0.38))
    chiff = S.bp(r.standard_normal(len(t)), 2500, 7000) * np.exp(-t / 0.012) * 0.9      # the bow biting: gives the eye an onset
    return (x * 0.115 + breath * 0.05 + chiff * 0.09) * e * gain + chiff * 0.02 * gain


def pluck(f, dur=2.2, seed=0, gain=1.0):
    r = S.rng(seed); n = int(dur * SR); N = int(round(SR / f))
    buf = r.uniform(-1, 1, N); buf = S.lp(np.tile(buf, 3), 4200)[N:2 * N]
    out = np.empty(n)
    for i in range(n):                                   # Karplus-Strong string
        out[i] = buf[i % N]
        buf[i % N] = 0.4985 * (buf[i % N] + buf[(i + 1) % N])
    t = S.secs(dur)[:n]
    thump = np.sin(2 * np.pi * 92 * t * (1 + 0.6 * np.exp(-t / 0.01))) * np.exp(-t / 0.05)
    return (out * 0.30 + thump * 0.18) * gain


VOICE = {"A": tine, "B": bowed, "C": pluck}


def room(dur):
    r = S.rng(31); n = int(dur * SR); t = np.arange(n) / SR
    air = S.lp(S.hp(r.standard_normal((n, 2)), 140.0), 1100.0) * 0.010
    drone = np.zeros(n)
    for f, g, l in [(36.71, 0.55, 0.06), (73.42, 0.22, 0.09), (110.0, 0.07, 0.13)]:
        drone += g * np.sin(2 * np.pi * f * t + 0.5 * np.sin(2 * np.pi * l * t))
    return S.fade(air + S.stereo(drone * 0.05, 0.0, 0.5), 0.3, 0.8)


def tick(seed, pitch=1.0, gain=1.0):
    x = S.modal([2100 * pitch, 3370 * pitch, 5150 * pitch, 7900 * pitch], [0.030, 0.022, 0.015, 0.009], [0.6, 0.5, 0.3, 0.18], 0.2, seed)
    return x * 0.20 * gain


def land(i):
    """One letter meeting its place: a dry knock, each a little higher and harder than the last."""
    t = S.secs(0.16)
    knock = np.sin(2 * np.pi * (150 + 9 * i) * t * (1 + 0.8 * np.exp(-t / 0.006))) * np.exp(-t / 0.028)
    return S.stereo(knock * (0.20 + 0.018 * i) + tick(100 + i, 0.8 + 0.035 * i, 0.55 + 0.04 * i)[: len(t)], -0.6 + 0.1 * i * -1 + 0.6, 0.2)


def riser(length_f):
    dur = length_f * F; n = int(dur * SR); r = S.rng(55); t = np.arange(n) / SR
    x = S.swept_bp(r.standard_normal(n), 500.0, 5200.0, q=3.2)
    e = (t / dur) ** 2.6
    tone = np.sin(2 * np.pi * 73.42 * t * (1 + 1.0 * (t / dur) ** 3)) * e * 0.05
    return S.stereo(x * e * 0.11 + tone, 0.0, 0.8)


def catch(sig):
    """The gate snapping shut on the downbeat: a hard shutter clack, a sub drop, and the chord opening."""
    t = S.secs(5.0)
    root = hz(SIGNATURES[sig]["root"])
    sub = np.sin(2 * np.pi * root * t * (1 + 1.1 * np.exp(-t / 0.028))) * np.exp(-t / 0.60) * 0.62
    clack = tick(7, 0.55, 2.4); clk = np.zeros(len(t)); clk[: len(clack)] = clack
    r = S.rng(9)
    snap = S.bp(r.standard_normal(len(t)), 1200, 9000) * np.exp(-t / 0.016) * 0.34
    chord = np.zeros(len(t))
    for k, m in enumerate(SIGNATURES[sig]["chord"]):
        f = hz(m)
        for h in range(1, 6):
            chord += np.sin(2 * np.pi * f * h * t * (1 + 0.0008 * np.sin(2 * np.pi * (0.31 + 0.05 * k) * t + h))) / h ** 1.8 / (k + 2.5)
    chord = S.lp(chord, 2400.0) * (1 - np.exp(-t / 0.03)) * np.exp(-t / 1.7) * 0.20
    sub[:64] *= np.linspace(0, 1, 64)
    return S.stereo(sub + clk + snap, 0.0, 0.0) + S.stereo(chord, 0.0, 1.0)


def slip(f, seed):
    """The note that got away: the last pitch sliding off downwards."""
    t = S.secs(0.7)
    ph = 2 * np.pi * np.cumsum(f * 2 ** (-1.1 * (t / 0.7) ** 1.5)) / SR
    x = (np.sin(ph) + 0.3 * np.sin(2 * ph)) * (1 - np.exp(-t / 0.03)) * np.exp(-t / 0.22)
    return S.stereo(x * 0.07, 0.3, 0.6)


def place(m, c, sig, total):
    """Put one timeline cue into the mix. An unknown kind is an error, never silence."""
    notes = SIGNATURES[sig]["notes"]; voice = VOICE[sig]
    t = c["frame"] * F; k = c["kind"]
    if k == "room":
        m.add("bed", room(total + 4.0), 0.0)
    elif k == "near":
        m.add("hits", S.stereo(tick(c["frame"], 1.25, 0.7), 0.2, 0.2), t)
    elif k == "slip":
        m.add("fx", slip(hz(notes[0]) * 2, c["frame"]), t)
    elif k == "riser":
        m.add("fx", riser(c["length"]), t)
    elif k == "seat":
        m.add("hits", land(c["i"]), t)
    elif k == "catch":
        m.add("hits", catch(sig), t)
    elif k == "note":
        g = 1.5 if c["last"] else 1.0
        x = voice(hz(notes[c["n"]]), seed=c["frame"], gain=g, **({"dur": 4.6} if c["last"] else {}))
        m.add("hits", S.stereo(x, (-0.35, -0.1, 0.15, 0.25, 0.0)[c["n"]] if not c["last"] else 0.0, 0.5), t)
    else:
        raise ValueError("no patch for cue kind %r" % k)


def isolated(c, sig, total):
    """The hits bus with only this one cue in it, for the per-cue sync check."""
    m = S.Mix(total + 5.0)
    place(m, c, sig, total)
    return m.bus("hits")


def _alone(c, all_cues):
    """True when no other hard cue falls inside the set sync check's listening window around this one."""
    return not any(o["kind"] in HARD and o["frame"] != c["frame"] and -7 <= o["frame"] - c["frame"] <= 4 for o in all_cues)


def build(cut="film", sig="A"):
    total = T.CUTS[cut]["frames"] * F
    cs = T.cues(cut, sig)
    m = S.Mix(total + 5.0)
    placed = []
    for c in cs:
        place(m, c, sig, total)
        k = c["kind"]
        placed.append(dict(c, seconds=round(c["frame"] * F, 6), hard=k in HARD and _alone(c, cs), onset=k in HARD))
    hits = m.bus("hits"); fx = m.bus("fx"); bed = m.bus("bed")
    env = np.abs(hits).max(axis=1); kk = int(0.10 * SR)
    env = np.convolve(env, np.ones(kk) / kk, mode="same")
    duck = 1.0 / (1.0 + 5.0 * env)                                  # bed and air duck under the hits (sidechain)
    wet = S.reverb(hits * 0.9 + fx * 0.7, seconds=2.6, mix=0.24, seed=17)
    full = wet + (bed + fx * 0.3) * duck[:, None]
    b = int(round(total * SR))
    return full[:b], hits[:b], placed


def write_wav(path, x):
    wavfile.write(path, SR, (np.clip(x, -1, 1) * (2 ** 31 - 1)).astype(np.int32))


if __name__ == "__main__":
    out = sys.argv[1]
    cut = sys.argv[2] if len(sys.argv) > 2 else "film"
    sig = sys.argv[3] if len(sys.argv) > 3 else "A"
    full, hits, placed = build(cut, sig)
    full = S.fade(full, 0.0 if cut == "film" else 0.01, 0.30)
    write_wav(out, full)
    write_wav(out.replace(".wav", ".transients.wav"), hits)
    json.dump(dict(cut=cut, first=0, last=T.CUTS[cut]["frames"] - 1, fps=T.FPS, signature=sig, cues=placed), open(out.replace(".wav", ".cues.json"), "w"), indent=1)
    print("wrote", out, cut, "signature", sig, "%.2fs" % (len(full) / SR))
