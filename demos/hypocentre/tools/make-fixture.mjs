// Generates a synthetic earthquake catalogue in the exact schema of the USGS GeoJSON summary feeds.
// It is a FIXTURE for development and tests: none of these events happened. Locations follow real
// plate boundaries (data/lines.bin) and slabs deepen away from the trench so the 3D view can be judged.
//   node tools/make-fixture.mjs [count=215] [seed=20261223] [name=all_day]
import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const COUNT = +(process.argv[2] ?? 215), SEED = +(process.argv[3] ?? 20261223), NAME = process.argv[4] ?? 'all_day';
const GENERATED = Date.UTC(2026, 11, 23, 12, 0, 0);
const SPAN = NAME.includes('month') ? 30 * 864e5 : NAME.includes('week') ? 7 * 864e5 : 864e5;

let s = SEED >>> 0;
const rnd = () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const gauss = () => Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd());
const pick = a => a[Math.floor(rnd() * a.length)];
const R = 6371, rad = Math.PI / 180;

function dest(lon, lat, bearing, km) {
  const d = km / R, b = bearing * rad, p1 = lat * rad, l1 = lon * rad;
  const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(b));
  const l2 = l1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
  return [((l2 / rad + 540) % 360) - 180, p2 / rad];
}
function bearing(lon1, lat1, lon2, lat2) {
  const p1 = lat1 * rad, p2 = lat2 * rad, dl = (lon2 - lon1) * rad;
  return (Math.atan2(Math.sin(dl) * Math.cos(p2), Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl)) / rad + 360) % 360;
}
function distKm(lon1, lat1, lon2, lat2) {
  const a = Math.sin((lat2 - lat1) * rad / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin((lon2 - lon1) * rad / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

// Plate boundary segments from the baked lines file.
const buf = readFileSync(join(here, '..', 'data', 'lines.bin'));
const n = buf.readUInt32LE(4); let o = 8 + n * 4; const segs = { 1: [], 2: [], 3: [], 4: [] };
for (let i = 0; i < n; i++) {
  const kind = buf.readUInt8(8 + i * 4), dip = buf.readInt8(9 + i * 4), cnt = buf.readUInt16LE(10 + i * 4);
  for (let k = 0; k < cnt; k++, o += 4) {
    if (kind === 0 || k === cnt - 1) continue;
    const a = [buf.readInt16LE(o) / 32767 * 180, buf.readInt16LE(o + 2) / 32767 * 180];
    const b = [buf.readInt16LE(o + 4) / 32767 * 180, buf.readInt16LE(o + 6) / 32767 * 180];
    segs[kind].push({ a, b, dip, len: distKm(...a, ...b) });
  }
}
const weighted = list => { const total = list.reduce((t, x) => t + x.len, 0); return () => { let r = rnd() * total; for (const x of list) if ((r -= x.len) <= 0) return x; return list.at(-1); }; };
const pickSub = weighted(segs[1]), pickRidge = weighted(segs[2]), pickTransform = weighted(segs[3]), pickOther = weighted(segs[4]);

// Slabs known to reach the transition zone, as rough boxes [lonMin, lonMax, latMin, latMax, deepest km].
const DEEP = [[-180, -172, -36, -14, 680], [172, 180, -40, -14, 680], [176, 180, -24, -14, 680], [120, 150, 10, 56, 640], [135, 160, 40, 58, 620], [-76, -60, -34, -8, 640], [100, 132, -11, -4, 660], [150, 172, -24, -3, 400], [118, 128, 0, 12, 620]];
const maxDepth = (lon, lat) => { for (const [a, b, c, d, z] of DEEP) if (lon >= a && lon <= b && lat >= c && lat <= d) return z; return 120 + rnd() * 130; };

// A small gazetteer for place strings, in the style of the feed. Coordinates are approximate.
const PLACES = `Nuku'alofa, Tonga|-175.2|-21.1;Neiafu, Tonga|-174|-18.65;Suva, Fiji|178.4|-18.1;Levuka, Fiji|178.8|-17.7;Hihifo, Tonga|-173.8|-15.9;Raoul Island, New Zealand|-177.9|-29.3;Whakatane, New Zealand|177|-37.95;Gisborne, New Zealand|178|-38.66;Port-Vila, Vanuatu|168.3|-17.7;Luganville, Vanuatu|167.2|-15.5;Kirakira, Solomon Islands|161.9|-10.45;Honiara, Solomon Islands|159.95|-9.43;Kokopo, Papua New Guinea|152.3|-4.35;Lae, Papua New Guinea|147|-6.7;Madang, Papua New Guinea|145.8|-5.2;Tual, Indonesia|132.75|-5.63;Saumlaki, Indonesia|131.3|-7.97;Bima, Indonesia|118.7|-8.46;Pelabuhanratu, Indonesia|106.5|-7;Bengkulu, Indonesia|102.3|-3.8;Sinabang, Indonesia|96.4|2.48;Ternate, Indonesia|127.4|0.8;Bitung, Indonesia|125.2|1.44;Davao, Philippines|125.6|7.07;Sarangani, Philippines|125.46|5.4;Hualien City, Taiwan|121.6|23.98;Naze, Japan|129.5|28.37;Hachijo-jima, Japan|139.8|33.1;Chichi-shima, Japan|142.2|27.1;Ofunato, Japan|141.7|39.07;Kushiro, Japan|144.4|42.98;Nemuro, Japan|145.6|43.33;Severo-Kuril'sk, Russia|156.1|50.68;Kuril'sk, Russia|147.9|45.23;Petropavlovsk-Kamchatsky, Russia|158.65|53.02;Ust'-Kamchatsk Staryy, Russia|162.5|56.2;Saipan, Northern Mariana Islands|145.75|15.2;Yigo Village, Guam|144.9|13.54;Fais, Micronesia|140.5|9.76;Attu Station, Alaska|173.2|52.9;Adak, Alaska|-176.6|51.88;Atka, Alaska|-174.2|52.2;Nikolski, Alaska|-168.9|52.94;Sand Point, Alaska|-160.5|55.34;Chignik, Alaska|-158.4|56.3;Kodiak, Alaska|-152.4|57.79;Anchorage, Alaska|-149.9|61.22;Port Alice, Canada|-127.5|50.4;Ferndale, CA|-124.3|40.58;Puerto Madero, Mexico|-92.4|14.72;Acapulco, Mexico|-99.9|16.86;La Libertad, El Salvador|-89.3|13.49;Masachapa, Nicaragua|-86.5|11.79;David, Panama|-82.4|8.43;Esmeraldas, Ecuador|-79.65|0.96;Puerto Lopez, Ecuador|-80.8|-1.56;Chimbote, Peru|-78.6|-9.08;Camana, Peru|-72.7|-16.62;Iquique, Chile|-70.15|-20.21;San Pedro de Atacama, Chile|-68.2|-22.91;Coquimbo, Chile|-71.3|-29.95;Constitucion, Chile|-72.4|-35.33;Lebu, Chile|-73.65|-37.61;San Antonio de los Cobres, Argentina|-66.3|-24.2;Abra Pampa, Argentina|-65.7|-22.72;Tarauaca, Brazil|-70.8|-8.16;Bouvet Island, Bouvet Island|3.4|-54.4;Visokoi Island, South Georgia|-27.15|-56.7;Bristol Island, South Sandwich Islands|-26.6|-59;Edinburgh of the Seven Seas, Saint Helena|-12.3|-37.07;Ascension Island|-14.4|-7.95;Praia da Vitoria, Portugal|-27.07|38.73;Olonkinbyen, Svalbard and Jan Mayen|-8.7|70.92;Akureyri, Iceland|-18.1|65.68;Reykjanes Ridge|-31|57;Easter Island, Chile|-109.4|-27.1;Pitcairn Islands|-130.1|-25.07;Macquarie Island, Australia|158.9|-54.6;Mawson Peak, Heard Island|73.5|-53.1;Port Mathurin, Mauritius|63.4|-19.68;Diego Garcia|72.4|-7.3;Al Ghaydah, Yemen|52.2|16.2;Lithakia, Greece|20.8|37.72;Karpathos, Greece|27.2|35.5;Kahramanmaras, Turkey|36.9|37.58;Dushanbe, Tajikistan|68.8|38.56;Jurm, Afghanistan|70.8|36.86;Kathmandu, Nepal|85.3|27.7;Mawlaik, Myanmar|94.4|23.63;Port Blair, India|92.7|11.67;Xizang, China|88|31;Southern Xinjiang, China|78|40;Ridgecrest, CA|-117.67|35.62;The Geysers, CA|-122.76|38.78;Anza, CA|-116.67|33.56;Pahala, Hawaii|-155.48|19.2;Volcano, Hawaii|-155.25|19.43;Guanica, Puerto Rico|-66.9|17.97;Mentone, Texas|-103.6|31.7;Prague, Oklahoma|-96.7|35.49;Mina, Nevada|-118.1|38.39;West Yellowstone, Montana|-111.1|44.66;Skwentna, Alaska|-151.4|61.96;Cantwell, Alaska|-148.9|63.39;Susitna, Alaska|-150.5|61.54`.split(';').map(x => { const [name, lon, lat] = x.split('|'); return { name, lon: +lon, lat: +lat }; });
const COMPASS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
function placeFor(lon, lat) {
  let best = null, bd = Infinity;
  for (const p of PLACES) { const d = distKm(lon, lat, p.lon, p.lat); if (d < bd) { bd = d; best = p; } }
  if (bd > 900) return lat < -45 ? 'Southern Ocean ridge' : Math.abs(lon) > 100 && Math.abs(lat) < 45 ? 'central Pacific rise' : 'mid-ocean ridge';
  const b = bearing(best.lon, best.lat, lon, lat);
  return `${Math.max(1, Math.round(bd))} km ${COMPASS[Math.round(b / 22.5) % 16]} of ${best.name}`;
}

// Regional networks that report small events: [net, lon, lat, spread km, depth mean, depth spread, share].
const REGIONAL = [['ci', -117.67, 35.62, 60, 7, 4, 10], ['ci', -116.67, 33.56, 50, 9, 5, 9], ['nc', -122.76, 38.78, 6, 2.2, 1.2, 14], ['nc', -121.5, 36.8, 70, 7, 3, 6], ['hv', -155.4, 19.3, 25, 20, 14, 9], ['hv', -155.27, 19.41, 4, 0.6, 1.4, 5], ['ak', -150.6, 61.7, 180, 55, 35, 16], ['ak', -152.5, 59.5, 200, 80, 40, 6], ['pr', -66.9, 17.95, 40, 11, 6, 6], ['tx', -103.7, 31.65, 45, 6, 2.5, 7], ['ok', -97.2, 35.8, 90, 6, 2, 3], ['nn', -118.1, 38.4, 80, 8, 4, 5], ['uu', -111.1, 44.7, 35, 7, 4, 3], ['mb', -112.5, 46.9, 60, 10, 5, 1]];
const pickRegional = (() => { const total = REGIONAL.reduce((t, x) => t + x[6], 0); return () => { let r = rnd() * total; for (const x of REGIONAL) if ((r -= x[6]) <= 0) return x; return REGIONAL[0]; }; })();

const features = [];
for (let i = 0; i < COUNT; i++) {
  let lon, lat, depth, mag, net, magType, type = 'earthquake', status = 'reviewed';
  const u = rnd();
  if (u < 0.62) {
    const [nt, cl, ca, spread, dm, ds] = pickRegional();
    [lon, lat] = dest(cl, ca, rnd() * 360, Math.abs(gauss()) * spread);
    depth = dm + gauss() * ds; if (nt !== 'hv' && nt !== 'nc') depth = Math.max(0.1, depth);
    depth = Math.max(-2.5, depth);
    mag = 0.2 - Math.log10(1 - rnd()) / 0.95; net = nt; magType = mag < 2.5 ? pick(['ml', 'md', 'ml']) : 'ml';
    if (nt === 'ak') mag += 0.6;
    status = rnd() < 0.45 ? 'automatic' : 'reviewed';
    if (rnd() < 0.02) { type = 'quarry blast'; depth = 0; }
  } else {
    net = 'us'; mag = 4.0 - Math.log10(1 - rnd()) / 1.0; magType = mag >= 5.5 ? 'mww' : 'mb';
    const v = rnd();
    if (v < 0.72) {
      const g = pickSub(), t = rnd(), base = [g.a[0] + (g.b[0] - g.a[0]) * t, g.a[1] + (g.b[1] - g.a[1]) * t];
      const strike = bearing(...g.a, ...g.b), zmax = maxDepth(...base);
      // Down-dip distance: mostly near the trench, a tail that follows the slab into the mantle.
      const h = rnd() < 0.55 ? Math.abs(gauss()) * 70 : rnd() * (zmax > 400 ? 720 : 330);
      const slab = Math.min(zmax, 12 + 0.22 * h + 0.0011 * h * h);
      depth = h < 60 && rnd() < 0.3 ? 10 : Math.max(5, slab + gauss() * (8 + slab * 0.03));
      [lon, lat] = dest(...base, strike + 90 * g.dip, h + gauss() * 12);
    } else {
      const g = v < 0.84 ? pickRidge() : v < 0.93 ? pickTransform() : pickOther(), t = rnd();
      [lon, lat] = dest(g.a[0] + (g.b[0] - g.a[0]) * t, g.a[1] + (g.b[1] - g.a[1]) * t, rnd() * 360, Math.abs(gauss()) * 18);
      depth = rnd() < 0.7 ? 10 : Math.max(3, 14 + gauss() * 7);
    }
  }
  mag = Math.round(Math.min(7.4, mag) * 100) / 100;
  depth = depth === 10 || depth === 0 ? depth : Math.round(depth * (net === 'us' ? 1000 : 100)) / (net === 'us' ? 1000 : 100);
  const time = GENERATED - Math.floor(rnd() * SPAN), code = (net === 'us' ? '7000' : '') + 'fx' + String(i).padStart(5, '0');
  const id = net + code, place = placeFor(lon, lat), sig = Math.round(mag * mag * 100 / 6.5);
  const felt = mag > 3.4 && rnd() < 0.35 ? Math.ceil(rnd() * mag * mag * 3) : null;
  features.push({ type: 'Feature', properties: {
    mag, place, time, updated: time + Math.floor(rnd() * 36e5) + 6e4, tz: null,
    url: `https://earthquake.usgs.gov/earthquakes/eventpage/${id}`,
    detail: `https://earthquake.usgs.gov/earthquakes/feed/v1.0/detail/${id}.geojson`,
    felt, cdi: felt ? Math.round((1.5 + rnd() * mag * 0.6) * 10) / 10 : null, mmi: mag >= 5.2 ? Math.round((2 + rnd() * (mag - 3)) * 1000) / 1000 : null,
    alert: mag >= 5.8 ? 'green' : null, status, tsunami: mag >= 6.6 && depth < 70 ? 1 : 0, sig, net, code,
    ids: `,${id},`, sources: `,${net},`, types: net === 'us' ? ',origin,phase-data,' : ',nearby-cities,origin,phase-data,scitech-link,',
    nst: Math.round(8 + rnd() * (net === 'us' ? 140 : 50)), dmin: Math.round((net === 'us' ? 0.4 + rnd() * 6 : rnd() * 0.3) * 10000) / 10000,
    rms: Math.round((net === 'us' ? 0.4 + rnd() * 0.8 : 0.02 + rnd() * 0.3) * 100) / 100, gap: Math.round(25 + rnd() * 190),
    magType, type, title: `M ${mag.toFixed(1)} - ${place}`,
  }, geometry: { type: 'Point', coordinates: [Math.round(lon * 10000) / 10000, Math.round(lat * 10000) / 10000, depth] }, id });
}
features.sort((a, b) => b.properties.time - a.properties.time);
const c = features.map(f => f.geometry.coordinates), mm = k => [Math.min(...c.map(x => x[k])), Math.max(...c.map(x => x[k]))];
const doc = { type: 'FeatureCollection', metadata: { generated: GENERATED, url: `fixture://hypocentre/${NAME}.geojson`, title: 'FIXTURE: synthetic events in the USGS summary feed schema. Not real earthquakes.', status: 200, api: '1.14.1', count: features.length }, features, bbox: [mm(0)[0], mm(1)[0], mm(2)[0], mm(0)[1], mm(1)[1], mm(2)[1]] };
writeFileSync(join(here, '..', 'data', 'fixture', NAME + '.geojson'), JSON.stringify(doc));
const deep = features.filter(f => f.geometry.coordinates[2] > 300).length, ten = features.filter(f => f.geometry.coordinates[2] === 10).length;
console.log(`${NAME}: ${features.length} events, ${deep} deeper than 300 km, ${ten} at the 10 km default, bbox depth ${doc.bbox[2]} to ${doc.bbox[5]} km`);
