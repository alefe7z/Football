class_name FootballPlayer
extends Node3D
## Um jogador: modelo 3D com animações (Blender -> godot/art/players), uniforme
## do time por shader, movimento no plano do campo.
##
## As animações são as de captura de movimento do jogo antigo, transferidas no
## Blender para o esqueleto Mixamo do modelo (tools/blender/retarget_anims.py).
## Corrida: o ritmo da animação acompanha a velocidade (pés sem deslizar).

const MODEL := preload("res://art/players/player_01.glb")
const KIT_MASK := preload("res://art/players/player_01_kit_mask.png")
const SHADER := preload("res://shaders/player.gdshader")

const WALK_SPEED := 2.0
const RUN_SPEED := 6.8
const SPRINT_SPEED := 8.6
const ACCELERATION := 14.0
const TURN_RATE := 9.0  # rad/s

# velocidade natural de cada ciclo (m/s), medida nas animações (tools/blender/game_anims.py)
const CYCLE_SPEED := {"jog": 6.0, "sprint": 7.0, "dribble": 3.5}
const LOOPS := ["idle", "jog", "sprint", "dribble", "celebrate", "celebrate_run", "happy", "sad"]

var team: Node = null          # Team
var number := 0
var role := "MID"              # GK, DEF, MID, FWD
var home := Vector2.ZERO       # posição na formação (x: -1 nosso gol .. 1 gol deles; y: -1..1)
var human := false             # controlado pelo teclado/controle
var velocity := Vector3.ZERO
var target := Vector3.ZERO     # para onde a IA quer ir
var sprinting := false
var with_ball := false         # conduzindo a bola (animação de condução)
var celebrate_timer := 0.0

var _anim: AnimationPlayer
var _mesh: MeshInstance3D
var _material: ShaderMaterial
var _action := ""              # animação avulsa tocando (chute, passe, defesa...)
var _action_left := 0.0
var _marker: MeshInstance3D


func setup(p_team: Node, p_number: int, p_role: String, p_home: Vector2, primary: Color,
		secondary: Color, skin: Color) -> void:
	team = p_team
	number = p_number
	role = p_role
	home = p_home
	var model := MODEL.instantiate()
	add_child(model)
	_anim = _find(model, "AnimationPlayer") as AnimationPlayer
	_mesh = _find(model, "MeshInstance3D") as MeshInstance3D
	_material = ShaderMaterial.new()
	_material.shader = SHADER
	var original := _mesh.get_active_material(0) as BaseMaterial3D
	if original:
		_material.set_shader_parameter("albedo_tex", original.albedo_texture)
	_material.set_shader_parameter("kit_mask", KIT_MASK)
	_material.set_shader_parameter("primary", primary)
	_material.set_shader_parameter("secondary", secondary)
	_material.set_shader_parameter("skin_tint", skin)
	_mesh.material_override = _material
	if _anim:
		for name in LOOPS:
			if _anim.has_animation(name):
				_anim.get_animation(name).loop_mode = Animation.LOOP_LINEAR
		_anim.play("idle")
		# cada jogador começa num ponto diferente do ciclo: ninguém pisa junto
		_anim.seek(fmod(p_number * 0.137, 0.45), true)
	_build_marker()


func _build_marker() -> void:
	# indicador do jogador controlado (um anel no chão)
	_marker = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.42
	torus.outer_radius = 0.5
	torus.rings = 32
	_marker.mesh = torus
	_marker.scale = Vector3(1, 0.05, 1)
	_marker.position.y = 0.02
	var mm := StandardMaterial3D.new()
	mm.albedo_color = Color(1.0, 0.9, 0.2)
	mm.emission_enabled = true
	mm.emission = Color(1.0, 0.85, 0.1)
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_marker.material_override = mm
	_marker.visible = false
	add_child(_marker)


func set_human(on: bool) -> void:
	human = on
	if _marker:
		_marker.visible = on


func _find(node: Node, type: String) -> Node:
	if node.is_class(type):
		return node
	for c in node.get_children():
		var f := _find(c, type)
		if f:
			return f
	return null


## Toca uma animação avulsa (chute, passe, cabeceio, defesa, lateral...). A
## corrida volta sozinha quando ela acaba. speed > 1 acelera; start (s) pula o
## começo do movimento, para o toque na bola cair no instante em que ela sai.
func play_action(name: String, speed := 1.0, start := 0.0) -> void:
	if not _anim or not _anim.has_animation(name):
		return
	var length := _anim.get_animation(name).length
	start = clampf(start, 0.0, length)
	_action = name
	_action_left = (length - start) / speed
	_anim.play(name, 0.08, speed)
	_anim.speed_scale = 1.0
	if start > 0.0:
		_anim.seek(start, true)


func is_busy() -> bool:
	return _action_left > 0.0


func _animate(delta: float) -> void:
	if not _anim:
		return
	if _action_left > 0.0:
		_action_left -= delta
		return
	if celebrate_timer > 0.0:
		_loop("celebrate", 1.0)
		return
	var speed := Vector2(velocity.x, velocity.z).length()
	if speed < 0.6:
		_loop("idle", 1.0)
	elif with_ball and speed < 6.0:
		_loop("dribble", clampf(speed / CYCLE_SPEED["dribble"], 0.5, 1.6))
	elif speed < 7.2:
		_loop("jog", clampf(speed / CYCLE_SPEED["jog"], 0.45, 1.3))
	else:
		_loop("sprint", clampf(speed / CYCLE_SPEED["sprint"], 0.8, 1.4))


func _loop(name: String, speed_scale: float) -> void:
	if _anim.current_animation != name:
		_anim.play(name, 0.2)
	_anim.speed_scale = speed_scale


## Movimento: acelera até a velocidade pedida e vira para onde corre.
func steer(wish: Vector3, delta: float, speed_limit: float) -> void:
	wish.y = 0.0
	var desired := wish.limit_length(1.0) * speed_limit
	velocity = velocity.move_toward(desired, ACCELERATION * delta)


func face(direction: Vector3, delta: float) -> void:
	direction.y = 0.0
	if direction.length() < 0.01:
		return
	var want := atan2(direction.x, direction.z)
	rotation.y = rotate_toward(rotation.y, want, TURN_RATE * delta)


func _physics_process(delta: float) -> void:
	position += velocity * delta
	position.y = 0.0
	if Vector2(velocity.x, velocity.z).length() > 0.3:
		face(velocity, delta)
	celebrate_timer = maxf(0.0, celebrate_timer - delta)


func _process(delta: float) -> void:
	_animate(delta)


func feet() -> Vector3:
	return position + Vector3(sin(rotation.y), 0.0, cos(rotation.y)) * 0.45


func forward() -> Vector3:
	return Vector3(sin(rotation.y), 0.0, cos(rotation.y))
