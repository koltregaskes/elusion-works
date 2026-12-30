# Real-time clips of the page (commit 078d763)

Two clips of the page itself at real speed, no slow motion: the page loads, one earthquake (south of the
Fiji Islands, 522 km) is chosen and sent to depth with Enter, the view zooms in three steps, the view is
reset, and the earthquake is put back with Escape. Canvas mode. H.264, 60 frames a second container; each
frame is one the browser itself presented, held for exactly as long as the browser held it.

| Clip | Size | Length | Events (seconds from the start) |
|---|---|---|---|
| hypocentre-1440-real-time.mp4 | 1440 x 900, 968 KB | 16.2 s | row chosen 4.2, send 5.5, zoom 10.0, reset 12.7, put back 15.5 |
| hypocentre-390-real-time.mp4 | 390 x 844, 326 KB | 14.6 s | row chosen 3.1, send 4.3, zoom 8.7, reset 11.4, put back 14.2 |

Event times are from the recording script's clock and are good to about a tenth of a second.

## How smooth the recording machine was

The clips were made in a container with no graphics card (software rendering). Time between frames the
browser presented, while something was moving:

| Move | 1440: median / ninth tenth | 390: median / ninth tenth |
|---|---|---|
| Send | 50 ms / 67 ms | 17 ms / 33 ms |
| Zoom | 83 ms / 83 ms | 17 ms / 50 ms |
| Reset | 50 ms / 67 ms | 17 ms / 33 ms |
| Put back | 33 ms / 50 ms | 17 ms / 17 ms |

So the 390 clip runs at about 60 frames a second and is a fair picture of the page's pace. The 1440 clip
runs at about 12 to 30 frames a second on this machine: its timing and order are true, but its smoothness
understates what a real graphics card should give, and that is not verified here.

No console errors during either recording. The six-frame stills are frames taken from the clips.
