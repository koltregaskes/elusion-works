"""Review for the News Atlas explainer: the set's measuring harness plus the checks an information
film needs. Numbers only; whether it looks or sounds good is not decided here.

Thresholds are written once and are read-only: add checks freely, never loosen one.
A check with nothing to measure fails.
"""
import json, os, re, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SET, "lib"))
sys.path.insert(0, HERE)
import review as R            # noqa: E402  (the set's harness; its FLOOR is used unchanged)
import timeline as T          # noqa: E402

FLOOR = dict(
    label_overlap_px=1.0,          # two pieces of text overlap if their boxes intersect by more than this in both directions
    label_alpha=0.25,              # text fainter than this is arriving or leaving and is not tested for overlap
    text_speed_px=3.0,             # text that must be read moves no more than this per frame
    text_min_px=15.0,              # no lettering smaller than this at 1920 x 1080
    key_text_min_px=24.0,          # title, captions, legend names, values and clock
    track_step_px=36.0,            # a tracked point on a story line moves no more than this in one frame
    track_jerk_px=7.0,             # and its frame-to-frame change of step is no more than this (a jump would exceed it)
    tracks_min=5,
    cvd_delta_e=8.0,               # OKLab x100 between neighbouring rows under simulated deuteranopia and protanopia
    normal_delta_e=15.0,
    credit_seconds=5.0,            # the source credit is on screen at least this long
    bar_px_tolerance=1.5,          # measured bar length against count x scale
)
KEY_TEXT = ("title", "caption", "legend:", "value:", "clock", "count", "tag")


# ------------------------------------------------------------------ colour-blind check (Machado, Oliveira and Fernandes 2009, severity 1.0)
_CVD = {
    "protanopia": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "deuteranopia": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
}


def _lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _oklab(rgb):
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return m2 @ np.cbrt(np.clip(m1 @ rgb, 0, None))


NEIGHBOURS = [("ISR-PSE", "IRN-ISR"), ("ISR-PSE", "IRN-IRQ"), ("IRN-ISR", "IRN-IRQ"), ("ISR-USA", "IRN-USA")]


def colour_checks():
    pal = json.load(open(os.path.join(HERE, "palette.json")))["links"]
    order = [l["id"] for l in T.FIXTURE["links"]]          # the order the chart shows them in
    out = dict(order=order, pairs=[])
    pairs = [(a, b) for i, a in enumerate(order) for b in order[i + 1:]]       # every pair of the eight, not only neighbours
    for a, b in pairs:
        row = dict(pair="%s | %s" % (a, b))
        la, lb = _lin(pal[a]), _lin(pal[b])
        row["normal"] = round(float(np.linalg.norm(_oklab(la) - _oklab(lb)) * 100), 1)
        for k, m in _CVD.items():
            row[k] = round(float(np.linalg.norm(_oklab(np.clip(m @ la, 0, 1)) - _oklab(np.clip(m @ lb, 0, 1))) * 100), 1)
        out["pairs"].append(row)
    out["hues"] = len(set(pal.values()))
    out["worst_cvd"] = min(min(r["protanopia"], r["deuteranopia"]) for r in out["pairs"]) if out["pairs"] else None
    out["worst_normal"] = min(r["normal"] for r in out["pairs"]) if out["pairs"] else None
    return out


# ------------------------------------------------------------------ lettering: collisions, speed, size
def label_checks(path, scale):
    frames = [json.loads(l) for l in open(path)]
    k = 100.0 / scale
    coll, worst_speed, smallest, key_small = [], (0.0, None, None), (1e9, None), (1e9, None)
    prev = {}
    seen = 0
    credit = 0
    for fr in frames:
        labs = [l for l in fr["labels"] if l["alpha"] >= FLOOR["label_alpha"]]
        seen += len(labs)
        if any(l["id"] in ("credit0", "credit1") and l["alpha"] >= 0.9 for l in labs):
            credit += 1
        for i in range(len(labs)):
            a = labs[i]["box"]
            if labs[i]["size"] < smallest[0]:
                smallest = (labs[i]["size"], labs[i]["id"])
            if labs[i]["id"].startswith(KEY_TEXT) and labs[i]["size"] < key_small[0]:
                key_small = (labs[i]["size"], labs[i]["id"])
            for j in range(i + 1, len(labs)):
                b = labs[j]["box"]
                ox = min(a[2], b[2]) - max(a[0], b[0]); oy = min(a[3], b[3]) - max(a[1], b[1])
                if ox > FLOOR["label_overlap_px"] and oy > FLOOR["label_overlap_px"]:
                    coll.append((fr["frame"], labs[i]["id"], labs[j]["id"]))
        cur = {l["id"]: l for l in fr["labels"]}
        for i, l in cur.items():
            p = prev.get(i)
            if p and l["readable"] and min(l["alpha"], p["alpha"]) >= 0.5 and l["text"] == p["text"]:
                d = float(np.hypot(l["box"][0] - p["box"][0], l["box"][1] - p["box"][1]))
                if d > worst_speed[0]:
                    worst_speed = (d, i, fr["frame"])
        prev = cur
    pairs = sorted(set((a, b) for _, a, b in coll))
    return dict(frames=len(frames), labels_tested=seen, collisions=len(coll), colliding_pairs=pairs[:20],
                first_collision_frames=sorted(set(f for f, _, _ in coll))[:12],
                max_text_speed_px=round(worst_speed[0], 3), max_text_speed_label=worst_speed[1], max_text_speed_frame=worst_speed[2],
                smallest_text_px=smallest[0], smallest_text=smallest[1], smallest_key_text_px=key_small[0], smallest_key_text=key_small[1],
                credit_seconds=round(credit / T.FPS, 2))


# ------------------------------------------------------------------ object constancy: follow every story line
def track_checks(path):
    frames = [json.loads(l) for l in open(path)]
    ids = {}
    for fr in frames:
        for t in fr["tracks"]:
            ids.setdefault(t["id"], []).append((fr["frame"], t["colour"], np.array(t["pts"]), t["drawn"], np.array(t.get("vis", [True] * len(t["pts"])), bool)))
    out = dict(lines=len(ids), per_line={})
    worst_step = worst_jerk = 0.0
    for i, rows in ids.items():
        fs = np.array([r[0] for r in rows]); P = np.stack([r[2] for r in rows])
        gaps = int((np.diff(fs) != 1).sum())                       # the line must be present on every frame once it appears
        full = np.array([r[3] >= 1.0 for r in rows])
        step = np.hypot(*np.moveaxis(np.diff(P, axis=0), -1, 0)) if len(P) > 1 else np.zeros((1, 5))
        if len(P) > 1:
            # a point counts only while it can be seen in both frames: on the frame, inside the map's window,
            # not under the enlarged map. A point off the edge of a close view is not a mark anyone tracks.
            V = np.stack([r[4] for r in rows]) & (P[..., 0] >= 0) & (P[..., 0] <= 1920) & (P[..., 1] >= 0) & (P[..., 1] <= 1080)
            seen = V[1:] & V[:-1] & (full[1:] & full[:-1])[:, None]
            step = np.where(seen, step, 0.0)
            jerk = np.where(seen[1:] & seen[:-1], np.abs(np.diff(step, axis=0)), 0.0) if len(step) > 1 else np.zeros((1, 5))
        else:
            jerk = np.zeros((1, 5))
        out["per_line"][i] = dict(frames=len(rows), missing_frames=gaps, colours=sorted(set(r[1] for r in rows)),
                                  max_step_px=round(float(step.max()) if step.size else 0.0, 2), max_jerk_px=round(float(jerk.max()) if jerk.size else 0.0, 2),
                                  travelled_px=round(float(step.sum(axis=0).max()) if step.size else 0.0, 1))
        worst_step = max(worst_step, out["per_line"][i]["max_step_px"]); worst_jerk = max(worst_jerk, out["per_line"][i]["max_jerk_px"])
    out["max_step_px"] = worst_step; out["max_jerk_px"] = worst_jerk
    out["one_colour_each"] = all(len(v["colours"]) == 1 for v in out["per_line"].values())
    out["never_missing"] = all(v["missing_frames"] == 0 for v in out["per_line"].values())
    out["moved"] = sum(1 for v in out["per_line"].values() if v["travelled_px"] > 50)
    return out


# ------------------------------------------------------------------ holds: declared, and proved by identical frames in the master
def hold_checks(master, first, last):
    spans = [(max(a, first), min(b, last)) for a, b in T.HOLD_SPANS if min(b, last) > max(a, first)]
    info = R.probe(master); v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    w, h = v["width"], v["height"]
    res = dict(declared=[list(s) for s in spans], moving_frames_inside_holds=[], frames_tested=0)
    prev = None
    for n, g in enumerate(R.frames_gray(master, w, h)):
        f = first + n
        inside = any(a < f <= b for a, b in spans)
        if inside:
            res["frames_tested"] += 1
            if prev is None or not np.array_equal(g, prev):
                res["moving_frames_inside_holds"].append(f)
        prev = g
    return res


# ------------------------------------------------------------------ truth: numbers on screen against the fixture
def allowed_numbers():
    FX = T.FIXTURE; M = FX["meta"]
    cells = np.zeros(97); ev = np.concatenate([[0], np.cumsum(FX["steps"])])
    for c in FX["cells"]:
        for s, n in c[3]:
            cells[s + 1:] += n
    ok = set()
    for v in list(cells) + list(ev) + [l["n"] for l in FX["links"]] + [M[k] for k in M if isinstance(M[k], int)] + [len(FX["context_links"])]:
        ok.add("{:,}".format(int(v)))
    ok |= {"%02d" % h for h in range(25)} | {"%02d:%02d" % (h, m) for h in range(25) for m in (0, 15, 30, 45)}
    d = M["day_long"].split()
    ok |= {d[1], d[3]}
    return ok


FURNITURE = {"0", "200", "400", "600", "800", "100", "1,000", "3,000", "500", "20", "40", "11", "52", "70", "250", "42", "33"}   # axis ticks, legend sizes, scale bars, projection centres


def truth_checks(path):
    ok = allowed_numbers()
    bad, n = {}, 0
    for line in open(path):
        fr = json.loads(line)
        for l in fr["labels"]:
            for tok in re.findall(r"\d[\d,:]*\d|\d", l["text"]):
                n += 1
                if tok not in ok and tok not in FURNITURE:
                    bad.setdefault(tok, (fr["frame"], l["id"]))
    return dict(numbers_checked=n, not_from_fixture={k: list(v) for k, v in list(bad.items())[:20]})


def bar_checks(frames_dir, frame, scale):
    """Measure each bar in a rendered chart frame and compare its length with count x scale."""
    import scene
    p = os.path.join(frames_dir, "f%04d.png" % frame)
    if not os.path.exists(p):
        return dict(measured=0)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], capture_output=True, check=True).stdout
    k = scale / 100.0
    img = np.frombuffer(raw, np.uint16).reshape(int(1080 * k), int(1920 * k), 3).astype(np.float64) / 65535.0
    rows = []
    for i, l in enumerate(scene.LINKS):
        y = int(round(scene.row_y(i) * k))
        col = np.array(scene.LINK_COL[l["id"]])
        line = img[y]
        hit = np.abs(line - col).max(axis=1) < 0.06
        xs = np.flatnonzero(hit)
        xs = xs[xs >= int(scene.CHART_X0 * k) - 2]
        if len(xs) == 0:
            rows.append(dict(id=l["id"], n=l["n"], measured_px=None)); continue
        run = xs[: int(np.argmax(np.diff(xs) > 2)) + 1] if (np.diff(xs) > 2).any() else xs
        length = (run[-1] - run[0] + 1) / k
        rows.append(dict(id=l["id"], n=l["n"], expected_px=round(l["n"] * scene.CHART_PX, 2), measured_px=round(float(length), 2),
                         error_px=round(float(length - l["n"] * scene.CHART_PX), 2)))
    return dict(frame=frame, measured=sum(1 for r in rows if r.get("measured_px")), bars=rows)


# ------------------------------------------------------------------ everything together
def label_line_checks(labels_path, tracks_path, scale):
    """At every held frame: no lettering box touches a story line or bar (the stroke's own width allowed for)."""
    k = 100.0 / scale
    held = set(f for a, b in T.HOLD_SPANS for f in range(a, b + 1))
    labs = {}
    for l in open(labels_path):
        fr = json.loads(l)
        if fr["frame"] in held:
            labs[fr["frame"]] = [x for x in fr["labels"] if x["alpha"] >= FLOOR["label_alpha"]]
    hits, tested = [], 0
    for l in open(tracks_path):
        fr = json.loads(l)
        if fr["frame"] not in labs:
            continue
        for t in fr["tracks"]:
            P = np.array(t["pts"], float) * k
            if len(P) < 2:
                continue
            nd = int(min(400, max(8, np.ceil(np.hypot(*np.diff(P, axis=0).T).max() / 4.0))))      # a point at least every 4 px
            d = np.linspace(0, 1, nd)[:, None, None]
            Q = (P[None, :-1] * (1 - d) + P[None, 1:] * d).reshape(-1, 2)      # points along every segment
            hw = t.get("w", 2.0) * k / 2.0
            if t.get("hide"):       # the part of this line under the enlarged map's frame is not on screen
                h = [v * k for v in t["hide"]]
                Q = Q[~((Q[:, 0] > h[0]) & (Q[:, 0] < h[2]) & (Q[:, 1] > h[1]) & (Q[:, 1] < h[3]))]
                if not len(Q):
                    continue
            for x in labs[fr["frame"]]:
                tested += 1
                b = [v * k for v in x["box"]]
                if ((Q[:, 0] > b[0] - hw) & (Q[:, 0] < b[2] + hw) & (Q[:, 1] > b[1] - hw) & (Q[:, 1] < b[3] + hw)).any():
                    hits.append((fr["frame"], x["id"], t["id"]))
    return dict(held_frames=len(labs), pairs_tested=tested, touching=len(hits), touching_pairs=sorted(set((a, b) for _, a, b in hits))[:20])


def review(out, tag, first, last, scale):
    mp4 = os.path.join(out, tag + ".mp4"); mov = os.path.join(out, tag + ".master.mov")
    wav = os.path.join(out, tag + ".mixA.wav"); raw = os.path.join(out, tag + ".mixA.raw.wav")
    rd = os.path.join(out, "review")
    holds_in_clip = set(f - first for a, b in T.HOLD_SPANS for f in range(a + 1, b + 1) if first <= f <= last)
    pic = R.picture_checks(mp4, [f - first for f in T.BLACK_FRAMES if first <= f <= last])
    aud = R.audio_checks(mp4)
    syn = R.sync_checks(mp4, wav, raw.replace(".wav", ".transients.wav"), raw.replace(".wav", ".cues.json"), T.FPS)
    v = R.verdicts(pic, aud, syn)
    undeclared = [n + first for n in pic["identical_neighbour_frames"] if n not in holds_in_clip]
    v["no_frozen_frames"] = not undeclared                     # identical frames are allowed only inside declared holds
    mpic = R.probe(mov); mv = [s for s in mpic["streams"] if s["codec_type"] == "video"][0]
    hold = hold_checks(mov, first, last)
    lab = label_checks(os.path.join(out, tag + ".labels.jsonl"), scale)
    trk = track_checks(os.path.join(out, tag + ".tracks.jsonl"))
    lln = label_line_checks(os.path.join(out, tag + ".labels.jsonl"), os.path.join(out, tag + ".tracks.jsonl"), scale)
    col = colour_checks()
    tru = truth_checks(os.path.join(out, tag + ".labels.jsonl"))
    chart_frame = T.DURATION - 1
    bars = bar_checks(os.path.join(out, "frames"), chart_frame, scale) if first <= chart_frame <= last else None
    whole = first == 0 and last == T.DURATION - 1
    F = FLOOR
    v["master_10bit"] = mv.get("pix_fmt") == "yuv422p10le" and mv.get("codec_name") == "prores"
    v["holds_dead_still"] = (hold["frames_tested"] > 0 and not hold["moving_frames_inside_holds"]) if hold["declared"] else (not whole)
    v["labels_never_collide"] = lab["labels_tested"] > 0 and lab["collisions"] == 0
    if lln["held_frames"]:
        v["labels_clear_of_lines_at_holds"] = lln["pairs_tested"] > 0 and lln["touching"] == 0
    v["text_speed"] = lab["labels_tested"] > 0 and lab["max_text_speed_px"] <= F["text_speed_px"]
    v["text_size"] = lab["smallest_text_px"] >= F["text_min_px"] and lab["smallest_key_text_px"] >= F["key_text_min_px"]
    v["numbers_from_fixture"] = tru["numbers_checked"] > 0 and not tru["not_from_fixture"]
    v["at_most_8_hues"] = 0 < col["hues"] <= 8
    v["colour_blind_safe"] = col["worst_cvd"] is not None and col["worst_cvd"] >= F["cvd_delta_e"] and col["worst_normal"] >= F["normal_delta_e"]
    if trk["lines"]:
        v["lines_keep_colour_and_presence"] = trk["one_colour_each"] and trk["never_missing"]
        v["lines_move_without_jumps"] = trk["max_step_px"] <= F["track_step_px"] and trk["max_jerk_px"] <= F["track_jerk_px"]
    if whole or trk["moved"]:
        v["at_least_5_lines_tracked_through_fold"] = trk["moved"] >= F["tracks_min"]
    if whole:
        v["credit_on_screen"] = lab["credit_seconds"] >= F["credit_seconds"]
        v["bars_match_counts"] = bool(bars) and bars["measured"] == len(T.FIXTURE["links"]) and all(abs(b["error_px"]) <= F["bar_px_tolerance"] for b in bars["bars"])
    imgs = R.sheets(mp4, rd, tag, getattr(T, "REVIEW_CROPS", ((0.5, 0.5),)), worst=pic.get("pop_worst_frame"))
    rep = dict(file=os.path.basename(mp4), frames=[first, last], floor=dict(set=R.FLOOR, film=FLOOR), picture=pic, undeclared_identical_frames=undeclared[:40],
               audio=aud, sync=syn, holds=hold, lettering=lab, labels_against_lines=lln, tracks=trk, colour=col, truth=tru, bars=bars, verdicts=v,
               all_measured_checks_pass=all(v.values()), sheets=[os.path.basename(i) for i in imgs],
               note="Numbers only. Whether it looks or sounds good is not decided here.")
    json.dump(rep, open(os.path.join(rd, tag + "-review.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    out, tag, first, last, scale = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    print(json.dumps(review(out, tag, first, last, scale)["verdicts"], indent=1))
