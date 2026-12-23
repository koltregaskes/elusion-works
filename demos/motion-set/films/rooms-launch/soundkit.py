"""Sound helpers for the Rooms OS film, on top of lib/synth.py. numpy and scipy only, no samples.

Everything here is vectorised (no per-sample Python loops) and seeded, so a mix is the same bytes
every run. The instrument family is small, warm and woody: felt on hardwood, a brass fitting, paper."""
import numpy as np
from scipy import signal

import synth as S

SR = S.SR
_SEMI = dict(C=-9, D=-7, E=-5, F=-4, G=-2, A=0, B=2)


def hz(name):
    """'F#3' -> 185.0 (equal temperament, A4 = 440)."""
    semi = _SEMI[name[0]] + name.count("#") - name.count("b")
    return 440.0 * 2.0 ** ((semi + 12 * (int(name[-1]) - 4)) / 12.0)


def db(x):
    return 10.0 ** (x / 20.0)


def noise(n, seed, ch=1):
    r = S.rng(seed)
    return r.standard_normal(n) if ch == 1 else r.standard_normal((n, ch))


def pan(x, p):
    """Equal-power pan of a mono signal. p is -1..1, a number or a path as long as x."""
    th = (np.clip(p, -1.0, 1.0) + 1.0) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], axis=1)


def wide(x, p=0.0, amount=0.5, seed=0):
    """Pan, then decorrelate the two sides a little with a short all-pass on one of them (no comb, no delay
    on the onset: both channels start on the same sample)."""
    y = pan(x, p)
    if amount <= 0:
        return y
    r = S.rng(1000 + seed)
    out = y.copy()
    for k in range(3):
        d = int(r.integers(23, 211))
        g = 0.35 * amount
        b = np.zeros(d + 1); a = np.zeros(d + 1)
        b[0] = -g; b[d] = 1.0; a[0] = 1.0; a[d] = -g
        out[:, 1] = signal.lfilter(b, a, out[:, 1])
    out[:, 1] = (1 - amount) * y[:, 1] + amount * out[:, 1]
    return out


def ar(n, attack, tau):
    """Smooth attack (seconds) into an exponential decay with time constant tau (seconds)."""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1.0 / SR), 0, 1)
    return (0.5 - 0.5 * np.cos(np.pi * a)) * np.exp(-np.clip(t - attack, 0, None) / tau)


def moving_band(x, fc, octaves=1.0, k=9):
    """Band-pass whose centre follows the path fc (Hz, as long as x): a bank of fixed filters cross-faded
    along the path. The vectorised stand-in for synth.swept_bp."""
    lo, hi = float(np.min(fc)), float(np.max(fc))
    half = 2.0 ** (octaves / 2.0)
    if hi / lo < 1.06:
        return S.bp(x, lo / half, min(lo * half, SR * 0.45))
    centres = np.geomspace(lo, hi, k)
    pos = np.log(fc / lo) / np.log(hi / lo) * (k - 1)
    out = np.zeros(len(x))
    for i, c in enumerate(centres):
        w = np.clip(1.0 - np.abs(pos - i), 0.0, 1.0)
        if w.max() > 0:
            out += w * S.bp(x, c / half, min(c * half, SR * 0.45))
    return out


def felt(seed, lo=350.0, hi=1900.0, tau=0.004, attack=0.0006, dur=0.05):
    """The contact itself: a soft, dull burst. Felt, a fingertip, paper, by band and length."""
    n = int(dur * SR)
    return S.bp(noise(n + 64, seed), lo, hi)[64:] * ar(n, attack, tau)


def mallet(f, dur, seed, ring=1.0, bright=1.0, soft=0.0015):
    """Felt mallet on a hardwood bar: fundamental, the tuned double octave and a short high partial
    (the marimba ratios 1 : 3.98 : 9.6). Low bars ring longer. soft is the felt's give, in seconds."""
    tau = ring * float(np.clip(0.30 * (196.0 / f) ** 0.45, 0.07, 0.55))
    x = S.modal([f, f * 3.98, f * 9.6], [tau, tau * 0.22, tau * 0.07], [1.0, 0.20 * bright, 0.06 * bright],
                dur, seed, strike=0.0004)
    k = max(2, int(soft * SR))
    x[:k] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
    return S.fade(x, 0.0, min(0.08, dur / 4))


def epiano(f, dur, seed, tau=1.8, cents=3.0):
    """A warm sustained chord note: two slightly detuned voices of three soft partials, one a side."""
    t = S.secs(dur)
    out = np.zeros((len(t), 2))
    r = S.rng(seed)
    for side, c in enumerate((-cents, cents)):
        ff = f * 2.0 ** (c / 1200.0)
        for h, g, d in ((1, 1.0, tau), (2, 0.28, tau * 0.5), (3, 0.09, tau * 0.28)):
            out[:, side] += g * np.sin(2 * np.pi * ff * h * t + r.uniform(0, 0.3)) * np.exp(-t / d)
    return S.fade(out * ar(len(t), 0.012, 1e9)[:, None], 0.0, min(1.0, dur / 3))


def room_ir(seconds=0.95, seed=7, pre=0.008):
    """A small furnished room: a handful of early reflections, then a dense tail whose top end dies
    first (books, a rug, a wooden floor). Stereo."""
    r = S.rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    raw = r.standard_normal((n, 2))
    tail = (S.lp(raw, 420.0) * np.exp(-t * 6.9 / (seconds * 1.10))[:, None] * 1.0
            + S.bp(raw, 420.0, 2400.0) * np.exp(-t * 6.9 / seconds)[:, None] * 0.9
            + S.bp(raw, 2400.0, 7000.0) * np.exp(-t * 6.9 / (seconds * 0.42))[:, None] * 0.6)
    tail = S.hp(tail, 140.0)
    build = int(0.018 * SR)
    tail[:build] *= (np.arange(build) / build)[:, None] ** 2          # the tail gathers; the taps speak first
    tail /= np.sqrt((tail ** 2).sum(axis=0)).max()
    taps = np.zeros((n, 2))
    for k in range(9):
        d = int((0.0035 + 0.0048 * k + r.uniform(0, 0.003)) * SR)
        g = 0.34 * 0.78 ** k * (1 if k % 3 else -1)
        side = k % 2
        taps[d, side] += g
        taps[d + int(r.integers(9, 40)), 1 - side] += g * 0.45
    taps = S.lp(taps, 5200.0)
    ir = tail + taps
    # level: a steady tone sent to the room comes back, on average over the band the room speaks in, at unity.
    # (Unit energy would not do: the tail is dark, so its energy sits in a narrow band and tones there return far too loud.)
    H = np.abs(np.fft.rfft(ir, axis=0)) ** 2
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    ir /= np.sqrt(H[(fr > 150.0) & (fr < 2500.0)].mean())
    p = int(pre * SR)
    return np.concatenate([np.zeros((p, 2)), ir])


def convolve(x, ir):
    return np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], axis=1)


def smooth(x, seconds):
    k = max(1, int(seconds * SR))
    return np.convolve(x, np.ones(k) / k, mode="same")


def smoothstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)
