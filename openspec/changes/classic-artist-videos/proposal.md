# Proposal

## Why

Classic general play has no video at all — the handbill HUD sits over a static
backdrop for the entire game. Modern already owns a rich artist-footage library
(~70 muted clip loops across 9 jukebox artists plus a full promo video) that only
ever runs during artist song modes. Classic has no artist modes, so on a Classic
game the player never sees the footage that carries the theme. Classic also
under-uses its recorded callout library: quips are gated behind a 40 s silence
and a 35 % roll, so long stretches of play go unvoiced.

## What Changes

- Classic general play gains a dedicated screen layout — **"The Floor Show"** —
  designed for this mode rather than borrowed from Modern's song stage:
  - A **proscenium stage** (burgundy frame, gold rules, marquee bulb string)
    playing artist footage at the clips' native 16:9, unletterboxed.
  - A **marquee tab** mounted on the frame's top border naming the act —
    "TONIGHT — ETTA JAMES" — so the club has a bill, not wallpaper.
  - A **house board** panel beside the stage holding the live guidance content
    (mode label, direction title/detail, multiplier) that today floats as a
    central card.
  - Stage + board sit as **one centred unit** between the score strip and the
    bottom of the screen.
- Footage rotates through the jukebox artist library one act at a time: an
  artist's clips play through, then a different artist takes the stage; the
  marquee names each act.
- **Voice captions are removed entirely** — callouts are audible only.
- **Callouts get frequent**: shorten the quip silence gate and raise the quip
  probability so the staff and patrons talk regularly through general play;
  spoken shot directions keep their own rhythm.
- Foreground states (overlays, bonus, splash, standings) still cover the unit —
  precedence is by layering.
- No new footage is produced; this reuses `videos/modern/jukebox/` as-is.

## Capabilities

### New Capabilities

- `classic-presentation`: Classic's display and AV behaviour during play — the
  Floor Show layout (stage, marquee, house board), its artist-footage rotation,
  overlays and audible-callout cadence. Mirrors `modern-presentation`'s boundary
  so Classic display requirements have a home as they grow.

### Modified Capabilities

- `classic-volcano`: its scoring/HUD requirements stay authoritative; no
  requirement text changes. Listed for awareness only — the Floor Show is an
  additive presentation layer, not a change to Classic rules or scoring display.

## Impact

- `slides/classic.gd` — the `_build()` layout gains the stage/board unit and
  loses the floating guidance card and caption bar; gains the artist-video
  player lifecycle.
- `slides/playlist.gd` or a new sibling helper — artist/clip rotation order.
- `custom_code/classic_callouts.py` — quip cadence constants (and nothing else;
  `classic_voice` events stay, the slide just stops captioning them).
- No MPF-side game logic required: Classic general play is the slide's default
  state; foreground states cover the unit by z-order.
- No new assets; reuses `videos/modern/jukebox/<artist>/clip_NN.ogv` and
  `10_hit_me/video.ogv`.
- Watchpoint from the Modern implementation: a fresh `VideoStreamPlayer` per
  stream — reusing one player for a new Theora stream can hang Godot.
