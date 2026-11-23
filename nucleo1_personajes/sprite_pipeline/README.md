# Feria Sprites — 180 frames / 37 animaciones

> Documentación técnica completa: [DOCUMENTACION_PROYECTO.md](DOCUMENTACION_PROYECTO.md)
>
> Optimización y pruebas 3×3: [OPTIMIZACION_3X3.md](OPTIMIZACION_3X3.md)
>
> Informe de viabilidad 3×3: [REPORTE_3X3.md](REPORTE_3X3.md)
>
> App Android/Kotlin por USB: [docs/APP_KOTLIN_USB.md](docs/APP_KOTLIN_USB.md)

Pipeline autónomo que convierte una foto en un set de sprites de pelea estilo
arcade CPS-2 / Marvel vs. Capcom usando:

- **1 sprite ancla** de 512×512.
- **5 hojas de cuadrícula 6×6** de 1536×1536.
- **180 PNG transparentes de 256×256**.
- **1 atlas maestro** de 3072×3840 (12 columnas × 15 filas).
- Un `manifest.json` con las 37 animaciones y sus rangos de frames.

## Instalación

```bash
cd ~/sprite-pipeline/feria_sprites_optimizacion
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# edita .env con OPENCODE_GO_KEY y POLLINATIONS_API_KEY
```

## Uso rápido

```bash
# Servicio continuo: procesa fotos nuevas en ./fotos_entrada
.venv/bin/python generar_sprites.py

# Procesa lo pendiente y termina
.venv/bin/python generar_sprites.py --once

# Prueba una sola foto
.venv/bin/python generar_sprites.py --photo /ruta/foto.jpg

# Regenera todo, ignorando caché y salidas anteriores
.venv/bin/python generar_sprites.py --force

# Ver configuración, lotes, imágenes y coste estimado sin llamar a la API
.venv/bin/python generar_sprites.py --dry-run
```

También existen `--no-process-existing`, `--discard-raw-batches` y
`--list-models`. `Ctrl+C` cierra el servicio.

## API local para la app Android (USB)

El repo incluye `servidor_api.py`, una API HTTP sin dependencias extra para que
la app Kotlin pueda subir fotos, consultar estado y ver resultados.

```bash
# Terminal 1: pipeline
.venv/bin/python generar_sprites.py

# Terminal 2: API local
.venv/bin/python servidor_api.py

# Terminal 3: USB (teléfono conectado y con depuración USB)
adb reverse tcp:8765 tcp:8765
```

- La app usa `http://127.0.0.1:8765`.
- `GET /api/status`: fase actual, progreso y fotos pendientes.
- `POST /api/photos`: sube un JPEG/PNG en el cuerpo binario con `X-Filename`.
- `GET /api/people`: personas publicadas.
- `GET /api/people/{persona}/manifest` y `/file?path=...`: resultados.
- El servidor **no inicia** el watcher; hay que arrancar `generar_sprites.py`.
- El estado se escribe en `sprites_salida/.estado.json`.

Plan completo, contrato y estructura Kotlin: [docs/APP_KOTLIN_USB.md](docs/APP_KOTLIN_USB.md).

## Empaquetado de luchador (layout A)

Empaqueta un set ya generado, sin volver a llamar a la API:

```bash
.venv/bin/python empaquetar_luchador.py --person andres_ramirez
```

Genera en `sprites_salida/andres_ramirez/`:

- `portrait.png`: 256×256 RGBA, busto desde la celda **1,1 de `hoja_01`**
  (`frames/frame_001.png`), centrado.
- `preview.png`: 256×256 RGBA, pose de presentación desde la celda configurada
  en `.env` (por defecto **3,3 de `hoja_02`** → `frames/frame_051.png`,
  `punch_neutral`), con fondo transparente.
- `spritesheet.png`: **1536×7680 RGBA**, layout A (6 columnas × 30 filas),
  las 5 hojas concatenadas y con fondo transparente.
- `pack.json`: escala, layout, baseline de pies, preview y avisos.

La celda del preview se elige en `.env`:

```bash
PREVIEW_SHEET=2
PREVIEW_CELL=3,3   # fila,columna
```

Por defecto: hoja 2, celda (3,3) = frame 51 = `punch_neutral`. `PREVIEW_CELL`
acepta `3,3`, `3.3` o `3x3`; `pack.json` registra la celda, el frame y la pose
resultantes.

Escala: la mediana de altura de las poses de pie se lleva a **250 px** con
`NEAREST`; las poses agachadas/horizontales conservan su proporción y se anclan
abajo-centro. El baseline de pies queda en `y=252` en todas las celdas.

Opciones:

```bash
# Portrait de cuerpo completo en vez de busto
.venv/bin/python empaquetar_luchador.py --person andres_ramirez --portrait full

# Cambiar la altura estándar (máximo 250 para caber en la celda)
.venv/bin/python empaquetar_luchador.py --person andres_ramirez --height 240
```

## Empaquetado para el motor GNDU (26 animaciones)

Genera una lámina con **una fila por animación**, en el orden y con los nombres
que usa `scenes/jugador.tscn`:

```bash
.venv/bin/python empaquetar_motor.py --person andres_ramirez
```

Funciona para cualquier set estándar de 180 frames y 37 animaciones. El mapeo
se hace por **ID del manifest** (`idle`, `walk_forward`, `dash`, etc.) y por
índices relativos dentro de cada animación, no por números de frame absolutos.
Si a un personaje le falta una animación requerida, el script falla indicando
cuál.

Salida en `sprites_salida/<persona>/`:

- `spritesheet_motor.png`: **1792×6656 RGBA**, 7 columnas × 26 filas, celdas de
  256×256, fondo transparente.
- `motor_config.json`: orden del motor, frames fuente, loop, fps, duración,
  frame de impacto, frame del proyectil y adaptaciones.

La escala es la misma del layout A: mediana de pie a **250 px** y pies en
**y=252**. El `motor_config.json` incluye el pivote y la referencia de frames,
velocidad y loop del `SpriteFrames` actual del motor.

### Orden canónico

```text
Reposo, Caminar_Adelante, Caminar_Atras, Agachado,
Salto_Subida, Salto_Adelante, Salto_Atras,
Dash_Adelante, Dash_Atras, Bloqueo_Alto, Bloqueo_Bajo,
Agarre, Agarrado, Stun, Tumbar,
Golpear, Punio_Arriba, Punio_Abajo, Punio_Aire,
Patada, Patada_Arriba, Patada_Abajo, Patada_Aire,
Hadoken, Shoryuken, Tatsumaki
```

### Adaptaciones sin generar arte nuevo

| Motor | Fuente |
|---|---|
| `Agachado` | primer frame de `kick_sweep` (crouch profundo neutral) |
| `Dash_Atras` | frames de `dash` en orden inverso |
| `Agarre` | `grab`: segundo frame + primero (impacto en el índice 1) |
| `Tumbar` | `knockdown`: frames 1–2 (caída + suelo) |
| `Punio_Arriba` | `special_3`: frames 2–3 (guardia + puño ascendente) |
| `Punio_Abajo` | `punch_crouch`: frames 1–2 |
| `Punio_Aire` | `punch_air`: frames 1 y 3 |
| `Patada` | `kick_neutral`: frames 1 y 3 |
| `Patada_Abajo` | `kick_sweep`: frames 1–2 |
| `Patada_Aire` | `kick_air`: frames 1 y 3 |
| `Hadoken` | `special_1`: frames 1–5; proyectil en el índice 2 |

Todo el empaquetado es local: **no consume API**.

## Configuración recomendada

```dotenv
POLLINATIONS_IMAGE_MODEL=qwen/qwen-image-2.1-turbo
POLLINATIONS_UPLOAD_REFERENCES=0
BATCH_GRID_COLS=4
BATCH_GRID_ROWS=3
BATCH_IMAGE_SIZE=1536
BATCH_CONCURRENCY=5
KEEP_RAW_BATCHES=1
SHEET_FALLBACK_GRIDS=6x3,4x3
IMAGE_PRICE_USD=0.016
PIXEL_ART=1
PIXEL_ART_ANCHOR_REF=0
PIXEL_ART_SIZE=0
PIXEL_ART_COLORS=0
PIXEL_ART_OUTLINE=0
```

- **Qwen 2.1 Turbo** es el modelo probado que respeta las acciones (puñetazos,
  patadas, saltos). FLUX 2 Klein 4B es más barato, pero deja casi todas las
  poses en guardia.
- **Fallback por hoja:** intenta **6×3** (18 poses, 10 lotes, ~USD 0.176). Si
  una hoja falla, la regenera en **4×3** (12 poses, 15 lotes, ~USD 0.256).
  **4×3 es la última opción automática.**
  - Mejor caso: ~11 imágenes ≈ **USD 0.176**.
  - Peor caso realista: si 6×3 falla en todas las hojas, ~26 imágenes ≈
    **USD 0.416**.
  - 4×3 solo: 16 imágenes ≈ **USD 0.256**, ya validado en la hoja 4.
- **3×3 y 3×2** quedan como emergencia **manual** si 4×3 también falla; no se
  usan automáticamente para no disparar el coste.

### Emergencia manual

```dotenv
# Fallback manual: 3×3
BATCH_GRID_COLS=3
BATCH_GRID_ROWS=3
BATCH_IMAGE_SIZE=1536

# Fallback manual: 3×2
BATCH_GRID_COLS=3
BATCH_GRID_ROWS=2
BATCH_IMAGE_SIZE=1024
```

### Acabado pixel-art

- `PIXEL_ART=1` mantiene el pixel-art del ancla final.
- `PIXEL_ART_ANCHOR_REF=0` usa el ancla suave para generar. Es lo recomendado
  con Qwen: si se usa un ancla pixelada como referencia, el modelo tiende a
  copiar su pose y pierde variedad de acciones.
- `PIXEL_ART_SIZE=0`, `PIXEL_ART_COLORS=0`, `PIXEL_ART_OUTLINE=0` hacen que los
  frames se bajen directamente con **BOX**, conservando el pixel-art y el
  contorno que ya trae el modelo. No se añade otro borde ni se reduce la paleta.
  Esto evita el aspecto suavizado y los bordes gruesos de versiones anteriores.

## Salida

```text
sprites_salida/<persona>/
├── anchor.png                     # ancla 512x512
├── hojas/hoja_01.png ... hoja_05.png
├── frames/frame_001.png ... frame_180.png
├── master_sheet_180.png           # 3072x3840, 12x15, RGBA
├── guia_movimientos.png           # 37 filas, una por animación
├── qa/animaciones/<id>.png       # tira individual de cada animación
├── manifest.json                 # 37 animaciones, rangos y metadatos
├── analysis.json                 # apariencia + expresión fijadas
└── run.json                      # hash de la foto y estado de finalización
```

La foto original se mueve a `fotos_procesadas/` únicamente cuando la salida se
publica completa. Si algo falla, la foto permanece en `fotos_entrada/` y el
trabajo intermedio en `sprites_salida/.trabajo/` permite reanudar sin repetir
las hojas ya generadas. Las salidas anteriores con el mismo nombre de persona
se conservan en `sprites_salida/.historico/`.

## Contrato de generación

- La cara, el peinado, la vestimenta, los colores, la expresión y las
  proporciones se fijan en el análisis de DeepSeek y en el sprite ancla.
- Los lotes permiten que el modelo no tenga que dibujar 36 poses de una vez.
  Cada lote se valida: si no contiene exactamente las poses esperadas, se
  reintenta antes de publicar la salida.
- El prompt prohíbe texto, etiquetas y códigos de frame dentro de la imagen.
  También fija el vello facial según la descripción: no añade barba a personas
  que no la tienen.
- El fondo de cada celda se estima desde el borde y se elimina por relleno
  conectado; también se eliminan sombras grises de contacto. Las hojas fuente
  se recomponen con fondo `#808080` y los frames se guardan con alfa.
- El orden de los frames es izquierda→derecha, arriba→abajo, y el atlas
  maestro usa ese mismo orden.
- Tras recortar los frames, el script genera automáticamente
  `guia_movimientos.png` (las 37 animaciones en filas etiquetadas) y una tira
  `qa/animaciones/<id>.png` por animación. Son archivos de revisión visual; no
  alteran los sprites ni el atlas.

## Privacidad y costes

- El pipeline envía la foto a OpenCode Go y a Pollinations para generar los
  sprites. Asegúrate de tener consentimiento de cada persona fotografiada.
- Con `POLLINATIONS_UPLOAD_REFERENCES=0` (recomendado y probado), la referencia
  viaja en Base64 a `/v1/images/edits` y no se publica una URL temporal.
  Con `1`, las referencias se suben a `media.pollinations.ai` para usar
  `image=<URL>`; son URLs no listadas y expiran según la política de Pollinations.
- Con **4×3 a 1536**: 1 análisis de visión, 1 ancla y 15 lotes de imagen
  (16 imágenes facturables). A USD 0.016 por imagen, el set completo cuesta
  aproximadamente **USD 0.256**; si se reutiliza el ancla, ~USD 0.24.
  El baseline de 31 imágenes costaba ~USD 0.50: ahorro de **~49 %**.
- Con 3×3 a 1536: 1 ancla + 20 lotes (21 imágenes), ~USD 0.336.
- Con 3×2 a 1024: 1 ancla + 30 lotes (31 imágenes), ~USD 0.48.
- `BATCH_CONCURRENCY` controla los lotes paralelos. `BATCH_IMAGE_SIZE` define
  el tamaño de cada lote. `KEEP_RAW_BATCHES=0` o `--discard-raw-batches`
  elimina `lotes/` tras el QA automático.
- La coherencia visual se maximiza con el ancla, el seed y prompts idénticos de
  identidad, pero ningún modelo generativo garantiza matemáticamente un 100 %
  de consistencia. Revisa siempre las hojas y los frames marcados como dudosos
  en `manifest.json`.

## Estado de las pruebas

- 3×3 a 1024 falla con FLUX 2 Klein y con Qwen (6–10 personajes, filas
  solapadas). No es un fallo del recortador: el modelo no dibuja 9 cuerpos
  separados en celdas de ~341×341.
- 3×3 a 1536 con Qwen pasó una hoja completa de prueba (hoja 2: saltos,
  puñetazos y patadas): 4/4 lotes, 36/36 frames, acciones claras.
- 4×3 a 1536 con Qwen pasó la **hoja 4** (la más exigente: daño aéreo, derribo,
  wake-up y especiales): **3/3 lotes, 12/12 personajes, 36/36 frames**. Coste
  del set: **~USD 0.256** (24 % menos que 3×3). Ver `PRUEBA_4X3.md`.
- **Andrés Ramírez completó el set real con la cadena 6×3**: 5/5 hojas,
  180 frames, 37 animaciones y master. Solo hubo **un reintento** (hoja 4,
  personaje que tocaba el borde); **4×3 no fue necesario**. Coste real:
  **USD 0.192**; tiempo: 3m43s. Salida: `sprites_salida/andres_ramirez/`.
- 6×3 a 1536 pasó primero el **lote más difícil** F109–F126: **18/18
  personajes, 1 solo intento, USD 0.016**. Después se validó el set completo de
  Andrés (arriba). Ver `PRUEBA_6X3.md`.
- **Fallback por hoja implementado:** 6×3 → 4×3, con **4×3 como última opción
  automática**. Preflight del primer lote: si falla, no gasta el resto de la
  hoja en ese grid. Probado con fallo simulado, sin API. 3×3/3×2 quedan como
  emergencia manual.
- **Validación estricta implementada:** conteo exacto, filas, borde, tamaño
  mínimo y solape severo (>35 % o IoU >20 %) como rechazo; solape 10–35 % como
  warning. Probada contra 24 lotes ya aceptados: **0 falsos rechazos**.
- **Seed fijo 424242**. No se cambia en reintentos para no arriesgar identidad.
- `--dry-run` muestra configuración, lotes, imágenes y coste sin llamar a la API.
- FLUX 3 Klein con ancla + maniquí de pose en dos referencias, en ambos
  órdenes: mantuvo identidad y estilo, pero **no copió la pose** (siguió en
  guardia). Ver `PRUEBA_FLUX_POSE.md`.
- FLUX.2 Dev free (open-source) con **silueta negra** de pose: copió el
  uppercut y respetó los colores en **una sola pose**. La **hoja 3×3 falló**
  (1024×1024, 12 personajes en 4×3 y bordes). La comparación 3×2 con Cecilia
  (F050–F055) mantuvo el layout, pero **no siguió las poses** y desvió la
  identidad. **No cumple para producción.** Ver `PRUEBA_FLUX_DEV_FREE.md` y
  `PRUEBA_FREE_VS_QWEN.md`.
- **Cecilia completó el set real** con Qwen 3×3 a 1536: 20/20 lotes,
  180 frames, 5 hojas y 37 animaciones. Solo el lote 14 (daño aéreo/derribo)
  necesitó un reintento; se corrigió el filtro para aceptar siluetas
  anchas/bajas (personajes tumbados). Salida: `sprites_salida/cecilia_diaz/`.
- La evidencia y las tiras de revisión están en `pruebas/qwen_3x3_1536/`.
- El set publicado de Isabella se conserva como muestra del flujo anterior con
  FLUX; para regenerarlo con la configuración recomendada usa `--force` o
  `--photo` sobre la foto original.
