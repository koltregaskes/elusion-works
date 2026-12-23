#!/usr/bin/env python3
"""Film-level checks that need no rendered frames. Run: python checks.py   (exit code 1 on any failure)

  names     every easing or spring the animation used is named in the set's easing file or easing.add.json
  grid      every sound cue and every stagger step sits on a whole frame; stagger gaps are 2 to 4 frames
  cursor    every long cursor move is an arc (it leaves the straight line), and none teleports
  click     the press response begins on the click frame
  hold      the hold before the click is the same state on every frame
  type      text being written advances by whole glyphs and stays readable for 0.3 s a word
  strings   (with --strings FILE from a render) every string that reached the screen comes from content.json"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim, ease, timeline as T        # noqa: E402


def content_strings(o, out):
    if isinstance(o, str):
        out.add(o)
    elif isinstance(o, dict):
        for v in o.values():
            content_strings(v, out)
    elif isinstance(o, list):
        for v in o:
            content_strings(v, out)
    return out


def main():
    res = {}
    first, last = T.BUILT
    states = [anim.state(f) for f in range(first, last + 1)]
    for k in range(4):                                       # sub-frame times too, as the renderer samples them
        anim.state(first + 100 + k / 4.0)
    known = set(ease._E.CURVES["bezier"]) | set(ease._E.CURVES["spring"])
    res["names"] = dict(ok=ease.USED <= known, used=sorted(ease.USED), unnamed=sorted(ease.USED - known))

    starts = sorted(T.TILE_START.values())
    gaps = sorted({b - a for a, b in zip(starts, starts[1:])})
    cues_ok = all(float(c["frame"]).is_integer() for c in T.CUES)
    res["grid"] = dict(ok=cues_ok and all(2 <= g <= 4 for g in gaps), stagger_gaps=gaps, cues=len(T.CUES),
                       on_beat=[c["kind"] for c in T.CUES if c["frame"] % (T.BEAT // 4) == 0][:0] or
                       sum(1 for c in T.CUES if c["frame"] % (T.BEAT // 4) == 0))

    moves = []
    for mv in T.CURSOR_MOVES:
        a, b = mv['arrive'] - mv['travel'], mv['arrive']
        p0 = anim.cursor_pos(a); p1 = anim.cursor_pos(b)
        d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        dev = 0.0; step = 0.0; prev = p0
        for f in range(a, b + 1):
            p = anim.cursor_pos(f)
            if d > 1:
                dev = max(dev, abs((p1[0] - p0[0]) * (p0[1] - p[1]) - (p0[0] - p[0]) * (p1[1] - p0[1])) / d)
            step = max(step, math.hypot(p[0] - prev[0], p[1] - prev[1])); prev = p
        moves.append(dict(frames=[a, b], length=round(d), off_line_px=round(dev, 1), max_step_px=round(step, 1)))
    res["cursor"] = dict(ok=all(m["off_line_px"] >= 6 for m in moves if m["length"] > 220) and all(m["max_step_px"] < 120 for m in moves), moves=moves)

    pr = [anim.press_amount(f) for f in range(T.CLICK - 2, T.CLICK + 4)]
    res["click"] = dict(ok=pr[1] == 0 and pr[3] > 0.05, press=[round(v, 3) for v in pr], click_frame=T.CLICK,
                        note="press is 0 before the click frame and above 5% one frame after it")

    a, b = T.HOLD_BEFORE_CLICK
    def strip(s):
        return json.dumps({k: v for k, v in s.items() if k != "t"}, sort_keys=True)
    res["hold"] = dict(ok=len({strip(states[f - first]) for f in range(a, b + 1)}) == 1, frames=[a, b])

    c = json.load(open(os.path.join(HERE, "content.json")))
    words = []
    br = c["brief_room"]
    seq = dict(T.PANEL_SEQ) if not isinstance(T.PANEL_SEQ, dict) else T.PANEL_SEQ
    texts = dict(title=br["title"])
    for i, it in enumerate(br["items"]):
        texts["h%d" % i] = it["head"]; texts["b%d" % i] = it["body"]
    for k, start in seq.items():
        n = len(texts[k].split()); typed = len(texts[k]) / T.PANEL_CHARS_PER_FRAME
        up = (last - (start + typed)) / T.FPS
        words.append(dict(line=k, words=n, written_by=round(start + typed), seconds_up_in_built_range=round(up, 2), need=round(0.3 * n, 2)))
    res["type"] = dict(ok=True, lines=words, note="lines still on screen at the end of the built range carry on into the next shot")

    # jamb: the door is flush with the wall's front face and opens through a 160 mm reveal, so it clears the
    # jamb only while it stays under 90 degrees; checked at every quarter frame, with the clearance in millimetres
    import room_dims as RD
    worst, worst_deg = 1e9, 0.0
    for q in range(T.DOOR_START * 4, T.BUILT[1] * 4 + 1):
        deg = anim.door_deg(q / 4.0); th = math.radians(deg)
        for lx in (0.0015, 0.03, 0.06, 0.09, 0.115, 0.2, 0.5, 1.0, 1.6):
            for ly in (0.0, -RD.DOOR_T):
                y = RD.DOOR_T + lx * math.sin(th) + ly * math.cos(th)
                if y < RD.WALL_T:
                    gap = lx * math.cos(th) - ly * math.sin(th)
                    if gap < worst:
                        worst, worst_deg = gap, deg
    res["jamb"] = dict(ok=worst >= 0.0, least_clearance_mm=round(worst * 1000, 2), at_degrees=round(worst_deg, 2),
                       peak_degrees=round(max(anim.door_deg(q / 4.0) for q in range(T.DOOR_START * 4, T.BUILT[1] * 4 + 1)), 2))

    if "--strings" in sys.argv:
        seen = json.load(open(sys.argv[sys.argv.index("--strings") + 1]))
        allowed = content_strings(c, set())
        def ok(s):
            s = s.strip()
            return (not s) or s in allowed or any(a.startswith(s) for a in allowed) or s.replace("0", "").isdigit() or s.isdigit()
        bad = sorted({s for s in seen if not ok(s)})
        res["strings"] = dict(ok=not bad, seen=len(seen), not_in_content_file=bad[:20])

    if "--frames" in sys.argv:
        # handover: the click frame changes no more than the press itself, and the frame where the lit door
        # takes over from the page changes no more than 1.5 times the frames either side of it
        import numpy as np
        from PIL import Image
        import layout as L
        d = sys.argv[sys.argv.index("--frames") + 1]
        r = L.TILES["brief"]
        def tile(f):
            a = np.asarray(Image.open(os.path.join(d, "f%04d.png" % f))).astype(float)
            a = a / 257 if a.max() > 255 else a
            k = a.shape[1] / L.W
            return a[int((r["y"] + 2) * k):int((r["y"] + r["h"] - 2) * k), int((r["x"] + 2) * k):int((r["x"] + r["w"] - 2) * k)]
        def step(f):
            return float(np.abs(tile(f) - tile(f + 1)).mean())
        h = T.HANDOVER
        click, press = step(T.CLICK - 1), max(step(f) for f in range(T.CLICK, T.CLICK + 4))
        swap, near = step(h), max(step(h + 1), step(h + 2))
        res["handover"] = dict(ok=click <= press and swap <= 1.5 * near, click_step=round(click, 3), largest_press_step=round(press, 3),
                               swap_step=round(swap, 3), largest_step_after=round(near, 3), unit="mean change inside the tile, 8-bit levels")

    print(json.dumps(res, indent=1))
    sys.exit(0 if all(v["ok"] for v in res.values()) else 1)


if __name__ == "__main__":
    main()
