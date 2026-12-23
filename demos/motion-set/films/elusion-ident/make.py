"""One command for the Elusion Works ident (the reflection).

    python make.py film            the 14 second film, signature A
    python make.py sting           the two-second sting
    python make.py film --signature B      the same picture with another signature
    python make.py film --skip-render      finish and review frames that are already rendered

Renders the frames (Cycles on the CPU, resumable), builds the sound from the picture's timeline, levels it
to -14 LUFS, makes a 10-bit ProRes master and an H.264 delivery from that master, then reviews the result.
Needs Python 3.11+, ffmpeg on the PATH, and `pip install bpy numpy scipy pillow fonttools`; lockup.py also
needs Node with Playwright and Chromium once, to draw the brand lock-up. Nothing here is specific to Linux:
the same commands run on macOS on Apple Silicon (not run there by this lane)."""
import argparse, glob, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib")); sys.path.insert(0, HERE)
OUT = os.path.join(SET, "out", "elusion-ident", "reflection")
SAMPLES = 32


def master(frames, n, fps, out_mov):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.join(frames, "f%04d.png"), "-frames:v", str(n),
                    "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out_mov], check=True)


def hold_check(frames, cut):
    """The hold is proved by identical frames: every frame from hold_from to the end has the same bytes."""
    import timeline as T
    c = T.CUTS[cut]
    h = {hashlib.sha256(open(os.path.join(frames, "f%04d.png" % f), "rb").read()).hexdigest() for f in range(c["hold_from"], c["frames"])}
    n = c["frames"] - c["hold_from"]
    return dict(identical=len(h) == 1, frames=n, seconds=round(n / T.FPS, 3), from_catch_s=round((c["frames"] - c["catch"]) / T.FPS, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cut", nargs="?", default="film", choices=["film", "sting", "test"])
    ap.add_argument("--signature", default="A", choices=["A", "B", "C"]); ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--frames-dir", default=""); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    import timeline as T, finish, review, review_idea
    c = T.CUTS[a.cut]; n = c["frames"]
    frames = a.frames_dir or os.path.join(OUT, a.cut); os.makedirs(frames, exist_ok=True)
    tag = a.tag or ("elusion-ident" + ("" if a.cut == "film" else "-" + a.cut) + ("" if a.signature == "A" else "-" + a.signature))
    if not os.path.exists(os.path.join(OUT, "lockup.png")):
        subprocess.run([sys.executable, os.path.join(HERE, "lockup.py"), os.path.join(OUT, "lockup.png")], check=True)
    if not a.skip_render:
        subprocess.run([sys.executable, os.path.join(HERE, "scene.py"), "--out", frames, "--cut", a.cut, "--frames", "0-%d" % (n - 1), "--samples", str(SAMPLES)], check=True)
    have = len(glob.glob(os.path.join(frames, "f*.png")))
    if have < n:
        sys.exit("%d of %d frames rendered: not finishing a part-made cut" % (have, n))
    fin = os.path.join(OUT, "finish"); os.makedirs(fin, exist_ok=True)
    wav = os.path.join(fin, tag + ".mix.wav")
    subprocess.run([sys.executable, os.path.join(HERE, "sound.py"), wav, a.cut, a.signature], check=True)
    wavn = os.path.join(fin, tag + ".wav"); loud = finish.normalise(wav, wavn)
    mov = os.path.join(fin, tag + ".master.mov"); master(frames, n, T.FPS, mov)
    mp4 = os.path.join(fin, tag + ".mp4"); finish.deliver(mov, wavn, mp4, crf=15)
    rep = review.review(mp4, os.path.join(fin, "review"), tag, wavn, wav.replace(".wav", ".transients.wav"), wav.replace(".wav", ".cues.json"), fps=T.FPS)
    idea = review_idea.main(frames, os.path.join(frames, "f%04d.png" % (n - 1)), T.FPS, os.path.join(fin, "review", tag + ".idea.json"))
    hold = hold_check(frames, a.cut)
    res = dict(loudness=loud, hold=hold, legible_seconds=idea["legible_seconds"], first_legible_s=idea["first_legible_s"],
               empty_share=idea["empty_share"], verdicts=rep.get("verdicts"))
    json.dump(res, open(os.path.join(fin, "review", tag + ".summary.json"), "w"), indent=1)
    print(json.dumps(res, indent=1)); print("master  ", mov); print("delivery", mp4)


if __name__ == "__main__":
    main()
