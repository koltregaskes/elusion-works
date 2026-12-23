"""Type: whole glyphs from two open-licence faces, drawn as filled outlines. Type never moves and is
never blurred; a card is revealed a whole word or a whole letter at a time."""
import os
import skia
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
import ink

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = {"title": "Anton-Regular.ttf", "credit": "Jost-Medium.ttf", "hand": "ArchitectsDaughter-Regular.ttf"}
_cache = {}


class _SkPen(BasePen):
    def __init__(self, gs, path, s, ox, oy):
        BasePen.__init__(self, gs); self.p = path; self.s = s; self.ox = ox; self.oy = oy

    def _pt(self, p):
        return self.ox + p[0] * self.s, self.oy - p[1] * self.s

    def _moveTo(self, p): self.p.moveTo(*self._pt(p))
    def _lineTo(self, p): self.p.lineTo(*self._pt(p))
    def _curveToOne(self, a, b, c): self.p.cubicTo(*self._pt(a), *self._pt(b), *self._pt(c))
    def _qCurveToOne(self, a, b): self.p.quadTo(*self._pt(a), *self._pt(b))
    def _closePath(self): self.p.close()


def _font(name):
    if name not in _cache:
        f = TTFont(os.path.join(HERE, "fonts", FONTS[name]))
        _cache[name] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"])
    return _cache[name]


def layout(text, font, size, tracking=0.0):
    """Returns [(char, x_offset, advance)], total width. size is the em size in pixels; tracking in em."""
    f, gs, cmap, upm, hmtx = _font(font)
    s = size / upm
    x = 0.0
    out = []
    for ch in text:
        g = cmap.get(ord(ch))
        adv = hmtx[g][0] * s if g else size * 0.3
        out.append((ch, x, adv))
        x += adv + tracking * size
    return out, x - tracking * size


def cap_height(font, size):
    f = _font(font)[0]
    return getattr(f["OS/2"], "sCapHeight", 0.7 * _font(font)[3]) * size / _font(font)[3]


def draw(page, text, font, size, x, y, col, tracking=0.0, upto=None, align="left", weight=0.0):
    """Draw text with its baseline at y. upto: number of glyphs shown (whole glyphs only)."""
    f, gs, cmap, upm, hmtx = _font(font)
    lay, w = layout(text, font, size, tracking)
    if align == "centre":
        x -= w / 2
    elif align == "right":
        x -= w
    x = round(x * page.ss) / page.ss; y = round(y * page.ss) / page.ss      # sit on the pixel grid
    path = skia.Path()
    n = 0
    for ch, ox, adv in lay:
        if ch != " ":
            n += 1
            if upto is not None and n > upto:
                break
            g = cmap.get(ord(ch))
            if g:
                if font == "hand":                # written, not set: no two letters sit quite alike (fixed per place, so it holds still)
                    one = skia.Path()
                    gs[g].draw(_SkPen(gs, one, size / upm, 0.0, 0.0))
                    r1, r2, r3 = ink.rnd(9300 + n, ord(ch)), ink.rnd(9400 + n, len(text)), ink.rnd(9500 + n, ord(ch))
                    m = skia.Matrix(); m.setRotate((r1 - 0.5) * 5.0, adv * 0.5, -size * 0.3)
                    m.postScale(1.0 + (r3 - 0.5) * 0.07, 1.0 + (r2 - 0.5) * 0.09)
                    m.postTranslate(x + ox, y + (r2 - 0.5) * size * 0.07)
                    one.transform(m); path.addPath(one)
                else:
                    gs[g].draw(_SkPen(gs, path, size / upm, x + ox, y))
    paint = skia.Paint(AntiAlias=True, Color4f=ink.sk(col))
    if weight:                                   # a heavier nib: the outline is inked as well as filled
        paint.setStyle(skia.Paint.kStrokeAndFill_Style); paint.setStrokeWidth(weight); paint.setStrokeJoin(skia.Paint.kRound_Join)
    page.c.drawPath(path, paint)
    return w


def count(text):
    return sum(1 for c in text if c != " ")
