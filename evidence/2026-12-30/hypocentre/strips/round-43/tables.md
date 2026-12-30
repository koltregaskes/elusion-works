# Round 43: which way the light goes round (30 December 2026)

The light built in 4d05314 was read blind against the page before it (0413a37) and against two other ways of drawing it. The built light lost. One form was shipped by every reader at both widths and is built in this commit: the light leaves the card along the rim's own tangent and goes round the way that touches no depth label.

Readers: fresh blind readers of one model family (blind, not independent), two per width, neutral letters, 24 frames at 110 ms with frame times printed, each strip cut into three sheets whose breaks repeat a frame. One read, four readers. Every strip was opened first tile to last before any reader saw it. A prediction was written before the read.

## What was read

| Letter | Form |
|---|---|
| D | The page before the light (0413a37): nothing joins the band to the place |
| H | The light as built in 4d05314: a straight leg from the card to the rim, then the shorter way round |
| M | No straight leg: the light starts on the rim and goes the shorter way round |
| R | The leg meets the rim as a tangent, and the light goes round the way that is clear of the depth labels |

A fourth drawing (tangent leg, shorter way round) was filmed and dropped before the read: its leg lay almost flat along the top of the band.

## Ship counts

| Width | Ships | Ranking (first to last) |
|---|---|---|
| 390, reader a | R | R and M level; D; H |
| 390, reader b | R | R; M; D; H |
| 1440, reader a | R | R; D; H; M |
| 1440, reader b | R | R and D level on points; M; H |

R: 2 of 2 at 390, 2 of 2 at 1440. The built light (H) was last with three readers and third with one; three of four put it behind the page with no light at all.

## Scores (390 a, 390 b, 1440 a, 1440 b)

| Row | D | H (was built) | M | R (built now) |
|---|---|---|---|---|
| Reads | 5, 5, 5, 5 | 5, 5, 6, 6 | 6, 6, 5, 6 | 6, 7, 7, 7 |
| Order | 7, 6, 7, 7 | 7, 7, 6, 7 | 7, 7, 6, 7 | 7, 7, 6, 7 |
| Continuity | 6, 5, 6, 7 | 5, 5, 6, 5 | 6, 6, 6, 6 | 6, 6, 6, 6 |
| Cleanliness | 7, 7, 8, 7 | 6, 6, 6, 5 | 6, 6, 6, 5 | 7, 7, 8, 7 |
| Weight (from stills) | 6, 6, 7, 6 | 6, 6, 6, 6 | 6, 6, 6, 6 | 6, 6, 6, 6 |
| Truth | 7, 7, 7, 7 | 6, 6, 6, 5 | 7, 7, 5, 5 | 6, 7, 6, 6 |

Weight is read from stills and cannot reach 9 that way. No row of any form reached 8 with more than one reader.

## Why the built light lost

| Fault in H | Named by |
|---|---|
| A sharp corner where the straight leg meets the rim; the stroke sits in empty space | 4 of 4 |
| Its way round runs through the thin lines that lead to the depth labels, hard against the figures | Both readers at 1440 saw it; both at 390 inferred it between frames |
| Reads as two unrelated marks or flashes | 390 b; 390 a notes it is seen in only two frames |

M (no leg) removed the corner but was read as starting from nowhere (3 of 4) and still ran through the label lines.

## What the build does

| Change | How |
|---|---|
| No corner | The leg leaves the card for the point where a line from the card touches the rim, so leg and arc share a direction where they meet |
| Touches no label | The way round is chosen once per send: the shorter way, unless that passes within 28 px of a depth label and the other way is clearer |
| A check that would have caught it | The light's whole way, card to place, is published per frame and measured against every layer label and every label line: no crossing, 12 px or more clear |

The new check fails on 4d05314 in all four runs (label lines crossed, nearest layer label 7.2 to 8.5 px) and passed three runs in three on this build. The old check ("never within 3 px of a label") passed the form readers faulted, measured only the lit part on sampled frames, and is replaced.

## What readers said is most wrong with the winning form

| Reader | Most wrong with R |
|---|---|
| 390 a | Seen in only two frames and never seen touching the band |
| 390 b | Crosses half the globe's outline in about one step: two flashes on opposite sides, not a journey |
| 1440 a | The route is arbitrary and long (up the empty gutter, over the top) and costs about 0.2 s against D |
| 1440 b | The long way round and away from the mark; at 0.55 s the light is as far from where it is going as it can be |

None of these is fixed in this build.

## Different in kind (asked of every reader)

| Idea | Named by |
|---|---|
| The row or card itself becomes the mark: one object, no connector | 4 of 4 |
| The globe's turn is the journey, bringing the place to the cut face | 4 of 4 |
| Scale and Earth move as one instrument, driven by the dot's own descent | 4 of 4 |

## Prediction against result

| Predicted | Result |
|---|---|
| All tell H, M, R from D; D shipped by none | Right |
| H's corner named by three or more | Right (4 of 4) |
| M ships with 2 of 4 | Wrong: M shipped by none |
| R ships with 1 or 2; its line called stray by two or more, worst at 1440 | Wrong on the count: R shipped by 4 of 4. Right that its line is faulted, most at 1440 |
| Reads 6 to 7 for H, M, R; D 5 to 6; no Reads 8 | Mostly right; H scored 5 at 390 |
| No form 4 of 4 | Wrong |

I underrated how much touching the label lines costs and how little the longer way round costs.

## Still weak

- The light is seen in two or three frames at 110 ms; readers at both widths call it flashes more than a journey.
- At 1440 the leg is a long straight line through the empty gutter beside the table.
- The route means nothing about the Earth.
- The send still ends about 0.2 s later than the page with no light.
- The built form is the form read as R, rebuilt without the trial switch; the rebuild itself has not been read blind.

## Pictures (each opened before commit)

| File | Shows |
|---|---|
| 390-send-built.jpg | Overlay, 390 wide, first 1.65 s at 110 ms |
| 1440-send-built.jpg | Overlay, 1440 wide, first 1.65 s at 110 ms |
| 390-send-built-every-40ms.jpg | Overlay, 390 wide, 0.32 to 0.60 s at 40 ms |
| 1440-send-built-every-40ms.jpg | Overlay, 1440 wide, 0.32 to 0.60 s at 40 ms |
| canvas-390-send-built-first-0.8s.jpg | Canvas, 390 wide, first 0.77 s |
| canvas-1440-send-built-first-0.8s.jpg | Canvas, 1440 wide, first 0.77 s |

## Not verified

- A real GPU, Edge on Windows, an Android phone.
- Any reader outside this model family.
- Weight, and whether the light reads as one sweep, from anything but stills.
