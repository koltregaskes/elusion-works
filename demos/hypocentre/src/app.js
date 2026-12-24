// Hypocentre: state, the event table, and the two presenters that put live rows into the 3D scene.
import { createPalette, fuzzy } from './palette.js';
import { createScene, depthColour, DEPTH_RAMP, CAM_DIR, OFF_FACE as OFF_FACE_S } from './scene.js';
const OFF_FACE = +OFF_FACE_S;
import { Spring, unit, cross, dot, norm, qmul, qnorm, qaxis, qbasis, slerp, qangle, m3v, qmat3, RAD, EARTH_KM } from './math.js';
import { occluded } from './solid.js';
import { tracing } from './rays.js';

const $ = id => document.getElementById(id);
const canvas = $('stage'), desk = $('desk'), rowsEl = $('rows'), scroller = $('scroller'), grid = $('grid');
const params = new URLSearchParams(location.search);
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
Spring.instant = reducedMotion.matches; reducedMotion.addEventListener('change', () => { Spring.instant = reducedMotion.matches; });
const css = (r, g, b) => `rgb(${Math.round(r * 255)} ${Math.round(g * 255)} ${Math.round(b * 255)})`;
document.documentElement.style.setProperty('--ramp', `linear-gradient(90deg, ${DEPTH_RAMP.map(s => `${css(s[1], s[2], s[3])} ${(Math.sqrt(s[0] / 700) * 100).toFixed(1)}%`).join(', ')})`);

const scene = createScene(canvas);
// HTML-in-Canvas: the desk becomes a child of the canvas and is drawn by WebGL. Without it the desk stays an ordinary element on top.
const HIC = !!scene && params.get('hic') !== '0' && typeof scene.gl.texElementSubImage2D === 'function' && typeof canvas.updateElementGeometry === 'function';
document.documentElement.dataset.mode = HIC ? 'canvas' : 'overlay';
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
const LADDER = [1, 0.75, 0.56, 0.42, 0.32];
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
let focusR = 1, lastInterval = 16.7, wasMoving = false, lastSig = NaN, settleTimer = 0;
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
  const d = $('slotDesk').getBoundingClientRect(), g = $('slotGlobe').getBoundingClientRect();
  view.w = innerWidth; view.h = innerHeight; view.dpr = Math.min(devicePixelRatio || 1, 2) * (+params.get('scale') || 1);
  view.layout = { desk: { x: Math.round(d.left), y: Math.round(d.top), w: Math.round(d.width), h: Math.round(d.height) }, globe: { cx: g.left + g.width / 2, cy: g.top + g.height / 2, radius: Math.min(g.width, g.height) * (g.width < 600 ? 0.48 : 0.45) } };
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
  cursor = i; const r = rows[i]; r.tabIndex = 0; r.setAttribute('aria-selected', 'true'); $('waveBtn').hidden = false; markGaps(); fillStuck();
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
function refreshStates() {
  states.fill(0); if (cursor >= 0) states[cursor] = 1; for (const i of pinned.keys()) states[i] = 2;
  scene.setStates(states);
}

// An event's figures in the table's own columns, without roles: for the place a row has left and for the held copy.
function figures(i) {
  const km = store.depth[i], d = el('span', 'c-depth'); d.append(el('span', isDefaultDepth(km) ? 'fixed' : '', fmtDepth(km) + NBSP + 'km'), el('i'));
  return [el('span', 'c-time', fmtTime(store.time[i])), el('span', 'c-mag' + (store.mag[i] >= 5 ? ' big' : ''), fmtMag(store.mag[i])), d, el('span', 'c-place', store.place[i])];
}
const markGaps = () => { for (const [k, p] of pinned) p.gap.classList.toggle('cur', k === cursor); };
function pull(i, { animate = true } = {}) {
  if (pinned.has(i)) return;
  const r = rows[i], b = r.getBoundingClientRect();
  const gap = el('div', 'gap'); if (HIC) gap.setAttribute('drawable', ''); gap.style.top = r.style.top; gap.style.setProperty('--d', r.style.getPropertyValue('--d')); gap.setAttribute('aria-hidden', 'true');
  // The place the row left keeps the row's own figures in the row's own columns, marked as away: no sentence, no extra line.
  gap.append(...figures(i));
  rowsEl.append(gap);
  const p = { i, el: r, gap, t: new Spring(0, { stiffness: 210, damping: 0.86 }), from: rowScreen(i), gapTile: { tex: null, tw: 0, th: 0 }, w: 0, h: 0, hidden: false, flip: false };
  r.classList.add('is-out');
  if (!HIC) { r.style.position = 'fixed'; r.style.top = '0'; r.style.left = '0'; r.style.zIndex = '3'; r.style.willChange = 'transform'; }
  p.t.target = 1; if (!animate || reducedMotion.matches) p.t.set(1);
  pinned.set(i, p); markGaps();
  view.qTarget = targetFor(i); if (reducedMotion.matches) { view.q = view.qTarget; view.qTarget = null; }
  refreshStates(); invalidate();
}
function recall(i) {
  if (wave && wave.i === i) showWave(null);
  const p = pinned.get(i); if (!p) return;
  p.el.classList.remove('is-out', 'flip', 'dim'); p.el.removeAttribute('style');
  p.el.style.top = `calc(var(--row) * ${i})`; p.el.style.setProperty('--d', css(...depthColour(store.depth[i])));
  if (HIC) { canvas.clearElementGeometry(p.gap); placed.delete(p.gap); if (p.gapTile.tex) scene.gl.deleteTexture(p.gapTile.tex); if (tiles[i]) tiles[i].dirty = true; }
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
const NAME_AT = [-27, -42, -58, -72, -80, 12, 30, 'col'], TICK_AT = [-63, -52, -74, -40, -82];
const LABELS = [ // text, note, class, rank, least zoom, depth of anchor, band [shallow, deep] in km
  ['Inner\ncore', 'solid', 'on-light stack', 0, 0, 6371, [5150, 6371]], ['Outer core', 'liquid iron', 'on-light', 0, 0, 3900, [2891, 5150]], ['Lower mantle', '', '', 1, 0, 1800, [660, 2891]],
  ['Transition zone', '', '', 3, 0, 535, [410, 660]], ['Upper mantle', '', '', 2, 0, 215, [35, 410]],
  ['5,150\u00a0km', '', 'tick on-light', 6, 0, 5150, [2891, 5150]], ['2,891\u00a0km', '', 'tick', 5, 0, 2891, [660, 2891]], ['660\u00a0km', '', 'tick', 4, 0, 660, [410, 660]],
  ['410\u00a0km', '', 'tick', 7, 0, 410, [35, 410]]];
const labels = LABELS.map(([text, note, cls, rank, zmin, km, band]) => {
  const e = el('div', 'lab ' + cls, text); if (note) e.append(el('small', '', note));
  if (HIC) { e.setAttribute('drawable', ''); canvas.appendChild(e); } else document.body.appendChild(e);
  return { el: e, km, band, tick: cls.startsWith('tick'), core: km >= 6371, rank, zmin, at: null, tex: null, tw: 0, th: 0, shown: true };
}).sort((a, b) => a.rank - b.rank);
// Where on the section plane (z = 0) a screen point lies, as a distance from the centre in world units.
function sectionRadius(x, y) { const { ro, rd } = scene.ray(x, y), t = -ro[2] / rd[2]; return Math.hypot(ro[0] + rd[0] * t, ro[1] + rd[1] * t); }
function labelRect(l, deg) {
  // Zoomed in, the bearings close up toward the section target so the labels stay beside the selected hypocentre.
  const k = Math.pow(2, -view.zoom.x), a = SECTION_ANGLE + ((+deg || 0) * RAD - SECTION_ANGLE) * k, snap = v => Math.round(v * view.dpr) / view.dpr;
  const w = l.w = l.el.offsetWidth || l.w || 0, h = l.h = l.el.offsetHeight || l.h || 0;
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
  put('true', view.stretch.target === 0 ? '1' : ''); put('cut', view.cut ? '' : '0');
  put('z', view.zoom.target > 0.01 ? view.zoom.target.toFixed(2) : ''); put('q', view.q.map(v => v.toFixed(3)).join('_'));
  const next = location.pathname + (u.size ? '?' + u : '') + location.hash;
  if (next !== location.pathname + location.search + location.hash) history.replaceState(null, '', next);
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
const WAVE = { rate: 120, stride: 240, hold: 3 };
// Arrival times for an earthquake at a given depth (rays.js), worked out a few milliseconds at a time so no frame waits
// on it, and kept for the depths used most recently. Returns null until they are ready.
const fields = new Map();
function fieldFor(i) {
  const key = Math.round(store.depth[i]); let job = fields.get(key);
  if (!job) { job = { gen: tracing(key), field: null }; fields.set(key, job); if (fields.size > 6) fields.delete(fields.keys().next().value);
    const pump = () => { const t0 = performance.now(); for (;;) { const s = job.gen.next(); if (s.done) { job.field = s.value; job.gen = null; invalidate(); return; } if (performance.now() - t0 > 4) break; } setTimeout(pump, 0); };
    setTimeout(pump, 0); }
  return job.field;
}
const PATHS = ' Paths bend as in a standard model of the Earth (PREM).';
let wave = null; // { i, t, run, said, field, end }
const waveBtn = $('waveBtn'), waveNote = $('waveNote');
const fmtClock = t => { const m = Math.floor(t / 60), sec = Math.floor(t % 60 / 10) * 10; return `${m} min ${String(sec).padStart(2, '0')} s`; };
function waveText() {
  if (!wave) return;
  if (!wave.field && (wave.field = fieldFor(wave.i))) { wave.end = wave.field.end; wave.t = Math.min(wave.want, wave.end); }
  const clock = wave.field ? `${fmtClock(wave.t)} of ${fmtClock(wave.end)}` : ''; if (clock !== wave.clock) { wave.clock = clock; waveNote.querySelector('.wave-clock').textContent = clock; waveNote.style.setProperty('--at', wave.field ? (wave.t / wave.end * 100).toFixed(2) + '%' : '0%'); }
  const say = !wave.field ? 'Working out the paths through the Earth\u2026' : (wave.t >= wave.end ? 'No S waves reach the ground past the dashed line: they cannot cross the liquid outer core.' : wave.t > wave.field.coreAt ? 'S waves stop at the liquid outer core. P waves bend into it and go on.' : wave.run ? `Replayed ${WAVE.rate}\u00d7 faster. P waves lead; S waves follow more slowly.` : 'W shows the next 4 minutes.') + PATHS;
  if (say !== wave.said) { wave.said = say; waveNote.querySelector('.wave-say').textContent = say; }
}
function showWave(i, t = 0, run = false) {
  wave = i == null || i < 0 ? null : { i, t: 0, want: t, end: Infinity, field: null, run, hold: WAVE.hold, said: '', clock: null };
  document.documentElement.classList.toggle('waving', !!wave); // the scale note shortens to its heading to make room for the caption
  dockWave();
  const held = document.activeElement === waveBtn || document.activeElement === $('waveStop'); // keep the keyboard where it was
  waveNote.hidden = !wave; waveBtn.hidden = !!wave || cursor < 0; waveBtn.setAttribute('aria-pressed', String(!!wave));
  $('waveStop').firstChild.textContent = wave && !wave.run ? 'Next' : 'Stop';
  if (held) (wave ? $('waveStop') : waveBtn).focus({ preventScroll: true });
  waveText(); invalidate();
}
// On a narrow screen the caption sits over the footer's hint and credits, not over the globe, so it hides no wave.
const narrow = matchMedia('(max-width: 760px)');
function dockWave() {
  const hint = document.querySelector('.hint-touch'), foot = document.querySelector('.desk-foot'), on = !!wave && narrow.matches;
  hint.style.visibility = foot.querySelector('.credit').style.visibility = on ? 'hidden' : '';
  if (!on) { waveNote.style.cssText = ''; return; }
  const a = hint.getBoundingClientRect(), b = foot.getBoundingClientRect();
  waveNote.style.cssText = `inset: ${Math.round(a.top - 2)}px auto auto ${Math.round(a.left)}px; inline-size: ${Math.round(a.width)}px; block-size: ${Math.round(b.bottom - a.top - 6)}px;`;
}
narrow.addEventListener('change', dockWave); addEventListener('resize', dockWave);
function toggleWave() {
  if (wave && !reducedMotion.matches) return showWave(null);
  if (wave) { if (wave.t >= wave.end) return showWave(null); wave.t = Math.min(wave.end, wave.t + WAVE.stride); waveText(); return invalidate(); } // the next still; the last one is the ending
  if (cursor < 0) return;
  const still = reducedMotion.matches; if (!pinned.has(cursor)) pull(cursor, { animate: !still });
  showWave(cursor, still ? WAVE.stride : 0, !still);
}
waveBtn.addEventListener('click', toggleWave); $('waveStop').addEventListener('click', toggleWave);

function step(now) {
  const dt = Math.min(0.1, lastT && now - lastT < 400 ? (now - lastT) / 1000 : 0.016); lastT = now; let moving = false;
  perf.frames++; perf.interval = lastInterval = perf.last ? now - perf.last : 16.7; perf.last = now;
  if (view.qTarget) {
    view.q = slerp(view.q, view.qTarget, 1 - Math.exp(-dt * 13));
    if (qangle(view.q, view.qTarget) < 2e-4) { view.q = view.qTarget; view.qTarget = null; } else moving = true;
  }
  if (!view.zoom.settled) { view.zoom.step(dt); moving = true; }
  for (const p of pinned.values()) if (!p.t.settled) { p.t.step(dt); moving = true; }
  const z = view.zoom.x, s = Math.min(1, Math.max(0, z / 1.6)), k = s * s * (3 - 2 * s) * 0.93;
  // Zooming closes in on the selected hypocentre itself, so the focus sits at its depth along the section target.
  if (!view.stretch.settled) { view.stretch.step(dt); moving = true; }
  if (wave && !wave.field) waveText(); // picks the arrival times up as soon as they are ready
  if (wave && wave.run) { // runs to its ending, holds there for a moment, then clears
    if (!wave.field) { /* the paths are still being worked out: the clock waits */ } else if (wave.t < wave.end) wave.t = Math.min(wave.end, wave.t + dt * WAVE.rate); else wave.hold -= dt;
    if (wave.hold <= 0) showWave(null); else { waveText(); moving = true; } }
  scene.cam.stretch = view.stretch.x;
  const want = scene.radius(Math.max(0, cursor >= 0 ? store.depth[cursor] : 0));
  if (Math.abs(want - focusR) > 1e-5) { focusR += (want - focusR) * (1 - Math.exp(-dt * 13)); if (z > 0.01) moving = true; } else focusR = want;
  const f = k * focusR;
  scene.setCamera({ w: view.w, h: view.h, dpr: view.dpr, q: view.q, zoom: z, focus: [TARGET[0] * f, TARGET[1] * f, TARGET[2] * f], view: zoomView(k), cut: view.cut, stretch: view.stretch.x });
  return moving;
}
// Zoomed in, the core lies to the left of the focus. Where the table stands on that side the focus moves right, so the
// table does not come to sit over the core.
function zoomView(k) {
  const g = view.layout.globe, L = view.layout.desk;
  return L.x + L.w < g.cx ? { cx: g.cx + k * g.radius * 0.6, cy: g.cy, radius: g.radius } : g;
}
// True while an event lies on a cut face or under the whole surface: false when it hangs in the removed quarter,
// clear of both faces, where any mark would be read against the wrong layer.
function onFace(i) { if (!view.cut) return true; const w = scene.worldOf(store.lon[i], store.lat[i], store.depth[i]); return !(w[0] > OFF_FACE && w[2] > OFF_FACE); }
function cardRect(p) {
  const a = scene.project(scene.worldOf(store.lon[p.i], store.lat[p.i], store.depth[p.i]));
  const t = p.t.x, snap = v => Math.round(v * view.dpr) / view.dpr;
  // Where the card sits: beside its hypocentre on the side away from the core, never over the core or the table while
  // another place is free. If neither side is free it goes above or below, with its pointer still on the hypocentre.
  const c = scene.project([0, 0, 0]), eye = scene.cam.eye, coreR = scene.radius(2891) / (Math.hypot(eye[0], eye[1], eye[2]) * scene.cam.px) / view.dpr + 6, L = view.layout.desk;
  // Above or below, the pointer is as long as it takes for the card to stand clear of the core.
  const note = wave ? waveNote.getBoundingClientRect() : null;
  const vertical = p.side === 'above' || p.side === 'below', body = vertical ? p.h - (p.pl || 27) : p.h - 7;
  const rectFor = side => { if (side === 'right') return { x: a.x, y: a.y - p.h / 2, h: p.h }; if (side === 'left') return { x: a.x - p.w, y: a.y - p.h / 2, h: p.h };
    const x = Math.min(Math.max(a.x - p.w / 2, 8), view.w - 8 - p.w), over = x < c.x + coreR && x + p.w > c.x - coreR;
    const pl = Math.round(Math.max(27, over ? (side === 'above' ? a.y - (c.y - coreR) : c.y + coreR - a.y) : 0));
    return { x, y: side === 'above' ? a.y - body - pl : a.y, h: body + pl, pl }; };
  const fits = side => { const r = rectFor(side); if (r.x < 8 || r.y < 8 || r.x + p.w > view.w - 8 || r.y + r.h > view.h - 8) return false;
    if (r.x < L.x + L.w && r.x + p.w > L.x && r.y < L.y + L.h && r.y + r.h > L.y) return false;
    if (note && r.x < note.right + 6 && r.x + p.w > note.left - 6 && r.y < note.bottom + 6 && r.y + r.h > note.top - 6) return false; // the wave caption
    if (r.pl) return r.pl < 140; // a pointer longer than this is no longer a pointer
    const nx = Math.min(Math.max(c.x, r.x + 10), r.x + p.w - 10), ny = Math.min(Math.max(c.y, r.y + 8), r.y + r.h - 8); return Math.hypot(nx - c.x, ny - c.y) > coreR; };
  const h1 = a.x >= c.x ? 'right' : 'left', h2 = h1 === 'right' ? 'left' : 'right', v1 = a.y < c.y ? 'above' : 'below', v2 = v1 === 'above' ? 'below' : 'above';
  const side = p.side && fits(p.side) ? p.side : [h1, v1, v2, h2].find(fits) || p.side || h1;
  if (side !== p.side) { p.side = side; for (const k of ['flip', 'above', 'below']) p.el.classList.toggle(k, k === (side === 'left' ? 'flip' : side)); }
  const at = rectFor(side), tx = at.x, ty = at.y;
  if (at.pl) { const px = Math.round(a.x - at.x); if (px !== p.px) { p.px = px; p.el.style.setProperty('--px', px + 'px'); } if (at.pl !== p.pl) { p.pl = at.pl; p.el.style.setProperty('--pl', at.pl + 'px'); } }
  return { x: snap(p.from.x + (tx - p.from.x) * t), y: snap(p.from.y + (ty - p.from.y) * t), w: p.w, h: p.h, dist: a.dist, t, side };
}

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
    if (pinned.has(k)) { const p = pinned.get(k); if (p.gapTile.tex) scene.drawHtml(p.gapTile.tex, r, { clip: r.clip }); place(p.gap, r.x, r.y); continue; }
    if (!live.has(k)) continue;
    const t = tiles[k]; if (t && t.tex) scene.drawHtml(t.tex, r, { clip: r.clip });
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
  const paintStart = performance.now();
  let moving = step(paintStart);
  if (HIC) {
    frameRange = syncDrawable();
    const set = changed ? new Set(changed) : null;
    // The table's own texture holds only its frame (header, column names, footer). A repaint of any row inside it is
    // reported as a change to the table as well, so the table is uploaded again only when it alone changed, or when
    // something in its frame was edited (seen by the observer below).
    let nested = false; if (set && set.has(desk)) for (const e of set) if (e !== desk && desk.contains(e)) { nested = true; break; }
    const scrolled = scroller.scrollTop !== lastScrollTop; lastScrollTop = scroller.scrollTop;
    try { // The table is reported as changed whenever a row inside it repaints. It is uploaded again unless that is the known
    // cause (this page changed a row, or the list scrolled); anything else (a style sheet, a font, a resize) uploads it.
    if (!deskTarget.tex || !set || deskDirty || (set.has(desk) && !scrolled && !(nested && rowsTouched > 0))) { uploadElement(deskTarget, desk); deskDirty = false; perf.deskUploads++; } if (scrolled) rowsTouched = 3; else if (rowsTouched > 0) rowsTouched--; } catch (err) { /* no snapshot yet; the next paint has one */ }
    for (const b of [...bars, thumb, stuck]) { try { if (!b.tex || !set || set.has(b.el)) uploadElement(b, b.el); } catch (err) { /* no snapshot yet */ } }
    // Rows: each visible row has its own texture, so scrolling and moving the cursor change geometry only.
    if (set) { for (const e of set) { const k = e.dataset && e.dataset.i; if (k != null && tiles[+k]) tiles[+k].dirty = true; } } else for (const t of tiles) if (t) t.dirty = true;
    for (const k of live) { const t = tiles[k]; if (t.dirty || !t.tex) { try { uploadElement(t, rows[k]); t.dirty = false; perf.rowUploads++; } catch (err) { moving = true; /* no snapshot yet; the next paint has one */ } } }
    for (const p of pinned.values()) { try { if (!p.gapTile.tex || !set || set.has(p.gap)) uploadElement(p.gapTile, p.gap); } catch (err) { /* first frame */ } }
    for (const l of labels) { try { if (l.shown && (!l.tex || !set || set.has(l.el))) uploadElement(l, l.el); } catch (err) { /* no snapshot yet */ } }
  }
  // The governor only cares whether the camera changed since the last frame, not whether a card is in flight.
  scene.setWave(wave ? { lon: store.lon[wave.i], lat: store.lat[wave.i], km: store.depth[wave.i], t: wave.t, field: wave.field } : null);
  const sig = view.q[0] + view.q[1] * 3 + view.q[2] * 7 + view.q[3] * 13 + view.zoom.x * 17 + (view.cut ? 1 : 0) + view.stretch.x * 29 + focusR * view.zoom.x * 31;
  const camMoving = sig !== lastSig || !!view.qTarget || !view.zoom.settled || !!drag; lastSig = sig;
  perf.scale = govern(wasMoving ? lastInterval : 16.7, camMoving); wasMoving = camMoving;
  if (scene.drawWorld(perf.scale, sig, governor.strips || 1)) moving = true;
  // A frame drawn below full size is always followed by a full one once the view has been still for a moment.
  clearTimeout(settleTimer);
  if (perf.scale < 1 && !moving) settleTimer = setTimeout(invalidate, 110);
  const L = view.layout.desk;
  if (HIC && deskTarget.tex) {
    scene.drawHtml(deskTarget.tex, L); drawRows(); drawBars(); drawStuck(); drawThumb();
    place(desk, L.x, L.y);
  }
  for (const p of pinned.values()) {
    p.w = p.el.offsetWidth; p.h = p.el.offsetHeight;
    const r = p.rect = cardRect(p), world = scene.worldOf(store.lon[p.i], store.lat[p.i], store.depth[p.i]);
    // A card whose hypocentre has left the globe's part of the screen (zoomed past it, or under the table) is put away
    // until it returns; a card whose hypocentre is behind rock is hidden by that rock.
    const a = scene.project(world), away = r.t > 0.98 && (a.x < -8 || a.x > view.w + 8 || a.y < -8 || a.y > view.h + 8 || (a.x > L.x && a.x < L.x + L.w && a.y > L.y && a.y < L.y + L.h));
    p.off = r.t > 0.98 && !onFace(p.i);
    p.away = away; p.hidden = away || p.off || (r.t > 0.98 && occluded(scene.cam.eye, world, view.cut));
    if (p.el.classList.contains('dim') !== (p.hidden && !away)) p.el.classList.toggle('dim', p.hidden && !away); // a dimmed card has no leader: there is no mark for it to point at
    // A dimmed card is not drawn where it would lie under a bright one: only its leader would show, as a stray line.
    if (p.hidden && !away) for (const o of pinned.values()) if (o !== p && o.rect && o.t.settled && !o.hidden && overlap(r, o.rect, 2)) { p.away = true; break; }
    const gone = p.away;
    if (HIC) {
      const tex = tiles[p.i] && tiles[p.i].tex;
      if (tex && !gone) scene.drawHtml(tex, r, { alpha: p.hidden ? 0.4 : 1 }); // a card is never cut by the rock: it is whole, and dimmed as a whole while its hypocentre is behind rock
      place(p.el, gone ? -4000 : r.x, gone ? -4000 : r.y);
    } else {
      p.el.style.transform = `translate(${r.x}px, ${r.y}px)`; p.el.style.opacity = gone ? '0' : p.hidden ? '0.4' : '1'; p.el.style.pointerEvents = p.hidden ? 'none' : '';
    }
  }
  // Labels: in rank order, a label is shown only if it clears every label already placed, every card and the table.
  // A card behind rock still shows faintly through it, so labels keep clear of that one too.
  const placed = [L]; for (const p of pinned.values()) if (p.rect && !p.away) placed.push(p.rect);
  for (const l of labels) {
    const fits = q => q.w > 0 && q.x > 0 && q.y > 0 && q.x + q.w < view.w && q.y + q.h < view.h && inBand(l, q) && !placed.some(o => overlap(q, o));
    // A label keeps the bearing it has while that still fits, so it does not hop about as the view moves.
    let r = null; if (view.cut) for (const deg of [l.at, ...(l.tick ? TICK_AT : NAME_AT)]) { if (deg == null) continue; const q = labelRect(l, deg); if (fits(q)) { r = q; l.at = deg; break; } }
    const show = !!r;
    if (show) placed.push(r);
    if (show !== l.shown) { l.shown = show; l.el.hidden = !show; if (show) moving = true; }
    if (!show) continue;
    if (HIC) { if (l.tex) scene.drawHtml(l.tex, r, { planeZ: 0.0005 }); place(l.el, r.x, r.y); }
    else l.el.style.transform = `translate(${r.x}px, ${r.y}px)`;
  }
  dirty = false;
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
  scaleNote.querySelector('b').textContent = on ? 'Depth stretched 3\u00d7' : 'True depth scale';
  scaleNote.querySelector('span').textContent = on ? 'Outer 700\u00a0km drawn 3\u00d7 thicker. That is where earthquakes happen.' : 'The outer 700\u00a0km is a thin rind at this scale.';
}
function toggleScale() { view.stretch.target = view.stretch.target > 0.5 ? 0 : 1; showScale(); invalidate(); }
scaleNote.addEventListener('click', toggleScale); showScale();

// ---------- input ----------
desk.addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || (e.shiftKey && e.key.startsWith('Arrow'))) return; // Shift with an arrow turns the Earth
  const page = Math.max(1, Math.floor(scroller.clientHeight / (rows[0]?.offsetHeight || 30)) - 1);
  const move = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1, PageDown: page, PageUp: -page }[e.key];
  if (move) { setCursor(Math.min(store.n - 1, Math.max(0, (cursor < 0 ? -1 : cursor) + move))); e.preventDefault(); }
  else if (e.key === 'Home') { setCursor(0); e.preventDefault(); }
  else if (e.key === 'End') { setCursor(store.n - 1); e.preventDefault(); }
  else if ((e.key === 'Enter' || e.key === ' ') && cursor >= 0) { pinned.has(cursor) ? recall(cursor) : pull(cursor, { animate: false }); e.preventDefault(); }
  else if (e.key === 'Escape') { if (cursor >= 0 && pinned.has(cursor)) recall(cursor); else for (const i of [...pinned.keys()]) recall(i); e.preventDefault(); }
});
addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
  const turn = e.shiftKey && { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (turn) { turnEarth(turn[0], turn[1]); e.preventDefault(); }
  else if (e.key === 'c') { view.cut = !view.cut; invalidate(); }
  else if (e.key === 's') toggleScale();
  else if (e.key === 'w') toggleWave();
  else if (e.key === '+' || e.key === '=') { view.zoom.target = Math.min(4.5, view.zoom.target + 0.5); invalidate(); }
  else if (e.key === '-' || e.key === '_') { view.zoom.target = Math.max(0, view.zoom.target - 0.5); invalidate(); }
});
// Turning the Earth from the keyboard: Shift with an arrow key turns it 15 degrees, about the same axes a drag uses.
function turnEarth(dx, dy) { view.qTarget = null; view.q = qnorm(qmul(qmul(qaxis(camUp, dx * 15 * RAD), qaxis(camRight, dy * 15 * RAD)), view.q)); invalidate(); }
// ---------- command palette ----------
const most = pick => { let b = -1; for (let i = 0; i < store.n; i++) if (b < 0 || pick(i) > pick(b)) b = i; return b; };
const goTo = i => { if (i >= 0) setCursor(i); };
const palette = createPalette({
  commands: () => [
    cursor >= 0 && !pinned.has(cursor) && { title: 'Send the selected earthquake to its depth', key: 'Enter', run: () => pull(cursor, { animate: false }) },
    cursor >= 0 && pinned.has(cursor) && { title: 'Bring the selected earthquake back to the table', key: 'Esc', run: () => recall(cursor) },
    cursor >= 0 && !wave && { title: 'Follow the waves from the selected earthquake', key: 'W', run: toggleWave },
    wave && { title: 'Stop the waves', key: 'W', run: () => showWave(null) },
    pinned.size > 0 && { title: 'Bring every earthquake back to the table', run: () => { for (const i of [...pinned.keys()]) recall(i); } },
    { title: view.stretch.target > 0.5 ? 'Show the true depth scale' : 'Stretch the outer 700\u00a0km to 3\u00d7', key: 'S', run: toggleScale },
    { title: view.cut ? 'Close the cutaway' : 'Open the cutaway', key: 'C', run: () => { view.cut = !view.cut; invalidate(); } },
    { title: 'Go to the deepest earthquake', keepsFocus: true, run: () => goTo(most(i => store.depth[i])) },
    { title: 'Go to the largest earthquake', keepsFocus: true, run: () => goTo(most(i => store.mag[i] || 0)) },
    { title: 'Go to the latest earthquake', keepsFocus: true, run: () => goTo(most(i => store.time[i])) },
    { title: 'Zoom in', key: '+', run: () => { view.zoom.target = Math.min(4.5, view.zoom.target + 0.5); invalidate(); } },
    { title: 'Zoom out', key: '\u2212', run: () => { view.zoom.target = Math.max(0, view.zoom.target - 0.5); invalidate(); } },
    { title: 'Turn the Earth left', key: 'Shift \u2190', run: () => turnEarth(-1, 0) },
    { title: 'Turn the Earth right', key: 'Shift \u2192', run: () => turnEarth(1, 0) },
    { title: 'Turn the Earth up', key: 'Shift \u2191', run: () => turnEarth(0, -1) },
    { title: 'Turn the Earth down', key: 'Shift \u2193', run: () => turnEarth(0, 1) },
    { title: 'Reset the view', run: () => { view.zoom.target = 0; view.q = HOME_Q(); invalidate(); } },
  ].filter(Boolean),
  // Places are searched off the same rows the table shows; the best eight are offered.
  search: q => { const out = []; for (let i = 0; i < store.n; i++) { const m = fuzzy(q, store.place[i]); if (m) out.push({ i, m }); }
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
  if (e.pointerType === 'touch') { lastTouch = performance.now(); if (i === heldAtPress) { pinned.has(i) ? recall(i) : pull(i); return; } }
  setCursor(i, { scroll: false }); });
document.addEventListener('dblclick', e => { const r = e.target.closest?.('.row'); if (!r || r.dataset.i == null || performance.now() - lastTouch < 700) return; const i = +r.dataset.i; pinned.has(i) ? recall(i) : pull(i); });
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
  scene.setMap(map, ocean); scene.setLines(lines); warming = true; setTimeout(() => { calibrate(); warming = false; invalidate(); }, 250);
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
window.hypocentre = { onFace, showWave, get wave() { return wave; }, perf, governor, invalidate, store, view, pinned, rows, scene, pull, recall, setCursor, labels, get mode() { return HIC ? 'canvas' : 'overlay'; }, get busy() { return dirty || warming || !!(wave && !wave.field) || scene.pending || !view.stretch.settled || perf.scale < 1 || !!view.qTarget || !view.zoom.settled || [...pinned.values()].some(p => !p.t.settled); } };
boot().catch(err => { console.error(err); document.documentElement.dataset.error = String(err.message || err); });
