"""Picture timeline for the Axy Lusion object film.

This file is the single clock for the film: shots, part moves, light sweeps, focus pulls
and sound cues are all stated here in whole frames. The scene script and the sound
script both read it, so picture and sound cannot drift apart.

24 frames a second. Tempo 90 beats a minute, so one beat is exactly 16 frames
and one bar of four is 64 frames.
"""
FPS = 24
BEAT = 16            # frames
BAR = 64             # frames
BPM = 60.0 * FPS / BEAT
DURATION = 600       # frames, 25 seconds

# Shots: name, first frame, last frame (inclusive), cut note (what the cut lands on).
SHOTS = [
    ("macro",    0,   111, "opens from black on the softbox arriving"),
    ("float",    112, 223, "cut on the highlight leaving frame, matched to the highlight entering the glass"),
    ("assemble", 224, 399, "cut on action: the first ring already travelling"),
    ("iris",     400, 479, "cut on the last ring seating, matched circle to circle"),
    ("hero",     480, 599, "cut on the iris closing, matched circle to circle"),
]


def shot_at(frame):
    for name, a, b, _ in SHOTS:
        if a <= frame <= b:
            return name, a, b
    raise ValueError(frame)


# Assembly order, rear to front. Each entry: part, frame its travel starts, frame it seats.
# Starts are staggered by 4 frames inside a group; every seat frame is on a beat.
ASSEMBLY = [
    # part            start  seat   turns (screw rotation while travelling)
    ("rear_barrel",    212,  240,  0.35),
    ("aperture_ring",  232,  272,  0.50),
    ("mid_barrel",     236,  288,  0.30),
    ("iris",           252,  304,  0.00),
    ("focus_ring",     280,  336,  0.75),
    ("front_barrel",   284,  352,  0.40),
    ("front_glass",    316,  368,  0.00),
    ("front_rim",      340,  384,  1.00),
]

# Exploded offsets along the optical axis, in millimetres (0 is seated).
EXPLODE = {
    "mount":          -26.0,
    "rear_barrel":    -14.0,
    "aperture_ring":   -2.0,
    "mid_barrel":      12.0,
    "iris":            24.0,
    "focus_ring":      40.0,
    "front_barrel":    62.0,
    "front_glass":     80.0,
    "front_rim":       96.0,
}

# Sound cues. kind is a patch name in sound.py; frame is the picture frame of the transient.
CUES = []


def cue(frame, kind, **kw):
    CUES.append(dict(frame=int(frame), kind=kind, **kw))


# -- macro shot: softbox slides over the knurl, focus racks near to far
MACRO_SWEEP = (8, 88)        # softbox travel
MACRO_RACK = (32, 80)        # focus pull
cue(0, "room")                       # room tone for the whole film
cue(8, "sweep", length=80)           # the softbox arriving, a soft airy rise
cue(32, "rack", length=48)           # focus pull, a glassy shimmer
cue(80, "tick")                      # focus lands
# -- float
cue(112, "sub")                      # cut, downbeat of bar 2 (frame 112 is on the 16 grid)
cue(176, "glass")                    # highlight crosses the front element
# -- assembly: one seat per part, each on a beat
for _name, _start, _seat, _turns in ASSEMBLY:
    cue(_start, "whirr", length=_seat - _start, turns=_turns)
    cue(_seat, "seat", part=_name)
# -- iris
IRIS_CLOSE = (416, 464)
cue(416, "iris", length=48)
cue(464, "click")
# -- hero
HERO_SWEEP = (488, 568)
cue(480, "impact")
cue(488, "sweep", length=80)
cue(568, "tick")

# finishing: grain sits in the lit areas and thins out towards black
FINISH = {"grain_floor": 0.12, "grain": 0.0065}
