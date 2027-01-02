# Juke Joint art direction

One style for every surface of the machine: playfield overlay, backbox screen, and cabinet.

## Target look

**Modern screenprint gig-poster illustration in a 90s pinball composition** — decided from style tests
(`docs/art/style_*.png`, style B won). Bold flat inks with carved-line hatching texture, tonal shading
inside shapes, pools of amber spotlight over midnight-navy shadow, visible grain. The composition
language is early-90s Williams/Bally (*Taxi*, *Mousin' Around*): dense lively scenes, characters
mid-action, signage everywhere.

**Tone: Saturday-night hot but classy.** The joint is jumping — band swinging, floor full, big grins —
but these are working people out after a long week, not a flashy club. Era discipline is strict: 1948,
African American Southern juke joint, period clothes and instruments, nothing anachronistic. Women are
glamorous, never cheesecake. Characters must be *specific people* — named, posed, expressive — not
generic AI crowd filler; the cast sheet below is the reference for every appearance.

**Anchor pieces:** `docs/art/style_B_screenprint.png` is the style lock. `images/BackGlass02.png`
contributes night-club glow; `images/attract/juke_joint_poster.jpg` contributes letterpress type.
Style A's honest flat woodcut remains a per-asset option for period props (paper tickets, labels).

**What's being retired:** the muted oil-painting look (club background, house stills, video
placeholders) — wrong medium entirely. The handbill frame, cards and poster conceit **stays** as the
screen UI's identity, re-rendered in the screenprint medium.

## Palette

Two grounds, same inks — this is what makes the paper-and-ink look flexible:

- **Paper pieces** (cards, posters, HUD panels, device art): cream paper ground `#f4e3bd` with inks
  overprinted on it.
- **Night pieces** (playfield, attract scenes, backglass): midnight-navy ground `#182642` with the
  same inks glowing like stage light.

Inks (never invent new hues per asset):

| Ink | Approx hex | Used for |
| --- | --- | --- |
| Oxblood red | `#7a2e26` | big wood type, suits, carving shadows |
| Teal | `#2ea8a0` | secondary type, accents, neon signs |
| Amber | `#ff9a2c` | jukebox glow, spotlights, bulbs |
| Midnight navy | `#182642` | night ground, dark suits, deepest shadow |
| Gold | `#d9a834` | metal, coins, music details |
| Cream | `#f4e3bd` | paper, spotlit skin, type on night pieces |

Every print uses 3–4 inks plus the ground — never all six flat. Overlapping inks should look
overprinted (darker where they cross), like real multi-block registration.

## Texture discipline

The carved-line hatching is a *focal* texture, not a wallpaper texture. At playfield scale,
all-over carving reads as van Gogh swirl and fights the inserts. Rules:

- **Focal elements** (characters, jukebox, instruments, signage, food) carry the full carved-line
  shading — this is where the detail lives.
- **Big surfaces** (dance floor, walls, bar top, sky) render as broad flat tones or smooth ink
  gradients with at most a sparse directional grain — never wall-to-wall hatching.
- **The checkerboard dance floor** is bold flat checks, no carving.
- **Paper grain** can sit over a whole piece at low strength; *line hatching* may not.
- Simplify aggressively under inserts and behind text — the print gets quieter where the game
  needs to speak.

## The cast (keep faces consistent across every asset)

The approved reference plates are `docs/art/cast/cast_<name>.png` (tiled: `docs/art/cast_sheet.png`);
pass them as `--ref` on every asset featuring that character. Regenerate an asset rather than accept
anatomical errors: arms and legs must be natural and proportionate, hands believable — check every
character at full size before approving.

- **Velma, bartender** — warm, mid-40s, flower-print dress, flower in her hair, polishing a glass or
  leaning on the bar.
- **Earl, cook** — big man in a stained white apron and paper hat, skillet or steaming plate in hand.
- **Cornelius, bandleader** — sharp double-breasted suit, slick hair, baton or alto sax.
- **Hattie, coat check** — young, quick smile, dress with collar, rack of hats and coats, claim tickets.
- **Lena, hostess** — elegant evening dress, menus or tray, beckoning to the booths.
- **Big Otis, doorman** — huge, calm, dark double-breasted suit, arms crossed or palm out.
- **Smooth Sam, MC** — flashiest suit on the floor, vintage mic, showman's grin.
- **The house band** — anonymous players (bass, drums, guitar, piano, sax, trumpet, trombone, singer)
  used as filler figures; distinct from the named cast.

## Surfaces

### A. Playfield overlay

**Status: scene pass composed.** `tools/playfield_compose.py` assembles the field at 4× the
749×1468 wireframe (`monitor/playfield.jpg`). After a rejected zone-collage attempt, the field is
now **one continuous generated scene** — `docs/art/playfield/field_b.png`, the club interior seen
from the entrance: bandstand back wall, bar down the left, booths down the right, checkerboard
dance floor centre — with feature treatments drawn on top at measured wireframe positions:
crater selector-column + arrow lamps, bumper spotlight rings, ~40 lamp badges, and small Rye
wood-type zone captions (THE BAR, KITCHEN, CHECK, BOOTHS, DROP THE NEEDLE, PRIVATE, SIDE DOOR).
Outputs: `preview.png` (wireframe ghost), `preview_flat.png`, `composite.png` (4×), exported to
`files/playfield.jpg`. The old `.pxd` remains the layered source of truth if hand-finishing is wanted.

Realised zone map:

| Feature | Where on the field | Art |
| --- | --- | --- |
| 4 craters SW04/14/24/34 | top-right bank `zone_jukebox` | one big glowing **jukebox**; a navy selector column carries 4 gold-bezel "buttons" seated exactly on the craters, L24–27 as gold arrow lamps |
| Saucer SW23 | top-left corner | **the Bar** — Velma leaning over it, cocktail neon |
| Fire pit SW43 | mid-left | **the Kitchen** — Earl in a serving hatch, steam |
| Spinner SW44 | upper-left lane | **the Bandstand** — Cornelius + brass, spinning record as the spinner emblem |
| Spot target SW36 | right side | **the Coat Check** — Hattie at a counter window |
| Right drop bank SW01–41 | right side | **the Booths** — Lena + row of booth tables, one lit sign per target |
| Top drop bank SW02–42 | top-left arc | **Drop the Needle** — tone-arm/needle signage over the five targets |
| Bumpers SW35 ×2, SW13 | centre | **dance floor** — checkerboard + two dancing couples, bumpers as spotlights |
| Subway mouth SW00 | left lane | **the Back Room** door — dark doorway, "PRIVATE" sign |
| Left outlane SW16 / gate | left edge | **Side Door** + Big Otis, arm out as the ball saver |
| Outlanes SW05, returns | bottom edges | neon arrow signage |
| Centre band of inserts L33–L40, L4–L7, L30–L32 | middle | **the window** — a big scene: dancers + the cast, like BackGlass02's crowd |
| Shooter lane | right edge | vinyl-record groove or staircase railing |

Composition: busiest art in the wide centre band and top-right jukebox; edges carry neon signage and
small characters. Insert circles stay clean with bold icons (nickel, note, star, ×N).

Also realised: `zone_marquee` (THE JUKE JOINT neon) across the top wall, `zone_cards` instruction
cards in the two apron boxes, `zone_neon` arrow stack on the right return lane, `zone_shooter`
vinyl groove in the plunger lane, ~40 lamp badges (round/pill/arrow) at measured positions.

**Size check needed:** real Gottlieb System 80 playfield dimensions + printer DPI before final layout.
The composite is 2996×5872 (4× the 749×1468 template) — likely short of print DPI for a ~20.5×42"
field; plan an upscale or re-render pass for print prep.

### B. Backbox screen — attract & selection

- `images/attract/juke_joint_poster.jpg` → keep the woodcut poster concept, upgrade to full
  multi-block colour (Velma or band + JUKE JOINT wood type), same 1536×864.
- `images/attract/hall_of_fame.jpg` → keep the pinned-up handbills on the wall concept, but every
  bill becomes a small colour print.
- Game-select and player-count screens → the club's front door / marquee in the same style.
- `images/BackGlass02.png` → **keeper** for composition; may be re-carved in the woodcut medium once
  the cast sheet exists so the backglass matches the print look too.

### C. Modern HUD — general play (`images/modern/stage/`)

`frame.png` (1280×720) → new frame as a **printed handbill upgraded to full colour**: cream paper,
multi-block JUKE JOINT masthead, carved border rules, side panels and window. Same panel layout
(left/right art, centre window, four bottom strips) so `song_stage.gd` keeps working.

- 8 `musician_*` panels → same woodcut subjects, upgraded to multi-block colour prints with livelier
  90s poses (left: bass, drums, guitar, piano; right: sax, singer, trombone, trumpet).
- 4 `house_*` stills → colour-woodcut club scenes (bar, band, club wide, singer spot), denser and
  busier than today's quiet paintings.
- 10 `device_*` cards → multi-block colour spot-illustrations on cream card for each song mode
  (build & collect, dance floor, hit me, hurry up, jukebox jackpot, ladder, order up, party time,
  request night, roving shot) — same subjects, upgraded carving.
- `images/hurryup.png` → keep the nickel-into-the-jukebox gag, recolour to palette, add carved
  texture.
- HUD text cards/selector: recolour in `modern_hud.gd`/`song_stage.gd` to the palette (code change,
  not an image).

### D. Overlays & endings

Splash, last call, game over, high-score entry/award slides → reuse the new marquee frame; text on a
coloured poster inside the window instead of cream handbill. Check `slides/` `.tscn` files for what
they load today.

### E. Artist videos (`images/modern/video_src/` → `videos/modern/jukebox/`)

Real b/w footage per artist is the end goal (see `docs/modern/cabinet_checklist.md`). Until then the
5 placeholder stills (band, club, piano, sax, singer) → redraw as monochrome woodcut stills so the
placeholders sit in the same family (single-ink carvings work fine here — they read as period
publicity photos).

### F. Classic screens

`slides/classic.*` — check what it draws today; restyle to palette (the volcano is "the old club";
same cast voices already call it).

### G. Cabinet

Open question — cabinet sides, headbox, apron decals. Decide scope after the playfield lands.

## Production workflow

1. This doc is the single source of truth; edit it as decisions are made.
2. Per asset: prompt (style line + palette + character description + content + size) via
   `tools/generate_art.py` (Gemini image models; `GEMINI_API_KEY` in env). Reference images — the
   cast sheet, the style anchors — are passed with `--ref` so every asset stays on-model. Prompts and
   results are logged in `docs/art-prompts.md`.
3. Playfield: assemble approved elements in `files/playfield.pxd` over the wireframe; export a flat
   JPG preview for review before print prep.
4. `godot --headless --path . --import` after adding/replacing images.

## Order of work

1. Character reference sheet (all seven cast members, one image) → locks the cast look.
2. Test pair: one musician panel + one device card → locks the screen style.
3. New marquee `frame.png` + remaining stage set.
4. Attract + selection art.
5. Playfield zone-by-zone (start top-right jukebox, then centre band).
6. Overlays/endings, video placeholders, Classic screens.
7. Cabinet scope decision.

## Screen identity — painted noir (locked)

The game screens use the **painted 1940s film-noir one-sheet** style: gouache/oil key art, deep navy palette, amber spotlight, teal shadows, oxblood accents, cream highlights. Working-class African-American corner bar, Saturday night 1948, hot R&B.

**Logo:** `docs/art/logo/logo_headline_a.png` — engraved gold-leaf "JUKE JOINT" roman caps on a rising arc (Reynold Brown/Warner-style). Exactly one placement per screen, in a clear dark zone reserved at generation time.

**Content rules:** max 5 people per screen (a ceiling, not a quota); African-American cast only; everyone happy, music at the heart; no baked-in lettering or signage; no song names; no voice captions.

**Type:** Marcellus (brand/headlines), Cinzel (score/timer digits), Bebas Neue (labels/body caps). Limelight, Rye, Oswald and Monoton are retired. Pinyon Script was tried and rejected — illegible; script accents stay on Bebas/Marcellus.

**Screens:** finals live in `docs/art/screens/final/` (attract×3, backglass×3, gameover×3 + hof, guestbook entry/award, classic & modern splash, hurryup, bonus, scoreboard, match, classic_display). Game-ready 1280×720 exports live in `images/` — `images/attract/` (poster + hall), `images/hurryup.png`, `images/screens/`.

**HUD palette:** navy card stock `#0d121d` / `#0d1420`, gold `#e2b256`, cream `#f6e7c8`, dim `#a89f8c`. Cards = navy scrim + gold hairline border (`Handbill.panel`).
