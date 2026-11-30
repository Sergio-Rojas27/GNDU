extends Node

# Helper de menús: resuelve qué mando controla cada evento y traduce
# D-pad/stick a direcciones y A (sur, B en Switch) a confirmación.
# No modifica los controles de combate ni controls_config.json.

const _BOTONES_MANDO := {
	"a": JOY_BUTTON_A,
	"b": JOY_BUTTON_B,
	"x": JOY_BUTTON_X,
	"y": JOY_BUTTON_Y,
	"dpad_up": JOY_BUTTON_DPAD_UP,
	"dpad_down": JOY_BUTTON_DPAD_DOWN,
	"dpad_left": JOY_BUTTON_DPAD_LEFT,
	"dpad_right": JOY_BUTTON_DPAD_RIGHT,
	"left_shoulder": JOY_BUTTON_LEFT_SHOULDER,
	"right_shoulder": JOY_BUTTON_RIGHT_SHOULDER,
	"left_stick": JOY_BUTTON_LEFT_STICK,
	"right_stick": JOY_BUTTON_RIGHT_STICK,
	"start": JOY_BUTTON_START,
	"back": JOY_BUTTON_BACK,
	"guide": JOY_BUTTON_GUIDE,
}

const _EJES_MANDO := {
	"trigger_left": JOY_AXIS_TRIGGER_LEFT,
	"trigger_right": JOY_AXIS_TRIGGER_RIGHT,
}

var _ejes_activos: Dictionary = {}
var _gatillos_activos: Dictionary = {}

func _core() -> Node:
	var arbol := Engine.get_main_loop() as SceneTree
	if arbol == null or arbol.root == null:
		return null
	return arbol.root.get_node_or_null("N2InputCore")

func _config() -> Node:
	var arbol := Engine.get_main_loop() as SceneTree
	if arbol == null or arbol.root == null:
		return null
	return arbol.root.get_node_or_null("N2ControlsConfig")

func jugador_de(evento: InputEvent) -> int:
	if not (evento is InputEventJoypadButton or evento is InputEventJoypadMotion):
		return 0
	var nucleo := _core()
	if nucleo and nucleo.has_method("get_device_info"):
		for pid in [1, 2]:
			var info: Dictionary = nucleo.get_device_info(pid)
			if bool(info.get("pad_connected", false)) and int(info.get("pad_id", -1)) == evento.device:
				return pid
	if evento.device == 0:
		return 1
	if evento.device == 1:
		return 2
	return 0

func direccion_de(evento: InputEvent) -> String:
	if evento is InputEventJoypadButton:
		var boton := evento as InputEventJoypadButton
		if not boton.pressed:
			return ""
		match boton.button_index:
			JOY_BUTTON_DPAD_LEFT:
				return "IZQUIERDA"
			JOY_BUTTON_DPAD_RIGHT:
				return "DERECHA"
			JOY_BUTTON_DPAD_UP:
				return "ARRIBA"
			JOY_BUTTON_DPAD_DOWN:
				return "ABAJO"
		return ""
	if evento is InputEventJoypadMotion:
		var movimiento := evento as InputEventJoypadMotion
		var clave := "%d:%d" % [movimiento.device, movimiento.axis]
		if absf(movimiento.axis_value) < 0.5:
			_ejes_activos.erase(clave)
			return ""
		if _ejes_activos.has(clave):
			return ""
		_ejes_activos[clave] = true
		match movimiento.axis:
			JOY_AXIS_LEFT_X, JOY_AXIS_RIGHT_X:
				return "DERECHA" if movimiento.axis_value > 0.0 else "IZQUIERDA"
			JOY_AXIS_LEFT_Y, JOY_AXIS_RIGHT_Y:
				return "ABAJO" if movimiento.axis_value > 0.0 else "ARRIBA"
	return ""

func es_confirmar(evento: InputEvent) -> bool:
	if not (evento is InputEventJoypadButton):
		return false
	var boton := evento as InputEventJoypadButton
	return boton.pressed and boton.button_index == JOY_BUTTON_A

func es_retroceder(evento: InputEvent) -> bool:
	if not (evento is InputEventJoypadButton or evento is InputEventJoypadMotion):
		return false
	var pid := jugador_de(evento)
	if pid == 0:
		return false
	var cfg := _config()
	var fuentes: Array = []
	if cfg and cfg.has_method("get_bindings"):
		fuentes = cfg.get_bindings(pid, "punch")
	if evento is InputEventJoypadButton:
		var boton := evento as InputEventJoypadButton
		if not boton.pressed or boton.button_index == JOY_BUTTON_A:
			return false
		for fuente in fuentes:
			if fuente is Dictionary and str(fuente.get("type", "")) == "joy_button":
				var nombre := str(fuente.get("button", ""))
				if _BOTONES_MANDO.get(nombre, -1) == boton.button_index:
					return true
		return boton.button_index == JOY_BUTTON_B
	if evento is InputEventJoypadMotion:
		var mov := evento as InputEventJoypadMotion
		var clave := "%d:%d" % [mov.device, mov.axis]
		for fuente in fuentes:
			if fuente is Dictionary and str(fuente.get("type", "")) == "joy_axis":
				var eje_nombre := str(fuente.get("axis", ""))
				if _EJES_MANDO.get(eje_nombre, -1) != mov.axis:
					continue
				var dir := float(fuente.get("direction", 1.0))
				var dz := float(fuente.get("deadzone", 0.4))
				if mov.axis_value * dir < dz:
					_gatillos_activos.erase(clave)
					return false
				if _gatillos_activos.has(clave):
					return false
				_gatillos_activos[clave] = true
				return true
	return false

func sonar_boton() -> void:
	var arbol := Engine.get_main_loop() as SceneTree
	if arbol == null or arbol.root == null:
		return
	var gestor := arbol.root.get_node_or_null("SfxGlobal")
	if gestor and gestor.has_method("reproducir"):
		gestor.reproducir("button")
