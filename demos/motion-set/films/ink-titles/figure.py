"""The walker: a small figure in a broad hat and a long cloak, carrying a lamp on a staff.
Drawn directly on the page at a screen position and height; the pose index advances on twos."""
import math
import numpy as np
import ink

CLOAK = ink.rgb("#19c7b5")
CLOAK_SH = ink.rgb("#0d7f86")
LAMP = ink.rgb("#ffd66b")
INK = ink.rgb("#0a0a16")
POSES = 10            # drawings in one full cycle (two steps), each held for two frames


def walker(page, x, y, h, pose, facing=1, ink_col=INK, lamp_halo=None, k=0):
    """Feet at (x, y), total height h pixels (to the hat). pose: integer drawing index."""
    ph = (pose % POSES) / POSES * 2 * math.pi + math.pi / 2      # drawings 0 and 5 are the footfalls
    u = h / 100.0
    F = facing
    bob = -1.6 * u * abs(math.sin(ph))          # body dips at each contact
    sway = 1.2 * u * math.sin(ph)
    def P(a, b):
        return (x + F * a * u, y - b * u + (bob if b > 30 else 0))
    lw = max(ink.MIN_W, 2.2 * u * 1.4)
    # legs: two strokes from hip to foot
    if h >= 14:
        for s, phs in ((1, ph), (-1, ph + math.pi)):
            fx = 11 * math.sin(phs); lift = max(0.0, math.cos(phs)) * 5.0
            hip = P(0.0, 40); knee = P(fx * 0.55 + 2.0, 21 + lift * 0.6); foot = P(fx, lift)
            page.line(np.array([hip, knee, foot]), max(lw, 3.4 * u), ink_col, ink.key("leg", s, pose), wob=0.3, taper=(1, 0.8))
    else:
        s = 3.0 * u * math.sin(ph)
        page.line(np.array([P(0, 40), P(s * 3, 0)]), lw, ink_col, 1, wob=0, taper=(1, 1))
        page.line(np.array([P(0, 40), P(-s * 3, 0)]), lw, ink_col, 2, wob=0, taper=(1, 1))
    # cloak: a bell from the shoulders, its hem trailing behind the step
    tr = 3.0 * math.sin(ph + 0.6)
    cl = [P(-5, 80), P(5.5, 80), P(9, 58), P(10.5 + 0.3 * tr, 34), P(2, 30.5), P(-9 - tr, 29), P(-15 - 1.6 * tr, 31.5), P(-11, 56)]
    page.fill(cl, CLOAK)
    page.fill([P(-5, 80), P(-0.5, 80), P(-3.5, 56), P(-9 - tr, 29), P(-15 - 1.6 * tr, 31.5), P(-11, 56)], CLOAK_SH)
    if h >= 26:
        page.line(np.array(cl + [cl[0]]), max(ink.MIN_W, 1.5 * u), ink_col, ink.key("cloak", pose // 1), wob=0.5, taper=(1, 1))
    # head and broad hat
    page.disc(*P(1.0, 85.5), 4.6 * u, ink_col)
    page.fill([P(-12, 89), P(13.5, 88), P(4.5, 92.5), P(2.5, 99), P(-1, 99.5), P(-3.5, 93)], ink_col)
    # staff with the lamp hung from its crook, held ahead
    sx = 15 + 2.0 * math.sin(ph + 1.0)
    top = P(sx + 3, 112); base = P(sx - 1.5 + 2.5 * math.sin(ph), 0)
    page.line(np.array([P(8, 62), P(sx + 0.5, 60)]), lw, ink_col, 5, wob=0, taper=(1, 1))        # arm
    page.line(np.array([base, top]), lw, ink_col, 6, wob=0.2, taper=(1, 1))
    hook = P(sx + 9, 113); lamp = P(sx + 9 + 0.8 * math.sin(ph * 2), 103)
    page.line(np.array([top, P(sx + 6.5, 116), hook]), lw, ink_col, 7, wob=0, taper=(1, 1))
    if lamp_halo is not None:                       # the light is drawn: short pen rays round the lamp, never a glow
        r = max(1.6, 4.4 * u)
        for j in range(8):
            an = j * math.pi / 4 + 0.2
            L0, L1 = r * 1.9, r * (4.2 if j % 2 == 0 else 3.0)
            page.line(np.array([(lamp[0] + L0 * math.cos(an), lamp[1] + L0 * math.sin(an)), (lamp[0] + L1 * math.cos(an), lamp[1] + L1 * math.sin(an))]),
                      ink.MIN_W, lamp_halo, 8900 + j, taper=(0.2, 0.6))
    page.disc(lamp[0], lamp[1], max(1.6, 4.4 * u), LAMP)
    if h >= 26:
        page.line(np.array([hook, lamp]), ink.MIN_W, ink_col, 8, wob=0, taper=(1, 1))
    return lamp
