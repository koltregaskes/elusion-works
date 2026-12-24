// Wave replay tests: the fronts start, run on a clock, stop, and tell the one truth they claim.
//   node demos/hypocentre/tools/test-waves.mjs
// Proves: the replay is reachable by key, by button and by tap; with reduced motion it is a set of stills; and no S
// front is ever drawn inside the liquid outer core, counted from the pixels of a real screenshot.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [];
const RUNS = [{ mode: 'canvas', w: 1440, h: 900, dpr: 1 }, { mode: 'overlay', w: 1440, h: 900, dpr: 1 }, { mode: 'canvas', w: 390, h: 844, dpr: 2, touch: true }, { mode: 'canvas', w: 1440, h: 900, dpr: 1, reduced: true }].filter(r => !process.env.ONLY || process.env.ONLY.split(',').includes(r.mode + r.w + (r.reduced ? 'r' : '')));

for (const v of RUNS) {
  const label = `${v.mode} ${v.w}x${v.h}@${v.dpr}${v.reduced ? ' reduced motion' : ''}`;
  if (process.env.DEBUG) console.error("variant", label);
  const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr, hasTouch: !!v.touch, isMobile: !!v.touch, reducedMotion: v.reduced ? 'reduce' : 'no-preference' });
  const page = await ctx.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const check = (name, ok, detail = '') => { results.push({ label, name, ok: !!ok, detail }); };
  await page.goto(server.url + PAGE + (v.mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  const state = () => page.evaluate(() => { const h = window.hypocentre, w = h.wave, n = document.getElementById('waveNote'), b = document.getElementById('waveBtn'); return { on: !!w, t: w ? w.t : -1, run: !!(w && w.run), note: !n.hidden && n.getBoundingClientRect().height > 0, btn: !b.hidden && b.getBoundingClientRect().height > 0, clock: document.querySelector('.wave-clock').textContent, say: document.querySelector('.wave-text').textContent }; });
  check('before a row is selected there is no wave button and no caption', await state().then(s => !s.on && !s.note && !s.btn));
  // The deepest earthquake of the day: far enough down for both fronts to be seen on the section.
  const deep = await page.evaluate(() => { const h = window.hypocentre; let d = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[d]) d = i; h.setCursor(d); return d; }); await settle(page);
  check('selecting a row offers the wave button', await state().then(s => s.btn && !s.note));

  // What the still shows, counted from a screenshot: S pixels (green) and P pixels (near white) on the lit cut face, split
  // by whether the point lies inside the liquid outer core.
  const count = async () => { const shot = (await page.screenshot()).toString('base64');
    return page.evaluate(async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
      const h = window.hypocentre, sc = h.scene, k = i.width / innerWidth, px = g.getImageData(0, 0, i.width, i.height).data;
      const cmb = sc.radius(2891), icb = sc.radius(5150), out = { sCore: 0, sMantle: 0, pCore: 0, pMantle: 0 };
      const covered = [...document.querySelectorAll('.lab, .row.is-out, #dock, .wave-say, #desk')].map(e => e.getBoundingClientRect());
      // The figures' leaders are near white, like the P front, so pixels on them are not counted.
      const leads = h.labels.map(l => l.shown && l.lead).filter(Boolean), onLead = (x, y) => leads.some(([x1, y1, x2, y2]) => { const dx = x2 - x1, dy = y2 - y1, u = Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(x - x1 - u * dx, y - y1 - u * dy) < 4; });
      for (let y = 2; y < innerHeight - 2; y += 1) for (let x = 2; x < innerWidth - 2; x += 1) {
        const { ro, rd } = sc.ray(x, y), t = -ro[2] / rd[2], X = ro[0] + rd[0] * t, Y = ro[1] + rd[1] * t, r = Math.hypot(X, Y);
        if (!(t > 0) || X < 0.02 || r > 0.97) continue; // the lit face only, inside the crust
        if (covered.some(q => x >= q.left - 3 && x <= q.right + 3 && y >= q.top - 3 && y <= q.bottom + 3) || onLead(x, y)) continue;
        const o = (Math.round(y * k) * i.width + Math.round(x * k)) * 4, R = px[o], G = px[o + 1], B = px[o + 2];
        const core = r < cmb - 0.012 && r > icb + 0.012, mantle = r > cmb + 0.012;
        if (G > 200 && B < 150 && R < 215 && G > R + 25) { if (core) out.sCore++; else if (mantle) out.sMantle++; }
        else if (R > 225 && G > 222 && B > 205) { if (core) out.pCore++; else if (mantle) out.pMantle++; }
      }
      return out; }, shot); };

  if (v.reduced) {
    await page.keyboard.press('w'); await settle(page); const a = await state();
    await page.keyboard.press('w'); await settle(page); const b = await state();
    check('reduced motion: W shows a still four minutes on, and nothing runs', a.on && !a.run && a.t === 240 && b.t === 480 && !b.run, JSON.stringify({ a, b }));
    await page.waitForTimeout(600); check('reduced motion: the still does not move by itself', (await state()).t === 480);
    let presses = 0; while ((await state()).on && presses < 12) { await page.keyboard.press('w'); await settle(page); presses++; }
    check('reduced motion: stepping past the end clears the waves', await state().then(s => !s.on && !s.note && s.btn) && presses === 5, String(presses)); // 720, 960 and 1200 s, the end (1424 s), then cleared
    
  } else {
    if (v.touch) { const r = await page.evaluate(() => { const q = document.getElementById('waveBtn').getBoundingClientRect(); return { x: q.left + q.width / 2, y: q.top + q.height / 2 }; }); await page.touchscreen.tap(r.x, r.y); }
    else await page.keyboard.press('w');
    await page.waitForFunction(() => window.hypocentre.wave && window.hypocentre.wave.field, null, { timeout: 30000 }); await page.waitForTimeout(400); const s1 = await state(); await page.waitForTimeout(700); const s2 = await state();
    check('the Earth stays at full size while the waves run', await page.evaluate(() => window.hypocentre.perf.scale === 1));
    check(v.touch ? 'a tap on the button starts the replay' : 'W starts the replay', s1.on && s1.run && s1.note && !s1.btn, JSON.stringify(s1));
    check('the clock runs, about 120 times faster than the waves', s2.t > s1.t && s2.t - s1.t > 30 && s2.t - s1.t < 200 && /^\d+ min \d\d s of \d+ min \d\d s$/.test(s2.clock), JSON.stringify({ s1: s1.t, s2: s2.t, clock: s2.clock }));
    check('starting the replay sends the earthquake to its depth', await page.evaluate(k => window.hypocentre.pinned.has(k), deep));
    check('the caption names the model the paths come from', /standard model of the Earth \(PREM\)/.test(s1.say), s1.say);
    if (v.touch) { const r = await page.evaluate(() => { const q = document.getElementById('waveStop').getBoundingClientRect(); return { x: q.left + q.width / 2, y: q.top + q.height / 2, w: q.width, h: q.height }; }); check('the stop button is a full touch target', r.h + 12 >= 44 && r.w + 12 >= 44, JSON.stringify(r)); await page.touchscreen.tap(r.x, r.y); }
    else await page.keyboard.press('w');
    await settle(page); check('the same key or the Stop button ends it', await state().then(s => !s.on && !s.note && s.btn));
  }

  // Stills at fixed moments, for the pixel counts.
  await page.evaluate(() => { const h = window.hypocentre; for (const k of [...h.pinned.keys()]) h.recall(k); }); await settle(page);
  await page.evaluate(k => { const h = window.hypocentre; h.setCursor(k); h.pull(k, { animate: false }); }, deep); await settle(page);
  const none = await count();
  check('with no replay there is nothing wave-coloured on the section', none.sCore + none.sMantle < 6 && none.pCore < 6, JSON.stringify(none));
  // Four moments. At every one of them no S pixel may lie inside the liquid core; across them the S front must be seen
  // in the mantle and the P front inside the core, so the count is not passing on an empty picture.
  const seen = [];
  for (const t of [420, 600, 900, 1200]) {
    await page.evaluate(({ k, t }) => window.hypocentre.showWave(k, t), { k: deep, t }); await settle(page); const c = await count(), say = (await state()).say; seen.push({ t, ...c });
    check(`${t} s after the earthquake: no S front inside the liquid core`, c.sCore === 0, JSON.stringify(c));
    check(`${t} s: the caption says S waves stop at the liquid outer core`, /S waves stop at the liquid outer core/.test(say), say);
  }
  check('across those moments the S front is seen in the mantle', Math.max(...seen.map(c => c.sMantle)) > 25, JSON.stringify(seen));
  check('across those moments the P front is seen inside the core', Math.max(...seen.map(c => c.pCore)) > 12, JSON.stringify(seen));
  const boxes = await page.evaluate(() => { const r = e => { const q = e.getBoundingClientRect(); return { l: q.left, t: q.top, r: q.right, b: q.bottom }; }; const n = r(document.querySelector('.wave-say')); const hit = o => n.l < o.r && o.l < n.r && n.t < o.b && o.t < n.b;
    const f = r(document.querySelector('.dock-band')), narrow = innerWidth <= 1019; return { note: n, inside: n.r > n.l && n.b > n.t && n.l >= 0 && n.t >= 0 && n.r <= innerWidth && n.b <= innerHeight && (!narrow || (n.t >= f.t - 1 && n.b <= f.b + 1)), over: [...document.querySelectorAll(narrow ? '.lab, .row, #waveNote' : '.lab, .row.is-out, #waveNote, #desk')].filter(e => !e.hidden && getComputedStyle(e).opacity !== '0' && e.getBoundingClientRect().width > 0 && hit(r(e))).map(e => e.id || e.className) }; });
  check('the caption is on screen and covers no figure, card, row or control; on a narrow screen it sits in the band under the Earth, off the globe', boxes.inside && boxes.over.length === 0, JSON.stringify(boxes));
  await page.evaluate(k => window.hypocentre.recall(k), deep); await settle(page);
  check('bringing the earthquake back ends its waves', await state().then(s => !s.on && !s.note));
  check('no console or page errors', errors.length === 0, errors.join(' | ').slice(0, 300));
  await ctx.close();
}
await browser.close(); await server.close();
let failed = 0;
for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} [${r.label}] ${r.name}${r.ok || !r.detail ? '' : ' :: ' + r.detail}`); }
console.log(`${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
