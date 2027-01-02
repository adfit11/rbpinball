extends SceneTree
## Load and instance every Modern slide headlessly: godot --headless --path . -s tools/modern/check_slides.gd

func _initialize() -> void:
	var failed := 0
	for path in ["res://slides/modern/modern_hud.tscn", "res://slides/high_score_entry.tscn",
			"res://slides/high_score_award.tscn", "res://slides/modern/modern_game_over.tscn", "res://slides/modern/modern_splash.tscn"]:
		var scene: PackedScene = load(path)
		if scene == null:
			push_error("Cannot load %s" % path)
			failed += 1
			continue
		var node := scene.instantiate()
		root.add_child(node)
		print("OK ", path)
	for n in range(1, 11):
		for prefix in ["house_band", "attract"]:
			if prefix == "attract" and n > 5:
				continue
			if load("res://sounds/modern_music/%s_%d.mp3" % [prefix, n]) == null:
				push_error("Cannot load %s_%d.mp3" % [prefix, n])
				failed += 1
	var hud: Node = load("res://slides/modern/modern_hud.tscn").instantiate()
	for i in 20:
		var before: int = hud.house_band.last
		hud.house_band.next_stream()
		if hud.house_band.last == before or hud.house_band.paths.size() != 10:
			push_error("Base music did not pick a new house-band track")
			failed += 1
			break
	var classic: PackedScene = load("res://slides/classic.tscn")
	if classic == null or load("res://slides/classic.gd") == null:
		push_error("Cannot load the classic slide")
		failed += 1
	else:
		var classic_node := classic.instantiate()
		root.add_child(classic_node)
		print("OK res://slides/classic.tscn")
		classic_node.queue_free()
	var attract: PackedScene = load("res://slides/attract.tscn")
	if attract == null or attract.instantiate() == null:
		push_error("Cannot instance the attract slide")
		failed += 1
	for path in ["res://sounds/modern_music/between_balls.mp3", "res://sounds/modern_music/artist_pick.mp3",
			"res://sounds/music/jukebox/10_hit_me/song_12.mp3",
			"res://sounds/modern_voice/mc/mc_game_start_01.mp3"]:
		if load(path) == null:
			push_error("Cannot load %s" % path)
			failed += 1
	var hud_script: GDScript = load("res://slides/modern/modern_hud.gd")
	var paths: PackedStringArray = hud_script.artist_video_paths("res://sounds/music/jukebox/03_big_joe_turner/song_2.mp3")
	if paths[0] != "res://videos/modern/jukebox/03_big_joe_turner/video_2.ogv" or paths.size() != 2:
		push_error("Bad artist video paths %s" % [paths])
		failed += 1
	var dir := DirAccess.open("res://videos/modern/jukebox")
	for folder in dir.get_directories():
		var clips: PackedStringArray = hud_script.artist_clip_paths("res://sounds/music/jukebox/%s/song_1.mp3" % folder)
		var first := clips[0] if not clips.is_empty() else "res://videos/modern/jukebox/%s/video.ogv" % folder
		if not (load(first) is VideoStream):
			push_error("Cannot load video for %s" % folder)
			failed += 1
	if hud_script.commas(1234567) != "1,234,567" or hud_script.commas(750) != "750":
		push_error("Bad commas")
		failed += 1
	print("FAILED %d" % failed)
	quit(failed)
