"""Review harness: measures a rendered film or clip and writes sheets a person can look at.

Nothing here passes by default. A check with nothing to measure reports FAIL, not PASS."""
import json, os, subprocess, sys
import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finish  # noqa: E402

# thresholds: written once, then read-only. Add checks freely; never loosen one of these.
FLOOR = dict(
    min_width=1920, min_height=1080,
    black_mean=0.004,            # mean luma below this is a black frame
    flicker_global=0.015,        # frame-to-frame second difference of mean luma, as a fraction of mean luma
    pop_block=0.045,             # a 32x32 block that jumps and returns by more than this (0..1) in one frame
    pop_blocks_allowed=0,
    firefly_delta=0.30,          # a pixel this much brighter than both neighbours in time and its 3x3 median
    fireflies_allowed=0,
    lufs_target=-14.0, lufs_tolerance=0.5, true_peak_max=-1.0,
    silence_db=-60.0, silence_seconds=0.25,
    sync_frames=1.0,
)


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def frames_gray(path, w, h):
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray16le", "-"], stdout=subprocess.PIPE)
    n = w * h * 2
    while True:
        b = proc.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint16).reshape(h, w).astype(np.float32) / 65535.0
    proc.wait()


def picture_checks(path, allowed_black=(), smooth=1.2):
    info = probe(path)
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    w, h = v["width"], v["height"]
    num, den = [int(x) for x in v["r_frame_rate"].split("/")]
    avg_n, avg_d = [int(x) for x in v["avg_frame_rate"].split("/")]
    res = dict(width=w, height=h, fps=num / den, constant_frame_rate=(num * avg_d == avg_n * den),
               pix_fmt=v.get("pix_fmt"), codec=v.get("codec_name"))
    means, blocks, prev2, prev1 = [], [], None, None
    fire, identical, n = [], [], 0
    bh, bw = h // 32, w // 32
    for g in frames_gray(path, w, h):
        # grain is deliberate and changes every frame; measure the picture underneath it
        s = ndimage.gaussian_filter(g, smooth)
        means.append(float(s.mean()))
        blocks.append(s[: bh * 32, : bw * 32].reshape(bh, 32, bw, 32).mean(axis=(1, 3)))
        if prev1 is not None and np.array_equal(g, prev1[0]):
            identical.append(n)
        if prev2 is not None:
            mid = prev1[1]
            d = mid - np.maximum(prev2[1], s)
            cand = d > FLOOR["firefly_delta"]
            if cand.any():
                med = ndimage.median_filter(mid, 5)
                cnt = int((cand & (mid - med > FLOOR["firefly_delta"] * 0.66)).sum())
                if cnt:
                    fire.append((n - 1, cnt))
        prev2, prev1 = prev1, (g, s)
        n += 1
    means = np.array(means); B = np.stack(blocks)
    res["frames"] = n
    res["duration_s"] = n * den / num
    res["black_frames"] = [int(i) for i in np.where(means < FLOOR["black_mean"])[0] if int(i) not in set(allowed_black)]
    res["identical_neighbour_frames"] = identical
    if n >= 3:
        sd = np.abs(means[1:-1] - 0.5 * (means[:-2] + means[2:])) / (means[1:-1] + 0.02)
        res["flicker_global_max"] = float(sd.max()); res["flicker_global_frame"] = int(sd.argmax() + 1)
        # a pop is a block that leaves and comes straight back: big second difference, small net change
        d2 = np.abs(B[1:-1] - 0.5 * (B[:-2] + B[2:]))
        net = np.abs(B[2:] - B[:-2])
        pop = (d2 > FLOOR["pop_block"]) & (net < 0.5 * d2)
        res["pop_blocks"] = int(pop.sum())
        res["pop_block_max_d2"] = float(d2.max())
        res["pop_worst_frame"] = int(d2.reshape(len(d2), -1).max(axis=1).argmax() + 1)
        res["pop_frames"] = sorted(set(int(i + 1) for i in np.where(pop.reshape(len(pop), -1).any(axis=1))[0]))[:20]
    res["firefly_frames"] = fire[:20]
    res["fireflies"] = int(sum(c for _, c in fire))
    res["mean_luma_min"] = float(means.min()); res["mean_luma_max"] = float(means.max())
    return res


def audio_checks(path):
    info = probe(path)
    if not [s for s in info["streams"] if s["codec_type"] == "audio"]:
        return dict(present=False)
    m = finish.measure(path)
    p = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "silencedetect=noise=%ddB:d=%s" % (FLOOR["silence_db"], FLOOR["silence_seconds"]),
                        "-f", "null", "-"], capture_output=True, text=True)
    sil = [l.split("silence_start:")[1].strip() for l in p.stderr.splitlines() if "silence_start" in l]
    return dict(present=True, silences=sil, **m)


def decode_audio(path, sr=48000):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def sync_checks(delivery, mix_wav, transients_wav, cues_json, fps):
    """1. every hard cue's onset in the transient stem sits on its picture frame;
       2. the audio inside the delivered file has not shifted against the mix."""
    cues = json.load(open(cues_json))
    sr, st = wavfile.read(transients_wav)
    st = np.abs(st.astype(np.float64)).max(axis=1); st /= st.max() + 1e-12
    out, worst = [], 0.0
    hard = [c for c in cues["cues"] if c["hard"] and cues["first"] <= c["frame"] <= cues["last"]]
    for c in hard:
        t = (c["frame"] - cues["first"]) / fps
        a = max(0, int((t - 4 / fps) * sr)); b = min(len(st), int((t + 4 / fps) * sr))
        seg = st[a:b]
        if len(seg) == 0 or seg.max() < 1e-4:
            out.append(dict(frame=c["frame"], kind=c["kind"], error_frames=None)); worst = float("inf"); continue
        # onset: first sample where the level rises well clear of what came just before the cue
        floor = st[max(0, a - int(0.05 * sr)):a + 1].max() if a > 0 else 0.0
        thr = max(floor * 1.5, 0.08 * seg.max(), 2e-4)
        on = a + int(np.argmax(seg > thr))
        err = (on / sr - t) * fps
        out.append(dict(frame=c["frame"], kind=c["kind"], error_frames=round(float(err), 3)))
        worst = max(worst, abs(err))
    a = decode_audio(delivery)[:, 0]; _, mwav = wavfile.read(mix_wav)
    b = mwav[:, 0].astype(np.float64); n = min(len(a), len(b))
    xc = signal.correlate(a[:n], b[:n], mode="full", method="fft")
    lag = (int(np.argmax(np.abs(xc))) - (n - 1)) / 48000.0
    return dict(hard_cues=len(hard), cue_onsets=out, worst_cue_error_frames=(None if worst == float("inf") else round(worst, 3)),
                delivery_audio_offset_frames=round(lag * fps, 3))


def sheets(path, outdir, tag, crops=((0.5, 0.5),), worst=None):
    """Contact sheet, 200 per cent crops and a back-to-back strip. Written as JPEG for looking at."""
    os.makedirs(outdir, exist_ok=True)
    info = probe(path); v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    n = int(v.get("nb_frames") or 0) or 1
    w, h = v["width"], v["height"]
    step = max(1, n // 12)
    cs = os.path.join(outdir, tag + "-contact.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "select='not(mod(n\\,%d))',scale=640:-1,tile=4x3:padding=6:color=0x101010" % step,
                    "-frames:v", "1", "-q:v", "3", cs], check=True)
    made = [cs]
    for k, (cx, cy) in enumerate(crops):
        for fr in sorted(set([n // 6, n // 2, (5 * n) // 6])):
            o = os.path.join(outdir, "%s-crop200-%d-f%03d.jpg" % (tag, k, fr))
            x = int(min(max(cx * w - 240, 0), w - 480)); y = int(min(max(cy * h - 135, 0), h - 270))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "select='eq(n\\,%d)',crop=480:270:%d:%d,scale=960:540:flags=neighbor" % (fr, x, y),
                            "-frames:v", "1", "-q:v", "2", o], check=True)
            made.append(o)
    if worst is not None and n >= 3:
        wf = min(max(worst, 1), n - 2)
        o = os.path.join(outdir, tag + "-backtoback-f%03d.jpg" % wf)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "select='between(n\\,%d\\,%d)',scale=960:-1,tile=3x1:padding=4" % (wf - 1, wf + 1),
                        "-frames:v", "1", "-q:v", "3", o], check=True)
        made.append(o)
    return made


def value_masses(rgb8):
    """Where the light sits, measured in Oklab lightness (a grey-scale made from HSL hides the gap
    between a blue and a yellow of the same nominal brightness). Returns the share of the frame in
    shadow, middle and light masses and the share that is strongly coloured. A number to look at
    beside the frame, not a pass or fail."""
    c = rgb8.astype(np.float32) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = 0.4122214708 * lin[..., 0] + 0.5363325363 * lin[..., 1] + 0.0514459929 * lin[..., 2]
    m = 0.2119034982 * lin[..., 0] + 0.6806995451 * lin[..., 1] + 0.1073969566 * lin[..., 2]
    s_ = 0.0883024619 * lin[..., 0] + 0.2817188376 * lin[..., 1] + 0.6299787005 * lin[..., 2]
    l, m, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s_)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s_
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s_
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s_
    C = np.hypot(A, B)
    return dict(shadow_share=round(float((L < 0.30).mean()), 3), middle_share=round(float(((L >= 0.30) & (L < 0.70)).mean()), 3),
                light_share=round(float((L >= 0.70).mean()), 3), coloured_share=round(float((C > 0.10).mean()), 3),
                warm_of_coloured=round(float(((C > 0.10) & (B > 0)).sum() / max(1, (C > 0.10).sum())), 3))


def verdicts(pic, aud, syn, is_clip=False, one_frame=None):
    """one_frame: for a drawn film, (frames measured, faults found) from that film's own proven
    one-frame fault scan. It then stands in for the two render-noise checks, which are tuned for
    path-tracing noise and fire on a hard drawn line under a moving camera. Rendered films pass
    nothing and are judged by the render-noise checks exactly as before."""
    F = FLOOR; v = {}
    v["resolution"] = pic["width"] >= F["min_width"] and pic["height"] >= F["min_height"]
    v["constant_frame_rate"] = bool(pic["constant_frame_rate"])
    v["no_black_frames"] = not pic["black_frames"]
    v["no_frozen_frames"] = not pic["identical_neighbour_frames"]
    v["no_global_flicker"] = pic.get("flicker_global_max", 1.0) <= F["flicker_global"]
    if one_frame is None:
        v["no_pops"] = pic.get("pop_blocks", 1) <= F["pop_blocks_allowed"]
        v["no_fireflies"] = pic["fireflies"] <= F["fireflies_allowed"]
    else:
        measured, faults = one_frame
        v["no_one_frame_faults"] = int(measured) > 0 and len(faults) == 0      # nothing measured is a fail
    v["audio_present"] = bool(aud.get("present"))
    if aud.get("present"):
        v["loudness"] = abs(aud["integrated_lufs"] - F["lufs_target"]) <= F["lufs_tolerance"]
        v["true_peak"] = aud["true_peak_dbtp"] <= F["true_peak_max"]
        v["no_silence"] = not aud["silences"]
    if syn is not None:
        v["sync_cues"] = syn["hard_cues"] > 0 and syn["worst_cue_error_frames"] is not None and syn["worst_cue_error_frames"] <= F["sync_frames"]
        v["sync_delivery"] = abs(syn["delivery_audio_offset_frames"]) <= F["sync_frames"]
    else:
        v["sync_cues"] = False
    return v


def review(delivery, outdir, tag, mix_wav=None, transients_wav=None, cues_json=None, fps=24, crops=((0.5, 0.5),), allowed_black=(), one_frame=None):
    pic = picture_checks(delivery, allowed_black)
    aud = audio_checks(delivery)
    syn = sync_checks(delivery, mix_wav, transients_wav, cues_json, fps) if mix_wav else None
    imgs = sheets(delivery, outdir, tag, crops, worst=pic.get("pop_worst_frame"))
    v = verdicts(pic, aud, syn, one_frame=one_frame)
    rep = dict(file=os.path.basename(delivery), floor=FLOOR, drawn_film=one_frame is not None,
               one_frame=None if one_frame is None else dict(frames_measured=int(one_frame[0]), faults=list(one_frame[1])[:30]), picture=pic, audio=aud, sync=syn, verdicts=v,
               all_measured_checks_pass=all(v.values()), sheets=[os.path.basename(i) for i in imgs],
               note="Numbers only. Whether it looks or sounds good is not decided here.")
    json.dump(rep, open(os.path.join(outdir, tag + "-review.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    r = review(sys.argv[1], sys.argv[2], sys.argv[3])
    print(json.dumps(r["verdicts"], indent=1))
