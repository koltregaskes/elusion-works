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
  // Journey: send the deepest earthquake of the day to its depth, compare the two depth scales, turn the Earth away and
  // back, zoom in and reset, follow the waves from start to finish, look at the whole list (phone), put the row back.
  const deep = await page.evaluate(() => { const s = window.hypocentre.store; let b = 0; for (let i = 0; i < s.n; i++) if (s.depth[i] > s.depth[b]) b = i; return b; });
  const tap = async sel => { const b = await page.locator(sel).boundingBox(); if (v.touch) await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); else await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2); };
  if (v.touch) {
    await tap('#sheetBtn'); await page.waitForTimeout(700);
    await page.evaluate(i => window.hypocentre.rows[i].scrollIntoView({ block: 'center', behavior: 'smooth' }), deep); await page.waitForTimeout(900);
    await shot('02-whole-list');
    const r = await page.evaluate(i => { const q = window.hypocentre.rows[i].getBoundingClientRect(); return { x: q.left + q.width / 2, y: q.top + q.height / 2 }; }, deep);
    await page.touchscreen.tap(r.x, r.y); await page.waitForTimeout(450); await page.touchscreen.tap(r.x, r.y);
  } else {
    await page.locator('.row').first().focus();
    for (let i = 0; i < deep; i++) { await page.keyboard.press('ArrowDown'); if (i % 3 === 0) await page.waitForTimeout(40); }
    await page.waitForTimeout(350); await shot('02-cursor-on-deepest');
    await page.keyboard.press('Enter');
  }
  await page.waitForTimeout(1300);
  if (!await page.evaluate(i => window.hypocentre.pinned.has(i), deep)) throw new Error('capture: the row was not sent to depth');
  await shot('03-row-at-depth');
  // The same view at true scale: the scale under the Earth changes with it.
  await tap('#scaleNote'); await page.waitForTimeout(1100); await shot('04-true-depth-scale');
  await tap('#scaleNote'); await page.waitForTimeout(1100);
  // Turn the Earth until the earthquake is out of sight, then ask for it back.
  const g = await page.evaluate(() => window.hypocentre.view.layout.globe);
  const x0 = g.cx - g.radius * 0.5, y0 = g.cy + g.radius * 0.1;
  await page.mouse.move(x0, y0); await page.mouse.down();
  for (let i = 1; i <= 40; i++) { await page.mouse.move(x0 + i * (g.radius / 34), y0 + i * 0.4); await page.waitForTimeout(16); }
  await page.mouse.up(); await page.waitForTimeout(500);
  if (await page.evaluate(() => window.hypocentre.marks.seen)) for (let k = 0; k < 6 && await page.evaluate(() => window.hypocentre.marks.seen); k++) { await page.keyboard.press('Shift+ArrowRight'); await page.waitForTimeout(200); }
  await shot('05-turned-away');
  await tap('#turnBtn'); await page.waitForTimeout(1200); await shot('06-turned-back');
  // Zoom in on the earthquake, then reset the view.
  if (v.touch) for (let i = 0; i < 5; i++) { await page.keyboard.press('+'); await page.waitForTimeout(160); }
  else { const q = await page.evaluate(() => { const m = window.hypocentre.marks.ring.getBoundingClientRect(); return { x: m.left + m.width / 2 - 30, y: m.top + m.height / 2 + 10 }; }); await page.mouse.move(q.x, q.y); for (let i = 0; i < 9; i++) { await page.mouse.wheel(0, -160); await page.waitForTimeout(70); } }
  await page.waitForTimeout(900); await shot('07-zoomed-in');
  await tap('#viewBtn'); await page.waitForTimeout(1200); await tap('#turnBtn').catch(() => {}); await page.waitForTimeout(900);
  // Follow the waves from the first moment to the last S wave at the ground.
  await tap('#waveBtn');
  await page.waitForFunction(() => window.hypocentre.wave && window.hypocentre.wave.field, null, { timeout: 30000 });
  for (const [at, name] of [[300, '08-waves-five-minutes'], [660, '09-waves-eleven-minutes'], [1080, '10-waves-eighteen-minutes']]) {
    await page.waitForFunction(t => !window.hypocentre.wave || window.hypocentre.wave.t >= t, at, { timeout: 60000, polling: 50 });
    const png = join(out, `${tag}-${name}.png`); await page.screenshot({ path: png }); if (statSync(png).size > 560e3) { await page.screenshot({ path: png.replace(/png$/, 'jpg'), type: 'jpeg', quality: 86 }); rmSync(png); }
  }
  await page.waitForFunction(() => !window.hypocentre.wave || window.hypocentre.wave.t >= window.hypocentre.wave.end, null, { timeout: 60000, polling: 50 });
  await page.waitForTimeout(300); await page.screenshot({ path: join(out, `${tag}-11-waves-end-s-shadow.jpg`), type: 'jpeg', quality: 86 }); await page.waitForTimeout(2600);
  await tap('#waveStop'); await page.waitForTimeout(700);
  await tap('#backBtn'); await page.waitForTimeout(900);
  await shot('12-put-back');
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
