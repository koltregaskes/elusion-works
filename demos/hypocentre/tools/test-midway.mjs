// A key pressed in the middle of a move: what is seen on the way, picture by picture.
//   node demos/hypocentre/tools/test-midway.mjs
// test-interrupt.mjs reads only where an interrupted move ends. This reads every picture after the interrupting key, at
// 1440 and 390 wide, drawn in the canvas and as an overlay, for four cases:
//   A. Escape while the line is going down (650 ms into a send).
//   B. Enter on the same row 200 ms into a put back.
//   C. Enter on another row 160 ms into a put back.
//   D. Escape 240 ms into a reset of the view.
// In each: the band is never empty for a picture; its words are never swapped for other words in one picture at full
// strength; the depth figure never shows on the Earth while nothing is at depth; and the key is not lost.
// Not read here: the shape of the dot on the Earth during D (a dot cut by the wall of the section is a fault of the
// picture this suite cannot see from the page's elements).
// This suite is not yet part of the chain: the page fails it until both moves run on one reversible progress value.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [], check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });
const RUNS = [['canvas 1440x900', { viewport: { width: 1440, height: 900 } }, ''], ['overlay 1440x900', { viewport: { width: 1440, height: 900 } }, '?hic=0'], ['canvas 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, ''], ['overlay 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, '?hic=0']];
const only = (process.env.ONLY || '').split(',').filter(Boolean);
const WATCH = () => { const h = window.hypocentre, $ = id => document.getElementById(id), op = e => { let o = 1; for (let x = e; x && x !== document.body; x = x.parentElement) { const c = getComputedStyle(x); if (x.hidden || c.display === 'none' || c.visibility === 'hidden') return 0; o *= +c.opacity; } return +o.toFixed(2); };
  window.__S = []; const t0 = performance.now(); const f = () => { const c = $('dockCard').getBoundingClientRect(); let card = 0, send = false; for (const [i, p] of h.pinned) { const r = h.rows[i], rr = r.getBoundingClientRect(); if (rr.top >= c.top - 3 && rr.bottom <= c.bottom + 3) card = Math.max(card, h.mode === 'overlay' ? op(r) : 1); if (p.send) send = true; }
    window.__S.push({ t: Math.round(performance.now() - t0), hint: op($('dockEmpty')), words: $('dockEmpty').textContent.slice(0, 16), where: op($('dockWhere')), card, fig: op($('depthLab')), pins: h.pinned.size, send }); requestAnimationFrame(f); }; requestAnimationFrame(f); };
for (const [label, opt, q] of RUNS) {
  if (only.length && !only.some(o => label.replace(/[ x]/g, '').startsWith(o.replace(/[ x]/g, '')))) continue;
  const errs = [];
  const open = async () => { const page = await (await browser.newContext(opt)).newPage(); page.on('pageerror', e => errs.push(e.message)); page.on('console', m => m.type() === 'error' && errs.push(m.text())); await page.goto(server.url + PAGE + q); await settle(page);
    const ids = await page.evaluate(() => { const h = window.hypocentre, S = h.store; let a = -1; for (let k = 0; k < S.n; k++) if (Math.round(S.depth[k]) === 522) a = k; h.setCursor(a); h.rows[a].scrollIntoView({ block: 'center' }); h.rows[a].focus(); return [a, a + 1]; }); await settle(page); return { page, ids }; };
  const read = async (page, name, lost) => { const S = await page.evaluate(() => window.__S), k = S.findIndex(o => o.ev), after = S.slice(k + 1), before = S[k - 1]; const empty = [], swap = [], ghost = []; let prev = before;
    for (const o of after) { if (o.hint < 0.15 && o.where < 0.15 && o.card < 0.15) empty.push(o.t); if (prev && prev.words !== o.words && prev.hint >= 0.6 && o.hint >= 0.6) swap.push(`${o.t} ms: "${prev.words}" to "${o.words}"`); if (!o.pins && o.fig > 0.1) ghost.push(`${o.t} ms at ${o.fig}`); prev = o; }
    check(`[${label}] ${name}: the pictures after the key were watched`, after.length > 12, `${after.length} pictures`);
    check(`[${label}] ${name}: the band is never empty for a picture`, !empty.length, `empty at ${empty.slice(0, 6).join(', ')} ms`);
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
    const end = await page.evaluate(j => window.hypocentre.pinned.has(j) && window.hypocentre.pinned.size === 1, ids[1]); check(`[${label}] C, another row sent during a put back: the new one is at depth alone at the end`, end); await page.context().close(); }
  { const { page } = await open(); await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page); await page.keyboard.press('+'); await page.waitForTimeout(1200); await settle(page); await page.evaluate(WATCH); await page.keyboard.press('0'); await page.waitForTimeout(240); await key(page, 'Escape'); await page.waitForTimeout(2600);
    await read(page, 'D, Escape during a reset'); const end = await page.evaluate(() => window.hypocentre.pinned.size); check(`[${label}] D, Escape during a reset: nothing is at depth at the end`, end === 0, `at depth: ${end}`); await page.context().close(); }
  check(`[${label}] no error through any of it`, !errs.length, errs.slice(0, 2).join(' | '));
}
await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.name}${r.ok ? '' : ' :: ' + r.detail}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`); process.exit(failed ? 1 : 0);
