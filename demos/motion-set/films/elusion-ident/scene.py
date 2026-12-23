"""Render the ident's frames. The frame number is the only clock.

    python scene.py -- --quality final --frames 600-779 --out DIR [--jobs 4]

Each frame is the average, in linear floating point, of several instants spread across a 180 degree
shutter, enough of them that nothing moves more than 3 pixels between samples; the average is
quantised once, with dither, to a 16-bit PNG. A frame in which nothing moves is one instant.
Frames inside a declared hold are rendered once and written identically."""
import argparse, json, math, os, struct, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import choreo as C      # noqa: E402
import look as L        # noqa: E402
import timeline as T    # noqa: E402

SHUTTER = 0.5           # of a frame (180 degrees)
STEP_PX = 3.0           # furthest anything may travel between two samples
QUALITY = dict(preview=dict(ss=1, max_samples=6), final=dict(ss=2, max_samples=64))


def write_png16(path, a):
    h, w, _ = a.shape
    raw = np.empty((h, 1 + w * 6), np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = a.astype(">u2").view(np.uint8).reshape(h, w * 6)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw.tobytes(), 3)) + chunk(b"IEND", b""))
    os.replace(tmp, path)                     # a frame file is either whole or absent


def hold_source(f):
    for a, b in T.HOLDS:
        if a <= f <= b:
            return a
    return f


def samples_for(f, max_samples):
    v = max(C.max_speed(f - SHUTTER / 2, 0.25), C.max_speed(f, 0.25), C.max_speed(f + SHUTTER / 2 - 0.25, 0.25))
    return int(min(max_samples, max(1, math.ceil(v * SHUTTER / STEP_PX))))


def fingerprint():
    """A hash of everything that decides what a frame looks like: this film's code and curves and the
    set's curves. A frame drawn from different source is stale, and is never reused or finished."""
    import hashlib
    h = hashlib.sha256()
    for name in ("choreo.py", "look.py", "glyphs.py", "ease.py", "timeline.py", "scene.py", "easing.add.json"):
        h.update(open(os.path.join(HERE, name), "rb").read())
    h.update(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib", "easing.json"), "rb").read())
    return h.hexdigest()[:16]


def stamps(out):
    p = os.path.join(out, "stamps.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def stale(out, first, last, quality):
    """Frames in the range that are missing or were not drawn from the present source."""
    st = stamps(out); want = fingerprint() + ":" + quality
    return [f for f in range(first, last + 1) if st.get(str(f)) != want or not os.path.exists(os.path.join(out, "f%04d.png" % f))]


def render_frame(args):
    f, out, quality, skip = args
    q = QUALITY[quality]
    path = os.path.join(out, "f%04d.png" % f)
    if skip:
        return f, 0, 0.0
    src = hold_source(f)
    n = samples_for(src, q["max_samples"])
    acc = None
    for i in range(n):
        t = src if n == 1 else src - SHUTTER / 2 + SHUTTER * (i + 0.5) / n
        # a frame averaged from many instants is already supersampled along its motion, and Skia's edges are
        # analytic; the extra 2x grid is kept for frames that are still or nearly so, where it is what you see
        img = L.render(C.state(t), ss=q["ss"] if n <= 3 else 1)
        acc = img if acc is None else acc + img
    acc /= n
    write_png16(path, L.encode(acc, frame_seed=src))
    v = C.max_speed(src, 0.25)
    return f, n, v * SHUTTER / n


def check_switches():
    """A weed pulled once: the word may only change track, or vanish, while it is off screen."""
    for i, (a, b, *_rest) in enumerate(T.WORD):
        for f in (a, b - 1e-3):
            nxt = C._run(f + 1e-3)[0]; prv = C._run(f - 1e-3)[0]
            if prv is not nxt and (C.on_screen(f - 1e-3) or C.on_screen(f + 1e-3)) and f < T.RUN_FROM:
                raise SystemExit("word changes track on screen at frame %.1f" % f)
    if C.on_screen(T.RUN_FROM):
        raise SystemExit("the run-in starts on screen")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="preview"); ap.add_argument("--frames", default="")
    ap.add_argument("--scale", default="100"); ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    argv = sys.argv[1:]
    a = ap.parse_args(argv[argv.index("--") + 1:] if "--" in argv else argv)
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    os.makedirs(a.out, exist_ok=True)
    check_switches()
    todo = set(stale(a.out, first, last, a.quality)); st = stamps(a.out); want = fingerprint() + ":" + a.quality
    jobs = [(f, a.out, a.quality, f not in todo) for f in range(first, last + 1)]
    worst = 0.0; total = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for f, n, step in ex.map(render_frame, jobs, chunksize=2):
            worst = max(worst, step); total += n
            if n:
                st[str(f)] = want
            if n and f % 20 == 0:
                print("frame %d: %d samples" % (f, n), flush=True)
    json.dump(st, open(os.path.join(a.out, "stamps.json"), "w"))
    print("rendered %d-%d, %d instants, widest sample spacing %.2f px" % (first, last, total, worst))


if __name__ == "__main__":
    main()
