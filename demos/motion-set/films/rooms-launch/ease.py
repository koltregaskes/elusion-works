"""Named easing for this film: the set's lib/easing.json plus this film's easing.add.json.
Evaluation is the set's own (lib/easing.py); this module only merges the two tables, by name."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
import easing as _E  # noqa: E402

with open(os.path.join(HERE, "easing.add.json")) as _f:
    _ADD = json.load(_f)
for _kind in ("bezier", "spring"):
    for _name, _v in _ADD[_kind].items():
        if _name in _E.CURVES[_kind] and _E.CURVES[_kind][_name] != _v:      # the set has since adopted these names: same value is fine
            raise SystemExit("easing name defined differently by the set: " + _name)
        _E.CURVES[_kind][_name] = _v

USED = set()          # every curve name asked for, so a check can prove nothing unnamed was used
FPS = 60.0


def ease(name, t):
    USED.add(name)
    return _E.ease(name, min(1.0, max(0.0, t)))


def seg(frame, start, end, name):
    """Eased 0..1 progress of a (fractional) frame across [start, end]."""
    if end <= start:
        return 1.0 if frame >= start else 0.0
    return ease(name, (frame - start) / float(end - start))


def spring(name, frame, start):
    """Unit step response of a named spring, started at frame `start`."""
    USED.add(name)
    return _E.spring(name, (frame - start) / FPS)


def lerp(a, b, t):
    return a + (b - a) * t
