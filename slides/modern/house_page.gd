extends Control
## The splash and last-call pages: the handbill frame with the house band, and a bill in the stage window.

const SongStage := preload("res://slides/modern/song_stage.gd")
const OX := Color("#5a1020")
const INK := Color("#8c1c1a")
const CREAM := Color("#f6e7c8")
const AMBER := Color("#ffcf5a")

@export var title := ""
@export_multiline var body := ""
@export var final_scores := false  # last call shows how everyone finished
@export var body_size := 15


func _ready() -> void:
	var stage := SongStage.new()
	add_child(stage)
	stage.house(randi() % SongStage.BAND.size())
	var scores := []
	if final_scores and MPF.game:
		for pl in MPF.game.players:
			scores.append(int(pl.get("score", 0)))
	stage.set_players(scores, 0, 0, [])

	var bill := PanelContainer.new()
	var paper := StyleBoxFlat.new()
	paper.bg_color = CREAM
	paper.border_color = OX
	paper.set_border_width_all(6)
	bill.add_theme_stylebox_override("panel", paper)
	bill.position = SongStage.WINDOW.position
	bill.size = SongStage.WINDOW.size
	add_child(bill)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 0)
	bill.add_child(box)

	var band := PanelContainer.new()
	var band_box := StyleBoxFlat.new()
	band_box.bg_color = OX
	band_box.content_margin_top = 4
	band_box.content_margin_bottom = 8
	band.add_theme_stylebox_override("panel", band_box)
	box.add_child(band)
	band.add_child(_label(title, 32, AMBER, preload("res://fonts/modern/Rye-Regular.ttf")))

	var words := _label(body, body_size, INK, preload("res://fonts/modern/Oswald-Variable.ttf"))
	words.autowrap_mode = TextServer.AUTOWRAP_WORD
	words.size_flags_vertical = Control.SIZE_EXPAND_FILL
	words.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	var margin := MarginContainer.new()
	for side in ["left", "right"]:
		margin.add_theme_constant_override("margin_" + side, 22)
	margin.size_flags_vertical = Control.SIZE_EXPAND_FILL
	margin.add_child(words)
	box.add_child(margin)


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l
