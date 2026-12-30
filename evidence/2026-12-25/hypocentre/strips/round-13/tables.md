# Round 13: three carrier candidates, read as mocks before any build

A carrier is an existing object that travels between the two places a move joins, never a drawn line. Three were mocked on top of 1546ad4 behind a switch (the mock code is not in the repository), filmed in overlay mode, and read against 1546ad4 as it stands (the control).

- Figure: on a send a copy of the Earth's "522 km" travels to its place on the scale; on put back the card's "522 km" travels to the row's depth column.
- Dot: the row's own depth dot travels from the row to the card on a send, and from the card back to the row on put back.
- Mark: a small gold dot travels from the earthquake's point on the Earth to its tick on the scale on a send, and back on put back.

Readers are fresh subagents of the same model family as the maker: blind (shuffled letters per group, no arm named), not independent. Two readers per size per move, each ranking four strips. Send strips: 24 frames 45 ms apart, 0.50 to 1.53 s. Put back: 16 frames 35 ms apart. Scores out of 10, shown as (Reads, Weight).

Prediction before the read: figure preferred on the send by three of four; dot preferred on put back by three of four; control last in all eight reads. Result: figure on the send none of four; dot on put back two of four; control last in two of eight.

## Send

| Reader | Control | Figure | Dot | Mark | Ranking, best first | Ships |
|---|---|---|---|---|---|---|
| 1440 A | (5, 5) | (6, 6) | (6, 6) | (5, 6) | dot, figure, mark, control | dot (see note) |
| 1440 B | (6, 6) | (6, 6) | (6, 6) | (7, 6) | mark, dot, figure, control | mark |
| 390 A | (7, 6) | (5, 5) | (7, 6) | (6, 6) | control, dot, mark, figure | control |
| 390 B | (7, 6) | (5, 5) | (7, 6) | (6, 5) | control, dot, mark, figure | control |

Note: no reader saw the dot travel on a send at either size (7 px, during the line's descent), so the "dot" strip was read as a second control. At 1440 both readers marked the control down for one frame at 1.49 s in which the Earth is drawn larger; it is not known yet whether that is the page or the capture.

What readers said of the send carriers: the figure hurts (two copies of "522 km" at once, and it crosses the layer figures and the scale's heading); the mark is "the right idea" and "the true link" at both sizes but too small, too quick (about 0.2 s), and it sets off before the Earth's own figure is there. Asked for: about twice the size, 0.3 to 0.4 s, leaving the dot's centre after the figure is written, the tick appearing in the frame it lands.

## Put back

| Reader | Control | Figure | Dot | Mark | Ranking, best first | Ships |
|---|---|---|---|---|---|---|
| 1440 A | (6, 6) | (7, 6) | (5, 6) | (4, 5) | control, figure, dot, mark | control as shown; figure "on condition its path is fixed" |
| 1440 B | (5, 6) | (8, 7) | (6, 6) | (4, 5) | figure, dot, control, mark | figure |
| 390 A | (5, 5) | (6, 6) | (7, 6) | (4, 5) | dot, control, figure, mark | dot |
| 390 B | (5, 6) | (6, 6) | (7, 7) | (5, 6) | dot, control, figure, mark | dot |

What readers said: the mark is wrong for put back (it goes into the Earth, which reads as sending); the dot is the only strip at 390 "where the row's change has a visible cause" but is too small to find at 1440 and crosses "past day" and "30.7 km" on the way; the figure carries identity ("the depth figure goes home to its own column") and is the dirtiest (on place names for three frames, doubled over the row's own figure on landing). Asked for by several: a path down the gutter that touches no words; the row's outline and filled dot held until the landing; the row's figure blank until the travelling one lands; a larger dot.

Named in the control by every put back reader: the band's card place is empty for one frame (0.14 s at 390, 0.17 s at 1440). It is inside the film rule's 130 ms allowance and was introduced with the tightened fade in 1546ad4. The control was not read against the old roll-down this round.

## The rule "never over a text glyph"

From the page's own log (carrier-displacement.md): frames in which the carrier's box overlaps a text box.

| Carrier | Send 1440 | Send 390 | Put back 1440 | Put back 390 |
|---|---|---|---|---|
| Figure | 1 of 5 | 1 of 15 | 5 of 12 | 8 of 20 |
| Dot | 2 of 9 | 8 of 22 | 3 of 12 | 8 of 20 |
| Mark | 1 of 5 | 2 of 15 | 1 of 5 | 3 of 12 |

No candidate passes as mocked. At 1440 the renderer gave the send carriers only five frames, so their steps there are 80 to 170 px.

## What a 9 would need (this round)

Weight: no, eight of eight ("video or the live page"). Continuity for a travelling object: no at this spacing ("60 frames a second or a video to see lift-off and landing"). Reads, Order, Cleanliness, Truth: yes.
