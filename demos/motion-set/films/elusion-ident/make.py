#!/usr/bin/env python3
"""One command for this film, taking the same arguments as the set's make.py:

    python demos/motion-set/films/elusion-ident/make.py --quality final
    python demos/motion-set/films/elusion-ident/make.py --quality final --frames 600-779 --tag gate2-clip
    python demos/motion-set/films/elusion-ident/make.py --quality final --signature B

Why its own: the set's make.py finishes every frame with halation, vignette and moving grain (right for
the photoreal film, wrong on type) and its review has no notion of a declared hold. This script uses the
set's loudness, delivery, measuring and sheet code unchanged, masters the 16-bit frames untouched, and
adds the checks a type film needs. Needs Python 3.11+, ffmpeg on the PATH and
`pip install numpy scipy skia-python fonttools uharfbuzz pillow` (Linux also needs libEGL: libegl1)."""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib")); sys.path.insert(0, HERE)


def master(frames, first, last, fps, out_mov):
    """16-bit frames to a 10-bit ProRes 422 HQ master, nothing added."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", str(first), "-i", os.path.join(frames, "f%04d.png"),
                    "-frames:v", str(last - first + 1), "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int", out_mov], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film", nargs="?", default="elusion-ident")
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default=""); ap.add_argument("--tag", default="")
    ap.add_argument("--scale", type=int, default=0); ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--signature", default="A", choices=["A", "B", "C"])
    a = ap.parse_args()
    import timeline as T, finish, review, review_ident
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else (0, T.DURATION - 1))
    tag = a.tag or ("elusion-ident-%s" % a.quality)
    if a.signature != "A":
        tag += "-" + a.signature
    out = os.path.join(SET, "out", "elusion-ident", a.quality); frames = os.path.join(out, "frames")
    os.makedirs(frames, exist_ok=True)
    if not a.skip_render:
        subprocess.run([sys.executable, os.path.join(HERE, "scene.py"), "--", "--quality", a.quality, "--frames", "%d-%d" % (first, last), "--out", frames], check=True)
    missing = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(frames, "f%04d.png" % f))]
    if missing:
        sys.exit("missing %d frames, first %d: not finishing a partial render" % (len(missing), missing[0]))
    wav = os.path.join(out, tag + ".mix.wav")
    subprocess.run([sys.executable, os.path.join(HERE, "sound.py"), wav, str(first), str(last), a.signature], check=True)
    wavn = os.path.join(out, tag + ".wav")
    loud = finish.normalise(wav, wavn)
    mov = os.path.join(out, tag + ".master.mov"); master(frames, first, last, T.FPS, mov)
    mp4 = os.path.join(out, tag + ".mp4"); finish.deliver(mov, wavn, mp4, crf=15)
    rep = review_ident.review(mp4, mov, frames, os.path.join(out, "review"), tag, wavn, wav.replace(".wav", ".transients.wav"),
                              wav.replace(".wav", ".cues.json"), first, last)
    print(json.dumps(dict(loudness=loud, verdicts=rep["verdicts"], all_pass=rep["all_measured_checks_pass"]), indent=1))
    print("master  ", mov); print("delivery", mp4)


if __name__ == "__main__":
    main()
