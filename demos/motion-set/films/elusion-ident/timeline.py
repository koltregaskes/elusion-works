"""The picture's timeline. Frames are the only clock; sound takes every cue from here.

30 frames a second, 120 beats a minute: a beat is 15 frames exactly, a bar is 60.
Three cuts share one scene: the film, the two-second sting, and the three-second test."""
FPS = 30
BPM = 120
BEAT = 15
BAR = 60

# Each cut: keys are (frame, how far the faces disagree, curve into this key). After `catch` the faces
# are carried by the spring `agree`, arriving with `overshoot` (per second) so they pass through and settle.
FILM = dict(
    frames=420,              # 14 seconds
    catch=240,               # bar 5, beat 1: every face that carries the name agrees
    keys=[(0, 1.40, "drift"),
          (75, 1.20, "drift"),
          (90, 0.20, "gather-in"),      # first near agreement, bar 2 beat 3: almost a name
          (96, 0.20, "drift"),
          (120, 0.85, "let-go"),        # it slips
          (165, 0.75, "drift"),
          (180, 0.10, "gather-in"),     # second near agreement, bar 4 beat 1: closer
          (186, 0.10, "drift"),
          (210, 0.60, "let-go"),        # slips again, but not as far
          (225, 0.66, "drift"),         # the anticipation: it backs away a little before it comes
          (236, 0.62, "drift"), (240, 0.0, "come-home")],
    overshoot=-0.9,
    hold_from=264,           # from here to the end nothing moves: one frame, held (5.2 seconds)
    light=[(0, -9.0), (240, -5.0), (264, -4.8)],            # the key light's x: it travels, and stops with the faces
    sweep=[(0, 0.05), (240, 0.36), (264, 0.38)],            # where the hot band sits across the copper
    glow=[(0, 0.0), (30, 1.0), (420, 1.0)],                 # the soft slate light coming up at the start
    lamp=[(0, 0.25), (239, 0.25), (240, 1.7), (252, 1.0)],   # the bar of light is held low until the catch, then kicks
    bar=[(0, 0.95), (240, 0.64), (264, 0.62)],              # the bar of light in the soft box travels down the glass and stops with the faces
    push=[(0, 0.10), (240, 0.006), (264, 0.0)],             # the one camera move: a slow push that lands with the catch
    flash=[(0, 1.0), (239, 1.0), (240, 3.6), (252, 1.3), (264, 1.0)],     # the key light kicks on the downbeat
)
STING = dict(
    frames=60,               # two seconds
    catch=24,
    keys=[(0, 0.55, "drift"),
          (9, 0.12, "gather-in"),       # the one near miss
          (16, 0.40, "let-go"),
          (24, 0.0, "come-home")],
    overshoot=-0.9,
    hold_from=44,            # still for the last 16 frames; with the film's hold behind it as an end card it need not be longer
    light=[(0, -6.0), (24, -5.0), (44, -4.8)],
    sweep=[(0, 0.25), (24, 0.36), (44, 0.38)],
    glow=[(0, 1.0), (60, 1.0)],
    lamp=[(0, 0.25), (23, 0.25), (24, 1.7), (36, 1.0)],
    bar=[(0, 0.70), (24, 0.63), (44, 0.62)],
    push=[(0, 0.03), (24, 0.004), (44, 0.0)],
    flash=[(0, 1.0), (20, 1.0), (24, 3.6), (36, 1.3), (44, 1.0)],
)
TEST = dict(
    frames=90,
    catch=60,
    keys=[(0, 0.85, "drift"), (24, 0.16, "gather-in"), (30, 0.16, "drift"), (46, 0.70, "let-go"), (60, 0.0, "come-home")],
    overshoot=-0.9,
    hold_from=84,
    light=[(0, -7.5), (60, -5.0), (84, -4.8)],
    sweep=[(0, 0.20), (60, 0.36), (84, 0.38)],
    glow=[(0, 1.0), (90, 1.0)],
    lamp=[(0, 0.25), (59, 0.25), (60, 1.7), (72, 1.0)],
    bar=[(0, 0.75), (60, 0.64), (84, 0.62)],
    push=[(0, 0.04), (60, 0.006), (84, 0.0)],
    flash=[(0, 1.0), (56, 1.0), (60, 3.6), (72, 1.3), (84, 1.0)],
)
CUTS = {"film": FILM, "sting": STING, "test": TEST}
SETTLE = 8                   # frames after the catch by which the spring is still to within a hair


# ---- sound cues, all taken from the picture above -------------------------------------------------
STAGGER = 2                  # must equal scene.STAGGER (review checks it)
ARRIVALS = 4                 # rings of faces under the name; the last arrives on the catch (review checks it against the scene)

# Three signatures, for choosing between by ear. Each is its own motif AND its own rhythm; every note
# sits on a frame where the picture does something (a near agreement, a slip, the backing away, the
# catch), and each resolves on the catch. The picture is the master: its events sit on the beat.
SIGNATURES = {
    #        (frame, note index) ; the last note is the resolution on the catch
    "A": dict(film=[(90, 0), (180, 1), (225, 2), (240, 3)], sting=[(9, 2), (24, 3)]),                 # long, long, short-long: a question asked twice, then answered
    "B": dict(film=[(180, 0), (210, 1), (225, 2), (240, 3)], sting=[(9, 2), (24, 3)]),                # silence, then a run-up of four that climbs into the catch
    "C": dict(film=[(90, 0), (120, 1), (180, 2), (210, 3), (240, 4)], sting=[(9, 3), (24, 4)]),       # call and fall, call and fall, home: five notes, each near miss answered by its slip
}


def cues(cut="film", sig="A"):
    c = CUTS[cut]; k = c["keys"]; out = [dict(frame=0, kind="room")]
    nears = [fa for (fa, va, _), (fb, vb, _) in zip(k[1:], k[2:]) if vb == va and va < 0.3]
    for n in nears:
        out.append(dict(frame=n, kind="near"))                               # glass ticking as the faces nearly meet
    for (fa, va, _), (fb, vb, curve) in zip(k, k[1:]):
        if curve == "let-go":
            out.append(dict(frame=fa, kind="slip", length=fb - fa))          # the faces letting go
    out.append(dict(frame=max(0, c["catch"] - 2 * BEAT), kind="riser", length=min(c["catch"], 2 * BEAT)))
    for i in range(ARRIVALS - 1):
        out.append(dict(frame=c["catch"] - (ARRIVALS - 1 - i) * STAGGER, kind="seat", i=i))    # each ring of faces seating
    out.append(dict(frame=c["catch"], kind="catch"))
    for f, n in SIGNATURES[sig][cut if cut in ("film", "sting") else "film"]:
        if f < c["frames"]:
            out.append(dict(frame=f, kind="note", n=n, last=(f == c["catch"])))
    return sorted(out, key=lambda q: q["frame"])
