# GNDU PERSONAJES

Pipeline de generación y empaquetado de sprites:

- [`sprite_pipeline/`](sprite_pipeline/): scripts Python, documentación y API local.
- [`sprite_pipeline/README.md`](sprite_pipeline/README.md): uso del pipeline.
- `sprite_pipeline/empaquetar_motor.py`: genera la lámina de 26 animaciones en el
  orden y con los nombres que usa `scenes/jugador.tscn`.
- `.gdignore` evita que Godot escanee el pipeline y sus datos.

Los datos pesados **no viven dentro del repo**:

```text
/home/cframo/Desarrollo/GNDU_datos/
├── sprites_salida/       # 438 MB
└── fotos_procesadas/     # 13 MB
```

Dentro de `sprite_pipeline/` solo hay enlaces simbólicos ignorados por git:

```text
sprite_pipeline/sprites_salida      -> ../../../GNDU_datos/sprites_salida
sprite_pipeline/fotos_procesadas    -> ../../../GNDU_datos/fotos_procesadas
```

Si los enlaces se pierden, se recrean desde `sprite_pipeline/`:

```bash
ln -s ../../../GNDU_datos/sprites_salida sprites_salida
ln -s ../../../GNDU_datos/fotos_procesadas fotos_procesadas
```

`.env` es local, contiene las claves de API y nunca se versiona; solo se
versiona `.env.example` con valores vacíos.
