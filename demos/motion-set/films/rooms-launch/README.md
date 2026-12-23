# Rooms OS launch film

One cursor opens every room. The interface is flat until a panel swings on a hinge, like a door, into a lit room.
60 frames a second, 1920 x 1080, 90 beats a minute (one beat is 40 frames).

## Build

    python fetch_assets.py                      # once: CC0 furniture and textures into out/cache/polyhaven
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

## Files

`content.json` is the only source of words on screen. `layout.py` is the grid and the type scale. `BOARD.md` is the
reference board. `RIGHTS.md` lists every borrowed font, model and texture with its licence.
