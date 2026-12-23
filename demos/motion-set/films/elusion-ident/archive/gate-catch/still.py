import sys
from PIL import Image
import choreo as C, look as L
f = float(sys.argv[1]); out = sys.argv[2]
img = L.encode(L.render(C.state(f), ss=2), bits=8)
Image.fromarray(img).save(out)
if len(sys.argv) > 3:
    x, y, w, h, z = [int(v) for v in sys.argv[3].split(",")]
    Image.fromarray(img).crop((x, y, x + w, y + h)).resize((w * z, h * z), Image.NEAREST).save(out.replace(".png", "-crop.png"))
