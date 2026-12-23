"""Does the held lock-up match the brand's own asset?

The brand has one drawn asset, the mark (assets/elusion-mark.svg), and sets its name in Outfit. So an
independent renderer (headless Chromium, through the preinstalled Playwright) is given the site's SVG
file and the same Outfit Bold instance, lays the two words out itself (its own shaping, kerning and
letter-spacing), and its coverage is differenced, piece by piece, against the coverage this film draws
in the hold. Chromium rasterises with Skia too, so this proves layout, outline and asset fidelity, not
two unrelated rasterisers.

    python lockup_check.py OUTDIR      writes lockup-check.json and lockup-diff.png"""
import base64, json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import choreo as C, glyphs as G, look as L, timeline as T   # noqa: E402


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    pcs, _ = C.layout(); cx, cy = T.CENTRE
    met = G.metrics(T.WGHT); px = T.CAP * met["upm"] / met["cap"]
    ms = T.MARK_H * T.CAP / 310.0
    d = tempfile.mkdtemp(prefix="lockup-")
    open(os.path.join(d, "outfit.ttf"), "wb").write(G.static_font_bytes(T.WGHT))
    svg = base64.b64encode(open(G.MARK_SVG, "rb").read()).decode()
    words = []
    for word, i0 in (("ELUSION", 1), ("WORKS", 8)):
        p = pcs[i0]
        words.append('<div class="w" style="left:%.4fpx;top:0px">%s</div>' % (cx + p["off"] - p["ax"], word))
    html = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:O;src:url(outfit.ttf)}
html,body{margin:0;background:#000;width:1920px;height:1080px;overflow:hidden}
.w{position:absolute;top:%.4fpx;font:%.4fpx/1 O;color:#fff;letter-spacing:%.4fem;white-space:pre;font-kerning:normal;
   font-variant-ligatures:none;-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
img{position:absolute;left:%.4fpx;top:%.4fpx;width:%.4fpx;height:%.4fpx;filter:brightness(0) invert(1)}
</style><img src="data:image/svg+xml;base64,%s">%s<script>
document.fonts.ready.then(()=>{const r=document.createRange();const out=[];
for(const e of document.querySelectorAll('.w')){const t=e.firstChild;const b=[];for(let i=0;i<t.length;i++){r.setStart(t,i);r.setEnd(t,i+1);b.push(r.getBoundingClientRect().left)}
out.push({top:e.getBoundingClientRect().top,lefts:b})}window.__m=out;document.title='ready'})</script>""" % (
        0.0, px, T.TRACKING, cx + pcs[0]["off"] - 276 * ms, cy - 257 * ms, 512 * ms, 512 * ms, svg, "".join(words))
    open(os.path.join(d, "p.html"), "w").write(html)
    js = """const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
const p=await b.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:4});await p.goto('file://%s/p.html');
await p.waitForFunction(()=>document.title==='ready');
// put each word's baseline on the lock-up's baseline: a zero-size inline box sits on the baseline, so measure it
await p.evaluate((y)=>{for(const e of document.querySelectorAll('.w')){const k=document.createElement('span');
k.style.cssText='display:inline-block;width:0;height:0';e.appendChild(k);const by=k.getBoundingClientRect().bottom;
e.style.top=(parseFloat(e.style.top||0)+(y-by))+'px';k.remove()}},%f);
await p.screenshot({path:'%s/chromium.png'});await b.close()})()""" % (d, cy + T.CAP / 2, d)
    open(os.path.join(d, "s.js"), "w").write(js)
    subprocess.run(["node", os.path.join(d, "s.js")], check=True, cwd=d)
    ref = np.asarray(Image.open(os.path.join(d, "chromium.png")).convert("L"), np.float32) / 255.0
    ref = ref.reshape(1080, 4, 1920, 4).mean(axis=(1, 3))
    st = C.state(T.STILL_FROM)
    mine = L.blocks(st["pieces"], 960, 540, L.BONE, L.BONE, L.BONE, ss=2)[..., 3]
    res = []
    for p in pcs:
        x0 = int(cx + p["off"] + p["left"]) - 3; x1 = int(cx + p["off"] + p["right"]) + 4
        y0 = int(cy + p["top"]) - 3; y1 = int(cy + p["bottom"]) + 4
        a = mine[y0:y1, x0:x1]; b = ref[y0:y1, x0:x1]
        res.append(dict(piece=p["name"], area_px=float(a.sum()), ref_area_px=float(b.sum()), error=float(np.abs(a - b).sum() / max(a.sum(), 1e-6))))
    outside = float(np.abs(mine - ref).sum() - sum(r["error"] * r["area_px"] for r in res))
    rep = dict(pieces=len(res), max_piece_error=max(r["error"] for r in res), mean_piece_error=float(np.mean([r["error"] for r in res])),
               stray_coverage_px=outside, per_piece=res,
               method="sum of absolute coverage difference over the piece's box, divided by the piece's own area; 1080p coverage, Chromium at 4x box-filtered")
    json.dump(rep, open(os.path.join(outdir, "lockup-check.json"), "w"), indent=1)
    diff = np.clip(np.abs(mine - ref) * 4, 0, 1)
    vis = np.stack([np.clip(mine * 0.35 + diff, 0, 1), mine * 0.35, np.clip(ref * 0.35 + diff, 0, 1)], axis=-1)
    Image.fromarray((vis[400:680, 130:1790] * 255).astype(np.uint8)).save(os.path.join(outdir, "lockup-diff.png"))
    print(json.dumps({k: rep[k] for k in ("pieces", "max_piece_error", "mean_piece_error", "stray_coverage_px")}))
    print([(r["piece"], round(r["error"], 4)) for r in res])


if __name__ == "__main__":
    main(sys.argv[1])
