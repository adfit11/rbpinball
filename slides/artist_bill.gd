extends RefCounted
## The club's bill: jukebox artist folders in shuffled order, each act's clips
## played through in sequence before a different artist takes the stage.
## Used by the Classic HUD's Floor Show.

const JUKEBOX_DIR := "res://videos/modern/jukebox"

var artists: Array = []  # [{name: String, clips: PackedStringArray}]
var artist_idx := -1
var clip_idx := -1


func _init() -> void:
	var root := DirAccess.open(JUKEBOX_DIR)
	if not root:
		return
	var folders := PackedStringArray()
	for entry in root.get_directories():
		if not entry.begins_with("."):
			folders.append(entry)
	folders.sort()
	for folder in folders:
		var clips := _clips_for(folder)
		if not clips.is_empty():
			artists.append({"name": _display_name(folder), "clips": clips})
	artists.shuffle()


## Next (stream path, artist name, act_changed) or {} when the bill is empty.
func next() -> Dictionary:
	if artists.is_empty():
		return {}
	var act_changed := false
	clip_idx += 1
	var act: Dictionary = artists[artist_idx] if artist_idx >= 0 else {}
	if artist_idx < 0 or clip_idx >= (act["clips"] as PackedStringArray).size():
		act_changed = artist_idx >= 0
		artist_idx = (artist_idx + 1) % artists.size()
		clip_idx = 0
		act = artists[artist_idx]
	return {
		"stream": (act["clips"] as PackedStringArray)[clip_idx],
		"artist": act["name"],
		"act_changed": act_changed,
	}


static func _clips_for(folder: String) -> PackedStringArray:
	var clips := PackedStringArray()
	for i in range(1, 100):
		var path := "%s/%s/clip_%02d.ogv" % [JUKEBOX_DIR, folder, i]
		if not ResourceLoader.exists(path):
			break
		clips.append(path)
	if clips.is_empty():
		var single := "%s/%s/video.ogv" % [JUKEBOX_DIR, folder]
		if ResourceLoader.exists(single):
			clips.append(single)
	return clips


static func _display_name(folder: String) -> String:
	## "07_etta_james" -> "ETTA JAMES"
	var base := folder.get_file()
	var under := base.find("_")
	if under > 0 and base.substr(0, under).is_valid_int():
		base = base.substr(under + 1)
	return base.replace("_", " ").to_upper()
