"""Sky: the only gradient in the film. Colour is a function of elevation above the horizon, so the
sky holds still in the world while the camera moves. The gradient is dithered with a fixed pattern
one 8-bit step deep; everything drawn over it stays exactly flat."""
import math
import numpy as np
import ink

STOPS = [(-2.0, "#ffb347"), (0.0, "#ff8f3a"), (1.6, "#f0506a"), (5.5, "#a5307f"), (13.0, "#522372"), (28.0, "#231a55"), (60.0, "#15123c")]
_D = {}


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


def gradient(cam, amount=1.0, base=None, stops=STOPS, yh=None, focal=None):
    """Sky image (H, W, 3) float32. amount blends from the flat base colour (0) to the full sky (1)."""
    H, W = ink.H, ink.W
    yh = horizon_y(cam) if yh is None else yh
    focal = cam.focal if focal is None else focal
    y = np.arange(H, dtype=np.float64) + 0.5
    elev = np.degrees(np.arctan((yh - y) / focal))
    xs = [s[0] for s in stops]
    cols = np.array([ink.rgb(s[1]) for s in stops])
    g = np.stack([np.interp(elev, xs, cols[:, c]) for c in range(3)], 1)
    if base is not None and amount < 1.0:
        g = base[None, :] + (g - base[None, :]) * amount
    img = np.repeat(g[:, None, :], W, axis=1).astype(np.float32)
    return img + dither(H, W)


def at(elev, stops=STOPS):
    xs = [s[0] for s in stops]
    cols = np.array([ink.rgb(s[1]) for s in stops])
    return np.array([np.interp(elev, xs, cols[:, c]) for c in range(3)])
