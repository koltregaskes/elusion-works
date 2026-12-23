"""Picture timeline for the Elusion Works ident: the single clock for picture and sound.

60 frames a second (crisp type motion; the fastest passes move about a letter's width a frame and need
the temporal resolution). Tempo 120 beats a minute, so one beat is exactly 30 frames and a bar of four
is 120 frames. 15 seconds: seven and a half bars. The catch is the downbeat of bar seven, frame 720.

Everything is stated in whole frames. scene.py and sound.py both read this file and nothing else."""
FPS = 60
BEAT = 30
BAR = 120
BPM = 60.0 * FPS / BEAT
DURATION = 900
W, H = 1920, 1080

# ---------------------------------------------------------------- the lock-up (final, measured)
CAP = 104.0                 # cap height of the wordmark in pixels
WGHT = 700                  # Outfit Bold: the weight the site sets "Works" in
TRACKING = 0.03             # em; capitals are set a little open
WORD_GAP = 0.40             # of cap height, between ELUSION and WORKS
MARK_H = 1.42               # mark height, of cap height
MARK_GAP = 0.55             # of cap height, between mark and wordmark
PAD = 0.62                  # the gate's margin round the lock-up, of cap height, equal on all four sides
CENTRE = (960.0, 540.0)     # the lock-up's optical centre
TITLE_SAFE = 0.90

# ---------------------------------------------------------------- the frame (gate)
GATE_W, GATE_H = 592.0, 333.0          # its resting shape: 16 by 9

# ---------------------------------------------------------------- tracks the word runs on
# Each is a smooth curve through these points, running left to right so the letters stay upright.
TRACKS = {
    "dive":    [(-3200, 215), (-900, 262), (300, 330), (960, 452), (1700, 610), (2900, 742), (5200, 800)],
    "ramp":    [(-2600, 180), (-300, 228), (560, 322), (1180, 520), (1880, 742), (2900, 842), (5200, 880)],
    "climb":   [(-2400, 2650), (-700, 1560), (300, 968), (960, 560), (1560, 214), (2500, -420), (4200, -1500)],
    "floor":   [(-3600, 962), (960, 962), (5600, 962)],
    "ceiling": [(-3600, 118), (960, 118), (5600, 118)],
    "line":    [(-3600, 540), (960, 540), (5600, 540)],
}

# The word's run: (first frame, last frame, track, x of the word's centre at each end, curve).
# x is where the centre of the word sits along the track, given as the screen x of that track point.
# Between runs the word is off screen; scene.py refuses to render if a switch would be visible.
WORD = [
    (0,    44,  "dive",   -1900, -1900, "even"),      # waiting off left
    (44,  128,  "dive",   -1900,  3900, "coast"),     # 1 late: straight through, left to right, never slowing
    (128, 150,  "ramp",    3950,  3950, "even"),
    (150, 196,  "ramp",    3950,  1840, "brake"),     # 2 overshoot: backs in from the right, mark first...
    (196, 214,  "ramp",    1840,  1840, "even"),      #   ...stops dead...
    (214, 246,  "ramp",    1840,  3950, "launch"),    #   ...and is gone the way it came
    (246, 262,  "climb",  -1500, -1500, "even"),
    (262, 300,  "climb",  -1500,   700, "brake"),     # 3 too tight: climbs into the frame and sits in it, far too wide for it
    (300, 330,  "climb",    700,   960, "creep"),
    (330, 368,  "climb",    960,  3400, "launch"),    #   squeezes out of the top corner as the frame grabs
    (368, 396,  "floor",   3950,  3950, "even"),
    (396, 492,  "floor",   3950, -1950, "creep"),     # 4 lost: creeps along the bottom, in the dark, behind the frame's back
    (492, 520,  "ceiling", -1950, -1950, "even"),
    (520, 566,  "ceiling", -1950,  3950, "coast"),    # 5 bait: a fast pass along the top. The frame does not bite.
    (566, 596,  "line",    3950,  3950, "even"),
    (596, 640,  "line",    3950, -1950, "coast"),     # 6 flinch: straight through the frame's own patch, right to left
]
STRETCH = 0.0042            # tracking opens with speed: fraction per pixel a frame

# ---------------------------------------------------------------- the catch
CATCH = 720                 # the downbeat of bar seven: the last piece lands and the gate snaps shut
STAGGER = 2                 # frames between one piece landing and the next
RUN_FROM = 650              # the last run starts: the whole train, decelerating, each piece timed to its own landing
RUN_IN_SPEED = 22.0         # pixels a frame at which each piece meets its place
RUN_IN_DECEL = 0.80         # pixels a frame, per frame, shed on the way in
FIRST_LANDS = CATCH - 12 * STAGGER      # the far end of the word (the S) reaches the gate's edge
LUNGE_FROM = CATCH - 14     # the gate stops waiting and goes to get the rest of the word
LUNGE_PAST = 38.0           # pixels by which its edge overshoots the lock-up before it corrects
STILL_FROM = 780            # from here to the end every frame is the identical lock-up
HOLDS = [(STILL_FROM, DURATION - 1)]
ACCENTS = [dict(frame=CATCH, frames=2, what="the flash of light as the gate snaps shut on the downbeat")]
READ = [(CATCH + 8, DURATION - 1)]     # from here the lock-up is there to be read: slow and unblurred

# ---------------------------------------------------------------- what the frame is trying to do
# (first frame, spring, target, (width, height)).  Targets:
#   ("at", x, y)                    a fixed point
#   ("wait",)                       against the right-hand end of where the lock-up will be, at its height
#   ("word", along, lead_frames)    a point on the word (-0.5 mark end .. +0.5 far end); lead > 0 guesses
#                                   ahead from the word's present speed, lead < 0 is where it was
FRAME = [
    (0,   "poise",   ("at", 960, 540),          (GATE_W, GATE_H)),
    (70,  "hunt",    ("word", 0.20, 0),         (GATE_W, GATE_H)),     # 1 late: starts after the word has gone by
    (124, "sulk",    ("at", 1260, 600),         (GATE_W, GATE_H)),
    (156, "lunge",   ("word", -0.5, 16),        (GATE_W, GATE_H)),     # 2 overshoot: leads the mark, guesses it keeps coming
    (203, "hunt",    ("word", -0.5, 0),         (GATE_W, GATE_H)),     #   comes back for it
    (222, "sulk",    ("at", 1090, 560),         (GATE_W, GATE_H)),
    (264, "poise",   ("at", 960, 560),          (GATE_W, GATE_H)),     # 3 too tight: it is right there, and does not fit
    (300, "hunt",    ("at", 960, 560),          (1180, 420)),          #   opens wide to take it all
    (338, "lunge",   ("word", -0.2, 4),         (760, 400)),           #   grabs as it goes
    (366, "saccade", ("at", 1420, 300),         (GATE_W, GATE_H)),     # 4 lost: looks up right...
    (396, "saccade", ("at", 500, 330),          (GATE_W, GATE_H)),     #   ...up left...
    (426, "saccade", ("at", 1300, 520),         (GATE_W, GATE_H)),     #   ...across...
    (452, "lunge",   ("word", 0.5, -3),         (GATE_W, GATE_H)),     #   ...down, onto the last letter, as it leaves
    (486, "sulk",    ("at", 960, 540),          (GATE_W, GATE_H)),     # 5 gives up chasing. Comes back to the middle.
    (528, "poise",   ("at", 960, 500),          (GATE_W, GATE_H)),     #   a glance up at the bait, no more
    (560, "poise",   ("at", 960, 540),          (GATE_W, GATE_H)),     #   gathers itself, still
    (600, "saccade", ("at", 810, 540),          (GATE_W, GATE_H)),     # 6 flinch: the word comes from the right and it jerks left, the wrong way
    (614, "lunge",   ("word", 0.5, -2),         (GATE_W, GATE_H)),     #   whips back late: only the last letter clips its edge
    (634, "poise",   ("wait",),                 (420, None)),          #   and now it knows the line. Waits where the word must end.
    (682, "poise",   ("wait",),                 (372, None)),          #   draws in before it springs (anticipation)
]
GATE_OPENS = 30             # beat two of bar one: the gate lights

# ---------------------------------------------------------------- how the letters stand off the wall
LIFT_FLY = 30.0             # pixels off the wall while running
LIFT_REST = 0.0             # in the lock-up the letters are on the wall: no shadow under what is to be read
DEPTH_FLY = 0.085           # block depth while running (fraction of the distance to the point of view)

# ---------------------------------------------------------------- sound cues (filled in by cues())
CUES = []


def cue(frame, kind, **kw):
    CUES.append(dict(frame=int(frame), kind=kind, **kw))


def beat(bar, b=1):
    """Frame of beat b (1..4) of bar (1..)."""
    return (bar - 1) * BAR + (b - 1) * BEAT


REVIEW_CROPS = ((0.5, 0.5), (0.12, 0.5), (0.88, 0.5))
BLACK_FRAMES = ()


# ---------------------------------------------------------------- sound cues, all from the picture above
# The signature is four notes. Each miss plays as far as the frame got and slips away; only the catch
# is allowed the fourth. "note" n is the index into the signature (0..3).
def _cues():
    cue(0, "room")
    cue(GATE_OPENS, "gate")                                   # the gate lights
    # word passes: a body of air going by, length and direction from the run itself
    for a, b, trk, xa, xb, curve in WORD:
        if xa != xb:
            cue(a, "pass", length=b - a, direction=1 if xb > xa else -1, track=trk)
    # the frame's moves that have a transient
    for f, spring, target, size in FRAME:
        if spring in ("lunge", "saccade"):
            cue(f, "tick" if spring == "saccade" else "lunge")
    # the signature, attempted and dropped
    cue(beat(1, 4), "note", n=0); cue(beat(2, 1), "slip", n=0)
    cue(beat(2, 3), "note", n=0); cue(beat(2, 4), "note", n=1); cue(beat(3, 1), "slip", n=1)
    cue(beat(3, 2), "note", n=0); cue(beat(3, 3), "note", n=1); cue(beat(3, 4), "note", n=2); cue(beat(4, 1), "slip", n=2)
    cue(beat(5, 1), "note", n=0, soft=True); cue(beat(5, 3), "note", n=1, soft=True)
    # the pick-up into the catch: three notes on the beats of bar six, then the downbeat
    cue(beat(6, 2), "note", n=0); cue(beat(6, 3), "note", n=1); cue(beat(6, 4), "note", n=2)
    cue(RUN_FROM, "riser", length=FIRST_LANDS - RUN_FROM)
    for i in range(12, 0, -1):
        cue(CATCH - STAGGER * i, "land", i=12 - i)            # twelve letters, two frames apart: a ruff into the downbeat
    cue(CATCH, "catch")                                       # the mark lands, the gate snaps shut
    cue(CATCH, "note", n=3)                                   # and the signature resolves


_cues()
