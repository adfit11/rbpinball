# Design

## Context

`slides/classic.gd` builds the Classic handbill HUD procedurally: a dimmed
`classic_display.png` backdrop, vignette, logo, giant Cinzel score, player/ball
meta, a floating central guidance card, a bottom caption bar, `overlay_root` for
event overlays and the standings child. Modern (`slides/modern/modern_hud.gd`)
already proves the video pattern: fresh `VideoStreamPlayer` per stream, muted,
`finished`-chained clips under `videos/modern/jukebox/<artist>/clip_NN.ogv`.
Clips encode at 1280×720 and display at 16:9 (one 828×606 ≈ 1.37:1 outlier).
The approved layout ("The Floor Show", iterated with mockups) replaces the
floating card/caption with a centred stage+board unit.

## Goals / Non-Goals

**Goals:**

- Stage window playing uncropped 16:9 footage + marquee naming the act
- House board carrying guidance; nothing at the bottom of the screen
- Artist-by-artist rotation with a changing marquee
- Frequent callouts (shorter quip gate/higher chance); no captions anywhere
- Zero new assets; reuse Modern's player pattern including its hang workaround

**Non-Goals:**

- No footage in attract, Modern, or non-play states
- No sync of footage to the house-band playlist
- No caption/subtitle surface of any kind

## Decisions

### One centred unit, fixed geometry (1280×720 design space)

Stage left, board right, centred horizontally between the score strip (ends
~y140) and the screen bottom:

- Stage frame ~732×426, burgundy fill, gold outer/inner rules, bulb string along
  the top border; video interior ~700×394 (exact 16:9; the lone ~1.37:1 clip
  pillarboxes inside the frame naturally)
- Marquee tab (~430×48 burgundy pill, gold rule) centred on the frame's top
  border, text "TONIGHT — <ARTIST>" in BebasNeue; artist names come from the
  folder names (`07_etta_james` → "ETTA JAMES")
- House board ~380 wide × stage height: CLASSIC label, direction title
  (Marcellus, wraps to two lines), brass rule, detail (BebasNeue), multiplier
  line when `classic_playfield_multiplier` > 1

### Z-order does precedence

Unit is added after the backdrop/vignette but before score, card-era remnants
and `overlay_root`, so splash/receipt/overlays/standings cover it for free —
no per-state start/stop logic.

### Rotation model

Small helper (extend `playlist.gd` or sibling): enumerate artist folders,
shuffle their order, play each artist's clips `clip_01 → clip_NN` in order
(looping if the artist has only one or two clips, else the folder's
`video.ogv` for `10_hit_me`), then advance to a different artist. Rotation
drives the marquee text.

- *Alternative*: pure random clip across the library. Rejected — loses the
  "who's on tonight" identity the marquee sells.

### Player lifecycle (the hang workaround)

Mirror `_new_artist_video`/`_start_artist_video` in `modern_hud.gd`: a fresh
`VideoStreamPlayer` per stream (`expand`, `loop` within an artist's clip list
via `finished`-chained advance, `volume_db=-80`, near-full brightness — the
footage is the feature), old player freed on swap. Reusing one player across
new Theora streams can hang Godot.

### Captions out, callouts up

Delete the caption bar and the `classic_voice` display handler from the slide;
the MPF event stays (harmless, and other listeners could exist). In
`custom_code/classic_callouts.py` raise callout frequency by tuning constants —
`QUIP_GAP_SECS` down (40 → ~18 s), `QUIP_CHANCE` up (0.35 → 0.5),
`QUIP_CHECK_MS` down (15 s → 12 s), `DIRECTION_SPEAK_GAP_SECS` down similarly —
while keeping `last_spoken` gating so routine lines never overlap a live one.

## Risks / Trade-offs

- [Board guidance text is narrower than the old card] → wrap titles to two
  lines at ~50 pt and keep detail ≤ ~2 lines; play-test longest direction text
- [Artist folders with 1 clip loop noticeably] → acceptable; rotation moves on
  after a bounded dwell
- [A 16:9 stage ~700 px wide leaves real backdrop visible] → intended; the club
  breathes around the unit
