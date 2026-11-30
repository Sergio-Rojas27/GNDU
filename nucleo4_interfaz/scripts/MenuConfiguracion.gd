extends Control

const ESCENA_MENU_PRINCIPAL := "res://nucleo4_interfaz/scenes/Menu_Principal.tscn"
const RUTA_GUARDADO := "user://configuracion.cfg"

# Recursos pixel art del proyecto (si alguno no existe se usan cajas planas cuadradas)
const RUTA_FUENTE := "res://assets/General/VCR_OSD_MONO_1.001.ttf"
const RUTA_BOTON := "res://assets/General/boton.png"
const RUTA_BOTON_HOVER := "res://assets/General/botonHover.png"
const RUTA_BOTON_PRESSED := "res://assets/General/botonPressed.png"
const RUTA_PANEL := "res://assets/General/Cuadrado.png"

const MandoXboxScript = preload("res://nucleo4_interfaz/scripts/mando_xbox.gd")

const NOMBRES_TAB := ["AUDIO", "TECLADO", "MANDO"]
const NOMBRES_ACCION := {
	"": "Sin acción",
	"left": "Izquierda",
	"right": "Derecha",
	"up": "Arriba",
	"down": "Abajo",
	"jump": "Salto",
	"punch": "Puño",
	"kick": "Patada",
	"block": "Bloqueo",
	"grab": "Agarre",
	"pause": "Pausa",
}
const ACCIONES_MANDO := ["", "left", "right", "up", "down", "jump", "punch", "kick", "block", "grab", "pause"]

# accion: [nombre visible, tecla principal (reasignable), tecla extra fija (KEY_NONE = ninguna)]
const CONTROLES_DEFECTO := {
	"p1_left": ["Izquierda", KEY_A, KEY_NONE],
	"p1_right": ["Derecha", KEY_D, KEY_NONE],
	"p1_up": ["Arriba", KEY_W, KEY_NONE],
	"p1_down": ["Abajo", KEY_S, KEY_NONE],
	"p1_jump": ["Salto", KEY_SPACE, KEY_NONE],
	"p1_punch": ["Puño", KEY_H, KEY_NONE],
	"p1_kick": ["Patada", KEY_J, KEY_NONE],
	"p1_block": ["Bloqueo", KEY_K, KEY_NONE],
	"p1_grab": ["Agarre", KEY_L, KEY_NONE],
	"p2_left": ["Izquierda", KEY_LEFT, KEY_NONE],
	"p2_right": ["Derecha", KEY_RIGHT, KEY_NONE],
	"p2_up": ["Arriba", KEY_UP, KEY_NONE],
	"p2_down": ["Abajo", KEY_DOWN, KEY_NONE],
	"p2_jump": ["Salto", KEY_SLASH, KEY_NONE],
	"p2_punch": ["Puño", KEY_SHIFT, KEY_NONE],
	"p2_kick": ["Patada", KEY_ENTER, KEY_NONE],
	"p2_block": ["Bloqueo", KEY_CTRL, KEY_NONE],
	"p2_grab": ["Agarre", KEY_ALT, KEY_NONE],
}

const ACCION_A_N2 := {
	"p1_left": [1, "left", "p1_izquierda"],
	"p1_right": [1, "right", "p1_derecha"],
	"p1_up": [1, "up", "p1_arriba"],
	"p1_down": [1, "down", "p1_agachar"],
	"p1_jump": [1, "jump", "p1_salto"],
	"p1_punch": [1, "punch", "p1_puno"],
	"p1_kick": [1, "kick", "p1_patada"],
	"p1_block": [1, "block", "p1_bloquear"],
	"p1_grab": [1, "grab", "p1_agarre"],
	"p2_left": [2, "left", "p2_izquierda"],
	"p2_right": [2, "right", "p2_derecha"],
	"p2_up": [2, "up", "p2_arriba"],
	"p2_down": [2, "down", "p2_agachar"],
	"p2_jump": [2, "jump", "p2_salto"],
	"p2_punch": [2, "punch", "p2_puno"],
	"p2_kick": [2, "kick", "p2_patada"],
	"p2_block": [2, "block", "p2_bloquear"],
	"p2_grab": [2, "grab", "p2_agarre"],
}

const RESOLUCION := Vector2(1920, 1080)
const COL_FONDO := Color("#0b0f1a")
const COL_TEXTO := Color("#ffffff")
const COL_ACENTO := Color("#f1c40f")
const COL_BORDE := Color("#55607a")
const COL_CAJA := Color("#1d2638")
const COL_PANEL := Color("#2b3652")
const COL_SUAVE := Color("#9aa7c4")
const PASO_VOLUMEN := 0.05

var lienzo: Control
var accion_esperando := ""
var cargando := false
var teclas := {} # accion -> tecla principal actual
var botones_teclas := {}
var sliders_audio := {}
var etiquetas_porcentaje := {}

var botones_tab: Array = []
var paginas: Array = []
var tab_actual := 0
var btn_reset: Button
var btn_volver: Button

# Navegación con teclado: filas[fila][columna] = control enfocable
var filas: Array = []
var fila_i := 0
var col_i := 0

# --- Página MANDO ---
var jugador_mando_activo := 1
var foco_mando_elemento := ""
var paneles_mando := {1: null, 2: null}
var mandos_visuales := {1: null, 2: null}
var etiquetas_dispositivo := {1: null, 2: null}
var etiquetas_jugador_mando := {1: null, 2: null}
var botones_mando := {1: {}, 2: {}}
var lista_mando := {1: [], 2: []}
var acciones_mando := {1: {}, 2: {}}

# --- Selector de acción (overlay) ---
var picker: Control
var picker_titulo: Label
var picker_botones: Array = []
var picker_indice := 0
var picker_abierto := false
var picker_jugador := 1
var picker_elemento := ""
var picker_estilos: Array = []

var etiqueta_ayuda: Label
var etiqueta_estado: Label

func _sfx(id: String) -> void:
	var gestor = get_node_or_null("/root/SfxGlobal")
	if gestor and gestor.has_method("reproducir"):
		gestor.reproducir(id)

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("MENU")
		
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT) # 1920x1080
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST        # pixel art nítido
	_inicializar_acciones()
	_aplicar_estilo_visual()
	_construir_interfaz()
	_cargar_datos()
	_mostrar_tab(0)
	var n2_core := get_node_or_null("/root/N2InputCore")
	if n2_core != null and n2_core.has_signal("devices_changed"):
		n2_core.devices_changed.connect(_on_devices_changed)
	_enfocar.call_deferred()

func _on_devices_changed() -> void:
	_actualizar_etiquetas_dispositivo()
	_actualizar_textos_mando()

# ---------------------------------------------------------------- Acciones

func _inicializar_acciones() -> void:
	for accion in CONTROLES_DEFECTO:
		teclas[accion] = int(CONTROLES_DEFECTO[accion][1])
		if not InputMap.has_action(accion):
			InputMap.add_action(accion)

# Aplica la tecla al InputMap local (acciones p1_* y nombres del N3).
func _aplicar_tecla_inputmap(accion: String, codigo: int) -> void:
	for viejo in InputMap.action_get_events(accion):
		if viejo is InputEventKey:
			InputMap.action_erase_event(accion, viejo)
	var principal := InputEventKey.new()
	principal.physical_keycode = codigo as Key
	InputMap.action_add_event(accion, principal)
	var extra: int = int(CONTROLES_DEFECTO[accion][2])
	if extra != KEY_NONE:
		var ev_extra := InputEventKey.new()
		ev_extra.physical_keycode = extra as Key
		InputMap.action_add_event(accion, ev_extra)

	if ACCION_A_N2.has(accion):
		var meta: Array = ACCION_A_N2[accion]
		var imap_act: String = str(meta[2])
		if InputMap.has_action(imap_act):
			for viejo in InputMap.action_get_events(imap_act):
				if viejo is InputEventKey:
					InputMap.action_erase_event(imap_act, viejo)
			var ev_n3 := InputEventKey.new()
			ev_n3.physical_keycode = codigo as Key
			InputMap.action_add_event(imap_act, ev_n3)

# Cambia solo las teclas de teclado de la acción (no toca los botones de mando)
func _asignar_tecla(accion: String, codigo: int) -> void:
	_aplicar_tecla_inputmap(accion, codigo)
	if ACCION_A_N2.has(accion):
		var meta: Array = ACCION_A_N2[accion]
		var pid: int = int(meta[0])
		var n2_act: String = str(meta[1])
		var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
		if n2_cfg != null and n2_cfg.has_method("set_key_binding"):
			n2_cfg.set_key_binding(pid, n2_act, codigo)

func _reasignar(accion: String, codigo: int) -> void:
	if codigo == KEY_NONE:
		return
	# Si otra acción del mismo jugador ya usa esa tecla, se intercambian
	var prefijo := accion.substr(0, 3)
	for otra in CONTROLES_DEFECTO:
		if otra != accion and otra.begins_with(prefijo) and teclas[otra] == codigo:
			teclas[otra] = teclas[accion]
			_asignar_tecla(otra, teclas[otra])
	teclas[accion] = codigo
	_asignar_tecla(accion, codigo)

func _nombre_tecla(codigo: int) -> String:
	match codigo:
		KEY_SPACE: return "Espacio"
		KEY_UP: return "Flecha arr."
		KEY_DOWN: return "Flecha aba."
		KEY_LEFT: return "Flecha izq."
		KEY_RIGHT: return "Flecha der."
		KEY_SLASH: return "/"
		KEY_ENTER, KEY_KP_ENTER: return "Enter"
		KEY_SHIFT: return "Shift"
		KEY_CTRL: return "Ctrl"
		KEY_ALT: return "Alt"
		KEY_NONE: return "Sin tecla"
	return OS.get_keycode_string(codigo as Key)

func _texto_tecla(accion: String) -> String:
	var texto := _nombre_tecla(teclas[accion])
	var extra: int = int(CONTROLES_DEFECTO[accion][2])
	if extra != KEY_NONE:
		texto += " / " + _nombre_tecla(extra)
	return texto

# ---------------------------------------------------------------- Estilo pixel art

func _caja_plana(bg: Color, borde: Color) -> StyleBoxFlat:
	var e := StyleBoxFlat.new()
	e.bg_color = bg
	e.border_color = borde
	e.set_border_width_all(4)
	e.set_corner_radius_all(0)
	e.anti_aliasing = false
	return e

func _caja_textura(ruta: String, bg: Color, borde: Color) -> StyleBox:
	if ResourceLoader.exists(ruta):
		var e := StyleBoxTexture.new()
		e.texture = load(ruta)
		return e
	return _caja_plana(bg, borde)

func _textura_color(ancho: int, alto: int, color: Color) -> ImageTexture:
	var img := Image.create(ancho, alto, false, Image.FORMAT_RGBA8)
	img.fill(color)
	return ImageTexture.create_from_image(img)

func _aplicar_estilo_visual() -> void:
	var tema := Theme.new()
	if ResourceLoader.exists(RUTA_FUENTE):
		tema.default_font = load(RUTA_FUENTE)
	tema.default_font_size = 28

	# Botones (mismas texturas que el menú de pausa)
	var normal := _caja_textura(RUTA_BOTON, COL_CAJA, COL_BORDE)
	var hover := _caja_textura(RUTA_BOTON_HOVER, COL_BORDE, COL_ACENTO)
	var presionado := _caja_textura(RUTA_BOTON_PRESSED, COL_BORDE, COL_ACENTO)
	tema.set_stylebox("normal", "Button", normal)
	tema.set_stylebox("hover", "Button", hover)
	tema.set_stylebox("pressed", "Button", presionado)
	tema.set_stylebox("focus", "Button", hover)
	tema.set_color("font_color", "Button", COL_TEXTO)
	tema.set_color("font_hover_color", "Button", COL_ACENTO)
	tema.set_color("font_focus_color", "Button", COL_ACENTO)
	tema.set_color("font_pressed_color", "Button", COL_ACENTO)
	tema.set_color("font_color", "Label", COL_TEXTO)

	# Panel
	# El marco Cuadrado.png es blanco: se tiñe de azul oscuro para que el texto blanco se lea
	var panel := _caja_textura(RUTA_PANEL, COL_CAJA, COL_ACENTO)
	if panel is StyleBoxTexture:
		panel.modulate_color = COL_PANEL
	panel.content_margin_left = 64
	panel.content_margin_right = 64
	panel.content_margin_top = 36
	panel.content_margin_bottom = 36
	tema.set_stylebox("panel", "PanelContainer", panel)

	# Sliders cuadrados
	var pista := _caja_plana(COL_CAJA, COL_BORDE)
	pista.set_content_margin_all(6)
	var relleno := _caja_plana(COL_ACENTO, COL_ACENTO)
	relleno.set_content_margin_all(6)
	var foco := _caja_plana(Color(0, 0, 0, 0), COL_ACENTO)
	foco.draw_center = false
	tema.set_stylebox("slider", "HSlider", pista)
	tema.set_stylebox("grabber_area", "HSlider", relleno)
	tema.set_stylebox("grabber_area_highlight", "HSlider", relleno)
	tema.set_stylebox("focus", "HSlider", foco)
	tema.set_icon("grabber", "HSlider", _textura_color(20, 44, COL_TEXTO))
	tema.set_icon("grabber_highlight", "HSlider", _textura_color(20, 44, COL_ACENTO))
	tema.set_icon("grabber_disabled", "HSlider", _textura_color(20, 44, COL_BORDE))

	self.theme = tema

# ---------------------------------------------------------------- Interfaz

func _crear_boton(texto: String, tam: Vector2) -> Button:
	var b := Button.new()
	b.text = texto
	b.custom_minimum_size = tam
	b.focus_mode = Control.FOCUS_ALL
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE # solo teclado
	return b

func _crear_etiqueta(texto: String, tam: Vector2 = Vector2.ZERO, color: Color = COL_TEXTO, fuente: int = 26) -> Label:
	var l := Label.new()
	l.text = texto
	l.custom_minimum_size = tam
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_color_override("font_color", color)
	l.add_theme_font_size_override("font_size", fuente)
	return l

func _ajustar_escala() -> void:
	var vp := get_viewport_rect().size
	var esc := minf(vp.x / RESOLUCION.x, vp.y / RESOLUCION.y)
	lienzo.scale = Vector2(esc, esc)
	lienzo.position = (vp - RESOLUCION * esc) / 2.0

func _construir_interfaz() -> void:
	var fondo := ColorRect.new()
	fondo.color = COL_FONDO
	fondo.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fondo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fondo)

	# Lienzo de diseño fijo 1920x1080: se escala para caber en cualquier tamaño de ventana
	lienzo = Control.new()
	lienzo.size = RESOLUCION
	lienzo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(lienzo)
	get_viewport().size_changed.connect(_ajustar_escala)

	var centro := CenterContainer.new()
	centro.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	centro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	lienzo.add_child(centro)

	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 22)
	caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
	centro.add_child(caja)

	var titulo := _crear_etiqueta("CONFIGURACIÓN")
	titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	titulo.add_theme_font_size_override("font_size", 64)
	titulo.add_theme_color_override("font_color", COL_ACENTO)
	caja.add_child(titulo)

	# --- Pestañas (botones) ---
	var fila_tabs := HBoxContainer.new()
	fila_tabs.alignment = BoxContainer.ALIGNMENT_CENTER
	fila_tabs.add_theme_constant_override("separation", 30)
	caja.add_child(fila_tabs)
	for nombre in NOMBRES_TAB:
		var bt := _crear_boton(nombre, Vector2(320, 72))
		botones_tab.append(bt)
		fila_tabs.add_child(bt)

	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(1440, 680)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caja.add_child(panel)

	# --- Página AUDIO ---
	var tab_audio := VBoxContainer.new()
	tab_audio.alignment = BoxContainer.ALIGNMENT_CENTER
	tab_audio.add_theme_constant_override("separation", 56)
	panel.add_child(tab_audio)
	paginas.append(tab_audio)

	for item in [["Master", "Volumen general"], ["Music", "Música"], ["SFX", "Efectos (SFX)"]]:
		var bus: String = item[0]
		var fila := HBoxContainer.new()
		fila.alignment = BoxContainer.ALIGNMENT_CENTER
		fila.add_theme_constant_override("separation", 32)

		var lbl_nombre := _crear_etiqueta(item[1], Vector2(360, 0))
		var slider := HSlider.new()
		slider.min_value = 0.0
		slider.max_value = 1.0
		slider.step = 0.01
		slider.value = _volumen_actual(bus)
		slider.custom_minimum_size = Vector2(560, 44)
		slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		slider.focus_mode = Control.FOCUS_ALL
		slider.mouse_filter = Control.MOUSE_FILTER_STOP

		var pct := _crear_etiqueta("%d%%" % roundi(slider.value * 100.0), Vector2(120, 0))
		slider.value_changed.connect(func(val: float):
			_cambiar_volumen(bus, val)
			pct.text = "%d%%" % roundi(val * 100.0)
			_guardar_datos()
		)
		slider.focus_entered.connect(func():
			lbl_nombre.add_theme_color_override("font_color", COL_ACENTO)
			pct.add_theme_color_override("font_color", COL_ACENTO)
			for r in range(filas.size()):
				if filas[r].size() > 0 and filas[r][0] == slider:
					fila_i = r
					col_i = 0
					break
		)
		slider.focus_exited.connect(func():
			lbl_nombre.add_theme_color_override("font_color", COL_TEXTO)
			pct.add_theme_color_override("font_color", COL_TEXTO)
		)
		sliders_audio[bus] = slider
		etiquetas_porcentaje[bus] = pct

		fila.add_child(lbl_nombre)
		fila.add_child(slider)
		fila.add_child(pct)
		tab_audio.add_child(fila)

	# --- Página TECLADO ---
	var tab_teclado := HBoxContainer.new()
	tab_teclado.alignment = BoxContainer.ALIGNMENT_CENTER
	tab_teclado.add_theme_constant_override("separation", 80)
	panel.add_child(tab_teclado)
	paginas.append(tab_teclado)

	for prefijo in ["p1", "p2"]:
		var col := VBoxContainer.new()
		col.add_theme_constant_override("separation", 14)

		var sub := _crear_etiqueta("JUGADOR " + prefijo.substr(1))
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sub.add_theme_color_override("font_color", COL_ACENTO)
		sub.add_theme_font_size_override("font_size", 34)
		col.add_child(sub)

		var grid := GridContainer.new()
		grid.columns = 2
		grid.add_theme_constant_override("h_separation", 24)
		grid.add_theme_constant_override("v_separation", 6)

		for accion in CONTROLES_DEFECTO:
			if not accion.begins_with(prefijo):
				continue
			grid.add_child(_crear_etiqueta(CONTROLES_DEFECTO[accion][0], Vector2(250, 44)))

			var btn := _crear_boton(_texto_tecla(accion), Vector2(290, 44))
			btn.pressed.connect(func():
				_actualizar_botones_teclas()
				accion_esperando = accion
				btn.text = "Pulsa tecla..."
			)
			botones_teclas[accion] = btn
			grid.add_child(btn)
		col.add_child(grid)
		tab_teclado.add_child(col)

	# --- Página MANDO ---
	var tab_mando := HBoxContainer.new()
	tab_mando.alignment = BoxContainer.ALIGNMENT_CENTER
	tab_mando.add_theme_constant_override("separation", 20)
	panel.add_child(tab_mando)
	paginas.append(tab_mando)
	for pid in [1, 2]:
		tab_mando.add_child(_crear_panel_mando(pid))

	# --- Botones inferiores ---
	var fila_botones := HBoxContainer.new()
	fila_botones.alignment = BoxContainer.ALIGNMENT_CENTER
	fila_botones.add_theme_constant_override("separation", 40)
	caja.add_child(fila_botones)

	btn_reset = _crear_boton("RESTABLECER", Vector2(460, 76))
	btn_reset.pressed.connect(_restablecer_controles)
	fila_botones.add_child(btn_reset)

	btn_volver = _crear_boton("VOLVER", Vector2(320, 76))
	btn_volver.pressed.connect(_volver_al_menu)
	fila_botones.add_child(btn_volver)

	etiqueta_estado = _crear_etiqueta("", Vector2.ZERO, COL_SUAVE, 22)
	etiqueta_estado.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caja.add_child(etiqueta_estado)

	etiqueta_ayuda = _crear_etiqueta("W/A/S/D o flechas: mover   ENTER/ESPACIO: elegir   ESC: volver")
	etiqueta_ayuda.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	etiqueta_ayuda.add_theme_font_size_override("font_size", 22)
	etiqueta_ayuda.add_theme_color_override("font_color", COL_SUAVE)
	caja.add_child(etiqueta_ayuda)

	_construir_picker()
	_ajustar_escala()

# ---------------------------------------------------------------- Página MANDO

func _crear_panel_mando(pid: int) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(620, 0)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	paneles_mando[pid] = panel

	var caja_panel := VBoxContainer.new()
	caja_panel.add_theme_constant_override("separation", 6)
	panel.add_child(caja_panel)

	var cabecera := HBoxContainer.new()
	cabecera.alignment = BoxContainer.ALIGNMENT_CENTER
	cabecera.add_theme_constant_override("separation", 12)
	caja_panel.add_child(cabecera)

	var lbl_jugador := _crear_etiqueta("JUGADOR %d" % pid)
	lbl_jugador.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl_jugador.add_theme_color_override("font_color", COL_ACENTO)
	lbl_jugador.add_theme_font_size_override("font_size", 30)
	etiquetas_jugador_mando[pid] = lbl_jugador
	cabecera.add_child(lbl_jugador)

	var lbl_dispositivo := _crear_etiqueta("", Vector2.ZERO, COL_SUAVE, 18)
	lbl_dispositivo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	etiquetas_dispositivo[pid] = lbl_dispositivo
	cabecera.add_child(lbl_dispositivo)

	var mando := MandoXboxScript.new()
	mandos_visuales[pid] = mando
	caja_panel.add_child(mando)

	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 4)
	caja_panel.add_child(grid)

	for elemento in MandoXboxScript.ELEMENTOS:
		var btn := _crear_boton("", Vector2(286, 30))
		btn.add_theme_font_size_override("font_size", 18)
		btn.clip_text = true
		btn.focus_mode = Control.FOCUS_ALL
		btn.pressed.connect(_abrir_picker.bind(pid, elemento))
		btn.focus_entered.connect(_on_foco_mando.bind(pid, elemento))
		botones_mando[pid][elemento] = btn
		lista_mando[pid].append(btn)
		grid.add_child(btn)

	panel.add_theme_stylebox_override("panel", _estilo_panel_mando(pid == jugador_mando_activo))
	return panel

func _estilo_panel_mando(activo: bool) -> StyleBoxFlat:
	var e := StyleBoxFlat.new()
	e.bg_color = COL_CAJA
	e.border_color = COL_ACENTO if activo else COL_BORDE
	e.set_border_width_all(4)
	e.set_corner_radius_all(0)
	e.set_content_margin_all(14)
	e.anti_aliasing = false
	return e

func _construir_picker() -> void:
	picker = Control.new()
	picker.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	picker.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picker.visible = false
	lienzo.add_child(picker)

	var fondo := ColorRect.new()
	fondo.color = Color(0, 0, 0, 0.65)
	fondo.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fondo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picker.add_child(fondo)

	var centro := CenterContainer.new()
	centro.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	centro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picker.add_child(centro)

	var panel := PanelContainer.new()
	var estilo := _caja_plana(COL_CAJA, COL_ACENTO)
	estilo.set_content_margin_all(28)
	panel.add_theme_stylebox_override("panel", estilo)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	centro.add_child(panel)

	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 10)
	caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(caja)

	picker_titulo = _crear_etiqueta("ASIGNAR ACCIÓN", Vector2.ZERO, COL_ACENTO, 30)
	picker_titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caja.add_child(picker_titulo)

	for accion in ACCIONES_MANDO:
		var btn := _crear_boton(NOMBRES_ACCION[accion], Vector2(460, 34))
		btn.add_theme_font_size_override("font_size", 24)
		btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
		btn.focus_mode = Control.FOCUS_NONE
		picker_botones.append(btn)
		caja.add_child(btn)

	var ayuda := _crear_etiqueta("W/S o flechas: elegir   ENTER/ESPACIO: confirmar   ESC: cancelar", Vector2.ZERO, COL_SUAVE, 18)
	ayuda.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caja.add_child(ayuda)

# ---------------------------------------------------------------- Navegación con teclado

func _mostrar_tab(i: int) -> void:
	tab_actual = i
	if etiqueta_estado != null:
		etiqueta_estado.text = ""
	for p in paginas.size():
		paginas[p].visible = (p == i)
	for t in botones_tab.size():
		var color: Color = COL_ACENTO if t == i else COL_TEXTO
		botones_tab[t].add_theme_color_override("font_color", color)
		botones_tab[t].text = ("> %s <" if t == i else "%s") % NOMBRES_TAB[t]
	if i == 2:
		_actualizar_mandos_activos()
		_actualizar_textos_mando()
		_actualizar_etiquetas_dispositivo()
	_actualizar_boton_reset()
	_actualizar_texto_ayuda()
	_reconstruir_filas()

func _actualizar_boton_reset() -> void:
	if btn_reset == null:
		return
	match tab_actual:
		0:
			btn_reset.text = "RESTABLECER AUDIO"
		1:
			btn_reset.text = "RESTABLECER TECLADO"
		_:
			btn_reset.text = "RESTABLECER MANDO"

func _actualizar_texto_ayuda() -> void:
	if etiqueta_ayuda == null:
		return
	match tab_actual:
		0:
			etiqueta_ayuda.text = "W/A/S/D o flechas: mover   ENTER/ESPACIO: elegir   ESC: volver"
		1:
			etiqueta_ayuda.text = "W/A/S/D o flechas: mover   ENTER/ESPACIO: reasignar tecla   ESC: volver"
		_:
			etiqueta_ayuda.text = "WASD/flechas: mover   ENTER/ESPACIO: asignar acción   TAB: cambiar jugador   ESC: volver"

func _reconstruir_filas() -> void:
	filas = [botones_tab]
	if tab_actual == 0:
		for bus in ["Master", "Music", "SFX"]:
			filas.append([sliders_audio[bus]])
	elif tab_actual == 1:
		var a1: Array = []
		var a2: Array = []
		for accion in CONTROLES_DEFECTO:
			if accion.begins_with("p1"):
				a1.append(accion)
			else:
				a2.append(accion)
		for i in maxi(a1.size(), a2.size()):
			var fila: Array = []
			if i < a1.size():
				fila.append(botones_teclas[a1[i]])
			if i < a2.size():
				fila.append(botones_teclas[a2[i]])
			filas.append(fila)
	else:
		var lista: Array = lista_mando[jugador_mando_activo]
		for i in range(0, lista.size(), 2):
			var fila: Array = [lista[i]]
			if i + 1 < lista.size():
				fila.append(lista[i + 1])
			filas.append(fila)
	filas.append([btn_reset, btn_volver])
	fila_i = clampi(fila_i, 0, filas.size() - 1)
	col_i = clampi(col_i, 0, filas[fila_i].size() - 1)

# ---------------------------------------------------------------- Mando: datos y selector

func _cargar_acciones_mando() -> void:
	var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
	for pid in [1, 2]:
		if n2_cfg != null and n2_cfg.has_method("get_joy_binding_map"):
			acciones_mando[pid] = n2_cfg.get_joy_binding_map(pid)
		else:
			acciones_mando[pid] = {}
	_actualizar_textos_mando()
	_actualizar_etiquetas_dispositivo()
	_actualizar_mandos_activos()

func _actualizar_textos_mando() -> void:
	for pid in [1, 2]:
		var mapa: Dictionary = acciones_mando[pid]
		for elemento in MandoXboxScript.ELEMENTOS:
			var btn: Button = botones_mando[pid].get(elemento)
			if btn == null:
				continue
			var accion := str(mapa.get(elemento, ""))
			var etiqueta := str(MandoXboxScript.ETIQUETAS.get(elemento, elemento))
			btn.text = "%s: %s" % [etiqueta, NOMBRES_ACCION.get(accion, accion)]

func _actualizar_etiquetas_dispositivo() -> void:
	var n2_core := get_node_or_null("/root/N2InputCore")
	for pid in [1, 2]:
		var lbl: Label = etiquetas_dispositivo[pid]
		if lbl == null:
			continue
		if n2_core != null and n2_core.has_method("get_device_label"):
			lbl.text = str(n2_core.get_device_label(pid))
		else:
			lbl.text = "Mando %d" % (pid - 1)

func _actualizar_mandos_activos() -> void:
	for pid in [1, 2]:
		var activo: bool = pid == jugador_mando_activo
		var panel: PanelContainer = paneles_mando[pid]
		if panel != null:
			panel.add_theme_stylebox_override("panel", _estilo_panel_mando(activo))
		var lbl: Label = etiquetas_jugador_mando[pid]
		if lbl != null:
			lbl.add_theme_color_override("font_color", COL_ACENTO if activo else COL_SUAVE)
		var mando = mandos_visuales[pid]
		if mando != null and mando.has_method("set_activo"):
			mando.set_activo(activo)
		for elemento in botones_mando[pid]:
			var btn: Button = botones_mando[pid][elemento]
			btn.focus_mode = Control.FOCUS_ALL if activo else Control.FOCUS_NONE
			btn.add_theme_color_override("font_color", COL_TEXTO if activo else COL_SUAVE)
	if foco_mando_elemento != "":
		var mando_activo = mandos_visuales[jugador_mando_activo]
		if mando_activo != null and mando_activo.has_method("resaltar"):
			mando_activo.resaltar(foco_mando_elemento)
	var mando_inactivo = mandos_visuales[3 - jugador_mando_activo]
	if mando_inactivo != null and mando_inactivo.has_method("limpiar_resaltado"):
		mando_inactivo.limpiar_resaltado()

func _on_foco_mando(pid: int, elemento: String) -> void:
	if pid != jugador_mando_activo:
		return
	foco_mando_elemento = elemento
	var mando = mandos_visuales[pid]
	if mando != null and mando.has_method("resaltar"):
		mando.resaltar(elemento)

func _posicion_elemento_mando(elemento: String) -> Vector2i:
	var lista: Array = lista_mando[jugador_mando_activo]
	var btn = botones_mando[jugador_mando_activo].get(elemento)
	var indice := lista.find(btn)
	if indice == -1:
		return Vector2i(-1, -1)
	return Vector2i(int(indice / 2), indice % 2)

func _cambiar_jugador_mando() -> void:
	jugador_mando_activo = 2 if jugador_mando_activo == 1 else 1
	_actualizar_mandos_activos()
	_reconstruir_filas()
	var pos := _posicion_elemento_mando(foco_mando_elemento)
	if pos.x >= 0:
		fila_i = pos.x + 1 # +1 por la fila de pestañas
		col_i = pos.y
	else:
		fila_i = 1
		col_i = 0
	fila_i = clampi(fila_i, 0, filas.size() - 1)
	col_i = clampi(col_i, 0, filas[fila_i].size() - 1)
	_enfocar()

func _abrir_picker(pid: int, elemento: String) -> void:
	if picker_abierto:
		return
	picker_jugador = pid
	picker_elemento = elemento
	var accion_actual := str(acciones_mando[pid].get(elemento, ""))
	picker_indice = maxi(0, ACCIONES_MANDO.find(accion_actual))
	var etiqueta := str(MandoXboxScript.ETIQUETAS.get(elemento, elemento))
	picker_titulo.text = "JUGADOR %d · %s" % [pid, etiqueta]
	picker_abierto = true
	picker.visible = true
	_refrescar_picker()

func _refrescar_picker() -> void:
	for i in picker_botones.size():
		var btn: Button = picker_botones[i]
		var seleccionado := i == picker_indice
		var estilo := _caja_plana(COL_PANEL if seleccionado else COL_CAJA, COL_ACENTO if seleccionado else COL_BORDE)
		estilo.set_content_margin_all(6)
		for estado in ["normal", "hover", "pressed", "focus", "disabled"]:
			btn.add_theme_stylebox_override(estado, estilo)
		btn.add_theme_color_override("font_color", COL_ACENTO if seleccionado else COL_TEXTO)
		var nombre := str(NOMBRES_ACCION.get(ACCIONES_MANDO[i], ACCIONES_MANDO[i]))
		btn.text = ("> %s" if seleccionado else "  %s") % nombre

func _mover_picker(delta: int) -> void:
	picker_indice = wrapi(picker_indice + delta, 0, ACCIONES_MANDO.size())
	_refrescar_picker()

func _cerrar_picker() -> void:
	picker_abierto = false
	picker.visible = false
	if tab_actual == 2 and picker_jugador == jugador_mando_activo:
		var btn: Button = botones_mando[jugador_mando_activo].get(picker_elemento)
		if btn != null:
			btn.grab_focus()

func _confirmar_picker() -> void:
	_sfx("button")
	var accion: String = ACCIONES_MANDO[picker_indice]
	var etiqueta := str(MandoXboxScript.ETIQUETAS.get(picker_elemento, picker_elemento))
	var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
	var ok := false
	if n2_cfg != null and n2_cfg.has_method("set_joy_binding"):
		ok = n2_cfg.set_joy_binding(picker_jugador, picker_elemento, accion)
	if ok:
		acciones_mando[picker_jugador] = n2_cfg.get_joy_binding_map(picker_jugador)
		_actualizar_textos_mando()
		_mostrar_estado("Asignado: %s -> %s" % [etiqueta, NOMBRES_ACCION.get(accion, accion)], COL_SUAVE)
	else:
		_mostrar_estado("No se pudo guardar el mando. Revisa la consola.", Color("#eb4d4b"))
	_cerrar_picker()

func _mostrar_estado(texto: String, color: Color) -> void:
	if etiqueta_estado == null:
		return
	etiqueta_estado.text = texto
	etiqueta_estado.add_theme_color_override("font_color", color)

func _enfocar() -> void:
	var ctl: Control = filas[fila_i][col_i]
	ctl.grab_focus()

func _mover(dx: int, dy: int) -> void:
	if dy != 0:
		if fila_i == 0 and dy > 0:
			col_i = 0
		fila_i = wrapi(fila_i + dy, 0, filas.size())
		col_i = mini(col_i, filas[fila_i].size() - 1)
	elif dx != 0:
		var ctl = filas[fila_i][col_i]
		if ctl is HSlider:
			ctl.value = clampf(ctl.value + dx * PASO_VOLUMEN, 0.0, 1.0)
			return
		col_i = wrapi(col_i + dx, 0, filas[fila_i].size())
		if fila_i == 0:
			_mostrar_tab(col_i)
	_enfocar()

func _activar() -> void:
	_sfx("button")
	var ctl = filas[fila_i][col_i]
	if fila_i == 0:
		_mover(0, 1) # desde las pestañas, Enter baja al contenido
	elif ctl is Button:
		ctl.pressed.emit()

func _input(event: InputEvent) -> void:
	# En la pestaña de audio se permite usar ratón sobre los sliders además del teclado
	if event is InputEventMouseButton or event is InputEventMouseMotion:
		if tab_actual == 0 and not picker_abierto and accion_esperando == "":
			if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
				return
			for bus in sliders_audio:
				var sl: HSlider = sliders_audio[bus]
				if sl and sl.is_visible_in_tree() and sl.get_global_rect().has_point(get_global_mouse_position()):
					return
		get_viewport().set_input_as_handled()
		return

	if event is InputEventJoypadButton or event is InputEventJoypadMotion:
		if accion_esperando == "" and MenuNavegacion.es_retroceder(event):
			get_viewport().set_input_as_handled()
			MenuNavegacion.sonar_boton()
			if picker_abierto:
				_cerrar_picker()
			else:
				_volver_al_menu()
			return
		var dir_pad := MenuNavegacion.direccion_de(event)
		var confirma := MenuNavegacion.es_confirmar(event)
		if dir_pad != "" or confirma:
			if MenuNavegacion.jugador_de(event) == 0 or accion_esperando != "":
				return
			get_viewport().set_input_as_handled()
			if picker_abierto:
				if dir_pad in ["ARRIBA", "IZQUIERDA"]:
					_mover_picker(-1)
				elif dir_pad in ["ABAJO", "DERECHA"]:
					_mover_picker(1)
				elif confirma:
					_confirmar_picker()
			elif confirma:
				_activar()
			elif dir_pad == "IZQUIERDA":
				_mover(-1, 0)
			elif dir_pad == "DERECHA":
				_mover(1, 0)
			elif dir_pad == "ARRIBA":
				_mover(0, -1)
			elif dir_pad == "ABAJO":
				_mover(0, 1)
			return

	if not (event is InputEventKey and event.pressed):
		return

	# Selector de acción del mando abierto
	if picker_abierto:
		if event.echo:
			return
		get_viewport().set_input_as_handled()
		match event.keycode:
			KEY_W, KEY_UP:
				_mover_picker(-1)
			KEY_S, KEY_DOWN:
				_mover_picker(1)
			KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
				_confirmar_picker()
			KEY_ESCAPE:
				_cerrar_picker()
		return

	# Esperando una tecla nueva para reasignar
	if accion_esperando != "":
		if event.echo:
			return
		get_viewport().set_input_as_handled()
		if event.keycode != KEY_ESCAPE:
			_reasignar(accion_esperando, event.physical_keycode)
		accion_esperando = ""
		_actualizar_botones_teclas()
		return

	# TAB cambia el jugador activo en la página MANDO
	if tab_actual == 2 and event.keycode == KEY_TAB and not event.echo:
		get_viewport().set_input_as_handled()
		_cambiar_jugador_mando()
		return

	var horizontal: bool = event.keycode in [KEY_A, KEY_LEFT, KEY_D, KEY_RIGHT]
	if event.echo and not horizontal:
		return

	match event.keycode:
		KEY_W, KEY_UP:
			get_viewport().set_input_as_handled()
			_mover(0, -1)
		KEY_S, KEY_DOWN:
			get_viewport().set_input_as_handled()
			_mover(0, 1)
		KEY_A, KEY_LEFT:
			get_viewport().set_input_as_handled()
			_mover(-1, 0)
		KEY_D, KEY_RIGHT:
			get_viewport().set_input_as_handled()
			_mover(1, 0)
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			get_viewport().set_input_as_handled()
			_activar()
		KEY_ESCAPE:
			get_viewport().set_input_as_handled()
			_volver_al_menu()

func _volver_al_menu() -> void:
	_guardar_datos()
	var datos := get_node_or_null("/root/DatosGlobales")
	if datos != null and datos.has_method("cambiar_estado"):
		datos.cambiar_estado(datos.AppState.MENU_PRINCIPAL, ESCENA_MENU_PRINCIPAL)
	elif ResourceLoader.exists(ESCENA_MENU_PRINCIPAL):
		get_tree().change_scene_to_file(ESCENA_MENU_PRINCIPAL)
	else:
		push_error("No se encuentra la escena en la ruta: " + ESCENA_MENU_PRINCIPAL)

# ---------------------------------------------------------------- Audio / datos

func _volumen_actual(bus_nombre: String) -> float:
	var idx := AudioServer.get_bus_index(bus_nombre)
	if idx == -1:
		return 1.0
	if AudioServer.is_bus_mute(idx):
		return 0.0
	return clampf(db_to_linear(AudioServer.get_bus_volume_db(idx)), 0.0, 1.0)

func _cambiar_volumen(bus_nombre: String, valor: float) -> void:
	var idx := AudioServer.get_bus_index(bus_nombre)
	if idx != -1:
		AudioServer.set_bus_volume_db(idx, linear_to_db(valor) if valor > 0.001 else -80.0)
		AudioServer.set_bus_mute(idx, valor <= 0.001)

func _actualizar_botones_teclas() -> void:
	for accion in botones_teclas:
		botones_teclas[accion].text = _texto_tecla(accion)

func _restablecer_controles() -> void:
	accion_esperando = ""
	var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
	match tab_actual:
		0:
			for bus in sliders_audio:
				sliders_audio[bus].value = 1.0
				etiquetas_porcentaje[bus].text = "100%"
				_cambiar_volumen(bus, 1.0)
			_guardar_datos()
			_mostrar_estado("Audio restablecido.", COL_SUAVE)
		1:
			for accion in CONTROLES_DEFECTO:
				teclas[accion] = int(CONTROLES_DEFECTO[accion][1])
				_aplicar_tecla_inputmap(accion, teclas[accion])
			if n2_cfg != null and n2_cfg.has_method("reset_key_bindings"):
				n2_cfg.reset_key_bindings()
			_actualizar_botones_teclas()
			_mostrar_estado("Teclado restablecido.", COL_SUAVE)
		_:
			if n2_cfg != null and n2_cfg.has_method("reset_joy_bindings"):
				if n2_cfg.reset_joy_bindings():
					_cargar_acciones_mando()
					_mostrar_estado("Mando restablecido.", COL_SUAVE)
				else:
					_mostrar_estado("No se pudo restablecer el mando.", Color("#eb4d4b"))

# El teclado vive ahora en controls_config.json; este cfg solo guarda audio.
# Se mantiene la seccion [controles] antigua para poder migrarla una vez.
func _guardar_datos(forzar := false) -> void:
	if cargando and not forzar:
		return
	var cfg := ConfigFile.new()
	for bus in sliders_audio:
		cfg.set_value("audio", bus, sliders_audio[bus].value)
	# Las teclas ya viven en controls_config.json; este archivo solo guarda
	# audio y el marcador de migracion.
	cfg.set_value("controles", "json_unificado", true)
	cfg.save(RUTA_GUARDADO)
func _leer_teclas_desde_n2() -> void:
	var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
	for accion in CONTROLES_DEFECTO:
		var codigo: int = int(CONTROLES_DEFECTO[accion][1])
		if ACCION_A_N2.has(accion) and n2_cfg != null and n2_cfg.has_method("get_key_code"):
			var meta: Array = ACCION_A_N2[accion]
			var leida: int = int(n2_cfg.get_key_code(int(meta[0]), str(meta[1])))
			if leida != KEY_NONE:
				codigo = leida
		teclas[accion] = codigo

# Migra una sola vez las teclas guardadas en user://configuracion.cfg cuando el
# JSON todavia tiene los valores de fabrica.
func _migrar_teclas_desde_cfg(cfg: ConfigFile) -> void:
	var n2_cfg := get_node_or_null("/root/N2ControlsConfig")
	var cambios := false
	for accion in CONTROLES_DEFECTO:
		if not ACCION_A_N2.has(accion):
			continue
		var por_defecto: int = int(CONTROLES_DEFECTO[accion][1])
		var en_cfg: int = int(cfg.get_value("controles", accion, por_defecto))
		if en_cfg == por_defecto or en_cfg == KEY_NONE:
			continue
		if teclas[accion] != por_defecto:
			continue
		teclas[accion] = en_cfg
		cambios = true
	if not cambios or n2_cfg == null:
		return
	for accion in CONTROLES_DEFECTO:
		if not ACCION_A_N2.has(accion):
			continue
		var meta: Array = ACCION_A_N2[accion]
		n2_cfg.set_key_binding(int(meta[0]), str(meta[1]), teclas[accion], false)
	n2_cfg.save()

func _cargar_datos() -> void:
	cargando = true
	var cfg := ConfigFile.new()
	var hay_archivo := cfg.load(RUTA_GUARDADO) == OK
	if hay_archivo:
		for bus in sliders_audio:
			var val: float = float(cfg.get_value("audio", bus, sliders_audio[bus].value))
			sliders_audio[bus].value = val
			etiquetas_porcentaje[bus].text = "%d%%" % roundi(val * 100.0)
			_cambiar_volumen(bus, val)
	_leer_teclas_desde_n2()
	if hay_archivo and not bool(cfg.get_value("controles", "json_unificado", false)):
		_migrar_teclas_desde_cfg(cfg)
	# Se aplican siempre (leidas del JSON o por defecto) para que el InputMap
	# quede coherente; no se vuelve a escribir el JSON en cada arranque.
	for accion in CONTROLES_DEFECTO:
		_aplicar_tecla_inputmap(accion, teclas[accion])
	_actualizar_botones_teclas()
	_cargar_acciones_mando()
	# A partir de aqui el JSON es la unica fuente de teclas: el cfg antiguo ya
	# no debe volver a migrarse aunque se cierre la ventana sin pulsar VOLVER.
	_guardar_datos(true)
	cargando = false
