# Round 20: put back, the card itself flies to its row (mock 3) against the built page

Arms: built page (5d4ffc2, a thin gold bar travels in the gutter while the card fades in place) and mock 3
(the card, opaque, lifted with a shadow, table dimmed, flies to its row carrying its words and lands on it).
Mock only; not in the page. Four readers, two per size, blind to which arm is which, strips of 16 frames
35 ms apart. Readers are the same model family as the maker: blind, not independent.

## Pixel rules run on the mock before the read (move held at 120, 210, 300 and 425 ms)

| Rule | Check | Result |
|---|---|---|
| 1 Opaque | Inside the card, a screenshot with everything under it hidden is identical | Failed first (a landing fade let the row show through for two frames); fixed; 0 pixels differ |
| 2 Lifted | Darker just below the card than without it; rows clear of the card at 72 to 88% of rest | Holds; table at 75 to 76% of rest |
| 3 Words whole | No clipped element, scale at least 0.85, bright-pixel count steady | Holds; scale 1.00 |
| 4 One eased flight under 0.4 s | No step back along the path; first and last steps under 60% of the largest | 344 ms at 1440, 334 ms at 390 |
| 5 Nothing else changes | A row clear of the card is pixel-identical between held moments | Holds |

29 checks, all hold after the fix.

## Prediction (written before the read) and outcome

| Predicted | Outcome |
|---|---|
| Mock preferred 4 of 4 | Missed: 2 of 4 (both at 390; both 1440 readers ship the built page) |
| Reads 8 from at least two readers, 7 from the rest | Met: 8, 8 at 390; 7, 7 at 1440 |
| Weight 7 from at least two, no 8 | Missed: 6 from all four |
| Faults named: covers rows in flight; one-frame swap at landing | Both named, 4 of 4 |

## Scores (built -> mock 3)

| Row | 1440 A | 1440 B | 390 A | 390 B |
|---|---|---|---|---|
| Reads | 5 -> 7 | 5 -> 7 | 5 -> 8 | 6 -> 8 |
| Order | 6 -> 5 | 7 -> 6 | 6 -> 7 | 7 -> 6 |
| Continuity | 7 -> 5 | 6 -> 5 | 7 -> 6 | 6 -> 5 |
| Cleanliness | 8 -> 3 | 7 -> 4 | 6 -> 4 | 7 -> 4 |
| Weight (stills only) | 6 -> 6 | 5 -> 6 | 6 -> 6 | 6 -> 6 |
| Truth | 6 -> 6 | 6 -> 6 | 5 -> 7 | 6 -> 7 |
| Total | 38 -> 32 | 36 -> 34 | 35 -> 38 | 38 -> 36 |
| Would ship | built | built | mock 3 | mock 3 (narrowly) |

Weight is judged from stills; every reader says a 9 there needs video or the live page.

## Faults named in mock 3

| Fault | Readers |
|---|---|
| The card covers words and figures on its way (table rows at 1440; scale, buttons, list heading at 390) | 4 of 4 |
| The band is an empty box behind the card for three to four frames | 4 of 4 |
| The card is swapped for the row in one frame; it never takes the row's shape | 4 of 4 |
| The band's "Nothing at depth" words start before the card has landed | 4 of 4 |
| The card loses its heavy gold border in the first frame | 2 of 4 (both at 390) |
| At 0.35 s at 390, rows show half-cut around the card | 2 of 4 |

## What a 9 on Reads would need (their words, shortened)

- The card narrowing and flattening in flight so its last frame is the row: 4 of 4.
- Band words only after landing; no empty box: 4 of 4.
- A route or size that covers no other row's words: 3 of 4.

## Different in kind (open question)

| Answer | Readers |
|---|---|
| The Earth leads: the earthquake rises from depth and that mark becomes the row | 4 of 4 |
| Card and row are one object throughout, reshaping, never swapped | 3 of 4 |
| Put back is send played backwards on the same path | 3 of 4 |
| The band or scale empties as a consequence, not by a sentence fading in | 2 of 4 |

## Reading

The flight lifts Reads by 2 to 3 at both sizes and reaches 8 at 390, the first 8 on that row in any round.
It costs 3 to 5 on Cleanliness everywhere, and at 1440 that cost decides the choice. The opaque, lifted,
dimmed card is still read as a lid over data. Not tested here: the same card reshaping into the row during
flight, and the send mirror.
