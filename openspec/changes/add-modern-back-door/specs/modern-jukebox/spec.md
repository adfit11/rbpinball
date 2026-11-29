# Spec Delta

## ADDED Requirements

### Requirement: Lose nickel progress at the back door
While the nickel hunt is running, hitting the back door (the kicking target) SHALL discard the player's shots toward the next nickel without changing the directed location or the nickel cost. Modern SHALL announce the loss with a doorman callout, a sound and an on-screen card. The back door SHALL score no points, and SHALL do nothing when there is no progress to lose or while a song or multiball runs.

#### Scenario: The back door is hit two shots into a four-shot nickel
- **WHEN** the player has made 2 of 4 shots toward a nickel and hits the back door
- **THEN** the progress returns to 0 of 4, the same location keeps flashing, and the screen shows "THE BACK DOOR!" with 2 of 4 shots lost

#### Scenario: Nothing to lose
- **WHEN** the player has no shots toward the next nickel and hits the back door
- **THEN** nothing happens
