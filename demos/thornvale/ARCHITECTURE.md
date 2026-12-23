# Thornvale

A walled medieval hill town you can explore on foot as a third-person
character, fly over, or watch as a looping flyover. It has a day and night
cycle and four kinds of weather. It runs in the browser on three.js r187 with
the WebGPU renderer, and falls back to WebGL2.

An Unreal Engine 5 route for the same town is in `unreal/`.

## How it is made

| Part | Where | What |
| --- | --- | --- |
| Assets | `tools/build_kit.py` (headless Blender) | Half-timbered houses, walls, towers, gatehouse, keep, arcade wall, church, market and street props, trees |
| Materials | `tools/materials.json`, fetched by `demos/_shared/tools/fetch_polyhaven.py` | 13 scanned PBR materials from Poly Haven (CC0), shown at their real-world size |
| Foliage | `tools/build_leaf_atlas.py` | Tree-card atlas composed from scanned leaves and fir twigs |
| Terrain | `src/terrain.js` | One height function: plateau, terrace, glacis, road, hills; snowy mountain ring |
| Layout | `src/town.js` | Walls and towers on an ellipse, terrace, church, keep, square, houses along streets, forest |
| Rendering | `src/world.js`, `src/kit.js`, `src/main.js` | Physical sky with clouds, sun with cascaded shadows, image-based light from the sky, terrain splatting, instanced grass, rain, GTAO, bloom, TRAA |
| Character | `src/character.js` | Mixamo soldier (from the three.js examples) with idle, walk and run, a follow camera and collisions |

### The Blender kit

- **Houses (10 variants):** stone ground floors with quoins, plinths, doors
  under stone lintels, shop windows and shuttered windows. Jettied upper
  floors are built as real timber frames: sole and top plates, posts, rails,
  braces and St Andrew's crosses, with plaster infill set back between them.
  Windows are recessed, mullioned and transomed with leaded panes, shutters
  and flower boxes. Steep gable roofs (clay pantile or slate) have barge
  boards, rafter ends, ridge caps and framed gables with attic windows; there
  are dormers, chimneys with pots, door lanterns and hanging shop signs.
- **Fortifications:** 4 m crenellated wall sections with a battered plinth,
  string course, arrow slits and a walkway; round towers with machicolation
  corbels (crenellated or with conical slate roofs); a gatehouse with half-
  round towers, a pointed arch, portcullis, timber hoarding and banners; a
  square keep with bartizans; an arcaded retaining wall for the terrace.
- **Church:** six buttressed bays with lancet windows, a slate roof, an apse,
  twin west towers with belfry openings, octagonal spires and pinnacles, a
  pointed portal and a rose window with tracery.
- **Props:** market stalls with striped sagging awnings and produce, barrels,
  crates, a hay cart, a well, a tiered fountain, lamp posts, benches,
  planters, banner poles, hay bales and fences.
- **Trees:** branching oaks with leaf cards (green, autumn orange and gold
  from one atlas, chosen per tree), cypresses, two pines and bushes.
  Leaves sway in the wind in the shader.

### Performance

- **Forest tiles:** the 10,758 trees are split into 100 m tiles near the town
  and 250 m tiles for the far forest. Off-screen tiles are skipped, in the
  main view and in each shadow cascade.
- **Stand-ins:** each near tile also holds cheap stand-in trees (about 50
  triangles each) in the same spots and colours. A tile shows its stand-ins
  instead of its detailed trees when its centre is more than about 230 m from
  the camera.
- **Shadows:** tiles cast shadows only within the shadow range (420 m for
  near tiles, 320 m for the far forest).
- **One leaf material:** all trees share it. Each batch carries its colour as
  a geometry attribute.
- **Grass:** skipped when the camera is more than 45 m above the ground.
- **Measured** in headless software rendering, the seven flyover shots at
  golden hour:
  - before: 22.1 to 22.9 million triangles a frame;
  - after: 8.4 to 10.6 million, roughly 55 to 63% fewer.
  - Draw calls rose from about 1,000 to about 1,500.
  - Real-GPU frame rate is still to be measured.

### Materials

- Every kit and terrain surface uses a photogrammetry scan (colour, normal and
  a packed occlusion, roughness and metal map). `scans.json` gives the metres
  each scan covers, so cobbles, blocks and tiles appear at true size on any
  mesh.
- Walls weather in the shader: damp and dirt climb from the ground, and a slow
  value drift across large faces keeps neighbouring bays from matching.

### Lighting and weather

- `SkyMesh` (physical sky with clouds) drives the sky and, through a cube
  camera, the image-based lighting, so the ambient light follows the time of
  day and the cloud cover.
- Height fog: dense in the valley, thin above the roofs, tinted by the sun in
  the direction of the sun. Distance reads as aerial perspective.
- Light shafts: a screen-space march towards the sun that counts open sky, so
  beams fan out between roofs and towers when the sun is in frame.
- The sun's arc runs from dawn to dusk. Night brings moonlight, lit windows,
  lantern glow, and the nearest lanterns as real point lights.
- Weather: clear, cloudy, rain (rain streaks, wet darker and glossier
  surfaces, stronger wind), and mist (thick fog).

## Controls

- **1 Explore**: WASD to walk, drag (or click to lock the mouse) to turn the camera, Shift to run, wheel to zoom. Drag-to-look keeps working where pointer lock is refused, such as a sandboxed embed.
- **2 Fly**: free camera, Space/E up and Q/C down.
- **3 Flyover**: seven shots on a loop, N and B to skip.
- **T** time of day, **R** weather, **H** help.

URL options (as a query string or after `#`, for embeds that strip queries): `?mode=walk|fly|flyover`, `?time=dawn|midday|golden|night`,
`?weather=clear|cloudy|rain|mist`, `?q=low|high|ultra`, `?shot=N`, `?aa=fxaa`.

## Rebuild the assets

```bash
B=/path/to/python-with-bpy   # uv venv + uv pip install bpy
$B -I demos/thornvale/tools/build_kit.py demos/thornvale/assets/thornvale-kit.glb
python3 demos/_shared/tools/fetch_polyhaven.py demos/thornvale/tools/materials.json
python3 demos/thornvale/tools/build_leaf_atlas.py demos/thornvale/assets/tex/leaves.webp
```

## Checks

`tools/capture.mjs` serves the repo, opens the demo in headless Chromium
(software rendering on the WebGL2 fallback), reports errors and saves frames,
including a walking shot of the character. Software rendering takes minutes
a frame, so its numbers say nothing about real-GPU speed.

## Licences

- Character and animations: `Soldier.glb` from the three.js examples
  (Mixamo, Adobe), with its own idle, walk and run clips.
- Materials and leaves: scans from [Poly Haven](https://polyhaven.com), CC0.
  Asset ids are in `tools/materials.json` and recorded with each scan's size
  in `assets/tex/scans.json`:
  - walls: `castle_wall_slates` (fortifications, church), `rustic_stone_wall_02`
    (house ground floors), `painted_plaster_wall`, `rough_wood` (timber frames)
  - roofs: `ceramic_roof_01`, `roof_slates_03`
  - ground: `cobblestone_floor_04` (streets), `cobblestone_floor_08` (square),
    `forrest_ground_01`, `brown_mud_dry`, `mossy_rock`
  - wood: `weathered_brown_planks`, `bark_brown_02`
  - foliage: leaf sheet of `island_tree_01`, twig sheet of `fir_sapling_medium`
- Geometry (houses, walls, church, props, trees) was generated by
  `tools/build_kit.py`.
