extends Control

@onready var btn_jugar: TextureButton = $btn_jugar
@onready var btn_config: TextureButton = $btn_jugar/btn_config
@onready var btn_salir: TextureButton = $btn_jugar/btn_config/btn_salir

var botones: Array[TextureButton] = []
var indice_actual: int = 0

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("MENU")
	
	botones = [
		btn_jugar,
		btn_config,
		btn_salir,
	]
	
	for btn in botones:
		btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
		btn.focus_mode = Control.FOCUS_ALL
	
	botones[0].grab_focus.call_deferred()

func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		get_viewport().set_input_as_handled()
		return

	if event is InputEventJoypadButton or event is InputEventJoypadMotion:
		var dir_pad := MenuNavegacion.direccion_de(event)
		var confirma := MenuNavegacion.es_confirmar(event)
		if dir_pad != "" or confirma:
			if MenuNavegacion.jugador_de(event) == 0:
				return
			get_viewport().set_input_as_handled()
			if dir_pad in ["ARRIBA", "IZQUIERDA"]:
				cambiar_foco(-1)
			elif dir_pad in ["ABAJO", "DERECHA"]:
				cambiar_foco(1)
			elif confirma and botones.size() > 0:
				botones[indice_actual].pressed.emit()
			return

	if not (event is InputEventKey and event.pressed and not event.echo):
		return

	# Bloquear flechas y Enter para usar exclusivamente WASD y Espacio
	if event.keycode in [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_ENTER, KEY_KP_ENTER]:
		get_viewport().set_input_as_handled()
		return

	match event.keycode:
		KEY_W, KEY_A:
			get_viewport().set_input_as_handled()
			cambiar_foco(-1)
		KEY_S, KEY_D:
			get_viewport().set_input_as_handled()
			cambiar_foco(1)
		KEY_SPACE:
			get_viewport().set_input_as_handled()
			botones[indice_actual].pressed.emit()
			
func cambiar_foco(direccion: int) -> void:
	indice_actual = wrapi(indice_actual + direccion, 0, botones.size())
	botones[indice_actual].grab_focus()

func _on_btn_jugar_pressed() -> void:
	MenuNavegacion.sonar_boton()
	DatosGlobales.cambiar_estado(
		DatosGlobales.AppState.PANTALLA_CARGA,
		"res://nucleo4_interfaz/scenes/Pantalla_Carga.tscn"
	)

func _on_btn_salir_pressed() -> void:
	MenuNavegacion.sonar_boton()
	get_tree().quit()


func _on_btn_config_pressed() -> void:
	MenuNavegacion.sonar_boton()
	get_tree().change_scene_to_file("res://nucleo4_interfaz/scenes/MenuConfiguracion.tscn")

func _on_btn_personajes_pressed() -> void:
	DatosGlobales.cambiar_estado(
		DatosGlobales.AppState.MENU_SELECCION_PERSONAJES,
		"res://nucleo4_interfaz/scenes/menu_seleccion_personajes.tscn"
	)
