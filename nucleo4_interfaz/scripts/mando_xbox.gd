extends Control

# Dibujo de un mando estilo Xbox hecho con nodos de Godot (sin imagenes).
# Los botones son nodos Button decorativos: la navegacion real la hace la
# pantalla de configuracion con su lista lateral.

const TAM := Vector2(420, 250)

# Orden en el que se muestran los elementos en la lista de la pantalla.
const ELEMENTOS := [
	"a", "b", "x", "y",
	"dpad_up", "dpad_down", "dpad_left", "dpad_right",
	"left_shoulder", "right_shoulder",
	"trigger_left", "trigger_right",
	"start", "back",
	"left_stick", "right_stick",
]

const ETIQUETAS := {
	"a": "A",
	"b": "B",
	"x": "X",
	"y": "Y",
	"dpad_up": "D-pad arriba",
	"dpad_down": "D-pad abajo",
	"dpad_left": "D-pad izquierda",
	"dpad_right": "D-pad derecha",
	"left_shoulder": "LB",
	"right_shoulder": "RB",
	"trigger_left": "LT",
	"trigger_right": "RT",
	"start": "Start",
	"back": "Back",
	"left_stick": "Stick izq. (L3)",
	"right_stick": "Stick der. (R3)",
}

const COLORES := {
	"a": Color("#6ab04c"),
	"b": Color("#eb4d4b"),
	"x": Color("#4a90d9"),
	"y": Color("#f1c40f"),
}

const COL_CUERPO := Color("#2b3652")
const COL_CUERPO_BORDE := Color("#55607a")
const COL_BOTON := Color("#1d2638")
const COL_BOTON_BORDE := Color("#55607a")
const COL_ACENTO := Color("#f1c40f")
const COL_TEXTO := Color("#ffffff")
const COL_TEXTO_OSCURO := Color("#1d2638")

var _botones: Dictionary = {}
var _estilos_base: Dictionary = {}
var _rects: Dictionary = {}
var _radios: Dictionary = {}
var _elemento_resaltado := ""

func _ready() -> void:
	custom_minimum_size = TAM
	size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	size_flags_vertical = Control.SIZE_SHRINK_CENTER
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_construir_botones()
	queue_redraw()

func resaltar(elemento: String) -> void:
	if elemento == _elemento_resaltado:
		return
	_elemento_resaltado = elemento
	queue_redraw()

func limpiar_resaltado() -> void:
	resaltar("")

func set_activo(activo: bool) -> void:
	modulate = Color(1, 1, 1, 1) if activo else Color(0.62, 0.62, 0.62, 1)

func _construir_botones() -> void:
	# Gatillos y hombros
	_crear_boton("trigger_left", "LT", Rect2(80, 0, 80, 18), COL_BOTON, 6, 12)
	_crear_boton("trigger_right", "RT", Rect2(260, 0, 80, 18), COL_BOTON, 6, 12)
	_crear_boton("left_shoulder", "LB", Rect2(80, 22, 80, 20), COL_BOTON, 6, 12)
	_crear_boton("right_shoulder", "RB", Rect2(260, 22, 80, 20), COL_BOTON, 6, 12)

	# Botones frontales A/B/X/Y (diamante)
	_crear_boton("y", "Y", Rect2(294, 42, 32, 32), COLORES["y"], 16, 16)
	_crear_boton("x", "X", Rect2(264, 72, 32, 32), COLORES["x"], 16, 16)
	_crear_boton("b", "B", Rect2(324, 72, 32, 32), COLORES["b"], 16, 16)
	_crear_boton("a", "A", Rect2(294, 102, 32, 32), COLORES["a"], 16, 16)

	# D-pad
	_crear_boton("dpad_up", "^", Rect2(93, 120, 24, 24), COL_BOTON, 4, 16)
	_crear_boton("dpad_down", "v", Rect2(93, 170, 24, 24), COL_BOTON, 4, 16)
	_crear_boton("dpad_left", "<", Rect2(68, 145, 24, 24), COL_BOTON, 4, 16)
	_crear_boton("dpad_right", ">", Rect2(118, 145, 24, 24), COL_BOTON, 4, 16)

	# Start / Back
	_crear_boton("back", "Back", Rect2(168, 85, 40, 18), COL_BOTON, 5, 10)
	_crear_boton("start", "Start", Rect2(212, 85, 40, 18), COL_BOTON, 5, 10)

	# Clics de los sticks (el movimiento del stick izquierdo es fijo)
	_crear_boton("left_stick", "L3", Rect2(86, 61, 48, 48), Color(0, 0, 0, 0), 24, 11)
	_crear_boton("right_stick", "R3", Rect2(288, 140, 44, 44), Color(0, 0, 0, 0), 22, 11)

func _crear_boton(elemento: String, texto: String, rect: Rect2, color: Color, radio: int, fuente: int) -> void:
	var b := Button.new()
	b.name = "Btn_" + elemento
	b.text = texto
	b.position = rect.position
	b.size = rect.size
	b.custom_minimum_size = rect.size
	b.focus_mode = Control.FOCUS_NONE
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_theme_font_size_override("font_size", fuente)
	var color_texto := COL_TEXTO_OSCURO if elemento == "y" else COL_TEXTO
	b.add_theme_color_override("font_color", color_texto)
	b.add_theme_color_override("font_hover_color", color_texto)
	b.add_theme_color_override("font_pressed_color", color_texto)
	var estilo := _estilo_boton(color, COL_BOTON_BORDE, radio)
	_estilos_base[elemento] = estilo
	_aplicar_estilo(b, estilo)
	add_child(b)
	_botones[elemento] = b
	_rects[elemento] = rect
	_radios[elemento] = radio

func _estilo_boton(color: Color, borde: Color, radio: int) -> StyleBoxFlat:
	var e := StyleBoxFlat.new()
	e.bg_color = color
	e.border_color = borde
	e.set_border_width_all(3)
	e.set_corner_radius_all(radio)
	e.anti_aliasing = false
	return e

func _aplicar_estilo(b: Button, estilo: StyleBox) -> void:
	for estado in ["normal", "hover", "pressed", "focus", "disabled"]:
		b.add_theme_stylebox_override(estado, estilo)

func _draw() -> void:
	var puntos := PackedVector2Array([
		Vector2(90, 30), Vector2(330, 30),
		Vector2(360, 42), Vector2(382, 80), Vector2(386, 130),
		Vector2(405, 180), Vector2(422, 225), Vector2(414, 250),
		Vector2(384, 250), Vector2(356, 232), Vector2(344, 205),
		Vector2(332, 195), Vector2(300, 195), Vector2(210, 200),
		Vector2(120, 195), Vector2(88, 195), Vector2(76, 205),
		Vector2(64, 232), Vector2(36, 250), Vector2(6, 250),
		Vector2(0, 225), Vector2(15, 180), Vector2(34, 130),
		Vector2(38, 80), Vector2(60, 42),
	])
	draw_colored_polygon(puntos, COL_CUERPO)
	var borde := puntos.duplicate()
	borde.append(puntos[0])
	draw_polyline(borde, COL_CUERPO_BORDE, 4.0, true)

	# Relleno del centro del D-pad y del diamante de botones
	draw_rect(Rect2(93, 145, 24, 24), COL_BOTON)
	draw_circle(Vector2(310, 88), 9.0, COL_BOTON)

	_dibujar_stick(Vector2(110, 85), 24.0)
	_dibujar_stick(Vector2(310, 162), 22.0)

	if not _elemento_resaltado.is_empty():
		_dibujar_resaltado(_elemento_resaltado)

func _dibujar_stick(centro: Vector2, radio: float) -> void:
	draw_circle(centro, radio, COL_BOTON)
	draw_arc(centro, radio, 0.0, TAU, 32, COL_BOTON_BORDE, 3.0, true)
	draw_circle(centro, radio * 0.55, COL_CUERPO)
	draw_arc(centro, radio * 0.55, 0.0, TAU, 24, COL_BOTON_BORDE, 2.0, true)

func _dibujar_resaltado(elemento: String) -> void:
	if not _rects.has(elemento):
		return
	var rect: Rect2 = _rects[elemento]
	if elemento in ["left_stick", "right_stick"]:
		var centro := rect.position + rect.size * 0.5
		draw_arc(centro, rect.size.x * 0.5 + 4.0, 0.0, TAU, 32, COL_ACENTO, 4.0, true)
		return
	var radio: int = int(_radios.get(elemento, 4))
	var estilo := StyleBoxFlat.new()
	estilo.bg_color = Color(0, 0, 0, 0)
	estilo.border_color = COL_ACENTO
	estilo.set_border_width_all(4)
	estilo.set_corner_radius_all(radio + 4)
	estilo.anti_aliasing = false
	draw_style_box(estilo, rect.grow(3))
