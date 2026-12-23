// Load measure: what the first visit downloads, how big it is once compressed, and how the page paints on a throttled
// phone profile. Run: node demos/hypocentre/tools/measure-load.mjs [out.json]
// Sizes are of the files as a server would send them with gzip (level 9) and with Brotli (quality 11); files that are
// already compressed (fonts, images) are counted at their size on disk.
import { readFileSync, writeFileSync } from 'node:fs';
import { gzipSync, brotliCompressSync, constants } from 'node:zlib';
import { join } from 'node:path';
import { serve, playwright, PAGE, settle, ROOT } from './lib/browser.mjs';

const server = await serve(), { chromium } = playwright(), browser = await chromium.launch();
const result = { at: new Date().toISOString(), renderer: 'software (SwiftShader)', profiles: {} };
const kind = p => /\/data\/recorded\//.test(p) ? 'feed' : /\/data\//.test(p) ? 'map' : /\.woff2$/.test(p) ? 'fonts' : 'code';
const packed = p => { const b = readFileSync(join(ROOT, p)); if (/\.(woff2|webp|png|jpg)$/.test(p)) return { gzip: b.length, br: b.length };
  return { gzip: gzipSync(b, { level: 9 }).length, br: brotliCompressSync(b, { params: { [constants.BROTLI_PARAM_QUALITY]: 11 } }).length }; };

for (const prof of [{ name: 'phone, slow 4G, 4x CPU', w: 390, h: 844, dpr: 2, touch: true, down: 1.6e6 / 8, up: 750e3 / 8, rtt: 150, cpu: 4 }, { name: 'desktop, unthrottled', w: 1440, h: 900, dpr: 1 }]) {
  const ctx = await browser.newContext({ viewport: { width: prof.w, height: prof.h }, deviceScaleFactor: prof.dpr, hasTouch: !!prof.touch, isMobile: !!prof.touch });
  const page = await ctx.newPage(), errors = [], offsite = [];
  page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('request', r => { if (!r.url().startsWith(server.url) && !/^(data|blob):/.test(r.url())) offsite.push(r.url()); });
  const cdp = await ctx.newCDPSession(page);
  if (prof.down) { await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', { offline: false, downloadThroughput: prof.down, uploadThroughput: prof.up, latency: prof.rtt }); await cdp.send('Emulation.setCPUThrottlingRate', { rate: prof.cpu }); }
  await page.addInitScript(() => { window.__lcp = 0; window.__cls = 0;
    new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true }); });
  server.requests.length = 0;
  await page.goto(server.url + PAGE); await settle(page, 60000); await page.waitForTimeout(1500);
  const web = await page.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(4), fcp: Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime || 0), ready: Math.round(performance.now()) }));
  const files = server.requests.map(r => ({ path: r.path, kind: kind(r.path), bytes: r.bytes, ...packed(r.path) }));
  const sum = (k, f) => files.filter(x => !k || x.kind === k).reduce((a, x) => a + x[f], 0);
  result.profiles[prof.name] = { ...web, consoleErrors: errors.length, offsiteRequests: offsite.length,
    kb: Object.fromEntries(['code', 'fonts', 'map', 'feed'].map(k => [k, { gzip: +(sum(k, 'gzip') / 1024).toFixed(1), brotli: +(sum(k, 'br') / 1024).toFixed(1) }])),
    firstLoadWithoutFeedKb: { gzip: +((sum(null, 'gzip') - sum('feed', 'gzip')) / 1024).toFixed(1), brotli: +((sum(null, 'br') - sum('feed', 'br')) / 1024).toFixed(1) }, files };
  await ctx.close();
}
await browser.close(); await server.close();
for (const [name, p] of Object.entries(result.profiles)) console.log(`${name}: FCP ${p.fcp} ms, LCP ${p.lcp} ms, CLS ${p.cls}, first load without the feed ${p.firstLoadWithoutFeedKb.brotli} KB (Brotli) / ${p.firstLoadWithoutFeedKb.gzip} KB (gzip) [code ${p.kb.code.brotli}, fonts ${p.kb.fonts.brotli}, map ${p.kb.map.brotli}], feed ${p.kb.feed.brotli} KB, console errors ${p.consoleErrors}, off-site requests ${p.offsiteRequests}`);
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify(result, null, 1));
const worst = Object.values(result.profiles);
process.exit(worst.every(p => p.consoleErrors === 0 && p.offsiteRequests === 0 && p.cls < 0.05 && p.firstLoadWithoutFeedKb.gzip < 500) && result.profiles['phone, slow 4G, 4x CPU'].lcp < 2500 ? 0 : 1);
