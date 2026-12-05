extends Control

const RUTA_MENU_ANTERIOR: String = "res://nucleo4_interfaz/scenes/menu_seleccion_personajes.tscn"
const RUTA_PANTALLA_VS: String = "res://nucleo4_interfaz/scenes/Pantalla_VS.tscn"

var stage_catalog: Array[Dictionary] = [
	{
		"id": "Escenario_CampoEntrenamiento",
		"name": "Centro de entrenamiento",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_CampoEntrenamiento.jpg"
	},
	{
		"id": "Escenario_Playa",
		"name": "Playa",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_playa.png"
	},
	{
		"id": "Escenario_Uni",
		"name": "Unimar",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_uni.png"
	},
	{
		"id": "Escenario_Ciudad",
		"name": "Ciudad",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_Ciudad.png"
	},
	{
		"id": "Escenario_Espacio",
		"name": "Espacio",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_espacio.png"
	},
	{
		"id": "Escenario_Jungla",
		"name": "Jungla",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_Jungla.png"
	},
	{
		"id": "Escenario_Sakura",
		"name": "Sakura",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_sakura.png"
	},
	{
		"id": "Escenario_Desierto",
		"name": "Desierto",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_desierto.png"
	},
	{
		"id": "Escenario_Navidad",
		"name": "Navidad",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_Navidad.png"
	},
	{
		"id": "escenario_random",
		"name": "Escenario Random",
		"bg_path": "res://assets/Menus/PortadasEscenarios/portada_random.jpg"
	}
]

var pending_stage_id: String = ""
var saliendo_escena: bool = false
var selector_box: Panel
var selector_tween: Tween
var back_label: Label

@onready var background_preview: TextureRect = $TextureRect
@onready var stage_name_label: Label = $MarginContainer/VBoxContainer/PanelContainer/Label
@onready var grid_container: GridContainer = $MarginContainer/VBoxContainer/MarginContainer/GridContainer
@onready var instructions_label: Label = $MarginContainer/VBoxContainer/label_instruccion

func _ready() -> void:
	randomize()
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("MENU")
	crear_label_volver()
	crear_cuadro_selector()
	setup_stage_grid()

func crear_label_volver() -> void:
	back_label = Label.new()
	back_label.top_level = true
	back_label.position = Vector2(24, 20)
	back_label.z_index = 50
	back_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	
	back_label.add_theme_font_size_override("font_size", 18)
	back_label.add_theme_color_override("font_color", Color.WHITE)
	back_label.add_theme_color_override("font_outline_color", Color.BLACK)
	back_label.add_theme_constant_override("outline_size", 4)
	
	add_child(back_label)

func crear_cuadro_selector() -> void:
	selector_box = Panel.new()
	selector_box.top_level = true
	selector_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	selector_box.z_index = 10
	
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0, 0, 0, 0)
	style.border_color = Color(1.0, 1.0, 1.0, 1.0)
	style.set_border_width_all(6)
	style.set_corner_radius_all(6)
	
	selector_box.add_theme_stylebox_override("panel", style)
	add_child(selector_box)

func setup_stage_grid() -> void:
	for child in grid_container.get_children():
		grid_container.remove_child(child)
		child.queue_free()
	
	for i in range(stage_catalog.size()):
		var stage_data: Dictionary = stage_catalog[i]
		var btn := TextureButton.new()
		
		btn.custom_minimum_size = Vector2(250, 150)
		btn.ignore_texture_size = true
		btn.stretch_mode = TextureButton.STRETCH_SCALE
		btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
		btn.focus_mode = Control.FOCUS_ALL
		
		if stage_data["id"] == "escenario_random":
			btn.texture_normal = create_random_icon_texture()
		else:
			btn.texture_normal = load_stage_texture(stage_data["bg_path"])
			
		btn.focus_entered.connect(_on_stage_focused.bind(stage_data, btn))
		btn.pressed.connect(_on_stage_selected.bind(stage_data))
		
		grid_container.add_child(btn)
		
		if i == 0:
			btn.grab_focus.call_deferred()

func _input(event: InputEvent) -> void:
	if saliendo_escena:
		return

	if event is InputEventMouseButton:
		get_viewport().set_input_as_handled()
		return

	if event is InputEventJoypadButton or event is InputEventJoypadMotion:
		if MenuNavegacion.es_retroceder(event):
			get_viewport().set_input_as_handled()
			MenuNavegacion.sonar_boton()
			volver_a_seleccion_personajes()
			return
		var dir_pad := MenuNavegacion.direccion_de(event)
		var confirma := MenuNavegacion.es_confirmar(event)
		if dir_pad != "" or confirma:
			if MenuNavegacion.jugador_de(event) == 0:
				return
			get_viewport().set_input_as_handled()
			var paso := 0
			match dir_pad:
				"IZQUIERDA":
					paso = -1
				"DERECHA":
					paso = 1
				"ARRIBA":
					paso = -grid_container.columns
				"ABAJO":
					paso = grid_container.columns
			if paso != 0:
				_mover_foco(paso)
			elif confirma:
				var foco_pad := get_viewport().gui_get_focus_owner()
				if foco_pad is BaseButton:
					foco_pad.pressed.emit()
			return

	if not (event is InputEventKey and event.pressed and not event.echo):
		return

	# Volver a la selección de personajes con ESC
	if event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		MenuNavegacion.sonar_boton()
		volver_a_seleccion_personajes()
		return

	# Bloquear flechas y Enter
	if event.keycode in [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_ENTER, KEY_KP_ENTER]:
		get_viewport().set_input_as_handled()
		return

	# Confirmar con Espacio
	if event.keycode == KEY_SPACE:
		get_viewport().set_input_as_handled()
		var foco_actual := get_viewport().gui_get_focus_owner()
		if foco_actual is BaseButton:
			foco_actual.pressed.emit()
		return

	# Navegación con WASD
	var direccion := 0
	var columnas := grid_container.columns
	
	match event.keycode:
		KEY_A:
			direccion = -1
		KEY_D:
			direccion = 1
		KEY_W:
			direccion = -columnas
		KEY_S:
			direccion = columnas
		_:
			return

	get_viewport().set_input_as_handled()
	_mover_foco(direccion)

func _mover_foco(paso: int) -> void:
	var total_botones := grid_container.get_child_count()
	if total_botones == 0:
		return
	var foco := get_viewport().gui_get_focus_owner()
	if foco == null or foco.get_parent() != grid_container:
		grid_container.get_child(0).grab_focus()
		return
	var nuevo_indice := foco.get_index() + paso
	if nuevo_indice >= 0 and nuevo_indice < total_botones:
		grid_container.get_child(nuevo_indice).grab_focus()

func volver_a_seleccion_personajes() -> void:
	saliendo_escena = true
	set_process_input(false)
	
	DatosGlobales.escenario_seleccionado_id = ""
	DatosGlobales.escenario_seleccionado_nombre = ""
	
	var fade_rect = ColorRect.new()
	fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade_rect.color = Color(0, 0, 0, 0)
	fade_rect.z_index = 4096
	add_child(fade_rect)
	
	var fade_tween = create_tween()
	fade_tween.tween_property(fade_rect, "color:a", 1.0, 0.25)
	fade_tween.finished.connect(func():
		await get_tree().process_frame
		DatosGlobales.cambiar_estado(
			DatosGlobales.AppState.MENU_SELECCION_PERSONAJES,
			RUTA_MENU_ANTERIOR
		)
	)

func _on_stage_focused(stage_data: Dictionary, btn: TextureButton) -> void:
	pending_stage_id = ""
	if instructions_label:
		instructions_label.text = ""
	stage_name_label.text = stage_data["name"]
	
	if stage_data["id"] == "escenario_random":
		background_preview.texture = create_random_icon_texture()
	else:
		background_preview.texture = load_stage_texture(stage_data["bg_path"])
	
	mover_selector_a_boton.call_deferred(btn)

func mover_selector_a_boton(btn: TextureButton) -> void:
	if not is_instance_valid(btn) or not is_instance_valid(selector_box):
		return
	
	var margen := Vector2(6, 6)
	var destino_pos := btn.global_position - margen
	var destino_tam := btn.size + (margen * 2)
	
	if selector_box.size == Vector2.ZERO:
		selector_box.global_position = destino_pos
		selector_box.size = destino_tam
		return
	
	if selector_tween and selector_tween.is_valid():
		selector_tween.kill()
		
	selector_tween = create_tween().set_parallel(true)
	selector_tween.tween_property(selector_box, "global_position", destino_pos, 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	selector_tween.tween_property(selector_box, "size", destino_tam, 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)

func _on_stage_selected(stage_data: Dictionary) -> void:
	var target_id: String = stage_data["id"]
	
	if pending_stage_id == target_id:
		MenuNavegacion.sonar_boton()
		saliendo_escena = true
		if target_id == "escenario_random":
			var escenario_azar = obtener_escenario_aleatorio()
			DatosGlobales.escenario_seleccionado_id = escenario_azar["id"]
			DatosGlobales.escenario_seleccionado_nombre = escenario_azar["name"]
		else:
			DatosGlobales.escenario_seleccionado_id = stage_data["id"]
			DatosGlobales.escenario_seleccionado_nombre = stage_data["name"]
		
		cambiar_escena()
	else:
		pending_stage_id = target_id
		instructions_label.text = "Presione nuevamente para confirmar"

func obtener_escenario_aleatorio() -> Dictionary:
	var escenarios_validos: Array[Dictionary] = []
	for stage in stage_catalog:
		if stage["id"] != "escenario_random":
			escenarios_validos.append(stage)
	
	if escenarios_validos.size() > 0:
		return escenarios_validos[randi() % escenarios_validos.size()]
	return {"id": "", "name": ""}

func load_stage_texture(path: String) -> Texture2D:
	var cached := DatosGlobales.obtener_textura_precargada(path)
	if cached != null:
		return cached

	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	
	var fallback := GradientTexture2D.new()
	fallback.width = 300
	fallback.height = 180
	var grad := Gradient.new()
	grad.set_color(0, Color(0.2, 0.2, 0.3))
	fallback.gradient = grad
	return fallback

func create_random_icon_texture() -> Texture2D:
	return load_stage_texture(stage_catalog[9]["bg_path"])

func emitir_evento_match_start() -> void:
	var match_data: Dictionary = {
		"event_name": "on_match_start",
		"source_core": "nucleo4_interfaz",
		"frame": 0,
		"data": {
			"player_1_fighter_id": DatosGlobales.p1_fighter_id,
			"player_2_fighter_id": DatosGlobales.p2_fighter_id,
			"stage_id": DatosGlobales.escenario_seleccionado_id,
			"round_time": 99,
			"rounds_to_win": 2
		}
	}
	
	print("\n==============================================")
	print("--- EMITIENDO EVENTO GLOBAL: on_match_start ---")
	print(JSON.stringify(match_data, "\t"))
	print("==============================================\n")
	
	var bus := get_node_or_null("/root/EventBus")
	if bus and bus.has_signal("on_match_start"):
		bus.emit_signal("on_match_start", match_data)

func cambiar_escena() -> void:
	set_process_input(false)
	emitir_evento_match_start()
	
	var fade_rect = ColorRect.new()
	fade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade_rect.color = Color(0, 0, 0, 0)
	fade_rect.z_index = 4096
	add_child(fade_rect)
	
	var fade_tween = create_tween()
	fade_tween.tween_property(fade_rect, "color:a", 1.0, 0.3)
	fade_tween.finished.connect(func():
		await get_tree().process_frame
		DatosGlobales.cambiar_estado(
			DatosGlobales.AppState.PANTALLA_VS,
			RUTA_PANTALLA_VS
		)
	)
