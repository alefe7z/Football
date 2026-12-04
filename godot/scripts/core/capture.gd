extends Node
## Ferramentas para testar sem ninguém na frente da tela (variáveis de ambiente):
##   GF_CAPTURE_DIR=pasta    grava prints da tela a cada GF_CAPTURE_INTERVAL s (padrão 1)
##   GF_CAPTURE_LIMIT=n      no máximo n prints (padrão 60)
##   GF_QUIT_AFTER=s         fecha o jogo depois de s segundos
##   GF_AUTOPLAY=1           a IA joga pelos dois times

var directory := ""
var interval := 1.0
var limit := 60
var quit_after := 0.0
var autoplay := false
var _count := 0
var _next := 0.5
var _elapsed := 0.0


func _ready() -> void:
	directory = OS.get_environment("GF_CAPTURE_DIR")
	if OS.has_environment("GF_CAPTURE_INTERVAL"):
		interval = float(OS.get_environment("GF_CAPTURE_INTERVAL"))
	if OS.has_environment("GF_CAPTURE_LIMIT"):
		limit = int(OS.get_environment("GF_CAPTURE_LIMIT"))
	if OS.has_environment("GF_QUIT_AFTER"):
		quit_after = float(OS.get_environment("GF_QUIT_AFTER"))
	autoplay = OS.get_environment("GF_AUTOPLAY") == "1"
	if directory != "":
		DirAccess.make_dir_recursive_absolute(directory)


func _process(delta: float) -> void:
	_elapsed += delta
	if directory != "" and _count < limit and _elapsed >= _next:
		_next = _elapsed + interval
		var img := get_viewport().get_texture().get_image()
		if img:
			img.save_png("%s/frame-%03d.png" % [directory, _count])
			_count += 1
	if quit_after > 0.0 and _elapsed >= quit_after:
		get_tree().quit()
