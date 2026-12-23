# News Atlas explainer

About 50 seconds, no voice. One real day of machine-coded world news (GDELT, Tuesday 22 December
2026, UTC) is drawn on a globe; the globe opens into one flat equal-area map; the eight busiest
lines between countries leave the map and become the bars of one chart. Every line keeps its
colour and is on screen from the frame it is drawn to the last frame.

## Rebuild

    python3 films/atlas-explainer/make.py atlas-explainer --quality preview
    python3 films/atlas-explainer/make.py atlas-explainer --quality final
    python3 films/atlas-explainer/make.py atlas-explainer --quality final --rebuild-fixture

Run from `demos/motion-set`. The last form downloads the 96 source files and the coastlines again
(into `out/cache`, not kept in git) and rebuilds `data/fixture.json` before rendering.
`--frames a-b --tag name` renders part of the film. Output goes to `out/atlas-explainer/<quality>/`:
a 10-bit ProRes master, an H.264 delivery with three alternative mixes (A balanced, B dry, C warm),
and the review report with contact sheets.

This film has its own `make.py` with the same arguments as the set's. Reason: the set's finishing
adds grain, halation and a vignette, which would blur small lettering and make a held chart move;
and this film is drawn by its own renderer rather than the set's 3D scene path.

Needs Python 3 with numpy, scipy, skia-python, uharfbuzz and fontTools, and ffmpeg. On Linux
skia-python also needs the system packages `libegl1` and `libgl1`. Nothing uses a GPU or a browser,
and nothing is specific to Linux; it has not been run on macOS.

## Files

- `data/build_fixture.py`, `data/fixture.json`, `data/sources.json`: the day reduced to counts; `--check` rebuilds and compares.
- `timeline.py`: the one clock for picture and sound: shots, holds, cues.
- `proj.py`, `geo.py`: one projection family (orthographic to oblique Hammer; Lambert azimuthal for the enlarged plate and its inset), coast and distance-to-coast fields; 1:10m coast and boundaries for the enlarged area only.
- `scene.py`: every frame as a pure function of the frame number. `lettering.py`: shaped text, whole glyphs.
- `sound.py`: synthesis; the rules that turn data into sound are stated at the top.
- `review_atlas.py`: the measured floor for this film, on top of the set's `lib/review.py`. `tests/test_truth.py`: chart values recomputed from the fixture.
- `BOARD.md`: references and the floor. `RIGHTS.md`: sources and licences.

## What the data is

Counts of records that software extracted from news reports. They measure coverage, not what
happened; they are not verified, and one happening can be recorded more than once. A line joins
one marker point in each of two countries (rule in `data/build_fixture.py`) only as a way of drawing
the pair; it is a count, not a route, and has no direction. Country codes are the source's; names,
marker points and coastlines are Natural Earth's.
