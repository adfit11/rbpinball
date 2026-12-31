extends MPFSlide
## Modern juke joint HUD. Builds its widgets in code, keeps the score strip visible
## under every overlay, and owns the jukebox music and voice callout playback.

const GOLD := Color("#ffcf5a")
const CREAM := Color("#f6e7c8")
const BURGUNDY := Color("#5a1020")
const TEAL := Color("#0f4a4a")
const DIM := Color("#8a7f70")
const BRASS := Color("#7a5a12")
const RED := Color("#8a1010")
const OVERLAY_STYLES := {"teal": TEAL, "gold": BRASS, "red": RED}
const DUCK_DB := -12.0
const VOICE_CUT_MS := 600  # lines posted together play one after another instead of cutting each other off
const LOCATIONS := ["Bar", "Kitchen", "Bandstand", "Coat Check", "Booths"]
const SONG_FADE_S := 2.0  # a song fades out when its round ends instead of cutting off

var title_font: Font = load("res://fonts/modern/Limelight-Regular.ttf")
var neon_font: Font = load("res://fonts/modern/Monoton-Regular.ttf")
var body_font: Font = load("res://fonts/modern/Oswald-Variable.ttf")

const NAMES := {"bar": "Bar", "kitchen": "Kitchen", "bandstand": "Bandstand", "coat_check": "Coat Check", "booths": "Booths"}
const SPEAKER_COLORS := {
	"MC": "#ffcf5a",
	"THE MC": "#ffcf5a",
	"BARTENDER": "#ff9e5a",
	"EARL": "#ff9e5a",
	"COOK": "#ff7b7b",
	"MAMA RUTH": "#ff7b7b",
	"BANDLEADER": "#78d6c6",
	"REVEREND": "#78d6c6",
	"HOSTESS": "#e599f7",
	"MISS RUBY": "#e599f7",
	"COAT CHECK": "#ffd480",
	"HATTIE": "#ffd480",
	"DOORMAN": "#9ec5fe",
	"BIG OTIS": "#9ec5fe",
}
var score_label: Label  # the current player's score, as big as the screen allows
var sub_line: RichTextLabel  # player, ball and the other players' scores
var card: PanelContainer  # the one goal card: the nickel hunt, a mode, Rent Party or the bonus
var card_bar: ProgressBar  # time left in the song, along the top of the card
var card_label: Label
var card_title: RichTextLabel
var card_pips: Pips
var card_line: Label
var card_detail: Label
var lock_chip: PanelContainer
var lock_pips: Pips
var lock_state: Label
var records_bar: PanelContainer
var records_title: Label
var records_track: RecordTrack
var records_count: Label
var status_strip: Label
var freeze_pill: Label
var freeze_hide_ms := 0
var caption: RichTextLabel
var caption_plain := ""
var skill_shot_ready := false
var super_lit := false
var song_live := false
var song_artist := ""
var task_title_text := ""
var task_detail_text := ""
var mode_status := ""
var mode_done := 0
var mode_goal := 0
var rent_live := false
var rent_text := ""
var rent_done := 0
var rent_goal := 3
var rent_next_jackpot := 75000
var rent_super_value := 300000
var rent_total := 0
var rent_screen: Control
var rent_score_label: Label
var rent_total_label: Label
var rent_meta_label: Label
var rent_pips: Array = []
var rent_pip_labels: Array = []
var rent_next_label: Label
var rent_super_panel: PanelContainer
var rent_super_title: Label
var rent_super_sub: Label
var rent_caption_label: Label
var bonus_text := ""
var overlay_root: Control
var selector: Control
var selector_cells: Array = []
var selector_modes: PackedStringArray = PackedStringArray()
var selector_played := 0
var selector_mode_label: Label
var selector_timer: Label
var select_ring: ProgressBar
var music: AudioStreamPlayer
var effects: AudioStreamPlayer  # one-shot effects such as the Rent Party riser
var spin_sfx: AudioStreamPlayer  # pitched spinner/record sound for Big Joe Turner's Build & Collect
var spin_sound: AudioStream
var rent_party_song: AudioStream
var music_fade: Tween  # fades the house band out while the record crackles, and a song out when its round ends
var voice: AudioStreamPlayer
var artist_video: VideoStreamPlayer  # muted performer loop behind the HUD while a song is live
var artist_clips := PackedStringArray()
var artist_clip_last := -1
var voice_queue: Array = []  # [caption, file] lines waiting for the current voice to finish
var voice_started_ms := -VOICE_CUT_MS
const Playlist := preload("res://slides/playlist.gd")
var house_band := Playlist.new(Playlist.HOUSE_BAND_PREFIX, Playlist.HOUSE_BAND_COUNT)
var playing_house_band := false
var between_balls_song: AudioStream
var artist_pick_song: AudioStream  # loops while the jukebox artist selector is open
var between_balls := false  # a drained ball plays its own song until the next ball starts
var song_length_ms := 0.0
var song_elapsed_ms := 0.0
var song_clock_live := false  # the round clock starts when the subway kicks the ball back
var song_paused := false
var selector_deadline := 0.0
var overlay_queue: Array = []
var overlay_busy := false
var bonus_lines: Array = []
var spin_root: Control  # Big Joe Turner's spinning record: shows while the spinner builds the pot
var spin_record: SpinRecord
var spin_pot: Label
var spin_gain: Label
var spin_hide_ms := 0
const SPIN_SHOW_MS := 1500
var hurry_root: Control  # Louis Jordan's hurry-up clock: a ring and the value draining as time runs out
var hurry_clock: HurryClock
var hurry_target: Label
var hurry_secs: Label
var hurry_value: Label
var hurry_live := false
var hurry_total_ms := 1.0
var hurry_elapsed_ms := 0.0
var hurry_start := 0
var hurry_end := 0
var dial_root: Control  # Hit me!'s dial: turns with the playfield lamps and stops where they stop
var dial: HitMeDial
var dial_label: Label
const HURRY_GREEN := Color("#5ad65a")
const HURRY_RED := Color("#ff3b30")
const HURRY_PANIC_MS := 5000.0
const SongStage := preload("res://slides/modern/song_stage.gd")
const MultiplayerStandings := preload("res://slides/multiplayer_standings.gd")
var stage: SongStage  # the artist-mode screen: handbill frame, device, instructions and the video window
var standings: MultiplayerStandings
var pending_video := ""  # the song's video waits until the stage's instructions are read

const EVENTS := [
	"modern_splash_show", "modern_splash_hide", "modern_nickel_directed", "modern_nickel_refused",
	"modern_nickel_awarded", "modern_jukebox_no_nickel", "modern_selector_opened",
	"modern_selector_highlight", "modern_artist_chosen", "modern_selector_closed", "modern_song_started",
	"modern_song_ended", "modern_song_paused", "modern_song_resumed", "modern_voice",
	"modern_select_progress", "modern_lamps_frozen", "modern_skill_shot_ready", "modern_ball_in_play", "modern_drop_the_needle", "modern_ball_saver_ready", "modern_ball_saved",
	"modern_gate_ready", "modern_open_gate", "modern_side_door_save", "modern_next_ball_announce", "modern_multiplayer_final_scores",
	"modern_extra_ball_lit", "modern_award_extra_ball", "modern_ball_locked", "modern_special_lit", "modern_special_awarded",
	"modern_bonus_line", "modern_bonus_total", "modern_bonus_void", "tilt_warning", "tilt",
	"modern_overlay", "modern_mode_status", "modern_task", "ball_will_end", "modern_floor_nickel", "game_ending", "ball_started",
	"modern_pot_spin", "modern_rent_party_build_up", "modern_rent_party_started", "modern_song_shot", "modern_jackpot", "modern_super_jackpot_lit", "modern_super_jackpot", "modern_rent_party_ended",
	"modern_hurry_up_started", "modern_hurry_up_ended", "modern_hit_me_dial", "modern_song_clock_started",
	"modern_song_intro",
]


func _ready() -> void:
	_build()
	standings = MultiplayerStandings.new()
	add_child(standings)
	for e in EVENTS:
		MPF.server.add_event_handler(e, _on_event)
	MPF.game.player_update.connect(_on_player_update)
	_render()
	_play_house_band()


func _exit_tree() -> void:
	for e in EVENTS:
		MPF.server.remove_event_handler(e, _on_event)
	if MPF.game.player_update.is_connected(_on_player_update):
		MPF.game.player_update.disconnect(_on_player_update)
	_set_duck(false)
	super()


# Layout -----------------------------------------------------------------
func _label(text: String, size: int, color: Color = CREAM, font: Font = null) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font if font else body_font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return l


func _panel(color: Color, border: Color = GOLD) -> PanelContainer:
	var p := PanelContainer.new()
	var box := StyleBoxFlat.new()
	box.bg_color = color
	box.border_color = border
	box.set_border_width_all(3)
	box.set_corner_radius_all(10)
	box.content_margin_left = 14
	box.content_margin_right = 14
	box.content_margin_top = 6
	box.content_margin_bottom = 6
	p.add_theme_stylebox_override("panel", box)
	return p


func _rich(size: int, font: Font = null) -> RichTextLabel:
	var r := RichTextLabel.new()
	r.bbcode_enabled = true
	r.fit_content = true
	r.scroll_active = false
	r.autowrap_mode = TextServer.AUTOWRAP_OFF
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.add_theme_font_override("normal_font", font if font else body_font)
	r.add_theme_font_size_override("normal_font_size", size)
	r.add_theme_color_override("default_color", CREAM)
	r.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	r.add_theme_constant_override("shadow_offset_x", 2)
	r.add_theme_constant_override("shadow_offset_y", 2)
	return r


class Pips extends Control:
	## Progress dots: filled gold for each step done, an empty ring for each to go.
	var done := 0
	var total := 0
	var radius := 16.0

	func set_count(d: int, t: int) -> void:
		done = d
		total = t
		visible = t > 0
		custom_minimum_size = Vector2(t * (radius * 2.0 + 12.0), radius * 2.0 + 8.0)
		queue_redraw()

	func _draw() -> void:
		for i in total:
			var c := Vector2(radius + 4.0 + i * (radius * 2.0 + 12.0), size.y / 2.0)
			if i < done:
				draw_circle(c, radius + 4.0, Color(1.0, 0.81, 0.35, 0.3))
				draw_circle(c, radius, Color("#ffcf5a"))
			else:
				draw_arc(c, radius - 1.5, 0, TAU, 40, Color("#ffcf5a"), 3.0)


class RecordTrack extends Control:
	## Ten miniature 45 RPM vinyl records representing records played of 10 (milestones at #5 and #10).
	const TOTAL := 10
	const RADIUS := 11.5
	const GAP := 6.0
	var played := 0

	func _init() -> void:
		custom_minimum_size = Vector2(TOTAL * (RADIUS * 2.0) + (TOTAL - 1) * GAP + 8.0, RADIUS * 2.0 + 8.0)

	func set_played(count: int) -> void:
		var clamped := clampi(count, 0, TOTAL)
		if clamped != played:
			played = clamped
			queue_redraw()

	func _draw() -> void:
		var step := RADIUS * 2.0 + GAP
		var cy := size.y / 2.0
		for i in TOTAL:
			var c := Vector2(RADIUS + 4.0 + i * step, cy)
			var milestone := (i == 4 or i == 9)
			if i < played:
				draw_circle(c, RADIUS + 3.0, Color(1.0, 0.81, 0.35, 0.32))
				draw_circle(c, RADIUS, Color("#ffcf5a"))
				draw_arc(c, RADIUS - 3.0, 0.2, PI * 0.85, 16, Color(0.28, 0.14, 0.02, 0.45), 1.4)
				draw_arc(c, RADIUS - 3.0, PI + 0.2, PI * 1.85, 16, Color(0.28, 0.14, 0.02, 0.45), 1.4)
				draw_circle(c, 4.4, Color("#4a0e1b"))
				draw_circle(c, 1.5, Color("#f6e7c8"))
			else:
				draw_circle(c, RADIUS, Color(0.08, 0.06, 0.07, 0.92))
				var rim := Color("#ffcf5a", 0.65) if milestone else Color("#f6e7c8", 0.28)
				draw_arc(c, RADIUS - 0.8, 0, TAU, 32, rim, 1.8 if milestone else 1.2)
				draw_circle(c, 4.2, Color(0.22, 0.13, 0.15, 0.85))
				draw_circle(c, 1.4, Color(0.03, 0.02, 0.02, 0.95))


func _place(node: Control, x: float, y: float, w: float, h: float) -> Control:
	node.position = Vector2(x, y)
	node.size = Vector2(w, h)
	add_child(node)
	return node


func _build() -> void:
	size = Vector2(1280, 720)
	var bg := TextureRect.new()
	bg.texture = load("res://images/modern/club_background.jpg")
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.modulate = Color(0.55, 0.5, 0.5)
	_place(bg, 0, 0, 1280, 720)

	_new_artist_video(bg)

	score_label = _place(_label("", 150, GOLD, title_font), 0, 0, 1280, 170)
	score_label.add_theme_color_override("font_outline_color", Color(GOLD, 0.22))
	score_label.add_theme_constant_override("outline_size", 16)
	score_label.add_theme_constant_override("shadow_offset_x", 3)
	score_label.add_theme_constant_override("shadow_offset_y", 3)
	sub_line = _place(_rich(30), 0, 176, 1280, 44)

	card = _panel(Color(BURGUNDY, 0.9))
	card.custom_minimum_size = Vector2(800, 0)
	var card_box := VBoxContainer.new()
	card_box.add_theme_constant_override("separation", 4)
	card.add_child(card_box)
	card_bar = ProgressBar.new()
	card_bar.show_percentage = false
	card_bar.custom_minimum_size = Vector2(0, 10)
	var fill := StyleBoxFlat.new()
	fill.bg_color = GOLD
	fill.set_corner_radius_all(5)
	var back := StyleBoxFlat.new()
	back.bg_color = Color(1, 1, 1, 0.15)
	back.set_corner_radius_all(5)
	card_bar.add_theme_stylebox_override("fill", fill)
	card_bar.add_theme_stylebox_override("background", back)
	card_box.add_child(card_bar)
	card_label = _label("", 20, GOLD)
	card_box.add_child(card_label)
	card_title = _rich(66, title_font)
	card_box.add_child(card_title)
	var line := HBoxContainer.new()
	line.alignment = BoxContainer.ALIGNMENT_CENTER
	line.add_theme_constant_override("separation", 14)
	card_pips = Pips.new()
	line.add_child(card_pips)
	card_line = _label("", 30)
	line.add_child(card_line)
	card_box.add_child(line)
	card_detail = _label("", 24, Color("#d8ccb4"))
	card_detail.autowrap_mode = TextServer.AUTOWRAP_WORD
	card_box.add_child(card_detail)
	_place(card, 240, 250, 800, 0)

	lock_chip = _panel(Color(0.03, 0.02, 0.02, 0.82), Color(GOLD, 0.55))
	var lock_box := HBoxContainer.new()
	lock_box.add_theme_constant_override("separation", 14)
	lock_chip.add_child(lock_box)
	lock_box.add_child(_label("LOCKS", 30, GOLD))
	lock_pips = Pips.new()
	lock_pips.radius = 13.0
	lock_box.add_child(lock_pips)
	lock_state = _label("", 28)
	lock_box.add_child(lock_state)
	_place(lock_chip, 440, 530, 0, 0)

	status_strip = _place(_label("", 20, GOLD), 40, 594, 1200, 34)
	freeze_pill = _place(_label("LIGHTS FROZEN!", 22, GOLD, title_font), 440, 560, 400, 30)
	freeze_pill.visible = false
	caption = _place(_rich(26), 90, 640, 1100, 42)
	caption.visible = false

	select_ring = ProgressBar.new()
	select_ring.show_percentage = false
	select_ring.max_value = 1.0
	_place(select_ring, 1040, 540, 220, 14)
	select_ring.visible = false

	spin_root = Control.new()
	_place(spin_root, 30, 120, 260, 300)
	spin_pot = _label("", 30, GOLD, title_font)
	spin_pot.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	spin_root.add_child(spin_pot)
	spin_pot.position = Vector2(0, 0)
	spin_pot.size = Vector2(260, 44)
	spin_record = SpinRecord.new()
	spin_record.position = Vector2(30, 50)
	spin_record.size = Vector2(200, 200)
	spin_record.pivot_offset = Vector2(100, 100)
	spin_root.add_child(spin_record)
	spin_gain = _label("", 34, CREAM, title_font)
	spin_gain.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	spin_root.add_child(spin_gain)
	spin_gain.position = Vector2(0, 256)
	spin_gain.size = Vector2(260, 44)
	spin_gain.pivot_offset = Vector2(130, 22)
	spin_root.visible = false

	hurry_root = Control.new()
	_place(hurry_root, 30, 110, 280, 360)
	hurry_root.pivot_offset = Vector2(140, 180)
	hurry_target = _label("", 30, CREAM, title_font)
	hurry_root.add_child(hurry_target)
	hurry_target.position = Vector2(0, 0)
	hurry_target.size = Vector2(280, 44)
	hurry_clock = HurryClock.new()
	hurry_clock.position = Vector2(30, 50)
	hurry_clock.size = Vector2(220, 220)
	hurry_root.add_child(hurry_clock)
	hurry_secs = _label("", 84, CREAM, title_font)
	hurry_clock.add_child(hurry_secs)
	hurry_secs.position = Vector2.ZERO
	hurry_secs.size = Vector2(220, 220)
	hurry_value = _label("", 40, GOLD, title_font)
	hurry_root.add_child(hurry_value)
	hurry_value.position = Vector2(0, 282)
	hurry_value.size = Vector2(280, 56)
	hurry_root.visible = false

	dial_root = Control.new()
	_place(dial_root, 30, 170, 280, 330)
	dial_root.pivot_offset = Vector2(140, 165)
	dial_label = _label("", 22, CREAM, title_font)
	dial_root.add_child(dial_label)
	dial_label.position = Vector2(0, 0)
	dial_label.size = Vector2(280, 44)
	dial = HitMeDial.new()
	dial.font = body_font
	dial.position = Vector2(20, 70)
	dial.size = Vector2(240, 240)
	dial_root.add_child(dial)
	dial_root.visible = false

	stage = SongStage.new()
	add_child(stage)
	_build_rent_party_screen()
	_build_records_bar()

	overlay_root = Control.new()
	_place(overlay_root, 0, 0, 1280, 720)
	_build_selector()

	music = AudioStreamPlayer.new()
	music.bus = "music"
	add_child(music)
	music.finished.connect(_on_music_finished)
	effects = AudioStreamPlayer.new()
	effects.bus = "effects"
	add_child(effects)
	spin_sfx = AudioStreamPlayer.new()
	spin_sfx.bus = "effects"
	add_child(spin_sfx)
	voice = AudioStreamPlayer.new()
	voice.bus = "voice"
	voice.finished.connect(_voice_done)
	add_child(voice)


func _build_selector() -> void:
	selector = _panel(Color(BURGUNDY, 0.95))
	selector.position = Vector2(140, 90)
	selector.size = Vector2(1000, 540)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	selector.add_child(box)
	box.add_child(_label("PICK A RECORD", 54, GOLD, title_font))
	box.add_child(_label("Ball locked! Tap Right Green to browse  •  Hold to pick  •  Ball releases after instructions", 20, CREAM))
	var grid := GridContainer.new()
	grid.columns = 5
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	box.add_child(grid)
	for i in range(10):
		var cell := _panel(Color(TEAL, 0.9), CREAM)
		cell.custom_minimum_size = Vector2(178, 134)
		var l := _label("", 24)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD
		cell.add_child(l)
		grid.add_child(cell)
		selector_cells.append(cell)
	selector_mode_label = _label("", 22, GOLD)
	selector_mode_label.autowrap_mode = TextServer.AUTOWRAP_WORD
	box.add_child(selector_mode_label)
	selector_timer = _label("", 24, CREAM)
	box.add_child(selector_timer)
	selector.visible = false
	add_child(selector)


func _build_rent_party_screen() -> void:
	rent_screen = Control.new()
	rent_screen.size = Vector2(1280, 720)
	rent_screen.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var bg := ColorRect.new()
	bg.color = Color(0.08, 0.02, 0.04, 0.94)
	bg.size = Vector2(1280, 720)
	rent_screen.add_child(bg)

	var frame := _panel(Color(BURGUNDY, 0.96), GOLD)
	frame.position = Vector2(44, 20)
	frame.size = Vector2(1192, 622)
	rent_screen.add_child(frame)

	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 14)
	frame.add_child(root)

	# Header: title + live score / multiball total
	var header := HBoxContainer.new()
	header.add_theme_constant_override("separation", 20)
	root.add_child(header)

	var title_box := VBoxContainer.new()
	title_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title_box.add_theme_constant_override("separation", 2)
	header.add_child(title_box)
	var title_lbl := _label("RENT PARTY MULTIBALL", 52, GOLD, title_font)
	title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	title_box.add_child(title_lbl)
	rent_meta_label = _label("3 BALLS IN PLAY  •  PLAYER 1  •  BALL 1", 20, CREAM)
	rent_meta_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	title_box.add_child(rent_meta_label)

	var score_panel := _panel(Color(TEAL, 0.92), GOLD)
	score_panel.custom_minimum_size = Vector2(260, 86)
	header.add_child(score_panel)
	var s_box := VBoxContainer.new()
	score_panel.add_child(s_box)
	s_box.add_child(_label("PLAYER SCORE", 15, CREAM))
	rent_score_label = _label("0", 34, GOLD, title_font)
	s_box.add_child(rent_score_label)

	var total_panel := _panel(Color(TEAL, 0.92), GOLD)
	total_panel.custom_minimum_size = Vector2(260, 86)
	header.add_child(total_panel)
	var t_box := VBoxContainer.new()
	total_panel.add_child(t_box)
	t_box.add_child(_label("RENT PARTY TOTAL", 15, CREAM))
	rent_total_label = _label("0", 34, GOLD, title_font)
	t_box.add_child(rent_total_label)

	# Step 1: Hit the Jukebox 3 times for Jackpots
	var step1 := _panel(Color(0.06, 0.22, 0.24, 0.95), CREAM)
	root.add_child(step1)
	var s1_box := VBoxContainer.new()
	s1_box.add_theme_constant_override("separation", 12)
	step1.add_child(s1_box)
	s1_box.add_child(_label("STEP 1: HIT THE JUKEBOX 3 TIMES FOR JACKPOTS", 28, GOLD, title_font))

	var pips_row := HBoxContainer.new()
	pips_row.alignment = BoxContainer.ALIGNMENT_CENTER
	pips_row.add_theme_constant_override("separation", 24)
	s1_box.add_child(pips_row)
	rent_pips.clear()
	rent_pip_labels.clear()
	for i in range(3):
		var pip := _panel(Color(0.12, 0.08, 0.10, 0.95), CREAM)
		pip.custom_minimum_size = Vector2(310, 96)
		var p_box := VBoxContainer.new()
		p_box.alignment = BoxContainer.ALIGNMENT_CENTER
		pip.add_child(p_box)
		p_box.add_child(_label("JUKEBOX JACKPOT %d" % (i + 1), 18, CREAM))
		var status_lbl := _label("NEXT", 28, GOLD, title_font)
		p_box.add_child(status_lbl)
		pips_row.add_child(pip)
		rent_pips.append(pip)
		rent_pip_labels.append(status_lbl)

	rent_next_label = _label("Next Jukebox Jackpot: 75,000  (climbs +25,000 each hit)", 22, CREAM)
	s1_box.add_child(rent_next_label)

	# Step 2: Shoot the Bar for Super Jackpot
	rent_super_panel = _panel(Color(0.06, 0.22, 0.24, 0.95), CREAM)
	rent_super_panel.custom_minimum_size = Vector2(0, 148)
	root.add_child(rent_super_panel)
	var s2_box := VBoxContainer.new()
	s2_box.alignment = BoxContainer.ALIGNMENT_CENTER
	s2_box.add_theme_constant_override("separation", 6)
	rent_super_panel.add_child(s2_box)
	rent_super_title = _label("STEP 2: COLLECT SUPER JACKPOT AT THE BAR", 32, GOLD, title_font)
	s2_box.add_child(rent_super_title)
	rent_super_sub = _label("Hit 3 Jukebox Jackpots to light the Bar for 300,000 points!", 24, CREAM)
	s2_box.add_child(rent_super_sub)

	rent_caption_label = _label("", 22, CREAM)
	rent_caption_label.visible = false
	root.add_child(rent_caption_label)

	rent_screen.visible = false
	add_child(rent_screen)


func _build_records_bar() -> void:
	## Constant 10-record vinyl progress tracker visible across base play, artist rounds, and Rent Party.
	records_bar = _panel(Color(0.05, 0.02, 0.03, 0.92), Color(GOLD, 0.75))
	var box := records_bar.get_theme_stylebox("panel") as StyleBoxFlat
	box.content_margin_top = 4
	box.content_margin_bottom = 4
	box.content_margin_left = 14
	box.content_margin_right = 14
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 10)
	records_bar.add_child(row)
	records_title = _label("SET 1  •  RECORDS", 20, GOLD, title_font)
	row.add_child(records_title)
	records_track = RecordTrack.new()
	row.add_child(records_track)
	records_count = _label("0/10", 20, CREAM, title_font)
	records_count.custom_minimum_size = Vector2(56, 0)
	row.add_child(records_count)
	add_child(records_bar)


func _render_records_bar(active: Dictionary) -> void:
	if records_bar == null:
		return
	var set_num := int(active.get("modern_sets_completed", 0)) + 1
	var played := mini(int(active.get("modern_round_songs", 0)), 10)
	records_title.text = "SET %d  •  RECORDS" % set_num
	records_track.set_played(played)
	records_count.text = "%d/10" % played
	records_count.add_theme_color_override("font_color", GOLD if played >= 10 else CREAM)
	records_bar.visible = true
	records_bar.reset_size()
	var bar_w := records_bar.get_combined_minimum_size().x
	if stage.visible:
		records_bar.position = Vector2(1256.0 - bar_w, 663.0)
	else:
		records_bar.position = Vector2((1280.0 - bar_w) / 2.0, 658.0)


func _render_rent_party_screen(active: Dictionary, number: int) -> void:
	if rent_screen == null:
		return
	var show_rent := rent_live and not stage.visible
	rent_screen.visible = show_rent
	if not show_rent:
		return
	var mult := int(active.get("modern_song_multiplier", 1))
	var ball_num := int(active.get("ball", 1))
	var score_val := int(active.get("score", 0))
	rent_meta_label.text = "3 BALLS IN PLAY  •  PLAYER %d  •  BALL %d  •  JUKE %d×" % [number, ball_num, mult]
	rent_score_label.text = commas(score_val)
	rent_total_label.text = commas(rent_total)
	var goal := maxi(1, rent_goal)
	var cycle_hits := goal if super_lit else (rent_done % goal)
	for i in range(3):
		var pip: PanelContainer = rent_pips[i]
		var lbl: Label = rent_pip_labels[i]
		var sb := pip.get_theme_stylebox("panel") as StyleBoxFlat
		if i < cycle_hits:
			sb.bg_color = GOLD
			sb.border_color = CREAM
			lbl.text = "✓ COLLECTED"
			lbl.add_theme_color_override("font_color", BURGUNDY)
		elif i == cycle_hits and not super_lit:
			sb.bg_color = Color(TEAL, 0.98)
			sb.border_color = GOLD
			lbl.text = commas(rent_next_jackpot * mult)
			lbl.add_theme_color_override("font_color", GOLD)
		else:
			sb.bg_color = Color(0.12, 0.08, 0.10, 0.9)
			sb.border_color = Color(CREAM, 0.4)
			lbl.text = "LOCKED"
			lbl.add_theme_color_override("font_color", Color(CREAM, 0.55))
	var remaining := maxi(0, goal - cycle_hits)
	if super_lit:
		rent_next_label.text = "All 3 Jackpots hit! Keep hitting the Jukebox for %s — or shoot the BAR!" % commas(rent_next_jackpot * mult)
	else:
		rent_next_label.text = "Hit the Jukebox (%d more for Super Jackpot)  •  Next Jackpot: %s" % [remaining, commas(rent_next_jackpot * mult)]
	var s2_sb := rent_super_panel.get_theme_stylebox("panel") as StyleBoxFlat
	if super_lit:
		s2_sb.bg_color = GOLD
		s2_sb.border_color = CREAM
		rent_super_title.text = "★ SUPER JACKPOT LIT — SHOOT THE BAR! ★"
		rent_super_title.add_theme_color_override("font_color", BURGUNDY)
		rent_super_sub.text = "COLLECT %s POINTS AT THE BAR NOW!" % commas(rent_super_value * mult)
		rent_super_sub.add_theme_color_override("font_color", BURGUNDY)
	else:
		s2_sb.bg_color = Color(0.06, 0.22, 0.24, 0.95)
		s2_sb.border_color = CREAM
		rent_super_title.text = "STEP 2: COLLECT SUPER JACKPOT AT THE BAR"
		rent_super_title.add_theme_color_override("font_color", GOLD)
		rent_super_sub.text = "%d more Jukebox Jackpot%s to light the Bar for %s points!" % [
			remaining, "" if remaining == 1 else "s", commas(rent_super_value * mult)]
		rent_super_sub.add_theme_color_override("font_color", CREAM)
	rent_caption_label.text = caption_plain


# Rendering --------------------------------------------------------------
func _on_player_update(_variable: String, _value: Variant) -> void:
	_render()


func _render() -> void:
	var active: Dictionary = MPF.game.player
	var number := int(active.get("number", 1))
	var big := 120 if song_live or rent_live else 150
	score_label.text = commas(int(active.get("score", 0)))
	var font_size := big
	while font_size > 60 and title_font.get_string_size(score_label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x > 1200:
		font_size -= 6
	score_label.add_theme_font_size_override("font_size", font_size)
	score_label.size.y = big + 20
	var others := ""
	for i in range(MPF.game.players.size()):
		if i + 1 != number:
			others += "     [color=#a89a86]P%d %s[/color]" % [i + 1, commas(int(MPF.game.players[i].get("score", 0)))]
	sub_line.text = "[center]PLAYER %d  •  BALL %d%s[/center]" % [number, int(active.get("ball", 1)), others]
	sub_line.position.y = big + 26
	lock_pips.set_count(int(active.get("modern_locked_balls", 0)), 3)
	var lit := int(active.get("modern_lock_lit", 0)) == 1
	var stealable := 0
	for i in range(MPF.game.players.size()):
		if i + 1 != number:
			stealable += int(MPF.game.players[i].get("modern_locked_balls", 0))
	var locks := int(active.get("modern_locked_balls", 0))
	if lit and stealable > 0:
		lock_state.text = "LOCK LIT  •  STEAL %d!" % stealable
	elif lit and locks >= 2:
		lock_state.text = "RENT PARTY READY!"
	elif lit and locks == 1:
		lock_state.text = "LOCK 2 & SONG READY"
	elif lit:
		lock_state.text = "LOCK 1 & SONG READY"
	elif stealable > 0:
		lock_state.text = "Nickel to steal %d" % stealable
	elif locks >= 2:
		lock_state.text = "Next Nickel = RENT PARTY!"
	elif locks == 1:
		lock_state.text = "1 more song → Rent Party"
	else:
		lock_state.text = "2 songs → Rent Party"
	lock_state.add_theme_color_override("font_color", GOLD if lit else CREAM)
	lock_chip.visible = not rent_live and bonus_text == ""
	lock_chip.modulate = Color(1, 1, 1, 0.35) if song_live else Color.WHITE  # locks don't advance during a song
	_render_status_strip(active)
	_render_card(active)
	var staged := stage.visible or rent_live
	for node in [score_label, sub_line, card, status_strip]:
		node.visible = not staged
	lock_chip.visible = lock_chip.visible and not staged
	_render_rent_party_screen(active, number)
	_render_records_bar(active)
	if stage.visible:
		var scores := []
		for pl in MPF.game.players:
			scores.append(int(pl.get("score", 0)))
		var ovation := mini(5, 1 + int(active.get("modern_ovation", 0)) + int(active.get("modern_songs_completed_ball", 0)))
		stage.set_players(scores, number, int(active.get("ball", 1)), [
			["ENCORE", "×%d" % ovation],
			["LOCKS", "%d OF 3" % int(active.get("modern_locked_balls", 0))],
			["NICKEL", "READY" if int(active.get("modern_nickel", 0)) > 0 else "NONE"]])


func _accent(text: String) -> String:
	## The last word in gold, as on the jukebox signs.
	var cut := text.rfind(" ")
	if cut < 0:
		return "[color=#ffcf5a]%s[/color]" % text
	return "%s [color=#ffcf5a]%s[/color]" % [text.left(cut), text.substr(cut + 1)]


func _render_status_strip(active: Dictionary) -> void:
	var set_num := int(active.get("modern_sets_completed", 0)) + 1
	var songs_n := int(active.get("modern_round_songs", 0))
	var parts: Array = []
	if set_num == 1 and songs_n < 5:
		parts.append("5 RECORDS → 2× JUKE")
	elif songs_n < 10:
		parts.append("10 RECORDS → SPECIAL @ BAR")
	else:
		parts.append("SPECIAL LIT @ BAR!")
	var mult := maxi(1, int(active.get("modern_song_multiplier", 1)))
	if mult > 1:
		parts.append("JUKE %d×" % mult)
	if int(active.get("modern_extra_ball_lit", 0)) > 0:
		parts.append("EXTRA BALL @ KITCHEN")
	if int(active.get("modern_special_state", 0)) == 1:
		parts.append("SPECIAL @ BAR")
	if int(active.get("modern_ball_saver_ready", 0)) > 0:
		parts.append("BOUNCER READY")
	if int(active.get("modern_gate_open", 0)) > 0:
		parts.append("SIDE DOOR OPEN")
	elif int(active.get("modern_gate_ready", 0)) > 0:
		parts.append("SIDE DOOR @ COAT CHECK")
	status_strip.text = "  •  ".join(parts)


func _render_card(active: Dictionary) -> void:
	var label := "NEXT"
	var title := ""
	var line := ""
	var detail := ""
	var done := 0
	var goal := 0
	var song_mode := task_title_text.begins_with("SONG MODE: ")
	if bonus_text != "":
		label = "END OF BALL"
		title = _accent("BONUS RECEIPT")
		line = bonus_text
		detail = "\n".join(bonus_lines)
	elif rent_live:
		label = "MULTIBALL  •  SUPER JACKPOT!" if super_lit else "MULTIBALL"
		title = _accent("SUPER JACKPOT AT THE BAR") if super_lit else _accent("RENT PARTY")
		line = "300,000 points at the Bar!" if super_lit else rent_text
		done = 0 if super_lit else rent_done
		goal = 0 if super_lit else rent_goal
	elif song_live or song_mode:
		label = "UP NEXT"
		title = _accent(task_title_text.trim_prefix("SONG MODE: "))
		detail = task_detail_text.trim_suffix(" Finish before the record ends.")
		if song_live:
			line = mode_status
			done = mode_done
			goal = mode_goal
	elif task_title_text == "RENT PARTY!" and not rent_live:
		label = "RENT PARTY!"
		title = _accent("THE BACK ROOM IS FULL!")
		line = task_detail_text
	elif skill_shot_ready:
		label = "SKILL SHOT"
		title = _accent("DROP THE NEEDLE")
		line = "Hit the lit top drop  •  +25,000, Encore & Bouncer"
		detail = "Tap Right Green to freeze the cascade (6 s)"
	elif int(active.get("modern_nickel", 0)) > 0 and int(active.get("modern_locked_balls", 0)) >= 2:
		label = "RENT PARTY READY"
		title = "HIT THE " + _accent("JUKEBOX")
		line = "2 balls locked  •  Play the Juke to launch 3-ball Rent Party!"
	elif int(active.get("modern_nickel", 0)) > 0:
		var locked_n := int(active.get("modern_locked_balls", 0))
		title = "PLAY THE " + _accent("JUKEBOX")
		if locked_n == 1:
			line = "Nickel ready  •  hit the Jukebox to lock Ball 2 & pick an artist"
			detail = "Next Nickel after this launches 3-ball Rent Party Multiball!"
		else:
			line = "Nickel ready  •  hit the Jukebox to lock Ball 1 & pick an artist"
			detail = "2 artist rounds lock 2 balls  •  3rd Nickel launches Rent Party Multiball"
	else:
		var target := str(active.get("modern_nickel_target", ""))
		var locked_n := int(active.get("modern_locked_balls", 0))
		if target in NAMES:
			title = "SHOOT THE " + _accent(str(NAMES[target]).to_upper())
			line = "Nickel"
			done = int(active.get("modern_nickel_progress", 0))
			goal = int(active.get("modern_nickel_cost", 1))
		else:
			title = "GET A " + _accent("NICKEL")
			line = "Visit the club staff"
		if locked_n >= 2:
			detail = "2 balls locked  •  1 more Nickel + hit the Jukebox for RENT PARTY MULTIBALL!"
		elif locked_n == 1:
			detail = "1 ball locked  •  1 more song, then your next Nickel starts Rent Party Multiball"
		else:
			detail = "2 songs lock 2 balls  •  3rd Nickel launches 3-ball Rent Party Multiball"
	if not song_live:
		card_label.text = label
	card_title.text = "[center]%s[/center]" % title
	card_title.add_theme_font_size_override("normal_font_size", 56 if song_live or rent_live else 66)
	card_pips.set_count(done, goal if goal <= 6 else 0)  # long counts such as 25 dancers stay in the text
	card_line.text = line
	card_line.visible = line != ""
	card_detail.text = detail
	card_detail.visible = detail != ""
	card_bar.visible = song_live
	card.position.y = sub_line.position.y + 56


func _extra_ball_lit() -> bool:
	return int(MPF.game.player.get("modern_extra_ball_lit", 0)) == 1


func _process(delta: float) -> void:
	_spin_process(delta)
	_hurry_process(delta)
	_dial_process(delta)
	if freeze_pill.visible and Time.get_ticks_msec() >= freeze_hide_ms:
		freeze_pill.visible = false
	if stage.visible:
		stage.tick(delta)
		stage.caption.text = ""
		hurry_root.visible = false
		stage.device.visible = not dial_root.visible
		if stage.slot == 1 and hurry_secs.text != "":
			stage.set_hurry(hurry_secs.text, hurry_value.text)
		if song_length_ms > 0:
			stage.set_clock(int(ceil(max(0.0, song_length_ms - song_elapsed_ms) / 1000.0)), song_paused)
	if song_live and song_length_ms > 0:
		if not song_paused and song_clock_live:
			song_elapsed_ms += delta * 1000.0
		card_bar.value = 100.0 * (1.0 - min(1.0, song_elapsed_ms / song_length_ms))
		var left := int(ceil(max(0.0, song_length_ms - song_elapsed_ms) / 1000.0))
		card_label.text = "%s  •  %s" % [song_artist.to_upper(), "PAUSED" if song_paused else ("%d:%02d LEFT" % [left / 60, left % 60])]
	var side := hurry_root.visible or spin_root.visible or dial_root.visible  # mode widgets sit on the left
	var w := 720.0 if side else 800.0
	card.custom_minimum_size.x = w
	card.size = Vector2(w, 0)
	card.position.x = 320.0 if side else (1280.0 - w) / 2.0
	lock_chip.size = Vector2.ZERO
	lock_chip.position = Vector2((1280.0 - lock_chip.size.x) / 2.0, min(card.position.y + card.size.y + 24.0, 580.0))
	if selector.visible:
		var left: float = max(0.0, selector_deadline - Time.get_ticks_msec() / 1000.0)
		selector_timer.text = "TAP GREEN TO MOVE  •  HOLD GREEN TO PLAY  •  %d" % ceil(left)


# Big Joe Turner's spinner ------------------------------------------------
class SpinRecord extends Control:
	## A 78 on the turntable: grooves, a gold label and a shine line so the spin reads.
	var speed := 0.0  # radians per second; each spin kicks it, then it coasts down

	func _draw() -> void:
		var c := size / 2.0
		var r: float = min(size.x, size.y) / 2.0
		draw_circle(c, r, Color("#111111"))
		for i in range(6):
			draw_arc(c, r * (0.92 - i * 0.08), 0, TAU, 64, Color(0.3, 0.3, 0.3, 0.8), 1.5)
		draw_circle(c, r * 0.36, Color("#ffcf5a"))
		draw_circle(c, r * 0.05, Color("#111111"))
		draw_line(c + Vector2(r * 0.4, 0), c + Vector2(r * 0.95, 0), Color(1, 1, 1, 0.6), 4.0)
		draw_line(c - Vector2(r * 0.4, 0), c - Vector2(r * 0.95, 0), Color(1, 1, 1, 0.25), 3.0)


static func commas(n: int) -> String:
	var s := str(abs(n))
	var out := ""
	while s.length() > 3:
		out = "," + s.right(3) + out
		s = s.left(s.length() - 3)
	return ("-" if n < 0 else "") + s + out


func _show_spin(payload: Dictionary) -> void:
	spin_pot.text = "POT " + commas(int(payload.get("pot", 0)))
	spin_gain.text = "+" + commas(int(payload.get("gain", 0)))
	spin_record.speed = min(spin_record.speed + 14.0, 40.0)
	spin_root.visible = true
	spin_hide_ms = Time.get_ticks_msec() + SPIN_SHOW_MS
	spin_gain.scale = Vector2(1.5, 1.5)
	create_tween().tween_property(spin_gain, "scale", Vector2.ONE, 0.2)
	_play_spin_sfx()


func _play_spin_sfx() -> void:
	if spin_sound == null:
		spin_sound = _load_audio("res://sounds/modern_sfx/record_spin.mp3")
		if spin_sound is AudioStreamMP3:
			spin_sound.loop = false
	if spin_sfx and spin_sound:
		spin_sfx.stream = spin_sound
		spin_sfx.pitch_scale = lerpf(0.95, 1.65, clampf(spin_record.speed / 40.0, 0.0, 1.0))
		spin_sfx.volume_db = -2.0
		spin_sfx.play()


func _spin_process(delta: float) -> void:
	if not spin_root.visible:
		return
	spin_record.rotation += spin_record.speed * delta
	spin_record.speed *= exp(-1.2 * delta)
	if Time.get_ticks_msec() >= spin_hide_ms:
		spin_root.visible = false
		spin_record.speed = 0.0


# Louis Jordan's hurry-up -------------------------------------------------
class HurryClock extends Control:
	## A stopwatch face: the ring empties clockwise and turns green -> gold -> red as the value drains.
	var left := 1.0
	var color := Color("#5ad65a")
	var glow := 0.0

	func _draw() -> void:
		var c := size / 2.0
		var r: float = min(size.x, size.y) / 2.0
		draw_circle(c, r, Color(0.05, 0.03, 0.02, 0.85))
		if glow > 0.0:
			draw_circle(c, r, Color(color.r, color.g, color.b, 0.25 * glow))
		for i in range(20):
			var a := -PI / 2 + TAU * i / 20.0
			var d := Vector2(cos(a), sin(a))
			draw_line(c + d * r * 0.74, c + d * r * 0.82, Color(1, 1, 1, 0.35), 2.0)
		draw_arc(c, r * 0.91, 0, TAU, 96, Color(0.25, 0.2, 0.15, 0.9), 14.0)
		if left > 0.0:
			draw_arc(c, r * 0.91, -PI / 2, -PI / 2 + TAU * left, 96, color, 14.0)
			var tip := -PI / 2 + TAU * left
			draw_circle(c + Vector2(cos(tip), sin(tip)) * r * 0.91, 10.0, Color.WHITE)


func _hurry_color(left: float) -> Color:
	if left > 0.5:
		return HURRY_GREEN.lerp(GOLD, (1.0 - left) * 2.0)
	return GOLD.lerp(HURRY_RED, clamp((0.5 - left) * 4.0, 0.0, 1.0))


func _start_hurry(payload: Dictionary) -> void:
	hurry_total_ms = max(1.0, float(payload.get("ms", 20000)))
	hurry_start = int(payload.get("start", 0))
	hurry_end = int(payload.get("end", 0))
	hurry_elapsed_ms = 0.0
	hurry_target.text = "SHOOT " + str(payload.get("target", "")).to_upper()
	hurry_live = true
	hurry_root.position.x = 30.0
	hurry_root.modulate = Color.WHITE
	hurry_root.scale = Vector2(0.3, 0.3)
	hurry_root.visible = true
	create_tween().tween_property(hurry_root, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _hurry_process(delta: float) -> void:
	if not hurry_live:
		return
	if not song_paused:
		hurry_elapsed_ms = min(hurry_total_ms, hurry_elapsed_ms + delta * 1000.0)
	var remaining := hurry_total_ms - hurry_elapsed_ms
	var left := remaining / hurry_total_ms
	var color := _hurry_color(left)
	hurry_clock.left = left
	hurry_clock.color = color
	hurry_secs.text = "%d" % ceil(remaining / 1000.0)
	hurry_value.text = commas(int(max(hurry_end, hurry_start - (hurry_start - hurry_end) * (1.0 - left))))
	hurry_value.add_theme_color_override("font_color", color.lerp(GOLD, 0.4))
	var t := Time.get_ticks_msec() / 1000.0
	var warn := CREAM
	if remaining < HURRY_PANIC_MS:  # the last five seconds: the clock throbs faster and the numbers flash red
		var rate := lerpf(6.0, 16.0, 1.0 - remaining / HURRY_PANIC_MS)
		var beat := 0.5 + 0.5 * sin(t * rate)
		hurry_root.scale = Vector2.ONE * (1.0 + 0.06 * beat)
		hurry_clock.glow = beat
		warn = HURRY_RED if beat > 0.5 else CREAM
	elif hurry_elapsed_ms > 400.0:  # after the pop-in tween
		hurry_root.scale = Vector2.ONE
		hurry_clock.glow = 0.0
	hurry_secs.add_theme_color_override("font_color", warn)
	hurry_target.add_theme_color_override("font_color", warn)
	hurry_clock.queue_redraw()


func _end_hurry(payload: Dictionary) -> void:
	if not hurry_root.visible:
		return
	hurry_live = false
	hurry_clock.glow = 0.0
	hurry_clock.queue_redraw()
	var tw := create_tween()
	if payload.get("collected", false):
		hurry_target.text = "COLLECTED!"
		hurry_target.add_theme_color_override("font_color", GOLD)
		hurry_value.text = commas(int(payload.get("value", 0)))
		hurry_value.add_theme_color_override("font_color", GOLD)
		tw.tween_property(hurry_root, "scale", Vector2(1.3, 1.3), 0.25).set_trans(Tween.TRANS_BACK)
		tw.tween_interval(0.9)
	else:
		hurry_target.text = "TOO LATE!"
		hurry_target.add_theme_color_override("font_color", HURRY_RED)
		hurry_secs.text = "0"
		hurry_value.text = commas(hurry_end)
		hurry_clock.left = 0.0
		for dx in [-14.0, 12.0, -9.0, 6.0, 0.0]:
			tw.tween_property(hurry_root, "position:x", 30.0 + dx, 0.05)
		tw.tween_interval(0.8)
	tw.tween_property(hurry_root, "modulate:a", 0.0, 0.4)
	tw.tween_callback(func(): hurry_root.visible = false)


# Hit me!'s dial ----------------------------------------------------------
class HitMeDial extends Control:
	## A wheel of the five locations under a fixed pointer; it turns one wedge per lamp step.
	var names := PackedStringArray()
	var top := 0  # the wedge under the pointer
	var angle := 0.0
	var target_angle := 0.0
	var landed := false
	var glow := 0.0
	var font: Font

	func _draw() -> void:
		var n := names.size()
		if n == 0:
			return
		var c := size / 2.0
		var r: float = min(size.x, size.y) / 2.0
		var seg := TAU / n
		if landed:
			draw_circle(c, r + 10.0, Color(1.0, 0.81, 0.35, 0.25 + 0.35 * glow))
		for i in n:
			var mid := -PI / 2 + angle + i * seg
			var pts := PackedVector2Array([c])
			for k in 13:
				var a := mid - seg / 2.0 + seg * k / 12.0
				pts.append(c + Vector2(cos(a), sin(a)) * r)
			var color := Color("#0f4a4a") if i % 2 == 0 else Color("#5a1020")
			if landed and i == top:
				color = Color("#ffcf5a")
			draw_colored_polygon(pts, color)
			draw_line(c, c + Vector2(cos(mid - seg / 2.0), sin(mid - seg / 2.0)) * r, Color("#f6e7c8"), 2.0)
			draw_set_transform(c + Vector2(cos(mid), sin(mid)) * r * 0.62, mid + PI / 2, Vector2.ONE)
			draw_string(font, Vector2(-60, 8), names[i].to_upper(), HORIZONTAL_ALIGNMENT_CENTER, 120, 20,
				Color("#111111") if landed and i == top else Color("#f6e7c8"))
			draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
		draw_arc(c, r, 0, TAU, 64, Color("#ffcf5a"), 4.0)
		draw_circle(c, r * 0.16, Color("#ffcf5a"))
		draw_colored_polygon(PackedVector2Array([c + Vector2(0, -r + 18), c + Vector2(-16, -r - 22), c + Vector2(16, -r - 22)]), Color.WHITE)


func _show_dial(payload: Dictionary) -> void:
	var index := int(payload.get("index", -1))
	if index < 0:
		dial_root.visible = false
		return
	dial.names = str(payload.get("names", "")).split("|")
	var n: int = max(1, dial.names.size())
	var seg := TAU / n
	if not dial_root.visible:
		dial.top = index
		dial.angle = -index * seg
		dial.target_angle = dial.angle
		dial_root.visible = true
		dial_root.scale = Vector2(0.3, 0.3)
		create_tween().tween_property(dial_root, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	else:
		dial.target_angle -= posmod(index - dial.top, n) * seg  # always turns the same way
		dial.top = index
	var was_landed := dial.landed
	dial.landed = not payload.get("spinning", true)
	if dial.landed:
		dial_label.text = "SHOOT THE " + dial.names[index].to_upper()
		dial_label.add_theme_color_override("font_color", GOLD)
		if not was_landed:
			dial_root.scale = Vector2(1.25, 1.25)
			create_tween().tween_property(dial_root, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK)
	else:
		dial_label.text = "TAP GREEN TO STOP!"


func _dial_process(delta: float) -> void:
	if not dial_root.visible:
		return
	dial.angle = lerpf(dial.angle, dial.target_angle, 1.0 - exp(-18.0 * delta))
	var beat := 0.5 + 0.5 * sin(Time.get_ticks_msec() / 1000.0 * 8.0)
	dial.glow = beat
	if not dial.landed:
		dial_label.add_theme_color_override("font_color", CREAM.lerp(GOLD, beat))
	dial.queue_redraw()


# Overlays ---------------------------------------------------------------
func flash_screen(color: Color = GOLD, pulses: int = 3) -> void:
	## Jackpot celebration: the whole screen pulses in colour behind the overlay card.
	var flash := ColorRect.new()
	flash.color = color
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_place(flash, 0, 0, 1280, 720)
	move_child(flash, overlay_root.get_index())
	flash.modulate.a = 0.0
	var tw := create_tween()
	for i in pulses:
		tw.tween_property(flash, "modulate:a", 0.55, 0.08)
		tw.tween_property(flash, "modulate:a", 0.0, 0.22)
	tw.tween_callback(flash.queue_free)


func show_overlay(title: String, subtitle: String = "", ms: int = 2000, color: Color = BURGUNDY,
		still_true: Callable = Callable()) -> void:
	## still_true is checked when a queued card reaches the screen; the card is dropped if it no longer holds.
	overlay_queue.append([title, subtitle, ms, color, still_true if overlay_busy else Callable()])
	if not overlay_busy:
		_next_overlay()


func _next_overlay() -> void:
	if overlay_queue.is_empty():
		overlay_busy = false
		return
	overlay_busy = true
	var item: Array = overlay_queue.pop_front()
	if item[4].is_valid() and not item[4].call():
		_next_overlay()
		return
	var card := _panel(Color(item[3], 0.92))
	var box := VBoxContainer.new()
	card.add_child(box)
	var t := _label(item[0], 64, GOLD, title_font)
	t.autowrap_mode = TextServer.AUTOWRAP_WORD
	t.custom_minimum_size = Vector2(760, 0)
	box.add_child(t)
	if item[1]:
		var s := _label(item[1], 30, CREAM)
		s.autowrap_mode = TextServer.AUTOWRAP_WORD
		s.custom_minimum_size = Vector2(760, 0)
		box.add_child(s)
	card.size = Vector2(820, 0)
	overlay_root.add_child(card)
	card.position = Vector2(230, 230)
	card.pivot_offset = Vector2(410, 100)
	card.scale = Vector2(0.6, 0.6)
	card.modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(card, "scale", Vector2.ONE, 0.18).set_trans(Tween.TRANS_BACK)
	tw.parallel().tween_property(card, "modulate:a", 1.0, 0.18)
	tw.tween_interval(item[2] / 1000.0)
	tw.tween_property(card, "modulate:a", 0.0, 0.2)
	tw.tween_callback(func():
		card.queue_free()
		_next_overlay())


func _show_selector(payload: Dictionary) -> void:
	var names: PackedStringArray = str(payload.get("names", "")).split("|")
	selector_modes = str(payload.get("modes", "")).split("|")
	selector_played = int(payload.get("played", 0))
	for i in range(selector_cells.size()):
		var l: Label = selector_cells[i].get_child(0)
		l.text = "%d\n%s" % [i + 1, names[i] if i < names.size() else ""]
		selector_cells[i].modulate = Color(0.4, 0.4, 0.4) if selector_played & (1 << i) else Color.WHITE
	selector_deadline = Time.get_ticks_msec() / 1000.0 + float(payload.get("timeout_ms", 10000)) / 1000.0
	_highlight(int(payload.get("highlight", 0)))
	selector.visible = true
	selector.scale = Vector2(0.8, 0.8)
	selector.pivot_offset = selector.size / 2
	create_tween().tween_property(selector, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK)


func _highlight(index: int) -> void:
	for i in range(selector_cells.size()):
		var box: StyleBoxFlat = selector_cells[i].get_theme_stylebox("panel").duplicate()
		box.border_color = GOLD if i == index else CREAM
		box.set_border_width_all(8 if i == index else 2)
		box.bg_color = Color(GOLD, 0.35) if i == index else Color(TEAL, 0.9)
		selector_cells[i].add_theme_stylebox_override("panel", box)
	var mode_desc := selector_modes[index] if index < selector_modes.size() else ""
	var suffix := "  (ALREADY PLAYED)" if selector_played & (1 << index) else ""
	selector_mode_label.text = ("MODE: %s%s" % [mode_desc, suffix]) if mode_desc != "" else ""


# Audio ------------------------------------------------------------------
func _load_audio(path: String) -> AudioStream:
	if ResourceLoader.exists(path):
		return load(path)
	var file := ProjectSettings.globalize_path(path)
	if FileAccess.file_exists(file):
		return AudioStreamMP3.load_from_file(file)
	return null


func _fade_out_music(seconds: float = 1.0, then: Callable = Callable()) -> void:
	_stop_music_fade()
	if not music.playing or music.stream_paused:
		music.stop()
		if then.is_valid():
			then.call()
		return
	music_fade = create_tween()
	music_fade.tween_property(music, "volume_db", -60.0, seconds)
	music_fade.tween_callback(music.stop)
	if then.is_valid():
		music_fade.tween_callback(then)


func _stop_music_fade() -> void:
	if music_fade:
		music_fade.kill()
		music_fade = null


func _play_house_band() -> void:
	## A fresh random pick of ten house-band tracks each time base music starts (new ball, after a song, or when one ends).
	_stop_music_fade()
	var stream := house_band.next_stream()
	playing_house_band = stream != null
	if stream:
		music.stream = stream
		music.volume_db = -8.0
		music.play()


func _on_music_finished() -> void:
	if playing_house_band:
		_play_house_band()


func _play_artist_pick() -> void:
	if artist_pick_song == null:
		artist_pick_song = _load_audio("res://sounds/modern_music/artist_pick.mp3")
	if artist_pick_song is AudioStreamMP3:
		artist_pick_song.loop = true
	playing_house_band = false
	_stop_music_fade()
	music.stop()
	if artist_pick_song:
		music.stream = artist_pick_song
		music.volume_db = 0.0
		music.play()


func _play_rent_party_build_up() -> void:
	_fade_out_music(0.5)
	var stream := _load_audio("res://sounds/modern_sfx/rent_party_build_up.mp3")
	if stream:
		effects.stream = stream
		effects.volume_db = 0.0
		effects.play()


func _play_rent_party() -> void:
	## Loops for as long as the multiball is alive.
	effects.stop()
	if rent_party_song == null:
		rent_party_song = _load_audio("res://sounds/modern_music/rent_party.mp3")
		if rent_party_song is AudioStreamMP3:
			rent_party_song.loop = true
	_stop_music_fade()
	music.stop()
	playing_house_band = false
	if rent_party_song:
		music.stream = rent_party_song
		music.volume_db = 0.0
		music.play()


func _play_between_balls() -> void:
	playing_house_band = false
	if between_balls_song == null:
		between_balls_song = _load_audio("res://sounds/modern_music/between_balls.mp3")
	if between_balls_song is AudioStreamMP3:
		between_balls_song.loop = true
	_stop_music_fade()
	music.stop()
	if between_balls_song:
		music.stream = between_balls_song
		music.volume_db = -6.0
		music.play()


static func artist_clip_paths(song_path: String) -> PackedStringArray:
	## res://videos/modern/jukebox/<folder>/clip_01.ogv, clip_02.ogv ...: short sections of the artist's footage.
	var folder := song_path.get_base_dir().get_file()
	var paths := PackedStringArray()
	for i in range(1, 100):
		var path := "res://videos/modern/jukebox/%s/clip_%02d.ogv" % [folder, i]
		if not ResourceLoader.exists(path):
			break
		paths.append(path)
	return paths


static func artist_video_paths(song_path: String) -> PackedStringArray:
	## res://sounds/music/jukebox/<folder>/song_<n>.mp3 -> song video, artist video. Only the artist's own footage plays.
	var folder := song_path.get_base_dir().get_file()
	var base := "res://videos/modern/jukebox/"
	var name := song_path.get_file().get_basename().replace("song_", "video_")
	return PackedStringArray([base + folder + "/" + name + ".ogv", base + folder + "/video.ogv"])


func _new_artist_video(below: Control) -> void:
	## A fresh player per song: reusing one VideoStreamPlayer for a new Theora stream can hang Godot.
	artist_video = VideoStreamPlayer.new()
	artist_video.expand = true
	artist_video.loop = true
	artist_video.volume_db = -80.0
	artist_video.modulate = Color(0.55, 0.55, 0.55)
	artist_video.visible = false
	var parent := below.get_parent()
	parent.add_child(artist_video)
	parent.move_child(artist_video, below.get_index() + 1)
	_fit_video()


func _fit_video() -> void:
	var staged := stage != null and artist_video.get_parent() == stage.video_slot
	artist_video.position = Vector2.ZERO
	artist_video.size = stage.video_slot.size if staged else Vector2(1280, 720)
	artist_video.modulate = Color.WHITE if staged else Color(0.55, 0.55, 0.55)


func _stage_video(on: bool) -> void:
	## The artist video plays in the stage's window while the stage shows, and full screen otherwise.
	var parent: Node = stage.video_slot if on else self
	if artist_video.get_parent() != parent:
		artist_video.reparent(parent, false)
		if not on:
			move_child(artist_video, score_label.get_index())
	_fit_video()


func _open_stage(payload: Dictionary) -> void:
	stage.open(payload)
	_stage_video(true)
	for root in [dial_root, spin_root]:
		move_child(root, stage.get_index() + 1)
	dial_root.position = Vector2(34, 200)
	spin_root.position = Vector2(44, 215)


func _end_stage_intro() -> void:
	if stage.end_intro() and pending_video != "":
		_play_artist_video(pending_video)
	pending_video = ""


func _close_stage() -> void:
	if not stage.visible:
		return
	stage.close()
	pending_video = ""
	_stage_video(false)
	dial_root.position = Vector2(30, 170)
	spin_root.position = Vector2(30, 120)


func _play_artist_video(song_path: String) -> void:
	_stop_artist_video()
	var paths := artist_video_paths(song_path)
	if ResourceLoader.exists(paths[0]):
		_start_artist_video(load(paths[0]) as VideoStream, true)
		return
	# Godot's Theora player can't seek, so a random start is a random section, then another, for the whole song.
	artist_clips = artist_clip_paths(song_path)
	if not artist_clips.is_empty():
		artist_clip_last = -1
		_next_artist_clip()
		return
	for path in paths.slice(1):
		if ResourceLoader.exists(path):
			_start_artist_video(load(path) as VideoStream, true)
			return


func _next_artist_clip() -> void:
	if artist_clips.is_empty() or not song_live:
		return
	var choices: Array = range(artist_clips.size()).filter(func(i): return i != artist_clip_last)
	if choices.is_empty():
		choices = [0]
	artist_clip_last = choices.pick_random()
	if artist_video.stream != null:
		_replace_artist_video()
	_start_artist_video(load(artist_clips[artist_clip_last]) as VideoStream, false)


func _start_artist_video(stream: VideoStream, loop: bool) -> void:
	if stream == null:
		return
	artist_video.stream = stream
	artist_video.loop = loop
	if not loop:
		artist_video.finished.connect(_next_artist_clip, CONNECT_DEFERRED)
	artist_video.visible = true
	artist_video.play()
	artist_video.paused = song_paused


func _stop_artist_video() -> void:
	artist_clips = PackedStringArray()
	_replace_artist_video()


func _replace_artist_video() -> void:
	## Each stream gets a fresh player: reusing one VideoStreamPlayer for a new Theora stream can hang Godot.
	if artist_video.stream == null:
		return
	var old := artist_video
	if old.finished.is_connected(_next_artist_clip):
		old.finished.disconnect(_next_artist_clip)
	_new_artist_video(old)
	old.visible = false
	old.stop()
	old.stream = null
	old.queue_free()


func _play_song(path: String) -> void:
	_stop_music_fade()
	playing_house_band = false
	var stream := _load_audio(path)
	if stream:
		if stream is AudioStreamMP3:
			stream.loop = false
		music.stream = stream
		music.volume_db = 0.0
		music.play()


func _say(path: String) -> void:
	var stream := _load_audio(path)
	if stream == null:
		return
	if stream is AudioStreamMP3:
		stream.loop = false
	voice.stream = stream
	voice.play()
	voice_started_ms = Time.get_ticks_msec()
	_set_duck(true)


func _set_caption(_text: String, _speaker: String = "") -> void:
	caption_plain = ""
	caption.text = ""
	if rent_caption_label != null:
		rent_caption_label.text = ""


func _voice_done() -> void:
	if voice_queue.is_empty():
		_set_duck(false)
		return
	var next: Array = voice_queue.pop_front()
	_set_caption(str(next[0]), str(next[2]) if next.size() > 2 else "")
	_say(next[1])


func _set_duck(on: bool) -> void:
	var bus := AudioServer.get_bus_index("music")
	if bus >= 0:
		AudioServer.set_bus_volume_db(bus, DUCK_DB if on else 0.0)


# Events -----------------------------------------------------------------
func _on_event(payload: Dictionary = {}) -> void:
	var e: String = payload.get("name", "")
	match e:
		"modern_splash_show":
			show_overlay("WELCOME TO THE JUKE JOINT",
				"Hit the club staff for a NICKEL, then PLAY THE JUKEBOX. " +
				"Songs 1 & 2 lock the ball and serve to the plunger; your 3rd Nickel launches RENT PARTY 3-BALL MULTIBALL!\nPress START to skip.", 5800, TEAL)
		"modern_nickel_directed":
			_set_caption("Shoot the %s  (%d / %d)" % [payload.get("location_name", ""), int(payload.get("progress", 0)), int(payload.get("cost", 1))])
		"modern_nickel_refused":
			_set_caption("Not here! Try %s" % payload.get("target", ""))
		"modern_nickel_awarded":
			var l_now := int(MPF.game.player.get("modern_locked_balls", 0))
			var n_sub := "RENT PARTY READY! Hit the Jukebox for 3-ball Multiball!" if l_now >= 2 else ("Play the Juke to lock Ball %d & pick a song" % (l_now + 1))
			show_overlay("NICKEL!", "+%s  •  %s" % [MPF.util.comma_sep(int(payload.get("points", 0))), n_sub], 1800, GOLD if l_now >= 2 else BRASS)
			_set_caption("RENT PARTY READY — hit the Jukebox!" if l_now >= 2 else "Play the Jukebox!")
		"modern_floor_nickel":
			show_overlay("NICKEL ON THE FLOOR!", "", 1200)
		"modern_jukebox_no_nickel":
			_set_caption("The jukebox needs a nickel")
		"modern_selector_opened":
			_set_caption("")  # the nickel hunt's direction no longer applies
			_show_selector(payload)
			_play_artist_pick()
		"modern_selector_highlight":
			selector_deadline = Time.get_ticks_msec() / 1000.0 + float(payload.get("timeout_ms", 10000)) / 1000.0
			_highlight(int(payload.get("highlight", 0)))
		"modern_artist_chosen":
			_highlight(int(payload.get("slot", 1)) - 1)
			_fade_out_music(0.25)
			var tw := create_tween()
			tw.tween_interval(0.6)
			tw.tween_callback(func(): selector.visible = false)
		"modern_selector_closed":
			selector.visible = false
			if music.stream == artist_pick_song:
				music.stop()
		"modern_song_started":
			selector.visible = false
			song_artist = str(payload.get("artist", ""))
			song_length_ms = float(payload.get("length_ms", 60000))
			song_elapsed_ms = 0.0
			song_paused = false
			song_clock_live = false
			song_live = true
			_play_song(str(payload.get("path", "")))
			if stage.visible and stage.intro.visible:
				pending_video = str(payload.get("path", ""))
			else:
				if not stage.visible:
					show_overlay("NOW PLAYING", "%s — %s" % [payload.get("title", ""), song_artist], 1800, TEAL)
				_play_artist_video(str(payload.get("path", "")))
		"modern_song_clock_started":
			song_length_ms = float(payload.get("length_ms", song_length_ms))
			song_elapsed_ms = 0.0
			song_clock_live = true
			_end_stage_intro()
		"modern_song_intro":
			_open_stage(payload)
		"modern_song_ended":
			song_clock_live = false
			_stop_artist_video()
			_close_stage()
			dial_root.visible = false
			if hurry_live:  # a drain or tilt ended the song mid hurry-up; a collect or miss fades out on its own
				hurry_live = false
				hurry_root.visible = false
			song_live = false
			mode_status = ""
			mode_goal = 0
			if not between_balls:
				_fade_out_music(SONG_FADE_S, func():
					if not between_balls:
						_play_house_band())
		"modern_song_paused":
			song_paused = true
			music.stream_paused = true
			artist_video.paused = true
		"modern_song_resumed":
			song_paused = false
			music.stream_paused = false
			artist_video.paused = false
		"modern_voice":
			var speaker := str(payload.get("speaker", ""))
			var line := "%s: \"%s\"" % [speaker, payload.get("text", "")]
			var just_started := Time.get_ticks_msec() - voice_started_ms < VOICE_CUT_MS
			if voice.playing and (payload.get("queue", false) or just_started):
				voice_queue.append([line, str(payload.get("file", "")), speaker])
			else:
				voice_queue.clear()
				_set_caption(line, speaker)
				_say(str(payload.get("file", "")))
		"modern_lamps_frozen":
			freeze_pill.visible = true
			freeze_hide_ms = Time.get_ticks_msec() + 900
		"modern_select_progress":
			var p := float(payload.get("progress", 0))
			select_ring.visible = p > 0.0 and p < 1.0
			select_ring.value = p
		"modern_skill_shot_ready":
			skill_shot_ready = true
		"modern_ball_in_play":
			skill_shot_ready = false
			if standings != null:
				standings.hide_standings()
		"modern_drop_the_needle":
			skill_shot_ready = false
			if standings != null:
				standings.hide_standings()
			show_overlay("DROP THE NEEDLE!", "+25,000  •  Encore up  •  Bouncer armed", 1800)
		"modern_ball_saver_ready":
			show_overlay("BALL SAVER LIT!", "The Bouncer has your back", 2000, TEAL)
		"modern_ball_saved":
			show_overlay("THE BOUNCER SAVED YOU!", "", 1500, TEAL)
		"modern_gate_ready":
			show_overlay("SIDE DOOR LIT!", "Hit flashing Coat Check to open the gate", 2200, TEAL)
		"modern_open_gate":
			show_overlay("SIDE DOOR OPEN!", "Right outlane returns your ball to the plunger", 2200, TEAL)
		"modern_side_door_save":
			show_overlay("SIDE DOOR SAVE!", "Back to the plunger — Extra Ball lit at Kitchen for 10 s!", 2000, TEAL)
		"modern_extra_ball_lit":
			show_overlay("EXTRA BALL IS LIT", "Shoot the Kitchen", 1500, TEAL, _extra_ball_lit)
		"modern_pot_spin":
			_show_spin(payload)
		"modern_hurry_up_started":
			_start_hurry(payload)
		"modern_hurry_up_ended":
			_end_hurry(payload)
		"modern_hit_me_dial":
			_show_dial(payload)
		"modern_ball_locked":
			flash_screen(GOLD, 2)
		"modern_award_extra_ball":
			flash_screen(GOLD, 4)
			show_overlay("EXTRA BALL!", "You earned another ball  •  Shoot again", 3000, BRASS)
		"modern_special_lit":
			show_overlay("SPECIAL IS LIT", "Shoot the Bar", 1500, TEAL)
		"modern_special_awarded":
			flash_screen(GOLD, 4)
			var next_set := int(payload.get("set_num", 2))
			var ncost := int(payload.get("nickel_cost", next_set))
			show_overlay("SPECIAL!  SET %d NEXT!" % next_set,
				"+%s  •  Jukebox price went up (%d visits/Nickel)!" % [MPF.util.comma_sep(int(payload.get("points", 0))), ncost],
				4200, GOLD)
		"modern_bonus_line":
			var cnt := int(payload.get("count", 0))
			var val := int(payload.get("value", 0))
			bonus_lines.append("%s:  %d × %s  =  %s" % [payload.get("label", ""), cnt, MPF.util.comma_sep(val), MPF.util.comma_sep(cnt * val)])
			bonus_text = "Subtotal  %s" % MPF.util.comma_sep(int(payload.get("subtotal", 0)))
		"modern_next_ball_announce":
			var pnum := int(payload.get("player", 1))
			var bnum := int(payload.get("ball", 1))
			var nplayers := int(payload.get("num_players", 1))
			var is_eb := bool(payload.get("is_extra_ball", false))
			var is_last := bool(payload.get("is_last_ball", false))
			if nplayers > 1 and standings != null:
				var scores := MultiplayerStandings.parse_scores(str(payload.get("scores", "")))
				if scores.size() <= 1:
					scores = []
					for p in MPF.game.players:
						scores.append(int(p.get("score", 0)))
				standings.show_between_balls(scores, pnum, bnum, is_eb, is_last)
			elif is_eb:
				show_overlay("EXTRA BALL — SHOOT AGAIN!", "Player %d  •  Same player shoots again" % pnum, 2400, TEAL)
			elif is_last:
				show_overlay("FINAL BALL!", "Player %d  •  Ball %d — Make it count!" % [pnum, bnum], 2400, BURGUNDY)
			else:
				show_overlay("BALL %d" % bnum, "Player %d  •  Step up to the plunger" % pnum, 2400, BRASS)
		"modern_multiplayer_final_scores":
			if standings != null:
				var scores := MultiplayerStandings.parse_scores(str(payload.get("scores", "")))
				if scores.size() <= 1:
					scores = []
					for p in MPF.game.players:
						scores.append(int(p.get("score", 0)))
				standings.show_final_scores(scores)
		"modern_bonus_total":
			var mult := int(payload.get("ovation", 1))
			var pts := int(payload.get("points", 0))
			bonus_lines.append("ENCORE ×%d  →  TOTAL BONUS %s" % [mult, MPF.util.comma_sep(pts)])
			bonus_text = "+%s" % MPF.util.comma_sep(pts)
			show_overlay("ENCORE ×%d" % mult,
				"Bonus %s" % MPF.util.comma_sep(pts), 2000, TEAL)
		"modern_bonus_void":
			show_overlay("NO BONUS", "Tilted", 1500)
		"tilt_warning":
			show_overlay("EASY NOW!", "One more and you're out", 1500)
		"tilt":
			show_overlay("TILT", "The bouncer shows you the door", 3000)
		"ball_will_end":
			between_balls = true
			skill_shot_ready = false
			super_lit = false
			effects.stop()
			_stop_artist_video()
			_close_stage()
			song_live = false
			_play_between_balls()
		"ball_started":
			bonus_text = ""
			rent_live = false
			bonus_lines.clear()
			if between_balls:
				between_balls = false
				_play_house_band()
		"modern_overlay":
			show_overlay(str(payload.get("title", "")), str(payload.get("subtitle", "")), int(payload.get("ms", 1800)),
				OVERLAY_STYLES.get(str(payload.get("style", "")), BURGUNDY))
		"modern_rent_party_build_up":
			_play_rent_party_build_up()
		"modern_rent_party_started":
			if not between_balls:
				_play_rent_party()
			rent_live = true
			super_lit = false
			rent_next_jackpot = int(payload.get("jackpot", 75000))
			rent_super_value = int(payload.get("super_value", 300000))
			rent_goal = int(payload.get("jackpots_for_super", 3))
			rent_total = int(payload.get("total", 0))
			rent_text = "Hit the Jukebox for %s" % commas(rent_next_jackpot)
			rent_done = 0
		"modern_song_shot":
			flash_screen(GOLD)
		"modern_jackpot":
			flash_screen(GOLD, 2)
			rent_next_jackpot = int(payload.get("next_value", rent_next_jackpot))
			rent_done = int(payload.get("count", rent_done + 1))
			rent_total = int(payload.get("total", rent_total))
			rent_text = "Next jackpot %s" % commas(rent_next_jackpot)
		"modern_super_jackpot_lit":
			super_lit = true
			rent_super_value = int(payload.get("value", rent_super_value))
			rent_total = int(payload.get("total", rent_total))
			rent_text = "SUPER JACKPOT AT THE BAR!"
		"modern_super_jackpot":
			super_lit = false
			rent_total = int(payload.get("total", rent_total))
			rent_next_jackpot = int(payload.get("next_value", rent_next_jackpot))
			rent_text = "SUPER JACKPOT COLLECTED!"
		"modern_rent_party_ended":
			rent_live = false
			super_lit = false
			if not between_balls and music.stream == rent_party_song:
				_fade_out_music(1.0, func():
					if not between_balls:
						_play_house_band())
		"modern_task":
			task_title_text = str(payload.get("title", ""))
			task_detail_text = str(payload.get("detail", ""))
		"modern_mode_status":
			mode_status = str(payload.get("text", ""))
			mode_done = int(payload.get("done", 0))
			mode_goal = int(payload.get("goal", 0))
			if stage.visible:
				stage.set_status(mode_status, mode_done, mode_goal)
		"game_ending":
			if MPF.game.players.size() <= 1:
				show_overlay("LAST CALL", "Thanks for coming to the juke joint", 3000)
	_render()
