"""Named curves only. Loads the set's lib/easing.json and this film's easing.add.json; a name that is
in neither is an error. Also evaluates a named spring from any starting offset and speed, which the
set's library does not do (it only gives the unit step)."""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib")
sys.path.insert(0, LIB)
import easing as _lib  # noqa: E402

with open(os.path.join(HERE, "easing.add.json")) as _f:
    _ADD = json.load(_f)
for _kind in ("bezier", "spring"):
    for _name, _v in _ADD[_kind].items():
        if _name in _lib.CURVES[_kind]:
            raise ValueError("easing.add.json redefines the set's curve %r" % _name)
        _lib.CURVES[_kind][_name] = _v
USED = set()


def ease(name, t):
    USED.add("bezier:" + name)
    return _lib.ease(name, t)


def seg(frame, a, b, name):
    USED.add("bezier:" + name)
    return _lib.seg(frame, a, b, name)


def params(name):
    USED.add("spring:" + name)
    s = _lib.CURVES["spring"][name]
    return float(s["stiffness"]), float(s["damping"])


def step(name, seconds):
    USED.add("spring:" + name)
    return _lib.spring(name, seconds)


def ring(name, seconds, x0=0.0, v0=0.0):
    """Offset from rest of a named spring released at offset x0 with speed v0 (units per second)."""
    if seconds <= 0:
        return x0
    k, c = params(name)
    w0 = math.sqrt(k); z = c / (2 * w0)
    if z < 1.0:
        wd = w0 * math.sqrt(1 - z * z)
        e = math.exp(-z * w0 * seconds)
        return e * (x0 * math.cos(wd * seconds) + ((v0 + z * w0 * x0) / wd) * math.sin(wd * seconds))
    e = math.exp(-w0 * seconds)
    return e * (x0 + (v0 + w0 * x0) * seconds)
