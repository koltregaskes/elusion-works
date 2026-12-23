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

# ---- the interface as a wall in 3D: one CSS pixel is 4 mm, the stage centre is the origin, the wall is the plane y = 0
PX = 0.004
LENS, SENSOR = 32.0, 36.0
TAN_H = 0.5 * SENSOR / LENS                  # half the horizontal field, as a tangent
CAM_D0 = (W / 2) * PX / TAN_H                # 6.8267 m: from here the wall fills the frame exactly


def px_to_world(u, v):
    return ((u - W / 2) * PX, (H / 2 - v) * PX)


def wall_transform(cam):
    """How the flat page must be scaled and moved to be exactly what a lens at `cam` sees of the wall.
    Returns (scale, tx, ty, visible). The camera never rotates while the wall is in view, so this is exact."""
    cx, cy, cz = cam
    d = -cy
    if d <= 0.02:
        return (0.0, 0.0, 0.0, False)
    s = CAM_D0 / d
    tx = W / 2 - s * W / 2 - s * cx / PX
    ty = H / 2 - s * H / 2 + s * cz / PX
    return (s, tx, ty, True)


def door_world(tile="brief"):
    r = TILES[tile]
    x0, z1 = px_to_world(r["x"], r["y"])
    x1, z0 = px_to_world(r["x"] + r["w"], r["y"] + r["h"])
    return x0, x1, z0, z1
