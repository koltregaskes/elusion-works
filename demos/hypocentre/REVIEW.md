# Hypocentre: how a move is judged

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
