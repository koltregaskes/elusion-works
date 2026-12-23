"""Finishing: grade touches, grain and dither, 10-bit master, loudness, delivery encode."""
import json, os, re, subprocess, sys
import numpy as np
from scipy import ndimage
from scipy.io import wavfile

TARGET_LUFS = -14.0
PEAK_CEILING_DBTP = -1.0


def read_png16(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    w, h = [int(v) for v in p.stdout.strip().split(",")]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint16).reshape(h, w, 3).astype(np.float32) / 65535.0


def finish_frame(img, frame, grain=0.011, halation=0.07, vignette=0.14, grain_floor=0.35):
    """Display-referred finishing on a 0..1 float image. Seeded by frame number only."""
    h, w, _ = img.shape
    # halation: the brightest areas bleed a little warm light, as on film stock
    lum = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    hot = np.clip((lum - 0.72) / 0.28, 0, 1) ** 1.5
    glow = ndimage.gaussian_filter(hot, sigma=h / 90.0)
    wide = ndimage.gaussian_filter(hot, sigma=h / 28.0)
    out = img + halation * (glow[..., None] * np.array([1.0, 0.42, 0.22], np.float32) + 0.6 * wide[..., None] * np.array([1.0, 0.30, 0.14], np.float32))
    # vignette: gentle optical fall-off
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (w / 2)) ** 2
    out = out * (1.0 - vignette * np.clip(r2, 0, 1.6) ** 1.2)[..., None]
    # grain: luminance-weighted, slightly soft, new every frame. It also dithers the gradients.
    rg = np.random.default_rng(1000003 * 7 + frame)
    g = rg.standard_normal((h, w)).astype(np.float32)
    g = ndimage.gaussian_filter(g, 0.55) * 1.9
    weight = grain_floor + (1.0 - grain_floor) * np.sqrt(np.clip(lum, 0, 1))
    out = out + (grain * g * weight)[..., None]
    # final sub-LSB dither for the 10-bit quantiser
    out = out + (rg.random((h, w, 3)).astype(np.float32) - 0.5) / 1023.0
    return np.clip(out, 0, 1)


def master(frames_dir, first, last, fps, out_mov, holds=(), look=None):
    """Encode finished frames to a 10-bit ProRes 422 HQ master. holds: (frame, source_frame) pairs
    whose clean image is taken from source_frame, so a hold is the identical render.
    look: optional dict overriding grain, halation or vignette for a film (0 switches a step off;
    the sub-LSB dither always stays). None keeps the photoreal defaults."""
    look = dict(look or {})
    unknown = set(look) - {"grain", "halation", "vignette", "grain_floor"}
    if unknown:
        raise ValueError("unknown finish settings: %s" % sorted(unknown))
    hold = dict(holds)
    probe = read_png16(os.path.join(frames_dir, "f%04d.png" % hold.get(first, first)))
    h, w, _ = probe.shape
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", "%dx%d" % (w, h),
                            "-r", str(fps), "-i", "-", "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
                            "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv", out_mov], stdin=subprocess.PIPE)
    for f in range(first, last + 1):
        img = read_png16(os.path.join(frames_dir, "f%04d.png" % hold.get(f, f)))
        enc.stdin.write((finish_frame(img, f, **look) * 65535.0 + 0.5).astype(np.uint16).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("master encode failed")


def measure(path):
    """Integrated loudness (LUFS) and true peak (dBTP) by ffmpeg's EBU R128 meter."""
    p = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1))
    return dict(integrated_lufs=i, true_peak_dbtp=tp, lra_lu=lra)


def normalise(wav_in, wav_out):
    """Gain to the loudness target, limit, re-measure; repeat until both targets hold."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import synth
    sr, x = wavfile.read(wav_in)
    x = x.astype(np.float64) / (2 ** 31 - 1)
    m = None
    for _ in range(8):
        y = synth.soft_limit(x, ceiling_db=PEAK_CEILING_DBTP - 0.6)
        wavfile.write(wav_out, sr, (np.clip(y, -1, 1) * (2 ** 31 - 1)).astype(np.int32))
        m = measure(wav_out)
        err = TARGET_LUFS - m["integrated_lufs"]
        if abs(err) <= 0.15 and m["true_peak_dbtp"] <= PEAK_CEILING_DBTP:
            return m
        x = x * 10 ** (err / 20)
    return m


def deliver(master_mov, wav, out_mp4, crf=17):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", master_mov, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", out_mp4], check=True)
