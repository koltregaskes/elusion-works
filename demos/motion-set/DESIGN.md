---
version: "0.1.0"
name: Motion Set
description: Five short films in five disciplines of motion design, each built from source with synthesised sound, on one dark viewing page.

colors:
  bg: "#07060a"
  panel: "#100e14"
  ink: "#f1ebe2"
  ink-muted: "#9a9088"
  oxblood: "#5a0f16"
  brass: "#c8914a"

typography:
  ui:
    fontFamily: "system-ui"
    role: "Titles, captions and status lines on the viewing page"

performance:
  runtime: "Static HTML and CSS; films are H.264 files played by the browser"
  dependency: "None at view time"
---

# Motion Set Design System

## Visual thesis

A dark screening room. The page gets out of the way: near-black ground, one film at a time at full
width, a plain caption underneath saying what it is, how it was made and what state it is in.

## The films

Each film has its own look and must not resemble the others. What they share is method: one named
set of easing curves, one timeline per film that drives both picture and sound, a 10-bit master, and
a measuring review before anyone is asked to watch.

## Rules

- Sound on is the intended way to watch. The page never autoplays.
- Captions say plainly when a film is a sample rather than a finished piece.
- Nothing on the page is decorative motion; the films are the motion.
