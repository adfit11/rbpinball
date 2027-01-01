# Spec Delta

## Purpose

Defines Classic's display and audio-visual behaviour during play: the Floor Show
layout (stage, marquee, house board), its artist-footage rotation, and the
cadence of audible callouts.

## ADDED Requirements

### Requirement: Floor Show layout during general play
During Classic ball-in-play, the display SHALL present a stage window playing
artist footage beside a house board holding the live guidance content, arranged
as one centred unit between the score strip and the bottom of the screen.

#### Scenario: Stage plays artist footage
- **WHEN** a Classic ball is in play and no foreground state has taken the display
- **THEN** artist footage plays inside a framed stage window at its native aspect ratio, muted

#### Scenario: Guidance lives on the house board
- **WHEN** the Floor Show layout is presented
- **THEN** the guidance title, detail and mode label appear on the house board panel beside the stage, and the bottom of the screen is empty

### Requirement: The stage names the act
The stage SHALL present the current artist's name on a marquee label so the
club's bill is identifiable at a glance.

#### Scenario: Marquee names the artist
- **WHEN** an artist's footage is on the stage
- **THEN** the marquee label on the stage displays that artist's name

### Requirement: Footage rotates through the artist bill
The ambient footage SHALL rotate through the jukebox artist library, presenting
one artist at a time rather than an unstructured shuffle.

#### Scenario: Artist rotation
- **WHEN** an artist's footage finishes a clip during Classic general play
- **THEN** the display continues that artist's remaining clips before moving on, and the next artist differs from the last

#### Scenario: Marquee follows the rotation
- **WHEN** the artist changes on the stage
- **THEN** the marquee label updates to the new artist's name

### Requirement: No voice captions
The display SHALL NOT render callout captions anywhere on the screen. Voice
callouts are audible only.

#### Scenario: Callout plays without a caption
- **WHEN** a Classic voice callout plays at any time
- **THEN** no caption, subtitle or speaker line appears anywhere on the display

### Requirement: Frequent audible callouts
During Classic general play, voice callouts SHALL play regularly — quips and
remarks recur on a short cadence rather than only after long silences — without
speaking over an in-flight line.

#### Scenario: Quips recur during play
- **WHEN** a Classic ball is in play and no callout is sounding
- **THEN** the game plays a staff or patron remark at a regular cadence materially shorter than the previous ~40 s gate

#### Scenario: No overlap
- **WHEN** a callout line is already sounding
- **THEN** routine remarks wait for silence rather than interrupting

### Requirement: Foreground states take precedence
Whenever the HUD foregrounds another state — an overlay, splash, bonus,
standings or any other presentation — the stage and house board SHALL yield and
the footage SHALL resume only when general play does.

#### Scenario: Overlay covers the unit
- **WHEN** a Classic overlay such as bonus or the splash is shown while footage is playing
- **THEN** the overlay is unobstructed by the stage unit

### Requirement: Classic-only presentation
The Floor Show SHALL run only in Classic general play and SHALL NOT appear in
Modern, attract, or non-play states.

#### Scenario: Not shown in attract
- **WHEN** the game is in attract mode
- **THEN** no stage footage plays

#### Scenario: Not shown in Modern
- **WHEN** a Modern game is in play
- **THEN** Classic's Floor Show does not run; Modern's own presentation governs footage
