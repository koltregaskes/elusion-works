# Resume note: News Atlas explainer

## State

- Draft 4 (commit 74fe0ac) was rendered whole at full size, 1512 frames, and passed all 27 measured
  checks. Its stills, clips, contact sheets and review summary are under
  `evidence/2026-12-23/atlas-explainer/` (files named `draft4-*`).
- Draft 5 is the code as committed now. It has not been rendered whole: a full render was stopped
  at about 1200 of 1512 frames. Changes since draft 4: country names set on their own countries
  (or on water beside them), wide lines from one place fanned side by side, the opening starts on
  a drawn plate, one plain product line at each end, the locator map keeps the eight traces only,
  a two-line credit on the end card.
- Draft 5 has only been looked at as half-size stills of frames 500 and 1000. `tests/test_truth.py`
  passed on it.

## Worst open fault

Names of small countries (United Kingdom, Ukraine, Israel) do not fit on their countries at this
scale and stand off on water with a leader, up to about 100 px away. They no longer lie on another
country's land, but a cartographer would still want them closer.

## Next three steps, in order

1. Render draft 5 whole and read the review; fix anything false without loosening a threshold.
   Look hard at the fan of lines during the unroll and the lift (frames 804 to 1330), which is
   new and unmeasured.
2. Cut draft 5 evidence (the two plate clips, the end frame, contact sheets, review summary) and
   have a fresh critic grade the clips and end frame from frames only.
3. Phone-width check of the small notes (20 px now), then the delivery copy to
   `demos/motion-set/media/atlas-explainer.mp4` with a poster still.

Still unchecked: the sound by ear, a build on macOS Apple Silicon, the source's terms page
(unreachable from the build machine, so not quoted in `RIGHTS.md`).

## Commands

From `demos/motion-set/`:

    python3 films/atlas-explainer/data/build_fixture.py --check
    python3 films/atlas-explainer/tests/test_truth.py
    python3 films/atlas-explainer/tests/test_checks_catch_faults.py
    python3 films/atlas-explainer/make.py atlas-explainer --quality final
    python3 films/atlas-explainer/make.py atlas-explainer --quality final --frames 804-1330 --tag liftcheck

The whole render takes about 20 minutes on 4 cores; the review is written to
`out/atlas-explainer/final/review/`.
