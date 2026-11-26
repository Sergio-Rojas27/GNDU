extends Node

signal config_reloaded
signal config_error(message: String)

const CONFIG_PATH := "res://controls_config.json"
const AUTO_RELOAD_INTERVAL := 0.5
const ACTIONS := ["left", "right", "up", "down", "jump", "punch", "kick", "block", "grab", "pause"]

# Elementos del mando que la interfaz puede reasignar.
# Los gatillos son ejes analógicos; el resto son botones.
const JOY_BUTTON_ELEMENTS := [
	"a", "b", "x", "y",
	"dpad_up", "dpad_down", "dpad_left", "dpad_right",
	"left_shoulder", "right_shoulder",
	"left_stick", "right_stick",
	"start", "back", "guide",
]
const JOY_AXIS_ELEMENTS := ["trigger_left", "trigger_right"]

var data: Dictionary = {}
var last_error: String = ""
var _auto_reload_timer := 0.0
var _last_config_hash := ""

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if not reload():
		if data.is_empty():
			data = _default_config()
		push_warning("N2ControlsConfig: %s" % last_error)

func _process(delta: float) -> void:
	_auto_reload_timer += delta
	if _auto_reload_timer < AUTO_RELOAD_INTERVAL:
		return
	_auto_reload_timer = 0.0
	var current := _config_hash()
	if current.is_empty() or current == _last_config_hash:
		return
	reload()

func _config_hash() -> String:
	if not FileAccess.file_exists(CONFIG_PATH):
		return ""
	return FileAccess.get_md5(CONFIG_PATH)

func reload() -> bool:
	_last_config_hash = _config_hash()
	last_error = ""
	if not FileAccess.file_exists(CONFIG_PATH):
		_fail("No existe %s" % CONFIG_PATH)
		if data.is_empty():
			data = _default_config()
		return false

	var file := FileAccess.open(CONFIG_PATH, FileAccess.READ)
	if file == null:
		_fail("No se pudo abrir %s" % CONFIG_PATH)
		if data.is_empty():
			data = _default_config()
		return false

	var text := file.get_as_text()
	file.close()

	if text.strip_edges().is_empty():
		_fail("%s esta vacio" % CONFIG_PATH)
		if data.is_empty():
			data = _default_config()
		return false

	var parser := JSON.new()
	var err := parser.parse(text)
	if err != OK:
		_fail("JSON invalido en linea %d: %s" % [parser.get_error_line(), parser.get_error_message()])
		if data.is_empty():
			data = _default_config()
		return false

	if not (parser.data is Dictionary):
		_fail("La raiz del JSON debe ser un objeto")
		if data.is_empty():
			data = _default_config()
		return false

	data = _validate(parser.data)
	config_reloaded.emit()
	return true

func _fail(message: String) -> void:
	last_error = message
	push_warning("N2ControlsConfig: " + message)
	config_error.emit(message)

func _validate(raw: Dictionary) -> Dictionary:
	var out := _default_config()
	out["version"] = int(raw.get("version", 1))
	out["buffer_size_frames"] = clampi(int(raw.get("buffer_size_frames", 30)), 15, 30)
	out["global_cooldown_frames"] = clampi(int(raw.get("global_cooldown_frames", 2)), 0, 30)

	var players = raw.get("players", {})
	if players is Dictionary:
		for pid in ["1", "2"]:
			if not players.has(pid):
				continue
			var p = players[pid]
			if not (p is Dictionary):
				continue
			var dev = p.get("device", {})
			if dev is Dictionary and dev.has("type"):
				var dtype := str(dev.get("type", "keyboard"))
				if dtype in ["keyboard", "joypad", "hybrid"]:
					out["players"][pid]["device"] = dev.duplicate(true)
			var bindings = p.get("bindings", {})
			if bindings is Dictionary:
				for action in ACTIONS:
					var sources = bindings.get(action, [])
					if sources is Array and not sources.is_empty():
						out["players"][pid]["bindings"][action] = sources.duplicate(true)

	var commands = raw.get("commands", [])
	if commands is Array:
		var valid_commands: Array = []
		for cmd in commands:
			if _valid_command(cmd):
				valid_commands.append(cmd.duplicate(true))
		if not valid_commands.is_empty():
			out["commands"] = valid_commands

	return out

func _valid_command(cmd: Variant) -> bool:
	if not (cmd is Dictionary):
		return false
	if not cmd.has("name") or not cmd.has("steps"):
		return false
	if not (cmd["steps"] is Array) or cmd["steps"].is_empty():
		return false
	for step in cmd["steps"]:
		if not (step is Dictionary):
			return false
		if not ACTIONS.has(str(step.get("action", ""))):
			return false
		if not ["press", "hold", "release"].has(str(step.get("mode", "press"))):
			return false
	return true

func get_player(player_id: int) -> Dictionary:
	var key := str(player_id)
	if data.has("players") and data["players"].has(key):
		return data["players"][key]
	return {"device": {"type": "keyboard"}, "bindings": {}}

func get_device(player_id: int) -> Dictionary:
	return get_player(player_id).get("device", {"type": "keyboard"})

func get_bindings(player_id: int, action: String) -> Array:
	var bindings: Dictionary = get_player(player_id).get("bindings", {})
	return bindings.get(action, [])

func get_commands() -> Array:
	return data.get("commands", [])

func get_buffer_size() -> int:
	return int(data.get("buffer_size_frames", 30))

func get_global_cooldown() -> int:
	return int(data.get("global_cooldown_frames", 2))

func get_action_names() -> Array:
	return ACTIONS.duplicate()

func describe_source(source: Dictionary) -> String:
	var stype := str(source.get("type", ""))
	match stype:
		"key":
			return str(source.get("code", "?"))
		"joy_button":
			return str(source.get("button", "?"))
		"joy_axis":
			var axis := str(source.get("axis", "?"))
			var direction := int(source.get("direction", 1))
			return "%s %s" % [axis, "<" if direction < 0 else ">"]
	return "?"

func get_binding_summary(player_id: int) -> String:
	var parts: Array = []
	for action in ACTIONS:
		var labels: Array = []
		for source in get_bindings(player_id, action):
			if source is Dictionary:
				labels.append(describe_source(source))
		parts.append("%s=%s" % [action, "/".join(labels)])
	return "  ".join(parts)

# Devuelve un diccionario elemento_del_mando -> accion. Los elementos sin
# asignar no aparecen. Se usa en la pantalla de configuracion y en Movimientos.
func get_joy_binding_map(player_id: int) -> Dictionary:
	var out := {}
	var bindings: Dictionary = get_player(player_id).get("bindings", {})
	for action in ACTIONS:
		var sources = bindings.get(action, [])
		if not (sources is Array):
			continue
		for source in sources:
			if not (source is Dictionary):
				continue
			var stype := str(source.get("type", ""))
			if stype == "joy_button":
				var element := str(source.get("button", ""))
				if not element.is_empty() and not out.has(element):
					out[element] = action
			elif stype == "joy_axis":
				var axis := str(source.get("axis", ""))
				if axis in JOY_AXIS_ELEMENTS and not out.has(axis):
					out[axis] = action
	return out

# Devuelve la primera tecla configurada para una accion, o KEY_NONE.
func get_key_code(player_id: int, action: String) -> int:
	for source in get_bindings(player_id, action):
		if source is Dictionary and str(source.get("type", "")) == "key":
			var code := OS.find_keycode_from_string(str(source.get("code", "")))
			if code != KEY_NONE:
				return code
	return KEY_NONE

# Asigna (o quita, con action == "") un boton/gatillo del mando a una accion.
# Se conservan las teclas y los ejes del stick. Varios botones pueden compartir
# una misma accion (por ejemplo X e Y para salto).
func set_joy_binding(player_id: int, element: String, action: String, guardar := true) -> bool:
	if not (element in JOY_BUTTON_ELEMENTS or element in JOY_AXIS_ELEMENTS):
		_fail("Elemento de mando desconocido: %s" % element)
		return false
	var pid := str(player_id)
	if not data.has("players") or not (data["players"] is Dictionary) or not data["players"].has(pid):
		_fail("No existe el jugador %s en la configuracion" % pid)
		return false
	var player: Dictionary = data["players"][pid]
	if not (player.get("bindings", {}) is Dictionary):
		player["bindings"] = {}
	var bindings: Dictionary = player["bindings"]

	_remove_element_from_bindings(bindings, element)

	if action != "":
		if not (action in ACTIONS):
			_fail("Accion desconocida: %s" % action)
			return false
		if not bindings.has(action) or not (bindings[action] is Array) or bindings[action].is_empty():
			bindings[action] = _default_action_bindings(player_id, action)
			_remove_element_from_bindings(bindings, element)
		var source := _joy_source_for_element(element)
		var sources: Array = bindings[action]
		if not _has_source(sources, source):
			sources.append(source)
		bindings[action] = sources

	if guardar:
		return save()
	return true

# Restaura solo los bindings de mando de fabrica, sin tocar las teclas ni los
# ejes del stick izquierdo.
func reset_joy_bindings(guardar := true) -> bool:
	var defaults: Dictionary = _default_config()
	for pid in ["1", "2"]:
		if not data.has("players") or not (data["players"] is Dictionary) or not data["players"].has(pid):
			continue
		var player: Dictionary = data["players"][pid]
		if not (player.get("bindings", {}) is Dictionary):
			player["bindings"] = {}
		var bindings: Dictionary = player["bindings"]
		var default_bindings: Dictionary = defaults["players"][pid]["bindings"]
		for action in ACTIONS:
			var current = bindings.get(action, [])
			if not (current is Array):
				current = []
			var kept: Array = []
			for source in current:
				if not (source is Dictionary):
					continue
				if str(source.get("type", "")) == "joy_button":
					continue
				if str(source.get("type", "")) == "joy_axis" and str(source.get("axis", "")) in JOY_AXIS_ELEMENTS:
					continue
				kept.append(source)
			for source in default_bindings.get(action, []):
				if not (source is Dictionary):
					continue
				var stype := str(source.get("type", ""))
				if stype != "joy_button" and stype != "joy_axis":
					continue
				if not _has_source(kept, source):
					kept.append(source.duplicate(true))
			if kept.is_empty():
				kept = default_bindings.get(action, []).duplicate(true)
			bindings[action] = kept
	if guardar:
		return save()
	return true

# Cambia la tecla de una accion. El resto de fuentes (mando) se conserva.
func set_key_binding(player_id: int, action: String, key_code: int, guardar := true) -> bool:
	if key_code == KEY_NONE or not (action in ACTIONS):
		return false
	var pid := str(player_id)
	if not data.has("players") or not (data["players"] is Dictionary) or not data["players"].has(pid):
		_fail("No existe el jugador %s en la configuracion" % pid)
		return false
	var player: Dictionary = data["players"][pid]
	if not (player.get("bindings", {}) is Dictionary):
		player["bindings"] = {}
	var bindings: Dictionary = player["bindings"]
	if not bindings.has(action) or not (bindings[action] is Array) or bindings[action].is_empty():
		bindings[action] = _default_action_bindings(player_id, action)
	var sources: Array = bindings[action]
	var filtered: Array = []
	for source in sources:
		if source is Dictionary and str(source.get("type", "")) == "key":
			continue
		filtered.append(source)
	filtered.append({"type": "key", "code": OS.get_keycode_string(key_code as Key)})
	bindings[action] = filtered
	if guardar:
		return save()
	return true

# Restaura solo las teclas de fabrica, conservando el mapeo del mando.
func reset_key_bindings(guardar := true) -> bool:
	var defaults: Dictionary = _default_config()
	for pid in ["1", "2"]:
		if not data.has("players") or not (data["players"] is Dictionary) or not data["players"].has(pid):
			continue
		var player: Dictionary = data["players"][pid]
		if not (player.get("bindings", {}) is Dictionary):
			player["bindings"] = {}
		var bindings: Dictionary = player["bindings"]
		var default_bindings: Dictionary = defaults["players"][pid]["bindings"]
		for action in ACTIONS:
			var current = bindings.get(action, [])
			if not (current is Array):
				current = []
			var kept: Array = []
			for source in current:
				if source is Dictionary and str(source.get("type", "")) == "key":
					continue
				kept.append(source)
			for source in default_bindings.get(action, []):
				if source is Dictionary and str(source.get("type", "")) == "key":
					kept.append(source.duplicate(true))
			if kept.is_empty():
				kept = default_bindings.get(action, []).duplicate(true)
			bindings[action] = kept
	if guardar:
		return save()
	return true

# Escribe la configuracion validada en controls_config.json y la recarga.
# Al recargar, N2InputCore reconstruye sus bindings y aplica el cambio.
func save() -> bool:
	var file := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
	if file == null:
		_fail("No se pudo escribir %s (error %d)" % [CONFIG_PATH, FileAccess.get_open_error()])
		return false
	file.store_string(JSON.stringify(data, "  ") + "\n")
	file.close()
	return reload()

func _joy_source_for_element(element: String) -> Dictionary:
	if element in JOY_AXIS_ELEMENTS:
		return {"type": "joy_axis", "axis": element, "direction": 1, "deadzone": 0.4}
	return {"type": "joy_button", "button": element}

func _source_matches_element(source: Dictionary, element: String) -> bool:
	var stype := str(source.get("type", ""))
	if stype == "joy_button":
		return str(source.get("button", "")) == element
	if stype == "joy_axis":
		return str(source.get("axis", "")) == element
	return false

func _remove_element_from_bindings(bindings: Dictionary, element: String) -> void:
	for action in ACTIONS:
		var sources = bindings.get(action, [])
		if not (sources is Array):
			continue
		var filtered: Array = []
		for source in sources:
			if source is Dictionary and _source_matches_element(source, element):
				continue
			filtered.append(source)
		bindings[action] = filtered

func _has_source(sources: Array, source: Dictionary) -> bool:
	var stype := str(source.get("type", ""))
	for existing in sources:
		if not (existing is Dictionary):
			continue
		if str(existing.get("type", "")) != stype:
			continue
		match stype:
			"key":
				if str(existing.get("code", "")) == str(source.get("code", "")):
					return true
			"joy_button":
				if str(existing.get("button", "")) == str(source.get("button", "")):
					return true
			"joy_axis":
				var same_axis := str(existing.get("axis", "")) == str(source.get("axis", ""))
				var same_direction := int(existing.get("direction", 1)) == int(source.get("direction", 1))
				if same_axis and same_direction:
					return true
	return false

func _default_action_bindings(player_id: int, action: String) -> Array:
	var defaults: Dictionary = _default_config()
	return defaults["players"][str(player_id)]["bindings"].get(action, []).duplicate(true)

func _default_config() -> Dictionary:
	return {
		"version": 3,
		"buffer_size_frames": 30,
		"global_cooldown_frames": 2,
		"players": {
			"1": {
				"device": {"type": "hybrid", "joypad_index": 0},
				"bindings": {
					"left": [
						{"type": "key", "code": "A"},
						{"type": "joy_button", "button": "dpad_left"},
						{"type": "joy_axis", "axis": "left_x", "direction": -1, "deadzone": 0.25}
					],
					"right": [
						{"type": "key", "code": "D"},
						{"type": "joy_button", "button": "dpad_right"},
						{"type": "joy_axis", "axis": "left_x", "direction": 1, "deadzone": 0.25}
					],
					"up": [
						{"type": "key", "code": "W"},
						{"type": "joy_button", "button": "dpad_up"},
						{"type": "joy_axis", "axis": "left_y", "direction": -1, "deadzone": 0.25}
					],
					"down": [
						{"type": "key", "code": "S"},
						{"type": "joy_button", "button": "dpad_down"},
						{"type": "joy_axis", "axis": "left_y", "direction": 1, "deadzone": 0.25}
					],
					"jump": [
						{"type": "key", "code": "Space"},
						{"type": "joy_button", "button": "x"},
						{"type": "joy_button", "button": "y"}
					],
					"punch": [
						{"type": "key", "code": "H"},
						{"type": "joy_button", "button": "a"}
					],
					"kick": [
						{"type": "key", "code": "J"},
						{"type": "joy_button", "button": "b"}
					],
					"block": [
						{"type": "key", "code": "K"},
						{"type": "joy_button", "button": "right_shoulder"}
					],
					"grab": [
						{"type": "key", "code": "L"},
						{"type": "joy_button", "button": "left_shoulder"}
					],
					"pause": [
						{"type": "key", "code": "Escape"},
						{"type": "joy_button", "button": "start"}
					]
				}
			},
			"2": {
				"device": {"type": "hybrid", "joypad_index": 1},
				"bindings": {
					"left": [
						{"type": "key", "code": "Left"},
						{"type": "joy_button", "button": "dpad_left"},
						{"type": "joy_axis", "axis": "left_x", "direction": -1, "deadzone": 0.25}
					],
					"right": [
						{"type": "key", "code": "Right"},
						{"type": "joy_button", "button": "dpad_right"},
						{"type": "joy_axis", "axis": "left_x", "direction": 1, "deadzone": 0.25}
					],
					"up": [
						{"type": "key", "code": "Up"},
						{"type": "joy_button", "button": "dpad_up"},
						{"type": "joy_axis", "axis": "left_y", "direction": -1, "deadzone": 0.25}
					],
					"down": [
						{"type": "key", "code": "Down"},
						{"type": "joy_button", "button": "dpad_down"},
						{"type": "joy_axis", "axis": "left_y", "direction": 1, "deadzone": 0.25}
					],
					"jump": [
						{"type": "key", "code": "Slash"},
						{"type": "joy_button", "button": "x"},
						{"type": "joy_button", "button": "y"}
					],
					"punch": [
						{"type": "key", "code": "Shift"},
						{"type": "joy_button", "button": "a"}
					],
					"kick": [
						{"type": "key", "code": "Enter"},
						{"type": "joy_button", "button": "b"}
					],
					"block": [
						{"type": "key", "code": "Ctrl"},
						{"type": "joy_button", "button": "right_shoulder"}
					],
					"grab": [
						{"type": "key", "code": "Alt"},
						{"type": "joy_button", "button": "left_shoulder"}
					],
					"pause": [
						{"type": "key", "code": "Backspace"},
						{"type": "joy_button", "button": "start"}
					]
				}
			}
		},
		"commands": _default_commands()
	}

func _default_commands() -> Array:
	return [
		{
			"name": "HADOKEN",
			"priority": 100,
			"window_frames": 24,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "left", "mode": "press", "max_gap": 10},
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "punch", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "SHORYUKEN",
			"priority": 100,
			"window_frames": 32,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "down", "mode": "press", "max_gap": 10},
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "punch", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "ABAJO_ARRIBA",
			"priority": 95,
			"window_frames": 24,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "down", "mode": "press", "max_gap": 10},
				{"action": "up", "mode": "press", "max_gap": 10},
				{"action": "punch", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "DOBLE_PATADA",
			"priority": 95,
			"window_frames": 24,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "down", "mode": "press", "max_gap": 10},
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "kick", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "EMBESTIDA",
			"priority": 98,
			"window_frames": 32,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "down", "mode": "press", "max_gap": 10},
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "kick", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "TATSUMAKI",
			"priority": 95,
			"window_frames": 24,
			"final_window": 2,
			"cooldown": 12,
			"steps": [
				{"action": "left", "mode": "press", "max_gap": 10},
				{"action": "right", "mode": "press", "max_gap": 10},
				{"action": "kick", "mode": "press", "max_gap": 10}
			]
		},
		{
			"name": "DASH_RIGHT",
			"priority": 50,
			"window_frames": 18,
			"final_window": 2,
			"cooldown": 10,
			"steps": [
				{"action": "right", "mode": "press", "max_gap": 9},
				{"action": "right", "mode": "press", "max_gap": 9, "exclusive": true}
			]
		},
		{
			"name": "DASH_LEFT",
			"priority": 50,
			"window_frames": 18,
			"final_window": 2,
			"cooldown": 10,
			"steps": [
				{"action": "left", "mode": "press", "max_gap": 9},
				{"action": "left", "mode": "press", "max_gap": 9, "exclusive": true}
			]
		},
		{
			"name": "COMBO_AAA",
			"priority": 80,
			"window_frames": 30,
			"final_window": 2,
			"cooldown": 18,
			"steps": [
				{"action": "punch", "mode": "press", "max_gap": 12},
				{"action": "punch", "mode": "press", "max_gap": 12},
				{"action": "punch", "mode": "press", "max_gap": 12}
			]
		},
		{
			"name": "COMBO_BBB",
			"priority": 80,
			"window_frames": 30,
			"final_window": 2,
			"cooldown": 18,
			"steps": [
				{"action": "kick", "mode": "press", "max_gap": 12},
				{"action": "kick", "mode": "press", "max_gap": 12},
				{"action": "kick", "mode": "press", "max_gap": 12}
			]
		},
		{
			"name": "COMBO_ABA",
			"priority": 85,
			"window_frames": 30,
			"final_window": 2,
			"cooldown": 18,
			"steps": [
				{"action": "punch", "mode": "press", "max_gap": 12},
				{"action": "kick", "mode": "press", "max_gap": 12},
				{"action": "punch", "mode": "press", "max_gap": 12}
			]
		},
		{
			"name": "COMBO_AAB",
			"priority": 85,
			"window_frames": 30,
			"final_window": 2,
			"cooldown": 18,
			"steps": [
				{"action": "punch", "mode": "press", "max_gap": 12},
				{"action": "punch", "mode": "press", "max_gap": 12},
				{"action": "kick", "mode": "press", "max_gap": 12}
			]
		}
	]
