# Hypocentre: review note

For a reviewer who has not seen the page. The first half says what is built, how it last scored, what readers
still fault, and what nobody has checked. The second half is the protocol the scores came from.

## Judge this first: what carries the earthquake

The page's one move is "send a row to depth, and put it back". On put back, what travels from the band to the
table is a small gold bar; the card fades where it stands and the row lights when the bar lands. In every round
that asked, readers said the same thing: the earthquake should be one object that travels (7 of 8 in round 21,
3 of 3 in round 22). Put back has never read above 7 with the bar.

The alternative was mocked and read, not built: the card itself flies to its row and lands as the row
(`evidence/2026-12-26/hypocentre/strips/round-20/mock3-putback-390-card-flies-to-its-row-landing.jpg`, and the
1440 strip beside it). It raised Reads from 5 and 6 to 7 and 8 and dropped Cleanliness from 6 to 8 down to 3 and 4,
because a flying card must cross the table's words. Two of four readers preferred it, both at 390. This is the
known ceiling of the design as built, and the first thing an outside reviewer should weigh: is a clean bar that
reads at 6 to 7 right, or a flying card that reads at 8 and is not clean?

## What is built

A seismologist's desk. A dense, keyboard-first table of the past day's earthquakes sits beside a cutaway
Earth drawn in WebGL. Choose a row and press Enter (or tap it twice): the row leaves the table, a card for
it stands in a band under the Earth, and a mark goes down from the ground to the earthquake's true depth on
the cut face, with the same depth marked on a scale in the band. Escape puts it back. The view can be turned,
zoomed and reset, and the P and S waves of a chosen earthquake can be followed through the Earth.

- Two ways of drawing, with the same functions: the table drawn inside the canvas (where the browser
  supports HTML in canvas), and an ordinary overlay (`?hic=0`).
- Static files, no framework, no third-party requests. The feed is a recorded day of public data
  (see LEDGER.md for sources and licences).
- Nine suites guard it (`tools/lint-craft.mjs` and eight `tools/test-*.mjs`), most reading pixels from
  film of the page. All nine pass on the commit this note ships with.
- Real-time clips at 1440 and 390 wide are in `evidence/2026-12-26/hypocentre/clips/`, with a note on how
  smooth the recording machine was.

## Last scores

Every score below is from blind readers of the same model family as the maker. They are blind, not
independent: no other model family and no person has scored the page yet. Scores are out of 10, two
readers per size, from film strips (stills in sequence), so Weight is a judgement of timing from stills
and has never been scored from motion.

| Row | Send 1440 | Send 390 | Put back 1440 | Put back 390 | Reset 1440 | Reset 390 | Zoom 1440 | Zoom 390 |
|---|---|---|---|---|---|---|---|---|
| Reads | 7, 7 | 7, 7 | 6, 6 | 6, 6 | 7, 7 | 7, 8 | 7, 7 | 7, 7 |
| Order | 6, 7 | 8, 8 | 7, 7 | 7, 6 | 6, 7 | 7, 7 | 7, 7 | 6, 6 |
| Continuity | 7, 7 | 6, 5 | 6, 6 | 5, 5 | 6, 6 | 7, 7 | 5, 6 | 5, 5 |
| Cleanliness | 8, 6 | 6, 6 | 7, 6 | 5, 5 | 6, 6 | 6, 6 | 6, 6 | 6, 6 |
| Weight (stills) | 6, 6 | 6, 6 | 6, 6 | 6, 6 | 6, 7 | 6, 7 | 5, 7 | 6, 6 |
| Truth | 7, 8 | 8, 8 | 6, 6 | 6, 6 | 7, 7 | 6, 6 | 7, 7 | 6, 7 |

Send and put back: round 21 (`evidence/2026-12-26/hypocentre/strips/round-21/tables.md`). Reset: round 9;
zoom: round 8 (`evidence/2026-12-25/hypocentre/strips/`). The page has changed a little since each
reading. Put back and send were read again as pushed in round 22 (three readers, the page preferred to the
earlier preview each time, Reads 6, 7 and 7). The reset was read in round 23
(`evidence/2026-12-28/hypocentre/strips/round-23/tables.md`): at 390 the changed reset won (Reads 7 and 6,
Continuity 4 to 6, Weight 5 to 7); at 1440 it lost, so a wide screen keeps the old figure behaviour with the
shorter turn, a combination that has not itself been read. On put back the band's words now wait until the
card is fully out; that change is guarded by a check and has not been read.

Nothing has scored above 8 on any row, and no move has a row of 8s. Over twenty-one rounds the scores
moved from 4 to 6 into 6 to 8 and then stopped. Three larger changes of idea (a flying card, among others)
raised Reads to 7 and 8 and dropped Cleanliness to 3 and 4, and were not built.

Round 24 read the page at 7ab90bf against the page at 078d763 on put back, send and reset at both sizes
(`evidence/2026-12-29/hypocentre/strips/round-24/tables.md`). The newer page was preferred by 10 of 12 readers;
7 of 8 where the readers named the change that was made. Still open from it: one empty frame in the band on put
back at 1440, the phone depth figure jumping to its dot on reset, and a first frame on reset at 1440 that the
film rule passes and readers do not see.

Round 25 (29 December, fourteen fresh blind readers) read the page at fb2d077 against the page at 078d763 and
is recorded in `evidence/2026-12-29/hypocentre/strips/round-25/tables.md`. The newer page was preferred 4 of 10:
it wins the phone reset and the phone send, and loses put back at both widths and the reset at 1440. Its band
hand-over on put back and its boxed depth figure over the Earth picture on a phone are named as faults by every
reader who saw them. The 1440 reset strips differ at the start by a sampling edge of 3 ms, measured and written
up there. A still-point reset was read as a draft only and is not built.

Round 26 (29 December, `evidence/2026-12-29/hypocentre/strips/round-26/tables.md`): the reset head start and the
low put back hand-over were taken out again, since readers faulted both, and the two checks that had demanded them
were removed. What was kept is one change at phone width: the depth figure stands beside the dot in every view. Six
blind readers of the same model family compared that page with the one before it: preferred 4 of 6, clearly on reset
(2 of 2) and one each way on send and put back, where the figure beside the earthquake gains Truth and its dark box
over the picture loses Cleanliness. Three forms of the figure were mocked and read before building; the form with no
box was ranked first by nobody, so nothing was built and the box fault stays open.

Round 27 mocked three changes as strips and read each against d3bb8e4 before anything was built. Only one won
its mock read (2 of 2): on a put back the card's lower line now dims and goes with the card on a ground that
stays whole, in place of fading early and leaving an empty slot. Mocks that made room for the earthquake's figure
on the phone's depth scale (four forms), moved the phone's depth figure below the dot, or spread the send's ending
over three beats each won 1 of 2 or fewer and were not built. Read against d3bb8e4 after the build, the put back
was preferred by 2 of 4 readers: cleaner and smoother for 3 of 4 and worse for none, but 2 of 4 mark its order
down, because the lower line's words now stay for about 0.15 s after the mark they describe has left the scale.
Tables and strips are in `evidence/2026-12-29/hypocentre/strips/round-27/`.

Round 28 read one more mock for that fault, three strips together: the scale's mark waits and goes with the card
and its words. Both readers ranked it first, then d5850a8, then d3bb8e4 (Order 7 against 5 to 6 and 4 to 5;
Cleanliness 6 to 7 against 6 and 4). It is built as 99144b2. `OUTSIDE-REVIEW.md` beside this file is the short
way in for a reviewer from outside.

## What readers still name

- Put back: what travels is a small gold bar, not the card; the card fades where it stands (4 of 4).
- Put back: the bar waits from about 0.14 to 0.21 s and then covers most of the way quickly.
- Put back: a faint ring or line stays on the Earth at rest.
- Send: the figures land in three places within a quarter of a second after a slow end to the descent.
- Send: the card says "going to its depth" before anything moves.
- Send: "522 km" on the Earth sits at the ground end of the line, not at the earthquake.
- Send: "410 km 522 km 660 km" is crowded on the scale; at 390 the scale's tick is a hairline.
- At 390 the Earth's picture was said to sharpen in one frame during a send. Measured on film after a reset
  it comes into focus over about 0.2 s (six steps), and a check now fails if it is ever done in one; the send
  has not been measured the same way.
- Reset: readers said nothing moves for the first one or two frames. On film the first frame shown after the
  key (46 to 96 ms after it, by renderer) already holds 7 to 8% of the move, and a check holds it there; the
  wait before that frame is the renderer's, not the page's.
- Reset at 390: the depth figure was unreadable for about two frames while it changed ends of its line (4 of 4).
  It now slides to its place beside the mark and can be read all the way; a check finds its shape on film in
  every frame. The slide has not been read.
- After put back a blue dot, a thin violet line and a faint ring stay on the Earth. They are not left over: the
  Earth draws the earthquake of the row under the cursor that way, sent or not. Readers took it for a leftover
  twice; it is unchanged.
- Send: the line lands at about 1.3 s and the figure, the card's words and the tick follow within 0.2 s. Readers
  called the ending bunched after a slow descent. Measured, not changed: a different ending would need to be
  mocked and read first.
- Asked what a studio known for interface motion would do differently in kind, 7 of 8 readers said the card
  and the row should be one object that travels and reshapes.

## Not verified

- Feel and smoothness on a real graphics card. Everything was filmed on a software renderer; the 1440 clip
  runs at 12 to 30 frames a second on that machine.
- Microsoft Edge on Windows, and any Android phone. Only Chromium on Linux was used.
- A screen reader. Roles, names and focus order are tested by script only.
- Any review by a person, or by a model of another family.
- The numbers in the measured floor (load weight, timing under throttling) on real hardware.

## Protocol: how a move is judged

This page is judged in motion, from film, not from stills and not from what the page reports about itself.
This file fixes the questions before anyone looks, so that two readers can be compared and so that a new
design is judged by the same rows as the one it replaces.

## Material

- A move is shown as a strip: frames at a fixed interval (200 ms unless stated), each stamped with its time,
  at 1440 wide and at 390 wide.
- A reader sees strips under neutral letters only. The reader is not told which strip is the current build,
  how any strip was made, or what the maker prefers.
- A reader has not seen the page before and is given one paragraph saying what the page is for.
- Two readers for each size. A reader's rows are reported as given, never averaged away or reworded.
- The maker's own look at a strip is recorded separately and is never counted as a reader.

## First question, before any scoring

"What just happened, in one sentence?" The answer is kept word for word. A move whose sentence does not
name the right thing (which earthquake, where it went, what the Earth did) has failed, whatever its scores.

## Rows for a move, each out of 10

10 means a person who does this for a living would be impressed; 5 means competent and visibly unfinished.

| Row | What is asked |
| --- | --- |
| Reads | Can the eye follow one thing from start to end, with no cut it has to explain to itself? |
| Order | Does each thing appear after the thing it depends on, never before (a label before its mark, words before the picture they describe)? |
| Continuity | Does anything pop, flicker, vanish and return, jump, or change size without cause? |
| Cleanliness | Does anything overlap, clip, or leave an empty or black box, in any frame? |
| Weight | Does the timing feel deliberate: long enough to see, short enough not to wait for? |
| Truth | Does the move say something true about the earthquake and the Earth (where, how deep), rather than decorate? |

A blind comparison also asks: "Which strip would you ship, and what is the one thing wrong with it?"

## Rows for the whole page (used by a full critique on film)

Row to depth in motion; the Earth; the band under the Earth; wave replay look; wave replay truth; type and
spacing; colour; phone layout; 1024 layout; turn, zoom and reset in motion; put back in motion; first ten
seconds overall. Each fault is given with its file, its frame time, where on the screen, and whether a
client would notice at once.

## What follows from a reading

- A row that does not move in two rounds of fixes is a design question, not a defect list: the move is
  redrawn as strips and chosen blind before anything is built.
- Every fault a reader can point at that a script could measure becomes a check, seen to fail on the build
  that had the fault before the fix goes in. A fault seen on film that no check covers is recorded as such.
- Only a design that wins its blind comparison is built. The losing strips are kept beside the winner.

## Limits

The films are recorded on a software renderer. They show order, continuity, layout and truth; they do not
show the smoothness of a real graphics card, and no row is marked down or up for frame rate.

## A measurement that is not a gate

`tools/test-clock.mjs` reads film frames of each move and reports whether every part starts with the key,
stops with the camera, changes evenly and is never idle. It is kept as a measurement only. A build that
passed all 176 of its checks was ranked last for the send by every blind reader in round 4, and the build
the readers chose passes about 128. Readers reward an order that reads as true (the mark goes down before
its figure is given), figures that stay attached to what they name, and an even pace; they do not reward
everything moving at once. Its result is recorded with the evidence and never decides whether a build is kept.
