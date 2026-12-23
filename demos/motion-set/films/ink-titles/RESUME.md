# Ink titles: where the work stands

## State

- The whole 30 second film renders from one command and exists as a 10-bit master with three sound
  mixes (A score, B place alone, C with pulse). Render tag `final5`.
- Review clips, stills and a phone-width sheet for this pass are in
  `evidence/2026-12-23/ink-titles/` (files starting `pass7-`).
- Checks run on this render: `strobe_check.py` passes (worst post moves 0.316 of its spacing, limit
  one third; fails with `--rule-off` as it should). `sound_check.py`: mixes A and C pass, mix B is
  one point over the low-energy limit (0.61 against 0.60).
- Not yet run on this render: the one-frame fault check, flats, hold and loudness report
  (`final5-ink-review.json` was not written; the run was stopped during that step). The cadence
  count has not been run on any recent render (`--no-cadence` was used).
- `demos/motion-set/media/ink-titles.mp4` and its poster are not written yet.

## Worst open fault

The line still reads in places as an outline round a model: even weight on the title-card piers,
round blobs at post corners, the same tick and window marks on every pier, and no solid blacks
placed by design. An independent read of the frames before the last pass scored the film 5 out
of 10 for this reason above all.

## Next three steps, in order

1. Finish the checks on `final5` (the command below resumes; frames are kept) and fix any
   one-frame report at its cause.
2. One inking pass on a single still (frame 700), then frame 330: break lines on the lit side,
   weight by overlap, place solid blacks in the shadow side, vary the marks. Only then re-render.
3. Second independent read from frames only; then write the delivery file and poster, and bring
   mix B under the low-energy limit.

Smaller open items: the walker is hard to find in the title card; lamp reflections at the bottom
of the title card read as a dotted line; `RIGHTS.md` and the pull request text need a refresh.

## Title card notes received before the pause (not started)

- The boxed title reads as a label on the sky; make the title part of the world. Rough three
  versions on one sheet before choosing: painted along the parapet in perspective; large letters
  standing in the water, reflections first; cut out of the sky bands. An independent read picks.
- Letter the small line with the same weight and confidence as the pier outlines, or use one line.
- Give the sky right of the viaduct one quiet second anchor.
- Show the strobe answer as a three second clip (frames 200 to 272), not a still.
- The accessibility checks on the pull request fail at several heads; not yet looked into.

## Commands

    python3 demos/motion-set/films/ink-titles/make.py --quality final --tag final5 --no-cadence
    python3 demos/motion-set/films/ink-titles/strobe_check.py
    python3 demos/motion-set/films/ink-titles/sound_check.py MIX.wav CUES.json
    python3 demos/motion-set/films/ink-titles/sound.py OUT.wav 0 719 --mix B

Frames and masters live under `demos/motion-set/out/ink-titles/final/` (not in git). Earlier
renders are kept beside them in folders named `frames-...`.
