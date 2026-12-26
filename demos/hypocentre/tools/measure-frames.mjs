// Frame intervals while the globe turns continuously for three seconds, measured in the page with requestAnimationFrame.
//   node demos/hypocentre/tools/measure-frames.mjs [out.json]
// The renderer in most CI and container environments is software; the report records which renderer was measured.
import { writeFileSync } from 'node:fs';
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const runs = [];
for (const [w, h, dpr, query] of [[1440, 900, 1, ''], [1440, 900, 1, 'hic=0'], [390, 844, 2, ''], [390, 844, 2, 'hic=0']]) {
  const page = await (await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr })).newPage();
  await page.goto(server.url + PAGE + (query ? '?' + query : '')); await settle(page);
  const r = await page.evaluate(() => new Promise(done => {
    const h = window.hypocentre, iv = []; let last = performance.now(); const t0 = last;
    const gl = h.scene.gl, ext = gl.getExtension('WEBGL_debug_renderer_info'), renderer = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
    const tick = now => {
      iv.push(now - last); last = now;
      const a = 0.01, q = h.view.q; let n = [q[0], q[1] * Math.cos(a) + q[3] * Math.sin(a), q[2], q[3] * Math.cos(a) - q[1] * Math.sin(a)]; const len = Math.hypot(...n); h.view.q = n.map(x => x / len);
      h.invalidate();
      if (now - t0 < 3000) return requestAnimationFrame(tick);
      iv.shift(); const first = iv.slice(0, 5).map(x => +x.toFixed(1)), s = [...iv].sort((x, y) => x - y), at = p => +s[Math.min(s.length - 1, Math.floor(s.length * p))].toFixed(1);
      done({ renderer, mode: h.mode, frames: iv.length, medianMs: at(0.5), p95Ms: at(0.95), worstMs: +s.at(-1).toFixed(1), over50ms: iv.filter(x => x > 50.5).length, firstFiveMs: first, worldScaleAtEnd: h.perf.scale });
    };
    requestAnimationFrame(tick);
  }));
  runs.push({ viewport: `${w}x${h}@${dpr}`, ...r }); console.log(JSON.stringify(runs.at(-1)));
  await page.close();
}
await browser.close(); await server.close();
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify({ generated: new Date().toISOString(), note: 'Globe turned every frame for 3 s; intervals between animation frames.', runs }, null, 2));
