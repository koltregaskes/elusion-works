# Ink titles, "The Long Corridor": reference board

Frozen on 23 December 2026. Five exemplars, the lesson taken from each and the frame check that
lesson becomes. The craft is studied; no drawing, panel, character, building or sound is copied.
None of these could be looked at from the build machine (restricted network), so the lessons come
from prior knowledge of the work and published descriptions. That limit is stated, not hidden.

| # | Exemplar | Lesson taken | Frame check in this film |
|---|----------|--------------|--------------------------|
| 1 | Moebius (Arzach, The Airtight Garage, The World of Edena) | A technical-pen line of near-constant weight; form from short hatching and stipple, not from shading; flat saturated colour; enormous scale told by one tiny figure | At 200 per cent every line is a single clean stroke with a slight hand in it; shade is carried by pen marks on a flat; the walker is never more than a twentieth of the frame height once outside |
| 2 | François Schuiten (Les Cités obscures) | The building is the main character: monumental, rhythmic, drawn in clear line with exact perspective and long cast shadows | Every exterior frame reads by its cast-shadow shapes alone when squinted at; repeated bays stay regular to the vanishing point with no clutter |
| 3 | Spider-Man: Into and Across the Spider-Verse | Drawn elements on twos under a camera on ones; line and colour holds as style, not as a filter | Line boil and the walker change only on even frames; camera and parallax change on every frame; counted per layer, not assumed |
| 4 | Scavengers Reign, and "The Very Pulse of the Machine" (Love, Death and Robots) | Moebius-descended line and flat colour hold up in motion when detail is kept sparse and depth is carried by hue and value steps | Far lines are held in colour and sink towards the flat; no detail line is ever thinner than 1.5 pixels; nothing is blurred for depth |
| 5 | Antibody title sequences (Silo) | Type stays still while the image moves; restraint; every card is given time | Cards sit in a drawn caption box or in the sky; glyphs appear whole and never move; each card holds at least 0.3 seconds a word and never under a second |

## Measurable floor for this film

- 1920x1080, 24 frames a second, constant. Camera, page transform and sky on ones; pen layer on twos,
  proved by counting unique frames a second with each clock frozen in turn.
- No black frames; no frozen frames except the declared final hold, whose frames are identical.
- Lines are vector ribbons rasterised analytically at twice size; minimum weight 1.5 pixels at 1080p
  (the engine records the thinnest stroke it drew); three weights: silhouette, form, detail.
- Flat areas are exactly flat; the sky is the only gradient and carries a fixed dither; at most six
  hues in any panel; no blur anywhere; a Standard (display-referred) transform.
- Type: whole glyphs, never blurred, never moving.
- Every easing curve is named (the set's `lib/easing.json` plus `easing.add.json` here).
- Sound: every cue from `timeline.py`; 72 beats a minute so a beat is 20 frames; -14 LUFS within
  0.5; true peak at or under -1 dBTP; no silence; sync test fails beyond one frame.
- 10-bit master; H.264 delivery made from the master; rights file for everything not made here.

## What the first sample is judged on

One finished still and one three-second motion test beside this table: what year does it look like,
would a comics artist believe a hand drew it, and would a working title designer be impressed.
