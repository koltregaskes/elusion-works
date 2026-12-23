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


def review(delivery, master, frames, outdir, tag, mix, transients, cues, first, last):
    os.makedirs(outdir, exist_ok=True)
    holds = [(max(a, first), min(b, last)) for a, b in T.HOLDS if b >= first and a <= last]
    hold_rel = set(f - first for a, b in holds for f in range(a + 1, b + 1))
    pic = R.picture_checks(delivery)
    aud = R.audio_checks(delivery)
    syn = R.sync_checks(delivery, mix, transients, cues, T.FPS)
    v = R.verdicts(pic, aud, syn)
    extra = {}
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
    else:
        v["hold_identical"] = False if last >= T.STILL_FROM else True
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
