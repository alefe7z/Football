extends SceneTree
## Testes sem tela: godot --headless --path godot -s res://tests/run_tests.gd
## Sai com código 1 se algum falhar.

var failures := 0
var passed := 0


func check(cond: bool, what: String) -> void:
	if cond:
		passed += 1
	else:
		failures += 1
		printerr("FALHOU: ", what)


func _initialize() -> void:
	_ball_tests()
	_team_tests()
	print("testes: %d passaram, %d falharam" % [passed, failures])
	quit(1 if failures > 0 else 0)


func _new_ball() -> Ball:
	var b := Ball.new()
	root.add_child(b)
	return b


func _run(b: Ball, seconds: float) -> void:
	var t := 0.0
	while t < seconds:
		b.step(1.0 / 60.0)
		t += 1.0 / 60.0


func _ball_tests() -> void:
	# quique: solta de 2 m, cada quique é mais baixo e a bola para no chão
	var b := _new_ball()
	b.position = Vector3(0, 2.0, 0)
	var peaks: Array = []
	var rising := false
	var last_y := b.position.y
	for i in 600:
		b.step(1.0 / 60.0)
		if b.position.y > last_y:
			rising = true
		elif rising:
			peaks.append(last_y)
			rising = false
		last_y = b.position.y
	check(peaks.size() >= 2, "a bola quica pelo menos duas vezes")
	if peaks.size() >= 2:
		check(peaks[0] < 2.0 and peaks[1] < peaks[0], "cada quique é mais baixo")
		check(absf(peaks[0] - 2.0 * Ball.RESTITUTION * Ball.RESTITUTION) < 0.35, "altura do 1º quique ~ e² h")
	check(b.on_ground(), "depois de 10 s a bola está no chão")
	# rolagem: um passe de 15 m/s para entre 30 e 90 m
	b.position = Vector3(-40, Ball.RADIUS, 0)
	b.kick(Vector3(15, 0, 0))
	_run(b, 20.0)
	var dist := b.position.x + 40.0
	check(dist > 30.0 and dist < 90.0, "passe de 15 m/s rola %.1f m (30..90)" % dist)
	check(b.velocity.length() < 0.05, "a bola para de rolar")
	# trave: bola rasteira na direção da trave volta
	b.position = Vector3(48, Ball.RADIUS, Ball.GOAL_HALF_WIDTH)
	b.velocity = Vector3(20, 0, 0)
	_run(b, 0.5)
	check(b.velocity.x < 0.0, "bola na trave volta")
	# rede: chute no meio do gol fica dentro do gol
	b.position = Vector3(45, 0.5, 0)
	b.velocity = Vector3(30, 0, 0)
	_run(b, 2.0)
	check(b.position.x > Ball.HALF_LENGTH and b.position.x < Ball.HALF_LENGTH + Ball.GOAL_DEPTH,
			"a rede segura a bola (x = %.2f)" % b.position.x)
	# efeito: chute com giro faz curva
	b.position = Vector3(0, 0.2, 0)
	b.kick(Vector3(25, 4, 0), Vector3(0, 10, 0))
	_run(b, 1.0)
	check(absf(b.position.z) > 0.5, "chute com efeito faz curva (z = %.2f)" % b.position.z)
	b.queue_free()


func _team_tests() -> void:
	check(Team.FORMATION.size() == 11, "11 jogadores na formação")
	var gks := 0
	for f in Team.FORMATION:
		if f[1] == "GK":
			gks += 1
		check(absf(f[0].x) <= 1.0 and absf(f[0].y) <= 1.0, "formação dentro do campo")
	check(gks == 1, "um goleiro")
	# simetria: para cada jogador do lado esquerdo há um no direito
	for f in Team.FORMATION:
		var mirrored := false
		for g in Team.FORMATION:
			if absf(g[0].x - f[0].x) < 0.07 and absf(g[0].y + f[0].y) < 0.07:
				mirrored = true
		check(mirrored, "formação simétrica (%s)" % str(f[0]))
