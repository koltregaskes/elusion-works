# Round 42: carrying the eye from the band to the place (30 December 2026)

Compared against the pushed page 0413a37. One form won and is built in this commit: a light that goes round the Earth's rim to the place.

Readers: fresh blind readers of one model family (blind, not independent), two per width, neutral letters, 24 frames at 110 ms with frame times printed, each strip cut into three sheets whose breaks repeat a frame. One read, four readers. Every strip was opened first tile to last before any reader saw it. A prediction was written before the read.

## What was tried

| Form | What differs from the pushed page |
|---|---|
| Link off the band | A gold pulse leaves the landed edge along the band's top, then rises on the Earth's side to the ring, crossing no words |
| Light on the rim | The landed edge's light goes on as a short gold arc on the globe's rim, travelling with the turn to where the ring comes up |

## Ship counts

| Width | Ships | Ranking (first to last) |
|---|---|---|
| 390, reader a | light on the rim | rim; pushed page; link |
| 390, reader b | light on the rim | rim; link; pushed page |
| 1440, reader a | light on the rim | rim; pushed page; link |
| 1440, reader b | light on the rim | rim; pushed page; link |

Light on the rim: 2 of 2 at 390, 2 of 2 at 1440. The link off the band was shipped by no one and was last with three of four; it was called decoration, a stray line, or a drawing fault at the screen's edge.

## Scores (390 a, 390 b, 1440 a, 1440 b)

| Row | Pushed page | Link off the band | Light on the rim |
|---|---|---|---|
| Reads | 5, 5, 5, 6 | 5, 6, 5, 5 | 7, 7, 6, 7 |
| Order | 5, 6, 6, 7 | not tabled | 7, 8, 7, 8 |
| Cleanliness | not tabled | not tabled | 7, 7, 5, 7 |
| Weight (from stills) | 6, 7, 6, 7 | 6, 7, 6, 6 | 6, 7, 6, 7 |
| Truth | 7, 7, 6, 7 | not tabled | 7, 8, 7, 7 |

Weight is read from stills and cannot reach 9 that way.

## Faults the readers named in the winning form, and what the build does about each

| Fault | Named by | In the build |
|---|---|---|
| The light goes out one frame before the ring shows | 4 of 4 | The ring starts as the light closes on the place; a test fails if any frame has neither |
| It starts on the rim, not from the band | 3 of 4 | It now leaves the top of the landed edge and runs to the rim before going round |
| Too slight and brief, two frames | 3 of 4 | Drawn for about a third of a second, 3 px wide (4 px at desktop width) |
| Within a few pixels of a depth label at 1440, and an unsampled pass by the label ends | 2 to 3 of 4 | A test measures the nearest label on every sample; nearest seen is 6 px |

Different in kind, asked of every reader, 4 of 4 again: the earthquake as one object from row to depth; the turn as the delivery; the scale and the cutaway as one ruler.

## Prediction against result

| Predicted | Result |
|---|---|
| Light on the rim seen by 4, shipped by 2 or 3 | Seen by 4, shipped by 4 |
| Reads up 1 from at least 2 readers | Up 1 or 2 from all 4 |
| Link off the band shipped by at most 1 | Shipped by none |
| Someone calls the rim light decoration | No one did; that was said of the link |
| Weight unchanged or down 1 | Unchanged with all 4 |
| No Reads 8 | Held; best is 7 |

## What was built, and what it costs

- A gold light leaves the top of the edge that has just landed on the card, crosses to the Earth's rim, runs round the rim the shorter way and ends on the ground above the earthquake, where the ring comes up. With reduced motion there is no light; the ring arrives as before.
- The dot now leaves the ground 0.58 s into the send and once the ring is plainly up, not at the turn's end: about 0.14 s is added to a send from an empty band.
- The figure beside the ring fades in from the frame the ring first shows.
- Three new checks in the motion test, read from the page's own frame clock: the light is drawn for a third of a second less at most a frame at each end, ends within 4 px of the ring and is gone before the line is under way; the ring is up as the light lands or on the frame after, with no frame showing neither; the light stays 3 px or more from every label. All three fail on 0413a37 and pass on the build.

## Measured on the build (four runs)

| | Canvas 1440 | Overlay 1440 | Canvas 390 | Overlay 390 |
|---|---|---|---|---|
| Light first drawn (ms into the send) | 326 to 365 | 323 to 334 | 313 to 329 | 312 to 321 |
| Light lands on the place | 562 to 607 | 544 to 561 | 532 to 553 | 529 to 550 |
| Head to ring at the end (px) | 0 | 0 | 0 | 0 |
| Ring as it lands, then the frame after | 0.41 to 0.53 | 0.00 to 0.40, then 0.40 to 0.79 | 0.00 to 0.38, then 0.24 to 0.63 | 0.16 to 0.36, then 0.32 to 0.55 |
| Frames with neither light nor ring | 0 | 0 | 0 | 0 |
| Nearest label (px) | 9 to 106 | 6 to 8 | 8 to 14 | 10 to 14 |

## Still weak

- Where the straight leg from the card meets the rim there is a visible corner for one or two frames (390: 0.44 s; 1440: 0.40 to 0.48 s).
- At 390 the light passes over the thin leader lines of the depth labels for a frame (0.52 s). It crosses no words.
- At 1440 the leg from the band's corner to the rim is a long straight line through empty space for about two frames.
- The built form has not been read blind; the readers saw the mock, which started on the rim.

## Pictures

- `390-send-built.jpg`, `1440-send-built.jpg`: the build, overlay, first 16 frames at 110 ms.
- `390-send-built-every-40ms.jpg`, `1440-send-built-every-40ms.jpg`: the build, overlay, every 40 ms (390: 0.32 to 0.92 s; 1440: 0 to 0.60 s).
- `canvas-390-send-built-first-0.8s.jpg`: the build drawn in the canvas, first 8 frames.

## Not verified

A real GPU (including the base drawn in one frame at the end of the turn), Edge on Windows, an Android phone, and any reader outside this model family. Recordings are from a software renderer.
