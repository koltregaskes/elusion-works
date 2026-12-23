"""Proof that the one-frame fault check works on this film's own frames.

    python3 one_frame_proof.py FRAMES_DIR FIRST LAST OUT_DIR

It scans the clean frames (must report nothing), then injects three faults into one frame, each for
that frame only, and requires each to be reported at the place it was put: one ink line deleted, one
flat changing colour, one stray speck. Writes a JSON record and a picture of the injected frame."""
import json, os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import one_frame as O, ink_review as R, timeline as T

INK = np.array([0x0a, 0x0a, 0x16], np.int16)


def main(frames, first, last, out):
    load = lambda f: (R.read16(os.path.join(frames, "f%04d.png" % f)) >> 8).astype(np.uint8)
    measured, clean = O.scan(load, first, last, events=set(T.EVENTS))
    target = first + (last - first) // 2 - 6
    while target in T.EVENTS:
        target += 1
    c = load(target).copy(); H, W = c.shape[:2]; placed = {}
    # 1. delete one ink line: an ink component of line-like size, painted over with the colour around it
    ink = (np.abs(c.astype(np.int16) - INK).max(axis=2) < 40).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    cand = [i for i in range(1, n) if 120 <= st[i, 4] <= 500 and 60 < st[i, 0] < W - 200 and 60 < st[i, 1] < H - 200 and max(st[i, 2], st[i, 3]) >= 40]
    i = sorted(cand, key=lambda k: (st[k, 1], st[k, 0]))[len(cand) // 2]
    comp = cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ring = cv2.dilate(comp.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & ~comp & ~ink.astype(bool)
    cols, cnt = np.unique(c[ring].reshape(-1, 3), axis=0, return_counts=True)
    c[comp] = cols[cnt.argmax()]
    placed["line_deleted"] = [int(v) for v in st[i, :4]]
    # 2. one flat changes colour: the flood-filled region under a seed, recoloured to another tone of the palette
    best = None
    for sy in range(300, H - 100, 37):
        for sx in range(200, W - 200, 53):
            if ink[sy, sx] or comp[sy, sx]:
                continue
            mask = np.zeros((H + 2, W + 2), np.uint8)
            area, _, _, rect = cv2.floodFill(c.copy(), mask, (sx, sy), (0, 0, 0), (0, 0, 0), (0, 0, 0), 4 | cv2.FLOODFILL_MASK_ONLY | (255 << 8))
            if 3000 <= area <= 20000 and (best is None or area < best[0]):
                best = (area, rect, mask[1:-1, 1:-1] > 0)
    area, rect, m = best
    c[m] = np.array([0x2c, 0x1d, 0x56], np.uint8) if tuple(c[m][0]) != (0x2c, 0x1d, 0x56) else np.array([0x8c, 0x2a, 0x62], np.uint8)
    placed["flat_recoloured"] = [int(v) for v in rect]
    # 3. one stray speck, four pixels square, in the cream of the lettering
    sx, sy = W // 3, H // 9
    c[sy:sy + 4, sx:sx + 4] = np.array([0xf6, 0xe7, 0xc4], np.uint8)
    placed["speck"] = [sx, sy, 4, 4]
    got = O.faults(c, [load(target - 1), load(target + 1)], [load(target - 2), load(target + 2)])
    def hit(box):
        x, y, w, h = box
        return [g for g in got if g[0] < x + w + 6 and g[0] + g[2] > x - 6 and g[1] < y + h + 6 and g[1] + g[3] > y - 6]
    caught = {k: hit(v) for k, v in placed.items()}
    stray = [g for g in got if not any(g in v for v in caught.values())]
    rec = dict(floor=O.FLOOR, frames=[first, last], clean_frames_measured=measured, clean_reports={str(k): v for k, v in clean.items()},
               injected_into_frame=target, injected=placed, reported=got, caught={k: bool(v) for k, v in caught.items()},
               reports_elsewhere_on_injected_frame=stray,
               verdicts=dict(silent_on_clean=measured > 0 and not clean, catches_line_deleted=bool(caught["line_deleted"]),
                             catches_flat_recoloured=bool(caught["flat_recoloured"]), catches_speck=bool(caught["speck"])))
    rec["all_pass"] = all(rec["verdicts"].values())
    os.makedirs(out, exist_ok=True)
    json.dump(rec, open(os.path.join(out, "one-frame-proof.json"), "w"), indent=1)
    vis = np.concatenate([load(target), c], axis=1)[..., ::-1].copy()
    for k, (x, y, w, h) in placed.items():
        cv2.rectangle(vis, (W + x - 8, y - 8), (W + x + w + 8, y + h + 8), (255, 255, 255) if caught[k] else (0, 0, 255), 2)
    cv2.imwrite(os.path.join(out, "one-frame-proof.jpg"), cv2.resize(vis, (1920, 540), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(json.dumps({k: rec[k] for k in ("clean_frames_measured", "clean_reports", "injected_into_frame", "injected", "reported", "verdicts", "all_pass")}, indent=1))
    return 0 if rec["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]))
