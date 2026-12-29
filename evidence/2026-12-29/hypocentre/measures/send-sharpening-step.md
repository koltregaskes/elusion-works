# Send: how much of the Earth's sharpening one frame may carry

Check: "the Earth comes sharp over several frames, never in one; no frame brings more than 0.45 of the change" (canvas, 1440 wide, test machine drawing at about 36 ms a frame).

## Before (0a9ec04), 20 runs, largest step in each

0.30 0.31 0.31 0.31 0.31 0.32 0.32 0.32 0.32 0.33 0.34 0.34 0.35 0.35 0.35 0.36 0.37 0.42 0.43 0.52

One run in 20 over the bar, three over 0.40.

## Cause

The page, not the measure. The mix from soft to sharp followed the wall clock over 220 ms, so a single late frame carried as much of the change as it was late.

## Change

The mix now runs on its own clock, which any one frame moves on by 55 ms at most (a quarter of the change). A late frame makes the sharpening end later; it no longer makes it jump.

A first cap of 40 ms read 0.23 in 8 runs of 8, but on a machine drawing 15 frames a second it stretched the sharpening after "reset view" past the time that move is given, and two checks on that move failed. 55 ms keeps that case at four frames, as before the change.

## After (cap 55 ms), 12 runs, largest step in each

0.32 0.32 0.32 0.32 0.33 0.33 0.33 0.33 0.33 0.33 0.33 0.33

Five frames carry the change in every run; all 31 film checks on this canvas passed in all 12.
