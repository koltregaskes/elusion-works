#!/usr/bin/env python3
"""Renders the Rooms OS launch film's picture, one frame at a time, from anim.state(frame).

    python scene.py -- --quality preview|final --frames A-B --scale PERCENT --out DIR

Each frame is built in scene-linear float from up to three layers and written once as a 16-bit PNG:
  1. the page (Chromium through Playwright, frame number the only clock), captured at twice the output
     size and averaged down; where it moves, sub-frames across a 180 degree shutter are averaged;
  2. the lit room (Blender Cycles, baked diffuse light, live reflections, its own motion blur), with
     the interface wall held out so the page shows through exactly where the wall is;
  3. the cursor, over everything.
Finished frames and every intermediate are kept, so a render can be stopped and resumed."""
import math
import argparse, hashlib, json, os, struct, subprocess, sys, time, zlib
import numpy as np
from scipy import ndimage
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim, layout as L, timeline as T, uidata      # noqa: E402

SHUTTER = 0.5            # of a frame: 180 degrees
SRGB_LUT = np.array([(v / 255.0 / 12.92) if v <= 10 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in range(256)], np.float32)


def key(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def lin_from_png(path):
    im = Image.open(path)
    a = np.asarray(im)
    if a.shape[2] == 4:
        rgb = SRGB_LUT[a[..., :3]]; al = a[..., 3:4].astype(np.float32) / 255.0
        return rgb * al, al
    return SRGB_LUT[a[..., :3]], None


def half(a):
    h, w = a.shape[0] // 2, a.shape[1] // 2
    return a[: h * 2, : w * 2].reshape(h, 2, w, 2, -1).mean(axis=(1, 3))


def tone(x):
    """Scene-linear to display. Unchanged up to 0.85, so the interface's own colours pass through exactly;
    above that a soft shoulder, mostly hue-preserving so the lamp stays warm as it clips."""
    k = 0.85
    def sh(v):
        return np.where(v <= k, v, k + (1 - k) * (1 - np.exp(-(v - k) / (1 - k))))
    m = np.maximum(x.max(axis=2, keepdims=True), 1e-6)
    hue = x * (sh(m) / m)
    y = 0.72 * hue + 0.28 * sh(x)
    return np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(np.maximum(y, 1e-9), 1 / 2.4) - 0.055)


def write_png16(path, rgb):
    """rgb: H x W x 3 float 0..1, written as 16-bit PNG. Quantised once, here."""
    h, w, _ = rgb.shape
    a = (np.clip(rgb, 0, 1) * 65535.0 + 0.5).astype(">u2")
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.view(np.uint8).reshape(h, w * 6)], axis=1).tobytes()
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))
    os.replace(tmp, path)


def sub_times(f, n):
    return [f - SHUTTER / 2 + SHUTTER * (k + 0.5) / n for k in range(n)]


VEIL = 0.05          # share of the room's light that scatters as a soft veil


def wall_subs(f, base, per_px=1.5, most=64):
    """How many sub-frames the page needs so its motion blur is a smear, not a row of steps: one for every
    1.5 output pixels the wall's fastest corner travels while the shutter is open."""
    a, b = anim.state(f - SHUTTER / 2).get("wall"), anim.state(f + SHUTTER / 2).get("wall")
    if not a or not b or not a.get("visible", True) or not b.get("visible", True):
        return base
    far = 0.0
    for x in (0.0, L.W):
        for y in (0.0, L.H):
            far = max(far, math.hypot((b["s"] - a["s"]) * x + b["tx"] - a["tx"], (b["s"] - a["s"]) * y + b["ty"] - a["ty"]))
    return int(min(most, max(base, math.ceil(far / per_px))))


def no_t(d):
    return {k: v for k, v in d.items() if k != "t"}


def cursor_clip(cs):
    xs = [c["x"] for c in cs]; ys = [c["y"] for c in cs]
    x0 = int(min(xs) - 40) // 4 * 4; y0 = int(min(ys) - 40) // 4 * 4
    x1 = (int(max(xs) + 64) // 4 + 1) * 4; y1 = (int(max(ys) + 76) // 4 + 1) * 4
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(L.W, x1); y1 = min(L.H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def main():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="preview"); ap.add_argument("--frames", default="")
    ap.add_argument("--scale", type=int, default=0); ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=0); ap.add_argument("--no3d", action="store_true")
    a = ap.parse_args(argv)
    final = a.quality == "final"
    scale = a.scale or (100 if final else 50)
    first, last = ([int(v) for v in a.frames.split("-")] if a.frames else T.BUILT)
    if last > T.BUILT[1]:
        sys.exit("frames after %d are not built yet (see timeline.BUILT)" % T.BUILT[1])
    W, H = L.W * scale // 100, L.H * scale // 100
    dsf = 2 * scale / 100.0                      # capture at twice the output size
    nsub = 8 if final else 4
    os.makedirs(a.out, exist_ok=True)
    cache = os.path.join(os.path.dirname(os.path.abspath(a.out)), "cache-%d" % scale)
    cap = os.path.join(cache, "cap"); exr = os.path.join(cache, "exr")
    os.makedirs(cap, exist_ok=True); os.makedirs(exr, exist_ok=True)
    uidata.write()

    # ---- plan every frame
    plan, jobs = {}, {}
    # every cache is keyed on the source that can change it: the set, the layout, the page
    set_rev = key([open(os.path.join(HERE, n)).read() for n in ("room.py", "layout.py", "fetch_assets.py")] + [a.quality, a.samples])
    page_rev = key([open(os.path.join(HERE, "ui", n)).read() for n in ("index.html", "ui.css", "ui.js", "data.js")])
    def want(state, clip=None, alpha=False, d=None):
        k = key([page_rev, state, clip, alpha, d or dsf])
        pth = os.path.join(cap, k + ".png")
        if not os.path.exists(pth):
            jobs[k] = dict(out=pth, state=state, dsf=d or dsf, clip=clip, alpha=alpha)
        return pth
    todo = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(a.out, "f%04d.png" % f))]
    for f in todo:
        st = anim.state(f)
        # a frame is drawn by one picture path only: its sub-frames never cross the handover
        lim = (lambda t: min(t, T.HANDOVER)) if st["mode"] == "2d" else (lambda t: max(t, T.HANDOVER + 0.001))
        subs = [anim.state(lim(t)) for t in sub_times(f, wall_subs(f, nsub))]
        p = dict(mode=st["mode"], st=st)
        walls = [anim.page_state(s, "wall") for s in subs]
        if st["mode"] == "2d" or any(s.get("wall", {}).get("visible", True) for s in subs):
            uniq = walls if any(w != walls[0] for w in walls) else [anim.page_state(st, "wall")]
            p["wall"] = [want(w) for w in uniq]
        curs = [s["cursor"] for s in subs if s["cursor"]]
        if curs:
            moving = any(c != curs[0] for c in curs)
            cs = curs if moving else [st["cursor"]]
            clip = cursor_clip(cs)
            if clip:
                p["cursor"] = ([want(dict(layer="overlay", cursor=c), clip, True) for c in cs], clip)
        if st["mode"] == "3d":
            p["panel"] = want(dict(layer="panel", panel=st["panel"]), dict(x=0, y=0, width=1600, height=1000), False, 2)
            mv = [(s["cam"], s["door"], s["door_scale"]) for s in subs if s["mode"] == "3d"]
            p["blur"] = any(m != mv[0] for m in mv)
            p["geo"] = key([set_rev, st["cam"], st["door"], st["door_scale"], p["blur"], [m for m in mv] if p["blur"] else 0])
        plan[f] = p
    door_state = dict(layer="door", door="brief", clear=True, tiles=dict(brief=dict(hover=1)))
    r = L.TILES["brief"]
    door_png = want(door_state, dict(x=r["x"], y=r["y"], width=r["w"], height=r["h"]), False, 8 if final else 4)
    if jobs:
        spec = os.path.join(cache, "jobs.json")
        json.dump(dict(page="ui/index.html", jobs=list(jobs.values()), audit=os.path.join(cache, "strings-%d-%d.json" % (first, last))), open(spec, "w"))
        t0 = time.time()
        subprocess.run(["node", os.path.join(HERE, "capture.cjs"), spec], check=True)
        print("captured %d page states in %.0f s" % (len(jobs), time.time() - t0), flush=True)

    # ---- the lit room
    f3d = [f for f in todo if plan[f]["mode"] == "3d"]
    if f3d and not a.no3d:
        import bpy, room
        any_panel = plan[f3d[0]]["panel"]
        S = room.build(L.TILES["brief"], door_png, any_panel, quality=a.quality, res=(W, H), samples=a.samples or (24 if final else 10))
        room.bake(S, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.out))), "..", "cache", "rooms-launch", "lm-%s-%s" % (a.quality, set_rev)), a.quality)
        sc = S["scene"]; sc.cycles.use_adaptive_sampling = False
        fpx = (W / 2) / L.TAN_H
        def to_screen(pt, cam):
            d = pt[1] - cam[1]
            return (W / 2 + fpx * (pt[0] - cam[0]) / d, H / 2 - fpx * (pt[2] - cam[2]) / d)
        for f in f3d:
            st = plan[f]["st"]
            for t in ([f - SHUTTER / 2, f, f + SHUTTER / 2] if plan[f]["blur"] else [f]):
                s = anim.state(max(t, T.HANDOVER + 0.001)) if t != f else st
                room.key_state(S, t, s["cam"], s["door"], s["door_scale"])
        base_of = {}
        for i, f in enumerate(f3d):
            p = plan[f]; st = p["st"]
            out = os.path.join(exr, "g%s_p%s.exr" % (p["geo"], os.path.basename(p["panel"])[:8]))
            p["exr"] = out
            if os.path.exists(out):
                base_of.setdefault(p["geo"], out); continue
            t0 = time.time()
            room.set_state(S, st["cam"], st["door"], panel_png=p["panel"], door_scale=st["door_scale"])
            room.set_frame(S, f, p["blur"], SHUTTER)
            if p["geo"] in base_of and not p["blur"]:
                # same view as a frame already rendered: only the wall panel's words changed, so render just that rectangle
                pts = [to_screen(c, st["cam"]) for c in S["panel_corners"]]
                m = 10 * scale / 100.0
                x0 = max(0.0, min(q[0] for q in pts) - m) / W; x1 = min(W, max(q[0] for q in pts) + m) / W
                y0 = max(0.0, min(q[1] for q in pts) - m) / H; y1 = min(H, max(q[1] for q in pts) + m) / H
                tmp = out.replace(".exr", ".crop.exr")
                room.render(S, tmp, crop=(x0, x1, 1 - y1, 1 - y0))
                full = load_exr(bpy, base_of[p["geo"]]); part = load_exr(bpy, tmp)
                ya, yb, xa, xb = int(round(y0 * H)), int(round(y1 * H)), int(round(x0 * W)), int(round(x1 * W))
                full[ya:yb, xa:xb] = part[ya:yb, xa:xb]
                np.save(out + ".npy", full.astype(np.float16)); os.replace(out + ".npy", out)
                os.remove(tmp)
            else:
                room.render(S, out)
                base_of.setdefault(p["geo"], out)
            print("3d frame %d (%d of %d) %.0f s" % (f, i + 1, len(f3d), time.time() - t0), flush=True)

    # ---- composite
    g = H / 1080.0
    for f in todo:
        p = plan[f]
        if "wall" in p:
            acc = None
            for pth in p["wall"]:
                x, _ = lin_from_png(pth)
                acc = x if acc is None else acc + x
            base = half(acc / len(p["wall"]))
        else:
            base = np.zeros((H, W, 3), np.float32)
        if p["mode"] == "3d":
            if a.no3d:
                continue
            import bpy
            e = load_exr(bpy, p["exr"])
            lin = base * (1.0 - e[..., 3:4]) + e[..., :3]
            # glare: only light brighter than paper white spreads, so the interface itself never glows
            # veil: a little of all the room's light scatters in the lens, so the doorway warms the cold wall round it
            room_light = e[..., :3] * VEIL
            lin = lin + gauss(room_light, 40.0 * g) + 0.6 * gauss(room_light, 140.0 * g)
            hot = np.clip(lin - 1.0, 0, 40.0)
            if hot.max() > 0:
                lin = lin + 0.30 * gauss(hot, 3.0 * g) + 0.16 * gauss(hot, 14.0 * g) + 0.10 * gauss(hot, 52.0 * g)
        else:
            lin = base * float(p["st"]["ui"].get("ground", 1.0))      # the opening rise from black
        if "cursor" in p:
            paths, clip = p["cursor"]
            acc = None; aa = None
            for pth in paths:
                x, al = lin_from_png(pth)
                acc = x if acc is None else acc + x; aa = al if aa is None else aa + al
            c = half(acc / len(paths)); al = half(aa / len(paths))
            y0 = int(clip["y"] * scale / 100); x0 = int(clip["x"] * scale / 100)
            hh, ww = c.shape[:2]
            lin[y0:y0 + hh, x0:x0 + ww] = lin[y0:y0 + hh, x0:x0 + ww] * (1 - al) + c
        write_png16(os.path.join(a.out, "f%04d.png" % f), tone(lin))
    print("frames %d-%d done in %s" % (first, last, a.out), flush=True)


def gauss(x, s):
    return np.stack([ndimage.gaussian_filter(x[..., c], s, mode="nearest") for c in range(3)], axis=2)


def load_exr(bpy, path):
    with open(path, "rb") as fh:
        head = fh.read(6)
    if head[:6] == b"\x93NUMPY":
        return np.load(path).astype(np.float32)
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    buf = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[::-1].copy()


if __name__ == "__main__":
    main()
