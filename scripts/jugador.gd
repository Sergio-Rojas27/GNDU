extends CharacterBody2D

signal on_combat_event(evento: Dictionary)

const SPEED = 300.0
const JUMP_VELOCITY = -750.0 

const ESCENA_PROYECTIL_HADOKEN := preload("res://scenes/proyectil_hadoken.tscn")

# Límites y tabla de daño por ataque (rango permitido: 1.5 a 5.0)
const DANIO_MINIMO := 1.5
const DANIO_MAXIMO := 5.0
const DANIO_LANZAMIENTO := 3.0
const DANIO_BLOQUEO := 0.5

const DANIOS_ATAQUE: Dictionary = {
	"ataque_punio_abajo": 1.5,
	"ataque_golpe": 2.0,
	"ataque_patada_abajo": 2.0,
	"ataque_aire_punio": 2.0,
	"ataque_combo_punio_2": 2.5,
	"ataque_combo_aba_2": 2.5,
	"ataque_patada": 2.5,
	"ataque_punio_arriba": 2.5,
	"ataque_aire_patada": 2.5,
	"ataque_patada_arriba": 3.0,
	"ataque_combo_patada_2": 3.0,
	"ataque_combo_punio_3": 3.5,
	"ataque_combo_aba_3": 3.5,
	"ataque_combo_aab_3": 3.5,
	"ataque_doble_patada": 3.5,
	"ataque_embestida": 3.5,
	"ataque_combo_patada_3": 4.0,
	"ataque_tatsumaki": 4.0,
	"ataque_hadoken": 4.0,
	"ataque_abajo_arriba": 4.5,
	"ataque_especial": 5.0,
}

# Empuje base (x, y) de cada ataque. La X se invierte según la mirada.
const EMPUJES_ATAQUE: Dictionary = {
	"ataque_golpe": Vector2(160.0, 0.0),
	"ataque_patada": Vector2(280.0, 0.0),
	"ataque_punio_arriba": Vector2(180.0, -300.0),
	"ataque_patada_arriba": Vector2(160.0, -300.0),
	"ataque_punio_abajo": Vector2(160.0, 40.0),
	"ataque_patada_abajo": Vector2(240.0, 60.0),
	"ataque_aire_punio": Vector2(200.0, 120.0),
	"ataque_aire_patada": Vector2(240.0, 100.0),
	"ataque_especial": Vector2(250.0, -750.0),
	"ataque_combo_punio_2": Vector2(70.0, -250.0),
	"ataque_combo_punio_3": Vector2(480.0, -60.0),
	"ataque_combo_aba_2": Vector2(50.0, -195.0),
	"ataque_combo_aba_3": Vector2(560.0, -80.0),
	"ataque_combo_aab_3": Vector2(150.0, -480.0),
	"ataque_combo_patada_2": Vector2(280.0, 0.0),
	"ataque_combo_patada_3": Vector2(540.0, -80.0),
	"ataque_tatsumaki": Vector2(300.0, -100.0),
	"ataque_doble_patada": Vector2(130.0, -560.0),
	"ataque_embestida": Vector2(140.0, 0.0),
	"ataque_abajo_arriba": Vector2(520.0, -680.0),
}

# Dash y especiales
const VENTANA_DOBLE_TOQUE_MS := 280
const VENTANA_ESPECIAL_MS := 550
const DURACION_DASH := 0.22
const VELOCIDAD_DASH_ADELANTE := 850.0
const VELOCIDAD_DASH_ATRAS := 700.0
const IMPULSO_ESPECIAL_X := 320.0
const IMPULSO_ESPECIAL_Y := -750.0
const DURACION_TATSUMAKI := 0.9
const VELOCIDAD_TATSUMAKI := 1000.0
const DURACION_HADOKEN := 0.9
const MOMENTO_LANZAMIENTO_HADOKEN := 0.35
const DURACION_DOBLE_PATADA := 0.48
const DURACION_EMBESTIDA := 0.46
const VELOCIDAD_EMBESTIDA := 880.0
const IMPULSO_ABAJO_ARRIBA_RETROCESO_X := 380.0
const IMPULSO_ABAJO_ARRIBA_Y := -540.0

# Combos, stun, mareo, bloqueo y cooldown
const VENTANA_COMBO := 0.7
const DURACION_STUN := 0.5
const DURACION_MAREO := 1.4
const DURACION_RETROCESO_BLOQUEO := 0.18
const VELOCIDAD_RETROCESO_BLOQUEO := 260.0
const COOLDOWN_ATAQUE := 0.18
const COOLDOWN_ATAQUE_FINAL := 0.45
const COOLDOWN_ESPECIAL := 0.7

# Escape anti-infinito contra la pared (tras 3 impactos en el borde durante un combo)
const REBOTES_PARED_PARA_ESCAPE := 3
const VELOCIDAD_REBOTE_PARED_X := 440.0
const VELOCIDAD_REBOTE_PARED_Y := -440.0
const DURACION_INVULNERABLE_REBOTE_PARED := 0.45
const DURACION_EFECTO_REBOTE_PARED := 0.25

# Pushboxes estilo Mortal Kombat
const DISTANCIA_PUSHBOX := 150.0
const ALTURA_PUSHBOX := 170.0

# Capas: los cuerpos de los jugadores no colisionan entre sí (solo con el mundo);
# la separación entre jugadores la resuelve la pushbox.
const CAPA_JUGADOR := 4
const MASCARA_MUNDO := 1

# Escala del sprite según la hoja de animación utilizada
const ESCALA_SPRITE_BASE := Vector2(3.4045453, 3.1996799)
const ESCALA_ANIMACIONES: Dictionary = {
	"Hadoken": Vector2(1.6, 1.6),
	"Tatsumaki": Vector2(1.6, 1.6),
}

# Nombres exactos de las animaciones requeridas por la máquina de estados y combate
const ANIMACIONES_REQUERIDAS: Array[String] = [
	"Reposo",
	"Caminar_Adelante",
	"Caminar_Atras",
	"Agachado",
	"Salto_Subida",
	"Salto_Adelante",
	"Salto_Atras",
	"Dash_Adelante",
	"Dash_Atras",
	"Bloqueo_Alto",
	"Bloqueo_Bajo",
	"Golpear",
	"Patada",
	"Punio_Arriba",
	"Patada_Arriba",
	"Punio_Abajo",
	"Patada_Abajo",
	"Punio_Aire",
	"Patada_Aire",
	"Agarre",
	"Agarrado",
	"Stun",
	"Tumbar",
	"Hadoken",
	"Shoryuken",
	"Tatsumaki",
]

# Alias comunes (en minúsculas) para resolver discrepancias de nombres de archivos/carpetas
const ALIAS_ANIMACIONES: Dictionary = {
	"idle": "Reposo",
	"reposo": "Reposo",
	"run": "Caminar_Adelante",
	"walk": "Caminar_Adelante",
	"caminar": "Caminar_Adelante",
	"caminar_adelante": "Caminar_Adelante",
	"walk_back": "Caminar_Atras",
	"caminar_atras": "Caminar_Atras",
	"crouch": "Agachado",
	"agachado": "Agachado",
	"jump": "Salto_Subida",
	"salto": "Salto_Subida",
	"salto_subida": "Salto_Subida",
	"jump_forward": "Salto_Adelante",
	"salto_adelante": "Salto_Adelante",
	"jump_back": "Salto_Atras",
	"salto_atras": "Salto_Atras",
	"dash": "Dash_Adelante",
	"dash_forward": "Dash_Adelante",
	"dash_adelante": "Dash_Adelante",
	"dash_back": "Dash_Atras",
	"dash_atras": "Dash_Atras",
	"block": "Bloqueo_Alto",
	"block_high": "Bloqueo_Alto",
	"bloqueo": "Bloqueo_Alto",
	"bloqueo_alto": "Bloqueo_Alto",
	"block_low": "Bloqueo_Bajo",
	"bloqueo_bajo": "Bloqueo_Bajo",
	"ataque_ligero": "Golpear",
	"punch": "Golpear",
	"punio": "Golpear",
	"puno": "Golpear",
	"puño": "Golpear",
	"golpe": "Golpear",
	"golpear": "Golpear",
	"ataque_golpe": "Golpear",
	"kick": "Patada",
	"patada": "Patada",
	"ataque_patada": "Patada",
	"punio_arriba": "Punio_Arriba",
	"puno_arriba": "Punio_Arriba",
	"puño_arriba": "Punio_Arriba",
	"ataque_punio_arriba": "Punio_Arriba",
	"ataque_puno_arriba": "Punio_Arriba",
	"punch_up": "Punio_Arriba",
	"high_punch": "Punio_Arriba",
	"upper_punch": "Punio_Arriba",
	"uppercut": "Punio_Arriba",
	"patada_arriba": "Patada_Arriba",
	"ataque_patada_arriba": "Patada_Arriba",
	"punio_abajo": "Punio_Abajo",
	"puno_abajo": "Punio_Abajo",
	"puño_abajo": "Punio_Abajo",
	"ataque_punio_abajo": "Punio_Abajo",
	"ataque_puno_abajo": "Punio_Abajo",
	"patada_abajo": "Patada_Abajo",
	"ataque_patada_abajo": "Patada_Abajo",
	"punio_aire": "Punio_Aire",
	"puno_aire": "Punio_Aire",
	"puño_aire": "Punio_Aire",
	"ataque_aire_punio": "Punio_Aire",
	"ataque_aire_puno": "Punio_Aire",
	"patada_aire": "Patada_Aire",
	"ataque_aire_patada": "Patada_Aire",
	"grab": "Agarre",
	"agarre": "Agarre",
	"grabbed": "Agarrado",
	"agarrado": "Agarrado",
	"hit": "Stun",
	"damage": "Stun",
	"dano": "Stun",
	"daño": "Stun",
	"stun": "Stun",
	"ko": "Tumbar",
	"down": "Tumbar",
	"tumbar": "Tumbar",
	"hadoken": "Hadoken",
	"ataque_hadoken": "Hadoken",
	"shoryuken": "Shoryuken",
	"ataque_especial": "Shoryuken",
	"tatsumaki": "Tatsumaki",
	"ataque_tatsumaki": "Tatsumaki",
	# Alias de manifest.json (generador de master_sheet_180.png / master_sheet_108.png)
	"walk_forward": "Caminar_Adelante",
	"walk_backward": "Caminar_Atras",
	"jump_vertical": "Salto_Subida",
	"jump_backward": "Salto_Atras",
	"punch_neutral": "Golpear",
	"punch_high": "Punio_Arriba",
	"punch_air": "Punio_Aire",
	"punch_crouch": "Punio_Abajo",
	"kick_neutral": "Patada",
	"kick_high": "Patada_Arriba",
	"kick_sweep": "Patada_Abajo",
	"kick_air": "Patada_Aire",
	"crouch_transition": "Agachado",
	"crouch_idle": "Agachado",
	"crouch_loop": "Agachado",
	"agachar": "Agachado",
	"agacharse": "Agachado",
	"block_standing": "Bloqueo_Alto",
	"block_crouching": "Bloqueo_Bajo",
	"knockdown": "Tumbar",
	"special_1": "Hadoken",
	"special_2": "Punio_Arriba",
	"special_3": "Shoryuken",
	"special_4": "Tatsumaki",
}

const ARCHIVOS_UI_IGNORADOS: Array[String] = [
	"portrait",
	"preview",
	"preview - copia",
	"preview_hero",
	"preview_before",
	"boton",
	"icon",
	"avatar",
	"default",
	"anchor",
	"guia_movimientos",
	"spritesheet",
	"spritesheet_motor",
	"master_sheet_108",
	"master_sheet_180",
	"pose_sheet",
	"batch",
]

const SUBCARPETAS_AUXILIARES_IGNORADAS: Array[String] = [
	"frames",
	"hojas",
	"lotes",
	"qa",
	"correccion_caminar",
	"reescalado_referencia",
	"figures",
]

# Escala efectiva del sprite. Los packs generados usan celdas de 256 px y
# necesitan una escala uniforme distinta a la del sprite base.
var escala_sprite: Vector2 = ESCALA_SPRITE_BASE
var frames_personalizados: bool = false

@export_group("Datos del Jugador")
@export var player_id: int = 1
@export var max_hp: float = 100.0
@export_range(1.5, 5.0, 0.5) var fuerza_golpe: float = 2.0
@export var rival: CharacterBody2D 

@export_group("Configuración de Personaje")
@export_dir var carpeta_personaje: String = ""
@export var tamano_frame: Vector2i = Vector2i(64, 64)
@export var fps_por_defecto: float = 5.0
@export var animaciones_en_bucle: Array[String] = [
	"Reposo",
	"Caminar_Adelante",
	"Caminar_Atras",
	"Agachado",
	"Bloqueo_Alto",
	"Bloqueo_Bajo",
	"Agarrado",
	"Dash_Atras",
	"Hadoken",
	"idle",
	"run",
]
@export_range(0.5, 1.0, 0.05) var multiplicador_personaje: float = 1.0

# Estadísticas finales calculadas en _ready() a partir de las constantes base y multiplicador_personaje
const ALTURA_VISUAL_OBJETIVO_PX := 256.0
const PIES_Y_OBJETIVO_LOCAL := 129.0
const POSICION_SPRITE_BASE := Vector2(-4.999997, -27.784315)
var _escala_sprite_personaje: Vector2 = ESCALA_SPRITE_BASE
var _posicion_sprite_personaje: Vector2 = POSICION_SPRITE_BASE
var _usar_escala_personalizada: bool = false
var _factor_velocidad_ataque: float = 1.0
var _factor_penalizacion_ataque: float = 1.0
var _danios_ataque_final: Dictionary = {}
var _empujes_ataque_final: Dictionary = {}
var _fuerza_golpe_final: float = 2.0
var _danio_lanzamiento_final: float = DANIO_LANZAMIENTO
var _danio_doble_patada_f1_final: float = 1.5
var _danio_doble_patada_f2_final: float = 2.5
var _empuje_doble_patada_f1_final: Vector2 = Vector2(60.0, -240.0)
var _danio_hadoken_final: float = 4.0
var _empuje_hadoken_final: Vector2 = Vector2(320.0, -140.0)
var _cooldown_ataque_final_stat: float = COOLDOWN_ATAQUE
var _cooldown_combo_final_stat: float = COOLDOWN_ATAQUE_FINAL
var _cooldown_especial_final_stat: float = COOLDOWN_ESPECIAL
var _duracion_hadoken_final: float = DURACION_HADOKEN
var _momento_lanzamiento_hadoken_final: float = MOMENTO_LANZAMIENTO_HADOKEN
var _duracion_tatsumaki_final: float = DURACION_TATSUMAKI
var _duracion_doble_patada_final: float = DURACION_DOBLE_PATADA
var _duracion_embestida_final: float = DURACION_EMBESTIDA
var _advertencias_animacion_emitidas: Dictionary = {}

@export_group("Controles (Demo Local)")
@export var accion_izquierda: StringName = "ui_left"
@export var accion_derecha: StringName = "ui_right"
@export var accion_arriba: StringName = "ui_up"
@export var accion_abajo: StringName = "ui_down"
@export var accion_salto: StringName = "ui_page_up" 
@export var accion_golpe: StringName = "ui_accept"
@export var accion_patada: StringName = "ui_select"
@export var accion_bloqueo: StringName = "ui_focus_next"
@export var accion_agarre: StringName = "ui_page_down"

@onready var sprite: AnimatedSprite2D = $AnimatedSprite2D

# Hurtboxes segmentadas (Estandar y Baja)
@onready var hurtbox_estandar: Area2D = $"Hurtbox-Estandar"
@onready var hurtbox_estandar_collision: CollisionShape2D = $"Hurtbox-Estandar/HurtboxArea"
@onready var hurtbox_baja: Area2D = $"Hurtbox-Baja"
@onready var hurtbox_baja_collision: CollisionShape2D = $"Hurtbox-Baja/HurtboxArea-Baja"

# Hitboxes especializadas por ataque (registradas dinámicamente en _inicializar_hitboxes)
const NODOS_HITBOX: Dictionary = {
	"PUNIO": "Hitbox-Punio",
	"PUNIO_ARRIBA": "Hitbox-Punio-Arriba",
	"PUNIO_ABAJO": "Hitbox-Punio-Abajo",
	"PUNIO_AIRE": "Hitbox-Punio-Aire",
	"PATADA": "Hitbox-Patada",
	"PATADA_ARRIBA": "Hitbox-Patada-Arriba",
	"PATADA_ABAJO": "Hitbox-Patada-Abajo",
	"PATADA_AIRE": "Hitbox-Patada-Aire",
	"AGARRE": "Hitbox-Agarre",
	"SHORYUKEN": "Hitbox-Shoryuken",
	"TATSUMAKI": "Hitbox-Tatsumaki",
	"EMBESTIDA": "Hitbox-Embestida",
}

const PERFILES_HITBOX: Dictionary = {
	"COMBO_PUNIO_FIN": ["PUNIO", "PUNIO_ARRIBA"],
	"COMBO_PATADA_ALTA": ["PATADA_ARRIBA", "PATADA"],
	"COMBO_ABAJO_ARRIBA": ["SHORYUKEN", "PUNIO"],
	# Alias de compatibilidad
	"ALTO": ["PUNIO_ARRIBA"],
	"MEDIO": ["PUNIO"],
	"BAJO": ["PATADA_ABAJO"],
	"ALTO_MEDIO": ["PUNIO_ARRIBA", "PUNIO"],
	"MEDIO_BAJO": ["PATADA", "PATADA_ABAJO"],
}

var _hitboxes_registradas: Dictionary = {}

var estado_actual: String = "reposo"
var current_hp: float = 100.0

var rival_agarrado: CharacterBody2D = null
var tiempo_agarre: float = 0.0
var _tiempo_agarrado: float = 0.0
var rebotes_restantes: int = 0
var _stun_seq: int = 0
var _lanzamiento_seq: int = 0

# Dash, especiales, combos y cooldown
var _tiempo_dash: float = 0.0
var _direccion_dash: float = 1.0
var _tiempo_ultima_izquierda: float = -1000.0
var _tiempo_ultima_derecha: float = -1000.0
var _tiempo_izquierda_antes_de_abajo: float = -1000.0
var _tiempo_derecha_antes_de_abajo: float = -1000.0
var _doble_toque_pendiente: float = 0.0
var _tiempo_ultimo_abajo: float = -1000.0
var _tiempo_ultimo_arriba: float = -1000.0
var _tiempo_abajo_antes_de_arriba: float = -1000.0
var _direccion_hadoken: float = 1.0
var _proyectil_lanzado: bool = false
var _tiempo_hadoken: float = 0.0
var _direccion_tatsumaki: float = 1.0
var _tiempo_tatsumaki: float = 0.0
var _direccion_doble_patada: float = 1.0
var _tiempo_doble_patada: float = 0.0
var _fase_doble_patada: int = 0
var _direccion_embestida: float = 1.0
var _tiempo_embestida: float = 0.0
var _direccion_abajo_arriba: float = 1.0
var _tiempo_abajo_arriba: float = 0.0
var _retroceso_abajo_arriba_aplicado: bool = false
var _cooldown_ataque: float = 0.0
var _combo_tipo: String = ""
var _combo_paso: int = 0
var _combo_secuencia: String = ""
var _tiempo_combo: float = 0.0
var _tiempo_en_ataque_combo: float = 0.0
var _input_combo_pendiente: String = ""
var _tiempo_stun: float = 0.0
var _en_mareo: bool = false
var _rebote_suave_pendiente: bool = false
var _tiempo_retroceso_bloqueo: float = 0.0
var _tiempo_efecto_bloqueo: float = 0.0
var _ataque_aereo_usado: bool = false
var _castigo_shoryuken_pendiente: bool = false
var _golpe_conectado_en_ataque: bool = false

# Control de rebotes contra la pared (anti-infinito en esquina)
var _rebotes_pared_combo: int = 0
var _ultimo_lado_pared: int = 0
var _toque_pared_registrado_en_golpe: bool = false
var _en_rebote_escape_pared: bool = false
var _tiempo_invulnerable_rebote: float = 0.0
var _tiempo_efecto_rebote_pared: float = 0.0
var _lado_efecto_rebote_pared: float = 1.0

# Contador de combo (golpes seguidos mientras el rival sigue en stun)
var combo_actual: int = 0
var combo_label: Label

var input_nucleo2: Dictionary = {
	"move_x": 0, "move_y": 0, "salto": false,
	"punch": false, "kick": false, "block": false, "grab": false
}
var _n2_disponible: bool = false
var _estado_previo_n2: Dictionary = {
	"move_y": 0, "punch": false, "kick": false
}
var _comando_n2_pendiente: String = ""

# Buffer corto de intencion: si el jugador pulsa durante recuperacion, bloqueo
# o un ataque, la accion se conserva unos fotogramas y se ejecuta en cuanto el
# estado lo permite. Esto elimina la sensacion de "el boton no responde".
const BUFFER_ENTRADA := 0.12
var _buffers_entrada: Dictionary = {
	"salto": 0.0, "punch": 0.0, "kick": 0.0, "grab": 0.0
}

var depurador_label: Label
var debug_overlay: Node2D
var fx_overlay: Node2D
var limite_escenario_izq: float = 0.0
var limite_escenario_der: float = 1920.0
var controles_habilitados: bool = true
var mostrar_etiquetas_locales: bool = false:
	set(valor):
		mostrar_etiquetas_locales = valor
		if depurador_label:
			depurador_label.visible = valor
		if combo_label:
			combo_label.visible = valor and (combo_actual > 0)
var mostrar_cajas_debug: bool = false:
	set(valor):
		mostrar_cajas_debug = valor
		if depurador_label:
			depurador_label.visible = valor or mostrar_etiquetas_locales
		if debug_overlay:
			debug_overlay.queue_redraw()

func _ready() -> void:
	_calcular_estadisticas_personaje()
	_cargar_sprites_personaje()
	current_hp = max_hp
	collision_layer = CAPA_JUGADOR
	collision_mask = MASCARA_MUNDO
	_inicializar_hitboxes()
	desactivar_todas_hitboxes()
	_actualizar_hurtbox()
	
	if sprite:
		sprite.frame_changed.connect(_on_sprite_frame_changed)
		sprite.animation_finished.connect(_on_sprite_animation_finished)

	var n2_core = get_node_or_null("/root/N2InputCore")
	if n2_core and n2_core.has_signal("report_emitted"):
		n2_core.connect("report_emitted", Callable(self, "recibir_reporte_entrada"))
		_n2_disponible = true
		
	depurador_label = Label.new()
	add_child(depurador_label)
	depurador_label.position = Vector2(-100, -120) 
	depurador_label.add_theme_color_override("font_color", Color(1, 0, 0))
	depurador_label.visible = mostrar_cajas_debug or mostrar_etiquetas_locales
	
	combo_label = Label.new()
	add_child(combo_label)
	combo_label.position = Vector2(-125, -215)
	combo_label.size = Vector2(250, 45)
	combo_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	combo_label.add_theme_font_size_override("font_size", 30)
	combo_label.add_theme_color_override("font_color", Color(1.0, 0.85, 0.15))
	combo_label.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	combo_label.add_theme_constant_override("outline_size", 8)
	combo_label.visible = false
	
	debug_overlay = Node2D.new()
	debug_overlay.name = "DebugOverlay"
	debug_overlay.z_index = 10
	debug_overlay.draw.connect(_on_debug_overlay_draw)
	add_child(debug_overlay)

	fx_overlay = Node2D.new()
	fx_overlay.name = "FxOverlay"
	fx_overlay.z_index = 9
	fx_overlay.draw.connect(_on_fx_overlay_draw)
	add_child(fx_overlay)

# --- SISTEMA DE PERSONAJES Y MULTIPLICADOR DE ESTADÍSTICAS ---
func _calcular_estadisticas_personaje() -> void:
	var m: float = clampf(multiplicador_personaje, 0.5, 1.0)
	var delta_inv: float = 1.0 - m

	# 1. Fuerza/Daño y Retroceso: reducción proporcional directa al multiplicador (m)
	_danios_ataque_final.clear()
	for clave in DANIOS_ATAQUE.keys():
		_danios_ataque_final[clave] = float(DANIOS_ATAQUE[clave]) * m

	_empujes_ataque_final.clear()
	for clave in EMPUJES_ATAQUE.keys():
		var emp_base: Vector2 = EMPUJES_ATAQUE[clave]
		_empujes_ataque_final[clave] = emp_base * m

	_fuerza_golpe_final = fuerza_golpe * m
	_danio_lanzamiento_final = DANIO_LANZAMIENTO * m
	_danio_doble_patada_f1_final = 1.5 * m
	_danio_doble_patada_f2_final = 2.5 * m
	_empuje_doble_patada_f1_final = Vector2(60.0, -240.0) * m
	_danio_hadoken_final = float(DANIOS_ATAQUE.get("ataque_hadoken", 4.0)) * m
	_empuje_hadoken_final = Vector2(320.0, -140.0) * m

	# 2. Velocidad de ataque y Penalización (recovery): compensación inversa controlada
	# - En m = 1.0: velocidad x1.00 (100%), penalización x1.00 (100%) -> estadísticas base exactas
	# - En m = 0.75: velocidad x1.15 (115%), penalización x0.85 (85%)
	# - En m = 0.50: velocidad x1.30 (130%), penalización x0.70 (70%)
	_factor_velocidad_ataque = 1.0 + delta_inv * 0.6
	_factor_penalizacion_ataque = 1.0 - delta_inv * 0.6

	_cooldown_ataque_final_stat = COOLDOWN_ATAQUE * _factor_penalizacion_ataque
	_cooldown_combo_final_stat = COOLDOWN_ATAQUE_FINAL * _factor_penalizacion_ataque
	_cooldown_especial_final_stat = COOLDOWN_ESPECIAL * _factor_penalizacion_ataque

	_duracion_hadoken_final = DURACION_HADOKEN / _factor_velocidad_ataque
	_momento_lanzamiento_hadoken_final = MOMENTO_LANZAMIENTO_HADOKEN / _factor_velocidad_ataque
	_duracion_tatsumaki_final = DURACION_TATSUMAKI / _factor_velocidad_ataque
	_duracion_doble_patada_final = DURACION_DOBLE_PATADA / _factor_velocidad_ataque
	_duracion_embestida_final = DURACION_EMBESTIDA / _factor_velocidad_ataque

func _es_animacion_en_bucle(nombre_anim: String, nombre_origen: String = "") -> bool:
	var anim_lower := nombre_anim.to_lower()
	var origen_lower := nombre_origen.to_lower()
	for item in animaciones_en_bucle:
		var item_lower := item.to_lower()
		if item_lower == anim_lower or (origen_lower != "" and item_lower == origen_lower):
			return true
	return false

func _normalizar_clave_animacion(texto: String) -> String:
	var s := texto.strip_edges().to_lower()
	s = s.replace("-", "_").replace(" ", "_")
	s = s.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ü", "u")
	return s

func _resolver_nombre_animacion(nombre_crudo: String) -> String:
	var limpio := nombre_crudo.strip_edges()
	if limpio == "":
		return limpio
	var norm := _normalizar_clave_animacion(limpio)
	var candidatos: Array[String] = [limpio.to_lower(), norm]
	if "ñ" in norm:
		candidatos.append(norm.replace("ñ", "ni"))
		candidatos.append(norm.replace("ñ", "n"))
	for cand in candidatos:
		for req in ANIMACIONES_REQUERIDAS:
			if req.to_lower() == cand:
				return req
		if ALIAS_ANIMACIONES.has(cand):
			return str(ALIAS_ANIMACIONES[cand])
	return limpio

func _es_nombre_animacion_reconocido(nombre_crudo: String) -> bool:
	var resuelto := _resolver_nombre_animacion(nombre_crudo)
	return resuelto in ANIMACIONES_REQUERIDAS

func _es_archivo_auxiliar_ignorado(nombre_base: String) -> bool:
	var lower := nombre_base.strip_edges().to_lower()
	if lower in ARCHIVOS_UI_IGNORADOS:
		return true
	if lower.begins_with("master_sheet") or lower.begins_with("spritesheet") or lower.begins_with("hoja_") or lower.begins_with("lote_"):
		return true
	return false

func _es_extension_imagen_valida(nombre_archivo: String) -> bool:
	var lower := nombre_archivo.to_lower()
	return lower.ends_with(".png") or lower.ends_with(".jpg") or lower.ends_with(".jpeg") or lower.ends_with(".webp")

func _cargar_textura_desde_ruta(ruta: String) -> Texture2D:
	if ResourceLoader.exists(ruta):
		var tex = load(ruta)
		if tex is Texture2D:
			return tex
	var ruta_fisica: String = ProjectSettings.globalize_path(ruta) if ruta.begins_with("res://") else ruta
	if FileAccess.file_exists(ruta_fisica):
		var img := Image.load_from_file(ruta_fisica)
		if img != null and not img.is_empty():
			return ImageTexture.create_from_image(img)
	return null

func _recortar_spritesheet(textura: Texture2D) -> Array[Texture2D]:
	var frames: Array[Texture2D] = []
	if textura == null:
		return frames

	var ancho_tex: int = textura.get_width()
	var alto_tex: int = textura.get_height()
	if ancho_tex <= 0 or alto_tex <= 0:
		return frames

	var fw: int = tamano_frame.x if tamano_frame.x > 0 else ancho_tex
	var fh: int = tamano_frame.y if tamano_frame.y > 0 else alto_tex

	# Si la textura es menor al tamaño de frame configurado o es un único frame exacto
	if ancho_tex < fw and alto_tex < fh:
		var atlas_unico := AtlasTexture.new()
		atlas_unico.atlas = textura
		atlas_unico.region = Rect2(0, 0, ancho_tex, alto_tex)
		frames.append(atlas_unico)
		return frames

	# Si el alto de la hoja coincide con la tira horizontal pero no es múltiplo de fh,
	# o si la tira horizontal tiene altura distinta a tamano_frame.y, ajustamos al alto de la imagen.
	# Además, si es una tira horizontal (alto == ancho de celda, o ancho es múltiplo exacto del alto),
	# autodetectamos celdas cuadradas (alto x alto) en caso de que el usuario no haya configurado tamano_frame.
	var region_w: int = fw if ancho_tex >= fw else ancho_tex
	var region_h: int = fh if alto_tex >= fh else alto_tex
	if (fw == 64 and fh == 64) or (fw == 64 and fh == 96):
		if alto_tex != fh and ancho_tex >= alto_tex and (ancho_tex % alto_tex == 0):
			region_w = alto_tex
			region_h = alto_tex
	var cols: int = maxi(1, ancho_tex / region_w) if ancho_tex >= region_w else 1
	var rows: int = maxi(1, alto_tex / region_h) if alto_tex >= region_h else 1

	var img: Image = textura.get_image()
	for fila in range(rows):
		for col in range(cols):
			var region := Rect2(col * region_w, fila * region_h, region_w, region_h)
			# Si podemos inspeccionar los píxeles y hay más de 1 celda, descartar celdas 100% transparentes
			if img != null and not img.is_empty() and (rows * cols > 1):
				var sub_img := img.get_region(Rect2i(int(region.position.x), int(region.position.y), int(region.size.x), int(region.size.y)))
				if sub_img != null and sub_img.is_invisible():
					continue
			var atlas := AtlasTexture.new()
			atlas.atlas = textura
			atlas.region = region
			frames.append(atlas)

	if frames.is_empty():
		var atlas_fallback := AtlasTexture.new()
		atlas_fallback.atlas = textura
		atlas_fallback.region = Rect2(0, 0, region_w, region_h)
		frames.append(atlas_fallback)

	return frames

# Duración exacta en segundos de cada animación en el personaje base (jugador.tscn),
# para que sin importar cuántos fotogramas tenga la hoja de un personaje nuevo,
# los tiempos de inicio, impacto, recuperación y encadenamiento de combos sean 100% idénticos.
const DURACIONES_BASE_ANIMACION: Dictionary = {
	"Agarre": 0.40,
	"Dash_Adelante": 0.175,
	"Dash_Atras": 0.25,
	"Golpear": 0.80,
	"Patada": 0.20,
	"Patada_Abajo": 0.20,
	"Patada_Aire": 0.40,
	"Patada_Arriba": 0.40,
	"Punio_Abajo": 0.40,
	"Punio_Aire": 0.20,
	"Punio_Arriba": 0.40,
	"Salto_Adelante": 1.50,
	"Salto_Atras": 1.00,
	"Salto_Subida": 1.80,
	"Shoryuken": 1.00,
	"Stun": 0.60,
	"Tatsumaki": 0.80,
	"Tumbar": 1.00,
}

func _registrar_animacion_en_frames(
	nuevo_frames: SpriteFrames,
	nombre_crudo: String,
	lista_texturas: Array[Texture2D]
) -> void:
	if lista_texturas.is_empty():
		return

	var nombre_canonico := _resolver_nombre_animacion(nombre_crudo)
	var nombres_a_registrar: Array[String] = [nombre_canonico]
	if nombre_crudo != nombre_canonico and not nombres_a_registrar.has(nombre_crudo):
		nombres_a_registrar.append(nombre_crudo)
	# Si el personaje entrega "dash" o "Dash_Adelante" y aún no tiene "Dash_Atras", compartir los frames
	if nombre_canonico == "Dash_Adelante" and not nuevo_frames.has_animation("Dash_Atras"):
		nombres_a_registrar.append("Dash_Atras")

	var fps_base := fps_por_defecto if fps_por_defecto > 0.0 else 5.0
	var num_frames := lista_texturas.size()

	for nombre_destino in nombres_a_registrar:
		var en_bucle := _es_animacion_en_bucle(nombre_destino, nombre_crudo)
		var fps_anim := fps_base
		if DURACIONES_BASE_ANIMACION.has(nombre_destino):
			var duracion_objetivo := float(DURACIONES_BASE_ANIMACION[nombre_destino])
			if duracion_objetivo > 0.0:
				fps_anim = float(num_frames) / duracion_objetivo

		if nuevo_frames.has_animation(nombre_destino):
			nuevo_frames.clear(nombre_destino)
		else:
			nuevo_frames.add_animation(nombre_destino)
		nuevo_frames.set_animation_speed(nombre_destino, fps_anim)
		nuevo_frames.set_animation_loop(nombre_destino, en_bucle)
		for tex in lista_texturas:
			nuevo_frames.add_frame(nombre_destino, tex)

func _cargar_desde_motor_config(ruta_carpeta: String, nuevo_frames: SpriteFrames) -> int:
	var ruta_motor_cfg := ruta_carpeta.path_join("motor_config.json")
	if not FileAccess.file_exists(ruta_motor_cfg):
		return 0
	var arch := FileAccess.open(ruta_motor_cfg, FileAccess.READ)
	if arch == null:
		return 0
	var motor_cfg = JSON.parse_string(arch.get_as_text())
	arch.close()
	if not (motor_cfg is Dictionary):
		return 0

	var sheet_info: Dictionary = motor_cfg.get("spritesheet", {})
	var nombre_sheet := str(sheet_info.get("file", "spritesheet_motor.png"))
	var tex_sheet: Texture2D = null
	for candidato in [nombre_sheet, "spritesheet_motor.png", "spritesheet.png"]:
		if candidato == "":
			continue
		var tex_cand := _cargar_textura_desde_ruta(ruta_carpeta.path_join(candidato))
		if tex_cand != null:
			tex_sheet = tex_cand
			break
	if tex_sheet == null:
		return 0

	var cell_px: int = maxi(1, int(sheet_info.get("cell_px", 256)))
	var cell_w: int = maxi(1, int(sheet_info.get("cell_width", cell_px)))
	var cell_h: int = maxi(1, int(sheet_info.get("cell_height", cell_px)))
	var max_cols: int = maxi(1, tex_sheet.get_width() / cell_w)
	var max_rows: int = maxi(1, tex_sheet.get_height() / cell_h)
	tamano_frame = Vector2i(cell_w, cell_h)

	var anims: Array = motor_cfg.get("animations", [])
	var cargadas: int = 0
	for item in anims:
		if not (item is Dictionary):
			continue
		var anim_name := str(item.get("name", item.get("id", "")))
		var row_idx := int(item.get("row", -1))
		var frame_count := int(item.get("frame_count", 0))
		if anim_name == "" or row_idx < 0 or row_idx >= max_rows:
			continue

		var frames_meta: Array = item.get("frames", [])
		if frame_count <= 0:
			frame_count = frames_meta.size()
		if frame_count <= 0:
			continue

		var nombre_canonico := _resolver_nombre_animacion(anim_name)
		var fps_cfg := float(item.get("fps", fps_por_defecto if fps_por_defecto > 0.0 else 5.0))
		var loop_cfg := bool(item.get("loop", _es_animacion_en_bucle(nombre_canonico, anim_name)))

		var lista_frames: Array[Texture2D] = []
		var lista_duraciones: Array[float] = []
		for i in range(frame_count):
			var col_idx: int = i
			var dur_frame: float = 1.0
			if i < frames_meta.size() and (frames_meta[i] is Dictionary):
				var fm := frames_meta[i] as Dictionary
				col_idx = int(fm.get("column", i))
				dur_frame = float(fm.get("duration", 1.0))
			if col_idx < 0 or col_idx >= max_cols:
				continue
			var atlas := AtlasTexture.new()
			atlas.atlas = tex_sheet
			atlas.region = Rect2(col_idx * cell_w, row_idx * cell_h, cell_w, cell_h)
			lista_frames.append(atlas)
			lista_duraciones.append(dur_frame)

		if not lista_frames.is_empty():
			if nuevo_frames.has_animation(nombre_canonico):
				nuevo_frames.clear(nombre_canonico)
			else:
				nuevo_frames.add_animation(nombre_canonico)
			nuevo_frames.set_animation_speed(nombre_canonico, fps_cfg)
			nuevo_frames.set_animation_loop(nombre_canonico, loop_cfg)
			for idx_f in range(lista_frames.size()):
				nuevo_frames.add_frame(nombre_canonico, lista_frames[idx_f], lista_duraciones[idx_f])
			cargadas += 1
	return cargadas

func _cargar_desde_manifest_y_master_sheet(ruta_carpeta: String, nuevo_frames: SpriteFrames) -> int:
	var ruta_manifest := ruta_carpeta.path_join("manifest.json")
	if not FileAccess.file_exists(ruta_manifest):
		return 0
	var arch := FileAccess.open(ruta_manifest, FileAccess.READ)
	if arch == null:
		return 0
	var manifest = JSON.parse_string(arch.get_as_text())
	arch.close()
	if not (manifest is Dictionary):
		return 0

	var master_info: Dictionary = manifest.get("master_sheet", {})
	var nombre_master := str(master_info.get("file", "master_sheet_180.png"))
	var tex_master: Texture2D = null
	var cols: int = maxi(1, int(master_info.get("columns", 12)))
	var cell_w: int = maxi(1, int(master_info.get("cell_width", 256)))
	var cell_h: int = maxi(1, int(master_info.get("cell_height", 256)))

	for candidato in [nombre_master, "master_sheet_108.png", "master_sheet_180.png", "spritesheet.png"]:
		if candidato == "":
			continue
		var tex_cand := _cargar_textura_desde_ruta(ruta_carpeta.path_join(candidato))
		if tex_cand != null:
			tex_master = tex_cand
			if candidato == "spritesheet.png" and cell_w > 0:
				cols = maxi(1, tex_master.get_width() / cell_w)
			break

	if tex_master == null:
		return 0

	tamano_frame = Vector2i(cell_w, cell_h)

	var anims: Array = manifest.get("animations", [])
	var cargadas: int = 0
	for item in anims:
		if not (item is Dictionary):
			continue
		var anim_id := str(item.get("id", ""))
		var start_f := int(item.get("start_frame", 0))
		var end_f := int(item.get("end_frame", -1))
		if anim_id == "" or start_f <= 0 or end_f < start_f:
			continue
		var nombre_canonico := _resolver_nombre_animacion(anim_id)
		# Si ya fue cargada por motor_config.json, respetar la versión curada del motor
		if nuevo_frames.has_animation(nombre_canonico):
			continue
		var lista_frames: Array[Texture2D] = []
		for f_idx in range(start_f - 1, end_f):
			var col_idx: int = f_idx % cols
			var row_idx: int = f_idx / cols
			var atlas := AtlasTexture.new()
			atlas.atlas = tex_master
			atlas.region = Rect2(col_idx * cell_w, row_idx * cell_h, cell_w, cell_h)
			lista_frames.append(atlas)
		if not lista_frames.is_empty():
			_registrar_animacion_en_frames(nuevo_frames, anim_id, lista_frames)
			cargadas += 1
	return cargadas

func _obtener_frames_de_animacion(frames_src: SpriteFrames, nombre_anim: String) -> Array[Texture2D]:
	var resultado: Array[Texture2D] = []
	if frames_src == null or not frames_src.has_animation(nombre_anim):
		return resultado
	var total := frames_src.get_frame_count(nombre_anim)
	for i in range(total):
		var tex := frames_src.get_frame_texture(nombre_anim, i)
		if tex != null:
			resultado.append(tex)
	return resultado

func _completar_animaciones_faltantes_desde_propias(nuevo_frames: SpriteFrames) -> void:
	if nuevo_frames == null:
		return

	# 1. Agachado: en catálogos compactos (24 animaciones en manifest.json) no viene "crouch" separado;
	# se construye a partir del primer fotograma agachado propio del personaje (Patada_Abajo, Bloqueo_Bajo o Punio_Abajo).
	if not nuevo_frames.has_animation("Agachado"):
		for origen_agachado in ["Patada_Abajo", "Bloqueo_Bajo", "Punio_Abajo"]:
			var f_agachado := _obtener_frames_de_animacion(nuevo_frames, origen_agachado)
			if not f_agachado.is_empty():
				var unico_agachado: Array[Texture2D] = [f_agachado[0]]
				_registrar_animacion_en_frames(nuevo_frames, "Agachado", unico_agachado)
				break

	# 2. Punio_Arriba: en catálogos compactos (24 animaciones en manifest.json) no viene "punch_high" separado;
	# se construye igual que en motor_config.json: Golpear[0] -> Shoryuken[3] (uppercut) -> Golpear[último].
	if not nuevo_frames.has_animation("Punio_Arriba"):
		var f_golpear := _obtener_frames_de_animacion(nuevo_frames, "Golpear")
		var f_shoryuken := _obtener_frames_de_animacion(nuevo_frames, "Shoryuken")
		var f_punio_arriba: Array[Texture2D] = []
		if not f_golpear.is_empty() and not f_shoryuken.is_empty():
			f_punio_arriba.append(f_golpear[0])
			var idx_upper := mini(3, f_shoryuken.size() - 1)
			f_punio_arriba.append(f_shoryuken[idx_upper])
			f_punio_arriba.append(f_golpear[f_golpear.size() - 1])
		elif not f_shoryuken.is_empty():
			var hasta := mini(3, f_shoryuken.size())
			for i in range(hasta):
				f_punio_arriba.append(f_shoryuken[i])
		elif not f_golpear.is_empty():
			f_punio_arriba.append_array(f_golpear)
		if not f_punio_arriba.is_empty():
			_registrar_animacion_en_frames(nuevo_frames, "Punio_Arriba", f_punio_arriba)

	# 3. Bloqueo_Bajo / Bloqueo_Alto
	if not nuevo_frames.has_animation("Bloqueo_Bajo"):
		for origen_bb in ["Agachado", "Punio_Abajo", "Patada_Abajo"]:
			var f_bb := _obtener_frames_de_animacion(nuevo_frames, origen_bb)
			if not f_bb.is_empty():
				var unico_bb: Array[Texture2D] = [f_bb[0]]
				_registrar_animacion_en_frames(nuevo_frames, "Bloqueo_Bajo", unico_bb)
				break

	if not nuevo_frames.has_animation("Bloqueo_Alto"):
		var f_rep := _obtener_frames_de_animacion(nuevo_frames, "Reposo")
		if not f_rep.is_empty():
			var unico_ba: Array[Texture2D] = [f_rep[0]]
			_registrar_animacion_en_frames(nuevo_frames, "Bloqueo_Alto", unico_ba)

	# 4. Dash_Atras / Dash_Adelante / Caminar_Atras
	if not nuevo_frames.has_animation("Dash_Atras"):
		var f_salto_atras := _obtener_frames_de_animacion(nuevo_frames, "Salto_Atras")
		if f_salto_atras.size() > 1:
			var f_da: Array[Texture2D] = []
			for i in range(1, f_salto_atras.size()):
				f_da.append(f_salto_atras[i])
			_registrar_animacion_en_frames(nuevo_frames, "Dash_Atras", f_da)
		else:
			for origen_da in ["Dash_Adelante", "Caminar_Atras", "Caminar_Adelante"]:
				var f_alt := _obtener_frames_de_animacion(nuevo_frames, origen_da)
				if not f_alt.is_empty():
					_registrar_animacion_en_frames(nuevo_frames, "Dash_Atras", f_alt)
					break

	if not nuevo_frames.has_animation("Dash_Adelante"):
		for origen_df in ["Dash_Atras", "Caminar_Adelante"]:
			var f_df := _obtener_frames_de_animacion(nuevo_frames, origen_df)
			if not f_df.is_empty():
				_registrar_animacion_en_frames(nuevo_frames, "Dash_Adelante", f_df)
				break

	if not nuevo_frames.has_animation("Caminar_Atras"):
		var f_cam := _obtener_frames_de_animacion(nuevo_frames, "Caminar_Adelante")
		if not f_cam.is_empty():
			var f_inv: Array[Texture2D] = f_cam.duplicate()
			f_inv.reverse()
			_registrar_animacion_en_frames(nuevo_frames, "Caminar_Atras", f_inv)

func _ajustar_escala_y_posicion_visual(nuevo_frames: SpriteFrames) -> void:
	var nombre_ref := "Reposo" if nuevo_frames.has_animation("Reposo") else ""
	if nombre_ref == "" or nuevo_frames.get_frame_count(nombre_ref) == 0:
		if tamano_frame.y > 0:
			var f_simple: float = ALTURA_VISUAL_OBJETIVO_PX / float(tamano_frame.y)
			_escala_sprite_personaje = Vector2(f_simple, f_simple)
			_posicion_sprite_personaje = POSICION_SPRITE_BASE
			_usar_escala_personalizada = true
			sprite.scale = _escala_sprite_personaje
			sprite.position = _posicion_sprite_personaje
		return

	var tex_ref: Texture2D = nuevo_frames.get_frame_texture(nombre_ref, 0)
	var alto_celda: float = float(tex_ref.get_height()) if tex_ref else float(tamano_frame.y)
	var img_ref: Image = tex_ref.get_image() if tex_ref else null
	var rect_util := Rect2i(0, 0, int(alto_celda), int(alto_celda))
	if img_ref != null and not img_ref.is_empty():
		var u := img_ref.get_used_rect()
		if u.size.y > 10:
			rect_util = u

	# Escalar para que la altura real de los píxeles visibles del personaje sea idéntica a la del personaje base (256 px)
	var factor_escala: float = ALTURA_VISUAL_OBJETIVO_PX / float(rect_util.size.y)
	_escala_sprite_personaje = Vector2(factor_escala, factor_escala)

	# Alinear la planta de los pies del personaje (rect_util.end.y) exactamente con el suelo de la cápsula (Y = +129)
	var offset_pies_desde_centro: float = (float(rect_util.end.y) - alto_celda * 0.5) * factor_escala
	_posicion_sprite_personaje = Vector2(POSICION_SPRITE_BASE.x, PIES_Y_OBJETIVO_LOCAL - offset_pies_desde_centro)
	_usar_escala_personalizada = true
	sprite.scale = _escala_sprite_personaje
	sprite.position = _posicion_sprite_personaje

func _cargar_sprites_personaje() -> void:
	_advertencias_animacion_emitidas.clear()
	if not sprite:
		return

	var ruta_carpeta := carpeta_personaje.strip_edges()
	# Evitar cargar res://assets/sprites/ como carpeta de personaje automática, ya que ahí
	# viven las hojas sueltas no uniformes que ya están armadas a mano en jugador.tscn
	if ruta_carpeta == "" or ruta_carpeta.trim_suffix("/") == "res://assets/sprites":
		return

	var dir := DirAccess.open(ruta_carpeta)
	if dir == null:
		push_warning("Player [ID %d]: No se pudo abrir la carpeta de personaje '%s'. Se conservarán los sprites por defecto." % [player_id, ruta_carpeta])
		return

	# Si la carpeta incluye un archivo opcional config.json (ej. {"tamano_frame": [64, 96], "multiplicador": 0.75}), aplicarlo
	var ruta_config := ruta_carpeta.path_join("config.json")
	if FileAccess.file_exists(ruta_config):
		var arch_cfg := FileAccess.open(ruta_config, FileAccess.READ)
		if arch_cfg:
			var datos_cfg = JSON.parse_string(arch_cfg.get_as_text())
			arch_cfg.close()
			if datos_cfg is Dictionary:
				if datos_cfg.has("tamano_frame") and datos_cfg["tamano_frame"] is Array and datos_cfg["tamano_frame"].size() >= 2:
					tamano_frame = Vector2i(int(datos_cfg["tamano_frame"][0]), int(datos_cfg["tamano_frame"][1]))
				if datos_cfg.has("fps_por_defecto"):
					fps_por_defecto = float(datos_cfg["fps_por_defecto"])
				if datos_cfg.has("multiplicador_personaje"):
					multiplicador_personaje = clampf(float(datos_cfg["multiplicador_personaje"]), 0.5, 1.0)
					_calcular_estadisticas_personaje()

	var hojas_png: Array[String] = []
	var subcarpetas: Array[String] = []

	dir.list_dir_begin()
	var entrada := dir.get_next()
	while entrada != "":
		if not entrada.begins_with(".") and not entrada.ends_with(".import") and not entrada.ends_with(".uid"):
			if dir.current_is_dir():
				if not (entrada.to_lower() in SUBCARPETAS_AUXILIARES_IGNORADAS):
					subcarpetas.append(entrada)
			elif _es_extension_imagen_valida(entrada):
				var nombre_base := entrada.get_basename()
				if not _es_archivo_auxiliar_ignorado(nombre_base):
					hojas_png.append(entrada)
		entrada = dir.get_next()
	dir.list_dir_end()

	hojas_png.sort()
	subcarpetas.sort()

	# Respaldar las animaciones originales de jugador.tscn para conservar cualquiera que no venga en la carpeta
	var frames_base: SpriteFrames = sprite.sprite_frames
	var nuevo_frames := SpriteFrames.new()
	if nuevo_frames.has_animation("default"):
		nuevo_frames.remove_animation("default")

	# 1. Priorizar motor_config.json + spritesheet_motor.png (contiene las 26 animaciones completas del motor)
	var animaciones_motor: int = _cargar_desde_motor_config(ruta_carpeta, nuevo_frames)
	var animaciones_cargadas: int = animaciones_motor

	# 2. Complementar o cargar desde manifest.json + master_sheet_*.png
	animaciones_cargadas += _cargar_desde_manifest_y_master_sheet(ruta_carpeta, nuevo_frames)

	# 3. Si no había hojas maestras pero existe qa/animaciones, cargar las tiras desde qa/animaciones
	if animaciones_cargadas == 0:
		var ruta_qa_anims := ruta_carpeta.path_join("qa/animaciones")
		var dir_qa := DirAccess.open(ruta_qa_anims)
		if dir_qa != null:
			var archivos_qa: Array[String] = []
			dir_qa.list_dir_begin()
			var arch_qa := dir_qa.get_next()
			while arch_qa != "":
				if not dir_qa.current_is_dir() and not arch_qa.begins_with(".") and not arch_qa.ends_with(".import") and _es_extension_imagen_valida(arch_qa):
					archivos_qa.append(arch_qa)
				arch_qa = dir_qa.get_next()
			dir_qa.list_dir_end()
			archivos_qa.sort()
			for archivo_qa in archivos_qa:
				var tex_qa := _cargar_textura_desde_ruta(ruta_qa_anims.path_join(archivo_qa))
				if tex_qa != null:
					var frames_qa := _recortar_spritesheet(tex_qa)
					if not frames_qa.is_empty():
						_registrar_animacion_en_frames(nuevo_frames, archivo_qa.get_basename(), frames_qa)
						animaciones_cargadas += 1

	# 4. Caso A: Hojas de sprites (spritesheets) individuales en la carpeta (ej. idle.png, Reposo.png, Punio_Arriba.png).
	# Se cargan siempre que su nombre corresponda a una animación (permitiendo añadir o sobreescribir animaciones sueltas)
	# o cuando la carpeta no usa hojas maestras (animaciones_cargadas == 0).
	var tenia_hoja_maestra := (animaciones_cargadas > 0)
	for archivo_png in hojas_png:
		var nombre_anim := archivo_png.get_basename()
		if tenia_hoja_maestra and not _es_nombre_animacion_reconocido(nombre_anim):
			continue
		var ruta_png := ruta_carpeta.path_join(archivo_png)
		var textura := _cargar_textura_desde_ruta(ruta_png)
		if textura == null:
			push_warning("Player [ID %d]: No se pudo cargar la hoja de sprites '%s'." % [player_id, ruta_png])
			continue
		var fotogramas := _recortar_spritesheet(textura)
		if not fotogramas.is_empty():
			_registrar_animacion_en_frames(nuevo_frames, nombre_anim, fotogramas)
			animaciones_cargadas += 1

	# 5. Caso B: Subcarpetas por animación con PNGs sueltos (ej. carpeta_personaje/Agachado/frame_001.png).
	# Se cargan también aunque exista manifest.json o motor_config.json si el nombre de la subcarpeta es una animación válida.
	for sub in subcarpetas:
		if tenia_hoja_maestra and not _es_nombre_animacion_reconocido(sub):
			continue
		var ruta_sub := ruta_carpeta.path_join(sub)
		var dir_sub := DirAccess.open(ruta_sub)
		if dir_sub == null:
			continue
		var archivos_frames: Array[String] = []
		dir_sub.list_dir_begin()
		var arch := dir_sub.get_next()
		while arch != "":
			if not dir_sub.current_is_dir() and not arch.begins_with(".") and not arch.ends_with(".import") and _es_extension_imagen_valida(arch):
				archivos_frames.append(arch)
			arch = dir_sub.get_next()
		dir_sub.list_dir_end()
		archivos_frames.sort()

		var lista_tex: Array[Texture2D] = []
		for arch_frame in archivos_frames:
			var tex_frame := _cargar_textura_desde_ruta(ruta_sub.path_join(arch_frame))
			if tex_frame != null:
				if tex_frame.get_width() > tamano_frame.x and tamano_frame.x > 0 and archivos_frames.size() == 1 and tex_frame.get_width() > tex_frame.get_height():
					lista_tex.append_array(_recortar_spritesheet(tex_frame))
				else:
					var atlas_f := AtlasTexture.new()
					atlas_f.atlas = tex_frame
					atlas_f.region = Rect2(0, 0, tex_frame.get_width(), tex_frame.get_height())
					lista_tex.append(atlas_f)
		if not lista_tex.is_empty():
			_registrar_animacion_en_frames(nuevo_frames, sub, lista_tex)
			animaciones_cargadas += 1

	if animaciones_cargadas == 0:
		push_warning("Player [ID %d]: La carpeta de personaje '%s' está vacía o no contiene animaciones PNG válidas. Se usarán los sprites base." % [player_id, ruta_carpeta])
		return

	# 6. Sintetizar cualquier animación requerida faltante (como Agachado o Punio_Arriba en catálogos compactos de 24 animaciones)
	# usando los propios fotogramas del personaje antes de recurrir a las animaciones base por defecto.
	_completar_animaciones_faltantes_desde_propias(nuevo_frames)

	# Completar con las animaciones del personaje base cualquier animación que falte en la carpeta,
	# emitiendo push_warning para avisar qué animación faltó sin dejar al personaje invisible
	for anim_req in ANIMACIONES_REQUERIDAS:
		if not nuevo_frames.has_animation(anim_req):
			push_warning("Player [ID %d]: Falta la animación '%s' en la carpeta '%s'. Se usará la animación base como respaldo." % [player_id, anim_req, ruta_carpeta])
			if frames_base and frames_base.has_animation(anim_req):
				nuevo_frames.add_animation(anim_req)
				nuevo_frames.set_animation_speed(anim_req, frames_base.get_animation_speed(anim_req))
				nuevo_frames.set_animation_loop(anim_req, frames_base.get_animation_loop(anim_req))
				for idx in range(frames_base.get_frame_count(anim_req)):
					nuevo_frames.add_frame(anim_req, frames_base.get_frame_texture(anim_req, idx), frames_base.get_frame_duration(anim_req, idx))

	if animaciones_motor > 0:
		usar_spriteframes_personalizados(nuevo_frames, 1.39)
	else:
		sprite.sprite_frames = nuevo_frames
		_ajustar_escala_y_posicion_visual(nuevo_frames)

func _inicializar_hitboxes() -> void:
	_hitboxes_registradas.clear()
	for clave in NODOS_HITBOX.keys():
		var nombre_nodo: String = NODOS_HITBOX[clave]
		var area := get_node_or_null(nombre_nodo) as Area2D
		if area == null:
			continue
		var col := area.get_node_or_null("HitboxArea") as CollisionShape2D
		if col == null:
			continue
		_hitboxes_registradas[clave] = [area, col]
		if not area.area_entered.is_connected(_on_hitbox_area_entered):
			area.area_entered.connect(_on_hitbox_area_entered)

func _aplicar_direccion_hitboxes(dir_x: float) -> void:
	for par in _hitboxes_registradas.values():
		var area: Area2D = par[0]
		if area:
			area.scale.x = dir_x

func desactivar_todas_hitboxes() -> void:
	for par in _hitboxes_registradas.values():
		var col: CollisionShape2D = par[1]
		if col:
			col.set_deferred("disabled", true)

func activar_hitbox(tipo: String) -> void:
	desactivar_todas_hitboxes()
	var claves: Array = []
	if PERFILES_HITBOX.has(tipo):
		claves = PERFILES_HITBOX[tipo]
	elif _hitboxes_registradas.has(tipo):
		claves = [tipo]
	for clave in claves:
		if _hitboxes_registradas.has(clave):
			var col: CollisionShape2D = _hitboxes_registradas[clave][1]
			if col:
				col.set_deferred("disabled", false)

func _hitbox_para_estado(estado: String) -> String:
	match estado:
		"ataque_golpe":
			return "PUNIO"
		"ataque_punio_arriba", "ataque_combo_punio_2":
			return "PUNIO_ARRIBA"
		"ataque_combo_punio_3", "ataque_combo_aba_3":
			return "COMBO_PUNIO_FIN"
		"ataque_punio_abajo":
			return "PUNIO_ABAJO"
		"ataque_aire_punio":
			return "PUNIO_AIRE"
		"ataque_patada", "ataque_combo_patada_2", "ataque_combo_patada_3":
			return "PATADA"
		"ataque_patada_arriba":
			return "PATADA_ARRIBA"
		"ataque_combo_aab_3":
			return "COMBO_PATADA_ALTA"
		"ataque_patada_abajo", "ataque_combo_aba_2":
			return "PATADA_ABAJO"
		"ataque_aire_patada":
			return "PATADA_AIRE"
		"intentar_agarre":
			return "AGARRE"
		"ataque_especial":
			return "SHORYUKEN"
		"ataque_abajo_arriba":
			return "COMBO_ABAJO_ARRIBA"
		"ataque_tatsumaki":
			return "TATSUMAKI"
		"ataque_embestida":
			return "EMBESTIDA"
		"ataque_doble_patada":
			return "COMBO_PATADA_ALTA" if _fase_doble_patada <= 1 else "PATADA_AIRE"
	return "PUNIO"

func _actualizar_hurtbox() -> void:
	if estado_actual in ["derrota", "en_suelo"] or _tiempo_invulnerable_rebote > 0.0:
		if hurtbox_estandar_collision: hurtbox_estandar_collision.disabled = true
		if hurtbox_baja_collision: hurtbox_baja_collision.disabled = true
		return
	var esta_agachado = estado_actual in ["agachado", "bloqueo_bajo", "ataque_punio_abajo", "ataque_patada_abajo"]
	if hurtbox_estandar_collision:
		hurtbox_estandar_collision.disabled = esta_agachado
	if hurtbox_baja_collision:
		hurtbox_baja_collision.disabled = not esta_agachado

func _simular_entrada_nucleo2() -> void:
	if not controles_habilitados:
		input_nucleo2["move_x"] = 0
		input_nucleo2["move_y"] = 0
		input_nucleo2["salto"] = false
		input_nucleo2["punch"] = false
		input_nucleo2["kick"] = false
		input_nucleo2["block"] = false
		input_nucleo2["grab"] = false
		return
	# Con N2 presente, la unica fuente de entrada es su reporte. El InputMap
	# local solo se usa como respaldo si el autoload no esta disponible.
	if _n2_disponible:
		return

	input_nucleo2["move_x"] = Input.get_axis(accion_izquierda, accion_derecha)
	
	var move_y = 0
	if Input.is_action_pressed(accion_arriba): move_y = 1
	elif Input.is_action_pressed(accion_abajo): move_y = -1
	input_nucleo2["move_y"] = move_y
	
	input_nucleo2["salto"] = Input.is_action_just_pressed(accion_salto)
	input_nucleo2["punch"] = Input.is_action_just_pressed(accion_golpe)
	input_nucleo2["kick"] = Input.is_action_just_pressed(accion_patada)
	input_nucleo2["block"] = Input.is_action_pressed(accion_bloqueo)
	input_nucleo2["grab"] = Input.is_action_just_pressed(accion_agarre)
	
	var ahora := float(Time.get_ticks_msec())
	if estado_actual not in ["intentar_agarre", "agarrando"]:
		if Input.is_action_just_pressed(accion_abajo):
			if ahora - _tiempo_ultima_derecha <= VENTANA_ESPECIAL_MS:
				_tiempo_derecha_antes_de_abajo = _tiempo_ultima_derecha
			if ahora - _tiempo_ultima_izquierda <= VENTANA_ESPECIAL_MS:
				_tiempo_izquierda_antes_de_abajo = _tiempo_ultima_izquierda
			_tiempo_ultimo_abajo = ahora
		elif Input.is_action_pressed(accion_abajo) and _tiempo_ultimo_abajo > 0.0:
			# Solo mantiene vivo el tiempo si la pulsación empezó fuera del agarre
			_tiempo_ultimo_abajo = ahora

		if Input.is_action_just_pressed(accion_arriba):
			if ahora - _tiempo_ultimo_abajo <= VENTANA_ESPECIAL_MS:
				_tiempo_abajo_antes_de_arriba = _tiempo_ultimo_abajo
			_tiempo_ultimo_arriba = ahora

		if Input.is_action_just_pressed(accion_izquierda):
			if ahora - _tiempo_ultima_izquierda <= VENTANA_DOBLE_TOQUE_MS and _tiempo_ultimo_abajo < _tiempo_ultima_izquierda:
				_doble_toque_pendiente = -1.0
				_tiempo_ultima_izquierda = -1000.0
			else:
				_tiempo_ultima_izquierda = ahora
		if Input.is_action_just_pressed(accion_derecha):
			if ahora - _tiempo_ultima_derecha <= VENTANA_DOBLE_TOQUE_MS and _tiempo_ultimo_abajo < _tiempo_ultima_derecha:
				_doble_toque_pendiente = 1.0
				_tiempo_ultima_derecha = -1000.0
			else:
				_tiempo_ultima_derecha = ahora

func _actualizar_buffer_entrada(delta: float) -> void:
	for accion in _buffers_entrada.keys():
		var restante := float(_buffers_entrada[accion])
		if restante <= 0.0:
			continue
		_buffers_entrada[accion] = maxf(0.0, restante - delta)

func _buffer_activo(accion: String) -> bool:
	return float(_buffers_entrada.get(accion, 0.0)) > 0.0

func _consumir_buffer(accion: String) -> void:
	_buffers_entrada[accion] = 0.0

func recibir_reporte_entrada(reporte_raw: Variant) -> void:
	if not controles_habilitados:
		return
	var reporte: Dictionary = {}
	if typeof(reporte_raw) == TYPE_STRING:
		var parsed = JSON.parse_string(reporte_raw)
		if typeof(parsed) == TYPE_DICTIONARY:
			reporte = parsed
		else:
			return
	elif typeof(reporte_raw) == TYPE_DICTIONARY:
		reporte = reporte_raw
	else:
		return

	if int(reporte.get("player_id", -1)) != player_id:
		return

	var estado: Variant = reporte.get("state", {})
	if typeof(estado) != TYPE_DICTIONARY:
		return

	_n2_disponible = true
	var move_x := int(estado.get("move_x", 0))
	var move_y := int(estado.get("move_y", 0))
	var punch_held := bool(estado.get("punch", false))
	var kick_held := bool(estado.get("kick", false))
	var block_held := bool(estado.get("block", false))

	# Los flancos reales salen del snapshot interno de N2. Asi no se pierde una
	# pulsacion rapida aunque el estado mantenido ya haya vuelto a false, y el
	# salto/agarre no necesitan extenderse en el contrato JSON v3.
	var n2_core = get_node_or_null("/root/N2InputCore")
	var snapshot: Dictionary = {}
	if n2_core and n2_core.has_method("get_last_snapshot"):
		snapshot = n2_core.get_last_snapshot(player_id)
	var flancos: Dictionary = snapshot.get("pressed", {})
	var jump_pressed := bool(flancos.get("jump", false))
	var grab_pressed := bool(flancos.get("grab", false))
	var punch_pressed := bool(flancos.get("punch", false))
	var kick_pressed := bool(flancos.get("kick", false))
	if snapshot.is_empty():
		# Respaldo por si el consumidor se conecta antes del primer reporte.
		punch_pressed = punch_held and not bool(_estado_previo_n2.get("punch", false))
		kick_pressed = kick_held and not bool(_estado_previo_n2.get("kick", false))

	var ahora := float(Time.get_ticks_msec())
	var prev_move_x := int(_estado_previo_n2.get("move_x", 0))
	var prev_move_y := int(_estado_previo_n2.get("move_y", 0))

	input_nucleo2["move_x"] = move_x
	input_nucleo2["move_y"] = move_y
	input_nucleo2["salto"] = jump_pressed
	input_nucleo2["punch"] = punch_pressed
	input_nucleo2["kick"] = kick_pressed
	input_nucleo2["block"] = block_held
	input_nucleo2["grab"] = grab_pressed

	# Registrar la intencion en el buffer para no perderla durante un ataque,
	# bloqueo o recuperacion.
	if jump_pressed and is_on_floor():
		_buffers_entrada["salto"] = BUFFER_ENTRADA
	if punch_pressed:
		_buffers_entrada["punch"] = maxf(float(_buffers_entrada["punch"]), BUFFER_ENTRADA)
	if kick_pressed:
		_buffers_entrada["kick"] = maxf(float(_buffers_entrada["kick"]), BUFFER_ENTRADA)
	if grab_pressed:
		_buffers_entrada["grab"] = maxf(float(_buffers_entrada["grab"]), BUFFER_ENTRADA)

	if estado_actual not in ["intentar_agarre", "agarrando"]:
		if move_y == -1 and prev_move_y != -1:
			if ahora - _tiempo_ultima_derecha <= VENTANA_ESPECIAL_MS:
				_tiempo_derecha_antes_de_abajo = _tiempo_ultima_derecha
			if ahora - _tiempo_ultima_izquierda <= VENTANA_ESPECIAL_MS:
				_tiempo_izquierda_antes_de_abajo = _tiempo_ultima_izquierda
			_tiempo_ultimo_abajo = ahora
		elif move_y == -1 and _tiempo_ultimo_abajo > 0.0:
			# Solo mantiene vivo el tiempo si la pulsación empezó fuera del agarre
			_tiempo_ultimo_abajo = ahora

		if move_y == 1 and prev_move_y != 1:
			if ahora - _tiempo_ultimo_abajo <= VENTANA_ESPECIAL_MS:
				_tiempo_abajo_antes_de_arriba = _tiempo_ultimo_abajo
			_tiempo_ultimo_arriba = ahora

		if move_x == -1 and prev_move_x != -1:
			_tiempo_ultima_izquierda = ahora
		elif move_x == 1 and prev_move_x != 1:
			_tiempo_ultima_derecha = ahora

		var cmd = reporte.get("command_detected", null)
		if typeof(cmd) == TYPE_STRING and cmd != "":
			if cmd in ["COMBO_DOWN_UP_A", "ABAJO_ARRIBA"] and _tiempo_abajo_antes_de_arriba <= 0.0:
				pass
			else:
				_comando_n2_pendiente = cmd
				if cmd == "DASH_LEFT":
					_doble_toque_pendiente = -1.0
				elif cmd == "DASH_RIGHT":
					_doble_toque_pendiente = 1.0

	_estado_previo_n2 = {
		"move_x": move_x,
		"move_y": move_y,
		"punch": punch_held,
		"kick": kick_held
	}

# --- DASH ---
func _detectar_dash(mirando_derecha: bool) -> bool:
	if _doble_toque_pendiente == 0.0:
		return false
	var direccion := _doble_toque_pendiente
	_doble_toque_pendiente = 0.0
	_iniciar_dash(direccion, mirando_derecha)
	return true

func _iniciar_dash(direccion: float, mirando_derecha: bool) -> void:
	_sfx("dash")
	var hacia_adelante := (direccion > 0.0) == mirando_derecha
	_direccion_dash = direccion
	_tiempo_dash = DURACION_DASH
	_reset_combo()
	desactivar_todas_hitboxes()
	if hacia_adelante:
		estado_actual = "dash_adelante"
		velocity.x = VELOCIDAD_DASH_ADELANTE * direccion
		actualizar_animacion("Dash_Adelante")
	else:
		estado_actual = "dash_atras"
		velocity.x = VELOCIDAD_DASH_ATRAS * direccion
		actualizar_animacion("Dash_Atras")

func _procesar_dash(delta: float) -> void:
	if estado_actual == "dash_adelante" and input_nucleo2["kick"]:
		var mirando_derecha := _direccion_dash > 0.0
		if _detectar_especiales(mirando_derecha, true) == "embestida":
			_iniciar_ataque_embestida(mirando_derecha)
			return

	_tiempo_dash -= delta
	var velocidad := VELOCIDAD_DASH_ADELANTE if estado_actual == "dash_adelante" else VELOCIDAD_DASH_ATRAS
	velocity.x = _direccion_dash * velocidad
	if not is_on_floor():
		velocity += get_gravity() * delta
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _tiempo_dash <= 0.0:
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")

# --- ESPECIALES ---
func _puede_iniciar_ataque() -> bool:
	return _cooldown_ataque <= 0.0

func _limpiar_movimientos_especiales() -> void:
	_tiempo_ultimo_abajo = -1000.0
	_tiempo_ultimo_arriba = -1000.0
	_tiempo_abajo_antes_de_arriba = -1000.0
	_tiempo_ultima_izquierda = -1000.0
	_tiempo_ultima_derecha = -1000.0
	_tiempo_izquierda_antes_de_abajo = -1000.0
	_tiempo_derecha_antes_de_abajo = -1000.0
	_doble_toque_pendiente = 0.0
	_comando_n2_pendiente = ""

func _detectar_especiales(mirando_derecha: bool, ignorar_cooldown: bool = false) -> String:
	if not ignorar_cooldown and not _puede_iniciar_ataque():
		return ""

	if _comando_n2_pendiente != "":
		var cmd := _comando_n2_pendiente
		match cmd:
			"SPECIAL_ATTACK_1", "COMBO_LEFT_RIGHT_A", "HADOKEN":
				_limpiar_movimientos_especiales()
				return "hadoken"
			"SPECIAL_ATTACK_2", "SHORYUKEN":
				_limpiar_movimientos_especiales()
				return "shoryuken"
			"COMBO_DOWN_UP_A", "ABAJO_ARRIBA":
				_limpiar_movimientos_especiales()
				return "abajo_arriba"
			"COMBO_DOWN_RIGHT_B", "DOBLE_PATADA":
				_limpiar_movimientos_especiales()
				return "doble_patada"
			"COMBO_RIGHT_DOWN_RIGHT_B", "EMBESTIDA":
				_limpiar_movimientos_especiales()
				return "embestida"
			"TATSUMAKI":
				_limpiar_movimientos_especiales()
				return "tatsumaki"

	var ahora := float(Time.get_ticks_msec())
	var move_x: float = float(input_nucleo2["move_x"])
	var move_y: int = int(input_nucleo2["move_y"])

	# ABAJO ARRIBA + A
	var abajo_arriba_reciente := (
		ahora - _tiempo_abajo_antes_de_arriba <= VENTANA_ESPECIAL_MS
		and ahora - _tiempo_ultimo_arriba <= VENTANA_ESPECIAL_MS
		and _tiempo_ultimo_arriba >= _tiempo_abajo_antes_de_arriba
	)
	if abajo_arriba_reciente and input_nucleo2["punch"]:
		_limpiar_movimientos_especiales()
		return "abajo_arriba"

	if absf(move_x) < 0.2:
		return ""
	var direccion_adelante := 1.0 if mirando_derecha else -1.0
	var moviendo_adelante := signf(move_x) == signf(direccion_adelante)
	var moviendo_derecha := move_x > 0.0

	var tiempo_atras := _tiempo_ultima_izquierda if mirando_derecha else _tiempo_ultima_derecha
	var atras_reciente := ahora - tiempo_atras <= VENTANA_ESPECIAL_MS
	var abajo_reciente := ahora - _tiempo_ultimo_abajo <= VENTANA_ESPECIAL_MS

	var tiempo_adelante_antes_abajo := _tiempo_derecha_antes_de_abajo if mirando_derecha else _tiempo_izquierda_antes_de_abajo
	var adelante_antes_abajo_reciente := (
		ahora - tiempo_adelante_antes_abajo <= VENTANA_ESPECIAL_MS
		and _tiempo_ultimo_abajo >= tiempo_adelante_antes_abajo
	)
	var derecha_antes_abajo_reciente := (
		ahora - _tiempo_derecha_antes_de_abajo <= VENTANA_ESPECIAL_MS
		and _tiempo_ultimo_abajo >= _tiempo_derecha_antes_de_abajo
	)

	if input_nucleo2["kick"] and (moviendo_adelante or moviendo_derecha):
		if abajo_reciente and (adelante_antes_abajo_reciente or (moviendo_derecha and derecha_antes_abajo_reciente)):
			_limpiar_movimientos_especiales()
			return "embestida"
		if abajo_reciente:
			_limpiar_movimientos_especiales()
			return "doble_patada"
		if moviendo_adelante and atras_reciente:
			_limpiar_movimientos_especiales()
			return "tatsumaki"

	if input_nucleo2["punch"] and moviendo_adelante:
		if atras_reciente and (not abajo_reciente or tiempo_atras >= _tiempo_ultimo_abajo):
			_limpiar_movimientos_especiales()
			return "hadoken"
		if abajo_reciente:
			_limpiar_movimientos_especiales()
			return "shoryuken"

	return ""

func _en_combo_basico_cancelable() -> bool:
	var estados_combo_basico := [
		"ataque_golpe", "ataque_combo_punio_2", "ataque_combo_punio_3",
		"ataque_combo_aba_2", "ataque_combo_aba_3", "ataque_combo_aab_3",
		"ataque_patada", "ataque_combo_patada_2", "ataque_combo_patada_3",
	]
	return estado_actual in estados_combo_basico or (_tiempo_combo > 0.0 and _combo_paso > 0)

func _intentar_ejecutar_especial(mirando_derecha: bool, permitir_cancelar_combo: bool = false) -> bool:
	match _detectar_especiales(mirando_derecha, permitir_cancelar_combo):
		"hadoken":
			_iniciar_ataque_hadoken(mirando_derecha)
			return true
		"tatsumaki":
			_iniciar_ataque_tatsumaki(mirando_derecha)
			return true
		"shoryuken":
			_iniciar_ataque_especial(mirando_derecha)
			return true
		"doble_patada":
			_iniciar_ataque_doble_patada(mirando_derecha)
			return true
		"embestida":
			_iniciar_ataque_embestida(mirando_derecha)
			return true
		"abajo_arriba":
			_iniciar_ataque_abajo_arriba(mirando_derecha)
			return true
	return false

func _iniciar_ataque_especial(mirando_derecha: bool) -> void:
	estado_actual = "ataque_especial"
	_golpe_conectado_en_ataque = false
	_ataque_aereo_usado = false
	_castigo_shoryuken_pendiente = true
	_reset_combo()
	var direccion := 1.0 if mirando_derecha else -1.0
	_aplicar_direccion_hitboxes(direccion)
	velocity = Vector2(IMPULSO_ESPECIAL_X * direccion, IMPULSO_ESPECIAL_Y)
	actualizar_animacion("Shoryuken")
	activar_hitbox("SHORYUKEN")
	_sfx("ascending_special")

# --- ABAJO DERECHA + B: DOBLE PATADA HACIA ARRIBA ---
func _iniciar_ataque_doble_patada(mirando_derecha: bool) -> void:
	estado_actual = "ataque_doble_patada"
	_golpe_conectado_en_ataque = false
	_reset_combo()
	_direccion_doble_patada = 1.0 if mirando_derecha else -1.0
	_aplicar_direccion_hitboxes(_direccion_doble_patada)
	_tiempo_doble_patada = _duracion_doble_patada_final
	_fase_doble_patada = 1
	velocity = Vector2(_direccion_doble_patada * 160.0, -270.0)
	actualizar_animacion("Patada_Arriba", true)
	activar_hitbox("COMBO_PATADA_ALTA")
	_sfx("kick")

func _procesar_ataque_doble_patada(delta: float) -> void:
	_tiempo_doble_patada -= delta
	if _fase_doble_patada == 1 and _tiempo_doble_patada <= _duracion_doble_patada_final * 0.55:
		_fase_doble_patada = 2
		_golpe_conectado_en_ataque = false
		velocity = Vector2(_direccion_doble_patada * 120.0, -340.0)
		actualizar_animacion("Patada_Aire", true)
		activar_hitbox("PATADA_AIRE")
	if not is_on_floor():
		velocity += get_gravity() * delta
	velocity.x = move_toward(velocity.x, 0.0, 260.0 * delta)
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _tiempo_doble_patada <= 0.0 and is_on_floor():
		if not _golpe_conectado_en_ataque and _fase_doble_patada == 2:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
		desactivar_todas_hitboxes()
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		_cooldown_ataque = _cooldown_combo_final_stat

# --- DERECHA ABAJO DERECHA + B: EMBESTIDA ROMPE-GUARDIA (MAREO) ---
func _iniciar_ataque_embestida(mirando_derecha: bool) -> void:
	estado_actual = "ataque_embestida"
	_golpe_conectado_en_ataque = false
	_reset_combo()
	_direccion_embestida = 1.0 if mirando_derecha else -1.0
	_aplicar_direccion_hitboxes(_direccion_embestida)
	_tiempo_embestida = _duracion_embestida_final
	velocity = Vector2(_direccion_embestida * VELOCIDAD_EMBESTIDA, 0.0)
	actualizar_animacion("Dash_Adelante", true)
	activar_hitbox("EMBESTIDA")
	_sfx("kick")

func _procesar_ataque_embestida(delta: float) -> void:
	_tiempo_embestida -= delta
	if _golpe_conectado_en_ataque:
		velocity.x = move_toward(velocity.x, 0.0, 2200.0 * delta)
		if _tiempo_embestida > 0.12:
			_tiempo_embestida = 0.12
	else:
		velocity.x = _direccion_embestida * VELOCIDAD_EMBESTIDA
	if not is_on_floor():
		velocity += get_gravity() * delta
	else:
		velocity.y = 0.0
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _tiempo_embestida <= 0.0:
		if not _golpe_conectado_en_ataque:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
		desactivar_todas_hitboxes()
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		_cooldown_ataque = _cooldown_especial_final_stat

# --- ABAJO ARRIBA: PUÑO FUERTE HACIA ARRIBA CON RETROCESO AL EJECUTOR ---
func _iniciar_ataque_abajo_arriba(mirando_derecha: bool) -> void:
	estado_actual = "ataque_abajo_arriba"
	_golpe_conectado_en_ataque = false
	_ataque_aereo_usado = false
	_reset_combo()
	_direccion_abajo_arriba = 1.0 if mirando_derecha else -1.0
	_aplicar_direccion_hitboxes(_direccion_abajo_arriba)
	_tiempo_abajo_arriba = 0.0
	_retroceso_abajo_arriba_aplicado = false
	velocity = Vector2.ZERO
	actualizar_animacion("Shoryuken", true)
	activar_hitbox("COMBO_ABAJO_ARRIBA")
	_sfx("ascending_special")

func _aplicar_retroceso_abajo_arriba() -> void:
	if _retroceso_abajo_arriba_aplicado:
		return
	_retroceso_abajo_arriba_aplicado = true
	velocity = Vector2(-_direccion_abajo_arriba * IMPULSO_ABAJO_ARRIBA_RETROCESO_X, IMPULSO_ABAJO_ARRIBA_Y)

func _procesar_ataque_abajo_arriba(delta: float) -> void:
	_tiempo_abajo_arriba += delta
	if not _retroceso_abajo_arriba_aplicado and (_tiempo_abajo_arriba >= 0.04 or _golpe_conectado_en_ataque):
		_aplicar_retroceso_abajo_arriba()
	if _retroceso_abajo_arriba_aplicado:
		if not is_on_floor():
			velocity += get_gravity() * delta
		velocity.x = move_toward(velocity.x, 0.0, 220.0 * delta)
		if velocity.y >= 0.0:
			desactivar_todas_hitboxes()
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _retroceso_abajo_arriba_aplicado and is_on_floor() and velocity.y >= 0.0 and _tiempo_abajo_arriba > 0.12:
		if not _golpe_conectado_en_ataque:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
		desactivar_todas_hitboxes()
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		_cooldown_ataque = _cooldown_combo_final_stat

func _intentar_ataque_aereo() -> bool:
	if _ataque_aereo_usado:
		return false
	if input_nucleo2["punch"]:
		_ataque_aereo_usado = true
		_golpe_conectado_en_ataque = false
		_reset_combo()
		estado_actual = "ataque_aire_punio"
		actualizar_animacion("Punio_Aire", true)
		activar_hitbox("PUNIO_AIRE")
		_sfx("punch")
		return true
	elif input_nucleo2["kick"]:
		_ataque_aereo_usado = true
		_golpe_conectado_en_ataque = false
		_reset_combo()
		estado_actual = "ataque_aire_patada"
		actualizar_animacion("Patada_Aire", true)
		activar_hitbox("PATADA_AIRE")
		_sfx("kick")
		return true
	return false

func _procesar_ataque_especial(delta: float) -> void:
	if not is_on_floor():
		velocity += get_gravity() * delta
		if not _ataque_aereo_usado and _intentar_ataque_aereo():
			move_and_slide()
			_aplicar_limites_camara()
			_resolver_pushbox()
			return
	velocity.x = move_toward(velocity.x, 0.0, 120.0 * delta)
	if velocity.y >= 0.0:
		desactivar_todas_hitboxes()
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if is_on_floor() and velocity.y >= 0.0:
		if not _golpe_conectado_en_ataque:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		_cooldown_ataque = _cooldown_especial_final_stat
		_castigo_shoryuken_pendiente = false

# --- HADOKEN ---
func _iniciar_ataque_hadoken(mirando_derecha: bool) -> void:
	estado_actual = "ataque_hadoken"
	_reset_combo()
	_direccion_hadoken = 1.0 if mirando_derecha else -1.0
	_proyectil_lanzado = false
	_tiempo_hadoken = _duracion_hadoken_final
	velocity.x = 0.0
	desactivar_todas_hitboxes()
	actualizar_animacion("Hadoken")

func _procesar_ataque_hadoken(delta: float) -> void:
	_tiempo_hadoken -= delta
	velocity.x = 0.0
	if not is_on_floor():
		velocity += get_gravity() * delta
	if not _proyectil_lanzado and _tiempo_hadoken <= _duracion_hadoken_final - _momento_lanzamiento_hadoken_final:
		_proyectil_lanzado = true
		_lanzar_proyectil_hadoken()
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _tiempo_hadoken <= 0.0:
		desactivar_todas_hitboxes()
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		_cooldown_ataque = _cooldown_especial_final_stat

func _lanzar_proyectil_hadoken() -> void:
	var proyectil = ESCENA_PROYECTIL_HADOKEN.instantiate()
	proyectil.dueno = self
	proyectil.dueno_id = player_id
	proyectil.direccion = _direccion_hadoken
	proyectil.dano = _danio_hadoken_final
	proyectil.empuje = _empuje_hadoken_final
	get_parent().add_child(proyectil)
	proyectil.global_position = global_position + Vector2(100.0 * _direccion_hadoken, -40.0)
	_sfx("projectile")

# --- TATSUMAKI ---
func _iniciar_ataque_tatsumaki(mirando_derecha: bool) -> void:
	estado_actual = "ataque_tatsumaki"
	_golpe_conectado_en_ataque = false
	_reset_combo()
	_direccion_tatsumaki = 1.0 if mirando_derecha else -1.0
	_aplicar_direccion_hitboxes(_direccion_tatsumaki)
	_tiempo_tatsumaki = _duracion_tatsumaki_final
	velocity = Vector2(_direccion_tatsumaki * VELOCIDAD_TATSUMAKI, 0.0)
	actualizar_animacion("Tatsumaki")
	activar_hitbox("TATSUMAKI")
	_sfx("spin_special")

func _procesar_ataque_tatsumaki(delta: float) -> void:
	_tiempo_tatsumaki -= delta
	velocity.x = _direccion_tatsumaki * VELOCIDAD_TATSUMAKI
	if not is_on_floor():
		velocity += get_gravity() * delta
	else:
		velocity.y = 0.0
	move_and_slide()
	_aplicar_limites_camara()
	_resolver_pushbox()
	if _tiempo_tatsumaki <= 0.0:
		if not _golpe_conectado_en_ataque:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
		estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
		actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
		desactivar_todas_hitboxes()
		_cooldown_ataque = _cooldown_especial_final_stat

# --- COMBOS (AAA / BBB / ABA / AAB) ---
func _reset_combo() -> void:
	_combo_tipo = ""
	_combo_paso = 0
	_combo_secuencia = ""
	_tiempo_combo = 0.0
	_tiempo_en_ataque_combo = 0.0
	_input_combo_pendiente = ""

func _siguiente_secuencia_combo(tipo: String, en_encadenamiento: bool = false) -> String:
	var letra := "A" if tipo == "punio" else "B"
	if en_encadenamiento or (_tiempo_combo > 0.0 and _combo_secuencia != ""):
		var candidata := _combo_secuencia + letra
		if candidata in ["AA", "AAA", "AB", "ABA", "AAB", "BB", "BBB"]:
			return candidata
	return letra

func _iniciar_combo(tipo: String, secuencia_forzada: String = "") -> void:
	var secuencia := secuencia_forzada if secuencia_forzada != "" else _siguiente_secuencia_combo(tipo, false)
	if secuencia.length() == 1 and not _puede_iniciar_ataque():
		return

	_combo_secuencia = secuencia
	_combo_paso = secuencia.length()
	_combo_tipo = "punio" if secuencia.begins_with("A") else "patada"
	_tiempo_combo = 0.0
	_tiempo_en_ataque_combo = 0.0
	_input_combo_pendiente = ""
	_golpe_conectado_en_ataque = false
	velocity.x = 0.0
	desactivar_todas_hitboxes()

	match secuencia:
		"A":
			estado_actual = "ataque_golpe"
			actualizar_animacion("Golpear", true)
		"AA":
			estado_actual = "ataque_combo_punio_2"
			actualizar_animacion("Punio_Arriba", true)
		"AAA":
			estado_actual = "ataque_combo_punio_3"
			actualizar_animacion("Golpear", true)
		"AB":
			estado_actual = "ataque_combo_aba_2"
			actualizar_animacion("Patada_Abajo", true)
		"ABA":
			estado_actual = "ataque_combo_aba_3"
			actualizar_animacion("Golpear", true)
		"AAB":
			estado_actual = "ataque_combo_aab_3"
			actualizar_animacion("Patada_Arriba", true)
		"B":
			estado_actual = "ataque_patada"
			actualizar_animacion("Patada", true)
		"BB":
			estado_actual = "ataque_combo_patada_2"
			actualizar_animacion("Patada", true)
		"BBB":
			estado_actual = "ataque_combo_patada_3"
			actualizar_animacion("Patada", true)
	activar_hitbox(_hitbox_para_estado(estado_actual))
	_sfx_inicio_ataque()

func _intentar_encadenar_combo() -> bool:
	var estados_encadenables := [
		"ataque_golpe", "ataque_combo_punio_2", "ataque_combo_aba_2",
		"ataque_patada", "ataque_combo_patada_2"
	]
	if estado_actual not in estados_encadenables:
		return false
	if _combo_paso >= 3:
		return false

	if _comando_n2_pendiente in ["COMBO_ABA", "COMBO_AAB", "COMBO_AAA", "COMBO_BBB"]:
		var sec_cmd := _comando_n2_pendiente.trim_prefix("COMBO_")
		_comando_n2_pendiente = ""
		if _golpe_conectado_en_ataque or _tiempo_en_ataque_combo >= 0.1:
			_iniciar_combo("punio" if sec_cmd.ends_with("A") else "patada", sec_cmd)
			return true
		else:
			_input_combo_pendiente = "punio" if sec_cmd.ends_with("A") else "patada"

	var tipo := ""
	if input_nucleo2["punch"] and input_nucleo2["move_y"] != 1:
		tipo = "punio"
	elif input_nucleo2["kick"] and input_nucleo2["move_y"] != 1:
		tipo = "patada"

	if tipo != "":
		_input_combo_pendiente = tipo

	if _input_combo_pendiente == "":
		return false

	# Permitir que el golpe actual conecte o cumpla un tiempo mínimo antes de pasar al siguiente paso
	if not _golpe_conectado_en_ataque and _tiempo_en_ataque_combo < 0.12:
		return false

	var siguiente := _siguiente_secuencia_combo(_input_combo_pendiente, true)
	_input_combo_pendiente = ""
	if siguiente.length() <= _combo_paso:
		return false

	_iniciar_combo(tipo if tipo != "" else ("punio" if siguiente.ends_with("A") else "patada"), siguiente)
	return true

# --- CONTADOR DE COMBO ---
func _actualizar_contador_combo() -> void:
	if combo_actual > 0:
		var est_rival = rival.get("estado_actual") if rival and is_instance_valid(rival) else null
		if est_rival != "dano" and est_rival != "derrota":
			combo_actual = 0
	if combo_label:
		combo_label.visible = mostrar_etiquetas_locales and (combo_actual > 0)
		if combo_actual > 0:
			combo_label.text = "%d HITS" % combo_actual

func registrar_golpe_externo(objetivo: Node, estaba_en_stun: bool) -> void:
	if objetivo == null:
		return
	var est = objetivo.get("estado_actual")
	if est == "dano" or est == "derrota":
		if estaba_en_stun:
			combo_actual += 1
		else:
			combo_actual = 1
	elif est == "bloqueo_alto" or est == "bloqueo_bajo":
		combo_actual = 0

func reiniciar_contador_combo() -> void:
	combo_actual = 0
	if combo_label:
		combo_label.visible = false

func _physics_process(delta: float) -> void:
	_simular_entrada_nucleo2()
	_actualizar_buffer_entrada(delta)
	_actualizar_hurtbox()
	_verificar_colision_hitboxes_activas()
	if is_on_floor():
		_ataque_aereo_usado = false
	_actualizar_contador_combo()

	if _cooldown_ataque > 0.0:
		_cooldown_ataque = max(0.0, _cooldown_ataque - delta)
	if _tiempo_combo > 0.0:
		_tiempo_combo = max(0.0, _tiempo_combo - delta)
		if _tiempo_combo == 0.0 and not estado_actual.begins_with("ataque_"):
			_combo_tipo = ""
			_combo_paso = 0
			_combo_secuencia = ""
	if estado_actual.begins_with("ataque_"):
		_tiempo_en_ataque_combo += delta
	if _tiempo_retroceso_bloqueo > 0.0:
		_tiempo_retroceso_bloqueo = maxf(0.0, _tiempo_retroceso_bloqueo - delta)
	if _tiempo_efecto_bloqueo > 0.0:
		_tiempo_efecto_bloqueo = maxf(0.0, _tiempo_efecto_bloqueo - delta)
	if _tiempo_invulnerable_rebote > 0.0:
		_tiempo_invulnerable_rebote = maxf(0.0, _tiempo_invulnerable_rebote - delta)
	if _tiempo_efecto_rebote_pared > 0.0:
		_tiempo_efecto_rebote_pared = maxf(0.0, _tiempo_efecto_rebote_pared - delta)

	_actualizar_efectos_visuales()
	_actualizar_sfx_stun()

	if mostrar_cajas_debug and debug_overlay:
		debug_overlay.queue_redraw()
	
	if depurador_label:
		depurador_label.text = "Estado: " + estado_actual
	
	# 1. Mirada Fija al Rival (Independiente y robusta)
	var mirando_derecha: bool = true
	
	if rival:
		mirando_derecha = global_position.x < rival.global_position.x
	else:
		mirando_derecha = (player_id == 1)

	if estado_actual not in [
		"dano", "derrota", "agarrado", "lanzado", "caida_rebote", "en_suelo",
		"dash_adelante", "dash_atras", "ataque_especial", "ataque_hadoken",
		"ataque_tatsumaki", "ataque_doble_patada", "ataque_embestida", "ataque_abajo_arriba"
	]:
		sprite.flip_h = not mirando_derecha
		var dir_x = 1.0 if mirando_derecha else -1.0
		_aplicar_direccion_hitboxes(dir_x)
	# 2. ESTADOS RESTRICTIVOS
	if estado_actual == "agarrado":
		_tiempo_agarrado += delta
		var agarre_valido: bool = (
			rival != null
			and is_instance_valid(rival)
			and rival.get("estado_actual") == "agarrando"
			and rival.get("rival_agarrado") == self
			and _tiempo_agarrado < 1.2
		)
		if not agarre_valido:
			liberar_agarre()
		return

	if estado_actual in ["dano", "derrota", "lanzado", "caida_rebote", "en_suelo"]:
		if not is_on_floor():
			velocity += get_gravity() * delta
			if estado_actual == "dano":
				_tiempo_stun = max(0.15, _tiempo_stun - delta)
		else:
			if _en_rebote_escape_pared and velocity.y >= 0.0:
				_en_rebote_escape_pared = false
				_tiempo_invulnerable_rebote = 0.0
				if estado_actual == "dano":
					_tiempo_stun = minf(_tiempo_stun, 0.08)
			if estado_actual == "dano" and _rebote_suave_pendiente and velocity.y >= 0.0:
				_rebote_suave_pendiente = false
				velocity.y = -195.0
				velocity.x *= 0.4
			else:
				velocity.x = move_toward(velocity.x, 0, 600.0 * delta)
				if estado_actual == "dano" and velocity.y >= 0.0:
					_tiempo_stun = max(0.0, _tiempo_stun - delta)
					if _en_mareo and _tiempo_stun > 0.0 and sprite and not sprite.is_playing():
						actualizar_animacion("Stun", true)
					if _tiempo_stun <= 0.0:
						_en_mareo = false
						_reset_rebotes_pared()
						estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
						actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
						_actualizar_contador_combo()

		# Si un golpe acerca al jugador hacia el rival, evitar que lo atraviese
		# (excepto durante el rebote de escape de pared para permitirle salir de la esquina)
		if estado_actual == "dano" and not _en_rebote_escape_pared and rival and is_instance_valid(rival):
			var dist_al_rival := rival.global_position.x - global_position.x
			if absf(dist_al_rival) < 95.0 and velocity.x * dist_al_rival > 0.0:
				velocity.x = 0.0
		
		var vel_x_antes := velocity.x
		move_and_slide()
		if is_on_wall() and _debe_contar_impacto_pared(vel_x_antes):
			var normal_pared_x := get_wall_normal().x
			if normal_pared_x > 0.5 and vel_x_antes < -10.0:
				_registrar_impacto_pared(1.0)
			elif normal_pared_x < -0.5 and vel_x_antes > 10.0:
				_registrar_impacto_pared(-1.0)
		_aplicar_limites_camara()
		_resolver_pushbox()
		
		# Impacto contra el suelo: rebote o levantarse
		if estado_actual in ["lanzado", "caida_rebote"] and is_on_floor() and velocity.y >= 0:
			_sfx("landing")
			if current_hp <= 0:
				estado_actual = "derrota"
				velocity = Vector2.ZERO
				actualizar_animacion("Tumbar")
			elif rebotes_restantes > 0:
				rebotes_restantes -= 1
				velocity.y = -480.0
				var dir_rebote := 1.0
				if rival and is_instance_valid(rival):
					dir_rebote = 1.0 if global_position.x >= rival.global_position.x else -1.0
				else:
					dir_rebote = -1.0 if (sprite and sprite.flip_h) else 1.0
				if absf(velocity.x) < 80.0:
					velocity.x = dir_rebote * 260.0
				else:
					velocity.x = dir_rebote * maxf(absf(velocity.x) * 0.6, 200.0)
				estado_actual = "caida_rebote"
			else:
				_iniciar_levantarse_del_suelo()
			return
			
		return

	# 3. LÓGICA DE AGARRE (Atacante)
	if estado_actual == "agarrando":
		tiempo_agarre += delta
		if not rival_agarrado or not is_instance_valid(rival_agarrado) or rival_agarrado.get("estado_actual") != "agarrado":
			_limpiar_movimientos_especiales()
			_cooldown_ataque = 0.15
			estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
			actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")
			rival_agarrado = null
			tiempo_agarre = 0.0
			return
		
		if rival_agarrado:
			var direccion_mirada = 1 if mirando_derecha else -1
			var posicion_manos = global_position + Vector2(60 * direccion_mirada, 0)

			rival_agarrado.global_position = rival_agarrado.global_position.lerp(posicion_manos, 0.5)
			
			var direccion_lanzamiento = Vector2.ZERO
			if input_nucleo2["move_y"] == 1: 
				direccion_lanzamiento = Vector2(0, -900)
			elif input_nucleo2["move_y"] == -1: 
				# Lanzamiento contra el piso con impulso diagonal para provocar rebote claro
				direccion_lanzamiento = Vector2(240 * direccion_mirada, 1000) 
			elif input_nucleo2["move_x"] != 0: 
				var empuja_adelante = (input_nucleo2["move_x"] > 0) == mirando_derecha
				if empuja_adelante:
					direccion_lanzamiento = Vector2(600 if mirando_derecha else -600, -300)
				else:
					# Lanzamiento hacia atrás: colocamos al rival detrás para
					# garantizar el cambio de lado antes de impulsarlo.
					rival_agarrado.global_position.x = global_position.x - 60.0 * direccion_mirada
					direccion_lanzamiento = Vector2(-600 if mirando_derecha else 600, -300)
			elif input_nucleo2["punch"] or input_nucleo2["kick"]:
				direccion_lanzamiento = Vector2(600 if mirando_derecha else -600, -300)
			
			if direccion_lanzamiento != Vector2.ZERO:
				var m_lanz := clampf(multiplicador_personaje, 0.5, 1.0)
				rival_agarrado.ser_lanzado(direccion_lanzamiento * m_lanz, _danio_lanzamiento_final)
				_limpiar_movimientos_especiales()
				_cooldown_ataque = 0.15
				estado_actual = "reposo"
				actualizar_animacion("Reposo")
				rival_agarrado = null
			elif tiempo_agarre >= 0.8: 
				rival_agarrado.liberar_agarre()
				_limpiar_movimientos_especiales()
				_cooldown_ataque = 0.15
				estado_actual = "reposo"
				actualizar_animacion("Reposo")
				rival_agarrado = null
				
		move_and_slide()
		_aplicar_limites_camara()
		_resolver_pushbox()
		return

	# 3.5 DASH Y ATAQUES ESPECIALES
	if estado_actual == "ataque_especial":
		_procesar_ataque_especial(delta)
		return

	if estado_actual == "ataque_tatsumaki":
		_procesar_ataque_tatsumaki(delta)
		return

	if estado_actual == "ataque_hadoken":
		_procesar_ataque_hadoken(delta)
		return

	if estado_actual == "ataque_doble_patada":
		_procesar_ataque_doble_patada(delta)
		return

	if estado_actual == "ataque_embestida":
		_procesar_ataque_embestida(delta)
		return

	if estado_actual == "ataque_abajo_arriba":
		_procesar_ataque_abajo_arriba(delta)
		return

	if estado_actual in ["dash_adelante", "dash_atras"]:
		_procesar_dash(delta)
		return

	if is_on_floor() and not input_nucleo2["block"] and not estado_actual.begins_with("ataque_") and estado_actual != "intentar_agarre":
		if _intentar_ejecutar_especial(mirando_derecha, _en_combo_basico_cancelable()):
			return
		if _detectar_dash(mirando_derecha):
			_procesar_dash(delta)
			return

	# 3.6 CANCELACIÓN DE COMBO BÁSICO EN ESPECIAL Y ENCADENAMIENTO (AAA / BBB / ABA / AAB)
	if estado_actual.begins_with("ataque_") and is_on_floor():
		if not input_nucleo2["block"] and _en_combo_basico_cancelable():
			if _intentar_ejecutar_especial(mirando_derecha, true):
				return
		if _intentar_encadenar_combo():
			return

	if (estado_actual.begins_with("ataque_") and not estado_actual.begins_with("ataque_aire_")) or estado_actual == "intentar_agarre":
		if is_on_floor():
			velocity.x = 0
			move_and_slide()
			_aplicar_limites_camara()
			_resolver_pushbox()
			return

	# 4. MÁQUINA DE ESTADOS PRINCIPAL
	if is_on_floor():
		if estado_actual.begins_with("salto_") or estado_actual.begins_with("ataque_aire_"):
			if estado_actual.begins_with("ataque_aire_") and not _golpe_conectado_en_ataque:
				imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")
			_sfx("landing")
			estado_actual = "reposo"
			desactivar_todas_hitboxes()
		if _castigo_shoryuken_pendiente:
			_cooldown_ataque = _cooldown_especial_final_stat
			_castigo_shoryuken_pendiente = false
				
		if input_nucleo2["grab"] or _buffer_activo("grab"):
			_consumir_buffer("grab")
			velocity.x = 0
			_golpe_conectado_en_ataque = false
			_limpiar_movimientos_especiales()
			estado_actual = "intentar_agarre"
			actualizar_animacion("Agarre")
			desactivar_todas_hitboxes()
		elif input_nucleo2["block"]:
			if _tiempo_retroceso_bloqueo > 0.0:
				velocity.x = move_toward(velocity.x, 0.0, 1100.0 * delta)
			else:
				velocity.x = 0.0
			desactivar_todas_hitboxes()
			if input_nucleo2["move_y"] == -1:
				estado_actual = "bloqueo_bajo"
				actualizar_animacion("Bloqueo_Bajo")
			else:
				estado_actual = "bloqueo_alto"
				actualizar_animacion("Bloqueo_Alto")
		elif input_nucleo2["move_y"] == -1:
			velocity.x = 0
			if (input_nucleo2["punch"] or _buffer_activo("punch")) and _puede_iniciar_ataque():
				_consumir_buffer("punch")
				_reset_combo()
				_golpe_conectado_en_ataque = false
				estado_actual = "ataque_punio_abajo"
				actualizar_animacion("Punio_Abajo", true)
				desactivar_todas_hitboxes()
				_sfx("punch")
			elif (input_nucleo2["kick"] or _buffer_activo("kick")) and _puede_iniciar_ataque():
				_consumir_buffer("kick")
				_reset_combo()
				_golpe_conectado_en_ataque = false
				estado_actual = "ataque_patada_abajo"
				actualizar_animacion("Patada_Abajo", true)
				activar_hitbox("PATADA_ABAJO")
				_sfx("kick")
			else:
				estado_actual = "agachado"
				actualizar_animacion("Agachado")
				desactivar_todas_hitboxes()
		elif (input_nucleo2["punch"] or _buffer_activo("punch")) and _puede_iniciar_ataque():
			_consumir_buffer("punch")
			velocity.x = 0
			if _intentar_ejecutar_especial(mirando_derecha):
				pass
			elif input_nucleo2["move_y"] == 1:
				_reset_combo()
				_golpe_conectado_en_ataque = false
				estado_actual = "ataque_punio_arriba"
				actualizar_animacion("Punio_Arriba", true)
				desactivar_todas_hitboxes()
				_sfx("punch")
			else:
				_iniciar_combo("punio")
		elif (input_nucleo2["kick"] or _buffer_activo("kick")) and _puede_iniciar_ataque():
			_consumir_buffer("kick")
			velocity.x = 0
			if input_nucleo2["move_y"] == 1:
				_reset_combo()
				_golpe_conectado_en_ataque = false
				estado_actual = "ataque_patada_arriba"
				actualizar_animacion("Patada_Arriba", true)
				desactivar_todas_hitboxes()
				_sfx("kick")
			else:
				_iniciar_combo("patada")
		elif input_nucleo2["salto"] or _buffer_activo("salto"):
			_consumir_buffer("salto")
			_ataque_aereo_usado = false
			desactivar_todas_hitboxes()
			velocity.y = JUMP_VELOCITY
			_sfx("jump")
			var direction = float(input_nucleo2["move_x"])
			if direction == 0.0:
				velocity.x = 0.0
				estado_actual = "salto_estatico"
				actualizar_animacion("Salto_Subida")
			else:
				velocity.x = signf(direction) * SPEED
				var moviendo_hacia_rival = false
				if rival:
					var dist_x_salto = rival.global_position.x - global_position.x
					moviendo_hacia_rival = (direction > 0 and dist_x_salto > 0) or (direction < 0 and dist_x_salto < 0)
				
				if moviendo_hacia_rival:
					estado_actual = "salto_adelante"
					actualizar_animacion("Salto_Adelante")
				else:
					estado_actual = "salto_atras"
					actualizar_animacion("Salto_Atras")
		else:
			var direction = input_nucleo2["move_x"]
			if direction != 0:
				velocity.x = direction * SPEED
				estado_actual = "caminar"
				desactivar_todas_hitboxes()
				
				var moviendo_hacia_rival = false
				if rival:
					var dist_x_camina = rival.global_position.x - global_position.x
					moviendo_hacia_rival = (direction > 0 and dist_x_camina > 0) or (direction < 0 and dist_x_camina < 0)
				
				if moviendo_hacia_rival:
					actualizar_animacion("Caminar_Adelante")
				else:
					actualizar_animacion("Caminar_Atras")
			else:
				velocity.x = move_toward(velocity.x, 0, SPEED)
				estado_actual = "reposo"
				actualizar_animacion("Reposo")
				desactivar_todas_hitboxes()
	else:
		# LÓGICA EN EL AIRE (solo se permite un ataque por salto)
		# Permitir cancelar el inicio del salto en ABAJO ARRIBA + A si se pulsa A justo tras despegar
		if not _castigo_shoryuken_pendiente and velocity.y < JUMP_VELOCITY * 0.75:
			if _detectar_especiales(mirando_derecha, true) == "abajo_arriba":
				_iniciar_ataque_abajo_arriba(mirando_derecha)
				_procesar_ataque_abajo_arriba(delta)
				return

		# Si saltó estático y en los primeros fotogramas de despegue pulsa dirección, impulsar hacia ese lado
		if estado_actual == "salto_estatico" and velocity.y < JUMP_VELOCITY * 0.65 and float(input_nucleo2["move_x"]) != 0.0:
			var dir_aire := float(input_nucleo2["move_x"])
			velocity.x = signf(dir_aire) * SPEED
			var hacia_rival := (dir_aire > 0.0) == mirando_derecha
			estado_actual = "salto_adelante" if hacia_rival else "salto_atras"
			actualizar_animacion("Salto_Adelante" if hacia_rival else "Salto_Atras")
		elif estado_actual in ["salto_adelante", "salto_atras"] and absf(velocity.x) < SPEED * 0.5 and not _castigo_shoryuken_pendiente:
			var dir_salto := (1.0 if mirando_derecha else -1.0) if estado_actual == "salto_adelante" else (-1.0 if mirando_derecha else 1.0)
			velocity.x = dir_salto * SPEED

		velocity += get_gravity() * delta
		if _castigo_shoryuken_pendiente:
			velocity.x = move_toward(velocity.x, 0.0, 120.0 * delta)
		if not estado_actual.begins_with("ataque_aire_") and not _ataque_aereo_usado:
			_intentar_ataque_aereo()

	move_and_slide()
	_resolver_pushbox()
	_aplicar_limites_camara()

# --- PUSHBOXES ESTILO MORTAL KOMBAT ---
func _resolver_pushbox() -> void:
	if not rival or not is_instance_valid(rival):
		return
	# La pushbox solo actúa cuando ambos están apoyados en el suelo;
	# en el aire o al despegar en un salto los cuerpos no deben frenarse entre sí.
	if not is_on_floor() or not rival.is_on_floor():
		return
	if velocity.y < 0.0 or (rival is CharacterBody2D and rival.velocity.y < 0.0):
		return
	var estado_rival = rival.get("estado_actual")
	if estado_rival == null:
		return

	var estados_ignorados := [
		"dano", "agarrado", "agarrando", "lanzado", "caida_rebote", "en_suelo", "derrota",
		"salto_estatico", "salto_adelante", "salto_atras"
	]
	if estado_actual in estados_ignorados or estado_rival in estados_ignorados:
		return

	var distancia_vertical: float = rival.global_position.y - global_position.y
	if abs(distancia_vertical) > ALTURA_PUSHBOX:
		return

	var distancia_horizontal: float = rival.global_position.x - global_position.x
	var distancia: float = absf(distancia_horizontal)
	if distancia >= DISTANCIA_PUSHBOX:
		return

	var direccion: float = signf(distancia_horizontal)
	if direccion == 0.0:
		direccion = -1.0 if player_id < int(rival.get("player_id")) else 1.0

	var correccion: float = (DISTANCIA_PUSHBOX - distancia) * 0.5
	global_position.x -= direccion * correccion
	rival.global_position.x += direccion * correccion

	# Frenar la velocidad que empuja contra el rival, como un muro
	if velocity.x * direccion > 0.0:
		velocity.x = 0.0
	if rival is CharacterBody2D and rival.velocity.x * direccion < 0.0:
		rival.velocity.x = 0.0


# --- ANIMACIONES Y FOTOGRAMAS ---
func usar_spriteframes_personalizados(frames: SpriteFrames, escala: float = 1.39) -> void:
	if not sprite:
		return
	sprite.sprite_frames = frames
	sprite.centered = false
	sprite.offset = Vector2(-128, -252)
	sprite.position = Vector2(-5, 129)
	escala_sprite = Vector2(escala, escala)
	frames_personalizados = true
	sprite.scale = escala_sprite
	if frames.has_animation("Reposo"):
		sprite.play("Reposo")

func actualizar_animacion(nombre_anim: String, forzar: bool = false) -> void:
	if not sprite:
		return
	var anim_a_reproducir := nombre_anim
	if sprite.sprite_frames:
		if not sprite.sprite_frames.has_animation(anim_a_reproducir):
			var resuelta := _resolver_nombre_animacion(nombre_anim)
			if sprite.sprite_frames.has_animation(resuelta):
				anim_a_reproducir = resuelta
			elif frames_personalizados and sprite.sprite_frames.has_animation("Reposo"):
				anim_a_reproducir = "Reposo"
			else:
				if not _advertencias_animacion_emitidas.has(nombre_anim):
					_advertencias_animacion_emitidas[nombre_anim] = true
					push_warning("Player [ID %d]: La animación '%s' no existe en el SpriteFrames actual." % [player_id, nombre_anim])
				return
	else:
		if not _advertencias_animacion_emitidas.has("__sin_sprite_frames__"):
			_advertencias_animacion_emitidas["__sin_sprite_frames__"] = true
			push_warning("Player [ID %d]: El nodo AnimatedSprite2D no tiene un recurso SpriteFrames asignado." % player_id)
		return

	if frames_personalizados:
		sprite.centered = false
		sprite.offset = Vector2(-128, -252)
		sprite.position = Vector2(-5, 129)
		sprite.scale = escala_sprite
	elif _usar_escala_personalizada:
		sprite.scale = _escala_sprite_personaje
		sprite.position = _posicion_sprite_personaje
	else:
		sprite.scale = ESCALA_ANIMACIONES.get(anim_a_reproducir, escala_sprite)
		sprite.position = POSICION_SPRITE_BASE
	var es_ataque := estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre"
	var escala_vel := _factor_velocidad_ataque if es_ataque else 1.0

	if forzar:
		sprite.play(anim_a_reproducir, escala_vel)
		sprite.frame = 0
	elif sprite.animation != anim_a_reproducir or not sprite.is_playing():
		sprite.play(anim_a_reproducir, escala_vel)
	else:
		sprite.speed_scale = escala_vel

func _reanudar_animacion_salto_aereo(nombre_anim: String) -> void:
	actualizar_animacion(nombre_anim, true)
	if sprite and sprite.sprite_frames and sprite.sprite_frames.has_animation(nombre_anim):
		var total := sprite.sprite_frames.get_frame_count(nombre_anim)
		if total >= 4:
			# Evita volver al fotograma 0 (impulso en el suelo) al terminar un ataque aéreo.
			sprite.frame = total - 2

func _on_sprite_frame_changed() -> void:
	if not sprite:
		return

	# El proyectil sale en el fotograma de lanzamiento del Hadoken
	if estado_actual == "ataque_hadoken":
		if sprite.frame >= 2 and not _proyectil_lanzado:
			_proyectil_lanzado = true
			_lanzar_proyectil_hadoken()
		return

	# Los especiales gestionan sus propias hitboxes
	if estado_actual in ["ataque_especial", "ataque_tatsumaki", "ataque_doble_patada", "ataque_embestida", "ataque_abajo_arriba"]:
		return

	# Para ataques de múltiples frames, activar la hitbox correspondiente en frame 1
	# únicamente si el ataque actual aún no ha conectado en el fotograma inicial.
	var total_frames := sprite.sprite_frames.get_frame_count(sprite.animation) if sprite.sprite_frames else 1
	var ultimo_frame_activo := maxi(1, int(ceil(float(total_frames) * 0.6)) - 1)
	if sprite.frame >= 1 and sprite.frame <= ultimo_frame_activo and not _golpe_conectado_en_ataque:
		if estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre":
			activar_hitbox(_hitbox_para_estado(estado_actual))
	elif sprite.frame > ultimo_frame_activo:
		# En fotogramas finales de recuperación, apagar hitboxes
		if estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre":
			desactivar_todas_hitboxes()

func _on_sprite_animation_finished() -> void:
	# Hadoken, Tatsumaki, Doble Patada, Embestida y Abajo-Arriba se controlan por su propia lógica
	if estado_actual in ["ataque_hadoken", "ataque_tatsumaki", "ataque_doble_patada", "ataque_embestida", "ataque_abajo_arriba"]:
		return

	if estado_actual in ["ataque_especial", "dash_adelante", "dash_atras"]:
		return
	if estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre":
		desactivar_todas_hitboxes()
		if not _golpe_conectado_en_ataque:
			imprimir_evento_combate("WHIFF", player_id, null, 0, 0, null, false, "sfx_whiff")

		# Si hay un botón de combo en búfer, encadenarlo antes de cerrar el estado
		if _input_combo_pendiente != "" and _intentar_encadenar_combo():
			return

		# El tercer golpe del combo cierra la secuencia y aplica más recuperación
		if _castigo_shoryuken_pendiente:
			_cooldown_ataque = _cooldown_especial_final_stat
		elif estado_actual in ["ataque_combo_punio_3", "ataque_combo_patada_3", "ataque_combo_aba_3", "ataque_combo_aab_3"]:
			_cooldown_ataque = _cooldown_combo_final_stat
			_reset_combo()
		else:
			_cooldown_ataque = _cooldown_ataque_final_stat
			# Mantener viva la ventana para encadenar el siguiente golpe
			if estado_actual in ["ataque_golpe", "ataque_combo_punio_2", "ataque_combo_aba_2", "ataque_patada", "ataque_combo_patada_2"]:
				_tiempo_combo = VENTANA_COMBO
		
		if not is_on_floor():
			if _castigo_shoryuken_pendiente:
				# Mantener el estado de caída vulnerable del Shoryuken hasta tocar el suelo
				estado_actual = "ataque_especial"
				_golpe_conectado_en_ataque = true
				_reanudar_animacion_salto_aereo("Shoryuken")
			elif velocity.x == 0:
				estado_actual = "salto_estatico"
				_reanudar_animacion_salto_aereo("Salto_Subida")
			else:
				var moviendo_derecha = (velocity.x > 0)
				var mirando_derecha = not sprite.flip_h
				if moviendo_derecha == mirando_derecha:
					estado_actual = "salto_adelante"
					_reanudar_animacion_salto_aereo("Salto_Adelante")
				else:
					estado_actual = "salto_atras"
					_reanudar_animacion_salto_aereo("Salto_Atras")
		else:
			if _castigo_shoryuken_pendiente:
				_cooldown_ataque = _cooldown_especial_final_stat
				_castigo_shoryuken_pendiente = false
			estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
			actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")


# --- DETECCIÓN DE IMPACTO Y COMBATE ---
func _verificar_colision_hitboxes_activas() -> void:
	if _golpe_conectado_en_ataque:
		return
	if not (estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre"):
		return
	for par in _hitboxes_registradas.values():
		var area: Area2D = par[0]
		var col: CollisionShape2D = par[1]
		if area and col and not col.disabled:
			for area_rival in area.get_overlapping_areas():
				_on_hitbox_area_entered(area_rival)
				if _golpe_conectado_en_ataque:
					return

func _danio_segun_ataque() -> float:
	var m: float = clampf(multiplicador_personaje, 0.5, 1.0)
	var min_permitido: float = DANIO_MINIMO * m
	var max_permitido: float = DANIO_MAXIMO * m
	if estado_actual == "ataque_doble_patada":
		var d_doble := _danio_doble_patada_f1_final if _fase_doble_patada == 1 else _danio_doble_patada_f2_final
		return clampf(d_doble, min_permitido, max_permitido)
	var danio_base: float = float(_danios_ataque_final.get(estado_actual, _fuerza_golpe_final))
	return clampf(danio_base, min_permitido, max_permitido)

func _empuje_segun_ataque() -> Vector2:
	var direccion := 1.0
	if rival and is_instance_valid(rival):
		direccion = 1.0 if rival.global_position.x >= global_position.x else -1.0
	else:
		direccion = -1.0 if (sprite and sprite.flip_h) else 1.0
	if estado_actual == "ataque_doble_patada" and _fase_doble_patada == 1:
		return Vector2(_empuje_doble_patada_f1_final.x * direccion, _empuje_doble_patada_f1_final.y)
	var empuje_final: Vector2 = _empujes_ataque_final.get(estado_actual, Vector2(150.0, 0.0) * clampf(multiplicador_personaje, 0.5, 1.0))
	return Vector2(empuje_final.x * direccion, empuje_final.y)

func _on_hitbox_area_entered(area_rival: Area2D) -> void:
	if _golpe_conectado_en_ataque:
		return
	if not (estado_actual.begins_with("ataque_") or estado_actual == "intentar_agarre"):
		return
	var es_hurtbox = area_rival.name in ["Hurtbox-Estandar", "Hurtbox-Baja", "Hurtbox"]
	if es_hurtbox and area_rival.get_parent() != self:
		var rival_atacado = area_rival.get_parent()
		if rival_atacado and rival_atacado.has_method("recibir_ataque"):
			var es_agarre = (estado_actual == "intentar_agarre")
			var estados_no_agarrables = ["agarrado", "derrota", "en_suelo", "lanzado", "caida_rebote"]
			if es_agarre and (not rival_atacado.is_on_floor() or rival_atacado.estado_actual in estados_no_agarrables):
				return

			_golpe_conectado_en_ataque = true
			var danio_ataque := 0.0 if es_agarre else _danio_segun_ataque()
			var empuje_ataque = Vector2.ZERO if es_agarre else _empuje_segun_ataque()
			var altura_ataque = "MEDIO" 
			
			if estado_actual == "ataque_embestida":
				altura_ataque = "ROMPE_GUARDIA"
			elif estado_actual == "ataque_combo_aba_2":
				altura_ataque = "REBOTE_SUAVE"
			elif estado_actual in ["ataque_punio_abajo", "ataque_patada_abajo", "ataque_aire_patada"]: 
				altura_ataque = "BAJO"
			elif estado_actual in ["ataque_aire_punio", "ataque_patada_arriba", "ataque_punio_arriba", "ataque_especial", "ataque_abajo_arriba"]: 
				altura_ataque = "ALTO"
			
			if estado_actual == "ataque_abajo_arriba":
				_aplicar_retroceso_abajo_arriba()
			
			desactivar_todas_hitboxes()
			
			var estado_objetivo_antes: String = rival_atacado.estado_actual
			var estaba_en_stun := estado_objetivo_antes == "dano"
			if es_agarre:
				_limpiar_movimientos_especiales()
				estado_actual = "agarrando"
				rival_agarrado = rival_atacado
				tiempo_agarre = 0.0
				_sfx("punch_impact")
			else:
				_sfx_impacto_ataque()
				
			rival_atacado.recibir_ataque(danio_ataque, empuje_ataque, player_id, altura_ataque, es_agarre)

			if not es_agarre and rival_atacado.get("rival") != self and estado_objetivo_antes not in ["derrota", "en_suelo", "agarrado"]:
				registrar_golpe_externo(rival_atacado, estaba_en_stun)

func _liberar_rival_agarrado() -> void:
	if rival_agarrado and is_instance_valid(rival_agarrado):
		if rival_agarrado.get("estado_actual") == "agarrado" and rival_agarrado.has_method("liberar_agarre"):
			rival_agarrado.liberar_agarre()
	rival_agarrado = null
	tiempo_agarre = 0.0

func recibir_ataque(cantidad: float, empuje: Vector2, atacante_id: int, altura: String, es_agarre: bool) -> void:
	if estado_actual in ["derrota", "en_suelo", "agarrado"]:
		return
	if _tiempo_invulnerable_rebote > 0.0:
		return
	if es_agarre and (not is_on_floor() or estado_actual in ["lanzado", "caida_rebote"]):
		return

	if estado_actual == "agarrando" or rival_agarrado != null:
		_liberar_rival_agarrado()

	var estaba_en_stun := (estado_actual == "dano")
	var en_combo_recibido := estado_actual in ["dano", "lanzado", "caida_rebote"]
	_castigo_shoryuken_pendiente = false
	reiniciar_contador_combo()
	_reset_combo()

	if es_agarre:
		_en_mareo = false
		_rebote_suave_pendiente = false
		_reset_rebotes_pared()
		_tiempo_agarrado = 0.0
		estado_actual = "agarrado"
		velocity = Vector2.ZERO
		collision_layer = 0 
		collision_mask = 0
		desactivar_todas_hitboxes()
		actualizar_animacion("Agarrado") 
		return

	var fue_bloqueado = false
	if altura != "ROMPE_GUARDIA":
		if estado_actual == "bloqueo_alto" and altura != "BAJO":
			fue_bloqueado = true
		elif estado_actual == "bloqueo_bajo" and altura != "ALTO":
			fue_bloqueado = true

	desactivar_todas_hitboxes()

	if fue_bloqueado:
		_reset_rebotes_pared()
		var danio_bloqueo := DANIO_BLOQUEO
		current_hp = maxf(0.0, current_hp - danio_bloqueo)
		var dir_retroceso := -1.0 if (rival and global_position.x < rival.global_position.x) else (1.0 if rival else signf(empuje.x))
		if dir_retroceso == 0.0:
			dir_retroceso = -1.0 if (sprite and not sprite.flip_h) else 1.0
		var magnitud_retroceso := maxf(absf(empuje.x) * 0.55, VELOCIDAD_RETROCESO_BLOQUEO)
		velocity = Vector2(dir_retroceso * magnitud_retroceso, 0.0)
		_tiempo_retroceso_bloqueo = DURACION_RETROCESO_BLOQUEO
		_tiempo_efecto_bloqueo = DURACION_RETROCESO_BLOQUEO
		if rival and rival.has_method("registrar_golpe_externo"):
			rival.registrar_golpe_externo(self, false)
		_sfx("block")
		imprimir_evento_combate("BLOCK", atacante_id, player_id, danio_bloqueo, 0)
		if current_hp <= 0.0:
			_tiempo_stun = 0.0
			_en_mareo = false
			estado_actual = "derrota"
			_sfx("ko")
			imprimir_evento_combate("KO", atacante_id, player_id, danio_bloqueo, 0)
			actualizar_animacion("Tumbar")
	else:
		if not en_combo_recibido:
			_rebotes_pared_combo = 0
			_ultimo_lado_pared = 0
		_toque_pared_registrado_en_golpe = false
		_en_rebote_escape_pared = false
		var danio_aplicado := clampf(float(cantidad), DANIO_MINIMO * 0.5, DANIO_MAXIMO)
		current_hp = maxf(0.0, current_hp - danio_aplicado)
		estado_actual = "dano"
		if not is_on_floor():
			# Reacción de impacto en el aire (Air Juggle / daño aéreo)
			var impulso_aereo_y = empuje.y if empuje.y < -120.0 else -320.0
			velocity = Vector2(empuje.x, impulso_aereo_y)
		else:
			velocity = empuje
		_en_mareo = (altura == "ROMPE_GUARDIA")
		if altura == "REBOTE_SUAVE":
			if not is_on_floor():
				velocity.y = 320.0
				_rebote_suave_pendiente = true
			else:
				velocity.y = -195.0
				_rebote_suave_pendiente = false
		else:
			_rebote_suave_pendiente = false

		if rival and rival.has_method("registrar_golpe_externo"):
			rival.registrar_golpe_externo(self, estaba_en_stun)
		var combo_atacante: int = int(rival.combo_actual) if rival else (2 if estaba_en_stun else 1)
		imprimir_evento_combate("HIT", atacante_id, player_id, danio_aplicado, combo_atacante)
		actualizar_animacion("Stun", true)
		
		if current_hp <= 0:
			_tiempo_stun = 0.0
			_en_mareo = false
			estado_actual = "derrota"
			_sfx("ko")
			imprimir_evento_combate("KO", atacante_id, player_id, 0, combo_atacante)
			actualizar_animacion("Tumbar")
			_activar_efecto_golpe_final()
		else:
			_stun_seq += 1
			if _en_mareo:
				_tiempo_stun = DURACION_MAREO
			elif empuje.y < -150.0 or altura == "REBOTE_SUAVE":
				_tiempo_stun = maxf(DURACION_STUN, 0.65)
			else:
				_tiempo_stun = DURACION_STUN

func ser_lanzado(fuerza_vector: Vector2, danio_recibido: float = DANIO_LANZAMIENTO) -> void:
	if estado_actual == "agarrando" or rival_agarrado != null:
		_liberar_rival_agarrado()
	var estaba_en_stun := (estado_actual == "dano")
	var en_combo_recibido := estado_actual in ["dano", "lanzado", "caida_rebote"]
	if not en_combo_recibido:
		_rebotes_pared_combo = 0
		_ultimo_lado_pared = 0
	_toque_pared_registrado_en_golpe = false
	_en_rebote_escape_pared = false
	estado_actual = "lanzado"
	_tiempo_stun = 0.0
	_en_mareo = false
	_rebote_suave_pendiente = false
	_castigo_shoryuken_pendiente = false
	reiniciar_contador_combo()
	_reset_combo()
	velocity = fuerza_vector
	var danio_lanzamiento := clampf(danio_recibido, DANIO_MINIMO * 0.5, DANIO_MAXIMO)
	current_hp = maxf(0.0, current_hp - danio_lanzamiento)
	rebotes_restantes = 1
	_stun_seq += 1
	_lanzamiento_seq += 1
	
	collision_layer = CAPA_JUGADOR
	collision_mask = MASCARA_MUNDO
	desactivar_todas_hitboxes()
	
	var combo_atacante: int = int(rival.combo_actual) if rival and estaba_en_stun else 1
	imprimir_evento_combate("HIT", rival.player_id if rival else 0, player_id, danio_lanzamiento, combo_atacante)
	actualizar_animacion("Tumbar")
	
	if current_hp <= 0:
		estado_actual = "derrota"
		_sfx("ko")
		imprimir_evento_combate("KO", rival.player_id if rival else 0, player_id, 0, combo_atacante)
		_activar_efecto_golpe_final()
	else:
		_seguridad_levantarse(_lanzamiento_seq)

func _seguridad_levantarse(numero_lanzamiento: int) -> void:
	await get_tree().create_timer(1.0).timeout
	if numero_lanzamiento != _lanzamiento_seq:
		return
	if estado_actual in ["lanzado", "caida_rebote"] and is_on_floor():
		if current_hp > 0:
			_iniciar_levantarse_del_suelo()

func _iniciar_levantarse_del_suelo() -> void:
	rebotes_restantes = 0
	_reset_rebotes_pared()
	estado_actual = "en_suelo"
	velocity = Vector2.ZERO
	desactivar_todas_hitboxes()
	if sprite and sprite.sprite_frames and sprite.sprite_frames.has_animation("Tumbar"):
		if sprite.animation != "Tumbar":
			actualizar_animacion("Tumbar", true)
		elif not sprite.is_playing():
			var ultimo := sprite.sprite_frames.get_frame_count("Tumbar") - 1
			if ultimo >= 0:
				sprite.frame = ultimo
	else:
		actualizar_animacion("Tumbar")
	
	await get_tree().create_timer(0.2).timeout
	if estado_actual != "en_suelo":
		return
		
	estado_actual = "agachado" if input_nucleo2["move_y"] == -1 else "reposo"
	actualizar_animacion("Agachado" if input_nucleo2["move_y"] == -1 else "Reposo")

func _activar_efecto_golpe_final() -> void:
	Engine.time_scale = 0.25
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.aplicar_ralentizacion(0.25)
	var esc = get_parent()
	if esc and esc.has_method("activar_efecto_golpe_final"):
		var es_victoria_definitiva := false
		if "rounds_j1" in esc and "rounds_j2" in esc and "max_rounds" in esc:
			var ganador_id = 2 if player_id == 1 else 1
			var r1 = esc.rounds_j1 + (1 if ganador_id == 1 else 0)
			var r2 = esc.rounds_j2 + (1 if ganador_id == 2 else 0)
			if r1 >= esc.max_rounds or r2 >= esc.max_rounds:
				es_victoria_definitiva = true
		esc.activar_efecto_golpe_final(es_victoria_definitiva)
	else:
		await get_tree().create_timer(1.0, true, false, true).timeout
		Engine.time_scale = 1.0
		if musica:
			musica.restablecer_velocidad()

func _aplicar_limites_camara() -> void:
	var cam = get_viewport().get_camera_2d()
	var tam_vp = get_viewport_rect().size
	var zoom_cam = cam.zoom.x if cam else 1.3
	var mitad_ancho_cam = (tam_vp.x / 2.0) / zoom_cam
	var margen = 80.0

	var escenario_izq: float = limite_escenario_izq
	var escenario_der: float = limite_escenario_der
	if cam:
		if "limite_izquierdo" in cam:
			escenario_izq = float(cam.limite_izquierdo)
		if "limite_derecho" in cam:
			escenario_der = float(cam.limite_derecho)
	
	# 1. Muro invisible cuando los rivales van en direcciones opuestas (no salirse de la vista de cámara)
	if rival:
		var distancia_maxima = (mitad_ancho_cam - margen) * 2.0
		var delta_x = global_position.x - rival.global_position.x
		if abs(delta_x) > distancia_maxima:
			var dir_desde_rival = 1.0 if delta_x > 0 else -1.0
			global_position.x = rival.global_position.x + dir_desde_rival * distancia_maxima
			if (dir_desde_rival > 0 and velocity.x > 0) or (dir_desde_rival < 0 and velocity.x < 0):
				velocity.x = 0
		elif abs(delta_x) >= distancia_maxima - 1.0:
			if (delta_x > 0 and velocity.x > 0) or (delta_x < 0 and velocity.x < 0):
				velocity.x = 0

	# 2. Muro invisible para los bordes del visor de la cámara y bordes reales del escenario
	var cam_x = cam.global_position.x if cam else ((escenario_izq + escenario_der) * 0.5)
	if rival:
		var centro_estimado = (global_position.x + rival.global_position.x) / 2.0
		var cam_tope_izq = escenario_izq + mitad_ancho_cam
		var cam_tope_der = escenario_der - mitad_ancho_cam
		if cam_tope_izq <= cam_tope_der:
			cam_x = clamp(centro_estimado, cam_tope_izq, cam_tope_der)
		else:
			cam_x = (escenario_izq + escenario_der) * 0.5

	var limite_izq = cam_x - mitad_ancho_cam + margen
	var limite_der = cam_x + mitad_ancho_cam - margen
	
	limite_izq = max(limite_izq, escenario_izq + margen)
	limite_der = min(limite_der, escenario_der - margen)
	
	if global_position.x < limite_izq:
		global_position.x = limite_izq
		if velocity.x < 0:
			if not (_debe_contar_impacto_pared(velocity.x) and _registrar_impacto_pared(1.0)):
				velocity.x = 0
	elif global_position.x > limite_der:
		global_position.x = limite_der
		if velocity.x > 0:
			if not (_debe_contar_impacto_pared(velocity.x) and _registrar_impacto_pared(-1.0)):
				velocity.x = 0

func _reset_rebotes_pared() -> void:
	_rebotes_pared_combo = 0
	_ultimo_lado_pared = 0
	_toque_pared_registrado_en_golpe = false
	_en_rebote_escape_pared = false

func _debe_contar_impacto_pared(vel_x: float) -> bool:
	if current_hp <= 0.0:
		return false
	if estado_actual not in ["dano", "lanzado", "caida_rebote"]:
		return false
	if _en_rebote_escape_pared or _toque_pared_registrado_en_golpe:
		return false
	return absf(vel_x) > 10.0

func _registrar_impacto_pared(dir_escape: float) -> bool:
	var lado_pared: int = -1 if dir_escape > 0.0 else 1
	_toque_pared_registrado_en_golpe = true
	if _ultimo_lado_pared != 0 and _ultimo_lado_pared != lado_pared:
		_rebotes_pared_combo = 1
	else:
		_rebotes_pared_combo += 1
	_ultimo_lado_pared = lado_pared

	if _rebotes_pared_combo >= REBOTES_PARED_PARA_ESCAPE:
		_ejecutar_rebote_escape_pared(dir_escape)
		return true
	return false

func _ejecutar_rebote_escape_pared(dir_escape: float) -> void:
	_rebotes_pared_combo = 0
	_ultimo_lado_pared = 0
	_en_rebote_escape_pared = true
	_tiempo_invulnerable_rebote = DURACION_INVULNERABLE_REBOTE_PARED
	_tiempo_efecto_rebote_pared = DURACION_EFECTO_REBOTE_PARED
	_lado_efecto_rebote_pared = -dir_escape
	_rebote_suave_pendiente = false
	_en_mareo = false
	_tiempo_stun = minf(_tiempo_stun, 0.25)
	velocity.x = dir_escape * VELOCIDAD_REBOTE_PARED_X
	velocity.y = minf(velocity.y, VELOCIDAD_REBOTE_PARED_Y)
	global_position.x += dir_escape * 8.0
	_sfx("landing")

func liberar_agarre() -> void:
	_tiempo_agarrado = 0.0
	estado_actual = "reposo"
	rebotes_restantes = 0
	actualizar_animacion("Reposo")
	
	collision_layer = CAPA_JUGADOR
	collision_mask = MASCARA_MUNDO
	desactivar_todas_hitboxes()
	
	velocity.x = (1 if sprite.flip_h else -1) * 200.0 


# --- EFECTOS DE SONIDO (bus SFX, independiente de la música) ---
var _sfx_stun_activo: bool = false

func _sfx(id: String, volumen: float = 1.0) -> void:
	var gestor = get_node_or_null("/root/SfxGlobal")
	if gestor and gestor.has_method("reproducir"):
		gestor.reproducir(id, volumen)

func _actualizar_sfx_stun() -> void:
	var debe_sonar := estado_actual == "dano" and _en_mareo and _tiempo_stun > 0.0
	if debe_sonar == _sfx_stun_activo:
		return
	_sfx_stun_activo = debe_sonar
	var gestor = get_node_or_null("/root/SfxGlobal")
	if not gestor:
		return
	var llave := "stun_j%d" % player_id
	if debe_sonar:
		if gestor.has_method("reproducir_loop"):
			gestor.reproducir_loop("stun_loop", llave)
	elif gestor.has_method("detener_loop"):
		gestor.detener_loop(llave)

func _exit_tree() -> void:
	if not _sfx_stun_activo:
		return
	var gestor = get_node_or_null("/root/SfxGlobal")
	if gestor and gestor.has_method("detener_loop"):
		gestor.detener_loop("stun_j%d" % player_id)
	_sfx_stun_activo = false

func _es_ataque_de_patada(estado: String) -> bool:
	return estado.contains("patada") or estado in ["ataque_embestida", "ataque_tatsumaki", "ataque_doble_patada"]

func _sfx_inicio_ataque() -> void:
	_sfx("kick" if _es_ataque_de_patada(estado_actual) else "punch")

func _sfx_impacto_ataque() -> void:
	_sfx("kick_impact" if _es_ataque_de_patada(estado_actual) else "punch_impact")

# --- COMUNICACIÓN CON EL BUS CENTRAL ---
func imprimir_evento_combate(
	tipo_evento: String,
	atacante: Variant,
	defensor: Variant,
	dano: Variant,
	combo: int = 0,
	hp_override: Variant = null,
	es_ko_override: Variant = null,
	sound_override: String = ""
) -> Dictionary:
	var hp_val: Variant = current_hp
	if tipo_evento in ["WHIFF", "TIME_OVER"]:
		hp_val = hp_override
	elif hp_override != null:
		hp_val = hp_override

	var ko_val: bool = false
	if tipo_evento not in ["WHIFF", "TIME_OVER", "BLOCK"]:
		ko_val = (current_hp <= 0)
	if es_ko_override != null:
		ko_val = bool(es_ko_override)

	var sound_id := sound_override
	if sound_id == "":
		match tipo_evento:
			"HIT":
				sound_id = "sfx_heavy_hit"
			"BLOCK":
				sound_id = "sfx_block"
			"WHIFF":
				sound_id = "sfx_whiff"
			"KO":
				sound_id = "voice_ko"
			"TIME_OVER":
				sound_id = "voice_time_over"
			_:
				sound_id = "sfx_heavy_hit"

	var evento_json: Dictionary = {
		"event_name": "on_combat_event",
		"source_core": "nucleo3_combate",
		"frame": Engine.get_process_frames(),
		"data": {
			"type": tipo_evento,
			"attacker": atacante,
			"defender": defensor,
			"damage": dano,
			"current_hp": hp_val,
			"combo_count": combo,
			"is_ko": ko_val,
			"sound_id": sound_id
		}
	}
	print(JSON.stringify(evento_json))
	on_combat_event.emit(evento_json)
	_publicar_en_bus_central(evento_json)
	return evento_json

func _publicar_en_bus_central(evento_json: Dictionary) -> void:
	if not is_inside_tree():
		return
	var bus = get_node_or_null("/root/EventBus")
	if bus:
		if bus.has_signal("on_combat_event"):
			bus.emit_signal("on_combat_event", evento_json)
		elif bus.has_method("on_combat_event"):
			bus.call("on_combat_event", evento_json)
	var padre = get_parent()
	if padre and padre.has_method("_on_jugador_combat_event"):
		padre.call("_on_jugador_combat_event", evento_json)

# --- REINICIO DE ROUND Y VISUALIZADOR DEBUG ---
func reiniciar_para_round(posicion_inicial: Vector2) -> void:
	Engine.time_scale = 1.0
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.restablecer_velocidad()
	global_position = posicion_inicial
	velocity = Vector2.ZERO
	current_hp = max_hp
	estado_actual = "reposo"
	collision_layer = CAPA_JUGADOR
	collision_mask = MASCARA_MUNDO
	_liberar_rival_agarrado()
	_tiempo_agarrado = 0.0
	rebotes_restantes = 0
	_tiempo_dash = 0.0
	_doble_toque_pendiente = 0.0
	_tiempo_ultima_izquierda = -1000.0
	_tiempo_ultima_derecha = -1000.0
	_tiempo_izquierda_antes_de_abajo = -1000.0
	_tiempo_derecha_antes_de_abajo = -1000.0
	_tiempo_ultimo_abajo = -1000.0
	_tiempo_ultimo_arriba = -1000.0
	_tiempo_abajo_antes_de_arriba = -1000.0
	_cooldown_ataque = 0.0
	_tiempo_tatsumaki = 0.0
	_tiempo_hadoken = 0.0
	_tiempo_doble_patada = 0.0
	_fase_doble_patada = 0
	_tiempo_embestida = 0.0
	_tiempo_abajo_arriba = 0.0
	_retroceso_abajo_arriba_aplicado = false
	_tiempo_stun = 0.0
	_en_mareo = false
	_sfx_stun_activo = false
	var gestor_sfx = get_node_or_null("/root/SfxGlobal")
	if gestor_sfx and gestor_sfx.has_method("detener_loop"):
		gestor_sfx.detener_loop("stun_j%d" % player_id)
	_rebote_suave_pendiente = false
	_tiempo_retroceso_bloqueo = 0.0
	_tiempo_efecto_bloqueo = 0.0
	_proyectil_lanzado = false
	_ataque_aereo_usado = false
	_castigo_shoryuken_pendiente = false
	_golpe_conectado_en_ataque = false
	_reset_rebotes_pared()
	_tiempo_invulnerable_rebote = 0.0
	_tiempo_efecto_rebote_pared = 0.0
	_reset_combo()
	reiniciar_contador_combo()
	for accion in _buffers_entrada.keys():
		_buffers_entrada[accion] = 0.0
	input_nucleo2 = {
		"move_x": 0, "move_y": 0, "salto": false,
		"punch": false, "kick": false, "block": false, "grab": false
	}
	desactivar_todas_hitboxes()
	_actualizar_hurtbox()
	actualizar_animacion("Reposo")
	if sprite:
		sprite.modulate = Color(1, 1, 1, 1)
	if fx_overlay:
		fx_overlay.queue_redraw()
	if debug_overlay:
		debug_overlay.queue_redraw()

func _actualizar_efectos_visuales() -> void:
	if sprite:
		if _tiempo_efecto_bloqueo > 0.0:
			var t := _tiempo_efecto_bloqueo / DURACION_RETROCESO_BLOQUEO
			sprite.modulate = Color(1.0 - 0.35 * t, 1.0 - 0.05 * t, 1.0 + 0.35 * t, 1.0)
		elif _tiempo_invulnerable_rebote > 0.0:
			sprite.modulate = Color(1.22, 1.25, 1.35, 0.85)
		elif _en_mareo and estado_actual == "dano" and _tiempo_stun > 0.0:
			var pulso := 0.5 + 0.5 * sin(float(Time.get_ticks_msec()) * 0.018)
			sprite.modulate = Color(1.0, 0.92 + 0.08 * pulso, 0.45 + 0.35 * pulso, 1.0)
		else:
			sprite.modulate = Color(1, 1, 1, 1)
	if fx_overlay:
		fx_overlay.queue_redraw()

func _on_fx_overlay_draw() -> void:
	# Efecto visual leve al bloquear un ataque (arco de guardia energético)
	if _tiempo_efecto_bloqueo > 0.0:
		var progreso := 1.0 - (_tiempo_efecto_bloqueo / DURACION_RETROCESO_BLOQUEO)
		var alpha := (1.0 - progreso) * 0.75
		var dir_mirada := -1.0 if (sprite and sprite.flip_h) else 1.0
		var altura_centro := 30.0 if estado_actual == "bloqueo_bajo" else -25.0
		var centro := Vector2(48.0 * dir_mirada, altura_centro)
		var radio := 38.0 + progreso * 26.0
		var ang_base := 0.0 if dir_mirada > 0.0 else PI
		fx_overlay.draw_arc(centro, radio, ang_base - 1.15, ang_base + 1.15, 20, Color(0.45, 0.88, 1.0, alpha), 4.0)
		fx_overlay.draw_arc(centro, radio * 0.72, ang_base - 0.85, ang_base + 0.85, 16, Color(0.85, 0.97, 1.0, alpha * 0.85), 2.5)

	# Efecto visual de rebote contra la pared al escapar de una esquina
	if _tiempo_efecto_rebote_pared > 0.0:
		var progreso_pared := 1.0 - (_tiempo_efecto_rebote_pared / DURACION_EFECTO_REBOTE_PARED)
		var alpha_pared := (1.0 - progreso_pared) * 0.9
		var centro_pared := Vector2(46.0 * _lado_efecto_rebote_pared, -30.0)
		var radio_pared := 34.0 + progreso_pared * 44.0
		var ang_pared := PI if _lado_efecto_rebote_pared > 0.0 else 0.0
		fx_overlay.draw_arc(centro_pared, radio_pared, ang_pared - 1.25, ang_pared + 1.25, 22, Color(1.0, 0.78, 0.35, alpha_pared), 5.0)
		fx_overlay.draw_arc(centro_pared, radio_pared * 0.68, ang_pared - 0.95, ang_pared + 0.95, 16, Color(1.0, 0.96, 0.8, alpha_pared), 3.0)

	# Efecto visual de mareo al romper guardia con la embestida
	if _en_mareo and estado_actual == "dano" and _tiempo_stun > 0.0:
		var t := float(Time.get_ticks_msec()) * 0.008
		for i in range(3):
			var ang := t + float(i) * (TAU / 3.0)
			var pos_estrella := Vector2(cos(ang) * 34.0, -145.0 + sin(ang) * 10.0)
			fx_overlay.draw_circle(pos_estrella, 5.5, Color(1.0, 0.9, 0.2, 0.9))

func _on_debug_overlay_draw() -> void:
	if not mostrar_cajas_debug:
		return
	
	# 1. Pushbox (Cian semitransparente)
	var pushbox = get_node_or_null("Pushbox") as CollisionShape2D
	if pushbox and pushbox.shape is RectangleShape2D:
		_dibujar_forma_rect(pushbox, Color(0.0, 1.0, 0.8, 0.12), Color(0.0, 1.0, 0.8, 0.85))
	
	# 2. Hurtbox activa (Verde semitransparente)
	if hurtbox_estandar_collision and not hurtbox_estandar_collision.disabled:
		_dibujar_forma_rect(hurtbox_estandar_collision, Color(0.0, 0.85, 0.25, 0.25), Color(0.0, 1.0, 0.35, 0.95))
	if hurtbox_baja_collision and not hurtbox_baja_collision.disabled:
		_dibujar_forma_rect(hurtbox_baja_collision, Color(0.0, 0.85, 0.25, 0.25), Color(0.0, 1.0, 0.35, 0.95))
		
	# 3. Hitboxes activas (Rojo semitransparente)
	for par in _hitboxes_registradas.values():
		var col: CollisionShape2D = par[1]
		if col and not col.disabled:
			_dibujar_forma_rect(col, Color(1.0, 0.1, 0.1, 0.35), Color(1.0, 0.2, 0.2, 0.95))

func _dibujar_forma_rect(col: CollisionShape2D, color_relleno: Color, color_borde: Color) -> void:
	if not col or not col.shape or not debug_overlay:
		return
	if col.shape is RectangleShape2D:
		var tam = col.shape.size
		var centro = debug_overlay.to_local(col.global_position)
		var r = Rect2(centro - tam / 2.0, tam)
		debug_overlay.draw_rect(r, color_relleno, true)
		debug_overlay.draw_rect(r, color_borde, false, 2.5)
