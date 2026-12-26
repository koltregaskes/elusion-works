// Records one USGS summary feed as a dated snapshot the static page can load.
//   node demos/hypocentre/tools/record-feed.mjs [all_day|all_week|all_month] [out.geojson]
// The feed is saved field for field. One top-level key is added, "recorded", saying when and from where it was taken.
import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkFeed } from './feed-check.mjs';

const name = process.argv[2] || 'all_day';
if (!/^all_(hour|day|week|month)$/.test(name)) { console.error('Unknown feed: ' + name); process.exit(2); }
const source = `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/${name}.geojson`;
const out = process.argv[3] || join(dirname(fileURLToPath(import.meta.url)), '..', 'data', 'recorded', name + '.geojson');
const res = await fetch(source, { signal: AbortSignal.timeout(60000) });
if (!res.ok) { console.error(`USGS answered ${res.status}; nothing written.`); process.exit(1); }
const doc = await res.json();
let report;
try { report = checkFeed(doc, { minEvents: 20, maxAgeHours: 6 }); } catch (e) { console.error(e.message + '; nothing written.'); process.exit(1); }
const stamped = { recorded: { at: new Date().toISOString(), source, credit: 'U.S. Geological Survey Earthquake Hazards Program' }, ...doc };
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify(stamped));
console.log(`Recorded ${report.events} events (${report.withDepth} with depth), feed generated ${report.generated} -> ${out}`);
