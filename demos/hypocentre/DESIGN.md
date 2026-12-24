# Hypocentre

A seismologist's desk. A dense, keyboard-first table of earthquakes sits beside a cutaway Earth. Send a row to its
depth and that same table row, still a live HTML element, travels to the event's true position inside the planet,
where rock in front of it hides it. It can still be clicked, focused, tabbed to and found with the browser's
find-in-page.

Status: work in progress on a branch. Nothing here is live. The page shows a recorded snapshot of real data, not a
live feed (see Data).

## Why this concept and not another

The strongest alternative considered was a time-first instrument: a scrubbable seismogram wall where a day of
waveforms is the interface and the globe is secondary. It would show motion and teach more about how events are
detected, but it needs waveform archives that cannot be served from a static site without third-party requests,
and a list beside a chart is a familiar pattern that needs no new browser capability. The depth desk wins because
depth is the dimension every flat earthquake map throws away, the open feed already carries it for every event,
and putting the live table row itself at that depth is something a page could not do before HTML-in-Canvas.

## What is being claimed, and how it is checked

| Claim | Check |
| --- | --- |
| The card in the scene is the table row itself, not a copy | `tools/test-signature.mjs`: tags the row element, sends it to depth, and finds the same tagged element under the card by hit test |
| It is drawn by WebGL, not floated above it | Same test: the element is inside the `<canvas>` and carries `drawable`; the pixels at the card change when it is recalled; disabling the WebGL draw makes that check fail |
| It takes a real click, focus and the keyboard | Same test: a real mouse click focuses it; Escape returns it to its row |
| Browser find reaches it | Same test, through `window.find`, which uses the browser's find machinery. Ctrl+F itself cannot be driven in a headless browser |
| Without HTML-in-Canvas every function still works | The same assertions run again with `?hic=0`, where the row is an ordinary element placed over the scene |
| A phone can do it without a hidden gesture | Same test, with real taps: one tap selects, a tap on the selected row sends it, a tap on its card brings it back; the footer says so |
| The wave replay shows S waves stopping at the liquid core | `tools/test-waves.mjs`: counts, from a screenshot at several moments, the S-coloured pixels on the lit face. None may lie inside the outer core, while S must be seen in the mantle and P inside the core. With the rule removed the check fails in every view |
| The card is at the event's true depth | Same test: the card's leader ends within 1.5 px of the projected hypocentre at 1x and 2x pixel density, and that point lies at radius 1 - depth / 6371 |

Run everything from the repository root:

```
node demos/hypocentre/tools/test-signature.mjs      # 248 checks: 2 modes x 3 viewports
node demos/hypocentre/tools/test-waves.mjs          # 86 checks: the wave replay by key, button and tap; stills with reduced motion; S never inside the liquid core
node demos/hypocentre/tools/lint-craft.mjs          # 21 static craft rules
node demos/hypocentre/tools/capture.mjs             # stills and H.264 recordings at 1440 and 390 wide, both modes
node demos/hypocentre/tools/measure-load.mjs        # download size, LCP and CLS on a throttled phone profile
node demos/hypocentre/tools/measure-inp.mjs         # interaction latency at 4x and 1x CPU, split into script and paint
node demos/hypocentre/tools/measure-renderer-floor.mjs  # what an empty WebGL frame costs per key press on this machine
node demos/hypocentre/tools/evidence.mjs                # every still and recording from one commit, into evidence/<date>/hypocentre/<commit>/, the commit in every file name; refuses a changed tree
node demos/hypocentre/tools/capture-keyboard.mjs        # keyboard-only recorded journey, wave replay included; each stage asserted, no pointer
node demos/hypocentre/tools/measure-frames.mjs      # frame times while turning and zooming
node demos/hypocentre/tools/measure-contrast.mjs    # text contrast over the lightest background behind the panel
```

## How it is made

- **HTML-in-Canvas.** The canvas is declared `content="drawable"`; the table is a child of the canvas with the
  `drawable` attribute. On each `paint` event the changed elements are copied into textures with
  `gl.texElementSubImage2D` and drawn as quads. `canvas.updateElementGeometry` tells the browser where each
  element ended up, so hit testing, focus rings, selection and find-in-page follow the drawing.
- **Sending a row to depth.** The row gains its own `drawable` attribute. The browser then leaves it out of the
  table's picture, a placeholder keeps its slot, and the row is drawn on its own quad at the hypocentre.
  It never leaves the table in the DOM, so order, roving tabindex and screen reader structure do not change.
- **Fallback.** Where the feature is missing (or with `?hic=0`) the table is an ordinary fixed panel and a row
  sent to depth is `position: fixed` and moved with a transform. One function decides occlusion in both modes
  (`src/solid.js`, the same rule in GLSL and in JavaScript). In the fallback a card behind rock dims as a whole;
  with HTML-in-Canvas it is hidden pixel by pixel.
- **The Earth.** No 3D library. One fullscreen fragment shader ray-casts a unit sphere with a quadrant removed and
  shades surface, section faces and layer boundaries. Coasts and plate boundaries are instanced great-circle
  segments. Events are instanced discs: a ring on the surface at the epicentre, a stalk straight down, and a
  filled dot at depth.
- **Selecting an event turns the Earth** so the event lies on the section face, cut across the nearest
  subduction trench where there is one, so a dipping slab reads as a line of deepening events.
- **Only rows near the view are drawable.** The cost of a paint grows with the number of drawable elements, so
  rows outside the visible range (plus four either side) are ordinary children of the table. A row that is not
  drawable is hidden inside the table's own picture; otherwise it would be painted twice, once by the table and
  once by its own quad. A test counts text bands in the drawn table at five scroll positions to hold that.
- **Edges.** Where a hard edge crosses a pixel (the limb, the cut rim, a join between two faces) the shader takes
  four more samples inside that pixel. Screen-space widths are measured once per pixel and reused; derivatives
  taken inside a branch gave broken lines.
- **Cards.** A card sits to the side of its hypocentre away from the core, or above or below when neither side
  is free, and keeps its side until it no longer fits. Its pointer ends on the projected hypocentre.
- **Slow renderers.** A timed full frame at start-up picks the first resolution, and a full-size frame is built
  in bands across several frames when one frame would take too long. The page reports itself busy until the
  full-size picture is complete, so the capture harness never takes a still of a half-built frame.
- **State.** The address holds the selected event, the events at depth, the depth scale, the cut, the zoom and
  the turn of the Earth, written with `replaceState` when things come to rest. The list has five states
  (loading, ready, empty, failed, offline) set in one function; the list and the Earth load apart.
- **Command palette** (`src/palette.js`). Focus stays on the input; the highlighted row is announced through
  `aria-activedescendant`; Escape returns focus to where it was. Commands and a place search share one list.
- **Reduced motion.** Springs arrive at once and style-sheet transitions are switched off.
- **Frame budget.** While the camera moves, the world is drawn into a smaller buffer chosen by a governor that
  watches frame intervals; when the view is still it is redrawn at full size. HTML is always drawn at full
  size. A fast GPU never leaves full size.

## Depth scale

Almost every earthquake is in the outer 700 km, which at true scale is a rind one ninth of the radius thick. Two ways
of making depth legible there were built and compared on the same event (522 km, south of the Fiji Islands):

- **Stretched scale.** The outer 700 km is drawn at three times its true thickness and everything below is compressed
  to fit. The whole Earth stays in frame and a card lands well inside the body. Still: `03-row-at-depth`.
- **True scale, camera flies into the section.** Depth is exact but the globe leaves the frame and the table sits over
  the core. Stills: `03b-true-depth-scale` (before zooming) and `06-zoomed-section`.

The stretched scale is the default because it keeps the Earth and the event in one picture. It is never implied to be
true scale: a note beside the globe always states which scale is on ("Depth stretched 3×" or "True depth scale"), the
same note switches it, and so does the S key. The mapping is piecewise linear, identical in the shaders and in
`scene.radius()`, and the tests compute the expected radius independently for both scales and check the label.

In canvas mode the cursor and hover highlights are two small elements with their own textures, so moving the cursor
changes geometry only and the table is not re-rasterised (tested). The ray-cast Earth and map lines are kept between
frames and redrawn only when the camera changes; events are drawn over a copy each frame.

Section labels are placed in priority order. Each names a layer and carries the band of depths it must stay inside: it
is tried at several bearings on the lit face and shown only where every corner lies inside its own layer, right of the
fold between the two faces, clear of the table, every card and every label already placed. Where it fits nowhere it is
not shown, which is why the phone names fewer layers.

Marks are whole or absent. A ring on the surface is flat to the screen while the surface under it curves toward the
eye, so a depth test against the sphere cut every ring in half; whether a ring is in view is decided in the vertex
shader instead, and it shrinks to nothing at the limb. A dot at depth inside solid rock, or floating in the removed
quadrant away from both faces, is not drawn. Surface rings are weighted by magnitude so a swarm of small events reads as
a haze and larger ones stand out. Cut-face edges take eight samples averaged in linear light, flagged from both sides of
the edge. The list is a whole number of rows tall, so the footer never slices one. Panel text contrast is measured over the bright core by `tools/measure-contrast.mjs` (worst case 6.5:1).

## Seismology the view tries to respect

- Depth is drawn on a stated scale. At true scale a hypocentre at 636 km sits a tenth of the way to the centre; the default stretched scale says so on the page.
- Depths of exactly 5, 10, 33 or 35 km are usually values a network assigned when depth could not be resolved,
  not measurements. They are marked as fixed.
- In the open quadrant, only events within about 150 km of a cut face are drawn at full strength, the usual
  rule for a cross-section swath; the rest step back.
- Layer boundaries are at 660, 2,891 and 5,150 km.
- Depth classes in the legend are the usual three: shallow to 70 km, intermediate to 300 km, deep to 700 km. The
  colour bar runs on a square-root scale and each figure stands where the bar reaches that depth.

## Following the waves

Press W, use the button at the foot of the globe, or pick it in the palette: the P and S fronts of the selected
earthquake spread through the section and over the surface, 120 times faster than they travel, with a clock.

What is true in it: distances are measured in the real Earth whatever depth scale is on screen (which is why a front
kinks where the stretched scale changes), and the S front stops where its path would cross the liquid outer core while
the P front goes on. That missing S wave on the far side is how the core is known to be liquid.

What is simplified, and the caption and the button say so: straight paths at average speeds (P 10.4 km/s, S 6.2 km/s).
Real waves bend and change speed with depth, so real arrival times differ from these by up to about 15 per cent, and
the real P wave has a shadow zone of its own that this sketch does not draw.

The fronts are line geometry, rebuilt each frame and drawn at full size over the finished Earth. They are not part of
the Earth's own picture, so a replay never makes the Earth redraw at a smaller size (checked in the wave test).

The replay ends when the S front on the ground reaches the edge of its shadow. That edge is drawn as a dashed line on
the ground and on the cut faces, the picture holds for three seconds, and the caption says what it shows. The clock
stops there; nothing counts on over an empty picture.

With reduced motion nothing runs: each press shows a still four minutes on, and the last still is the ending. The
replay is transient, like a card in flight, and is not written to the address. On a narrow screen the caption sits in
the footer, so it covers no part of the globe.

## The table as an instrument

Three rules, each a check in `tools/test-signature.mjs`:

- Nothing in the table is cut short. There is no network column; the panel is 42 per cent of the width, which fits the
  longest place name on one line at 1440. Between a phone and a wide desk rows take two lines, and on a phone the
  longest names take a third.
- The list holds only events. When a row is sent to depth its place keeps that row's own figures in its own columns,
  stepped back, with a hollow dot and an edge in its depth colour. No sentence stands in for it.
- No control or note lies over a label on the section or over a card.

The selected event stays in sight: when its row is scrolled out of the list a copy of its figures is held at the edge
it left by, with an arrow, and a click or tap on it brings the row back.

Labels on the section are one quiet style: light type with a soft dark edge and no plate. A depth figure hangs from
its boundary by a hairline that starts on the line.

## An event that is not on the section

After the Earth is turned, an event sent to depth can hang in the removed quarter, clear of both cut faces, with a face
behind it. Any mark there would be read against that face, which would be a false depth. So one rule covers the dot,
the epicentre ring and the leader: they are drawn only while the event lies on a cut face (within about 190 km) or
under the whole surface. Off the section nothing of the event is drawn, and its card is dimmed as a whole and carries
no leader. The suite checks this in pixels: at the event's projected hypocentre and epicentre the picture equals one
with no marks at all. An event with rock in front of it has its card dimmed as a whole, as before.

## While the Earth is being drawn

On a slow renderer the sharp picture is built in bands over several frames. Until it is whole the page shows a soft
small picture, then swaps. It never shows a picture that is sharp below a line and soft above it.

## Reference board

None of these could be opened from the build environment (its network does not reach them), so the lessons below
are from prior knowledge of the public products, not from study during this work. That is a gap to close with a
side-by-side review on a real machine.

| Exemplar | Lesson taken | How it is measured here |
| --- | --- | --- |
| Linear (issue list) | A dense list driven entirely from the keyboard, where every action answers on the next frame and nothing animates on a key press | Interaction-to-next-paint on arrow, Enter and Escape; keyboard actions are not animated (a pulled row appears at depth at once when sent by key) |
| earth.nullschool.net | One globe, one dataset, no chrome: the data is the picture, and the picture stays legible while it moves | Frame interval while turning the globe; a paused frame must still read as a finished image |
| Flightradar24 | A table and a map that are one thing: choosing in either moves the other, with thousands of live marks | Cursor in the table and mark on the globe change in the same frame; planned scale test at 100,000 events |
| Figma (canvas) | Everything on one GPU surface, yet text stays sharp and selection, focus and shortcuts behave like the platform | Text drawn from live HTML at device resolution; hit test, focus and find checks in `tools/test-signature.mjs` |
| Felt | Cartography with restraint: a quiet base map so the thematic layer carries the colour | The base map uses a narrow blue and umber range; the depth ramp is the only saturated scale on the surface |

## The floor (targets that must be measured, not asserted)

| Target | State on this branch |
| --- | --- |
| Same node, hit-testable, focusable, found by find; proved by a test | Met: 248 of 248 checks |
| Fallback offers every function, proved by the same test | Met: every check runs in both modes |
| No frame longer than 50 ms while turning or zooming; INP at most 50 ms at 4x CPU throttle | Not met on the software renderer used here, and not checked on real hardware. Time to next paint, worst case: 152 to 240 ms at 4x CPU, 96 to 176 ms at 1x (latest run, `evidence/2026-12-23/hypocentre/measure-inp.txt`; the 200 ms mark is met in overlay mode only). What was found at the cause: the page's own script is not what blocks (one animation frame over 50 ms in a whole profiled journey, the Enter handler at 22 ms); on this renderer an empty full-window WebGL frame already costs 32 ms median and 56 ms worst per key press at 4x (`tools/measure-renderer-floor.mjs`), and one moving frame of this scene costs about 24 ms of renderer time however small it is drawn, because presenting the full-size canvas dominates. Two changes were tried and measured, and neither moved the worst case: smaller resolution rungs, and finishing each frame before starting the next. So 50 ms cannot be shown here for any page that presents a WebGL frame. The bar this page is held to until it is run on a GPU is the published one for interaction latency, 200 ms (web.dev, Interaction to Next Paint, 'good'), at 4x CPU throttle: the two fallback runs meet it (152 and 184 ms) and the two canvas runs do not (272 and 280 ms) |
| Keyboard-complete with a command palette | Met: table navigation, send, recall, cut, scale, zoom, turning the Earth (Shift with an arrow) and a palette on Ctrl K or / |
| Empty, sparse, dense, loading, error and offline states; the URL is the state | Met for loading, empty, failed and offline, each tested; the address round-trips in a test. Dense is the day feed (239 events); a larger catalogue is not part of this piece |
| 1440 and 390 wide, touch targets at least 44 px, reduced motion, contrast | Layout at both widths; rows and controls are 44 px on narrow screens; a tap path that needs no double tap; panel text contrast 6.5:1 or better over the core; reduced motion honoured and tested |
| First load under 500 KB compressed excluding data; LCP, CLS; no third-party requests | Met on the software renderer: 466 KB gzip (446 KB Brotli) without the feed; LCP 1.95 s on slow 4G with 4x CPU; CLS 0.002; no off-site requests (`tools/measure-load.mjs`) |
| Craft rules enforced by lints | 21 static rules in `tools/lint-craft.mjs`; behaviour rules (focus, palette, states, reduced motion) are in the test suite |
| Capture harness for both widths | Done: `tools/capture.mjs` |

## Data

- Schema: the USGS GeoJSON summary feed, field for field.
- The page loads `data/recorded/all_day.geojson`: the real USGS past-day feed, recorded once on 23 December 2026
  by `tools/record-feed.mjs` (239 events). The page labels it as recorded, with the date. It does not update.
- `data/fixture/all_day.geojson` is a synthetic catalogue from `tools/make-fixture.mjs`, kept for development
  (`?feed=data/fixture/all_day.geojson`). It is labelled as a fixture and is not real seismicity.
- The site's content security policy forbids third-party requests from the browser, so fresh data must be
  snapshotted on the server side. `.github/workflows/hypocentre-data.yml` does that every six hours and keeps
  the last feed that passes `tools/feed-check.mjs`. It does nothing until it is on the default branch, and even
  then the site deploy does not yet read its output; connecting the two is a separate change.

## Files

- `index.html`, `styles.css`, `src/` : the page. No build step, no dependencies.
- `tools/bake-map.mjs` : builds the base map and `data/lines.bin` from the sources in `LEDGER.md`; its header gives the two commands that pack `data/earth.webp` and `data/ocean.webp`.
- `tools/make-fixture.mjs` : builds the fixture catalogue. Deterministic for a given seed.
- `tools/record-feed.mjs`, `tools/feed-check.mjs` : record and validate a USGS feed.
- `tools/capture.mjs`, `tools/capture-keyboard.mjs`, `tools/test-signature.mjs`, `tools/test-waves.mjs`, `tools/lint-craft.mjs`, `tools/lib/browser.mjs` : evidence, tests and lint.
- `tools/measure-load.mjs`, `tools/measure-inp.mjs`, `tools/measure-frames.mjs`, `tools/measure-contrast.mjs` : the measures behind the floor table.
