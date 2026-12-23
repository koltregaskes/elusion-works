"""Named easing curves for the whole set. The only place motion curves are defined
is easing.json; this module only evaluates them. No library default easing is used anywhere."""
import json, math, os

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "easing.json")) as _f:
    CURVES = json.load(_f)


def _bezier(p, t):
    x1, y1, x2, y2 = p
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    # solve x(s) = t by bisection (deterministic, no tolerance drift)
    lo, hi = 0.0, 1.0
    for _ in range(48):
        s = 0.5 * (lo + hi)
        x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3
        if x < t:
            lo = s
        else:
            hi = s
    s = 0.5 * (lo + hi)
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3


def ease(name, t):
    """Bezier ease by name, t in 0..1."""
    return _bezier(CURVES["bezier"][name], t)


def spring(name, seconds):
    """Unit step response of a named spring at a time in seconds (0 -> settles at 1)."""
    if seconds <= 0:
        return 0.0
    k = CURVES["spring"][name]["stiffness"]
    c = CURVES["spring"][name]["damping"]
    w0 = math.sqrt(k)
    z = c / (2 * w0)
    if z < 1.0:
        wd = w0 * math.sqrt(1 - z * z)
        e = math.exp(-z * w0 * seconds)
        return 1 - e * (math.cos(wd * seconds) + (z * w0 / wd) * math.sin(wd * seconds))
    e = math.exp(-w0 * seconds)
    return 1 - e * (1 + w0 * seconds)


def seg(frame, start, end, name):
    """Eased 0..1 progress of `frame` across [start, end]."""
    if end <= start:
        return 1.0 if frame >= start else 0.0
    return ease(name, (frame - start) / float(end - start))


def lerp(a, b, t):
    return a + (b - a) * t
