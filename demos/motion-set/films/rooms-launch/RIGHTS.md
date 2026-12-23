# Rights ledger: Rooms OS launch film

Interface, layout, animation, room set, lighting, compositing and sound are made in this folder in code. Borrowed material, all free to use:

| Asset | Used for | Source | Licence |
|-------|----------|--------|---------|
| Geist, Geist Mono (Vercel, Basement Studio) | Interface text and labels | github.com/google/fonts, `ofl/geist`, `ofl/geistmono` | SIL Open Font License 1.1 (copies in `fonts/`) |
| Fraunces (Undercase Type) | Room names and headings | github.com/google/fonts, `ofl/fraunces` | SIL Open Font License 1.1 (copy in `fonts/`) |
| Model: ceramic_vase_03 | The vase on the sideboard | polyhaven.com/a/ceramic_vase_03 | CC0 1.0 |
| Textures: herringbone_parquet, painted_plaster_wall, oak_veneer_01 | Floor, walls, sideboard and door edge | polyhaven.com/a/ followed by each name | CC0 1.0 |

`ASSETS.json` records, for each of these, the page, the authors and licence as the source states them, the day the files
were fetched and the SHA-256 of every file. `python fetch_assets.py` fetches only this list and rewrites the ledger.
The sideboard, the standing light, the wall panel, the door and the room are modelled in `room.py`.
No borrowed texture that faces the camera carries words: the three textures are wood and plaster.

Poly Haven files are downloaded to a local cache when the film is built and are not stored in this repository.

Tools: Blender 5.3 as a Python module (GPL; output is unencumbered), Chromium through Playwright, ffmpeg, numpy, scipy, Pillow.
No stock footage, sound samples, music or generated media are used. All words on screen are invented and come from `content.json`.
Rooms OS is the site owner's own brand. No other brand's marks appear.
