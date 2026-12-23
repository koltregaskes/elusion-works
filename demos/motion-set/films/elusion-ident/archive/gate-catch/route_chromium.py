"""Prototype route B, kept for the record of how the renderer was chosen: the same choreography drawn by
headless Chromium on a 2D canvas (twice final size, frame number as the only clock, sub-frame instants
averaged on the 8-bit canvas), for side-by-side comparison with the Skia and float route in scene.py.

    python route_chromium.py FIRST LAST OUTDIR"""
import json, math, os, re, subprocess, sys, tempfile
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import choreo as C, glyphs as G, scene, timeline as T   # noqa: E402


def piece_paths():
    f = G._instance(T.WGHT)[0]; gs = f.getGlyphSet(); cmap = f.getBestCmap()
    s = T.CAP / f["OS/2"].sCapHeight
    pcs, _ = C.layout(); out = []
    ms = T.MARK_H * T.CAP / 310.0
    svg = open(G.MARK_SVG).read()
    ds = re.findall(r'\sd="([^"]+)"', svg)
    out.append(dict(d=" ".join(ds), pre=[ms, 0, 0, ms, -276 * ms, -257 * ms], rule="evenodd"))
    for p in pcs[1:]:
        pen = SVGPathPen(gs); gs[cmap[ord(p["name"])]].draw(TransformPen(pen, (s, 0, 0, -s, 0, 0)))
        out.append(dict(d=pen.getCommands(), pre=[1, 0, 0, 1, -p["ax"], T.CAP / 2], rule="nonzero"))
    return out


def main(first, last, outdir):
    os.makedirs(outdir, exist_ok=True)
    frames = []
    for f in range(first, last + 1):
        src = scene.hold_source(f); n = scene.samples_for(src, 64); inst = []
        for i in range(n):
            t = src if n == 1 else src - scene.SHUTTER / 2 + scene.SHUTTER * (i + 0.5) / n
            ps = C.pieces(t) or []
            l, tp, r, bt = C.frame(t); sc = C.scalars(t)
            inst.append(dict(p=[[round(v, 3) for v in q] for q in ps], g=[l, tp, r, bt], flash=sc["flash"], gate=sc["gate"]))
        frames.append(dict(f=f, inst=inst))
    d = tempfile.mkdtemp(prefix="routeb-")
    json.dump(dict(paths=piece_paths(), frames=frames), open(os.path.join(d, "data.json"), "w"))
    open(os.path.join(d, "p.html"), "w").write("""<!doctype html><body style="margin:0;background:#000"><canvas id=c width=3840 height=2160 style="width:1920px;height:1080px"></canvas>
<script>
const W=1920,H=1080,cv=document.getElementById('c'),ctx=cv.getContext('2d');let D=null,P=[];
const acc=document.createElement('canvas');acc.width=3840;acc.height=2160;const ax=acc.getContext('2d');
function inst(I){ctx.setTransform(2,0,0,2,0,0);ctx.globalAlpha=1;ctx.filter='none';ctx.globalCompositeOperation='source-over';
 // wall under the key light
 ctx.fillStyle='#080a3c';ctx.fillRect(0,0,W,H);
 ctx.save();ctx.translate(W*0.22,H*0.16);ctx.scale(1,1/1.35);
 let g=ctx.createRadialGradient(0,0,0,0,0,1900*1.5);g.addColorStop(0,'#2230c8');g.addColorStop(0.5,'rgba(34,48,200,0.37)');g.addColorStop(1,'rgba(34,48,200,0)');ctx.fillStyle=g;ctx.fillRect(-4000,-4000,9000,9000);
 g=ctx.createRadialGradient(0,0,0,0,0,1900*0.62);g.addColorStop(0,'rgba(162,59,214,0.95)');g.addColorStop(0.5,'rgba(162,59,214,0.36)');g.addColorStop(1,'rgba(162,59,214,0)');ctx.fillStyle=g;ctx.fillRect(-4000,-4000,9000,9000);ctx.restore();
 const [l,t,r,b]=I.g,vx=(l+r)/2,vy=(t+b)/2;
 // shadows
 ctx.save();ctx.globalAlpha=0.58;ctx.fillStyle='#03041a';
 I.p.forEach((q,i)=>{const [x,y,a,h,dp]=q;ctx.save();ctx.filter='blur('+(0.34*h*2)+'px)';ctx.translate(x+0.55*h,y+0.84*h);ctx.rotate(a);ctx.transform(...D.paths[i].pre);ctx.fill(P[i],D.paths[i].rule);ctx.restore()});ctx.restore();
 // blocks: slices back to front, then the face
 I.p.forEach((q,i)=>{const [x,y,a,h,dp]=q;const far=Math.hypot(x-vx,y-vy)+90;const d=Math.min(dp,46/Math.max(far,1));const n=d>1e-5?Math.min(400,Math.max(2,Math.ceil(far*d*2/0.75))):0;
  for(let k=0;k<=n;k++){const u=n?k/n:1,s=1-d*(1-u);ctx.save();ctx.translate(vx,vy);ctx.scale(s,s);ctx.translate(-vx,-vy);ctx.translate(x,y);ctx.rotate(a);ctx.transform(...D.paths[i].pre);
   const m=Math.pow(u,1.4);ctx.fillStyle=k==n?'#f4efe7':'rgb('+(122+(245-122)*m)+','+(61+(199-61)*m)+','+(22+(154-22)*m)+')';ctx.fill(P[i],D.paths[i].rule);ctx.restore()}});
 // the matte outside the gate, then the gate's edge
 ctx.save();ctx.beginPath();ctx.rect(0,0,W,H);ctx.rect(l,t,r-l,b-t);ctx.fillStyle='rgba(2,2,12,0.90)';ctx.fill('evenodd');ctx.restore();
 if(I.flash>0){ctx.fillStyle='rgba(255,255,255,'+(0.35*I.flash)+')';ctx.fillRect(l,t,r-l,b-t)}
 ctx.strokeStyle='rgba(245,225,200,'+I.gate+')';ctx.lineWidth=2.5;ctx.strokeRect(l-1.25,t-1.25,r-l+2.5,b-t+2.5);}
window.draw=(k)=>{const F=D.frames[k];ax.setTransform(1,0,0,1,0,0);
 F.inst.forEach((I,i)=>{inst(I);ax.globalAlpha=1/(i+1);ax.drawImage(cv,0,0)});
 ctx.setTransform(1,0,0,1,0,0);ctx.globalAlpha=1;ctx.filter='none';ctx.drawImage(acc,0,0);return F.f};
fetch('data.json').then(r=>r.json()).then(j=>{D=j;P=j.paths.map(p=>new Path2D(p.d));document.title='ready'});
</script>""")
    open(os.path.join(d, "s.js"), "w").write("""const {chromium}=require('playwright');(async()=>{const b=await chromium.launch({args:['--allow-file-access-from-files']});
const p=await b.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:2});await p.goto('file://%s/p.html');await p.waitForFunction(()=>document.title==='ready');
const n=await p.evaluate(()=>D.frames.length);for(let k=0;k<n;k++){const f=await p.evaluate((k)=>window.draw(k),k);
await p.screenshot({path:'%s/b'+String(f).padStart(4,'0')+'.png'})}await b.close()})()""" % (d, os.path.abspath(outdir)))
    subprocess.run(["node", os.path.join(d, "s.js")], check=True, cwd=d)
    # downsample the 2x captures to final size, as the route would deliver them
    for f in range(first, last + 1):
        p = os.path.join(outdir, "b%04d.png" % f)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", "scale=1920:1080:flags=area", p.replace(".png", "s.png")], check=True)
        os.replace(p.replace(".png", "s.png"), p)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
