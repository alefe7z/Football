class_name FootballPlayer
extends Node3D
## Um jogador: modelo 3D (Blender -> godot/art/players), uniforme do time por
## shader, movimento no plano do campo e animação.
##
## A animação é provisória (por código, nos ossos Mixamo): correr, ficar
## parado e chutar. As animações de verdade vêm do Blender numa próxima etapa.

const MODEL := preload("res://art/players/player_01.glb")
const KIT_MASK := preload("res://art/players/player_01_kit_mask.png")
const SHADER := preload("res://shaders/player.gdshader")

const WALK_SPEED := 2.0
const RUN_SPEED := 6.8
const SPRINT_SPEED := 8.6
const ACCELERATION := 14.0
const TURN_RATE := 9.0  # rad/s

var team: Node = null          # Team
var number := 0
var role := "MID"              # GK, DEF, MID, FWD
var home := Vector2.ZERO       # posição na formação (x: -1 nosso gol .. 1 gol deles; y: -1..1)
var human := false             # controlado pelo teclado/controle
var velocity := Vector3.ZERO
var target := Vector3.ZERO     # para onde a IA quer ir
var sprinting := false
var kick_timer := 0.0          # > 0 durante o chute (anima a perna)
var celebrate_timer := 0.0

var _skeleton: Skeleton3D
var _mesh: MeshInstance3D
var _material: ShaderMaterial
var _bones := {}
var _rest := {}                # rotação global de repouso de cada osso animado
var _parent_rest := {}
var _phase := 0.0
var _marker: MeshInstance3D
# eixos do corpo (lateral, vertical, frente) escritos no espaço do esqueleto:
# o esqueleto importado pode estar em Z para cima (Blender)
var _ax_side := Vector3.RIGHT
var _ax_up := Vector3.UP
var _ax_front := Vector3.BACK


func setup(p_team: Node, p_number: int, p_role: String, p_home: Vector2, primary: Color,
		secondary: Color, skin: Color) -> void:
	team = p_team
	number = p_number
	role = p_role
	home = p_home
	var model := MODEL.instantiate()
	add_child(model)
	_skeleton = _find(model, "Skeleton3D") as Skeleton3D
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
	_prepare_bones()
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


func _prepare_bones() -> void:
	if not _skeleton:
		return
	for i in _skeleton.get_bone_count():
		var n := _skeleton.get_bone_name(i)
		for key in ["LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftArm", "RightArm",
				"LeftForeArm", "RightForeArm", "Spine1", "LeftFoot", "RightFoot"]:
			if n.ends_with(key) and not _bones.has(key):
				_bones[key] = i
	var chain := Transform3D()
	var n: Node = _skeleton
	while n and n != self:
		if n is Node3D:
			chain = (n as Node3D).transform * chain
		n = n.get_parent()
	var rel := chain.basis.orthonormalized()
	var inv := rel.inverse()
	_ax_side = (inv * Vector3.RIGHT).normalized()
	_ax_up = (inv * Vector3.UP).normalized()
	_ax_front = (inv * Vector3.BACK).normalized()
	for key in _bones:
		var i: int = _bones[key]
		_rest[key] = _skeleton.get_bone_global_rest(i).basis
		var p := _skeleton.get_bone_parent(i)
		_parent_rest[key] = _skeleton.get_bone_global_rest(p).basis if p >= 0 else Basis()


## Gira o osso em torno de um eixo do corpo (x: lateral, y: vertical, z: frente).
func _pose(key: String, rotation_world: Basis) -> void:
	if not _bones.has(key):
		return
	var local: Basis = _parent_rest[key].inverse() * rotation_world * _rest[key]
	_skeleton.set_bone_pose_rotation(_bones[key], local.get_rotation_quaternion())


func _animate(delta: float) -> void:
	if not _skeleton:
		return
	var speed := Vector2(velocity.x, velocity.z).length()
	var run := clampf(speed / RUN_SPEED, 0.0, 1.3)
	# passada: ~1,6 passos por segundo andando, ~2,8 correndo
	_phase += delta * TAU * lerpf(0.0, 1.45, clampf(speed / 3.0, 0.0, 1.0)) * (0.75 + 0.45 * run)
	var s := sin(_phase)
	var leg := deg_to_rad(38.0) * run
	var knee_l := deg_to_rad(10.0 + 70.0 * run * maxf(0.0, -s))
	var knee_r := deg_to_rad(10.0 + 70.0 * run * maxf(0.0, s))
	var kick := 0.0
	if kick_timer > 0.0:
		var k := 1.0 - kick_timer / 0.35
		kick = (sin(k * PI * 2.0 - PI * 0.5) * 0.5 + 0.5) * (1.0 if k > 0.4 else -0.6)
	var x := _ax_side
	_pose("LeftUpLeg", Basis(x, -leg * s))
	_pose("RightUpLeg", Basis(x, leg * s - deg_to_rad(70.0) * kick))
	_pose("LeftLeg", Basis(x, -leg * s + knee_l))
	_pose("RightLeg", Basis(x, leg * s + knee_r - deg_to_rad(70.0) * kick * 0.4))
	# braços: ficam na pose do modelo até as animações retargetadas no Blender
	# (os eixos de repouso do esqueleto importado não batem com a pose desenhada)
	_pose("Spine1", Basis(x, deg_to_rad(6.0) * run))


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
	kick_timer = maxf(0.0, kick_timer - delta)
	celebrate_timer = maxf(0.0, celebrate_timer - delta)


func _process(delta: float) -> void:
	_animate(delta)


func feet() -> Vector3:
	return position + Vector3(sin(rotation.y), 0.0, cos(rotation.y)) * 0.45


func forward() -> Vector3:
	return Vector3(sin(rotation.y), 0.0, cos(rotation.y))
