"""The brand's own lock-up, drawn by a browser from the site's own markup and rules, as a large
transparent image for the film to use. Nothing about the lock-up is decided here: the mark is the
site's file, and the sizes, faces, spacing and tones are the values in styles/cabinet.css (.ew-brand).

    python lockup.py OUT.png [scale]      default scale 40: one CSS pixel becomes 40 image pixels

Fonts: the site names Outfit and IBM Plex Mono; the same faces are loaded here from the OFL files in
fonts/ (Outfit instanced at weight 700 from the variable font)."""
import base64, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import glyphs as G   # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
MARK = os.path.join(REPO, "assets", "img", "frontdoor", "elusion-mark.svg")     # the mark the live header uses
PAD = 6          # CSS pixels of clear space kept around the lock-up in the image

HTML = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:"Outfit";font-weight:700;src:url(outfit.ttf)}
@font-face{font-family:"IBM Plex Mono";src:url(plex.ttf)}
html,body{margin:0;background:transparent}
body{padding:%dpx;display:inline-block;-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
/* from styles/cabinet.css, unchanged */
.ew-brand { display: flex; align-items: center; gap: 12px; }
.ew-brand-copy { display: flex; flex-direction: column; line-height: 1; }
.ew-brand-root { font-family: "IBM Plex Mono", monospace; font-size: 10px; letter-spacing: 0.18em; color: #a1a1aa; text-transform: uppercase; }
.ew-brand-copy strong { font-family: "Outfit", system-ui; font-weight: 700; font-size: 18px; letter-spacing: -0.02em; color: #f4efe7; }
</style><span class="ew-brand" id="b"><img src="data:image/svg+xml;base64,%s" alt="" width="42" height="42" />
<span class="ew-brand-copy"><span class="ew-brand-root">Elusion</span><strong>Works</strong></span></span>
<script>document.fonts.ready.then(()=>{document.title='ready'})</script>"""


def main(out, scale=40):
    d = tempfile.mkdtemp(prefix="lockup-")
    open(os.path.join(d, "outfit.ttf"), "wb").write(G.static_font_bytes(700))
    open(os.path.join(d, "plex.ttf"), "wb").write(open(os.path.join(HERE, "fonts", "IBMPlexMono-Regular.ttf"), "rb").read())
    open(os.path.join(d, "p.html"), "w").write(HTML % (PAD, base64.b64encode(open(MARK, "rb").read()).decode()))
    js = """const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
const p=await b.newPage({viewport:{width:400,height:200},deviceScaleFactor:%d});await p.goto('file://%s/p.html');
await p.waitForFunction(()=>document.title==='ready');
const ok=await p.evaluate(()=>document.fonts.check('700 18px Outfit')&&document.fonts.check('10px "IBM Plex Mono"'));
if(!ok){console.error('fonts not loaded');process.exit(2)}
await p.locator('body').screenshot({path:'%s',omitBackground:true});await b.close()})()""" % (scale, d, os.path.abspath(out))
    open(os.path.join(d, "s.js"), "w").write(js)
    env = dict(os.environ); env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    subprocess.run(["node", os.path.join(d, "s.js")], check=True, env=env)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40)
