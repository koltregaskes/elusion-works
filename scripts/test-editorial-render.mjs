import {chromium} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import assert from 'node:assert/strict';
import path from 'node:path';
import {readFile} from 'node:fs/promises';
const root=path.resolve('_site');
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||'msedge'});
try {
 const context = await browser.newContext({reducedMotion: 'reduce'});
 const page = await context.newPage();
 // A theme or viewport change starts CSS transitions, even the near-instant reduced-motion
 // ones. Auditing before they finish can pair old text colours with the new background.
 const auditLightTheme = async (name, width) => {
  await page.waitForFunction(() => document.getAnimations()
   .every(animation => !(animation instanceof CSSTransition) || animation.playState === 'finished'));
  const audit = await new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  assert.deepEqual(
   audit.violations.filter(rule => ['critical', 'serious'].includes(rule.impact))
    .flatMap(rule => rule.nodes.map(node => `${rule.id} ${node.target.join(' ')}: ${node.failureSummary}`)),
   [],
   `No serious light-theme accessibility violations on the ${name} at ${width}px`,
  );
  console.log(`Light-theme ${name} accessibility verified at ${width}px`);
 };
 await page.route('**/*',async route=>{
  const u=new URL(route.request().url());
  if(u.hostname!=='ew.test')return route.abort();
  const file=path.resolve(root,'.'+(u.pathname.endsWith('/')?u.pathname+'index.html':u.pathname));
  if(!file.startsWith(root+path.sep))return route.abort();
  try {await route.fulfill({path:file});}catch{await route.fulfill({status:404,body:''});}
 });
 await page.goto('https://ew.test/',{waitUntil:'load',timeout:20000});
 const cabinetStylesheet = await page.locator('link[href^="styles/cabinet.css?"]').evaluate(link => link.href);
 const feed = JSON.parse(await readFile(path.join(root, 'data/studio-activity.json'), 'utf8'));
 assert.equal(new Set(feed.items.map(item => item.project)).size, feed.items.length, 'One studio activity per project');
 const section = page.getByRole('region', {name: 'Recent studio activity'});
 assert.equal(await section.locator('time').first().getAttribute('datetime'), feed.latestActivity);
 assert.equal(await section.getByRole('link', {name: 'RSS feed'}).getAttribute('href'), '/feed.xml');
 await section.getByText('More studio activity', {exact: true}).click();
 const links = await section.locator('li a').evaluateAll(nodes => nodes.map(link => link.href));
 assert.deepEqual(links, feed.items.map(row => row.href));
 console.log('Rendered studio activity links, date and archive controls agree with the published feed.');

 const cabinet = page.locator('.ew-project-grid .ew-plate');
 assert.equal(await cabinet.count(), 13);
 for (const width of [390, 768, 1440]) {
  const height = width === 390 ? 844 : 900;
  await page.setViewportSize({width, height});
  await page.evaluate(() => window.scrollTo({top: 0, behavior: 'instant'}));
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const overlaps = await cabinet.evaluateAll(cards => cards.flatMap(card => {
   const frame = card.querySelector('.ew-plate-frame').getBoundingClientRect();
   const copy = card.querySelector('.ew-plate-meta').getBoundingClientRect();
   const horizontal = Math.min(frame.right, copy.right) - Math.max(frame.left, copy.left);
   const vertical = Math.min(frame.bottom, copy.bottom) - Math.max(frame.top, copy.top);
   return horizontal > 1 && vertical > 1 ? [card.querySelector('.ew-plate-name').textContent] : [];
  }));
  assert.deepEqual(overlaps, [], `Card media overlaps text at ${width}px`);
  const workflowFits = await cabinet.locator('.ew-pipeline-poster').evaluateAll(
   images => images.map(image => getComputedStyle(image).objectFit),
  );
  assert.deepEqual(workflowFits, ['contain', 'contain', 'contain'], `Workflow illustrations stay in frame at ${width}px`);
  const workflowRatios = await cabinet.locator('.ew-plate--pipeline .ew-plate-frame').evaluateAll(
   frames => frames.map(frame => {
    const {width, height} = frame.getBoundingClientRect();
    return width / height;
   }),
  );
  assert.ok(workflowRatios.every(ratio => Math.abs(ratio - 1200 / 650) < 0.04), `Workflow frames match their diagrams at ${width}px`);
  if (width === 390) {
   const clippedDescriptions = await cabinet.evaluateAll(cards => cards.flatMap(card => {
    const blurb = card.querySelector('.ew-plate-blurb');
    const cardBounds = card.getBoundingClientRect();
    const textBounds = blurb.getBoundingClientRect();
    const text = document.createRange();
    text.selectNodeContents(blurb);
    const lines = [...text.getClientRects()];
    const fits = lines.length > 0
     && lines.every(line => line.bottom <= Math.min(textBounds.bottom, cardBounds.bottom) + 1);
    return fits ? [] : [card.querySelector('.ew-plate-name').textContent];
   }));
   assert.deepEqual(clippedDescriptions, [], 'Mobile descriptions fit in their cards without clipping');
  }
  const first = cabinet.first();
  const cover = first.locator('img');
  assert.ok(await cover.evaluate(async image => {
   await image.decode();
   return image.naturalWidth > 0 && getComputedStyle(image).objectFit === 'cover';
  }), `First preview loads in its frame at ${width}px`);
  if (width === 390 || width === 1440) {
   const action = await first.locator('.ew-plate-cta').evaluate(element => ({
    top: element.getBoundingClientRect().top,
    bottom: element.getBoundingClientRect().bottom,
    size: Number.parseFloat(getComputedStyle(element).fontSize),
   }));
   assert.ok(action.top >= 0 && action.bottom <= height, `First Open action fits in the initial ${width}px viewport`);
   assert.ok(action.size >= 14, `Open text is readable at ${width}px`);
  }
 }
 const experimentPreview = cabinet.locator('.ew-experiments-poster');
 assert.equal(await experimentPreview.getAttribute('src'), 'demos/exploded-views/thumbnail.webp');
 const theme = page.getByRole('button', {name: 'Switch colour theme'});
 assert.equal(await theme.evaluate(button => button.closest('header') !== null), true, 'Theme control stays inside the header');
 await theme.focus();
 await page.keyboard.press('Enter');
 assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
 for (const width of [390, 1440]) {
  await page.setViewportSize({width, height: 900});
  await auditLightTheme('homepage', width);
 }
 const experiment = page.getByRole('link', {name: 'Open Elusion Works experiments'});
 await experiment.focus();
 await Promise.all([page.waitForURL('https://ew.test/experiments/'), page.keyboard.press('Enter')]);
 await page.getByRole('heading', {name: 'Experiments in motion, data and storytelling.'}).waitFor();

 await page.setViewportSize({width: 390, height: 844});
 await page.goto('https://ew.test/demos/', {waitUntil: 'load'});
 assert.equal(
  await page.locator('link[href^="../styles/cabinet.css?"]').evaluate(link => link.href),
  cabinetStylesheet,
  'Demos and the homepage load the same cabinet stylesheet revision',
 );
 const golden = page.locator('.ew-demo-card img[src^="golden/"]');
 const cartridge = page.locator('.ew-demo-card img[src^="last-cartridge/"]');
 assert.equal(await golden.evaluate(image => getComputedStyle(image).objectPosition), '50% 30%');
 assert.equal(await cartridge.evaluate(image => getComputedStyle(image).objectPosition), '50% 12%');
 assert.equal(await golden.evaluate(image => getComputedStyle(image.closest('.ew-plate')).display), 'flex');
 for (const width of [390, 1440]) {
  await page.setViewportSize({width, height: 900});
  const card = page.locator('.ew-demos-grid .ew-demo-card').first();
  const bounds = await card.evaluate(element => ({
   cardTop: element.getBoundingClientRect().top,
   frameTop: element.querySelector('.ew-plate-frame').getBoundingClientRect().top,
   headingBottom: document.querySelector('#demo-index .ew-cabinet-head').getBoundingClientRect().bottom,
  }));
  assert.ok(bounds.frameTop >= bounds.cardTop && bounds.cardTop >= bounds.headingBottom,
   `The first demo preview stays in its card, below the heading at ${width}px`);
 }
 await page.setViewportSize({width: 768, height: 900});
 assert.equal(
  await page.locator('.ew-demos-grid').evaluate(grid => getComputedStyle(grid).gridAutoRows),
  '200px',
  'The homepage does not change Demos tablet row heights',
 );
 // The theme chosen on the homepage carries over to the shelf. Its card text sits on
 // gradients, which axe reports as "incomplete" rather than failing, so check the
 // colours against the darkest light surface as well.
 assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
 for (const width of [390, 1440]) {
  await page.setViewportSize({width, height: 900});
  await auditLightTheme('demos shelf', width);
  const faint = await page.evaluate(() => {
   const channels = colour => {
    const canvas = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
    canvas.fillStyle = colour;
    canvas.fillRect(0, 0, 1, 1);
    return [...canvas.getImageData(0, 0, 1, 1).data].slice(0, 3);
   };
   const luminance = colour => channels(colour)
    .map(v => v / 255).map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
   const surface = luminance(getComputedStyle(document.documentElement).getPropertyValue('--bg-2').trim());
   const selectors = '.ew-eyebrow, .ew-plate-kind, .ew-plate-family, .ew-plate-cta, .ew-footer-group p, .ew-footer-group a, .ew-footer-base a, .ew-footer-base span';
   const nodes = [...document.querySelectorAll(selectors)];
   if (nodes.length < 40) return [`only ${nodes.length} shelf text nodes found`];
   return [...new Set(nodes.flatMap(node => {
    const text = luminance(getComputedStyle(node).color);
    const ratio = (Math.max(text, surface) + 0.05) / (Math.min(text, surface) + 0.05);
    return ratio >= 4.5 ? [] : [`${node.className || node.tagName} ${ratio.toFixed(2)}:1`];
   }))];
  });
  assert.deepEqual(faint, [], `Small shelf text meets 4.5:1 in the light theme at ${width}px`);
 }
 await page.setViewportSize({width: 390, height: 844});

 await page.addInitScript(() => {
  Object.defineProperty(window, 'localStorage', {
   get() { throw new DOMException('Storage blocked for this check', 'SecurityError'); },
  });
 });
 await page.goto('https://ew.test/', {waitUntil: 'load'});
 await theme.focus();
 await page.keyboard.press('Enter');
 assert.equal(await page.locator('html').getAttribute('data-theme'), 'light', 'Theme works without browser storage');
} finally {await browser.close();}
