"""Does the idea read? Two measures the earlier checks did not have, taken from the rendered frames.

  legible seconds   how long the whole name can be read. A frame counts when its copper (the only
                    copper in the picture is the name) matches the hold frame's copper closely enough:
                    intersection over union of the two copper masks at or above LEGIBLE.
  nothing on screen the share of frames in which less than EMPTY of the hold frame's copper is visible.

    python review_idea.py FRAMES_DIR HOLD_FRAME.png FPS [out.json]

The thresholds are fixed here and are not to be loosened to pass a cut."""
import glob, json, os, sys
import numpy as np
from PIL import Image

LEGIBLE = 0.90      # IoU with the hold frame's copper at which the name counts as readable
EMPTY = 0.05        # below this share of the hold's copper area, a frame counts as showing nothing
FLOOR_LEGIBLE_S = 3.0     # the name must be readable for at least this long in the full film
FLOOR_EMPTY = 0.10        # at most this share of frames may show nothing


def copper(path, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.BILINEAR)
    a = np.asarray(im, np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    # copper is warm: red well above blue, and bright enough to be the reflection and not a glint of slate
    return (r > 0.30) & (r - b > 0.12) & (r > g) & (g > b)


def main(frames, hold, fps, out=None):
    paths = sorted(glob.glob(os.path.join(frames, "f*.png")))
    ref = copper(hold); size = Image.open(paths[0]).size
    if Image.open(hold).size != size:
        ref = copper(hold, size)
    area = ref.sum(); rows = []
    for p in paths:
        m = copper(p)
        iou = float((m & ref).sum() / max(1, (m | ref).sum()))
        rows.append((int(os.path.basename(p)[1:5]), iou, float(m.sum() / area)))
    legible = [f for f, iou, _ in rows if iou >= LEGIBLE]
    empty = [f for f, _, share in rows if share < EMPTY]
    res = dict(frames=len(rows), fps=fps, legible_frames=len(legible), legible_seconds=round(len(legible) / fps, 3),
               first_legible_s=round(min(legible) / fps, 3) if legible else None,
               empty_share=round(len(empty) / len(rows), 4), thresholds=dict(LEGIBLE=LEGIBLE, EMPTY=EMPTY),
               per_frame=[dict(f=f, iou=round(i, 3), copper=round(s, 3)) for f, i, s in rows])
    if out:
        json.dump(res, open(out, "w"), indent=1)
    print({k: v for k, v in res.items() if k != "per_frame"})
    return res


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None)
