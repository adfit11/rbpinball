# Tasks

## 1. Rotation helper

- [x] 1.1 Add an artist-bill helper (extend `slides/playlist.gd` or sibling): enumerate `res://videos/modern/jukebox/*/clip_*.ogv` plus `10_hit_me/video.ogv`, yield artists in shuffled order with each artist's clips in order, exposing display names (`07_etta_james` → "ETTA JAMES"). Verify: editor/GDScript run lists the full shuffled bill with correct names

## 2. Floor Show layout in classic.gd

- [x] 2.1 Add the centred stage+board unit after the backdrop/vignette and before all HUD content: burgundy proscenium frame + gold rules + bulb string; 16:9 `VideoStreamPlayer` interior; marquee tab on the top border; house board panel (CLASSIC label, title, rule, detail, multiplier line). Verify: layout renders with symmetric margins and nothing at screen bottom
- [x] 2.2 Port Modern's fresh-player-per-stream lifecycle: `finished` advances clips, artist change updates the marquee, old player freed. Verify: several clip transitions and at least one artist change with no hang
- [x] 2.3 Move guidance rendering into the board (title wraps to two lines, detail below, multiplier line when `classic_playfield_multiplier` > 1) and delete the floating central card. Verify: longest direction texts fit
- [x] 2.4 Remove the caption bar and the `classic_voice` caption handler entirely — no captions anywhere. Verify: a callout during play produces audio and zero on-screen text

## 3. Callout cadence

- [x] 3.1 In `custom_code/classic_callouts.py`, shorten `QUIP_GAP_SECS`, raise `QUIP_CHANCE`, shorten `QUIP_CHECK_MS` and `DIRECTION_SPEAK_GAP_SECS` so remarks recur roughly every ~20 s of silence without overlapping in-flight lines. Verify: play-test hears regular quips during idle play and never two voices at once

## 4. Verification

- [x] 4.1 Run `~/mpf/bin/python -m pytest tests/` — green, no regressions
- [ ] 4.2 Play-test Classic: stage+board centred, footage only in general play (never attract/Modern), artist rotation advances the marquee, callouts frequent, no captions anywhere
