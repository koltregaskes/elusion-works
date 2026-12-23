# Elusion Works ident: only ever a reflection

The name is never an object. A copper lock-up hangs off camera; the camera sees only its reflection in a
slab of struck, fractured obsidian. Each broken face throws its piece somewhere else. Twice the pieces nearly
agree; on the downbeat every face that carries the name agrees and the name is whole. That frame is held.

Status: work in progress. The first version (a different idea) is kept whole in `archive/gate-catch/`.

## One command

    cd demos/motion-set
    python films/elusion-ident/make.py film      # 14 s film, signature A
    python films/elusion-ident/make.py sting     # two-second sting
    python films/elusion-ident/make.py film --signature B --skip-render

The render is resumable: frames already on disk are kept. Output goes to `out/elusion-ident/reflection/`.

## What each file is, and what it proves

| File | What it is | What it proves or guarantees |
|---|---|---|
| `lockup.py` | Draws the brand lock-up in a browser from the site's own mark and CSS rules | The lock-up is the brand's, not a variant; fails if the fonts did not load |
| `scene.py` | The Cycles scene: glass, off-camera copper lock-up, one soft light, one key, one camera | Refuses to render if the real lock-up comes into shot; every frame is a pure function of its frame number |
| `timeline.py` | The only clock: keys for film, sting and test, and the sound cues derived from them | Sound cannot drift from picture: cues are computed from the picture's keys |
| `ease.py`, `easing.add.json` | Named curves and springs (adds to the set's `lib/easing.json`) | No unnamed or library-default motion; a name clash with the set is an error |
| `sound.py` | Synthesised sound, three signatures (A, B, C) different in notes, rhythm and voice | An unknown cue kind is an error, never silence |
| `review_idea.py` | Legible seconds and share of empty frames, from rendered frames | Whether the idea reads; thresholds are fixed in the file |
| `make.py` | Render, sound, -14 LUFS, 10-bit ProRes master, H.264, set review, hold proof | The hold is proved by identical frame bytes; a part-rendered cut is refused |
| `glyphs.py` | Font instancing and shaping helpers (used by `lockup.py`) | |
| `animatics/` | The three ten-second grey animatics the idea was chosen from, and the notes | |

## Numbers

30 frames a second; 120 beats a minute (a beat is 15 frames); film 420 frames with the catch on frame 240;
sting 60 frames with the catch on frame 24; 1920x1080; Cycles on the CPU, 32 samples, denoised.

## Not yet done

Finished film and sting, the three mixes, per-cue sync test, lock-up comparison against the site at the
hold, phone check at 390 px, and a run on macOS.
