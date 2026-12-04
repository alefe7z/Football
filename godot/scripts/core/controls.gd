extends Node
## Teclado e controle: as ações do jogo, criadas ao iniciar (não dependem do
## editor). Teclado: setas/WASD movem, Espaço passa, D chuta, A lança, S passa
## em profundidade, Shift corre, Q troca de jogador. Controle: analógico
## esquerdo, A passa, B chuta, X lança, Y profundidade, RT corre, LB troca.

const KEYS := {
	"move_left": [KEY_LEFT],
	"move_right": [KEY_RIGHT],
	"move_up": [KEY_UP],
	"move_down": [KEY_DOWN],
	"pass": [KEY_SPACE],
	"shoot": [KEY_D],
	"lob": [KEY_A],
	"through": [KEY_S],
	"sprint": [KEY_SHIFT],
	"switch": [KEY_Q],
	"pause": [KEY_ESCAPE, KEY_P],
}
const BUTTONS := {
	"pass": JOY_BUTTON_A,
	"shoot": JOY_BUTTON_B,
	"lob": JOY_BUTTON_X,
	"through": JOY_BUTTON_Y,
	"switch": JOY_BUTTON_LEFT_SHOULDER,
	"pause": JOY_BUTTON_START,
}


func _ready() -> void:
	for action in KEYS:
		_ensure(action)
		for key in KEYS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			InputMap.action_add_event(action, ev)
	for action in BUTTONS:
		_ensure(action)
		var b := InputEventJoypadButton.new()
		b.button_index = BUTTONS[action]
		InputMap.action_add_event(action, b)
	_axis("move_left", JOY_AXIS_LEFT_X, -1.0)
	_axis("move_right", JOY_AXIS_LEFT_X, 1.0)
	_axis("move_up", JOY_AXIS_LEFT_Y, -1.0)
	_axis("move_down", JOY_AXIS_LEFT_Y, 1.0)
	_axis("sprint", JOY_AXIS_TRIGGER_RIGHT, 1.0)


func _ensure(action: String) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)


func _axis(action: String, axis: int, value: float) -> void:
	_ensure(action)
	var ev := InputEventJoypadMotion.new()
	ev.axis = axis
	ev.axis_value = value
	InputMap.action_add_event(action, ev)


## Direção pedida pelo jogador humano, no plano do campo (x = comprimento,
## z = largura; a câmera de TV olha do lado -z para +z).
func move_vector() -> Vector2:
	return Input.get_vector("move_left", "move_right", "move_down", "move_up")
