"""Sky: colour is a function of elevation above the horizon, so the sky holds still in the world while
the camera moves. It is laid in flat bands with a drawn edge between them; there is no blend."""
import math
import numpy as np
import ink

STOPS = [(-2.0, "#ffb347"), (0.0, "#ff8f3a"), (1.6, "#f0506a"), (5.0, "#a5307f"), (10.0, "#522372"), (19.0, "#231a55"), (42.0, "#15123c")]
_D = {}
BANDS = [-0.6, 0.45, 1.15, 2.1, 3.3, 4.9, 7.0, 9.8, 13.6, 18.5, 26.0, 36.0]      # band edges, degrees above the horizon


def dither(h, w):
    """Fixed triangular dither, one 8-bit step peak to peak each way; the same every frame."""
    if (h, w) not in _D:
        r = np.random.default_rng(20261223)
        _D[(h, w)] = ((r.random((h, w, 1)) - r.random((h, w, 1))) / 255.0).astype(np.float32)
    return _D[(h, w)]


def horizon_y(cam):
    f = cam.R[2]
    pitch = math.asin(max(-1.0, min(1.0, f[1])))
    return ink.H / 2 + cam.shift[1] + cam.focal * math.tan(pitch)


def gradient(cam, amount=1.0, base=None, stops=STOPS, yh=None, focal=None, scale=1.0):
    """Sky image (H, W, 3) float32. amount blends from the flat base colour (0) to the full sky (1)."""
    H, W = ink.H, ink.W
    yh = horizon_y(cam) if yh is None else yh
    focal = cam.focal if focal is None else focal
    y = np.arange(H, dtype=np.float64) + 0.5
    elev = np.degrees(np.arctan((yh - y) / focal))
    # flat bands of colour with a drawn edge between them, as a colourist lays a sky: no blend anywhere.
    # Each edge wanders a little with the bearing, so it is fixed in the world and turns with the camera.
    x = np.arange(W, dtype=np.float64) + 0.5
    yaw = math.atan2(cam.R[2][0], cam.R[2][2])
    az = yaw + np.arctan((x - (W / 2 + cam.shift[0])) / focal)
    dpp = np.maximum(np.abs(np.gradient(elev)), 1e-6)             # degrees of elevation per pixel row
    cols = [at(0.5 * (BANDS[i] + BANDS[i + 1]), stops) for i in range(len(BANDS) - 1)]
    cols = [at(BANDS[0] - 1.0, stops)] + cols + [at(BANDS[-1] + 6.0, stops)]
    if base is not None and amount < 1.0:
        cols = [base + (c - base) * amount for c in cols]
    img = np.empty((H, W, 3), np.float64); img[:] = cols[0]
    for b, edge in enumerate(BANDS):                              # scale < 1: the same bands, pressed down towards the horizon,
        amp = (0.04 + 0.012 * edge) * scale                       # so a sky can rise out of a line with its colours whole
        edge = edge * scale
        wob = amp * (ink.vnoise(az * 9.0 + 3.1 * b, 4100 + b) + 0.5 * ink.vnoise(az * 31.0 + 1.7 * b, 4200 + b))
        t = np.clip((elev[:, None] - (edge + wob[None, :])) / dpp[:, None] + 0.5, 0.0, 1.0)[..., None]
        img = img * (1.0 - t) + np.asarray(cols[b + 1])[None, None, :] * t
    return img.astype(np.float32)


def at(elev, stops=STOPS):
    xs = [s[0] for s in stops]
    cols = np.array([ink.rgb(s[1]) for s in stops])
    return np.array([np.interp(elev, xs, cols[:, c]) for c in range(3)])
