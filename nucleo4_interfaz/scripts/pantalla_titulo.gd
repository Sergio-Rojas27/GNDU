extends Control


# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	var musica = get_node_or_null("/root/MusicaGlobal")
	if musica:
		musica.reproducir_musica("TITLE")


# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(delta: float) -> void:
	pass


func _on_button_pressed() -> void:
	get_tree().change_scene_to_file("res://nucleo4_interfaz/scenes/Menu_Principal.tscn")
