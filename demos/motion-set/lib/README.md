# Shared library

Everything a film in this set needs that is not the film itself. Each file does one job and states what it proves. A new film should start here and add only its own scene, timeline and sound.

All commands run from `demos/motion-set/`.

| File | What it is | What it proves | How to run or use it |
| --- | --- | --- | --- |
| `easing.json`, `easing.py` | Every easing curve and spring in the set, each with a name and a note on when to use it. | No motion uses a library default: a film can only ask for a curve by name, and an unknown name raises. | `from lib import easing as E`, then `E.ease("glide", t)`, `E.spring("seat", seconds)`, `E.seg(frame, start, end, "rack")`. |
| `dof.py` | Lens blur built from a depth pass, with a nine-blade aperture shape. | Out-of-focus areas are clean without the cost and blotching of blur rendered in camera. | `lens_blur(rgb, z, focus, fstop, lens_m, sensor_m)` on a sharp linear frame and its depth. |
| `finish.py` | The finish: halation, vignette, seeded grain, dither, 10-bit master, loudness normalise, H.264 delivery. | Every delivery comes from the master, grain repeats exactly for a given frame number, and the mix lands at -14 LUFS with true peak at or under -1 dBTP. | `master(frames_dir, first, last, fps, out_mov, look=...)`, `normalise(wav_in, wav_out)`, `deliver(master, wav, out_mp4)`. A film may set its own look with `FINISH = {...}` in its timeline. |
| `synth.py` | Sound made in code: envelopes, filters, struck-metal modes, reverb, a mixer that places cues by frame, a limiter and a true-peak meter. | Every sound is original and every cue sits on a frame taken from the picture timeline. | Used by each film's `sound.py`. |
| `review.py` | The measured review of a finished file: size, frame rate, black and frozen frames, flicker, pops, fireflies, loudness, true peak, silence, picture-to-sound sync, plus contact sheets and zoomed crops. `value_masses()` gives the share of a frame in shadow, middle and light. | A delivery meets the measured floor, or the report says which line failed and where to look. Drawn films use a one-frame fault scan in place of the render-noise checks. | `python make.py <film> --quality final --frames a-b --tag <name>` writes `review-<name>.json` and sheets beside the delivery. |
| `selftest.py` | Fault injection for the review: it adds a flash, a bright speck and a three-frame sound slip to a good file. | The review is not vacuously true: each injected fault must flip its own check. | `python lib/selftest.py <delivery.mp4> <mix.wav> <transients.wav> <cues.json>` |

## Rules the library enforces

- **One clock.** The frame number is the only source of time. Picture, sound cues and the review all read the film's `timeline.py`.
- **One source per frame folder.** A film's `scene.py` stamps each frames folder with a hash of its sources and refuses to add frames from different sources, so a look change can never be spliced into a shot.
- **Thresholds are fixed.** The review's limits are constants at the top of `review.py`. Checks may be added; limits are not loosened.

## Starting a new film

1. Copy the layout of `films/axy-instrument/`: `timeline.py` (shots, beats, cue frames), `scene.py` (renders frames), `sound.py` (writes the mix and a cue list).
2. Name every curve you need in `easing.json`.
3. Render one frame at final quality and look at it at 200 per cent before rendering a shot.
4. Run `make.py` on a short range and read the review before rendering the rest.
