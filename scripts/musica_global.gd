extends Node

# Gestor Global de Música de Fondo (BGM)
# Maneja reproducción en bucle, transiciones entre vistas/escenarios y
# sincronización de la velocidad/tono (pitch) con la cámara lenta del combate.

const CATALOGO_MUSICA: Dictionary = {
	# --- Menús e Interfaces ---
	"TITLE": "res://assets/Music/Title_theme.wav",
	"pantalla_titulo": "res://assets/Music/Title_theme.wav",
	
	"MENU": "res://assets/Music/Menu_theme.wav",
	"menu_principal": "res://assets/Music/Menu_theme.wav",
	"menu_seleccion_personajes": "res://assets/Music/Menu_theme.wav",
	"menu_seleccion_escenario": "res://assets/Music/Menu_theme.wav",
	"pantalla_vs": "res://assets/Music/Menu_theme.wav",
	"pantalla_ganador": "res://assets/Music/Menu_theme.wav",
	"pantalla_empate": "res://assets/Music/Menu_theme.wav",
	"menu_configuracion": "res://assets/Music/Menu_theme.wav",
	"pantalla_infocontroles": "res://assets/Music/Menu_theme.wav",
	"pantalla_opciones": "res://assets/Music/Menu_theme.wav",
	
	# --- Escenarios de Combate ---
	"Escenario_CampoEntrenamiento": "res://assets/Music/Entrenamiento.wav",
	"escenario_campoentrenamiento": "res://assets/Music/Entrenamiento.wav",
	"escenario": "res://assets/Music/Entrenamiento.wav",
	"entrenamiento": "res://assets/Music/Entrenamiento.wav",
	
	"Escenario_Uni": "res://assets/Music/Unimar.wav",
	"escenario_uni": "res://assets/Music/Unimar.wav",
	"uni": "res://assets/Music/Unimar.wav",
	"unimar": "res://assets/Music/Unimar.wav",
	
	"Escenario_Playa": "res://assets/Music/beach_stage.wav",
	"escenario_playa": "res://assets/Music/beach_stage.wav",
	"playa": "res://assets/Music/beach_stage.wav",
	
	"Escenario_Ciudad": "res://assets/Music/raspacanilla_de_entierro.wav",
	"escenario_ciudad": "res://assets/Music/raspacanilla_de_entierro.wav",
	"ciudad": "res://assets/Music/raspacanilla_de_entierro.wav",
	
	"Escenario_Espacio": "res://assets/Music/Space_Stage.wav",
	"escenario_espacio": "res://assets/Music/Space_Stage.wav",
	"espacio": "res://assets/Music/Space_Stage.wav",
	
	"Escenario_Jungla": "res://assets/Music/Jungle_stage.wav",
	"escenario_jungla": "res://assets/Music/Jungle_stage.wav",
	"jungla": "res://assets/Music/Jungle_stage.wav",
	
	"Escenario_Sakura": "res://assets/Music/sakura.wav",
	"escenario_sakura": "res://assets/Music/sakura.wav",
	"sakura": "res://assets/Music/sakura.wav",
	
	"Escenario_Desierto": "res://assets/Music/Desierto.wav",
	"escenario_desierto": "res://assets/Music/Desierto.wav",
	"desierto": "res://assets/Music/Desierto.wav",
	
	"Escenario_Navidad": "res://assets/Music/Cantares_de_Navidad.wav",
	"escenario_navidad": "res://assets/Music/Cantares_de_Navidad.wav",
	"navidad": "res://assets/Music/Cantares_de_Navidad.wav"
}

var reproductor: AudioStreamPlayer
var pista_actual_clave: String = ""
var sincronizar_con_engine: bool = true
var bucle_activo: bool = true
var pistas_cacheadas: Dictionary = {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_asegurar_buses_audio()
	_cargar_volumenes_guardados()
	
	reproductor = AudioStreamPlayer.new()
	reproductor.name = "BGMPlayer"
	reproductor.process_mode = Node.PROCESS_MODE_ALWAYS
	
	if AudioServer.get_bus_index("Music") != -1:
		reproductor.bus = "Music"
	else:
		reproductor.bus = "Master"
		
	reproductor.finished.connect(_on_musica_terminada)
	add_child(reproductor)
	
	# Conectar con el cambio de estado de DatosGlobales si está presente
	var datos_globales = get_node_or_null("/root/DatosGlobales")
	if datos_globales and datos_globales.has_signal("on_state_change"):
		datos_globales.on_state_change.connect(_on_datos_globales_state_change)

func _asegurar_buses_audio() -> void:
	if AudioServer.get_bus_index("Music") == -1:
		AudioServer.add_bus()
		var idx := AudioServer.get_bus_count() - 1
		AudioServer.set_bus_name(idx, "Music")
		AudioServer.set_bus_send(idx, "Master")
		
	if AudioServer.get_bus_index("SFX") == -1:
		AudioServer.add_bus()
		var idx := AudioServer.get_bus_count() - 1
		AudioServer.set_bus_name(idx, "SFX")
		AudioServer.set_bus_send(idx, "Master")

func _cargar_volumenes_guardados() -> void:
	var cfg := ConfigFile.new()
	if cfg.load("user://configuracion.cfg") == OK:
		for bus in ["Master", "Music", "SFX"]:
			if cfg.has_section_key("audio", bus):
				var val: float = clampf(float(cfg.get_value("audio", bus, 1.0)), 0.0, 1.0)
				var idx := AudioServer.get_bus_index(bus)
				if idx != -1:
					AudioServer.set_bus_volume_db(idx, linear_to_db(val) if val > 0.001 else -80.0)
					AudioServer.set_bus_mute(idx, val <= 0.001)

func _process(_delta: float) -> void:
	if not reproductor or not reproductor.playing:
		return
		
	if sincronizar_con_engine:
		# Si el juego entra en cámara lenta (Engine.time_scale = 0.25),
		# la música baja su velocidad y tono en tiempo real automáticamente.
		var escala_esperada: float = maxf(Engine.time_scale, 0.05)
		if absf(reproductor.pitch_scale - escala_esperada) > 0.01:
			reproductor.pitch_scale = escala_esperada

func resolver_ruta_musica(clave_o_ruta: String) -> String:
	if CATALOGO_MUSICA.has(clave_o_ruta):
		return CATALOGO_MUSICA[clave_o_ruta]
		
	var clave_min := clave_o_ruta.to_lower()
	if CATALOGO_MUSICA.has(clave_min):
		return CATALOGO_MUSICA[clave_min]
		
	for k in CATALOGO_MUSICA.keys():
		if k.to_lower() == clave_min:
			return CATALOGO_MUSICA[k]
			
	return clave_o_ruta

func reproducir_musica(clave_o_ruta: String, forzar_reinicio: bool = false) -> void:
	if clave_o_ruta.strip_edges() == "":
		return
		
	var ruta_audio := resolver_ruta_musica(clave_o_ruta)
	
	# Si ya está reproduciendo la misma pista y no se fuerza reinicio, mantener sonando sin cortar
	if pista_actual_clave == ruta_audio and reproductor.playing and not forzar_reinicio:
		return
		
	var stream: AudioStream = null
	if pistas_cacheadas.has(ruta_audio):
		stream = pistas_cacheadas[ruta_audio]
	elif ResourceLoader.exists(ruta_audio):
		stream = load(ruta_audio)
		if stream:
			pistas_cacheadas[ruta_audio] = stream
	else:
		push_warning("MusicaGlobal: No se encontró la pista de audio en " + ruta_audio)
		return
		
	if stream == null:
		return
		
	# Configurar bucle en el stream WAV solo si tiene rango válido de loop;
	# si loop_end <= loop_begin, dejar LOOP_DISABLED y usar la señal finished para repetir en bucle.
	if stream is AudioStreamWAV:
		var wav := stream as AudioStreamWAV
		if wav.loop_end > wav.loop_begin:
			wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		else:
			wav.loop_mode = AudioStreamWAV.LOOP_DISABLED
		
	pista_actual_clave = ruta_audio
	reproductor.stream = stream
	reproductor.pitch_scale = maxf(Engine.time_scale, 0.05) if sincronizar_con_engine else 1.0
	reproductor.play()

func detener_musica() -> void:
	if reproductor:
		reproductor.stop()
	pista_actual_clave = ""

func pausar_musica(pausar: bool = true) -> void:
	if reproductor:
		reproductor.stream_paused = pausar

func aplicar_ralentizacion(factor: float = 0.25) -> void:
	sincronizar_con_engine = false
	if reproductor:
		reproductor.pitch_scale = maxf(factor, 0.05)

func restablecer_velocidad() -> void:
	sincronizar_con_engine = true
	if reproductor:
		reproductor.pitch_scale = 1.0

func _on_musica_terminada() -> void:
	# Respaldo de bucle continuo garantizado
	if bucle_activo and reproductor and reproductor.stream != null:
		reproductor.play()

func _on_datos_globales_state_change(event_data: Dictionary) -> void:
	if not event_data.has("data"):
		return
	var datos: Dictionary = event_data["data"]
	var pantalla_actual: String = datos.get("current_screen", "")
	
	match pantalla_actual:
		"MENU_PRINCIPAL", "MENU_SELECCION_PERSONAJES", "MENU_SELECCION_ESCENARIO", "PANTALLA_VS", "RESULTADO":
			reproducir_musica("MENU")
		"COMBATE":
			var datos_globales = get_node_or_null("/root/DatosGlobales")
			var stage_id: String = ""
			if datos_globales:
				stage_id = datos_globales.escenario_seleccionado_id
			if stage_id == "":
				stage_id = "Escenario_Uni"
			reproducir_musica(stage_id)
