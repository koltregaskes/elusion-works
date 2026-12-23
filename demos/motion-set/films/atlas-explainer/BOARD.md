# News Atlas explainer: reference board

Frozen on 23 December 2026. Five exemplars, the lesson taken from each, and the frame check that
lesson becomes. The craft is studied; no shot, chart, map, design or sound is copied. None of these
could be opened from the build machine (restricted network), so the lessons come from prior
knowledge of the work and of published writing about it. That limit applies to every row.
Reference images are not kept in this repository; each is cited by source.

| # | Exemplar (source) | Lesson taken | Frame check in this film |
|---|-------------------|--------------|--------------------------|
| 1 | Charles Joseph Minard, *Carte figurative des pertes successives en hommes de l'Armée Française dans la campagne de Russie 1812-1813* (1869) | Geography and quantity in one drawing: a line's width is a count, and the line still lies where the thing happened | On the globe and the map each story line's width is its count times one constant; the legend says so; the review recomputes every count from the fixture |
| 2 | Mike Bostock, writing on object constancy and animated transitions (bost.ocks.org, 2012), with Heer and Robertson, *Animated Transitions in Statistical Data Graphics* (2007) | A mark that keeps its identity through a transition is understood; one that is replaced is not. Stagger so the eye can follow | Every story line is one object from the frame it is drawn to the last frame: one colour, never absent, no jump. Five points on each line are tracked through the fold and their steps measured |
| 3 | Grant Sanderson, 3Blue1Brown films | One new idea a shot; the label arrives before the thing it names moves; a continuous transformation is itself the explanation | Each shot in `timeline.py` states its one idea; each caption's first frame is earlier than the first frame of the movement it describes; globe to map is one projection family with no cut |
| 4 | Adolf Stieler's *Hand-Atlas* and Richard Andree's *Allgemeiner Handatlas* (nineteenth-century engraved plates), and Eduard Imhof, *Cartographic Relief Presentation* (1965) | Ink hierarchy: hairline graticule, firmer coast, waterlines fading out to sea; water named in italic, countries in spaced capitals, places in roman; furniture (legend, inset, scale) belongs to the plate | At 200 per cent: graticule is thinner and fainter than the coast, waterlines step down away from the shore, the three lettering classes are distinct, no label touches another, the inset has its own scale bar |
| 5 | The New York Times and Reuters graphics desks, and The Pudding (map-to-chart scrollytelling pieces) | The final chart must stand alone: a title that says what is counted, a zero baseline, direct values, the source and the caveat on the frame | The last frame shown alone to a reader who has not seen the film is read correctly in about three seconds; source and caveat are on screen from the second second to the last |

Also studied for manner, not as checks: Hans Rosling's Gapminder talks (warmth, one variable at a
time), Giorgia Lupi (density that still reads), Territory Studio's screen graphics for *Dune: Part
Two* (every readout follows the world's own logic), Charles and Ray Eames, *Powers of Ten* (scale
explained without a voice).

## What this film must not look like

A science-fiction head-up display, a neon globe, or generic glowing arcs. No glow, no bloom, no
lens effects, no particles. Lines lie on the surface of the globe as ink would.

## Measurable floor for this film

Picture
- 1920x1080, 30 frames a second, constant. No black frames. Identical neighbouring frames only inside holds declared in `timeline.py`, and those must be identical in the master.
- The set's thresholds for flicker, pops and single-frame specks (`lib/review.py`, unchanged).

Truth
- Every number in any text on any frame is found in the fixture (or is declared furniture: axis ticks, legend sizes, the scale bar, the projection centre).
- Bars measured in the rendered last frame match count times scale within 1.5 pixels.
- `tests/test_truth.py` rebuilds the chart's values from the fixture, and the fixture from the recorded source files, and fails on any difference.
- The source and the nature of the data are on screen for at least five seconds (in fact almost throughout).

Explanation and constancy
- One idea a shot; caption before movement.
- Every story line: one colour throughout, present on every frame once drawn, largest step of a tracked point 36 pixels a frame, largest change of step 7 pixels. At least five lines tracked through the fold.

Colour and marks
- At most eight hues, assigned by link id. Neighbouring rows at least 8 apart (OKLab x100) under simulated deuteranopia and protanopia, at least 15 for normal vision. Text never wears a series colour. One axis.

Cartography and type
- Orthographic, then one continuous family to an oblique Hammer equal-area map (the centre keeps its latitude, so no story line is broken by the edge); Lambert azimuthal equal-area for the inset. Each is named on the plate when at rest.
- No two pieces of text overlap. Nothing smaller than 15 pixels; title, captions, legend names, values and clock at least 24. Text that must be read moves no more than 3 pixels a frame. Whole glyphs only.

Sound
- Every cue from `timeline.py`; onsets within one frame of picture; -14 LUFS integrated within 0.5; true peak at or under -1 dBTP; no silence. Data-bearing sounds follow the rules written at the top of `sound.py`.

Delivery
- 10-bit ProRes 422 HQ master; H.264 made from the master; three alternative mixes.

## What the first sample is judged on

Put the globe still, the chart still and the three-second fold beside this table and answer
plainly: what year does it look like, would a newspaper graphics editor be impressed, and does a
fresh viewer read the chart in three seconds.
