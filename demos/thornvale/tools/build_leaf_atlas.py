#!/usr/bin/env python3
"""Build the tree-card atlas from scanned leaves (Poly Haven, CC0).

Usage: python3 demos/thornvale/tools/build_leaf_atlas.py demos/thornvale/assets/tex/leaves.webp

The atlas is 2 x 2 cells: green broadleaf (top left), russet (top right), gold
(bottom left) and fir (bottom right), matching LEAF_CELLS in build_kit.py. Each
cell is an open spray of twigs and photographed leaves with gaps between the
clumps, so a card has a leafy outline instead of reading as a solid disc.

Broadleaf sprites come from the leaf sheet of `island_tree_01`, needles from the
twig sheet of `fir_sapling_medium`. Needs Pillow. Scans are cached in
$POLYHAVEN_CACHE (default ~/.cache/polyhaven).
"""
import math
import os
import random
import sys
import urllib.request

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageOps

CACHE = os.environ.get("POLYHAVEN_CACHE", os.path.expanduser("~/.cache/polyhaven"))
BASE = "https://dl.polyhaven.org/file/ph-assets/Models/png/2k"
SHEETS = {
    "leaf": f"{BASE}/island_tree_01/island_tree_01_leaves_diff_2k.png",
    "fir": f"{BASE}/fir_sapling_medium/fir_sapling_medium_twigs_diff_2k.png",
}
CELL = 1024


def fetch(url):
    dest = os.path.join(CACHE, "leaves", os.path.basename(url))
    if not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "elusion-works-demos/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(dest, "wb") as f:
            f.write(r.read())
    return Image.open(dest).convert("RGBA")


def sprites(sheet, min_size=40):
    """Cut a sheet into separate sprites: connected regions of its alpha, found at quarter size."""
    q = 4
    small = sheet.split()[-1].resize((sheet.width // q, sheet.height // q), Image.BOX)
    w, h = small.size
    solid = bytearray(1 if a > 40 else 0 for a in small.tobytes())
    out = []
    for start in range(w * h):
        if not solid[start]:
            continue
        solid[start] = 0
        stack = [start]
        x0, y0, x1, y1 = w, h, 0, 0
        while stack:
            i = stack.pop()
            x, y = i % w, i // w
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
            for j in (i - 1 if x else -1, i + 1 if x < w - 1 else -1, i - w, i + w):
                if 0 <= j < w * h and solid[j]:
                    solid[j] = 0
                    stack.append(j)
        if (x1 - x0) * q >= min_size and (y1 - y0) * q >= min_size:
            out.append(sheet.crop((x0 * q, y0 * q, (x1 + 1) * q, (y1 + 1) * q)))
    return out


def coverage(sprite):
    """Fraction of the sprite's bounding box that is opaque."""
    a = sprite.split()[-1].resize((32, 32), Image.BOX).tobytes()
    return sum(1 for v in a if v > 100) / len(a)


def recolour(sprite, ramp):
    """Keep the scan's light and dark, replace its hue with a (dark, mid, light) ramp."""
    if ramp is None:
        return sprite
    grey = ImageOps.autocontrast(sprite.convert("L"), cutoff=1)
    rgb = ImageOps.colorize(grey, black=ramp[0], mid=ramp[1], white=ramp[2])
    rgb.putalpha(sprite.split()[-1])
    return rgb


class Cell:
    def __init__(self, fill):
        self.rgb = Image.new("RGB", (CELL, CELL), fill)  # colour under transparent texels, so mips do not darken edges
        self.alpha = Image.new("L", (CELL, CELL), 0)

    def stamp(self, sprite, cx, cy, length, angle, shade):
        scale = length / max(sprite.size)
        s = sprite.resize((max(2, int(sprite.width * scale)), max(2, int(sprite.height * scale))), Image.LANCZOS)
        s = s.rotate(angle, expand=True, resample=Image.BICUBIC)
        rgb = ImageEnhance.Brightness(s.convert("RGB")).enhance(shade)
        a = s.split()[-1]
        x, y = int(cx - s.width / 2), int(cy - s.height / 2)
        self.rgb.paste(rgb, (x, y), a)
        layer = Image.new("L", (CELL, CELL), 0)
        layer.paste(a, (x, y))
        self.alpha = ImageChops.lighter(self.alpha, layer)

    def twig(self, x0, y0, x1, y1, width, colour):
        ImageDraw.Draw(self.rgb).line([x0, y0, x1, y1], fill=colour, width=width)
        ImageDraw.Draw(self.alpha).line([x0, y0, x1, y1], fill=255, width=width)

    def image(self):
        out = self.rgb.copy()
        out.putalpha(self.alpha)
        return out


def broadleaf_cell(leaves, ramp, fill, seed):
    rng = random.Random(seed)
    cell = Cell(fill)
    c = CELL / 2
    # clumps on twigs that fan out from the centre; three depth layers, back to front
    for layer, shade in ((0, 0.5), (1, 0.74), (2, 1.0)):
        for k in range(11 + layer * 3):
            a = rng.uniform(0, 2 * math.pi)
            reach = CELL * rng.uniform(0.16, 0.45)
            tx, ty = c + math.cos(a) * reach, c + math.sin(a) * reach
            cell.twig(c, c, tx, ty, 5 - layer, (52, 38, 26))
            for j in range(rng.randint(12, 18)):
                t = rng.uniform(0.08, 1.05)
                px, py = c + math.cos(a) * reach * t, c + math.sin(a) * reach * t
                side = rng.choice((-1, 1))
                la = a + side * rng.uniform(0.5, 1.3)
                length = CELL * rng.uniform(0.085, 0.125)
                lx, ly = px + math.cos(la) * length * 0.5, py + math.sin(la) * length * 0.5
                if not (length * 0.6 < lx < CELL - length * 0.6 and length * 0.6 < ly < CELL - length * 0.6):
                    continue
                sprite = recolour(rng.choice(leaves), ramp)
                # sprites are drawn stem down, so rotate the stem towards the twig
                cell.stamp(sprite, lx, ly, length, -math.degrees(la) - 90, shade * rng.uniform(0.82, 1.12))
    return cell.image()


def fir_cell(twigs, fill, seed):
    rng = random.Random(seed)
    cell = Cell(fill)
    c = CELL / 2
    for layer, shade in ((0, 0.55), (1, 0.8), (2, 1.0)):
        for k in range(15):
            a = rng.uniform(0, 2 * math.pi)
            reach = CELL * rng.uniform(0.2, 0.44)
            cell.twig(c, c, c + math.cos(a) * reach, c + math.sin(a) * reach, 6 - layer, (46, 34, 24))
            for j in range(5):
                t = 0.3 + j * 0.17 + rng.uniform(-0.04, 0.04)
                length = CELL * rng.uniform(0.2, 0.3) * (1.15 - t * 0.5)
                px, py = c + math.cos(a) * reach * t, c + math.sin(a) * reach * t
                if not (length * 0.5 < px < CELL - length * 0.5 and length * 0.5 < py < CELL - length * 0.5):
                    continue
                cell.stamp(rng.choice(twigs), px, py, length, -math.degrees(a) - 90 + rng.uniform(-25, 25), shade * rng.uniform(0.8, 1.1))
    return cell.image()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "leaves.webp"
    leaves = [s for s in sprites(fetch(SHEETS["leaf"])) if s.height > s.width * 1.3]
    # needle sprays are sparse; the sheet also holds solid bark strips, which are not
    twigs = [s for s in sprites(fetch(SHEETS["fir"]), 60) if min(s.size) > 120 and coverage(s) < 0.45]
    if len(leaves) < 4 or len(twigs) < 3:
        raise SystemExit(f"too few sprites cut from the scans: {len(leaves)} leaves, {len(twigs)} twigs")
    atlas = Image.new("RGBA", (CELL * 2, CELL * 2), (0, 0, 0, 0))
    atlas.paste(broadleaf_cell(leaves, None, (58, 78, 30), 1), (0, 0))
    atlas.paste(broadleaf_cell(leaves, ((70, 30, 14), (150, 78, 30), (214, 150, 70)), (120, 62, 26), 2), (CELL, 0))
    atlas.paste(broadleaf_cell(leaves, ((92, 66, 16), (176, 142, 48), (228, 202, 112)), (150, 120, 40), 3), (0, CELL))
    atlas.paste(fir_cell(twigs, (36, 52, 30), 4), (CELL, CELL))
    atlas.save(out, quality=88, method=6)
    print(f"{out}: {len(leaves)} leaf and {len(twigs)} twig sprites, {os.path.getsize(out) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
