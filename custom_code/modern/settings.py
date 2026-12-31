"""Every tunable Modern value, kept together for cabinet tuning."""

# Club locations: name -> (display name, lamp or None, voice character)
LOCATIONS = {
    "bar": ("the Bar", "l_xxx_47", "bartender"),
    "kitchen": ("the Kitchen", "l_xxx_45", "cook"),
    "bandstand": ("the Bandstand", "l_xxx_46", "bandleader"),
    "coat_check": ("the Coat Check", "l_xxx_43", "coat_check"),
    # The Booths are the whole right drop bank, shown by its bank lamp (L29).
    "booths": ("the Booths", "booths", "hostess"),
}
LOCATION_NAMES = tuple(LOCATIONS)
BANDSTAND_QUIET_MS = 1000
# The spinner switch chatters when the ball or a coil shakes the playfield; a spin only counts once it
# has turned this many times with no pause longer than SPIN_GAP_MS, then every turn of it counts.
SPIN_CONFIRM_PULSES = 4
SPIN_GAP_MS = 500

# Base scoring (before the song multiplier)
SCORE_SWITCH = 500            # standup, left return, outlanes
SCORE_SWITCH_HIGH = 1_000     # bumpers, rollunder, kicking target
SCORE_SPIN = 250              # Bandstand unlit
SCORE_SPIN_LIT = 1_000        # Bandstand when L46 (1000 WHEN LIT) is lit
SCORE_DROP = 500              # unlit drop target
SCORE_DROP_BANK_LIT = 1_000   # drop target after its bank is completed (L28/L29)
SCORE_DROP_LIT = 5_000        # cascade-lit drop target (L19-L23, 5000 WHEN LIT)
SCORE_BANK = 10_000
SCORE_LOCATION = 2_500
SCORE_NICKEL = 10_000
SCORE_NICKEL_CAP = 40_000
SCORE_CRATER = 2_500
SCORE_CRATER_LIT = 10_000
SCORE_DROP_THE_NEEDLE = 25_000
SCORE_SPECIAL = 500_000
SPECIAL_SET_STEP = 250_000
SCORE_EXTRA_BALL_OVERFLOW = 100_000

# Nickels
NICKEL_COSTS = (1, 1, 1, 1, 1)

# Input
SELECT_SWITCH = "s_green_button_right_56"
TAP_SWITCH = "s_green_button_right_56"
BACK_DOOR_SWITCH = "s_kicking_target_26"  # the one penalty: it costs the shots made toward the next nickel
SELECT_HOLD_MS = 2000
SONG_READ_MS = 8000  # instructions display time before the ball is released to the shooter and the round starts
SONG_START_MS = 4000  # the artist's song starts this long after the pick, over the crackle
KICKBACK_TIMEOUT_MS = 15_000  # a round clock waiting for the subway kicker starts anyway after this
PLUNGE_REMINDER_FIRST_MS = 5_000  # verbal reminder if the player hasn't plunged yet after the round starts
PLUNGE_REMINDER_MS = 6_000  # repeat interval for "shoot the ball" reminders
SELECT_PROGRESS_MS = 100

# Lamps
FLASH_MS = 250
REFUSAL_GAP_MS = 3000  # a location refuses once, not for every hit in a burst
SONG_LAMPS = tuple(f"l_xxx_{n}" for n in range(33, 43))
MULTIPLIER_LAMPS = ("l_xxx_30", "l_xxx_31", "l_xxx_32")  # song multiplier 2x-4x on in-play scores
OVATION_LAMPS = ("l_xxx_04", "l_xxx_05", "l_xxx_06", "l_xxx_07")  # Standing Ovation 2x-5x on the bonus
CRATER_LAMPS = ("l_xxx_27", "l_xxx_26", "l_xxx_25", "l_xxx_24")  # craters 1..4
DROP_LAMPS = tuple(f"l_xxx_{n}" for n in range(19, 24))  # beside the top bank, left to right
SKILL_BANK = "top_bank"  # the bank the skill-shot cascade lights
BOOTHS_LAMP = "booths"  # virtual: the lamp director maps it to L29 and the standing right-bank drop lamps
BOOTHS_BANK = "right_bank"
BANK_LAMPS = {"top_bank": "l_xxx_28", "right_bank": "l_xxx_29"}
LOCK_LAMPS = ("l_xxx_17", "l_xxx_18")  # LOCK 1, LOCK 2: flashing = qualified, steady = locked, both flashing = Rent Party
LOCK_LAMP = "l_xxx_17"  # primary lock lamp alias for legacy callers
SHOOT_AGAIN_LAMP = "l_xxx_03"  # L1 is the stock tilt relay, not a lamp
SPECIAL_LAMP = "l_xxx_44"
EXTRA_BALL_LAMP = "l_xxx_45"

# Jukebox
SELECTOR_TIMEOUT_MS = 10_000
DEFAULT_SONG_MS = 60_000
MULTIPLIER_EVERY = 5
MAX_SONG_MULTIPLIER = 4
SPECIAL_AFTER_SONGS = 10
EXTRA_BALL_SONGS = (3, 7)
MAX_EXTRA_BALLS = 2
SIDE_DOOR_EXTRA_BALL_MS = 10_000

# Holes
HOLE_HOLD_MS = 1000

# Bonus
BONUS_BUMPER = 250
BONUS_LOCATION = 1_500
BONUS_DROP = 1_000
BONUS_SONG = 10_000
MAX_OVATION = 5

# Tilt
WARNINGS_TO_TILT = 2  # one warning, then tilt

# Callouts
QUIP_GAP_MS = 20_000
NICKEL_ROUND_FLASH_MS = 3_000  # every club lamp flashes this long when the nickel round restarts at double value
TARGET_REMINDER_MS = 12_000  # repeat the nickel target callout this often while hunting
QUIP_CHANCE = 0.35
QUIP_CHECK_MS = 5_000
LOCK_HINT_GAP_MS = 45_000  # the MC nudges toward the top bank at most this often, in place of a quip
GAME_START_CALLOUT_MS = 1_000  # the welcome waits for the new game's HUD to be listening

# Splash

# Song modes (before the song multiplier) — balanced ~100K-200K per completed song
SONG_COMPLETION_AWARD = 50_000
SONG_COMPLETION_SET_STEP = 25_000
HURRY_START, HURRY_END, HURRY_MS = 150_000, 25_000, 30_000
LADDER_RUNGS = (15_000, 30_000, 45_000, 60_000)
LADDER_HOLD_MS = 2_000  # long enough for the rung screen and callout
POT_START, POT_STEP, POT_COLLECT_BONUS, POT_COLLECTS = 2_500, 500, 15_000, 2
ROVE_MS, ROVE_VALUE, ROVE_HITS, ROVE_FREEZE_MS = 6_000, 45_000, 3, 6_000
JACKPOT_VALUES, JACKPOT_STEP, JACKPOTS_TO_COMPLETE = (30_000, 40_000, 50_000, 60_000), 5_000, 3
ROUND_MS = 45_000  # every song mode stops here, however long the song file is
JACKPOT_ROUND_MS = 45_000
PARTY_FACTOR, LAST_DANCE_AWARD = 2, 100_000
ORDER_PICKUP, ORDER_START, ORDER_END, ORDER_MS = 15_000, 135_000, 25_000, 20_000
REQUEST_VALUES, REQUESTS_TO_COMPLETE, FINAL_REQUEST_AWARD = (15_000, 20_000, 25_000, 30_000), 4, 50_000
DANCE_FACTOR, DANCE_HITS, PACKED_FLOOR_AWARD = 3, 20, 75_000
DIAL_STEP_MS, DIAL_AUTO_STOP_MS, HIT_ME_VALUE, HIT_ME_HITS = 250, 5_000, 60_000, 2

# Rent Party multiball (Gate Crasher)
LOCK_BANK = "top_bank"  # completing it lights the lock for one ball
LOCKS_FOR_MULTIBALL = 3
RENT_PARTY_BUILD_UP_MS = 8_000  # the riser and announcement before the locked balls are released
SCORE_LOCK_LIT = 10_000
SCORE_BALL_LOCKED = 25_000
JACKPOT_BASE, JACKPOT_INCREMENT, JACKPOTS_FOR_SUPER = 75_000, 25_000, 3
JACKPOT_SET_STEP = 25_000
SUPER_JACKPOT = 300_000
SUPER_JACKPOT_SET_STEP = 100_000

# Ambient lamp patterns: a background layer on lamps no feature is using (custom_code/modern/ambient.py).
AMBIENT_ENABLED = True
AMBIENT_MS = 50
# Playfield lamp positions from monitor/monitor.yaml (x across, y down). L8, L15 and L16 drive coils.
LAMP_XY = {
    "l_xxx_03": (0.1469, 0.906),
    "l_xxx_04": (0.4166, 0.5715),
    "l_xxx_05": (0.4993, 0.5715),
    "l_xxx_06": (0.3965, 0.5293),
    "l_xxx_07": (0.518, 0.5293),
    "l_xxx_17": (0.4579, 0.6328),
    "l_xxx_18": (0.4566, 0.6001),
    "l_xxx_19": (0.3138, 0.2132),
    "l_xxx_20": (0.3418, 0.1928),
    "l_xxx_21": (0.3645, 0.1737),
    "l_xxx_22": (0.3965, 0.158),
    "l_xxx_23": (0.4339, 0.1431),
    "l_xxx_24": (0.8678, 0.0831),
    "l_xxx_25": (0.8692, 0.1192),
    "l_xxx_26": (0.8598, 0.1553),
    "l_xxx_27": (0.8652, 0.1914),
    "l_xxx_28": (0.4393, 0.2064),
    "l_xxx_29": (0.6622, 0.4884),
    "l_xxx_30": (0.6355, 0.4067),
    "l_xxx_31": (0.6142, 0.3753),
    "l_xxx_32": (0.5861, 0.3406),
    "l_xxx_33": (0.4566, 0.7766),
    "l_xxx_34": (0.4619, 0.7459),
    "l_xxx_35": (0.4406, 0.7146),
    "l_xxx_36": (0.4873, 0.6846),
    "l_xxx_37": (0.4072, 0.6526),
    "l_xxx_38": (0.5354, 0.6226),
    "l_xxx_39": (0.3458, 0.592),
    "l_xxx_40": (0.6101, 0.5613),
    "l_xxx_41": (0.2764, 0.547),
    "l_xxx_42": (0.6769, 0.5354),
    "l_xxx_43": (0.6609, 0.3099),
    "l_xxx_44": (0.4259, 0.0586),
    "l_xxx_45": (0.1949, 0.5027),
    "l_xxx_46": (0.3071, 0.4877),
    "l_xxx_47": (0.4993, 0.0606),
}
