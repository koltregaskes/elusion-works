"""Value-mass audit in Oklab lightness: does a frame read as a few grouped masses with a clear focal step?

    python3 value_masses.py FRAME.png [x,y,w,h of the focal thing] [OUT.jpg]

Measures: the share of the frame in each lightness band 0.05 wide; how many bands hold 90 per cent of
the frame; the three largest masses; and, when a focal box is given, the lightness step between the
brightest tenth inside it and the median of its surround. Writes a grey picture of L and a four-level
posterised picture (the squint test). High-chroma colours look brighter than L says (Helmholtz-Kohlrausch),
so the numbers are a guide for the eye, not a verdict.
"""
import json, sys
import numpy as np, cv2

FLOOR = dict(group=0.05, focal_step=0.20)


def oklab_L(bgr):
    c = bgr[..., ::-1].astype(np.float64) / (65535.0 if bgr.dtype == np.uint16 else 255.0)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = 0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2]
    m = 0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2]
    s = 0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2]
    return 0.2104542553 * np.cbrt(l) + 0.7936177850 * np.cbrt(m) - 0.0040720468 * np.cbrt(s)


def audit(path, focal=None, out=None):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)[..., :3]
    L = oklab_L(img)
    hist, edges = np.histogram(L, bins=20, range=(0, 1))
    share = hist / hist.sum()
    order = np.argsort(share)[::-1]
    n90 = int(np.searchsorted(np.cumsum(share[order]), 0.90) + 1)
    res = dict(file=path, floor=FLOOR, bands_holding_90pc=n90,
               largest_masses=[dict(L="%.2f-%.2f" % (edges[i], edges[i + 1]), share=round(float(share[i]), 3)) for i in order[:4]],
               L_p01=round(float(np.percentile(L, 1)), 3), L_p50=round(float(np.percentile(L, 50)), 3), L_p99=round(float(np.percentile(L, 99)), 3))
    if focal:
        x, y, w, h = focal
        inner = L[y:y + h, x:x + w]
        pad = max(w, h)
        y0, y1, x0, x1 = max(0, y - pad), min(L.shape[0], y + h + pad), max(0, x - pad), min(L.shape[1], x + w + pad)
        mask = np.ones((y1 - y0, x1 - x0), bool); mask[y - y0:y - y0 + h, x - x0:x - x0 + w] = False
        step = float(np.percentile(inner, 90) - np.median(L[y0:y1, x0:x1][mask]))
        res["focal"] = dict(box=focal, step_L=round(step, 3), passes=bool(step >= FLOOR["focal_step"]))
    if out:
        g = (np.clip(L, 0, 1) * 255).astype(np.uint8)
        q = np.percentile(L, [25, 50, 75])
        post = (np.digitize(L, q) * 85).astype(np.uint8)
        sheet = np.hstack([cv2.resize(g, (960, 540), interpolation=cv2.INTER_AREA), cv2.resize(post, (960, 540), interpolation=cv2.INTER_AREA)])
        cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        res["sheet"] = out
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    focal = [int(v) for v in a[1].split(",")] if len(a) > 1 and "," in a[1] else None
    out = a[-1] if len(a) > 1 and a[-1].endswith(".jpg") else None
    print(json.dumps(audit(a[0], focal, out), indent=1))
