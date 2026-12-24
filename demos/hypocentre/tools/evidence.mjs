// One command shoots every evidence picture and recording for this page, from one commit, into one new folder, with
// the commit in the folder name and in every file name. Nothing from an earlier commit can sit beside it.
//
//   node demos/hypocentre/tools/evidence.mjs            (refuses if the page's files differ from the commit)
//   node demos/hypocentre/tools/evidence.mjs --dirty    (shoots anyway and stamps the names "-dirty")
//
// What it proves: every file in evidence/<date>/hypocentre/<commit>/ shows the page as it is at <commit>.
import { execFileSync, spawnSync } from 'node:child_process';
import { readdirSync, renameSync, statSync, mkdirSync, writeFileSync, unlinkSync } from 'node:fs';
import { dirname, join, resolve, extname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const HERE = dirname(fileURLToPath(import.meta.url)), ROOT = resolve(HERE, '..', '..', '..');
const git = (...a) => execFileSync('git', ['-C', ROOT, ...a], { encoding: 'utf8' }).trim();
const changed = git('status', '--porcelain', '--', 'demos/hypocentre') !== '';
if (changed && !process.argv.includes('--dirty')) { console.error('The page differs from the last commit. Commit first, or pass --dirty.'); process.exit(2); }
const sha = git('rev-parse', '--short', 'HEAD') + (changed ? '-dirty' : '');
const out = join(ROOT, 'evidence', new Date().toISOString().slice(0, 10), 'hypocentre', sha);
mkdirSync(out, { recursive: true });
if (readdirSync(out).length) { console.error(`${out} is not empty. Evidence for a commit is shot once, into an empty folder.`); process.exit(2); }

for (const tool of ['capture-keyboard.mjs', 'capture.mjs']) {
  const r = spawnSync(process.execPath, [join(HERE, tool), out], { stdio: 'inherit' });
  if (r.status !== 0) { console.error(`${tool} failed`); process.exit(1); }
}

const s = await serve(), { chromium } = playwright(), browser = await chromium.launch(), errors = [];
const WIDE = { w: 1440, h: 900, dpr: 1 }, PHONE = { w: 390, h: 844, dpr: 2 };
async function open(v, { query = '', before, quiet = false } = {}) { // quiet: a state that is made to fail logs its own failure
  const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, deviceScaleFactor: v.dpr, hasTouch: v.w < 600, isMobile: v.w < 600 });
  const p = await ctx.newPage(); p.on('console', m => { if (m.type() === 'error' && !quiet) errors.push(m.text().slice(0, 200)); }); p.on('pageerror', e => errors.push(e.message.slice(0, 200)));
  if (before) await before(p);
  await p.goto(s.url + PAGE + query); return p;
}
const shot = async (p, name) => { await p.screenshot({ path: join(out, name + '.png') }); await p.context().close(); };
const deepest = p => p.evaluate(() => { const h = window.hypocentre; let d = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[d]) d = i; h.setCursor(d); h.pull(d, { animate: false }); return d; });
const rest = async p => { await settle(p); await p.waitForTimeout(300); await settle(p); };

for (const v of [WIDE, PHONE]) {
  // The four states of the list.
  for (const kind of ['loading', 'empty', 'error', 'offline']) {
    const p = await open(v, { quiet: true, before: async p => {
      await p.route('**/all_day.geojson', r => kind === 'loading' ? undefined : kind === 'empty' ? r.fulfill({ json: { type: 'FeatureCollection', metadata: {}, features: [] } }) : kind === 'error' ? r.fulfill({ status: 503, body: 'no' }) : r.abort('internetdisconnected'));
      if (kind === 'offline') await p.addInitScript(() => Object.defineProperty(navigator, 'onLine', { get: () => false }));
    } });
    await p.waitForFunction(k => document.documentElement.dataset.state === k, kind, { timeout: 15000 }); await p.waitForTimeout(2500);
    await shot(p, `${v.w}-state-${kind}`);
  }
  // The command palette: commands, a search, and a search with no result.
  for (const [name, q] of [['commands', ''], ['search', 'adak'], ['no-result', 'zzzz']]) {
    const p = await open(v); await settle(p);
    if (v.w < 600) await p.locator('#palOpen').tap(); else await p.keyboard.press('Control+k');
    await p.keyboard.type(q); await p.waitForTimeout(350); await shot(p, `${v.w}-palette-${name}`);
  }
  // The wave replay ten minutes in, and at its ending.
  for (const [name, t] of [['waves-at-ten-minutes', 600], ['waves-ending-s-shadow', 1e5]]) {
    const p = await open(v); await settle(p); const d = await deepest(p); await rest(p);
    await p.evaluate(([i, t]) => window.hypocentre.showWave(i, t), [d, t]); await rest(p); await shot(p, `${v.w}-canvas-${name}`);
  }
  // The selected event held at the edge of the list after its row is scrolled away.
  { const p = await open(v); await settle(p); await deepest(p); await rest(p); await p.evaluate(() => { document.getElementById('scroller').scrollTop = 0; }); await p.waitForTimeout(400); await rest(p); await shot(p, `${v.w}-canvas-selected-held-at-list-edge`); }
  // A pinned event after the Earth is turned until it is off the cut face: no mark, card dimmed.
  { const p = await open(v); await settle(p);
    const k = await p.evaluate(() => { const h = window.hypocentre; let k = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > 100 && h.store.depth[i] < 400) { k = i; break; } h.setCursor(k); h.pull(k, { animate: false }); return k; }); await rest(p);
    for (let n = 0; n < 12 && await p.evaluate(k => window.hypocentre.onFace(k), k); n++) { await p.keyboard.press('Shift+ArrowLeft'); await rest(p); }
    await shot(p, `${v.w}-canvas-turned-off-the-cut-face`); }
  // Zoomed on the selection.
  { const p = await open(v); await settle(p); await deepest(p); await rest(p); await p.evaluate(() => { const h = window.hypocentre; h.view.zoom.target = 2; h.invalidate(); }); await rest(p); await p.waitForTimeout(600); await rest(p); await shot(p, `${v.w}-canvas-zoomed-on-selection`); }
}
// Other sizes: a small phone, a tablet upright, two laptops and a large desk, each with a row at depth and with the waves.
for (const [w, h] of [[360, 740], [834, 1112], [1024, 768], [1280, 720], [1920, 1080]]) {
  { const p = await open({ w, h, dpr: 1 }); await settle(p); await deepest(p); await rest(p); await shot(p, `${w}x${h}-canvas-row-at-depth`); }
  { const p = await open({ w, h, dpr: 1 }); await settle(p); const d = await deepest(p); await rest(p); await p.evaluate(i => window.hypocentre.showWave(i, 600), d); await rest(p); await shot(p, `${w}x${h}-canvas-waves-at-ten-minutes`); }
}
await browser.close(); await s.close();

// Large stills become JPEG; then every file takes the commit into its name.
const list = [];
for (const f of readdirSync(out).sort()) {
  let path = join(out, f), ext = extname(f);
  if (ext === '.png' && statSync(path).size > 550e3) { const jpg = path.replace(/\.png$/, '.jpg'); execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', path, '-q:v', '3', jpg]); unlinkSync(path); path = jpg; ext = '.jpg'; }
  const to = join(out, `${basename(path, ext)}.${sha}${ext}`); renameSync(path, to); list.push(`${basename(to)}\t${statSync(to).size}`);
}
writeFileSync(join(out, `MANIFEST.${sha}.txt`), `Hypocentre evidence, shot at commit ${sha} on ${new Date().toISOString()}\n${list.length} files, each named with the commit\n\n${list.join('\n')}\n`);
console.log(`${list.length} files in ${out}, ${errors.length} console errors${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`);
if (errors.length) process.exit(1);
