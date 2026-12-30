// Runs the page's suites and says how long each took.
//   node demos/hypocentre/tools/chain.mjs            the full chain: every suite, every size and mode. Run before a push.
//   node demos/hypocentre/tools/chain.mjs quick      one canvas and one overlay run of each timed suite (canvas 1440,
//                                                    overlay 390), for use while working. It is not a gate.
//   node demos/hypocentre/tools/chain.mjs quick film dock    the quick form of the named suites only.
// The lint and the ray test read no film and run beside each other. Every other suite times the page in real time on
// one machine, so those run one after another: two at once would starve each other's takes and fail rules about pace.
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url)), quick = process.argv[2] === 'quick', named = process.argv.slice(3);
const still = ['lint-craft', 'test-rays'], timed = ['test-film', 'test-motion', 'test-interrupt', 'test-midway', 'test-marks', 'test-widths', 'test-waves', 'test-dock', 'test-signature'];
const want = n => !named.length || named.some(a => n === a || n === 'test-' + a || n === 'lint-' + a);
const run = n => new Promise(done => { const t0 = Date.now(), env = { ...process.env }; if (quick && !env.ONLY && n !== 'test-widths') env.ONLY = n === 'test-signature' ? 'canvas 1440x900@1' : 'canvas1440,overlay390'; /* the signature suite takes one label; the widths suite is short and runs whole */
  const p = spawn(process.execPath, [join(here, n + '.mjs')], { env }); let out = ''; p.stdout.on('data', d => out += d); p.stderr.on('data', d => out += d);
  p.on('close', code => { const bad = out.split('\n').filter(l => l && !l.startsWith('ok')); done({ n, code, s: Math.round((Date.now() - t0) / 1000), bad }); }); });
const show = r => { console.log(`== ${r.n} (${r.s} s)${r.code ? ' FAILED' : ''}`); for (const l of r.bad) console.log('   ' + l.slice(0, 300)); return r; };
const t0 = Date.now(), results = (await Promise.all(still.filter(want).map(run))).map(show);
for (const n of timed.filter(want)) results.push(show(await run(n)));
const failed = results.filter(r => r.code);
console.log(`${quick ? 'quick' : 'full'} chain: ${results.length - failed.length} of ${results.length} suites passed in ${Math.round((Date.now() - t0) / 60000)} min${failed.length ? '; failed: ' + failed.map(r => r.n).join(', ') : ''}`);
process.exit(failed.length ? 1 : 0);
