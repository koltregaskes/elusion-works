import {chromium} from '@playwright/test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {readFile} from 'node:fs/promises';
const root=path.resolve('_site');
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||'msedge'});
try {
 const page=await browser.newPage({reducedMotion: 'reduce'});
 await page.route('**/*',async route=>{
  const u=new URL(route.request().url());
  if(u.hostname!=='ew.test')return route.abort();
  const file=path.resolve(root,'.'+(u.pathname==='/'?'/index.html':u.pathname));
  if(!file.startsWith(root+path.sep))return route.abort();
  try {await route.fulfill({path:file});}catch{await route.fulfill({status:404,body:''});}
 });
 await page.goto('https://ew.test/',{waitUntil:'load',timeout:20000});
 const feed = JSON.parse(await readFile(path.join(root, 'data/studio-activity.json'), 'utf8'));
 const section = page.getByRole('region', {name: 'Recent studio activity'});
 assert.equal(await section.locator('time').first().getAttribute('datetime'), feed.latestActivity);
 assert.equal(await section.getByRole('link', {name: 'RSS feed'}).getAttribute('href'), '/feed.xml');
 await section.getByText('More studio activity', {exact: true}).click();
 const links = await section.locator('li a').evaluateAll(nodes => nodes.map(link => link.href));
 assert.deepEqual(links, feed.items.map(row => row.href));
 console.log('Rendered studio activity links, date and archive controls agree with the published feed.');

 const cabinet = page.locator('.ew-cabinet-grid .ew-plate');
 assert.equal(await cabinet.count(), 13);
 for (const width of [390, 768, 1440]) {
  await page.setViewportSize({width, height: 900});
  const overlaps = await cabinet.evaluateAll(cards => cards.flatMap(card => {
   const frame = card.querySelector('.ew-plate-frame').getBoundingClientRect();
   const copy = card.querySelector('.ew-plate-meta').getBoundingClientRect();
   return frame.bottom > copy.top + 1 ? [card.querySelector('.ew-plate-name').textContent] : [];
  }));
  assert.deepEqual(overlaps, [], `Card media overlaps text at ${width}px`);
 }
 const posterFit = await cabinet.locator('.ew-experiments-poster').evaluate(image => getComputedStyle(image).objectFit);
 assert.equal(posterFit, 'contain', 'Interactive Experiments shows the whole artwork');
} finally {await browser.close();}
