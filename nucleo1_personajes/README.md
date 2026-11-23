# GNDU PERSONAJES

Pipeline de generación y empaquetado de sprites:

- [`sprite_pipeline/`](sprite_pipeline/): scripts Python, documentación y API local.
- [`sprite_pipeline/README.md`](sprite_pipeline/README.md): uso del pipeline.
- Las salidas se generan en `sprite_pipeline/sprites_salida/` y están ignoradas
  por git.
- `.env` es local, contiene las claves de API y nunca se versiona; solo se
  versiona `.env.example` con valores vacíos.
