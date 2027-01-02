extends Control
## The last-call page: the painted game-over scene with a navy bill card over the chairs.

const GAMEOVER := preload("res://images/screens/gameover.png")
const NAVY := Color(0.05, 0.07, 0.11, 0.88)
const GOLD := Color("#e2b256")
const CREAM := Color("#f6e7c8")

@export var title := ""
@export_multiline var body := ""
@export var body_size := 15


func _ready() -> void:
	var bg := TextureRect.new()
	bg.texture = GAMEOVER
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_SCALE
	bg.size = Vector2(1280, 720)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)

	var bill := PanelContainer.new()
	var paper := StyleBoxFlat.new()
	paper.bg_color = NAVY
	paper.border_color = GOLD
	paper.set_border_width_all(2)
	paper.content_margin_left = 40
	paper.content_margin_right = 40
	paper.content_margin_top = 24
	paper.content_margin_bottom = 24
	bill.add_theme_stylebox_override("panel", paper)
	bill.size = Vector2(680, 330)
	# Centred in the space between the LAST CALL headline (~y240) and the bottom edge.
	bill.position = Vector2((1280 - bill.size.x) / 2, 315)
	bill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bill)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 16)
	bill.add_child(box)

	var words := _label(body, body_size, CREAM, preload("res://fonts/modern/BebasNeue-Regular.ttf"))
	words.autowrap_mode = TextServer.AUTOWRAP_WORD
	words.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	words.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_child(words)


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l
