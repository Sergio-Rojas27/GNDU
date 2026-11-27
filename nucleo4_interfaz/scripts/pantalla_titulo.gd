extends Control


# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("TITLE")


# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(delta: float) -> void:
	pass

func _input(event: InputEvent) -> void:
	if MenuNavegacion.es_confirmar(event) and MenuNavegacion.jugador_de(event) != 0:
		get_viewport().set_input_as_handled()
		_on_button_pressed()

func _on_button_pressed() -> void:
	MenuNavegacion.sonar_boton()
	get_tree().change_scene_to_file("res://nucleo4_interfaz/scenes/Menu_Principal.tscn")
