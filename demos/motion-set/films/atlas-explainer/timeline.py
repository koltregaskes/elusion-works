"""Picture timeline for the News Atlas explainer. The single clock for picture and sound.

30 frames a second, chosen because fine vector lines moving slowly read smoother at 30 than at 24.
Tempo 75 beats a minute, so one beat is exactly 24 frames and half a beat is 12.
One day of data is 96 quarter-hours; in the film a quarter-hour is 3 frames, so an hour is
12 frames: half a beat. The day therefore plays as 24 half-beats, 9.6 seconds.
"""
import json, os

FPS = 30
BEAT = 24
BPM = 60.0 * FPS / BEAT
STEP = 3                      # frames per quarter-hour of data
HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = json.load(open(os.path.join(HERE, "data", "fixture.json")))
NLINKS = len(FIXTURE["links"])

# Shots: name, first frame, last frame (inclusive), the one idea, how it is entered.
SHOTS = [
    ("plate",   0,    95,   "this is a map of one day",                    "opens on the dark plate; the globe is engraved in"),
    ("day",     96,   383,  "where the news happened, hour by hour",       "no cut: the clock starts on a beat"),
    ("places",  384,  503,  "the busiest places have names",               "no cut: the clock stops, the globe comes to rest"),
    ("links",   504,  695,  "events between two countries are lines",      "no cut: first line starts on a beat"),
    ("unroll",  696,  863,  "the globe opens flat so nothing is hidden",   "no cut: continuous change of projection"),
    ("map",     864,  911,  "the whole day on one equal-area map",         "no cut: the map comes to rest"),
    ("fold",    912,  1223, "the same lines, laid side by side to compare", "no cut: each line straightens into its own bar"),
    ("chart",   1224, 1343, "what News Atlas is for",                      "no cut: the chart comes to rest"),
]
DURATION = 1344               # 44.8 seconds, 56 beats
S = {n: (a, b) for n, a, b, _, _ in SHOTS}

DAY0 = S["day"][0]                                   # frame at which quarter-hour 0 starts to arrive
LINK0 = S["links"][0]
LINK_STAGGER = 18                                    # three lines every two beats
LINK_DRAW = 30
UNROLL = (S["unroll"][0], S["unroll"][1] - 11)       # the projection moves for 156 frames, then settles
FOLD = (S["fold"][0], S["fold"][1])
FOLD_STAGGER = 12                                    # half a beat between one line leaving and the next
FOLD_TRAVEL = 160                                    # six beats from map to row, at the line's own length and width: slow enough to follow
SHRINK = (FOLD[0] + 92, FOLD[0] + 228)               # the map stands still until every line has lifted, then steps aside
MEASURE = (FOLD[0] + 250, FOLD[0] + 313)             # the change of measure, as its own beat: width becomes length

# Frames that are exact copies of an earlier frame: the film holds dead still there.
HOLD_SPANS = [(S["places"][0] + 40, S["places"][0] + 74), (S["map"][0] + 30, S["map"][1] - 6), (S["chart"][0] + 60, S["chart"][1])]
HOLDS = tuple((f, a) for a, b in HOLD_SPANS for f in range(a + 1, b + 1))
BLACK_FRAMES = ()
REVIEW_CROPS = ((0.62, 0.45), (0.14, 0.55), (0.86, 0.84))


def step_at(frame):
    """How many quarter-hours of the day have fully arrived at this frame (0..96)."""
    return max(0, min(96, (frame - DAY0) // STEP))


def link_start(i):
    return LINK0 + i * LINK_STAGGER


def fold_start(i):
    return FOLD[0] + 4 + i * FOLD_STAGGER


# Sound cues. kind is a patch in sound.py; frame is the picture frame of the onset.
CUES = []


def cue(frame, kind, **kw):
    CUES.append(dict(frame=int(frame), kind=kind, **kw))


cue(0, "room")
cue(24, "engrave", length=60)                        # the globe being drawn
for h in range(24):                                  # one pulse an hour, made from that hour's data
    cue(DAY0 + h * 4 * STEP, "hour", hour=h)
cue(S["places"][0], "rest")                          # the clock stops
for i in range(NLINKS):
    cue(link_start(i), "line", link=i, length=LINK_DRAW)
cue(UNROLL[0], "unroll", length=UNROLL[1] - UNROLL[0])
cue(UNROLL[1], "rest")
for i in range(NLINKS):
    cue(fold_start(i), "lift", link=i)
    cue(fold_start(i) + FOLD_TRAVEL, "land", link=i)  # each bar arriving in its row
cue(MEASURE[1], "rest")                              # every bar at its count
cue(S["chart"][0] + 24, "close")
