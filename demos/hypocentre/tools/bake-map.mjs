// Bakes the base map for Hypocentre from open data. Run once; outputs are committed.
//   node tools/bake-map.mjs <dir-with-source-files>
// Sources (see LEDGER.md): Natural Earth 1:50m land and lakes, 1:10m bathymetry (public domain);
// PB2002 plate boundary steps, Bird 2003, GeoJSON conversion by H. Ahlenius (ODC-By 1.0).
// The page loads two files packed from earth.png (which is an intermediate and is not committed):
//   ffmpeg -i data/earth.png -vf lutrgb=g=0 -c:v libwebp -lossless 1 -compression_level 6 data/earth.webp
//   ffmpeg -i data/earth.png -vf "extractplanes=g,scale=1024:512:flags=lanczos" -c:v libwebp -quality 90 data/ocean.webp
// earth.webp keeps the coast distance field and lakes exactly; ocean.webp is the smooth depth field at half size.
// Outputs: data/earth.png  (RGB, 2048x1024, equirectangular:
//            R = signed distance to coast, 128 = coastline, >128 land, 1 unit = 1/16 px
//            G = ocean depth, 0 = shelf, 255 = 10 km or deeper, smoothed
//            B = lake coverage)
//          data/lines.bin  (coastlines and plate boundaries as quantised polylines)
import { readFileSync, writeFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const src = process.argv[2];
if (!src) { console.error('usage: node tools/bake-map.mjs <source-dir>'); process.exit(1); }
const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'data');
const W = 4096, H = 2048, OW = 2048, OH = 1024;
const load = name => JSON.parse(readFileSync(join(src, name + '.geojson'), 'utf8'));
const polysOf = fc => fc.features.flatMap(f => f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates);

// Even-odd scanline fill of one polygon (outer ring plus holes) into a Uint8Array mask.
function fill(mask, rings, value) {
  const rows = new Map();
  for (const ring of rings) for (let i = 0; i < ring.length - 1; i++) {
    let [x0, y0] = ring[i], [x1, y1] = ring[i + 1];
    x0 = (x0 + 180) / 360 * W; x1 = (x1 + 180) / 360 * W;
    y0 = (90 - y0) / 180 * H; y1 = (90 - y1) / 180 * H;
    if (y0 === y1) continue;
    if (y0 > y1) { [x0, x1] = [x1, x0]; [y0, y1] = [y1, y0]; }
    const ya = Math.max(0, Math.ceil(y0 - 0.5)), yb = Math.min(H - 1, Math.ceil(y1 - 0.5) - 1);
    for (let y = ya; y <= yb; y++) {
      const t = (y + 0.5 - y0) / (y1 - y0);
      let r = rows.get(y); if (!r) rows.set(y, r = []);
      r.push(x0 + t * (x1 - x0));
    }
  }
  for (const [y, xs] of rows) {
    xs.sort((a, b) => a - b);
    for (let i = 0; i + 1 < xs.length; i += 2) {
      const a = Math.max(0, Math.ceil(xs[i] - 0.5)), b = Math.min(W - 1, Math.ceil(xs[i + 1] - 0.5) - 1);
      for (let x = a; x <= b; x++) mask[y * W + x] = value;
    }
  }
}

// Exact 1D squared distance transform (Felzenszwalb and Huttenlocher), applied per column then per row.
function edt(inside) {
  const INF = 1e12, f = new Float64Array(Math.max(W, H)), d = new Float64Array(W * H);
  const v = new Int32Array(Math.max(W, H)), z = new Float64Array(Math.max(W, H) + 1);
  const pass = (n, get, set) => {
    let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF;
    for (let q = 1; q < n; q++) {
      let s;
      do { const p = v[k]; s = ((get(q) + q * q) - (get(p) + p * p)) / (2 * q - 2 * p); } while (s <= z[k] && --k >= 0);
      k++; v[k] = q; z[k] = s; z[k + 1] = INF;
    }
    k = 0;
    for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; const p = v[k]; set(q, (q - p) * (q - p) + get(p)); }
  };
  for (let x = 0; x < W; x++) {
    for (let y = 0; y < H; y++) f[y] = inside[y * W + x] ? 0 : INF;
    const col = Float64Array.from(f.subarray(0, H));
    pass(H, q => col[q], (q, val) => { d[q * W + x] = val; });
  }
  for (let y = 0; y < H; y++) {
    const row = Float64Array.from(d.subarray(y * W, y * W + W));
    pass(W, q => row[q], (q, val) => { d[y * W + q] = val; });
  }
  return d;
}

console.log('land');
const land = new Uint8Array(W * H);
for (const p of polysOf(load('ne_50m_land'))) fill(land, p, 1);
const sea = land.map(v => 1 - v);
const dOut = edt(land), dIn = edt(sea);

console.log('lakes');
const lakes = new Uint8Array(W * H);
for (const p of polysOf(load('ne_50m_lakes'))) fill(lakes, p, 1);

console.log('bathymetry');
const depth = new Float32Array(W * H);
const steps = [['K_200', 200], ['J_1000', 1000], ['I_2000', 2000], ['H_3000', 3000], ['G_4000', 4000], ['F_5000', 5000], ['E_6000', 6000], ['D_7000', 7000], ['C_8000', 8000], ['B_9000', 9000], ['A_10000', 10000]];
const m = new Uint8Array(W * H);
for (const [name, dep] of steps) {
  m.fill(0);
  for (const p of polysOf(load('ne_10m_bathymetry_' + name))) fill(m, p, 1);
  for (let i = 0; i < m.length; i++) if (m[i] && !land[i]) depth[i] = dep;
}
// Three box blurs approximate a Gaussian and turn the depth steps into a smooth field.
function blur(a, r) {
  const t = new Float32Array(a.length);
  for (let y = 0; y < H; y++) { let s = 0; for (let x = -r; x <= r; x++) s += a[y * W + ((x + W) % W)];
    for (let x = 0; x < W; x++) { t[y * W + x] = s / (2 * r + 1); s += a[y * W + ((x + r + 1) % W)] - a[y * W + ((x - r + W) % W)]; } }
  for (let x = 0; x < W; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[Math.min(H - 1, Math.max(0, y)) * W + x];
    for (let y = 0; y < H; y++) { a[y * W + x] = s / (2 * r + 1); s += t[Math.min(H - 1, y + r + 1) * W + x] - t[Math.max(0, y - r) * W + x]; } }
}
for (let i = 0; i < 3; i++) blur(depth, 3);

console.log('encode');
const raw = Buffer.alloc(OH * OW * 3);
for (let y = 0; y < OH; y++) for (let x = 0; x < OW; x++) {
  let sd = 0, dp = 0, lk = 0;
  for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) {
    const k = (y * 2 + j) * W + x * 2 + i;
    sd += land[k] ? Math.sqrt(dIn[k]) - 0.5 : -(Math.sqrt(dOut[k]) - 0.5);
    dp += depth[k]; lk += lakes[k];
  }
  sd /= 8; // mean of four, in output pixels
  const o = (y * OW + x) * 3;
  raw[o] = Math.max(0, Math.min(255, Math.round(128 + sd * 16)));
  raw[o + 1] = Math.max(0, Math.min(255, Math.round(dp / 4 / 10000 * 255)));
  raw[o + 2] = Math.round(lk / 4 * 255);
}
// PNG row filters: try all five per row and keep the one with the smallest absolute sum.
const stride = OW * 3, px = Buffer.alloc(OH * (1 + stride)), cand = [0, 1, 2, 3, 4].map(() => Buffer.alloc(stride));
for (let y = 0; y < OH; y++) {
  let best = 0, bestSum = Infinity;
  for (let f = 0; f < 5; f++) {
    let sum = 0;
    for (let i = 0; i < stride; i++) {
      const v = raw[y * stride + i], a = i >= 3 ? raw[y * stride + i - 3] : 0, b = y ? raw[(y - 1) * stride + i] : 0, c = y && i >= 3 ? raw[(y - 1) * stride + i - 3] : 0;
      let pr = 0;
      if (f === 1) pr = a; else if (f === 2) pr = b; else if (f === 3) pr = (a + b) >> 1;
      else if (f === 4) { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); pr = pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      const d = (v - pr) & 255; cand[f][i] = d; sum += d < 128 ? d : 256 - d;
    }
    if (sum < bestSum) { bestSum = sum; best = f; }
  }
  px[y * (1 + stride)] = best; cand[best].copy(px, y * (1 + stride) + 1);
}
const crcTable = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = b => { let c = -1; for (const v of b) c = crcTable[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (type, data) => { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type), data]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([len, td, c]); };
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(OW, 0); ihdr.writeUInt32BE(OH, 4); ihdr[8] = 8; ihdr[9] = 2;
writeFileSync(join(out, 'earth.png'), Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(px, { level: 9 })), chunk('IEND', Buffer.alloc(0))]));

console.log('lines');
// Douglas-Peucker in degrees.
function simplify(pts, tol) {
  if (pts.length < 3) return pts;
  const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1;
  const stack = [[0, pts.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop(); let best = -1, bd = tol * tol;
    const [ax, ay] = pts[a], [bx, by] = pts[b], dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy || 1e-12;
    for (let i = a + 1; i < b; i++) {
      const t = Math.max(0, Math.min(1, ((pts[i][0] - ax) * dx + (pts[i][1] - ay) * dy) / L));
      const ex = pts[i][0] - ax - t * dx, ey = pts[i][1] - ay - t * dy, d = ex * ex + ey * ey;
      if (d > bd) { bd = d; best = i; }
    }
    if (best > 0) { keep[best] = 1; stack.push([a, best], [best, b]); }
  }
  return pts.filter((_, i) => keep[i]);
}
const KIND = { coast: 0, SUB: 1, OSR: 2, OTF: 3, OCB: 4, CTF: 4, CRB: 4, CCB: 4 };
const lines = [];
for (const p of polysOf(load('ne_50m_land'))) for (const ring of p) {
  const s = simplify(ring, 0.03); if (s.length >= 4) lines.push({ kind: 0, dip: 0, pts: s });
}
const pb = JSON.parse(readFileSync(join(src, 'PB2002_steps.json'), 'utf8')).features;
let cur = null;
for (const f of pb) {
  const p = f.properties, a = [p.STARTLONG, p.STARTLAT], b = [p.FINALLONG, p.FINALLAT];
  const kind = KIND[p.STEPCLASS] ?? 4;
  // Which side of the step the slab dips towards (+1 right, -1 left, looking along the step). Checked against
  // the Chile, Japan and Java trenches: a backslash in PLATEBOUND dips right, a slash dips left.
  const dip = p.STEPCLASS === 'SUB' ? (p.PLATEBOUND.includes('\\') ? 1 : -1) : 0;
  const joins = cur && cur.kind === kind && cur.dip === dip && Math.hypot(cur.pts.at(-1)[0] - a[0], cur.pts.at(-1)[1] - a[1]) < 0.02;
  if (joins) cur.pts.push(b); else lines.push(cur = { kind, dip, pts: [a, b] });
}
const total = lines.reduce((n, l) => n + l.pts.length, 0);
const buf = Buffer.alloc(8 + lines.length * 4 + total * 4);
buf.write('HYL1', 0); buf.writeUInt32LE(lines.length, 4);
let o = 8;
for (const l of lines) { buf.writeUInt8(l.kind, o); buf.writeInt8(l.dip, o + 1); buf.writeUInt16LE(l.pts.length, o + 2); o += 4; }
const q = v => Math.max(-32767, Math.min(32767, Math.round(v / 180 * 32767)));
for (const l of lines) for (const [x, y] of l.pts) { buf.writeInt16LE(q(x), o); buf.writeInt16LE(q(y), o + 2); o += 4; }
writeFileSync(join(out, 'lines.bin'), buf);
console.log(`earth.png ${OW}x${OH}; lines.bin ${lines.length} polylines, ${total} points, ${buf.length} bytes`);
