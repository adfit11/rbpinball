extends MPFSlide
## The Juke Joint poster: choose a game and players on a whisper-thin strip at the bottom; when idle,
## rotate the three poster arts and each game's Hall of Fame board.

const Handbill := preload("res://slides/handbill/handbill.gd")
const Playlist := preload("res://slides/playlist.gd")
const PAGE_SECONDS := 8.0
const FADE_SECONDS := 0.8
const BOARDS := {"classic": "CLASSIC", "modern": "MODERN"}
## The mode strip: a soft navy scrim bleeding off the bottom edge, two small choice chips and one
## instruction line — the art stays the hero.
const SCRIM := Rect2(0, 560, 1280, 160)
const CHIP := Rect2(424, 646, 200, 42)  # first chip; the second sits mirrored right of centre
const HELP_STRIP := Rect2(240, 692, 800, 26)

var playlist := Playlist.new("res://sounds/modern_music/attract", 5)
var music: AudioStreamPlayer
var pages: Array[Control] = []
var page := 0
var selection: Control
var choices: Array[Label] = []
var help: Label
var rows := {}
var page_timer: Timer
var fade: Tween


func _ready() -> void:
	pages.append(_page(Handbill.POSTER))
	pages.append(_page(Handbill.POSTER_B))
	pages.append(_page(Handbill.POSTER_C))
	for board in BOARDS:
		pages.append(_hall_page(board))
	_build_selection()
	page_timer = Timer.new()
	page_timer.wait_time = PAGE_SECONDS
	page_timer.timeout.connect(_next_page)
	add_child(page_timer)
	MPF.game.machine_update.connect(_on_machine_update)
	_render_selection()
	for board in BOARDS:
		_render_board(board)
	_render_showcase()
	music = AudioStreamPlayer.new()
	music.bus = "music"
	music.volume_db = -6.0
	add_child(music)
	music.finished.connect(_play_next_track)
	_play_next_track()


func _play_next_track() -> void:
	## One of five attract tracks at random; another random one follows when it ends.
	var stream := playlist.next_stream()
	if stream:
		music.stream = stream
		music.play()


func _exit_tree() -> void:
	MPF.game.machine_update.disconnect(_on_machine_update)
	super()


func _on_machine_update(variable: String, _value: Variant) -> void:
	if variable in ["selection_stage", "selection_game", "selection_players"]:
		_render_selection()
	elif variable == "attract_showcase":
		_render_showcase()
	else:
		for board in BOARDS:
			if variable.begins_with(board + "_score"):
				_render_board(board)


func _page(texture: Texture2D) -> Control:
	var root := Control.new()
	root.size = Vector2(1280, 720)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	Handbill.backdrop(root, texture)
	return root


func _build_selection() -> void:
	## The mode strip rides over the poster pages but not the hall boards.
	selection = Control.new()
	selection.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(selection)
	# A gradient scrim bleeding off the bottom edge: just enough navy to read the strip by.
	var scrim := TextureRect.new()
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 1.0])
	grad.colors = PackedColorArray([Color("#0d1420", 0.0), Color("#0d1420", 0.92)])
	var gtex := GradientTexture2D.new()
	gtex.gradient = grad
	gtex.fill = GradientTexture2D.FILL_LINEAR
	gtex.fill_from = Vector2(0.5, 0.0)
	gtex.fill_to = Vector2(0.5, 1.0)
	scrim.texture = gtex
	scrim.position = SCRIM.position
	scrim.size = SCRIM.size
	selection.add_child(scrim)
	for i in 2:
		var cell := Rect2(CHIP.position + Vector2(i * (CHIP.size.x + 32), 0), CHIP.size)
		var chip := ColorRect.new()
		chip.color = Handbill.GOLD
		chip.position = cell.position
		chip.size = cell.size
		selection.add_child(chip)
		var choice := Handbill.label(selection, "", cell, 24)
		choice.set_meta("chip", chip)
		choices.append(choice)
	help = Handbill.label(selection, "", HELP_STRIP, 19, Handbill.GOLD, Handbill.GOTHIC)


func _hall_page(board: String) -> Control:
	var root := _page(Handbill.HALL_OF_FAME)
	var area := Handbill.BOARD
	Handbill.label(root, BOARDS[board], Handbill.BOARD_TITLE, 34, Handbill.INK)
	Handbill.panel(root, area)
	var cells: Array = []
	for i in 4:
		var y := area.position.y + 8 + i * 48
		var big := 34 if i == 0 else 30
		cells.append([
			Handbill.label(root, "", Rect2(area.position.x + 16, y, 225, 44), 19 if i == 0 else 17,
					Handbill.GOLD if i == 0 else Handbill.CREAM, Handbill.GOTHIC, HORIZONTAL_ALIGNMENT_LEFT),
			Handbill.label(root, "", Rect2(area.position.x + 238, y, 175, 44), big,
					Handbill.GOLD if i == 0 else Handbill.CREAM),
			Handbill.label(root, "", Rect2(area.position.x + 420, y, 160, 44), big,
					Handbill.GOLD if i == 0 else Handbill.CREAM,
					Handbill.WOOD_TYPE, HORIZONTAL_ALIGNMENT_RIGHT),
		])
	rows[board] = cells
	var footer := Handbill.label(root, "PRESS START", Rect2(area.position.x, Handbill.BOARD_FOOTER_Y - 16, area.size.x, 32),
			22, Handbill.CREAM)
	Handbill.footer_rules(root, footer)
	return root


func _render_board(board: String) -> void:
	var state: Dictionary = MPF.game.machine_vars
	for i in 4:
		var base := "%s_score%d_" % [board, i + 1]
		var cells: Array = rows[board][i]
		cells[0].text = str(state.get(base + "label", "")).to_upper()
		cells[1].text = str(state.get(base + "name", ""))
		cells[2].text = Handbill.comma(state.get(base + "value", 0)) if state.has(base + "value") else ""


func _render_selection() -> void:
	var state: Dictionary = MPF.game.machine_vars
	var classic_selected: bool = state.get("selection_game", "modern") == "classic"
	var game := "CLASSIC" if classic_selected else "MODERN"
	if state.get("selection_stage", "game") == "players":
		var count := int(state.get("selection_players", 1))
		_show_choice(choices[0], game, false)
		_show_choice(choices[1], "1 PLAYER" if count == 1 else "%d PLAYERS" % count, true)
		help.text = "RIGHT GREEN: 1 TO 4 PLAYERS   •   START: PLAY %s" % game
	else:
		_show_choice(choices[0], "CLASSIC", classic_selected)
		_show_choice(choices[1], "MODERN", not classic_selected)
		help.text = "RIGHT GREEN: SWITCH GAME   •   START: CHOOSE PLAYERS"


func _show_choice(choice: Label, title: String, selected: bool) -> void:
	choice.text = title
	choice.get_meta("chip").visible = selected
	choice.add_theme_color_override("font_color", Handbill.INK if selected else Handbill.CREAM)


func _render_showcase() -> void:
	var showcase: bool = MPF.game.machine_vars.get("attract_showcase", false)
	if showcase:
		page_timer.start()
	else:
		page_timer.stop()
		_show_page(0, false)


func _next_page() -> void:
	_show_page((page + 1) % pages.size(), true)


func _show_page(index: int, animate: bool) -> void:
	if fade:
		fade.kill()
	page = index
	for i in pages.size():
		pages[i].visible = i == index or (animate and pages[i].visible)
		if not animate:
			pages[i].modulate.a = 1.0
	var shown := pages[index]
	move_child(shown, -1)
	move_child(selection, -1)  # the strip stays over the pages
	selection.visible = index < pages.size() - BOARDS.size()  # but not over the hall boards
	if not animate:
		return
	shown.modulate.a = 0.0
	fade = create_tween()
	fade.tween_property(shown, "modulate:a", 1.0, FADE_SECONDS)
	fade.tween_callback(func():
		for p in pages:
			p.visible = p == shown)
