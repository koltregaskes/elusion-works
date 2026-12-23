"""Picture timeline for the Rooms OS launch film. The single clock: shots, moves and sound cues
are stated here in whole frames. anim.py (picture) and sound.py (sound) both read it.

60 frames a second. Tempo 90 beats a minute: one beat is exactly 40 frames, a quaver 20, a
semiquaver 10, a bar of four 160. Thirteen bars and a short tail: 2100 frames, 35 seconds."""
FPS = 60
BEAT = 40
BAR = 160
BPM = 60.0 * FPS / BEAT
DURATION = 2100


def bar(n, beat=1, sub=0):
    """Frame of bar n (from 1), beat (from 1), plus semiquavers."""
    return (n - 1) * BAR + (beat - 1) * BEAT + sub * 10


# Shots: name, first frame, last frame, how the cut or change is motivated.
SHOTS = [
    ("home",   0,          bar(3) + 7,  "opens from black; the plan draws itself, then the cursor arrives and chooses"),
    ("hinge",  bar(3) + 8, bar(5, 3) - 1,  "no cut: the pressed tile becomes a door and the same frame gains depth"),
    # the rest of bar 5 to bar 13 (the other rooms, the return home with every room lit) are boarded in BOARD.md and built after the first sample is judged
]
BUILT = (0, bar(5, 3) - 1)          # frames that exist so far

# ---- home: the plan arrives
BLACK_FRAMES = (0,)              # frame 0 is black on purpose
GROUND_IN = (1, 16)
PAPER_IN = (6, 46)
BAR_IN = (12, 40)
TILE_ORDER = ["attention", "brief", "news", "library", "schedules", "create", "games", "studio", "status"]
TILE_GAP = 4                     # frames between tiles (stagger)
TILE_FIRST = bar(1, 2) - 8 * TILE_GAP     # the ninth tile starts on beat 2 of bar 1
TILE_FADE = 14
TILE_START = {t: TILE_FIRST + i * TILE_GAP for i, t in enumerate(TILE_ORDER)}
FOOT_IN = (bar(1, 2), bar(1, 2) + 20)

# ---- home: the cursor. Each move: (arrive frame, travel frames, target x, y, bow, overshoot px)
# bow is the arc's height as a fraction of the distance (sign picks the side). Arrivals sit on the beat grid.
CURSOR_IN = bar(1, 3)                            # first visible frame
CURSOR_START = (1660.0, 1130.0)
CURSOR_MOVES = [
    dict(arrive=bar(1, 4) + 10,  travel=46, to=(1246.0, 742.0), bow=0.16,  over=9.0),    # in from below, to rest on Create
    dict(arrive=bar(2, 1) + 30,  travel=30, to=(1318.0, 318.0), bow=-0.10, over=6.0),    # a look at News
    dict(arrive=bar(2, 2) + 16,  travel=16, to=(1290.0, 350.0), bow=0.30,  over=0.0),    # second thoughts: a small drift back
    dict(arrive=bar(2, 3) + 22,  travel=34, to=(846.0, 628.0),  bow=0.22,  over=11.0),   # decides: Daily Brief, coming to rest clear of its words
]
ANTIC = 8                        # frames of anticipation before a long move
HOVER = [                        # tile, frame the cursor is over it, frame it leaves (None: stays)
    ("create", bar(1, 4) + 2, bar(2, 1) + 8),
    ("news",   bar(2, 1) + 22, bar(2, 3)),
    ("brief",  bar(2, 3) + 12, None),
]
HOLD_BEFORE_CLICK = (bar(2, 4) + 20, bar(3) - 1)   # the thought before the click: nothing moves, identical frames

# ---- the hinge
CLICK = bar(3)                   # press, on the downbeat
RELEASE = CLICK + 5
DOOR_START = CLICK + 8           # the latch; from here the frame is a lens looking at a wall
HANDOVER = DOOR_START            # last frame drawn by the page alone; the lit door takes over as it starts to move
CURSOR_OUT = (DOOR_START + 6, DOOR_START + 22)   # the pointer lets go as the door swings
DOOR_OPEN_DEG = 85.5             # with the spring's 4 per cent overshoot the door peaks just under 90 and never enters the jamb
DOLLY = (CLICK + 24, bar(4, 3) + 20)
LAND = bar(4, 3) + 20
CAM_END = dict(dx=0.0, y=1.50, up=1.25)     # metres: right of the door's centre line, into the room, above the floor
PANEL_TYPE_START = bar(4, 2)
# the panel: (key, start frame) in reading order; the title leads, each line follows on a semiquaver
# The brief was written overnight: its title and first item are there when the door opens. One writing head
# then writes the rest, one line after another, at a pace a reader can follow.
PANEL_CHARS_PER_FRAME = 0.5
PANEL_READY = ("title", "h0", "b0")
def _panel_seq():
    import json, os
    br = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "content.json")))["brief_room"]
    texts = {}
    for i, it in enumerate(br["items"]):
        texts["h%d" % i] = it["head"]; texts["b%d" % i] = it["body"]
    seq, f = [], LAND - 2 * BEAT
    for k in ("h1", "b1", "h2", "b2"):
        seq.append((k, int(f)))
        f = int(f + len(texts[k]) / PANEL_CHARS_PER_FRAME + 0.999) + 14
    return seq
PANEL_SEQ = _panel_seq()

HOLDS = ()                       # (frame, source frame) pairs for the finishing pass; holds here are identical by construction
REVIEW_CROPS = ((0.39, 0.39), (0.62, 0.30))

# ---- sound cues. kind is a patch in sound.py; frame is the picture frame of the event.
CUES = []


def cue(frame, kind, **kw):
    CUES.append(dict(frame=int(frame), kind=kind, **kw))


cue(0, "air")                                         # the dark screen: a quiet room tone, never silent
for _i, _t in enumerate(TILE_ORDER):
    cue(TILE_START[_t] + 4, "tile", index=_i, room=_t)     # each tile lands: one soft tick, pitched by room
cue(CURSOR_IN, "enter", length=CURSOR_MOVES[0]["arrive"] - CURSOR_IN)
for _name, _a, _b in HOVER:
    cue(_a, "hover", room=_name)
cue(CLICK, "press", room="brief")                     # the click
cue(DOOR_START, "latch")                              # the latch lets go
cue(DOOR_START, "swing", length=70)                   # the door moving through air
cue(DOOR_START + 6, "warmth", length=LAND - DOOR_START, room="brief")   # the room's own tone rising as light spills
cue(DOLLY[0], "dolly", length=DOLLY[1] - DOLLY[0])
cue(LAND, "land", room="brief")
for _k, _f in PANEL_SEQ:
    cue(_f, "write", key=_k)
