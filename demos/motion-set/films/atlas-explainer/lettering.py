"""Lettering: Source Serif 4, shaped with HarfBuzz and drawn as whole glyph outlines.

Each style is a fixed instance of the variable font (weight and optical size), made once and
cached. Text is never clipped or blurred: a reveal fades whole glyphs in, one after another.
Every piece of text drawn is logged with its box so the review can test for collisions and speed."""
import os
import skia
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(os.environ.get("ATLAS_CACHE", os.path.join(SET, "out", "cache")), "fonts")
ROMAN = os.path.join(HERE, "fonts", "SourceSerif4-Variable.ttf")
ITALIC = os.path.join(HERE, "fonts", "SourceSerif4-Italic-Variable.ttf")

# style name: (file, weight, optical size, tracking in em, OpenType features, upper-case)
STYLES = {
    "title":   (ROMAN, 600, 60, -0.005, {}, False),
    "text":    (ROMAN, 430, 20, 0.0, {"lnum": 1}, False),
    "strong":  (ROMAN, 620, 20, 0.0, {"lnum": 1}, False),
    "small":   (ROMAN, 460, 10, 0.012, {"lnum": 1}, False),
    "figures": (ROMAN, 560, 16, 0.0, {"lnum": 1, "tnum": 1}, False),
    "caps":    (ROMAN, 600, 12, 0.16, {"lnum": 1}, True),      # countries: spaced capitals
    "brand":   (ROMAN, 650, 14, 0.22, {"lnum": 1}, True),
    "water":   (ITALIC, 400, 24, 0.10, {}, False),             # water: spaced italic
    "italic":  (ITALIC, 430, 16, 0.0, {"lnum": 1}, False),
}

_fonts, _runs = {}, {}


def _font(style):
    if style not in _fonts:
        path, wght, opsz, track, feats, upper = STYLES[style]
        os.makedirs(CACHE, exist_ok=True)
        inst = os.path.join(CACHE, "%s-%d-%d.ttf" % (os.path.basename(path)[:-4], wght, opsz))
        if not os.path.exists(inst):
            f = TTFont(path)
            instancer.instantiateVariableFont(f, {"wght": wght, "opsz": opsz}, inplace=True)
            f.save(inst)
        data = open(inst, "rb").read()
        face = hb.Face(data)
        _fonts[style] = (hb.Font(face), skia.Typeface.MakeFromFile(inst), face.upem)
    return _fonts[style]


class Run:
    """Shaped text at a size: glyph outlines with x offsets, total advance and ink bounds."""

    def __init__(self, style, text, size):
        path, wght, opsz, track, feats, upper = STYLES[style]
        hbf, tf, upem = _font(style)
        if upper:
            text = text.upper()
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(hbf, buf, dict(feats, kern=1, liga=0 if track > 0.03 else 1))
        k = size / upem
        font = skia.Font(tf, size); font.setHinting(skia.FontHinting.kNone); font.setSubpixel(True)
        self.glyphs = []
        x = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            p = font.getPath(info.codepoint)
            if p is not None and not p.isEmpty():
                self.glyphs.append((p, x + pos.x_offset * k, -pos.y_offset * k))
            x += pos.x_advance * k + track * size
        self.width = x - track * size if buf.glyph_infos else 0.0
        self.size = size
        self.path = skia.Path()
        for p, gx, gy in self.glyphs:
            self.path.addPath(p, gx, gy)
        b = self.path.getBounds()
        self.top, self.bottom = b.top(), b.bottom()


def run(style, text, size):
    key = (style, text, round(size, 3))
    if key not in _runs:
        _runs[key] = Run(style, text, size)
    return _runs[key]


def draw(canvas, log, ident, style, text, size, x, y, colour, alpha=1.0, align="left", reveal=1.0, halo=None, readable=True):
    """Draw text with its baseline at y. align: left, centre, right. reveal 0..1 brings whole glyphs
    in from the first to the last. halo: a colour stroked behind the glyphs so lines do not touch them."""
    if alpha <= 0.003 or not text:
        return None
    r = run(style, text, size)
    x0 = x - (r.width if align == "right" else r.width / 2 if align == "centre" else 0.0)
    n = max(1, len(r.glyphs))
    for i, (p, gx, gy) in enumerate(r.glyphs):
        a = alpha * min(1.0, max(0.0, reveal * (n + 4) - i) / 4.0) if reveal < 1.0 else alpha
        if a <= 0.003:
            continue
        canvas.save(); canvas.translate(x0 + gx, y + gy)
        if halo is not None:
            hp = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=max(2.0, size * 0.22), StrokeJoin=skia.Paint.kRound_Join)
            hp.setColor4f(skia.Color4f(halo[0], halo[1], halo[2], a))
            canvas.drawPath(p, hp)
        fp = skia.Paint(AntiAlias=True)
        fp.setColor4f(skia.Color4f(colour[0], colour[1], colour[2], a))
        canvas.drawPath(p, fp)
        canvas.restore()
    box = [x0, y + r.top, x0 + r.width, y + r.bottom]
    if log is not None:
        log.append(dict(id=ident, text=text, box=[round(v, 2) for v in box], alpha=round(alpha * min(1.0, reveal * 1.0 if reveal < 1 else 1.0), 3),
                        size=size, readable=bool(readable)))
    return box


def draw_on_arc(canvas, log, ident, style, text, size, pts, colour, alpha=1.0):
    """Set text along a polyline (pixel points, left to right), centred on its middle: each glyph is
    placed whole and turned to the local direction. Used for names of seas along a parallel."""
    import numpy as np
    if alpha <= 0.003 or len(pts) < 2:
        return None
    r = run(style, text, size)
    seg = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    cum = np.concatenate([[0], np.cumsum(seg)])
    if cum[-1] < r.width * 1.02:
        return None
    start = (cum[-1] - r.width) / 2
    fp = skia.Paint(AntiAlias=True)
    fp.setColor4f(skia.Color4f(colour[0], colour[1], colour[2], alpha))
    xs, ys = [], []
    for p, gx, gy in r.glyphs:
        b = p.getBounds()
        d = start + gx + (b.left() + b.right()) / 2
        i = int(min(max(np.searchsorted(cum, d) - 1, 0), len(seg) - 1))
        t = (d - cum[i]) / max(seg[i], 1e-9)
        px = pts[i, 0] + (pts[i + 1, 0] - pts[i, 0]) * t; py = pts[i, 1] + (pts[i + 1, 1] - pts[i, 1]) * t
        ang = np.degrees(np.arctan2(pts[i + 1, 1] - pts[i, 1], pts[i + 1, 0] - pts[i, 0]))
        canvas.save(); canvas.translate(float(px), float(py)); canvas.rotate(float(ang))
        canvas.translate(-(b.left() + b.right()) / 2, 0)
        canvas.drawPath(p, fp); canvas.restore()
        xs.append(px); ys.append(py)
    if log is not None and xs:
        pad = size * 0.6
        log.append(dict(id=ident, text=text, box=[round(min(xs) - pad, 2), round(min(ys) - pad, 2), round(max(xs) + pad, 2), round(max(ys) + pad, 2)],
                        alpha=round(alpha, 3), size=size, readable=False))
    return True
