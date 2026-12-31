extends MPFSlide
## Classic juke-joint handbill HUD: big active score, live next-shot guidance,
## Bonus/Encore/Volume/Back Room status, feature badges, event overlays and voice captions.

const DESIGN := Vector2(1280, 720)
const GOLD := Color("#ffcf5a")
const CREAM := Color("#f6e7c8")
const WARM := Color("#d8ccb4")
const BURGUNDY := Color("#5a1020")
const TEAL := Color("#0f4a4a")
const BRASS := Color("#7a5a12")
const RED := Color("#8a1010")
const DIM := Color("#7e7466")
const DARK_CHIP := Color(0.03, 0.02, 0.02, 0.82)
const CAPTION_HOLD_S := 4.5

var title_font: Font = load("res://fonts/modern/Limelight-Regular.ttf")
var body_font: Font = load("res://fonts/modern/Oswald-Variable.ttf")

const Playlist := preload("res://slides/playlist.gd")
const MultiplayerStandings := preload("res://slides/multiplayer_standings.gd")
var house_band := Playlist.new(Playlist.HOUSE_BAND_PREFIX, Playlist.HOUSE_BAND_COUNT)
var standings: MultiplayerStandings
var standings_final := false
var music: AudioStreamPlayer
var build_up: AudioStreamPlayer
var between_balls_song: AudioStream
var jam_session_song: AudioStream
var build_up_sound: AudioStream
var between_balls := false
var in_jam_session := false

const EVENTS := [
	"ball_will_end",
	"ball_started",
	"classic_next_ball_announce",
	"classic_multiplayer_final_scores",
	"classic_bonus_line",
	"classic_voice",
	"classic_volume_started",
	"classic_volume_ended",
	"classic_skill_shot_hit",
	"classic_encore_step",
	"classic_open_gate",
	"classic_bouncer_save",
	"classic_side_door_save",
	"classic_bar_tab_lit",
	"classic_bar_tab_collect",
	"classic_ball_save_qualified",
	"classic_spinner_1000_lit",
	"classic_special_one_left",
	"classic_special_lit",
	"classic_award_special",
	"classic_extra_ball_lit",
	"classic_outlane_extra_lit",
	"extra_ball_classic_firepit_extra_awarded",
	"extra_ball_classic_outlane_extra_awarded",
	"multiball_lock_classic_subway_lock_locked_ball",
	"multiball_classic_subway_started",
	"multiball_classic_subway_ended",
	"tilt",
]

const SPEAKER_COLORS := {
	"mc": "#ffcf5a",
	"bartender": "#ff8b6b",
	"cook": "#ff5a4e",
	"bandleader": "#6fd3ff",
	"hostess": "#e59bff",
	"coat_check": "#5eead4",
	"doorman": "#a3e635",
	"regulars": "#e8c87a",
}

var score_label: Label
var sub_line: RichTextLabel
var card: PanelContainer
var volume_bar: ProgressBar
var volume_fill: StyleBoxFlat
var card_label: Label
var card_title: Label
var card_detail: Label
var bonus_value_label: Label
var special_pips: Array = []
var lock_pips: Pips
var lock_state: Label
var volume_chip: PanelContainer
var volume_chip_label: Label
var badges: Dictionary = {}
var caption: RichTextLabel
var caption_until := 0.0
var overlay_root: Control
var overlay_queue: Array = []
var overlay_busy := false
var overlay_tween: Tween
var receipt_panel: PanelContainer
var receipt_status: Label
var receipt_base_row: HBoxContainer
var receipt_base_key: Label
var receipt_base_val: Label
var receipt_encore_row: HBoxContainer
var receipt_encore_key: Label
var receipt_encore_val: Label
var receipt_total_row: HBoxContainer
var receipt_total_val: Label

var volume_total_ms := 0.0
var volume_remaining_ms := 0.0
var bonus_stage_label := ""
var bonus_stage_title := ""
var bonus_stage_detail := ""


class Pips extends Control:
	var done := 0
	var total := 3
	var radius := 12.0

	func set_count(d: int, t: int) -> void:
		done = d
		total = t
		custom_minimum_size = Vector2(t * (radius * 2.0 + 10.0), radius * 2.0 + 8.0)
		queue_redraw()

	func _draw() -> void:
		for i in total:
			var c := Vector2(radius + 4.0 + i * (radius * 2.0 + 10.0), size.y / 2.0)
			if i < done:
				draw_circle(c, radius + 3.0, Color(1.0, 0.81, 0.35, 0.3))
				draw_circle(c, radius, Color("#ffcf5a"))
			else:
				draw_arc(c, radius - 1.5, 0, TAU, 36, Color("#ffcf5a"), 2.5)


func _ready() -> void:
	_build()
	standings = MultiplayerStandings.new()
	add_child(standings)
	get_viewport().size_changed.connect(_fit)
	_fit()
	MPF.game.player_update.connect(_on_player_update)
	for event_name in EVENTS:
		MPF.server.add_event_handler(event_name, _on_event)
	_render()

	music = AudioStreamPlayer.new()
	music.bus = "music"
	music.volume_db = -8.0
	add_child(music)
	music.finished.connect(_play_house_band)
	build_up = AudioStreamPlayer.new()
	build_up.bus = "effects"
	add_child(build_up)
	build_up.finished.connect(_on_build_up_finished)
	_play_house_band()


func _exit_tree() -> void:
	if get_viewport() and get_viewport().size_changed.is_connected(_fit):
		get_viewport().size_changed.disconnect(_fit)
	if MPF.game.player_update.is_connected(_on_player_update):
		MPF.game.player_update.disconnect(_on_player_update)
	for event_name in EVENTS:
		MPF.server.remove_event_handler(event_name, _on_event)
	super()


func _fit() -> void:
	var screen := get_viewport().get_visible_rect().size
	var factor := minf(screen.x / DESIGN.x, screen.y / DESIGN.y)
	scale = Vector2(factor, factor)
	position = (screen - DESIGN * factor) / 2.0


func _play_house_band() -> void:
	if between_balls or in_jam_session:
		return
	if build_up:
		build_up.stop()
	var stream := house_band.next_stream()
	if stream:
		music.stream = stream
		music.volume_db = -8.0
		music.play()


func _play_jam_session_build_up() -> void:
	music.stop()
	if build_up_sound == null:
		build_up_sound = load("res://sounds/modern_sfx/rent_party_build_up.mp3")
	if build_up_sound is AudioStreamMP3:
		build_up_sound.loop = false
	if build_up and build_up_sound:
		build_up.stream = build_up_sound
		build_up.volume_db = 0.0
		build_up.play()
	else:
		_play_jam_session_music()


func _on_build_up_finished() -> void:
	if in_jam_session and not between_balls:
		_play_jam_session_music()


func _play_jam_session_music() -> void:
	if build_up:
		build_up.stop()
	if jam_session_song == null:
		jam_session_song = load("res://sounds/modern_music/rent_party.mp3")
	if jam_session_song is AudioStreamMP3:
		jam_session_song.loop = true
	music.stop()
	if jam_session_song:
		music.stream = jam_session_song
		music.volume_db = -4.0
		music.play()


func _play_between_balls() -> void:
	if build_up:
		build_up.stop()
	if between_balls_song == null:
		between_balls_song = load("res://sounds/modern_music/between_balls.mp3")
	if between_balls_song is AudioStreamMP3:
		between_balls_song.loop = true
	music.stop()
	if between_balls_song:
		music.stream = between_balls_song
		music.volume_db = -6.0
		music.play()


func _process(delta: float) -> void:
	var now_s := Time.get_ticks_msec() / 1000.0
	if volume_remaining_ms > 0.0:
		volume_remaining_ms = maxf(0.0, volume_remaining_ms - delta * 1000.0)
		if volume_total_ms > 0.0:
			volume_bar.value = volume_remaining_ms / volume_total_ms
		var mult := int(MPF.game.player.get("classic_playfield_multiplier", 1))
		if mult > 1 and volume_remaining_ms > 0.0:
			volume_chip.visible = true
			volume_chip_label.text = "%d× VOL • %.1fs" % [mult, volume_remaining_ms / 1000.0]
			var pulse := 0.5 + 0.5 * sin(now_s * (10.0 if volume_remaining_ms <= 3000.0 else 5.5))
			var hot := Color("#ff6b4a") if mult >= 4 else Color("#ffe27a")
			score_label.add_theme_color_override("font_color", GOLD.lerp(hot, pulse))
			score_label.scale = Vector2.ONE * (1.0 + 0.025 * pulse)
			if volume_remaining_ms <= 3000.0:
				volume_fill.bg_color = RED if fmod(now_s * 5.0, 1.0) < 0.5 else GOLD
			else:
				volume_fill.bg_color = GOLD
		else:
			volume_bar.visible = false
			volume_chip.visible = false
			volume_fill.bg_color = GOLD
			score_label.add_theme_color_override("font_color", GOLD)
			score_label.scale = Vector2.ONE
	else:
		score_label.add_theme_color_override("font_color", GOLD)
		score_label.scale = Vector2.ONE
	if caption.text != "" and now_s > caption_until:
		caption.text = ""


func _label(text: String, font_size: int, color: Color = CREAM, font: Font = null) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font if font else body_font)
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return l


func _rich(font_size: int, font: Font = null) -> RichTextLabel:
	var r := RichTextLabel.new()
	r.bbcode_enabled = true
	r.fit_content = true
	r.scroll_active = false
	r.autowrap_mode = TextServer.AUTOWRAP_OFF
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.add_theme_font_override("normal_font", font if font else body_font)
	r.add_theme_font_size_override("normal_font_size", font_size)
	r.add_theme_color_override("default_color", CREAM)
	r.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	r.add_theme_constant_override("shadow_offset_x", 2)
	r.add_theme_constant_override("shadow_offset_y", 2)
	return r


func _panel(color: Color, border: Color = GOLD, pad_x: int = 16, pad_y: int = 8) -> PanelContainer:
	var p := PanelContainer.new()
	var box := StyleBoxFlat.new()
	box.bg_color = color
	box.border_color = border
	box.set_border_width_all(3)
	box.set_corner_radius_all(10)
	box.content_margin_left = pad_x
	box.content_margin_right = pad_x
	box.content_margin_top = pad_y
	box.content_margin_bottom = pad_y
	p.add_theme_stylebox_override("panel", box)
	return p


func _place(node: Control, x: float, y: float, w: float, h: float) -> Control:
	node.position = Vector2(x, y)
	node.size = Vector2(w, h)
	add_child(node)
	return node


func _build() -> void:
	size = DESIGN
	var bg := TextureRect.new()
	bg.texture = load("res://images/modern/club_background.jpg")
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.modulate = Color(0.52, 0.47, 0.47)
	_place(bg, 0, 0, 1280, 720)

	score_label = _place(_label("0", 144, GOLD, title_font), 0, 0, 1280, 168)
	score_label.pivot_offset = Vector2(640, 84)
	score_label.add_theme_color_override("font_outline_color", Color(GOLD, 0.22))
	score_label.add_theme_constant_override("outline_size", 16)
	score_label.add_theme_constant_override("shadow_offset_x", 3)
	score_label.add_theme_constant_override("shadow_offset_y", 3)

	sub_line = _place(_rich(28), 0, 170, 1280, 42)

	# Central live guidance card
	card = _panel(Color(BURGUNDY, 0.92), GOLD, 22, 12)
	var card_box := VBoxContainer.new()
	card_box.add_theme_constant_override("separation", 6)
	card.add_child(card_box)

	volume_bar = ProgressBar.new()
	volume_bar.show_percentage = false
	volume_bar.max_value = 1.0
	volume_bar.value = 0.0
	volume_bar.custom_minimum_size = Vector2(0, 10)
	volume_fill = StyleBoxFlat.new()
	volume_fill.bg_color = GOLD
	volume_fill.set_corner_radius_all(5)
	var back := StyleBoxFlat.new()
	back.bg_color = Color(1, 1, 1, 0.15)
	back.set_corner_radius_all(5)
	volume_bar.add_theme_stylebox_override("fill", volume_fill)
	volume_bar.add_theme_stylebox_override("background", back)
	volume_bar.visible = false
	card_box.add_child(volume_bar)

	card_label = _label("CLASSIC", 20, GOLD)
	card_box.add_child(card_label)

	card_title = _label("HIT LIT DROPS & BUTTONS", 52, CREAM, title_font)
	card_box.add_child(card_title)

	card_detail = _label("", 24, WARM)
	card_detail.autowrap_mode = TextServer.AUTOWRAP_WORD
	card_box.add_child(card_detail)
	_place(card, 200, 228, 880, 206)

	# Status chips row: Bonus/Encore + 4-Button Special pips + Back Room Locks + active Volume timer
	var status_row := HBoxContainer.new()
	status_row.alignment = BoxContainer.ALIGNMENT_CENTER
	status_row.add_theme_constant_override("separation", 12)
	_place(status_row, 24, 456, 1232, 64)

	var bonus_chip := _panel(DARK_CHIP, Color(GOLD, 0.6), 14, 6)
	bonus_value_label = _label("SONG BONUS  1,000  •  1× ENCORE", 22, CREAM)
	bonus_chip.add_child(bonus_value_label)
	status_row.add_child(bonus_chip)

	var special_chip := _panel(DARK_CHIP, Color(GOLD, 0.6), 12, 6)
	var special_box := HBoxContainer.new()
	special_box.add_theme_constant_override("separation", 6)
	special_chip.add_child(special_box)
	special_box.add_child(_label("BUTTONS", 20, GOLD))
	special_pips.clear()
	for btn_num in range(1, 5):
		var pip_panel := _panel(Color(0.16, 0.11, 0.11, 0.9), Color(DIM, 0.5), 8, 2)
		var pip_lbl := _label(str(btn_num), 20, DIM)
		pip_panel.add_child(pip_lbl)
		special_box.add_child(pip_panel)
		special_pips.append({"panel": pip_panel, "label": pip_lbl})
	status_row.add_child(special_chip)

	var lock_chip := _panel(DARK_CHIP, Color(GOLD, 0.6), 14, 6)
	var lock_box := HBoxContainer.new()
	lock_box.add_theme_constant_override("separation", 10)
	lock_chip.add_child(lock_box)
	lock_box.add_child(_label("BACK ROOM", 20, GOLD))
	lock_pips = Pips.new()
	lock_pips.set_count(0, 3)
	lock_box.add_child(lock_pips)
	lock_state = _label("0/3", 20, CREAM)
	lock_box.add_child(lock_state)
	status_row.add_child(lock_chip)

	volume_chip = _panel(Color(BRASS, 0.92), GOLD, 14, 6)
	volume_chip_label = _label("", 22, CREAM)
	volume_chip.add_child(volume_chip_label)
	volume_chip.visible = false
	status_row.add_child(volume_chip)

	# Feature badges row (includes TOP / BOOTHS drop-bank progress markers)
	var badge_row := HBoxContainer.new()
	badge_row.alignment = BoxContainer.ALIGNMENT_CENTER
	badge_row.add_theme_constant_override("separation", 8)
	_place(badge_row, 24, 538, 1232, 52)
	for entry in [
		["bank_top", "TOP"],
		["bank_right", "BOOTHS"],
		["bouncer", "BOUNCER"],
		["side_door", "SIDE DOOR"],
		["bandstand", "BANDSTAND 1K"],
		["extra_ball", "EXTRA BALL"],
		["bar_tab", "SONG BONUS"],
		["special", "SPECIAL"],
	]:
		var chip := _panel(DARK_CHIP, Color(DIM, 0.45), 11, 4)
		var lbl := _label(entry[1], 18, DIM)
		chip.add_child(lbl)
		badge_row.add_child(chip)
		badges[entry[0]] = {"panel": chip, "label": lbl, "base": entry[1]}

	# Voice caption bar (BBCode for character-colored speaker tag)
	caption = _place(_rich(25), 50, 634, 1180, 48)
	caption.visible = false

	# End-of-ball Bar Tab Receipt panel
	receipt_panel = _panel(Color(0.14, 0.06, 0.07, 0.98), GOLD, 32, 22)
	var rbox := VBoxContainer.new()
	rbox.alignment = BoxContainer.ALIGNMENT_CENTER
	rbox.add_theme_constant_override("separation", 12)
	receipt_panel.add_child(rbox)
	rbox.add_child(_label("SONG BONUS RECEIPT", 24, GOLD))
	receipt_status = _label("Tallying Song Bonus...", 30, WARM)
	rbox.add_child(receipt_status)

	receipt_base_row = HBoxContainer.new()
	receipt_base_key = _label("SONG BONUS", 32, CREAM)
	receipt_base_key.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	receipt_base_key.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	receipt_base_val = _label("+0", 34, GOLD, title_font)
	receipt_base_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	receipt_base_row.add_child(receipt_base_key)
	receipt_base_row.add_child(receipt_base_val)
	receipt_base_row.visible = false
	rbox.add_child(receipt_base_row)

	receipt_encore_row = HBoxContainer.new()
	receipt_encore_key = _label("ENCORE MULTIPLIER", 32, CREAM)
	receipt_encore_key.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	receipt_encore_key.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	receipt_encore_val = _label("×1", 34, Color("#5eead4"), title_font)
	receipt_encore_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	receipt_encore_row.add_child(receipt_encore_key)
	receipt_encore_row.add_child(receipt_encore_val)
	receipt_encore_row.visible = false
	rbox.add_child(receipt_encore_row)

	receipt_total_row = HBoxContainer.new()
	var total_key := _label("TOTAL SONG BONUS", 38, GOLD, title_font)
	total_key.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	total_key.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	receipt_total_val = _label("+0", 42, GOLD, title_font)
	receipt_total_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	receipt_total_row.add_child(total_key)
	receipt_total_row.add_child(receipt_total_val)
	receipt_total_row.visible = false
	rbox.add_child(receipt_total_row)

	receipt_panel.visible = false
	_place(receipt_panel, 260, 224, 760, 290)

	# Overlay container (keeps score strip visible above y=220)
	overlay_root = _place(Control.new(), 0, 220, 1280, 420)
	overlay_root.mouse_filter = Control.MOUSE_FILTER_IGNORE


func _set_badge(key: String, active: bool, fill: Color = BRASS, text_override: String = "") -> void:
	var item: Dictionary = badges[key]
	var panel: PanelContainer = item["panel"]
	var lbl: Label = item["label"]
	var box: StyleBoxFlat = panel.get_theme_stylebox("panel")
	lbl.text = text_override if text_override != "" else item["base"]
	if active:
		box.bg_color = Color(fill, 0.92)
		box.border_color = GOLD
		lbl.add_theme_color_override("font_color", CREAM)
	else:
		box.bg_color = DARK_CHIP
		box.border_color = Color(DIM, 0.45)
		lbl.add_theme_color_override("font_color", DIM)


func _on_player_update(_variable: String, _value: Variant) -> void:
	_render()


func _render() -> void:
	var active: Dictionary = MPF.game.player
	var active_number := int(active.get("number", 1))
	score_label.text = MPF.util.comma_sep(int(active.get("score", 0)))

	# Sub-line: active player, ball, extra ball, and other players' scores
	var parts: Array = [
		"[color=#ffcf5a]PLAYER %d  •  BALL %d[/color]" % [active_number, int(active.get("ball", 1))]
	]
	if int(active.get("extra_balls", 0)) > 0:
		parts.append("[color=#7ce8d8]SHOOT AGAIN[/color]")
	for player: Dictionary in MPF.game.players:
		var num := int(player.get("number", 1))
		if num != active_number:
			parts.append("[color=#b8ae9e]P%d  %s[/color]" % [num, MPF.util.comma_sep(int(player.get("score", 0)))])
	sub_line.text = "[center]%s[/center]" % "   •   ".join(parts)

	var bonus_units := int(active.get("classic_bonus_units", 1))
	var bonus_mult := int(active.get("classic_bonus_multiplier", 1))
	var pf_mult := int(active.get("classic_playfield_multiplier", 1))
	var locks := int(active.get("classic_locks", 0))
	var multiball := int(active.get("classic_multiball", 0)) != 0
	var counting := int(active.get("classic_counting_bonus", 0)) != 0
	var ball_active := int(active.get("classic_ball_active", 0)) != 0
	if ball_active and not standings_final and standings != null:
		standings.hide_standings()
	var craters_mask := int(active.get("classic_craters_hit", 0))
	var completed_bank := str(active.get("classic_completed_bank", ""))
	var special_ready := int(active.get("classic_special_ready", 0)) != 0
	var eb_ready := int(active.get("classic_extra_ball_ready", 0)) != 0
	var outlane_eb := int(active.get("classic_outlane_extra_ready", 0)) != 0
	var gate_ready := int(active.get("classic_gate_ready", 0)) != 0
	var gate_open := int(active.get("classic_gate_open", 0)) != 0
	var bouncer := int(active.get("classic_ball_save_ready", 0)) != 0
	var spinner_hot := int(active.get("classic_spinner_value", 100)) >= 1000

	# Status chips
	bonus_value_label.text = "SONG BONUS  %s  •  %d× ENCORE" % [
		MPF.util.comma_sep(bonus_units * 1000), bonus_mult
	]
	for i in range(special_pips.size()):
		var pip: Dictionary = special_pips[i]
		var hit: bool = special_ready or ((craters_mask & (1 << i)) != 0)
		var pbox: StyleBoxFlat = pip["panel"].get_theme_stylebox("panel")
		var plbl: Label = pip["label"]
		if hit:
			pbox.bg_color = Color(TEAL if special_ready else BRASS, 0.95)
			pbox.border_color = GOLD
			plbl.add_theme_color_override("font_color", CREAM)
		else:
			pbox.bg_color = Color(0.16, 0.11, 0.11, 0.9)
			pbox.border_color = Color(DIM, 0.5)
			plbl.add_theme_color_override("font_color", DIM)
	if multiball:
		lock_pips.set_count(3, 3)
		lock_state.text = "JAM"
	else:
		lock_pips.set_count(locks, 3)
		lock_state.text = "%d/3" % locks
	if pf_mult <= 1:
		volume_remaining_ms = 0.0
		volume_bar.visible = false
		volume_chip.visible = false

	# End-of-ball Bar Tab Receipt panel
	receipt_panel.visible = counting and between_balls
	card.visible = not receipt_panel.visible

	# Live guidance card
	if counting:
		if bonus_stage_title != "":
			card_label.text = bonus_stage_label
			card_title.text = bonus_stage_title
			card_detail.text = bonus_stage_detail
		else:
			card_label.text = "BALL DRAINED"
			card_title.text = "SONG BONUS"
			card_detail.text = "Tallying %s × %d× Encore..." % [MPF.util.comma_sep(bonus_units * 1000), bonus_mult]
	elif multiball:
		card_label.text = "3-BALL MULTIBALL"
		card_title.text = "JAM SESSION!"
		card_detail.text = "Hit jukebox buttons for up to 4× Volume and big Bar / Kitchen shots"
	elif not ball_active:
		card_label.text = "SKILL SHOT"
		card_title.text = "FREEZE & PLUNGE"
		card_detail.text = "Tap Right Green to freeze lights for 6 s, then shoot the lit top drop!"
	elif special_ready:
		card_label.text = "SPECIAL LIT"
		card_title.text = "SHOOT THE BAR"
		card_detail.text = "Collect 50,000 × Volume + Extra Ball at the top saucer"
	elif bonus_units >= 19:
		card_label.text = "SONG BONUS FULL"
		card_title.text = "SHOOT THE BAR"
		card_detail.text = "Collect full %s × %d× Encore Song Bonus now" % [MPF.util.comma_sep(19000), bonus_mult]
	elif outlane_eb:
		card_label.text = "RIGHT OUTLANE BONUS"
		card_title.text = "SHOOT THE KITCHEN!"
		card_detail.text = "Direct to the Kitchen for an Extra Ball — any other switch cancels it"
	elif eb_ready:
		card_label.text = "EXTRA BALL LIT"
		card_title.text = "SHOOT THE KITCHEN"
		card_detail.text = "Both drop banks cleared — collect Extra Ball at the left fire pit"
	elif gate_ready:
		card_label.text = "SIDE DOOR READY"
		card_title.text = "SHOOT COAT CHECK"
		card_detail.text = "Hit the center spot target to open the right outlane return gate"
	elif pf_mult > 1:
		card_label.text = "%d× VOLUME LIVE" % pf_mult
		card_title.text = "POUR IT ON!"
		card_detail.text = "All scoring multiplied — rip the Bandstand or hit lit drops"
	elif locks == 2:
		card_label.text = "ONE LOCK AWAY"
		card_title.text = "SHOOT A LIT BUTTON"
		card_detail.text = "Lock ball 3 in the Back Room to start 3-ball Jam Session"
	else:
		card_label.text = "CLASSIC"
		card_title.text = "HIT LIT DROPS & BUTTONS"
		card_detail.text = "Lit drops raise Encore & arm Bouncer  •  Right green freezes the lights"

	# Feature badges (including TOP / BOOTHS drop-bank completion markers)
	_set_badge("bank_top", eb_ready or completed_bank == "top_bank", TEAL, "TOP ✓" if (eb_ready or completed_bank == "top_bank") else "TOP")
	_set_badge("bank_right", eb_ready or completed_bank == "right_bank", TEAL, "BOOTHS ✓" if (eb_ready or completed_bank == "right_bank") else "BOOTHS")
	_set_badge("bouncer", bouncer, TEAL)
	if gate_open:
		_set_badge("side_door", true, TEAL, "SIDE DOOR OPEN")
	elif gate_ready:
		_set_badge("side_door", true, BRASS, "SIDE DOOR READY")
	else:
		_set_badge("side_door", false)
	_set_badge("bandstand", spinner_hot, BRASS)
	_set_badge("extra_ball", eb_ready or outlane_eb, TEAL)
	_set_badge("bar_tab", bonus_units >= 19, BRASS)
	_set_badge("special", special_ready, RED)


func _reset_receipt() -> void:
	receipt_status.visible = true
	receipt_status.text = "Tallying Song Bonus..."
	receipt_base_row.visible = false
	receipt_encore_row.visible = false
	receipt_total_row.visible = false


func _on_event(payload: Dictionary = {}) -> void:
	var event_name: String = payload.get("name", "")
	match event_name:
		"ball_will_end":
			between_balls = true
			in_jam_session = false
			bonus_stage_label = ""
			bonus_stage_title = ""
			bonus_stage_detail = ""
			_reset_receipt()
			_play_between_balls()
			_render()
		"ball_started":
			in_jam_session = false
			bonus_stage_label = ""
			bonus_stage_title = ""
			bonus_stage_detail = ""
			_reset_receipt()
			if between_balls:
				between_balls = false
				_play_house_band()
			_render()
		"classic_next_ball_announce":
			var pnum := int(payload.get("player", 1))
			var bnum := int(payload.get("ball", 1))
			var nplayers := int(payload.get("num_players", 1))
			var is_eb := bool(payload.get("is_extra_ball", false))
			var is_last := bool(payload.get("is_last_ball", false))
			receipt_panel.visible = false
			card.visible = true
			if nplayers > 1 and standings != null:
				standings_final = false
				var scores := MultiplayerStandings.parse_scores(str(payload.get("scores", "")))
				if scores.size() <= 1:
					scores = []
					for p in MPF.game.players:
						scores.append(int(p.get("score", 0)))
				standings.show_between_balls(scores, pnum, bnum, is_eb, is_last)
			elif is_eb:
				_show_big_overlay("EXTRA BALL", "SHOOT AGAIN!", "PLAYER %d  •  SAME PLAYER SHOOTS AGAIN" % pnum, 2400, TEAL)
			elif is_last:
				_show_big_overlay("PLAYER %d" % pnum, "FINAL BALL!", "BALL %d — MAKE IT COUNT!" % bnum, 2400, BURGUNDY)
			else:
				_show_big_overlay("PLAYER %d" % pnum, "BALL %d" % bnum, "STEP UP TO THE PLUNGER", 2400, BRASS)
			_render()
		"classic_multiplayer_final_scores":
			if standings != null:
				standings_final = true
				var scores := MultiplayerStandings.parse_scores(str(payload.get("scores", "")))
				if scores.size() <= 1:
					scores = []
					for p in MPF.game.players:
						scores.append(int(p.get("score", 0)))
				standings.show_final_scores(scores)
			_render()
		"classic_bonus_line":
			var stage := str(payload.get("stage", ""))
			var units := int(payload.get("units", 0))
			var base_pts := int(payload.get("base", 0))
			var mult := int(payload.get("multiplier", 1))
			var total_pts := int(payload.get("total", base_pts))
			receipt_status.visible = false
			if stage == "encore":
				bonus_stage_label = "ENCORE MULTIPLIER  ×%d" % mult
				bonus_stage_title = "+%s TOTAL SONG BONUS" % MPF.util.comma_sep(total_pts)
				bonus_stage_detail = "%s Song Bonus × %d× Encore" % [MPF.util.comma_sep(base_pts), mult]
				receipt_base_key.text = "SONG BONUS (%d × 1,000)" % units
				receipt_base_val.text = "+%s" % MPF.util.comma_sep(base_pts)
				receipt_base_row.visible = true
				receipt_encore_val.text = "×%d" % mult
				receipt_encore_row.visible = true
				receipt_total_val.text = "+%s" % MPF.util.comma_sep(total_pts)
				receipt_total_row.visible = true
			else:
				bonus_stage_label = "SONG BONUS"
				bonus_stage_title = "+%s SONG BONUS" % MPF.util.comma_sep(base_pts)
				bonus_stage_detail = "%d × 1,000" % units
				receipt_base_key.text = "SONG BONUS (%d × 1,000)" % units
				receipt_base_val.text = "+%s" % MPF.util.comma_sep(base_pts)
				receipt_base_row.visible = true
				receipt_encore_row.visible = false
				if mult <= 1:
					receipt_total_val.text = "+%s" % MPF.util.comma_sep(total_pts)
					receipt_total_row.visible = true
				else:
					receipt_total_row.visible = false
			_render()
		"classic_voice":
			pass
		"classic_volume_started":
			volume_total_ms = float(payload.get("duration_ms", 11000))
			volume_remaining_ms = volume_total_ms
			volume_bar.visible = true
			volume_bar.value = 1.0
			_render()
		"classic_volume_ended":
			volume_remaining_ms = 0.0
			volume_bar.visible = false
			volume_chip.visible = false
			_render()
		"classic_skill_shot_hit":
			_show_overlay("SKILL SHOT!", "Lit top drop nailed  •  +5,000", 1800, BRASS)
		"classic_encore_step":
			var emult := int(payload.get("multiplier", 2))
			_show_overlay("ENCORE ×%d!" % emult, "End-of-ball Song Bonus multiplied ×%d" % emult, 1600, BRASS)
		"classic_open_gate":
			_show_overlay("SIDE DOOR OPEN", "Right outlane returns to the shooter", 1600, TEAL)
		"classic_bouncer_save":
			_show_overlay("BOUNCER SAVE!", "Left outlane saved — back on the floor", 1700, TEAL)
		"classic_side_door_save":
			_show_overlay("SIDE DOOR SAVE!", "Back to the shooter — Extra Ball lit at Kitchen for 10 s!", 2000, TEAL)
		"classic_bar_tab_lit":
			_show_overlay("SONG BONUS FULL!", "Shoot the Bar to collect full Song Bonus", 2000, BRASS)
		"classic_bar_tab_collect":
			var tab_pts: String = str(MPF.util.comma_sep(int(payload.get("total", 19000))))
			_show_overlay("SONG BONUS COLLECTED!", "+%s paid in full at the Bar" % tab_pts, 2400, BRASS)
		"classic_special_one_left":
			var rem := int(payload.get("remaining", 1))
			_show_overlay("1 BUTTON FOR SPECIAL!", "Hit Jukebox Button %d to light Special" % rem, 1900, TEAL)
		"classic_ball_save_qualified":
			if bool(payload.get("newly_armed", false)):
				_show_overlay("BOUNCER ARMED", "Left outlane ball saver ready", 1500, TEAL)
		"classic_spinner_1000_lit":
			_show_overlay("BANDSTAND HOT!", "Spinner now pays 1,000 per spin", 1700, BRASS)
		"classic_special_lit":
			_show_big_overlay(
				"ALL FOUR JUKEBOX BUTTONS",
				"SPECIAL IS LIT!",
				"Shoot the Bar for 50,000× Volume + Extra Ball!",
				3400,
				TEAL
			)
		"classic_award_special":
			var pts: String = str(MPF.util.comma_sep(int(payload.get("points", 50000))))
			_show_overlay("SPECIAL!", "+%s  •  Extra Ball awarded" % pts, 2600, BRASS)
		"classic_extra_ball_lit":
			_show_overlay("EXTRA BALL LIT!", "Shoot the Kitchen to collect", 2200, TEAL)
		"classic_outlane_extra_lit":
			_show_overlay("EXTRA BALL LIT!", "Straight to the Kitchen!", 1700, TEAL)
		"extra_ball_classic_firepit_extra_awarded", "extra_ball_classic_outlane_extra_awarded":
			_show_overlay("EXTRA BALL!", "Same player shoots again", 2400, BRASS)
		"multiball_lock_classic_subway_lock_locked_ball":
			var total := int(payload.get("total_balls_locked", 1))
			if total < 3:
				_show_overlay("BALL %d LOCKED" % total, "Back Room %d / 3" % total, 1800, BRASS)
		"multiball_classic_subway_started":
			in_jam_session = true
			_play_jam_session_build_up()
			_show_big_overlay(
				"3-BALL MULTIBALL",
				"JAM SESSION!",
				"All three balls loose — light up the floor!",
				3800,
				RED
			)
		"multiball_classic_subway_ended":
			if in_jam_session:
				in_jam_session = false
				if build_up:
					build_up.stop()
				_show_overlay("JAM SESSION OVER", "Back to single-ball play", 1600, BURGUNDY)
				if not between_balls:
					_play_house_band()
		"tilt":
			if build_up:
				build_up.stop()
			_show_overlay("TILT!", "Bonus voided", 2400, RED)


func _show_big_overlay(kicker: String, title: String, detail: String, duration_ms: int, color: Color = RED) -> void:
	overlay_queue.clear()
	overlay_queue.append({
		"kicker": kicker,
		"title": title,
		"detail": detail,
		"ms": duration_ms,
		"color": color,
		"big": true,
	})
	overlay_busy = false
	_next_overlay()


func _show_overlay(title: String, detail: String, duration_ms: int, color: Color = BURGUNDY) -> void:
	overlay_queue.append({"kicker": "", "title": title, "detail": detail, "ms": duration_ms, "color": color, "big": false})
	if not overlay_busy:
		_next_overlay()


func _next_overlay() -> void:
	if overlay_queue.is_empty():
		overlay_busy = false
		return
	overlay_busy = true
	var item: Dictionary = overlay_queue.pop_front()
	if overlay_tween and overlay_tween.is_valid():
		overlay_tween.kill()
	for child in overlay_root.get_children():
		child.queue_free()

	var is_big := bool(item.get("big", false))
	var banner := _panel(Color(item["color"], 0.98 if is_big else 0.96), GOLD, 36 if is_big else 28, 28 if is_big else 18)
	var box := VBoxContainer.new()
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 12 if is_big else 6)
	banner.add_child(box)
	if str(item.get("kicker", "")) != "":
		box.add_child(_label(item["kicker"], 28, CREAM))
	box.add_child(_label(item["title"], 88 if is_big else 58, GOLD, title_font))
	if item["detail"] != "":
		var det := _label(item["detail"], 32 if is_big else 28, CREAM)
		det.autowrap_mode = TextServer.AUTOWRAP_WORD
		box.add_child(det)
	if is_big:
		banner.custom_minimum_size = Vector2(1160, 360)
		banner.position = Vector2(60, 12)
		banner.size = Vector2(1160, 360)
		banner.pivot_offset = banner.size * 0.5
		banner.scale = Vector2(0.86, 0.86)
	else:
		banner.custom_minimum_size = Vector2(920, 180)
		banner.position = Vector2(180, 40)
		banner.size = Vector2(920, 180)
	banner.modulate.a = 0.0
	overlay_root.add_child(banner)

	overlay_tween = create_tween()
	var tw := overlay_tween
	tw.tween_property(banner, "modulate:a", 1.0, 0.14)
	if is_big:
		tw.parallel().tween_property(banner, "scale", Vector2(1.03, 1.03), 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		tw.tween_property(banner, "scale", Vector2(1.0, 1.0), 0.12)
		var pulses := 4
		var step := maxf(0.2, (float(item["ms"]) / 1000.0 - 0.3) / float(pulses * 2))
		for _i in range(pulses):
			tw.tween_property(banner, "modulate", Color(1.18, 1.12, 1.0, 1.0), step)
			tw.tween_property(banner, "modulate", Color(1.0, 1.0, 1.0, 1.0), step)
	else:
		tw.tween_interval(float(item["ms"]) / 1000.0)
	tw.tween_property(banner, "modulate:a", 0.0, 0.22 if is_big else 0.18)
	tw.tween_callback(func():
		banner.queue_free()
		_next_overlay())
