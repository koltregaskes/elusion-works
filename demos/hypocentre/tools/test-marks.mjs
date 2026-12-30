// The marks on the Earth: what stands at depth, and how the figures behave while the camera moves.
//   node demos/hypocentre/tools/test-marks.mjs
// Proves, at 1440 and 390 wide, drawn in the canvas and as an overlay:
//   1. After an earthquake is put back, with the cursor still on its row and the band saying nothing is at depth, the
//      picture has no dot in that earthquake's colour at its depth and no stalk between the surface and that depth.
//      Read from the pixels of the picture.
//   2. Through two zooms in and a reset of the view, no figure on the Earth changes place in one picture (further than
//      its own boundary moved), and none comes or goes in one picture: each fades where it stands. The boundary figures
//      are read from what each picture drew (place and strength); the earthquake's own figure from its element.
// It does not judge how the moves look; the films and the blind reads do that.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [], check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });
const RUNS = [['canvas 1440x900', { viewport: { width: 1440, height: 900 } }, ''], ['overlay 1440x900', { viewport: { width: 1440, height: 900 } }, '?hic=0'], ['canvas 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, ''], ['overlay 390x844', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, '?hic=0']];
const only = (process.env.ONLY || '').split(',').filter(Boolean);
// Decode a PNG screenshot in a spare page, so the suite needs no image library.
const reader = await (await browser.newContext()).newPage(); await reader.goto('about:blank');
const pixels = png => reader.evaluate(async b64 => { const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode(); const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0); return { w: img.width, h: img.height, d: Array.from(g.getImageData(0, 0, img.width, img.height).data) }; }, png.toString('base64'));
for (const [label, opt, q] of RUNS) {
  if (only.length && !only.some(o => label.replace(/[ x]/g, '').startsWith(o.replace(/[ x]/g, '')))) continue;
  const page = await (await browser.newContext(opt)).newPage(), errs = []; page.on('pageerror', e => errs.push(e.message)); page.on('console', m => m.type() === 'error' && errs.push(m.text()));
  await page.goto(server.url + PAGE + q); await settle(page);
  const [deep, other] = await page.evaluate(() => { const h = window.hypocentre, S = h.store; let a = -1, b = -1; for (let k = 0; k < S.n; k++) { if (Math.round(S.depth[k]) === 522) a = k; else if (S.depth[k] < 30 && b < 0) b = k; } h.setCursor(a); h.rows[a].scrollIntoView({ block: 'center' }); h.rows[a].focus(); return [a, b]; });
  await settle(page);

  // 1. Nothing is marked at depth once the earthquake is put back.
  await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page);
  const geo = () => page.evaluate(i => { const h = window.hypocentre, S = h.store, a = h.scene.project(h.scene.worldOf(S.lon[i], S.lat[i], S.depth[i])), b = h.scene.project(h.scene.worldOf(S.lon[i], S.lat[i], 0)), de = document.getElementById('dockEmpty'), m = /(\d+)[, ]+(\d+)[, ]+(\d+)/.exec(getComputedStyle(h.rows[i]).getPropertyValue('--d').trim().startsWith('#') ? (c => `${parseInt(c.slice(1, 3), 16)},${parseInt(c.slice(3, 5), 16)},${parseInt(c.slice(5, 7), 16)}`)(getComputedStyle(h.rows[i]).getPropertyValue('--d').trim()) : getComputedStyle(h.rows[i]).getPropertyValue('--d')); return { a: [a.x, a.y], b: [b.x, b.y], hint: !de.hidden && de.textContent, col: m ? [+m[1], +m[2], +m[3]] : null, pinned: h.pinned.size }; }, deep);
  const sent = await geo(), box = { x: Math.round(Math.min(sent.a[0], sent.b[0]) - 14), y: Math.round(Math.min(sent.a[1], sent.b[1]) - 14), width: Math.round(Math.abs(sent.a[0] - sent.b[0]) + 28), height: Math.round(Math.abs(sent.a[1] - sent.b[1]) + 28) };
  const shot = async () => pixels(await page.screenshot({ clip: box }));
  const near = (im, at, rad, col, tol) => { const s = im.w / box.width; let n = 0; for (let y = Math.max(0, Math.round((at[1] - box.y - rad) * s)); y < Math.min(im.h, (at[1] - box.y + rad) * s); y++) for (let x = Math.max(0, Math.round((at[0] - box.x - rad) * s)); x < Math.min(im.w, (at[0] - box.x + rad) * s); x++) { const k = (y * im.w + x) * 4; if (Math.abs(im.d[k] - col[0]) + Math.abs(im.d[k + 1] - col[1]) + Math.abs(im.d[k + 2] - col[2]) < tol) n++; } return n; };
  const atDepth = await shot(), dotSent = sent.col ? near(atDepth, sent.a, 7, sent.col, 90) : -1;
  check(`[${label}] the test can see a dot: sent to depth, the earthquake's colour is in the picture at its depth`, dotSent > 8, `pixels ${dotSent}, colour ${sent.col}`);
  await page.keyboard.press('Escape'); await page.waitForTimeout(1300); await settle(page);
  const back = await geo(), afterBack = await shot(), dotBack = near(afterBack, sent.a, 7, sent.col || [0, 0, 0], 90);
  check(`[${label}] put back, the band says nothing is at depth`, back.pinned === 0 && /^Nothing at depth yet/.test(back.hint || ''), JSON.stringify(back.hint));
  check(`[${label}] put back, the Earth did not move, so the same place is read`, Math.hypot(back.a[0] - sent.a[0], back.a[1] - sent.a[1]) < 1.5, `${sent.a} -> ${back.a}`);
  check(`[${label}] while the band says nothing is at depth, no dot in the earthquake's colour stands at its depth`, dotBack === 0, `pixels ${dotBack}`);
  // the stalk: the strip between the two ends, compared with the same strip when the cursor is on a shallow earthquake elsewhere
  await page.evaluate(j => window.hypocentre.setCursor(j), other); await page.waitForTimeout(500); await settle(page);
  const away = await shot(); await page.evaluate(i => window.hypocentre.setCursor(i), deep); await page.waitForTimeout(500); await settle(page);
  { const s = afterBack.w / box.width, len = Math.hypot(sent.a[0] - sent.b[0], sent.a[1] - sent.b[1]); let worst = 0, n = 0;
    for (let d = 10; d < len - 10; d += 1) { const x = Math.round((sent.b[0] + (sent.a[0] - sent.b[0]) * d / len - box.x) * s), y = Math.round((sent.b[1] + (sent.a[1] - sent.b[1]) * d / len - box.y) * s), k = (y * afterBack.w + x) * 4; worst = Math.max(worst, Math.abs(afterBack.d[k] - away.d[k]) + Math.abs(afterBack.d[k + 1] - away.d[k + 1]) + Math.abs(afterBack.d[k + 2] - away.d[k + 2])); n++; }
    check(`[${label}] while the band says nothing is at depth, no stalk runs from the surface to that depth`, n > 5 && worst < 40, `largest difference along the line ${worst} over ${n} points`); }

  // 2. Figures through two zooms and a reset.
  await page.keyboard.press('Enter'); await page.waitForTimeout(2800); await settle(page);
  await page.evaluate(() => { const h = window.hypocentre; window.__L = []; const t0 = performance.now(), A = 20 * Math.PI / 180; const f = () => { const o = { t: Math.round(performance.now() - t0), labs: h.labels.map(l => { const r0 = h.scene.radius(l.km), p = h.scene.project([Math.cos(A) * r0, Math.sin(A) * r0, 0]); return { n: l.el.textContent.slice(0, 9), d: h.mode === 'overlay' ? (l.el.hidden ? null : (r => [r.left, r.top, +(+getComputedStyle(l.el).opacity).toFixed(2)])(l.el.getBoundingClientRect())) /* as an overlay, the element itself is what is seen */ : l.drawn !== undefined ? (l.drawn ? [l.drawn.x, l.drawn.y, +l.drawn.a.toFixed(2)] : null) : l.shown && l.rect ? [l.rect.x, l.rect.y, 1] : null, anc: [p.x, p.y] }; }) }; const e = document.getElementById('depthLab'), d = h.docked; if (d >= 0 && e && !e.hidden) { const r = e.getBoundingClientRect(), p = h.scene.project(h.scene.worldOf(h.store.lon[d], h.store.lat[d], h.store.depth[d])); const g = h.scene.project(h.scene.worldOf(h.store.lon[d], h.store.lat[d], 0)); o.fig = [r.left - p.x, r.top - p.y, +getComputedStyle(e).opacity, r.left - g.x, r.top - g.y]; } else o.fig = null; window.__L.push(o); requestAnimationFrame(f); }; requestAnimationFrame(f); });
  const mark = s => page.evaluate(s => window.__L.push({ ev: s }), s);
  await mark('first zoom in'); await page.keyboard.press('+'); await page.waitForTimeout(1000); await mark('second zoom in'); await page.keyboard.press('+'); await page.waitForTimeout(1400); await mark('reset'); await page.keyboard.press('0'); await page.waitForTimeout(2600);
  const L = await page.evaluate(() => window.__L); let seg = '', prev = null, frames = 0; const jumps = [], pops = [], figJ = [], figP = [];
  for (const o of L) { if (o.ev) { seg = o.ev; continue; } frames++; if (prev) { const dt = Math.max(1, o.t - prev.t);
      o.labs.forEach((b, k) => { const a = prev.labs[k], ref = Math.hypot(b.anc[0] - a.anc[0], b.anc[1] - a.anc[1]);
        if (a.d && b.d && Math.min(a.d[2], b.d[2]) > 0.25 && Math.hypot(a.d[0] - b.d[0], a.d[1] - b.d[1]) > 20 + 2.5 * ref) jumps.push(`${seg} ${o.t} ms: ${b.n} moved ${Math.round(Math.hypot(a.d[0] - b.d[0], a.d[1] - b.d[1]))} px in one picture at strength ${a.d[2]} then ${b.d[2]}`);
        const sa = a.d ? a.d[2] : 0, sb = b.d ? b.d[2] : 0; if (Math.abs(sa - sb) > 0.5 && Math.abs(sa - sb) / dt > 1 / 70) pops.push(`${seg} ${o.t} ms: ${b.n} went from ${sa} to ${sb} in ${dt} ms`); });
      if (prev.fig && o.fig) { const d = Math.min(Math.hypot(prev.fig[0] - o.fig[0], prev.fig[1] - o.fig[1]), Math.hypot(prev.fig[3] - o.fig[3], prev.fig[4] - o.fig[4])) /* it stands by its dot or at the head of its line: measured from whichever it moved with */; if (d > 12 && d / dt > 0.5 && Math.min(prev.fig[2], o.fig[2]) > 0.25) figJ.push(`${seg} ${o.t} ms: moved ${Math.round(d)} px from its mark in ${dt} ms`); if (Math.abs(prev.fig[2] - o.fig[2]) > 0.5 && Math.abs(prev.fig[2] - o.fig[2]) / dt > 1 / 70) figP.push(`${seg} ${o.t} ms: strength ${prev.fig[2]} to ${o.fig[2]} in ${dt} ms`); }
      else if ((prev.fig && prev.fig[2] > 0.5 && !o.fig) || (!prev.fig && o.fig && o.fig[2] > 0.5)) figP.push(`${seg} ${o.t} ms: ${o.fig ? 'came' : 'went'} whole in one picture`); }
    prev = o; }
  check(`[${label}] the zooms and the reset were watched picture by picture`, frames > 40, `${frames} pictures`);
  check(`[${label}] the boundary figures were seen before the first zoom`, L.find(o => !o.ev).labs.filter(b => b.d && b.d[2] > 0.9).length >= 3, JSON.stringify(L.find(o => !o.ev).labs.map(b => b.d)));
  check(`[${label}] no boundary figure changes place in one picture while it can be read`, !jumps.length, jumps.slice(0, 4).join(' | '));
  check(`[${label}] no boundary figure comes or goes in one picture`, !pops.length, pops.slice(0, 4).join(' | '));
  check(`[${label}] the earthquake's own figure never jumps from one side of its mark to another`, !figJ.length, figJ.slice(0, 4).join(' | '));
  check(`[${label}] the earthquake's own figure never comes or goes in one picture`, !figP.length, figP.slice(0, 4).join(' | '));
  check(`[${label}] no error through any of it`, !errs.length, errs.slice(0, 2).join(' | ')); await page.close();
}
await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.name}${r.ok ? '' : ' :: ' + r.detail}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`); process.exit(failed ? 1 : 0);
