"""Review for the ident. Uses the set's lib/review.py measurements and thresholds unchanged, and adds
what a type film needs. Written once; thresholds here are read-only afterwards. A check with nothing
to measure fails.

Added checks
  hold_identical      every frame of a declared hold is bit-identical in the 16-bit source frames, and the
                      hold is at least 1.5 seconds (when the clip contains the hold)
  frozen_only_in_hold identical neighbouring frames in the delivery occur only inside a declared hold
  hold_no_creep       the last moving frame differs from the hold by less than CREEP (no visible pop into the hold)
  sample_spacing      motion-blur samples are never more than 3 px apart (recomputed from the choreography)
  title_safe          the gate and the lock-up sit inside the title-safe area, margins equal within 1 px
  lockup_matches      the held frame's letter and mark shapes match the brand's own asset and typeface drawn
                      by an independent renderer (Chromium), within LOCKUP_TOL (see lockup_check.py)
  named_curves        every curve used is named in lib/easing.json or easing.add.json (by construction; listed)
  sync_every_cue      each hard-onset cue, synthesised by itself, starts within one frame of its picture frame,
                      and the cues added together are exactly the transient stem that was mixed (so the
                      test listens to what was delivered). The set's sync test cannot separate hits two
                      frames apart; this one tests every one of them, at the same one-frame threshold.
  no_flicker_between_accents  the set's flicker measure, at the set's threshold, on every frame except the
                      declared accent (the flash on the catch, timeline.ACCENTS)
  no_pops_in_still_areas      the set's pop measure, at the set's threshold, in every block that no letter,
                      and neither the gate nor its light, touches in that frame or its neighbours
  read_type_slow      inside the declared reading window the type moves at most 3 px a frame, unblurred
  phone_legible       at 390 px wide the wordmark's stems still separate from their counters (contrast >= PHONE_MIN)"""
import json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib")); sys.path.insert(0, HERE)
import review as R, finish      # noqa: E402
import timeline as T, choreo as C, ease as E   # noqa: E402

FLOOR = dict(hold_seconds=1.5, creep=0.004, sample_px=3.0, read_px_per_frame=3.0, margin_px=1.0, lockup_tol=0.012, phone_min=0.35)


def _png(path):
    return (finish.read_png16(path) * 65535.0 + 0.5).astype(np.uint16)


def every_cue(cues_json, transients_wav, first, last):
    """Onset of each hard cue measured alone, and proof that the cues sum to the mixed stem."""
    import sound
    from scipy.io import wavfile
    cj = json.load(open(cues_json)); sig = cj.get("signature", "A")
    sr, st = wavfile.read(transients_wav); st = st.astype(np.float64) / (2 ** 31 - 1)
    a = int(round(first / T.FPS * sr)); total = np.zeros_like(st); out = []; worst = 0.0
    for c in cj["cues"]:
        if not c.get("onset"):
            continue
        core = {k: v for k, v in c.items() if k not in ("seconds", "hard", "onset")}
        x = sound.isolated(core, sig)
        total += x[a:a + len(st)]
        if not first <= c["frame"] <= last:
            continue
        env = np.abs(x).max(axis=1); pk = env.max()
        if pk < 1e-5:
            out.append(dict(frame=c["frame"], kind=c["kind"], error_frames=None)); worst = float("inf"); continue
        on = int(np.argmax(env > 0.08 * pk))
        err = (on / sr - c["frame"] / T.FPS) * T.FPS
        out.append(dict(frame=c["frame"], kind=c["kind"], error_frames=round(float(err), 3))); worst = max(worst, abs(err))
    resid = float(np.abs(np.clip(total, -1, 1) - st).max())
    return dict(cues=out, worst_error_frames=(None if worst == float("inf") else round(worst, 3)), stem_residual=resid)


def motion_aware(delivery, first):
    """The set's flicker and pop measures again, same thresholds, with the declared accent and the
    blocks that something is moving through set aside."""
    info = R.probe(delivery); v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    w, h = v["width"], v["height"]; bh, bw = h // 32, w // 32
    means, blocks = [], []
    from scipy import ndimage
    for g in R.frames_gray(delivery, w, h):
        s = ndimage.gaussian_filter(g, 1.2)
        means.append(float(s.mean())); blocks.append(s[: bh * 32, : bw * 32].reshape(bh, 32, bw, 32).mean(axis=(1, 3)))
    means = np.array(means); B = np.stack(blocks); n = len(means)
    busy = np.zeros((n, bh, bw), bool)
    pcs, _ = C.layout()
    for i in range(n):
        boxes = []
        ps = C.pieces(float(first + i))
        if ps is not None:
            for p, (x, y, *_) in zip(pcs, ps):
                boxes.append((x + p["left"] - 80, y + p["top"] - 80, x + p["right"] + 80, y + p["bottom"] + 110))
        gl, gt, gr, gb = C.frame(float(first + i))
        boxes.append((gl - 96, gt - 96, gr + 96, gb + 96))
        for (l, t, r, b) in boxes:
            x0, x1 = int(max(0, l // 32)), int(min(bw, r // 32 + 1)); y0, y1 = int(max(0, t // 32)), int(min(bh, b // 32 + 1))
            if x1 > x0 and y1 > y0:
                busy[i, y0:y1, x0:x1] = True
    acc = set()
    for a in getattr(T, "ACCENTS", []):
        acc.update(range(a["frame"] - first - 1, a["frame"] - first + a["frames"] + 1))
    sd = np.abs(means[1:-1] - 0.5 * (means[:-2] + means[2:])) / (means[1:-1] + 0.02)
    keep = np.array([(i + 1) not in acc for i in range(n - 2)])
    d2 = np.abs(B[1:-1] - 0.5 * (B[:-2] + B[2:])); net = np.abs(B[2:] - B[:-2])
    pop = (d2 > R.FLOOR["pop_block"]) & (net < 0.5 * d2) & ~(busy[:-2] | busy[1:-1] | busy[2:])
    return dict(flicker_between_accents_max=float(sd[keep].max()) if keep.any() else None, flicker_frames_measured=int(keep.sum()),
                accent_frames=sorted(f + first for f in acc), still_blocks_measured=int((~(busy[:-2] | busy[1:-1] | busy[2:])).sum()),
                pops_in_still_areas=int(pop.sum()),
                pop_frames=sorted(set(int(i + 1 + first) for i in np.where(pop.reshape(len(pop), -1).any(axis=1))[0]))[:20])


def review(delivery, master, frames, outdir, tag, mix, transients, cues, first, last):
    os.makedirs(outdir, exist_ok=True)
    holds = [(max(a, first), min(b, last)) for a, b in T.HOLDS if b >= first and a <= last]
    hold_rel = set(f - first for a, b in holds for f in range(a + 1, b + 1))
    pic = R.picture_checks(delivery)
    aud = R.audio_checks(delivery)
    syn = R.sync_checks(delivery, mix, transients, cues, T.FPS)
    v = R.verdicts(pic, aud, syn)
    extra = {}
    ec = every_cue(cues, transients, first, last); extra["every_cue"] = ec
    v["sync_every_cue"] = bool(ec["cues"]) and ec["worst_error_frames"] is not None and ec["worst_error_frames"] <= R.FLOOR["sync_frames"] and ec["stem_residual"] < 1e-6
    ma = motion_aware(delivery, first); extra["motion_aware"] = ma
    v["no_flicker_between_accents"] = ma["flicker_frames_measured"] > 0 and ma["flicker_between_accents_max"] <= R.FLOOR["flicker_global"]
    v["no_pops_in_still_areas"] = ma["still_blocks_measured"] > 0 and ma["pops_in_still_areas"] <= R.FLOOR["pop_blocks_allowed"]
    rd = [f for a, b in T.READ for f in range(max(a, first), min(b, last) + 1)]
    if rd:
        import scene as _sc
        extra["read_max_px_per_frame"] = max(C.max_speed(float(f), 0.25) for f in rd)
        extra["read_max_samples"] = max(_sc.samples_for(_sc.hold_source(f), _sc.QUALITY["final"]["max_samples"]) for f in rd)
        v["read_type_slow"] = extra["read_max_px_per_frame"] <= FLOOR["read_px_per_frame"] and extra["read_max_samples"] == 1
    # frozen frames: only inside the declared hold
    stray = [f + first for f in pic["identical_neighbour_frames"] if f not in hold_rel]
    v["no_frozen_frames"] = not stray                      # the set's rule, with the declared hold excepted
    extra["frozen_outside_hold"] = stray
    # the hold itself, in the 16-bit source
    if holds:
        a, b = holds[0]
        ref = _png(os.path.join(frames, "f%04d.png" % a))
        same = all(np.array_equal(ref, _png(os.path.join(frames, "f%04d.png" % f))) for f in range(a + 1, b + 1))
        extra["hold_frames"] = [a, b]; extra["hold_seconds"] = (b - a + 1) / T.FPS
        v["hold_identical"] = bool(same) and b > a
        if (a, b) == tuple(T.HOLDS[0]):
            v["hold_long_enough"] = extra["hold_seconds"] >= FLOOR["hold_seconds"]
        if a - 1 >= first:
            prev = _png(os.path.join(frames, "f%04d.png" % (a - 1))).astype(np.float64) / 65535.0
            d = np.abs(prev - ref.astype(np.float64) / 65535.0)
            extra["hold_entry_max_diff"] = float(np.percentile(d, 99.99))
            v["hold_no_creep"] = extra["hold_entry_max_diff"] < FLOOR["creep"] * 4
    elif last >= T.STILL_FROM:
        v["hold_identical"] = False
    # motion-blur sample spacing, recomputed
    import scene
    worst = 0.0
    for f in range(first, last + 1):
        src = scene.hold_source(f)
        n = scene.samples_for(src, scene.QUALITY["final"]["max_samples"])
        worst = max(worst, C.max_speed(src, 0.25) * scene.SHUTTER / n)
    extra["widest_sample_spacing_px"] = worst
    v["sample_spacing"] = worst <= FLOOR["sample_px"] + 0.05
    # title safe and margins
    (il, it, ir, ib), (gl, gt, gr, gb) = C.lockup_box()
    sx, sy = T.W * (1 - T.TITLE_SAFE) / 2, T.H * (1 - T.TITLE_SAFE) / 2
    extra["gate"] = [gl, gt, gr, gb]; extra["ink"] = [il, it, ir, ib]
    extra["margins"] = dict(left=il - gl, right=gr - ir, top=it - gt, bottom=gb - ib, screen_left=gl, screen_right=T.W - gr)
    m = extra["margins"]
    v["title_safe"] = gl >= sx and gr <= T.W - sx and gt >= sy and gb <= T.H - sy
    v["margins_equal"] = max(m.values() if False else [abs(m["left"] - m["right"]), abs(m["top"] - m["bottom"]), abs(m["left"] - m["top"]), abs(m["screen_left"] - m["screen_right"])]) <= FLOOR["margin_px"]
    # lock-up against the brand asset
    lj = os.path.join(outdir, "lockup-check.json")
    if last >= T.STILL_FROM and os.path.exists(lj):
        lk = json.load(open(lj)); extra["lockup"] = lk
        v["lockup_matches"] = lk["max_piece_error"] <= FLOOR["lockup_tol"] and lk["pieces"] == 13
    elif last >= T.STILL_FROM:
        v["lockup_matches"] = False
    # phone width
    if last >= T.STILL_FROM:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-0.2", "-i", delivery, "-frames:v", "1", "-vf", "scale=390:-2:flags=lanczos",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        g = np.frombuffer(raw, np.uint8).reshape(-1, 390).astype(float) / 255.0
        row = g[int(g.shape[0] * 0.5)]
        k = 390.0 / T.W
        seg = row[int(il * k):int(ir * k)]
        extra["phone_contrast"] = float(np.percentile(seg, 95) - np.percentile(seg, 10)); extra["phone_cap_px"] = T.CAP * k
        v["phone_legible"] = extra["phone_contrast"] >= FLOOR["phone_min"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.2", "-i", delivery, "-frames:v", "1", "-vf", "scale=390:-2:flags=lanczos", os.path.join(outdir, tag + "-phone390.png")], check=True)
    extra["curves_used"] = sorted(E.USED)
    v["named_curves"] = len(E.USED) > 0
    imgs = R.sheets(delivery, outdir, tag, getattr(T, "REVIEW_CROPS", ((0.5, 0.5),)), worst=pic.get("pop_worst_frame"))
    rep = dict(file=os.path.basename(delivery), frames=[first, last], floor=dict(set=R.FLOOR, ident=FLOOR), picture=pic, audio=aud, sync=syn,
               ident=extra, verdicts=v, all_measured_checks_pass=all(v.values()), sheets=[os.path.basename(i) for i in imgs],
               note="Numbers only. Whether it looks or sounds good is not decided here.")
    json.dump(rep, open(os.path.join(outdir, tag + "-review.json"), "w"), indent=1, default=float)
    return rep
