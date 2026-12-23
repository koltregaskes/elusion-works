"""Picture timeline for the News Atlas explainer. The single clock for picture and sound.

30 frames a second, chosen because fine vector lines moving slowly read smoother at 30 than at 24.
Tempo 75 beats a minute, so one beat is exactly 24 frames and half a beat is 12.
One day of data is 96 quarter-hours; in the film a quarter-hour is 2 frames, so an hour is
8 frames: a third of a beat. The day therefore plays as 8 beats, 6.4 seconds.
"""
import json, os

FPS = 30
BEAT = 24
BPM = 60.0 * FPS / BEAT
STEP = 2                      # frames per quarter-hour of data
HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = json.load(open(os.path.join(HERE, "data", "fixture.json")))
NLINKS = len(FIXTURE["links"])

# Shots: name, first frame, last frame (inclusive), the one idea, how it is entered.
SHOTS = [
    ("plate",   0,    95,   "this is a map of one day",                    "opens on the dark plate; the globe is engraved in"),
    ("day",     96,   287,  "where the news happened, hour by hour",       "no cut: the clock starts on a beat"),
    ("places",  288,  383,  "the busiest places have names",               "no cut: the clock stops, the globe comes to rest"),
    ("links",   384,  527,  "events between two countries are lines",      "no cut: first line starts on a beat"),
    ("near",    528,  803,  "three busy pairs are close neighbours",       "no cut: an enlarged plate opens out of its marked box, then shrinks to an inset"),
    ("unroll",  804,  971,  "the globe opens flat so nothing is hidden",   "no cut: continuous change of projection"),
    ("map",     972,  1019, "the whole day on one equal-area map",         "no cut: the map comes to rest"),
    ("fold",    1020, 1331, "the same lines, laid side by side to compare", "no cut: each line straightens into its own bar"),
    ("chart",   1332, 1511, "what the day's busiest pairs have in common",  "no cut: the chart comes to rest under its finding"),
]
DURATION = 1512               # 50.4 seconds, 63 beats: the finding is held for more than five
S = {n: (a, b) for n, a, b, _, _ in SHOTS}

DAY0 = S["day"][0]                                   # frame at which quarter-hour 0 starts to arrive
LINK0 = S["links"][0]
LINK_STAGGER = 18                                    # three lines every two beats
LINK_DRAW = 30

# A pair whose two ends both lie in this box is drawn in the close view, not on the world map: at the
# world's scale its line would be a speck. (The box is the area of the enlarged map; scene.py checks it.)
NEAR_BOX = (32.0, 28.0, 54.0, 39.0)                  # lon0, lat0, lon1, lat1


def _near(code):
    c = FIXTURE["countries"][code]
    return NEAR_BOX[0] <= c["lon"] <= NEAR_BOX[2] and NEAR_BOX[1] <= c["lat"] <= NEAR_BOX[3]


REGIONAL = tuple(i for i, l in enumerate(FIXTURE["links"]) if _near(l["a"]) and _near(l["b"]))
WORLD = tuple(i for i in range(NLINKS) if i not in REGIONAL)
CTX0 = LINK0 + len(WORLD) * LINK_STAGGER             # the grey lines arrive after the last world line has started
BOX = (CTX0 + 26, CTX0 + 48)                         # the region is marked on the globe before anything opens
OPEN = (S["near"][0], S["near"][0] + 36)             # the enlarged plate opens out of the marked box; its map does not move
NEAR_LINE0 = OPEN[1] + 18                            # its names are up before its first line starts
PULL = (S["near"][0] + 160, S["near"][0] + 256)      # the plate shrinks, slowly enough to follow, to an inset
UNROLL = (S["unroll"][0], S["unroll"][1] - 11)       # the projection moves for 156 frames, then settles
FOLD = (S["fold"][0], S["fold"][1])
FOLD_STAGGER = 12                                    # half a beat between one line leaving and the next
FOLD_TRAVEL = 160                                    # six beats from map to row, at the line's own length and width: slow enough to follow
SHRINK = (FOLD[0] + 92, FOLD[0] + 228)               # the map stands still until every line has lifted, then steps aside
MEASURE = (FOLD[0] + 250, FOLD[0] + 313)             # the change of measure, as its own beat: width becomes length

# Frames that are exact copies of an earlier frame: the film holds dead still there.
HOLD_SPANS = [(S["places"][0] + 40, S["places"][0] + 62), (NEAR_LINE0 + 2 * LINK_STAGGER + LINK_DRAW + 8, PULL[0] - 14),
              (S["map"][0] + 30, S["map"][1] - 6), (S["chart"][0] + 66, S["chart"][1])]
HOLDS = tuple((f, a) for a, b in HOLD_SPANS for f in range(a + 1, b + 1))
BLACK_FRAMES = ()
REVIEW_CROPS = ((0.62, 0.45), (0.14, 0.55), (0.86, 0.84))


def step_at(frame):
    """How many quarter-hours of the day have fully arrived at this frame (0..96)."""
    return max(0, min(96, (frame - DAY0) // STEP))


def link_start(i):
    """World lines are drawn first, in order of size; the three close neighbours are drawn in the close view."""
    if i in REGIONAL:
        return NEAR_LINE0 + REGIONAL.index(i) * LINK_STAGGER
    return LINK0 + WORLD.index(i) * LINK_STAGGER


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
cue(OPEN[0], "unroll", length=OPEN[1] - OPEN[0])      # the plate opening and shrinking use the same voice as the unrolling: the map changing
cue(OPEN[1], "rest")
cue(PULL[0], "unroll", length=PULL[1] - PULL[0])
cue(UNROLL[0], "unroll", length=UNROLL[1] - UNROLL[0])
cue(UNROLL[1], "rest")
for i in range(NLINKS):
    cue(fold_start(i), "lift", link=i)
    cue(fold_start(i) + FOLD_TRAVEL, "land", link=i)  # each bar arriving in its row
cue(MEASURE[1], "rest")                              # every bar at its count
cue(S["chart"][0] + 24, "close")
