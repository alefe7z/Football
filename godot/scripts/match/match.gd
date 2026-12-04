class_name Match
extends Node3D
## A partida: dois times, bola, regras, controle do jogador humano e IA.

const HALF_LENGTH := 52.5
const HALF_WIDTH := 34.0
const CONTROL_RADIUS := 0.75     # alcance para dominar a bola
const RETAKE_DELAY := 0.3        # quem chutou não domina de novo logo em seguida
const TACKLE_RATE := 1.4         # chance por segundo de desarmar quem está perto

@export var match_minutes := 6.0      # duração real da partida (90 min no relógio)

var ball: Ball
var home: Team
var away: Team
var camera: TvCamera
var state := "kickoff"
var state_timer := 1.5
var clock := 0.0                      # minutos de jogo
var half := 1
var kickoff_team: Team
var human_player: FootballPlayer
var _cooldown := {}                   # jogador -> tempo até poder dominar
var _decision := {}                   # jogador (IA com a bola) -> tempo até decidir
var _throw_taker: FootballPlayer = null  # quem cobra o lateral (passe vira arremesso)
var _hud: Label
var _message: Label
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = 7
	MatchWorld.build(self)
	ball = Ball.new()
	ball.name = "Ball"
	add_child(ball)
	home = Team.new()
	home.name = "Home"
	add_child(home)
	away = Team.new()
	away.name = "Away"
	add_child(away)
	home.setup("Pro Futebol", "PRO", Color(0.97, 0.80, 0.08), Color(0.10, 0.22, 0.62), 1.0, self)
	away.setup("Visitante", "VIS", Color(0.80, 0.08, 0.10), Color(0.96, 0.96, 0.96), -1.0, self)
	home.human = not Capture.autoplay
	camera = TvCamera.new()
	camera.ball = ball
	camera.position = Vector3(0, 22, 64)
	add_child(camera)
	camera.look_at(Vector3.ZERO, Vector3.UP)
	_build_hud()
	kickoff_team = home
	_kickoff()


# --------------------------------------------------------------------------
# fluxo da partida

func _kickoff() -> void:
	state = "kickoff"
	state_timer = 1.2
	ball.position = Vector3(0, Ball.RADIUS, 0)
	ball.velocity = Vector3.ZERO
	ball.spin = Vector3.ZERO
	ball.holder = null
	for t in [home, away]:
		for p in t.players:
			p.position = t.kickoff_spot(p)
			p.velocity = Vector3.ZERO
			p.rotation.y = atan2(t.attack, 0.0)
	# quem dá a saída fica na bola
	var taker: FootballPlayer = kickoff_team.players[9]
	taker.position = Vector3(-kickoff_team.attack * 0.6, 0, 0)
	_give(taker)


func _restart(team: Team, at: Vector3, label: String) -> void:
	state = "restart"
	state_timer = 1.0
	_show(label, 1.2)
	ball.position = Vector3(at.x, Ball.RADIUS, at.z)
	ball.velocity = Vector3.ZERO
	ball.holder = null
	var taker := _nearest(team, ball.position, true)
	taker.position = ball.position - Vector3(signf(at.x) * 0.5 if label != "Lateral" else 0.0, 0,
			signf(at.z) * 0.5 if label == "Lateral" else 0.0)
	taker.velocity = Vector3.ZERO
	_give(taker)
	_throw_taker = taker if label == "Lateral" else null


func _give(p: FootballPlayer) -> void:
	ball.holder = p
	ball.last_touch = p
	_decision[p] = 0.6


func _physics_process(delta: float) -> void:
	state_timer -= delta
	match state:
		"kickoff", "restart":
			_keep_ball_at_feet(delta)
			if state_timer <= 0.0:
				state = "play"
		"play":
			clock += delta * 90.0 / (match_minutes * 60.0)
			_play(delta)
			if clock >= 45.0 * half:
				_end_half()
		"goal":
			_play_ai_only(delta)
			if state_timer <= 0.0:
				_kickoff()
		"halftime":
			if state_timer <= 0.0:
				half = 2
				home.attack = -home.attack
				away.attack = -away.attack
				kickoff_team = away
				_kickoff()
		"fulltime":
			for t in [home, away]:
				for p in t.players:
					p.steer(Vector3.ZERO, delta, 0.0)
	ball.step(delta)
	for t in [home, away]:
		for p in t.players:
			p.with_ball = ball.holder == p
	_update_hud()


func _end_half() -> void:
	if half == 1:
		state = "halftime"
		state_timer = 3.0
		_show("Intervalo", 3.0)
	else:
		state = "fulltime"
		state_timer = 1e9
		_show("Fim de jogo  %s %d x %d %s" % [home.short_name, home.score, away.score, away.short_name], 1e9)
	ball.holder = null
	ball.velocity = Vector3.ZERO


# --------------------------------------------------------------------------
# jogo corrido

func _play(delta: float) -> void:
	for k in _cooldown.keys():
		_cooldown[k] -= delta
	_choose_human()
	_possession(delta)
	_keep_ball_at_feet(delta)
	for t in [home, away]:
		for p in t.players:
			if p == human_player and home.human:
				_human(p, delta)
			else:
				_ai(p, t, delta)
	_rules()


func _play_ai_only(delta: float) -> void:
	for t in [home, away]:
		for p in t.players:
			if p.celebrate_timer > 0.0:
				p.steer(Vector3.ZERO, delta, 0.0)
			else:
				p.steer(t.spot(p, ball.position, false) - p.position, delta, FootballPlayer.RUN_SPEED * 0.5)


func _other(t: Team) -> Team:
	return away if t == home else home


func _team_of(p: FootballPlayer) -> Team:
	return p.team as Team


func _nearest(t: Team, at: Vector3, include_keeper := false) -> FootballPlayer:
	var best: FootballPlayer = null
	var best_d := INF
	for p in t.players:
		if p.role == "GK" and not include_keeper:
			continue
		var d: float = (p.position - at).length()
		if d < best_d:
			best_d = d
			best = p
	return best


func _choose_human() -> void:
	if not home.human:
		human_player = null
		return
	var want := human_player
	if ball.holder and _team_of(ball.holder) == home:
		want = ball.holder
	elif want == null or Input.is_action_just_pressed("switch") \
			or (ball.holder == null and (want.position - ball.position).length() > 8.0):
		want = _nearest(home, ball.position + ball.velocity * 0.3)
	if want != human_player:
		if human_player:
			human_player.set_human(false)
		human_player = want
		human_player.set_human(true)


func _possession(delta: float) -> void:
	var holder := ball.holder as FootballPlayer
	# desarme: adversário colado em quem tem a bola
	if holder:
		var rival := _other(_team_of(holder))
		for p in rival.players:
			var d: float = (p.feet() - ball.position).length()
			var rate: float = TACKLE_RATE * (2.5 if p == human_player and Input.is_action_pressed("shoot") else 1.0)
			if d < 1.0 and _rng.randf() < rate * delta:
				ball.kick(holder.velocity * 0.6 + (p.forward() * 2.5), Vector3.ZERO, p)
				_cooldown[holder] = 0.8
				break
		return
	# bola solta: domina quem está perto e pode
	if ball.position.y > 1.0:
		_keeper_catch()
		return
	var best: FootballPlayer = null
	var best_d := CONTROL_RADIUS
	for t in [home, away]:
		for p in t.players:
			if _cooldown.get(p, 0.0) > 0.0:
				continue
			var d: float = Vector2(p.feet().x - ball.position.x, p.feet().z - ball.position.z).length()
			if d < best_d and ball.velocity.length() < 26.0:
				best_d = d
				best = p
	if best:
		_give(best)
	else:
		_keeper_catch()


func _keeper_catch() -> void:
	for t in [home, away]:
		var gk: FootballPlayer = t.players[0]
		var own_goal_x: float = -t.attack * HALF_LENGTH
		var to_ball: Vector3 = ball.position - gk.position
		var coming: bool = ball.velocity.x * -t.attack > 3.0
		if to_ball.length() < 2.2 and ball.position.y < 2.6 and absf(ball.position.x - own_goal_x) < 18.0 \
				and (coming or ball.velocity.length() < 6.0) and _cooldown.get(gk, 0.0) <= 0.0:
			var high := ball.position.y > 1.6
			var wide := absf(to_ball.z) > 1.2 and ball.velocity.length() > 10.0
			_give(gk)
			gk.play_action("gk_dive" if wide else ("gk_high" if high else "gk_catch"))
			_decision[gk] = 1.4
			return


func _keep_ball_at_feet(delta: float) -> void:
	var holder := ball.holder as FootballPlayer
	if not holder:
		return
	var want := holder.feet() + holder.velocity * 0.08
	want.y = Ball.RADIUS
	if holder.role == "GK" and holder == ball.holder and _team_of(holder).players[0] == holder:
		want = holder.position + holder.forward() * 0.3 + Vector3(0, 1.1, 0)
	ball.position = ball.position.lerp(want, 1.0 - exp(-18.0 * delta))
	ball.velocity = holder.velocity


# --------------------------------------------------------------------------
# jogador humano

func _human(p: FootballPlayer, delta: float) -> void:
	var v := Controls.move_vector()
	var right := camera.global_transform.basis.x
	right.y = 0.0
	right = right.normalized()
	var fwd := -camera.global_transform.basis.z
	fwd.y = 0.0
	fwd = fwd.normalized()
	var wish := right * v.x + fwd * v.y
	var sprint := Input.is_action_pressed("sprint")
	p.steer(wish, delta, FootballPlayer.SPRINT_SPEED if sprint else FootballPlayer.RUN_SPEED)
	if ball.holder != p:
		return
	var aim := wish if wish.length() > 0.2 else p.forward()
	if Input.is_action_just_pressed("pass"):
		_pass(p, aim, false, false)
	elif Input.is_action_just_pressed("through"):
		_pass(p, aim, true, false)
	elif Input.is_action_just_pressed("lob"):
		_pass(p, aim, false, true)
	elif Input.is_action_just_pressed("shoot"):
		_shoot(p, aim.z)


# --------------------------------------------------------------------------
# IA

func _ai(p: FootballPlayer, t: Team, delta: float) -> void:
	var holder := ball.holder as FootballPlayer
	var has_ball := holder != null and _team_of(holder) == t
	if holder == p:
		_ai_with_ball(p, t, delta)
		return
	var target := t.spot(p, ball.position, has_ball)
	var speed := FootballPlayer.RUN_SPEED * 0.8
	if p.role == "GK":
		target = _keeper_spot(t)
		speed = FootballPlayer.RUN_SPEED
	elif not has_ball:
		var chasers := _closest_two(t, ball.position)
		if p == chasers[0]:
			target = ball.position + ball.velocity * 0.25
			speed = FootballPlayer.SPRINT_SPEED * 0.95
		elif p == chasers[1] and holder != null:
			var own_goal := Vector3(-t.attack * HALF_LENGTH, 0, 0)
			target = ball.position.lerp(own_goal, 0.25)
			speed = FootballPlayer.RUN_SPEED
	elif p.role == "FWD":
		target.x += t.attack * 6.0  # atacantes se oferecem à frente
	var to := target - p.position
	if to.length() < 0.6:
		p.steer(Vector3.ZERO, delta, 0.0)
		p.face(ball.position - p.position, delta)
	else:
		p.steer(to, delta, speed if to.length() > 3.0 else speed * 0.5)


func _keeper_spot(t: Team) -> Vector3:
	var gx := -t.attack * HALF_LENGTH
	var goal := Vector3(gx, 0, 0)
	var to_ball := ball.position - goal
	var dist := clampf(to_ball.length() * 0.12, 0.8, 5.0)
	var p := goal + to_ball.normalized() * dist
	p.y = 0.0
	return p


func _closest_two(t: Team, at: Vector3) -> Array:
	var list: Array = []
	for p in t.players:
		if p.role != "GK":
			list.append(p)
	list.sort_custom(func(a, b): return (a.position - at).length() < (b.position - at).length())
	return [list[0], list[1]]


func _ai_with_ball(p: FootballPlayer, t: Team, delta: float) -> void:
	var goal := Vector3(t.attack * HALF_LENGTH, 0, 0)
	var to_goal := goal - p.position
	_decision[p] = _decision.get(p, 0.0) - delta
	if p.role == "GK":
		p.steer(Vector3.ZERO, delta, 0.0)
		if _decision[p] <= 0.0:
			var mate := _best_pass(p, t, Vector3(t.attack, 0, 0), true)
			_pass(p, (mate.position - p.position) if mate else to_goal, false, true)
		return
	var pressure := INF
	for o in _other(t).players:
		pressure = minf(pressure, (o.position - p.position).length())
	if to_goal.length() < 24.0 and absf(p.position.z) < 16.0 and _decision[p] <= 0.0:
		_shoot(p, _rng.randf_range(-1.0, 1.0))
		return
	if (pressure < 3.2 and _decision[p] <= 0.0) or _decision[p] < -2.5:
		var mate := _best_pass(p, t, to_goal.normalized(), false)
		if mate:
			_pass(p, mate.position - p.position, _rng.randf() < 0.3, false)
			return
		_decision[p] = 0.5
	# conduz em direção ao gol, desviando de quem está na frente
	var dir := to_goal.normalized()
	for o in _other(t).players:
		var rel: Vector3 = o.position - p.position
		if rel.length() < 6.0 and rel.normalized().dot(dir) > 0.5:
			dir += Vector3(0, 0, -signf(rel.z) if rel.z != 0.0 else 1.0) * 0.8
	p.steer(dir, delta, FootballPlayer.RUN_SPEED * 0.92)


func _best_pass(p: FootballPlayer, t: Team, aim: Vector3, long: bool) -> FootballPlayer:
	var best: FootballPlayer = null
	var best_score := -INF
	for m in t.players:
		if m == p or m.role == "GK":
			continue
		var rel: Vector3 = m.position - p.position
		var dist: float = rel.length()
		if dist < 6.0 or dist > (55.0 if long else 32.0):
			continue
		var open := INF
		for o in _other(t).players:
			open = minf(open, (o.position - m.position).length())
		var lane: bool = _lane_blocked(p.position, m.position, _other(t))
		var score: float = rel.normalized().dot(aim) * 2.0 + minf(open, 8.0) * 0.4 - dist * 0.03 - (4.0 if lane else 0.0)
		score += m.position.x * t.attack * 0.02
		if score > best_score:
			best_score = score
			best = m
	return best


func _lane_blocked(a: Vector3, b: Vector3, rivals: Team) -> bool:
	var ab := b - a
	for o in rivals.players:
		var t: float = clampf((o.position - a).dot(ab) / ab.length_squared(), 0.0, 1.0)
		if (a + ab * t - o.position).length() < 1.4 and t > 0.1 and t < 0.95:
			return true
	return false


# --------------------------------------------------------------------------
# passes e chutes

func _pass(p: FootballPlayer, aim: Vector3, through: bool, lob: bool) -> void:
	var t := _team_of(p)
	var mate := _best_pass(p, t, aim.normalized(), lob)
	var target := (mate.position + mate.velocity * 0.6) if mate else p.position + aim.normalized() * 15.0
	if through and mate:
		target += Vector3(t.attack * 6.0, 0, 0)
	var flat := target - p.position
	flat.y = 0.0
	var dist := flat.length()
	var v: Vector3
	if lob:
		# lançamento: velocidade para cair perto do alvo (sem arrasto: ~ alcance)
		var angle := deg_to_rad(32.0)
		var speed := sqrt(dist * Ball.GRAVITY / sin(2.0 * angle)) * 1.08
		v = flat.normalized() * speed * cos(angle) + Vector3.UP * speed * sin(angle)
	else:
		v = flat.normalized() * clampf(7.0 + dist * 0.55, 9.0, 24.0)
	p.face(flat, 1.0)
	if p == _throw_taker:
		p.play_action("throw_in", 1.0, 0.13)
	elif lob or dist > 30.0:
		p.play_action("long_pass", 1.0, 0.17)
	elif dist < 12.0:
		p.play_action("pass_short", 1.0, 0.03)
	else:
		p.play_action("pass", 1.0, 0.17)
	_throw_taker = null
	ball.kick(v, Vector3.ZERO, p)
	_cooldown[p] = RETAKE_DELAY


func _shoot(p: FootballPlayer, side: float) -> void:
	var t := _team_of(p)
	var goal_x := t.attack * HALF_LENGTH
	var aim_z := clampf(side, -1.0, 1.0) * 2.9 + _rng.randf_range(-0.8, 0.8)
	var target := Vector3(goal_x, _rng.randf_range(0.3, 2.0), aim_z)
	var dir := (target - p.position).normalized()
	var power := _rng.randf_range(23.0, 29.0)
	var v := dir * power + Vector3.UP * (0.08 * (target - p.position).length())
	p.face(dir, 1.0)
	var running := Vector2(p.velocity.x, p.velocity.z).length() > 5.0
	p.play_action("shot_run" if running else "shot", 1.0, 0.07)
	ball.kick(v, Vector3(0, _rng.randf_range(-25.0, 25.0), 0), p)
	_cooldown[p] = RETAKE_DELAY


# --------------------------------------------------------------------------
# regras: gol, lateral, escanteio, tiro de meta

func _rules() -> void:
	var b := ball.position
	if absf(b.x) > HALF_LENGTH + Ball.RADIUS:
		var side := signf(b.x)
		var scorer := home if home.attack == side else away
		if absf(b.z) < Ball.GOAL_HALF_WIDTH and b.y < Ball.GOAL_HEIGHT:
			_goal(scorer)
			return
		var defender := _other(scorer)
		var last := ball.last_touch as FootballPlayer
		if last and _team_of(last) == defender:
			var cz := signf(b.z) * (HALF_WIDTH - 0.5)
			_restart(scorer, Vector3(side * (HALF_LENGTH - 0.5), 0, cz), "Escanteio")
		else:
			_restart(defender, Vector3(side * (HALF_LENGTH - 5.5), 0, signf(b.z) * 4.0), "Tiro de meta")
		return
	if absf(b.z) > HALF_WIDTH + Ball.RADIUS:
		var last := ball.last_touch as FootballPlayer
		var team := _other(_team_of(last)) if last else home
		_restart(team, Vector3(clampf(b.x, -HALF_LENGTH + 1, HALF_LENGTH - 1), 0, signf(b.z) * (HALF_WIDTH - 0.3)), "Lateral")


func _goal(scorer: Team) -> void:
	scorer.score += 1
	state = "goal"
	state_timer = 3.5
	kickoff_team = _other(scorer)
	ball.holder = null
	var who := ball.last_touch as FootballPlayer
	_show("GOOOL!  %s" % scorer.team_name, 3.0)
	for p in scorer.players:
		p.celebrate_timer = 3.0
	if who and _team_of(who) == scorer:
		who.celebrate_timer = 3.5


# --------------------------------------------------------------------------
# placar

func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var panel := PanelContainer.new()
	panel.position = Vector2(40, 30)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.05, 0.08, 0.16, 0.85)
	style.corner_radius_top_left = 6
	style.corner_radius_top_right = 6
	style.corner_radius_bottom_left = 6
	style.corner_radius_bottom_right = 6
	style.content_margin_left = 18
	style.content_margin_right = 18
	style.content_margin_top = 8
	style.content_margin_bottom = 8
	panel.add_theme_stylebox_override("panel", style)
	_hud = Label.new()
	_hud.add_theme_font_size_override("font_size", 30)
	panel.add_child(_hud)
	layer.add_child(panel)
	_message = Label.new()
	_message.add_theme_font_size_override("font_size", 64)
	_message.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	_message.add_theme_constant_override("outline_size", 12)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_message.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_message.position = Vector2(-600, 140)
	_message.size = Vector2(1200, 90)
	_message.visible = false
	layer.add_child(_message)


func _update_hud() -> void:
	var minutes := int(clock)
	var seconds := int((clock - minutes) * 60.0)
	_hud.text = "%s  %d  x  %d  %s     %02d:%02d" % [home.short_name, home.score, away.score,
			away.short_name, minutes, seconds]


func _show(text: String, seconds: float) -> void:
	_message.text = text
	_message.visible = true
	get_tree().create_timer(seconds).timeout.connect(func(): _message.visible = false)
