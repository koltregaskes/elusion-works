"""Type for the ident: real outlines from the brand's display face (Outfit, variable weight axis),
shaped with HarfBuzz so kerning comes from the font, plus the brand mark read from the site's own SVG.
Everything stays vector until Skia rasterises it; nothing here hints or snaps to pixels."""
import functools, io, os, re
import skia
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.basePen import BasePen

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
OUTFIT = os.path.join(HERE, "fonts", "Outfit[wght].ttf")
MARK_SVG = os.path.join(REPO, "assets", "elusion-mark.svg")


class _SkPen(BasePen):
    def __init__(self, glyphset, s, dx=0.0):
        super().__init__(glyphset)
        self.p = skia.Path(); self.s = s; self.dx = dx

    def _pt(self, pt):
        return (pt[0] * self.s + self.dx, -pt[1] * self.s)

    def _moveTo(self, pt): self.p.moveTo(*self._pt(pt))
    def _lineTo(self, pt): self.p.lineTo(*self._pt(pt))
    def _curveToOne(self, a, b, c): self.p.cubicTo(*self._pt(a), *self._pt(b), *self._pt(c))
    def _qCurveToOne(self, a, b): self.p.quadTo(*self._pt(a), *self._pt(b))
    def _closePath(self): self.p.close()


@functools.lru_cache(maxsize=64)
def _instance(wght):
    f = instancer.instantiateVariableFont(TTFont(OUTFIT), {"wght": float(wght)})
    buf = io.BytesIO(); f.save(buf)
    data = buf.getvalue()
    return f, hb.Font(hb.Face(data)), data


def static_font_bytes(wght):
    """The exact static instance used for outlines, for an independent renderer to typeset with."""
    return _instance(wght)[2]


def metrics(wght=700):
    f = _instance(wght)[0]
    os2 = f["OS/2"]
    return dict(upm=f["head"].unitsPerEm, cap=os2.sCapHeight, xh=os2.sxHeight)


def shape(text, wght, cap_px, tracking_em=0.0):
    """Lay out `text` at a weight so its cap height is cap_px. Returns a list of glyph records in
    layout order: dict(ch, path (origin at the pen position on the baseline), x (pen x), adv, bounds).
    Kerning is the font's own (GPOS); tracking is added evenly after every glyph."""
    f, hbf, _ = _instance(wght)
    upm = f["head"].unitsPerEm
    s = cap_px / float(f["OS/2"].sCapHeight)
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(hbf, buf, {"kern": True, "liga": False})
    gs = f.getGlyphSet(); order = f.getGlyphOrder()
    out, x = [], 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        pen = _SkPen(gs, s)
        gs[name].draw(pen)
        ch = text[info.cluster]
        adv = pos.x_advance * s + tracking_em * upm * s
        out.append(dict(ch=ch, name=name, path=pen.p, x=x + pos.x_offset * s, adv=adv, kern_adv=pos.x_advance * s,
                        nominal_adv=f["hmtx"][name][0] * s, bounds=pen.p.getBounds() if ch != " " else skia.Rect.MakeEmpty()))
        x += adv
    return out, x


def mark_paths():
    """The three shapes of the brand mark, from the site's SVG, in its own 512 unit space."""
    svg = open(MARK_SVG).read()
    paths = []
    for d, rule in re.findall(r'<path[^>]*?\sd="([^"]+)"', svg, flags=re.S) and [
            (m.group(2), "evenodd" in m.group(1)) for m in re.finditer(r'<path((?:[^>](?!/>))*?)\sd="([^"]+)"', svg, flags=re.S)]:
        p = skia.Path()
        toks = re.findall(r"[MLHVZ]|-?\d+(?:\.\d+)?", d)
        i, cx, cy, cmd = 0, 0.0, 0.0, None
        while i < len(toks):
            if toks[i] in "MLHVZ":
                cmd = toks[i]; i += 1
                if cmd == "Z":
                    p.close()
                continue
            if cmd == "M":
                cx, cy = float(toks[i]), float(toks[i + 1]); i += 2; p.moveTo(cx, cy); cmd = "L"
            elif cmd == "L":
                cx, cy = float(toks[i]), float(toks[i + 1]); i += 2; p.lineTo(cx, cy)
            elif cmd == "H":
                cx = float(toks[i]); i += 1; p.lineTo(cx, cy)
            elif cmd == "V":
                cy = float(toks[i]); i += 1; p.lineTo(cx, cy)
            else:
                raise ValueError("unsupported path command in mark: %r" % cmd)
        p.setFillType(skia.PathFillType.kEvenOdd if rule else skia.PathFillType.kWinding)
        paths.append(p)
    if len(paths) != 3:
        raise ValueError("expected the three shapes of the brand mark, found %d" % len(paths))
    return paths
