"""Does a repeating row strobe under the camera move?

    python3 strobe_check.py [FIRST LAST] [--rule-off]

A row of equal posts looks as if it runs backwards or shimmers when, from one frame to the next,
each post lands near where its neighbour was. For every frame this measures, post by post along the
near row of the corridor, how far a post moves on screen as a share of the spacing between posts
there, and asks the scene how much of that bay it drew as separate posts (scene.held_k).
FLOOR: wherever a post is on screen, at least 9 px from its neighbour and still drawn as a separate
mark (more than a tenth), its share stays under one third. --rule-off draws every post regardless,
which is the fault this check exists to catch: it must then fail.
"""
import sys, json
import numpy as np
import scene, world, timeline as T

FLOOR = dict(max_share=1.0 / 3.0, drawn_px=9.0, drawn_k=0.1)


def cam_at(f):
    shot = T.shot_at(f)[0]
    return dict(corridor=scene.cam_corridor, outside=scene.cam_outside, world=scene.cam_world)[shot](f)


def rows(cam):
    """Screen x of the post row on the near side, for posts in front of the camera."""
    xs = np.arange(-2400.0, 9000.0, world.POST) + world.POST / 2
    P = cam.to_cam(np.stack([xs, np.full_like(xs, world.FLOOR + 8.0), np.full_like(xs, world.HALF)], 1))
    ok = P[:, 2] > cam.near + 1
    q = cam.proj(P)
    return xs[ok], q[ok]


def check(first=0, last=T.DURATION - 1):
    worst = dict(share=0.0)
    per_shot = {}; held_frames = 0
    for f in range(first + 1, last + 1):
        s = T.shot_at(f)[0]
        if s != T.shot_at(f - 1)[0]:
            continue                                     # a cut is not a move
        ca, cb = cam_at(f - 1), cam_at(f)
        xa, qa = rows(ca); xb, qb = rows(cb)
        common, ia, ib = np.intersect1d(xa, xb, return_indices=True)
        a, b = qa[ia], qb[ib]
        on = (b[:, 0] > 0) & (b[:, 0] < scene.W) & (b[:, 1] > 0) & (b[:, 1] < scene.H)
        if on.sum() < 3:
            continue
        move = np.hypot(*(b - a).T)
        pitch = np.hypot(*np.gradient(b, axis=0).T)
        bays = np.round(common / world.BAY).astype(int)
        drawn = np.array([scene.held_k(scene.bay_share(ca, cb, int(bb))) if s == "outside" else 1.0 for bb in bays])
        keep = on & (pitch >= FLOOR["drawn_px"]) & (drawn > FLOOR["drawn_k"])
        held_frames += int((on & (pitch >= FLOOR["drawn_px"]) & (drawn <= FLOOR["drawn_k"])).any())
        if not keep.any():
            continue
        share = move[keep] / pitch[keep]
        i = int(np.argmax(share))
        per_shot[s] = max(per_shot.get(s, 0.0), float(share[i]))
        if share[i] > worst["share"]:
            worst = dict(share=round(float(share[i]), 3), frame=f, shot=s, pitch_px=round(float(pitch[keep][i]), 1),
                         move_px=round(float(move[keep][i]), 1), drawn=round(float(drawn[keep][i]), 2))
    return dict(floor=FLOOR, rule_on=scene.HELD["on"], worst=worst, per_shot={k: round(v, 3) for k, v in per_shot.items()},
                frames_with_a_held_bay=held_frames, ok=bool(worst["share"] < FLOOR["max_share"]))


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--rule-off" in args:
        args.remove("--rule-off"); scene.HELD["on"] = False
    print(json.dumps(check(*[int(v) for v in args[:2]]), indent=1))
