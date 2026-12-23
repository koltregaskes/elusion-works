# Reference board: Rooms OS launch film

Frozen on 23 December 2026. Five exemplars of interface motion, each kept for one lesson. Nothing is copied from any of
them: no shot, layout, mark or sound. No reference images are stored in this repository.

The lessons below were written from knowledge of the work, not from freshly captured frames, so the frame checks are
the tests this film sets itself rather than measurements of the references.

| # | Exemplar | What it does better than anyone | Lesson taken | Frame check on this film |
|---|----------|---------------------------------|--------------|--------------------------|
| 1 | Linear release films (Linear, 2022 onwards) | Real product interface shown at full fidelity: dark, quiet, exact spacing, type never soft | The interface must survive a pause. Vector text at every scale, one grid, one type scale | Any paused frame at 200%: whole glyphs, no blur on read text, edges on the 24 px grid |
| 2 | Apple spatial interface films (Apple, 2023 onwards) | Flat panels that live in real light: glass, shadow and reflection agree with the room | When the panel becomes a door, the light on its face and edge must come from the room behind it | Door edge and face brightness rise with the opening angle; reflections on floor match the panel |
| 3 | Arc browser launch films (The Browser Company, 2022 to 2023) | A cursor with intent: it leads the eye, and the interface answers it | Cursor is the protagonist: arcs, anticipation, settle, and a response within two frames of every click | Cursor path curvature is non-zero on every move over 220 px; press response starts at the click frame |
| 4 | Stripe product and Sessions films (Stripe, 2020 onwards) | Depth built from interface layers with a camera that moves like a real one | One continuous camera move through the hinge; perspective from a real lens, not a scaled layer | Wall, door and room share one 32 mm camera; the wall is drawn at the same projection to sub-pixel |
| 5 | Teenage Engineering product films | Sound that is the object: a small designed family of tones, dry and exact | One sound family; each room has a pitch; the home screen is their chord | Every cue within one frame of its picture event; room pitches belong to one scale |

## The floor this film is held to

- A paused frame reads as a shippable interface or a real lit room, never a mock-up.
- Text that is meant to be read moves no more than 3 px a frame, is never blurred and stays up about 0.3 s a word.
- Every curve and spring is named in `easing.add.json` or the set's own easing file. No library default.
- Holds are identical frames before grain. Every stagger gap is 2 to 4 frames and lands on the beat grid.
- The hinge shot is one move: no cut, no cross-fade between a flat picture and a 3D one.
