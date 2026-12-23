"""Plant one fault at a time and require the film's checks to catch it. A check that cannot fail is no check."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "lib"))
import review_atlas as R

fails = 0


def expect(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


def write(rows):
    fd, p = tempfile.mkstemp(suffix=".jsonl"); os.close(fd)
    with open(p, "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)
    return p


def lab(i, text, box, size=24, alpha=1.0):
    return dict(id=i, text=text, box=box, alpha=alpha, size=size, readable=True)


# lettering
clean = [dict(frame=f, labels=[lab("legend:A", "A", [10, 10, 60, 30]), lab("value:A", "852", [100, 10, 140, 30])]) for f in range(4)]
r = R.label_checks(write(clean), 100)
expect("clean labels: no collision", r["collisions"] == 0)
bad = [dict(frame=f, labels=[lab("legend:A", "A", [10, 10, 60, 30]), lab("value:A", "852", [50, 12, 90, 32])]) for f in range(4)]
expect("overlapping labels are caught", R.label_checks(write(bad), 100)["collisions"] > 0)
fast = [dict(frame=f, labels=[lab("legend:A", "A", [10 + 9 * f, 10, 60 + 9 * f, 30])]) for f in range(4)]
expect("text moving 9 px a frame is caught", R.label_checks(write(fast), 100)["max_text_speed_px"] > R.FLOOR["text_speed_px"])
small = [dict(frame=0, labels=[lab("legend:A", "A", [10, 10, 60, 30], size=12)])]
expect("12 px key text is caught", R.label_checks(write(small), 100)["smallest_key_text_px"] < R.FLOOR["key_text_min_px"])

# numbers
ok_n = [dict(frame=0, labels=[lab("value:A", "852", [0, 0, 10, 10])])]
expect("a fixture number passes", not R.truth_checks(write(ok_n))["not_from_fixture"])
bad_n = [dict(frame=0, labels=[lab("value:A", "853", [0, 0, 10, 10])])]
expect("a number that is not in the fixture is caught", bool(R.truth_checks(write(bad_n))["not_from_fixture"]))

# line tracking
def trk(f, x, colour="#338ced"):
    return dict(frame=f, tracks=[dict(id="ISR-USA", colour=colour, drawn=1.0, pts=[[x + k, 100.0] for k in range(5)])])
smooth = R.track_checks(write([trk(f, 10.0 * f) for f in range(10)]))
expect("smooth line: small steps", smooth["max_step_px"] <= R.FLOOR["track_step_px"])
jump = R.track_checks(write([trk(f, 10.0 * f + (200 if f >= 5 else 0)) for f in range(10)]))
expect("a 210 px jump is caught", jump["max_step_px"] > R.FLOOR["track_step_px"])
# lettering against lines, at a held frame
hf = R.T.HOLD_SPANS[0][0] + 1
lp = write([dict(frame=hf, labels=[lab("country:X", "X", [100, 90, 160, 110])])])
tp = write([dict(frame=hf, tracks=[dict(id="A-B", colour="#338ced", drawn=1.0, w=6.0, pts=[[0.0, 200.0], [300.0, 200.0]])])])
expect("a label clear of a line passes", R.label_line_checks(lp, tp, 100)["touching"] == 0)
tp2 = write([dict(frame=hf, tracks=[dict(id="A-B", colour="#338ced", drawn=1.0, w=6.0, pts=[[0.0, 100.0], [300.0, 100.0]])])])
expect("a label lying on a line is caught", R.label_line_checks(lp, tp2, 100)["touching"] > 0)
print(json.dumps({k: v for k, v in jump.items() if k != "per_line"}))
sys.exit(1 if fails else 0)
