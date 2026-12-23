# Rights: Elusion Works ident

Picture and sound are made here in code. Not made here:

| Asset | Used for | Source | Licence |
|-------|----------|--------|---------|
| Outfit (variable, weight axis), The Outfit Project Authors | The wordmark's letters, instanced at weight 700 | github.com/google/fonts, `ofl/outfit/Outfit[wght].ttf` | SIL Open Font License 1.1 (`fonts/OFL-outfit.txt`) |
| Elusion Works mark | The mark in the lock-up | This repository, `assets/elusion-mark.svg` | The site owner's own |

Tools: skia-python (BSD), fontTools (MIT), uharfbuzz and HarfBuzz (Apache 2.0 / MIT), numpy, scipy, Pillow, ffmpeg.
Headless Chromium is used only by the lock-up check. No samples, stock, music or generated media.

## Added for the reflection version

- IBM Plex Mono Regular (`fonts/IBMPlexMono-Regular.ttf`), from github.com/google/fonts, SIL Open Font
  License 1.1 (`fonts/OFL-plexmono.txt`). Used only to draw the brand's own lock-up as the site sets it.
- The lock-up image is drawn by `lockup.py` from the site's own mark (`assets/img/frontdoor/elusion-mark.svg`)
  and the site's own rules; made in this lane.
- Blender (as the `bpy` Python module), GPL; used as a tool, nothing of it is shipped.
