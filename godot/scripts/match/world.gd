class_name MatchWorld
extends RefCounted
## Monta o cenário: gramado com as linhas, gols com rede, estádio (do Blender),
## céu, sol e ambiente.

const HALF_LENGTH := 52.5
const HALF_WIDTH := 34.0
const STADIUM := "res://art/stadiums/camp_nou_2012.glb"


static func build(root: Node3D) -> void:
	_environment(root)
	_pitch(root)
	for side in [-1.0, 1.0]:
		_goal(root, side)
	if ResourceLoader.exists(STADIUM):
		var stadium: Node3D = load(STADIUM).instantiate()
		stadium.name = "Stadium"
		root.add_child(stadium)
		_double_sided(stadium)


static func _environment(root: Node3D) -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.28, 0.45, 0.72)
	sky_mat.sky_horizon_color = Color(0.70, 0.76, 0.84)
	sky_mat.ground_horizon_color = Color(0.55, 0.58, 0.55)
	sky.sky_material = sky_mat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.9
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.1
	env.ssao_enabled = true
	env.ssao_radius = 0.6
	env.ssao_intensity = 1.4
	env.glow_enabled = true
	env.glow_intensity = 0.25
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.08
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	# sol de tarde vindo do fundo (lado oposto à câmera): a sombra da cobertura cai fora do campo
	sun.rotation_degrees = Vector3(-52.0, 155.0, 0.0)
	sun.light_energy = 1.6
	sun.light_color = Color(1.0, 0.96, 0.9)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 160.0
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	root.add_child(sun)


static func _pitch(root: Node3D) -> void:
	var grass := MeshInstance3D.new()
	grass.name = "Pitch"
	var plane := PlaneMesh.new()
	plane.size = Vector2(HALF_LENGTH * 2.0 + 16.0, HALF_WIDTH * 2.0 + 14.0)
	plane.subdivide_width = 8
	plane.subdivide_depth = 8
	grass.mesh = plane
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/pitch.gdshader")
	grass.material_override = mat
	grass.position.y = 0.005
	root.add_child(grass)


static func _goal(root: Node3D, side: float) -> void:
	var goal := Node3D.new()
	goal.name = "Goal%s" % ("East" if side > 0 else "West")
	root.add_child(goal)
	var white := StandardMaterial3D.new()
	white.albedo_color = Color(0.97, 0.97, 0.97)
	white.roughness = 0.3
	var hw := 3.66
	var h := 2.44
	var depth := 2.0
	var gx := side * HALF_LENGTH
	for z in [-hw, hw]:
		_bar(goal, Vector3(gx, h * 0.5, z), Vector3(0.12, h, 0.12), white, true)
	_bar(goal, Vector3(gx, h, 0.0), Vector3(0.12, 0.12, hw * 2.0 + 0.12), white, false)
	# armação de trás (fina) e rede
	var back := gx + side * depth
	var grey := StandardMaterial3D.new()
	grey.albedo_color = Color(0.75, 0.75, 0.75)
	for z in [-hw, hw]:
		_bar(goal, Vector3(gx + side * depth * 0.5, h - 0.02, z), Vector3(depth, 0.04, 0.04), grey, false)
		_bar(goal, Vector3(back, h * 0.5, z), Vector3(0.04, h, 0.04), grey, false)
	var net := ShaderMaterial.new()
	net.shader = load("res://shaders/net.gdshader")
	_quad(goal, Vector3(back, h * 0.5, 0.0), Vector2(hw * 2.0, h), Vector3(0, 90, 0), net)
	_quad(goal, Vector3(gx + side * depth * 0.5, h, 0.0), Vector2(depth, hw * 2.0), Vector3(90, 0, 0), net)
	for z in [-hw, hw]:
		_quad(goal, Vector3(gx + side * depth * 0.5, h * 0.5, z), Vector2(depth, h), Vector3.ZERO, net)


static func _bar(parent: Node3D, pos: Vector3, size: Vector3, mat: Material, round: bool) -> void:
	var m := MeshInstance3D.new()
	if round:
		var c := CylinderMesh.new()
		c.top_radius = size.x * 0.5
		c.bottom_radius = size.x * 0.5
		c.height = size.y
		m.mesh = c
	else:
		var b := BoxMesh.new()
		b.size = size
		m.mesh = b
	m.material_override = mat
	m.position = pos
	parent.add_child(m)


static func _quad(parent: Node3D, pos: Vector3, size: Vector2, rot_deg: Vector3, mat: Material) -> void:
	var m := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = size
	m.mesh = q
	m.material_override = mat
	m.position = pos
	m.rotation_degrees = rot_deg
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(m)


static func _double_sided(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		for i in mi.get_surface_override_material_count():
			var mat := mi.get_active_material(i)
			if mat is BaseMaterial3D:
				var copy: BaseMaterial3D = mat.duplicate()
				copy.cull_mode = BaseMaterial3D.CULL_DISABLED
				mi.set_surface_override_material(i, copy)
	for c in node.get_children():
		_double_sided(c)
