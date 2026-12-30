// Renderer floor: what a key press costs on this machine before the page does any work of its own.
//   node demos/hypocentre/tools/measure-renderer-floor.mjs [out.json]
// It proves how much of an interaction's time to next paint belongs to the renderer. A blank page with one full-window
// WebGL canvas clears it to a new colour on each key press and does nothing else; Event Timing reports the time to the
// next paint exactly as measure-inp.mjs does for the real page. On a GPU this is a few milliseconds. On a software
// renderer it is the cost of presenting one WebGL frame, and no page that draws to WebGL can respond faster than it.
import { writeFileSync } from 'node:fs';
import { playwright } from './lib/browser.mjs';

const { chromium } = playwright(), browser = await chromium.launch(), runs = [];
const HTML = `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;height:100%;background:oklch(0.15 0.02 265)}canvas{position:fixed;inset:0;inline-size:100%;block-size:100%}</style><canvas id="c"></canvas><script>
const c=document.getElementById('c');c.width=innerWidth*devicePixelRatio;c.height=innerHeight*devicePixelRatio;const gl=c.getContext('webgl2');let n=0;
addEventListener('keydown',()=>{n++;gl.clearColor(n%2,0.2,0.3,1);gl.clear(gl.COLOR_BUFFER_BIT);});
window.__ev=[];new PerformanceObserver(l=>{for(const e of l.getEntries())if(e.interactionId)window.__ev.push({type:e.name,ms:e.duration,delay:e.processingStart-e.startTime});}).observe({type:'event',durationThreshold:16,buffered:true});
</script>`;
for (const rate of [4, 1]) for (const v of [{ w: 1440, h: 900, dpr: 1 }, { w: 390, h: 844, dpr: 2 }]) {
  const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr }), page = await ctx.newPage();
  await page.setContent(HTML); await page.waitForTimeout(300);
  const cdp = await ctx.newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate });
  for (let i = 0; i < 12; i++) { await page.keyboard.press('ArrowDown'); await page.waitForTimeout(250); }
  const ev = await page.evaluate(() => window.__ev), ms = ev.map(e => e.ms).sort((a, b) => a - b);
  const run = { viewport: `${v.w}x${v.h}@${v.dpr}`, cpuThrottle: rate, presses: 12, reported: ms.length, medianMs: ms.length ? ms[ms.length >> 1] : 0, worstMs: ms.length ? ms[ms.length - 1] : 0 };
  runs.push(run); console.log(`${rate}x ${run.viewport}: time to next paint for an empty WebGL frame, median ${run.medianMs} ms, worst ${run.worstMs} ms (${run.reported} entries over the 16 ms reporting threshold)`);
  await ctx.close();
}
await browser.close();
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify({ generated: new Date().toISOString(), method: 'A blank page with one full-window WebGL canvas, cleared on each key press; Event Timing duration per press; 0 entries means every press was under the 16 ms reporting threshold', runs }, null, 1));
