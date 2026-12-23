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
    keys=[(0, 1.00, "drift"),
          (75, 0.90, "drift"),
          (90, 0.20, "gather-in"),      # first near agreement, bar 2 beat 3: almost a name
          (96, 0.20, "drift"),
          (120, 0.85, "let-go"),        # it slips
          (165, 0.75, "drift"),
          (180, 0.10, "gather-in"),     # second near agreement, bar 4 beat 1: closer
          (186, 0.10, "drift"),
          (212, 0.60, "let-go"),        # slips again, but not as far
          (226, 0.66, "drift"),         # the anticipation: it backs away a little before it comes
          (240, 0.0, "gather-in")],
    overshoot=-0.9,
    hold_from=264,           # from here to the end nothing moves: one frame, held (5.2 seconds)
    light=[(0, -9.0), (240, -5.0), (264, -4.8)],            # the key light's x: it travels, and stops with the faces
    sweep=[(0, 0.05), (240, 0.36), (264, 0.38)],            # where the hot band sits across the copper
    glow=[(0, 0.0), (30, 1.0), (420, 1.0)],                 # the soft slate light coming up at the start
    push=[(0, 0.10), (240, 0.006), (264, 0.0)],             # the one camera move: a slow push that lands with the catch
    flash=[(0, 1.0), (236, 1.0), (240, 2.4), (252, 1.2), (264, 1.0)],     # the key light kicks on the downbeat
)
STING = dict(
    frames=60,               # two seconds
    catch=24,
    keys=[(0, 0.55, "drift"),
          (9, 0.12, "gather-in"),       # the one near miss
          (16, 0.40, "let-go"),
          (24, 0.0, "gather-in")],
    overshoot=-0.9,
    hold_from=44,            # still for the last 16 frames; with the film's hold behind it as an end card it need not be longer
    light=[(0, -6.0), (24, -5.0), (44, -4.8)],
    sweep=[(0, 0.25), (24, 0.36), (44, 0.38)],
    glow=[(0, 1.0), (60, 1.0)],
    push=[(0, 0.03), (24, 0.004), (44, 0.0)],
    flash=[(0, 1.0), (20, 1.0), (24, 2.4), (36, 1.2), (44, 1.0)],
)
TEST = dict(
    frames=90,
    catch=60,
    keys=[(0, 0.85, "drift"), (24, 0.16, "gather-in"), (30, 0.16, "drift"), (46, 0.70, "let-go"), (60, 0.0, "gather-in")],
    overshoot=-0.9,
    hold_from=84,
    light=[(0, -7.5), (60, -5.0), (84, -4.8)],
    sweep=[(0, 0.20), (60, 0.36), (84, 0.38)],
    glow=[(0, 1.0), (90, 1.0)],
    push=[(0, 0.04), (60, 0.006), (84, 0.0)],
    flash=[(0, 1.0), (56, 1.0), (60, 2.4), (72, 1.2), (84, 1.0)],
)
CUTS = {"film": FILM, "sting": STING, "test": TEST}
SETTLE = 8                   # frames after the catch by which the spring is still to within a hair
