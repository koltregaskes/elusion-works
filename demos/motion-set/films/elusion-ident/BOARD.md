# Elusion Works ident: reference board

Frozen on 23 December 2026. Five exemplars, the lesson taken from each and the frame check that
lesson becomes in this film. The craft is studied; no shot, design, mark or sound is copied. None of
these films could be watched from the build machine (restricted network), so the lessons come from
prior knowledge of the work and from published descriptions. No reference image is stored here.

| # | Exemplar | Lesson taken | Frame check in this film |
|---|----------|--------------|--------------------------|
| 1 | Channel 4 idents (the blocks that form the 4 from one viewpoint) | A mark that only resolves from one point of view; the catch is a moment of alignment | The letters are blocks whose sides lean towards the frame's centre. In the hold no side is visible on any letter: block depth is exactly 0 from the frame each piece lands plus 10 |
| 2 | Saul Bass title sequences | A frame and a few shapes carry an idea; nothing decorative | Every shape on screen is a letter, the mark, the gate or light. Pause anywhere: there is nothing else |
| 3 | DIA Studio kinetic identity systems | Type moves by rules, as a system, not by hand-placed keyframes | The word is a train on a track: spacing opens with speed by one stated factor; each piece lands 2 frames after the last; all curves are named |
| 4 | Relay, opening film for Figma Config 2025 | Frame rate is a style choice and is stated | 60 frames a second, constant; fast passes carry real sub-frame blur (samples at most 3 px apart); nothing readable is blurred |
| 5 | Leon Lin, "Tessel" (house reference, method only) | One timeline drives picture and sound; named curves and springs; float motion blur, dithered and quantised once | `timeline.py` is the only clock; `sound.py` places every cue from it; frames are averaged in float and quantised once to 16 bits. None of its flat white look is used |

Also kept in mind, not on the board: ManvsMachine's Affinity film (transitions matched on motion),
Ordinary Folk's Gemini launch film (no two neighbouring moves alike), and the type rules of the
TasteCode launch film (whole glyphs; read type moves at most 3 px a frame and is never blurred; holds
are still).

## The idea

The frame is a viewfinder gate with a mind of its own, hunting a word that will not sit still. Inside
the gate the scene is lit; outside it is the dark of the matte, so each glyph is always whole and only
the light on it changes. The gate's centre is the point of view: the letters are solid blocks and
their sides lean towards wherever the frame is looking. Six misses, each different in kind (late;
gets only the mark; has it but is the wrong shape for it; loses it and searches; refuses the bait;
flinches), then the frame stops chasing, waits where the word must end, and changes its own shape to
fit the letters. Each letter lands two frames after the last; the mark lands on the downbeat and the
gate snaps shut.

## The brand, and what was changed for the film

- Mark: `assets/elusion-mark.svg`, used as drawn.
- Typeface: Outfit Bold (700), the face and weight the site sets "Works" in. Colours: bone `#f4efe7`
  for the letters, copper `#f5c79a` for the blocks' sides and the gate's edge.
- Changed: the site's header sets "ELUSION" small in IBM Plex Mono above "Works" in Outfit. At film
  size that leaves one word to carry everything, so the ident sets both words in Outfit Bold
  capitals on one line, tracked +0.03 em, with the mark to the left. Same face, same weight, same
  mark; a display setting of the same name, not a new logo.
- Kept: the ground. The wall is the site's obsidian `#030305`. Where the gate lets light through, the
  same wall is lit a burnt copper (a deeper, more saturated relative of the site's copper accent) by
  one soft key up and to the left, so the colour is rich and the light has a source. Nothing glows.
- Revised after the first test: an earlier version lit the wall violet to lapis, with shadows under
  the resting letters. Independent review read it as dated and off the brand; it was replaced.

## Measurable floor for this film

- 1920x1080, 60 frames a second, constant. No black frames. Identical frames only inside the declared
  hold (frames 780 to 899).
- Motion blur: 180 degree shutter, sub-frame samples at most 3 px apart, averaged in float, quantised once.
- Lock-up: letter and mark coverage within 1.2 per cent, piece by piece, of the brand's SVG and Outfit
  Bold as laid out and drawn by headless Chromium; gate inside title-safe (90 per cent); margins equal
  within 1 px; hold of 2.0 s proved by bit-identical 16-bit frames.
- Animation: every curve named in `lib/easing.json` or `easing.add.json`; stagger 2 frames, last piece on a downbeat.
- Sound: every cue from `timeline.py`; -14 LUFS within 0.5; true peak at or under -1 dBTP; no silence;
  hard cues within one frame of picture. Three signatures (A, B, C).
- Thresholds live in `lib/review.py` and `review_ident.py` and are read-only.

## What the first sample is judged on

The lock-up still and the three-second test beside this board: what year does it look like, and
would a working designer of identities be impressed.
