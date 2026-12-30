# Asset and data ledger

Everything in this demo that was not written for it, with its source and licence.

| Item | Used for | Source | Licence |
| --- | --- | --- | --- |
| Natural Earth 1:50m land and lakes, 1:10m bathymetry | `data/earth.webp` (coast distance field, lakes) and `data/ocean.webp` (ocean depth) and coast lines in `data/lines.bin` | naturalearthdata.com, via github.com/nvkelso/natural-earth-vector | Public domain |
| PB2002 plate boundary steps | Plate boundaries in `data/lines.bin`, and the direction of each section cut | Bird, P. (2003), An updated digital model of plate boundaries, Geochemistry Geophysics Geosystems 4(3), 1027. GeoJSON conversion by Hugo Ahlenius, Nordpil, github.com/fraxen/tectonicplates | Open Data Commons Attribution 1.0; credit to Hugo Ahlenius, Nordpil and Peter Bird |
| Geist, Geist Mono (variable, Latin subset) | Interface text and numerals | Vercel, served copy from Google Fonts | SIL Open Font License 1.1 |
| Instrument Serif Italic (Latin subset) | Wordmark | Instrument, served copy from Google Fonts | SIL Open Font License 1.1 |
| USGS past-day earthquake feed, recorded 23 December 2026 (239 events) | `data/recorded/all_day.geojson`, the catalogue the page shows | earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson | US Government work, public domain; credit to the U.S. Geological Survey, shown on the page |
| USGS earthquake GeoJSON feed format | Schema of the catalogue | earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php | US Government work, public domain; credit USGS when real data is shown |

Made for this demo:

- `data/fixture/all_day.geojson` : synthetic events from `tools/make-fixture.mjs`. Place names are ordinary
  geographic names; the events are invented.
- All shaders, the noise texture (generated at start-up), layout, styles and code.

## A published model, used as figures

- **Wave speeds inside the Earth:** the Preliminary Reference Earth Model (PREM). A. M. Dziewonski and D. L. Anderson,
  1981, *Physics of the Earth and Planetary Interiors* 25, 297 to 356. The model's polynomial coefficients for P and
  S speed in each layer are typed into `src/rays.js`; they are published scientific figures, and the paper is named
  on the page. The ray tracing that uses them is this lane's own code. The travel times it gives are checked in
  `tools/test-rays.mjs` against rounded figures from the iasp91 tables (B. L. N. Kennett and E. R. Engdahl, 1991,
  *Geophysical Journal International* 105, 429 to 465).

Not used: any globe texture, icon set or artwork from another product.

The USGS, plate boundary, Natural Earth and PREM credits are shown on the page, in the last line of the table panel.
