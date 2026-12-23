"""Sound building blocks. Everything is synthesised here with numpy and scipy; no samples.
All randomness comes from seeded generators so a mix is reproducible bit for bit."""
import numpy as np
from scipy import signal

SR = 48000


def secs(n):
    return np.arange(int(round(n * SR))) / SR


def rng(seed):
    return np.random.default_rng(seed)


def env_adsr(n, a=0.005, d=0.1, s=0.0, r=0.1, curve=4.0):
    """Exponential-ish envelope over n samples."""
    t = np.arange(n) / SR
    out = np.zeros(n)
    a = max(a, 1.0 / SR)
    att = t < a
    out[att] = (t[att] / a) ** 0.7
    dec = ~att
    out[dec] = s + (1 - s) * np.exp(-(t[dec] - a) * curve / max(d, 1e-4))
    rel = int(r * SR)
    if 0 < rel < n:
        out[-rel:] *= np.linspace(1, 0, rel) ** 2
    return out


def fade(x, fin=0.01, fout=0.05):
    n = len(x)
    a = min(int(fin * SR), n // 2); b = min(int(fout * SR), n // 2)
    w = np.ones(n)
    if a:
        w[:a] = 0.5 - 0.5 * np.cos(np.pi * np.arange(a) / a)
    if b:
        w[-b:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(b) / b)
    return x * w if x.ndim == 1 else x * w[:, None]


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, btype="low", fs=SR, output="sos"), x, axis=0)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, btype="high", fs=SR, output="sos"), x, axis=0)


def swept_bp(x, f0, f1, q=3.0, block=256):
    """Band-pass whose centre glides from f0 to f1 (state-variable filter, per-sample)."""
    n = len(x)
    f = np.geomspace(f0, f1, n)
    low = band = 0.0
    out = np.empty(n)
    g = 2 * np.sin(np.pi * np.minimum(f, SR / 6.5) / SR)
    k = 1.0 / q
    for i in range(n):
        low += g[i] * band
        high = x[i] - low - k * band
        band += g[i] * high
        out[i] = band
    return out


def modal(freqs, decays, gains, dur, seed=0, strike=0.002):
    """Struck resonator: a sum of decaying partials excited by a short noise burst."""
    t = secs(dur)
    r = rng(seed)
    out = np.zeros(len(t))
    for f, d, g in zip(freqs, decays, gains):
        ph = r.uniform(0, 2 * np.pi)
        out += g * np.sin(2 * np.pi * f * t + ph * 0.15) * np.exp(-t / d)
    n = int(strike * SR)
    burst = r.standard_normal(n) * np.hanning(n * 2)[n:]
    out[:n] += 0.5 * burst * max(gains)
    out[: int(0.0008 * SR)] *= np.linspace(0, 1, int(0.0008 * SR))
    return out


def stereo(x, pan=0.0, width=0.0, seed=0):
    """Equal-power pan (-1..1). width adds a short decorrelating delay on one side."""
    th = (pan + 1) * np.pi / 4
    L = x * np.cos(th); R = x * np.sin(th)
    if width > 0:
        d = int(width * 0.012 * SR) + 1
        R = np.concatenate([np.zeros(d), R[:-d]])
    return np.stack([L, R], axis=1)


def reverb(x, seconds=1.8, mix=0.25, seed=7, bright=6000.0, pre=0.012):
    """Convolution with a synthetic exponentially decaying noise tail (a small dark room)."""
    r = rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = r.standard_normal((n, 2)) * np.exp(-t * 6.9 / seconds)[:, None]
    ir = lp(ir, bright)
    ir = hp(ir, 180.0)
    ir[: int(0.004 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(axis=0)).max()
    p = int(pre * SR)
    wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], axis=1)
    wet = np.concatenate([np.zeros((p, 2)), wet[:-p]]) if p else wet
    return x * (1 - mix * 0.3) + wet * mix


class Mix:
    def __init__(self, seconds):
        self.n = int(round(seconds * SR))
        self.buses = {}

    def bus(self, name):
        if name not in self.buses:
            self.buses[name] = np.zeros((self.n, 2))
        return self.buses[name]

    def add(self, bus, x, t, gain=1.0):
        """Place a stereo clip so its first sample is at time t (seconds)."""
        b = self.bus(bus)
        i = int(round(t * SR))
        if x.ndim == 1:
            x = stereo(x)
        j = min(self.n, i + len(x))
        if j > i >= 0:
            b[i:j] += x[: j - i] * gain


def soft_limit(x, ceiling_db=-1.5, lookahead=0.004, release=0.08):
    """Look-ahead peak limiter on the linked stereo peak."""
    c = 10 ** (ceiling_db / 20)
    pk = np.abs(x).max(axis=1)
    la = int(lookahead * SR)
    pk = np.maximum.reduce([np.roll(pk, -k) for k in range(0, la + 1, max(1, la // 8))])
    need = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    g = np.empty_like(need)
    cur = 1.0
    rel = np.exp(-1.0 / (release * SR))
    for i in range(len(need)):
        cur = need[i] if need[i] < cur else 1 - (1 - cur) * rel
        cur = min(cur, need[i]) if need[i] < cur else cur
        g[i] = cur
    g = signal.filtfilt(np.ones(48) / 48, [1.0], g)
    g = np.minimum(g, need)
    return x * g[:, None]


def true_peak_db(x):
    up = signal.resample_poly(x, 4, 1, axis=0)
    return 20 * np.log10(np.abs(up).max() + 1e-12)
