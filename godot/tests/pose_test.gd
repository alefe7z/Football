extends Node3D
## Cena de conferência das poses (godot --path godot res://tests/pose_test.tscn):
## uma animação por jogador, parada num instante (corrida, passe, chute, defesa...).

var players: Array = []


func _ready() -> void:
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.1, 0.3, 0.15)
	env.environment.ambient_light_color = Color(0.6, 0.6, 0.6)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 30, 0)
	add_child(sun)
	# animação e instante (s) mostrados; GF_POSES="jog:0.2,shot:0.3" troca a lista
	var poses := ["idle:0.0", "jog:0.15", "sprint:0.2", "dribble:0.2", "pass:0.27",
			"shot:0.2", "header:0.3", "gk_dive:0.4", "throw_in:0.25", "celebrate:0.5"]
	var custom := OS.get_environment("GF_POSES")
	if custom != "":
		poses = Array(custom.split(","))
	for i in poses.size():
		var parts: PackedStringArray = poses[i].split(":")
		var p := FootballPlayer.new()
		add_child(p)
		p.setup(null, i, "MID", Vector2.ZERO, Color(0.95, 0.8, 0.1), Color(0.1, 0.25, 0.7), Color(1, 1, 1))
		var row := i / 5
		p.position = Vector3((i % 5 - 2.0) * 1.6, 0, row * -2.8)
		p.rotation.y = 0.0 if row == 0 else PI * 0.25
		p.set_physics_process(false)
		p.set_process(false)
		p._anim.play(parts[0])
		p._anim.seek(float(parts[1]) if parts.size() > 1 else 0.0, true)
		p._anim.pause()
		players.append(p)
	var cam := Camera3D.new()
	add_child(cam)
	cam.position = Vector3(0, 1.6, 6.0)
	cam.fov = 48.0
	cam.look_at(Vector3(0, 0.85, -1.5))
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	var out := OS.get_environment("GF_POSE_OUT")
	get_viewport().get_texture().get_image().save_png(out if out != "" else "user://pose.png")
	get_tree().quit()
