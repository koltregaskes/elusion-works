# Rooms OS launch film

One cursor opens every room. The interface is flat until a panel swings on a hinge, like a door, into a lit room.
60 frames a second, 1920 x 1080, 90 beats a minute (one beat is 40 frames).

## Build

    python fetch_assets.py                      # once: CC0 textures and one model into out/cache/polyhaven
    python ../../make.py rooms-launch --quality preview --frames 0-600
    python ../../make.py rooms-launch --quality final --frames 300-479
    python checks.py                            # film checks that need no rendered frames

Needs Python 3.11+, `pip install bpy numpy scipy pillow`, Node with Playwright and its Chromium, and ffmpeg.
Nothing here is specific to Linux; the same commands are meant to run on macOS on Apple Silicon (not yet run there).
Only frames 0 to 719 are built so far (`timeline.BUILT`).

## How a frame is made

- `timeline.py` holds every frame number and every sound cue. `anim.py` turns a frame number into a state: cursor,
  tiles, camera, door angle, words on the wall panel. Every curve and spring is named in `easing.add.json`.
- `ui/` is a page that draws a state and has no clock. `capture.cjs` photographs it with Chromium at twice the output size.
- The interface is a wall in a real set: 1 CSS pixel is 4 mm, seen by a 32 mm lens. While the wall is in view the camera
  only slides, so the page itself is drawn at the camera's projection and stays vector-sharp. `room.py` renders the door,
  the frame and the room through the opening with Blender Cycles; the wall is held out.
- The room's diffuse light is baked once to float maps; reflections and the moving door are traced on every frame.
- `scene.py` joins the layers in scene-linear float, averages sub-frames for motion blur, adds glare only from light
  brighter than paper white, tone maps so interface colours pass through unchanged, and writes each frame once as 16-bit.
- `sound.py` synthesises the track from the same cues. Each room has a pitch; `--mix A|B|C` gives three balances.

## Tools, and what each one proves

| Tool | Proves | Run |
|------|--------|-----|
| `checks.py` names | every easing the film uses is named in one table | `python checks.py` |
| `checks.py` grid | every tile sits on the 24 px module with one gap size | same |
| `checks.py` cursor | every pointer move is an arc with anticipation and a settle, never a straight line | same |
| `checks.py` click, hold | the press answers within two frames; the held frames before it are identical | same |
| `checks.py` type | words on the wall panel appear as whole glyphs at a readable pace | same |
| `checks.py` jamb | the door never enters the wall it hangs in (clearance in millimetres at every quarter frame) | same |
| `checks.py` handover | the click frame changes less than the press itself; the frame where the lit door replaces the page changes no more than 1.5 times its neighbours | `python checks.py --frames DIR` |
| `checks.py` strings | every string that reached the screen is in `content.json` | `python checks.py --strings FILE` |
| `fetch_assets.py` | only listed CC0 files are fetched; `ASSETS.json` holds page, authors, licence, date and SHA-256 | `python fetch_assets.py` |
| `soundcheck.py` | loudness, true peak, silence and cue timing of the synthesised track | `python soundcheck.py FILE.wav` |
| the set harness | resolution, frame rate, black and frozen frames, flicker, pops, fireflies, loudness, sync | `python ../../make.py rooms-launch ...` |

`checks.py` exits non-zero on any failure, so a build script can stop on it.

## Caches

Page captures are keyed on the page source and the state drawn. Rendered room layers and the baked light are keyed on
`room.py`, `room_dims.py`, `layout.py`, the quality and the camera and door positions, so changing the set can never
reuse an old picture. `STORYBOARD.md` is the plan for all 35 seconds.

## Files

`content.json` is the only source of words on screen. `layout.py` is the grid and the type scale. `BOARD.md` is the
reference board; `STORYBOARD.md` the shot plan. `RIGHTS.md` lists every borrowed font, model and texture with its licence.
