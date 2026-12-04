class_name Team
extends Node
## Um time: nome, cores, 11 jogadores numa formação 4-4-2 e o lado que ataca.

const FORMATION := [  # (x: -1 nosso gol .. 1 gol deles, y: -1..1 na largura), papel
	[Vector2(-0.96, 0.0), "GK"],
	[Vector2(-0.70, -0.62), "DEF"], [Vector2(-0.76, -0.22), "DEF"],
	[Vector2(-0.76, 0.22), "DEF"], [Vector2(-0.70, 0.62), "DEF"],
	[Vector2(-0.36, -0.66), "MID"], [Vector2(-0.42, -0.20), "MID"],
	[Vector2(-0.42, 0.20), "MID"], [Vector2(-0.36, 0.66), "MID"],
	[Vector2(-0.10, -0.16), "FWD"], [Vector2(-0.14, 0.18), "FWD"],
]

var team_name := ""
var short_name := ""
var primary := Color.WHITE
var secondary := Color.BLACK
var keeper_primary := Color(0.1, 0.6, 0.2)
var keeper_secondary := Color(0.05, 0.05, 0.05)
var attack := 1.0              # +1 ataca para +x, -1 para -x
var players: Array = []
var score := 0
var human := false


func setup(p_name: String, p_short: String, p_primary: Color, p_secondary: Color,
		p_attack: float, parent: Node3D) -> void:
	team_name = p_name
	short_name = p_short
	primary = p_primary
	secondary = p_secondary
	attack = p_attack
	var skins := [Color(1, 1, 1), Color(0.86, 0.72, 0.62), Color(0.62, 0.45, 0.34), Color(0.42, 0.30, 0.23)]
	for i in FORMATION.size():
		var p := FootballPlayer.new()
		p.name = "%s_%d" % [short_name, i + 1]
		parent.add_child(p)
		var gk: bool = FORMATION[i][1] == "GK"
		p.setup(self, i + 1, FORMATION[i][1], FORMATION[i][0],
				keeper_primary if gk else primary, keeper_secondary if gk else secondary,
				skins[(i * 7 + short_name.length()) % skins.size()])
		players.append(p)


## Posição da formação no campo, puxada na direção da bola (time compacto) e
## mais avançada quando o time tem a bola.
func spot(p: FootballPlayer, ball: Vector3, has_ball: bool) -> Vector3:
	var hl := 52.5
	var hw := 34.0
	var h := p.home
	if p.role == "GK":
		var gx := -attack * (hl - 1.5)
		var z := clampf(ball.z * 0.12, -2.5, 2.5)
		return Vector3(gx, 0.0, z)
	var push := 0.28 if has_ball else 0.05
	var bx := ball.x * attack / hl  # -1..1 na direção do ataque
	var x := clampf(h.x + push + bx * 0.45, -0.9, 0.92)
	var z := clampf(h.y * 0.92 + ball.z / hw * 0.25, -0.95, 0.95)
	return Vector3(x * hl * attack, 0.0, z * hw)


func kickoff_spot(p: FootballPlayer) -> Vector3:
	var x := minf(p.home.x, -0.02)
	return Vector3(x * 52.5 * attack, 0.0, p.home.y * 34.0)
