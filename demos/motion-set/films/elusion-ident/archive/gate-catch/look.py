"""The look: a lit wall, letters standing off it as solid blocks, and the frame: a viewfinder gate.

Inside the gate the scene is seen as lit; outside it the same scene is seen through the dark of the
matte, so every glyph is always whole and only the light on it changes. The centre of the gate is the
point of view: the blocks' sides lean towards wherever the frame is looking, and vanish when it looks
straight at them.

All colour is linear light in floating point. Skia draws the vector outlines (analytic anti-aliasing,
twice final size, box-filtered down, half-float); numpy does the light. One call renders one instant;
motion blur is made by the caller averaging several instants in float."""
import math
import numpy as np
import skia
from scipy import ndimage
from scipy.special import erf

W, H = 1920, 1080
_CS = skia.ColorSpace.MakeSRGBLinear()


def lin(hexcol):
    """sRGB hex -> linear RGB floats."""
    h = hexcol.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


# Brand colours, from the site's own tokens.
BONE = lin("#f4efe7")
COPPER = lin("#d7a16f")
COPPER_HI = lin("#f5c79a")
OBSIDIAN = lin("#030305")

_XX = np.arange(W, dtype=np.float32)[None, :] + 0.5
_YY = np.arange(H, dtype=np.float32)[:, None] + 0.5


def _box(lo, hi, sigma, coords):
    """A 1-D box from lo to hi with a Gaussian edge: the exact profile of a blurred rectangle."""
    k = 1.0 / (sigma * math.sqrt(2.0))
    return (0.5 * (erf((coords - lo) * k) - erf((coords - hi) * k))).astype(np.float32)


def _rect(x0, y0, x1, y1, sigma):
    return _box(y0, y1, sigma, _YY) * _box(x0, x1, sigma, _XX)


def _surface(ss):
    info = skia.ImageInfo.Make(W * ss, H * ss, skia.kRGBA_F16_ColorType, skia.kPremul_AlphaType, _CS)
    s = skia.Surface.MakeRaster(info)
    s.getCanvas().scale(ss, ss)
    return s


def _read(surf, ss):
    a = surf.toarray(colorType=skia.kRGBA_F16_ColorType, colorSpace=_CS)
    if ss > 1:
        a = a.reshape(H, ss, W, ss, 4).astype(np.float32).mean(axis=(1, 3))
    return a.astype(np.float32)


def _fill(cv, path, rgb, a=1.0, blend=None, blur=0.0):
    p = skia.Paint(AntiAlias=True)
    p.setColor4f(skia.Color4f(float(rgb[0]), float(rgb[1]), float(rgb[2]), float(a)), _CS)
    if blend is not None:
        p.setBlendMode(blend)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    cv.drawPath(path, p)


def blocks(pieces, vx, vy, side_near, side_far, face, ss=2):
    """The letters as solid blocks seen from the point of view (vx, vy): premultiplied linear RGBA.
    pieces: [(path, matrix, height, depth)]; depth is the block's depth as a fraction of the distance
    to the point of view (0 = a flat face).
    The back of a block is its face shrunk towards the point of view; slices in between are drawn
    back to front, so what hides what is exact, with no sorting tricks."""
    surf = _surface(ss); cv = surf.getCanvas()
    for path, m, _h, d in pieces:
        front = skia.Path(); path.transform(m, front)
        if d > 1e-5:
            b = front.getBounds()
            far = max(math.hypot(x - vx, y - vy) for x in (b.left(), b.right()) for y in (b.top(), b.bottom()))
            d = min(d, MAX_SIDE / max(far, 1.0))                          # a block's side never runs longer than this on screen
            n = int(min(400, max(2, math.ceil(far * d * ss / 0.75))))      # slices under a pixel apart at render size
            for i in range(n):
                t = i / float(n)                                          # 0 at the back, towards 1 at the face
                k = 1.0 - d * (1.0 - t)
                mm = skia.Matrix(); mm.setScale(k, k, vx, vy)
                sl = skia.Path(); front.transform(mm, sl)
                _fill(cv, sl, side_far + (side_near - side_far) * (t ** 1.4))
        _fill(cv, front, face)
    return _read(surf, ss)


def shadows(pieces, dx, dy, ss=1):
    """Cast shadow of the letters on the wall, from a key light up and to the left: each piece's shape
    slid away from the light by its height, then softened by a penumbra that grows with height.
    The blur is a true Gaussian on a float mask, so the soft edge cannot band or ring."""
    surf = _surface(ss); cv = surf.getCanvas()
    hs = []
    for path, m, h, _d in pieces:
        if h <= 1e-4:
            continue
        hs.append(h)
        p1 = skia.Path(); path.transform(skia.Matrix.Concat(skia.Matrix.Translate(dx * h, dy * h), m), p1)
        _fill(cv, p1, (min(1.0, h / CONTACT), 0, 0), 1.0, skia.BlendMode.kPlus)   # a shadow fades out as the piece meets the wall
    if not hs:
        return np.zeros((H, W, 1), np.float32)
    a = np.clip(_read(surf, ss)[..., 0], 0, 1)
    return ndimage.gaussian_filter(a, PENUMBRA * float(np.mean(hs)), mode="constant")[..., None]


def render(state, ss=2):
    """state: dict(
         pieces=[(skia.Path, skia.Matrix, height, depth)]   letters and mark; height off the wall in pixels
         frame=(cx, cy, w, h)                      the gate
         matte=float                               how much light the matte lets through outside the gate
         gate=float                                0..1: strength of the gate's edge line
         flash=float                               extra light inside the gate (the catch)
       )
    Returns float32 linear RGB, H x W x 3."""
    cx, cy, fw, fh = [float(v) for v in state["frame"]]
    x0, y0, x1, y1 = cx - fw / 2, cy - fh / 2, cx + fw / 2, cy + fh / 2
    pal = state.get("palette", PALETTE)
    wk, wf, wm = pal["wall"]; sn, sf = pal["side"]; face = pal["face"]

    # the wall under a large soft key light up and to the left: three colours, hot near the key,
    # the wall's own colour across the middle, deep away from it. Moving the gate reveals different light.
    kx, ky = W * 0.22, H * 0.16
    r = np.sqrt((_XX - kx) ** 2 + ((_YY - ky) * 1.35) ** 2) / 1900.0
    hot = np.exp(-(r / 0.34) ** 2)[..., None]
    mid = np.exp(-(r / 0.80) ** 2)[..., None]
    key = 0.55 * hot + 0.45 * mid
    wall = wm + (wf - wm) * mid + (wk - wf) * hot
    sh = shadows(state["pieces"], 0.55, 0.84)
    bare = wall                                             # the wall with nothing casting on it
    wall = wall * (1.0 - SHADOW * sh)
    blk = blocks(state["pieces"], cx, cy, sn, sf, face, ss)
    scene = wall * (1.0 - blk[..., 3:4]) + blk[..., :3] * (1.02 + 0.14 * key)

    # the gate is an aperture of light on one dark wall: inside it the wall and the letters are lit,
    # outside the same wall is all but unlit and the letters are flat, sharp and barely there
    G = _rect(x0, y0, x1, y1, 0.9)[..., None]
    faces = blocks([(p, m, h, 0.0) for p, m, h, _d in state["pieces"]], cx, cy, sn, sf, face, ss)[..., 3:4]
    unlit = OBSIDIAN + bare * UNLIT
    outside = unlit * (1.0 - faces) + face * GHOST * faces
    out = outside * (1.0 - G) + scene * (1.0 + float(state.get("flash", 0.0))) * G
    g = float(state.get("gate", 1.0))
    if g > 0:
        edge = np.clip(_rect(x0 - 2.0, y0 - 2.0, x1 + 2.0, y1 + 2.0, 0.45) - _rect(x0, y0, x1, y1, 0.45), 0, 1)[..., None]
        out = out * (1.0 - g * edge) + (BONE * 0.6 + COPPER_HI * 0.4) * 0.92 * g * edge
    return out


PENUMBRA = 0.34          # shadow softness, pixels of blur per pixel of height
SHADOW = 0.58            # how much of the key light a shadow takes away
MAX_SIDE = 46.0
CONTACT = 6.0            # height in pixels below which a piece's shadow fades to nothing
UNLIT = 0.018            # how much of the key reaches the wall outside the gate
GHOST = 0.15             # how bright an unlit letter face is, as a fraction of a lit one
PALETTE = dict(
    wall=(lin("#ee7a33"), lin("#b3441a"), lin("#2e0d05")),     # one burnt copper wall: under the key, across the middle, away from the light
    side=(COPPER_HI, lin("#7a3d16")),                          # block sides: brand copper, deepening with distance
    face=BONE,
)


def encode(linear, frame_seed=0, grain=0.0035, bits=16):
    """Linear float -> display sRGB, quantised once, with a triangular dither so dark gradients do not
    band. The pattern depends on the seed only: pass the same seed for every frame of a hold and the
    frames are identical."""
    x = np.clip(linear, 0, None)
    x = x / (1.0 + 0.08 * x)                                   # a very soft shoulder so lit bone does not clip flat
    s = np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - 0.055)
    rg = np.random.default_rng(90210 + frame_seed)
    tri = rg.random(s.shape[:2] + (1,), dtype=np.float32) - rg.random(s.shape[:2] + (1,), dtype=np.float32)
    s = s + tri * grain
    q = (1 << bits) - 1
    return (np.clip(s, 0, 1) * q + 0.5).astype(np.uint16 if bits > 8 else np.uint8)
