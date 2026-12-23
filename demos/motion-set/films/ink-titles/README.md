# Ink titles: "The Long Corridor"

A thirty-second title sequence drawn entirely in code: ink line on twos under a camera on ones.

## Build

    pip install numpy scipy skia-python fonttools opencv-python-headless
    python3 demos/motion-set/films/ink-titles/make.py --quality preview
    python3 demos/motion-set/films/ink-titles/make.py --quality final --frames 200-271 --tag gate2-clip

ffmpeg must be on the path. On Linux, skia-python also needs `libegl1` and `libgl1`. Not yet built on
macOS; the wheels there should need nothing extra.

The film has its own `make.py` (same arguments as the set's, plus `--mix A|B|C`, `--jobs`,
`--no-cadence`) because it does not use the set's renderer. Rendering is resumable: frames already on
disk under `demos/motion-set/out/ink-titles/<quality>/frames` are kept.

## Checks

`ink_review.py` adds drawn-film checks to the set's review: thinnest line, unique frames per second
for the pen and for the camera (each counted with the other clock frozen), type stillness, flat
colour, the hold, and one-frame faults.

`one_frame.py` replaces the set's block-pop and firefly detectors, which are tuned for render noise
and fire on any hard line moving across a block. It reports a mark that is added or missing for
exactly one frame. `one_frame_proof.py FRAMES FIRST LAST OUT` proves it on real frames: silent on the
clean clip, and it must catch an injected deleted line, recoloured flat and four-pixel speck.
