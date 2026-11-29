# Proposal

## Why

Every shot in Modern helps the player. The kicking target in the middle of the left side ("the back door") is a natural place for the club's one penalty.

## What Changes

- Hitting the back door while hunting a nickel discards the shots already made toward that nickel. The flashing target stays the same.
- Big Otis, the doorman, calls it out, a door-slam sting plays, the screen flashes red, and a "THE BACK DOOR!" card says how many shots were lost.
- The back door no longer scores points. With no shots to lose, or during a song or multiball, it does nothing.

## Capabilities

### Modified Capabilities
- `modern-jukebox`: the nickel hunt gains the back-door penalty.

## Impact

- `ModernCore` posts `modern_back_door`; `ModernNickels` posts `modern_nickel_lost{lost, cost}`.
- New `doorman_back_door` voice pool and `sounds/modern_sfx/back_door.mp3`.
