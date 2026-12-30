// One clock per move: the rules are read from the pixels of a screen recording of the real page.
// Each move (send to depth, put back, reset view, zoom) is filmed, and for each named region of the screen:
//   (a) it shows changed pixels within 50 ms of the key, or by the second frame after the first one the page paints
//       (words drawn inside the canvas are redrawn by the browser a frame or two after they are restyled)
//   (b) it does not change after the frame in which the move comes to rest (the same two frames allowed); the one
//       exception is named and timed in the output; the film trails the page, so rest is taken as the page's own rest
//       plus the delay of the film's first frame after the key, plus 150 ms; (c) and (d) are read from the first change to that rest, without the 150 ms: the full-size picture of the Earth, where the renderer finishes it late
//   (c) no step of its change is more than twice its mean step: no lunge and no pop (steps of 100 ms, or of four
//       frames where the film's frames come further apart than 25 ms)
//   (d) between its first and its last change it is never idle for more than 100 ms
// The page is asked one thing only, when the move came to rest. Everything else is pixels.
//   node tools/test-clock.mjs      ONLY=canvas1440,canvas390,overlay1440,overlay390   MOVES=send,back,reset,zoom
import { serve, playwright, PAGE } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const RUNS = [{ mode: 'canvas', w: 1440, h: 900 }, { mode: 'canvas', w: 390, h: 844, touch: true }, { mode: 'overlay', w: 1440, h: 900 }, { mode: 'overlay', w: 390, h: 844, touch: true }].filter(r => !process.env.ONLY || process.env.ONLY.split(',').includes(r.mode + r.w));
const MOVES = (process.env.MOVES || 'send,back,reset,zoom').split(',');
let pass = 0, fail = 0, tag = '';
const check = (name, ok, note = '') => { ok ? pass++ : fail++; console.log(`${ok ? 'ok  ' : 'FAIL'} [${tag}] ${name}${note ? ' :: ' + note : ''}`); };
const settle = page => page.waitForFunction(() => window.hypocentre && !window.hypocentre.busy, null, { timeout: 30000 });

// The reading room: a blank page that decodes the frames and measures change inside a box.
const ROOM = () => { window.F = []; const c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true });
  window.load = async (list, w, h) => { window.F = []; c.width = w; c.height = h; for (const f of list) { const im = new Image(); im.src = 'data:image/jpeg;base64,' + f.data; await im.decode(); g.drawImage(im, 0, 0, w, h); window.F.push({ t: f.t, d: g.getImageData(0, 0, w, h).data }); } window.W = w; return window.F.length; };
  const diff = (a, b, r, st) => { let n = 0, s = 0, m = 0; for (let y = r.y; y < r.y + r.h; y += st) for (let x = r.x; x < r.x + r.w; x += st) { const i = (y * window.W + x) * 4, d = Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]); m++; if (d > 30) { n++; s += d; } } return { n, s: s / m }; };
  // for a box: the time of every frame in which it changed from the frame before, and its change over fixed steps of time
  window.region = (r, step, tEnd, tRest) => { const st = r.w * r.h > 60000 ? 2 : 1, need = Math.max(3, Math.round(r.w * r.h / (st * st) * 0.00012)), ch = [];
    for (let k = 1; k < window.F.length; k++) { const d = diff(window.F[k - 1].d, window.F[k].d, r, st); if (d.n >= need && window.F[k].t > 0) ch.push({ t: Math.round(window.F[k].t), n: d.n }); }
    // a slow fade moves too little from one frame to the next to count: for idleness each frame is also read against the one 50 ms before it
    const act = []; for (let k = 1; k < window.F.length; k++) { if (window.F[k].t <= 0) continue; let j = k - 1; while (j > 0 && window.F[k].t - window.F[j].t < 50) j--; if (diff(window.F[j].d, window.F[k].d, r, st).n >= need) act.push(Math.round(window.F[k].t)); }
    const late = ch.filter(c => c.t > tEnd).map(c => c.t); ch.splice(0, ch.length, ...ch.filter(c => c.t <= tEnd)); if (!ch.length) return { ch, steps: [], late, act };
    const at = t => { let p = window.F[0]; for (const f of window.F) if (f.t <= t) p = f; return p.d; }, before = Math.max(0, ...window.F.filter(f => f.t < ch[0].t).map(f => f.t)) /* the frame the first change came from: the wait for the film's first frame is not part of the move */, t0 = Math.max(0, before), t1 = Math.min(tRest, ch.at(-1).t), steps = [];
    for (let t = t0; t + step / 2 < t1; t += step) steps.push(+diff(at(t), at(Math.min(t1, t + step)), r, st).s.toFixed(2));
    return { ch, steps, late, act }; };
  window.where = (r, ts) => ts.map(tt => { let k = window.F.findIndex(f => Math.round(f.t) === tt); if (k < 1) return null; const a = window.F[k - 1].d, b = window.F[k].d; let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1, n = 0; for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) { const i = (y * window.W + x) * 4; if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 30) { n++; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); } } return `${tt} ms: ${n} px in ${x0},${y0} to ${x1},${y1}`; });
  window.anyChange = () => { for (let k = 1; k < window.F.length; k++) if (window.F[k].t > 0) return Math.round(window.F[k].t); return -1; };
  window.gaps = () => { const g = []; for (let k = 1; k < window.F.length; k++) if (window.F[k - 1].t > 0) g.push(window.F[k].t - window.F[k - 1].t); g.sort((a, b) => a - b); return g.length ? g[g.length >> 1] : 16; }; };

for (const run of RUNS) {
  tag = `${run.mode} ${run.w}x${run.h}`;
  const ctx = await browser.newContext({ viewport: { width: run.w, height: run.h }, hasTouch: !!run.touch, isMobile: !!run.touch });
  const room = await ctx.newPage(); await room.goto('about:blank'); await room.evaluate(ROOM);
  const open = async () => { const page = await ctx.newPage(); await page.goto(server.url + PAGE + (run.mode === 'overlay' ? '?hic=0' : '')); await page.waitForFunction(() => document.documentElement.dataset.ready === '1', null, { timeout: 30000 }); await settle(page);
    const deep = await page.evaluate(() => { const S = window.hypocentre.store; let i = -1; for (let k = 0; k < S.n; k++) if (Math.round(S.depth[k]) === 522) i = k; return i; });
    await page.evaluate(i => { const h = window.hypocentre; h.setCursor(i); h.rows[i].scrollIntoView({ block: 'center' }); h.rows[i].focus({ preventScroll: true }); }, deep); await page.keyboard.press('ArrowUp'); await page.keyboard.press('ArrowDown'); await settle(page); return { page, deep }; };
  const boxes = (page, deep) => page.evaluate(i => { const h = window.hypocentre, r = e => { const b = e.getBoundingClientRect(); return { x: Math.max(0, Math.round(b.x)), y: Math.max(0, Math.round(b.y)), w: Math.round(b.width), h: Math.round(b.height) }; }, P = h.view.layout.pic;
    return { picture: { x: Math.round(P.x) + 2, y: Math.round(P.y) + 2, w: Math.round(P.w) - 4, h: Math.round(P.h) - 4 }, card: r(document.getElementById('dockCard')), scale: r(document.getElementById('dockScale')), row: r(h.rows[i]) }; }, deep);
  // film an action; frame times are milliseconds after the action; the page is asked only when it came to rest
  const film = async (page, ms, act) => { const cdp = await ctx.newCDPSession(page), frames = []; cdp.on('Page.screencastFrame', f => { frames.push({ data: f.data, wall: f.metadata.timestamp * 1000 }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
    await page.bringToFront(); await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 85, everyNthFrame: 1 }); await page.mouse.move(3, 3); await page.waitForTimeout(300);
    const t0 = await page.evaluate(() => { const h = window.hypocentre; window.__w = []; const tick = () => { const moving = !!h.view.qTarget || !h.view.zoom.settled || [...h.pinned.values()].some(p => p.send || p.back); window.__w.push([performance.timeOrigin + performance.now(), moving, !!h.busy]); if (window.__w.length < 900) requestAnimationFrame(tick); }; requestAnimationFrame(tick); return performance.timeOrigin + performance.now(); });
    await act(); await page.waitForTimeout(ms); await settle(page).catch(() => {}); await page.waitForTimeout(400); await cdp.send('Page.stopScreencast'); await cdp.detach();
    const w = await page.evaluate(() => window.__w); let rest = 0, seen = false; for (let k = 0; k < w.length; k++) if (w[k][1]) { seen = true; rest = (w[k + 1] ? w[k + 1][0] : w[k][0]) - t0; }
    let sharp = -1; for (let k = 0; k < w.length; k++) if (w[k][2] && w[k][0] - t0 > rest) sharp = (w[k + 1] ? w[k + 1][0] : w[k][0]) - t0; // when the page stopped drawing: the full-size picture is in
    const all = frames.map(f => ({ data: f.data, t: f.wall - t0 })), list = all.filter((f, k) => f.t > 0 || k + 1 === all.length || all[k + 1].t > 0);
    await room.evaluate(([l, w, h]) => window.load(l, w, h), [list, run.w, run.h]); return { rest: Math.round(rest), moved: seen, sharp: Math.round(sharp) }; };
  const judge = async (move, f, B, names) => { const gap = await room.evaluate(() => window.gaps()), first = await room.evaluate(() => window.anyChange()), lag = 2.5 * gap, step = Math.max(100, Math.round(4 * gap)), trail = Math.min(first, 150), tol = trail + Math.max(150, lag), end = f.rest + tol, restOnFilm = f.rest + trail; // the film trails the page by about as long as its first frame trailed the key
    check(`${move}: the move is seen to run and to come to rest`, f.moved && f.rest > 100, `rest at ${f.rest} ms; frames ${Math.round(gap)} ms apart; first frame after the key at ${first} ms`);
    for (const n of names) { const R = await room.evaluate(([r, s, e, x]) => window.region(r, s, e, x), [B[n], step, end, restOnFilm]), ch = R.ch, t = ch.map(c => c.t);
      if (!ch.length) { check(`${move}, ${n}: shows the move at all`, false, 'no frame changed in this region'); continue; }
      check(`${move}, ${n}: (a) changes within 50 ms of the key, or by the second frame after the page's first`, t[0] <= Math.max(50, first + lag), `first change at ${t[0]} ms; the page's first frame at ${first} ms`);
      // The one thing allowed after rest is the full-size picture of the Earth, which a slow renderer finishes late: it is one change, at the moment the page stops drawing, and it is named here with its time.
      const sharpen = n === 'picture' && f.sharp > 0 ? R.late.filter(x => Math.abs(x - f.sharp) <= 4 * gap + 60) : [], other = R.late.filter(x => !sharpen.includes(x));
      if (other.length && process.env.WHERE) console.log('     ' + (await room.evaluate(([r, ts]) => window.where(r, ts), [B[n], other])).join(' | '));
      check(`${move}, ${n}: (b) nothing changes after the move comes to rest`, !other.length && sharpen.length <= 3, `last change of the move at ${t.at(-1)} ms; rest at ${f.rest} ms (allowance ${Math.round(tol)} ms)${other.length ? '; changes after rest at ' + other.join(', ') + ' ms' : ''}${sharpen.length ? '; the full-size picture came in at ' + sharpen.join(', ') + ' ms' : ''}`);
      const S = R.steps, mean = S.reduce((a, b) => a + b, 0) / Math.max(1, S.length), top = Math.max(0, ...S);
      check(`${move}, ${n}: (c) no step is more than twice the mean step`, S.length >= 2 && top <= 2 * mean + 0.01, `${step} ms steps ${S.join(' ')} (mean ${mean.toFixed(2)})`);
      const A = R.act.filter(x => x >= t[0] && x <= restOnFilm); let idle = 0, where = 0; for (let k = 1; k < A.length; k++) if (A[k] - A[k - 1] > idle) { idle = A[k] - A[k - 1]; where = A[k - 1]; }
      check(`${move}, ${n}: (d) never idle for more than 100 ms between its first and last change`, idle <= Math.max(100, lag), `longest idle ${idle} ms, from ${where} ms; changing from ${t[0]} to ${t.at(-1)} ms`); } };

  if (MOVES.includes('send') || MOVES.includes('back')) { const { page, deep } = await open(); const B = await boxes(page, deep);
    const f = await film(page, 2200, () => page.keyboard.press('Enter')); if (MOVES.includes('send')) await judge('send', f, B, ['picture', 'card', 'scale', 'row']);
    if (MOVES.includes('back')) { await page.waitForTimeout(600); await settle(page); const f2 = await film(page, 1500, () => page.keyboard.press('Enter')); await judge('put back', f2, B, ['picture', 'card', 'scale', 'row']); }
    await page.close(); }
  if (MOVES.includes('reset')) { const { page, deep } = await open(); await page.evaluate(i => { window.hypocentre.pull(i, { animate: false }); }, deep); await page.waitForTimeout(600); await settle(page);
    await page.evaluate(() => { const h = window.hypocentre, q = h.view.q, k = Math.sin(0.16), c = Math.cos(0.16), r = [0, 0, k, c], m = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
      h.view.q = m(r, q); h.view.qTarget = null; h.view.zoom.x = 1.2; h.view.zoom.target = 1.2; h.invalidate(); }); await page.waitForTimeout(600); await settle(page);
    const B = await boxes(page, deep), f = await film(page, 1800, () => page.keyboard.press('0')); await judge('reset', f, B, ['picture']); await page.close(); }
  if (MOVES.includes('zoom')) { const { page, deep } = await open(); await page.evaluate(i => { window.hypocentre.pull(i, { animate: false }); }, deep); await page.waitForTimeout(600); await settle(page);
    const B = await boxes(page, deep), f = await film(page, 1500, () => page.keyboard.press('+')); await judge('zoom', f, B, ['picture']); await page.close(); }
  await ctx.close();
}
await browser.close(); await server.close();
console.log(`${pass}/${pass + fail} checks passed`); process.exit(fail ? 1 : 0);
