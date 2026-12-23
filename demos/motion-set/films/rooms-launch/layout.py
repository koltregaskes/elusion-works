"""The interface grid, in CSS pixels on a 1920 x 1080 stage. One place; the page, the 3D scene and
the checks all read it.

Grid: 12 columns of 120 with 24 gutters, side margins 108. Rows of 264 with 24 gutters from y 144.
The squared-paper ground is 24 px, offset 12 px in x, so every tile edge sits on a paper line.
Type scale (px): 12 mono label, 13 small, 15 body, 20 lead, 28 room name, 40 door name, 56 display.
Baseline unit 8."""
W, H = 1920, 1080
MARGIN, COL, GUT = 108, 120, 24
ROW0, ROWH = 144, 264
PAPER = 24


def rect(c0, c1, r0, r1):
    x = MARGIN + (c0 - 1) * (COL + GUT)
    w = (c1 - c0 + 1) * (COL + GUT) - GUT
    y = ROW0 + (r0 - 1) * (ROWH + GUT)
    h = (r1 - r0 + 1) * (ROWH + GUT) - GUT
    return dict(x=x, y=y, w=w, h=h)


TILES = {
    "attention": rect(1, 3, 1, 1),
    "brief":     rect(4, 6, 1, 2),
    "news":      rect(7, 10, 1, 1),
    "library":   rect(11, 12, 1, 2),
    "schedules": rect(1, 3, 2, 2),
    "create":    rect(7, 10, 2, 3),
    "games":     rect(1, 2, 3, 3),
    "studio":    rect(3, 6, 3, 3),
    "status":    rect(11, 12, 3, 3),
}
ORDER = ["attention", "brief", "news", "library", "schedules", "create", "games", "studio", "status"]
RADIUS = 3            # tile corner radius, px: a drawn plan, not a soft card
