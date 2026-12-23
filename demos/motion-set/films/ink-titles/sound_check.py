"""Measured reading of a mix, for a maker who cannot hear it.

    python3 sound_check.py MIX.wav [CUES.json]

Proves three things a small speaker or a phone would expose:
  bands      share of energy below 120 Hz, 120 Hz to 1 kHz, above 1 kHz (a mix that is nearly all sub-bass is silence on a phone)
  phone      loudness lost when everything under 150 Hz is removed (integrated level of the high-passed mix against the whole)
  mono       level lost when left and right are summed (phase trouble shows as a large drop)
  steps      for each footstep cue in the corridor, how far the 150 Hz to 6 kHz level in the 60 ms after it rises above the 200 ms before it
FLOOR: below-120 share under 0.60, phone loss under 9 dB, mono loss under 3 dB, median step rise at least 6 dB.
"""
import sys, json
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

FLOOR = dict(low_share=0.60, phone_loss_db=9.0, mono_loss_db=3.0, step_rise_db=6.0)


def db(x):
    return 10 * np.log10(max(float(x), 1e-20))


def read(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64) / (np.iinfo(x.dtype).max if x.dtype.kind == "i" else 1.0)
    return sr, (x if x.ndim == 2 else np.stack([x, x], 1))


def band(x, sr, lo=None, hi=None):
    if lo and hi:
        sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    elif lo:
        sos = butter(4, lo, "highpass", fs=sr, output="sos")
    else:
        sos = butter(4, hi, "lowpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def check(path, cues=None):
    sr, x = read(path)
    tot = np.mean(x ** 2)
    e = [np.mean(band(x, sr, hi=120.0) ** 2), np.mean(band(x, sr, 120.0, 1000.0) ** 2), np.mean(band(x, sr, lo=1000.0) ** 2)]
    s = sum(e)
    out = dict(file=path, bands=dict(below_120=round(e[0] / s, 3), mid=round(e[1] / s, 3), above_1k=round(e[2] / s, 3)),
               phone_loss_db=round(db(tot) - db(np.mean(band(x, sr, lo=150.0) ** 2)), 2),
               mono_loss_db=round(db(tot) - db(np.mean(x.mean(1) ** 2)), 2))
    if cues:
        y = band(x, sr, 150.0, 6000.0).mean(1) ** 2
        rises = []
        cj = json.load(open(cues))
        for c in cj["cues"]:
            if c["kind"] != "step" or c.get("shot") != "corridor":      # in the corridor the steps are the foreground
                continue
            i = int((c["frame"] - cj["first"]) / float(cj["fps"]) * sr)
            if i - int(0.2 * sr) < 0 or i + int(0.06 * sr) > len(y):
                continue
            rises.append(db(np.mean(y[i:i + int(0.06 * sr)])) - db(np.mean(y[i - int(0.2 * sr):i])))
        if rises:
            out["steps"] = dict(n=len(rises), median_rise_db=round(float(np.median(rises)), 2), worst_rise_db=round(float(np.min(rises)), 2))
    v = dict(low_share=bool(out["bands"]["below_120"] < FLOOR["low_share"]), phone=bool(out["phone_loss_db"] < FLOOR["phone_loss_db"]),
             mono=bool(out["mono_loss_db"] < FLOOR["mono_loss_db"]))
    if "steps" in out:
        v["steps"] = bool(out["steps"]["median_rise_db"] >= FLOOR["step_rise_db"])
    out["pass"] = v
    return out


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None), indent=1))
