// Shared by the capture harness and the tests: a static server for the repository root and a Chromium launcher.
import { createServer } from 'node:http';
import { createReadStream, statSync } from 'node:fs';
import { join, extname, dirname, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.bin': 'application/octet-stream' };

export function serve() {
  const requests = [];
  const server = createServer((req, res) => {
    let path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (path.endsWith('/')) path += 'index.html';
    const file = join(ROOT, path);
    try {
      if (!file.startsWith(ROOT)) throw new Error('outside root');
      const st = statSync(file); requests.push({ path, bytes: st.size });
      res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'content-length': st.size, 'cache-control': 'no-store' });
      createReadStream(file).pipe(res);
    } catch { res.writeHead(404); res.end('not found'); }
  });
  return new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve({ url: `http://127.0.0.1:${server.address().port}`, requests, close: () => new Promise(r => server.close(r)) })));
}

export function playwright() {
  const require = createRequire(import.meta.url);
  for (const name of ['playwright', '/opt/node-tools/node_modules/playwright', '@playwright/test']) { try { return require(name); } catch { /* try the next */ } }
  throw new Error('Playwright is not installed. Run npm ci in the repository root.');
}

export const PAGE = '/demos/hypocentre/';
// Resolves once the page has loaded its data and every animation has settled.
export async function settle(page, timeout = 20000) {
  await page.waitForFunction(() => document.documentElement.dataset.ready === '1' || document.documentElement.dataset.error, null, { timeout });
  await page.waitForFunction(() => !window.hypocentre.busy, null, { timeout });
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
}
