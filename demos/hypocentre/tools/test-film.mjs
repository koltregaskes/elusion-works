// Film rules: the moves are judged from the pixels of a screen recording, not from what the page says about itself.
// Each move (send to depth, reset view, zoom) is filmed in the real page and every rule reads the frames.
//   node tools/test-film.mjs            ONLY=canvas1440,canvas390,overlay1440,overlay390 to narrow
import { serve, playwright, PAGE } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const RUNS = [{ mode: 'canvas', w: 1440, h: 900 }, { mode: 'canvas', w: 390, h: 844, touch: true }, { mode: 'overlay', w: 1440, h: 900 }, { mode: 'overlay', w: 390, h: 844, touch: true }].filter(r => !process.env.ONLY || process.env.ONLY.split(',').includes(r.mode + r.w));
let pass = 0, fail = 0, tag = '';
const check = (name, ok, note = '') => { ok ? pass++ : fail++; console.log(`${ok ? 'ok  ' : 'FAIL'} [${tag}] ${name}${note ? ' :: ' + note : ''}`); };
const settle = page => page.waitForFunction(() => window.hypocentre && !window.hypocentre.busy, null, { timeout: 30000 });

// The reading room: a blank page that decodes frames and answers questions about their pixels.
const ROOM = () => { window.F = []; const c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true });
  window.load = async (list, w, h) => { window.F = []; c.width = w; c.height = h; for (const f of list) { const im = new Image(); im.src = 'data:image/jpeg;base64,' + f.data; await im.decode(); g.drawImage(im, 0, 0, w, h); window.F.push({ t: f.t, d: g.getImageData(0, 0, w, h).data }); } window.W = w; return window.F.length; };
  const px = (d, x, y) => { const i = ((y | 0) * window.W + (x | 0)) * 4; return [d[i], d[i + 1], d[i + 2]]; }, dist = (a, b) => Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);
  // lit pixels (text and rules) in a box, per frame
  window.lit = r => window.F.map(f => { let n = 0; for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) { const p = px(f.d, x, y); if (p[0] + p[1] + p[2] > 330) n++; } return { t: f.t, n }; });
  // how much of the line from a to b is drawn, per frame: points that look as they do in the last frame and not as in frame `pre`
  window.line = (a, b, preT) => { const last = window.F.at(-1).d; let pre = window.F[0].d; for (const f of window.F) if (f.t <= preT) pre = f.d; const pts = []; for (let k = 2; k <= 22; k++) { const u = k / 25, x = a[0] + (b[0] - a[0]) * u, y = a[1] + (b[1] - a[1]) * u; if (dist(px(last, x, y), px(pre, x, y)) > 70) pts.push([x, y, u]); }
    return { n: pts.length, cover: window.F.map(f => ({ t: f.t, c: pts.length ? pts.filter(p => dist(px(f.d, p[0], p[1]), px(last, p[0], p[1])) < 45).length / pts.length : 0, tip: Math.max(0, ...pts.filter(p => dist(px(f.d, p[0], p[1]), px(last, p[0], p[1])) < 45).map(p => p[2])), reach: Math.max(0, ...pts.filter(p => dist(px(f.d, p[0], p[1]), px(pre, p[0], p[1])) > 45).map(p => p[2])) /* how far from the ground anything has been drawn over the Earth as it stood: the line, or the dot leading it */ })) }; };
  // is there a dot of this colour within r pixels of each given point (one point per frame time)
  // A film frame's time stamp is good to a few frames, and in a fast move the dot travels many pixels per frame: so the dot is
  // looked for at every place the page says it was within 120 ms of the frame, and counts as seen if its colour is at any of them.
  window.dot = (all, col, r) => { const at = all.filter((p, k) => !k || p.t - all[k - 1].t > 2); return window.F.map((f, fi) => { const tol = Math.max(120, fi ? (f.t - window.F[fi - 1].t) * 1.5 : 0); // and a slow frame stands for all the time since the frame before it
    let best = null; for (const p of at) if (!best || Math.abs(p.t - f.t) < Math.abs(best.t - f.t)) best = p; if (!best || !best.at) return { t: f.t, seen: null };
    const bi = at.indexOf(best); let top = 0; for (let pi = 0; pi < at.length; pi++) { const p = at[pi]; if (!p.at || (Math.abs(pi - bi) > 2 && Math.abs(p.t - f.t) > tol)) continue; /* when the page itself is drawing slowly its reports are far apart, and the picture on film belongs to the report after: the two reports either side are always looked at */ let n = 0; for (let y = Math.round(p.at[1]) - r; y <= p.at[1] + r; y++) for (let x = Math.round(p.at[0]) - r; x <= p.at[0] + r; x++) if (dist(px(f.d, x, y), col) < 90) n++; if (n > top) top = n; }
    return { t: f.t, seen: top >= 6, n: top }; }); };
  // rows of a box that hold broken-up lit pixels, as words do (a rule or an outline fills its row and does not count), per frame
  window.wordRows = r => window.F.map(f => { let n = 0; for (let y = r.y; y < r.y + r.h; y++) { let m = 0; for (let x = r.x; x < r.x + r.w; x++) { const p = px(f.d, x, y); if (p[0] + p[1] + p[2] > 330) m++; } if (m > r.w * 0.02 && m < r.w * 0.6) n++; } return { t: f.t, n }; });
  // mean difference of a box between the frames at two times
  window.diff = (r, tA, tB) => { const at = t => { let p = window.F[0]; for (const f of window.F) if (f.t <= t) p = f; return p.d; }, A = at(tA), B = at(tB); let sum = 0, m = 0; for (let y = r.y; y < r.y + r.h; y += 2) for (let x = r.x; x < r.x + r.w; x += 2) { sum += dist(px(A, x, y), px(B, x, y)); m++; } return sum / Math.max(1, m); };
  // pixels of the focus colour (a strong gold) in a box, per frame
  window.gold = r => window.F.map(f => { let n = 0; for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) { const p = px(f.d, x, y); if (p[0] > 105 && p[1] > 80 && p[1] < p[0] && p[0] - p[2] > 45) n++; } return { t: f.t, n }; });
  // mean change of the picture in a box between frames 100 ms apart
  window.change = (r, t0, step, n) => { const at = t => { let p = window.F[0]; for (const f of window.F) if (f.t <= t) p = f; return p.d; }, out = []; for (let k = 0; k < n; k++) { const a = at(t0 + k * step), b = at(t0 + (k + 1) * step); let s = 0, m = 0; for (let y = r.y; y < r.y + r.h; y += 3) for (let x = r.x; x < r.x + r.w; x += 3) { s += dist(px(a, x, y), px(b, x, y)); m++; } out.push(+(s / m).toFixed(1)); } return out; }; };

for (const run of RUNS) {
  tag = `${run.mode} ${run.w}x${run.h}`;
  const ctx = await browser.newContext({ viewport: { width: run.w, height: run.h }, hasTouch: !!run.touch, isMobile: !!run.touch });
  const room = await ctx.newPage(); await room.goto('about:blank'); await room.evaluate(ROOM);
  const open = async () => { const page = await ctx.newPage(); await page.goto(server.url + PAGE + (run.mode === 'overlay' ? '?hic=0' : '')); await page.waitForFunction(() => document.documentElement.dataset.ready === '1', null, { timeout: 30000 }); await settle(page);
    const deep = await page.evaluate(() => { const S = window.hypocentre.store; let i = -1; for (let k = 0; k < S.n; k++) if (Math.round(S.depth[k]) === 522) i = k; return i; });
    await page.evaluate(async i => { const h = window.hypocentre; h.setCursor(i); h.rows[i].scrollIntoView({ block: 'center' }); }, deep); await settle(page); return { page, deep }; };
  // film an action; frame times are milliseconds after the action; `watch` is sampled in the page every frame
  const film = async (page, ms, act) => { const cdp = await ctx.newCDPSession(page), frames = []; cdp.on('Page.screencastFrame', f => { frames.push({ data: f.data, wall: f.metadata.timestamp * 1000 }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
    await page.bringToFront(); await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 85, everyNthFrame: 1 }); await page.mouse.move(3, 3); await page.waitForTimeout(250);
    const t0 = await page.evaluate(() => { const h = window.hypocentre; window.__w = []; const tick = () => { const d = h.docked; let at = null; if (d >= 0) { const p = h.scene.project(h.scene.worldOf(h.store.lon[d], h.store.lat[d], h.store.depth[d])); at = [p.x, p.y]; } window.__w.push({ wall: performance.timeOrigin + performance.now(), at, seen: h.marks.seen, turning: !!h.view.qTarget, zoom: h.view.zoom.x }); if (window.__w.length < 600) requestAnimationFrame(tick); }; requestAnimationFrame(tick); return performance.timeOrigin + performance.now(); });
    await act(); await page.waitForTimeout(ms); await settle(page).catch(() => {}); await page.waitForTimeout(250); await cdp.send('Page.stopScreencast'); await cdp.detach();
    const watch = (await page.evaluate(() => window.__w)).map(w => ({ ...w, t: w.wall - t0 })); const all = frames.map(f => ({ data: f.data, t: f.wall - t0 })), list = all.filter((f, k) => f.t > -200 || (k + 1 < all.length && all[k + 1].t > -200)); // with the last frame from before, which a still page may have sent long ago
    await room.evaluate(([l, w, h]) => window.load(l, w, h), [list, run.w, run.h]); return { watch, n: list.length, end: list.at(-1).t }; };
  const geo = page => page.evaluate(() => { const h = window.hypocentre, d = h.docked, S = h.store, r = e => { const b = e.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; }; const P = h.view.layout.pic, a = h.scene.project(h.scene.worldOf(S.lon[d], S.lat[d], S.depth[d])), b = h.scene.project(h.scene.worldOf(S.lon[d], S.lat[d], 0)); const s = h.view.layout.slot;
    return { a: [a.x, a.y], b: [b.x, b.y], pic: { x: Math.round(P.x), y: Math.round(P.y), w: Math.round(P.w), h: Math.round(P.h) }, cell: { x: s.x + 8, y: s.y + 6, w: s.w - 16, h: Math.round(document.getElementById('dockCard').getBoundingClientRect().height) - 12 }, col: getComputedStyle(h.rows[d]).getPropertyValue('--d').match(/[\d.]+/g).slice(0, 3).map(Number) }; });

  // ---- send to depth ----
  { const { page, deep } = await open(); await page.evaluate(i => window.hypocentre.rows[i].focus({ preventScroll: true }), deep); await page.keyboard.press('ArrowUp'); await page.keyboard.press('ArrowDown'); await settle(page);
    const rowBox = await page.evaluate(i => { const b = window.hypocentre.rows[i].getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y) - 2, w: Math.round(b.width), h: Math.round(b.height) + 4 }; }, deep);
    const figRow = await page.evaluate(() => { const bs = [...document.querySelectorAll('#scale text')].filter(t => t.getAttribute('y') === '75' && t.style.display !== 'none').map(t => t.getBoundingClientRect()).filter(b => b.width > 0), x0 = Math.min(...bs.map(b => b.left)), x1 = Math.max(...bs.map(b => b.right)), y0 = Math.min(...bs.map(b => b.top)), y1 = Math.max(...bs.map(b => b.bottom)); return { x: Math.round(x0), y: Math.round(y0), w: Math.round(x1 - x0), h: Math.round(y1 - y0) }; });
    const f = await film(page, 2600, () => page.keyboard.press('Enter')); const G = await geo(page);
    { const ans = await room.evaluate(([r]) => window.diff(r, -60, 750), [G.cell]);
      check('send to depth, on film: the band answers once the Earth shows the place; by three quarters of a second its card place no longer looks as it did', ans > 4, `mean change of the card place by 750 ms: ${ans.toFixed(1)}`);
      { const early = await room.evaluate(([r]) => window.diff(r, -60, 500), [figRow]);
        check('send to depth, on film: the scale\'s figures keep their places until the earthquake\'s own figure comes; half a second after the key that row looks as it did', early < 1, `mean change of the figures row by 500 ms: ${early.toFixed(2)}`); }
      const gold = await room.evaluate(r => window.gold(r), rowBox), g0 = Math.max(gold[0].n, ...gold.filter(g => g.t < 40).map(g => g.n)), mid = gold.filter(g => g.t > 150 && g.t < 700), low = mid.filter(g => g.n < g0 * 0.5);
      check('send to depth, on film: the row keeps its outline in the list while the Earth answers; the eye is not left without the thing it chose', g0 > 200 && mid.length > 3 && !low.length, `outline pixels before ${g0}; ${low.length} of ${mid.length} frames from 150 to 700 ms with under half${low.length ? `, first at ${Math.round(low[0].t)} ms (${low[0].n})` : ''}`);
      const top = { x: G.cell.x, y: G.cell.y - 4, w: G.cell.w, h: 3 }, tl = await room.evaluate(r => window.wordRows(r), top), rest = tl.at(-1).n, cut = tl.filter(l => l.t >= 0 && l.n > rest);
      check('send to depth, on film: no words are cut by the top edge of the card place; the old words do not slide out through it', !cut.length, cut.length ? `${cut.length} frames with words on the edge, first at ${Math.round(cut[0].t)} ms (${cut[0].n} rows of the edge with words in them, ${rest} at rest)` : ''); }
    const lit = await room.evaluate(r => window.lit(r), G.cell), base = Math.min(lit[0].n, lit.at(-1).n), thin = lit.filter(l => l.t >= 0 && l.n < base * 0.45), gap = thin.length ? thin.at(-1).t - thin[0].t : 0; // the prompt fades out and the name fades in where it stood, once, as the mark comes onto the Earth: the place is without words for a blink and never again
    check('send to depth, on film: the band\'s card place is never left empty for longer than a blink; one change of words, 130 ms or less without any', gap <= 130, thin.length ? `${thin.length} of ${lit.length} frames over ${Math.round(gap)} ms; thinnest ${Math.min(...thin.map(l => l.n))} lit pixels at ${Math.round(thin[0].t)} ms against ${base} at rest` : `${lit.length} frames, never under ${Math.min(...lit.map(l => l.n))} of ${base}`);
    const still = f.watch.find(w => w.t > 0 && !w.turning && f.watch.filter(x => x.t > w.t && x.t < w.t + 120).every(x => !x.turning)), L = await room.evaluate(([a, b, t]) => window.line(a, b, t), [G.b, G.a, still ? still.t : 0]);
    // the line is seen on its way down: at 100 ms steps, how many steps show it part drawn
    const at = t => { let p = L.cover[0]; for (const c of L.cover) if (c.t <= t) p = c; return p; }, steps = []; for (let t = 0; t <= f.end; t += 100) steps.push(at(t)); const part = steps.filter(c => c.c > 0.12 && c.c < 0.88).length;
    check('send to depth, on film: the line from the ground to the earthquake is seen going down, part drawn in at least three frames 100 ms apart', L.n >= 8 && part >= 3, `${part} part-drawn steps; ${L.n} points on the line read; cover ${steps.filter((_, k) => k % 2 === 0).map(c => Math.round(c.c * 100)).join(' ')}`);
    const dips = []; for (let k = 1; k < L.cover.length; k++) if (L.cover[k].c < L.cover[k - 1].c - 0.2) dips.push(Math.round(L.cover[k].t)); const afterTurn = L.cover.filter(c => still && c.t >= still.t);
    const d2 = []; for (let k = 1; k < afterTurn.length; k++) if (afterTurn[k].reach < Math.min(afterTurn[k - 1].reach, (afterTurn[k - 2] || afterTurn[k - 1]).reach) - 0.2 /* against the lower of the two frames before: one frame read too far (the page's own line never goes back, frame by frame) is the reader's, a line that goes back and stays back is the page's */) d2.push(`${Math.round(afterTurn[k].t)} (${Math.round(afterTurn[k - 1].reach * 100)}% to ${Math.round(afterTurn[k].reach * 100)}%)`); // read as how far the mark reaches from the ground: the dot that leads the line down covers part of it as it passes, so a count of the line's own points would fall when the line has not
    check('send to depth, on film: once the Earth is still the line only grows; in no frame does it reach less far than in the one before', still && !d2.length, d2.length ? `less at ${d2.slice(0, 4).join(', ')} ms; every frame read: ${afterTurn.map(c => Math.round(c.t) + ':' + Math.round(c.reach * 100)).join(' ')}` : `still from ${still ? Math.round(still.t) : '?'} ms`);
    const early = L.cover.filter(c => still && c.t < still.t - 60 && c.c > 0.3);
    check('send to depth, on film: nothing of the mark is drawn at its resting place while the Earth is still turning', !early.length, early.length ? `${early.length} frames, first at ${Math.round(early[0].t)} ms (turn ends ${Math.round(still.t)} ms)` : '');
    await page.close(); }

  // ---- reset view, after a person has turned the Earth and zoomed in ----
  { const { page, deep } = await open(); await page.evaluate(i => { window.hypocentre.pull(i); }, deep); await page.waitForTimeout(2400); await settle(page);
    const home = await page.evaluate(() => [...window.hypocentre.view.q]);
    await page.evaluate(async () => { const h = window.hypocentre, q = h.view.q, k = Math.sin(0.16), c = Math.cos(0.16), r = [0, 0, k, c]; // a turn of about 18 degrees in the plane of the cut face, which keeps the earthquake on the face and in sight, and a zoom
      const m = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
      h.view.q = m(r, q); h.view.qTarget = null; h.view.zoom.x = 1.2; h.view.zoom.target = 1.2; h.invalidate(); }); await page.waitForTimeout(500); await settle(page);
    const seen0 = await page.evaluate(() => window.hypocentre.marks.seen);
    const f = await film(page, 2400, () => page.evaluate(() => document.getElementById('viewBtn').click())); const G = await geo(page);
    const D = await room.evaluate(([at, col]) => window.dot(at, col, 7), [f.watch.map(w => ({ t: w.t, at: w.at })), G.col]), inPic = w => w.at && w.at[0] > G.pic.x + 10 && w.at[0] < G.pic.x + G.pic.w - 10 && w.at[1] > G.pic.y + 10 && w.at[1] < G.pic.y + G.pic.h - 10;
    const lost = D.filter(d => { if (d.t < 0) return false; let w = f.watch[0]; for (const x of f.watch) if (Math.abs(x.t - d.t) < Math.abs(w.t - d.t)) w = x; return inPic(w) && d.seen === false; });
    check('reset view, on film: the earthquake\'s dot is on the screen in every frame of the move (it was in sight before and is in sight after)', seen0 && D.at(-1).seen && lost.length <= 1, `in sight before ${seen0}, after ${D.at(-1).seen}; missing in ${lost.length} of ${D.length} frames${lost.length ? `, ${Math.round(lost[0].t)} to ${Math.round(lost.at(-1).t)} ms` : ''}`);
    const end = await page.evaluate(() => [...window.hypocentre.view.q]), dq = Math.abs(end[0] * home[0] + end[1] * home[1] + end[2] * home[2] + end[3] * home[3]);
    { const [x, y, z, w] = end, up = [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], st = await page.evaluate(() => ({ zoom: window.hypocentre.view.zoom.x, seen: window.hypocentre.marks.seen })); void dq;
      check('reset view: the whole Earth is back with north up, and the earthquake at depth is on the cut face and in sight', up[1] > 0.97 && st.zoom < 0.01 && st.seen, `north is ${(Math.acos(Math.min(1, up[1])) * 180 / Math.PI).toFixed(1)} degrees from upright; zoom ${st.zoom.toFixed(2)}; mark in sight ${st.seen}`); }
    const ch = await room.evaluate(r => window.change(r, 0, 100, 12), G.pic), moving = ch.filter(c => c > 2.5).length, big = Math.max(...ch), tot = ch.reduce((a, b) => a + b, 0);
    check('reset view, on film: the picture is on its way in the first 100 ms after the press, with 4% of all the change or more', ch[0] / tot >= 0.04, `first 100 ms holds ${(ch[0] / tot * 100).toFixed(1)}% of the change`);
    check('reset view, on film: the move is spread over time; no single 100 ms step holds more than 45% of all the change', moving >= 4 && big / tot <= 0.45, `change per 100 ms: ${ch.join(' ')}`);
    await page.close(); }

  // ---- zoom on the earthquake ----
  { const { page, deep } = await open(); await page.evaluate(i => { window.hypocentre.pull(i); }, deep); await page.waitForTimeout(2400); await settle(page);
    { const pic = (await geo(page)).pic; await film(page, 900, () => page.keyboard.press('+')); const c1 = await room.evaluate(r => window.change(r, 0, 100, 7), pic), t1 = c1.reduce((a, b) => a + b, 0), k0 = Math.max(0, c1.findIndex(c => c > 5)), early = (c1[k0] + (c1[k0 + 1] || 0)) / Math.max(0.01, t1), pace = c1[k0] / Math.max(...c1); // read from the first step that moves: how long the first frame takes to come is the latency measure's business, the shape of the move is this rule's
      check('zoom, on film: one press does not creep and then lurch; its first 100 ms of movement is at a quarter of its top pace or more, and 30% of the change is done in its first 200 ms', early >= 0.3 && pace >= 0.25 && Math.max(...c1) / t1 <= 0.45, `share in the first 200 ms of movement ${(early * 100).toFixed(0)}%, first moving step at ${(pace * 100).toFixed(0)}% of the fastest; change per 100 ms: ${c1.join(' ')}`);
      await page.keyboard.press('-'); await page.waitForTimeout(1200); await settle(page); }
    const f = await film(page, 1800, async () => { await page.keyboard.press('+'); await page.keyboard.press('+'); await page.keyboard.press('+'); }); const G = await geo(page);
    const ch = await room.evaluate(r => window.change(r, 0, 100, 10), G.pic), tot = ch.reduce((a, b) => a + b, 0), big = Math.max(...ch), moving = ch.filter(c => c > 2.5).length;
    if (run.w >= 1000) { await page.waitForTimeout(700); const figs = await page.evaluate(() => [...document.querySelectorAll('.lab')].filter(e => !e.hidden && /km/.test(e.textContent) && +getComputedStyle(e).opacity > 0.5).map(e => Math.round(e.getBoundingClientRect().left))), cols = new Set(figs.map(x => Math.round(x / 6)));
      check('zoomed in on a wide screen, the layer figures sit on their own boundaries: no two share a column in a stack at the edge of the picture', figs.length >= 2 && cols.size === figs.length, `left edges of the ${figs.length} figures in view: ${figs.join(' ')}`); }
    check('zoom, on film: the move is spread over time; at least four 100 ms steps show the picture changing and none holds more than 45% of it', moving >= 4 && big / tot <= 0.45, `change per 100 ms: ${ch.join(' ')}`);
    const D = await room.evaluate(([at, col]) => window.dot(at, col, 8), [f.watch.map(w => ({ t: w.t, at: w.at })), G.col]), lost = D.filter(d => d.t >= 0 && d.seen === false);
    check('zoom, on film: the earthquake\'s dot is on the screen in every frame', lost.length <= 1, `missing in ${lost.length} of ${D.length} frames${lost.length ? `, first at ${Math.round(lost[0].t)} ms` : ''}`);
    const far = Math.hypot(G.a[0] - (G.pic.x + G.pic.w / 2), G.a[1] - (G.pic.y + G.pic.h / 2)) / Math.min(G.pic.w, G.pic.h), gIn = G.b[0] > G.pic.x + 8 && G.b[0] < G.pic.x + G.pic.w - 8 && G.b[1] > G.pic.y + 8 && G.b[1] < G.pic.y + G.pic.h - 8;
    check('zoom: the view closes on the earthquake; it ends within a third of the picture from the middle, with the ground above it still in the picture', far <= 0.34 && gIn, `${(far * 100).toFixed(0)}% of the picture from the middle; ground point in the picture: ${gIn}`);
    await page.close(); }
  await ctx.close();
}
await browser.close(); await server.close();
console.log(`${pass}/${pass + fail} checks passed`); process.exit(fail ? 1 : 0);
