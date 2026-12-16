# Elusion Works

Elusion Works is the public showcase site for the websites, tools, and future games being built by Kol Tregaskes.

## What This Repo Contains

- A fast static showcase site for `Elusion Works`
- Structured listing data for the websites, tools, and games featured on the homepage
- A public showcase layer for experiments, curation formats, and design notes
- Brand and showcase assets for favicons, social previews, and section artwork
- Light documentation for setup, architecture, and brand direction
- A GitHub Pages workflow for deployment

## Local Structure

- `index.html` - single-page site shell
- `styles.css` - visual system and layout styling
- `showcase-pages.css` - shared styling for the public showcase sub-pages
- `app.js` - data-driven rendering for the three homepage sections
- `data/estate.js` - structured entries for websites, tools, and games
- `experiments/` - design-led microsite launch set
- `demos/` - public demo index and individual prototype mini-sites
- `creative-radar/` - permission-first curation format
- `remix-relay/` - tiny daily remix-chain prototype
- `design-notes/` - public case-study and reference layer
- `assets/` - favicon, mark, social preview, and showcase assets
- `docs/` - brand guidance and site architecture notes
- `.local/` - local-only previews, screenshots, and experiments that never ship

## Public vs Local-Only

- `data/estate.js` is the only public data source for homepage listings.
- Internal review feeds, dashboards, scratch files, and temporary verification artefacts should stay in `.local/`.
- The GitHub Pages workflow copies only the public site bundle so local operational files do not leak into deployment.

## Local Preview

Because this is a static site, any simple local web server will work.

Example with Python:

```powershell
python -m http.server 8123
```

Then open `http://localhost:8123`.

## Deployment

This repo is set up for GitHub Pages using the workflow in `.github/workflows/pages.yml`.

The workflow publishes only the public site files, not the repo docs or local-only workspace artefacts.

The repo also includes a scheduled browser-based health check in `.github/workflows/site-health.yml`.
The current cadence is twice daily in UTC:

- `07:00 UTC` scheduled refresh deploy
- `07:15 UTC` live browser health check
- `19:00 UTC` scheduled refresh deploy
- `19:15 UTC` live browser health check

## Security

- Public reporting guidance lives in `SECURITY.md`.
- The site publishes `security.txt` at `/security.txt`.

## Brand Direction

The current recommended structure is:

- `Elusion Works` as the public umbrella label for the portfolio
- `Elusion` only as internal shorthand for the underlying brand idea, not as the standalone public label
- distinctive product names only where a property has earned its own identity
- experiments, curation formats, and small social toys should launch inside Elusion Works before they earn their own domains or brands

See [docs/brand-architecture.md](docs/brand-architecture.md) for the current naming model.

## Launch checks

`npm ci --ignore-scripts` installs the pinned test tools. `npm run build` uses the
same allowlisted assembly as Pages; it generates the sitemap, complete route
metadata and RSS in `_site/`, never in tracked source. Previous local output is
retained under ignored `.local/`. The source `scripts/` and demo build tools are
not published.

`npm run test:links -- --external` checks every built HTML destination and asset.
Only confirmed HTTP 404/410 results fail the crawl. Rate limits, bot denials and
network failures are explicitly unverified warnings, not proof that a URL works.
Preconnect/DNS hints are not navigable links.

`npm run test:launch -- --width=320` and `--width=1280` check **every** built HTML
page, including pages marked noindex, for serious/critical WCAG A/AA axe findings
and horizontal overflow. CI splits each width into four shards and preserves
JSON diagnostics. Requests are fulfilled from the actual bundle using an HTTPS
test origin; outside requests are blocked and no server or port is started.
This deterministic fallback-font/offline pass complements final deployed,
keyboard, screen-reader and real-GPU acceptance; it does not prove external API
availability or content rendered only by third-party scripts.

The browser gate uses Windfield's supported `?q=low` render setting to keep
software-rendered CI within its five-minute limit. The viewport remains 320px
or 1280px; every route, control and axe rule stays in scope. Default/high-quality
render performance remains a real-GPU acceptance check. Reports record this
render profile and save each completed route before closing its page, so a
cancelled run retains partial coverage and findings rather than an empty artifact.

## Public contact destination

`site.config.json` contains the single `contactUrl` value used to build the site
contact links and both `/security.txt` and `/.well-known/security.txt`. It is
`mailto:contact@elusionworks.com`, the public contact address Kol chose for every
website on 18 Nov 2026.
The source configuration and validation scripts are not published. Fictional
forms inside demos are separate from this real site contact route.

Launch CI checks every built HTML route, including demos, at 320, 390 and 1280px. A final artifact coverage gate rejects missing, duplicate, failed or timed-out results. PLAYWRIGHT_CHANNEL selects an installed browser for local checks. Software-rendered q=low Windfield acceptance is layout/accessibility evidence, not real-GPU acceptance.

Three React demos are audited after their real mount appears, using pinned local fixtures for the already referenced runtime versions. This exposes actual controls instead of an empty shell when external requests are blocked. Every route also receives a basic keyboard-Tab visible-focus smoke check; manual screen-reader and interaction acceptance remain open.
The demo CSP build requires npm ci --ignore-scripts before python scripts/build-site.py, with Node 24+ and Python 3. Browser JSX compilation is replaced only in the assembled artifact; source recipes remain unchanged. CSP/runtime CI uses installed Edge on Windows and does not download browsers.
Studio pulse rows show original editorial dates and explicitly label updates older than 30 days as an editorial archive. Invalid/future dates are unverified; deploying the site does not refresh these dates. Archive ticker dots do not pulse. This does not prove the separate Orbit Census acquisition or seven-day delivery window.
The Pages workflow blocks publication when Orbit Census acquisition fails, produces fewer than 2000 objects, or has a failed/empty GP group or SATCAT census. The previous Pages deployment stays live. The separate health job reports the combined fetch and validation outcome, including a failed build, and skips cancelled builds. This uses the existing Actions failure signal; source timestamps, destination readback and real notification delivery still need operational rehearsal.
Publication also requires every compact row to match the 19-field schema, with a unique positive NORAD identifier, recognised type/group, parseable UTC epoch and finite orbital elements in range. No malformed-row tolerance is allowed. Mean motion must be above zero and at most 20 rev/day, eccentricity in [0,1), inclination in [0,180] and cyclic angles in [0,360); drag and derivatives may be signed but must be finite. The builder rejects missing/non-finite numeric GP elements before its numeric defaults can hide them. SATCAT must contain the census columns, positive numeric catalogue identifiers and recognised types. Header-only/error responses cannot claim success. The on-orbit census must reach 10,000, with non-negative type counts summing to the total: a conservative floor below the roughly 19,000 tracked objects documented in `demos/orbit-census/DESIGN.md` and the wider population of tens of thousands described in the demo. This is a gross truncation check, not a live population measurement. Run the offline acquisition regressions with `node --test scripts/catalogue-validation.test.mjs scripts/catalogue-source.test.mjs`.
Orbit Census catalogue provenance distinguishes successful SATCAT enrichment from GP-only fallback. A missing or empty SATCAT map sets satcat:false and explicitly labels types as inferred from names. This does not prove successful acquisition or imply SATCAT ran merely because Pages deployed.
External link checks validate each redirect hop before requesting it: HTTPS only, no embedded credentials, bounded hops and no loops. Confirmed 404/410 and unsafe redirects fail; access blocks and network failures remain explicitly unverified.
Built SEO additionally binds JSON-LD to the current page URL and RSS links/dates to their original editorial source rows. Mutation tests reject unrelated schema graphs and fabricated RSS freshness without changing source dates.

## Sitemap dates and optional analytics

Update the affected `<lastmod>` entries in the tracked `sitemap.xml` when a page
changes materially. Use its content revision date in YYYY-MM-DD format. The
build checks the dates and matches the entries to the published routes.

To enable cookieless page-view counts on the main studio pages, register or
confirm the studio’s GoatCounter site and set `goatcounterSite` in
`site.config.json` to its public site code. Use aggregate reporting and leave
individual page-view storage disabled. The build adds the counter, scoped CSP
directives and privacy disclosure together. An empty code keeps analytics off.

## Studio activity

Update `data/studio-activity.json` with selected public changes when they merge.
Use the pull request permalink and its actual `mergedAt` timestamp. Keep one
recent, relevant change per project and use a factual description. The build
sorts the records and publishes the homepage list, RSS and a JSON timestamp
for freshness checks. The original studio notes remain in the RSS archive.
On Windows, install `tzdata==2026.6` with Python to render UK calendar dates.
