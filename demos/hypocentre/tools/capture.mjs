// Capture harness: one command that serves the page, drives it like a person and writes stills, recordings and measurements.
//   node demos/hypocentre/tools/capture.mjs [out-dir]
// Output: <out>/<width>-<name>.png, <out>/<width>-journey.mp4 (H.264), <out>/capture.json
import { mkdirSync, writeFileSync, rmSync, readdirSync, renameSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { serve, playwright, PAGE, settle, ROOT } from './lib/browser.mjs';

const out = resolve(process.argv[2] || join(ROOT, 'evidence', new Date().toISOString().slice(0, 10), 'hypocentre'));
mkdirSync(out, { recursive: true });
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const report = { generated: new Date().toISOString(), chromium: browser.version(), renderer: 'software (no GPU in this container)', views: [] };
const VIEWS = [{ name: '1440', width: 1440, height: 900, dpr: 1, touch: false }, { name: '390', width: 390, height: 844, dpr: 2, touch: true }];
const modes = (process.env.MODES || 'canvas,overlay').split(',');

for (const v of VIEWS) for (const mode of modes) {
  const tag = `${v.name}-${mode}`, vdir = join(out, 'video-' + tag);
  const ctx = await browser.newContext({ viewport: { width: v.width, height: v.height }, deviceScaleFactor: v.dpr, hasTouch: v.touch, isMobile: v.touch, recordVideo: { dir: vdir, size: { width: v.width, height: v.height } } });
  const page = await ctx.newPage(), errors = [];
  page.on('console', m => { if (m.type() === 'error' || (m.type() === 'warning' && !/GPU stall/.test(m.text()))) errors.push(m.text()); });
  page.on('pageerror', e => errors.push(String(e.message)));
  // Stills are PNG unless that would pass the size limit for evidence files; then the same frame is kept as a JPEG.
  const shot = async name => {
    await settle(page); const png = join(out, `${tag}-${name}.png`); await page.screenshot({ path: png });
    if (statSync(png).size > 560e3) { await page.screenshot({ path: png.replace(/png$/, 'jpg'), type: 'jpeg', quality: 86 }); rmSync(png); }
  };
  const t0 = Date.now();
  await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : ''));
  await settle(page);
  const actual = await page.evaluate(() => window.hypocentre.mode);
  await shot('01-loaded');
  // Journey: walk down the table by keyboard, send the deepest event of the day to its depth, add two more, turn the globe, recall.
  const deep = await page.evaluate(() => { const s = window.hypocentre.store; let b = 0; for (let i = 0; i < s.n; i++) if (s.depth[i] > s.depth[b]) b = i; return b; });
  await page.locator('.row').first().focus();
  for (let i = 0; i < deep; i++) { await page.keyboard.press('ArrowDown'); if (i % 3 === 0) await page.waitForTimeout(40); }
  await page.waitForTimeout(350);
  await shot('02-cursor-on-deepest');
  await page.keyboard.press('Enter'); await page.waitForTimeout(900);
  await shot('03-row-at-depth');
  // The same view at true scale, for comparison: S switches the depth scale and the note beside the globe says which is on.
  await page.keyboard.press('s'); await page.waitForTimeout(700); await shot('03b-true-depth-scale');
  await page.keyboard.press('s'); await page.waitForTimeout(700);
  // A second row, sent with a double click on a row that is in view (the third from the top of the list as it stands).
  const second = await page.evaluate(() => { const s = document.getElementById('scroller').getBoundingClientRect(), rh = window.hypocentre.rows[0].offsetHeight; const x = s.left + 200, y = s.top + rh * 2.5, r = document.elementFromPoint(x, y)?.closest('.row'); return r && !r.classList.contains('is-out') ? { x, y, i: +r.dataset.i } : null; });
  if (second && !v.touch) await page.mouse.dblclick(second.x, second.y); else await page.evaluate(i => window.hypocentre.pull(i), second ? second.i : 1);
  await page.waitForTimeout(400); await settle(page);
  if (await page.evaluate(() => window.hypocentre.pinned.size) !== 2) throw new Error('capture: the second row was not sent to depth');
  await shot('04-second-row-flown');
  // Turn the globe so the first card passes behind rock.
  const g = await page.evaluate(() => window.hypocentre.view.layout.globe);
  const x0 = g.cx - g.radius * 0.55, y0 = g.cy + g.radius * 0.1;
  await page.mouse.move(x0, y0); await page.mouse.down();
  for (let i = 1; i <= 24; i++) { await page.mouse.move(x0 - i * (g.radius / 90), y0 + i * 0.6); await page.waitForTimeout(16); }
  await page.mouse.up(); await page.waitForTimeout(300);
  await shot('05-turned-card-behind-rock');
  if (!v.touch) { await page.mouse.move(g.cx, g.cy); for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, -160); await page.waitForTimeout(60); } await page.waitForTimeout(700); await shot('06-zoomed-section'); for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 160); await page.waitForTimeout(60); } await page.waitForTimeout(600); }
  await page.locator('.row.is-out').first().focus(); await page.keyboard.press('Escape'); await page.waitForTimeout(500);
  await shot('07-recalled');
  report.views.push({ tag, requestedMode: mode, actualMode: actual, viewport: `${v.width}x${v.height}@${v.dpr}`, errors, journeyMs: Date.now() - t0 });
  await ctx.close();
  // Playwright records WebM; convert to H.264 for easy viewing and remove the intermediate.
  const webm = readdirSync(vdir).find(f => f.endsWith('.webm')), mp4 = join(out, `${tag}-journey.mp4`);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', join(vdir, webm), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '24', '-preset', 'slow', '-movflags', '+faststart', '-an', mp4]);
  rmSync(vdir, { recursive: true, force: true });
  report.views.at(-1).videoBytes = statSync(mp4).size;
}
await browser.close(); await server.close();
writeFileSync(join(out, 'capture.json'), JSON.stringify(report, null, 2));
const bad = report.views.filter(v => v.errors.length || v.actualMode !== v.requestedMode);
console.log(`Captured ${report.views.length} journeys to ${out}`);
for (const v of report.views) console.log(` ${v.tag}: mode ${v.actualMode}, ${v.errors.length} console errors, video ${(v.videoBytes / 1e6).toFixed(2)} MB`);
if (bad.length) { console.error('Capture found problems:', JSON.stringify(bad, null, 1)); process.exit(1); }
