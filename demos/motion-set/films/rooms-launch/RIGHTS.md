# Rights ledger: Rooms OS launch film

Interface, layout, animation, room set, lighting, compositing and sound are made in this folder in code. Borrowed material, all free to use:

| Asset | Used for | Source | Licence |
|-------|----------|--------|---------|
| Geist, Geist Mono (Vercel, Basement Studio) | Interface text and labels | github.com/google/fonts, `ofl/geist`, `ofl/geistmono` | SIL Open Font License 1.1 (copies in `fonts/`) |
| Fraunces (Undercase Type) | Room names and headings | github.com/google/fonts, `ofl/fraunces` | SIL Open Font License 1.1 (copy in `fonts/`) |
| Models: mid_century_lounge_chair, modern_wooden_cabinet, side_table_01, book_encyclopedia_set_01, ceramic_vase_03, potted_plant_02, office_notepads, round_spectacles, brass_vase_01 | Furniture and props in the room | polyhaven.com, fetched by `fetch_assets.py` | CC0 1.0 |
| Textures: herringbone_parquet, painted_plaster_wall, rough_linen, wool_boucle, oak_veneer_01 | Floor, walls, lampshade, rug, door edge | polyhaven.com, fetched by `fetch_assets.py` | CC0 1.0 |

Poly Haven files are downloaded to a local cache when the film is built and are not stored in this repository.

Tools: Blender 5.3 as a Python module (GPL; output is unencumbered), Chromium through Playwright, ffmpeg, numpy, scipy, Pillow.
No stock footage, sound samples, music or generated media are used. All words on screen are invented and come from `content.json`.
Rooms OS is the site owner's own brand. No other brand's marks appear.
