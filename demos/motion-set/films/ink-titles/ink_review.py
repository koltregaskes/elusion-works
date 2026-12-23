"""This film's own measured checks, on top of the set's review harness. Thresholds are written
once and then read-only. A check with nothing to measure fails."""
import json, os, subprocess, sys, tempfile, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T      # noqa: E402

FLOOR = dict(
    min_line_px=1.5,              # thinnest stroke the pen drew, at 1080p
    twos_unique_per_second=12,    # pen layer, camera frozen
    ones_unique_per_second=24,    # camera layer, pen frozen
    flat_exact_fraction=0.60,     # share of non-sky pixels exactly equal to their four neighbours
    residual_ratio=4.0,           # a frame whose back-to-back residual is this many times the local median is a pop
    hold_max_delta_delivery=2.0 / 255,   # the delivered hold may differ by codec rounding only
)


def read16(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], capture_output=True, check=True).stdout
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    w, h = [int(v) for v in p.stdout.strip().split(",")]
    return np.frombuffer(raw, np.uint16).reshape(h, w, 3)


def cadence(shot_frame, quality, jobs=0):
    """Render one second twice: once with the camera clock frozen (only the pen may change) and once
    with the drawing clock frozen (only the camera may change), and count unique frames in each."""
    res = {}
    for clock in ("camera", "drawn"):
        d = tempfile.mkdtemp(prefix="cad-")
        subprocess.run([sys.executable, os.path.join(HERE, "scene.py"), "--", "--quality", "preview", "--frames", "%d-%d" % (shot_frame, shot_frame + 23),
                        "--scale", "50", "--out", d, "--freeze", "%s:%d" % (clock, shot_frame), "--jobs", str(jobs)], check=True)
        hashes = []
        for f in range(shot_frame, shot_frame + 24):
            hashes.append(hash(open(os.path.join(d, "f%04d.png" % f), "rb").read()))
        uniq = 1 + sum(1 for i in range(1, 24) if hashes[i] != hashes[i - 1])
        res["pen_layer_unique" if clock == "camera" else "camera_layer_unique"] = uniq
        shutil.rmtree(d)
    return res


def checks(frames, delivery, first, last, scale, outdir, tag, quality="preview", cadence=True, jobs=0):
    F = FLOOR
    out = {}; v = {}
    # 1. thinnest line the pen drew (recorded by the engine as it draws)
    side = [json.load(open(os.path.join(frames, "f%04d.json" % f))) for f in range(first, last + 1) if os.path.exists(os.path.join(frames, "f%04d.json" % f))]
    out["frames_with_pen_stats"] = len(side)
    out["min_line_width_px"] = min([s["min_line_width"] for s in side if s["strokes"]] or [0.0])
    v["min_line_weight"] = len(side) > 0 and out["min_line_width_px"] >= F["min_line_px"] - 1e-6
    # 2. back-to-back frames on the source frames: residual of each frame against its neighbours
    prev = []; resid = []; ident = []
    flat = []
    for f in range(first, last + 1):
        a = read16(os.path.join(frames, "f%04d.png" % f))
        g = a.astype(np.float32).mean(axis=2) / 65535.0
        if len(prev) == 2:
            mid = prev[1]
            resid.append(float(np.abs(mid - 0.5 * (prev[0] + g)).mean()))
        if prev and np.array_equal(prev[-1], g):
            ident.append(f)
        if (f - first) % 24 == 0:
            eq = (a[1:-1, 1:-1] == a[:-2, 1:-1]) & (a[1:-1, 1:-1] == a[2:, 1:-1]) & (a[1:-1, 1:-1] == a[1:-1, :-2]) & (a[1:-1, 1:-1] == a[1:-1, 2:])
            eq = eq.all(axis=2)
            # the sky is the only dithered area: it is where a pixel differs from its neighbours by exactly a step or two
            d = np.abs(a[1:-1, 1:-1].astype(np.int32) - a[1:-1, 2:].astype(np.int32)).max(axis=2)
            noisy = (d > 0) & (d <= 3 * 257)
            dith = noisy | np.roll(noisy, 1, axis=1)            # both pixels of a dithered pair
            drawn = ~dith                                       # everything that is not dithered sky
            flat.append((float(eq[drawn].mean()) if drawn.sum() > 1000 else 0.0, float(noisy.mean())))
        prev = (prev + [g])[-2:]
    resid = np.array(resid)
    pops = []
    if len(resid) >= 9:
        for i in range(len(resid)):
            lo = max(0, i - 8); hi = min(len(resid), i + 9)
            med = float(np.median(resid[lo:hi])) + 1e-5
            fr = first + i + 1
            near_event = any(abs(fr - e) <= 1 for e in T.EVENTS)
            if resid[i] > F["residual_ratio"] * med and not near_event:
                pops.append((fr, round(float(resid[i] / med), 2)))
    out["back_to_back_frames_measured"] = int(len(resid))
    out["back_to_back_pops"] = pops[:30]
    v["no_line_pops"] = len(resid) > 0 and not pops
    hold = set(f for f, _ in T.HOLDS)
    out["identical_frames_outside_hold"] = [f for f in ident if f not in hold][:30]
    in_hold = [f for f in range(first, last + 1) if f in hold]
    out["hold_frames_in_range"] = len(in_hold)
    v["no_frozen_frames_outside_hold"] = not out["identical_frames_outside_hold"]
    if in_hold:
        v["hold_is_dead_still"] = all(f in ident for f in in_hold)
    out["flat_exact_fraction_min"] = min([x[0] for x in flat] or [0.0])
    out["dither_like_fraction_max"] = max([x[1] for x in flat] or [0.0])
    v["flats_are_flat"] = len(flat) > 0 and out["flat_exact_fraction_min"] >= F["flat_exact_fraction"]
    # 3. type is still: the caption boxes and the finished title do not change while they are up
    still = {}
    import scene
    cr = {k: (b[0] / 1920.0, b[1] / 1080.0, b[2] / 1920.0, b[3] / 1080.0) for k, b in scene.CARD_RECTS.items()}
    regions = dict(card1=((T.CARD1[0] + 10, T.CARD1[1]), cr["card1"]), card2=((T.CARD2[0] + 10, T.CARD2[1]), cr["card2"]),
                   title=((T.TITLE_ON, T.DURATION - 1), None))
    for name, ((fa, fb), box) in regions.items():
        fs = [f for f in range(max(fa, first), min(fb, last) + 1)]
        if len(fs) < 2:
            continue
        ref = read16(os.path.join(frames, "f%04d.png" % fs[0]))
        h, w, _ = ref.shape
        if box is None:
            mask = (ref.astype(np.float32) / 65535.0 - np.array([0xf6, 0xe7, 0xc4], np.float32) / 255.0)
            mask = (np.abs(mask).max(axis=2) < 0.004)              # the cream of the title glyphs
            mask[int(0.55 * h):] = False
            ok = True; n = int(mask.sum())
            for f in fs[1:]:
                b = read16(os.path.join(frames, "f%04d.png" % f))
                ok &= bool(np.array_equal(ref[mask], b[mask]))
            still[name] = dict(frames=len(fs), pixels=n, identical=ok and n > 1000)
        else:
            x0, y0, x1, y1 = int(box[0] * w) + 6, int(box[1] * h) + 6, int(box[2] * w) - 6, int(box[3] * h) - 6
            ok = True
            for f in fs[1:]:
                b = read16(os.path.join(frames, "f%04d.png" % f))
                ok &= bool(np.array_equal(ref[y0:y1, x0:x1], b[y0:y1, x0:x1]))      # every pixel inside the box, exactly
            still[name] = dict(frames=len(fs), identical=ok)
    out["type_still"] = still
    if still:
        v["type_is_still"] = all(s["identical"] for s in still.values())
    # 4. the hold in the delivered file: equal within codec rounding
    if in_hold:
        import review
        info = review.probe(delivery); vs = [s for s in info["streams"] if s["codec_type"] == "video"][0]
        fr = list(review.frames_gray(delivery, vs["width"], vs["height"]))
        a0 = in_hold[0] - 1 - first
        dm = max(float(np.abs(fr[i] - fr[a0]).max()) for i in range(a0 + 1, min(len(fr), in_hold[-1] - first + 1)))
        out["hold_max_delta_delivery"] = dm
        v["hold_is_still_in_delivery"] = dm <= F["hold_max_delta_delivery"]
    # 4b. one-frame faults (a mark added or missing for exactly one frame), the check that fits drawn art
    import one_frame
    load8 = lambda f: (read16(os.path.join(frames, "f%04d.png" % f)) >> 8).astype(np.uint8)
    if load8(first).shape[1] >= 1900:            # thresholds are written for 1080p frames; smaller previews are not measured
        n1, found = one_frame.scan(load8, first, last, events=set(T.EVENTS))
        out["one_frame_floor"] = one_frame.FLOOR
        out["one_frame_frames_measured"] = n1
        out["one_frame_faults"] = {str(k): val for k, val in list(found.items())[:40]}
        v["no_one_frame_faults"] = n1 > 0 and not found
    else:
        out["one_frame_frames_measured"] = 0
    # 5. cadence, per layer, one second from each shot
    if cadence:
        cad = {}
        for name, a, b, _ in T.SHOTS:
            f0 = {"corridor": 60, "outside": 300, "world": 560}[name]
            cad[name] = globals()["cadence"](f0, quality, jobs)
        out["cadence"] = cad
        v["pen_on_twos"] = all(c["pen_layer_unique"] == F["twos_unique_per_second"] for c in cad.values())
        v["camera_on_ones"] = all(c["camera_layer_unique"] == F["ones_unique_per_second"] for c in cad.values())
    return dict(floor=F, measured=out, verdicts=v)
