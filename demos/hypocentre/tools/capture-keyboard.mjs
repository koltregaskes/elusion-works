// Keyboard-only journey, recorded: from load to an earthquake at its depth, its waves, and back, without a pointer.
//   node demos/hypocentre/tools/capture-keyboard.mjs [output directory]
// It proves the main task can be finished from the keyboard alone. The tool never moves or presses a pointer; each key
// it sends is captioned at the top of the recording (the caption is added by this tool, it is not part of the page).
// After each stage it asserts the state the keys should have produced and fails if any is missing.
import { mkdirSync, readdirSync, rmSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';
import { serve, playwright, PAGE, settle, ROOT } from './lib/browser.mjs';

const out = resolve(process.argv[2] || join(ROOT, 'evidence', new Date().toISOString().slice(0, 10), 'hypocentre'));
mkdirSync(out, { recursive: true });
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch(), vdir = join(out, 'video-keyboard');
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, recordVideo: { dir: vdir, size: { width: 1440, height: 900 } } });
const page = await ctx.newPage(), errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); }); page.on('pageerror', e => errors.push(String(e.message)));
await page.goto(server.url + PAGE); await settle(page);
await page.evaluate(() => { const c = document.createElement('div'); c.id = 'keycap'; c.style.cssText = 'position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:99;padding:8px 14px;border-radius:10px;background:oklch(0.2 0.02 265 / 0.92);color:oklch(0.96 0.01 90);font:500 15px/1 ui-monospace,monospace;letter-spacing:0.04em;pointer-events:none;opacity:0'; document.body.append(c); });
const key = async (k, say = k, wait = 650) => { await page.evaluate(t => { const c = document.getElementById('keycap'); c.textContent = t; c.style.opacity = '1'; }, say); await page.keyboard.press(k); await page.waitForTimeout(wait); };
const type = async text => { await page.evaluate(t => { const c = document.getElementById('keycap'); c.textContent = 'type \u201c' + t + '\u201d'; c.style.opacity = '1'; }, text); await page.keyboard.type(text, { delay: 110 }); await page.waitForTimeout(500); };
const state = () => page.evaluate(() => { const h = window.hypocentre, a = document.activeElement; return { pinned: h.pinned.size, palette: !!document.querySelector('.pal-back:not([hidden])'), focus: a ? (a.className || a.id || a.tagName) : '', place: a && a.querySelector ? (a.querySelector('.c-place')?.textContent || '') : '', stretched: h.view.stretch.target > 0.5, zoom: +h.view.zoom.target.toFixed(2), q: h.view.q.map(v => +v.toFixed(3)).join(',') }; });
const must = (ok, what) => { if (!ok) throw new Error('keyboard journey: ' + what); };

await page.waitForTimeout(600);
await key('Tab', 'Tab'); await key('ArrowDown', '\u2193'); await key('ArrowDown', '\u2193'); await key('ArrowDown', '\u2193');
must(/row/.test((await state()).focus), 'the arrow keys did not move through the table');
await key('/', '/  search'); must((await state()).palette, 'the palette did not open');
await type('fiji'); await key('Enter', 'Enter'); await settle(page);
let s = await state(); must(!s.palette && /Fiji/.test(s.place), 'the search did not land on the Fiji row: ' + JSON.stringify(s));
await key('Enter', 'Enter  send to depth', 400); await settle(page); await page.waitForTimeout(700);
must((await state()).pinned === 1, 'Enter did not send the row to its depth');
await key('s', 'S  true depth scale', 400); await settle(page); must(!(await state()).stretched, 'S did not switch to the true scale'); await page.waitForTimeout(600);
await key('s', 'S  stretched scale', 400); await settle(page); must((await state()).stretched, 'S did not switch back');
await key('w', 'W  follow the waves', 1500); must(await page.evaluate(() => { const w = window.hypocentre.wave; return !!w && w.run && w.t > 60 && !document.getElementById('waveNote').hidden; }), 'W did not start the wave replay');
await page.waitForTimeout(13200); await settle(page); must(await page.evaluate(() => { const w = window.hypocentre.wave; return !!w && !w.run && !document.getElementById('waveNote').hidden; }), 'the wave replay did not come to rest on its last picture');
await page.waitForTimeout(1800); await key('w', 'W  stop the replay', 500); await settle(page); must(await page.evaluate(() => !window.hypocentre.wave && document.getElementById('waveNote').hidden), 'W did not clear the replay');
const q0 = (await state()).q;
for (let i = 0; i < 3; i++) await key('Shift+ArrowLeft', 'Shift \u2190  turn the Earth', 500);
await settle(page); must((await state()).q !== q0, 'Shift with an arrow did not turn the Earth'); await page.waitForTimeout(500);
for (let i = 0; i < 3; i++) await key('Shift+ArrowRight', 'Shift \u2192', 500);
await key('=', '+  zoom in', 500); await key('=', '+  zoom in', 500); await settle(page); must((await state()).zoom > 0.5, 'plus did not zoom in'); await page.waitForTimeout(700);
await key('-', '\u2212  zoom out', 500); await key('-', '\u2212  zoom out', 500); await settle(page);
await key('Escape', 'Esc  recall', 400); await settle(page); await page.waitForTimeout(600);
s = await state(); must(s.pinned === 0 && /row/.test(s.focus) && /Fiji/.test(s.place), 'Escape did not bring the row back with focus on it: ' + JSON.stringify(s));
must(errors.length === 0, 'console errors: ' + errors.join(' | '));
await ctx.close(); await browser.close(); await server.close();
const webm = readdirSync(vdir).find(f => f.endsWith('.webm')), mp4 = join(out, '1440-canvas-keyboard-only.mp4');
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', join(vdir, webm), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '25', '-preset', 'slow', '-movflags', '+faststart', '-an', mp4]);
rmSync(vdir, { recursive: true, force: true });
console.log(`Keyboard-only journey recorded: ${mp4} (${(statSync(mp4).size / 1e6).toFixed(2)} MB), every stage asserted, 0 console errors, no pointer used`);
