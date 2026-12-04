extends Node3D
## Cena de conferência das poses (godot --path godot res://tests/pose_test.tscn):
## jogadores parados, correndo (duas fases) e chutando, de frente e de lado.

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
	var states := ["idle", "run0", "run1", "kick", "celebrate"]
	for i in states.size():
		for view in 2:
			var p := FootballPlayer.new()
			add_child(p)
			p.setup(null, i, "MID", Vector2.ZERO, Color(0.95, 0.8, 0.1), Color(0.1, 0.25, 0.7), Color(1, 1, 1))
			p.position = Vector3((i - 2.0) * 1.5, 0, view * -2.5)
			p.rotation.y = 0.0 if view == 0 else PI * 0.5
			p.set_physics_process(false)
			p.set_process(false)
			match states[i]:
				"run0":
					p.velocity = Vector3(0, 0, FootballPlayer.RUN_SPEED)
					p._phase = PI * 0.5
				"run1":
					p.velocity = Vector3(0, 0, FootballPlayer.RUN_SPEED)
					p._phase = PI * 1.5
				"kick":
					p.kick_timer = 0.12
				"celebrate":
					p.celebrate_timer = 1.0
			p._animate(0.0)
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
