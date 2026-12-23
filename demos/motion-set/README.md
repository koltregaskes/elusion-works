# Motion set

Five short films, each in a different discipline of motion design, each with original synthesised
sound. Films are built from source by one command and reviewed by a measuring harness before anyone
looks at them.

| # | Film | Discipline | Status |
|---|------|------------|--------|
| 1 | Axy Lusion object film | Photoreal 3D (Blender Cycles) | First sample: one final still and a three-second motion test |
| 2 | Titles in ink and flat colour | Graphic novel, on twos | In progress on branch `quality/motion-ink-titles` |
| 3 | Elusion Works ident | Kinetic type | In progress on branch `quality/motion-elusion-ident` |
| 4 | News Atlas explainer | Information design | In progress on branch `quality/motion-atlas-explainer` |
| 5 | Rooms OS launch film | Interface | In progress on branch `quality/motion-rooms-launch` |

## Build

```
pip install bpy numpy scipy          # Blender as a Python module; ffmpeg must be on the PATH
python demos/motion-set/make.py axy-instrument --quality preview
python demos/motion-set/make.py axy-instrument --quality final
python demos/motion-set/make.py axy-instrument --quality final --frames 16-87 --tag gate2-clip
```

The same command runs on Linux and on macOS. Blender uses a GPU if it can see one (Metal on Apple
Silicon) and the CPU otherwise. Renders are resumable: finished frames are kept.

Outputs go to `demos/motion-set/out/` (ignored by git): frames, a 10-bit ProRes 422 HQ master, an
H.264 delivery made from the master, and a review folder with a contact sheet, 200 per cent crops,
back-to-back frames and `*-review.json`.

## Layout

- `lib/easing.json` is the only place a motion curve is defined. Films use curves by name.
- `films/<name>/timeline.py` is the single clock for a film: shots, moves and sound cues in whole frames.
- `films/<name>/scene.py` builds and renders the picture; `films/<name>/sound.py` synthesises the sound from the same timeline.
- `lib/finish.py` finishes (halation, vignette, grain, dither), masters, normalises loudness and encodes. A film can set `FINISH = {"grain": 0, "halation": 0, "vignette": 0}` (any subset) in its timeline for a clean finish; the dither always stays.
- `lib/review.py` measures. Its thresholds are read-only once written.
- `RIGHTS.md` lists everything not made here, with source and licence.

## Rules the set holds itself to

- The frame number is the only clock. Seeds are fixed.
- No library default easing. Overshoot comes from springs.
- Sound cues are placed from the picture timeline, so sync is by construction, and a test fails if it drifts by more than a frame.
- A check with nothing to measure fails.

## Building the whole set (planned, not built yet)

Each film keeps its own build script with the same arguments (`<film> --quality preview|final [--frames a-b] [--tag t]`),
because the picture engines differ. The set command will sit on top of them:

- `python demos/motion-set/make_set.py --quality final` runs each film's build in turn, stops at the first failed review, and copies each delivery to `media/<film>.mp4` with a poster frame.
- Every film is normalised by the same routine in `lib/finish.py` (-14 LUFS, true peak at or under -1 dBTP), and the set command re-measures all five deliveries and fails if any two differ by more than 0.5 LU.
- `index.html` lists the five films in running order from one small data file written by the set command (title, discipline, duration, poster, state), with one player that moves to the next film when one ends. It never autoplays the first.
- A film joins the set page only once its own review passes and it has been looked at.
