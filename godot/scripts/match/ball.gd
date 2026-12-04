class_name Ball
extends Node3D
## A bola: física própria (gravidade, arrasto do ar, efeito Magnus, quique,
## rolagem), traves, travessão e rede. Unidades SI; x = comprimento,
## z = largura, y = altura.

const RADIUS := 0.11
const GRAVITY := 9.81
const DRAG := 0.0135          # a = -DRAG * |v| * v  (bola de 430 g, Cd 0,25)
const MAGNUS := 0.0058        # a = MAGNUS * (spin x v): ρ·A·r / (2m), bola oficial
const RESTITUTION := 0.62     # quique no gramado
const GRASS_GRIP := 0.82      # velocidade horizontal que sobra a cada quique
const ROLL_DECEL := 0.85      # m/s² rolando
const ROLL_DAMP := 0.18       # 1/s rolando
const POST_RADIUS := 0.06
const GOAL_HALF_WIDTH := 3.66
const GOAL_HEIGHT := 2.44
const GOAL_DEPTH := 2.0
const HALF_LENGTH := 52.5

var velocity := Vector3.ZERO
var spin := Vector3.ZERO      # rad/s
var holder: Node = null       # jogador com a bola (no pé)
var last_touch: Node = null
var _mesh: MeshInstance3D


func _ready() -> void:
	_mesh = MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = RADIUS
	sphere.height = RADIUS * 2.0
	sphere.radial_segments = 32
	sphere.rings = 16
	_mesh.mesh = sphere
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = _ball_texture()
	mat.roughness = 0.35
	_mesh.material_override = mat
	add_child(_mesh)
	position = Vector3(0, RADIUS, 0)


func _ball_texture() -> ImageTexture:
	# branco com gomos escuros (padrão simples, gerado)
	var img := Image.create(256, 128, false, Image.FORMAT_RGB8)
	for y in 128:
		for x in 256:
			var u := x / 256.0 * TAU * 2.0
			var v := y / 128.0 * PI
			var c := 0.93
			if sin(u * 2.5) * sin(v * 5.0) > 0.82:
				c = 0.08
			img.set_pixel(x, y, Color(c, c, c))
	return ImageTexture.create_from_image(img)


func kick(v: Vector3, p_spin := Vector3.ZERO, by: Node = null) -> void:
	velocity = v
	spin = p_spin
	holder = null
	last_touch = by


func on_ground() -> bool:
	return position.y <= RADIUS + 0.02 and absf(velocity.y) < 0.5


func step(delta: float) -> void:
	var sub := 4
	var h := delta / sub
	for i in sub:
		_integrate(h)
	# a bola gira conforme anda
	var horizontal := Vector3(velocity.x, 0.0, velocity.z)
	if _mesh and horizontal.length() > 0.01:
		var axis := Vector3.UP.cross(horizontal).normalized()
		_mesh.rotate(axis, horizontal.length() / RADIUS * delta)


func _integrate(h: float) -> void:
	if on_ground():
		position.y = RADIUS
		velocity.y = 0.0
		var flat := Vector3(velocity.x, 0.0, velocity.z)
		var speed := flat.length()
		if speed > 0.0:
			var new_speed := maxf(0.0, speed - (ROLL_DECEL + ROLL_DAMP * speed) * h)
			velocity = flat * (new_speed / speed)
		spin *= maxf(0.0, 1.0 - 2.0 * h)
	else:
		var acc := Vector3(0.0, -GRAVITY, 0.0)
		acc -= DRAG * velocity.length() * velocity
		acc += MAGNUS * spin.cross(velocity)
		velocity += acc * h
		spin *= maxf(0.0, 1.0 - 0.15 * h)
	position += velocity * h
	if position.y < RADIUS:
		position.y = RADIUS
		if velocity.y < 0.0:
			velocity.y = -velocity.y * RESTITUTION
			if velocity.y < 0.6:
				velocity.y = 0.0
			velocity.x *= GRASS_GRIP
			velocity.z *= GRASS_GRIP
	_goal_frame()


func _goal_frame() -> void:
	for side in [-1.0, 1.0]:
		var gx: float = side * HALF_LENGTH
		for pz in [-GOAL_HALF_WIDTH, GOAL_HALF_WIDTH]:
			_bounce_segment(Vector3(gx, 0.0, pz), Vector3(gx, GOAL_HEIGHT, pz))
		_bounce_segment(Vector3(gx, GOAL_HEIGHT, -GOAL_HALF_WIDTH), Vector3(gx, GOAL_HEIGHT, GOAL_HALF_WIDTH))
		# rede: dentro do gol a bola perde força e não atravessa o fundo
		if absf(position.x) > HALF_LENGTH and signf(position.x) == side \
				and absf(position.z) < GOAL_HALF_WIDTH and position.y < GOAL_HEIGHT:
			velocity *= 0.96
			var back: float = side * (HALF_LENGTH + GOAL_DEPTH - RADIUS)
			if absf(position.x) > absf(back):
				position.x = back
				velocity.x = -velocity.x * 0.15
			if absf(position.z) > GOAL_HALF_WIDTH - RADIUS:
				position.z = signf(position.z) * (GOAL_HALF_WIDTH - RADIUS)
				velocity.z = -velocity.z * 0.15
			if position.y > GOAL_HEIGHT - RADIUS:
				position.y = GOAL_HEIGHT - RADIUS
				velocity.y = -absf(velocity.y) * 0.15


func _bounce_segment(a: Vector3, b: Vector3) -> void:
	var ab := b - a
	var t := clampf((position - a).dot(ab) / ab.length_squared(), 0.0, 1.0)
	var closest := a + ab * t
	var d := position - closest
	var dist := d.length()
	if dist < RADIUS + POST_RADIUS and dist > 0.0001:
		var n := d / dist
		position = closest + n * (RADIUS + POST_RADIUS)
		var vn := velocity.dot(n)
		if vn < 0.0:
			velocity -= (1.0 + 0.7) * vn * n
