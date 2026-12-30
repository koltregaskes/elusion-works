# Hypocentre: note for an outside reviewer

Everything needed to judge the page without having followed its making. `REVIEW.md` beside this file has the
history of scores; this note is the short way in.

## Know this before scoring: the carrier ceiling

The page's one move is "send a row to depth, and put it back". Nothing large travels between the table and the
Earth. On a send, a dot goes down a line inside the Earth and a tick runs along the depth scale; on a put back,
a gold bar about 3 px wide runs from the card to the row. Every blind reader who was asked what would be
different in kind said the same thing first: the row or card itself should make the journey.

That form was mocked and read, not built. A card that flies to its row raised Reads to 7 and 8 and dropped
Cleanliness to 3 and 4, because it must cross the table's words
(`evidence/2026-12-26/hypocentre/strips/round-20/`). So the first judgement asked of you is on that choice:
a clean move that reads at 6 to 7, or a carried move that reads higher and is not clean.

## Three commits to compare

| Commit | What it is |
|---|---|
| `d3bb8e4` | The page before the last two changes to put back. |
| `d5850a8` | Put back: the card's lower line dims and goes with the card (no empty slot). |
| `99144b2` | Put back: the scale's mark also goes with the card. Send and reset are as in `d3bb8e4`. |

## Serve and open

The site is static. From the repository root:

```sh
python3 -m http.server 8123
# open http://localhost:8123/demos/hypocentre/
```

To see an earlier commit beside the current one, unpack it into a temporary folder and serve that (remove the
folder afterwards):

```sh
mkdir -p /tmp/hypocentre-d3bb8e4 && git archive d3bb8e4 | tar -x -C /tmp/hypocentre-d3bb8e4
(cd /tmp/hypocentre-d3bb8e4 && python3 -m http.server 8124)
# open http://localhost:8124/demos/hypocentre/
```

Add `?hic=0` to the address for the ordinary overlay; without it the page uses HTML drawn in the canvas where
the browser supports that. Both must behave the same. The earthquake list is a recorded day, so every visit
shows the same rows.

## Three moves to try, at 1440 wide and at 390 wide

Use the row "south of the Fiji Islands" (522 km deep): it is the deepest of the day and shows the most.

| Move | Keyboard | Touch | Watch |
|---|---|---|---|
| Send | arrow keys to the row, then Enter | tap the row twice | the Earth turns to the place, a dot goes down a line, a tick runs along the depth scale, then the figure appears on the Earth, on the scale and in the card |
| Put back | Escape | tap the card's close button | the card dims and goes, a gold bar runs to the row, the row takes an outline, the band says nothing is at depth |
| Reset | `+` twice to zoom, then `0` | zoom in, then "Reset view" | the view returns to the whole Earth; on the phone the depth figure stands beside its dot throughout |

## Six rows, each out of 10

10 means a person who does this for a living would be impressed; 5 means competent and visibly unfinished.

| Row | Question | A 9 means |
|---|---|---|
| Reads | Can the eye follow one thing from start to end? | One subject at every moment, large enough to find on a phone, never needing to be found again in a new place. |
| Order | Does each thing appear after what it depends on? | No label before its mark, no words before the picture they describe, nothing left describing a thing that has gone. |
| Continuity | Does anything pop, flicker, jump or change size without cause? | Every change is spread over several frames at full frame rate; nothing vanishes and returns. |
| Cleanliness | Does anything overlap, clip, or leave an empty or black box? | No such frame anywhere in the move, at either size. |
| Weight | Does the timing feel deliberate? | Long enough to see, short enough not to wait for, and it ends on its landing. This cannot be judged from stills; use the page or the clips. |
| Truth | Does the move say something true about the earthquake and the Earth? | The motion itself shows where and how deep, and the picture, the scale and the words agree in every frame. |

Please also answer, before scoring: "What just happened, in one sentence?", and after scoring: "If a studio
known for the best interface motion shipped this, what would be different in kind, not in polish?"

## Material already made

Real-time clips of the three moves in order (send, put back, send, zoom, reset), recorded on a software
renderer, so they show order and layout faithfully but not the smoothness of a real graphics card:

- `evidence/2026-12-29/hypocentre/clips/hypocentre-1440-three-moves-<commit>.mp4`
- `evidence/2026-12-29/hypocentre/clips/hypocentre-390-three-moves-<commit>.mp4`

for each of `d3bb8e4`, `d5850a8` and `99144b2`.

Latest strips and score tables:

- `evidence/2026-12-29/hypocentre/strips/round-28/` (put back, three commits read together)
- `evidence/2026-12-29/hypocentre/strips/round-27/` (mocks that were not built, and why)
- `evidence/2026-12-29/hypocentre/strips/round-26/` (reset on the phone)

## What nobody has checked

A real graphics card; Microsoft Edge on Windows; an Android phone; a screen reader; any reader outside the
maker's own model family; any person. All scores so far come from blind readers of the same family as the
maker, which makes them blind but not independent.

## Open ceiling on the put back

On a put back the card's words fade out while its gold edge travels to the row, and the band's own words
begin when the edge lands. The card cell is empty in between: 33 to 83 ms on film, measured in both modes at
both sizes. The two sets of words are never on the cell together.

Every blind reader so far has asked for more than this: the card itself should become the row. Four
versions of that were mocked and all four failed, because whatever carries the card across has to cross
live text in the list on its way. That form is not built. It is the known limit of this move, and a reviewer
who sees a way to carry the card without crossing live text has found the improvement.
