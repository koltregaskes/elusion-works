#!/usr/bin/env python3
"""One command per film.

    python demos/motion-set/make.py axy-instrument --quality final
    python demos/motion-set/make.py axy-instrument --quality final --frames 16-87 --tag gate2-clip

Renders the frames (resumable: finished frames are kept), synthesises the sound from the same
timeline, finishes to a 10-bit master, encodes the H.264 delivery from that master, and runs the
review harness. Works the same on Linux and on macOS; a GPU is used when Blender can see one.
Needs: Python 3.11+, `pip install bpy numpy scipy`, and ffmpeg on the PATH."""
import argparse, importlib.util, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--scale", type=int, default=0)
    ap.add_argument("--skip-render", action="store_true")
    a = ap.parse_args()
    film = os.path.join(HERE, "films", a.film)
    T = load(os.path.join(film, "timeline.py"), "timeline")
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    tag = a.tag or ("%s-%s" % (a.film, a.quality))
    out = os.path.join(HERE, "out", a.film, a.quality)
    frames = os.path.join(out, "frames")
    os.makedirs(frames, exist_ok=True)
    scale = a.scale or (100 if a.quality == "final" else 50)

    if not a.skip_render:
        subprocess.run([sys.executable, os.path.join(film, "scene.py"), "--", "--quality", a.quality, "--frames", "%d-%d" % (first, last),
                        "--scale", str(scale), "--out", frames], check=True)
    missing = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(frames, "f%04d.png" % f))]
    if missing:
        sys.exit("missing %d frames, first %d: not finishing a partial render" % (len(missing), missing[0]))

    import finish, review
    wav = os.path.join(out, tag + ".mix.wav")
    subprocess.run([sys.executable, os.path.join(film, "sound.py"), wav, str(first), str(last)], check=True)
    wavn = os.path.join(out, tag + ".wav")
    loud = finish.normalise(wav, wavn)
    mov = os.path.join(out, tag + ".master.mov")
    finish.master(frames, first, last, T.FPS, mov, holds=getattr(T, "HOLDS", ()), look=getattr(T, "FINISH", None))
    mp4 = os.path.join(out, tag + ".mp4")
    finish.deliver(mov, wavn, mp4)
    rep = review.review(mp4, os.path.join(out, "review"), tag, mix_wav=wavn, transients_wav=wav.replace(".wav", ".transients.wav"),
                        cues_json=wav.replace(".wav", ".cues.json"), fps=T.FPS, crops=getattr(T, "REVIEW_CROPS", ((0.5, 0.5),)),
                        allowed_black=[f - first for f in getattr(T, "BLACK_FRAMES", ()) if first <= f <= last])
    print(json.dumps(dict(loudness=loud, verdicts=rep["verdicts"], all_pass=rep["all_measured_checks_pass"]), indent=1))
    print("master  ", mov); print("delivery", mp4)


if __name__ == "__main__":
    main()
