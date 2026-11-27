extends Node

# Helper de menús: resuelve qué mando controla cada evento y traduce
# D-pad/stick a direcciones y A (sur, B en Switch) a confirmación.
# No modifica los controles de combate ni controls_config.json.

var _ejes_activos: Dictionary = {}

func _core() -> Node:
	var arbol := Engine.get_main_loop() as SceneTree
	if arbol == null or arbol.root == null:
		return null
	return arbol.root.get_node_or_null("N2InputCore")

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

func sonar_boton() -> void:
	var arbol := Engine.get_main_loop() as SceneTree
	if arbol == null or arbol.root == null:
		return
	var gestor := arbol.root.get_node_or_null("SfxGlobal")
	if gestor and gestor.has_method("reproducir"):
		gestor.reproducir("button")
