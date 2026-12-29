// A key pressed in the middle of a move: what is seen on the way, picture by picture.
//   node demos/hypocentre/tools/test-midway.mjs
// test-interrupt.mjs reads only where an interrupted move ends. This reads every picture after the interrupting key, at
// 1440 and 390 wide, drawn in the canvas and as an overlay, for four cases:
//   A. Escape while the line is going down (650 ms into a send).
//   B. Enter on the same row 200 ms into a put back.
//   C. Enter on another row 160 ms into a put back.
//   D. Escape 240 ms into a reset of the view.
// In each: the band is never empty: no picture with nothing in it above 0.15. The one allowance is during a send,
// where one set of words fades out as another fades in in the same place and is below that for about 25 ms at the
// crossing (the send's own form): there, up to 40 ms. A put back gets no allowance; its words are never swapped for other words in one picture at full
// strength; the depth figure never shows on the Earth while nothing is at depth; and the key is not lost.
// During D the dot itself is read from the pixels of the picture: after the key it is whole or it is not there, never a
// part of a dot cut by the wall of the section.
//   E. A put back left alone: the earthquake's own point stays at its depth; the gold ring that measured it leaves it and
//      climbs the line to the ground (each picture nearer than the last); the scale's tick slides home to 0 km, and the
//      scale's figure is gone before the tick has moved. The band's card cell is never empty for a picture on the way.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [], check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });
const RUNS = [['canvas 1440x900', { viewport: { width: 1440, height: 900 } }, ''], ['overlay 1440x900', { viewport: { width: 1440, height: 900 } }, '?hic=0'], ['canvas 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, ''], ['overlay 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, '?hic=0']];
const only = (process.env.ONLY || '').split(',').filter(Boolean);
// Decode a PNG screenshot in a spare page, so the suite needs no image library.
const reader = await (await browser.newContext()).newPage(); await reader.goto('about:blank');
const blob = (png, col) => reader.evaluate(async ([b64, col]) => { const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode(); const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, img.width, img.height).data; let n = 0, x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1;
  for (let y = 0; y < img.height; y++) for (let x = 0; x < img.width; x++) { const k = (y * img.width + x) * 4; if (Math.abs(d[k] - col[0]) + Math.abs(d[k + 1] - col[1]) + Math.abs(d[k + 2] - col[2]) < 90) { n++; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } }
  const w = x1 - x0 + 1, h = y1 - y0 + 1; return { n, w: n ? w : 0, h: n ? h : 0, fill: n ? n / (Math.PI / 4 * w * h) : 0 }; }, [png.toString('base64'), col]);
const whole = b => b.n > 20 && b.fill > 0.6 && b.w / b.h > 0.7 && b.w / b.h < 1.43, none = b => b.n < 6;
const WATCH = () => { const h = window.hypocentre, $ = id => document.getElementById(id), op = e => { let o = 1; for (let x = e; x && x !== document.body; x = x.parentElement) { const c = getComputedStyle(x); if (x.hidden || c.display === 'none' || c.visibility === 'hidden') return 0; o *= +c.opacity; } return +o.toFixed(2); };
  window.__S = []; const t0 = performance.now(); const f = () => { const c = $('dockCard').getBoundingClientRect(); let card = 0, send = false; for (const [i, p] of h.pinned) { const r = h.rows[i], rr = r.getBoundingClientRect(); if (rr.top >= c.top - 3 && rr.bottom <= c.bottom + 3) card = Math.max(card, h.mode === 'overlay' ? op(r) : p.back ? p.back.o ?? 1 : 1 /* drawn in the canvas, the card's strength is the one its draw call is given */); if (p.send) send = true; }
    window.__S.push({ t: Math.round(performance.now() - t0), hint: +(op($('dockEmpty')) * (/, 0\)$/.test(getComputedStyle($('dockEmpty').firstElementChild || $('dockEmpty')).color) ? 0 : 1) /* words written in no colour are not written */ * ($('dockEmpty').firstElementChild ? +getComputedStyle($('dockEmpty').firstElementChild).opacity : 1)).toFixed(2) /* the band's words are dimmed on the element or on the words inside it */, words: $('dockEmpty').textContent.slice(0, 16), where: op($('dockWhere')), card, fig: op($('depthLab')), pins: h.pinned.size, send }); requestAnimationFrame(f); }; requestAnimationFrame(f); };
for (const [label, opt, q] of RUNS) {
  if (only.length && !only.some(o => label.replace(/[ x]/g, '').startsWith(o.replace(/[ x]/g, '')))) continue;
  const errs = [];
  const open = async () => { const page = await (await browser.newContext(opt)).newPage(); page.on('pageerror', e => errs.push(e.message)); page.on('console', m => m.type() === 'error' && errs.push(m.text())); await page.goto(server.url + PAGE + q); await settle(page);
    const ids = await page.evaluate(() => { const h = window.hypocentre, S = h.store; let a = -1; for (let k = 0; k < S.n; k++) if (Math.round(S.depth[k]) === 522) a = k; h.setCursor(a); h.rows[a].scrollIntoView({ block: 'center' }); h.rows[a].focus(); return [a, a + 1]; }); await settle(page); return { page, ids }; };
  const read = async (page, name, lost) => { const S = await page.evaluate(() => window.__S), k = S.findIndex(o => o.ev), after = S.slice(k + 1), before = S[k - 1]; const empty = [], swap = [], ghost = []; let prev = before;
    let run = -1; for (const o of after) { if (o.hint < 0.15 && o.where < 0.15 && o.card < 0.15) { if (!o.send) empty.push(o.t); /* outside a send, one picture of an empty band is a fault */ else if (run < 0) run = o.t; else if (o.t - run > 40) empty.push(o.t); } else run = -1; if (prev && prev.words !== o.words && prev.hint >= 0.6 && o.hint >= 0.6) swap.push(`${o.t} ms: "${prev.words}" to "${o.words}"`); if (!o.pins && o.fig > 0.1) ghost.push(`${o.t} ms at ${o.fig}`); prev = o; }
    check(`[${label}] ${name}: the pictures after the key were watched`, after.length > 12, `${after.length} pictures`);
    check(`[${label}] ${name}: the band is never empty`, !empty.length, `empty at ${empty.slice(0, 6).join(', ')} ms`);
    check(`[${label}] ${name}: the band's words are never swapped for others in one picture at full strength`, !swap.length, swap.slice(0, 3).join(' | '));
    check(`[${label}] ${name}: the depth figure never shows on the Earth while nothing is at depth`, !ghost.length, ghost.slice(0, 4).join(' | '));
    return { S, after, lost }; };
  const key = async (page, k) => { await page.evaluate(k => window.__S.push({ ev: k }), k); await page.keyboard.press(k); };

  { const { page, ids } = await open(); await page.evaluate(WATCH); await page.keyboard.press('Enter'); await page.waitForTimeout(650); await key(page, 'Escape'); await page.waitForTimeout(1500);
    await read(page, 'A, Escape while the line goes down'); const end = await page.evaluate(() => window.hypocentre.pinned.size); check(`[${label}] A, Escape while the line goes down: nothing is at depth at the end`, end === 0, `at depth: ${end}`); await page.context().close(); void ids; }
  { const { page, ids } = await open(); await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page); await page.evaluate(WATCH); await page.keyboard.press('Escape'); await page.waitForTimeout(200); await key(page, 'Enter'); await page.waitForTimeout(3600);
    await read(page, 'B, Enter on the same row during a put back'); const end = await page.evaluate(i => window.hypocentre.pinned.has(i), ids[0]); check(`[${label}] B, Enter on the same row during a put back: the key is not lost, the earthquake is at depth again`, end, `at depth: ${end}`); await page.context().close(); }
  { const { page, ids } = await open(); await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page); await page.evaluate(WATCH); await page.keyboard.press('Escape'); await page.waitForTimeout(160); await page.evaluate(j => { window.__S.push({ ev: 'Enter' }); window.hypocentre.setCursor(j); window.hypocentre.pull(j); }, ids[1]); await page.waitForTimeout(3600);
    const { after } = await read(page, 'C, another row sent during a put back'); const t0 = after[0].t, stale = after.filter(o => o.t - t0 > 350 && o.send && o.hint > 0.3 && /^Nothing at depth/.test(o.words));
    check(`[${label}] C, another row sent during a put back: the band does not say nothing is at depth while the new one goes down`, !stale.length, `${stale.length} pictures, from ${stale[0] && stale[0].t - t0} to ${stale.length && stale[stale.length - 1].t - t0} ms after the key`);
    { const shown = after.filter(o => o.hint > 0.15 && /^Nothing at depth/.test(o.words)); check(`[${label}] C, another row sent during a put back: the band's empty words never show; another row is already waiting`, !shown.length, shown.length ? `${shown.length} pictures, from ${shown[0].t - t0} to ${shown[shown.length - 1].t - t0} ms after the key, strongest ${Math.max(...shown.map(o => o.hint)).toFixed(2)}` : 'none'); }
    const end = await page.evaluate(j => window.hypocentre.pinned.has(j) && window.hypocentre.pinned.size === 1, ids[1]); check(`[${label}] C, another row sent during a put back: the new one is at depth alone at the end`, end); await page.context().close(); }
  { const { page } = await open(); await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page); await page.keyboard.press('+'); await page.waitForTimeout(1200); await settle(page); await page.evaluate(WATCH);
    const dotAt = () => page.evaluate(() => { const h = window.hypocentre, i = [...h.pinned.keys()][0] ?? window.__i, S = h.store; window.__i = i; const a = h.scene.project(h.scene.worldOf(S.lon[i], S.lat[i], S.depth[i])), v = getComputedStyle(h.rows[i]).getPropertyValue('--d').trim(), m = v.startsWith('#') ? [1, 3, 5].map(k => parseInt(v.slice(k, k + 2), 16)) : (/(\d+)[, ]+(\d+)[, ]+(\d+)/.exec(v) || []).slice(1).map(Number); return { x: a.x, y: a.y, col: m }; });
    const dot = async () => { const g = await dotAt(); return blob(await page.screenshot({ clip: { x: Math.round(g.x - 16), y: Math.round(g.y - 16), width: 32, height: 32 } }), g.col); };
    const rest = await dot(); check(`[${label}] D, Escape during a reset: the test can see a whole dot, in the earthquake's colour at its depth before the reset`, whole(rest), JSON.stringify(rest));
    await page.keyboard.press('0'); await page.waitForTimeout(240); await key(page, 'Escape'); const shapes = []; for (let k = 0; k < 5; k++) shapes.push(await dot()); await page.waitForTimeout(2400);
    const part = shapes.filter(b => !whole(b) && !none(b)); check(`[${label}] D, Escape during a reset: in each picture after the key the dot is whole or is not there, never a part of one`, !part.length, part.map(b => JSON.stringify(b)).join(' '));
    await read(page, 'D, Escape during a reset'); const end = await page.evaluate(() => window.hypocentre.pinned.size); check(`[${label}] D, Escape during a reset: nothing is at depth at the end`, end === 0, `at depth: ${end}`); await page.context().close(); }
  { const { page, ids } = await open(); await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page);
    await page.evaluate(i => { const h = window.hypocentre, S = h.store, $ = id => document.getElementById(id); window.__E = []; const f = () => { const b = h.scene.project(h.scene.worldOf(S.lon[i], S.lat[i], 0)), r = $('ring'), q = r.getBoundingClientRect(), tk = document.querySelector('.dock-scale line.ev.tk'), z = document.querySelector('.dock-scale rect').getBoundingClientRect(), t = tk.getBoundingClientRect(), de = $('dockEmpty');
      window.__E.push({ back: !!(h.pinned.get(i) && h.pinned.get(i).back), pins: h.pinned.size, ring: r.hasAttribute('hidden') || +getComputedStyle(r).opacity < 0.05 ? -1 : Math.hypot(q.left + q.width / 2 - b.x, q.top + q.height / 2 - b.y), tick: getComputedStyle(tk).display === 'none' ? -1 : t.left + t.width / 2 - z.left, tko: +getComputedStyle(tk).opacity, fig: (() => { const e = document.querySelector('.dock-scale text.ev'); return e && getComputedStyle(e).display !== 'none' ? +getComputedStyle(e).opacity : 0; })(), stay: (() => { const e = $('stay'); if (!e || e.hasAttribute('hidden') || +getComputedStyle(e).opacity < 0.05) return -1; const q = e.getBoundingClientRect(), a = h.scene.project(h.scene.worldOf(S.lon[i], S.lat[i], S.depth[i])); return Math.hypot(q.left + q.width / 2 - a.x, q.top + q.height / 2 - a.y); })(), gold: getComputedStyle(r).fill === 'none', said: !de.hidden && /^Nothing at depth/.test(de.textContent) && +getComputedStyle(de).opacity > 0.5 }); requestAnimationFrame(f); }; requestAnimationFrame(f); }, ids[0]);
    await page.evaluate(WATCH); await key(page, 'Escape'); await page.waitForTimeout(1200);
    { const S = await page.evaluate(() => window.__S), k = S.findIndex(o => o.ev), top = o => Math.max(o.hint, Math.min(o.where, o.card)), gone = S.slice(k + 1).filter(o => top(o) < 0.5), low = Math.min(...S.slice(k + 1).map(top)); check(`[${label}] E, a put back: in every picture the band's card cell shows the card or its empty words at half strength or more`, S.length - k > 8 && !gone.length, `${gone.length} pictures below, at ${gone.slice(0, 6).map(o => o.t - S[k + 1].t).join(', ')} ms; lowest ${low}`); }
    const E = (await page.evaluate(() => window.__E)).filter(o => o.back), R = E.filter(o => o.ring >= 0).map(o => o.ring), T = E.filter(o => o.tick >= 0 && o.tko > 0.05).map(o => o.tick);
    const falls = a => a.every((v, k) => !k || v <= a[k - 1] + 0.6);
    check(`[${label}] E, a put back: the pictures of it were watched`, E.length > 12, `${E.length} pictures`);
    check(`[${label}] E, a put back: the ring climbs the line, each picture nearer the ground than the last`, R.length >= 5 && falls(R) && R[0] - R[R.length - 1] > 12, `${R.length} pictures, from ${R[0]?.toFixed(1)} to ${R[R.length - 1]?.toFixed(1)} px from the ground`);
    check(`[${label}] E, a put back: the ring comes to within its own width of the ground before it goes`, R.length && R[R.length - 1] < 14, `${R[R.length - 1]?.toFixed(1)} px`);
    check(`[${label}] E, a put back: the tick on the scale slides towards 0 km, never back`, T.length >= 5 && falls(T) && T[0] - T[T.length - 1] > 8, `${T.length} pictures, from ${T[0]?.toFixed(1)} to ${T[T.length - 1]?.toFixed(1)} px from 0 km`);
    { const St = E.filter(o => o.stay >= 0).map(o => o.stay), filled = E.filter(o => o.ring >= 0 && !o.gold).length, early = E.filter(o => o.fig > 0.1 && o.tick >= 0 && T.length && T[0] - o.tick > 1.5);
      check(`[${label}] E, a put back: the earthquake's own point stays at its depth while the ring leaves it`, St.length >= 5 && Math.max(...St) < 2, `${St.length} pictures, at most ${St.length ? Math.max(...St).toFixed(1) : '-'} px from its place`);
      check(`[${label}] E, a put back: what travels is the gold ring, never a filled dot`, !filled, `${filled} pictures with the ring filled`);
      check(`[${label}] E, a put back: the scale's figure is gone before its tick has moved`, !early.length, `${early.length} pictures with the figure showing and the tick already moved`); }
    await page.context().close(); }
  check(`[${label}] no error through any of it`, !errs.length, errs.slice(0, 2).join(' | '));
}
await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.name}${r.ok ? '' : ' :: ' + r.detail}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`); process.exit(failed ? 1 : 0);
