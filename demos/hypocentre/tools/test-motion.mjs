// Motion, sampled. The other suites look at where things end up; this one watches them get there.
// For each journey of the first ten seconds (load, send to depth, replay start, reset view, put back) the real page is
// sampled every second frame, and for every part that matters the sample records: is it there, how opaque, where, what it says.
// The rules are then read off the samples. Run: node demos/hypocentre/tools/test-motion.mjs  (ONLY=canvas1440,overlay390 to narrow; SHEETS=dir writes the samples as JSON)
import { writeFileSync, mkdirSync } from 'node:fs';
import { serve, playwright, PAGE } from './lib/browser.mjs';

const RUNS = [{ mode: 'canvas', w: 1440, h: 900 }, { mode: 'overlay', w: 1440, h: 900 }, { mode: 'canvas', w: 390, h: 844, touch: true }, { mode: 'overlay', w: 390, h: 844, touch: true }]
  .filter(r => !process.env.ONLY || process.env.ONLY.split(',').includes(r.mode + r.w));
const results = [];

// Runs in the page. Starts at once (it is also injected before the page's own script, to watch the load).
function sampler() {
  const rec = window.__rec = { on: true, samples: [], t0: performance.now(), n: 0 };
  const eo = e => { // effective opacity: 0 if not shown at all, else the product up the tree
    if (!e || !e.isConnected) return 0; let o = 1;
    for (let x = e; x && x.nodeType === 1; x = x.parentNode) { if (x.hasAttribute('hidden')) return 0; const s = getComputedStyle(x); if (s.display === 'none' || s.visibility === 'hidden') return 0; o *= +s.opacity; if (o === 0) return 0; }
    return o; };
  const box = e => { if (!e || !e.isConnected) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left * 10) / 10, Math.round(r.top * 10) / 10, Math.round(r.width * 10) / 10, Math.round(r.height * 10) / 10]; };
  const $ = id => document.getElementById(id);
  const take = () => {
    const h = window.hypocentre, s = { t: Math.round(performance.now() - rec.t0), earth: document.documentElement.dataset.earth || '' };
    s.desk = box($('desk')); s.deskOp = eo($('desk')); s.dock = eo($('dock')); s.ghost = getComputedStyle($('slotDesk')).visibility === 'visible'; s.painted = h ? h.painted : 0; s.held = h ? h.rowsHeld : false; s.state = document.documentElement.dataset.state || '';
    s.scale = [...document.querySelectorAll('#dockScale svg text')].map(t => ({ s: t.textContent, o: eo(t), b: box(t), ev: t.classList.contains('ev') })).filter(t => t.o > 0.05 && t.b[2] > 0);
    s.empty = eo($('dockEmpty')); const wh = $('dockWhere'); s.where = { o: wh ? eo(wh.firstElementChild) : 0, s: wh && wh.firstElementChild ? wh.firstElementChild.textContent : '' }; s.back = eo($('backBtn'));
    s.cell = box($('dockCard'));
    s.chips = ['waveBtn', 'scaleNote', 'viewBtn'].map(id => ({ id, o: eo($(id)), b: box($(id)) }));
    s.labs = [...document.querySelectorAll('.lab')].map(e => ({ s: e.textContent, o: eo(e), b: box(e) })).filter(l => l.o > 0.02);
    if (h && h.store && h.view && h.view.layout) {
      s.busy = h.busy; const d = h.docked; s.docked = d; s.paths = d >= 0 && h.pathsReady ? h.pathsReady(d) : false;
      const any = h.pinned.size ? [...h.pinned.values()].at(-1) : null;
      if (any) s.card = { send: any.send ? { k: +any.send.k.toFixed(3), wipe: +any.send.wipe.toFixed(3), turning: !any.send.drop, named: !!document.querySelector('#dockEmpty.going'), ring: (() => { const g = document.getElementById('ground'); return g && !g.hasAttribute('hidden') ? { o: +(+g.style.opacity || 0).toFixed(2), x: +g.getAttribute('cx'), y: +g.getAttribute('cy') } : null; })() } : null, back: any.back ? { k: +any.back.k.toFixed(3), o: +(any.back.o ?? 1).toFixed(3) } : null, slot: h.view.layout.slot.x, i: any.i, tx: +any.t.x.toFixed(4), lift: +(+any.lift).toFixed(3), rect: any.rect ? [any.rect.x, any.rect.y, any.rect.w, any.rect.h].map(v => Math.round(v * 10) / 10) : null, edge: parseFloat(getComputedStyle(any.el, '::before').borderTopWidth) || 0, nameOff: (() => { const c = any.el.querySelector('.c-place'); return c ? c.getBoundingClientRect().left - any.el.getBoundingClientRect().left : 0; })(), homeName: (() => { const c = any.gap && any.gap.querySelector('.c-place'); return c && any.from ? any.from.x + c.getBoundingClientRect().left - any.gap.getBoundingClientRect().left : null; })() };
      const P = h.view.layout.pic, ring = $('ring'); s.ring = { o: eo(ring), x: ring ? +ring.getAttribute('cx') + P.x : 0, y: ring ? +ring.getAttribute('cy') + P.y : 0 };
      if (d >= 0) { const w = h.scene.worldOf(h.store.lon[d], h.store.lat[d], h.store.depth[d]), p = h.scene.project(w); s.at = [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10]; s.onFace = h.onFace(d); s.seen = h.marks.seen; }
      s.depthLab = { o: eo($('depthLab')), b: box($('depthLab')) };
      const w = h.wave; if (w) { const L = h.scene.waveLines || [], hy = h.scene.worldOf(h.store.lon[w.i], h.store.lat[w.i], h.store.depth[w.i]); let nP = 0, far = 0, kinds = new Set();
        for (let k = 0; k < L.length; k += 7) { const kind = Math.floor(L[k + 6] + 0.02); kinds.add(kind); if (kind === 0) { nP++; const dd = Math.hypot(L[k] - hy[0], L[k + 1] - hy[1], L[k + 2] - hy[2]); if (dd > far) far = dd; } }
        s.wave = { t: +w.t.toFixed(1), nP, far: +far.toFixed(4), kinds: [...kinds].sort(), say: (document.querySelector('.wave-text') || {}).textContent || '', sayO: eo(document.querySelector('.wave-text')), key: [...document.querySelectorAll('.wave-key [data-kind]')].filter(e => eo(e) > 0.5).map(e => +e.dataset.kind) }; }
      if (h.tiles && h.mode === 'canvas') { const sc = document.querySelector('.scroller'), q = sc.getBoundingClientRect(); let holes = 0, vis = 0;
        for (const r of document.querySelectorAll('#rows .row:not(.is-out)')) { const b = r.getBoundingClientRect(); if (b.bottom < q.top + 2 || b.top > q.bottom - 2) continue; vis++; const t = h.tiles[+r.dataset.i]; if (!t || !t.tex) holes++; } s.rows = { vis, holes }; }
    }
    rec.samples.push(s); };
  const tick = () => { if (rec.on && rec.n++ % 2 === 0) { try { take(); } catch (e) { rec.samples.push({ t: Math.round(performance.now() - rec.t0), err: String(e) }); } } requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}
const settle = async page => { await page.waitForFunction(() => window.hypocentre && !window.hypocentre.busy, null, { timeout: 30000 }); };
const record = async (page, ms, act) => { await page.evaluate(() => { window.__rec.samples = []; window.__rec.t0 = performance.now(); window.__rec.on = true; }); await page.waitForTimeout(120); await act(); await page.waitForTimeout(ms); await settle(page).catch(() => {}); await page.waitForTimeout(200); return page.evaluate(() => window.__rec.samples.slice()); };
const over = (a, b) => a[0] < b[0] + b[2] - 0.5 && b[0] < a[0] + a[2] - 0.5 && a[1] < b[1] + b[3] - 0.5 && b[1] < a[1] + a[3] - 0.5;

const server = await serve(), { chromium } = playwright(), browser = await chromium.launch();
for (const run of RUNS) {
  const label = `${run.mode} ${run.w}x${run.h}`, check = (name, ok, detail = '') => results.push({ label, name, ok: !!ok, detail: String(detail) });
  const ctx = await browser.newContext({ viewport: { width: run.w, height: run.h }, deviceScaleFactor: 1, hasTouch: !!run.touch }), page = await ctx.newPage(), sheets = {};
  await page.addInitScript(sampler);
  // The load is also filmed, frame by frame, by the browser itself: what the eye gets, not what the page reports.
  const cdp = await ctx.newCDPSession(page), film = []; cdp.on('Page.screencastFrame', f => { film.push({ data: f.data, t: f.metadata.timestamp }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 60, everyNthFrame: 1 });
  await page.goto(server.url + PAGE + (run.mode === 'overlay' ? '?hic=0' : ''));
  await page.waitForFunction(() => window.hypocentre && window.hypocentre.rows.length > 5 && window.hypocentre.earthIn === 1, null, { timeout: 30000 }); await settle(page); await page.waitForTimeout(400);
  const phone = run.w < 1020;

  // ---- load, by its pixels ----
  { await page.waitForTimeout(600); await cdp.send('Page.stopScreencast');
    const box = await page.evaluate(() => { const r = document.getElementById('slotDesk').getBoundingClientRect(); return [r.left + 12, r.top + (innerWidth < 1020 ? 14 : 8), 150, 44]; }); // where the list's name is drawn: the top left of the list's place
    // how much of the wordmark's box is lit in each frame: the list is on the screen when its wordmark is
    const lit = await page.evaluate(async ([frames, b]) => { const out = [], c = new OffscreenCanvas(Math.ceil(b[2]), Math.ceil(b[3])), g = c.getContext('2d', { willReadFrequently: true });
      for (const f of frames) { const bmp = await createImageBitmap(await (await fetch('data:image/jpeg;base64,' + f)).blob()), k = bmp.width / innerWidth; g.clearRect(0, 0, c.width, c.height); g.drawImage(bmp, b[0] * k, b[1] * k, b[2] * k, b[3] * k, 0, 0, c.width, c.height); bmp.close();
        const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] > 300) n++; out.push(n); } return out; }, [film.map(f => f.data), box]).catch(e => String(e));
    if (typeof lit === 'string') check('load, filmed: the frames can be read', false, lit); else { const top = lit.at(-1), on = lit.map(n => n > top * 0.4 && n < top * 3), /* the blank white page before the address loads is not the list */ first = on.indexOf(true), gone = []; for (let k = first + 1; k < on.length; k++) if (!on[k]) gone.push(Math.round((film[k].t - film[first].t) * 1000));
      check('load, filmed: enough frames to judge by', film.length >= 12 && first >= 0, `${film.length} frames` + (process.env.FILM ? ' ' + lit.join(',') : ''));
      check('load, filmed: once the list is on the screen it never leaves it', !gone.length, gone.length ? `${gone.length} frames without it, ${gone[0]} to ${gone.at(-1)} ms after it first showed` : ''); } }
  // ---- load ----
  { const S = sheets.load = await page.evaluate(() => window.__rec.samples.slice()), last = S.at(-1), bad = [];
    for (const s of S) { for (let a = 0; a < s.scale.length; a++) for (let b = a + 1; b < s.scale.length; b++) if (over(s.scale[a].b, s.scale[b].b)) { bad.push(`${s.t} ms: ${s.scale[a].s} over ${s.scale[b].s}`); a = 99; break; } }
    check('load: the figures of the depth scale never lie over one another, from the first frame', !bad.length, `${bad.length} samples, first ${bad[0] || ''}`);
    const wide = S.filter(s => s.desk && s.deskOp > 0.05 && s.desk[2] > last.desk[2] + 1.5); check('load: the list panel is never wider than its final width', !wide.length, wide.length ? `${wide[0].t} ms: ${wide[0].desk[2]} against ${last.desk[2]}` : '');
    let shown = false, gone = []; for (const s of S) { const on = s.desk && s.deskOp > 0.05 && s.desk[2] > 10; if (on) shown = true; else if (shown) gone.push(s.t); } check('load: once the list panel is shown it never drops out', !gone.length, gone.slice(0, 4).join(', '));
    const early = S.filter(s => !s.earth && s.labs.length); check('load: no figure stands on the Earth before the Earth is there', !early.length, early.length ? `${early[0].t} ms: ${early[0].labs[0].s}` : '');
    const jump = []; for (let k = 1; k < S.length; k++) for (const c of S[k].chips) { const p = S[k - 1].chips.find(x => x.id === c.id); if (p && p.o > 0.05 && c.o > 0.05 && Math.abs(p.b[0] - c.b[0]) + Math.abs(p.b[1] - c.b[1]) > 2) jump.push(`${S[k].t} ms ${c.id} ${Math.round(c.b[0] - p.b[0])},${Math.round(c.b[1] - p.b[1])}`); }
    check('load: no button under the band moves once it is shown', !jump.length, jump.slice(0, 3).join('; '));
    const lone = S.filter(s => s.dock > 0.05 && !s.painted && !s.ghost); const both = S.filter(s => s.ghost && s.painted > 1); check('load: the stand-in panel is gone once the list is drawn', !both.length, `${both.length} samples`); check('load: the band never shows without the list or its stand-in panel beside it', !lone.length, lone.length ? `${lone.length} samples, first at ${lone[0].t} ms` : '');
    if (run.mode === 'canvas') { const bare = S.filter(s => s.rows && s.state === 'ready' && s.rows.holes > 0 && !s.held); check('load: the list is never shown as an empty frame (rows without their pictures) once the feed is in', !bare.length, bare.length ? `${bare.length} samples, first at ${bare[0].t} ms with ${bare[0].rows.holes} of ${bare[0].rows.vis} rows undrawn` : ''); } }

  // ---- first focus: the buttons under the band keep their places when a row is chosen ----
  const deep = await page.evaluate(() => { const h = window.hypocentre; let b = 0; for (let i = 1; i < h.rows.length; i++) if (h.store.depth[i] > h.store.depth[b]) b = i; return b; });
  { const S = sheets.focus = await record(page, 700, () => page.evaluate(i => window.hypocentre.setCursor(i), deep)), first = S[0], moved = [];
    for (const s of S) for (const c of s.chips) { const p = first.chips.find(x => x.id === c.id); if (p.o > 0.05 && c.o > 0.05 && Math.abs(p.b[0] - c.b[0]) > 2) { moved.push(`${c.id} by ${Math.round(c.b[0] - p.b[0])} px at ${s.t} ms`); } }
    check('choosing a row: the buttons already under the band do not move', !moved.length, moved[0] || ''); }

  // ---- send to depth ----
  { const shots = [];
    const S = sheets.send = await record(page, 2600, async () => { await page.evaluate(i => window.hypocentre.pull(i), deep);
      const cell = await page.evaluate(() => { const r = document.getElementById('dockCard').getBoundingClientRect(); return { x: Math.round(r.left + 6), y: Math.round(r.top + 6), width: Math.round(Math.min(r.width - 12, 160)), height: Math.round(Math.min(r.height - 12, 30)) }; });
      for (let k = 0; k < 7; k++) { const buf = await page.screenshot({ clip: cell, type: 'png' }); shots.push(buf); } });
    { const g = await page.evaluate(() => { const ts = [...document.querySelectorAll('#scale text')].filter(t => t.style.display !== 'none' && /km$/.test(t.textContent) && t.getBoundingClientRect().width > 0).map(t => { const b = t.getBoundingClientRect(); return { s: t.textContent, l: b.left, r: b.right, ev: getComputedStyle(t).fontWeight >= 600 }; }).sort((a, b) => a.l - b.l), k = ts.findIndex(t => t.ev); return k < 0 ? null : { left: k > 0 ? ts[k].l - ts[k - 1].r : 99, right: k + 1 < ts.length ? ts[k + 1].l - ts[k].r : 99, fig: ts[k].s }; });
      { const tw = await page.evaluate(() => { const t = document.querySelector('#scale line.tk'); return t ? parseFloat(getComputedStyle(t).strokeWidth) : 0; }), wantW = run.w >= 1020 ? 3 : 2; check(`send to depth: the earthquake\'s tick is the heaviest line on the scale; ${wantW} px at this width`, tw >= wantW, `${tw} px`); }
      check('send to depth: on the scale the earthquake\'s figure stands clear of the boundary figures beside it; 11 px or more each side, so it does not read as one of a run', !!g && g.left >= 11 && g.right >= 11, g ? `${g.fig}: ${g.left.toFixed(1)} px to the left, ${g.right.toFixed(1)} px to the right` : 'no figure for the earthquake'); }
    const fly = S.filter(s => s.card && s.card.send), drop = fly.filter(s => s.card.send.k > 0.02 && s.card.send.k < 0.98), air = S.filter(s => s.card && s.card.rect && (s.card.tx < 0.98 || Math.abs(s.card.rect[0] - s.card.slot) > 1.5));
    check('send to depth: no card flies; from the moment it is sent the row is only ever at its place in the band', !air.length, air.length ? `${air.length} samples elsewhere, first at ${air[0].t} ms` : `${S.filter(s => s.card).length} samples`);
    /* three, as the film rule asks of the pixels: on the software renderer the desktop canvas draws the drop in three to five frames */ check('send to depth: the line going down to the earthquake is sampled at least three times on its way', drop.length >= 3, `${drop.length} samples on the way of ${S.length}`);
    { const turn = fly.filter(s => s.card.send.turning), seen = turn.filter(s => s.card.send.ring && s.card.send.ring.o > 0.5), moved = seen.length > 1 ? Math.hypot(seen[seen.length - 1].card.send.ring.x - seen[0].card.send.ring.x, seen[seen.length - 1].card.send.ring.y - seen[0].card.send.ring.y) : 0;
      /* Read against the line, not against the turn: on the software renderer the desktop canvas gives four or five samples of the turn, the ring comes in over its last tenth of a second, and one chain in several had no sample between the two. What is asked is that the mark is there before the line moves. */
      const on = x => x.card.send.ring && x.card.send.ring.o > 0.5, before = fly.filter(x => x.card.send.k <= 0.02 && on(x)), bare = fly.filter(x => x.card.send.k > 0.02 && x.card.send.k < 0.98 && !on(x));
      check('send to depth: the place is marked before the line drops; a ring on the ground above the earthquake is in view while the line has not yet started, and in every sample of the line going down', before.length >= 1 && !bare.length, `${turn.length} samples of the turn, ring in view in ${seen.length} of them and in ${before.length} before the line moved, missing in ${bare.length} while it went down, carried ${moved.toFixed(0)} px`); }
      { const turn = fly.filter(s => s.card.send.turning), early = turn.filter(x => x.card.send.named && !(x.card.send.ring && x.card.send.ring.o > 0)); check('send to depth: the band does not name the earthquake before the Earth shows it; while the Earth turns, the holding words are up only once the ring is in view', early.length === 0, `${turn.length} samples of the turn, words up with no mark in ${early.length}`); }
    { const early = fly.filter(s => s.card.send.k < 1 && s.scale.some(t => t.ev)); check('send to depth: its figure on the scale never shows before the line has reached the earthquake', !early.length, early.length ? `${early.length} samples, first at ${early[0].t} ms` : ''); }
    const pre = fly.filter(s => s.card.send.wipe === 0).filter(s => s.where.o > 0.05 || s.back > 0.05); check('send to depth: the line that says where it is and the close button never show before the card starts to come into the band', !pre.length, pre.length ? `${pre.length} samples, first at ${pre[0].t} ms (line ${pre[0].card.send.k}): where ${pre[0].where.o.toFixed(2)}, close ${pre[0].back.toFixed(2)}` : '');
    { const tw = (S.find(s => s.where.o > 0.5 || s.scale.some(t => t.ev)) || {}).t, tm = (S.find(s => s.ring.o > 0.05) || {}).t;
      { const M = S.filter(s => s.t >= (tm ?? 1e9)), dips = []; for (let k = 1; k < M.length; k++) if (M[k].ring.o < M[k - 1].ring.o - 0.02) dips.push(M[k].t); check('send to depth: the mark comes up once and does not go faint again', tm != null && !dips.length, dips.length ? `fainter at ${dips.slice(0, 3).join(', ')} ms` : `from ${tm} ms`); }
      check('send to depth: the band does not say where the earthquake is before its mark is coming up on the Earth', tw != null && tm != null && tm - tw <= 150, `band at ${tw} ms, mark at ${tm} ms`); }
    const gone = []; for (let k = 1; k < S.length; k++) if (S[k - 1].empty - S[k].empty > 0.7 && S[k - 1].card && S[k - 1].card.send && S[k - 1].card.send.wipe < 0.5) gone.push(S[k].t); check('send to depth: the band\'s words stay until the card has rolled in over their place; they are not cut while still in view', !gone.length, gone.length ? `cut at ${gone[0]} ms` : '');
    // what the eye sees in the cell: never a black hole
    const dark = []; for (const [k, buf] of shots.entries()) { const frac = await page.evaluate(async b64 => { const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] < 14) n++; return n / (d.length / 4); }, buf.toString('base64')); if (frac > 0.4) dark.push(`shot ${k}: ${(frac * 100).toFixed(0)}% black`); }
    check('send to depth: the card\'s place in the band is never a black hole', !dark.length, dark.join('; '));
    const pops = []; for (let k = 1; k < S.length; k++) { const a = S[k - 1], b = S[k]; for (const [n, x, y] of [['mark', a.ring.o, b.ring.o], ['depth figure', a.depthLab.o, b.depthLab.o]]) if (Math.abs(x - y) > 0.7 && b.t - a.t < 90) pops.push(`${n} ${x.toFixed(2)} to ${y.toFixed(2)} at ${b.t} ms`); }
    check('send to depth: nothing pops; the mark and its figure come up over several frames', !pops.length, pops.slice(0, 3).join('; '));
    const off = S.filter(s => s.ring.o > 0.05 && s.at && !(s.card && (s.card.send || s.card.back)) && Math.hypot(s.ring.x - s.at[0], s.ring.y - s.at[1]) > 2.5); check('send to depth: once the line has reached the earthquake the mark is on its point in every sample', !off.length, off.length ? `${off.length} samples, worst ${Math.max(...off.map(s => Math.hypot(s.ring.x - s.at[0], s.ring.y - s.at[1]))).toFixed(0)} px` : '');
    const lineDone = S.find(s => s.card && s.card.send && s.card.send.k >= 0.98) || S.find(s => s.card && !s.card.send), landed = S.find(s => s.card && !s.card.send), first = S.find(s => s.card), ck = await page.evaluate(() => ({ ...window.hypocentre.sendClock })), due = ck.land - ck.landLate, gap = due - (ck.line - ck.lineLate), whole = due - ck.t0; /* read from the page's own frame clock: a sample of the film can only say which frame it caught, and on a slow renderer frames are over 100 ms apart */
    check('send to depth: by the page\'s own clock the card is due in its place within 0.4 s of the line reaching the earthquake, and the whole send within 1.6 s', ck.land > 0 && gap <= 400 && whole <= 1600, `${Math.round(gap)} ms after the line; ${Math.round(whole)} ms in all`);
    check('send to depth: the frame that lands the card comes no later than one frame after it is due', ck.land > 0 && ck.landLate <= ck.maxDt + 1 && landed && landed.t - first.t <= whole + (ck.t0 ? 0 : 0) + 2 * ck.maxDt + 60, `${Math.round(ck.landLate)} ms late; longest frame in the send ${Math.round(ck.maxDt)} ms; seen in place ${landed ? landed.t - first.t : '?'} ms after the card was first seen`);
    const jump = []; for (let k = 1; k < S.length; k++) for (const c of S[k].chips) { const p = S[k - 1].chips.find(x => x.id === c.id); if (p.o > 0.05 && c.o > 0.05 && Math.abs(p.b[0] - c.b[0]) + Math.abs(p.b[1] - c.b[1]) > 2) jump.push(`${c.id} at ${S[k].t} ms`); } check('send to depth: no button under the band jumps', !jump.length, jump.slice(0, 3).join('; '));
    const sent = S.find(s => s.card), ready = S.find(s => s.paths); check('send to depth: the wave paths are worked out within 1.5 s, so a replay asked for straight away starts straight away', sent && ready && ready.t - sent.t < 1500, sent && ready ? `${ready.t - sent.t} ms after sending` : 'not ready by the end of the sample'); }

  // ---- replay start ----
  { const S = sheets.replay = await record(page, 2200, () => page.evaluate(i => window.hypocentre.showWave(i, 0, true), deep)), W = S.filter(s => s.wave);
    const early = W.filter(s => s.wave.t > 3 && s.wave.t < 150); check('replay: the start is sampled', early.length >= 2, `${early.length} samples in the first 150 s of the clock`);
    const none = W.filter(s => s.wave.t > 12 && s.wave.t < 600 && s.wave.nP === 0); check('replay: a P front is drawn from the first seconds of the clock, not popped in later', !none.length && early.length >= 2, none.length ? `${none.length} samples without a front, clock ${none[0].wave.t} to ${none.at(-1).wave.t} s` : '');
    const idle = W.filter(s => s.paths && /Working out/.test(s.wave.say || '')); check('replay: the caption never says the paths are being worked out once they are ready', !idle.length, idle.length ? `${idle.length} samples, first at ${idle[0].t} ms` : '');
    const first = W.find(s => s.wave.nP > 0); check('replay: the first front seen is small (it grows from the earthquake)', first && first.wave.far < 0.2, first ? `first seen at clock ${first.wave.t} s, reaching ${first.wave.far} of an Earth radius` : 'none');
    let back = []; for (let k = 1; k < W.length; k++) if (W[k].wave.t > W[k - 1].wave.t && W[k].wave.nP && W[k - 1].wave.nP && W[k].wave.far < W[k - 1].wave.far - 0.02 && W[k].wave.t < 600) back.push(W[k].wave.t); check('replay: the P front only grows over the first ten minutes of the clock', !back.length, back.slice(0, 3).join(', '));
    // truth: every kind of line drawn has its entry in the key, and the caption names only what is on the screen
    const NOUN = [[/hatch/i, 3, 'hatching'], [/dashed/i, 2, 'a dashed line'], [/band of ground/i, 4, 'a band of ground']];
    await page.evaluate(i => window.hypocentre.showWave(i, 1e9, false), deep); await settle(page); await page.waitForTimeout(300);
    const end = (await page.evaluate(() => window.__rec.samples.at(-1))).wave, mid = W.at(-1).wave, miss = [];
    for (const [when, w] of [['mid', mid], ['end', end]]) { for (const k of w.kinds) if (!w.key.includes(k)) miss.push(`${when}: line kind ${k} has no entry in the key`); for (const [re, k, n] of NOUN) if (re.test(w.say) && !w.kinds.includes(k)) miss.push(`${when}: the caption speaks of ${n}, which is not drawn`); }
    check('replay: every kind of line on the Earth is in the key, and the caption names only what is drawn at that moment', !miss.length, miss.join('; '));
    await page.evaluate(() => window.hypocentre.showWave(null)); await settle(page); }

  // ---- reset view ----
  { const S = sheets.reset = await record(page, 2600, () => page.keyboard.press('0')), last = S.at(-1);
    check('reset view: the earthquake at depth is still in view afterwards, and the band still says where it is', last.onFace && last.seen && last.ring.o > 0.5 && !/cut away|Inside the rock/.test(last.where.s), `on the face ${last.onFace}, seen ${last.seen}, mark ${last.ring.o.toFixed(2)}, band: ${last.where.s}`);
    const pops = []; for (let k = 1; k < S.length; k++) { const a = S[k - 1], b = S[k]; for (const [n, x, y] of [['mark', a.ring.o, b.ring.o], ['depth figure', a.depthLab.o, b.depthLab.o]]) if (Math.abs(x - y) > 0.7 && b.t - a.t < 90) pops.push(`${n} ${x.toFixed(2)} to ${y.toFixed(2)} at ${b.t} ms`); }
    check('reset view: the mark and its figure never pop', !pops.length, pops.slice(0, 3).join('; '));
    const off = S.filter(s => s.ring.o > 0.05 && s.at && Math.hypot(s.ring.x - s.at[0], s.ring.y - s.at[1]) > 2.5); check('reset view: whenever the mark is showing it is on its point', !off.length, `${off.length} samples`);
    const lj = []; for (let k = 1; k < S.length; k++) for (const l of S[k].labs) { if (S[k].depthLab.o > 0.02 && Math.abs(l.b[0] - S[k].depthLab.b[0]) < 1 && Math.abs(l.b[1] - S[k].depthLab.b[1]) < 1) continue; /* the depth figure travels with its mark: the next check holds it to the mark */ const p = S[k - 1].labs.find(x => x.s === l.s); if (p && p.o > 0.5 && l.o > 0.5 && S[k].t - S[k - 1].t < 90 && Math.hypot(p.b[0] - l.b[0], p.b[1] - l.b[1]) > 60) lj.push(`${l.s} ${Math.round(Math.hypot(p.b[0] - l.b[0], p.b[1] - l.b[1]))} px at ${S[k].t} ms`); }
    { const off = S.filter(s => s.ring.o > 0.3 && s.depthLab.o > 0.3).map(s => { const b = s.depthLab.b, dx = Math.max(b[0] - s.ring.x, 0, s.ring.x - b[0] - b[2]), dy = Math.max(b[1] - s.ring.y, 0, s.ring.y - b[1] - b[3]); return { t: s.t, d: Math.hypot(dx, dy) }; }), far = off.filter(o => o.d > 150);
      check('reset view: carried through the move, the depth figure never leaves its mark', off.length > 0 && !far.length, far.length ? `${Math.round(far[0].d)} px from the mark at ${far[0].t} ms` : `${off.length} samples, never more than ${Math.round(Math.max(...off.map(o => o.d)))} px away`); }
    check('reset view: no figure on the Earth jumps more than 60 px between samples while showing', !lj.length, lj.slice(0, 3).join('; ')); }

  // ---- put back ----
  { const S = sheets.back = await record(page, 1600, () => page.evaluate(i => { const h = window.hypocentre, t0 = performance.now(), H = window.__hand = [], f = () => { const any = h.pinned.size ? [...h.pinned.values()].at(-1) : null; H.push({ fx: [...document.querySelectorAll('#scale text')].filter(t => /km$/.test(t.textContent.trim()) && t.style.display !== 'none').map(t => [t.textContent.trim(), +t.getAttribute('x')]), t: performance.now() - t0, o: any ? (any.back ? any.back.o ?? 1 : 1) : 0, w: +getComputedStyle(document.getElementById('dock')).getPropertyValue('--words') || 0, on: !!(any && any.back), k: any && any.back ? any.back.k : null, ev: (() => { const e = document.querySelector('.dock-scale text.ev'); /* the earthquake's figure on the scale; its tick goes home to 0 km with the dot, which test-midway reads */ return e ? +getComputedStyle(e).opacity : 0; })(), lw: (() => { const w = document.getElementById('dockWhere'), c = w.firstElementChild; return c ? +getComputedStyle(c).opacity * +getComputedStyle(w).opacity : 0; })(), lg: [document.getElementById('dockWhere'), document.getElementById('dockCard')].some(e => { const m = getComputedStyle(e).backgroundColor.match(/\/\s*([\d.]+)\)$/), bg = getComputedStyle(e).backgroundColor; return bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent' && (!m || +m[1] > 0.5) && +getComputedStyle(e).opacity > 0.5; }) }); if (performance.now() - t0 < 900) requestAnimationFrame(f); }; requestAnimationFrame(f); (h.putBack || h.recall)(i); }, deep)); // the same call the close button, Escape and a tap on the card make; every frame drawn is noted for the hand-over in the band
    const pops = []; for (let k = 1; k < S.length; k++) { const a = S[k - 1], b = S[k]; for (const [n, x, y] of [['mark', a.ring.o, b.ring.o], ['depth figure', a.depthLab.o, b.depthLab.o]]) if (Math.abs(x - y) > 0.7 && b.t - a.t < 90) pops.push(`${n} ${x.toFixed(2)} to ${y.toFixed(2)} at ${b.t} ms`); }
    check('put back: the mark and its figure go over several frames, not in one', !pops.length, pops.slice(0, 3).join('; '));
    const up = (await page.evaluate(() => window.__hand)).filter(h => h.k != null && h.k > 0.05 && h.k < 0.95); { const span = up.length ? up[up.length - 1].t - up[0].t : 0; check('put back: the line is seen drawing back up to the ground; three or more frames drawn on the way, 60 ms or more from the first to the last', up.length >= 3 && span >= 60, `${up.length} frames over ${Math.round(span)} ms on the way up`); } /* measured in time as well as frames: four frames was a count only a quick machine could give for a climb of 0.2 s, and three frames with no time between them would not be seen; three frames a machine draws 36 to 40 ms apart are 72 to 80 ms from first to last, so a bar of 100 failed a page that had not changed */ /* counted in the page's own frames: the sampler outside the page took one picture in three on a slow machine */
    { const H = await page.evaluate(() => window.__hand); let top = 0, at = '', far = 0; for (let k = 1; k < H.length; k++) { const dt = H[k].t - H[k - 1].t; if (dt < 8 || dt > 90) continue; for (const [n, x] of H[k].fx) { const q = H[k - 1].fx.find(f => f[0] === n); if (!q) continue; const v = Math.abs(x - q[1]) / dt * 1000; far = Math.max(far, Math.abs(x - H[0].fx.find(f => f[0] === n)?.[1] || 0)); if (v > top) { top = v; at = `${n} at ${Math.round(H[k].t)} ms`; } } }
      check('put back: the scale\'s figures slide back to their places, they do not jump; none goes faster than 450 px a second between two frames', far > 4 && top <= 450, `furthest ${Math.round(far)} px; top pace ${Math.round(top)} px a second (${at})`); } /* at 30 pictures a second a figure going 800 px a second is in one place in one picture and 27 px away in the next: readers called it a jump */
    { const air = S.filter(s => s.card && s.card.rect && Math.abs(s.card.rect[0] - s.card.slot) > 1.5); check('put back: the card leaves by rolling down out of the band; it never travels over the list', !air.length, air.length ? `${air.length} samples away from the band` : ''); }


    { const H = (await page.evaluate(() => window.__hand)).filter(h => h.on).slice(1) /* the first frame noted is drawn before the move's first step has set its values */, both = H.filter(h => h.o > 0.2 && h.w > 0.2), none = H.filter(h => h.o < 0.1 && h.w < 0.1);
      { const apart = H.filter(h => Math.abs(h.lw - h.o) > 0.2), bare = H.filter(h => !h.lg);
        check('put back: the card\'s lower line dims and goes with the card; in no frame drawn is it more than a fifth of its light away from the card\'s', H.length > 8 && !apart.length, apart.length ? `${apart.length} of ${H.length} frames; line ${apart[0].lw.toFixed(2)} with card ${apart[0].o.toFixed(2)} at ${Math.round(apart[0].t)} ms` : `together in ${H.length} frames`);
        /* How many frames must have been watched for these four: more than 8. This machine draws the canvas at about 36 ms a frame, so a 460 ms put back is 11 to 14 frames while it is also being filmed; the old floor of 12 sat inside that spread and failed on the count alone. */
        { const on = (await page.evaluate(() => window.__hand)).filter(h => h.on), soon = on.filter((h, k) => k && (h.t - on[0].t <= 40 || k === 1)); check('put back: the card answers the key at once; it has given up some of its light within 40 ms, or by the second frame drawn if frames are further apart than that', soon.length > 0 && soon.some(h => h.o < 0.97), `${soon.map(h => `${Math.round(h.t - on[0].t)} ms: ${h.o.toFixed(2)}`).join(', ')}`); }
        { let gap = 0; for (let k = 1; k < H.length; k++) gap = Math.max(gap, H[k].t - H[k - 1].t); check('put back: no stall; no two frames watched are more than 66 ms apart', H.length > 8 && gap <= 66, `longest gap ${Math.round(gap)} ms in ${H.length} frames`); } /* the count above depends on the machine; this does not */
        { const lone = H.filter(h => h.on && h.t > 110 && h.ev > 0.1);
          check('put back: the earthquake\'s figure on the scale is withdrawn first, before its tick goes home; none of it is left 110 ms after the key', H.length > 8 && !lone.length, lone.length ? `${lone.length} of ${H.length} frames; figure ${lone[0].ev.toFixed(2)} with card ${lone[0].o.toFixed(2)} at ${Math.round(lone[0].t)} ms` : `gone in time in ${H.length} frames`); }
        check('put back: the lower line\'s place never loses its ground while the card goes', H.length > 8 && !bare.length, bare.length ? `${bare.length} of ${H.length} frames without ground, first at ${Math.round(bare[0].t)} ms` : `ground in ${H.length} frames`); }
      check('put back: the card\'s words and the band\'s own words are never both readable; in no frame drawn are both above a fifth of their light', H.length > 8 && !both.length, both.length ? `${both.length} of ${H.length} frames; card ${both[0].o.toFixed(2)} with band words ${both[0].w.toFixed(2)} at ${Math.round(both[0].t)} ms` : `never together in ${H.length} frames`); }
    const last = S.at(-1); check('put back: afterwards the band has its words again and nothing of the card is left', last.empty > 0.9 && !last.card && last.ring.o < 0.05, `prompt ${last.empty.toFixed(2)}, card ${!!last.card}, mark ${last.ring.o.toFixed(2)}`); }

  // ---- the list while it scrolls (canvas mode draws rows from pictures of them: none may be missing) ----
  if (run.mode === 'canvas') { if (phone) { await page.evaluate(() => window.hypocentre.setSheet(true)); await settle(page); await page.waitForTimeout(300); }
    const S = sheets.scroll = await record(page, 1500, () => page.evaluate(() => { const sc = document.querySelector('.scroller'); let n = 0; const go = () => { sc.scrollTop += 46; if (++n < 60) requestAnimationFrame(go); }; requestAnimationFrame(go); }));
    const R = S.filter(s => s.rows), holes = R.filter(s => s.rows.holes > 0); check('scrolling the list: every row in view is drawn in every sampled frame', R.length > 5 && !holes.length, R.length ? `${holes.length} of ${R.length} samples with missing rows, worst ${Math.max(0, ...holes.map(s => s.rows.holes))} of ${R[0].rows.vis}` : 'the page does not report its row pictures'); }

  if (process.env.SHEETS) { mkdirSync(process.env.SHEETS, { recursive: true }); writeFileSync(`${process.env.SHEETS}/${run.mode}${run.w}.json`, JSON.stringify(sheets)); }
  await ctx.close();
}
await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} [${r.label}] ${r.name}${r.detail ? ' :: ' + r.detail : ''}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
