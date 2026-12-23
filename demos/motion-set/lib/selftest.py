"""Prove the review harness can fail. Takes a clean delivery and breaks it three ways:
a single flashed frame, a small bright speck for one frame, and audio slipped by three frames.
Each fault must flip its own check from pass to fail. Usage: selftest.py DELIVERY.mp4 MIX.wav TRANSIENTS.wav CUES.json"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review


def run(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def main(mp4, mix, trans, cues):
    d = tempfile.mkdtemp(prefix="selftest-")
    fps = json.load(open(cues))["fps"]
    base = review.review(mp4, d, "clean", mix, trans, cues, fps)["verdicts"]
    res = {}
    f = os.path.join(d, "flash.mp4")
    run("-i", mp4, "-vf", "eq=brightness=0.25:enable='eq(n,6)'", "-c:v", "libx264", "-crf", "12", "-c:a", "copy", f)
    v = review.review(f, d, "flash", mix, trans, cues, fps)["verdicts"]
    res["flashed_frame"] = dict(before=(base["no_global_flicker"], base["no_pops"]), after=(v["no_global_flicker"], v["no_pops"]),
                                caught=base["no_global_flicker"] and base["no_pops"] and not (v["no_global_flicker"] and v["no_pops"]))
    f = os.path.join(d, "speck.mp4")
    run("-i", mp4, "-vf", "drawbox=x=iw/3:y=ih/3:w=6:h=6:color=white:t=fill:enable='eq(n,7)'", "-c:v", "libx264", "-crf", "8", "-c:a", "copy", f)
    v = review.review(f, d, "speck", mix, trans, cues, fps)["verdicts"]
    res["firefly"] = dict(before=base["no_fireflies"], after=v["no_fireflies"], caught=base["no_fireflies"] and not v["no_fireflies"])
    f = os.path.join(d, "slip.mp4")
    run("-i", mp4, "-af", "adelay=%d:all=1" % round(3000 / fps), "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", f)
    v = review.review(f, d, "slip", mix, trans, cues, fps)["verdicts"]
    res["audio_slip_3_frames"] = dict(before=base["sync_delivery"], after=v["sync_delivery"], caught=base["sync_delivery"] and not v["sync_delivery"])
    res["all_faults_caught"] = all(r["caught"] for r in res.values())
    print(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    r = main(*sys.argv[1:5])
    sys.exit(0 if r["all_faults_caught"] else 1)
