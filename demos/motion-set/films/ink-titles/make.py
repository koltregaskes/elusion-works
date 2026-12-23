#!/usr/bin/env python3
"""One command for this film (the set's make.py finishes for photoreal work; a drawing needs its own
finish: no halation, no vignette, no grain, and a declared hold).

    python demos/motion-set/films/ink-titles/make.py --quality preview
    python demos/motion-set/films/ink-titles/make.py --quality final
    python demos/motion-set/films/ink-titles/make.py --quality final --frames 248-319 --tag gate2-clip

Same arguments as the set's make.py. Renders the frames (resumable), synthesises the sound from the
same timeline (mix A, B or C), writes a 10-bit ProRes master, encodes the H.264 delivery from that
master and runs the review: the set's measuring harness plus this film's own checks.
Needs Python 3.11+, `pip install skia-python fonttools numpy scipy`, and ffmpeg on the PATH.
Works the same on Linux and on macOS (Apple Silicon wheels exist for all four packages)."""
import argparse, glob, json, os, shutil, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib")); sys.path.insert(0, HERE)
import finish, review                 # noqa: E402  (the set's library, used unchanged)
import timeline as T                  # noqa: E402
import ink_review                     # noqa: E402


def master(frames_dir, first, last, fps, out_mov):
    """16-bit frames straight to 10-bit ProRes 422 HQ. Nothing is added to a drawing on the way."""
    lst = os.path.join(frames_dir, "_list.txt")
    with open(lst, "w") as fh:
        for f in range(first, last + 1):
            fh.write("file 'f%04d.png'\nduration %.8f\n" % (f, 1.0 / fps))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-r", str(fps), "-f", "concat", "-safe", "0", "-i", lst, "-r", str(fps),
                    "-vf", "scale=1920:1080:flags=neighbor:out_color_matrix=bt709:out_range=tv,format=yuv422p10le", "-c:v", "prores_ks", "-profile:v", "3",
                    "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out_mov], check=True)


def deliver(master_mov, wav, out_mp4, crf=14, key_at=None):
    """key_at: seconds into the clip where a hold begins. A key frame there lets the encoder repeat the held
    picture exactly instead of refining it over several frames, which reads as a faint shimmer."""
    key = ["-force_key_frames", "%.5f" % key_at] if key_at is not None and key_at > 0 else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", master_mov, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "libx264", "-preset", "slow", "-tune", "animation", "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", *key,
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", out_mp4], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film", nargs="?", default="ink-titles")
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--scale", type=int, default=0)
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--mix", default="A", choices=["A", "B", "C"])
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--no-cadence", action="store_true", help="skip the per-layer cadence renders (they take a few minutes)")
    a = ap.parse_args()
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    tag = a.tag or ("ink-titles-%s" % a.quality)
    out = os.path.join(SET, "out", "ink-titles", a.quality)
    frames = os.path.join(out, "frames")
    os.makedirs(frames, exist_ok=True)
    scale = a.scale or (100 if a.quality == "final" else 50)
    if not a.skip_render:
        subprocess.run([sys.executable, os.path.join(HERE, "scene.py"), "--", "--quality", a.quality, "--frames", "%d-%d" % (first, last),
                        "--scale", str(scale), "--out", frames, "--jobs", str(a.jobs)], check=True)
    missing = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(frames, "f%04d.png" % f))]
    if missing:
        sys.exit("missing %d frames, first %d: not finishing a partial render" % (len(missing), missing[0]))

    wav = os.path.join(out, "%s.mix%s.wav" % (tag, a.mix))
    subprocess.run([sys.executable, os.path.join(HERE, "sound.py"), wav, str(first), str(last), "--mix", a.mix], check=True)
    wavn = os.path.join(out, "%s.%s.wav" % (tag, a.mix))
    loud = finish.normalise(wav, wavn)
    mov = os.path.join(out, tag + ".master.mov")
    master(frames, first, last, T.FPS, mov)
    mp4 = os.path.join(out, "%s.%s.mp4" % (tag, a.mix))
    deliver(mov, wavn, mp4, key_at=(T.HOLD[0] - first) / float(T.FPS) if first <= T.HOLD[0] <= last else None)

    rdir = os.path.join(out, "review")
    rep = review.review(mp4, rdir, tag, mix_wav=wavn, transients_wav=wav.replace(".wav", ".transients.wav"),
                        cues_json=wav.replace(".wav", ".cues.json"), fps=T.FPS, crops=T.REVIEW_CROPS, allowed_black=())
    own = ink_review.checks(frames, mp4, first, last, scale, rdir, tag, quality=a.quality, cadence=not a.no_cadence, jobs=a.jobs)
    v = dict(rep["verdicts"]); v.update(own["verdicts"])
    # the set's check knows nothing of declared holds; this film replaces it with a stricter pair:
    # no identical neighbours outside the declared hold, and every frame inside it identical.
    v["no_frozen_frames_set_harness_raw"] = v.pop("no_frozen_frames")
    # the set's block-pop and firefly detectors are tuned for render noise and fire on a hard ink line
    # crossing a block under a moving camera. They are recorded, not counted: not valid for drawn art,
    # replaced by no_one_frame_faults (one_frame.py, proved by one_frame_proof.py). If that check did
    # not run (frames smaller than 1080p), the raw set checks count again.
    not_counted = ["no_frozen_frames_set_harness_raw"]
    if "no_one_frame_faults" in v:
        v["no_pops_set_harness_raw_not_valid_for_drawn_art"] = v.pop("no_pops")
        v["no_fireflies_set_harness_raw_not_valid_for_drawn_art"] = v.pop("no_fireflies")
        not_counted += ["no_pops_set_harness_raw_not_valid_for_drawn_art", "no_fireflies_set_harness_raw_not_valid_for_drawn_art"]
    import sound_check
    snd = sound_check.check(wavn, wav.replace(".wav", ".cues.json"))
    for k, ok in snd["pass"].items():                   # read by numbers only: nobody has heard it yet
        v["sound_%s" % k] = ok
    own["sound_check"] = snd
    import strobe_check
    stb = strobe_check.check(first, last)               # the camera move against every repeating row
    v["no_strobing_rows"] = stb["ok"]
    own["strobe_check"] = stb
    report = dict(tag=tag, mix=a.mix, loudness=loud, set_harness=rep, ink=own, verdicts=v, not_counted=not_counted,
                  all_pass=all(val for k, val in v.items() if k not in not_counted))
    json.dump(report, open(os.path.join(rdir, tag + "-ink-review.json"), "w"), indent=1)
    print(json.dumps(dict(loudness=loud, verdicts=v, all_pass=report["all_pass"]), indent=1))
    print("master  ", mov); print("delivery", mp4); print("review  ", rdir)


if __name__ == "__main__":
    main()
