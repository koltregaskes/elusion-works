# Axy Lusion object film: reference board

Frozen on 23 December 2026. Five exemplars, the lesson taken from each, and the frame check that
lesson becomes. The craft is studied; no shot, design, mark or sound is copied. None of these films
could be watched from the build machine (restricted network), so the lessons below come from prior
knowledge of the work and from published descriptions. That limit is stated wherever it matters.

| # | Exemplar | Lesson taken | Frame check in this film |
|---|----------|--------------|--------------------------|
| 1 | Tendril, Figure F.03 film | Product-accurate object, no sci-fi dressing; macro shots that hold fine surface detail without noise | At 200 per cent, in-focus knurl teeth show individual facets and edge wear; dark out-of-focus areas show no denoiser blotches |
| 2 | FutureDeluxe, Huawei Mate 70 film | Highlights come from shaped softboxes and read as shapes in the reflections; light moves, the object stays calm | Every light is an emissive panel with a feathered edge; pause on any frame and each highlight has a readable soft edge, never a hard clipped blob |
| 3 | ManvsMachine, Affinity film | Every cut is matched on shape or motion | Each cut in `timeline.py` states what it matches on; step through the two frames either side of every cut |
| 4 | Antibody, title work for Silo | Material carries the story; type stays still while the image moves | The only lettering is engraved on the object and does not animate independently of it |
| 5 | Macro product photography (general practice: 100 mm class macro lens, f/8 to f/16, strip lights) | Depth of field is shallow but believable, bokeh has aperture shape, focus pulls are slow and land once | Rack focus uses one named curve, lands on a beat and does not hunt; bokeh discs are nine-bladed |

## Measurable floor for this film

- 1920x1080, 24 frames a second, constant; 180 degree shutter; scene-linear render through an AgX view.
- No black frames except the declared opening; no frozen frames; no pops, fireflies or global flicker
  beyond the thresholds in `lib/review.py` (those thresholds are read-only).
- Every hero surface has a roughness map (turning marks, smudges, scratches, orange peel); nothing has a single roughness value.
- Sound: every cue comes from `timeline.py`; -14 LUFS integrated within 0.5; true peak at or under -1 dBTP; no silence.
- 10-bit ProRes master; H.264 delivery encoded from the master.

## What the first sample is judged on

Put the final-quality still and the three-second motion test beside this table and answer two
questions plainly: what year does it look like, and would a working motion designer be impressed.
