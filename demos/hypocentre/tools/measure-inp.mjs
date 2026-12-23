// Interaction latency on the main journey, at 4x CPU throttle and with no throttle.
//   node demos/hypocentre/tools/measure-inp.mjs [out.json]
// Uses the browser's own Event Timing entries (the data INP is built from): for each interaction, the time from the
// input to the next paint. Reports the worst and the 98th percentile per run. Target: 50 ms.
// Also reports the page's own script cost per step (event handlers plus the slowest paint callback), which is the part
// the page controls; the rest of the time to next paint is the renderer producing and presenting the frame.
import { writeFileSync } from 'node:fs';
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch(), runs = [];
for (const rate of [4, 1]) for (const [mode, w, h, dpr] of [['canvas', 1440, 900, 1], ['overlay', 1440, 900, 1], ['canvas', 390, 844, 2], ['overlay', 390, 844, 2]]) {
  const page = await (await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr })).newPage();
  await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  const cdp = await page.context().newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate });
  await page.evaluate(() => { window.__ev = []; new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.interactionId) window.__ev.push({ type: e.name, id: e.interactionId, ms: e.duration, input: Math.round(e.processingStart - e.startTime), handlers: Math.round(e.processingEnd - e.processingStart) }); }).observe({ type: 'event', durationThreshold: 16, buffered: true }); });
  const step = async (name, fn) => { await page.evaluate(n => { window.hypocentre.perf.paintMax = 0; window.__ev.push({ mark: n }); }, name); await fn(); await page.waitForTimeout(700); await page.evaluate(() => window.__ev.push({ paint: +window.hypocentre.perf.paintMax.toFixed(1) })); };
  await step('click a row', () => page.locator('.row').nth(3).click());
  for (let i = 0; i < 6; i++) await step('arrow down', () => page.keyboard.press('ArrowDown'));
  await step('send to depth (Enter)', () => page.keyboard.press('Enter'));
  await step('switch depth scale (S)', () => page.keyboard.press('s'));
  await step('switch depth scale back (S)', () => page.keyboard.press('s'));
  await step('arrow up', () => page.keyboard.press('ArrowUp'));
  await step('send a second row (Enter)', () => page.keyboard.press('Enter'));
  await step('recall (Escape)', () => page.keyboard.press('Escape'));
  const raw = await page.evaluate(() => window.__ev);
  const steps = []; let cur = null;
  for (const e of raw) { if (e.mark) { cur = { step: e.mark, ms: 0 }; steps.push(cur); } else if (e.paint != null) { if (cur) cur.slowestPaintScriptMs = e.paint; } else if (cur && e.ms > cur.ms) Object.assign(cur, { ms: e.ms, type: e.type, inputDelay: e.input, handlers: e.handlers }); }
  const all = steps.map(s => s.ms).sort((a, b) => a - b), worst = all.at(-1), p98 = all[Math.min(all.length - 1, Math.floor(all.length * 0.98))];
  const script = Math.max(...steps.map(s => (s.handlers || 0) + (s.slowestPaintScriptMs || 0)));
  runs.push({ mode, viewport: `${w}x${h}@${dpr}`, cpuThrottle: rate, worstMs: worst, p98Ms: p98, worstScriptMs: +script.toFixed(1), steps });
  console.log(`${rate}x ${mode} ${w}x${h}@${dpr}: worst to next paint ${worst} ms, worst script (handlers + slowest paint callback) ${script.toFixed(1)} ms; ` + steps.map(s => `${s.step} ${s.ms}`).join(' | '));
  await page.close();
}
await browser.close(); await server.close();
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify({ generated: new Date().toISOString(), method: 'Event Timing entries with an interactionId, at 4x CPU throttle and unthrottled, software renderer; 0 means under the 16 ms reporting threshold', runs }, null, 2));
process.exit(runs.some(r => r.cpuThrottle === 4 && r.worstMs > 50) ? 1 : 0);
