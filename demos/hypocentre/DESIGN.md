# Hypocentre

A seismologist's desk. A dense, keyboard-first table of earthquakes sits beside a cutaway Earth. Send a row to its
depth and that same table row, still a live HTML element, leaves the list for a band under the Earth, while a ring on
the cut face marks the earthquake at its true depth, with a plumb line to the ground above it and a scale that says
which layer it is in. The row can still be clicked, focused, tabbed to and found with the browser's find-in-page.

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
| A phone can do it without a hidden gesture | Same test, with real taps: one tap selects, a tap on the selected row sends it, the button on its card brings it back; the band says so when it is empty |
| The mark is at the event's true depth | `tools/test-dock.mjs`: the ring lies on the projected hypocentre, the plumb line ends at the ground above it, and the ring is never bigger than half the depth it marks, at both depth scales |
| The card is one size in one place whatever the Earth does | Same test: its rectangle is identical after the scale changes, the Earth turns, the view zooms and a replay runs |
| Depth figures can be trusted | Same test: every figure carries its unit, is in one style, hangs from its own boundary by a leader that starts on that boundary, lies outside the Earth or wholly inside its own layer, crosses no other leader, and has measured contrast against what is under it |
| The waves follow a published model | `tools/test-rays.mjs` (22 checks): P and S travel times from the ray tracer against rounded iasp91 figures to within 1 per cent; the S shadow begins 103.2 degrees from a surface source |
| The wave replay shows S waves stopping at the liquid core | `tools/test-waves.mjs`: counts, from a screenshot at several moments, the S-coloured pixels on the lit face. None may lie inside the outer core, while S must be seen in the mantle and P inside the core |
| The P front is one line | `tools/test-dock.mjs`: where the two cut faces meet, the front on one face ends where the front on the other begins |

Run everything from the repository root:

```
node demos/hypocentre/tools/test-signature.mjs      # 248 checks: 2 modes x 3 viewports
node demos/hypocentre/tools/test-dock.mjs           # 360 checks: the band, the marks, the figures, motion, loading, no WebGL 2, the phone sheet; 2 modes x 2 widths
node demos/hypocentre/tools/test-waves.mjs          # 114 checks: the wave replay by key, button and tap; stills with reduced motion; S never inside the liquid core
node demos/hypocentre/tools/test-rays.mjs           # 22 checks: the ray tracer against published travel times
node demos/hypocentre/tools/test-interrupt.mjs      # 43 checks: a send interrupted by a second send, a put back or a reset ends whole
node demos/hypocentre/tools/test-widths.mjs         # 142 checks: the band at fourteen screen sizes, the search, and the state messages from 320 to 1920 wide
node demos/hypocentre/tools/lint-craft.mjs          # 22 static craft rules
node demos/hypocentre/tools/test-film.mjs           # 56 checks read from film frames of the send, the reset and the zoom; 2 modes x 2 widths
node demos/hypocentre/tools/test-clock.mjs          # a measurement, not a gate: how evenly and how nearly at once each move's parts change on film (see REVIEW.md)
node demos/hypocentre/tools/test-motion.mjs         # 152 checks sampled every frame through each move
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
  table's picture, a placeholder keeps its slot, and the row is drawn on its own quad in the band under the Earth.
  It never leaves the table in the DOM, so order, roving tabindex and screen reader structure do not change.
- **Fallback.** Where the feature is missing (or with `?hic=0`) the table is an ordinary fixed panel and a row
  sent to depth is `position: fixed` and moved with a transform. Both modes run the same tests.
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
- **The band.** Under the Earth, one band holds the card (always the same size), a line that says which layer the
  earthquake is in and how far to the centre that is, and a depth scale drawn to the scale on screen. On the Earth
  itself there is only a ring at the hypocentre, a plumb line to the ground and the depth. Nothing is placed by
  searching for free space, so nothing jumps when the Earth turns.
- **Sent by key or by touch, the send has an order, kept by one clock.** No card flies. At the key the band's prompt While the Earth turns, a small ring on the ground above the earthquake comes into view and rides the turn, so the place is marked before the line drops from it; the ring is never drawn in the air where the wedge is cut away, where it would read as a mark at depth. The turn is short (0.30 to 0.44 s by angle) and the time saved is given to the descent (0.54 to 0.60 s). Blind reads of this against the build before it are in `evidence/2026-12-25/hypocentre/strips/round-6/tables.md`.
  fades out and the earthquake's name, magnitude and time fade in exactly where its card's will stand, over the words
  "going to its depth"; nothing in the band moves after that. The row's dot goes hollow and its place in the list keeps
  its outline. The Earth turns to the earthquake (0.38 to 0.54 s, longer the further it has to go) with no mark on it.
  Once it is still, a ring comes up on the ground, the earthquake's dot leaves it and leads a line down (about half a
  second at every size, so that a short line is still seen going down), and where it stops it stays. Only then are the
  figures given, each a step after the last: the depth beside the mark, the tick on the scale, and last the band, where
  the depth is added to the end of the card's line, the third line changes to say which layer that is, and the card's
  border comes up as the row's outline goes. Put back is the older move undone, the prompt fading in where it stands.
  With reduced motion it is all there at once.
- **Out of sight.** When the Earth is turned so the earthquake is behind rock or in the part cut away, the ring is not
  drawn (a mark there would be read against the wrong face), the band says so in plain words and offers "Turn to it".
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
  size. A fast GPU never leaves full size. The band waits for the Earth: it keeps its hint until a mark for the earthquake is on the picture, then changes its words once (round-9 tables).

## Depth scale

Almost every earthquake is in the outer 700 km, which at true scale is a rind one ninth of the radius thick. Two ways
of making depth legible there were built and compared on the same event (522 km, south of the Fiji Islands):

- **Stretched scale.** The outer 700 km is drawn at three times its true thickness and everything below is compressed
  to fit. The whole Earth stays in frame and the mark sits well inside the body. Still: `03-row-at-depth`.
- **True scale.** Depth is exact but the mark sits close under the ground, so the view is zoomed to read it. Stills:
  `04-true-depth-scale` and `07-zoomed-in`.

The stretched scale is the default because it keeps the Earth and the event in one picture. It is never implied to be
true scale: the scale under the Earth carries a bracket and the words "Outer 700 km drawn 3× thicker", the control
beside it reads "Depth stretch: on" or "off", the
same note switches it, and so does the S key. The mapping is piecewise linear, identical in the shaders and in
`scene.radius()`, and the tests compute the expected radius independently for both scales and check the label.

In canvas mode the cursor and hover highlights are two small elements with their own textures, so moving the cursor
changes geometry only and the table is not re-rasterised (tested). The ray-cast Earth and map lines are kept between
frames and redrawn only when the camera changes; events are drawn over a copy each frame.

Boundary depths (410, 660, 2,891 and 5,150 km) stand outside the Earth, each on a leader from its own boundary, in
one style with the unit. On a phone they stand in a column beside the Earth. Where there is no room outside (zoomed
in) a figure may sit on the face, but only wholly inside the layer below its line.

Changing the scale is shown as a change of the scale: the bracket under the bar that marks the outer 700 km slides
between its two widths while the Earth's layers move, and the control reads "Depth stretch: on" or "off".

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
- Layer boundaries are at 410, 660, 2,891 and 5,150 km.
- Depth classes in the legend are the usual three: shallow to 70 km, intermediate to 300 km, deep to 700 km. The
  colour bar runs on a square-root scale and each figure stands where the bar reaches that depth.

## Following the waves

Press W, use "Follow the waves" under the band, or pick it in the palette: the P and S fronts of the selected
earthquake spread through the section and over the ground, 120 times faster than they travel, with a clock, a track
that can be dragged or stepped, Pause and Stop.

What is true in it: the paths bend as they do in the Earth. `src/rays.js` traces P and S rays through the Preliminary
Reference Earth Model (Dziewonski and Anderson, 1981) and keeps the first arrival at every point of the section.
Fronts are contours of that field, so they refract at the core, the S front stops at the liquid outer core, and the
S shadow on the ground begins where the model puts it (103.2 degrees from a surface source; the usual figure is 103
to 104). The P front inside the core is finished by a shortest-time relaxation at the model's speeds so that it is
one unbroken line; the mantle and all of S are as traced, which keeps the P shadow on the ground.

What is simplified, and the caption says so: one spherical model, first arrivals only. No reflections, no waves
converted at boundaries, no diffraction round the core.

The fronts are line geometry drawn at full size over the finished Earth, so a replay never makes the Earth redraw at
a smaller size (checked in the wave test).

Waves are followed at the true depth scale (stretched, a round front would be drawn as a lozenge); the scale changes
in view and goes back when the replay is put away. The line past which no direct S wave arrives is dashed and lilac
everywhere, so it cannot be taken for a front. Hatching means one thing: no direct S wave here. On the cut faces only
the core is hatched; as the replay ends the ground past the dashed line is hatched too. A P front ends where the
core's shadow begins and thins out over its last stretch. The replay rests on its last picture until it is stopped;
the button then offers Play.

Motion: the camera has three named views (Loaded: the whole Earth, north up; Event: turned so the earthquake at depth
is on the cut face; Close: the Event view zoomed in on the earthquake) and one way of moving between them: one family
of curves (a turn of the whole Earth starts gently; a zoom from a key answers at once and takes its time to settle), a
first frame that is one ordinary step from rest however long the page had been idle, and a fixed time whatever the
distance (a turn 0.6 s, a zoom step 0.5 s, a reset 0.9 s). Reset always
goes back to the whole Earth with north up, turned about its axis so an earthquake at depth stays on the cut face; its
mark is carried through the move. The layer figures go out as a zoom or a reset starts and come back as it comes to rest, so
none is seen to jump or swap on the way. A send is turn, then line, then card, in that order; the band says where the
earthquake is only as the card comes in. The Earth is never
shown half made: until its map is in, the page background stands in its place, then it comes up once with its figures.

On a desk, while waves are followed, the Earth stands back by about a twelfth and what the replay says is set beneath
it like a subtitle, in at most two lines; the figures' leader lines step back so the fronts are read first. First
arrival times inside the core are evened along the angle, because relaxation over a grid much finer round the centre
than along the radius left small steps that drew the front in zigzags.

With reduced motion nothing runs: each press shows a still four minutes on, and the last still is the ending. The
replay is transient and is not written to the address.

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

Screen sizes: up to 1019 px wide the page takes the phone layout (Earth on top, band, then the list as a sheet), which
also serves a tablet held upright. From 1020 to 1259 px the card stands above the scale in the band; from 1260 to
1399 px the card's column is narrower and the layer names take two lines; from 1400 px the band is as designed.
`tools/test-widths.mjs` holds fourteen sizes from 320 to 1920 wide. A phone held sideways is not designed for.

On a phone the list is a sheet under the band: three rows at rest, the whole list when its handle is pressed, and it
never rests with a row cut in half at its top.

## An event that is not on the section

After the Earth is turned, an event sent to depth can hang in the removed quarter, clear of both cut faces, with a face
behind it. Any mark there would be read against that face, which would be a false depth. So one rule covers the ring,
the plumb line and the depth: they are drawn only while the event lies on a cut face or under the whole surface.
Otherwise nothing of the event is drawn on the Earth, and the band says "Inside the rock from this side" or "In the
part cut away" beside a button that turns the Earth to it. The card itself does not change.

## While the Earth is being drawn

On a slow renderer the sharp picture is built in bands over several frames. Until it is whole the page shows a soft
small picture, then swaps. It never shows a picture that is sharp below a line and soft above it.

## Reference board

None of these could be opened from the build environment (its network does not reach them), so the lessons below
are from prior knowledge of the public products, not from study during this work. That is a gap to close with a
side-by-side review on a real machine.

| Exemplar | Lesson taken | How it is measured here |
| --- | --- | --- |
| Linear (issue list) | A dense list driven entirely from the keyboard, where every action answers on the next frame | Interaction-to-next-paint on arrow, Enter and Escape; moving through the list is never animated |
| earth.nullschool.net | One globe, one dataset, no chrome: the data is the picture, and the picture stays legible while it moves | Frame interval while turning the globe; a paused frame must still read as a finished image |
| Flightradar24 | A table and a map that are one thing: choosing in either moves the other, with thousands of live marks | Cursor in the table and mark on the globe change in the same frame; planned scale test at 100,000 events |
| Figma (canvas) | Everything on one GPU surface, yet text stays sharp and selection, focus and shortcuts behave like the platform | Text drawn from live HTML at device resolution; hit test, focus and find checks in `tools/test-signature.mjs` |
| Felt | Cartography with restraint: a quiet base map so the thematic layer carries the colour | The base map uses a narrow blue and umber range; the depth ramp is the only saturated scale on the surface |

## The floor (targets that must be measured, not asserted)

| Target | State on this branch |
| --- | --- |
| Same node, hit-testable, focusable, found by find; proved by a test | Met: 248 of 248 checks in `tools/test-signature.mjs` |
| Fallback offers every function, proved by the same test | Met: every check in the signature, dock and wave suites runs in both modes |
| Interaction to next paint at most 200 ms; no frame longer than 50 ms while turning or zooming | Interaction: worst case 192 ms at 4x CPU and 176 ms at 1x, on the software renderer used here (`tools/measure-inp.mjs`); the page's own script takes at most 46 ms of that. Frames: not met on the software renderer (median 50 ms, worst 100 ms while turning, `tools/measure-frames.mjs`), and not checked on a real graphics card, which is the machine that matters |
| Keyboard-complete with a command palette | Met: list, send, put back, turn to it, scale, zoom, turning the Earth (Shift with an arrow), reset (0), waves (W) and a palette on Ctrl K or /. A recorded keyboard-only journey asserts each stage (`tools/capture-keyboard.mjs`) |
| Empty, sparse, dense, loading, error and offline states; the URL is the state | Met for loading, empty, failed and offline, each tested; the address round-trips in a test. Dense is the day feed (239 events); a larger catalogue is not part of this piece |
| 1440 and 390 wide, touch targets at least 44 px, reduced motion, contrast | Both widths have their own layout; every control is checked as a 44 px target on the phone; reduced motion honoured and tested; panel text 6.5:1 or better over the brightest background; figures on the Earth checked against the pixels under them |
| First load under 500 KB compressed excluding data; LCP, CLS; no third-party requests | Met on the software renderer: 485 KB gzip (463 KB Brotli) without the feed; LCP 1.06 s on slow 4G with 4x CPU; CLS 0.0001 on phone and desktop; no off-site requests (`tools/measure-load.mjs`, which fails above the limits) |
| Craft rules enforced by lints | 21 static rules in `tools/lint-craft.mjs`; behaviour rules are in the three browser suites |
| Capture harness for both widths | `tools/evidence.mjs`: stills, a journey film per width and mode, and the keyboard film, from one commit |

Not designed: a phone held sideways (the phone layout needs about 700 px of height).

Not checked anywhere yet: a real graphics card, Microsoft Edge on Windows, a real Android phone, a screen reader.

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
- `tools/capture.mjs`, `tools/capture-keyboard.mjs`, `tools/test-signature.mjs`, `tools/test-dock.mjs`, `tools/test-waves.mjs`, `tools/test-rays.mjs`, `tools/lint-craft.mjs`, `tools/lib/browser.mjs` : evidence, tests and lint.
- `tools/measure-load.mjs`, `tools/measure-inp.mjs`, `tools/measure-frames.mjs`, `tools/measure-contrast.mjs` : the measures behind the floor table.
