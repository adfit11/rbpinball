extends Control
## Full-screen multiplayer standings board shared by Modern and Classic.
## Shown between balls (while the next player's ball waits in the shooter) and at multiplayer game end.

const DESIGN := Vector2(1280, 720)
const GOLD := Color("#ffcf5a")
const CREAM := Color("#f6e7c8")
const WARM := Color("#d8ccb4")
const BURGUNDY := Color("#5a1020")
const TEAL := Color("#0f4a4a")
const BRASS := Color("#7a5a12")
const DIM := Color("#8a7f70")

const ORDINALS := ["1ST", "2ND", "3RD", "4TH"]

var title_font: Font = load("res://fonts/modern/Marcellus-Regular.ttf")
var body_font: Font = load("res://fonts/modern/BebasNeue-Regular.ttf")

var kicker_label: Label
var headline_label: Label
var rows_box: VBoxContainer
var footer_label: Label
var hide_timer: Timer


func _init() -> void:
	position = Vector2.ZERO
	size = DESIGN
	visible = false
	z_index = 60
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide_timer = Timer.new()
	hide_timer.wait_time = 10.0
	hide_timer.one_shot = true
	hide_timer.timeout.connect(hide_standings)
	add_child(hide_timer)
	_build()


func _build() -> void:
	var art := TextureRect.new()
	art.texture = load("res://images/screens/scoreboard.png")
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_SCALE
	art.size = DESIGN
	art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(art)

	var backdrop := ColorRect.new()
	backdrop.color = Color(0.03, 0.04, 0.08, 0.62)
	backdrop.position = Vector2.ZERO
	backdrop.size = DESIGN
	add_child(backdrop)

	var frame := PanelContainer.new()
	frame.position = Vector2(96, 48)
	frame.size = Vector2(1088, 624)
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.08, 0.03, 0.04, 0.98)
	sb.border_color = GOLD
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 42
	sb.content_margin_right = 42
	sb.content_margin_top = 28
	sb.content_margin_bottom = 26
	frame.add_theme_stylebox_override("panel", sb)
	add_child(frame)

	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 14)
	frame.add_child(root)

	kicker_label = _label("", 22, GOLD, body_font)
	kicker_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(kicker_label)

	headline_label = _label("", 50, CREAM, title_font)
	headline_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(headline_label)

	var rule := ColorRect.new()
	rule.color = Color(GOLD, 0.45)
	rule.custom_minimum_size = Vector2(0, 2)
	root.add_child(rule)

	rows_box = VBoxContainer.new()
	rows_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rows_box.alignment = BoxContainer.ALIGNMENT_CENTER
	rows_box.add_theme_constant_override("separation", 14)
	root.add_child(rows_box)

	footer_label = _label("", 22, WARM, body_font)
	footer_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(footer_label)


func _label(text: String, pt: int, color: Color, font: Font) -> Label:
	var lbl := Label.new()
	lbl.text = text
	lbl.add_theme_font_override("font", font)
	lbl.add_theme_font_size_override("font_size", pt)
	lbl.add_theme_color_override("font_color", color)
	return lbl


static func parse_scores(csv: String) -> Array:
	var result: Array = []
	if csv.strip_edges() == "":
		return result
	for part in csv.split(","):
		result.append(int(part.strip_edges()))
	return result


static func _commas(n: int) -> String:
	var s := str(abs(n))
	var out := ""
	var count := 0
	for i in range(s.length() - 1, -1, -1):
		if count > 0 and count % 3 == 0:
			out = "," + out
		out = s[i] + out
		count += 1
	return ("-" + out) if n < 0 else out


func _compute_ranks(scores: Array) -> Array:
	var ranks: Array = []
	for i in range(scores.size()):
		var higher := 0
		for j in range(scores.size()):
			if scores[j] > scores[i]:
				higher += 1
		ranks.append(higher)
	return ranks


func show_between_balls(scores: Array, active_player: int, ball_num: int, is_extra_ball: bool, is_last_ball: bool) -> void:
	if scores.size() <= 1:
		visible = false
		return
	if is_extra_ball:
		kicker_label.text = "EXTRA BALL  •  SHOOT AGAIN"
		headline_label.text = "PLAYER %d SHOOTS AGAIN!" % active_player
	elif is_last_ball:
		kicker_label.text = "FINAL BALL  •  STANDINGS"
		headline_label.text = "PLAYER %d UP!" % active_player
	else:
		kicker_label.text = "STANDINGS  •  BALL %d" % ball_num
		headline_label.text = "PLAYER %d UP!" % active_player
	footer_label.text = "BALL IN SHOOTER  •  PLUNGE TO PLAY"
	var ranks := _compute_ranks(scores)
	var entries: Array = []
	for i in range(scores.size()):
		entries.append({"player": i + 1, "score": scores[i], "rank": ranks[i]})
	_populate_rows(entries, active_player, false)
	visible = true
	hide_timer.start()


func show_final_scores(scores: Array) -> void:
	if scores.size() <= 1:
		visible = false
		return
	hide_timer.stop()
	var ranks := _compute_ranks(scores)
	var winners: Array = []
	for i in range(scores.size()):
		if ranks[i] == 0:
			winners.append(i + 1)
	kicker_label.text = "GAME OVER  •  FINAL STANDINGS"
	if winners.size() == 1:
		headline_label.text = "PLAYER %d WINS!" % winners[0]
	else:
		headline_label.text = "TIE GAME!"
	footer_label.text = "PRESS START TO CONTINUE"
	var entries: Array = []
	for i in range(scores.size()):
		entries.append({"player": i + 1, "score": scores[i], "rank": ranks[i]})
	entries.sort_custom(func(a, b):
		if a["score"] != b["score"]:
			return a["score"] > b["score"]
		return a["player"] < b["player"]
	)
	_populate_rows(entries, -1, true)
	visible = true


func hide_standings() -> void:
	hide_timer.stop()
	visible = false


func _populate_rows(entries: Array, active_player: int, is_final: bool) -> void:
	for child in rows_box.get_children():
		child.queue_free()
	var compact := entries.size() >= 4
	var score_pt := 40 if compact else 48
	var name_pt := 28 if compact else 34
	var pad_v := 10 if compact else 14
	for entry in entries:
		var pnum: int = entry["player"]
		var score_val: int = entry["score"]
		var rank: int = entry["rank"]
		var is_highlight := (rank == 0) if is_final else (pnum == active_player)

		var row_panel := PanelContainer.new()
		var sb := StyleBoxFlat.new()
		if is_highlight:
			sb.bg_color = Color(BRASS, 0.42) if is_final else Color(BURGUNDY, 0.92)
			sb.border_color = GOLD
			sb.set_border_width_all(3)
		else:
			sb.bg_color = Color(0.14, 0.08, 0.09, 0.85)
			sb.border_color = Color(CREAM, 0.28)
			sb.set_border_width_all(1)
		sb.set_corner_radius_all(8)
		sb.content_margin_left = 24
		sb.content_margin_right = 24
		sb.content_margin_top = pad_v
		sb.content_margin_bottom = pad_v
		row_panel.add_theme_stylebox_override("panel", sb)

		var hbox := HBoxContainer.new()
		hbox.add_theme_constant_override("separation", 20)
		row_panel.add_child(hbox)

		var rank_str: String = ORDINALS[rank] if rank < ORDINALS.size() else "#%d" % (rank + 1)
		var rank_lbl := _label(rank_str, 24, GOLD if rank == 0 else DIM, title_font)
		rank_lbl.custom_minimum_size = Vector2(72, 0)
		hbox.add_child(rank_lbl)

		var name_lbl := _label("PLAYER %d" % pnum, name_pt, GOLD if is_highlight else CREAM, title_font)
		name_lbl.custom_minimum_size = Vector2(240, 0)
		hbox.add_child(name_lbl)

		var tag_text := ""
		var tag_color := GOLD
		if is_final and rank == 0:
			tag_text = "WINNER"
			tag_color = GOLD
		elif not is_final and pnum == active_player:
			tag_text = "UP NEXT"
			tag_color = GOLD
		elif not is_final and rank == 0 and score_val > 0:
			tag_text = "LEADING"
			tag_color = Color("#78d6c6")
		var tag_lbl := _label(tag_text, 20, tag_color, body_font)
		tag_lbl.custom_minimum_size = Vector2(120, 0)
		hbox.add_child(tag_lbl)

		var score_lbl := _label(_commas(score_val), score_pt, GOLD if is_highlight else CREAM, title_font)
		score_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		score_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		hbox.add_child(score_lbl)

		rows_box.add_child(row_panel)
