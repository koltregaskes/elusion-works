// Hypocentre: state, the event table, and the two presenters that put live rows into the 3D scene.
import { createPalette, fuzzy } from './palette.js';
import { createScene, depthColour, DEPTH_RAMP, CAM_DIR, OFF_FACE as OFF_FACE_S } from './scene.js';
const OFF_FACE = +OFF_FACE_S;
import { Spring, unit, cross, dot, norm, qmul, qnorm, qaxis, qbasis, slerp, qangle, m3v, qmat3, RAD, EARTH_KM } from './math.js';
import { occluded } from './solid.js';
import { tracing, arrival } from './rays.js';

const $ = id => document.getElementById(id);
const canvas = $('stage'), desk = $('desk'), rowsEl = $('rows'), scroller = $('scroller'), grid = $('grid');
const params = new URLSearchParams(location.search);
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)'), narrow = matchMedia('(max-width: 1019px)');
Spring.instant = reducedMotion.matches; reducedMotion.addEventListener('change', () => { Spring.instant = reducedMotion.matches; });
const css = (r, g, b) => `rgb(${Math.round(r * 255)} ${Math.round(g * 255)} ${Math.round(b * 255)})`;
document.documentElement.style.setProperty('--ramp', `linear-gradient(90deg, ${DEPTH_RAMP.map(s => `${css(s[1], s[2], s[3])} ${(Math.sqrt(s[0] / 700) * 100).toFixed(1)}%`).join(', ')})`);

const scene = createScene(canvas);
// HTML-in-Canvas: the desk becomes a child of the canvas and is drawn by WebGL. Without it the desk stays an ordinary element on top.
const HIC = scene.live && params.get('hic') !== '0' && typeof scene.gl.texElementSubImage2D === 'function' && typeof canvas.updateElementGeometry === 'function';
document.documentElement.dataset.mode = HIC ? 'canvas' : 'overlay';
// No WebGL 2: the list, the search and the figures go on working; the Earth's place says plainly why it is empty.
if (!scene.live) { document.documentElement.dataset.gl = '0'; $('noGl').hidden = false; }
if (HIC) { desk.setAttribute('drawable', ''); canvas.appendChild(desk); }

// ---------- state ----------
const store = { n: 0, id: [], time: null, mag: null, depth: null, lon: null, lat: null, place: [], net: [], meta: null };
const subduction = []; // [lonA, latA, lonB, latB] for choosing a section across the nearest trench
const view = { q: [0, 0, 0, 1], qTarget: null, zoom: new Spring(0, { stiffness: 220 }), cut: params.get('cut') !== '0', stretch: new Spring(params.get('true') === '1' ? 0 : 1, { stiffness: 170 }), layout: null, dpr: 1, w: 1, h: 1 };
const rows = []; // row element per event index
const tiles = []; // canvas mode: texture record per event index { tex, tw, th, dirty, placed }
const pinned = new Map(); // event index -> { el, gap, t: Spring, from, tex, tw, th, w, h }
const perf = { frames: 0, last: 0, scale: 1, worst: 0, deskUploads: 0, rowUploads: 0, paintMs: 0, paintMax: 0 };
// Resolution governor. While the view is moving the world is drawn at the largest scale on this ladder that holds the
// frame budget; the moment it stops, one full-resolution frame replaces it. A fast GPU never leaves the top rung.
const LADDER = [1, 0.75, 0.56, 0.42, 0.32]; let cardEdge = null, edgeAt = 0; const dropEdge = () => { if (cardEdge) cardEdge.remove(); cardEdge = null; }; const sendClock = { t0: 0, line: 0, lineLate: 0, land: 0, landLate: 0, maxDt: 0, rim: null }; /* the last send by the page's own frame clock: when the line reached the earthquake and when the card was in its place, and how late each frame came against its schedule */
const governor = { rung: 0, ema: 16.7, good: 0, hold: 0, forced: +params.get('scale') > 0 };
function govern(interval, moving) {
  if (!moving) return 1;
  governor.ema += (interval - governor.ema) * 0.35;
  const last = LADDER.length - 1;
  if (interval > 45 && governor.rung < last) { governor.rung = Math.min(last, governor.rung + 2); governor.ema = 20; governor.good = 0; governor.hold = 90; }
  else if (governor.ema > 21 && governor.rung < last) { governor.rung++; governor.ema = 16.7; governor.good = 0; governor.hold = 90; }
  else if (governor.ema < 17.6) { if (governor.hold > 0) governor.hold--; else if (++governor.good > 45 && governor.rung > 0) { governor.rung--; governor.good = 0; } }
  else governor.good = 0;
  return LADDER[governor.rung];
}
// Warm start: once the map is in, one full-size frame is timed to completion and the governor starts on the rung that
// would have fitted the frame budget, so the first frame of the first motion is not a slow one.
function calibrate() {
  if (governor.forced || governor.calibrated) return;
  const gl = scene.gl, t0 = performance.now(); scene.drawWorld(1, NaN); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); const ms = performance.now() - t0;
  governor.calibrated = true; governor.fullMs = +ms.toFixed(1);
  let r = 0; while (r < LADDER.length - 1 && ms * LADDER[r] * LADDER[r] > 9) r++;
  governor.rung = r; governor.strips = Math.min(64, Math.max(1, Math.ceil(ms / 5))); // the full-size frame is built in strips of about 5 ms each, so a key press never waits behind a long one
}
let calibrateNext = false, focusR = 1, focusP = null, lastInterval = 16.7, wasMoving = false, lastSig = NaN, settleTimer = 0;
let cursor = -1, states = new Float32Array(0), lastT = 0, dirty = true, deskTex = null, deskTexSize = [0, 0];

const SECTION_ANGLE = 20 * RAD;
const TARGET = norm([Math.cos(SECTION_ANGLE), Math.sin(SECTION_ANGLE), 0.004]);
const camRight = norm(cross([0, 1, 0], CAM_DIR)), camUp = cross(CAM_DIR, camRight);

// ---------- formatting ----------
const NBSP = '\u00a0', MINUS = '\u2212';
const fmtTime = ms => new Date(ms).toISOString().slice(11, 19);
const fmtMag = m => Number.isFinite(m) ? m.toFixed(1).replace('-', MINUS) : '\u2013';
const fmtDepth = km => (Math.abs(km) < 100 ? km.toFixed(1) : km.toFixed(0)).replace('-', MINUS);
const isDefaultDepth = km => km === 10 || km === 33 || km === 35 || km === 5;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

// ---------- data ----------
function ingest(doc) {
  const f = doc.features.filter(x => x && x.geometry && Array.isArray(x.geometry.coordinates) && Number.isFinite(x.geometry.coordinates[2]));
  const n = store.n = f.length;
  store.time = new Float64Array(n); store.mag = new Float32Array(n); store.depth = new Float32Array(n); store.lon = new Float32Array(n); store.lat = new Float32Array(n);
  store.id = []; store.place = []; store.net = []; store.meta = doc.metadata || {}; store.recorded = doc.recorded || null;
  f.forEach((x, i) => {
    const p = x.properties || {}, c = x.geometry.coordinates;
    store.id[i] = String(x.id); store.time[i] = p.time; store.mag[i] = p.mag == null ? NaN : p.mag; store.depth[i] = c[2]; store.lon[i] = c[0]; store.lat[i] = c[1];
    store.place[i] = p.place || 'Unnamed location'; store.net[i] = p.net || '';
  });
  states = new Float32Array(n);
}

function buildRows() {
  rowsEl.textContent = ''; rows.length = 0; live.clear(); for (const t of tiles) if (t && t.tex) scene.gl.deleteTexture(t.tex); tiles.length = 0;
  const frag = document.createDocumentFragment();
  for (let i = 0; i < store.n; i++) {
    const r = el('div', 'row'); r.id = 'ev-' + store.id[i]; r.setAttribute('role', 'row'); r.setAttribute('aria-rowindex', i + 2); r.tabIndex = i === 0 ? 0 : -1; r.dataset.i = i;
    r.style.top = `calc(var(--row) * ${i})`;
    const km = store.depth[i], col = css(...depthColour(km)); r.style.setProperty('--d', col);
    const t = el('span', 'c-time', fmtTime(store.time[i])); t.setAttribute('role', 'gridcell');
    const m = el('span', 'c-mag' + (store.mag[i] >= 5 ? ' big' : ''), fmtMag(store.mag[i])); m.setAttribute('role', 'gridcell');
    const d = el('span', 'c-depth'); d.setAttribute('role', 'gridcell'); d.append(el('span', isDefaultDepth(km) ? 'fixed' : '', fmtDepth(km) + NBSP + 'km'), el('i'));
    if (isDefaultDepth(km)) d.title = 'A round default depth. The network probably assigned it because the data could not resolve one.';
    const p = el('span', 'c-place', store.place[i]); p.setAttribute('role', 'gridcell');
    r.append(t, m, d, p); frag.append(r); rows[i] = r;
  }
  rowsEl.style.height = `calc(var(--row) * ${store.n})`;
  rowsEl.append(frag); grid.setAttribute('aria-rowcount', store.n + 1);
  const meta = store.meta, fixture = /^fixture:/.test(meta.url || '');
  const feed = $('feed'); feed.textContent = '';
  feed.append(el('b', '', `${store.n.toLocaleString('en-GB')} events`), `${NBSP}\u00b7 past day`);
  if (fixture) { const tag = el('span', 'tag', 'Fixture'); tag.title = 'Synthetic events in the real feed format, for development. Not real earthquakes.'; feed.append(tag); }
  // A recorded snapshot is real data frozen at a stated time; say so, and say when.
  else if (store.recorded) {
    const at = new Date(store.recorded.at), tag = el('span', 'tag', 'Recorded' + NBSP + at.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }));
    tag.title = `Real USGS data as recorded at ${at.toISOString().slice(11, 16)} UTC on ${at.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })}. It does not update.`; feed.append(tag);
  }
}

// ---------- layout ----------
function measure() {
  for (const l of labels) l.so = l.si = null;
  const d = $('slotDesk').getBoundingClientRect(), g = $('slotGlobe').getBoundingClientRect();
  view.w = innerWidth; view.h = innerHeight; view.dpr = Math.min(devicePixelRatio || 1, 2) * (+params.get('scale') || 1);
  view.layout = { desk: { x: Math.round(d.left), y: Math.round(d.top), y0: Math.round(d.top), w: Math.round(d.width), h: Math.round(d.height) }, globe: { cx: g.left + g.width / 2, cy: g.top + g.height / 2, radius: Math.min(g.width, g.height) * 0.48 } };
  // The picture: the part of the screen that is the Earth's alone. Nothing of the Earth is drawn outside it.
  { const P = narrow.matches ? { x: 0, y: 0, w: view.w, h: Math.round(Math.min(g.bottom + 4, d.top - 4)) } : { x: Math.round(g.left - 8), y: 0, w: Math.round(view.w - g.left + 8), h: Math.round(g.bottom + 8) };
    view.layout.pic = P; const m = $('marks'); m.style.cssText = `left:${P.x}px;top:${P.y}px;width:${P.w}px;height:${P.h}px`;
    const c = $('dockCard').getBoundingClientRect(), sc = $('dockScale').getBoundingClientRect(); view.layout.slot = { x: Math.round(c.left), y: Math.round(c.top), w: Math.round(c.width), h: Math.round(parseFloat(getComputedStyle($('dockCard')).gridTemplateRows) || 64) }; { const s = view.layout.slot, e = slotBack.el; e.style.width = s.w + 'px'; e.style.height = s.h + 'px'; if (!HIC) e.style.transform = `translate(${s.x}px, ${s.y}px)`; } view.layout.scaleW = Math.round(sc.width); scaleSig = ''; }
  canvas.width = Math.round(view.w * view.dpr); canvas.height = Math.round(view.h * view.dpr);
  const L = view.layout.desk;
  desk.style.width = L.w + 'px'; desk.style.height = L.h + 'px';
  // The list shows whole rows only: its height is the largest whole number of rows that fits, so no row is sliced by the footer.
  // On a narrow screen, where few rows fit, the space left over is shared out among them, so no dead strip lies under the list.
  { const sk = $('skeleton'), head = grid.querySelector('.cols'), root = document.documentElement; root.style.removeProperty('--row');
    const base = parseFloat(getComputedStyle(desk).getPropertyValue('--row')) || 30, room = grid.clientHeight - head.offsetHeight, n = Math.max(1, Math.floor(room / base));
    const rowH = n <= 12 ? Math.min(Math.floor(room / n), Math.round(base * 1.3)) : base; if (rowH !== base) root.style.setProperty('--row', rowH + 'px');
    const fit = n * rowH + 'px'; scroller.style.blockSize = fit; sk.style.blockSize = fit; }
  if (!HIC) { desk.style.left = L.x + 'px'; desk.style.top = L.y + 'px'; }
  invalidate();
}

// ---------- camera targets ----------
function sectionBearing(i) {
  // Cut across the nearest trench if there is one within about 700 km, otherwise east to west.
  const lon = store.lon[i], lat = store.lat[i]; let best = 7, bearing = 90;
  for (const s of subduction) {
    const mx = (s[0] + s[2]) / 2, my = (s[1] + s[3]) / 2, dx = ((mx - lon + 540) % 360 - 180) * Math.cos(lat * RAD), dy = my - lat, d = Math.hypot(dx, dy);
    if (d < best) { best = d; bearing = Math.atan2((s[2] - s[0]) * Math.cos(my * RAD), s[3] - s[1]) / RAD + 90; }
  }
  return bearing;
}
function targetFor(i) {
  const e = unit(store.lon[i], store.lat[i]), pole = [0, 1, 0], k = dot(pole, e);
  const north = norm([pole[0] - k * e[0], pole[1] - k * e[1], pole[2] - k * e[2]]), east = cross(north, e);
  let tw = [-Math.sin(SECTION_ANGLE), Math.cos(SECTION_ANGLE), 0]; const kk = dot(tw, TARGET); tw = norm([tw[0] - kk * TARGET[0], tw[1] - kk * TARGET[1], tw[2] - kk * TARGET[2]]);
  const cw = cross(TARGET, tw);
  // The same section plane can be reached two ways round. Take the one that leaves north nearer the top and the viewer.
  let best = null, score = -Infinity;
  for (const flip of [0, 180]) {
    const b = (sectionBearing(i) + flip) * RAD;
    const be = norm([north[0] * Math.cos(b) + east[0] * Math.sin(b), north[1] * Math.cos(b) + east[1] * Math.sin(b), north[2] * Math.cos(b) + east[2] * Math.sin(b)]), ce = cross(e, be);
    // R = W * E^T, columns of W are the world targets, columns of E the Earth-frame vectors.
    const col = j => [TARGET[0] * e[j] + tw[0] * be[j] + cw[0] * ce[j], TARGET[1] * e[j] + tw[1] * be[j] + cw[1] * ce[j], TARGET[2] * e[j] + tw[2] * be[j] + cw[2] * ce[j]];
    const q = qnorm(qbasis(col(0), col(1), col(2))), up = m3v(qmat3(q), pole), sc = up[1] * 0.8 + up[2] * 0.6;
    if (sc > score) { score = sc; best = q; }
  }
  return best;
}

// ---------- selection ----------
function setCursor(i, { focus = true, scroll = true } = {}) {
  if (i < 0 || i >= store.n) return;
  if (cursor >= 0) { rows[cursor].tabIndex = -1; rows[cursor].removeAttribute('aria-selected'); }
  cursor = i; const r = rows[i]; r.tabIndex = 0; r.setAttribute('aria-selected', 'true'); $('waveBtn').disabled = false; markGaps(); fillStuck();
  if (focus) r.focus({ preventScroll: true });
  if (scroll && !pinned.has(i)) {
    const h = r.offsetHeight, top = i * h;
    // The list moves in whole rows and keeps one row of context beyond the cursor, so no row is cut by the header
    // and the cursor is never the last line on show.
    const fit = Math.max(1, Math.floor(scroller.clientHeight / h));
    if (top - h < scroller.scrollTop) scroller.scrollTop = Math.max(0, top - h); else if (top + 2 * h > scroller.scrollTop + fit * h) scroller.scrollTop = Math.ceil((top + 2 * h - fit * h) / h) * h;
  }
  refreshStates(); invalidate();
}
function holdingWords(i) { // the earthquake's name and its line stand exactly where the card's own will: each is measured from the card, which is already in its place under the band's words
  const de = $('dockEmpty'), r = rows[i], o = de.getBoundingClientRect(), c = $('dockCard').getBoundingClientRect(), slot = view.layout.slot, rowH = slot.h, rr = r.getBoundingClientRect(), dx = slot.x - rr.left - o.left, dy = slot.y - rr.top - o.top; // the card may still be held off the picture: its cells are measured within it and set down from the place it will take
  const at = (sel, kids) => { const e = r.querySelector(sel), b = e.getBoundingClientRect(), cs = getComputedStyle(e), n = el('span'); n.append(...kids); n.style.cssText = `position:absolute;left:${(b.left + dx).toFixed(2)}px;top:${(b.top + dy).toFixed(2)}px;inline-size:${b.width.toFixed(2)}px;font:${cs.fontWeight} ${cs.fontSize}/${cs.lineHeight} ${cs.fontFamily};color:${cs.color};white-space:nowrap;overflow:hidden;text-overflow:ellipsis`; return n; };
  const m = el('i', '', 'M\u00a0'), third = el('span', 'third', 'going to its depth'); third.style.cssText = `position:absolute;left:${(r.querySelector('.c-place').getBoundingClientRect().left + dx).toFixed(2)}px;top:${(c.top - o.top + rowH + (c.height - rowH - 1 - 15.5) / 2 + 1).toFixed(2)}px`;
  de.replaceChildren(at('.c-place', [store.place[i]]), at('.c-mag', [m, fmtMag(store.mag[i])]), at('.c-time', [fmtTime(store.time[i]) + '\u00a0UTC']), third); de.classList.add('going'); }
function refreshStates() {
  states.fill(0); if (cursor >= 0) states[cursor] = 1; for (const [i, p] of pinned) states[i] = (p.send && !p.send.dot) || p.back ? -1 /* on its way down the dot is not there until the line reaches it; while it is put back its point is drawn by the mark, so that it can fade where it stands */ : 2;
  scene.setStates(states);
}

// An event's figures in the table's own columns, without roles: for the place a row has left and for the held copy.
function figures(i) {
  const km = store.depth[i], d = el('span', 'c-depth'); d.append(el('span', isDefaultDepth(km) ? 'fixed' : '', fmtDepth(km) + NBSP + 'km'), el('i'));
  return [el('span', 'c-time', fmtTime(store.time[i])), el('span', 'c-mag' + (store.mag[i] >= 5 ? ' big' : ''), fmtMag(store.mag[i])), d, el('span', 'c-place', store.place[i])];
}
const markGaps = () => { for (const [k, p] of pinned) p.gap.classList.toggle('cur', k === cursor); };
// The dock shows one earthquake: the selected one if it is at depth, otherwise the one sent there last.
let lastPulled = -1;
const dockI = () => pinned.has(cursor) ? cursor : pinned.has(lastPulled) ? lastPulled : pinned.size ? [...pinned.keys()].at(-1) : -1;
let queued = null;
function pull(i, { animate = true } = {}) {
  $('dock').classList.remove('handed');
  if (pinned.has(i)) return;
  { const lv = [...pinned.values()].find(q => q.back); if (lv && animate && !reducedMotion.matches) { queued = i; lv.back.dir = 1; lv.back.rate = 3; /* the put back is longer now that its two parts take turns, so the one waiting hurries it more */ invalidate(); return; } } // the key is kept: the one going back finishes, quicker, and this one follows it
  lastPulled = i; setSheet(false);
  // Its wave paths are worked out once the row has landed, so the replay starts at once when it is asked for.
  setTimeout(() => { if (pinned.has(i) && lastPulled === i) fieldFor(i); }, 0);
  const r = rows[i], b = r.getBoundingClientRect();
  const gap = el('div', 'gap'); if (HIC) gap.setAttribute('drawable', ''); gap.style.top = r.style.top; gap.style.setProperty('--d', r.style.getPropertyValue('--d')); gap.setAttribute('aria-hidden', 'true');
  // The place the row left keeps the row's own figures in the row's own columns, marked as away: no sentence, no extra line.
  gap.append(...figures(i));
  if (animate && !reducedMotion.matches && document.activeElement === r && r.matches(':focus-visible')) gap.classList.add('sending'); // the place the row left keeps the row's outline until its card is in the band
  rowsEl.append(gap); if (rowMark) { rowMark.el.style.inlineSize = gap.offsetWidth + 'px'; rowMark.el.style.blockSize = gap.offsetHeight + 'px'; place(rowMark.el, -4000, -4000); }
  const p = { i, el: r, gap, t: new Spring(0, { stiffness: 120, damping: 0.92 }), from: rowScreen(i), gapTile: { tex: null, tw: 0, th: 0 }, w: 0, h: 0, hidden: false, flip: false, born: -1e9, lift: 1 };
  r.classList.add('is-out');
  if (!HIC) { r.style.position = 'fixed'; r.style.top = '0'; r.style.left = '0'; r.style.zIndex = '3'; r.style.willChange = 'transform'; }
  const before = dockI();
  // No card flies. The Earth turns to the earthquake, a line goes down from the ground to it, and the card comes into the band over the words that were there.
  p.t.target = 1; p.t.set(1); if (animate && !reducedMotion.matches) { p.send = { prev: before, drop: 0, k: 0, wipe: 0, cell: 0 /* measured in the next frame, not in the key handler */ }; turn.cap = -1; wasArriving = true; fromEmpty = !pinned.size && !sheetUp && sheet.settled; /* the band answers the key at once, in the place the card will take */ /* sent from the whole list on a phone, the band comes back into sight without its old words: the card is already on its way to them */ $('dock').classList.add('arriving', 'used'); if (fromEmpty) $('dockEmpty').replaceChildren(el('span', '', dockHint)); /* its words can fade without the band's ground fading under them */ }
  pinned.set(i, p); markGaps();
  view.qTarget = targetFor(i); if (reducedMotion.matches) { view.q = view.qTarget; view.qTarget = null; }
  refreshStates(); invalidate();
}
// Put back by the reader: the card on show travels home to its row and the band lets go of it; anything else goes at once.
// The card's own edge, in the colour of the outline its row will take, goes back to the row down the gutter between them: the one thing that is seen to make the journey. Only when the row is in view; otherwise the row takes its outline as the card dims, as before.
function edgeBar(p) {
  const g = p.gap.getBoundingClientRect(), s = scroller.getBoundingClientRect(), c = p.el.getBoundingClientRect(); if (g.top < s.top - 1 || g.bottom > s.bottom + 1 || !c.height) return null;
  const el = document.createElement('div'); el.id = 'carry'; el.setAttribute('aria-hidden', 'true'); el.style.opacity = '0'; document.body.append(el);
  return { el, w: narrow.matches ? 8 : 9, x: c.left, y: c.top + 3, h: c.height - 6 };
}
function edgeBarStep(p, ms) {
  const ease = k => k * k * (3 - 2 * k), b = p.back.bar, g = p.gap.getBoundingClientRect(), v = ease(lin(ms, 50, 350)), vx = ease(lin(ms, 30, 95)), /* into the gutter before it sets off along it */ tx = g.left > b.x ? g.left - b.w - 1 : g.right > b.x ? g.left - b.w - 1 : g.right + 1, ty = g.top + 3, th = g.height - 6;
  const x = b.x + (Math.max(1, tx) - b.x) * vx, y = b.y + (ty - b.y) * v, h = b.h + (th - b.h) * v;
  b.el.style.cssText = `inline-size:${b.w}px;block-size:${h.toFixed(1)}px;transform:translate(${x.toFixed(1)}px,${y.toFixed(1)}px);opacity:${(lin(ms, 0, 50) * (1 - lin(ms, 370, 440))).toFixed(3)}`;
  return lin(ms + (HIC ? Math.min(70, lastInterval) : 0), 350, 420); /* the row's outline comes up as the bar lands on it; a picture drawn in the canvas reaches the screen one frame after the bar, which is an element of the page, so it is worked out one frame ahead */
}
function putBack(i) {
  const p = pinned.get(i); if (!p) return;
  if (p.leaving) { if (p.back && !reducedMotion.matches) { p.back.dir = -(p.back.dir || 1); queued = null; invalidate(); } return; } // asked for again on its way back: it turns round where it is
  if (reducedMotion.matches || i !== dockI() || sheetUp) return recall(i);
  if (p.send) { p.send.dir = -(p.send.dir || 1); invalidate(); return; } // put back on its way down: the send runs backwards from where it is
  if (wave && wave.i === i) showWave(null);
  // The send, undone, in the order it was done: the card's words go where they stand, the band's own words come back in their place, and the row's outline comes up in the table as the line on the Earth draws back to the ground.
  restHint(); p.leaving = true; p.back = { t0: performance.now(), u: 0, dir: 1, k: 1, wipe: 1, cell: 0, solo: pinned.size === 1 }; p.back.bar = edgeBar(p); refreshStates(); fillUntil = 0; rollingOut = p.back.solo; $('dock').classList.remove('keep', 'out'); $('dock').classList.add('leaving', 'stay'); /* the lower line keeps its ground from the first frame */ $('dock').classList.remove('used'); /* the band's words roll back in; they do not also fade */ invalidate();
}
// A put back that was turned round and has run all the way back: the earthquake is at depth as it was before the key.
function unBack(p) { p.el.classList.remove('letting'); p.el.style.removeProperty('--lo');
  const d = $('dock'); if (p.back.bar) p.back.bar.el.remove(); delete p.back; p.leaving = false; rollingOut = false; sendWipe = null;
  d.classList.remove('leaving', 'stay', 'keep', 'out'); d.classList.add('used'); for (const k of ['--stay', '--tkx', '--tko', '--evf', '--shut']) d.style.removeProperty(k); d.style.setProperty('--words', '1');
  p.gap.classList.remove('sending'); p.gap.style.setProperty('--so', '0'); fillUntil = performance.now() + 300; refreshStates(); invalidate();
}
function recall(i) {
  $('dock').classList.remove('handed');
  if (wave && wave.i === i) showWave(null);
  const p = pinned.get(i); if (!p) return;
  if (pinned.size === 1) restHint();
  if (p.leaving) { $('dock').classList.remove('leaving'); rollingOut = false; if (p.back && p.back.bar) p.back.bar.el.remove(); if (p.back) { marks.o = 0; marks.i = -1; } /* its line has already drawn back to the ground: nothing of the mark comes back to fade */ }
  p.el.classList.remove('is-out', 'flip', 'dim'); p.el.removeAttribute('style');
  p.el.style.top = `calc(var(--row) * ${i})`; p.el.style.setProperty('--d', css(...depthColour(store.depth[i])));
  if (HIC) { canvas.clearElementGeometry(p.gap); placed.delete(p.gap); /* the row's own picture is still that of the card for a frame or two: until a fresh one is in, its place keeps the picture that stood there */ const t = tiles[i]; if (t) { t.dirty = true; if (t.ghost) scene.gl.deleteTexture(t.ghost); t.ghost = p.gapTile.tex; t.ghostN = 3; t.ghostMark = !!(p.back && p.back.mark > 0.5); } else if (p.gapTile.tex) scene.gl.deleteTexture(p.gapTile.tex); }
  p.gap.remove();
  pinned.delete(i); refreshStates(); invalidate();
}

// ---------- labels on the section face ----------
// Each is a real element placed at a world point on the face z = 0: [x, y, text, note, class, min zoom, max zoom, align].
// Whole-Earth labels have fixed places; zoomed ones are given as a depth in km and follow the section target.
// Labels on the section face. Each is placed by depth (km) along a bearing on the face, so it follows the depth scale.
// [km, bearing in degrees, text, note, class, priority (lower wins a collision), zoom needed at true scale]
// Labels on the section. Each has the band of depths it must stay inside: a layer name sits wholly within its layer and
// a depth figure sits wholly in the band just above its boundary, so no line ever runs through a word. Each is tried at a
// few bearings and takes the first where it fits; where it fits nowhere it is not shown (it returns when zoomed in).
const NAME_AT = [-27, -42, -58, -72, -80, 12, 30, 'col'], TICK_AT = [-63, -52, -74, -40, -82], SWEEP = Array.from({ length: 41 }, (_, i) => 20 + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 5);
const LABELS = [ // text, note, class, rank, least zoom, depth of anchor, band [shallow, deep] in km
  ['5,150\u00a0km', '', 'tick', 6, 0, 5150, [2891, 5150]], ['2,891\u00a0km', '', 'tick', 5, 0, 2891, [660, 2891]], ['660\u00a0km', '', 'tick', 4, 0, 660, [410, 660]],
  ['410\u00a0km', '', 'tick', 7, 0, 410, [35, 410]]];
const SVGN = (tag, attrs = {}) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); e.setAttribute('hidden', ''); return e; };
const labels = LABELS.map(([text, note, cls, rank, zmin, km, band]) => {
  const e = el('div', 'lab ' + cls, text); if (note) e.append(el('small', '', note));
  if (HIC) { e.setAttribute('drawable', ''); canvas.appendChild(e); } else document.body.appendChild(e);
  const svg = [SVGN('line', { class: 'casing' }), SVGN('line', { class: 'lead' }), SVGN('circle', { class: 'lead', r: 2 })]; $('marks').prepend(...svg);
  return { el: e, km, band, svg, tick: cls.startsWith('tick'), core: km >= 6371, rank, zmin, at: null, tex: null, tw: 0, th: 0, shown: true };
}).sort((a, b) => a.rank - b.rank);
// Where on the section plane (z = 0) a screen point lies, as a distance from the centre in world units.
function sectionRadius(x, y) { const { ro, rd } = scene.ray(x, y), t = -ro[2] / rd[2]; return Math.hypot(ro[0] + rd[0] * t, ro[1] + rd[1] * t); }
// A figure's size in either dress (on the face, or outside on a leader), measured once per layout. A hidden element has
// no size, so it is shown for the measurement: a figure that waited to be shown before it had a size never came back.
function labSize(l, out) {
  const key = out ? 'so' : 'si'; if (l[key]) return l[key];
  const e = l.el, was = e.hidden, cls = e.classList.contains('out'); e.hidden = false; e.classList.toggle('out', out);
  const size = [e.offsetWidth, e.offsetHeight]; e.classList.toggle('out', cls); e.hidden = was; if (size[0] > 0) l[key] = size; return size;
}
function labelRect(l, deg) {
  // Zoomed in, the bearings close up toward the section target so the labels stay beside the selected hypocentre.
  const k = Math.pow(2, -view.zoom.x), a = SECTION_ANGLE + ((+deg || 0) * RAD - SECTION_ANGLE) * k, snap = v => Math.round(v * view.dpr) / view.dpr;
  const [w, h] = labSize(l, false);
  if (l.core) { const c = scene.project([0.012, 0, 0]); return { x: snap(c.x), y: snap(c.y - h / 2), w, h }; }
  if (deg === 'col') {
    // Last resort on a small globe: the name sits in a column just right of the fold, below the centre, in the middle of its band.
    const o = scene.project([0, 0, 0]), ux = scene.project([1, 0, 0]).x - o.x, rm = (scene.radius(l.band[0]) + scene.radius(l.band[1])) / 2, wx = (6 + w / 2) / (ux || 1);
    if (!(ux > 0) || wx >= rm) return { x: -9999, y: -9999, w, h };
    const c = scene.project([wx, -Math.sqrt(rm * rm - wx * wx), 0]); return { x: snap(c.x - w / 2), y: snap(c.y - h / 2), w, h };
  }
  const r = scene.radius(l.km), p = scene.project([Math.cos(a) * r, Math.sin(a) * r, 0]);
  if (!l.tick) return { x: snap(p.x - w / 2), y: snap(p.y - h / 2), w, h };
  // A depth figure hangs from its boundary: the hairline at its left edge starts on the line.
  return { x: snap(p.x), y: snap(p.y - h / 2), w, h };
}
// True when every corner of the rectangle lies inside the label's band, with two pixels to spare.
function inBand(l, r) {
  const m = 2 * Math.hypot(...scene.cam.eye) * scene.cam.px / view.dpr, lo = scene.radius(l.band[1]) + (l.band[1] >= 6371 ? -1 : m), hi = scene.radius(l.band[0]) - m;
  if (!l.tick) for (const [x, y] of [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h]]) { const rr = sectionRadius(x, y); if (rr < lo || rr > hi) return false; }
  // A figure on the face: its text lies wholly between its own line and the next one out.
  if (l.tick) for (const [x, y] of [[r.x + 14, r.y + 2], [r.x + r.w, r.y + 2], [r.x + 14, r.y + r.h - 2], [r.x + r.w, r.y + r.h - 2]]) { const rr = sectionRadius(x, y); if (rr < lo - 2 * m || rr > hi) return false; }
  // Every label stays on the lit face, to the right of the fold between the two cut faces.
  return r.x >= scene.project([0, 0, 0]).x + 2;
}
const overlap = (a, b, pad = 4) => a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad;

const HOME_Q = () => qnorm(qmul(qaxis([1, 0, 0], 8 * RAD), qaxis([0, 1, 0], -(150 + 64) * RAD)));
// ---------- the address is the state ----------
// The selected event, the events sent to depth, the depth scale, the cut, the zoom and the turn of the Earth are kept in
// the address, so a reload or a shared link opens the same view. Written with replaceState once things have come to rest.
let urlTimer = 0, urlReady = false;
function writeUrl() {
  if (!urlReady) return;
  const u = new URLSearchParams(location.search);
  const put = (k, v) => { if (v == null || v === '') u.delete(k); else u.set(k, v); };
  put('e', cursor >= 0 ? store.id[cursor] : ''); put('d', [...pinned.keys()].map(i => store.id[i]).join('.'));
  put('true', view.stretch.target === 0 && !(wave && wave.restretch) ? '1' : ''); put('cut', view.cut ? '' : '0');
  put('z', view.zoom.target > 0.01 ? view.zoom.target.toFixed(2) : ''); put('q', view.q.map(v => v.toFixed(3)).join('_'));
  const next = location.pathname + (u.size ? '?' + u : '') + location.hash;
  // In a frame that is not allowed to touch its own address this throws; the page then simply keeps its state to itself.
  if (next !== location.pathname + location.search + location.hash) { try { history.replaceState(null, '', next); } catch (err) { /* address left as it is */ } }
}
function readUrl() {
  const z = +params.get('z'); if (z > 0 && z < 6) view.zoom.set(z);
  const at = id => store.id.indexOf(id);
  for (const id of (params.get('d') || '').split('.')) { const i = at(id); if (i >= 0) pull(i, { animate: false }); }
  const e = at(params.get('e') || ''); if (e >= 0) setCursor(e, { focus: false });
  // The saved turn of the Earth is applied last: selecting an event would otherwise turn the Earth to face it.
  const q = (params.get('q') || '').split('_').map(Number); if (q.length === 4 && q.every(Number.isFinite) && Math.hypot(...q) > 0.5) { view.q = qnorm(q); view.qTarget = null; }
  urlReady = true;
}

// ---------- drawing ----------
function invalidate() { dirty = true; if (!urlTimer) urlTimer = setTimeout(() => { urlTimer = 0; writeUrl(); }, 350); if (HIC) canvas.requestPaint(); else if (!raf) raf = requestAnimationFrame(frame); }
let raf = 0;

// ---------- waves ----------
// The wave fronts of one earthquake, replayed WAVE.rate times faster than they travel. `t` is seconds since the
// earthquake. The fronts are a sketch of the timing (straight paths, average speeds) and the caption says so; the one
// thing drawn as it is in the Earth is that S waves stop at the liquid outer core. With reduced motion nothing runs:
// each press shows the next still, WAVE.stride seconds on.
const WAVE = { rate: 120, stride: 240 };
// Arrival times for an earthquake at a given depth (rays.js), worked out a few milliseconds at a time so no frame waits
// on it, and kept for the depths used most recently. Returns null until they are ready.
const fields = new Map();
function fieldFor(i) {
  const key = Math.round(store.depth[i]); let job = fields.get(key);
  if (!job) { job = { gen: tracing(key), field: null }; fields.set(key, job); if (fields.size > 6) fields.delete(fields.keys().next().value);
    const pump = () => { if (job.field) return; const t0 = performance.now(); for (;;) { const s = job.gen.next(); if (s.done) { job.field = s.value; job.gen = null; invalidate(); return; } if (performance.now() - t0 > 4) break; } setTimeout(pump, 0); };
    // The paths are worked out on a thread of their own, so they are ready about half a second after they are asked
    // for however busy the picture is. Where that cannot be had, they are worked out here in small pieces.
    try { rayWorker ||= new Worker(new URL('./rays-worker.js', import.meta.url), { type: 'module' });
      if (!rayWorker.onmessage) { rayWorker.onmessage = e => { const j = fields.get(e.data.key); if (j && !j.field) { j.field = e.data; j.gen = null; invalidate(); } }; rayWorker.onerror = e => { e.preventDefault(); rayWorker = { postMessage() {} }; for (const j of fields.values()) if (!j.field) setTimeout(j.pump, 0); }; }
      job.pump = pump; rayWorker.postMessage(key); } catch (err) { setTimeout(pump, 0); } }
  return job.field;
}
const PATHS = ' Paths bend as in a standard model of the Earth (PREM).';
const SAY_TALLEST = 'P waves crossed the whole Earth in 20 min 10 s. S waves stop at the liquid outer core, hatched here; the rest go on towards the dashed ring.' + PATHS;
let rayWorker = null;
let wave = null; // { i, t, run, said, field, end }
const waveBtn = $('waveBtn'), waveNote = $('waveNote'), waveSay = $('waveSay'), waveTrack = $('waveTrack'), wavePause = $('wavePause');
let sayRect = null;
const fmtClock = t => { const m = Math.floor(t / 60), sec = Math.floor(t % 60 / 10) * 10; return `${m} min ${String(sec).padStart(2, '0')} s`; };
function waveText() {
  if (!wave) return;
  if (!wave.field && (wave.field = fieldFor(wave.i))) { wave.end = wave.field.end; wave.t = Math.min(wave.want, wave.end); const far = arrival(wave.field, 0, 0.9995, Math.PI); wave.pFar = far > wave.field.coreAt && far < wave.end ? far : Infinity; /* when the P wave reaches the ground on the far side */ }
  const clock = wave.field ? `${fmtClock(wave.t)} of ${fmtClock(wave.end)}` : ''; if (clock !== wave.clock) { wave.clock = clock; { const of = document.createElement('span'); of.className = 'wave-of'; of.textContent = wave.field ? ` of ${fmtClock(wave.end)}` : ''; document.querySelector('.wave-clock').replaceChildren(wave.field ? fmtClock(wave.t) : '', of); } if (!waveTrack.matches(':active')) waveTrack.value = wave.field ? Math.round(wave.t / wave.end * 1000) : 0; waveTrack.setAttribute('aria-valuetext', clock); }
  const has = wave.field ? scene.waveHas() : [0, 0, 0, 0], hatched = has[3] >= 4; // the key and the caption name a mark only while it is in the picture
  const say = !wave.field ? 'Working out the paths through the Earth\u2026' : !view.stretch.settled && wave.t === 0 ? 'Depths go to their true scale, so the waves keep their true shape.' : (wave.t >= wave.end ? 'S waves cannot cross the liquid outer core, so no direct S wave reaches the ground beyond the dashed ring, on the far side of the Earth.' : wave.t >= wave.pFar ? `P waves crossed the whole Earth in ${fmtClock(wave.pFar)}. The ${hatched ? 'hatched ' : ''}liquid core stops S waves; the rest go on towards the dashed ring.` : wave.t > wave.field.coreAt ? `The liquid outer core stops S waves${hatched ? ': it is hatched' : ''}.${has[0] ? ' P waves bend into it and go on.' : ''} Dashed: the last S wave to pass it.` : wave.run || !reducedMotion.matches ? `Replayed ${WAVE.rate}\u00d7 faster. P waves lead; S waves follow more slowly.` : 'W shows the next 4 minutes.') + (view.w < 520 ? '' : PATHS); // a phone's band has no room for the source of the model, which the list's foot gives
  if (say !== wave.said) { wave.said = say; waveSay.querySelector('.wave-text').textContent = say; }
  const keyed = has.map((n, k) => n >= (k === 3 ? 4 : 1) ? 1 : 0).join(''); if (keyed !== wave.keyed) { wave.keyed = keyed; for (const e of document.querySelectorAll('.wave-key [data-kind]')) e.parentNode.hidden = keyed[+e.dataset.kind] !== '1'; }
}
function showWave(i, t = 0, run = false) {
  const was = wave;
  wave = i == null || i < 0 ? null : { i, t: 0, want: t, end: Infinity, field: null, run, said: '', clock: null, restretch: !!(was && was.restretch) };
  // Waves are followed at the true depth scale: stretched, a round front would be drawn as a lozenge. The scale
  // changes in view, and goes back to how it was when the replay is put away, unless the reader changed it meanwhile.
  if (wave && view.stretch.target > 0.5) { wave.restretch = true; view.stretch.target = 0; showScale(); }
  else if (!wave && was && was.restretch) { view.stretch.target = 1; showScale(); }
  document.documentElement.classList.toggle('waving', !!wave); // the scale note shortens to its heading to make room for the caption
  const held = document.activeElement === waveBtn || document.activeElement === $('waveStop'); // keep the keyboard where it was
  waveNote.hidden = waveSay.hidden = !wave; waveBtn.hidden = !!wave; waveBtn.disabled = cursor < 0; wavePause.hidden = reducedMotion.matches; wavePause.textContent = wave && (!wave.run || (wave.field && wave.t >= wave.end)) ? 'Play' : 'Pause';
  // The caption stands in the bottom corner of the picture, clear of the band and the controls. On a phone, where the
  // picture has no room to spare, it takes the place of the depth scale for as long as the replay lasts, with the clock.
  const small = narrow.matches; (small ? $('dockScale') : document.body).append(waveSay); if (small) waveSay.prepend(waveNote.querySelector('.wave-clock') || waveSay.querySelector('.wave-clock'), waveNote.querySelector('.wave-key') || waveSay.querySelector('.wave-key')); else { waveNote.prepend(document.querySelector('.wave-clock')); waveSay.append(document.querySelector('.wave-key')); }
  if (wave && !small) { const P = view.layout.pic; waveSay.style.cssText = `left:${P.x + 16}px;right:${view.w - P.x - P.w + 16}px;bottom:${view.h - P.y - P.h + 6}px;`; /* room is made once, for the tallest caption this replay will show, so the Earth does not change size part-way through */ const tx = waveSay.querySelector('.wave-text'), was = tx.textContent, hid = [...waveSay.querySelectorAll('.wave-key > [hidden]')]; tx.textContent = SAY_TALLEST; for (const e of hid) e.hidden = false; const b = waveSay.getBoundingClientRect(); tx.textContent = was; for (const e of hid) e.hidden = true; sayRect = { x: b.left, y: b.top - 4, w: b.width, h: b.height + 8 }; } else { waveSay.style.cssText = ''; sayRect = null; }
  $('waveStop').firstChild.textContent = wave && !wave.run && reducedMotion.matches ? 'Next' : 'Stop';
  if (held) (wave ? $('waveStop') : waveBtn).focus({ preventScroll: true });
  waveText(); invalidate();
}
function toggleWave() {
  if (wave && !reducedMotion.matches) return showWave(null);
  if (wave) { if (wave.t >= wave.end) return showWave(null); wave.t = Math.min(wave.end, wave.t + WAVE.stride); waveText(); return invalidate(); } // the next still; the last one is the ending
  if (cursor < 0) return;
  const still = reducedMotion.matches; if (!pinned.has(cursor)) pull(cursor, { animate: !still });
  showWave(cursor, still ? WAVE.stride : 0, !still);
}
waveBtn.addEventListener('click', toggleWave); $('waveStop').addEventListener('click', toggleWave);
// Pause holds the fronts where they are; the track moves them to any moment, by pointer or by the arrow keys.
wavePause.addEventListener('click', () => { if (!wave) return; if (wave.field && wave.t >= wave.end) { wave.run = true; wave.t = 0; } else wave.run = !wave.run; wavePause.textContent = wave.run ? 'Pause' : 'Play'; waveText(); invalidate(); });
waveTrack.addEventListener('input', () => { if (!wave || !wave.field) return; wave.run = false; wave.t = waveTrack.value / 1000 * wave.end; wavePause.textContent = 'Play'; waveText(); invalidate(); });

const lin = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a))), BACK_MS = 500, dockHint = $('dockEmpty').textContent, restHint = () => { const de = $('dockEmpty'); if (de.classList.contains('going')) { de.textContent = dockHint; de.classList.remove('going'); } }; let sendWipe = null, wipeCss = '', rollingOut = false, landWas = '';
let wasArriving = false, fromEmpty = false, rowsHeld = false, heldSince = 0, painted = 0;
const frameBack = new Spring(0, { stiffness: 90 }); let BACK = 0.085; // how far the Earth steps back for the caption: as far as the caption needs, no further
const earthIn = { map: false, t0: 0, x: 0, bg: null };
// The camera has three named views and one way of moving. Loaded: the whole Earth, north up, as the page opens. Event: turned so the
// earthquake at depth lies on the cut face, where a send leaves it. Close: the Event view zoomed in on the earthquake.
// Every move between them eases in and out on the same curve and takes a fixed time, whatever the distance.
const CAM = { turn: 0.6, reset: 0.72, zoom: 0.5 }, ease = (u, p = 2.2) => 1 - Math.pow(1 - Math.pow(u, p), 3); // one family of curves for every move the page makes. A turn of the whole Earth starts gently (2.2); a zoom from a key answers at once and takes its time to settle (1.15)
let camU = 1; // how far the slowest camera move in hand has got, 0 to 1
let zoomMove = null, calloutO = 1, resetKeep = false, resetMove = false, fillUntil = 0;
function zoomTo(z, dur = CAM.zoom, p = 0 /* a key: quickest in its first frame, then an even run down to rest */) { z = Math.min(4.5, Math.max(0, z)); view.zoom.target = z; if (reducedMotion.matches) { zoomMove = null; view.zoom.set(z); } else zoomMove = { from: view.zoom.x, to: z, t: -1, dur, p }; invalidate(); }
const turn = { to: null, from: null, t: 0, dur: 1 };
let dimHold = -1e9, dimV = 1;
function step(now) {
  const dt = Math.min(0.1, lastT && now - lastT < 400 ? (now - lastT) / 1000 : 0.016); lastT = now; let moving = false;
  perf.frames++; perf.interval = lastInterval = perf.last ? now - perf.last : 16.7; perf.last = now;
  if (view.qTarget) {
    // A turn the page makes takes its time: it eases in and out over 0.6 to 1.3 s, longer for a longer way round, so
    // the Earth is seen to turn and the eye can follow where it goes.
    if (turn.to !== view.qTarget) { turn.to = view.qTarget; turn.from = view.q; turn.t = 0.016 - dt; /* a move's first frame is one ordinary step from rest, however long the page had been idle */ turn.dur = turn.cap < 0 ? Math.min(0.44, Math.max(0.3, 0.3 + 0.002 * qangle(view.q, view.qTarget) * 57.3)) /* a send: longer the further it has to turn */ : turn.cap || CAM.turn; turn.cap = 0; }
    turn.t += dt; const u = Math.min(1, turn.t / turn.dur), e = resetMove ? 1 - Math.pow(1 - u, 1.8) /* a reset is under way from its first frame and settles long: no waiting, no lurch */ : ease(u); camU = u;
    if (u >= 1) { view.q = view.qTarget; view.qTarget = null; turn.to = null; if (resetKeep) fillUntil = performance.now() + 300; resetKeep = resetMove = false; } else { view.q = slerp(turn.from, view.qTarget, e); moving = true; }
  }
  if (zoomMove && zoomMove.to !== view.zoom.target) zoomMove = null; // a wheel or a pinch has taken over
  if (zoomMove) { const m = zoomMove; if (m.t < 0) m.t = 0.016; else m.t += dt; const u = Math.min(1, m.t / m.dur); camU = Math.min(view.qTarget ? camU : 1, u); if (u >= 1) { view.zoom.set(m.to); zoomMove = null; } else { view.zoom.x = m.from + (m.to - m.from) * (m.p < 0 ? 1 - Math.pow(1 - u, -m.p) : m.p ? ease(u, m.p) : 1 - Math.pow(1 - u, narrow.matches ? 2 : 2.4) /* a key press: a little sharper off the mark on a wide screen, where the same step covers more of the picture */); view.zoom.v = 0; } moving = true; }
  else if (!view.zoom.settled) { view.zoom.step(dt); moving = true; }
  // The layer figures are placed afresh for every zoom level. They go out as a zoom starts and come back when it ends, so none is seen to jump or swap on the way.
  if (resetMove && !view.qTarget) resetMove = false;
  if (!view.qTarget && !zoomMove) camU = 1;
  { const late = camU >= 0.72, ride = narrow.matches && !!zoomMove && !resetMove && !view.qTarget /* on a phone a zoom from a key keeps every figure on its boundary all the way in */, want = ride || ((view.zoom.settled || (zoomMove && late)) && (!resetMove || late)) ? 1 : 0; /* the figures start back as the move comes to rest, so they are there when it stops */ /* a reset carries the mark across the face, and the figures would step aside for it on the way: they wait it out too */ if (calloutO !== want) { calloutO = reducedMotion.matches ? want : Math.min(1, Math.max(0, calloutO + (want ? dt / 0.2 : -dt / 0.12))); moving = true; } }
  if (!sheet.settled) { sheet.step(dt); moving = true; } { const L = view.layout.desk, y = Math.round(L.y0 + sheet.x); if (y !== L.y) { L.y = y; if (!HIC) desk.style.top = y + 'px'; } }
  let arriving = false;
  for (const p of pinned.values()) if (!p.t.settled) { p.t.step(dt); moving = true; }
  // A send in stages: the turn; then the line goes down from the ground (560 ms); over its last 260 ms the card comes into the band.
  if (cardEdge && now - edgeAt > 120) dropEdge(); /* a send that was cut short leaves nothing of its edge behind */ sendWipe = null; for (const p of pinned.values()) if (p.send) { const s = p.send, rn = performance.now(), rev = s.dir < 0; s.vt = s.vt == null ? rn : s.vt + Math.min(100, rn - s.rl) * (rev ? -1.6 : 1); s.rl = rn; const now = s.vt; /* the send's own clock: a put back in the middle of it runs this backwards, so every part of the send undoes itself from where it stands */ moving = true; arriving = true; if (p.i !== dockI()) { if (s.bar) s.bar.el.remove(); delete p.send; continue; }
    if (!s.t0) s.t0 = now - 16; const T = now - s.t0;
    /* the row gives its edge to the band: the same gold edge a put back carries home, run the other way, in the gutter and never over words */ if (fromEmpty) { if (s.bar === undefined) { const g = p.gap.getBoundingClientRect(), sc = scroller.getBoundingClientRect(); if (!g.height || g.top < sc.top - 1 || g.bottom > sc.bottom + 1) { if (T > 150) s.bar = null; /* drawn in the canvas, the row's place is not yet where it will be in the first frame: look again in the next ones before deciding it is out of sight */ } else { const e = document.createElement('div'); e.id = 'carry'; e.setAttribute('aria-hidden', 'true'); e.style.opacity = '0'; document.body.append(e); s.bar = { el: e, w: narrow.matches ? 8 : 9 }; } }
      if (s.bar) { const ez = k => k * k * (3 - 2 * k), g = p.gap.getBoundingClientRect(), c = $('dockCard').getBoundingClientRect(), v = ez(lin(T, 40, 330)), vx = ez(lin(T, 250, 330)), w = s.bar.w, x0 = g.right <= c.left ? g.right + 1 : Math.max(1, g.left - w - 1), x1 = c.left, x = x0 + (x1 - x0) * vx, y = g.top + 3 + (c.top + 3 - g.top - 3) * v, h = g.height - 6 + (c.height - g.height) * v;
        dimHold = now; /* while something is being sent the other earthquakes' dots step back, so no neighbour is taken for the place it is going to */
        /* the row's own bar goes to the place: held at the row for a beat that grows with the way it has to climb, up the gutter to the Earth's limb, then round the outside of the rim into the ring that waits on the ground. It never crosses a word, a label or the cut face. */ if (!reducedMotion.matches) { const tg = scene.project(TARGET.map(q => q * 1.003)), cc = scene.project([0, 0, 0]), RR = Math.hypot(tg.x - cc.x, tg.y - cc.y) + (narrow.matches ? 5 : 8), a1 = Math.atan2(tg.y - cc.y, tg.x - cc.x), sx = x0 + w / 2, py0 = g.top + g.height / 2, lx = cc.x - RR, d1 = Math.abs(py0 - cc.y), d2 = Math.abs(lx - sx), far = Math.min(1, d1 / 300), tH = s.tH || (s.tH = Math.round(40 + 50 * far)), tA = s.tA || (s.tA = tH + Math.round(140 + 40 * far)), tL = s.tL || (s.tL = tA + 350), u1 = ez(lin(T, tH, tA)) * (d1 + d2), ua = lin(T, tA, tL), ue = 1 - (1 - ua) * (1 - ua), sweep = a1 <= 0 ? a1 + Math.PI : a1 - Math.PI /* the shorter way round from the left limb: over the top to a place in the upper half, under to one in the lower */, ang = -Math.PI + sweep * ue, onArc = T >= tA, pp = onArc ? [cc.x + RR * Math.cos(ang), cc.y + RR * Math.sin(ang)] : u1 <= d1 ? [sx, py0 + (cc.y - py0) * (d1 ? u1 / d1 : 1)] : [sx + (lx - sx) * (u1 - d1) / (d2 || 1), cc.y], len = (16 + (g.height - 6 - 16) * (1 - ez(lin(T, tH, tA)))) * (1 - 0.4 * lin(ua, 0.8, 1));
      s.bar.el.style.cssText = `inline-size:${w}px;block-size:${len.toFixed(1)}px;border-radius:4px;transform:translate(${(pp[0] - w / 2).toFixed(1)}px,${(pp[1] - len / 2).toFixed(1)}px) rotate(${onArc ? (ang + Math.PI).toFixed(3) : 0}rad);opacity:${(lin(T, 0, 40) * (1 - lin(T, tL - 30, tL + 10))).toFixed(3)}`; { const rc = sendClock.rim && sendClock.rim.t0 === s.t0 ? sendClock.rim : (sendClock.rim = { t0: s.t0, frames: 0, sweep, tA, tL, ringAtLand: -1, far: 0, way: 0, straight: Math.hypot(tg.x - sx, tg.y - py0), arc: Math.abs(sweep) * RR, last: [sx, py0] }); if (T < tL) { rc.way += Math.hypot(pp[0] - rc.last[0], pp[1] - rc.last[1]); rc.last = pp; } /* what the tests read, by the page's own frames: how many frames drew the bar on the rim, which way round it went, and whether the ring was up when it landed */ if (onArc && T < tL) rc.frames++; if (T >= tL && rc.ringAtLand < 0) { rc.ringAtLand = s.gv || 0; rc.far = Math.hypot(pp[0] - tg.x, pp[1] - tg.y); } } if (T > tL + 60 || rev) { s.bar.el.remove(); s.bar = null; } } else { s.bar.el.style.cssText = `inline-size:${w}px;block-size:${h.toFixed(1)}px;transform:translate(${x.toFixed(1)}px,${y.toFixed(1)}px);opacity:${(lin(T, 0, 40) * (1 - lin(T, 350, 430))).toFixed(3)}`; if (T > 440 || rev) { s.bar.el.remove(); s.bar = null; } } } }
    /* the card answers the mark in the frame it is made: its left edge takes the gold as the light lands in the ring, and holds it until the card's own outline arrives (read blind against the card changing with nothing at it, this was sent out in eleven readings of twelve and every reader said the gold brought the words) */ if (fromEmpty && !reducedMotion.matches && !rev && s.tL && T >= s.tL && (s.arr || 0) < 0.7) { if (!cardEdge) { cardEdge = document.createElement('div'); cardEdge.id = 'cardEdge'; cardEdge.setAttribute('aria-hidden', 'true'); document.body.append(cardEdge); } const c = $('dockCard').getBoundingClientRect(); edgeAt = now; cardEdge.style.cssText = `block-size:${c.height.toFixed(1)}px;transform:translate(${c.left.toFixed(1)}px,${c.top.toFixed(1)}px);opacity:${(1 - lin(s.arr || 0, 0.3, 0.7)).toFixed(3)}`; sendClock.edge = { t0: s.t0, at: sendClock.edge && sendClock.edge.t0 === s.t0 ? sendClock.edge.at : T, tL: s.tL }; } else if (cardEdge && (rev || (s.arr || 0) >= 0.7)) dropEdge();
    // The band answers first: its prompt fades out, and the earthquake's name fades in where its card will stand. Nothing in the band moves after that.
    if (!s.mk && !rev && (fromEmpty ? T >= (reducedMotion.matches ? 250 : (s.tL || 620) - 80) || s.drop : (s.drop || s.gv > 0.05))) s.mk = now; /* the band waits for the Earth: its words change once a mark for this earthquake is on the picture */ let Tm = s.mk ? now - s.mk : -1; if (fromEmpty) { const hd = !rev && $('dock').classList.contains('handed'); /* following another card out of the band, this one's name is written at once: there are no empty words to fade first */ if (hd) { if (!s.named) { s.named = true; holdingWords(p.i); } } else if (Tm >= 80 && !s.named) { s.named = true; holdingWords(p.i); } else if (Tm < 80 && s.named) { if (rev) { s.mk = now - 79; Tm = 79; } /* run backwards the clock goes faster than it came, and one long frame can carry it from the name at strength to well past this point: the words then change in the frame they are dimmest, and come up from there */ s.named = false; const de = $('dockEmpty'); de.classList.remove('going'); de.replaceChildren(el('span', '', dockHint)); } s.words = hd ? 0.5 + 0.5 * lin(T, 0, 90) : Tm < 0 ? 1 : Tm < 80 ? 1 - Tm / 80 : lin(Tm, 80, 170); if (rev) s.words = Math.max(0.3, s.words); /* run backwards the two sets of words change over dimmed, not through an empty band */ s.cover = 1 - lin(s.arr || 0, 0, 0.5); }
    if (!s.drop && !view.qTarget && !rev && (!fromEmpty || reducedMotion.matches || (T >= (s.tL || 620) + 90 && (s.gv || 0) >= 0.9) || T >= (s.tL || 620) + 240)) s.drop = now; /* the dot does not leave the ground before the light has reached it and the ring is plainly up; on a slow machine, where the ring takes longer to come, it waits for the ring (but not for ever: the place may be out of sight) */ { const th = document.querySelector('#dockEmpty.going .third'); if (th) th.style.setProperty('--th', s.drop ? (s.b || 0).toFixed(3) : '0'); } /* the band says the earthquake is going to its depth only once something is going: the words wait for the bead */
    if (rev && (!s.drop || now <= s.drop)) { s.drop = 0; if (s.mk && now - s.mk > 170) s.mk = now - 170; if (!fromEmpty || !s.mk || now <= s.mk) { delete p.send; arriving = false; marks.o = 0; marks.i = -1; /* nothing of the mark is left to fade at depth */ $('dock').classList.remove('used'); /* the band's words are already back: they do not fade in a second time */ recall(p.i); continue; } }
    if (s.drop) { // The Earth is still. The ring comes up on the ground, the line grows down from it behind a bead, the bead becomes the dot, and only then are the figures given: by the mark, on the scale, in the band.
      const td = now - s.drop, t1 = 120 /* one short beat at every width: on the narrow page it was half as long again, which held the figure at 0 km and left the deepest descent ending a hair past the 1.4 s it is allowed */, L = s.lineMs || 400, tL = t1 + L, u = lin(td, t1, tL);
      s.g = lin(td, 20, 100); s.on = td >= t1 - 70; s.b = lin(td, t1 - 90, t1 + 80); s.lf = lin(td, t1 - 60, t1 + 200); s.u = u; s.k = u; /* even: the figure beside the dot counts in equal steps, and the dot goes down at one speed (read blind, a count that bunched at the end was faulted by two readers in three) */
      sendClock.maxDt = Math.max(sendClock.t0 === s.t0 ? sendClock.maxDt : 0, s.last ? rn - s.last : 0); sendClock.t0 = s.t0; s.last = rn; if (td >= tL && !s.dot) { sendClock.line = now; sendClock.lineLate = td - tL; s.dot = true; s.dotAt = now; fillUntil = rn + 300; refreshStates(); } else if (td < tL && s.dot) { s.dot = false; refreshStates(); }
      s.fig = lin(td, tL + 40, tL + 170); s.tick = s.fig; s.arr = lin(td, tL + 40, tL + 175); /* the ending is one beat: the figure by the mark, the figure on the scale and the card all arrive together as the dot stops (read blind, an ending that came in three steps over a third of a second lost to this with every reader) */ s.tko = lin(s.k, 0.01, 0.07); s.tkx = 1 - lin(s.k, 0.04, 1); /* it leaves 0 km with the line, not an eighth of the way after: standing on the scale's end it cannot be told from the end */ /* on the narrow page the scale's tick goes out from 0 km as the dot leaves the ground and comes home with it */
      if (fromEmpty) s.wipe = td >= tL + 10 ? 1 : 0; /* the card is whole under the band's words from the moment they begin to give way to it */ else { s.wipe = s.arr * s.arr * (3 - 2 * s.arr); sendWipe = s.wipe; }
      if (td >= tL + 175 && !rev) { sendClock.land = now; sendClock.landLate = td - tL - 175; delete p.send; arriving = false; requestAnimationFrame(invalidate); setTimeout(invalidate, 120); /* the band's last words are drawn once more at full strength */ }
    } else { s.g = 0; s.on = false; s.k = 0; s.fig = s.tick = s.arr = 0; s.wipe = 0; if (!fromEmpty) sendWipe = 0; } }
  for (const p of [...pinned.values()]) if (p.back) { const bk = p.back, rn = performance.now(); bk.u = Math.min(1, Math.max(0, bk.u + Math.min(100, rn - (bk.rl ?? bk.t0)) / BACK_MS * (bk.dir < 0 ? -1.3 : bk.rate || 1))); bk.rl = rn; const u = bk.u, ue = lin(u, 0.07, 0.5), e = ue * ue * (3 - 2 * ue); /* one thing at a time: the scale's figure goes, then the ring comes home to the ground in about 220 ms, and the card's edge leaves for the row only as the ring arrives; any quicker and a slow machine draws too few pictures of the ring to follow */ /* one value for the whole put back: asked for again, it runs back down from where it is */ if (u <= 0 && bk.dir < 0) { unBack(p); continue; } p.back.k = 1 - e; p.back.wipe = 1; moving = true; { const d = $('dock'), so = lin(u, 0.04, 0.42); /* the row takes its outline as the card dims: one hands over to the other */ d.classList.toggle('stay', u < 0.42); d.style.setProperty('--stay', (1 - lin(u, 0.26, 0.4)).toFixed(3)); /* the lower line's ground goes as the band's words come: never a dark box, never a line cut through */ p.back.room = 1 - lin(u, 0.05, 0.4); /* the scale's figures close up while the card goes, not afterwards */ p.back.o = 1 - lin(u, 0.06, 0.23); /* drawn with this in the card's own draw call on the canvas, and as its opacity in the overlay: a picture of the element re-taken each frame came several frames late */ d.style.setProperty('--words', lin(u, 0.08, 0.18).toFixed(3)); /* the words are at half strength before the card is below it: the cell is never an empty box */ if (p.back.bar) { /* with a bar going to the row, the card dims from the frame the bar leaves it and the band's words wait for the landing; the two cross with neither readable */ const cut = u >= 0.855 && queued == null; { const fq = lin(u, 0.62, 0.8), ft = queued != null ? 0 : fq * fq * (3 - 2 * fq); bk.fo = bk.fo == null ? ft : bk.fo + Math.max(-0.34, Math.min(0.34, ft - bk.fo)); /* the card's words go while its edge is on the way to the row and are out before the edge lands; the band's words begin only on the landing. The two sets are never on the cell together, and the cell is empty only for the edge's last tenth of a second. With another row waiting the card comes back to its dimmed strength and stays */ p.el.style.setProperty('--lo', (1 - lin(u, 0, 0.3)).toFixed(3)); p.el.classList.add('letting'); /* the outline lets go as a plain fade, done as the edge leaves */ } /* with another row waiting to go down the card stays, dimmed, until that one takes its place: the band never says nothing is at depth between the two */ d.classList.add('keep'); d.classList.toggle('stay', !cut); d.classList.toggle('out', cut); /* the lower line is part of the card: it dims and goes with it, and its ground is never taken from under it. Once the card is out the cell has its own ground, so the band's words come up on the panel and not on a hole */ { const dip = lin(u, 0.36, 0.5); p.back.o = cut ? 0 : (1 - 0.12 - 0.28 * dip * dip * (3 - 2 * dip)) * (1 - bk.fo); d.style.setProperty('--shut', (1 - lin(u, 0, 0.12)).toFixed(3)); /* the card answers the key in its first frame: it gives up an eighth of its light at once and its close control begins to go, while the ring is still on its way up */ d.style.setProperty('--stay', p.back.o.toFixed(3)); } p.back.room = 1 - lin(u, 0.5, 0.97); /* the earthquake's own figure is gone at the start and its tick is home at the half, so the others can take their places back over a quarter of a second; over the last tenth they went 800 px a second, which read as a jump */ /* the scale keeps the earthquake's mark until the card and its words go, then closes up */ /* it dims by four tenths in the frames the bar leaves it, holds there readable while the bar is on its way, and goes as the bar lands */ d.style.setProperty('--words', (cut ? 1 - (1 - lin(u, 0.855, 0.905)) ** 2 : 0).toFixed(3)); /* the card holds at six tenths, then in one frame it is out and the words are in at half strength and rising: the cell is never an empty box, and the two are never read through each other */ /* they start once the card is out (0.66), so the two sets of words are never on show together */ } { const tk = scale.ev.tick, x0 = +scale.layers[0].rect.getAttribute('x'), x1 = +tk.getAttribute('x1'); d.style.setProperty('--tkx', ((x0 - x1) * e).toFixed(1) + 'px'); d.style.setProperty('--tko', Math.min(1, p.back.k / 0.2).toFixed(3)); d.style.setProperty('--evf', (1 - lin(u, 0, 0.065)).toFixed(3)); } /* the scale's tick goes home to 0 km in step with the ring on the Earth; its figure goes first, so the scale never says 522 km at a place that is not 522 km */ p.gap.classList.add('sending'); p.back.mark = p.back.bar ? edgeBarStep(p, (u * BACK_MS - 150) * 1.25 /* the edge shows at the card in the ring's last frames and sets off as the ring lands; it runs a quarter quicker than on a send, so an undo is done in half a second */) : so * so * (3 - 2 * so); { const sv = HIC && p.back.bar ? '0' /* on the canvas the outline is drawn from its own picture; the row's picture is left alone, as re-taking it each frame cost frames */ : p.back.mark.toFixed(3); if (p.back.sv !== sv) { p.back.sv = sv; p.gap.style.setProperty('--so', sv); } } } if (u >= 1) { const d0 = $('dock'); p.el.classList.remove('letting'); p.el.style.removeProperty('--lo'); sendWipe = null; d0.classList.remove('stay', 'keep', 'out'); p.gap.classList.remove('sending'); d0.style.removeProperty('--tkx'); d0.style.removeProperty('--tko'); d0.style.removeProperty('--evf'); recall(p.i); if (queued != null) { const q = queued; queued = null; if (!pinned.has(q)) { pull(q); arriving = !!(pinned.get(q) && pinned.get(q).send); if (arriving) $('dock').classList.add('handed'); /* this card follows another out of the band: the band was never empty, so its empty words stay unwritten under the card coming in */ /* the band is told in this same frame: it is never without its arriving state for a picture */ } } } else if (p.back.solo) sendWipe = Math.max(0.001, p.back.wipe); }
  for (const p of pinned.values()) { const st = p.send || p.back; if (st && !st.cell) st.cell = $('dockCard').offsetHeight; if (!p.send && !p.back) p.gap.classList.remove('sending'); }
  { const sp = pinned.get(dockI()), cell = sp && (sp.send || sp.back) ? (sp.send || sp.back).cell : 0, w = sendWipe == null ? '' : ((1 - sendWipe) * cell).toFixed(1); if (w !== wipeCss) { wipeCss = w; const d = $('dock'); d.style.setProperty('--roll', (w === '' ? '0' : w) + 'px'); d.style.setProperty('--cellh', cell + 'px'); if (sendWipe == null || !rollingOut) d.style.setProperty('--words', '1'); /* on a put back the frame step sets the band's words itself */ d.classList.toggle('wiping', sendWipe != null && sendWipe > 0); } }
  { const sp = pinned.get(dockI()), sd = sp && sp.send, key = sd ? [sd.words ?? 1, sd.cover ?? 1, sd.tick || 0, sd.arr || 0, sd.tkx ?? -1].map(v => v.toFixed(3)).join() : ''; if (key !== landWas) { landWas = key; const d = $('dock'), w = $('dockWhere'); d.classList.toggle('timed', !!sd);
      if (sd) { d.style.setProperty('--words', (sd.words ?? 1).toFixed(3)); d.style.setProperty('--cover', (sd.cover ?? 1).toFixed(3)); d.style.setProperty('--tick', (sd.tick || 0).toFixed(3)); if ((sd.tkx ?? -1) >= 0) { const tk = scale.ev.tick; d.style.setProperty('--tko', Math.max(sd.tko || 0, sd.tick).toFixed(3)); d.style.setProperty('--tkx', ((+scale.layers[0].rect.getAttribute('x') - +tk.getAttribute('x1')) * sd.tkx).toFixed(1) + 'px'); } else { d.style.removeProperty('--tko'); d.style.removeProperty('--tkx'); } sp.gap.style.setProperty('--so', (1 - sd.arr).toFixed(3)); for (const e of w.children) { e.style.animation = 'none'; e.style.opacity = lin(sd.arr, 0.5, 1).toFixed(3); } }
      else { d.style.setProperty('--words', '1'); d.style.setProperty('--cover', '1'); d.style.removeProperty('--tko'); d.style.removeProperty('--tkx'); for (const e of w.children) e.style.opacity = ''; } invalidate(); /* the band is drawn again with what was just set */ } }
  if (false && !arriving && wasArriving && view.qTarget) arriving = true; // the Earth is still turning the earthquake into view: the band waits, and says where it is as the mark comes up at the end of the turn
  if (arriving !== wasArriving) { wasArriving = arriving; $('dock').classList.toggle('arriving', arriving); } // the band says where the card is only once the card is nearly there
  if (view.zoom.settled && view.zoom.k !== 220) view.zoom.k = 220;
  const z = view.zoom.x, s = Math.min(1, Math.max(0, z / 1.6)), k = s * s * (3 - 2 * s) * 0.93;
  // Zooming closes in on the selected hypocentre itself, so the focus sits at its depth along the section target.
  if (!view.stretch.settled) { view.stretch.step(dt); moving = true; }
  // While waves are followed on a desk the Earth stands back a little and a little higher, so what the replay says is
  // read beneath it and not over it.
  frameBack.target = wave && !narrow.matches ? 1 : 0; if (!frameBack.settled) { frameBack.step(dt); moving = true; }
  if (wave && sayRect) { const g = view.layout.globe, need = Math.min(0.24, Math.max(0.03, (g.cy + g.radius + 8 - sayRect.y) / (2 * g.radius))); if (Math.abs(need - BACK) > 0.0005) { BACK += (need - BACK) * Math.min(1, dt * 9); moving = true; } }
  if (wave && !wave.field) waveText(); // picks the arrival times up as soon as they are ready
  if (wave && wave.run) { // runs to its ending and rests there, so the last picture (the S shadow) can be read; Stop clears it
    if (!wave.field || !view.stretch.settled) { /* the paths are still being worked out, or the depth scale is still changing: the clock waits */ moving = true; } else if (wave.t < wave.end) wave.t = Math.min(wave.end, wave.t + dt * WAVE.rate); else { wave.run = false; wavePause.textContent = 'Play'; }
    waveText(); moving = true; }
  scene.cam.stretch = view.stretch.x;
  // The zoom closes on the earthquake at depth itself, wherever the Earth has been turned to; with none at depth, on the one the cursor is on.
  const fi = dockI() >= 0 ? dockI() : cursor, want = scene.radius(Math.max(0, fi >= 0 ? store.depth[fi] : 0)), wantP = fi >= 0 ? m3v(qmat3(view.q), unit(store.lon[fi], store.lat[fi])).map(c => c * want) : TARGET.map(c => c * want);
  if (Math.abs(want - focusR) > 1e-5) focusR += (want - focusR) * (1 - Math.exp(-dt * 13)); else focusR = want;
  if (!focusP) focusP = wantP;
  { const d = Math.hypot(wantP[0] - focusP[0], wantP[1] - focusP[1], wantP[2] - focusP[2]); if (d > 1e-5 && !view.qTarget) { const a = 1 - Math.exp(-dt * 13); focusP = focusP.map((c, n) => c + (wantP[n] - c) * a); if (z > 0.01) moving = true; } else focusP = wantP; }
  { const tgd = now - dimHold < 150 ? 0.22 : 1; dimV += (tgd - dimV) * 0.2; if (Math.abs(tgd - dimV) < 0.01) dimV = tgd; else invalidate(); scene.setDim(dimV); }
  scene.setCamera({ w: view.w, h: view.h, dpr: view.dpr, q: view.q, zoom: z, focus: [focusP[0] * k, focusP[1] * k, focusP[2] * k], view: (v => { const s = BACK * frameBack.x * Math.max(0, 1 - k); return s ? { cx: v.cx, cy: v.cy - v.radius * s, radius: v.radius * (1 - s) } : v; })(zoomView(k)), cut: view.cut, stretch: view.stretch.x });
  return moving;
}
// Zoomed in, the core lies to the left of the focus. Where the table stands on that side the focus moves right, so the
// table does not come to sit over the core.
function zoomView(k) {
  const g = view.layout.globe, L = view.layout.desk;
  return L.x + L.w < g.cx ? { cx: g.cx - k * g.radius * 0.18, cy: g.cy, radius: g.radius } : g; // a little left of the middle, so the ground above the earthquake stays in the picture
}
// True while an event lies on a cut face or under the whole surface: false when it hangs in the removed quarter,
// clear of both faces, where any mark would be read against the wrong layer.
function onFace(i) { if (!view.cut) return true; const w = scene.worldOf(store.lon[i], store.lat[i], store.depth[i]); return !(w[0] > OFF_FACE && w[2] > OFF_FACE); }
function cardRect(p) {
  // The card's place is the left part of the band under the Earth. It flies there from its place in the list.
  const t = p.t.x, snap = v => Math.round(v * view.dpr) / view.dpr, to = view.layout.slot;
  // In the list the card stands over its row's place name, so the name it carries leaves from, and comes back to, the name in the row.
  if (p.dx == null && p.w) { const g = p.gap.getBoundingClientRect(), c = p.gap.querySelector('.c-place'); p.dx = c && g.width ? Math.max(0, Math.min(c.getBoundingClientRect().left - g.left - 14, p.from.w - p.w)) : 0; }
  const fx = p.from.x + (p.dx || 0);
  return { x: snap(fx + (to.x - fx) * t), y: snap(p.from.y + (to.y - p.from.y) * t), w: p.w, h: p.h, t };
}
// ---------- the dock: where the earthquake at depth is, in words, on the scale and on the Earth ----------
const SVG = (tag, attrs = {}, text) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
const LAYERS = [['Upper mantle', 0, 410, 'oklch(0.33 0.08 350)'], ['Transition zone', 410, 660, 'oklch(0.40 0.12 20)'], ['Lower mantle', 660, 2891, 'oklch(0.48 0.14 35)'], ['Outer core', 2891, 5150, 'oklch(0.76 0.16 65)'], ['Inner core', 5150, 6371, 'oklch(0.93 0.05 95)']];
const layerOf = km => km < 35 ? 'Crust' : LAYERS.find(l => km < l[2])[0];
const fmtKm = km => Math.round(km).toLocaleString('en-GB') + NBSP + 'km';
const wayIn = km => { const p = km / EARTH_KM * 100; return (p < 0.05 ? 'less than 0.1' : p < 1 ? p.toFixed(1) : String(Math.round(p))) + '% of the way to the centre'; };
// A figure on the scale: the number, then its unit set smaller and quieter so each figure reads as one thing and
// a row of them does not run together.
const setFig = (t, s) => { const [n, u] = s.split(NBSP); t.textContent = n; t.append(SVG('tspan', { class: 'u' }, NBSP + u)); };
const scale = (() => { const root = $('scale');
  const head = SVG('text', { class: 'head', x: 14, y: 17 }, 'DEPTH BELOW THE SURFACE'), note = SVG('text', { class: 'note', y: 94 }), bracket = SVG('path');
  const layers = LAYERS.map(([name, a, b, fill]) => ({ a, b, rect: SVG('rect', { y: 44, height: 14, fill }), text: SVG('text', { y: 36 }, name), lead: SVG('line'), w: 0 }));
  const figs = [0, 410, 660, 2891, 5150, 6371].map(km => ({ km, text: SVG('text', { class: 'fig', y: 75 }), lead: SVG('line'), w: 0 })); for (const f of figs) setFig(f.text, fmtKm(f.km));
  const ev = { km: 0, text: SVG('text', { class: 'ev', y: 75 }), lead: SVG('line', { class: 'ev' }), tick: SVG('line', { class: 'ev tk', y1: 40, y2: 62 }), w: 0, ev: true };
  root.append(head, ...layers.flatMap(l => [l.rect, l.lead, l.text]), ...figs.flatMap(f => [f.lead, f.text]), bracket, note, ev.tick, ev.lead, ev.text);
  root.style.visibility = 'hidden'; // until it has been laid out once
  return { root, head, note, bracket, layers, figs, ev }; })();
// Labels keep the order of the things they name, are centred on them where there is room and stand aside where there is not.
function spread(items, lo, hi, gap) {
  let edge = lo; for (const it of items) { it.l = Math.max(edge, Math.min(hi - it.w, it.x - it.w / 2)); edge = it.l + it.w + gap; }
  edge = hi; for (let k = items.length - 1; k >= 0; k--) { const it = items[k]; if (it.l + it.w > edge) it.l = edge - it.w; edge = it.l - gap; }
}
let scaleSig = '', dockSig = '';
function drawScale(i) {
  const W0 = view.layout.scaleW; if (!W0) return;
  const sdS = i >= 0 && pinned.get(i) ? pinned.get(i).send : null, bkS = i >= 0 && pinned.get(i) ? pinned.get(i).back : null, mk = sdS ? (sdS.t0 && sdS.vt - sdS.t0 >= 420 ? 1 : (t => t * t * (3 - 2 * t))(lin(sdS.t0 ? sdS.vt - sdS.t0 : 0, 0, 420)) / 2.2) /* slid aside over the first four tenths, not stepped; */ /* on a send the scale makes room at once, at the key: read blind three ways, readers preferred the figures already in place when the earthquake's own figure comes */ : bkS ? (bkS.room != null ? bkS.room / 2.2 : 1) : 1 /* while an earthquake is on its way down the scale's figures keep their places; they slide aside only as its own figure comes */; const sig = W0 + '|' + view.stretch.x.toFixed(4) + '|' + i + '|' + mk.toFixed(3); if (sig === scaleSig) return; scaleSig = sig; if (scale.root.style.visibility) scale.root.style.visibility = '';
  const small = narrow.matches, tight = W0 < 450, slim = W0 < 350, pad = slim ? 6 : small ? 9 : 14, W = W0 - pad * 2, x = km => pad + W * (1 - scene.radius(km)), wide = t => t.w || (t.w = t.text.getComputedTextLength() || t.text.textContent.length * 6.6);
  for (const l of scale.layers) { const a = x(l.a), b = x(l.b); l.rect.setAttribute('x', a.toFixed(1)); l.rect.setAttribute('width', Math.max(0.5, b - a - 1).toFixed(1)); l.x = (a + b) / 2; wide(l); }
  if (tight) { const A = scale.layers.filter((_, k) => k % 2 === 0), B = scale.layers.filter((_, k) => k % 2); spread(A, pad, pad + W, 10); spread(B, pad, pad + W, 10); } else spread(scale.layers, pad, pad + W, 12);
  scale.layers.forEach((l, k) => { l.ty = tight && k % 2 === 0 ? 22 : 36; l.text.setAttribute('y', l.ty); }); scale.head.style.display = tight ? 'none' : ''; // a narrow scale sets the layer names on two lines
  for (const l of scale.layers) { l.text.setAttribute('x', l.l.toFixed(1)); const c = Math.min(l.l + l.w - 4, Math.max(l.l + 4, l.x)), off = Math.abs(l.l + l.w / 2 - l.x) > 3;
    for (const [k, v] of [['x1', c], ['y1', l.ty + 3], ['x2', l.x], ['y2', 44]]) l.lead.setAttribute(k, (+v).toFixed(1)); l.lead.style.display = off || l.ty < 30 ? '' : 'none'; }
  const ev = scale.ev, on = i >= 0; ev.tick.style.display = ev.lead.style.display = ev.text.style.display = on ? '' : 'none';
  if (on) { const t = fmtKm(store.depth[i]); if (ev.text.textContent !== t) { setFig(ev.text, t); ev.w = 0; } ev.km = store.depth[i]; }
  const figs = (on ? [...scale.figs, ev] : scale.figs.slice()).sort((a, b) => a.km - b.km);
  for (const f of figs) { f.x = x(f.km); wide(f); }
  if (mk < 1) { const gap0 = slim ? 6 : small ? 8 : 12; spread(scale.figs, pad, pad + W, gap0); for (const f of scale.figs) f.l0 = f.l; }
  // Where the row is too narrow for every figure, the earthquake's own figure keeps its place and the boundary figure
  // nearest to it steps out, rather than any figure being pushed off the end of the scale.
  { const gap = slim ? 6 : small ? 8 : 12, more = on ? 12 - gap : 0 /* the earthquake's own figure stands 12 px clear on each side on any screen, so on a phone it is not read as one of a run of boundary figures */, need = () => figs.reduce((s, f) => s + f.w, 0) + gap * (figs.length - 1); if (more) ev.w += more * 2;
    for (const f of scale.figs) { f.text.style.display = ''; f.lead.style.display = ''; }
    while (on && figs.length > 2 && need() > W) { let k = -1; figs.forEach((f, j) => { if (f !== ev && (k < 0 || Math.abs(f.x - ev.x) < Math.abs(figs[k].x - ev.x))) k = j; }); figs[k].text.style.display = 'none'; figs[k].lead.style.display = 'none'; figs.splice(k, 1); }
    spread(figs, pad, pad + W, gap); if (more) { ev.w -= more * 2; ev.l += more; } }
  for (const f of figs) { const fl = mk < 1 && !f.ev && f.l0 !== undefined ? f.l0 + (f.l - f.l0) * (v => v * v * (3 - 2 * v))(Math.min(1, mk * 2.2)) /* aside before the new figure is firm, so the two never lie over each other */ : f.l; f.text.setAttribute('x', fl.toFixed(1)); const c = Math.min(fl + f.w - 3, Math.max(fl + 3, f.x));
    for (const [k, v] of [['x1', f.x], ['y1', f.ev ? 62 : 58], ['x2', c], ['y2', 65]]) f.lead.setAttribute(k, (+v).toFixed(1)); }
  if (on) { ev.tick.setAttribute('x1', ev.x.toFixed(1)); ev.tick.setAttribute('x2', ev.x.toFixed(1)); }
  // The stretch is shown on the scale itself: the bracket marks the outer 700 km, and it is three times as wide when stretched.
  const b0 = x(0), b1 = x(700), stretched = view.stretch.target > 0.5;
  scale.bracket.setAttribute('d', `M${b0.toFixed(1)} 86v5H${b1.toFixed(1)}v-5`);
  scale.note.setAttribute('x', (b1 + 8).toFixed(1)); const say = stretched ? 'Outer 700\u00a0km drawn 3\u00d7 thicker' : 'Outer 700\u00a0km at its true thickness'; if (scale.note.textContent !== say) scale.note.textContent = say;
}
// The marks on the Earth for the docked earthquake: a ring at the hypocentre, a plumb line up to the ground, and its depth.
const marks = { plumb: $('plumb'), ground: $('ground'), ring: $('ring'), stay: (() => { const c = $('ring').cloneNode(); c.id = 'stay'; c.setAttribute('hidden', ''); $('ring').before(c); return c; })() /* the earthquake's own point, which stays at its depth while the measuring ring leaves it */, lab: $('depthLab'), rect: null, seen: true };
function drawMarks(i, settled) {
  const P = view.layout.pic, hide = (...e) => { for (const x of e) x.setAttribute('hidden', ''); };
  const now = performance.now(), dtm = Math.min(64, now - (marks.at || now)); marks.at = now;
  const inPic = p => p.x > P.x && p.x < P.x + P.w && p.y > P.y && p.y < P.y + P.h;
  const at = j => { const km = store.depth[j], w = scene.worldOf(store.lon[j], store.lat[j], km), g = scene.worldOf(store.lon[j], store.lat[j], 0); return { km, w, a: scene.project(w), b: scene.project(g) }; };
  marks.rect = null; marks.seen = true; let want = false;
  if (i >= 0) { const m = at(i); marks.seen = onFace(i) && !occluded(scene.cam.eye, m.w, view.cut); if (resetKeep && !view.qTarget) resetKeep = false; want = (marks.seen || resetKeep) && settled && inPic(m.a); const sd = pinned.get(i) && pinned.get(i).send; if (sd && !sd.drop) want = false; if (sd && sd.drop && want && marks.i === i) marks.o = 1; }
  // The mark comes and goes over a few frames, and for as long as any of it shows it stays on its point. One that is
  // going keeps its own earthquake until it has gone, so a mark never jumps from one earthquake to another.
  if (marks.o > 0 && marks.i !== i && marks.i >= 0 && marks.i < rows.length) want = false; else marks.i = i;
  const j = marks.i; marks.o = reducedMotion.matches ? (want ? 1 : 0) : Math.min(1, Math.max(0, (marks.o || 0) + (want ? dtm : -dtm) / 170));
  { const sT = i >= 0 && pinned.get(i) && pinned.get(i).send; marks.ground.setAttribute('r', innerWidth >= 1020 ? '7' : '5'); if (sT && !sT.drop && marks.i === i) { // while the Earth turns to it, a ring on the ground above the earthquake rides the turn: the eye has the place before the line drops from it
      const m = at(i), gw = scene.worldOf(store.lon[i], store.lat[i], 0).map(v => v * 1.003), vis = inPic(m.b) && !occluded(scene.cam.eye, gw, view.cut) && !(view.cut && gw[0] > 0.02 && gw[2] > 0.02) /* never in the air where the wedge was cut away: there it would read as a mark deep inside */; sT.gv = Math.min(1, Math.max(0, (sT.gv || 0) + (vis ? dtm : -dtm) / 120)); if (vis && sT.gt == null) sT.gt = sT.vt || 0;
      hide(marks.plumb, marks.ring, marks.stay); marks.lab.hidden = true; marks.o = 0; marks.ground.setAttribute('cx', (m.b.x - P.x).toFixed(1)); marks.ground.setAttribute('cy', (m.b.y - P.y).toFixed(1)); marks.ground.removeAttribute('hidden'); marks.ground.style.opacity = sT.gv.toFixed(3); marks.ground.style.fill = (sT.vt || 0) - (sT.t0 || 0) >= (sT.tL || 620) ? 'var(--focus)' : ''; invalidate(); return; } }
  if (!(j >= 0) || marks.o <= 0) { marks.o = 0; hide(marks.plumb, marks.ground, marks.ring, marks.stay); marks.lab.hidden = true; if (want || marks.i !== i) { marks.i = i; invalidate(); } return; }
  if (marks.o < 1 || marks.i !== i) invalidate();
  const sp = pinned.get(j), grow = sp && (sp.send || sp.back) ? (sp.send || sp.back).k : 1; if (grow < 1) invalidate();
  const A = at(j), { km, b } = A, a = grow < 1 ? { x: b.x + (A.a.x - b.x) * grow, y: b.y + (A.a.y - b.y) * grow } : A.a, away = sp && sp.back ? 1 - lin(sp.back.u, 0.5, 0.8) : 1 /* the ring is whole all the way up its line and goes once it is home on the ground; none of it is left when the band says nothing is at depth */, op = (marks.o * away).toFixed(3); const sd = sp && sp.send; marks.labO = sd ? Math.max(sd.lf || 0, sd.fig || 0, sd.gt == null ? 0 : Math.min(reducedMotion.matches ? lin((sd.vt || 0) - sd.gt, 0, 340) : sd.drop ? 0.4 + 0.6 * lin((sd.vt || 0) - sd.drop, 0, 140) : 0 /* the ring waits on the ground from the key, so the figure takes its time from the dot: it is there, faint and reading 0 km, on the frame the dot leaves the filled ring, and whole a few frames on. It never arrives in one step and is never first seen part-way down, however long a frame is */, 2 * (sd.gv || 0))) /* the figure comes up with the ring on the ground reading 0 km, then counts down with the bead: the move is the measurement, and the count has a beginning (read blind, a figure first seen part-way down lost to this) */ : grow < 1 ? Math.max(0, (marks.labO ?? 0) - dtm / 220) : Math.min(1, (marks.labO ?? 1) + dtm / 170); if (marks.labO < 1) invalidate(); for (const e of [marks.plumb, marks.ground, marks.ring, marks.lab]) { const o = sd ? (e === marks.ground ? Math.max(sd.g || 0, sd.gv || 0).toFixed(3) : e === marks.lab ? '1' : (sd.b || 0).toFixed(3)) : op; if (e.style.opacity !== o) e.style.opacity = o; }
  marks.ground.style.fill = sd && (sd.b || 0) < 1 ? 'var(--focus)' : '';
  const lenA = Math.hypot(b.x - A.a.x, b.y - A.a.y); if (sd && !sd.lineMs) sd.lineMs = Math.round(150 + 400 * Math.sqrt(Math.min(1, km / 700))); /* the descent takes longer the deeper it goes */ /* never so quick that the line is not seen going down, however short it is */ const len = Math.hypot(b.x - a.x, b.y - a.y), R0 = Math.min(narrow.matches ? 7 : 9, Math.max(3.5, lenA / 2)), R = R0, line = len >= R + 7, ux = line ? (b.x - a.x) / len : 0.7, uy = line ? (b.y - a.y) / len : -0.7;
  // While the camera moves the Earth is drawn coarser and, off the cut face, draws no dot at all: the mark then carries the earthquake's colour itself, so it is whole in every frame of a zoom or a reset, and for a moment after, until the Earth's own dot is back under it.
  if (resetKeep || !view.zoom.settled) fillUntil = performance.now() + 300; { const f = (sd && !sd.dot) /* on its way down the bead is the earthquake's own colour, and becomes its dot */ || performance.now() < fillUntil; marks.ring.style.fill = f ? rows[j].style.getPropertyValue('--d') : ''; /* the bead that leads the line down is already the earthquake's dot, in its colour and at its size */ if (f) invalidate(); }
  if (sp && sp.back) { const st = marks.stay; st.removeAttribute('hidden'); st.setAttribute('r', R); st.setAttribute('cx', (A.a.x - P.x).toFixed(1)); st.setAttribute('cy', (A.a.y - P.y).toFixed(1)); st.style.fill = rows[j].style.getPropertyValue('--d'); st.style.stroke = 'none'; st.style.opacity = (marks.o * (1 - lin(sp.back.u, 0.45, 0.8))).toFixed(3); } else marks.stay.setAttribute('hidden', ''); /* put back, the earthquake is still where it happened: only the measurement of it is withdrawn. Its point stays at its depth and fades to the picture's own quiet dot */
  marks.ring.removeAttribute('hidden'); marks.ring.setAttribute('r', R); marks.ring.setAttribute('cx', (a.x - P.x).toFixed(1)); marks.ring.setAttribute('cy', (a.y - P.y).toFixed(1));
  if (line) { for (const [k, v] of [['x1', b.x - ux * Math.min(len - R, lenA - R0) - P.x], ['y1', b.y - uy * Math.min(len - R, lenA - R0) - P.y], /* the line stops where the dot's edge will be; the bead goes the last few pixels alone and opens there */ ['x2', b.x - ux * 4.5 - P.x], ['y2', b.y - uy * 4.5 - P.y]]) marks.plumb.setAttribute(k, v.toFixed(1));
    marks.ground.setAttribute('cx', (b.x - P.x).toFixed(1)); marks.ground.setAttribute('cy', (b.y - P.y).toFixed(1)); marks.plumb.removeAttribute('hidden'); marks.ground.removeAttribute('hidden'); } else if (sd && lenA >= R + 7) { hide(marks.plumb); marks.ground.setAttribute('cx', (b.x - P.x).toFixed(1)); marks.ground.setAttribute('cy', (b.y - P.y).toFixed(1)); marks.ground.removeAttribute('hidden'); /* the ring is on the ground before the line leaves it */ } else if (sd && (sd.b || 0) < 1) { hide(marks.plumb); marks.ground.setAttribute('cx', (b.x - P.x).toFixed(1)); marks.ground.setAttribute('cy', (b.y - P.y).toFixed(1)); marks.ground.removeAttribute('hidden'); marks.ground.style.opacity = (1 - (sd.b || 0)).toFixed(3); invalidate(); } else hide(marks.plumb, marks.ground);
  // The depth is written level at the head of the line, outside the Earth; where that is off the picture, beside the mark.
  const counts = lenA >= (narrow.matches ? 7 : 9) + 7 /* the figure counts only where a line is seen going down: a dot that moves a pixel or two beside a running count says nothing, so there the depth is simply given */, shown = sd && grow < 1 && counts ? Math.round(km * grow) : km, t = fmtKm(shown); if (sd && sd.drop) { const c = sendClock.count && sendClock.count.t0 === sd.t0 ? sendClock.count : (sendClock.count = { t0: sd.t0, km, travel: lenA, counts, f: [] }); /* what the tests read, by the page's own frames: the figure drawn in each frame of the descent against how far down the dot is */ if (c.f.length < 600) c.f.push([sd.u || 0, shown]); } if (marks.lab.textContent !== t) { marks.lab.textContent = t; marks.w = 0; } marks.lab.hidden = false;
  const lw = marks.w || (marks.w = marks.lab.offsetWidth), lh = 19, put = (p, dx, dy, d) => ({ x: Math.round(p.x + dx * d - (dx < -0.3 ? lw : dx > 0.3 ? 0 : lw / 2)), y: Math.round(p.y + dy * d - (dy < -0.5 ? lh : dy > 0.5 ? 0 : lh / 2)), w: lw, h: lh });
  const inside = r => r.x > P.x + 4 && r.y > P.y + 4 && r.x + r.w < P.x + P.w - 4 && r.y + r.h < P.y + P.h - 4;
  // The figure never sits on its own dot, and while the camera is moving it keeps the side it had as long as that side still fits: it does not hop about on the way.
  const ca = sd && grow < 1 && lenA >= R + 7 && !narrow.matches ? A.a : a, clear = r => !(ca.x > r.x - R - 3 && ca.x < r.x + r.w + R + 3 && ca.y > r.y - R - 3 && ca.y < r.y + r.h + R + 3), fits = r => inside(r) && clear(r);
  const sx = ux >= 0 ? -1 : 1, cnt = sd && grow < 1 && lenA >= R + 7, cux = cnt ? (b.x - A.a.x) / lenA : ux, cuy = cnt ? (b.y - A.a.y) / lenA : uy, C = (line || cnt ? [put(b, cux, cuy, 9), put(b, 0, -1, 8), put(b, 0, 1, 8)] : [null, null, null]).concat([put(a, sx, 0, R + 6), put(a, 0, uy > 0 ? -1 : 1, R + 5), put(a, -sx, 0, R + 6)]);
  const ids = ['b', 'bu', 'bd', sx < 0 ? 'aL' : 'aR', 'av', sx < 0 ? 'aR' : 'aL'], camMoving = !!view.qTarget || !!zoomMove || !view.zoom.settled, held0 = marks.pick && (camMoving || (marks.pickI === j && marks.labO > 0)) ? ids.indexOf(marks.pick) : -1; let held = held0, beside = narrow.matches; /* on a phone the figure always stands beside the dot, in every view: dot and figure are one thing, and no move of the camera has to rearrange them */ if (beside && held >= 0 && held < 3 && !resetMove) held = -1; /* a reset carries the mark across the face and the head of its line out of the picture: the figure goes to stand beside the mark once, out of sight, at the start, and rides there to rest; it does not hop over half way */
  if (narrow.matches && resetMove && !reducedMotion.matches && held >= 0 && held < 3 && marks.rel) { marks.slide = { u: 0, x: marks.rel.x, y: marks.rel.y }; held = -1; beside = true; } else if (narrow.matches && resetMove && held < 0) beside = true; marks.swapO = 1; /* on a phone a reset carries the head of the mark's line out of the picture, so the figure goes to stand beside the mark at the start and rides there to rest. It slides there, in sight all the way: read blind, fading it out and in left it unreadable for two frames, and hopping was worse. A wide screen keeps the figure at the head of its line, where it swings round with it */
  let pick = held >= 0 && C[held] && fits(C[held]) ? held : beside && C.findIndex((c, k) => k >= 3 && c && fits(c)) >= 0 ? C.findIndex((c, k) => k >= 3 && c && fits(c)) : C.findIndex(c => c && fits(c)); if (pick < 0) pick = C.findIndex(c => c && inside(c));
  if (marks.pick && pick >= 0 && ids[pick] !== marks.pick && marks.pickI === j && marks.rel && !marks.slide && !reducedMotion.matches) marks.slide = { u: 0, x: marks.rel.x, y: marks.rel.y }; /* when it takes another side, at rest or on the way, it slides there in sight: it never jumps and never goes out for a frame */ marks.pick = pick >= 0 ? ids[pick] : ''; marks.pickI = j; const r = pick >= 0 ? C[pick] : null;
  if (!r) { marks.lab.hidden = true; return; }
  marks.lab.style.opacity = (marks.o * away * marks.labO * (marks.swapO ?? 1)).toFixed(3);
  let lx = r.x, ly = r.y; if (marks.slide) { const sl = marks.slide; sl.u = Math.min(1, sl.u + dtm / 240); const e = 1 - (1 - sl.u) ** 3, k = 1 - e; lx += (a.x + sl.x - r.x) * k; ly += (a.y + sl.y - r.y) * k; if (sl.u >= 1) marks.slide = null; else invalidate(); } marks.rel = { x: lx - a.x, y: ly - a.y }; /* where the figure stands from its mark, kept so a slide can start from there */
  marks.rect = r; marks.lab.style.transform = `translate(${lx.toFixed(1)}px, ${ly.toFixed(1)}px)`;
}
function syncDock(i) {
  drawScale(i);
  const seen = marks.seen || !!view.qTarget; // while the Earth is turning to it, the band does not flicker through "out of sight"
  // While a card is on its way the band does not yet say where it is; coming to an empty band, the band keeps its words until then.
  const wiping = sendWipe != null && sendWipe > 0, sp0 = pinned.get(i), said = !!(sp0 && sp0.send && sp0.send.arr > 0), arr = wasArriving && !(wiping && !fromEmpty) && !said, /* coming to an empty band, the band's line of words waits for the landing; over another card it rolls in with the new card */ sig = i + '|' + arr + '|' + wasArriving + '|' + rollingOut + '|' + (i >= 0 ? seen + '|' + onFace(i) : '');
  if (sig === dockSig) return; if (arr && !fromEmpty && i >= 0) return; /* another card is in the band: it and its line stay as they are until the new one comes in over them */ dockSig = sig;
  $('dockEmpty').hidden = i >= 0 && !(wasArriving && fromEmpty) && !rollingOut; const where = $('dockWhere'); where.hidden = i < 0 || arr; if (where.hidden) for (const e of where.children) e.style.animation = ''; if (i < 0) return;
  const km = store.depth[i];
  where.firstChild.textContent = seen ? `${layerOf(km)} \u00b7 ${wayIn(km)}` : onFace(i) ? 'Inside the rock from this side' : 'In the part cut away';
  $('turnBtn').hidden = seen;
}
// On a phone the list is a sheet: it rests under the band and comes up over it. It slides; with reduced motion it steps.
const sheet = new Spring(0, { stiffness: 260 }); let sheetUp = false;
function setSheet(up) {
  up = up && narrow.matches; if (up === sheetUp) return; sheetUp = up;
  const y0 = view.layout.desk.y; document.documentElement.classList.toggle('sheet-up', up);
  const b = $('sheetBtn'); b.setAttribute('aria-expanded', String(up)); b.lastChild.textContent = up ? 'Back to the Earth' : 'Show the whole list';
  measure(); sheet.set(y0 - view.layout.desk.y0); sheet.target = 0; if (reducedMotion.matches) sheet.set(0); restList(); invalidate();
}
{ const b = $('sheetBtn'); let y = null;
  b.addEventListener('pointerdown', e => { y = e.clientY; }); b.addEventListener('pointerup', e => { if (y != null && Math.abs(e.clientY - y) > 24) { setSheet(e.clientY < y); b.dataset.swiped = '1'; } y = null; });
  b.addEventListener('click', () => { if (b.dataset.swiped) { delete b.dataset.swiped; return; } setSheet(!sheetUp); });
  narrow.addEventListener('change', () => setSheet(false)); }
function turnTo(i) { if (i < 0) return; view.qTarget = targetFor(i); if (reducedMotion.matches) { view.q = view.qTarget; view.qTarget = null; } invalidate(); }
$('turnBtn').addEventListener('click', () => turnTo(dockI()));
$('backBtn').addEventListener('click', () => { const i = dockI(); if (i >= 0) { putBack(i); rows[i].focus({ preventScroll: true }); } });
// With an earthquake at depth, the whole Earth is shown north up and turned about its axis until that earthquake lies
// on the cut face, so what was sent to depth is still in view.
function homeFor(i) {
  const e = unit(store.lon[i], store.lat[i]), tilt = qaxis([1, 0, 0], 8 * RAD); let best = null, least = Infinity;
  for (let a = 0; a < 360; a += 0.02) { const q = qmul(tilt, qaxis([0, 1, 0], a * RAD)), w = m3v(qmat3(q), e); if (w[2] > 0 && w[0] > 0.0015 && w[0] < least) { least = w[0]; best = q; } } // a hair on the open side of the face, so the rock never hides it
  return best ? qnorm(best) : HOME_Q();
}
// Reset always goes back to the Loaded view: the whole Earth, north up. With an earthquake at depth the Earth is turned about
// its axis so that earthquake is on the cut face, and its mark is carried through the move and never dropped on the way.
function resetView() { const d = dockI(); zoomTo(0, CAM.reset, -1.8); turn.cap = CAM.reset; turn.to = null; view.qTarget = d >= 0 && view.cut ? homeFor(d) : HOME_Q(); resetMove = !reducedMotion.matches && qangle(view.q, view.qTarget) > 0.01; resetKeep = d >= 0 && marks.i === d && marks.o > 0.5 && !reducedMotion.matches; if (reducedMotion.matches) { view.q = view.qTarget; view.qTarget = null; } invalidate(); }
$('viewBtn').addEventListener('click', resetView);

function uploadElement(target, e) {
  const gl = scene.gl, size = canvas.getElementImageDefaultSize(e), w = Math.max(1, Math.ceil(size.width)), h = Math.max(1, Math.ceil(size.height));
  if (!target.tex || target.tw !== w || target.th !== h) {
    if (target.tex) gl.deleteTexture(target.tex);
    target.tex = scene.createTexture(); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, w, h); target.tw = w; target.th = h;
  }
  gl.bindTexture(gl.TEXTURE_2D, target.tex); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texElementSubImage2D(gl.TEXTURE_2D, 0, 0, 0, e);
}
const deskTarget = { tex: null, tw: 0, th: 0 };
// A scroll comes to rest on a whole row, so the header never cuts through a line (the end of the list is left alone).
scroller.addEventListener('scrollend', () => { const h = rowHeight(), max = scroller.scrollHeight - scroller.clientHeight, t = Math.round(scroller.scrollTop / h) * h; if (scroller.scrollTop < max - 1 && Math.abs(t - scroller.scrollTop) > 0.5) scroller.scrollTop = t; });
let deskDirty = true, lastScrollTop = 0, rowsTouched = 0; // rowsTouched: paints left in which a row repaint is put down to this page's own change
new MutationObserver(list => { if (list.some(m => !rowsEl.contains(m.target) || m.target === rowsEl && m.type === 'attributes')) { deskDirty = true; invalidate(); } else rowsTouched = 3; }).observe(desk, { subtree: true, childList: true, characterData: true, attributes: true });
// Row highlights in canvas mode. Tinting a row in the table itself would re-rasterise the whole table for every arrow
// key and every pointer move. Instead two small elements carry the highlight (one for the cursor, one for hover); each
// has its own texture, and moving it is a change of geometry only.
const bars = HIC ? ['cursor', 'hover'].map(kind => { const e = el('div', 'bar bar-' + kind); e.setAttribute('aria-hidden', 'true'); e.setAttribute('drawable', ''); canvas.appendChild(e); return { el: e, kind, tex: null, tw: 0, th: 0, i: -1 }; }) : [];
let hover = -1;
// The list's scroll thumb in canvas mode: the native scrollbar would repaint the table on every scroll, so it is hidden
// and this small element is moved instead.
// The card's place in the band is a window onto the picture. Behind it lies a plain panel, so that while a card is on
// its way there, or has just left, the window shows the band's own ground and never a hole.
const slotBack = (() => { const e = el('div', 'slot-back'); e.setAttribute('aria-hidden', 'true'); if (HIC) { e.setAttribute('drawable', ''); canvas.appendChild(e); } else document.body.prepend(e); return { el: e, tex: null, tw: 0, th: 0 }; })();
// The outline a row takes when its earthquake comes back to it, as a picture of its own: drawn on the canvas at the strength the moment asks for, in the same frame. A fresh picture of the row itself comes some frames late.
const rowMark = HIC ? (() => { const e = el('div', 'row-mark'); e.setAttribute('aria-hidden', 'true'); e.setAttribute('drawable', ''); canvas.appendChild(e); return { el: e, tex: null, tw: 0, th: 0 }; })() : null;
const thumb = HIC ? (() => { const e = el('div', 'thumb'); e.setAttribute('aria-hidden', 'true'); e.setAttribute('drawable', ''); canvas.appendChild(e); return { el: e, tex: null, tw: 0, th: 0, h: 0 }; })() : null;
// The selected event stays in sight. When its row is scrolled out of the list, a copy of its figures is held at the
// edge it left by; a click or tap on it brings the row back.
const stuck = (() => { const e = el('div', 'stuck'); e.setAttribute('aria-hidden', 'true'); if (HIC) { e.setAttribute('drawable', ''); canvas.appendChild(e); } else { e.hidden = true; grid.appendChild(e); } return { el: e, tex: null, tw: 0, th: 0, i: -1, w: 0 }; })();
function fillStuck() { if (stuck.i === cursor || cursor < 0) return; stuck.i = cursor; stuck.el.replaceChildren(...figures(cursor), el('b')); stuck.el.style.setProperty('--d', css(...depthColour(store.depth[cursor]))); }
function stuckSide() {
  if (cursor < 0 || scroller.hidden || !rows.length) return 0;
  const h = rowHeight(), top = cursor * h;
  return top + h <= scroller.scrollTop + 1 ? -1 : top >= scroller.scrollTop + scroller.clientHeight - 1 ? 1 : 0;
}
function drawStuck() {
  const side = stuckSide(); if (!side || !stuck.tex) { place(stuck.el, -4000, -4000); return; }
  const r0 = rowScreen(0).clip, h = rowHeight(), r = { x: r0.x, y: side < 0 ? r0.y : r0.y + r0.h - h, w: r0.w, h };
  if (stuck.w !== r.w) { stuck.w = r.w; stuck.el.style.width = r.w + 'px'; }
  if (stuck.el.dataset.side !== String(side)) stuck.el.dataset.side = side;
  scene.drawHtml(stuck.tex, r, { clip: r0 }); place(stuck.el, r.x, r.y);
}
function layStuck() { // without HTML-in-Canvas the same element simply lies over the list's edge
  if (HIC) return; const side = stuckSide(); stuck.el.hidden = !side; if (!side) return;
  stuck.el.dataset.side = side; stuck.el.style.width = scroller.clientWidth + 'px';
  stuck.el.style.top = (side < 0 ? scroller.offsetTop : scroller.offsetTop + scroller.clientHeight - rowHeight()) + 'px'; stuck.el.style.left = scroller.offsetLeft + 'px';
}
scroller.addEventListener('scroll', layStuck, { passive: true });
stuck.el.addEventListener('click', () => { if (cursor < 0) return; const h = rowHeight(); scroller.scrollTop = Math.max(0, cursor * h - h); layStuck(); invalidate(); });
function drawThumb() {
  const max = scroller.scrollHeight - scroller.clientHeight; if (max <= 0 || !thumb.tex) { place(thumb.el, -4000, -4000); return; }
  const r0 = rowScreen(0).clip, h = Math.max(28, Math.round(r0.h * scroller.clientHeight / scroller.scrollHeight));
  if (thumb.h !== h) { thumb.h = h; thumb.el.style.height = h + 'px'; }
  const r = { x: r0.x + r0.w - 7, y: r0.y + (r0.h - h) * scroller.scrollTop / max, w: 4, h };
  scene.drawHtml(thumb.tex, r, { clip: r0 }); place(thumb.el, r.x, r.y);
}
// Tell the browser where a drawn element is on screen (for hit testing, focus and find), only when that has changed.
const placed = new WeakMap();
function place(e, x, y) { const k = x + ',' + y; if (placed.get(e) === k) return; placed.set(e, k); canvas.updateElementGeometry(e, { canvasTransform: new DOMMatrix().translate(x, y) }); }
const range = (a, b) => { const o = []; for (let k = a; k <= b; k++) o.push(k); return o; };
const rowHeight = () => rows.length ? rows[0].offsetHeight || 30 : 30;
// Index range of rows that intersect the list viewport.
let frameRange = [0, -1]; // the visible range fixed at the start of the current paint, so every pass agrees
function visibleRows() { const h = rowHeight(); return [Math.max(0, Math.floor(scroller.scrollTop / h)), Math.min(store.n - 1, Math.floor((scroller.scrollTop + scroller.clientHeight - 1) / h))]; }
// Where row i sits on screen in its place in the list (whether or not it is currently there).
function rowScreen(i) {
  const L = view.layout.desk, dr = desk.getBoundingClientRect(), sr = scroller.getBoundingClientRect(), h = rowHeight();
  return { x: L.x + sr.x - dr.x, y: L.y + sr.y - dr.y + i * h - scroller.scrollTop, w: scroller.clientWidth, h, clip: { x: L.x + sr.x - dr.x, y: L.y + sr.y - dr.y, w: sr.width, h: sr.height } };
}
// Only rows near the list viewport are drawable. The browser records every drawable element for each paint, so a few
// dozen cost nothing and a few hundred slow every frame. Rows beyond the margin are ordinary clipped content.
const live = new Set(), OVERSCAN = 4;
function syncDrawable() {
  const [v0, v1] = visibleRows(), a = Math.max(0, v0 - OVERSCAN), b = Math.min(store.n - 1, v1 + OVERSCAN);
  for (const k of live) if ((k < a || k > b) && !pinned.has(k)) { canvas.clearElementGeometry(rows[k]); placed.delete(rows[k]); rows[k].removeAttribute('drawable'); live.delete(k); }
  for (const k of [...range(a, b), ...pinned.keys()]) if (!live.has(k)) { rows[k].setAttribute('drawable', ''); live.add(k); (tiles[k] ||= { tex: null, tw: 0, th: 0, dirty: true }).dirty = true; }
  return [v0, v1];
}
function drawRows() {
  const [v0, v1] = frameRange;
  // Drawable rows outside the list viewport (the margin) are kept off screen so they cannot be hit.
  for (const k of live) if ((k < v0 || k > v1) && !pinned.has(k)) place(rows[k], -4000, -4000);
  for (let k = v0; k <= v1; k++) {
    const r = rowScreen(k);
    if (pinned.has(k)) { const p = pinned.get(k); if (p.gapTile.tex) scene.drawHtml(p.gapTile.tex, r, { clip: r.clip }); if (p.back && p.back.mark > 0 && rowMark.tex) scene.drawHtml(rowMark.tex, r, { alpha: p.back.mark, clip: r.clip }); place(p.gap, r.x, r.y); continue; }
    if (!live.has(k)) continue;
    const t = tiles[k]; if (t && t.ghost) { scene.drawHtml(t.ghost, r, { clip: r.clip }); if (t.ghostMark && rowMark.tex) scene.drawHtml(rowMark.tex, r, { clip: r.clip }); t.dirty = true; invalidate(); if (--t.ghostN <= 0) { scene.gl.deleteTexture(t.ghost); t.ghost = null; } }
    else if (t && t.tex) scene.drawHtml(t.tex, r, { clip: r.clip });
    place(rows[k], r.x, r.y);
  }
  for (const p of pinned.values()) if (p.i < v0 || p.i > v1) place(p.gap, -4000, -4000);
}
function drawBars() {
  const [v0, v1] = frameRange;
  for (const b of bars) {
    const i = b.kind === 'cursor' ? cursor : hover === cursor ? -1 : hover, on = i >= v0 && i <= v1 && !pinned.has(i);
    if (b.kind === 'cursor') b.el.classList.toggle('is-focused', on && rows[i].matches(':focus-visible'));
    if (!on || !b.tex) { place(b.el, -4000, -4000); continue; }
    const r = rowScreen(i);
    if (b.w !== r.w || b.h !== r.h) { b.w = r.w; b.h = r.h; b.el.style.width = r.w + 'px'; b.el.style.height = r.h + 'px'; }
    scene.drawHtml(b.tex, r, { clip: r.clip });
    place(b.el, r.x, r.y);
  }
}

function paint(changed) {
  if (calibrateNext) { calibrateNext = false; calibrate(); dirty = true; }
  const paintStart = performance.now();
  if (!scene.live) { const P = view.layout.pic, D = view.layout.desk, n = $('noGl'), x0 = !narrow.matches && D.x + D.w > P.x ? D.x + D.w : P.x; n.style.left = x0 + 'px'; n.style.top = P.y + 'px'; n.style.width = (P.x + P.w - x0) + 'px'; n.style.height = (narrow.matches ? Math.max(120, D.y - P.y) : P.h) + 'px'; }
  let moving = step(paintStart);
  if (HIC) {
    frameRange = syncDrawable();
    const set = changed ? new Set(changed) : null;
    // The table's own texture holds only its frame (header, column names, footer). A repaint of any row inside it is
    // reported as a change to the table as well, so the table is uploaded again only when it alone changed, or when
    // something in its frame was edited (seen by the observer below).
    let nested = false; if (set && set.has(desk)) for (const e of set) if (e !== desk && desk.contains(e)) { nested = true; break; }
    const scrolled = scroller.scrollTop !== lastScrollTop; lastScrollTop = scroller.scrollTop;
    // Rows: each visible row has its own texture, so scrolling and moving the cursor change geometry only.
    if (set) { for (const e of set) { const k = e.dataset && e.dataset.i; if (k != null && tiles[+k]) tiles[+k].dirty = true; } } else for (const t of tiles) if (t) t.dirty = true;
    for (const k of live) { const t = tiles[k]; if (t.dirty || !t.tex) { try { uploadElement(t, rows[k]); t.dirty = false; perf.rowUploads++; } catch (err) { moving = true; /* no snapshot yet; the next paint has one */ } } }
    // When the list first arrives, the rows' own pictures take a frame to make. Until they are made the table keeps the
    // picture it had (the loading rows), so the list is never shown as an empty frame between the two.
    rowsHeld = !!heldSince && paintStart - heldSince < 900 && [...live].some(k => !tiles[k].tex); if (rowsHeld) { deskDirty = true; moving = true; } else heldSince = 0;
    try { // The table is reported as changed whenever a row inside it repaints. It is uploaded again unless that is the known
    // cause (this page changed a row, or the list scrolled); anything else (a style sheet, a font, a resize) uploads it.
    if (!rowsHeld && (!deskTarget.tex || (!set || deskDirty || (set.has(desk) && !scrolled && !(nested && rowsTouched > 0))))) { uploadElement(deskTarget, desk); deskDirty = false; perf.deskUploads++; } if (scrolled) rowsTouched = 3; else if (rowsTouched > 0) rowsTouched--; } catch (err) { /* no snapshot yet; the next paint has one */ }
    for (const b of [...bars, thumb, stuck, slotBack, rowMark]) { try { if (!b.tex || !set || set.has(b.el)) uploadElement(b, b.el); } catch (err) { /* no snapshot yet */ } }
    for (const p of pinned.values()) { try { if (!p.gapTile.tex || !set || set.has(p.gap)) uploadElement(p.gapTile, p.gap); } catch (err) { /* first frame */ } }
    for (const l of labels) { try { if (l.shown && (!l.tex || !set || set.has(l.el))) uploadElement(l, l.el); } catch (err) { /* no snapshot yet */ } }
  }
  // The governor only cares whether the camera changed since the last frame, not whether a card is in flight.
  scene.setWave(wave ? { lon: store.lon[wave.i], lat: store.lat[wave.i], km: store.depth[wave.i], t: wave.t, field: wave.field } : null);
  const sig = view.q[0] + view.q[1] * 3 + view.q[2] * 7 + view.q[3] * 13 + view.zoom.x * 17 + (view.cut ? 1 : 0) + view.stretch.x * 29 + (focusR + focusP[0] * 3 + focusP[1] * 5 + focusP[2] * 7) * view.zoom.x * 31 + frameBack.x * 37;
  const camMoving = sig !== lastSig || !!view.qTarget || !view.zoom.settled || !!drag; lastSig = sig;
  perf.scale = govern(wasMoving ? lastInterval : 16.7, camMoving); wasMoving = camMoving;
  const moreWorld = scene.drawWorld(perf.scale, sig, governor.strips || 1); if (moreWorld) moving = true;
  if (earthIn.map && !moreWorld && !earthIn.t0) { earthIn.t0 = performance.now(); document.documentElement.dataset.earth = reducedMotion.matches ? '1' : 'in'; }
  scene.mat(view.layout.pic);
  // A frame drawn below full size is always followed by a full one once the view has been still for a moment.
  clearTimeout(settleTimer);
  if (perf.scale < 1 && !moving) settleTimer = setTimeout(invalidate, 110);
  const L = view.layout.desk;
  if (HIC && deskTarget.tex) {
    if (deskTarget.tex) scene.drawHtml(deskTarget.tex, L); if (!rowsHeld) { drawRows(); drawBars(); drawStuck(); drawThumb(); }
    place(desk, L.x, L.y);
  }
  const docked = dockI(); let flying = false;
  if (HIC && slotBack.tex) { const s = view.layout.slot; if (sheetUp) place(slotBack.el, -4000, -4000); /* the list is up over the band: its card place is not drawn across the list */ else { scene.drawHtml(slotBack.tex, { x: s.x, y: s.y, w: s.w, h: s.h }); place(slotBack.el, s.x, s.y); } }
  for (const p of pinned.values()) {
    p.w = p.el.offsetWidth; p.h = p.el.offsetHeight;
    const r = p.rect = cardRect(p);
    // Only the docked earthquake's row is on show; the others at depth keep their marks on the Earth and their places in the list.
    p.off = !onFace(p.i); p.hidden = false; const coming = pinned.get(docked), under = !!(coming && coming.send && coming.send.prev === p.i && !sheetUp); /* the card that was in the band stays until the new one has covered it */ const gone = p.away = (p.i !== docked && !under) || sheetUp || !!(p.send && p.send.wipe <= 0); if (!gone && r.t < 0.98) flying = true; const st = p.send || p.back, wipe = st ? st.wipe : 1;
    { const air = !gone && r.t < 0.98; if (air !== p.air) { p.air = air; p.el.classList.toggle('flying', air); } } // in the air the card wears an edge of its own: over the list it must read as a card, not as loose words
    // Lift-off: the row does not turn into a card in one frame. Over its first 200 ms the card comes up out of the
    // row's place, growing from nine tenths of its size about the edge nearest the list, while the row's own figures stay behind it.
    const lu = Math.min(1, Math.max(0, (performance.now() - p.born) / 200)), lift = p.lift = lu * lu * (3 - 2 * lu), sc = 0.9 + 0.1 * lift; if (lift < 1) invalidate();
    if (HIC) {
      const tex = tiles[p.i] && tiles[p.i].tex;
      const roll = wipe < 1 ? Math.round((1 - wipe) * st.cell) : 0; if (roll) r.y += roll; /* the card rolls up into its place from the foot of the band's cell as the old words roll out at the top */
      if (tex && !gone) scene.drawHtml(tex, lift < 1 ? { x: r.x, y: r.y + r.h * (1 - sc) / 2, w: r.w * sc, h: r.h * sc } : r, { alpha: p.back && p.back.o != null ? p.back.o : lift, clip: wipe < 1 ? { x: r.x, y: r.y - roll, w: r.w, h: st.cell } : null });
      place(p.el, gone ? -4000 : r.x, gone ? -4000 : r.y - roll);
    } else {
      const roll = wipe < 1 ? Math.round((1 - wipe) * st.cell) : 0;
      p.el.style.transformOrigin = '0 50%'; p.el.style.transform = roll ? `translate(${r.x}px, ${r.y + roll}px)` : lift < 1 ? `translate(${r.x}px, ${r.y}px) scale(${sc.toFixed(4)})` : `translate(${r.x}px, ${r.y}px)`; p.el.style.opacity = gone ? '0' : p.back && p.back.o != null ? p.back.o.toFixed(3) /* on its way back the card's words go where they stand */ : lift < 1 ? lift.toFixed(3) : '1'; p.el.style.pointerEvents = gone ? 'none' : ''; p.el.style.clipPath = roll ? `inset(0 0 ${Math.max(0, roll + r.h - st.cell)}px 0)` : '';
    }
  }
  drawMarks(docked, !flying && !(wasArriving && view.qTarget) && !(pinned.get(docked) && pinned.get(docked).send && !pinned.get(docked).send.drop)); syncDock(docked); // the mark comes up once, when the turn that brings it into view is over: never faintly, gone, and back
  { const n = m3v(scene.cam.rot, [0, 1, 0]), deg = Math.round(Math.atan2(n[0] * camRight[0] + n[1] * camRight[1] + n[2] * camRight[2], n[0] * camUp[0] + n[1] * camUp[1] + n[2] * camUp[2]) / RAD); if (deg !== view.north) { view.north = deg; $('northArrow').style.setProperty('--north', deg + 'deg'); } }
  // Labels: in rank order, a label is shown only if it clears every label already placed, every card and the table.
  // A card behind rock still shows faintly through it, so labels keep clear of that one too.
  const placed = [L], P = view.layout.pic; if (marks.rect) placed.push(marks.rect); if (wave && sayRect) placed.push(sayRect);
  // The boundary figures stand outside the Earth, each joined to its own line by a leader along the radius, so no figure
  // ever lies on a layer. They fan out below the earthquake's own line. Zoomed in past the edge of the Earth, a figure
  // goes on the face instead, and only where it fits wholly between its line and the next.
  const C0 = scene.project([0, 0, 0]), eyeD = Math.hypot(...scene.cam.eye), limbPx = 1 / (Math.sqrt(eyeD * eyeD - 1) * scene.cam.px) / view.dpr, snapPx = v => Math.round(v * view.dpr) / view.dpr;
  const callout = (l, deg) => { const a = deg * RAD, r0 = scene.radius(l.km), B = scene.project([Math.cos(a) * r0, Math.sin(a) * r0, 0]), S = scene.project([Math.cos(a), Math.sin(a), 0]), d = Math.hypot(S.x - C0.x, S.y - C0.y) || 1, ux = (S.x - C0.x) / d, uy = (S.y - C0.y) / d;
    const [w, h] = labSize(l, true), at = Math.max(d, limbPx) + 12;
    return { x: snapPx(C0.x + ux * at), y: snapPx(C0.y + uy * at - h / 2), w, h, lead: [B.x, B.y, C0.x + ux * (at - 3), C0.y + uy * (at - 3)] }; };
  const clear = q => q.w > 0 && q.x > P.x + 3 && q.y > P.y + 3 && q.x + q.w < P.x + P.w - 3 && q.y + q.h < P.y + P.h - 3 && !placed.some(o => overlap(q, o));
  const byDepth = labels.slice().sort((a, b) => b.km - a.km); let base, fan = 0;
  const close = !narrow.matches && view.zoom.target >= 0.75 && view.zoom.x >= 0.4; if (view.cut && !close) search: for (const f of narrow.matches ? [10, 12, 9] : [12, 10]) for (const b of [-22, -28, -34, -40, -46, -52, -16, -10]) {
    const q = byDepth.map((l, k) => callout(l, b - k * f)); if (q.every((r, i) => clear(r) && q.every((o, j) => j <= i || !overlap(r, o, 3)))) { base = b; fan = f; break search; } }
  // Where the fan has no room (a phone), the figures stand in one column beside the Earth, deepest at the top, and their
  // leaders leave from one radius, so the order down the column is the order along the radius and no leader crosses another.
  let column = null;
  if (view.cut && base === undefined && !close) {
    const ws = byDepth.map(l => labSize(l, true)[0]), h = labSize(byDepth[0], true)[1], x0 = snapPx(P.x + P.w - 5 - Math.max(...ws)), pitch = h + 4;
    const off = q => [[q.x, q.y], [q.x + q.w, q.y], [q.x, q.y + q.h], [q.x + q.w, q.y + q.h]].every(c => Math.hypot(c[0] - C0.x, c[1] - C0.y) >= limbPx + 5);
    find: for (const deg of [-34, -40, -28, -46]) for (let y0 = C0.y + 8; y0 + pitch * byDepth.length < P.y + P.h; y0 += 4) {
      const a = deg * RAD, q = byDepth.map((l, k) => { const r0 = scene.radius(l.km), B = scene.project([Math.cos(a) * r0, Math.sin(a) * r0, 0]), y = snapPx(y0 + k * pitch); return { x: x0, y, w: ws[k], h, lead: [B.x, B.y, x0 - 3, y + h / 2] }; });
      if (q.every(r => clear(r) && off(r) && r.lead[2] - r.lead[0] > 8)) { column = q; break find; } }
  }
  const nowL = performance.now(), gapL = nowL - (labels.at || nowL), dtL = gapL > 100 ? 16 : gapL /* after a pause in drawing the first step is one frame's worth, not the whole pause */; labels.at = nowL; const fallingL = calloutO < (labels.cWas ?? 1); labels.cWas = calloutO; /* while all the figures are going out together for a move of the camera, each keeps its place and goes with them: it does not also go out on its own, twice as fast */
  byDepth.forEach((l, k) => {
    let r = null, out = false;
    if (base !== undefined) { r = callout(l, base - k * fan); out = true; }
    else if (column) { r = column[k]; out = true; }
    else if (view.cut) { const fits = q => clear(q) && inBand(l, q); for (const deg of [l.at, ...TICK_AT, ...SWEEP]) { if (deg == null) continue; const q = labelRect(l, deg); if (fits(q)) { r = q; l.at = deg; break; } } }
    // A figure changes its place only out of sight. When its new place is a different kind (fan, column, on the face), or further
    // off than its own boundary moved, or it has no place at all, it first goes out where it stands over a few frames; then it comes up in the new place.
    { const r0 = scene.radius(l.km), A = scene.project([Math.cos(SECTION_ANGLE) * r0, Math.sin(SECTION_ANGLE) * r0, 0]), ref = l.anc ? Math.hypot(A.x - l.anc.x, A.y - l.anc.y) : 0; l.anc = A;
      const key = !r ? '' : out ? (base !== undefined ? 'fan' : 'col') : 'face', far = r && l.last && (key !== l.key || Math.hypot(r.x - l.last.x, r.y - l.last.y) > 16 + 2.5 * ref);
      if (reducedMotion.matches || (!l.last && !l.ever)) l.o = 1; else if (!l.last && r && !(l.o < 1)) l.o = 0; /* one that had no place comes up over a few frames; only the very first picture has them all at once */ if (r) l.ever = true; if (reducedMotion.matches || (!l.last && !r)) { /* nothing to carry over */ }
      else if ((far || !r) && l.o > 0.04 && calloutO > 0.04) { if (!fallingL) l.o = Math.max(0, l.o - dtL / 110); moving = true; if (r) placed.push(r); const q = l.last, a = calloutO * l.o;
        l.drawn = { x: q.x, y: q.y, a }; for (const e of l.svg) e.style.opacity = a.toFixed(2);
        if (HIC) { if (l.tex && a > 0) scene.drawHtml(l.tex, q, l.out ? { alpha: a } : { alpha: a, planeZ: 0.0005 }); } else l.el.style.opacity = a.toFixed(2);
        return; }
      else if (far || !r) l.o = 0; else if (l.o < 1) { l.o = Math.min(1, l.o + dtL / 140); moving = true; }
      l.key = key; l.last = r ? { x: r.x, y: r.y, w: r.w, h: r.h } : null; }
    const show = !!r;
    if (show) placed.push(r); l.rect = r; l.out = out; l.lead = show && out ? r.lead : null;
    if (out !== l.wasOut) { l.wasOut = out; l.el.classList.toggle('out', out); if (HIC) moving = true; }
    if (show !== l.shown) { l.shown = show; l.el.hidden = !show; if (show) moving = true; }
    const [casing, line, dot] = l.svg;
    if (l.lead) { for (const e of [casing, line]) { e.removeAttribute('hidden'); for (const [n, v] of [['x1', r.lead[0] - P.x], ['y1', r.lead[1] - P.y], ['x2', r.lead[2] - P.x], ['y2', r.lead[3] - P.y]]) e.setAttribute(n, v.toFixed(1)); } dot.removeAttribute('hidden'); dot.setAttribute('cx', (r.lead[0] - P.x).toFixed(1)); dot.setAttribute('cy', (r.lead[1] - P.y).toFixed(1)); }
    else for (const e of l.svg) e.setAttribute('hidden', '');
    const lo = calloutO * (l.o ?? 1); l.drawn = show ? { x: r.x, y: r.y, a: lo } : null; /* what this picture shows of it, for the tests */ for (const e of l.svg) e.style.opacity = lo < 1 ? lo.toFixed(2) : '';
    if (!show) return;
    if (HIC) { if (l.tex && lo > 0) scene.drawHtml(l.tex, r, out ? { alpha: lo } : { alpha: lo, planeZ: 0.0005 }); place(l.el, r.x, r.y); }
    else { l.el.style.transform = `translate(${r.x}px, ${r.y}px)`; l.el.style.opacity = lo < 1 ? lo.toFixed(2) : ''; }
  });
  // The Earth is never shown half made. Until its map is in and one whole picture is drawn, the page background stands
  // in its place; then it comes up once, over 450 ms, with its figures.
  if (earthIn.x < 1) {
    const u = earthIn.t0 ? Math.min(1, (performance.now() - earthIn.t0) / 450) : 0; earthIn.x = earthIn.t0 && reducedMotion.matches ? 1 : 1 - Math.pow(1 - u, 3);
    if (earthIn.x < 1) { const P = view.layout.pic, x0 = !narrow.matches && L.x + L.w > P.x && L.x < P.x ? L.x + L.w : P.x, y1 = narrow.matches ? Math.min(P.y + P.h, Math.max(P.y, L.y)) : P.y + P.h;
      if (!earthIn.bg) { const g = document.createElement('canvas').getContext('2d', { willReadFrequently: true }); g.canvas.width = g.canvas.height = 1; g.fillStyle = getComputedStyle(document.documentElement).backgroundColor; g.fillRect(0, 0, 1, 1); earthIn.bg = [...g.getImageData(0, 0, 1, 1).data]; }
      scene.veil({ x: x0, y: P.y, w: P.x + P.w - x0, h: y1 - P.y }, 1 - earthIn.x, earthIn.bg); if (earthIn.t0) moving = true; }
    else document.documentElement.dataset.earth = '1';
  }
  if (wave && wave.field) { const k = scene.waveHas().join(); if (k !== wave.hasKey) { wave.hasKey = k; waveText(); } } // the key and the caption follow the picture just drawn
  dirty = false; if (!(HIC && !deskTarget.tex) && !painted++) document.documentElement.dataset.painted = '1'; // the band and the buttons come up with the first whole picture, not before it
  perf.paintMs = performance.now() - paintStart; if (perf.paintMs > perf.paintMax) perf.paintMax = perf.paintMs;
  if (moving) invalidate();
}
function frame() { raf = 0; paint(null); }
if (HIC) canvas.onpaint = e => paint(e.changedElements);

// ---------- depth scale ----------
// The note beside the globe always states which depth scale is on screen; it is also the control that changes it.
const scaleNote = $('scaleNote');
function showScale() {
  const on = view.stretch.target > 0.5;
  scaleNote.setAttribute('aria-pressed', String(on));
  scaleNote.querySelector('b').textContent = on ? 'on' : 'off';
}
function toggleScale() { view.stretch.target = view.stretch.target > 0.5 ? 0 : 1; if (wave) wave.restretch = false; showScale(); invalidate(); }
scaleNote.addEventListener('click', toggleScale); showScale();

// ---------- input ----------
desk.addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || (e.shiftKey && e.key.startsWith('Arrow'))) return; // Shift with an arrow turns the Earth
  const page = Math.max(1, Math.floor(scroller.clientHeight / (rows[0]?.offsetHeight || 30)) - 1);
  const move = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1, PageDown: page, PageUp: -page }[e.key];
  if (move) { setCursor(Math.min(store.n - 1, Math.max(0, (cursor < 0 ? -1 : cursor) + move))); e.preventDefault(); }
  else if (e.key === 'Home') { setCursor(0); e.preventDefault(); }
  else if (e.key === 'End') { setCursor(store.n - 1); e.preventDefault(); }
  else if ((e.key === 'Enter' || e.key === ' ') && cursor >= 0) { pinned.has(cursor) ? putBack(cursor) : pull(cursor); e.preventDefault(); }
  else if (e.key === 'Escape') { if (cursor >= 0 && pinned.has(cursor)) putBack(cursor); else for (const i of [...pinned.keys()]) putBack(i); e.preventDefault(); }
});
addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
  const turn = e.shiftKey && { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (turn) { turnEarth(turn[0], turn[1]); e.preventDefault(); }
  else if (e.key === 'c') { view.cut = !view.cut; invalidate(); }
  else if (e.key === 's') toggleScale();
  else if (e.key === 'w') toggleWave();
  else if (e.key === '0') resetView();
  else if (e.key === 't') turnTo(dockI());
  else if (e.key === '+' || e.key === '=') zoomTo(view.zoom.target + 0.5);
  else if (e.key === '-' || e.key === '_') zoomTo(view.zoom.target - 0.5);
});
// Turning the Earth from the keyboard: Shift with an arrow key turns it 15 degrees, about the same axes a drag uses.
function turnEarth(dx, dy) { view.qTarget = null; view.q = qnorm(qmul(qmul(qaxis(camUp, dx * 15 * RAD), qaxis(camRight, dy * 15 * RAD)), view.q)); invalidate(); }
// ---------- command palette ----------
const most = pick => { let b = -1; for (let i = 0; i < store.n; i++) if (b < 0 || pick(i) > pick(b)) b = i; return b; };
const goTo = i => { if (i >= 0) setCursor(i); };
const palette = createPalette({
  commands: () => [
    cursor >= 0 && !pinned.has(cursor) && { title: 'Send the selected earthquake to its depth', key: 'Enter', run: () => pull(cursor, { animate: false }) },
    cursor >= 0 && pinned.has(cursor) && { title: 'Bring the selected earthquake back to the table', key: 'Esc', run: () => putBack(cursor) },
    cursor >= 0 && !wave && { title: 'Follow the waves from the selected earthquake', key: 'W', run: toggleWave },
    wave && { title: 'Stop the waves', key: 'W', run: () => showWave(null) },
    pinned.size > 0 && { title: 'Bring every earthquake back to the table', run: () => { for (const i of [...pinned.keys()]) recall(i); } },
    { title: view.stretch.target > 0.5 ? 'Show the true depth scale' : 'Stretch the outer 700\u00a0km to 3\u00d7', key: 'S', run: toggleScale },
    { title: view.cut ? 'Close the cutaway' : 'Open the cutaway', key: 'C', run: () => { view.cut = !view.cut; invalidate(); } },
    { title: 'Go to the deepest earthquake', keepsFocus: true, run: () => goTo(most(i => store.depth[i])) },
    { title: 'Go to the largest earthquake', keepsFocus: true, run: () => goTo(most(i => store.mag[i] || 0)) },
    { title: 'Go to the latest earthquake', keepsFocus: true, run: () => goTo(most(i => store.time[i])) },
    { title: 'Zoom in', key: '+', run: () => zoomTo(view.zoom.target + 0.5) },
    { title: 'Zoom out', key: '\u2212', run: () => zoomTo(view.zoom.target - 0.5) },
    { title: 'Turn the Earth left', key: 'Shift \u2190', run: () => turnEarth(-1, 0) },
    { title: 'Turn the Earth right', key: 'Shift \u2192', run: () => turnEarth(1, 0) },
    { title: 'Turn the Earth up', key: 'Shift \u2191', run: () => turnEarth(0, -1) },
    { title: 'Turn the Earth down', key: 'Shift \u2193', run: () => turnEarth(0, 1) },
    { title: 'Reset the view', run: resetView },
  ].filter(Boolean),
  // Places are searched off the same rows the table shows; the best eight are offered.
  search: q => { const out = []; for (let i = 0; i < store.n; i++) { const m = fuzzy(q, store.place[i]); if (m) out.push({ i, m }); }
    // A place that holds the typed word beats one that only holds its letters in order: when any does, only those are listed.
    const whole = out.filter(o => o.m.score >= 100); if (whole.length) { out.length = 0; out.push(...whole); }
    return out.sort((a, b) => b.m.score - a.m.score).slice(0, 8).map(({ i, m }) => ({ title: store.place[i], m, keepsFocus: true,
      hint: `M\u00a0${Number.isFinite(store.mag[i]) ? store.mag[i].toFixed(1) : '\u2013'} \u00b7 ${store.depth[i] < 100 ? store.depth[i].toFixed(1) : Math.round(store.depth[i])}\u00a0km`, run: () => goTo(i) })); },
});
addEventListener('keydown', e => {
  if (e.isComposing) return;
  if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k') { palette.toggle(); e.preventDefault(); }
  else if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !/^(INPUT|TEXTAREA)$/.test(e.target.tagName)) { palette.show(); e.preventDefault(); }
});
document.getElementById('palOpen').addEventListener('click', e => palette.show(e.currentTarget));

// A double click sends a row to its depth; it should not also select the word under the pointer.
rowsEl.addEventListener('mousedown', e => { if (e.detail > 1) e.preventDefault(); });
scroller.addEventListener('scroll', invalidate, { passive: true });
// On a phone the list shows only a few rows, so a row cut in half at the top reads as a fault. When a scroll ends within
// half a row of a row's top edge, the list comes to rest on that edge. (CSS scroll snapping kept the canvas repainting.)
const pageY = e => { let y = 0; for (; e; e = e.offsetParent) y += e.offsetTop; return y; }; // layout position, whatever is scrolled or drawn
let rested = false; // the move this makes ends in a scrollend of its own, which is not answered
function restList() {
  if (!narrow.matches) return; if (rested) { rested = false; return; }
  const top = scroller.scrollTop, at = pageY(scroller) + top; let best = null;
  for (const r of rows) { if (r.classList.contains('is-out') || r.hidden) continue; const d = pageY(r) - at; if (d > 40) break; if (Math.abs(d) <= 28 && (best === null || Math.abs(d) < Math.abs(best))) best = d; }
  if (best !== null && Math.abs(best) >= 1 && top + best < scroller.scrollHeight - scroller.clientHeight) { rested = true; scroller.scrollTop = Math.round(top + best); }
}
scroller.addEventListener('scrollend', restList);
if (HIC) {
  rowsEl.addEventListener('pointermove', e => { const r = e.pointerType === 'mouse' && e.target.closest('.row'), i = r ? +r.dataset.i : -1; if (i !== hover) { hover = i; invalidate(); } });
  rowsEl.addEventListener('pointerleave', () => { if (hover !== -1) { hover = -1; invalidate(); } });
  desk.addEventListener('focusin', invalidate); desk.addEventListener('focusout', invalidate);
}
// Pointer: a click selects. With a mouse, a double click sends the row to its depth or brings its card back. By touch,
// where a double tap is hard to find, a tap on the row or card that is already selected does the same.
let lastTouch = 0, heldAtPress = -1; // which row was selected when the finger went down: focus moves the selection before the click arrives
document.addEventListener('pointerdown', () => { heldAtPress = cursor; }, true);
document.addEventListener('click', e => { const r = e.target.closest?.('.row'); if (!r || r.dataset.i == null) return; const i = +r.dataset.i;
  if (e.pointerType === 'touch') { lastTouch = performance.now(); if (i === heldAtPress) { pinned.has(i) ? putBack(i) : pull(i); return; } }
  setCursor(i, { scroll: false }); });
document.addEventListener('dblclick', e => { const r = e.target.closest?.('.row'); if (!r || r.dataset.i == null || performance.now() - lastTouch < 700) return; const i = +r.dataset.i; pinned.has(i) ? putBack(i) : pull(i); });
rowsEl.addEventListener('focusin', e => { const r = e.target.closest?.('.row'); if (r && +r.dataset.i !== cursor) setCursor(+r.dataset.i, { focus: false }); });

// Turning the globe: the surface follows the pointer; any drag cancels a rotation in flight.
let drag = null;
// Pressing on the globe must not start a text selection in the table that lives inside the same canvas.
canvas.addEventListener('mousedown', e => { if (e.target === canvas) e.preventDefault(); });
canvas.addEventListener('pointerdown', e => { if (e.target !== canvas) return; canvas.setPointerCapture(e.pointerId); drag = { x: e.clientX, y: e.clientY, moved: 0 }; view.qTarget = null; canvas.classList.add('dragging'); getSelection().removeAllRanges(); });
canvas.addEventListener('pointermove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
  const k = 1 / (view.layout.globe.radius * Math.pow(2, view.zoom.x));
  view.q = qnorm(qmul(qmul(qaxis(camUp, dx * k), qaxis(camRight, dy * k)), view.q)); invalidate();
});
const endDrag = e => { if (!drag) return; const wasClick = drag.moved < 4; drag = null; canvas.classList.remove('dragging'); invalidate(); if (wasClick) pick(e.clientX, e.clientY); };
canvas.addEventListener('pointerup', endDrag); canvas.addEventListener('pointercancel', () => { drag = null; canvas.classList.remove('dragging'); invalidate(); });
canvas.addEventListener('wheel', e => { if (e.target !== canvas) return; e.preventDefault(); view.zoom.target = Math.min(4.5, Math.max(0, view.zoom.target - e.deltaY * 0.0022)); invalidate(); }, { passive: false });

function pick(x, y) {
  let best = -1, bd = 14 * 14;
  for (let i = 0; i < store.n; i++) {
    for (const km of [store.depth[i], 0]) {
      const w = scene.worldOf(store.lon[i], store.lat[i], km), p = scene.project(w), d = (p.x - x) ** 2 + (p.y - y) ** 2;
      if (d < bd && !occluded(scene.cam.eye, km ? w : [w[0] * 1.002, w[1] * 1.002, w[2] * 1.002], view.cut)) { bd = d; best = i; }
    }
  }
  if (best >= 0) setCursor(best);
}

// ---------- boot ----------
let warming = false; // true from the moment the map arrives until the renderer has been timed once
async function boot() {
  measure(); new ResizeObserver(measure).observe(document.documentElement);
  // The Earth's turn starts on the western Pacific, where the deepest slabs are.
  view.q = HOME_Q();
  // The list and the Earth load apart, so one failing does not take the other with it.
  const listed = loadFeed();
  const [lines, map, ocean] = await Promise.all([
    fetch('data/lines.bin').then(r => r.arrayBuffer()),
    fetch('data/earth.webp').then(r => r.blob()).then(b => createImageBitmap(b, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })),
    fetch('data/ocean.webp').then(r => r.blob()).then(b => createImageBitmap(b, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })),
  ]);
  scene.setMap(map, ocean); scene.setLines(lines); earthIn.map = true; warming = true; setTimeout(() => { calibrateNext = true; warming = false; invalidate(); }, 250); // timed at the start of the next picture, never as a picture of its own: a frame of the Earth alone would show the list missing
  const dv = new DataView(lines), n = dv.getUint32(4, true); let o = 8 + n * 4;
  for (let i = 0; i < n; i++) { const kind = dv.getUint8(8 + i * 4), cnt = dv.getUint16(10 + i * 4, true);
    if (kind === 1) for (let j = 0; j < cnt - 1; j++) subduction.push([0, 2, 4, 6].map(k => dv.getInt16(o + j * 4 + k, true) / 32767 * 180));
    o += cnt * 4; }
  await listed;
  document.documentElement.dataset.ready = '1'; invalidate();
}
// ---------- states of the list: loading, ready, empty, failed, offline ----------
// One place decides what the table area says. The skeleton is part of the page from the first paint and keeps the
// table's size, so nothing shifts when the rows arrive.
const stateEl = $('state'), STATES = {
  empty: ['No earthquakes in this period', 'The feed is working and holds no events for the past day. That is rare for the whole Earth, so it may be worth a second look.', 'Load again'],
  error: ['The list could not be loaded', 'The earthquake feed did not answer. You can still turn the Earth.', 'Try again'],
  offline: ['You are offline', 'The list needs a connection the first time. It will load by itself when you are back.', 'Try again'],
};
function setState(kind, detail = '') {
  if (HIC && kind === 'ready' && document.documentElement.dataset.state === 'loading') heldSince = performance.now(); // also when the feed is in before the first picture: then the list's first picture waits for its rows
  document.documentElement.dataset.state = kind;
  stateEl.hidden = !STATES[kind]; $('skeleton').hidden = kind !== 'loading'; scroller.hidden = kind !== 'ready';
  if (STATES[kind]) { const [title, body, action] = STATES[kind];
    stateEl.querySelector('h2').textContent = title; stateEl.querySelector('p').textContent = body;
    stateEl.querySelector('small').textContent = detail; stateEl.querySelector('button').textContent = action; }
  if (kind !== 'ready' && kind !== 'loading') $('feed').textContent = kind === 'empty' ? '0 events \u00b7 past day' : 'No data';
  deskDirty = true; invalidate();
}
async function loadFeed() {
  setState('loading');
  try {
    const r = await fetch(params.get('feed') || 'data/recorded/all_day.geojson');
    if (!r.ok) throw new Error(`The server answered ${r.status}.`);
    const doc = await r.json(); if (!doc || !Array.isArray(doc.features)) throw new Error('The feed was not in the expected format.');
    ingest(doc); buildRows(); scene.setPoints(store.lon, store.lat, store.depth, store.mag); refreshStates();
    setState(store.n ? 'ready' : 'empty'); if (!urlReady) readUrl();
  } catch (err) {
    setState(navigator.onLine === false ? 'offline' : 'error', err instanceof TypeError ? '' : String(err.message || err));
  }
}
stateEl.querySelector('button').addEventListener('click', loadFeed);
addEventListener('online', () => { if (document.documentElement.dataset.state === 'offline') loadFeed(); });
// A small surface for tests and the capture harness; not used by the page itself.
window.hypocentre = { sendClock, onFace, tiles, putBack, get dim() { return dimV; }, get disc() { const v = zoomView(0), s = BACK * frameBack.x; return { cx: v.cx, cy: v.cy - v.radius * s, r: v.radius * (1 - s), say: sayRect }; }, pathsReady: i => { const j = fields.get(Math.round(store.depth[i])); return !!(j && j.field); }, get rowsHeld() { return rowsHeld || !!heldSince; }, get painted() { return painted; }, get docked() { return dockI(); }, marks, showWave, get wave() { return wave; }, perf, governor, invalidate, store, view, pinned, rows, scene, pull, recall, setCursor, labels, get mode() { return HIC ? 'canvas' : 'overlay'; }, get sheetUp() { return sheetUp; }, setSheet, get earthIn() { return earthIn.x; }, get busy() { return dirty || warming || (marks.o > 0 && marks.o < 1) || (earthIn.map && earthIn.x < 1) || !sheet.settled || !!(wave && !wave.field) || scene.pending || !view.stretch.settled || perf.scale < 1 || !!view.qTarget || !view.zoom.settled || [...pinned.values()].some(p => !p.t.settled); } };
boot().catch(err => { console.error(err); document.documentElement.dataset.error = String(err.message || err); });
