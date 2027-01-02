extends MPFSlide
## Classic juke-joint handbill HUD: big active score, the Floor Show stage
## playing the night's artist beside the guidance house board, event overlays.
## Voice callouts are audible only — no captions anywhere.

const DESIGN := Vector2(1280, 720)
const GOLD := Color("#e8c568")
const CREAM := Color("#f6ecd8")
const WARM := Color("#d8ccb4")
const BURGUNDY := Color("#3d0e1a")
const TEAL := Color("#153a44")
const NAVY := Color("#0d1424")
const INK := Color("#0a0e16")
const BRASS := Color("#6b5518")
const RED := Color("#8a1010")
const DIM := Color("#9a8f7a")
const MINT := Color("#5eead4")
const HOT := Color("#ffe27a")
const FLAME := Color("#ff5a4e")
const CAPTION_HOLD_S := 4.5

# Card accent per rotated direction key; anything absent keeps the gold house look.
const ACCENTS := {
	"special": FLAME,
	"bar_tab": FLAME,
	"outlane_eb": MINT,
	"extra_ball": MINT,
	"side_door": MINT,
	"bouncer": MINT,
	"lock_1": MINT,
	"lock_2": MINT,
	"volume": HOT,
}

var title_font: Font = load("res://fonts/modern/Marcellus-Regular.ttf")
var digit_font: Font = load("res://fonts/modern/Cinzel-Variable.ttf")
var body_font: Font = load("res://fonts/modern/BebasNeue-Regular.ttf")

const MultiplayerStandings := preload("res://slides/multiplayer_standings.gd")
const ArtistBill := preload("res://slides/artist_bill.gd")

## Floor Show states: an act (record + looping clips), the record change
## (crackle + jukebox video), an intermission (between balls, stage dark),
## or the jam session (multiball song, clips keep looping).
enum Stage { ACT, CHANGE, INTERMISSION, JAM }
const RECORD_CHANGE_VIDEO := "res://videos/modern/juke.ogv"
const RECORD_CRACKLE := "res://sounds/effects/record_crackle.mp3"
const MULTIBALL_VIDEO := "res://videos/classic/multiball/multiball.ogv"

var bill := ArtistBill.new()
var act: Dictionary = {}
var act_clip_idx := -1
var stage_state := Stage.ACT
var deck: AudioStreamPlayer
var standings: MultiplayerStandings
var standings_final := false
var music: AudioStreamPlayer
var build_up: AudioStreamPlayer
var sfx: AudioStreamPlayer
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
	"classic_direction",
	"classic_volume_started",
	"classic_volume_held",
	"classic_volume_ended",
	"classic_skill_shot_hit",
	"classic_skill_shot_missed",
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
	"classic_jam_session_build_up",
	"multiball_classic_subway_started",
	"multiball_classic_subway_ended",
	"tilt",
]

var score_label: Label
var sub_line: RichTextLabel
var card: PanelContainer
var volume_bar: ProgressBar
var volume_fill: StyleBoxFlat
var card_label: Label
var card_title: Label
var card_detail: Label
var mult_label: Label
var video_window: Control
var artist_video: VideoStreamPlayer
var marquee_label: Label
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
var volume_held := false
var bonus_stage_label := ""
var bonus_stage_title := ""
var bonus_stage_detail := ""
var direction_key := "drops"
var direction_label := ""
var direction_title := "HIT LIT DROPS & BUTTONS"
var direction_detail := "Lit drops raise Encore & arm the Bouncer  •  Right green freezes the lights"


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
	music.finished.connect(_on_music_finished)
	deck = AudioStreamPlayer.new()
	deck.bus = "music"
	deck.volume_db = -10.0
	add_child(deck)
	build_up = AudioStreamPlayer.new()
	build_up.bus = "effects"
	add_child(build_up)
	build_up.finished.connect(_on_build_up_finished)
	sfx = AudioStreamPlayer.new()
	sfx.bus = "effects"
	add_child(sfx)
	_start_act()


func _exit_tree() -> void:
	if artist_video:
		artist_video.stop()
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


func _on_music_finished() -> void:
	## A record ending cues the record change; jam and intermission
	## music never reaches here (both loop until stopped).
	if stage_state == Stage.ACT:
		_start_record_change()


func _start_act() -> void:
	act = bill.next_act()
	if act.is_empty():
		return
	stage_state = Stage.ACT
	act_clip_idx = -1
	if deck:
		deck.stop()
	var songs: PackedStringArray = act["songs"]
	if not songs.is_empty():
		var stream := load(songs[randi() % songs.size()]) as AudioStream
		if stream is AudioStreamMP3:
			stream.loop = false
		music.stream = stream
		music.volume_db = -8.0
		music.play()
	marquee_label.text = "TONIGHT — %s" % act["name"]
	_advance_clip()


func _start_record_change() -> void:
	if not ResourceLoader.exists(RECORD_CHANGE_VIDEO):
		_start_act()
		return
	stage_state = Stage.CHANGE
	music.stop()
	var crackle := load(RECORD_CRACKLE) as AudioStream
	if crackle is AudioStreamMP3:
		crackle.loop = false
	if deck and crackle:
		deck.stream = crackle
		deck.play()
	marquee_label.text = "CHANGING THE RECORD…"
	_play_stage_clip(RECORD_CHANGE_VIDEO)


func _advance_clip() -> void:
	var clips: PackedStringArray = act.get("clips", PackedStringArray())
	if clips.is_empty():
		return
	act_clip_idx = (act_clip_idx + 1) % clips.size()
	_play_stage_clip(clips[act_clip_idx])


func _play_sfx(path: String) -> void:
	var stream = load(path)
	if stream and sfx:
		sfx.stream = stream
		sfx.play()


func _play_jam_session_build_up() -> void:
	music.stop()
	if deck:
		deck.stop()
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
	stage_state = Stage.JAM
	_play_stage_clip(MULTIBALL_VIDEO, true)
	if jam_session_song:
		music.stream = jam_session_song
		music.volume_db = -4.0
		music.play()


func _play_between_balls() -> void:
	if build_up:
		build_up.stop()
	stage_state = Stage.INTERMISSION
	if artist_video:
		artist_video.stop()
	if deck:
		deck.stop()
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
		if not volume_held:
			volume_remaining_ms = maxf(0.0, volume_remaining_ms - delta * 1000.0)
		if volume_total_ms > 0.0:
			volume_bar.value = volume_remaining_ms / volume_total_ms
		var mult := int(MPF.game.player.get("classic_playfield_multiplier", 1))
		if mult > 1 and volume_remaining_ms > 0.0:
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
			volume_fill.bg_color = GOLD
			score_label.add_theme_color_override("font_color", GOLD)
			score_label.scale = Vector2.ONE
	else:
		score_label.add_theme_color_override("font_color", GOLD)
		score_label.scale = Vector2.ONE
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
	box.set_border_width_all(2)
	box.set_corner_radius_all(4)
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
	bg.texture = load("res://images/screens/classic_display.png")
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.modulate = Color(0.48, 0.44, 0.44)
	_place(bg, 0, 0, 1280, 720)

	var vig := TextureRect.new()
	var grad := GradientTexture2D.new()
	grad.width = 1280
	grad.height = 720
	grad.fill = GradientTexture2D.FILL_RADIAL
	grad.fill_from = Vector2(0.5, 0.45)
	grad.fill_to = Vector2(0.72, 0.95)
	var stops := Gradient.new()
	stops.set_color(0, Color(0, 0, 0, 0.0))
	stops.set_color(1, Color(0, 0, 0, 0.5))
	grad.gradient = stops
	vig.texture = grad
	vig.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_place(vig, 0, 0, 1280, 720)

	var logo := TextureRect.new()
	logo.texture = load("res://images/screens/hud_logo.png")
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_place(logo, 26, 18, 230, 70)
	_place(_label("CLASSIC", 22, GOLD), 26, 84, 230, 28)

	score_label = _place(_label("0", 144, GOLD, digit_font), 0, 0, 1280, 168)
	score_label.pivot_offset = Vector2(640, 84)
	score_label.add_theme_color_override("font_outline_color", Color(GOLD, 0.22))
	score_label.add_theme_constant_override("outline_size", 16)
	score_label.add_theme_constant_override("shadow_offset_x", 3)
	score_label.add_theme_constant_override("shadow_offset_y", 3)

	sub_line = _place(_rich(44), 954, 20, 300, 150)

	# ---- The Floor Show: stage + house board as one centred unit ----
	# Video interior is exactly 16:9 — every clip plays uncropped.
	const IW := 700
	const IH := 394
	const FW := IW + 32
	const FH := IH + 32
	const BW := 380
	const GAP := 18
	var unit_w: float = FW + GAP + BW
	var fx: float = (DESIGN.x - unit_w) / 2.0
	# Centred in the space between the score strip (~140) and screen bottom.
	var fy: float = 145 + (DESIGN.y - 145 - (FH + 26)) / 2.0 + 13
	var ix := fx + 16
	var iy := fy + 16
	var bx := fx + FW + GAP

	# Proscenium frame
	var frame := _panel(BURGUNDY, GOLD, 16, 16)
	frame.get_theme_stylebox("panel").set_border_width_all(3)
	_place(frame, fx, fy, FW, FH)

	# Video window inside the frame: like the modern HUD, the player is a
	# direct child of the slide with an explicit rect — no clipping, no anchors.
	video_window = _place(Control.new(), ix, iy, IW, IH)

	# Marquee bulbs along the frame's top border
	var bulb_style := StyleBoxFlat.new()
	bulb_style.bg_color = Color("#ffe27a")
	bulb_style.border_color = Color("#a07828")
	bulb_style.set_border_width_all(1)
	bulb_style.set_corner_radius_all(5)
	var bx_bulb := fx + 16
	while bx_bulb < fx + FW - 12:
		var bulb := Panel.new()
		bulb.add_theme_stylebox_override("panel", bulb_style)
		_place(bulb, bx_bulb, fy - 6, 10, 10)
		bx_bulb += 40

	# Marquee tab mounted on the frame's top border
	var marquee := _panel(BURGUNDY, GOLD, 18, 6)
	marquee.get_theme_stylebox("panel").set_corner_radius_all(6)
	var marq_w := 430
	var marq_h := 48
	_place(marquee, fx + FW / 2.0 - marq_w / 2.0, fy - 24, marq_w, marq_h)
	marquee_label = _label("TONIGHT —", 28, GOLD)
	marquee.add_child(marquee_label)
	marquee_label.size = Vector2(marq_w - 36, marq_h - 12)

	# House board: the live guidance panel
	card = _panel(Color(NAVY, 0.94), GOLD, 22, 18)
	var card_box := VBoxContainer.new()
	card_box.alignment = BoxContainer.ALIGNMENT_CENTER
	card_box.add_theme_constant_override("separation", 8)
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

	card_label = _label("CLASSIC", 26, GOLD)
	card_box.add_child(card_label)

	card_title = _label("HIT LIT DROPS & BUTTONS", 50, CREAM, title_font)
	card_title.autowrap_mode = TextServer.AUTOWRAP_WORD
	card_box.add_child(card_title)

	var rule := ColorRect.new()
	rule.color = BRASS
	rule.custom_minimum_size = Vector2(0, 2)
	card_box.add_child(rule)

	card_detail = _label("", 28, WARM)
	card_detail.autowrap_mode = TextServer.AUTOWRAP_WORD
	card_box.add_child(card_detail)

	var spacer := Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	card_box.add_child(spacer)

	mult_label = _label("", 26, HOT)
	mult_label.visible = false
	card_box.add_child(mult_label)
	_place(card, bx, fy, BW, FH)

	# End-of-ball Bar Tab Receipt panel
	receipt_panel = _panel(Color(0.14, 0.06, 0.07, 0.98), GOLD, 32, 22)
	var rbox := VBoxContainer.new()
	rbox.alignment = BoxContainer.ALIGNMENT_CENTER
	rbox.add_theme_constant_override("separation", 12)
	receipt_panel.add_child(rbox)
	rbox.add_child(_label("RECORD BONUS RECEIPT", 24, GOLD))
	receipt_status = _label("Tallying Record Bonus...", 30, WARM)
	rbox.add_child(receipt_status)

	receipt_base_row = HBoxContainer.new()
	receipt_base_key = _label("RECORD BONUS", 32, CREAM)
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
	var total_key := _label("TOTAL RECORD BONUS", 38, GOLD, title_font)
	total_key.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	total_key.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	receipt_total_val = _label("+0", 42, GOLD, title_font)
	receipt_total_val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	receipt_total_row.add_child(total_key)
	receipt_total_row.add_child(receipt_total_val)
	receipt_total_row.visible = false
	rbox.add_child(receipt_total_row)

	receipt_panel.visible = false
	_place(receipt_panel, 200, 190, 880, 280)

	# Overlay container (keeps score strip visible above y=220)
	overlay_root = _place(Control.new(), 0, 220, 1280, 420)
	overlay_root.mouse_filter = Control.MOUSE_FILTER_IGNORE


func _play_stage_clip(path: String, loop := false) -> void:
	## Fresh player per stream: reusing one VideoStreamPlayer for a new
	## Theora stream can hang Godot (the modern HUD learned this the hard way).
	var stream := load(path) as VideoStream
	if not stream:
		return
	if artist_video:
		if artist_video.finished.is_connected(_on_stage_clip_finished):
			artist_video.finished.disconnect(_on_stage_clip_finished)
		artist_video.stop()
		artist_video.stream = null
		artist_video.queue_free()
	artist_video = VideoStreamPlayer.new()
	artist_video.expand = true
	artist_video.loop = loop
	artist_video.volume_db = -80.0
	artist_video.modulate = Color(0.9, 0.9, 0.9)
	artist_video.mouse_filter = Control.MOUSE_FILTER_IGNORE
	artist_video.stream = stream
	artist_video.finished.connect(_on_stage_clip_finished, CONNECT_DEFERRED)
	add_child(artist_video)
	move_child(artist_video, video_window.get_index() + 1)
	artist_video.position = video_window.position
	artist_video.size = video_window.size
	artist_video.play()


func _on_stage_clip_finished() -> void:
	match stage_state:
		Stage.CHANGE:
			_start_act()
		Stage.ACT, Stage.JAM:
			_advance_clip()


func _on_player_update(_variable: String, _value: Variant) -> void:
	_render()


func _render() -> void:
	var active: Dictionary = MPF.game.player
	var active_number := int(active.get("number", 1))
	score_label.text = MPF.util.comma_sep(int(active.get("score", 0)))

	# Meta block top-right: active player and ball; other players' scores only appear between balls
	var eb_line := "\n[color=#7ce8d8][font_size=40]SHOOT AGAIN[/font_size][/color]" if int(active.get("extra_balls", 0)) > 0 else ""
	sub_line.text = "[right][font_size=44]PLAYER %d[/font_size]\n[font_size=44]BALL %d[/font_size]%s[/right]" % [
		active_number, int(active.get("ball", 1)), eb_line]

	var bonus_units := int(active.get("classic_bonus_units", 1))
	var bonus_mult := int(active.get("classic_bonus_multiplier", 1))
	var pf_mult := int(active.get("classic_playfield_multiplier", 1))
	var multiball := int(active.get("classic_multiball", 0)) != 0
	var counting := int(active.get("classic_counting_bonus", 0)) != 0
	var ball_active := int(active.get("classic_ball_active", 0)) != 0
	if ball_active and not standings_final and standings != null:
		standings.hide_standings()

	if pf_mult <= 1:
		volume_remaining_ms = 0.0
		volume_bar.visible = false

	# End-of-ball Bar Tab Receipt panel
	receipt_panel.visible = counting and between_balls
	card.visible = not receipt_panel.visible

	# Live guidance card: slide-owned states first, then the rotated direction
	# posted by classic_callouts (urgent states carry their own accent colour).
	var accent := GOLD
	if counting:
		if bonus_stage_title != "":
			card_label.text = bonus_stage_label
			card_title.text = bonus_stage_title
			card_detail.text = bonus_stage_detail
		else:
			card_label.text = "BALL DRAINED"
			card_title.text = "RECORD BONUS"
			card_detail.text = "Tallying %s × %d× Encore..." % [MPF.util.comma_sep(bonus_units * 1000), bonus_mult]
	elif multiball:
		accent = FLAME
		card_label.text = "3-BALL MULTIBALL"
		card_title.text = "JAM SESSION!"
		card_detail.text = "Hit jukebox buttons for up to 4× Volume and big Bar / Kitchen shots"
	elif not ball_active:
		card_label.text = "SKILL SHOT"
		card_title.text = "FREEZE & PLUNGE"
		card_detail.text = "Tap Right Green to freeze lights for 5 s, then shoot the lit top drop!"
	else:
		card_label.text = direction_label
		card_title.text = direction_title
		card_detail.text = direction_detail
		accent = ACCENTS.get(direction_key, GOLD)
	card_label.visible = card_label.text != ""

	# Urgent directions get an accent + bigger title.
	var urgent := card_label.text != ""
	var sb := card.get_theme_stylebox("panel") as StyleBoxFlat
	sb.bg_color = Color(NAVY, 0.94)
	sb.border_color = accent
	var title_size := 50 if urgent else 42
	if card_title.get_theme_font_size("font") != title_size:
		card_title.add_theme_font_size_override("font_size", title_size)
	card_title.add_theme_color_override("font_color", accent if urgent else CREAM)
	mult_label.visible = pf_mult > 1 and not counting
	mult_label.text = "MULTIPLIER ×%d" % pf_mult if pf_mult > 1 else ""


func _reset_receipt() -> void:
	receipt_status.visible = true
	receipt_status.text = "Tallying Record Bonus..."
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
				_start_record_change()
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
				bonus_stage_title = "+%s TOTAL RECORD BONUS" % MPF.util.comma_sep(total_pts)
				bonus_stage_detail = "%s Record Bonus × %d× Encore" % [MPF.util.comma_sep(base_pts), mult]
				receipt_base_key.text = "RECORD BONUS (%d × 1,000)" % units
				receipt_base_val.text = "+%s" % MPF.util.comma_sep(base_pts)
				receipt_base_row.visible = true
				receipt_encore_val.text = "×%d" % mult
				receipt_encore_row.visible = true
				receipt_total_val.text = "+%s" % MPF.util.comma_sep(total_pts)
				receipt_total_row.visible = true
			else:
				bonus_stage_label = "RECORD BONUS"
				bonus_stage_title = "+%s RECORD BONUS" % MPF.util.comma_sep(base_pts)
				bonus_stage_detail = "%d × 1,000" % units
				receipt_base_key.text = "RECORD BONUS (%d × 1,000)" % units
				receipt_base_val.text = "+%s" % MPF.util.comma_sep(base_pts)
				receipt_base_row.visible = true
				receipt_encore_row.visible = false
				if mult <= 1:
					receipt_total_val.text = "+%s" % MPF.util.comma_sep(total_pts)
					receipt_total_row.visible = true
				else:
					receipt_total_row.visible = false
			_render()
		"classic_direction":
			direction_key = str(payload.get("key", ""))
			direction_label = str(payload.get("label", ""))
			direction_title = str(payload.get("title", ""))
			direction_detail = str(payload.get("detail", ""))
			_render()
		"classic_volume_started":
			volume_held = false
			volume_total_ms = float(payload.get("duration_ms", 11000))
			volume_remaining_ms = volume_total_ms
			volume_bar.visible = true
			volume_bar.value = 1.0
			_render()
		"classic_volume_held":
			volume_held = true
			volume_remaining_ms = float(payload.get("remaining_ms", volume_remaining_ms))
		"classic_volume_ended":
			volume_held = false
			volume_remaining_ms = 0.0
			volume_bar.visible = false
			_render()
		"classic_skill_shot_hit":
			_play_sfx("res://sounds/modern_sfx/applause.mp3")
			_show_overlay("SKILL SHOT!", "Lit top drop nailed  •  +5,000", 1800, BRASS)
		"classic_skill_shot_missed":
			_play_sfx("res://sounds/effects/sad_trombone.wav")
			_show_overlay("SO CLOSE!", "That wasn't the lit drop", 1600, WARM)
		"classic_encore_step":
			var emult := int(payload.get("multiplier", 2))
			_show_overlay("ENCORE ×%d!" % emult, "End-of-ball Record Bonus multiplied ×%d" % emult, 1600, BRASS)
		"classic_open_gate":
			_show_overlay("THE SIDE DOOR IS OPEN", "The right outlane is covered", 1600, TEAL)
		"classic_bouncer_save":
			_show_overlay("BOUNCER SAVE!", "Left outlane saved — back on the floor", 1700, TEAL)
		"classic_side_door_save":
			_show_overlay("SIDE DOOR SAVE!", "The right lane was covered", 1700, TEAL)
		"classic_bar_tab_lit":
			_show_overlay("RECORD BONUS FULL!", "Shoot the Bar to collect full Record Bonus", 2000, BRASS)
		"classic_bar_tab_collect":
			var tab_pts: String = str(MPF.util.comma_sep(int(payload.get("total", 19000))))
			_show_overlay("RECORD BONUS COLLECTED!", "+%s paid in full at the Bar" % tab_pts, 2400, BRASS)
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
		"classic_jam_session_build_up":
			_play_jam_session_build_up()
			_show_big_overlay(
				"3-BALL MULTIBALL",
				"BACK ROOM IS FULL!",
				"Get ready for the JAM SESSION!",
				7800,
				RED
			)
		"multiball_classic_subway_started":
			in_jam_session = true
			if not (build_up and build_up.playing):
				_play_jam_session_music()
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
					_start_record_change()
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
