#!/usr/bin/env node
/* Draws interface states in the preinstalled Chromium and saves them as PNG.
   Usage: node capture.cjs JOBS.json
   JOBS.json: {"page": "ui/index.html", "jobs": [{"out": "x.png", "state": {...}, "dsf": 2, "clip": {x,y,width,height}|null, "alpha": bool}],
               "audit": "strings.json"|null}
   The page has no clock. Each job hands it one state; it draws that and nothing else. */
const fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { console.error('playwright is not installed: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
(async () => {
  const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const url = 'file://' + path.resolve(__dirname, spec.page || 'ui/index.html');
  const browser = await chromium.launch({ args: ['--font-render-hinting=none', '--disable-lcd-text', '--force-color-profile=srgb', '--disable-gpu-vsync'] });
  const byDsf = {};
  for (const j of spec.jobs) (byDsf[j.dsf || 2] = byDsf[j.dsf || 2] || []).push(j);
  const seen = new Set();
  for (const dsf of Object.keys(byDsf)) {
    const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: Number(dsf) });
    const page = await ctx.newPage();
    page.on('pageerror', e => { console.error('page error:', e.message); process.exit(3); });
    await page.goto(url);
    await page.evaluate(() => window.ready);
    for (const j of byDsf[dsf]) {
      await page.evaluate(s => window.render(s), j.state);
      if (spec.audit) for (const s of await page.evaluate(() => window.visibleStrings())) seen.add(s);
      if (j.out) await page.screenshot({ path: j.out, omitBackground: !!j.alpha, clip: j.clip || undefined, animations: 'disabled', caret: 'hide' });
    }
    await ctx.close();
  }
  if (spec.audit) fs.writeFileSync(spec.audit, JSON.stringify([...seen].sort(), null, 1));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
