extends MPFSlide
## Initials entry on the Hall of Fame board, for either game.

const Handbill := preload("res://slides/handbill/handbill.gd")
const GREEN := "s_green_button_right_56"

var title: Label
var award: Label
var help: Label
var countdown: Label
var countdown_left := 60.0  # matches enter_initials_timeout in the high_score mode configs


func _ready() -> void:
	Handbill.backdrop(self, Handbill.GUEST_BOOK)
	var area := Handbill.BOOK
	title = Handbill.label(self, "SIGN THE GUEST BOOK", Rect2(330, 220, 620, 26), 20, Handbill.CREAM,
			Handbill.GOTHIC)
	award = Handbill.label(self, "", Rect2(330, 248, 620, 28), 22, Handbill.GOLD, Handbill.GOTHIC)
	var preview := RichTextLabel.new()
	preview.bbcode_enabled = true
	preview.fit_content = false
	preview.scroll_active = false
	preview.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	preview.position = Vector2(area.position.x + 260, area.position.y + 20)
	preview.size = Vector2(270, 70)
	preview.add_theme_font_override("normal_font", Handbill.WOOD_TYPE)
	preview.add_theme_font_size_override("normal_font_size", 48)
	preview.add_theme_color_override("default_color", Handbill.INK)
	preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(preview)
	var letters := LabelSettings.new()
	letters.font = Handbill.WOOD_TYPE
	letters.font_size = 36
	letters.font_color = Handbill.INK
	letters.outline_size = 8
	letters.outline_color = Handbill.CREAM
	var specials := letters.duplicate()
	specials.font = Handbill.GOTHIC
	specials.font_size = 26
	var input := MPFTextInput.new()
	input.max_length = 3
	input.grid_width = 38
	input.highlight_color = Handbill.GOLD
	input.character_appearance = letters
	input.special_appearance = specials
	input.display_node = preview
	input.alignment = FlowContainer.ALIGNMENT_CENTER
	input.position = Vector2(area.position.x + 30, area.position.y + 92)
	input.size = Vector2(area.size.x - 60, 120)
	add_child(input)
	help = Handbill.label(self, "", Rect2(215, 658, 850, 32), 19, Handbill.CREAM, Handbill.GOTHIC)
	countdown = Handbill.label(self, "", Rect2(215, 690, 850, 26), 20, Handbill.CREAM, Handbill.GOTHIC)


func _process(delta: float) -> void:
	if countdown_left <= 0:
		return
	countdown_left = max(0.0, countdown_left - delta)
	countdown.text = "TIME LEFT %d" % int(ceil(countdown_left))
	countdown.add_theme_color_override("font_color", Handbill.GOLD if countdown_left <= 10 else Handbill.CREAM)


func action_update(settings: Dictionary, kwargs: Dictionary = {}) -> void:
	super(settings, kwargs)
	var values: Dictionary = settings.get("tokens", {}).duplicate()
	values.merge(kwargs, true)
	if values.has("title"):
		title.text = str(values.title)
	if values.has("award"):
		award.text = "PLAYER %s  •  %s  •  %s" % [int(values.get("player_num", 1)), str(values.award).to_upper(),
				Handbill.comma(values.get("value", 0))]
	help.text = help_text(MPF.game.machine_vars)


## The select action follows Modern's remappable select switch; Classic always holds green.
static func help_text(state: Dictionary) -> String:
	var select = state.get("modern_select_switch", "")
	if state.get("session_game", "") == "modern" and select and select != GREEN:
		return "TAP GREEN: NEXT LETTER   •   SELECT: CHOOSE   •   FLIPPERS: MOVE"
	return "TAP GREEN: NEXT LETTER   •   HOLD GREEN: CHOOSE   •   FLIPPERS: MOVE"
