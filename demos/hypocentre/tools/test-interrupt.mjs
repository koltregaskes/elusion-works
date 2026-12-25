// The send to depth, interrupted. A person does not wait for a move to finish before pressing the next key.
//   node demos/hypocentre/tools/test-interrupt.mjs
// Proves: a second earthquake sent, the first put back, or the view reset, at four moments of a send (during the turn,
// as the line starts, as it lands, as the card arrives) each leave the page whole: nothing still marked as on its way,
// the band saying what is true, the mark on the Earth matching what is at depth, and no error. With reduced motion
// asked for, the same three end states arrive with no send in between. It reads end states only: it does not judge
// how the interrupted move looks on the way.
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';
const { chromium } = playwright(), server = await serve(), browser = await chromium.launch();
const results = [], check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });
const state = page => page.evaluate(() => { const h = window.hypocentre, g = document.getElementById('ground'), de = document.getElementById('dockEmpty'), shown = e => !e.hasAttribute('hidden') && +(e.style.opacity || 1) > 0.5;
  return { pinned: [...h.pinned.keys()], sending: [...h.pinned.values()].filter(p => p.send).length, docked: h.docked, turning: !!h.view.qTarget, ground: shown(g), ring: shown(document.getElementById('ring')), hint: !de.hidden, hintText: de.hidden ? '' : de.textContent, gaps: document.querySelectorAll('.gap.sending').length, timed: document.getElementById('dock').classList.contains('timed') }; });
const RUNS = [['canvas 1440x900', { viewport: { width: 1440, height: 900 } }, ''], ['overlay 1440x900', { viewport: { width: 1440, height: 900 } }, '?hic=0'], ['canvas 390x844', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }, ''], ['canvas 1440x900 reduced motion', { viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' }, '']];
const only = (process.env.ONLY || '').split(',').filter(Boolean);
for (const [label, opt, q] of RUNS) {
  if (only.length && !only.some(o => label.replace(/[ x]/g, '').startsWith(o.replace(/[ x]/g, '')))) continue;
  const page = await (await browser.newContext(opt)).newPage(), errs = []; page.on('pageerror', e => errs.push(e.message)); page.on('console', m => m.type() === 'error' && errs.push(m.text()));
  await page.goto(server.url + PAGE + q); await settle(page);
  const ids = await page.evaluate(() => { const S = window.hypocentre.store; let a = -1, b = -1; for (let k = 0; k < S.n; k++) { if (Math.round(S.depth[k]) === 522) a = k; else if (S.depth[k] > 80 && b < 0) b = k; } return [a, b]; });
  const clear = async () => { await page.evaluate(() => { const h = window.hypocentre; for (const i of [...h.pinned.keys()]) h.putBack(i); }); await page.waitForTimeout(1200); };
  const rest = s => !s.sending && !s.turning && !s.gaps && !s.timed;
  for (const at of label.includes('reduced') ? [0] : [150, 450, 700, 1100]) {
    const when = label.includes('reduced') ? 'at once' : `${at} ms into a send`;
    await page.evaluate(([a]) => window.hypocentre.pull(a), ids); await page.waitForTimeout(at); await page.evaluate(([, b]) => window.hypocentre.pull(b), ids); await page.waitForTimeout(3200);
    let s = await state(page); check(`[${label}] a second earthquake sent ${when}: both are at depth, the second is shown, nothing is left on its way`, rest(s) && s.pinned.length === 2 && s.docked === ids[1] && !s.hint && s.ring, JSON.stringify(s));
    await clear();
    await page.evaluate(([a]) => window.hypocentre.pull(a), ids); await page.waitForTimeout(at); await page.evaluate(([a]) => window.hypocentre.putBack(a), ids); await page.waitForTimeout(1500);
    s = await state(page); check(`[${label}] put back ${when}: nothing is at depth, the band's hint is back, no mark is left on the Earth`, rest(s) && !s.pinned.length && s.docked === -1 && s.hint && /^Nothing at depth yet/.test(s.hintText) && !s.ring && !s.ground, JSON.stringify(s));
    await page.evaluate(([a]) => window.hypocentre.pull(a), ids); await page.waitForTimeout(at); await page.keyboard.press('0'); await page.waitForTimeout(3200);
    s = await state(page); check(`[${label}] view reset ${when}: the earthquake is at depth and marked, nothing is left on its way`, rest(s) && s.pinned.length === 1 && s.docked === ids[0] && !s.hint && s.ring, JSON.stringify(s));
    await clear();
  }
  check(`[${label}] no error through any of it`, !errs.length, errs.slice(0, 2).join(' | ')); await page.close();
}
await browser.close(); await server.close();
let failed = 0; for (const r of results) { if (!r.ok) failed++; console.log(`${r.ok ? 'ok  ' : 'FAIL'} ${r.name}${r.ok ? '' : ' :: ' + r.detail}`); }
console.log(`\n${results.length - failed}/${results.length} checks passed`); process.exit(failed ? 1 : 0);
