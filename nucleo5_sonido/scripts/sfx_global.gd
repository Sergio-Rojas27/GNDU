extends Node

# Gestor global de efectos de sonido (SFX)
# Reproduce los OGG de assets/sfx_ogg en el bus SFX, independiente del bus Music.
# Los reproductores son polifónicos y no siguen Engine.time_scale (a diferencia de la música).

const RUTA_SFX := "res://assets/sfx_ogg/"
const CATALOGO_SFX: Dictionary = {
	"ascending_special": "sfx_ascending_special.ogg",
	"block": "sfx_block.ogg",
	"button": "sfx_button.ogg",
	"dash": "sfx_dash.ogg",
	"draw": "sfx_draw.ogg",
	"jump": "sfx_jump.ogg",
	"kick": "sfx_kick.ogg",
	"kick_impact": "sfx_kick_impact.ogg",
	"ko": "sfx_ko.ogg",
	"landing": "sfx_landing.ogg",
	"projectile": "sfx_projectile.ogg",
	"punch": "sfx_punch.ogg",
	"punch_impact": "sfx_punch_impact.ogg",
	"ready_fight": "sfx_ready_fight.ogg",
	"round1": "sfx_round1.ogg",
	"round2": "sfx_round2.ogg",
	"round3": "sfx_round3.ogg",
	"spin_special": "sfx_spin_special.ogg",
	"stun_loop": "sfx_stun_loop.ogg"
}
const CANTIDAD_REPRODUCTORES := 16

var reproductores: Array[AudioStreamPlayer] = []
var streams_cacheados: Dictionary = {}
var _siguiente_reproductor: int = 0
var _loops: Dictionary = {}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_asegurar_bus_sfx()
	for i in CANTIDAD_REPRODUCTORES:
		var reproductor := AudioStreamPlayer.new()
		reproductor.name = "SFXPlayer_%02d" % i
		reproductor.bus = "SFX"
		reproductor.process_mode = Node.PROCESS_MODE_ALWAYS
		add_child(reproductor)
		reproductores.append(reproductor)

func _asegurar_bus_sfx() -> void:
	if AudioServer.get_bus_index("SFX") != -1:
		return
	AudioServer.add_bus()
	var idx := AudioServer.get_bus_count() - 1
	AudioServer.set_bus_name(idx, "SFX")
	AudioServer.set_bus_send(idx, "Master")

func resolver_ruta_sfx(clave_o_ruta: String) -> String:
	var clave := clave_o_ruta.strip_edges()
	var clave_min := clave.to_lower()
	if CATALOGO_SFX.has(clave_min):
		return RUTA_SFX + CATALOGO_SFX[clave_min]
	if clave_min.ends_with(".ogg") and ResourceLoader.exists(RUTA_SFX + clave_min):
		return RUTA_SFX + clave_min
	return clave

func reproducir(clave_o_ruta: String, volumen: float = 1.0) -> void:
	var ruta := resolver_ruta_sfx(clave_o_ruta)
	if ruta == "":
		return
	var stream: AudioStream = null
	if streams_cacheados.has(ruta):
		stream = streams_cacheados[ruta]
	elif ResourceLoader.exists(ruta):
		stream = load(ruta) as AudioStream
		if stream:
			streams_cacheados[ruta] = stream
	else:
		push_warning("SfxGlobal: no se encontró el efecto de audio en " + ruta)
		return
	if stream == null or reproductores.is_empty():
		return
	var reproductor := _tomar_reproductor()
	reproductor.stream = stream
	reproductor.volume_db = linear_to_db(clampf(volumen, 0.001, 2.0))
	reproductor.pitch_scale = 1.0
	reproductor.play()

func reproducir_loop(clave_o_ruta: String, llave: String, volumen: float = 1.0) -> void:
	if llave == "" or _loops.has(llave):
		return
	var ruta := resolver_ruta_sfx(clave_o_ruta)
	if ruta == "":
		return
	var stream: AudioStream = null
	if streams_cacheados.has(ruta):
		stream = streams_cacheados[ruta]
	elif ResourceLoader.exists(ruta):
		stream = load(ruta) as AudioStream
		if stream:
			streams_cacheados[ruta] = stream
	else:
		push_warning("SfxGlobal: no se encontró el efecto de audio en " + ruta)
		return
	if stream == null:
		return
	var copia := stream.duplicate() as AudioStream
	if copia == null:
		return
	if copia is AudioStreamOggVorbis:
		copia.loop = true
	var reproductor := AudioStreamPlayer.new()
	reproductor.name = "SFXLoop_" + llave
	reproductor.bus = "SFX"
	reproductor.process_mode = Node.PROCESS_MODE_ALWAYS
	reproductor.stream = copia
	reproductor.volume_db = linear_to_db(clampf(volumen, 0.001, 2.0))
	reproductor.pitch_scale = 1.0
	add_child(reproductor)
	reproductor.play()
	_loops[llave] = reproductor

func detener_loop(llave: String) -> void:
	if not _loops.has(llave):
		return
	var reproductor: AudioStreamPlayer = _loops[llave]
	_loops.erase(llave)
	if is_instance_valid(reproductor):
		reproductor.stop()
		reproductor.queue_free()

func _tomar_reproductor() -> AudioStreamPlayer:
	var total := reproductores.size()
	for i in total:
		var idx := (_siguiente_reproductor + i) % total
		if not reproductores[idx].playing:
			_siguiente_reproductor = (idx + 1) % total
			return reproductores[idx]
	var elegido := reproductores[_siguiente_reproductor % total]
	_siguiente_reproductor = (_siguiente_reproductor + 1) % total
	return elegido
