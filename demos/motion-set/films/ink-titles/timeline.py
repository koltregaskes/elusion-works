"""Picture timeline for the ink titles, "The Long Corridor".

The single clock for the film. Shots, camera moves, cards, the walker's steps and every sound cue
are stated here in whole frames; scene.py and sound.py both read this file.

24 frames a second. Tempo 72 beats a minute: one beat is exactly 20 frames, one bar of four is 80
frames, and the film is nine bars, 720 frames, 30 seconds. The walker takes a step every 10 frames
(half a beat). Drawn layers (line boil, the walker, drawn-on effects, type reveals) change only on
even frames; the camera and parallax change every frame."""
FPS = 24
BEAT = 20
BAR = 80
BPM = 60.0 * FPS / BEAT
DURATION = 720
STEP = 10            # frames between footfalls
TWOS = 2

SHOTS = [
    ("corridor", 0,   159, "opens on the walker mid-stride inside the corridor"),
    ("outside",  160, 399, "cut on action, on a footfall; graphic match: the posts stay where they were on screen, seen from outside"),
    ("world",    400, 719, "no cut: the frame becomes a panel, its lower border becomes the horizon"),
]


def shot_at(frame):
    for name, a, b, _ in SHOTS:
        if a <= frame <= b:
            return name, a, b
    raise ValueError(frame)


def drawn(frame):
    """The frame a drawn layer shows: drawings are held for two frames."""
    return frame - frame % TWOS


# -- corridor
CORRIDOR_TRUCK = (0, 159)            # slow truck back along the corridor, one named curve
CARD1 = (40, 148)                    # ELUSION WORKS presents
# -- outside
OUTSIDE_PULL = (160, 380)            # pull back and crane down: the corridor is the top of a viaduct
CARD2 = (240, 356)                   # an AXY LUSION picture
# -- world (one continuous shot)
PAGE_OUT = (400, 464)                # the frame recedes and is a panel on a page
LINE_ANT = (468, 480)                # anticipation: the border line draws back a little
LINE_RUN = (480, 516)                # the lower border runs out to both edges of the frame
SHRINK = (500, 604)                  # the page falls away to a point on that line
FLOOD = (508, 610)                   # colour floods from the line: it is the horizon
WORLD_INK = (524, 616)               # the far viaduct inks itself outward from the walker
LAMPS = (536, 648)                   # lamps come on along the viaduct, outward from the walker
TITLE_BOX_ON = 602                   # the title's box is ruled: two sides, four sides, then its ground
TITLE_LETTERS = (610, 640)           # letters land whole, one every two frames
TITLE_ON = 640                       # the title is complete on the downbeat of bar 9
HOLD = (696, 719)                    # dead still: every frame identical to frame 696
HOLDS = tuple((f, HOLD[0]) for f in range(HOLD[0] + 1, HOLD[1] + 1))
BLACK_FRAMES = ()
# frames where something is meant to change at once: the cut, whole-word and whole-letter reveals, cards leaving
EVENTS = None      # filled in below
REVIEW_CROPS = ((0.5, 0.5), (0.3, 0.35), (0.72, 0.62))

TITLE = ("THE LONG", "CORRIDOR")
CARD1_TEXT = ("ELUSION WORKS", "presents")
CARD2_TEXT = ("an AXY LUSION", "picture")

# -- sound cues: frame of the transient, patch name in sound.py
CUES = []


def cue(frame, kind, **kw):
    CUES.append(dict(frame=int(frame), kind=kind, **kw))


cue(0, "air", length=DURATION)                 # the space itself: never silent
cue(0, "drone", length=DURATION)
for _f in range(0, 400, STEP):                 # footfalls: close in the corridor, then far and small
    cue(_f, "step", shot=shot_at(_f)[0], n=_f // STEP)
cue(CARD1[0], "nib")                           # caption box lands
cue(CARD1[0] + 8, "nib", soft=True)
cue(160, "cut")                                # the cut to outside: the air opens
cue(160, "swell", length=OUTSIDE_PULL[1] - 160)
cue(CARD2[0], "nib")
cue(CARD2[0] + 8, "nib", soft=True)
cue(320, "horn")                               # something very large answers, far off (bar 5)
cue(400, "paper")                              # the frame becomes a page
cue(LINE_ANT[0], "draw", length=LINE_ANT[1] - LINE_ANT[0])
cue(LINE_RUN[0], "line")                       # the line leaves: hard onset on the downbeat of bar 7
cue(LINE_RUN[0], "run", length=LINE_RUN[1] - LINE_RUN[0])
cue(SHRINK[0], "fall", length=SHRINK[1] - SHRINK[0])
cue(560, "horn", low=True)                     # bar 8
for _i, _f in enumerate(range(TITLE_LETTERS[0], TITLE_LETTERS[1], 2)):
    cue(_f, "letter", n=_i)
cue(TITLE_ON, "impact")
cue(TITLE_ON, "chord", length=DURATION - TITLE_ON)

EVENTS = sorted(set([160, 400, CARD1[0], CARD1[0] + 2, CARD1[0] + 4, CARD1[0] + 8, CARD1[1] + 1, CARD2[0], CARD2[0] + 2, CARD2[0] + 4, CARD2[0] + 8, CARD2[1] + 1]
                    + [TITLE_BOX_ON, TITLE_BOX_ON + 2, TITLE_BOX_ON + 4] + list(range(TITLE_LETTERS[0], TITLE_ON + 1, 2))))
