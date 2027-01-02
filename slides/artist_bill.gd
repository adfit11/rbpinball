extends RefCounted
## The club's bill: jukebox artist folders in shuffled order. Each act pairs
## the artist's video clips (looped) with one of their records from
## sounds/music/jukebox/. Used by the Classic HUD's Floor Show.

const VIDEO_DIR := "res://videos/modern/jukebox"
const MUSIC_DIR := "res://sounds/music/jukebox"

var artists: Array = []  # [{name, clips, songs}]
var artist_idx := -1


func _init() -> void:
	var root := DirAccess.open(VIDEO_DIR)
	if not root:
		return
	var folders := PackedStringArray()
	for entry in root.get_directories():
		if not entry.begins_with("."):
			folders.append(entry)
	folders.sort()
	for folder in folders:
		var clips := _numbered(VIDEO_DIR + "/" + folder, "clip_%02d.ogv")
		if clips.is_empty() and ResourceLoader.exists("%s/%s/video.ogv" % [VIDEO_DIR, folder]):
			clips.append("%s/%s/video.ogv" % [VIDEO_DIR, folder])
		var songs := _numbered(MUSIC_DIR + "/" + folder, "song_%02d.mp3")
		if songs.is_empty():
			songs = _numbered(MUSIC_DIR + "/" + folder, "song_%d.mp3")
		if not clips.is_empty():
			artists.append({"name": _display_name(folder), "clips": clips, "songs": songs})
	artists.shuffle()


## The next act on the bill: {name, clips, songs}. Rotation never repeats
## an artist back-to-back (except a single-artist bill).
func next_act() -> Dictionary:
	if artists.is_empty():
		return {}
	artist_idx = (artist_idx + 1) % artists.size()
	return artists[artist_idx]


static func _numbered(dir: String, pattern: String) -> PackedStringArray:
	var paths := PackedStringArray()
	for i in range(1, 100):
		var path := "%s/%s" % [dir, pattern % i]
		if not ResourceLoader.exists(path):
			break
		paths.append(path)
	return paths


static func _display_name(folder: String) -> String:
	## "07_etta_james" -> "ETTA JAMES"
	var base := folder.get_file()
	var under := base.find("_")
	if under > 0 and base.substr(0, under).is_valid_int():
		base = base.substr(under + 1)
	return base.replace("_", " ").to_upper()
