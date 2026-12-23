"""Measures the sound of the Rooms OS film. Numbers only: whether it sounds good is not decided here.

Usage: python soundcheck.py OUTDIR [clip_first clip_last]
For each mix (A, B, C), over the whole built range and over the clip (default: the hinge, frames 300 to 479):
 1. renders with sound.py (twice, to compare bytes), normalises with lib/finish.normalise, measures
 2. sync by lib/review.sync_checks on the transient stem, and a stricter check of every transient
    cue rendered alone (which also covers the cues too close together for the library check)
 3. silence by lib/review.audio_checks (ffmpeg silencedetect at the FLOOR thresholds)
 4. sha256 of both runs
 5. a per-cue table from each cue rendered alone through the same chain: peak after normalisation,
    spectral centroid (whole cue, and the first 30 ms of a transient), duration above -60 dBFS
Writes OUTDIR/soundcheck.json and prints a summary."""
import hashlib, json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
sys.path.insert(0, HERE)
import finish, review      # noqa: E402
import sound               # noqa: E402
import timeline as T       # noqa: E402

SR = sound.SR
SOUND = os.path.join(HERE, "sound.py")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read(path):
    _, x = wavfile.read(path)
    return x.astype(np.float64) / (2 ** 31 - 1)


def dbfs(v):
    return round(float(20 * np.log10(max(v, 1e-12))), 1)


def limiting(want, got):
    """Most the limiter took off any sample that matters (louder than -40 dBFS before limiting), in dB."""
    w = np.abs(want).max(axis=1); g = np.abs(got).max(axis=1)
    k = w > 0.01
    return round(float(max(0.0, 20 * np.log10(np.max(w[k] / np.maximum(g[k], 1e-9))))), 2) if k.any() else 0.0


def render(out, rng, mix):
    cmd = [sys.executable, SOUND, out] + ([str(rng[0]), str(rng[1])] if rng else []) + ["--mix", mix]
    subprocess.run(cmd, check=True, capture_output=True)
    return [out, out.replace(".wav", ".transients.wav"), out.replace(".wav", ".cues.json")]


def solo_table(mix, first, gain):
    """Each cue alone through the same chain, scaled by the normalisation gain."""
    rows, worst = [], 0.0
    for i, c in enumerate(T.CUES):
        x, _, placed = sound.build(0, sound.LAST, mix, solo=i)
        x = x * gain
        mono = np.abs(x).max(axis=1)
        peak = mono.max()
        j0 = int(round(c["frame"] / T.FPS * SR))
        above = np.where(mono > 1e-3)[0]
        dur = (above[-1] - j0) / SR if len(above) else 0.0
        seg = x[j0: j0 + max(2048, int(min(dur, 4.0) * SR))].sum(axis=1)
        spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        freq = np.fft.rfftfreq(len(seg), 1.0 / SR)
        row = dict(frame=c["frame"], kind=c["kind"], tag=c.get("room") or c.get("key") or "", hard=placed[i]["hard"],
                   peak_dbfs=dbfs(peak), centroid_hz=int(round(float((spec * freq).sum() / (spec.sum() + 1e-30)))),
                   seconds_above_minus60=round(float(dur), 2))
        if placed[i]["transient"]:
            a = max(0, j0 - int(4 / T.FPS * SR)); b = j0 + int(4 / T.FPS * SR)
            w = mono[a:b]
            on = a + int(np.argmax(w > 0.08 * mono[j0: j0 + int(sound.HEAD * SR)].max()))
            row["onset_error_frames"] = round((on - j0) / SR * T.FPS, 3)
            att = x[j0: j0 + int(0.03 * SR)].sum(axis=1)
            sa = np.abs(np.fft.rfft(att * np.hanning(len(att)))) ** 2
            row["attack_centroid_hz"] = int(round(float((sa * np.fft.rfftfreq(len(att), 1.0 / SR)).sum() / (sa.sum() + 1e-30))))
            worst = max(worst, abs(row["onset_error_frames"]))
        rows.append(row)
    return rows, worst


def main(outdir, clip):
    os.makedirs(outdir, exist_ok=True)
    report = dict(fps=T.FPS, built=list(T.BUILT), clip=list(clip), floor={k: review.FLOOR[k] for k in
                  ("lufs_target", "lufs_tolerance", "true_peak_max", "silence_db", "silence_seconds", "sync_frames")}, runs=[])
    for mix in sorted(sound.MIXES):
        for tag, rng in (("full", None), ("hinge", clip)):
            base = os.path.join(outdir, "rooms-%s-%s" % (tag, mix))
            files = render(base + ".wav", rng, mix)
            first = [sha(f) for f in files]
            again = render(base + ".again.wav", rng, mix)
            same = first[:2] == [sha(f) for f in again[:2]] and json.load(open(files[2])) == json.load(open(again[2]))
            for f in again:
                os.remove(f)
            raw = read(files[0])
            pre = finish.measure(files[0])
            norm = base + ".norm.wav"
            m = finish.normalise(files[0], norm)
            y = read(norm)
            gain = float((raw * y).sum() / ((raw * raw).sum() + 1e-30))
            aud = review.audio_checks(norm)
            syn = review.sync_checks(norm, norm, files[1], files[2], T.FPS)
            run = dict(mix=mix, range=tag, frames=[rng[0], rng[1]] if rng else [0, sound.LAST], seconds=round(len(raw) / SR, 3),
                       before_normalise=pre, after_normalise=m, normalise_gain_db=round(20 * np.log10(gain), 2),
                       sample_peak_dbfs=dbfs(np.abs(y).max()), clipped_samples=int((np.abs(y) >= 0.999).sum()),
                       limiter_max_reduction_db=limiting(raw * gain, y), stereo_correlation=round(float(np.corrcoef(y[:, 0], y[:, 1])[0, 1]), 2),
                       mono_fold_down_db=round(float(10 * np.log10((y.mean(axis=1) ** 2).mean() / (y ** 2).mean())), 2),
                       silences=aud["silences"], sync_hard_cues=syn["hard_cues"], sync_worst_frames=syn["worst_cue_error_frames"],
                       sync_onsets=syn["cue_onsets"], deterministic=same, sha256=dict(zip(("wav", "transients"), first[:2])))
            run["pass"] = dict(loudness=abs(m["integrated_lufs"] - review.FLOOR["lufs_target"]) <= review.FLOOR["lufs_tolerance"],
                               true_peak=m["true_peak_dbtp"] <= review.FLOOR["true_peak_max"], no_silence=not aud["silences"],
                               sync=syn["hard_cues"] > 0 and syn["worst_cue_error_frames"] is not None and syn["worst_cue_error_frames"] <= review.FLOOR["sync_frames"],
                               deterministic=same, no_clipping=run["clipped_samples"] == 0)
            if tag == "full":
                rows, worst = solo_table(mix, 0, gain)
                run["cues"] = rows
                run["all_transients_worst_frames"] = worst
                run["quietest_cue_peak_dbfs"] = min(r["peak_dbfs"] for r in rows)
                run["pass"]["every_cue_audible"] = run["quietest_cue_peak_dbfs"] > -50.0
            report["runs"].append(run)
            print("%s %-5s  %6.1f LUFS  %5.1f dBTP  LRA %4.1f  gain %+5.2f dB  limiter %4.2f dB  sync %s fr (%d cues)  silences %d  same bytes %s  %s"
                  % (mix, tag, m["integrated_lufs"], m["true_peak_dbtp"], m["lra_lu"], run["normalise_gain_db"], run["limiter_max_reduction_db"],
                     syn["worst_cue_error_frames"], syn["hard_cues"], len(aud["silences"]), same, "PASS" if all(run["pass"].values()) else "FAIL " + str([k for k, v in run["pass"].items() if not v])))
            if tag == "full":
                print("   every transient cue alone: worst onset error %.3f frames; quietest cue %.1f dBFS" % (run["all_transients_worst_frames"], run["quietest_cue_peak_dbfs"]))
                for r in run["cues"]:
                    print("   %4d %-7s %-10s peak %6.1f dBFS  centroid %5d Hz  %5.2f s%s" % (r["frame"], r["kind"], r["tag"], r["peak_dbfs"], r["centroid_hz"],
                          r["seconds_above_minus60"], ("  onset %+.3f fr, first 30 ms centroid %d Hz%s" % (r["onset_error_frames"], r["attack_centroid_hz"], "" if r["hard"] else " (not in stem)")) if "onset_error_frames" in r else ""))
    report["all_pass"] = all(all(r["pass"].values()) for r in report["runs"])
    json.dump(report, open(os.path.join(outdir, "soundcheck.json"), "w"), indent=1)
    print("all pass:", report["all_pass"])
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    c = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (300, min(479, sound.LAST))     # the hinge clip
    sys.exit(main(sys.argv[1], c))
