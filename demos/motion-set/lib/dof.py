"""Depth of field from a depth pass, done in scene-linear light before the view transform.

The picture is rendered sharp, which converges quickly and denoises cleanly; the lens blur is then
built here from per-pixel depth. Highlights are still scene-linear at this point, so small bright
facets open into proper aperture-shaped discs. Deterministic: no random numbers."""
import math
import numpy as np
from scipy import signal


def coc_radius_px(z, focus, fstop, lens_m, sensor_m, width_px):
    """Signed blur radius in pixels (negative in front of focus). Same geometry as the render camera:
    an aperture of diameter lens/fstop, rays converging on the focus plane."""
    z = np.maximum(z, 1e-6)
    diam = (lens_m * lens_m * width_px) / (fstop * sensor_m) * (z - focus) / (z * focus)
    return 0.5 * diam


def aperture_kernel(radius, blades=9, rotation=0.35, roundness=0.45, rim=0.30):
    """Nine-bladed, slightly rounded aperture with a faintly brighter rim."""
    if radius < 0.6:
        return np.ones((1, 1), np.float32)
    n = int(math.ceil(radius)) + 2
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1].astype(np.float32)
    r = np.hypot(xx, yy)
    th = np.arctan2(yy, xx) + rotation
    seg = 2 * math.pi / blades
    poly = r * np.cos(np.mod(th, seg) - seg / 2) / math.cos(seg / 2)
    d = (1 - roundness) * poly + roundness * r
    k = np.clip(radius + 0.5 - d, 0.0, 1.0)
    k *= 1.0 + rim * np.clip(d / radius, 0, 1) ** 6
    return (k / k.sum()).astype(np.float32)


def bin_centres(rmax):
    """Blur radii to render, spaced so neighbouring steps differ by about a tenth."""
    c = [0.0, 0.8, 1.5, 2.3, 3.2]
    while c[-1] < rmax:
        c.append(c[-1] * 1.11 + 0.35)
    return np.array(c, np.float32)


def lens_blur(rgb, z, focus, fstop, lens_m, sensor_m, max_radius=110.0):
    """rgb: H x W x 3 scene-linear. z: H x W distance along the view axis in metres (0 = nothing there)."""
    h, w, _ = rgb.shape
    far = z <= 0
    zz = np.where(far, 1e6, z)
    r = coc_radius_px(zz, focus, fstop, lens_m, sensor_m, w)
    r = np.clip(r, -max_radius, max_radius)
    r[far] = 0.0
    cover = (~far).astype(np.float32)
    centres = bin_centres(float(np.abs(r).max()) + 0.01)
    mag = np.abs(r)
    # soft binning: every pixel is shared between the two nearest blur sizes, so a surface that runs
    # through many sizes changes smoothly instead of in steps
    idx = np.clip(np.searchsorted(centres, mag, side="right") - 1, 0, len(centres) - 1)
    nxt = np.clip(idx + 1, 0, len(centres) - 1)
    span = np.maximum(centres[nxt] - centres[idx], 1e-6)
    frac = np.clip((mag - centres[idx]) / span, 0, 1).astype(np.float32)
    frac[nxt == idx] = 0.0
    # paint far to near: behind focus from the most blurred layer to the sharp one, then in front of focus outward
    order = [(-1, i) for i in range(len(centres) - 1, 0, -1)] + [(0, 0)] + [(1, i) for i in range(1, len(centres))]
    acc = np.zeros((h, w, 3), np.float32); acc_a = np.zeros((h, w), np.float32); sum_a = np.zeros((h, w), np.float32)
    pre = rgb.astype(np.float32) * cover[..., None]
    for side, i in order:
        sgn = (r > 0) if side < 0 else (r < 0) if side > 0 else np.ones_like(far)
        lo = (idx == i) & (sgn | (i == 0))
        hi = (nxt == i) & (idx != i) & (sgn if side != 0 else np.zeros_like(far))
        if side == 0:
            # the sharp layer also receives the fading share of pixels just either side of focus
            lo = (idx == 0)
        a = np.where(lo, 1.0 - frac, 0.0) + np.where(hi, frac, 0.0)
        a = (a * (~far)).astype(np.float32)
        m = a > 0
        if not m.any():
            continue
        c = pre * a[..., None]
        # the lens is not perfectly corrected for colour: red focuses a touch wide, blue a touch tight,
        # which gives soft discs a faint warm edge behind focus, as on real glass
        rad = float(centres[i])
        fr = 0.035 if side < 0 else -0.035
        ks = [aperture_kernel(rad * (1 + fr)), aperture_kernel(rad), aperture_kernel(rad * (1 - fr)), aperture_kernel(rad)]
        size = max(q.shape[0] for q in ks)
        k4 = np.zeros((size, size, 4), np.float32)
        for ch, q in enumerate(ks):
            o = (size - q.shape[0]) // 2
            k4[o:o + q.shape[0], o:o + q.shape[0], ch] = q
        k = k4
        if k.shape[0] > 1:
            pad = k.shape[0] // 2
            ys, xs = np.where(m)
            y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
            x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
            sub = np.concatenate([c[y0:y1, x0:x1], a[y0:y1, x0:x1, None]], axis=2)
            # blur the window that can be affected; pad so light near the window edge is not lost
            subp = np.pad(sub, ((pad, pad), (pad, pad), (0, 0)))
            out = signal.fftconvolve(subp, k, mode="same", axes=(0, 1))[pad:-pad, pad:-pad]
            cb = np.zeros_like(c); ab = np.zeros_like(a)
            cb[y0:y1, x0:x1] = out[..., :3]; ab[y0:y1, x0:x1] = out[..., 3]
            ab = np.clip(ab, 0, 1); cb = np.maximum(cb, 0)
        else:
            cb, ab = c, a
        acc = acc * (1 - ab)[..., None] + cb
        acc_a = acc_a * (1 - ab) + ab
        sum_a += ab
    out = acc / np.maximum(acc_a, 1e-4)[..., None]
    return out * np.clip(sum_a, 0, 1)[..., None]
