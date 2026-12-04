class_name TvCamera
extends Camera3D
## Câmera de transmissão: na lateral, no alto da arquibancada principal (+z),
## acompanha a bola com suavidade, como na TV.

var ball: Node3D
var height := 22.0
var distance := 64.0      # da linha do meio do campo (z = 0) até a câmera
var follow := 0.86        # quanto acompanha a bola no comprimento
var smooth := 3.0
var mode := "tv"          # "tv" ou "close" (perto do lance; GF_CAMERA=close)


func _enter_tree() -> void:
	if OS.get_environment("GF_CAMERA") == "close":
		mode = "close"


func _ready() -> void:
	fov = 30.0
	far = 800.0
	current = true


func _process(delta: float) -> void:
	if not ball:
		return
	var b := ball.global_position
	if mode == "close":
		var want_c := b + Vector3(-4.5, 2.2, 7.5)
		global_position = global_position.lerp(want_c, 1.0 - exp(-4.0 * delta))
		look_at(b + Vector3(0, 0.9, 0), Vector3.UP)
		return
	var want_x := clampf(b.x * follow, -38.0, 38.0)
	var want := Vector3(want_x, height, distance)
	global_position = global_position.lerp(want, 1.0 - exp(-smooth * delta))
	var look := Vector3(b.x * 0.95, 0.0, clampf(b.z * 0.55, -18.0, 18.0))
	var current_look := global_position + -global_transform.basis.z * 60.0
	var target := current_look.lerp(look, 1.0 - exp(-smooth * 1.4 * delta))
	look_at(target, Vector3.UP)
