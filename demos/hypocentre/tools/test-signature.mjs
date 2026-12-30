// Signature tests: a table row sent to its depth is the same live element, wherever it is drawn.
//   node demos/hypocentre/tools/test-signature.mjs
//   ONLY='canvas 1440x900@1' node demos/hypocentre/tools/test-signature.mjs   (one mode and viewport)
// Every check runs twice with identical assertions: once with the row drawn inside the WebGL canvas
// (HTML-in-Canvas) and once with that feature switched off (?hic=0), where the row is an ordinary element
// placed over the scene. Exit code is non-zero if any check fails.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [];
const VIEWS = [{ w: 1440, h: 900, dpr: 1 }, { w: 1440, h: 900, dpr: 2 }, { w: 390, h: 844, dpr: 2, touch: true }];

for (const mode of ['canvas', 'overlay']) for (const v of VIEWS) {
  const label = `${mode} ${v.w}x${v.h}@${v.dpr}`;
  if (process.env.ONLY && !label.includes(process.env.ONLY)) continue; // ONLY='canvas 1440x900@1' runs one mode and viewport while working on a check
  const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr, hasTouch: !!v.touch, isMobile: !!v.touch });
  const page = await ctx.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const check = (name, ok, detail = '') => { results.push({ label, name, ok: !!ok, detail }); };
  await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  check('page runs in the requested mode', await page.evaluate(() => window.hypocentre.mode) === mode);

  // The address is the state: set up a view, wait for the address to be written, open that address in a new page and
  // compare. A control address without the parameters must open the default view instead.
  {
    const want = await page.evaluate(async () => { const h = window.hypocentre; let deep = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[deep]) deep = i;
      h.setCursor(5, { focus: false }); h.pull(deep, { animate: false }); h.view.zoom.set(0.8); h.view.q = [0.1, -0.9, 0.05, 0.42].map((v, _, a) => v / Math.hypot(...a)); h.invalidate();
      h.view.qTarget = null; for (let k = 0; k < 100 && h.busy; k++) await new Promise(r => setTimeout(r, 50)); await new Promise(r => setTimeout(r, 900)); return { url: location.href, cursor: h.store.id[5], deep: h.store.id[deep], q: h.view.q }; });
    const p2 = await ctx.newPage(); await p2.goto(want.url); await settle(p2);
    const got = await p2.evaluate(() => { const h = window.hypocentre, sel = document.querySelector('.row[aria-selected="true"]'); return { cursor: sel && sel.id.slice(3), pinned: [...h.pinned.keys()].map(i => h.store.id[i]), zoom: h.view.zoom.target, q: h.view.q, mode: h.mode }; });
    const qd = Math.max(...got.q.map((v, k) => Math.abs(v - want.q[k])));
    check('opening the written address restores the cursor, the row at depth, the zoom and the turn of the Earth', /[?&]e=/.test(want.url) && got.cursor === want.cursor && got.pinned.length === 1 && got.pinned[0] === want.deep && Math.abs(got.zoom - 0.8) < 0.01 && qd < 0.002 && got.mode === mode, JSON.stringify({ url: want.url.split('?')[1], got: { ...got, q: undefined }, qd }));
    await p2.goto(want.url.split('?')[0] + (mode === 'overlay' ? '?hic=0' : '')); await settle(p2);
    const plain = await p2.evaluate(() => ({ pinned: window.hypocentre.pinned.size, zoom: window.hypocentre.view.zoom.target }));
    check('an address without state opens the default view (control)', plain.pinned === 0 && plain.zoom === 0, JSON.stringify(plain));
    await p2.close();
    await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  }

  // Command palette: focus stays on the input while the highlight moves, a command acts, and Escape gives focus back.
  if (!v.touch) {
    await page.evaluate(() => window.hypocentre.setCursor(3)); await settle(page);
    await page.keyboard.press('Control+k');
    const p1 = await page.evaluate(() => { const i = document.getElementById('palInput'); return { open: !document.querySelector('.pal-back').hidden, focus: document.activeElement === i, active: i.getAttribute('aria-activedescendant'), options: document.querySelectorAll('.pal-item').length }; });
    await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowDown');
    const p2 = await page.evaluate(() => { const i = document.getElementById('palInput'), a = document.getElementById(i.getAttribute('aria-activedescendant')); return { focus: document.activeElement === i, active: i.getAttribute('aria-activedescendant'), selected: a && a.getAttribute('aria-selected'), count: document.querySelectorAll('.pal-item[aria-selected="true"]').length }; });
    check('the palette opens on Ctrl K with focus in its input, and arrows move the highlight without moving focus', p1.open && p1.focus && p1.active === 'pal-0' && p1.options >= 6 && p2.focus && p2.active === 'pal-2' && p2.selected === 'true' && p2.count === 1, JSON.stringify({ p1, p2 }));
    await page.keyboard.press('Escape');
    const p3 = await page.evaluate(() => ({ closed: document.querySelector('.pal-back').hidden, back: document.activeElement === window.hypocentre.rows[3] }));
    check('Escape closes the palette and returns focus to the row that had it', p3.closed && p3.back, JSON.stringify(p3));
    await page.keyboard.press('/'); await page.keyboard.type('deepest'); await page.keyboard.press('Enter'); await settle(page);
    const p4 = await page.evaluate(() => { const h = window.hypocentre; let deep = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[deep]) deep = i; const sel = document.querySelector('.row[aria-selected="true"]'); return { closed: document.querySelector('.pal-back').hidden, onDeepest: sel === h.rows[deep], focused: document.activeElement === h.rows[deep] }; });
    check('typing a command and pressing Enter runs it: the cursor and focus land on the deepest earthquake', p4.closed && p4.onDeepest && p4.focused, JSON.stringify(p4));
    await page.keyboard.press('Control+k'); await page.keyboard.type('zzqx');
    const p5 = await page.evaluate(() => ({ options: document.querySelectorAll('.pal-item').length, said: document.querySelector('.pal-none').textContent, active: document.getElementById('palInput').hasAttribute('aria-activedescendant') }));
    check('a search with no result says so and offers a way on', p5.options === 0 && /Nothing matches/.test(p5.said) && /Alaska/.test(p5.said) && !p5.active, JSON.stringify(p5));
    await page.keyboard.press('Escape'); await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  } else {
    await page.tap('#palOpen'); const t1 = await page.evaluate(() => { const b = document.getElementById('palOpen').getBoundingClientRect(); return { open: !document.querySelector('.pal-back').hidden, focus: document.activeElement === document.getElementById('palInput') }; });
    check('on touch the Search button opens the palette', t1.open && t1.focus, JSON.stringify(t1));
    await page.keyboard.press('Escape'); await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  }

  // States of the list. The feed is made to fail, then to answer; to be empty; to be offline; and to never answer.
  {
    const p3 = await ctx.newPage(); let fail = true; const url = server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '');
    await p3.route('**/all_day.geojson', r => fail ? r.fulfill({ status: 503, body: 'no' }) : r.continue());
    await p3.goto(url); await settle(p3);
    const e1 = await p3.evaluate(() => { const st = document.getElementById('state'), b = st.querySelector('button').getBoundingClientRect(); const hit = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
      return { state: document.documentElement.dataset.state, title: st.querySelector('h2').textContent, detail: st.querySelector('small').textContent, shown: !st.hidden && b.width > 0, hit: !!hit && hit.closest('button') === st.querySelector('button'), rows: window.hypocentre.rows.length }; });
    check('when the feed fails the table says so, gives the reason and offers a retry that can be hit', e1.state === 'error' && /could not be loaded/.test(e1.title) && /503/.test(e1.detail) && e1.shown && e1.hit && e1.rows === 0, JSON.stringify(e1));
    fail = false; await p3.locator('#state button').focus(); await p3.keyboard.press('Enter'); await p3.waitForFunction(() => document.documentElement.dataset.state === 'ready'); await settle(p3);
    const e2 = await p3.evaluate(() => ({ rows: window.hypocentre.rows.length, hidden: document.getElementById('state').hidden, scroller: !document.getElementById('scroller').hidden }));
    check('the retry loads the list', e2.rows > 100 && e2.hidden && e2.scroller, JSON.stringify(e2));
    await p3.unroute('**/all_day.geojson');
    await p3.route('**/all_day.geojson', r => r.fulfill({ json: { type: 'FeatureCollection', metadata: {}, features: [] } }));
    await p3.goto(url); await settle(p3);
    const e3 = await p3.evaluate(() => ({ state: document.documentElement.dataset.state, title: document.querySelector('#state h2').textContent, feed: document.getElementById('feed').textContent }));
    check('an empty feed is told apart from a failed one', e3.state === 'empty' && /No earthquakes/.test(e3.title) && /^0 events/.test(e3.feed), JSON.stringify(e3));
    await p3.unroute('**/all_day.geojson');
    let hold = true; await p3.route('**/all_day.geojson', async r => { while (hold) await new Promise(x => setTimeout(x, 50)); r.continue().catch(() => {}); });
    await p3.goto(url); await p3.waitForFunction(() => document.documentElement.dataset.state === 'loading');
    const box = () => p3.evaluate(() => { const g = document.getElementById('grid').getBoundingClientRect(), f = document.querySelector('.desk-foot').getBoundingClientRect(); return [g.top, g.height, f.top].map(Math.round).join(','); });
    const l1 = await p3.evaluate(() => ({ sk: !document.getElementById('skeleton').hidden, rows: document.querySelectorAll('.sk-row').length })), b1 = await box();
    hold = false; await p3.waitForFunction(() => document.documentElement.dataset.state === 'ready'); await settle(p3); const b2 = await box();
    check('while loading a skeleton holds the table\u2019s place, and nothing moves when the rows arrive', l1.sk && l1.rows > 10 && b1 === b2, JSON.stringify({ l1, b1, b2 }));
    await p3.close();
    const c4 = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr }); const p4 = await c4.newPage();
    await p4.addInitScript(() => { let on = false; Object.defineProperty(navigator, 'onLine', { get: () => on }); window.__goOnline = () => { on = true; dispatchEvent(new Event('online')); }; });
    let off = true; await p4.route('**/all_day.geojson', r => off ? r.abort('internetdisconnected') : r.continue());
    await p4.goto(url); await settle(p4);
    const o1 = await p4.evaluate(() => ({ state: document.documentElement.dataset.state, title: document.querySelector('#state h2').textContent }));
    off = false; await p4.evaluate(() => window.__goOnline()); await p4.waitForFunction(() => document.documentElement.dataset.state === 'ready', null, { timeout: 10000 }).catch(() => {});
    const o2 = await p4.evaluate(() => ({ state: document.documentElement.dataset.state, rows: window.hypocentre.rows.length }));
    check('offline is named as such, and the list loads by itself when the connection returns', o1.state === 'offline' && /offline/.test(o1.title) && o2.state === 'ready' && o2.rows > 100, JSON.stringify({ o1, o2 }));
    await c4.close();
  }

  // Boundary figures. A figure outside the Earth has a leader that starts on its own boundary; a figure on the face has
  // its hairline start there and lies right of the fold. Every figure is clear of the table, of every card and of every
  // other figure. Checked from the page's own boxes and a ray cast per point, in five views. (test-dock.mjs holds the
  // stricter rules: units, one style, contrast, no figure on a layer that is not its own.)
  {
    const audit = () => page.evaluate(() => { const h = window.hypocentre, sc = h.scene, bad = []; let shown = 0;
      const rad = (x, y) => { const { ro, rd } = sc.ray(x, y), t = -ro[2] / rd[2]; return Math.hypot(ro[0] + rd[0] * t, ro[1] + rd[1] * t); };
      const hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const fold = sc.project([0, 0, 0]).x, desk = document.getElementById('desk').getBoundingClientRect();
      const cards = [...h.pinned.values()].filter(p => !p.away).map(p => p.el.getBoundingClientRect()), boxes = [];
      for (const l of h.labels) { if (!l.shown || l.el.hidden) continue; shown++; const r = l.el.getBoundingClientRect(), name = l.el.textContent.slice(0, 14);
        const lo = sc.radius(l.band[1]), hi = sc.radius(l.band[0]);
        if (l.tick) { const cx = l.lead ? l.lead[0] : r.left, cy = l.lead ? l.lead[1] : (r.top + r.bottom) / 2, q = rad(cx, cy), at = sc.radius(l.km), px = Math.max(Math.abs(rad(cx + 1, cy) - q), Math.abs(rad(cx, cy + 1) - q), 1e-4); if (Math.abs(q - at) > px * 3) bad.push(`${name}: a depth figure's line does not start on its boundary`); }
        else for (const [x, y] of [[r.left, r.top], [r.right, r.top], [r.left, r.bottom], [r.right, r.bottom]]) { const q = rad(x, y); if ((l.band[1] < 6371 && q < lo) || q > hi) { bad.push(`${name}: a corner is outside its layer`); break; } }
        if (!l.out && r.left < fold) bad.push(`${name}: left of the fold`);
        if (hit(r, desk)) bad.push(`${name}: over the table`);
        if (cards.some(c => hit(r, c))) bad.push(`${name}: over a card`);
        if (boxes.some(b => hit(r, b))) bad.push(`${name}: over another label`);
        boxes.push(r); }
      // A dimmed card (its hypocentre behind rock) is never on screen under a bright one.
      const on = [...h.pinned.values()].filter(p => { const r = p.el.getBoundingClientRect(); return r.right > 0 && r.left < innerWidth && r.bottom > 0 && getComputedStyle(p.el).opacity !== '0'; });
      for (const a of on) if (a.hidden) for (const b of on) if (!b.hidden && hit(a.el.getBoundingClientRect(), b.el.getBoundingClientRect())) bad.push('a dimmed card lies under a bright one');
      return { shown, bad }; });
    const views = [], faults = [];
    const look = async name => { await settle(page); const a = await audit(); views.push(`${name} ${a.shown}`); for (const b of a.bad) faults.push(`${name}: ${b}`); return a; };
    const first = await look('at rest');
    const deepest = await page.evaluate(() => { const h = window.hypocentre; let k = 0; for (let i = 1; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[k]) k = i; h.pull(k); return k; });
    await look('one card');
    await page.evaluate(() => { const h = window.hypocentre; let k = -1; for (let i = 0; i < h.store.n; i++) if (!h.pinned.has(i) && h.store.depth[i] > 90 && (k < 0 || h.store.mag[i] > h.store.mag[k])) k = i; if (k >= 0) h.pull(k); });
    await look('two cards');
    await page.keyboard.press('Shift+ArrowLeft'); await look('turned');
    await page.keyboard.press('='); await page.keyboard.press('='); await look('zoomed');
    check('every boundary figure shown starts on its own boundary and is clear of the table, the card and the other figures', faults.length === 0 && (v.w < 600 || first.shown >= 4), `${views.join(', ')}; ${faults.slice(0, 6).join('; ')}`);
    await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  }

  // A mark is whole or absent. One surface ring is shown alone, then hidden; the pixels that changed are the ring. Each
  // quarter of the ring around its projected centre must hold its share, which a ring cut in half by the surface fails.
  {
    let pick = [];
    for (let step = 0; step < 12 && pick.length < 2; step++) { await page.evaluate(a => { const h = window.hypocentre; h.view.qTarget = null; h.view.q = [0, Math.sin(a / 2), 0, Math.cos(a / 2)]; h.invalidate(); }, step * Math.PI / 6); await settle(page);
    pick = await page.evaluate(() => { const h = window.hypocentre, eye = h.scene.cam.eye, el = Math.hypot(...eye), g = h.view.layout.globe; const out = [];
      for (let i = 0; i < h.store.n && out.length < 3; i++) { const w = h.scene.worldOf(h.store.lon[i], h.store.lat[i], 0), f = (w[0] * eye[0] + w[1] * eye[1] + w[2] * eye[2]) / el; if (f < 0.45 || f > 0.9 || (w[0] > -0.05 && w[2] > -0.05) || h.store.mag[i] < 1.5) continue; const p = h.scene.project(w); if (Math.hypot(p.x - g.cx, p.y - g.cy) < g.radius * 0.9) out.push({ i, x: p.x, y: p.y }); }
      return out; }); }
    const only = i => page.evaluate(i => { const h = window.hypocentre, st = new Float32Array(h.store.n).fill(-1); if (i >= 0) st[i] = 0; h.scene.setStates(st); h.invalidate(); }, i);
    const halves = [];
    for (const m of pick) {
      const clip = { x: Math.round(m.x) - 14, y: Math.round(m.y) - 14, width: 28, height: 28 };
      await only(m.i); await settle(page); const a = (await page.screenshot({ clip })).toString('base64');
      await only(-1); await settle(page); const b = (await page.screenshot({ clip })).toString('base64');
      const q = await page.evaluate(async ({ a, b }) => { const px = async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0); return { d: g.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height }; };
        const A = await px(a), B = await px(b), n = [0, 0, 0, 0]; for (let y = 0; y < A.h; y++) for (let x = 0; x < A.w; x++) { const k = (y * A.w + x) * 4; if (Math.abs(A.d[k] - B.d[k]) + Math.abs(A.d[k + 1] - B.d[k + 1]) + Math.abs(A.d[k + 2] - B.d[k + 2]) > 30) n[(x < A.w / 2 ? 0 : 1) + (y < A.h / 2 ? 0 : 2)]++; }
        return n; }, { a, b });
      const total = q.reduce((x, y) => x + y, 0); if (total < 12 || Math.min(...q) < total * 0.12) halves.push(`event ${m.i}: quarters ${q.join('/')}`);
    }
    check('a surface ring is whole: each quarter around its centre holds its share of the ring', pick.length >= 1 && halves.length === 0, `${pick.length} rings checked; ${halves.join('; ')}`);
    await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  }

  // Keyboard turning and reduced motion.
  if (!v.touch) {
    await page.evaluate(() => window.hypocentre.setCursor(2)); await settle(page);
    const q0 = await page.evaluate(() => [...window.hypocentre.view.q]);
    await page.keyboard.press('Shift+ArrowRight'); await settle(page);
    const k1 = await page.evaluate(q0 => { const h = window.hypocentre, q = h.view.q, d = Math.abs(q[0] * q0[0] + q[1] * q0[1] + q[2] * q0[2] + q[3] * q0[3]); return { deg: 2 * Math.acos(Math.min(1, d)) * 180 / Math.PI, cursor: document.querySelector('.row[aria-selected="true"]') === h.rows[2] }; }, q0);
    check('Shift with an arrow key turns the Earth 15 degrees and leaves the table cursor where it was', Math.abs(k1.deg - 15) < 0.5 && k1.cursor, JSON.stringify(k1));
    const c5 = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr, reducedMotion: 'reduce' }); const p5 = await c5.newPage();
    await p5.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(p5);
    const r1 = await p5.evaluate(async () => { const h = window.hypocentre; h.setCursor(1); document.dispatchEvent(new KeyboardEvent('keydown', { key: '+', bubbles: true })); h.view.zoom.target = 1.5; h.view.stretch.target = 0; h.invalidate();
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); return { zoom: h.view.zoom.x, stretch: h.view.stretch.x, turning: !!h.view.qTarget }; });
    check('with reduced motion asked for, zoom, the depth scale and the turn to an event arrive within two frames', r1.zoom === 1.5 && r1.stretch === 0 && !r1.turning, JSON.stringify(r1));
    await c5.close(); await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  }

  // Straight after load, before anything else has touched the table, and at five scroll positions: no row may be drawn
  // twice (once as its own texture and once left behind in the table's texture). Down the time column there must be
  // one band of text per row height, never more. Runs at every viewport, phone included.
  const countBands = async () => {
    const g = await page.evaluate(() => { const h = window.hypocentre, s = document.getElementById('scroller'), x = h.view.layout.desk.x + 14; let top = -1, bottom = -1; for (let y = 0; y < innerHeight; y++) { const e = document.elementFromPoint(x + 20, y); if (e && e.closest('.row:not(.is-out)')) { if (top < 0) top = y; bottom = y; } } return { x, top, bottom, rowH: h.rows.find(r => !r.classList.contains('is-out')).offsetHeight }; });
    const shot = await page.screenshot({ clip: { x: g.x, y: g.top, width: 44, height: g.bottom - g.top + 1 } });
    const n = await page.evaluate(async ({ d, scale }) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const q = c.getContext('2d'); q.drawImage(i, 0, 0); const p = q.getImageData(0, 0, c.width, c.height).data; let n = 0, gap = 99; for (let y = 0; y < c.height; y++) { let lit = 0; for (let x = 0; x < c.width; x++) { const k = (y * c.width + x) * 4; if (p[k] + p[k + 1] + p[k + 2] > 300) lit++; } if (lit > 2 * scale) { if (gap > 3 * scale) n++; gap = 0; } else gap++; } return n; }, { d: shot.toString('base64'), scale: v.dpr });
    return { bands: n, max: Math.ceil((g.bottom - g.top + 1) / g.rowH) + 2, rows: (g.bottom - g.top + 1) / g.rowH };
  };
  const doubled = [];
  for (const top of [0, 137, 463, 1210, 99999]) { await page.evaluate(t => { document.getElementById('scroller').scrollTop = t; }, top); await settle(page); const r = await countBands(); if (r.bands > r.max || r.bands < r.rows - 2) doubled.push(`${top}: ${r.bands} bands, at most ${r.max}`); }
  check('each row is drawn once at five scroll positions (no second copy left in the table texture)', doubled.length === 0, doubled.join('; '));
  await page.evaluate(() => { document.getElementById('scroller').scrollTop = 0; }); await settle(page);

  // Arrow keys: the cursor row is visibly highlighted and focused, and in canvas mode moving it does not re-rasterise
  // the table (that cost 48 ms a key at 4x throttle before the highlight had its own layer).
  if (!v.touch) {
    await page.evaluate(() => window.hypocentre.setCursor(2)); await settle(page);
    const uploads0 = await page.evaluate(() => window.hypocentre.perf.deskUploads);
    for (let k = 0; k < 3; k++) await page.keyboard.press('ArrowDown');
    await settle(page);
    const cur = await page.evaluate(() => { const h = window.hypocentre, r = h.rows[5], x = h.view.layout.desk.x + 40; let top = -1, bottom = -1; for (let y = 0; y < innerHeight; y++) { const e = document.elementFromPoint(x, y); if (e && r.contains(e)) { if (top < 0) top = y; bottom = y; } } return { focused: document.activeElement === r, selected: r.getAttribute('aria-selected'), x, top, bottom, uploads: h.perf.deskUploads }; });
    const lum = async (x, y) => { const b = await page.screenshot({ clip: { x, y, width: 4, height: 4 } }); return page.evaluate(async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = c.height = 4; const g = c.getContext('2d'); g.drawImage(i, 0, 0); const p = g.getImageData(0, 0, 4, 4).data; let t = 0; for (let k = 0; k < p.length; k += 4) t += p[k] + p[k + 1] + p[k + 2]; return t / 48; }, b.toString('base64')); };
    const rowH = cur.bottom - cur.top + 1, on = await lum(cur.x - 34, cur.top + rowH / 2 - 2), off = await lum(cur.x - 34, cur.top + rowH * 1.5 - 2);
    check('arrow keys move focus to the row and the row is visibly highlighted', cur.focused && cur.selected === 'true' && cur.top >= 0 && on > off + 4, JSON.stringify({ ...cur, on, off }));
    if (mode === 'canvas') check('moving the cursor does not re-rasterise the table', cur.uploads === uploads0, `${uploads0} -> ${cur.uploads}`);
    // Scroll the list with the wheel: the row under a point must be the row the scroll offset says, and in canvas mode
    // scrolling must not re-rasterise the table (rows are separate textures and only move).
    const up1 = await page.evaluate(() => window.hypocentre.perf.deskUploads);
    await page.mouse.move(cur.x, cur.top + 4); for (let k = 0; k < 5; k++) { await page.mouse.wheel(0, 90); await page.waitForTimeout(40); }
    await settle(page);
    const sc = await page.evaluate(({ x, y }) => { const h = window.hypocentre, s = document.getElementById('scroller'), e = document.elementFromPoint(x, y), r = e && e.closest('.row'), rh = h.rows[0].offsetHeight; let top = -1; for (let yy = 0; yy < innerHeight; yy++) { const q = document.elementFromPoint(x, yy); if (q && q.closest('.row')) { top = yy; break; } } const held = document.querySelector('.stuck'), hr = held && !held.hidden ? held.getBoundingClientRect() : null; if (hr && hr.width > 0 && Math.abs(hr.bottom - top) < 2) top = hr.top; /* the held copy of the selected row lies over the first line of the list */ return { scrollTop: s.scrollTop, hit: r ? +r.dataset.i : -1, expected: Math.floor((s.scrollTop + (y - top)) / rh), uploads: h.perf.deskUploads }; }, { x: cur.x, y: cur.top + rowH * 3 + 5 });
    check('after wheel scrolling, the row under a point is the row the scroll offset says', sc.scrollTop > 200 && sc.hit === sc.expected, JSON.stringify(sc));
    if (mode === 'canvas') check('scrolling the list does not re-rasterise the table', sc.uploads === up1, `${up1} -> ${sc.uploads}`);
    await page.evaluate(() => { document.getElementById('scroller').scrollTop = 0; }); await settle(page);
  }

  // Choose the deepest event of the day, tag its row element, and remember what was on screen where its card will land.
  const i = await page.evaluate(() => { const s = window.hypocentre.store; let b = 0; for (let k = 0; k < s.n; k++) if (s.depth[k] > s.depth[b]) b = k; window.__node = window.hypocentre.rows[b]; window.__node.__tag = 'same-node'; return b; });
  const before = await page.evaluate(() => ({ rows: document.querySelectorAll('.row').length, parent: window.__node.parentElement.id, inCanvas: !!window.__node.closest('canvas') }));
  await page.evaluate(k => window.hypocentre.pull(k, { animate: false }), i); await settle(page);

  const s = await page.evaluate(k => {
    const h = window.hypocentre, n = window.__node, r = n.getBoundingClientRect(), a = h.scene.project(h.scene.worldOf(h.store.lon[k], h.store.lat[k], h.store.depth[k]));
    // The card's body is the element's box less its pointer, which runs to the hypocentre on one of four sides.
    const side = n.classList.contains('above') ? 'above' : n.classList.contains('below') ? 'below' : n.classList.contains('flip') ? 'left' : 'right';
    const pl = parseFloat(getComputedStyle(n).getPropertyValue('--pl')) || 27, px = parseFloat(getComputedStyle(n).getPropertyValue('--px')) || 0;
    const body = side === 'above' ? { x: r.left, y: r.top, w: r.width, h: r.height - pl } : side === 'below' ? { x: r.left, y: r.top + pl, w: r.width, h: r.height - pl } : { x: r.left, y: r.top, w: r.width, h: r.height };
    const tip = side === 'right' ? { x: r.left, y: r.top + r.height / 2 } : side === 'left' ? { x: r.right, y: r.top + r.height / 2 } : { x: r.left + px, y: side === 'above' ? r.bottom : r.top };
    const core = h.scene.project([0, 0, 0]), eye = h.scene.cam.eye, coreR = h.scene.radius(2891) / (Math.hypot(...eye) * h.scene.cam.px) / h.view.dpr;
    const nx = Math.min(Math.max(core.x, body.x + 12), body.x + body.w - 12), ny = Math.min(Math.max(core.y, body.y + 10), body.y + body.h - 10);
    const cx = body.x + body.w / 2, cy = body.y + body.h / 2, hit = document.elementFromPoint(cx, cy);
    // Control: a row that was not pulled must not be what sits under the card.
    const other = h.rows[k === 0 ? 1 : 0];
    return { rect: body, tip, side, clearOfCore: Math.hypot(nx - core.x, ny - core.y) - coreR, inView: body.x >= 0 && body.y >= 0 && body.x + body.w <= innerWidth && body.y + body.h <= innerHeight, anchor: a, cx, cy, flip: n.classList.contains('flip'),
      hitIsNode: hit === n || n.contains(hit), hitIsOther: hit === other || other.contains(hit), tag: n.__tag, connected: n.isConnected,
      rows: document.querySelectorAll('.row').length, parent: n.parentElement.id, inCanvas: !!n.closest('canvas'), drawable: n.hasAttribute('drawable'),
      text: n.querySelector('.c-place').textContent, pinned: h.pinned.has(k), samePinned: h.pinned.get(k).el === n };
  }, i);
  check('the card is the tagged row element itself, not a copy', s.tag === 'same-node' && s.connected && s.samePinned && s.rows === before.rows && s.parent === before.parent, JSON.stringify({ rows: [before.rows, s.rows], parent: s.parent }));
  check(mode === 'canvas' ? 'the element lives inside the canvas and is drawn by it' : 'the element is an ordinary element outside any canvas', mode === 'canvas' ? s.inCanvas && s.drawable : !s.inCanvas && !s.drawable);
  check('hit testing at the card finds that element', s.hitIsNode && !s.hitIsOther);
  // The card is pinned to its hypocentre: its leader ends at the projected point (left edge, or right edge when flipped).
  const dx = Math.abs(s.tip.x - s.anchor.x), dy = Math.abs(s.tip.y - s.anchor.y);
  const ringAt = await page.evaluate(() => { const h = window.hypocentre, m = h.marks, P = h.view.layout.pic; return m.ring.hasAttribute('hidden') ? null : { x: +m.ring.getAttribute('cx') + P.x, y: +m.ring.getAttribute('cy') + P.y }; });
  check("the earthquake's mark on the Earth is centred on the projected hypocentre (within 1.5 px)", !!ringAt && Math.abs(ringAt.x - s.anchor.x) <= 1.5 && Math.abs(ringAt.y - s.anchor.y) <= 1.5, JSON.stringify(ringAt));
  check('the card is whole on screen, in the band under the Earth', s.inView && await page.evaluate(k => { const h = window.hypocentre, r = h.pinned.get(k).rect, b = document.querySelector('.dock-band').getBoundingClientRect(); return r.x >= b.left - 1 && r.y >= b.top - 1 && r.x + r.w <= b.right + 1 && r.y + r.h <= b.bottom + 1; }, i));
  // Depth. Computed here, not read from the page: true scale is radius 1 - d / 6371; the stretched scale draws the outer
  // 700 km at three times its thickness and compresses the rest. The page must say which one is on screen.
  const R = 6371, rind = 700 / R, expected = (d, stretched) => { const r = 1 - d / R, sk = stretched ? 3 * rind : rind; return r > 1 - rind ? 1 - (1 - r) / rind * sk : r / (1 - rind) * (1 - sk); };
  const depthState = () => page.evaluate(k => { const h = window.hypocentre, w = h.scene.worldOf(h.store.lon[k], h.store.lat[k], h.store.depth[k]), n = document.getElementById('scaleNote'); return { radius: Math.hypot(...w), depth: h.store.depth[k], label: n.textContent, pressed: n.getAttribute('aria-pressed'), visible: n.getBoundingClientRect().width > 0 }; }, i);
  const st = await depthState();
  check('stretched scale: the hypocentre is at the stated stretched depth and the page says the scale is stretched 3x', Math.abs(st.radius - expected(st.depth, true)) < 1e-4 && /Depth stretch:\s*on/.test(st.label) && st.pressed === 'true' && st.visible, JSON.stringify(st));
  await page.evaluate(() => document.body.focus()); await page.keyboard.press('s'); await settle(page);
  const tr = await depthState();
  check('true scale: the hypocentre is at radius 1 - depth / 6371 and the page says the scale is true', Math.abs(tr.radius - (1 - tr.depth / R)) < 1e-4 && tr.radius < 0.95 && /Depth stretch:\s*off/.test(tr.label) && tr.pressed === 'false', JSON.stringify(tr));
  await page.keyboard.press('s'); await settle(page);

  // What the user sees there really is the card: the pixels at the card differ from the same pixels after recall.
  // The depth-scale checks above moved the hypocentre, so the card's body is measured again before it is clicked.
  Object.assign(s, await page.evaluate(() => { const n = window.__node, r = n.getBoundingClientRect(), pl = parseFloat(getComputedStyle(n).getPropertyValue('--pl')) || 27;
    const body = n.classList.contains('above') ? { x: r.left, y: r.top, w: r.width, h: r.height - pl } : n.classList.contains('below') ? { x: r.left, y: r.top + pl, w: r.width, h: r.height - pl } : { x: r.left, y: r.top, w: r.width, h: r.height };
    return { rect: body, cx: body.x + body.w / 2, cy: body.y + body.h / 2 }; }));
  const clip = { x: Math.max(0, Math.round(s.rect.x + 30)), y: Math.max(0, Math.round(s.rect.y + 8)), width: Math.max(8, Math.round(s.rect.w - 60)), height: Math.max(8, Math.round(s.rect.h - 20)) };
  const withCard = await page.screenshot({ clip });

  // A real click focuses it; the keyboard then reaches its neighbour and returns.
  await page.mouse.click(s.cx, s.cy); await settle(page);
  check('a real click on the card focuses the element', await page.evaluate(() => document.activeElement === window.__node));
  await page.evaluate(() => document.activeElement.blur()); await page.evaluate(() => window.__node.focus());
  check('the element takes focus from script and matches :focus-visible styling hooks', await page.evaluate(() => document.activeElement === window.__node && window.__node.tabIndex === 0));

  // Browser find. Ctrl+F cannot be driven headless; window.find uses the same find-in-page machinery.
  const found = await page.evaluate(t => { getSelection().removeAllRanges(); const ok = window.find(t, false, false, true); const sel = getSelection(); return { ok, inside: ok && window.__node.contains(sel.anchorNode) }; }, s.text);
  check('browser find locates the text inside the element', found.ok && found.inside, JSON.stringify(found));
  await page.evaluate(() => getSelection().removeAllRanges());

  // Turn the Earth half way round: the hypocentre is now behind rock and the card must not be clickable through it.
  await page.evaluate(() => { const h = window.hypocentre, q = h.view.q, a = Math.PI / 2; h.view.q = [q[0] * Math.cos(a) + q[2] * Math.sin(a) * 0 - 0, q[1] * Math.cos(a) + q[3] * Math.sin(a), q[2] * Math.cos(a) - 0, q[3] * Math.cos(a) - q[1] * Math.sin(a)]; const n = Math.hypot(...h.view.q); h.view.q = h.view.q.map(x => x / n); h.invalidate(); });
  await settle(page);
  { const d2 = []; for (const top of [0, 463]) { await page.evaluate(t => { document.getElementById('scroller').scrollTop = t; }, top); await settle(page); const r = await countBands(); if (r.bands > r.max) d2.push(`${top}: ${r.bands} bands, at most ${r.max}`); } check('each row is drawn once after a row has been sent to depth', d2.length === 0, d2.join('; ')); }
  check('with the Earth turned away the band reports the earthquake out of sight and offers the way back', await page.evaluate(k => { const h = window.hypocentre; return h.docked === k && h.marks.seen === false && !document.getElementById('turnBtn').hidden; }, i));

  // Recall with the keyboard: the same element returns to its place in the table.
  await page.evaluate(() => window.__node.focus()); await page.keyboard.press('Escape'); await settle(page);
  { // The table as an instrument: nothing cut short, nothing in the list that is not an event, nothing laid over a label or a card.
    const frames = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 120)))));
    const j = await page.evaluate(() => { const h = window.hypocentre; let j = -1; for (let i = 0; i < h.store.n; i++) if (!h.pinned.has(i) && h.store.depth[i] > 100 && (j < 0 || h.store.place[i].length > h.store.place[j].length)) j = i; h.setCursor(j); h.pull(j, { animate: false }); return j; });
    await settle(page); await frames();
    const tb = await page.evaluate(j => {
      const h = window.hypocentre, st = h.store, rowsEl = document.getElementById('rows'), cut = [], odd = []; let places = 0;
      const leaf = e => e.classList.contains('c-depth') && e.firstElementChild ? e.firstElementChild : e;
      for (const c of document.querySelectorAll('#desk .cols > span, #rows .row:not(.is-out) > span, #rows .gap > span, .stuck > span')) {
        const e = leaf(c); if (!e.clientWidth) continue; if (c.classList.contains('c-place')) places++;
        if (e.scrollWidth > e.clientWidth || (c.classList.contains('c-place') && e.scrollHeight > e.clientHeight + 2)) cut.push(e.textContent.slice(0, 30));
      }
      const rowH = document.querySelector('#rows .row:not(.is-out)').offsetHeight, slots = new Set();
      for (const e of rowsEl.children) {
        if (e.classList.contains('row')) { slots.add(+e.dataset.i); continue; }
        if (!e.classList.contains('gap')) { odd.push('not an event: ' + e.className); continue; }
        const i = Math.round(parseFloat(getComputedStyle(e).top) / rowH), t = [...e.children].map(x => x.textContent.replace(/\s+/g, ' ').trim());
        if (!h.pinned.has(i)) odd.push('a stand-in with no row away at slot ' + i);
        else if (t.length !== 4 || t[3] !== st.place[i] || !t[2].includes('km') || /\bis at\b/.test(e.textContent)) odd.push('a stand-in that is not the row\'s own figures: ' + t.join(' | '));
        if (e.offsetHeight !== rowH) odd.push('a stand-in of a different height');
      }
      if (slots.size !== st.n || Math.abs(rowsEl.offsetHeight - st.n * rowH) > 1) odd.push(`slots ${slots.size} of ${st.n}, height ${rowsEl.offsetHeight} for ${st.n * rowH}`);
      const box = e => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, n: (e.id || e.className) + ':' + e.textContent.slice(0, 16) }; }, seen = r => r.w > 0 && r.r > 0 && r.b > 0 && r.l < innerWidth && r.t < innerHeight;
      const over = [...document.querySelectorAll('#waveBtn, #waveNote, #scaleNote, .stuck')].filter(e => !e.hidden).map(box).filter(seen), under = [...document.querySelectorAll('.lab, .row.is-out')].map(box).filter(seen), hits = [];
      for (const a of over) for (const b of under) if (a.l < b.r - 1 && a.r > b.l + 1 && a.t < b.b - 1 && a.b > b.t + 1) hits.push(a.n + ' over ' + b.n);
      return { cut, places, want: st.n - h.pinned.size, odd, hits, labels: under.length, overlays: over.length };
    }, j);
    check('table: no heading, cell or stand-in is cut short (every place name is whole)', tb.cut.length === 0 && tb.places >= tb.want, `${tb.cut.length} cut of ${tb.places} place cells measured (${tb.want} wanted): ${tb.cut.slice(0, 4).join(' / ')}`);
    check('table: the list holds only events; the place of a row at depth keeps that row\'s own figures in its own slot', tb.odd.length === 0, tb.odd.slice(0, 3).join(' / '));
    check('no control or note lies over a label on the section or over a card', tb.hits.length === 0 && tb.labels >= 2 && tb.overlays >= 1, `${tb.hits.join(' / ')} (${tb.labels} labels and cards, ${tb.overlays} overlays)`);
    // The selected event stays in sight when its row is scrolled away, and one click brings the row back.
    const far = await page.evaluate(j => { const sc = document.getElementById('scroller'), rowH = document.querySelector('#rows .row:not(.is-out)').offsetHeight, top = j * rowH; sc.scrollTop = top > sc.scrollHeight / 2 ? 0 : sc.scrollHeight; return sc.scrollTop; }, j);
    await frames(); await settle(page); await frames();
    const held = await page.evaluate(j => { const e = document.querySelector('.stuck'), r = e.getBoundingClientRect(), s = document.getElementById('scroller').getBoundingClientRect(), h = window.hypocentre; return { shown: !e.hidden && r.width > 0 && r.top >= s.top - 1 && r.bottom <= s.bottom + 1 && r.left >= 0, text: e.textContent, place: h.store.place[j], x: r.left + r.width / 2, y: r.top + r.height / 2, hit: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === e || e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)) }; }, j);
    check('the selected event is held at the edge of the list when its row is scrolled away', held.shown && held.text.includes(held.place) && held.hit, JSON.stringify(held).slice(0, 220));
    if (held.shown) { if (v.touch) await page.touchscreen.tap(held.x, held.y); else await page.mouse.click(held.x, held.y); }
    await frames(); await settle(page); await frames();
    const home = await page.evaluate(j => { const e = document.querySelector('.stuck'), r = e.getBoundingClientRect(), sc = document.getElementById('scroller'), rowH = document.querySelector('#rows .row:not(.is-out)').offsetHeight, top = j * rowH; return { gone: e.hidden || r.right <= 0 || r.width === 0, inView: top >= sc.scrollTop - 1 && top + rowH <= sc.scrollTop + sc.clientHeight + 1 }; }, j);
    check('a click on the held event brings its row back into the list', home.gone && home.inView, JSON.stringify(home));
    await page.evaluate(j => window.hypocentre.recall(j), j); await settle(page); await frames();
  }
  { // A mark is drawn only where its event lies on a cut face. Turned off the face, nothing of it is drawn and its card dims.
    const frames = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 150)))));
    const k = await page.evaluate(() => { const h = window.hypocentre; let k = -1; for (let i = 0; i < h.store.n; i++) if (!h.pinned.has(i) && h.store.depth[i] > 100 && h.store.depth[i] < 400) { k = i; break; } h.setCursor(k); h.pull(k, { animate: false }); return k; });
    await settle(page); await frames(); await settle(page);
    const on0 = await page.evaluate(k => ({ on: window.hypocentre.onFace(k), dim: window.hypocentre.pinned.get(k).hidden }), k);
    let turns = 0; for (; turns < 12 && await page.evaluate(k => window.hypocentre.onFace(k), k); turns++) { await page.keyboard.press('Shift+ArrowLeft'); await settle(page); await frames(); }
    await settle(page); await frames(); await settle(page);
    const st = await page.evaluate(k => { const h = window.hypocentre, p = h.pinned.get(k), a = h.scene.project(h.scene.worldOf(h.store.lon[k], h.store.lat[k], h.store.depth[k])), e = h.scene.project(h.scene.worldOf(h.store.lon[k], h.store.lat[k], 0)); return { on: h.onFace(k), dim: h.docked === k && !h.marks.seen && h.marks.ring.hasAttribute('hidden'), leader: getComputedStyle(p.el, '::after').display, a, e, w: innerWidth, hh: innerHeight }; }, k);
    const clip = q => ({ x: Math.max(0, Math.round(q.x) - 12), y: Math.max(0, Math.round(q.y) - 12), width: 24, height: 24 }), inView = q => q.x > 14 && q.y > 14 && q.x < st.w - 14 && q.y < st.hh - 14;
    const shots = async () => [inView(st.a) ? await page.screenshot({ clip: clip(st.a) }) : null, inView(st.e) ? await page.screenshot({ clip: clip(st.e) }) : null];
    const withMarks = await shots();
    await page.evaluate(() => { const h = window.hypocentre; h.scene.setStates(new Float32Array(h.store.n)); h.invalidate(); }); await frames(); await settle(page); await frames();
    const noMarks = await shots();
    const differs = async (a, b) => a && b ? page.evaluate(async ([x, y]) => { const px = async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0); return g.getImageData(0, 0, c.width, c.height).data; }; const p = await px(x), q = await px(y); let n = 0; for (let i = 0; i < p.length; i += 4) if (Math.abs(p[i] - q[i]) + Math.abs(p[i + 1] - q[i + 1]) + Math.abs(p[i + 2] - q[i + 2]) > 36) n++; return n; }, [a.toString('base64'), b.toString('base64')]) : 0;
    const dH = await differs(withMarks[0], noMarks[0]), dE = await differs(withMarks[1], noMarks[1]);
    check('an event on the cut face has its mark and a bright card', on0.on && !on0.dim, JSON.stringify(on0));
    check('turned off the cut face, the event has no dot, ring or leader (pixels equal a picture with no marks) and the band says it is out of sight', turns > 0 && !st.on && st.dim && st.leader === 'none' && dH <= 4 && dE <= 4, JSON.stringify({ turns, on: st.on, dim: st.dim, leader: st.leader, dH, dE }));
    await page.evaluate(k => { const h = window.hypocentre; h.recall(k); h.setCursor(k); }, k); await settle(page); await frames(); await settle(page);
  }
  const back = await page.evaluate(async k => {
    const n = window.__node, h = window.hypocentre; h.setCursor(k); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    // Walk down the table column on screen and record which row is hit at each height.
    const x = h.view.layout.desk.x + 40, order = []; for (let y = 0; y < innerHeight; y += 2) { const e = document.elementFromPoint(x, y), r = e && e.closest('.row'); if (r && order.at(-1) !== r) order.push(r); }
    const at = order.indexOf(n);
    return { tag: n.__tag, out: n.classList.contains('is-out'), pinned: h.pinned.has(k), parent: n.parentElement.id, gap: document.querySelectorAll('.gap').length, next: n.nextElementSibling === h.rows[k + 1],
      hitInList: at >= 0, aboveIsPrevious: at > 0 ? order[at - 1] === h.rows[k - 1] : null, style: n.getAttribute('style').includes('position') };
  }, i);
  check('Escape returns the same element to its row, hit-testable in its place in the list', back.tag === 'same-node' && !back.out && !back.pinned && back.parent === before.parent && back.gap === 0 && back.next && back.hitInList && back.aboveIsPrevious !== false && !back.style, JSON.stringify(back));
  await page.evaluate(k => { const h = window.hypocentre; h.setCursor(k); h.pull(k, { animate: false }); }, i); await settle(page);
  await page.evaluate(() => window.__node.focus()); await page.keyboard.press('Escape'); await settle(page);
  const without = await page.screenshot({ clip });
  check('the card was really painted where it was hit-tested', Buffer.compare(withCard, without) !== 0);
  if (v.touch) {
    // Touch: a tap selects, a tap on the selected row sends it, a tap on its card brings it back. Real taps, no script calls.
    await page.evaluate(() => { const h = window.hypocentre; for (const k of [...h.pinned.keys()]) h.recall(k); document.getElementById('scroller').scrollTop = 0; h.view.zoom.target = 0; h.setCursor(3, { scroll: false }); }); await settle(page);
    const mid = async k => page.evaluate(k => { const r = window.hypocentre.rows[k].getBoundingClientRect(); return { x: r.left + r.width * 0.6, y: r.top + r.height / 2 }; }, k);
    const st = async k => page.evaluate(k => { const h = window.hypocentre; return { sel: h.rows[k].getAttribute('aria-selected') === 'true', out: h.pinned.has(k) }; }, k);
    let m = await mid(1); await page.touchscreen.tap(m.x, m.y); await settle(page); const t1 = await st(1);
    await page.waitForTimeout(450); m = await mid(1); await page.touchscreen.tap(m.x, m.y); await settle(page); const t2 = await st(1);
    await page.waitForTimeout(450); m = await mid(1); await page.touchscreen.tap(m.x, m.y); await settle(page); const t3 = await st(1);
    check('touch: one tap selects, a second sends the row to its depth, a tap on its card brings it back', t1.sel && !t1.out && t2.out && !t3.out, JSON.stringify({ t1, t2, t3 }));
    check('touch: the band says how to send a row to depth, and a button on it brings the row back', await page.evaluate(() => /tap it twice/.test(document.getElementById('dockEmpty').textContent) && !!document.getElementById('backBtn')));
    check('narrow screen: the rows fill the list, no dead strip under them', await page.evaluate(() => { const g = document.querySelector('.grid'), s = document.getElementById('scroller'); return g.getBoundingClientRect().bottom - s.getBoundingClientRect().bottom < 8; }));
  }
  { const lg = await page.evaluate(() => { const bar = document.querySelector('.ramp i').getBoundingClientRect(); return [...document.querySelectorAll('.ramp span')].map(e => { const r = e.getBoundingClientRect(), at = +getComputedStyle(e).getPropertyValue('--at'), km = parseFloat(e.textContent); return { km, want: Math.sqrt(km / 700) * 100, at, inside: r.left >= bar.left - 1 && r.right <= bar.right + 1 }; }); });
    check('legend: each depth figure stands where the colour scale reaches that depth', lg.length === 4 && lg.every(t => Math.abs(t.at - t.want) < 0.2 && t.inside), JSON.stringify(lg)); }
  check('no console or page errors', errors.length === 0, errors.join(' | ').slice(0, 300));
  await ctx.close();
}
await browser.close(); await server.close();

let failed = 0;
for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} [${r.label}] ${r.name}${r.ok || !r.detail ? '' : ' :: ' + r.detail}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
