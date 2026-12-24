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
  const state = () => page.evaluate(() => { const h = window.hypocentre, w = h.wave, n = document.getElementById('waveNote'), b = document.getElementById('waveBtn'); return { on: !!w, t: w ? w.t : -1, run: !!(w && w.run), note: !n.hidden && n.getBoundingClientRect().height > 0, btn: !b.hidden && b.getBoundingClientRect().height > 0, off: b.disabled, clock: document.querySelector('.wave-clock').textContent, say: document.querySelector('.wave-text').textContent }; });
  check('before a row is selected the wave button is in its place but not yet for use, and there is no caption', await state().then(s => !s.on && !s.note && s.btn && s.off));
  // The deepest earthquake of the day: far enough down for both fronts to be seen on the section.
  const deep = await page.evaluate(() => { const h = window.hypocentre; let d = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[d]) d = i; h.setCursor(d); return d; }); await settle(page);
  check('selecting a row offers the wave button', await state().then(s => s.btn && !s.off && !s.note));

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
    check('the caption names the model the paths come from (on a phone the foot of the list does, the band having no room)', v.w < 520 ? await page.evaluate(() => /PREM/.test(document.querySelector('.desk-foot').textContent)) : /standard model of the Earth \(PREM\)/.test(s1.say), s1.say);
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
    check(`${t} s: the caption says S waves stop at the liquid outer core`, /liquid (outer )?core stops S waves/.test(say), say);
  }
  check('across those moments the S front is seen in the mantle', Math.max(...seen.map(c => c.sMantle)) > 25, JSON.stringify(seen));
  check('across those moments the P front is seen inside the core', Math.max(...seen.map(c => c.pCore)) > 12, JSON.stringify(seen));
  const boxes = await page.evaluate(() => { const r = e => { const q = e.getBoundingClientRect(); return { l: q.left, t: q.top, r: q.right, b: q.bottom }; }; const n = r(document.querySelector('.wave-say')); const hit = o => n.l < o.r && o.l < n.r && n.t < o.b && o.t < n.b;
    const f = r(document.querySelector('.dock-band')), narrow = innerWidth <= 1019; return { note: n, inside: n.r > n.l && n.b > n.t && n.l >= 0 && n.t >= 0 && n.r <= innerWidth && n.b <= innerHeight && (!narrow || (n.t >= f.t - 1 && n.b <= f.b + 1)), over: [...document.querySelectorAll(narrow ? '.lab, .row, #waveNote' : '.lab, .row.is-out, #waveNote, #desk')].filter(e => !e.hidden && getComputedStyle(e).opacity !== '0' && e.getBoundingClientRect().width > 0 && hit(r(e))).map(e => e.id || e.className) }; });
  check('the caption is on screen and covers no figure, card, row or control; on a narrow screen it sits in the band under the Earth, off the globe', boxes.inside && boxes.over.length === 0, JSON.stringify(boxes));
  // ---- how the lines are drawn (each of these was a fault a reviewer pointed at) ----
  const lines = async tt => { await page.evaluate(([i, tt]) => window.hypocentre.showWave(i, tt), [deep, tt]); await settle(page); await page.waitForTimeout(700); await settle(page);
    return page.evaluate(() => { const h = window.hypocentre, o = h.scene.waveLines || [], by = [[], [], [], []];
      for (let n = 0; n < o.length; n += 7) { const k = Math.floor(o[n + 6] + 0.02); by[k].push({ len: Math.hypot(o[n + 3] - o[n], o[n + 4] - o[n + 1], o[n + 5] - o[n + 2]), ra: Math.hypot(o[n], o[n + 1], o[n + 2]), rb: Math.hypot(o[n + 3], o[n + 4], o[n + 5]), fade: o[n + 6] - k }); }
      return { p: by[0].length, s: by[1].length, edge: by[2], hatch: by[3], stretch: h.view.stretch.target, end: h.wave.end, coreAt: h.wave.field.coreAt, say: document.querySelector('.wave-text').textContent }; }); };
  { // the caption for the P wave reaching the far side is only said once no P front is left on the screen, and names a time
    const far = await page.evaluate(i => { window.hypocentre.showWave(i, 1); return new Promise(r => { const go = () => window.hypocentre.wave.field ? r(window.hypocentre.wave.pFar) : setTimeout(go, 50); go(); }); }, deep);
    check('the model gives a time for the P wave reaching the far side', far > 900 && far < 1400, String(far));
    const before = await lines(far - 60), after = await lines(far + 25);
    check('just before that time a P front is still drawn and the caption does not say P has crossed', before.p > 0 && !/crossed the whole Earth/.test(before.say), JSON.stringify({ p: before.p, say: before.say }));
    check('after it no P front is drawn, and the caption says P waves crossed the whole Earth and in how long', after.p === 0 && /P waves crossed the whole Earth in \d+ min \d\d s\./.test(after.say) && /liquid core stops S waves/.test(after.say), JSON.stringify({ p: after.p, say: after.say })); }
  const early = await lines(120);
  check('while the waves are followed the Earth is at its true depth scale, so a round front is drawn round', early.stretch === 0, String(early.stretch));
  check('before the S front meets the core nothing but the two fronts is drawn: no shadow line, no hatching', early.p > 10 && early.s > 10 && early.edge.length === 0 && early.hatch.length === 0 && early.coreAt > 120, JSON.stringify({ p: early.p, s: early.s, e: early.edge.length, h: early.hatch.length }));
  const mid = await lines(Math.round(early.coreAt + 240));
  check('the line past which no direct S wave arrives is dashed everywhere, in dashes of one size', mid.edge.length > 20 && mid.edge.every(e => e.len <= 0.0225), JSON.stringify({ n: mid.edge.length, max: Math.max(...mid.edge.map(e => e.len)) }));
  const CORE = 3480 / 6371;
  check('on the cut faces only the core is hatched', mid.hatch.length > 20 && mid.hatch.every(e => e.ra < CORE + 0.012 && e.rb < CORE + 0.012), JSON.stringify({ n: mid.hatch.length, max: Math.max(...mid.hatch.map(e => Math.max(e.ra, e.rb))) }));
  const last = await lines(early.end);
  const ground = last.hatch.filter(e => e.ra > 0.99 && e.rb > 0.99), stray = last.hatch.filter(e => (e.ra >= CORE + 0.012 || e.rb >= CORE + 0.012) && !(e.ra > 0.99 && e.rb > 0.99));
  check('at the end the ground no direct S wave reaches is hatched, at full strength, and nothing between the core and the ground is', ground.length > 100 && ground.every(e => e.fade < 0.01) && stray.length === 0, JSON.stringify({ ground: ground.length, stray: stray.length }));
  check('the last caption says it is direct S waves that do not arrive, and names only the dashed ring, which is in view from any side (the hatched ground may be turned away)', /no direct S wave reaches the ground beyond the dashed ring/.test(last.say) && !/hatch/i.test(last.say), last.say);
  { // the key and the caption name a mark only while that mark is in the picture, all the way through the replay
    const end = last.end, bad = [];
    for (let tt = 20; tt <= end + 40; tt += 40) { await page.evaluate(([i, tt]) => window.hypocentre.showWave(i, tt), [deep, tt]); await settle(page); await page.waitForTimeout(80); await settle(page);
      const v = await page.evaluate(() => { const has = window.hypocentre.scene.waveHas(); return { has, key: [...document.querySelectorAll('.wave-key > span:not([hidden]) [data-kind]')].map(e => +e.dataset.kind), say: document.querySelector('.wave-text').textContent }; });
      for (const k of v.key) if (!v.has[k]) bad.push(`at ${tt} s the key lists mark ${k}, which is not drawn`);
      for (const k of [0, 1, 2, 3]) if (v.has[k] >= (k === 3 ? 4 : 1) && !v.key.includes(k)) bad.push(`at ${tt} s mark ${k} is drawn and not in the key`);
      if (/hatch/i.test(v.say) && v.has[3] < 4) bad.push(`at ${tt} s the caption speaks of hatching and none is drawn`);
      if (/dashed/i.test(v.say) && !v.has[2]) bad.push(`at ${tt} s the caption speaks of a dashed line and none is drawn`);
      if (/P waves? (lead|bend)/.test(v.say) && !v.has[0]) bad.push(`at ${tt} s the caption says what P waves are doing and none is drawn`); }
    check('through the whole replay the key lists exactly the marks drawn, and the caption names hatching, dashes and P waves only while they are drawn', !bad.length, `${bad.length}: ${bad.slice(0, 3).join(' | ')}`); }
  await page.evaluate(() => window.hypocentre.showWave(null)); await settle(page);
  check('putting the replay away brings the depth scale back to how it was', await page.evaluate(() => window.hypocentre.view.stretch.target === 1));
  await page.evaluate(([i]) => window.hypocentre.showWave(i, 300), [deep]); await settle(page);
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
