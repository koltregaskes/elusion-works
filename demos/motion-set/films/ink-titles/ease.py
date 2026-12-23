"""Easing for this film: the set's named curves plus the additions in easing.add.json."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
import easing as _e          # noqa: E402

with open(os.path.join(HERE, "easing.add.json")) as _f:
    _add = json.load(_f)
for _k in ("bezier", "spring"):
    for _n, _v in _add[_k].items():
        if _n in _e.CURVES[_k]:
            raise ValueError("easing name already in the library: " + _n)
        _e.CURVES[_k][_n] = _v
ease, spring, seg, lerp = _e.ease, _e.spring, _e.seg, _e.lerp
