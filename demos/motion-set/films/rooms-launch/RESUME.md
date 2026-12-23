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

## Open review points on the landing frame (received before the pause, worst first)

1. The wall panel reads as a flat overlay: give it an edge, a few millimetres of depth and a shadow gap, and let its
   cool light fall on the sideboard top and the wall. Not done.
2. The left third is pure black: lift the room enough to read the wall plane and corner. Not done (the plant is removed).
3. The vase touches the panel's lower edge: move it clear or remove it. Not done.
4. The lower third of the panel is empty at the still frame: hold the still when item three lands, or recompose. Not done.
5. A hard dark column beside the standing light's glow looks like a bake error: check it in the final bake. Not checked.
6. Small objects on the sideboard read as smudges: done, they are removed.

Do these before step 1 below. The board in `STORYBOARD.md` is agreed as written.

## Continuous integration

The failed checks reported on the pull request ran on an older commit, before the render page was marked noindex.
At the current head the indexable pages match the sitemap when compared locally; the runs on newer commits were still
queued at the pause, so this is not yet confirmed by CI.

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
