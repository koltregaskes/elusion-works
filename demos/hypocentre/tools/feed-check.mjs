// One gate for earthquake catalogues, used when a feed is recorded by hand and by the scheduled snapshot job.
// Throws with a plain reason if the document is not a usable USGS GeoJSON summary feed.
export function checkFeed(doc, { minEvents = 1, maxAgeHours = Infinity, now = Date.now() } = {}) {
  const fail = why => { throw new Error(`Feed rejected: ${why}`); };
  if (!doc || doc.type !== 'FeatureCollection' || !Array.isArray(doc.features)) fail('not a GeoJSON FeatureCollection');
  const m = doc.metadata;
  if (!m || !Number.isFinite(m.generated) || typeof m.title !== 'string') fail('metadata.generated or metadata.title is missing');
  if (m.status !== 200) fail(`upstream status ${m.status}`);
  if (m.count !== doc.features.length) fail(`metadata.count ${m.count} does not match ${doc.features.length} features`);
  if (doc.features.length < minEvents) fail(`only ${doc.features.length} events`);
  if ((now - m.generated) / 36e5 > maxAgeHours) fail(`generated ${new Date(m.generated).toISOString()}, older than ${maxAgeHours} h`);
  let withDepth = 0;
  for (const f of doc.features) {
    const c = f?.geometry?.coordinates, p = f?.properties;
    if (f?.type !== 'Feature' || typeof f.id !== 'string' || !p || !Number.isFinite(p.time)) fail(`malformed feature ${f?.id ?? '(no id)'}`);
    if (Array.isArray(c) && Number.isFinite(c[0]) && Number.isFinite(c[1]) && Math.abs(c[0]) <= 180 && Math.abs(c[1]) <= 90 && Number.isFinite(c[2]) && c[2] > -20 && c[2] < 800) withDepth++;
  }
  if (withDepth < doc.features.length * 0.9) fail(`only ${withDepth} of ${doc.features.length} events have a usable position and depth`);
  return { events: doc.features.length, withDepth, generated: new Date(m.generated).toISOString() };
}
