// Text contrast of the table panel over the brightest thing that can sit behind it.
//   node demos/hypocentre/tools/measure-contrast.mjs [out.json]
// The panel is slightly translucent, so its background depends on the scene. This zooms until the glowing core is
// behind the panel, hides the text, photographs the panel with borders and markers hidden and takes the lightest background pixels found (99.9th
// percentile). Each text colour in use is then compared with that background by the WCAG 2 contrast formula.
import { writeFileSync } from 'node:fs';
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';

const { chromium } = playwright(), server = await serve(), browser = await chromium.launch(), runs = [];
for (const [mode, w, h, dpr] of [['canvas', 1440, 900, 1], ['overlay', 1440, 900, 1], ['canvas', 390, 844, 2]]) {
  const page = await (await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr })).newPage();
  await page.goto(server.url + PAGE + (mode === 'overlay' ? '?hic=0' : '')); await settle(page);
  // Worst case: true scale (largest core), zoomed so the core spreads under the panel.
  await page.evaluate(() => { const v = window.hypocentre.view; v.stretch.set(0); v.zoom.target = 2.4; window.hypocentre.invalidate(); }); await settle(page);
  const info = await page.evaluate(() => {
    const desk = document.getElementById('desk'), r = desk.getBoundingClientRect(), seen = new Map();
    for (const e of desk.querySelectorAll('*')) { if (!e.childNodes.length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue; const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none' || !e.getClientRects().length) continue; const key = cs.color; if (!seen.has(key)) seen.set(key, { color: key, sample: e.textContent.trim().slice(0, 24), px: parseFloat(cs.fontSize) }); }
    return { rect: { x: r.x, y: r.y, width: r.width, height: r.height }, colours: [...seen.values()] };
  });
  // Marks that are not behind text (the scroll thumb, the highlight bars, cards and labels) are hidden as well.
  await page.addStyleTag({ content: '.thumb, .bar, .lab, .row.is-out { visibility: hidden !important; } #desk, #desk * { color: transparent !important; border-color: transparent !important; box-shadow: none !important; outline-color: transparent !important; } #desk .c-depth i, #desk .ramp i { visibility: hidden !important; } #desk *::before, #desk *::after { display: none !important; }' });
  await page.evaluate(() => window.hypocentre.invalidate()); await settle(page); await page.waitForTimeout(200);
  // Inset by 14 px: the panel's rounded corners and the scroll thumb at its right edge are not behind any text.
  const shotBuf = await page.screenshot({ clip: { x: info.rect.x + 14, y: info.rect.y + 14, width: info.rect.width - 28, height: info.rect.height - 28 } }); if (process.env.CONTRAST_DEBUG) (await import('node:fs')).writeFileSync(`${process.env.CONTRAST_DEBUG}/contrast-${mode}-${w}.png`, shotBuf);
  const shot = shotBuf.toString('base64');
  const result = await page.evaluate(async ({ shot, colours }) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + shot; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0);
    const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }, lum = (r, gg, b) => 0.2126 * lin(r) + 0.7152 * lin(gg) + 0.0722 * lin(b);
    const d = g.getImageData(0, 0, c.width, c.height).data, ls = new Float32Array(d.length / 4); for (let i = 0; i < ls.length; i++) ls[i] = lum(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]);
    ls.sort(); const bg = ls[Math.floor(ls.length * 0.999)], median = ls[ls.length >> 1];
    const toRgb = col => { g.clearRect(0, 0, 1, 1); g.fillStyle = col; g.fillRect(0, 0, 1, 1); return [...g.getImageData(0, 0, 1, 1).data]; };
    return { backgroundLuminanceP999: +bg.toFixed(4), backgroundLuminanceMedian: +median.toFixed(4), text: colours.map(k => { const [r, gg, b, a] = toRgb(k.color), L = lum(r, gg, b); return { ...k, alpha: +(a / 255).toFixed(2), contrast: +((Math.max(L, bg) + 0.05) / (Math.min(L, bg) + 0.05)).toFixed(2) }; }) };
  }, { shot, colours: info.colours });
  const worst = Math.min(...result.text.map(t => t.contrast));
  runs.push({ mode, viewport: `${w}x${h}@${dpr}`, worstContrast: worst, ...result });
  console.log(`${mode} ${w}x${h}@${dpr}: lightest background luminance ${result.backgroundLuminanceP999}; ` + result.text.map(t => `${t.contrast}:1 "${t.sample}" ${t.px}px`).join(' | '));
  await page.close();
}
await browser.close(); await server.close();
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify({ generated: new Date().toISOString(), method: 'WCAG 2 contrast of each text colour against the lightest 0.1% of panel background pixels, core zoomed behind the panel, true scale', runs }, null, 2));
process.exit(runs.some(r => r.worstContrast < 4.5) ? 1 : 0);
