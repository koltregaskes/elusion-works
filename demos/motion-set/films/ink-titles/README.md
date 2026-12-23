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
A report only counts where the frames either side agree with each other, so something passing behind
an edge is not called a fault; the cost is that a one-frame fault inside fast-changing picture can be
missed. Its floor: a blob of about four by four pixels, or any mark of forty pixels or more.

`value_masses.py FRAME.png [x,y,w,h] [OUT.jpg]` measures how a frame groups in perceptual lightness
(Oklab L): share of the frame per band, the focal step against its surround, and a grey and a
four-level picture for the squint test. It is a guide for the eye, not a pass or fail.

`strobe_check.py [FIRST LAST] [--rule-off]` proves that no row of equal posts strobes under the camera:
wherever posts are drawn as separate marks, each moves less than a third of the spacing to its
neighbour from one frame to the next. Where the move is faster than that, the scene holds the bay as
one tone (`scene.held_k`). Its own test is `--rule-off`, which draws every post and must fail.

`sound_check.py MIX.wav [CUES.json]` proves the mix survives a small speaker: share of energy under
120 Hz, loss through a 150 Hz high-pass, loss in mono, and how far each corridor footstep rises above
the bed.

## Faults these checks have found (each is now fixed at its cause)

- A cloud arriving whole in one frame: clouds are brushed on from one end.
- A bright one-pixel halo on soft edges over the sky: the drawing was read back with straight alpha
  and composited as premultiplied.
- A bright row where two sea bands met: bands now overlap instead of meeting.
- Swell bands laid out on the screen, sliding over the water: they are fixed on the water.
- Sky bands changing colour in place as the wide view opened: the bands now rise from the horizon.
