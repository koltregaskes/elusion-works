"""Timeline of the three-second test (the near agreement and the catch). Frames are the only clock.
The full film and the 120-frame sting will share scene.py and get their own tables here."""
FPS = 30
BPM = 120                    # a beat is 15 frames exactly
BEAT = 15
TEST = dict(
    frames=90,
    catch=60,                # the downbeat: every face agrees
    # (frame, how far the faces disagree, curve into this key)
    keys=[(0, 0.85, "drift"), (24, 0.16, "gather-in"), (30, 0.16, "drift"), (46, 0.70, "let-go"), (60, 0.0, "gather-in")],
    overshoot=-0.9,          # the faces arrive with this much speed (per second) and the spring seats them
    light=[(0, -7.5), (60, -5.0), (90, -4.4)],     # the key light's x: it travels, and slows at the catch
)
READ = [(66, 89)]            # frames in which the lock-up is whole and still enough to be read
