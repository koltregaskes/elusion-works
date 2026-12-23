# Object film: build state

Paused on 23 December 2026 at 19:35 UTC. Nothing is rendering.

## State

- The film is 600 frames at 24 fps. Two looks are at final quality as single frames: the hero (frame 560) and the macro (frame 50). Both are in `evidence/2026-12-23/`.
- The three-second macro shot (frames 16 to 87) was rendered as far as frame 48. Those 33 frames, with sound, are `evidence/2026-12-23/axy-macro-newlook-partial-f16-48.mp4`, with a contact sheet and the measured review beside it. Rendered frames are not kept in git, so the shot has to be rendered again from frame 16.
- The float, assembly and iris shots (roughly frames 120 to 480) are placeholders and have not been designed.
- Sound is built and metered (-14.2 LUFS, true peak -1.6 dBTP on the partial) but has never been heard by a person.

## Worst open fault

The macro shot. On the partial clip the review flags one block that jumps between frames 30 and 31, and the contact sheet shows a darker rectangle in the blurred upper left of the ring. It looks like the lens-blur step (`lib/dof.py`) changing its tiling or radius bin from one frame to the next. Outside reviewers also scored the macro frame lowest: the knurl still reads more as card than cut brass.

Two smaller items on the same clip: `sync_cues` reports false because no hard sound cue falls inside frames 16 to 48, so that check had nothing to measure; and `no_pops` is false for the block above.

## Next three steps, in order

1. Find and fix the block jump in `lib/dof.py` (render frames 30 and 31 only, difference them, look at the depth pass at that block). Add a check to the review's self-test so the same fault cannot pass again.
2. Apply the hero changes that were tried only as previews, then render frame 560 at final quality and compare with the current still:
   - aperture ring: 84 shallow round flutes, 0.26 mm deep, eased out at both ends, in place of 60 square teeth 0.55 mm deep;
   - brass base colour (0.68, 0.46, 0.20), front rim (0.71, 0.49, 0.21);
   - hero key strip size (5.0, 0.85) at gain 1.5; fill beside the camera at gain 1.7.
3. Render the macro shot, frames 16 to 87, at final quality, run the review, and look at the contact sheet and back-to-back frames for shimmer on the knurl before anything else is rendered.

## Commands

From `demos/motion-set/`, in a Python environment with `bpy`, `numpy`, `scipy` and `pillow`, and `ffmpeg` on the path:

```
# one frame at final quality
python films/axy-instrument/scene.py -- --quality final --frames 560-560 --out out/axy-instrument/still

# the macro shot (resumable: finished frames are kept; about 2.3 minutes a frame on four CPU cores)
python films/axy-instrument/scene.py -- --quality final --frames 16-87 --out out/axy-instrument/final/frames

# master, sound, delivery and measured review from frames already rendered
python make.py axy-instrument --quality final --frames 16-87 --skip-render --tag gate2-clip

# the whole film in one command
python make.py axy-instrument --quality final
```

A frames folder is stamped with a hash of the scene sources. After any change to `scene.py`, `timeline.py`, `lib/easing.py` or `lib/dof.py`, start a new frames folder.
