#!/usr/bin/env python3
"""One command for the News Atlas explainer. Same arguments as the set's make.py.

    python demos/motion-set/films/atlas-explainer/make.py --quality preview
    python demos/motion-set/films/atlas-explainer/make.py --quality final
    python demos/motion-set/films/atlas-explainer/make.py --quality final --frames 996-1085 --tag gate2-fold
    python demos/motion-set/films/atlas-explainer/make.py --quality final --rebuild-fixture   # fetch the recorded source files, rebuild the fixture, then render

Why this film has its own make script: the set's finishing adds halation, vignette and moving grain,
which suit a photographed object but would blur fine lettering and make a hold impossible to prove.
This one masters the frames as rendered (they carry their own fixed dither), accepts declared holds,
renders in parallel on the CPU and builds three alternative sound mixes.

Needs: Python 3.11+, ffmpeg on the PATH, `pip install numpy scipy skia-python uharfbuzz fonttools`.
On Linux, Skia also needs libEGL (`apt-get install libegl1`). Runs the same on macOS with Apple Silicon:
every dependency ships an arm64 wheel and nothing uses a GPU.
"""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib"))
sys.path.insert(0, HERE)


def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def master(frames, first, last, fps, out_mov):
    """10-bit ProRes 422 HQ straight from the 16-bit frames. No grain, no glow: a hold stays a hold."""
    run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", str(first), "-i", os.path.join(frames, "f%04d.png"),
         "-frames:v", str(last - first + 1), "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int", out_mov])


def finish_sound(finish, wav, wavn, mov, mp4):
    """Loudness and peak are judged on the delivered file, not the WAV: the AAC encode lifts peaks a little,
    so the limiter ceiling is lowered until the delivery itself holds both targets."""
    import numpy as np
    from scipy.io import wavfile
    import synth
    sr, x = wavfile.read(wav)
    x = x.astype(np.float64) / (2 ** 31 - 1)
    ceiling = finish.PEAK_CEILING_DBTP - 0.6
    m = None
    for _ in range(12):
        y = synth.soft_limit(x, ceiling_db=ceiling)
        wavfile.write(wavn, sr, (np.clip(y, -1, 1) * (2 ** 31 - 1)).astype(np.int32))
        probe = wavn + ".probe.m4a"
        run(["ffmpeg", "-v", "error", "-y", "-i", wavn, "-c:a", "aac", "-b:a", "256k", probe])
        m = finish.measure(probe); os.remove(probe)
        err = finish.TARGET_LUFS - m["integrated_lufs"]
        peak_ok = m["true_peak_dbtp"] <= finish.PEAK_CEILING_DBTP - 0.1
        if abs(err) <= 0.15 and peak_ok:
            break
        if not peak_ok:
            ceiling -= 0.3
        if abs(err) > 0.15:
            x = x * 10 ** (err / 20)
    finish.deliver(mov, wavn, mp4)
    return finish.measure(mp4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film", nargs="?", default="atlas-explainer")
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--scale", type=int, default=0)
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--rebuild-fixture", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()
    if a.rebuild_fixture:
        run([sys.executable, os.path.join(HERE, "data", "build_fixture.py")])
    import timeline as T
    import finish
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    tag = a.tag or ("atlas-explainer-%s" % a.quality)
    out = os.path.join(SET, "out", "atlas-explainer", a.quality)
    frames = os.path.join(out, "frames")
    scale = a.scale or (100 if a.quality == "final" else 50)
    if not a.skip_render:
        if os.path.isdir(frames) and not os.environ.get("ATLAS_RESUME"):
            shutil.rmtree(frames)
        os.makedirs(frames, exist_ok=True)
        run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import geo, lettering; geo.textures(); [lettering._font(s) for s in lettering.STYLES]" % HERE])
        ps = [subprocess.Popen([sys.executable, os.path.join(HERE, "scene.py"), "--", "--quality", a.quality, "--frames", "%d-%d" % (first, last),
                                "--scale", str(scale), "--out", frames, "--part", "%d/%d" % (k, a.jobs)]) for k in range(a.jobs)]
        if any(p.wait() for p in ps):
            sys.exit("a render worker failed")
    missing = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(frames, "f%04d.png" % f))]
    if missing:
        sys.exit("missing %d frames, first %d: not finishing a partial render" % (len(missing), missing[0]))
    for name in ("labels", "tracks"):                       # merge the workers' logs for the review
        rows = {}
        for k in range(64):
            p = os.path.join(frames, "%s.%d.jsonl" % (name, k))
            if os.path.exists(p):
                for line in open(p):
                    r = json.loads(line); rows[r["frame"]] = line
        with open(os.path.join(out, "%s.%s.jsonl" % (tag, name)), "w") as fh:
            fh.writelines(rows[f] for f in sorted(rows) if first <= f <= last)

    mov = os.path.join(out, tag + ".master.mov")
    master(frames, first, last, T.FPS, mov)
    loud = {}
    for mix in ("A", "B", "C"):
        wav = os.path.join(out, "%s.mix%s.raw.wav" % (tag, mix))
        run([sys.executable, os.path.join(HERE, "sound.py"), wav, str(first), str(last), "--mix", mix])
        wavn = os.path.join(out, "%s.mix%s.wav" % (tag, mix))
        loud[mix] = finish_sound(finish, wav, wavn, mov, os.path.join(out, "%s.mix%s.mp4" % (tag, mix)))
    mp4 = os.path.join(out, tag + ".mp4")
    shutil.copyfile(os.path.join(out, tag + ".mixA.mp4"), mp4)

    import review_atlas
    rep = review_atlas.review(out, tag, first, last, scale)
    print(json.dumps(dict(loudness=loud, verdicts=rep["verdicts"], all_pass=rep["all_measured_checks_pass"]), indent=1))
    print("master  ", mov); print("delivery", mp4, "(mix A; also .mixB.mp4 and .mixC.mp4)")


if __name__ == "__main__":
    main()
