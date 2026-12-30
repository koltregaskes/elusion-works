// Where P and S waves from one earthquake are, second by second, in a standard model of the Earth.
//
// The model is PREM (Dziewonski and Anderson, 1981, Physics of the Earth and Planetary Interiors 25, 297 to 356), in
// its isotropic form: wave speed as a polynomial in radius for each layer. The ocean layer is replaced by upper crust.
// Rays are traced from the hypocentre at every angle. A ray bends as the speed changes (Snell's law on a sphere: the
// quantity r sin(i) / v is the same all along a ray), turns where it can go no deeper, and refracts at the core. S
// waves stop at the liquid outer core. What is left out: reflections, waves converted from one kind to the other at a
// boundary, and the weak waves that creep round the core. The first arrival of each kind at every point is kept.
export const EARTH_KM = 6371, CMB = 3480, ICB = 1221.5;
// [top radius km, P polynomial in x = r / 6371, S polynomial], from the centre outwards.
const PREM = [
  [1221.5, [11.2622, 0, -6.3640], [3.6678, 0, -4.4475]],
  [3480, [11.0487, -4.0362, 4.8023, -13.5732], null],
  [3630, [15.3891, -5.3181, 5.5242, -2.5514], [6.9254, 1.4672, -2.0834, 0.9783]],
  [5600, [24.9520, -40.4673, 51.4832, -26.6419], [11.1671, -13.7818, 17.4575, -9.2777]],
  [5701, [29.2766, -23.6027, 5.5242, -2.5514], [22.3459, -17.2473, -2.0834, 0.9783]],
  [5771, [19.0957, -9.8672], [9.9839, -4.9324]],
  [5971, [39.7027, -32.6166], [22.3512, -18.5856]],
  [6151, [20.3926, -12.2569], [8.9496, -4.4597]],
  [6346.6, [4.1875, 3.9382], [2.1519, 2.3481]],
  [6356, [6.8], [3.9]],
  [6371, [5.8], [3.2]],
];
// Wave speed in km/s at radius r (km). kind 0 is P, 1 is S; S is 0 in the liquid outer core.
export function speed(r, kind) {
  let L = PREM[PREM.length - 1]; for (const l of PREM) if (r <= l[0]) { L = l; break; }
  const c = L[1 + kind]; if (!c) return 0;
  const x = r / EARTH_KM; let v = 0; for (let i = c.length - 1; i >= 0; i--) v = v * x + c[i]; return v;
}
export const NR = 160, ND = 384; // the grid: radius from the centre to the ground, angle from the hypocentre's side (0) to the far side (180 degrees)
// First arrival times, in seconds, of both kinds of wave at every point of a slice through the Earth that contains the
// hypocentre and the centre. A point no ray reaches holds Infinity. Rays are added between any two neighbours that
// end more than about half a grid cell apart, down to a hundredth of a degree of take-off angle, so the only gaps
// left are the real ones: the shadows. The work is cut into slices so a page can spread it over several frames.
export function* tracing(depthKm, { step = 6, first = 200, slice = 24 } = {}) {
  const rs = EARTH_KM - Math.min(Math.max(depthKm, 0), 800), out = [], cellR = EARTH_KM / (NR - 1), cellD = Math.PI / (ND - 1); let count = 0;
  for (const kind of [0, 1]) {
    const T = new Float32Array(NR * ND).fill(Infinity);
    // A sample at (r, d) with its slowness (seconds per km, up and along) gives a time to the four grid points round it.
    const put = (r, d, t, pr, pd) => {
      const fr = r / EARTH_KM * (NR - 1), fd = d / Math.PI * (ND - 1), i0 = Math.floor(fr), j0 = Math.floor(fd);
      for (let i = i0; i <= i0 + 1; i++) { if (i < 0 || i >= NR) continue; const ri = i * cellR;
        for (let j = j0; j <= j0 + 1; j++) { if (j < 0 || j >= ND) continue; const est = t + pr * (ri - r) + pd * (j * cellD - d) * r, k = i * ND + j; if (est < T[k]) T[k] = est > 0 ? est : 0; } }
    };
    // One ray, leaving at angle i0 from straight down. Its direction `a` is measured from straight up, and changes
    // along the path as da/ds = -sin(a) (1/r - v'/v): the curvature of a ray in a sphere whose speed depends on radius.
    // Returns where it ended and how deep it went.
    const shoot = (i0, rec) => {
      let r = rs - 1e-3, a = Math.PI - i0, d = 0, t = 0, deep = rs, deepD = 0, stopped = 0, li = 0; while (PREM[li][0] < r) li++;
      // speed and its slope inside layer li, without looking the layer up again
      const X = 1 / EARTH_KM, V = (c, r) => { const x = r * X; let v = 0; for (let i = c.length - 1; i >= 0; i--) v = v * x + c[i]; return v; }, D = (c, r) => { const x = r * X; let q = 0; for (let i = c.length - 1; i >= 1; i--) q = q * x + i * c[i]; return q * X; };
      let c = PREM[li][1 + kind]; if (!c) return { i0, r, d, deep, deepD, stopped: 1 };
      for (let k = 0; k < 8000; k++) {
        const v = V(c, r), sa = Math.sin(a), am = a - sa * (1 / r - D(c, r) / v) * step / 2, rm = r + Math.cos(a) * step / 2, vm = V(c, rm), sm = Math.sin(am), cm = Math.cos(am);
        let ds = step, nr = r + cm * ds, hit = 0;
        const top = PREM[li][0], bot = li ? PREM[li - 1][0] : -1e9;
        if (nr > top && top < EARTH_KM) { ds *= (top - r) / (nr - r); nr = top; hit = 1; } else if (nr < bot) { ds *= (bot - r) / (nr - r); nr = bot; hit = -1; }
        d += sm * ds / rm; t += ds / vm; a -= sm * (1 / rm - D(c, rm) / vm) * ds; r = nr;
        if (hit) { // cross the boundary by Snell's law, or turn back from it
          const c2 = PREM[li + hit][1 + kind]; if (!c2) { stopped = 1; break; }
          const s2 = Math.abs(Math.sin(a)) / V(c, r) * V(c2, r);
          if (s2 >= 1) { a = Math.PI - a; r -= hit * 1e-3; } else { a = hit < 0 ? Math.PI - Math.asin(s2) : Math.asin(s2); li += hit; c = c2; r += hit * 1e-3; }
        }
        if (r < 3) { stopped = 3; break; }
        if (d > Math.PI) break;
        if (r < deep) { deep = r; deepD = d; }
        const vv = V(c, r); if (rec) rec.push(r / EARTH_KM, d); else put(r, d, t, Math.cos(a) / vv, Math.sin(a) / vv);
        if (r >= EARTH_KM - 2e-3) break;
      }
      count++; return { i0, r, d, deep, deepD, stopped };
    };
    const far = (a, b) => a.stopped !== b.stopped || Math.abs(a.r - b.r) > 0.6 * cellR || Math.abs(a.d - b.d) > 0.6 * cellD || Math.abs(a.deep - b.deep) > 0.8 * cellR || Math.abs(a.deepD - b.deepD) > 0.8 * cellD;
    let prev = shoot(1e-4), graze = null; const todo = []; // a stack of rays still to be paired with `prev`, nearest first
    for (let n = first; n >= 1; n--) todo.push(Math.PI * (n / first) - (n === first ? 1e-4 : 0));
    let since = 0;
    while (todo.length) {
      const i0 = todo[todo.length - 1], ray = typeof i0 === 'number' ? shoot(i0) : i0; todo[todo.length - 1] = ray;
      if (far(prev, ray) && ray.i0 - prev.i0 > 1.75e-4) todo.push((prev.i0 + ray.i0) / 2); else { prev = ray; todo.pop(); if (kind === 1 && !ray.stopped && ray.deep < rs - 1 && (!graze || ray.deep < graze.deep)) graze = ray; }
      if (++since >= slice) { since = 0; yield count; }
    }
    // Rays alone leave the P field broken inside the core. Just under its surface only rays that skim it arrive, a
    // narrow pencil that no fan of rays samples well, so the front there came out in pieces. The P field inside the
    // core is therefore finished by relaxation over the grid (Dijkstra's method, sixteen neighbours, the model's own
    // speeds): a point takes a neighbour's time plus the time between them whenever that is sooner. First arrival
    // times in the core are then continuous, as they are in the Earth, and the front there is one unbroken line.
    // The mantle is left as traced, so the stretch of ground no direct P reaches stays empty until the waves that
    // crossed the core come up. S is left as traced: it cannot enter the liquid core at all.
    if (kind === 0) {
      const N = Math.ceil(CMB / cellR) * ND, slow = new Float32Array(NR), key = new Float32Array(N * 4), id = new Int32Array(N * 4); let n = 0, pops = 0;
      for (let i = 0; i < NR; i++) slow[i] = 1 / speed(Math.max(i, 0.5) * cellR, 0);
      const push = (t, k) => { let c = n++; while (c > 0) { const p = (c - 1) >> 1; if (key[p] <= t) break; key[c] = key[p]; id[c] = id[p]; c = p; } key[c] = t; id[c] = k; };
      const pop = () => { const top = id[0], t = key[--n], k = id[n]; let c = 0; for (;;) { let m = 2 * c + 1; if (m >= n) break; if (m + 1 < n && key[m + 1] < key[m]) m++; if (key[m] >= t) break; key[c] = key[m]; id[c] = id[m]; c = m; } key[c] = t; id[c] = k; return top; };
      const STEPS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1], [1, 2], [1, -2], [-1, 2], [-1, -2], [2, 1], [2, -1], [-2, 1], [-2, -1]];
      const cosD = [1, Math.cos(cellD), Math.cos(2 * cellD)];
      for (let k = 0; k < N; k++) { if (T[k] !== Infinity) push(T[k], k); if (k % 6000 === 5999) yield count; }
      while (n > 0) {
        const t0 = key[0], k = pop(); if (t0 > T[k]) continue;
        const i = (k / ND) | 0, j = k - i * ND, r1 = i * cellR;
        for (const [di, dj] of STEPS) { const i2 = i + di, j2 = j + dj; if (i2 < 0 || i2 * ND >= N || j2 < 0 || j2 >= ND || n >= key.length - 1) continue;
          const r2 = i2 * cellR, len = Math.sqrt(Math.max(0, r1 * r1 + r2 * r2 - 2 * r1 * r2 * cosD[dj < 0 ? -dj : dj]));
          const w = di === 2 || di === -2 ? (slow[i] + 2 * slow[i + di / 2] + slow[i2]) / 4 : (slow[i] + slow[i2]) / 2, t = t0 + len * w, k2 = i2 * ND + j2;
          if (t < T[k2] - 1e-3) { T[k2] = t; push(t, k2); } }
        if (++pops % 800 === 0) yield count;
      }
      // The grid is far finer round the centre than along the radius, and relaxation over so uneven a mesh leaves
      // small steps in the times, which showed as a front drawn in zigzags. The times inside the core are therefore
      // evened along the angle over about one radial cell's width (three times), which moves no time by more than a fraction
      // of a second.
      const rows = Math.ceil(CMB / cellR) - 1, tmp = new Float32Array(ND);
      for (let pass = 0; pass < 3; pass++) for (let i = 1; i < rows; i++) { const h = Math.min(14, Math.max(1, Math.round(cellR / (i * cellR * cellD) / 2))), o = i * ND;
        for (let j = 0; j < ND; j++) { let sum = 0, m = 0; for (let d = -h; d <= h; d++) { let q = j + d; if (q < 0) q = -q; else if (q >= ND) q = 2 * ND - 2 - q; const v = T[o + q]; if (v !== Infinity) { sum += v; m++; } } tmp[j] = T[o + j] === Infinity || !m ? T[o + j] : sum / m; }
        T.set(tmp, o); if (i % 16 === 0) yield count; }
      // and once along the radius, each point with the one above and the one below it
      { const prev = new Float32Array(ND), cur = new Float32Array(ND); prev.set(T.subarray(ND, 2 * ND));
        for (let i = 2; i < rows - 1; i++) { const o = i * ND; cur.set(T.subarray(o, o + ND));
          for (let j = 0; j < ND; j++) { const a = prev[j], b = cur[j], c = T[o + ND + j]; if (a !== Infinity && b !== Infinity && c !== Infinity) T[o + j] = (a + 2 * b + c) / 4; }
          prev.set(cur); } }
    }
    out.push(T);
    if (kind === 1 && graze) { const path = []; shoot(graze.i0, path); count--; out.graze = path; } // [r as a fraction, angle, ...] from the hypocentre to the ground
  }
  // When the S front first meets the core, and when the last S wave reaches the ground.
  const S = out[1], ic = Math.ceil(CMB / EARTH_KM * (NR - 1)); let core = Infinity, last = 0;
  for (let j = 0; j < ND; j++) { const a = S[ic * ND + j]; if (a < core) core = a; const g = S[(NR - 1) * ND + j]; if (g !== Infinity && g > last) last = g; }
  return { depthKm, rs, T: out, graze: out.graze || [], rays: count, coreAt: core, end: last };
}
export function trace(depthKm, opts) { const g = tracing(depthKm, opts); for (;;) { const s = g.next(); if (s.done) return s.value; } }
// Arrival time of a kind of wave at radius r (as a fraction of the Earth's) and angle d (radians) from the hypocentre's
// side. Infinity where no ray arrives.
export function arrival(field, kind, r, d) {
  const T = field.T[kind], fr = Math.min(1, Math.max(0, r)) * (NR - 1), fd = Math.min(Math.PI, Math.max(0, d)) / Math.PI * (ND - 1);
  const i = Math.min(NR - 2, fr | 0), j = Math.min(ND - 2, fd | 0), a = fr - i, b = fd - j, k = i * ND + j;
  const t00 = T[k], t01 = T[k + 1], t10 = T[k + ND], t11 = T[k + ND + 1];
  if (t00 === Infinity || t01 === Infinity || t10 === Infinity || t11 === Infinity) {
    // Beside the shadow: use the corners that have arrivals, if the nearest one does.
    const near = (a < 0.5 ? (b < 0.5 ? t00 : t01) : (b < 0.5 ? t10 : t11)); return near;
  }
  return (t00 * (1 - b) + t01 * b) * (1 - a) + (t10 * (1 - b) + t11 * b) * a;
}
// The angle from the epicentre, in degrees, beyond which no S wave reaches the ground: the near edge of the S shadow.
export function shadowEdge(field) {
  const T = field.T[1], row = (NR - 1) * ND; let j = 0; while (j < ND && T[row + j] !== Infinity) j++;
  return j >= ND ? 180 : (j - 0.5) / (ND - 1) * 180;
}
