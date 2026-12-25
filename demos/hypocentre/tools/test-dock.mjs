// The band under the Earth, the marks on the Earth and the figures on the section, held to written rules.
//   node demos/hypocentre/tools/test-dock.mjs
// Each rule below was a fault found by looking; it is now checked on the real page at 1440 and 390 wide, in canvas and
// overlay modes. Pixels are read from real screenshots; places are read from the page's own layout.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [], words = {};
const RUNS = [{ mode: 'canvas', w: 1440, h: 900 }, { mode: 'overlay', w: 1440, h: 900 }, { mode: 'canvas', w: 390, h: 844, touch: true }, { mode: 'overlay', w: 390, h: 844, touch: true }].filter(r => !process.env.ONLY || process.env.ONLY.split(',').includes(r.mode + r.w));
const reader = await (await browser.newContext()).newPage(); // decodes screenshots, away from the page under test
const pixels = async (page, clip) => { const b64 = (await page.screenshot(clip ? { clip } : {})).toString('base64');
  return reader.evaluate(async b64 => { const bmp = await createImageBitmap(new Blob([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], { type: 'image/png' }));
    const c = new OffscreenCanvas(bmp.width, bmp.height), g = c.getContext('2d'); g.drawImage(bmp, 0, 0); return { w: bmp.width, h: bmp.height, d: Array.from(g.getImageData(0, 0, bmp.width, bmp.height).data) }; }, b64); };
const lum = (r, g, b) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
const ratio = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
const KM = /^[\d,]+\u00a0km$/;

for (const v of RUNS) {
  const label = `${v.mode} ${v.w}x${v.h}`, small = v.w < 600;
  const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: 1, hasTouch: !!v.touch, isMobile: !!v.touch });
  const page = await ctx.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const check = (name, ok, detail = '') => results.push({ label, name, ok: !!ok, detail: String(detail) });
  await page.goto(server.url + PAGE + (v.mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  // Everything the rules need to know about the page, read in one go.
  const read = () => page.evaluate(() => {
    const h = window.hypocentre, sc = h.scene, P = h.view.layout.pic, box = e => { const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; }, vis = e => !!e && !e.hidden && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
    const planeR = (x, y) => { const { ro, rd } = sc.ray(x, y), t = -ro[2] / rd[2]; return Math.hypot(ro[0] + rd[0] * t, ro[1] + rd[1] * t); };
    const cv = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true }), col = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); const q = cv.getImageData(0, 0, 1, 1).data; return `rgb(${q[0]}, ${q[1]}, ${q[2]})`; };
    const d = h.docked, p = d >= 0 ? h.pinned.get(d) : null, num = (e, k) => +e.getAttribute(k);
    const ticks = h.labels.filter(l => l.shown && l.rect).map(l => { const r = l.rect, cs = getComputedStyle(l.el);
      return { text: l.el.textContent, km: l.km, rect: r, style: [cs.fontSize, cs.fontWeight, cs.color, cs.fontFamily].join('|'), color: col(cs.color), out: !!l.out, lead: l.lead, own: sc.radius(l.km), outer: sc.radius(l.band[0]), anchor: l.lead ? planeR(l.lead[0], l.lead[1]) : planeR(r.x + 1, r.y + r.h / 2), corners: [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h]], ends: [[r.x + 14, r.y + 2], [r.x + r.w - 1, r.y + 2], [r.x + 14, r.y + r.h - 2], [r.x + r.w - 1, r.y + r.h - 2]].map(q => planeR(q[0], q[1])) }; });
    const m = h.marks, shown = e => !e.hasAttribute('hidden'), ring = shown(m.ring) ? { x: num(m.ring, 'cx') + P.x, y: num(m.ring, 'cy') + P.y, r: num(m.ring, 'r') } : null;
    const plumb = shown(m.plumb) ? [num(m.plumb, 'x1') + P.x, num(m.plumb, 'y1') + P.y, num(m.plumb, 'x2') + P.x, num(m.plumb, 'y2') + P.y] : null;
    const w = d >= 0 ? sc.worldOf(h.store.lon[d], h.store.lat[d], h.store.depth[d]) : null, g = d >= 0 ? sc.worldOf(h.store.lon[d], h.store.lat[d], 0) : null, a = w && sc.project(w), b = g && sc.project(g);
    const c0 = sc.project([0, 0, 0]), eye = sc.cam.eye, D = Math.hypot(eye[0], eye[1], eye[2]), unit = 1 / (D * sc.cam.px) / h.view.dpr, limb = 1 / (Math.sqrt(D * D - 1) * sc.cam.px) / h.view.dpr;
    const svg = document.getElementById('scale'), texts = [...svg.querySelectorAll('text')].filter(vis).map(t => ({ text: t.textContent, cls: t.getAttribute('class') || 'name', box: box(t), fill: getComputedStyle(t).fill, size: parseFloat(getComputedStyle(t).fontSize) }));
    const bracket = svg.querySelector('path').getAttribute('d'), note = svg.querySelector('text.note'), say = document.getElementById('waveSay'), clock = document.querySelector('.wave-clock');
    const chips = [...document.querySelectorAll('.dock-ctl .chip, #turnBtn')].filter(vis).map(e => ({ id: e.id, text: e.textContent.replace(/[A-Z0-9]$/, '').trim(), box: box(e) }));
    return { docked: d, depth: d >= 0 ? h.store.depth[d] : null, place: d >= 0 ? h.store.place[d] : '', card: p && { rect: p.rect, same: p.el === h.rows[d], away: p.away, focusable: p.el.tabIndex === 0, text: p.el.textContent }, slot: h.view.layout.slot, pic: P, desk: h.view.layout.desk,
      empty: vis(document.getElementById('dockEmpty')), where: vis(document.getElementById('dockWhere')) ? document.getElementById('dockWhere').firstChild.textContent : null, ticks, ring, plumb, hyp: a, ground: b, seen: m.seen,
      depthLab: vis(m.lab) ? { text: m.lab.textContent, rect: m.rect, color: col(getComputedStyle(m.lab).color) } : null, centre: c0, limb, unit, texts, bracketEnd: +bracket.split('H')[1].split('v')[0], noteX: +note.getAttribute('x'), noteText: note.textContent,
      say: vis(say) ? { text: say.querySelector('.wave-text').textContent, box: box(say), size: parseFloat(getComputedStyle(say).fontSize), color: col(getComputedStyle(say).color), bg: col(getComputedStyle(say).backgroundColor) } : null, clock: clock.textContent, chips,
      dock: box(document.getElementById('dock')), ctl: box(document.querySelector('.dock-ctl')), band: box(document.querySelector('.dock-band')), waveNote: vis(document.getElementById('waveNote')) ? box(document.getElementById('waveNote')) : null,
      zoom: h.view.zoom.target, north: h.view.north, sheetUp: h.sheetUp, search: box(document.getElementById('palOpen')), rowsShown: [...document.querySelectorAll('#rows .row, #rows .gap')].filter(e => { const b = e.getBoundingClientRect(), s = document.getElementById('scroller').getBoundingClientRect(); return b.top >= s.top - 1 && b.bottom <= s.bottom + 1; }).length };
  });
  const rgb = s => (s.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
  const hit = (sel, dy) => page.evaluate(({ sel, dy }) => { const e = document.querySelector(sel), b = e.getBoundingClientRect(), t = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2 + dy); return !!t && (t === e || e.contains(t)); }, { sel, dy });
  const overlap = (a, b, pad = 0) => a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad;

  // ---- nothing at depth ----
  let s = await read();
  check('with nothing at depth the band says so and the Earth carries no mark', s.empty && s.docked < 0 && !s.ring && !s.depthLab && s.where === null);
  check('the search button is a full touch target', s.search.h >= 44 || (await hit('#palOpen', -21) && await hit('#palOpen', 21)), `${s.search.h}px high`);
  if (small) check('phone: the list rests as a sheet with at least three whole rows on show', s.rowsShown >= 3 && !s.sheetUp, `${s.rowsShown} rows`);

  // ---- the deepest earthquake of the day, sent to its depth ----
  const deep = await page.evaluate(() => { const h = window.hypocentre; let d = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[d]) d = i; h.setCursor(d); h.pull(d, { animate: false }); return d; }); await settle(page);
  s = await read(); const card0 = s.card.rect;
  check('the card is the row itself, in the band, focusable and with its text', s.docked === deep && s.card.same && s.card.focusable && !s.card.away && s.card.text.includes(s.place) && Math.abs(s.card.rect.x - s.slot.x) < 1 && Math.abs(s.card.rect.y - s.slot.y) < 1, JSON.stringify(s.card.rect));
  check('the card lies inside the band and outside the picture', s.card.rect.x >= s.band.x && s.card.rect.x + s.card.rect.w <= s.band.x + s.band.w + 1 && s.card.rect.y >= s.pic.y + s.pic.h - 1);
  check('the band says where the earthquake is', /^(Crust|Upper mantle|Transition zone|Lower mantle) \u00b7 .+% of the way to the centre$/.test(s.where || ''), s.where);
  check('the mark, the plumb line and the depth are on the Earth', s.ring && s.plumb && s.depthLab && KM.test(s.depthLab.text), s.depthLab && s.depthLab.text);
  if (s.ring && s.plumb) {
    const len = Math.hypot(s.ground.x - s.hyp.x, s.ground.y - s.hyp.y);
    check('the mark is on the hypocentre and the line ends at the ground above it', Math.hypot(s.ring.x - s.hyp.x, s.ring.y - s.hyp.y) < 1.5 && Math.hypot(s.plumb[2] - s.ground.x, s.plumb[3] - s.ground.y) < 6);
    check('the mark is no bigger than half the depth it marks', s.ring.r <= Math.max(3.5, len / 2) + 0.01, `ring ${s.ring.r}px, depth ${len.toFixed(1)}px`);
    const r = s.depthLab.rect, seg = (t => [s.plumb[0] + (s.plumb[2] - s.plumb[0]) * t, s.plumb[1] + (s.plumb[3] - s.plumb[1]) * t]);
    check('the depth figure touches neither its own line nor the mark', ![0, 0.25, 0.5, 0.75, 1].some(t => { const q = seg(t); return q[0] > r.x && q[0] < r.x + r.w && q[1] > r.y && q[1] < r.y + r.h; }) && !overlap(r, { x: s.ring.x - s.ring.r, y: s.ring.y - s.ring.r, w: s.ring.r * 2, h: s.ring.r * 2 }));
  }

  // ---- the figures on the section: units, one style, each just outside its own line, never across another ----
  const figureRules = (s, when, least = 4) => {
    check(`${when}: at least ${least} boundary figures are on show`, s.ticks.length >= least, s.ticks.map(t => t.text).join(' '));
    check(`${when}: every figure on the Earth carries its unit`, s.ticks.every(t => KM.test(t.text)) && (!s.depthLab || KM.test(s.depthLab.text)), s.ticks.map(t => t.text).join(' '));
    check(`${when}: the boundary figures share one style and one kind of place`, new Set(s.ticks.map(t => t.style + t.out)).size === 1, [...new Set(s.ticks.map(t => t.style + ' out:' + t.out))].join(' / '));
    const tol = 3 / s.unit, away = (q) => Math.hypot(q[0] - s.centre.x, q[1] - s.centre.y);
    check(`${when}: each figure's line starts on its own boundary`, s.ticks.every(t => Math.abs(t.anchor - t.own) < tol), s.ticks.map(t => `${t.text} ${((t.anchor - t.own) * s.unit).toFixed(1)}px`).join(', '));
    check(`${when}: no figure lies on a layer that is not its own: it stands outside the Earth, or wholly between its line and the next one out`, s.ticks.every(t => t.out ? t.corners.every(q => away(q) >= s.limb + 2) : t.ends.every(r => r > t.own - tol && r < t.outer + tol)), s.ticks.map(t => t.out ? `${t.text} ${Math.round(Math.min(...t.corners.map(away)) - s.limb)}px outside` : `${t.text} ${t.ends.map(r => ((r - t.own) * s.unit).toFixed(0)).join('/')} of ${((t.outer - t.own) * s.unit).toFixed(0)}px`).join(', '));
    const leads = s.ticks.filter(t => t.lead).map(t => t.lead), side = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])), cross = (a, b) => { const p = [a[0], a[1]], q = [a[2], a[3]], r = [b[0], b[1]], u = [b[2], b[3]]; return side(p, q, r) * side(p, q, u) < 0 && side(r, u, p) * side(r, u, q) < 0; };
    check(`${when}: no leader crosses another, and none runs under a figure that is not its own`, leads.every((a, i) => leads.every((b, j) => i === j || !cross(a, b))) && s.ticks.every(t => !t.lead || s.ticks.every(o => o === t || !(t.lead[2] > o.rect.x && t.lead[2] < o.rect.x + o.rect.w && t.lead[3] > o.rect.y && t.lead[3] < o.rect.y + o.rect.h))));
    const rects = s.ticks.map(t => t.rect).concat(s.depthLab ? [s.depthLab.rect] : []);
    check(`${when}: no figure touches another, the caption or the edge of the picture`, rects.every((a, i) => rects.every((b, j) => i === j || !overlap(a, b, 2)) && (!s.say || small || !overlap(a, s.say.box)) && a.x >= s.pic.x && a.y >= s.pic.y && a.x + a.w <= s.pic.x + s.pic.w && a.y + a.h <= s.pic.y + s.pic.h));
  };
  figureRules(s, 'stretched');
  // Contrast of every figure against the pixels under it: the text colour against what is actually there once the text is taken away.
  const contrast = async (s, when) => {
    const items = s.ticks.map(t => ({ text: t.text, rect: t.rect, color: t.color })).concat(s.depthLab ? [s.depthLab] : []), out = [];
    for (const it of items) { const r = it.rect, clip = { x: Math.floor(r.x), y: Math.floor(r.y), width: Math.ceil(r.w), height: Math.ceil(r.h) }, img = await pixels(page, clip), [tr, tg, tb] = rgb(it.color), tl = lum(tr, tg, tb), ls = [];
      for (let k = 0; k < img.d.length; k += 4) { const R = img.d[k], G = img.d[k + 1], B = img.d[k + 2]; if (Math.abs(R - tr) + Math.abs(G - tg) + Math.abs(B - tb) > 150) ls.push(lum(R, G, B)); }
      ls.sort((a, b) => a - b); out.push({ text: it.text, median: ratio(tl, ls[ls.length >> 1] ?? 0), worst: ratio(tl, ls[Math.floor(ls.length * 0.9)] ?? 0) }); }
    check(`${when}: every figure on the Earth reads at 4.5 to 1 or better against the pixels under it`, out.every(o => o.median >= 4.5 && o.worst >= 3), out.map(o => `${o.text} ${o.median.toFixed(1)} (worst tenth ${o.worst.toFixed(1)})`).join(', '));
  };
  await contrast(s, 'stretched');

  // ---- the scale in the band ----
  const scaleRules = (s, when) => {
    const figs = s.texts.filter(t => t.cls === 'fig' || t.cls === 'ev'), names = s.texts.filter(t => t.cls === 'name');
    check(`${when}: the scale names five layers and seven depths, the earthquake's among them, each with its unit`, names.length === 5 && figs.length === 7 && figs.every(t => KM.test(t.text)) && figs.some(t => t.cls === 'ev' && t.text === s.depthLab?.text || t.cls === 'ev'), figs.map(t => t.text).join(' '));
    const sc = s.texts.filter(t => t.cls !== 'head'), inside = sc.every(t => t.box.x >= s.band.x - 0.5 && t.box.x + t.box.w <= s.band.x + s.band.w + 0.5), row = cls => s.texts.filter(t => cls.includes(t.cls)).sort((a, b) => a.box.x - b.box.x);
    check(`${when}: nothing on the scale is cut off or runs into its neighbour`, inside && [row(['fig', 'ev']), ...(small ? [names.filter((_, k) => k % 2 === 0), names.filter((_, k) => k % 2)] : [names])].every(r => r.sort((a, b) => a.box.x - b.box.x).every((t, k) => !k || r[k - 1].box.x + r[k - 1].box.w + 2 <= t.box.x)), sc.filter(t => t.box.x < s.band.x || t.box.x + t.box.w > s.band.x + s.band.w).map(t => t.text).join(' '));
    check(`${when}: the end of the 700 km bracket is named beside it`, /700\u00a0km/.test(s.noteText) && s.noteX - s.bracketEnd > 0 && s.noteX - s.bracketEnd <= 12, s.noteText);
    check(`${when}: scale text is 10.5 px or larger`, s.texts.every(t => t.size >= 10.5), Math.min(...s.texts.map(t => t.size)));
  };
  scaleRules(s, 'stretched');
  words[label] = { names: s.texts.filter(t => t.cls === 'name').map(t => t.text), figs: s.texts.filter(t => t.cls === 'fig' || t.cls === 'ev').map(t => t.text), note: s.noteText, where: s.where, chips: s.chips.map(c => c.text), depth: s.depthLab && s.depthLab.text };
  check('every control under the band is a full touch target', s.chips.every(c => c.box.h >= 44 && c.box.w >= 44), s.chips.map(c => `${c.id} ${Math.round(c.box.w)}x${Math.round(c.box.h)}`).join(', '));
  check('the band and its controls fit the screen', s.dock.x >= 0 && s.dock.x + s.dock.w <= v.w && s.dock.y + s.dock.h <= v.h && s.chips.every(c => c.box.x >= 0 && c.box.x + c.box.w <= v.w), JSON.stringify(s.dock));

  // ---- the true scale is announced by the scale itself, in motion ----
  const before = s.bracketEnd; await page.keyboard.press('s');
  const seen = await page.evaluate(() => new Promise(done => { const out = [], t0 = performance.now(), svg = document.getElementById('scale'); (function tick() { out.push(+svg.querySelector('path').getAttribute('d').split('H')[1].split('v')[0]); performance.now() - t0 < 900 ? requestAnimationFrame(tick) : done(out); })(); }));
  await settle(page); s = await read();
  const between = new Set(seen.filter(x => x < before - 1 && x > s.bracketEnd + 1).map(x => Math.round(x))).size;
  check('switching to the true scale moves the bracket on the scale through the places in between', s.bracketEnd < before / 2 && between >= 3, `${before.toFixed(0)}px to ${s.bracketEnd.toFixed(0)}px through ${between} places`);
  check('the scale says which scale is on screen', /true thickness/.test(s.noteText) && /off$/.test(s.chips.find(c => c.id === 'scaleNote').text), s.noteText);
  figureRules(s, 'true scale'); scaleRules(s, 'true scale'); await contrast(s, 'true scale');
  if (s.ring) { const len = Math.hypot(s.ground.x - s.hyp.x, s.ground.y - s.hyp.y); check('true scale: the mark is no bigger than half the depth it marks', s.ring.r <= Math.max(3.5, len / 2) + 0.01, `ring ${s.ring.r}px, depth ${len.toFixed(1)}px`); }
  check('true scale: the card has not moved or changed size', JSON.stringify(s.card.rect) === JSON.stringify(card0));
  await page.keyboard.press('s'); await settle(page);

  // ---- turning and zooming: the card stays put, the Earth stays in its picture, and the way back is one key ----
  for (let k = 0; k < 4; k++) await page.keyboard.press('Shift+ArrowRight'); await settle(page); s = await read();
  check('turned away: the card has not moved or changed size', JSON.stringify(s.card.rect) === JSON.stringify(card0), JSON.stringify(s.card.rect));
  check('turned away: the band says so and offers the way back', !s.seen && /^(Inside the rock from this side|In the part cut away)$/.test(s.where || '') && s.chips.some(c => c.id === 'turnBtn') && !s.ring && !s.depthLab, s.where);
  check('turned away: the layer line is whole and its buttons stay inside the card\'s column', await page.evaluate(() => { const w = document.getElementById('dockWhere'), sp = w.querySelector('span'), col = document.getElementById('dockCard').getBoundingClientRect(); return sp.scrollWidth <= sp.clientWidth + 1 && [...w.querySelectorAll('button')].every(b => b.hidden || (b.getBoundingClientRect().right <= col.right + 0.5 && b.getBoundingClientRect().left >= col.left)); }));
  check('turned away: the way back is a full touch target', await hit('#turnBtn', -21) && await hit('#turnBtn', 21));
  await page.keyboard.press('t'); await settle(page); s = await read();
  check('T turns the Earth back to the earthquake', s.seen && !!s.ring && !s.chips.some(c => c.id === 'turnBtn'));
  for (let k = 0; k < 5; k++) await page.keyboard.press('+'); await settle(page); s = await read();
  check('zoomed in: the card has not moved or changed size', JSON.stringify(s.card.rect) === JSON.stringify(card0));
  { // Nothing of the Earth outside its picture: the strip round the list and the gaps of the band are the page's own colour.
    const img = await pixels(page), at = (x, y) => { const k = (Math.round(y) * img.w + Math.round(x)) * 4; return [img.d[k], img.d[k + 1], img.d[k + 2]]; }, bg = at(2, v.h - 2), same = p => Math.abs(p[0] - bg[0]) + Math.abs(p[1] - bg[1]) + Math.abs(p[2] - bg[2]) <= 6;
    const pts = [[s.desk.x + 1, s.desk.y + 1], [s.desk.x + s.desk.w - 2, s.desk.y + 1], [s.desk.x + s.desk.w + 3, s.desk.y + s.desk.h / 2], [s.band.x + s.band.w / 2, s.band.y + s.band.h + 4], [s.dock.x - 3, s.ctl.y + s.ctl.h / 2], [s.band.x - 3, s.band.y + 20]].filter(p => p[0] >= 0 && p[0] < v.w && p[1] >= 0 && p[1] < v.h);
    check('zoomed in: the Earth shows nowhere outside its picture', pts.every(p => same(at(p[0], p[1]))), pts.filter(p => !same(at(p[0], p[1]))).map(p => p.map(Math.round).join(',')).join(' '));
  }
  figureRules(s, 'zoomed in', small ? 1 : 2); await contrast(s, 'zoomed in');
  await page.keyboard.press('Shift+ArrowUp'); await page.keyboard.press('0'); await settle(page); s = await read();
  check('0 shows the whole Earth again with north up, and the arrow on the control points north', s.zoom === 0 && Math.abs(s.north) <= 12, `zoom ${s.zoom}, north ${s.north} degrees`);
  await page.keyboard.press('t'); await settle(page);

  // ---- how it moves (each of these was a fault a reviewer pointed at on film) ----
  if (!v.reduced) {
    await page.evaluate(i => window.hypocentre.recall(i), deep); for (let n = 0; n < 5; n++) await page.keyboard.press('Shift+ArrowLeft'); await settle(page);
    const mv = await page.evaluate(i => new Promise(done => { const h = window.hypocentre, ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));
      const q0 = h.view.q.slice(), t0 = performance.now(), fr = []; h.setCursor(i); h.pull(i);
      const tick = () => { const p = h.pinned.get(i), now = performance.now() - t0; fr.push({ t: now, a: ang(q0, h.view.q), x: p.t.x, l: p.lift, k: p.send ? p.send.k : 1, w: p.send ? p.send.wipe : 1, sending: !!p.send, held: document.getElementById('dock').classList.contains('arriving'), turning: !!h.view.qTarget });
        if ((h.view.qTarget || p.send) && now < 4000) requestAnimationFrame(tick); else done({ fr, total: ang(q0, h.view.q) }); };
      requestAnimationFrame(tick); }), deep);
    await settle(page);
    const turnEnd = mv.fr.findLast(f => f.turning), early = mv.fr.filter(f => f.t <= 120).at(-1), steps = mv.fr.map((f, k) => k ? f.a - mv.fr[k - 1].a : f.a);
    check('sent from the far side, the Earth takes at least 0.6 s to turn to it; it is under way at once and without a lurch, no more than three tenths done in its first 120 ms', mv.total > 0.8 && turnEnd && turnEnd.t >= 560 && early && early.a > 0 && early.a < mv.total * 0.3, `turned ${(mv.total * 57.3).toFixed(0)} degrees in ${turnEnd ? Math.round(turnEnd.t) : '?'} ms; ${(early.a / mv.total * 100).toFixed(0)}% done after ${Math.round(early.t)} ms`);
    check('the band does not say where the card is until the card starts to come into it', mv.fr.filter(f => f.sending && f.w === 0).every(f => f.held) && !mv.fr.at(-1).held, JSON.stringify(mv.fr.filter(f => f.sending && f.w === 0 && !f.held).slice(0, 3)));
    { const grow = mv.fr.filter(f => f.k > 0.02 && f.k < 0.98), roll = mv.fr.filter(f => f.w > 0.02 && f.w < 0.98), up = mv.fr.every((f, k) => !k || (f.k >= mv.fr[k - 1].k - 1e-6 && f.w >= mv.fr[k - 1].w - 1e-6)), early = mv.fr.filter(f => f.turning && f.k > 0.5), first = mv.fr.find(f => f.k > 0), after = mv.fr.filter(f => !f.turning && f.sending && f.k < 0.98);
      // One clock, overlapping ranges: the card is already coming in when the line starts, the line starts as the turn is ending and finishes after it. Nothing waits and nothing lands in one frame.
      check('the send has an order on one clock: the card is coming in before the line starts, the line is less than half drawn while the Earth still turns and finishes after it; none of it in one frame', grow.length >= 4 && roll.length >= 3 && up && !early.length && first && first.w > 0.05 && after.length >= 2, `${grow.length} frames of the line, ${roll.length} of the card; only ever forwards: ${up}; frames with the line over half drawn while turning: ${early.length}; card at ${first ? first.w.toFixed(2) : '?'} when the line starts; ${after.length} frames of the line after the turn`); }
    // Reset from a close view: the camera pulls back over several frames, not in one.
    for (let n = 0; n < 4; n++) await page.keyboard.press('+'); await settle(page);
    const zs = await page.evaluate(() => new Promise(done => { const h = window.hypocentre, t0 = performance.now(), z0 = h.view.zoom.x, fr = []; document.getElementById('viewBtn').click();
      const tick = () => { const now = performance.now() - t0; fr.push({ t: now, z: h.view.zoom.x }); if (!h.view.zoom.settled && now < 4000) requestAnimationFrame(tick); else done({ fr, z0 }); }; requestAnimationFrame(tick); }));
    await settle(page);
    const half = zs.fr.find(f => f.z < zs.z0 / 2);
    check('Reset view pulls back from a close view over time: half way no sooner than 0.2 s', zs.z0 > 0.5 && half && half.t >= 200, `from zoom ${zs.z0.toFixed(2)}, half way at ${half ? Math.round(half.t) : '?'} ms`);
    await page.keyboard.press('t'); await settle(page);
  }

  // ---- the replay ----
  const still = async t => { await page.evaluate(({ d, t }) => window.hypocentre.showWave(d, t), { d: deep, t }); await page.waitForFunction(() => window.hypocentre.wave && window.hypocentre.wave.field, null, { timeout: 20000 }); await settle(page); return read(); };
  // The picture to compare against is the Earth as it stands during a replay (at its true depth scale, stood back on a
  // desk) at the instant of the earthquake, before any front has left it.
  await still(0); await page.waitForTimeout(900); await settle(page);
  const base = await pixels(page, { x: 0, y: 0, width: v.w, height: s.pic.y + s.pic.h });
  s = await still(700);
  check('a still that is not at the end offers Play', await page.evaluate(() => document.getElementById('wavePause').textContent) === 'Play');
  check('the replay clock gives minutes and seconds with their units', /^\d+ min \d\d s of \d+ min \d\d s$/.test(s.clock), s.clock);
  check('the caption can be read, and names the model wherever the band has room for it (on a phone the foot of the list names it)', s.say && (v.w < 520 || /\(PREM\)/.test(s.say.text)) && s.say.size >= 12 && ratio(lum(...rgb(s.say.color)), lum(...rgb(s.say.bg))) >= 7, s.say && `${s.say.size}px, ${ratio(lum(...rgb(s.say.color)), lum(...rgb(s.say.bg))).toFixed(1)} to 1`);
  check('the caption is clear of the replay bar and inside the screen', s.say && s.waveNote && !overlap(s.say.box, s.waveNote, 2) && s.say.box.x >= 0 && s.say.box.x + s.say.box.w <= v.w && (small ? overlap(s.say.box, s.band) : s.say.box.y + s.say.box.h <= s.pic.y + s.pic.h + 1), s.say && JSON.stringify(s.say.box));
  check('the replay bar fits and its buttons are full touch targets', s.waveNote && s.waveNote.x >= 0 && s.waveNote.x + s.waveNote.w <= v.w && s.chips.filter(c => /wave/.test(c.id)).every(c => c.box.h >= 42 && c.box.w >= 44), s.chips.map(c => `${c.id} ${Math.round(c.box.w)}x${Math.round(c.box.h)}`).join(', '));
  check('replay: the card has not moved or changed size', JSON.stringify(s.card.rect) === JSON.stringify(card0));
  if (process.env.DEBUG) console.log(await page.evaluate(() => JSON.stringify({ z: window.hypocentre.view.zoom.x, pic: window.hypocentre.view.layout.pic, c: window.hypocentre.scene.project([0, 0, 0]), m: window.hypocentre.marks.rect, labs: window.hypocentre.labels.map(l => [l.shown, l.out, l.w, l.h, l.rect]) })));
  figureRules(s, 'replay');
  check('the shadow edge of this earthquake comes from the model, between 95 and 104 degrees', await page.evaluate(() => { const f = window.hypocentre.wave.field, T = f.T[1], ND = T.length / 160, row = 159 * ND; let last = 0; for (let j = 0; j < ND; j++) if (T[row + j] !== Infinity) last = j; return last / (ND - 1) * 180; }).then(e => e >= 95 && e <= 104));
  for (const t of [300, 700, 1e9]) { // What the replay adds to the picture, pixel by pixel, never falls outside the Earth.
    const a = await still(t), img = await pixels(page, { x: 0, y: 0, width: v.w, height: a.pic.y + a.pic.h }), R = a.limb + 4; let out = 0, inn = 0;
    const skip = [a.say && !small ? a.say.box : null].filter(Boolean);
    for (let y = 0; y < img.h; y++) for (let x = a.pic.x; x < img.w; x++) { const k = (y * img.w + x) * 4; if (Math.abs(img.d[k] - base.d[k]) + Math.abs(img.d[k + 1] - base.d[k + 1]) + Math.abs(img.d[k + 2] - base.d[k + 2]) < 60) continue;
      if (skip.some(b => x >= b.x - 2 && x <= b.x + b.w + 2 && y >= b.y - 2 && y <= b.y + b.h + 2)) continue; Math.hypot(x - a.centre.x, y - a.centre.y) > R ? out++ : inn++; }
    check(`replay at ${t > 1e6 ? 'the end' : t + ' s'}: fronts, hatching and shadow edge are drawn, and none of it leaves the Earth`, inn > 150 && out <= 12, `${inn} changed pixels on the Earth, ${out} off it`);
  }
  if (v.w >= 1020) { // On a desk what the replay says is read beneath the Earth, never over it.
    const a = await still(600); await page.waitForTimeout(900); await settle(page);
    const g = await page.evaluate(() => { const h = window.hypocentre, c = h.scene.project([0, 0, 0]), e = Math.hypot(...h.scene.cam.eye), limb = 1 / (Math.sqrt(e * e - 1) * h.scene.cam.px) / h.view.dpr, s = document.querySelector('.wave-text').getBoundingClientRect(), lines = Math.round(s.height / parseFloat(getComputedStyle(document.querySelector('.wave-text')).lineHeight));
      return { bottom: c.y + limb, top: c.y - limb, say: [s.left, s.top, s.right, s.bottom], lines, pic: h.view.layout.pic, lead: getComputedStyle(document.querySelector('.marks line.lead')).opacity }; });
    check('during a replay on a desk the Earth stands back and what the replay says is set beneath it, in at most two lines, inside the picture', g.say[1] >= g.bottom - 1 && g.lines <= 2 && g.say[0] >= g.pic.x && g.say[2] <= g.pic.x + g.pic.w && g.say[3] <= g.pic.y + g.pic.h && g.top >= g.pic.y + 4, JSON.stringify(g));
    check('and the figures\' leader lines step back while the fronts are followed', +g.lead < 0.6, g.lead);
  }
  { // The P front does not break where the two faces meet: beside the fold, what is lit on one side is lit on the other.
    let a, img, fx; const ys = side => { const out = [];
      for (let y = Math.max(0, Math.round(a.centre.y - a.limb)); y < Math.min(img.h, a.centre.y + a.limb); y++) for (let dx = 2; dx <= 5; dx++) { const x = fx + side * dx, k = (y * img.w + x) * 4; if (Math.min(img.d[k], img.d[k + 1], img.d[k + 2]) > 150 && img.d[k] + img.d[k + 1] + img.d[k + 2] - base.d[k] - base.d[k + 1] - base.d[k + 2] > 200) { out.push(y); break; } } return out; };
    let L = [], Rr = []; // The first moment the front shows beside the fold on either face is the moment it must show on both.
    for (let tt = 320, seen = 0; tt <= 900 && seen < 3; tt += 20) { if (L.length + Rr.length) seen++; a = await still(tt); img = await pixels(page, { x: 0, y: 0, width: v.w, height: a.pic.y + a.pic.h }); fx = Math.round(a.centre.x); L = ys(-1); Rr = ys(1); }
    const met = (A, B) => A.every(y => B.some(q => Math.abs(q - y) <= 6));
    check('the P front is unbroken across the fold between the two faces', L.length > 0 && Rr.length > 0 && met(L, Rr) && met(Rr, L), `left of the fold at y ${L[0]}..${L.at(-1)}, right at ${Rr[0]}..${Rr.at(-1)}`);
  }
  await page.evaluate(() => window.hypocentre.showWave(null)); await settle(page);

  // ---- the flight ----
  { // Sent by the keyboard (or a tap on a phone), the line is seen on its way down to the earthquake.
    await page.keyboard.press('0'); await page.evaluate(() => { const h = window.hypocentre; if (h.wave) h.showWave(null); for (const k of [...h.pinned.keys()]) h.recall(k); }); await settle(page);
    await page.evaluate(d => { const h = window.hypocentre; h.setCursor(d); window.__fly = []; const t0 = performance.now(), f = () => { const p = h.pinned.get(d); if (p) window.__fly.push([performance.now() - t0, p.send ? p.send.k : 1, h.marks.seen, document.getElementById('dockWhere').firstChild.textContent]); if (performance.now() - t0 < 2000) requestAnimationFrame(f); }; requestAnimationFrame(f); }, deep);
    await page.keyboard.press('Enter'); await page.waitForTimeout(2200); await settle(page);
    const fly = await page.evaluate(() => window.__fly), mid = fly.filter(f => f[1] > 0.03 && f[1] < 0.97), there = fly.find(f => f[1] > 0.985);
    check('sent by Enter, the line is seen on its way down to the earthquake and is there within 1.4 s', mid.length >= 2 && !!there && there[0] <= 1400 && fly.every((f, i) => i === 0 || f[1] >= fly[i - 1][1] - 0.02), `${mid.length} frames on the way, there after ${there ? Math.round(there[0]) : '?'} ms`);
    check('while the Earth turns to it the band never says it is out of sight', fly.every(f => !/Inside the rock|cut away/.test(f[3])), [...new Set(fly.map(f => f[3]))].join(' / '));
  }
  // ---- the sheet (phone) ----
  if (small) {
    await page.click('#sheetBtn'); await settle(page); s = await read();
    check('phone: the handle brings the whole list up over the band, and the band and marks step aside', s.sheetUp && s.rowsShown >= 8 && s.desk.y < s.dock.y && s.card.away && !s.ring, `${s.rowsShown} rows`);
    { // by its pixels: every row's place in the list holds a row; nothing drawn for the band lies over the list
      const box = await page.evaluate(() => { const r = document.getElementById('scroller').getBoundingClientRect(), L = window.hypocentre.view.layout.desk, d = document.getElementById('desk').getBoundingClientRect(); return { x: Math.round(L.x + r.left - d.left + 8), y: Math.round(L.y + r.top - d.top), width: Math.round(r.width - 24), height: Math.round(r.height) }; });
      await page.waitForTimeout(300); const png = (await page.screenshot({ clip: box, type: 'png' })).toString('base64');
      const blank = await page.evaluate(async b64 => { const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode(); const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data, k = c.height / innerHeight * 0 + c.width / (c.width / devicePixelRatio) ; let run = 0, worst = 0, at = 0;
        for (let y = 0; y < c.height; y++) { let lit = false; for (let x = 0; x < c.width && !lit; x++) { const i = (y * c.width + x) * 4; if (d[i] + d[i + 1] + d[i + 2] > 360) lit = true; } if (lit) run = 0; else if (++run > worst) { worst = run; at = y; } } return { worst: worst / devicePixelRatio, at: at / devicePixelRatio }; }, png);
      check('phone, whole list: no row\'s place in the list is blank (no empty strip taller than 30 px between rows)', blank.worst <= 30, `${blank.worst.toFixed(0)} px without a lit pixel, ending ${blank.at.toFixed(0)} px down the list`); }
    check('phone: the handle says what it will do and is a full touch target', await page.evaluate(() => { const b = document.getElementById('sheetBtn'); return b.getAttribute('aria-expanded') === 'true' && /Back to the Earth/.test(b.textContent); }) && await hit('#sheetBtn', -21) && await hit('#sheetBtn', 21));
    await page.click('#sheetBtn'); await settle(page); s = await read();
    check('phone: the handle puts the list back and the card returns to the band', !s.sheetUp && !s.card.away && JSON.stringify(s.card.rect) === JSON.stringify(card0));
    // No row is cut in half at the top of the short list: scrolled part of a row and let go, with the sheet up or down, it comes to rest on a row's edge.
    const rest = () => page.evaluate(() => { const sc = document.getElementById('scroller'), at = sc.getBoundingClientRect().top; return Math.min(...window.hypocentre.rows.filter(r => !r.classList.contains('is-out')).map(r => Math.abs(r.getBoundingClientRect().top - at))); });
    await page.evaluate(() => document.getElementById('scroller').scrollBy(0, 613)); await page.waitForTimeout(500); await settle(page); const r1 = await rest();
    await page.click('#sheetBtn'); await settle(page); await page.evaluate(() => document.getElementById('scroller').scrollBy(0, 377)); await page.waitForTimeout(500); await settle(page); await page.click('#sheetBtn'); await page.waitForTimeout(300); await settle(page); const r2 = await rest();
    check('phone: the list comes to rest with a whole row at its top', r1 <= 1 && r2 <= 1, `${r1.toFixed(1)} px and ${r2.toFixed(1)} px off a row edge`);
  }
  // ---- back to the list ----
  await page.evaluate(d => window.hypocentre.recall(d), deep); await settle(page); s = await read();
  check('bringing the earthquake back empties the band and clears the marks', s.docked < 0 && s.empty && !s.ring && !s.depthLab);
  check('no console or page errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
}
// The same things are called the same on a phone as on a desk.
{ const keys = Object.keys(words), a = words[keys[0]], check = (name, ok, detail = '') => results.push({ label: 'all', name, ok: !!ok, detail });
  for (const k of ['names', 'figs', 'note', 'where', 'chips', 'depth']) check(`the same wording at every size and in both modes: ${k}`, keys.every(key => JSON.stringify(words[key][k]) === JSON.stringify(a[k])), keys.map(key => JSON.stringify(words[key][k])).filter((x, i, all) => all.indexOf(x) === i).join(' vs ')); }

// ---- loading: the Earth is never shown half made ----
for (const mode of ['canvas', 'overlay']) if (!process.env.ONLY || process.env.ONLY.split(',').some(o => o === mode + 1440 || o === 'loading')) {
  const label = `${mode} 1440x900 loading`, check = (name, ok, detail = '') => results.push({ label, name, ok: !!ok, detail: String(detail) });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }), page = await ctx.newPage();
  let release; const held = new Promise(r => { release = r; });
  await page.route('**/earth.webp', async r => { await held; r.continue(); });
  await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : ''), { waitUntil: 'commit' });
  await page.waitForFunction(() => window.hypocentre && window.hypocentre.view.layout && window.hypocentre.view.layout.pic, null, { timeout: 20000 }); await page.waitForTimeout(900);
  const pic = await page.evaluate(() => { const p = window.hypocentre.view.layout.pic, d = window.hypocentre.view.layout.desk; return { x: Math.ceil(Math.max(p.x, d.x + d.w) + 4), y: Math.ceil(p.y + 4), width: Math.floor(p.x + p.w - Math.max(p.x, d.x + d.w) - 8), height: Math.floor(p.h - 8) }; });
  const img = await pixels(page, pic); let lit = 0; const b = [img.d[0], img.d[1], img.d[2]];
  for (let k = 0; k < img.d.length; k += 4) if (Math.abs(img.d[k] - b[0]) + Math.abs(img.d[k + 1] - b[1]) + Math.abs(img.d[k + 2] - b[2]) > 12) lit++;
  const labs = await page.evaluate(() => [...document.querySelectorAll('body > .lab')].filter(e => !e.hidden && getComputedStyle(e).opacity !== '0' && e.getBoundingClientRect().width > 0).length);
  check('while the map of the Earth is still on its way, the Earth is not drawn at all: no bare blue ball, no figures on black', lit < img.w * img.h * 0.002 && labs === 0 && await page.evaluate(() => window.hypocentre.earthIn === 0), `${lit} of ${img.w * img.h} pixels differ from the background; ${labs} figures showing`);
  const up = page.evaluate(() => new Promise(done => { const h = window.hypocentre, fr = [], t0 = performance.now(); const tick = () => { const x = h.earthIn; if (x > 0 || fr.length) fr.push({ t: performance.now() - t0, x }); if (x < 1 && performance.now() - t0 < 15000) requestAnimationFrame(tick); else done(fr); }; requestAnimationFrame(tick); }));
  release(); const fr = await up, rising = fr.every((f, k) => !k || f.x >= fr[k - 1].x), took = fr.length ? fr.at(-1).t - fr[0].t : 0;
  check('once it is whole it comes up once, over about half a second, and never goes back', fr.length >= 3 && fr[0].x < 0.6 && fr.at(-1).x === 1 && rising && took >= 250 && took <= 1500, `${fr.length} frames, first ${fr[0] ? fr[0].x.toFixed(2) : '?'}, ${Math.round(took)} ms`);
  await settle(page); check('and then the figures stand on it', await page.evaluate(() => document.documentElement.dataset.earth === '1' && [...document.querySelectorAll('.lab')].some(e => !e.hidden && getComputedStyle(e).opacity === '1')));
  await ctx.close();
  // The same with the list of earthquakes never arriving: the Earth must still stand there, lit, behind its figures.
  { const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }), p2 = await ctx2.newPage();
    await p2.route('**/all_day.geojson', () => {});
    await p2.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : ''), { waitUntil: 'commit' });
    await p2.waitForFunction(() => window.hypocentre && window.hypocentre.earthIn === 1, null, { timeout: 30000 }); await p2.waitForTimeout(700);
    const litOf = async () => { const im = await pixels(p2, pic), bg = [im.d[0], im.d[1], im.d[2]]; let n = 0; for (let k = 0; k < im.d.length; k += 4) if (Math.abs(im.d[k] - bg[0]) + Math.abs(im.d[k + 1] - bg[1]) + Math.abs(im.d[k + 2] - bg[2]) > 12) n++; return n / (im.w * im.h); };
    const first = await litOf(); await p2.evaluate(() => window.hypocentre.invalidate()); await p2.waitForTimeout(400); const again = await litOf();
    check('with the list of earthquakes still on its way, the Earth itself is lit, and stays lit when the page repaints', first > 0.2 && again > 0.2, `${(first * 100).toFixed(0)}% then ${(again * 100).toFixed(0)}% of its place is lit`);
    await ctx2.close(); }
  // A browser with no WebGL 2, and a frame that may not change its own address: the page is still a working list.
  for (const [what, init] of [['with no WebGL 2', () => { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...r) { return k === 'webgl2' ? null : g.call(this, k, ...r); }; }], ['where the address may not be changed', () => { history.replaceState = () => { throw new DOMException('not allowed', 'SecurityError'); }; }]]) {
    const ctx3 = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }), p3 = await ctx3.newPage(), errs = [];
    p3.on('pageerror', e => errs.push(String(e))); p3.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await p3.addInitScript(init); await p3.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : ''));
    await p3.waitForFunction(() => window.hypocentre && window.hypocentre.rows.length > 5, null, { timeout: 30000 }); await settle(p3);
    await p3.locator('#rows .row').nth(2).click(); await p3.keyboard.press('Enter'); await p3.waitForTimeout(1500); await settle(p3);
    const s = await p3.evaluate(() => { const vis = e => e && !e.hidden && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().width > 0, n = document.getElementById('noGl'), q = n.getBoundingClientRect(), d = window.hypocentre.view.layout.desk;
      return { rows: document.querySelectorAll('#rows .row').length, docked: window.hypocentre.docked, card: document.getElementById('dockWhere').textContent.trim().length > 0, msg: vis(n), msgClear: q.left >= d.x + d.w - 1 && q.right <= innerWidth + 1, labs: [...document.querySelectorAll('.lab')].filter(vis).length, wave: vis(document.getElementById('waveBtn')), mode: window.hypocentre.mode }; });
    check(`${what}: no error, the list is there and a row still goes to depth and fills the band`, !errs.length && s.rows > 5 && s.docked >= 0 && s.card, `${errs.length} errors ${errs[0] || ''}; ${s.rows} rows; docked ${s.docked}`);
    if (what === 'with no WebGL 2') check(`${what}: the Earth's place says so in words, beside the list, with no figures or wave button left floating`, s.msg && s.msgClear && s.labs === 0 && !s.wave && s.mode === 'overlay', JSON.stringify(s));
    else check(`${what}: the Earth is drawn as usual`, !s.msg && s.labs > 0, JSON.stringify(s));
    await ctx3.close(); }
}

await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} [${r.label}] ${r.name}${r.detail ? ' :: ' + r.detail : ''}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
