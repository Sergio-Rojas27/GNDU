extends Control

signal on_match_start

const SCAN_INTERVAL: float = 1.0 # Segundos entre cada escaneo en tiempo real
const COLUMNAS_GRILLA: int = 3
const MAX_FILAS_VISIBLES: int = 5
const ALTO_BOTON: float = 100.0
const SEPARACION_SCROLLBAR: float = 12.0 # Píxeles de separación entre la grilla y la barra de scroll
const RUTA_MENU_ANTERIOR: String = "res://nucleo4_interfaz/scenes/Menu_Principal.tscn"
const RUTA_SELECCION_ESCENARIO: String = "res://nucleo4_interfaz/scenes/menu_seleccion_escenario.tscn"

# Catálogos dinámicos de luchadores
var profesores_catalog: Array[Dictionary] = []
var estudiantes_catalog: Array[Dictionary] = []
var total_fighters: Array[Dictionary] = []

# Registro de carpetas conocidas para detectar cambios en tiempo real
var carpetas_conocidas: PackedStringArray = []
var scan_timer: Timer

# Índices de selección para cada jugador
var p1_index: int = 0
var p2_index: int = 0

# Estado de la selección
var p1_fighter_id: String = ""
var p2_fighter_id: String = ""

var p1_confirmed: bool = false
var p2_confirmed: bool = false

var p1_pending_id: String = ""
var p2_pending_id: String = ""

var saliendo_escena: bool = false

# Referencias directas a los nodos UI de la escena
@onready var main_title_label: Label = $MarginContainer/VBoxContainer/Label
@onready var instructions_label: Label = $MarginContainer/VBoxContainer/MarginContainer/Label

# Jugador 1 (Izquierda)
@onready var p1_preview: TextureRect = $MarginContainer/VBoxContainer/HBoxContainer/Control/TextureRect
@onready var p1_name_label: Label = $MarginContainer/VBoxContainer/HBoxContainer/Control/PanelContainer/Label

# Jugador 2 (Derecha)
@onready var p2_preview: TextureRect = $MarginContainer/VBoxContainer/HBoxContainer/Control2/TextureRect
@onready var p2_name_label: Label = $MarginContainer/VBoxContainer/HBoxContainer/Control2/PanelContainer/Label

# ScrollContainers y Grillas de selección
@onready var profesores_scroll: ScrollContainer = $MarginContainer/VBoxContainer/HBoxContainer/HBoxContainer/VBoxContainer/fondogrilla/ScrollContainer
@onready var profesores_grid: GridContainer = $MarginContainer/VBoxContainer/HBoxContainer/HBoxContainer/VBoxContainer/fondogrilla/ScrollContainer/GridContainer

@onready var estudiantes_scroll: ScrollContainer = $MarginContainer/VBoxContainer/HBoxContainer/HBoxContainer/VBoxContainer2/fondogrilla2/ScrollContainer
@onready var estudiantes_grid: GridContainer = $MarginContainer/VBoxContainer/HBoxContainer/HBoxContainer/VBoxContainer2/fondogrilla2/ScrollContainer/GridContainer

@onready var cursor_p1: TextureRect = $CursorP1

var all_buttons: Array[TextureButton] = []
var back_label: Label

func _ready() -> void:
	randomize()
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("MENU")
	crear_label_volver()
	configurar_scroll_containers()
	
	# Carga inicial forzada
	refrescar_luchadores_si_hubo_cambios(true)

	# Si el jugador volvió desde la selección de escenario, restaurar la posición del cursor
	if not total_fighters.is_empty():
		if DatosGlobales.p1_fighter_id != "":
			p1_index = buscar_indice_por_id(DatosGlobales.p1_fighter_id)
			actualizar_vista_p1()
		if DatosGlobales.p2_fighter_id != "":
			p2_index = buscar_indice_por_id(DatosGlobales.p2_fighter_id)
			actualizar_vista_p2()
	
	# Configurar el temporizador para vigilar carpetas nuevas en ejecución
	iniciar_vigilancia_carpetas()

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

func configurar_scroll_containers() -> void:
	for scroll_info in [
		{"scroll": profesores_scroll, "grid": profesores_grid},
		{"scroll": estudiantes_scroll, "grid": estudiantes_grid}
	]:
		var scroll: ScrollContainer = scroll_info["scroll"]
		var grid: GridContainer = scroll_info["grid"]
		
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
		scroll.clip_contents = true
		
		# Añadir margen izquierdo al carril de la barra de scroll para separarla de los botones
		var v_bar: VScrollBar = scroll.get_v_scroll_bar()
		var scroll_bg := StyleBoxEmpty.new()
		scroll_bg.content_margin_left = SEPARACION_SCROLLBAR
		v_bar.add_theme_stylebox_override("scroll", scroll_bg)
		
		# Calcular ancho y alto exactos incluyendo el espacio de separación de la barra
		var sep_h: int = grid.get_theme_constant("h_separation")
		var sep_v: int = grid.get_theme_constant("v_separation")
		var ancho_scrollbar: float = v_bar.get_minimum_size().x + SEPARACION_SCROLLBAR
		
		var ancho_total: float = (100.0 * COLUMNAS_GRILLA) + (sep_h * (COLUMNAS_GRILLA - 1)) + ancho_scrollbar
		var alto_maximo: float = (ALTO_BOTON * MAX_FILAS_VISIBLES) + (sep_v * (MAX_FILAS_VISIBLES - 1))
		
		scroll.custom_minimum_size = Vector2(ancho_total, alto_maximo)
		scroll.size_flags_vertical = Control.SIZE_SHRINK_BEGIN

func iniciar_vigilancia_carpetas() -> void:
	scan_timer = Timer.new()
	scan_timer.wait_time = SCAN_INTERVAL
	scan_timer.autostart = true
	scan_timer.timeout.connect(_on_scan_timer_timeout)
	add_child(scan_timer)

func _on_scan_timer_timeout() -> void:
	refrescar_luchadores_si_hubo_cambios(false)

func obtener_ruta_real_fighters() -> String:
	if OS.has_feature("editor"):
		if DirAccess.dir_exists_absolute("res://assets/fighters"):
			return "res://assets/fighters"
		elif DirAccess.dir_exists_absolute("res://assets/Fighters"):
			return "res://assets/Fighters"
		else:
			push_error("ERROR CRÍTICO: No existe ni 'res://assets/fighters' ni 'res://assets/Fighters'")
			return ""
	
	var base_exe: String = OS.get_executable_path().get_base_dir()
	if DirAccess.dir_exists_absolute(base_exe.path_join("fighters")):
		return base_exe.path_join("fighters")
	elif DirAccess.dir_exists_absolute(base_exe.path_join("Fighters")):
		return base_exe.path_join("Fighters")
	
	if DirAccess.dir_exists_absolute("res://assets/fighters"):
		return "res://assets/fighters"
	return "res://assets/Fighters"

func obtener_lista_carpetas_actuales(ruta_base: String) -> PackedStringArray:
	var resultado := PackedStringArray()
	if ruta_base == "":
		return resultado
		
	var dir := DirAccess.open(ruta_base)
	if dir == null:
		push_error("No se pudo abrir el directorio: " + ruta_base + " (Código error: " + str(DirAccess.get_open_error()) + ")")
		return resultado
		
	dir.list_dir_begin()
	var folder_name := dir.get_next()
	while folder_name != "":
		if dir.current_is_dir() and not folder_name.begins_with(".") and folder_name.to_lower() != "default":
			resultado.append(folder_name)
		folder_name = dir.get_next()
	dir.list_dir_end()
	
	resultado.sort()
	return resultado

func refrescar_luchadores_si_hubo_cambios(forzar: bool = false) -> void:
	var ruta_base: String = obtener_ruta_real_fighters()
	var carpetas_actuales: PackedStringArray = obtener_lista_carpetas_actuales(ruta_base)
	
	if not forzar and carpetas_actuales == carpetas_conocidas:
		return
	
	var id_actual_p1: String = total_fighters[p1_index]["id"] if not total_fighters.is_empty() and p1_index < total_fighters.size() else ""
	var id_actual_p2: String = total_fighters[p2_index]["id"] if not total_fighters.is_empty() and p2_index < total_fighters.size() else ""
	
	var hubo_cambios_reales: bool = forzar
	
	for i in range(profesores_catalog.size() - 1, -1, -1):
		if not carpetas_actuales.has(profesores_catalog[i]["id"]):
			profesores_catalog.remove_at(i)
			hubo_cambios_reales = true
			
	for i in range(estudiantes_catalog.size() - 1, -1, -1):
		if not carpetas_actuales.has(estudiantes_catalog[i]["id"]):
			estudiantes_catalog.remove_at(i)
			hubo_cambios_reales = true
	
	var carpetas_validadas := PackedStringArray()
	
	for id_luchador in carpetas_actuales:
		if existe_en_catalogo(id_luchador):
			carpetas_validadas.append(id_luchador)
			continue
			
		var folder_path: String = ruta_base.path_join(id_luchador)
		var icon_path: String = folder_path.path_join("portrait.png")
		var preview_path: String = folder_path.path_join("preview.png")
		
		var fighter_entry: Dictionary = {
			"id": id_luchador,
			"name": formatear_nombre(id_luchador),
			"icon_path": icon_path,
			"preview_path": preview_path
		}
		
		if id_luchador.to_lower().begins_with("profesor"):
			profesores_catalog.append(fighter_entry)
		else:
			estudiantes_catalog.append(fighter_entry)
			
		carpetas_validadas.append(id_luchador)
		hubo_cambios_reales = true
	
	carpetas_conocidas = carpetas_validadas
	
	if not hubo_cambios_reales:
		return
		
	profesores_catalog.sort_custom(func(a, b): return a["id"] < b["id"])
	estudiantes_catalog.sort_custom(func(a, b): return a["id"] < b["id"])
	
	total_fighters.clear()
	total_fighters.append_array(profesores_catalog)
	total_fighters.append_array(estudiantes_catalog)
	
	setup_grids()
	
	p1_index = buscar_indice_por_id(id_actual_p1)
	p2_index = buscar_indice_por_id(id_actual_p2)
	
	if not total_fighters.is_empty():
		actualizar_vista_p1()
		actualizar_vista_p2()
		actualizar_instrucciones()

func existe_en_catalogo(id_luchador: String) -> bool:
	for p in profesores_catalog:
		if p["id"] == id_luchador:
			return true
	for e in estudiantes_catalog:
		if e["id"] == id_luchador:
			return true
	return false

func buscar_indice_por_id(fighter_id: String) -> int:
	if fighter_id == "" or total_fighters.is_empty():
		return 0
	for i in range(total_fighters.size()):
		if total_fighters[i]["id"] == fighter_id:
			return i
	return 0

func formatear_nombre(id_raw: String) -> String:
	var limpio = id_raw.to_lower()
	limpio = limpio.replace("profesor_", "").replace("profesora_", "").replace("estudiante_", "")
	return limpio.replace("_", " ").capitalize()

func mover_indice_2d(indice_actual: int, direccion: String) -> int:
	var total: int = all_buttons.size()
	if total == 0:
		return 0

	var n_prof: int = profesores_catalog.size()
	var n_est: int = estudiantes_catalog.size()

	# Si alguna de las dos grillas está vacía, navegar sobre la única grilla disponible
	if n_prof == 0 or n_est == 0:
		match direccion:
			"IZQUIERDA":
				return wrapi(indice_actual - 1, 0, total)
			"DERECHA":
				return wrapi(indice_actual + 1, 0, total)
			"ARRIBA":
				return wrapi(indice_actual - COLUMNAS_GRILLA, 0, total)
			"ABAJO":
				return wrapi(indice_actual + COLUMNAS_GRILLA, 0, total)
		return indice_actual

	var en_profesores: bool = indice_actual < n_prof
	var local_idx: int = indice_actual if en_profesores else (indice_actual - n_prof)
	var tam_actual: int = n_prof if en_profesores else n_est
	var tam_otra: int = n_est if en_profesores else n_prof
	var offset_actual: int = 0 if en_profesores else n_prof
	var offset_otra: int = n_prof if en_profesores else 0

	var fila: int = local_idx / COLUMNAS_GRILLA
	var col: int = local_idx % COLUMNAS_GRILLA
	var total_filas_actual: int = ceili(float(tam_actual) / float(COLUMNAS_GRILLA))
	var total_filas_otra: int = ceili(float(tam_otra) / float(COLUMNAS_GRILLA))

	match direccion:
		"IZQUIERDA":
			if col > 0:
				return offset_actual + fila * COLUMNAS_GRILLA + (col - 1)
			else:
				var fila_dest: int = mini(fila, total_filas_otra - 1)
				var col_dest: int = COLUMNAS_GRILLA - 1
				var local_dest: int = mini(fila_dest * COLUMNAS_GRILLA + col_dest, tam_otra - 1)
				return offset_otra + local_dest
		"DERECHA":
			var es_borde_derecho: bool = (col == COLUMNAS_GRILLA - 1) or (local_idx == tam_actual - 1)
			if not es_borde_derecho:
				return offset_actual + local_idx + 1
			else:
				var fila_dest: int = mini(fila, total_filas_otra - 1)
				var local_dest: int = mini(fila_dest * COLUMNAS_GRILLA, tam_otra - 1)
				return offset_otra + local_dest
		"ARRIBA":
			var fila_dest: int = fila - 1
			if fila_dest < 0:
				fila_dest = total_filas_actual - 1
			var local_dest: int = mini(fila_dest * COLUMNAS_GRILLA + col, tam_actual - 1)
			return offset_actual + local_dest
		"ABAJO":
			var fila_dest: int = fila + 1
			if fila_dest >= total_filas_actual:
				fila_dest = 0
			var local_dest: int = mini(fila_dest * COLUMNAS_GRILLA + col, tam_actual - 1)
			return offset_actual + local_dest

	return indice_actual
	
func setup_grids() -> void:
	for child in profesores_grid.get_children():
		profesores_grid.remove_child(child)
		child.queue_free()
	for child in estudiantes_grid.get_children():
		estudiantes_grid.remove_child(child)
		child.queue_free()
	all_buttons.clear()
		
	for fighter in profesores_catalog:
		var btn := crear_boton_luchador(fighter)
		profesores_grid.add_child(btn)
		all_buttons.append(btn)
		
	for fighter in estudiantes_catalog:
		var btn := crear_boton_luchador(fighter)
		estudiantes_grid.add_child(btn)
		all_buttons.append(btn)

func asegurar_boton_visible_en_scroll(btn: TextureButton) -> void:
	var grid := btn.get_parent()
	if grid == null:
		return
	var scroll := grid.get_parent() as ScrollContainer
	if scroll == null:
		return
	
	# Desplaza el ScrollContainer automáticamente para que el botón seleccionado quede visible
	scroll.ensure_control_visible(btn)

func mover_cursor_p1() -> void:
	if p1_confirmed or all_buttons.is_empty():
		cursor_p1.visible = false
		return

	if p1_index >= 0 and p1_index < all_buttons.size():
		var target_btn: TextureButton = all_buttons[p1_index]
		
		asegurar_boton_visible_en_scroll(target_btn)
		await get_tree().process_frame
		if not is_instance_valid(target_btn):
			return
		cursor_p1.visible = true
		cursor_p1.set_deferred("size", target_btn.size)
			
		var tween := create_tween()
		tween.tween_property(cursor_p1, "global_position", target_btn.global_position, 0.08)\
			.set_trans(Tween.TRANS_QUAD)\
			.set_ease(Tween.EASE_OUT)
	else:
		cursor_p1.visible = false

func mover_cursor_p2() -> void:
	if not has_node("CursorP2"):
		return
	var cursor_p2: TextureRect = $CursorP2

	if p2_confirmed or all_buttons.is_empty():
		cursor_p2.visible = false
		return

	if p2_index >= 0 and p2_index < all_buttons.size():
		var target_btn: TextureButton = all_buttons[p2_index]
		
		asegurar_boton_visible_en_scroll(target_btn)
		await get_tree().process_frame
		if not is_instance_valid(target_btn):
			return
		cursor_p2.visible = true
		cursor_p2.set_deferred("size", target_btn.size)

		var tween := create_tween()
		tween.tween_property(cursor_p2, "global_position", target_btn.global_position, 0.08)\
			.set_trans(Tween.TRANS_QUAD)\
			.set_ease(Tween.EASE_OUT)
	else:
		cursor_p2.visible = false
		
func crear_boton_luchador(fighter_data: Dictionary) -> TextureButton:
	var btn := TextureButton.new()
	btn.custom_minimum_size = Vector2(100, ALTO_BOTON)
	btn.ignore_texture_size = true
	btn.stretch_mode = TextureButton.STRETCH_SCALE
	btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
	btn.focus_mode = Control.FOCUS_NONE
	btn.texture_normal = load_texture_runtime(fighter_data["icon_path"], "portrait.png")
	return btn

func _input(event: InputEvent) -> void:
	if saliendo_escena:
		return
	if event is InputEventJoypadButton or event is InputEventJoypadMotion:
		_manejar_boton_mando(event)

func _manejar_boton_mando(event: InputEvent) -> void:
	var jugador := MenuNavegacion.jugador_de(event)
	if jugador == 0:
		return
	if MenuNavegacion.es_retroceder(event):
		get_viewport().set_input_as_handled()
		MenuNavegacion.sonar_boton()
		volver_a_menu_principal()
		marcar_entrada_manejada()
		return
	if total_fighters.is_empty():
		return
	if jugador == 1 and p1_confirmed or jugador == 2 and p2_confirmed:
		return
	var dir_pad := MenuNavegacion.direccion_de(event)
	if dir_pad != "":
		if jugador == 1:
			p1_index = mover_indice_2d(p1_index, dir_pad)
			p1_pending_id = ""
			actualizar_vista_p1()
		else:
			p2_index = mover_indice_2d(p2_index, dir_pad)
			p2_pending_id = ""
			actualizar_vista_p2()
		actualizar_instrucciones()
		get_viewport().set_input_as_handled()
		marcar_entrada_manejada()
		return
	var es_start: bool = event is InputEventJoypadButton and event.button_index == JOY_BUTTON_START and event.pressed
	if MenuNavegacion.es_confirmar(event) or es_start:
		get_viewport().set_input_as_handled()
		if jugador == 1:
			confirmar_p1()
		else:
			confirmar_p2()
		marcar_entrada_manejada()

func _unhandled_input(event: InputEvent) -> void:
	if saliendo_escena:
		return
	if not (event is InputEventKey) or not event.is_pressed() or event.is_echo():
		return

	var key_event := event as InputEventKey

	# --- VOLVER CON ESC ---
	if key_event.keycode == KEY_ESCAPE:
		marcar_entrada_manejada()
		MenuNavegacion.sonar_boton()
		volver_a_menu_principal()
		return

	if total_fighters.is_empty():
		return

	# --- CONTROLES SIMULTÁNEOS JUGADOR 1 (W/A/S/D + Espacio) ---
	if not p1_confirmed:
		var movio_p1 := false
		if key_event.keycode == KEY_D:
			p1_index = mover_indice_2d(p1_index, "DERECHA")
			movio_p1 = true
		elif key_event.keycode == KEY_A:
			p1_index = mover_indice_2d(p1_index, "IZQUIERDA")
			movio_p1 = true
		elif key_event.keycode == KEY_W:
			p1_index = mover_indice_2d(p1_index, "ARRIBA")
			movio_p1 = true
		elif key_event.keycode == KEY_S:
			p1_index = mover_indice_2d(p1_index, "ABAJO")
			movio_p1 = true
		elif key_event.keycode == KEY_SPACE:
			confirmar_p1()
			marcar_entrada_manejada()

		if movio_p1:
			p1_pending_id = ""
			actualizar_vista_p1()
			actualizar_instrucciones()
			marcar_entrada_manejada()

	# --- CONTROLES SIMULTÁNEOS JUGADOR 2 (Flechas + Enter) ---
	if not p2_confirmed:
		var movio_p2 := false
		if key_event.keycode == KEY_RIGHT:
			p2_index = mover_indice_2d(p2_index, "DERECHA")
			movio_p2 = true
		elif key_event.keycode == KEY_LEFT:
			p2_index = mover_indice_2d(p2_index, "IZQUIERDA")
			movio_p2 = true
		elif key_event.keycode == KEY_UP:
			p2_index = mover_indice_2d(p2_index, "ARRIBA")
			movio_p2 = true
		elif key_event.keycode == KEY_DOWN:
			p2_index = mover_indice_2d(p2_index, "ABAJO")
			movio_p2 = true
		elif key_event.keycode == KEY_ENTER or key_event.keycode == KEY_KP_ENTER:
			confirmar_p2()
			marcar_entrada_manejada()

		if movio_p2:
			p2_pending_id = ""
			actualizar_vista_p2()
			actualizar_instrucciones()
			marcar_entrada_manejada()

func volver_a_menu_principal() -> void:
	saliendo_escena = true
	set_process_unhandled_input(false)
	set_process_input(false)
	if scan_timer:
		scan_timer.stop()
	
	DatosGlobales.p1_fighter_id = ""
	DatosGlobales.p2_fighter_id = ""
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
			DatosGlobales.AppState.MENU_PRINCIPAL,
			RUTA_MENU_ANTERIOR
		)
	)

func marcar_entrada_manejada() -> void:
	if is_inside_tree() and get_viewport():
		get_viewport().set_input_as_handled()

func actualizar_vista_p1() -> void:
	var fighter: Dictionary = total_fighters[p1_index]
	p1_preview.texture = load_texture_runtime(fighter["preview_path"], "preview.png")
	if p1_confirmed:
		p1_name_label.text = "P1: " + fighter["name"] 
	else:
		p1_name_label.text = "P1: " + fighter["name"]
	mover_cursor_p1()

func actualizar_vista_p2() -> void:
	var fighter: Dictionary = total_fighters[p2_index]
	p2_preview.texture = load_texture_runtime(fighter["preview_path"], "preview.png")
	if p2_confirmed:
		p2_name_label.text = "P2: " + fighter["name"] 
	else:
		p2_name_label.text = "P2: " + fighter["name"]
	mover_cursor_p2()

func actualizar_instrucciones() -> void:
	if not p1_confirmed and not p2_confirmed:
		if p1_pending_id == "" and p2_pending_id == "":
			instructions_label.text = ""
	elif p1_confirmed and not p2_confirmed:
		instructions_label.text = "Esperando a P2"
	elif not p1_confirmed and p2_confirmed:
		instructions_label.text = "Esperando a P1"

func confirmar_p1() -> void:
	var current_fighter: Dictionary = total_fighters[p1_index]
	var target_id: String = current_fighter["id"]
	
	if p1_pending_id == target_id:
		MenuNavegacion.sonar_boton()
		if "random" in target_id:
			p1_fighter_id = obtener_random()
		else:
			p1_fighter_id = target_id
			
		p1_confirmed = true
		p1_name_label.text = "P1: " + current_fighter["name"] 
		print("P1 Confirmado: ", p1_fighter_id)
		
		mover_cursor_p1()
		actualizar_instrucciones()
		verificar_inicio_combate()
	else:
		p1_pending_id = target_id
		instructions_label.text = "P1: Presione nuevamente para confirmar a " + current_fighter["name"]

func confirmar_p2() -> void:
	var current_fighter: Dictionary = total_fighters[p2_index]
	var target_id: String = current_fighter["id"]
	
	if p2_pending_id == target_id:
		MenuNavegacion.sonar_boton()
		if "random" in target_id:
			p2_fighter_id = obtener_random()
		else:
			p2_fighter_id = target_id
			
		p2_confirmed = true
		p2_name_label.text = "P2: " + current_fighter["name"]
		print("P2 Confirmado: ", p2_fighter_id)
		
		mover_cursor_p2()
		actualizar_instrucciones()
		verificar_inicio_combate()
	else:
		p2_pending_id = target_id
		instructions_label.text = "P2: Presione nuevamente para confirmar a " + current_fighter["name"]

func verificar_inicio_combate() -> void:
	if p1_confirmed and p2_confirmed:
		saliendo_escena = true
		DatosGlobales.p1_fighter_id = p1_fighter_id
		DatosGlobales.p2_fighter_id = p2_fighter_id
		
		set_process_unhandled_input(false)
		set_process_input(false)
		if scan_timer:
			scan_timer.stop()
			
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
				DatosGlobales.AppState.MENU_SELECCION_ESCENARIO,
				RUTA_SELECCION_ESCENARIO
			)
		)
		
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

func obtener_random() -> String:
	var validos: Array[Dictionary] = []
	for item in total_fighters:
		if not "random" in item["id"]:
			validos.append(item)
	if validos.size() > 0:
		return validos[randi() % validos.size()]["id"]
	return total_fighters[0]["id"] if not total_fighters.is_empty() else ""

func _cargar_imagen_directa(path: String) -> Texture2D:
	var cached := DatosGlobales.obtener_textura_precargada(path)
	if cached != null:
		return cached

	var ruta_fisica: String = ProjectSettings.globalize_path(path) if path.begins_with("res://") else path
	
	if FileAccess.file_exists(ruta_fisica):
		var img := Image.load_from_file(ruta_fisica)
		if img != null and not img.is_empty():
			return ImageTexture.create_from_image(img)
	
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
		
	return null

func load_texture_runtime(path: String, default_filename: String = "portrait.png") -> Texture2D:
	var tex: Texture2D = _cargar_imagen_directa(path)
	if tex != null:
		return tex
		
	var ruta_base: String = obtener_ruta_real_fighters()
	if ruta_base != "":
		var default_folder: String = ruta_base.path_join("default")
		
		var default_tex: Texture2D = _cargar_imagen_directa(default_folder.path_join(default_filename))
		if default_tex != null:
			return default_tex
			
		if default_filename != "default.png":
			var default_portrait: Texture2D = _cargar_imagen_directa(default_folder.path_join("default.png"))
			if default_portrait != null:
				return default_portrait
	
	var fallback := GradientTexture2D.new()
	fallback.width = 120
	fallback.height = 120
	var grad := Gradient.new()
	grad.set_color(0, Color(0.15, 0.2, 0.3))
	fallback.gradient = grad
	return fallback
