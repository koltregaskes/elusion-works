// The wave model, checked against published figures. No browser: this runs the tracer itself.
//   node demos/hypocentre/tools/test-rays.mjs
// Proves: the speeds are PREM's; travel times from a surface earthquake agree with the standard tables to within one
// per cent; the S shadow on the ground begins where the textbooks put it; the P shadow is there; and S never enters
// the liquid core. The reference times are the iasp91 tables for a surface focus (Kennett and Engdahl, 1991), rounded
// to the second; PREM and iasp91 are different models and differ by a few seconds.
import { trace, arrival, shadowEdge, speed, NR, ND, CMB, ICB, EARTH_KM } from '../src/rays.js';
const results = [], check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });
const near = (a, b, tol) => Math.abs(a - b) <= tol, RAD = Math.PI / 180;
check('P speed just above the core is 13.72 km/s', near(speed(CMB + 0.01, 0), 13.717, 0.005), speed(CMB + 0.01, 0).toFixed(3));
check('P speed just inside the core is 8.06 km/s', near(speed(CMB - 0.01, 0), 8.065, 0.005), speed(CMB - 0.01, 0).toFixed(3));
check('S speed just above the core is 7.26 km/s', near(speed(CMB + 0.01, 1), 7.265, 0.005), speed(CMB + 0.01, 1).toFixed(3));
check('S speed in the outer core is zero: it is liquid', speed((CMB + ICB) / 2, 1) === 0 && speed(CMB - 0.01, 1) === 0);
check('P speed at the centre is 11.26 km/s', near(speed(0, 0), 11.262, 0.005), speed(0, 0).toFixed(3));
const t0 = performance.now(), f = trace(0), ms = performance.now() - t0;
for (const [kind, name, deg, ref] of [[0, 'P', 30, 370], [0, 'P', 60, 608], [0, 'P', 90, 782], [1, 'S', 30, 669], [1, 'S', 60, 1104], [1, 'S', 90, 1434], [0, 'P through the core', 180, 1212]]) {
  const t = arrival(f, kind, 1, deg * RAD); check(`${name} at ${deg} degrees arrives within 1% of ${ref} s`, near(t, ref, ref * 0.01), `${t.toFixed(1)} s`); }
const edge = shadowEdge(f);
check('surface earthquake: the S shadow on the ground begins between 102 and 105 degrees', edge >= 102 && edge <= 105, `${edge.toFixed(1)} degrees`);
check('surface earthquake: no direct P arrives at 105 or 110 degrees (the P shadow)', arrival(f, 0, 1, 105 * RAD) === Infinity && arrival(f, 0, 1, 110 * RAD) === Infinity);
check('surface earthquake: P arrives again by 150 degrees, through the core', Number.isFinite(arrival(f, 0, 1, 150 * RAD)));
const g = trace(522), ic = Math.floor((CMB - 60) / EARTH_KM * (NR - 1)), io = Math.ceil((ICB + 60) / EARTH_KM * (NR - 1));
let sInCore = 0; for (let i = io; i <= ic; i++) for (let j = 0; j < ND; j++) if (g.T[1][i * ND + j] !== Infinity) sInCore++;
check('522 km deep: no S arrival anywhere in the liquid outer core', sInCore === 0, `${sInCore} grid points`);
{ // Inside the core the P field has no holes and no jumps: between neighbours, times differ by no more than the trip between them.
  const top = Math.ceil(CMB / EARTH_KM * (NR - 1)), cell = EARTH_KM / (NR - 1), T = g.T[0]; let holes = 0, jumps = 0, worst = 0;
  for (let i = 1; i < top; i++) for (let j = 0; j < ND; j++) { const a = T[i * ND + j]; if (a === Infinity) { holes++; continue; }
    for (const [di, dj] of [[1, 0], [0, 1]]) { const i2 = i + di, j2 = j + dj; if (i2 >= top || j2 >= ND) continue; const b = T[i2 * ND + j2]; if (b === Infinity) continue;
      const len = di ? cell : i * cell * Math.PI / (ND - 1), most = len / Math.min(speed(i * cell, 0), speed(i2 * cell, 0)), over = Math.abs(a - b) / most; if (over > worst) worst = over; if (over > 1.08) jumps++; } }
  check('522 km deep: P reaches every point of the core', holes === 0, `${holes} grid points unreached`);
  check('522 km deep: P times in the core never jump between neighbouring points', jumps === 0, `${jumps} jumps, worst ${worst.toFixed(2)} of the trip between them`);
}
const e5 = shadowEdge(g);
check('522 km deep: the S shadow begins a little nearer than for a surface earthquake', e5 < edge && e5 > edge - 6, `${e5.toFixed(1)} degrees`);
check('522 km deep: the S front meets the core before the last S wave reaches the ground', g.coreAt > 200 && g.coreAt < g.end && g.end > 1300 && g.end < 1600, `core ${g.coreAt.toFixed(0)} s, end ${g.end.toFixed(0)} s`);
check('the edge of the shadow is a ray that grazes the core and comes up at that angle', g.graze.length > 40 && near(Math.min(...g.graze.filter((_, i) => i % 2 === 0)) * EARTH_KM, CMB, 40) && near(g.graze.at(-1) / RAD, e5, 1.5), `deepest ${(Math.min(...g.graze.filter((_, i) => i % 2 === 0)) * EARTH_KM).toFixed(0)} km radius, comes up at ${(g.graze.at(-1) / RAD).toFixed(1)} degrees`);
// the mantle on the near side has no holes: every grid point above the core within 45 degrees has an S arrival (farther round, the shadow rises from the core)
let holes = 0; for (let i = Math.ceil((CMB + 80) / EARTH_KM * (NR - 1)); i < NR; i++) for (let j = 0; j < 45 / 180 * (ND - 1); j++) if (g.T[1][i * ND + j] === Infinity) holes++;
check('522 km deep: no gaps in the S arrivals through the mantle on the near side', holes === 0, `${holes} grid points`);
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.name}${r.detail ? ' :: ' + r.detail : ''}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed (surface trace: ${f.rays} rays in ${ms.toFixed(0)} ms)`);
process.exit(failed ? 1 : 0);
