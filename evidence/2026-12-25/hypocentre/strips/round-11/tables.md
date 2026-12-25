# Round 11: dense strips (16 frames, 35 ms apart)

Readers are fresh subagents of the same model family as the maker: blind (neutral letters, no build named), not independent. Two readers per size. Scores out of 10; "mean" is the mean of six rows (Reads, Order, Continuity, Cleanliness, Weight, Truth). At 1440 each strip came with a full-size crop of the band.

Prediction made before the read: built put back four of four; no real preference on the desktop send ending. Result: three of four, and wrong on the send.

## Put back: built hand-off (62c395c) against the old roll-down (44e2342)

| Reader | Built: mean (Reads, Weight) | Old: mean (Reads, Weight) | Ships |
|---|---|---|---|
| 1440 A | 6.3 (6, 6) | 4.3 (5, 5) | built |
| 1440 B | 6.3 (6, 6) | 4.3 (5, 5) | built |
| 390 A | 5.0 (5, 5) | 5.5 (6, 6) | old |
| 390 B | 6.3 (6, 6) | 4.8 (5, 5) | built |

Every reader's first fault with the built form: nothing ties the card to the row. Smaller faults named, fixed in the commit that carries this file: both sets of words faintly together for one frame at 390 (0.14 s); the message's second line cut through at 1440 (0.21 s); the row unmarked from 0.04 to 0.21 s; the 660 km figure closing up late and alone (0.28 to 0.46 s). Not fixed: the row's tint and dot change at 0.53 s; the Earth's line outlasting the band by about 0.15 s.

## Send, ending only (1.15 to 1.68 s), 1440: a8369fb against 29c9788

| Reader | a8369fb: mean (Reads, Weight) | 29c9788: mean (Reads, Weight) | Ships |
|---|---|---|---|
| 1440 A | 7.2 (7, 7) | 5.8 (6, 5) | a8369fb |
| 1440 B | 7.2 (7, 7) | 6.2 (6, 6) | a8369fb |

Same reason from both: with the scale's figures held until the earthquake's own figure comes, the 660 km figure moves aside in the very frames the 522 km figure arrives and the two nearly touch (1.32 to 1.36 s). The hold won at 390 on eight-frame strips (round 10) and loses at 1440 on dense ones. It is still in the page at this commit and is not settled.

Named in a8369fb too: the card's gold frame with its figure (1.50 s) and the caption (1.57 s) each arrive whole in one frame.

## What a 9 would need, on sixteen stills

| Row | Can these stills show a 9? | Readers' words |
|---|---|---|
| Reads | Yes | "A single element carrying from the band to the Fiji row across the frames." "The figure visibly carried from scale to card." |
| Order | Yes | "The Earth marker and tick withdrawn before the words are legible." "Room made first, then the figure." |
| Continuity | Partly | "Stills could show the absence; true smoothness between frames needs a video or the live page." "A one-frame pop at 35 ms spacing could be a fast ease; 60 frames a second would settle it." |
| Cleanliness | Yes | "Sixteen clean frames would be enough for this row." |
| Weight | No (four of four) | "Stills can show when it ends; whether it feels deliberate needs real-time playback." |
| Truth | Yes | "The card visibly becoming the row." "A visible link between the point on the Earth and the tick on the scale." |

# Round 12: the send's ending three ways, and put back after the fixes

Same protocol, four fresh readers, sixteen frames 35 ms apart. Prediction made before the read: the new ending (room made on the scale in the 0.2 s before the figure arrives) three of four; the fixed put back two of two at 390. Result: the new ending lost four of four; put back two of two.

## Send, ending only (1.00 to 1.53 s): room made at the key (a8369fb) against room made just before the figure

| Reader | Room at the key: mean (Reads, Weight) | Room just before: mean (Reads, Weight) | Ships |
|---|---|---|---|
| 1440 A | 6.3 (6, 5) | 6.2 (6, 6) | room at the key |
| 1440 B | 6.7 (7, 5) | 6.0 (6, 5) | room at the key |
| 390 A | 7.0 (7, 6) | 6.7 (7, 6) | room at the key |
| 390 B | 6.7 (6, 6) | 6.3 (6, 6) | room at the key |

Readers' reason: a label sliding on the scale with nothing yet to explain it draws the eye from the Earth. With the hold (round 11) and this variant both read and both beaten, the page at this commit makes room at the key, as a8369fb did. A film rule for the hold was withdrawn with it; the rule that the other figures are in place when the earthquake's figure first shows stays.

Faults readers named in the ending that is kept: about a quarter of a second (1.00 to 1.28 s) in which nothing in the band changes; the Earth's figure and the scale's are not tied by anything visible; "going to its depth" still showing as the card's figure arrives; 522 km sits tight between 410 km and 660 km at 390.

## Put back at 390: the fixed hand-off (7008bd4) against the old roll-down (44e2342)

| Reader | Hand-off: mean (Reads, Weight) | Roll-down: mean (Reads, Weight) | Ships |
|---|---|---|---|
| 390 A | 6.3 (6, 6) | 5.3 (6, 5) | hand-off |
| 390 B | 6.0 (6, 6) | 4.8 (5, 5) | hand-off |

Both readers' first fault is unchanged: nothing carries the card to the row, so it can read as deleted. Also named: a faint ghost of the card under the incoming words at 0.14 to 0.17 s (the card's fade now ends a little sooner at this commit; not read again); the row's fill changes alone at 0.53 s; the Earth's rings trail to 0.39 s.

## What a 9 would need (this round)

Weight: no, four of four ("needs a video or the live page at real speed, and the whole send from the key press"). Continuity: partly ("60 frames a second to rule out flicker between samples"). Reads, Order, Cleanliness, Truth: yes; Reads and Truth both ask for one visible thing joining the Earth's point to the scale's tick, and the card to the row.
