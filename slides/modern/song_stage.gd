extends Control
## The artist-mode screen in the noir treatment: a painted device still (left), the artist
## video in a film frame with sprocket holes (centre), and the mode's instructions over a
## round clock (right). The window shows the mode's instructions until the ball returns to
## play, then the video.

const GOLD := Color("#e8c568")
const CREAM := Color("#f6ecd8")
const DIM := Color("#9a8f7a")
const INK := Color("#0a0e16")
const NAVY2 := Color("#111827")
const OX := Color("#4a1020")
const CARD_L := Rect2(26, 216, 324, 370)
const CARD_C := Rect2(375, 216, 458, 370)
const CARD_R := Rect2(860, 216, 375, 370)
const WELL := Rect2(398, 276, 414, 303)  # the film window the video plays in
const DEVICES := ["hurry_up", "ladder", "build_and_collect", "roving_shot", "jukebox_jackpot",
	"party_time", "order_up", "request_night", "dance_floor", "hit_me"]
const RUNGS := [0.828, 0.655, 0.479, 0.300]  # ladder rungs, bottom to top, as a share of the panel height
const COUNTS := {2: "RUNG", 4: "HITS", 5: "JACKPOTS", 8: "REQUESTS", 10: "HITS"}

var rye: Font = load("res://fonts/modern/Marcellus-Regular.ttf")
var cinzel: Font = load("res://fonts/modern/Cinzel-Variable.ttf")
var oswald: Font = load("res://fonts/modern/BebasNeue-Regular.ttf")
var slot := 0
var video_slot: Control  # the HUD puts the artist video here, under the frame
var intro: Control
var intro_video: VideoStreamPlayer
var intro_count: Label
var intro_left_ms := 0.0
var device: TextureRect
var tags: Control  # the device's live values
var rung_tags: Array = []
var meter: ProgressBar
var count_tag: PanelContainer
var big_tag: PanelContainer  # the hurry-up seconds on the stopwatch, or Party Time's 2X
var centre_band: Label  # the film card's title strip: the artist's name
var band_size := 44  # one size for every artist — whatever the longest name allows
var side_title: Label
var side_goal: Label
var clock: Label
var caption: Label


func label(text: String, size: int, color: Color, font: Font = null, wrap := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font if font else oswald)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD
	return l


func box(bg: Color, border: Color, width := 3) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(width)
	return s


func put(parent: Control, node: Control, r: Rect2) -> Control:
	node.position = r.position
	node.size = r.size
	parent.add_child(node)
	return node


func tag(parent: Control, size: int) -> PanelContainer:
	## A small ink chip with amber type, pinned over the device art.
	var p := PanelContainer.new()
	var s := box(Color(INK, 0.92), Color(GOLD, 0.7), 2)
	s.content_margin_left = 8
	s.content_margin_right = 8
	p.add_theme_stylebox_override("panel", s)
	p.add_child(label("", size, GOLD, cinzel))
	parent.add_child(p)
	p.visible = false
	return p


func set_tag(p: PanelContainer, text: String, centre: Vector2, done := false) -> void:
	## Skip the whole re-layout when nothing changed — set_hurry calls this every frame,
	## and churning .text/styleboxes mid-draw is what crashed the text shaper.
	var state := "%s|%s" % [text, done]
	if p.get_meta("s", "") == state and p.visible == (text != ""):
		return
	p.set_meta("s", state)
	var l: Label = p.get_child(0)
	l.text = text
	l.add_theme_color_override("font_color", DIM if done else GOLD)
	(p.get_theme_stylebox("panel") as StyleBoxFlat).bg_color = Color(OX, 0.9) if done else Color(INK, 0.92)
	p.reset_size()
	p.position = centre - p.get_combined_minimum_size() / 2.0
	p.visible = text != ""


func _init() -> void:
	size = Vector2(1280, 720)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var frame := put(self, TextureRect.new(), Rect2(0, 0, 1280, 720)) as TextureRect
	frame.texture = load("res://images/modern/stage/frame.png")
	frame.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	# the film window the video plays in
	video_slot = put(self, ColorRect.new(), WELL)
	(video_slot as ColorRect).color = Color.BLACK
	video_slot.clip_contents = true
	centre_band = put(self, label("", 44, GOLD, cinzel), Rect2(CARD_C.position.x + 5, 219, CARD_C.size.x - 10, 54))
	centre_band.add_theme_constant_override("outline_size", 3)
	centre_band.add_theme_color_override("font_outline_color", GOLD)
	while band_size > 28 and cinzel.get_string_size("BIG MAMA THORNTON", HORIZONTAL_ALIGNMENT_LEFT, -1, band_size).x > CARD_C.size.x - 30:
		band_size -= 2
	centre_band.add_theme_font_size_override("font_size", band_size)
	# the device card: a framed still
	device = put(self, TextureRect.new(), Rect2(34, CARD_L.position.y + 7, CARD_L.size.x - 16, CARD_L.size.y - 14)) as TextureRect
	device.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	device.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var tag_area := Rect2(CARD_L.position.x + 7, CARD_L.position.y + 7, CARD_L.size.x - 14, CARD_L.size.y - 14)
	tags = put(self, Control.new(), tag_area)
	for i in 4:
		rung_tags.append(tag(tags, 22))
	count_tag = tag(tags, 26)
	big_tag = tag(tags, 44)
	meter = put(tags, ProgressBar.new(), Rect2(16, tag_area.size.y - 26, tag_area.size.x - 32, 16)) as ProgressBar
	meter.show_percentage = false
	meter.add_theme_stylebox_override("background", box(INK, Color(GOLD, 0.5), 2))
	meter.add_theme_stylebox_override("fill", box(GOLD, INK, 2))
	_build_side()
	_build_intro()
	caption = put(self, label("", 19, CREAM), Rect2(WELL.position.x + 10, WELL.end.y - 36, WELL.size.x - 20, 30))
	caption.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	caption.add_theme_constant_override("shadow_offset_x", 2)
	caption.add_theme_constant_override("shadow_offset_y", 2)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD
	visible = false


func _build_intro() -> void:
	## The jukebox's mechanism fetches the record while the ball is held — the video says it all.
	intro = put(self, Panel.new(), Rect2(WELL.position.x, WELL.position.y, WELL.size.x, WELL.size.y))
	intro.add_theme_stylebox_override("panel", box(INK, Color(GOLD, 0.4), 1))
	intro_video = put(intro, VideoStreamPlayer.new(), Rect2(2, 2, WELL.size.x - 4, WELL.size.y - 4)) as VideoStreamPlayer
	intro_video.expand = true
	intro_video.loop = true
	intro_video.volume_db = -80.0
	if ResourceLoader.exists("res://videos/modern/juke.ogv"):
		intro_video.stream = load("res://videos/modern/juke.ogv")
	intro_count = put(intro, label("", 18, CREAM, cinzel), Rect2(0, WELL.size.y - 40, WELL.size.x, 30))
	intro_count.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	intro_count.add_theme_constant_override("shadow_offset_x", 2)
	intro_count.add_theme_constant_override("shadow_offset_y", 2)


func _build_side() -> void:
	## Mode title, a single instruction line, and a clock big enough to read from the bar.
	var side := put(self, Control.new(), CARD_R)
	side_title = put(side, label("", 42, GOLD, rye), Rect2(0, 14, CARD_R.size.x, 54))
	side_goal = put(side, label("", 30, CREAM, null, true), Rect2(20, 84, CARD_R.size.x - 40, 180))
	clock = put(side, label("", 84, GOLD, cinzel), Rect2(10, CARD_R.size.y - 100, CARD_R.size.x - 20, 96))


static func short_title(text: String, limit: int) -> String:
	return text if text.length() <= limit else text.left(limit - 1).strip_edges() + "…"


func open(info: Dictionary) -> void:
	## A song mode was picked: show the frame with its instructions in the window.
	slot = clampi(int(info.get("slot", 1)), 1, DEVICES.size())
	var artist := str(info.get("artist", "")).to_upper()
	var title := str(info.get("title", ""))
	var goal := str(info.get("goal", ""))
	centre_band.text = artist
	side_title.text = title
	side_goal.text = goal
	device.texture = load("res://images/modern/stage/device_%s.jpg" % DEVICES[slot - 1])
	device.visible = true
	intro_left_ms = float(info.get("ms", 8000))
	intro_video.play()
	intro.visible = true
	set_status("", 0, 0)
	visible = true


func end_intro() -> bool:
	## Returns true the first time, when the window should switch to the artist's footage.
	if not intro.visible:
		return false
	intro.visible = false
	intro_video.stop()
	return true


func set_artist(artist: String) -> void:
	centre_band.text = artist.to_upper()


func close() -> void:
	visible = false
	intro.visible = false
	intro_video.stop()
	caption.text = ""


func tick(delta: float) -> void:
	caption.visible = false
	if intro.visible:
		intro_left_ms = max(0.0, intro_left_ms - delta * 1000.0)
		var s := "BALL TO SHOOTER IN %d" % int(ceil(intro_left_ms / 1000.0)) if intro_left_ms > 0 else "SHOOT THE BALL!"
		if intro_count.text != s:
			intro_count.text = s


func set_clock(seconds_left: int, paused: bool = false) -> void:
	var s := "PAUSED" if paused else "%d" % seconds_left
	if clock.text == s:  # called every frame — don't re-shape unchanged text
		return
	clock.text = s
	clock.add_theme_color_override("font_color", CREAM if paused else GOLD)


func set_status(text: String, done: int, goal: int) -> void:
	var c := Vector2(tags.size.x / 2.0, tags.size.y - 22)
	for t in rung_tags:
		t.visible = false
	meter.visible = false
	(count_tag.get_child(0) as Label).add_theme_font_size_override("font_size", 26)
	set_tag(big_tag, "2X" if slot == 6 else "", Vector2(40, 34))
	if slot == 2 and goal > 0:
		var values := ["15,000", "30,000", "45,000", "60,000"]
		for i in 4:
			set_tag(rung_tags[i], ("✓ " if i < done else "") + values[i], Vector2(tags.size.x - 74, tags.size.y * RUNGS[i]), i < done)
		set_tag(count_tag, "RUNG %d OF %d" % [min(done + 1, goal), goal] if done < goal else "TOP RUNG!", Vector2(84, tags.size.y - 22))
	elif slot == 9 and goal > 0:
		meter.max_value = goal
		meter.value = done
		meter.visible = true
		set_tag(count_tag, "DANCERS %d / %d" % [done, goal], c - Vector2(0, 34))
	elif slot == 1:
		set_tag(count_tag, "", c)
	elif goal > 0 and slot in COUNTS:
		set_tag(count_tag, "%s %d OF %d" % [COUNTS[slot], done, goal], c)
	else:
		var status := text.get_slice("  •  ", 0).to_upper()
		var s := 26
		while s > 18 and cinzel.get_string_size(status, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x > tags.size.x - 24:
			s -= 2
		(count_tag.get_child(0) as Label).add_theme_font_size_override("font_size", s)
		set_tag(count_tag, short_title(status, 34), c)


func set_hurry(seconds: String, value: String) -> void:
	## The right card's clock owns the countdown; the hourglass panel shows only the falling value.
	set_tag(big_tag, "", Vector2(40, 34))
	var count := count_tag.get_child(0) as Label
	if count.get_theme_font_size("font") != 52:
		count.add_theme_font_size_override("font_size", 52)
	set_tag(count_tag, value, Vector2(tags.size.x / 2.0, tags.size.y - 40))


static func commas(n: int) -> String:
	var s := str(abs(n))
	var out := ""
	while s.length() > 3:
		out = "," + s.right(3) + out
		s = s.left(s.length() - 3)
	return ("-" if n < 0 else "") + s + out
