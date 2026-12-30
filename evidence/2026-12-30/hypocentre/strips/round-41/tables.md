# Round 41: joining the send's two halves, and its ending (30 December 2026)

Compared against the pushed page 7ffa715. One form won and is built in this commit: the ending as one beat.

Readers: fresh blind readers of one model family (blind, not independent), two per width, neutral letters, 24 frames at 110 ms with frame times printed, each strip cut into three sheets whose breaks repeat a frame. One read, four readers. A prediction was written before the read.

## What was tried

| Form | What differs from the pushed page |
|---|---|
| Ring closes in | The ground ring waits for the row's edge to land, then closes in from 2.6 times its size over a quarter of a second |
| Turn first | The Earth finishes turning (capped at 0.32 s) before the edge leaves the row; ring and descent follow the landing |
| Pulse along the band | A short gold pulse runs along the band's top border from the card to a point under the ring; the ring waits for it |
| Ending as one beat | The figure by the mark, the figure on the scale and the card arrive together as the dot stops, not in three steps over a third of a second |

## Ship counts

| Width | Ships | Ranking (first to last) |
|---|---|---|
| 390, reader a | ending as one beat | one beat; pulse; pushed page and ring closes in (not told apart); turn first |
| 390, reader b | ending as one beat | one beat; pulse; pushed page and ring closes in (not told apart); turn first |
| 1440, reader a | ending as one beat | one beat; pushed page and pulse (not told apart); ring closes in; turn first |
| 1440, reader b | ending as one beat | one beat; ring closes in; pulse; pushed page; turn first |

Ending as one beat: 2 of 2 at 390, 2 of 2 at 1440. No other form was shipped by anyone.

## Scores (390 a, 390 b, 1440 a, 1440 b)

| Row | Pushed page | Ring closes in | Turn first | Pulse | One beat |
|---|---|---|---|---|---|
| Reads | 6, 6, 6, 5 | 6, 6, 6, 6 | 6, 5, 5, 5 | 7, 7, 6, 6 | 6, 7, 7, 6 |
| Order | 6, 6, 7, 6 | 6, 6, 6, 7 | 7, 6, 5, 7 | 6, 7, 7, 6 | 6, 7, 7, 7 |
| Continuity | 6, 6, 6, 6 | 6, 6, 6, 6 | 6, 6, 6, 6 | 6, 6, 6, 6 | 7, 7, 7, 6 |
| Cleanliness | 6, 7, 7, 7 | 6, 7, 6, 7 | 6, 7, 7, 7 | 6, 7, 7, 6 | 6, 7, 7, 7 |
| Weight (from stills) | 6, 6, 6, 6 | 6, 6, 6, 6 | 5, 4, 5, 5 | 6, 6, 6, 6 | 7, 7, 7, 7 |
| Truth | 7, 7, 7, 7 | 7, 7, 7, 7 | 7, 7, 7, 7 | 7, 7, 7, 7 | 7, 7, 7, 7 |

Weight is read from stills and cannot reach 9 that way; every reader said so.

## What the readers said

- Ending as one beat: "everything confirmed at once"; done about 0.2 s sooner; Weight 7 from all four against 6 for the pushed page.
- Turn first: last with all four. Nothing answers the key at the row for a third of a second, the Earth moves before its cause, and the whole move ends latest (about 1.9 to 2.05 s against about 1.75 s).
- Ring closes in: not told from the pushed page at 390; at 1440 one reader saw it as a dark ring blinking on the rim.
- Pulse along the band: seen by three of four and worth a point of Reads to three, but it "runs sideways along the card top and stops" short of the Earth; at 1440 it is too small to be sure of and one reader took it for a stray mark.
- All four, of the form they would ship: nothing carries the eye from the band to the Earth. That fault is not closed by this round.
- All four, asked what would be different in kind: the earthquake as one object from row to card to the dot that sinks; the Earth's turn as the thing that brings the place round; the scale and the cutaway as one ruler.

## Prediction against result

| Predicted | Result |
|---|---|
| One beat first or second with 3 of 4; Weight one point over the pushed page | First with 4 of 4; Weight 7 against 6 from 4 of 4. Held, and understated |
| Turn first divides: Order up, Weight down; shipped by at most 1 | Shipped by none and last with all four. Weight down from 4 of 4; Order up from only 2 of 4 and down from 1. Half held |
| Ring closes in and pulse each told from the pushed page by at most 1 of 4 | Ring: held (told apart as a move by 1, and for the worse). Pulse: missed; 3 of 4 saw it and gave it a point of Reads |
| One reader calls the pulse decoration | One called it a stray mark. Held |
| No form reaches Reads 8 | Held; best is 7 |

## What was built

The ending as one beat, alone. A check was written first: the card is in its place within a fifth of a second of the dot stopping, by the page's own frame clock. It fails on the pushed page in every mode and width (card due 325 ms after the stop) and passes on this build (175 ms), eight runs each way.

Not built: turn first, ring closes in (both lost). The pulse is not built either: it helped Reads at 390 but stops short of the Earth and does not read at 1440, so as mocked it is half a link. A link that reaches the ring is the next thing to mock.

## Pictures

- `390-send-built.jpg`, `1440-send-built.jpg`: the built page, overlay mode, 0 to 1.65 s.
- `canvas-390-send-built.jpg`: the built page, canvas mode.
- `390-send-before-0.9-to-1.7s.jpg`: the pushed page's ending, for comparison (scale figure 1.32 s, card outline and figure 1.43 s, sentence and row 1.54 to 1.65 s).

## Not verified

- A real GPU, Edge on Windows, an Android phone. On this software renderer the full-size Earth is rebuilt about 1.2 s after the turn ends and cross-fades in at about 1.75 s; two readers noticed that frame. On a real GPU the base is expected to be drawn in one frame at the end of the turn; that has not been seen.
- No reader outside this model family has read this round.
