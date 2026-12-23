"""Quick look at the choreography: one unblurred instant every N frames, tiled. Not a deliverable."""
import sys, numpy as np
from PIL import Image, ImageDraw
import choreo as C, look as L, timeline as T
a, b, step, out = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
cols = int(sys.argv[5]) if len(sys.argv) > 5 else 6
tiles = []
for f in range(a, b + 1, step):
    im = Image.fromarray(L.encode(L.render(C.state(f), ss=1), bits=8)).resize((480, 270), Image.LANCZOS)
    ImageDraw.Draw(im).text((6, 4), "f%d" % f, fill=(255, 255, 255))
    tiles.append(im)
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 484, rows * 274), (16, 16, 16))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * 484 + 2, (i // cols) * 274 + 2))
sheet.save(out, quality=88)
