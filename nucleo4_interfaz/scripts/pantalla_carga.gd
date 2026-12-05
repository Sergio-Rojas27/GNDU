extends Control

const ESCENA_SELECCION_ESCENARIO := "res://nucleo4_interfaz/scenes/menu_seleccion_escenario.tscn"
const ESCENA_SELECCION_PERSONAJES := "res://nucleo4_interfaz/scenes/menu_seleccion_personajes.tscn"

const PORTADAS_ESCENARIOS: Array[String] = [
	"res://assets/Menus/PortadasEscenarios/portada_CampoEntrenamiento.jpg",
	"res://assets/Menus/PortadasEscenarios/portada_playa.png",
	"res://assets/Menus/PortadasEscenarios/portada_uni.png",
	"res://assets/Menus/PortadasEscenarios/portada_Ciudad.png",
	"res://assets/Menus/PortadasEscenarios/portada_espacio.png",
	"res://assets/Menus/PortadasEscenarios/portada_Jungla.png",
	"res://assets/Menus/PortadasEscenarios/portada_sakura.png",
	"res://assets/Menus/PortadasEscenarios/portada_desierto.png",
	"res://assets/Menus/PortadasEscenarios/portada_Navidad.png",
	"res://assets/Menus/PortadasEscenarios/portada_random.jpg",
]

const VELOCIDAD_BARRA_VISUAL := 180.0

@onready var progress_bar: ProgressBar = $CenterContainer/VBoxContainer/ProgressBar
@onready var label_estado: Label = $CenterContainer/VBoxContainer/LabelEstado

var _recursos_hilo: Array[String] = []
var _imagenes_disco: Array[String] = []
var _total_elementos: int = 0
var _completados: int = 0
var _carga_terminada: bool = false
var _transicion_iniciada: bool = false

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	progress_bar.value = 0.0
	_preparar_lista_precarga()

func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton or event is InputEventMouseMotion or event is InputEventKey:
		get_viewport().set_input_as_handled()

func _preparar_lista_precarga() -> void:
	var candidatos: Array[String] = [
		ESCENA_SELECCION_ESCENARIO,
		ESCENA_SELECCION_PERSONAJES,
	]
	candidatos.append_array(PORTADAS_ESCENARIOS)
	candidatos.append_array(_obtener_rutas_imagenes_personajes())

	var vistos: Dictionary = {}
	for ruta in candidatos:
		if ruta == "" or vistos.has(ruta):
			continue
		vistos[ruta] = true

		if ruta.ends_with(".tscn"):
			if DatosGlobales.obtener_escena_precargada(ruta) != null:
				continue
		elif DatosGlobales.obtener_textura_precargada(ruta) != null:
			continue

		if ResourceLoader.exists(ruta):
			var err := ResourceLoader.load_threaded_request(ruta)
			if err == OK:
				_recursos_hilo.append(ruta)
			else:
				_imagenes_disco.append(ruta)
		else:
			var ruta_fisica: String = ProjectSettings.globalize_path(ruta) if ruta.begins_with("res://") else ruta
			if FileAccess.file_exists(ruta_fisica):
				_imagenes_disco.append(ruta)

	_total_elementos = _recursos_hilo.size() + _imagenes_disco.size()
	if _total_elementos == 0:
		_carga_terminada = true

func _obtener_ruta_real_fighters() -> String:
	if OS.has_feature("editor"):
		if DirAccess.dir_exists_absolute("res://assets/fighters"):
			return "res://assets/fighters"
		if DirAccess.dir_exists_absolute("res://assets/Fighters"):
			return "res://assets/Fighters"
		return ""

	var base_exe: String = OS.get_executable_path().get_base_dir()
	if DirAccess.dir_exists_absolute(base_exe.path_join("fighters")):
		return base_exe.path_join("fighters")
	if DirAccess.dir_exists_absolute(base_exe.path_join("Fighters")):
		return base_exe.path_join("Fighters")
	if DirAccess.dir_exists_absolute("res://assets/fighters"):
		return "res://assets/fighters"
	return "res://assets/Fighters"

func _obtener_rutas_imagenes_personajes() -> Array[String]:
	var rutas: Array[String] = []
	var ruta_base := _obtener_ruta_real_fighters()
	if ruta_base == "":
		return rutas

	var dir := DirAccess.open(ruta_base)
	if dir == null:
		return rutas

	dir.list_dir_begin()
	var folder_name := dir.get_next()
	while folder_name != "":
		if dir.current_is_dir() and not folder_name.begins_with("."):
			var folder_path := ruta_base.path_join(folder_name)
			if folder_name.to_lower() == "default":
				for archivo in ["default.png", "portrait.png", "preview.png"]:
					rutas.append(folder_path.path_join(archivo))
			else:
				rutas.append(folder_path.path_join("portrait.png"))
				rutas.append(folder_path.path_join("preview.png"))
		folder_name = dir.get_next()
	dir.list_dir_end()
	return rutas

func _process(delta: float) -> void:
	if _transicion_iniciada:
		return

	var progreso_parcial := 0.0

	if not _carga_terminada:
		if not _recursos_hilo.is_empty():
			var pendientes: Array[String] = []
			for ruta in _recursos_hilo:
				var prog := []
				var estado := ResourceLoader.load_threaded_get_status(ruta, prog)
				match estado:
					ResourceLoader.THREAD_LOAD_IN_PROGRESS:
						pendientes.append(ruta)
						if not prog.is_empty():
							progreso_parcial += clampf(float(prog[0]), 0.0, 0.99)
					ResourceLoader.THREAD_LOAD_LOADED:
						var recurso := ResourceLoader.load_threaded_get(ruta)
						DatosGlobales.guardar_recurso_precargado(ruta, recurso)
						_completados += 1
					_:
						_completados += 1
			_recursos_hilo = pendientes

		if not _imagenes_disco.is_empty():
			var ruta_img: String = _imagenes_disco.pop_front()
			var ruta_fisica: String = ProjectSettings.globalize_path(ruta_img) if ruta_img.begins_with("res://") else ruta_img
			if FileAccess.file_exists(ruta_fisica):
				var img := Image.load_from_file(ruta_fisica)
				if img != null and not img.is_empty():
					var tex := ImageTexture.create_from_image(img)
					DatosGlobales.guardar_recurso_precargado(ruta_img, tex)
			_completados += 1

		if _recursos_hilo.is_empty() and _imagenes_disco.is_empty():
			_carga_terminada = true

	var objetivo_pct := 100.0
	if not _carga_terminada and _total_elementos > 0:
		objetivo_pct = clampf(((float(_completados) + progreso_parcial) / float(_total_elementos)) * 100.0, 0.0, 99.0)

	progress_bar.value = move_toward(progress_bar.value, objetivo_pct, VELOCIDAD_BARRA_VISUAL * delta)

	if _carga_terminada and progress_bar.value >= 100.0:
		_transicion_iniciada = true
		label_estado.text = "Listo"
		_ir_a_seleccion_personajes()

func _ir_a_seleccion_personajes() -> void:
	await get_tree().process_frame
	DatosGlobales.cambiar_estado(
		DatosGlobales.AppState.MENU_SELECCION_PERSONAJES,
		ESCENA_SELECCION_PERSONAJES
	)
