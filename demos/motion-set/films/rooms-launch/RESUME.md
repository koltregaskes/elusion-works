# Resume note: Rooms OS launch film

Paused on 23 December 2026. Nothing is rendering.

## State

- Built in code: frames 0 to 719 of 2,100 (home screen, pointer, click, door swing, landing in the Daily Brief room).
  `STORYBOARD.md` plans the rest.
- The room was redesigned: dark neutral shell, oak floor, a sideboard and standing light modelled here, wall panel
  2.72 m wide and already written on arrival. The plant, notepads and rug are gone. The door peaks at 89.2 degrees.
- Four tiles carry real invented words. The page stays on screen until the door moves.
- `python checks.py` passes (names, grid, cursor, click, hold, type, jamb). The handover check passed on preview frames.
- Stills in `evidence/2026-12-23/rooms-launch/` are draft-light previews made before the plant and notepads were removed.
- A half-size preview of frames 296 to 640 was stopped part way (3D layers up to about frame 473 are cached under
  `out/rooms-launch/preview2/cache-50`, but that cache predates the prop removal, so it will be rebuilt).
- The sound track has three mixes that pass the meters. Nobody has listened to it.

## Worst open fault

The door swing has not been seen in motion since the room changed, and no final-quality frame of the new room exists.
The last harness run on the old swing failed `no_pops` and `no_fireflies`; the causes were addressed (blur sub-frames
follow distance, rug removed, one picture path per frame) but not re-measured.

## Next three steps, in order

1. Render the landing frame at final quality and judge it as a still (panel first, lamp second):
   `python films/rooms-launch/scene.py -- --quality final --frames 600-600 --scale 100 --out out/rooms-launch/final-still2/frames`
2. Render the hinge shot at half size and watch it, then run the checks on it:
   `python films/rooms-launch/scene.py -- --quality preview --frames 296-640 --scale 50 --out out/rooms-launch/preview3/frames`
   `python films/rooms-launch/checks.py --frames out/rooms-launch/preview3/frames`
3. Render the hinge shot at final quality through the set harness and read its review file:
   `python make.py rooms-launch --quality final --frames 300-640 --tag hinge-v2`

Then build frames 720 to 2,099 as planned in `STORYBOARD.md`.

## Rebuild from nothing

Run from `demos/motion-set/`:

    python films/rooms-launch/fetch_assets.py
    python films/rooms-launch/checks.py
    python make.py rooms-launch --quality preview --frames 0-719
