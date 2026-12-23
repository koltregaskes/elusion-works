"""Three ten-second animatics for three different ideas, grey shapes only, real timing, one rough
sound hit each. Low quality on purpose: they exist to choose between ideas by looking.

    python animatics.py OUTDIR        writes a-reflection.mp4, b-glint.mp4, c-hides.mp4 and a contact sheet of each

A  Only ever a reflection. The name is never an object: it is a reflection lying across a fractured
   black glass. Every facet throws its piece somewhere else, the pieces slide as the light moves, and
   twice they almost agree. On the downbeat every facet agrees at once.
B  Inlaid, and dark. The name is flush copper in black stone and cannot be seen. A narrow light rakes
   across and only the strip under it glints, always moving on before the word can be read; each pass
   is from a different side. At the end the light stops and opens.
C  It hides from the light. A pool of light hunts across the surface. The name is only there where the
   light is not: wherever the pool lands the letters are gone, and they show again in the dark behind
   it. On the downbeat the light goes out, and the name is left glowing by itself."""
import os, subprocess, sys
import numpy as np
import skia
from scipy import ndimage
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import glyphs as G   # noqa: E402

W, H, FPS, N = 480, 270, 30, 300
CATCH = 210                         # frame of the downbeat (7.0 s); the hold is the last three seconds
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def word_mask():
    cap = 26.0
    gl, _ = G.shape("ELUSION WORKS", 700, cap, 0.03)
    surf = skia.Surface(W, H); cv = surf.getCanvas(); cv.clear(skia.ColorBLACK)
    p = skia.Paint(AntiAlias=True, Color=skia.ColorWHITE)
    mark = skia.Path()
    for q in G.mark_paths():
        mark.addPath(q)
    mark.setFillType(skia.PathFillType.kEvenOdd)
    b = mark.getBounds(); ms = cap * 1.42 / b.height()
    width = b.width() * ms + cap * 0.55 + max(g["x"] + g["path"].getBounds().right() for g in gl)
    x0 = (W - width) / 2.0; yb = H / 2.0 + cap / 2.0
    m = skia.Matrix(); m.setTranslate(-b.left(), -b.centerY()); m.postScale(ms, ms); m.postTranslate(x0, H / 2.0)
    q = skia.Path(); mark.transform(m, q); cv.drawPath(q, p)
    xw = x0 + b.width() * ms + cap * 0.55
    for g in gl:
        q = skia.Path(); g["path"].transform(skia.Matrix.Translate(xw + g["x"], yb), q); cv.drawPath(q, p)
    return surf.toarray()[..., 0].astype(np.float32) / 255.0


def ease(t, a, b):
    u = np.clip((t - a) / float(b - a), 0, 1); return u * u * (3 - 2 * u)


def shift(img, dx, dy):
    return ndimage.shift(img, (dy, dx), order=1, mode="constant")


def idea_a(M, f):
    rg = np.random.default_rng(5)
    pts = rg.random((9, 2)) * (W, H); tilt = rg.normal(0, 1, (9, 2)) * (90, 34)
    cell = np.argmin(((XX[..., None] - pts[:, 0]) ** 2 + (YY[..., None] - pts[:, 1]) ** 2), axis=-1)
    # how far the facets disagree: two near agreements, then all at once on the downbeat
    s = 1.0 - 0.72 * np.exp(-((f - 75) / 14.0) ** 2) - 0.86 * np.exp(-((f - 150) / 11.0) ** 2)
    s = s * (1 - ease(f, CATCH - 5, CATCH)) if f < CATCH else 0.0
    slide = 60 * np.sin(f / 47.0) * (1 if f < CATCH else 0) * (1 - ease(f, CATCH - 20, CATCH))
    out = np.full((H, W), 0.045, np.float32)
    for i in range(9):
        piece = shift(M, tilt[i, 0] * s + slide * (0.4 + 0.1 * i), tilt[i, 1] * s)
        out = np.where(cell == i, 0.045 + 0.02 * (i % 3) * (s > 0.02) + 0.62 * piece, out)
    edge = ndimage.sobel(cell.astype(np.float32), 0) ** 2 + ndimage.sobel(cell.astype(np.float32), 1) ** 2 > 0
    out = out + 0.10 * edge * min(1.0, s * 3)
    return out + (0.25 * M * np.exp(-(f - CATCH) / 9.0) if f >= CATCH else 0)


def idea_b(M, f):
    passes = [(20, 60, -0.35, 1), (78, 104, 0.5, -1), (122, 170, -0.15, 1), (178, 196, 0.9, -1)]
    out = np.full((H, W), 0.04, np.float32) + 0.012 * M
    for a, b, slope, d in passes:
        if a <= f <= b:
            u = (f - a) / float(b - a); x = (-80 + 640 * u) if d > 0 else (560 - 640 * u)
            band = np.exp(-(((XX - x) + slope * (YY - H / 2)) / 11.0) ** 2)
            out += band * (0.10 + 0.85 * M)
    if f >= CATCH - 12:
        x = W / 2 - 300 * (1 - ease(f, CATCH - 12, CATCH)); wd = 11 + 400 * ease(f, CATCH - 2, CATCH + 14)
        band = np.exp(-((XX - x) / wd) ** 2)
        out += band * (0.06 + 0.8 * M)
    return out


def idea_c(M, f):
    keys = [(0, 240, 135), (30, 240, 135), (50, 150, 130), (62, 150, 130), (78, 300, 140), (96, 300, 140), (110, 380, 132),
            (128, 200, 138), (146, 110, 134), (160, 330, 136), (176, 240, 135), (CATCH, 240, 135)]
    fr = [k[0] for k in keys]; cx = np.interp(f, fr, [k[1] for k in keys]); cy = np.interp(f, fr, [k[2] for k in keys])
    r = 62 + 150 * ease(f, 176, CATCH - 2)
    on = (1.0 if f < CATCH else 0.0) * ease(f, 8, 20)
    pool = np.exp(-(((XX - cx) / r) ** 2 + ((YY - cy) / (r * 0.75)) ** 2) ** 2) * on
    hide = ndimage.gaussian_filter(pool, 3)
    out = 0.035 + 0.42 * pool + 0.30 * M * (1 - hide) ** 3 * (1 - pool)
    if f >= CATCH:
        out = 0.035 + M * (0.30 + 0.55 * ease(f, CATCH, CATCH + 5))
    return out


def sound(path, hits):
    sr = 48000; x = np.zeros(N * sr // FPS, np.float32); rg = np.random.default_rng(1)
    for fr, gain, hz in hits:
        i = int(fr / FPS * sr); n = int(0.6 * sr); t = np.arange(n) / sr
        x[i:i + n] += (gain * (np.sin(2 * np.pi * hz * t) * np.exp(-t * 9) + 0.5 * rg.normal(0, 1, n) * np.exp(-t * 60)))[: len(x) - i]
    wavfile.write(path, sr, (np.clip(x * 0.5, -1, 1) * 32767).astype(np.int16))


def main(out):
    os.makedirs(out, exist_ok=True); M = word_mask()
    jobs = [("a-reflection", idea_a, [(75, .4, 196), (150, .5, 220), (CATCH, 1.0, 147)]),
            ("b-glint", idea_b, [(20, .3, 330), (78, .3, 370), (122, .3, 330), (178, .4, 415), (CATCH, 1.0, 147)]),
            ("c-hides", idea_c, [(50, .3, 262), (78, .3, 262), (110, .3, 294), (146, .3, 294), (CATCH, 1.0, 147)])]
    from PIL import Image
    for name, fn, hits in jobs:
        raw = bytearray(); tiles = []
        for f in range(N):
            g = np.clip(fn(M, f), 0, 1) ** (1 / 2.2); b = (g * 255).astype(np.uint8); raw += b.tobytes()
            if f % 20 == 5:
                tiles.append(Image.fromarray(b))
        wav = os.path.join(out, name + ".wav"); sound(wav, hits)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                        "-i", wav, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-vf", "scale=960:540:flags=neighbor", "-c:a", "aac", "-shortest",
                        os.path.join(out, name + ".mp4")], input=bytes(raw), check=True)
        os.remove(wav)
        sheet = Image.new("L", (5 * W + 16, 3 * H + 8), 90)
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % 5) * (W + 4), (i // 5) * (H + 4)))
        sheet.save(os.path.join(out, name + "-contact.jpg"), quality=85)
        print("wrote", name)


if __name__ == "__main__":
    main(sys.argv[1])
