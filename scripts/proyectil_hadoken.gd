extends Area2D

@export var dueno_id: int = 1
@export var direccion: float = 1.0
@export var velocidad: float = 900.0
@export_range(1.5, 5.0, 0.5) var dano: float = 4.0
@export var empuje: Vector2 = Vector2(320.0, -140.0)
@export var distancia_maxima: float = 960.0

var dueno: Node = null
var _distancia_recorrida: float = 0.0

func _ready() -> void:
	if direccion < 0.0:
		$Hadoken.flip_h = true
	area_entered.connect(_on_area_entered)

func _physics_process(delta: float) -> void:
	var avance := velocidad * delta
	global_position.x += direccion * avance
	_distancia_recorrida += avance
	if _distancia_recorrida >= distancia_maxima:
		if dueno and dueno.has_method("imprimir_evento_combate"):
			dueno.imprimir_evento_combate("WHIFF", dueno_id, null, 0, 0, null, false, "sfx_whiff")
		queue_free()

func _on_area_entered(area: Area2D) -> void:
	if area.name not in ["Hurtbox-Estandar", "Hurtbox-Baja", "Hurtbox"]:
		return

	var objetivo = area.get_parent()
	if objetivo == null or not objetivo.has_method("recibir_ataque"):
		return
	var id_objetivo = objetivo.get("player_id")
	if id_objetivo != null and int(id_objetivo) == dueno_id:
		return

	var gestor_sfx = get_node_or_null("/root/SfxGlobal")
	if gestor_sfx and gestor_sfx.has_method("reproducir"):
		gestor_sfx.reproducir("kick_impact")

	var estado_antes = objetivo.get("estado_actual")
	var estaba_en_stun: bool = estado_antes == "dano"
	objetivo.recibir_ataque(dano, Vector2(empuje.x * direccion, empuje.y), dueno_id, "MEDIO", false)
	if dueno and objetivo.get("rival") != dueno and dueno.has_method("registrar_golpe_externo") and estado_antes not in ["derrota", "en_suelo", "agarrado"]:
		dueno.registrar_golpe_externo(objetivo, estaba_en_stun)
	queue_free()
