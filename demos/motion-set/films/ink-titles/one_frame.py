"""One-frame fault check for drawn art under a moving camera.

The question it answers: is there a mark that exists for exactly one frame, or a mark that is missing
for exactly one frame? A hard ink line crossing a block is not a fault; a line that vanishes for a
frame, a flat that changes colour for a frame, or a stray speck is.

Method, per frame: every pixel is compared with the range of colours found near the matching place in
the previous, next, second-previous and second-next frames (matching by optical flow at two scales).
A mark none of them can explain is 'added'; a mark both direct neighbours have and this frame lacks
is 'missing'. Each candidate is then searched for by template in a wider window, which clears thin
strokes the flow lost. What is left is reported if it is large enough to see. Thresholds are written
once here and then read-only. Sensitivity at 1080p: a blob of about 4 by 4 pixels, or any mark of 40
pixels or more; a one-pixel-wide sliver shorter than 40 pixels is below it."""
import numpy as np, cv2

FLOOR = dict(rad=5, tol=6, margin=24, search=56, pad=10, min_area=6,
             blob_min_side=3, blob_min_area=14, any_min_area=40)
_F = FLOOR
_K = np.ones((2 * _F["rad"] + 1,) * 2, np.uint8); _K2 = np.ones((5, 5), np.uint8)
_dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
cv2.setRNGSeed(1)


def _gray(a):
    return cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)


def _flows(dst, src):
    g0, g1 = _gray(dst), _gray(src); h, w = g0.shape
    f1 = _dis.calc(g0, g1, None)
    s0 = cv2.resize(g0, (w // 4, h // 4), interpolation=cv2.INTER_AREA); s1 = cv2.resize(g1, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    f2 = cv2.resize(_dis.calc(s0, s1, None), (w, h), interpolation=cv2.INTER_LINEAR) * 4.0
    return [f1, f2]


def _remap(im, fl):
    h, w = fl.shape[:2]; xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(im, xx + fl[..., 0], yy + fl[..., 1], cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE)


def _outside(a, lo, hi):
    a = a.astype(np.int16); t = _F["tol"]
    return ((a < lo.astype(np.int16) - t) | (a > hi.astype(np.int16) + t)).any(axis=2)


def _found(patch, comp, frame, x0, y0, unpaired=None):
    """Is this patch, with its mark, somewhere near the same place in frame? With unpaired given (a mask
    of marks in frame that the flow could not pair with anything), the place found must be one of those:
    a different stroke that already has its own partner does not explain a missing one."""
    h, w = frame.shape[:2]; ph, pw = patch.shape[:2]; s = _F["search"]
    wy, wx = max(0, y0 - s), max(0, x0 - s)
    win = frame[wy:min(h, y0 + ph + s), wx:min(w, x0 + pw + s)]
    if win.shape[0] < ph or win.shape[1] < pw:
        return True
    _, _, loc, _ = cv2.minMaxLoc(cv2.matchTemplate(win, patch, cv2.TM_SQDIFF))
    cand = win[loc[1]:loc[1] + ph, loc[0]:loc[0] + pw]
    bad = _outside(patch, cv2.erode(cand, _K2), cv2.dilate(cand, _K2)) & comp
    if bad.sum() >= 0.25 * comp.sum():
        return False
    if unpaired is None:
        return True
    u = unpaired[wy + loc[1]:wy + loc[1] + ph, wx + loc[0]:wx + loc[0] + pw]
    return (u & cv2.dilate(comp.astype(np.uint8), _K2).astype(bool)).sum() >= 0.25 * comp.sum()


def visible(w, h, area):
    return area >= _F["any_min_area"] or (min(w, h) >= _F["blob_min_side"] and area >= _F["blob_min_area"])


def faults(c, near, far):
    """c and the neighbours are uint8 RGB frames of one size. Returns [(x, y, w, h, area, kind)]."""
    fwd = np.ones(c.shape[:2], bool); bwd = np.ones(c.shape[:2], bool); warped = []; unpaired = np.zeros(c.shape[:2], bool)
    clo, chi = cv2.erode(c, _K), cv2.dilate(c, _K)
    for i, b in enumerate(near + far):
        lo, hi = cv2.erode(b, _K), cv2.dilate(b, _K)
        for j, fl in enumerate(_flows(c, b)):
            o = _outside(c, _remap(lo, fl), _remap(hi, fl)); fwd &= o
            if i < len(near):
                if j == 0:
                    unpaired |= o
                wb = _remap(b, fl); bwd &= _outside(wb, clo, chi)
                if j == 0:
                    warped.append(wb)
    out = []; mg = _F["margin"]; pad = _F["pad"]
    for kind, m in (("added", fwd), ("missing", bwd)):
        m = m.astype(np.uint8); m[:mg] = 0; m[-mg:] = 0; m[:, :mg] = 0; m[:, -mg:] = 0
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        H, W = m.shape
        for i in range(1, n):
            x, y, w, h, a = [int(v) for v in st[i]]
            if a < _F["min_area"] or not visible(w, h, a):
                continue
            x0 = max(0, x - pad); y0 = max(0, y - pad); x1 = min(W, x + w + pad); y1 = min(H, y + h + pad)
            comp = (lab[y0:y1, x0:x1] == i)
            if kind == "added":
                ok = any(_found(c[y0:y1, x0:x1], comp, b, x0, y0) for b in near + far)
            else:
                ok = any(_found(wb[y0:y1, x0:x1], comp, c, x0, y0, unpaired) for wb in warped)
            # a one-frame fault sits between two frames that agree with each other. Where the frame before
            # cannot be found in the frame after (something passing behind an edge, a shape being drawn on),
            # the picture is changing over time there and this check has nothing to say
            if not ok and _found(warped[0][y0:y1, x0:x1], comp, near[1], x0, y0):
                out.append((x, y, w, h, a, kind))
    return out


def scan(load, first, last, events=()):
    """load(f) -> uint8 RGB. Frames within a cut or declared event are skipped: a change there is meant.
    Neighbours never cross a cut."""
    import timeline as T
    res = {}; cache = {}
    def get(f):
        if f not in cache:
            cache[f] = load(f)
        return cache[f]
    measured = 0
    for f in range(first + 1, last):
        a, b = [(s[1], s[2]) for s in T.SHOTS if s[1] <= f <= s[2]][0]
        if f in events or f - 1 < max(a, first) or f + 1 > min(b, last):
            continue
        near = [get(f - 1), get(f + 1)]
        far = [get(g) for g in (f - 2, f + 2) if max(a, first) <= g <= min(b, last)]
        r = faults(get(f), near, far); measured += 1
        if r:
            res[f] = r
        cache.pop(f - 2, None)
    return measured, res
