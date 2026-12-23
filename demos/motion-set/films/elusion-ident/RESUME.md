# Resume note: Elusion Works ident (reflection version)

Paused. Nothing is rendering.

## State

- Idea, scene, timeline, sound and pipeline are built (see README.md). No finished film, sting or mix yet.
- Tenth pass of the look exists as key frames only, at full size:
  `evidence/2026-12-23/elusion-ident/reflection/v10-*.jpg` (opening, four, two and one frame before the
  catch, the catch, the hold, two 400 per cent crops). These have not had an independent critique.
- Independent critiques so far, frames only: v4 5.5, v6 5, v8 6, v9 6 out of 10, all "hold" or "rework".

## Worst open fault

The hold still reads as printed, not reflected, and the mark and the small word are nearly whole two
frames before the beat because each sits on one or two large faces. The catch is therefore carried by
one word. A finer fracture under the mark, or a different fracture seed, is the likely fix.

Also open: a bright fleck at one chip corner near (978, 118) in every frame; the 30 fps stepping check
on the fastest frames; lock-up comparison against the site with a stated tolerance; nobody has heard
any sound.

## Next three steps, in order

1. A sheet of three endings for the hold at full size, side by side: (a) faces exactly coplanar, name
   whole; (b) faces a hair out of plane, the reflection stepping a few pixels at each crack (current);
   (c) whole, with one bright seam crossing the mark. Choose one before anything else is rendered.
2. Fresh independent critique of the five key frames with the chosen ending. Only if it passes, render
   the film (265 distinct frames, about 75 s each at 32 samples), then the sting.
3. Finish: three mixes (A, B, C), set review numbers, hold proof, phone check, deliveries, rights.

## Commands

    cd demos/motion-set
    # the brand lock-up image (needs Chromium via Playwright)
    python3 films/elusion-ident/lockup.py out/elusion-ident/reflection/lockup.png
    # key frames only (resumable; frames on disk are kept)
    python3 films/elusion-ident/scene.py --out out/elusion-ident/reflection/film --cut film --frames 238-240 --samples 32
    # a half-size look at one frame
    python3 films/elusion-ident/scene.py --out /tmp/look --cut film --frames 264-264 --scale 50 --samples 32
    # whole film or sting: render, sound, master, delivery, review
    python3 films/elusion-ident/make.py film
    python3 films/elusion-ident/make.py sting
    python3 films/elusion-ident/make.py film --signature B --skip-render

Earlier partial renders are kept under `out/elusion-ident/reflection/archive/` (not in git).
