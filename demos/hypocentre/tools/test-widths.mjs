// The band under the Earth at the widths between a phone and a wide desk, and beyond: nothing may leave the screen,
// lie over its neighbour or be cut off. (The full suites run at 1440 and 390; this holds the widths in between.)
//   node demos/hypocentre/tools/test-widths.mjs
import { serve, playwright, PAGE, settle } from './lib/browser.mjs';
const SIZES = ([[390, 844], [834, 1112], [912, 1368], [1019, 1100], [1024, 768], [1180, 820], [1280, 720], [1366, 768], [1399, 800], [1536, 864], [1920, 1080], [430, 932], [360, 740], [320, 640]]).filter(s => !process.env.ONLY || process.env.ONLY.split(',').includes(s.join('x')));
const s = await serve(), { chromium } = playwright(), browser = await chromium.launch(), results = [];
const check = (name, ok, detail = '') => { results.push(ok); console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ' (' + detail + ')' : ''}`); };
for (const [w, h] of SIZES) {
  const page = await (await browser.newContext({ viewport: { width: w, height: h }, hasTouch: w < 600, isMobile: w < 600 })).newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(s.url + PAGE); await settle(page);
  const d = await page.evaluate(() => { const h = window.hypocentre; let d = 0; for (let i = 0; i < h.store.n; i++) if (h.store.depth[i] > h.store.depth[d]) d = i; h.setCursor(d); h.pull(d, { animate: false }); return d; });
  await settle(page); await page.waitForTimeout(300); await settle(page);
  const read = () => page.evaluate(d => {
    const r = e => { const q = e.getBoundingClientRect(); return { l: q.left, t: q.top, r: q.right, b: q.bottom, w: q.width, h: q.height }; }, vis = e => e && !e.hidden && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().width > 0;
    const inside = (a, b, e = 0.6) => a.l >= b.l - e && a.r <= b.r + e && a.t >= b.t - e && a.b <= b.b + e, screen = { l: 0, t: 0, r: innerWidth, b: innerHeight };
    const band = r(document.querySelector('.dock-band')), scale = r(document.getElementById('dockScale')), card = r(window.hypocentre.pinned.get(d).el), where = r(document.getElementById('dockWhere'));
    const texts = [...document.querySelectorAll('#dockScale svg text')].filter(vis).map(t => ({ s: t.textContent, ...r(t) }));
    const ctl = [...document.querySelectorAll('.dock-ctl > *, .dock-ctl .chip, #waveTrack')].filter(vis).map(e => ({ s: e.id || e.className, ...r(e) }));
    const over = (a, b) => a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5;
    const clash = []; for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) if (over(texts[i], texts[j])) clash.push(texts[i].s + ' / ' + texts[j].s);
    // figures along the scale stand at least 5.5 px apart
    const figs = [...document.querySelectorAll('#dockScale svg text.fig, #dockScale svg text.ev')].filter(vis).map(t => ({ s: t.textContent, ...r(t) })).sort((a, b) => a.l - b.l); for (let i = 1; i < figs.length; i++) if (figs[i].l - figs[i - 1].r < 5.5) clash.push(`${figs[i - 1].s} | ${figs[i].s} ${(figs[i].l - figs[i - 1].r).toFixed(1)} px apart`);
    const pic = window.hypocentre.view.layout.pic, g = window.hypocentre.view.layout.globe;
    const cut = [...document.querySelectorAll('#rows .row:not(.is-out) .c-place')].filter(e => vis(e) && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)).map(e => e.textContent.trim());
    return { scroll: document.documentElement.scrollWidth - innerWidth, band: inside(band, screen), card: inside(card, band, 1.5) && !over(card, scale) && !over(card, where), where: inside(where, band, 1.5),
      cut,
      out: texts.filter(t => !inside(t, scale, 1)).map(t => t.s), clash, ctl: ctl.filter(c => !inside(c, screen)).map(c => c.s), radius: Math.round(g.radius), earth: g.cy - g.radius >= -1 && g.cy + g.radius <= pic.h + 1 };
  }, d);
  let v = await read(); const at = `${w}x${h}`;
  check(`${at}: the page is no wider than the screen and the band is inside it`, v.scroll <= 0 && v.band, `scroll ${v.scroll}`);
  check(`${at}: the card is inside the band, clear of the layer line and the scale`, v.card && v.where);
  check(`${at}: every word and figure of the scale is inside the scale and none lies over another`, !v.out.length && !v.clash.length, [...v.out, ...v.clash].join('; '));
  if (w >= 1020) check(`${at}: no place name in the list is cut short`, !v.cut.length, `${v.cut.length} cut: ${v.cut.slice(0, 3).join(' | ')}`);
  check(`${at}: every control under the band is on the screen`, !v.ctl.length, v.ctl.join(', '));
  check(`${at}: the whole Earth is in its picture, at least 110 px in radius`, v.earth && v.radius >= (w < 340 ? 90 : 110), `radius ${v.radius}`);
  await page.keyboard.press('s'); await settle(page); await page.waitForTimeout(300); await settle(page); v = await read();
  check(`${at}, true scale: every word and figure of the scale is inside the scale and none lies over another`, !v.out.length && !v.clash.length, [...v.out, ...v.clash].join('; '));
  await page.keyboard.press('s'); await settle(page);
  await page.evaluate(i => window.hypocentre.showWave(i, 600), d); await settle(page); await page.waitForTimeout(300); await settle(page); v = await read();
  check(`${at}, replay: the bar and its buttons are on the screen and the band is unchanged`, !v.ctl.length && v.band && v.card && v.scroll <= 0, v.ctl.join(', '));
  { const g = await page.evaluate(() => { const d = window.hypocentre.disc, t = document.getElementById('waveTrack').getBoundingClientRect(); return { low: d.cy + d.r, say: d.say ? d.say.y : null, track: Math.round(t.width) }; });
    if (g.say != null) check(`${at}, replay: the caption sits below the Earth, not across it`, g.low <= g.say + 1, `Earth down to ${g.low.toFixed(0)} px, caption from ${g.say.toFixed(0)} px`);
    { const r0 = await page.evaluate(() => window.hypocentre.disc.r); await page.evaluate(i => window.hypocentre.showWave(i, 1e9), d); await settle(page); await page.waitForTimeout(300); await settle(page); const r1 = await page.evaluate(() => window.hypocentre.disc.r); await page.evaluate(i => window.hypocentre.showWave(i, 600), d); await settle(page);
      check(`${at}, replay: the Earth keeps its size from the middle of the replay to its end, whatever the caption says`, Math.abs(r1 - r0) < 0.5, `${r0.toFixed(1)} px then ${r1.toFixed(1)} px`); }
    { const bad = []; for (const t of [30, 600, 1150, 1e9]) { await page.evaluate(([i, t]) => window.hypocentre.showWave(i, t), [d, t]); await settle(page); await page.waitForTimeout(120);
        bad.push(...await page.evaluate(t => { const say = document.getElementById('waveSay'), box = say.getBoundingClientRect(), band = say.closest('.dock-band'), lim = band ? band.getBoundingClientRect() : { left: 0, top: 0, right: innerWidth, bottom: innerHeight }, out = [];
          const within = (r, n) => { if (r.width && (r.left < Math.max(box.left, lim.left) - 1 || r.right > Math.min(box.right, lim.right) + 1 || r.top < Math.max(box.top, lim.top) - 1 || r.bottom > Math.min(box.bottom, lim.bottom) + 1)) out.push(`at ${t} s "${n}" runs ${Math.round(r.left)} to ${Math.round(r.right)} across, ${Math.round(r.top)} to ${Math.round(r.bottom)} down; its box is ${Math.round(box.left)} to ${Math.round(box.right)}, ${Math.round(box.top)} to ${Math.round(box.bottom)}`); };
          for (const e of document.querySelectorAll('.wave-clock, .wave-key > span:not([hidden])')) if (say.contains(e)) within(e.getBoundingClientRect(), e.textContent.slice(0, 16));
          const tx = say.querySelector('.wave-text'), rg = document.createRange(); rg.selectNodeContents(tx); for (const r of rg.getClientRects()) within(r, 'caption line'); return out; }, t)); }
      await page.evaluate(i => window.hypocentre.showWave(i, 600), d); await settle(page);
      check(`${at}, replay: every word of the clock, the key and the caption is inside its box at four moments of the replay`, !bad.length, `${bad.length}: ${bad.slice(0, 2).join(' | ')}`); }
    check(`${at}, replay: the time slider is long enough to aim at`, g.track >= (w >= 1020 ? 240 : Math.min(200, w * 0.55)), `${g.track} px`); }
  if (w === 1440 || w === 1536) { // search: a place that holds the word, never one that only holds its letters in order
    await page.evaluate(() => window.hypocentre.showWave(null)); await page.keyboard.press('/'); await page.keyboard.type('adak'); await page.waitForTimeout(300);
    const got = await page.evaluate(() => [...document.querySelectorAll('.pal-item .pal-title')].map(e => e.textContent));
    check(`${at}: searching for a place lists only places that hold the word`, got.length >= 1 && got.every(g => /adak/i.test(g)), got.join(' | '));
    await page.keyboard.press('Escape');
  }
  { const m = await page.evaluate(() => { const g = window.hypocentre.view.layout.globe, c = [...document.querySelectorAll('.dock-ctl > *')].filter(e => !e.hidden && e.getBoundingClientRect().width > 0).map(e => e.getBoundingClientRect()); return { top: g.cy - g.radius, right: innerWidth - Math.max(...c.map(q => q.right)), left: Math.min(...c.map(q => q.left)) - document.getElementById('dock').getBoundingClientRect().left }; });
    check(`${at}: the Earth stands at least 8 px clear of the top of the screen, and the controls under the band at least 6 px from its right edge`, m.top >= 8 && m.right >= 6, JSON.stringify(m)); }
  check(`${at}: no console or page errors`, !errors.length, errors.join(' | ').slice(0, 200));
  await page.context().close();
}
// A message in place of the list shows all of itself, button included, at every size.
for (const [w, h] of [[360, 740], [390, 844], [834, 1112], [1440, 900]]) for (const kind of ['empty', 'error']) {
  const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
  await page.route('**/all_day.geojson', r => kind === 'empty' ? r.fulfill({ json: { type: 'FeatureCollection', metadata: {}, features: [] } }) : r.fulfill({ status: 503, body: 'no' }));
  await page.goto(s.url + PAGE); await page.waitForFunction(k => document.documentElement.dataset.state === k, kind, { timeout: 15000 }); await page.waitForTimeout(1200);
  const m = await page.evaluate(() => { const b = document.querySelector('#state .btn').getBoundingClientRect(), d = document.getElementById('desk').getBoundingClientRect(), h2 = document.querySelector('#state h2').getBoundingClientRect(); return { btn: [b.top, Math.max(b.bottom, ...[...document.querySelectorAll('#state p, #state small')].map(e => e.getBoundingClientRect().bottom))], desk: [d.top, d.bottom], h2: h2.top, vh: innerHeight }; });
  check(`${w}x${h}, ${kind}: the message and its button are whole, inside the list panel and the screen`, m.btn[1] <= Math.min(m.desk[1], m.vh) - 4 && m.h2 >= m.desk[0], JSON.stringify(m));
  await page.context().close();
}
await browser.close(); await s.close();
console.log(`\n${results.filter(Boolean).length}/${results.length} checks passed`);
process.exit(results.every(Boolean) ? 0 : 1);
