# Round 4 blind strips: one clock per move

Three builds, lettered blind. Two fresh readers per size, each given only `readers-brief.txt` and nine strips.
The readers are of the same model family as the maker, so this is a blind read, not an independent review.

Key (not shown to readers):

| Move | P | Q | R |
|---|---|---|---|
| Send | 39f8fa9 | a2b2c03 (one clock) | b728f8b |
| Reset | a2b2c03 (one clock) | b728f8b | 39f8fa9 |
| Zoom | b728f8b | 39f8fa9 | a2b2c03 (one clock) |

Strips: send every 220 ms, reset every 130 ms, zoom every 90 ms, 8 frames each.

## Mean of the six rows (out of 10), reader A / reader B

| Size | Move | a2b2c03 (one clock) | b728f8b | 39f8fa9 | Both readers would ship |
|---|---|---|---|---|---|
| 1440 | Send | 4.3 / 4.5 | 7.2 / 7.2 | 5.2 / 4.8 | b728f8b |
| 1440 | Reset | 4.8 / 4.7 | 7.0 / 6.3 | 4.8 / 5.0 | b728f8b |
| 1440 | Zoom | 6.7 / 7.2 | 5.8 / 6.7 | 5.0 / 4.5 | a2b2c03 |
| 390 | Send | 6.5 / 6.0 | 6.8 / 6.8 | 4.2 / 4.2 | b728f8b |
| 390 | Reset | 5.8 / 5.7 | 7.0 / 7.0 | 4.0 / 4.3 | b728f8b |
| 390 | Zoom | 6.3 / 6.5 | 6.8 / 6.5 | 7.5 / 7.7 | 39f8fa9 |

## Rows for the one-clock build (Reads, Order, Continuity, Cleanliness, Weight, Truth)

| Size | Move | Reader A | Reader B |
|---|---|---|---|
| 1440 | Send | 4 5 3 3 6 5 | 4 5 4 3 6 5 |
| 1440 | Reset | 5 5 4 4 6 5 | 5 5 3 5 5 5 |
| 1440 | Zoom | 7 7 7 5 7 7 | 8 7 7 6 7 8 |
| 390 | Send | 7 6 7 5 7 7 | 6 5 7 5 6 7 |
| 390 | Reset | 6 6 4 7 6 6 | 6 6 4 6 6 6 |
| 390 | Zoom | 7 7 5 6 7 6 | 7 7 5 6 7 7 |

## Result

The one-clock build did not improve on b728f8b. It ranks below it for send and reset at both sizes, and wins only the zoom at 1440.

What all four readers agreed on:

- Send: the order "holding line, turn, mark goes down from the surface, then the figure" reads as true; a card that carries the depth before the mark exists reads as words before picture. The card rising through the old words reads as clipping. At 1440 the mark shows at 0.44 s, nearly goes at 0.66 s and returns.
- Send, the build readers chose: its one fault is that border, figure, label and tick all land in a single frame at the end.
- Reset: a depth figure that leaves its mark and comes back (0.26 to 0.78 s) is marked down harder than anything else; a figure that stays attached all the way wins.
- Zoom: at 390 the readers prefer layer figures that ride on their boundaries through the move over figures that fade out and return. At 1440 the even pace of the one-clock zoom wins, but the layer figures end as a small stack at the right edge.
- 39f8fa9 loses the earthquake's mark during a reset.

Limits: eight frames per strip; a reset strip of 39f8fa9 starts from a slightly different view; several strips were still changing in their last frame.
