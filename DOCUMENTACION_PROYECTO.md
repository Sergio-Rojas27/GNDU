# Feria Sprites — Documentación técnica y funcional

> **Nota (2026-11-21):** este documento describe el baseline original. La copia
> optimizada `feria_sprites_optimizacion` usa **Qwen 3×3 a 1536** (20 lotes)
> como configuración recomendada y **Qwen 3×2 a 1024** como fallback. Ver
> `README.md` y `OPTIMIZACION_3X3.md` de esta copia.

**Proyecto:** pipeline automático de sprites de pelea para feria  
**Ubicación:** `~/sprite-pipeline/feria_sprites/`  
**Entrypoint:** `generar_sprites.py`  
**Estado:** funcional; última salida completa verificada: `franklin_moreno`  
**Modelo de imagen actual:** `qwen/qwen-image-2.1-turbo`  
**Modelo de visión:** `deepseek-v4.1-flash` vía OpenCode Go  
**Fecha de esta revisión:** 2026-11-21

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Qué problema resuelve](#2-qué-problema-resuelve)
3. [Resultados que produce](#3-resultados-que-produce)
4. [Arquitectura general](#4-arquitectura-general)
5. [Estructura del proyecto](#5-estructura-del-proyecto)
6. [Tecnologías utilizadas](#6-tecnologías-utilizadas)
7. [Instalación y configuración](#7-instalación-y-configuración)
8. [Flujo completo paso a paso](#8-flujo-completo-paso-a-paso)
9. [Catálogo de las 37 animaciones](#9-catálogo-de-las-37-animaciones)
10. [Generación por lotes 3×2](#10-generación-por-lotes-32)
11. [Recorte, fondo y limpieza](#11-recorte-fondo-y-limpieza)
12. [Ensamble de hojas, frames y atlas](#12-ensamble-de-hojas-frames-y-atlas)
13. [Guía de movimientos y QA](#13-guía-de-movimientos-y-qa)
14. [Contratos de las APIs](#14-contratos-de-las-apis)
15. [Consumos: llamadas, costo, tiempo, disco y RAM](#15-consumos-llamadas-costo-tiempo-disco-y-ram)
16. [Manejo de errores y reanudación](#16-manejo-de-errores-y-reanudación)
17. [QA: validaciones automáticas y revisión visual](#17-qa-validaciones-automáticas-y-revisión-visual)
18. [Seguridad, privacidad y licencias](#18-seguridad-privacidad-y-licencias)
19. [Limitaciones conocidas](#19-limitaciones-conocidas)
20. [Operación recomendada en feria](#20-operación-recomendada-en-feria)
21. [Solución de problemas](#21-solución-de-problemas)
22. [Comparación con el diseño original de 5 imágenes](#22-comparación-con-el-diseño-original-de-5-imágenes)
23. [Mejoras posibles](#23-mejoras-posibles)
24. [Glosario](#24-glosario)
25. [Apéndice: inventario actual y comandos](#25-apéndice-inventario-actual-y-comandos)

---

## 1. Resumen ejecutivo

`generar_sprites.py` convierte una fotografía de una persona en un conjunto de sprites 2D de pelea con estética pixel-art arcade.

El resultado contractual es:

- **1 sprite ancla** de 512×512.
- **180 frames únicos** de 256×256.
- **37 animaciones** de pelea.
- **5 hojas fuente** de 1536×1536 con 36 poses cada una (6×6).
- **1 atlas maestro** de 3072×3840 (12 columnas × 15 filas).
- **1 guía de movimientos** con las 37 animaciones organizadas por filas.
- **37 tiras individuales de QA**, una por animación.
- Frames PNG con transparencia real.

La persona, su cara, pelo, barba, ropa y accesorios se fijan en un análisis de visión y en un sprite ancla. Las animaciones se generan después en **30 lotes de 6 poses** y se reconstruyen geométricamente.

El pipeline está preparado para funcionar como servicio continuo:

```text
fotos_entrada/ → procesamiento → sprites_salida/<persona>/
```

La foto original se archiva en `fotos_procesadas/` solo cuando la salida queda completa.

---

## 2. Qué problema resuelve

Generar una hoja de sprites de 36 poses con un modelo de imagen en una sola llamada es poco fiable: el modelo suele producir 6, 9 o 12 personajes, cambia la cuadrícula y a veces deja sombras.

Este proyecto resuelve ese problema separando la generación en dos capas:

1. **Generación controlada:** 30 lotes de 6 poses en una cuadrícula 3×2.
2. **Reconstrucción determinista:** cada lote se analiza, se separan los seis personajes, se limpian, se escalan y se vuelven a colocar en la hoja final 6×6.

Eso permite mantener:

- Un layout final exacto.
- Frames completos, sin fragmentos de personajes.
- Fondo transparente.
- Un atlas con dimensiones fijas.
- Recuperación tras fallos sin perder los lotes ya pagados.
- Una guía visual para revisar las 37 animaciones.

No entrena ningún modelo local ni usa GPU. Todo el trabajo pesado de generación ocurre en APIs; el procesamiento de imágenes es local con Pillow y NumPy.

---

## 3. Resultados que produce

### 3.1 Especificación de salida

| Artefacto | Dimensiones / cantidad | Formato | Uso |
|---|---|---|---|
| `anchor.png` | 512×512 | RGB | Identidad y vestuario de referencia |
| `hojas/hoja_01.png ... hoja_05.png` | 1536×1536 cada una | RGB, fondo gris `#808080` | Revisión de las 5 hojas 6×6 |
| `frames/frame_001.png ... frame_180.png` | 256×256 cada uno | RGBA transparente | Uso principal en el motor |
| `master_sheet_180.png` | 3072×3840 | RGBA transparente | Atlas único, 12×15 |
| `guia_movimientos.png` | Variable; actual 1319×3830 | RGB | Guía visual de las 37 animaciones |
| `qa/animaciones/<id>.png` | 256×N × 290 px | RGB con header | Tira individual por animación |
| `manifest.json` | — | JSON | Rangos, loops, guías y metadatos |
| `analysis.json` | — | JSON | Apariencia y expresión fijadas |
| `run.json` | — | JSON | Hash de la foto y estado de finalización |
| `lotes/*.png` | 1536×1536 | RGB | Lotes crudos de generación; QA/debug |

### 3.2 Orden de lectura

Los frames se numeran globalmente de `001` a `180` en orden:

```text
izquierda → derecha
arriba → abajo
```

En el atlas maestro, para un frame `N`:

```text
columna = (N - 1) % 12
fila    = (N - 1) // 12
x       = columna * 256
y       = fila * 256
```

### 3.3 Ejemplo real

Salida actual de Franklin:

```text
sprites_salida/franklin_moreno/
├── anchor.png
├── hojas/
│   ├── hoja_01.png
│   ├── hoja_02.png
│   ├── hoja_03.png
│   ├── hoja_04.png
│   └── hoja_05.png
├── frames/
│   └── frame_001.png ... frame_180.png
├── lotes/
│   └── 31 lotes crudos (30 válidos + 1 intento fallido)
├── qa/
│   └── animaciones/
│       └── 37 tiras, una por animación
├── guia_movimientos.png
├── master_sheet_180.png
├── manifest.json
├── analysis.json
└── run.json
```

---

## 4. Arquitectura general

```mermaid
flowchart TD
    A[Foto en fotos_entrada] --> B[Vigilante watchdog]
    B --> C[Esperar archivo estable]
    C --> D[Hash + nombre de persona]
    D --> E[Preparar JPEG de referencia]
    E --> F[DeepSeek Vision: apariencia + expresión]
    F --> G[Ancla 512x512 con Qwen Turbo]
    G --> H[30 lotes 3x2 de 6 poses]
    H --> I[Separar componentes, limpiar fondo y sombras]
    I --> J[180 frames RGBA 256x256]
    J --> K[5 hojas 6x6 de 1536]
    J --> L[Atlas maestro 3072x3840]
    J --> M[Guía de movimientos + 37 tiras QA]
    K --> N[Publicación atómica]
    L --> N
    M --> N
    N --> O[fotos_procesadas/]
```

### Decisiones de diseño

- **Generación por lotes:** reduce el fallo de layout de 36 poses a 6.
- **Ancla única:** estabiliza cara, ropa y paleta.
- **Seed fija `424242`:** reduce variación entre imágenes.
- **Referencia de identidad:** la foto y el ancla se envían como referencia visual.
- **Procesamiento determinista:** el recorte, la transparencia y el atlas no dependen de un modelo.
- **Reanudación:** los lotes crudos y los frames ya generados se conservan.
- **Publicación atómica:** se publica el directorio completo o no se publica.
- **Histórico:** nunca se borra silenciosamente una salida anterior con el mismo nombre.

---

## 5. Estructura del proyecto

```text
feria_sprites/
├── .env                         # claves reales; ignorado por git
├── .env.example                 # plantilla
├── .gitignore
├── README.md                    # guía corta de uso
├── DOCUMENTACION_PROYECTO.md    # este documento
├── requirements.txt
├── generar_sprites.py           # pipeline completo
├── .venv/                       # entorno virtual local
├── fotos_entrada/               # fotos pendientes; vigilada
├── fotos_procesadas/            # fotos ya procesadas
└── sprites_salida/
    ├── .trabajo/                # stages reanudables
    ├── .historico/              # salidas anteriores
    └── <persona>/
```

### Carpetas de estado

- **`.trabajo/`**: stages por persona + hash de foto. Si el proceso falla, se puede reanudar.
- **`.historico/`**: salidas anteriores reemplazadas; incluye la primera salida defectuosa de Franklin.
- **`fotos_procesadas/`**: copia/movimiento de la foto original tras éxito.

### Nombres de persona

El nombre del archivo se convierte en el nombre de la carpeta:

```text
Juan Pérez.jpg  → juan_perez
Sergio Rojas.jpg → sergio_rojas
```

Reglas:

- Se eliminan acentos.
- Se reemplazan espacios y símbolos por `_`.
- Se convierte a minúsculas.
- Se recorta a 80 caracteres.
- Si queda vacío, se usa un hash de la foto.

---

## 6. Tecnologías utilizadas

### 6.1 Runtime y librerías

Versiones observadas en el entorno del proyecto:

| Tecnología | Versión observada | Rol |
|---|---:|---|
| Python | 3.14.10 | Runtime |
| `requests` | 2.34.2 | HTTP/retry/API |
| `Pillow` | 13.0.0 | PNG, RGBA, corte, composición, matting básico, tipografía |
| `numpy` | 2.5.5 | Máscaras, flood fill, componentes, alpha |
| `python-dotenv` | 1.2.4 | Carga de `.env` |
| `watchdog` | 6.0.0 | Vigilancia de carpeta |
| `ruff` | 0.17.6 | Lint de desarrollo; no es dependencia de ejecución |

`requirements.txt`:

```txt
requests>=2.31,<3
Pillow>=10.0,<14
numpy>=1.26,<3
python-dotenv>=1.0,<2
watchdog>=4.0,<7
```

### 6.2 Servicios externos

| Servicio | Modelo / endpoint | Uso |
|---|---|---|
| OpenCode Go | `deepseek-v4.1-flash` | Visión: cara, ropa, edad, expresión |
| OpenCode Go | `https://opencode.ai/inference/go/openai/v1/chat/completions` | Endpoint OpenAI-compatible |
| Pollinations | `qwen/qwen-image-2.1-turbo` | Ancla y 30 lotes de sprites |
| Pollinations | `gen.pollinations.ai/image/{prompt}` | Generación por GET |
| Pollinations | `/v1/images/generations` y `/v1/images/edits` | Fallback si la URL es demasiado larga o no hay URL de referencia |
| Pollinations Media | `media.pollinations.ai/upload` | URLs temporales de referencia |

### 6.3 Técnicas internas

- SHA-256 para identidad de fotos.
- Cola `queue.Queue` y un solo hilo worker.
- Reintentos exponenciales con jitter.
- JSON estricto + reparación.
- Flood fill de fondo.
- Conectividad de componentes con BFS a resolución reducida.
- Normalización de escala y alpha duro.
- Composición de atlas.
- Publicación atómica con `os.replace`.
- Generación de guías con Pillow/ImageDraw.

### 6.4 Lo que no se usa

- No hay GPU local.
- No hay modelo local.
- No se usa `rembg`; se descartó por consumo de memoria.
- No se usa OpenCV, SciPy ni torch para el procesamiento.
- No se entrena ni se fine-tunea ningún modelo.

---

## 7. Instalación y configuración

### 7.1 Instalación

```bash
cd ~/sprite-pipeline/feria_sprites
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
```

### 7.2 `.env`

```dotenv
# OpenCode Go
OPENCODE_GO_KEY=...

# Pollinations
POLLINATIONS_API_KEY=...

# 1: subir referencias a media.pollinations.ai y usar image=URL
# 0: enviar la referencia en Base64 a /v1/images/edits
POLLINATIONS_UPLOAD_REFERENCES=1

# Opcional
POLLINATIONS_IMAGE_MODEL=qwen/qwen-image-2.1-turbo
```

- **No** subir `.env` a git.
- **No** pegar las claves en logs.
- `chmod 600` limita la lectura al usuario del proyecto.
- El modelo alternativo puede cambiarse sin tocar el código con `POLLINATIONS_IMAGE_MODEL`.

### 7.3 Verificación mínima

```bash
.venv/bin/python - <<'PY'
import generar_sprites as g
print(g.IMAGE_MODEL)
print(len(g.ANIMATIONS), len(g.FRAMES))
PY
```

Resultado esperado:

```text
qwen/qwen-image-2.1-turbo
37 180
```

---

## 8. Flujo completo paso a paso

### Paso 0 — Arranque

1. Se carga `.env`.
2. Se exigen `OPENCODE_GO_KEY` y `POLLINATIONS_API_KEY`.
3. Se crean `fotos_entrada/`, `fotos_procesadas/` y `sprites_salida/`.
4. Se valida el catálogo en memoria:
   - 37 animaciones.
   - 180 frames contiguos.
   - 5 hojas de 36.
5. Se instancia el cliente de visión y el cliente de imágenes.
6. Se selecciona el modo: watcher, `--once` o `--photo`.

Si falta una clave, el programa sale con código 2 y muestra qué variable falta.

### Paso 1 — Detección de foto

Modo continuo:

- `watchdog` observa `fotos_entrada/` sin recursión.
- Se aceptan `.jpg`, `.jpeg`, `.jpe`, `.jfif`, `.png`, `.webp`, `.bmp`, `.tif`, `.tiff`.
- Se ignoran archivos ocultos y temporales de Office.
- Un evento `created` o `moved` encola la ruta.
- Se deduplica por ruta para no procesar dos veces el mismo evento.
- Un solo worker procesa la cola, de forma serial.
- Al arrancar, por defecto, también procesa las fotos que ya estén en la carpeta (`--no-process-existing` lo evita).

### Paso 2 — Archivo estable

Antes de leer la foto:

- Se espera a que tamaño y `mtime` dejen de cambiar.
- Margen de estabilidad: 2 segundos.
- Tiempo máximo de espera: 120 segundos.
- Se valida dos veces con Pillow (`verify()` y `load()`).
- Si el archivo sigue escribiéndose, se espera.
- Si no se estabiliza, falla y deja la foto en la entrada.

Esto evita procesar una foto a medio copiar desde una cámara o USB.

### Paso 3 — Nombre, hash, salida existente y reanudación

1. Se calcula el SHA-256 de la foto.
2. Se deriva el slug de persona del nombre del archivo.
3. Se comprueba si ya existe una salida completa:
   - `run.json` válido.
   - Mismo hash de foto.
   - 180 frames.
   - master de 3072×3840.
4. Si existe una salida completa:
   - No se gasta API.
   - Se archiva la foto en `fotos_procesadas/`.
5. Si no existe:
   - Se prepara un stage en `sprites_salida/.trabajo/<persona>_<hash12>/`.
   - Si hay lotes/frames previos, se reutilizan.
6. `--force` elimina el stage y fuerza regeneración.
7. La foto se compacta:
   - Corrige orientación EXIF.
   - Compone alfa sobre blanco si aplica.
   - Redimensiona a un máximo de 1280×1280.
   - Guarda JPEG de calidad 92.
   - Ese JPEG se envía a visión y al modelo de imagen.

### Paso 4 — Análisis de visión

Se envía la foto y un prompt que exige un JSON estricto:

```json
{
  "appearance": "descripción en inglés de 60 a 75 palabras",
  "expression": "una de las seis expresiones permitidas"
}
```

La descripción debe cubrir:

- Forma de cara, ojos, cejas, nariz, tono de piel.
- Pelo, barba, bigote, lentes.
- Edad aparente y complexión.
- Camisa/chaqueta, cuello, botones, bolsillos, logos, colores.
- Pantalón, zapatos, reloj y accesorios.
- Ignorar el fondo.

La expresión se elige entre:

```text
fierce angry scowl
manic joyful grin
dizzy drunk goofy face
wide-eyed terrified panic
shocked jaw-drop surprise
deadpan serious glare
```

Mecánica:

- Se usa JSON mode.
- Se valida el número de palabras.
- Se valida que la expresión sea exacta.
- Si el JSON no cumple, se hacen hasta dos reparaciones.
- Se guarda el resultado en `analysis.json`.

**La expresión no es aleatoria por frame.** El modelo de visión elige una sola expresión por persona según la foto; después se reutiliza en todos los frames y reintentos.

### Paso 5 — Sprite ancla

- Modelo actual: `qwen/qwen-image-2.1-turbo`.
- Seed: `424242`.
- Resolución solicitada: 512×512.
- Referencia visual: la foto original procesada.
- Fondo solicitado: gris neutro `#808080`.
- Pose: guardia lateral de tres cuartos.
- Vestuario: el descrito por DeepSeek.
- Se valida que el ancla no esté vacía.
- Se normaliza a 512×512.
- Si el modelo principal falla, se permite fallback a `flux` con descripción textual.
- Se guarda `anchor.png`.

El ancla es la referencia de identidad para todos los lotes de sprites.

### Paso 6 — Generación de 30 lotes

Cada hoja 6×6 tiene 36 frames. Se dividen en **6 lotes de 6 frames contiguos**.

```text
5 hojas × 6 lotes = 30 lotes
6 poses por lote = 180 frames
```

Cada lote pide una cuadrícula **3 columnas × 2 filas** con:

- Seis personajes completos.
- La misma identidad y ropa del ancla.
- La misma expresión.
- Las seis acciones del tramo de frames.
- Fondo gris.
- Sin sombras.
- Sin texto, rejilla ni séptima figura.
- Seed fija.
- Tamaño de generación 1536×1536.

Ejemplo de distribución:

| Hoja | Lote | Frames globales |
|---|---:|---|
| 1 | 1 | F001–F006 |
| 1 | 2 | F007–F012 |
| ... | ... | ... |
| 5 | 6 | F175–F180 |

Cada lote se guarda en `lotes/hoja_XX_lote_YY.png`. Si el layout no es válido, se reintenta hasta 2 veces. Si existe un lote crudo cacheado, se intenta reutilizar antes de volver a pagar una generación.

### Paso 7 — Extracción de seis personajes

Para cada lote:

1. Se detectan los componentes conexos de la imagen.
2. Se descartan motas y componentes pequeños.
3. Se exige exactamente seis personajes grandes.
4. Se agrupan en dos filas de tres usando el mayor hueco vertical entre centros.
5. Se ordenan de izquierda a derecha y de arriba a abajo.
6. Se valida que cada personaje tenga altura y área suficientes.
7. Se avisa si un personaje toca un borde; si no está cortado, se conserva.

Si no hay exactamente seis personajes o no forman 3+3, el lote falla y se reintenta. Esto es lo que impide volver a obtener fragmentos.

### Paso 8 — Limpieza de fondo y sombras

El modelo no siempre respeta el gris `#808080`, así que el pipeline no depende de ese color fijo.

Por cada personaje:

1. Se estima el color dominante del fondo desde el borde de la imagen.
2. Se hace flood fill desde los bordes con una tolerancia de color.
3. Se eliminan también píxeles casi idénticos al fondo, aunque estén encerrados entre brazos o piernas.
4. Se eliminan sombras de contacto grisáceas de baja saturación en la zona inferior.
5. Se recorta el personaje con padding.
6. Se eliminan motas y restos pequeños de etiquetas.
7. El alfa se endurece para conservar el aspecto pixel-art:
   - alpha ≥ 96 → 255
   - alpha < 96 → 0

Limitación conocida: si una persona viste ropa de un gris casi idéntico al fondo, el matting automático puede abrir huecos. Hay que revisarlo visualmente.

### Paso 9 — Normalización de los frames

Los seis personajes de un lote se escalan con un factor común, para no romper la escala relativa entre poses:

- Se calcula la mediana de las alturas.
- Se apunta a ~226 px de alto.
- Se limita el ancho para que el efecto más ancho quepa.
- Se colocan en una celda de 256×256.
- Se alinean al pie con 8 px de margen inferior.
- Se guardan como `frame_001.png` ... `frame_180.png`.
- Todos son RGBA.

### Paso 10 — Hojas fuente limpias

Se reconstruyen las 5 hojas finales de 1536×1536:

- Fondo uniforme `#808080`.
- 36 frames por hoja.
- Orden de lectura.
- Sin sombras.
- Sin texto.
- Sin etiquetas.
- Sin recortes de personajes.

Las hojas son de revisión y también sirven como vista consolidada de la animación; el motor puede usar los frames individuales o el atlas.

### Paso 11 — Guía de movimientos

Se generan automáticamente:

#### `guia_movimientos.png`

Una fila por animación:

- ID de animación.
- Rango de frames.
- Etiqueta en español.
- Todos sus frames en miniatura de 96×96.
- Fondo gris por celda y fondo oscuro para las etiquetas.

En el ejemplo de Franklin mide `1319×3830`.

#### `qa/animaciones/<id>.png`

Una tira individual por animación:

- Header oscuro con ID, rango y etiqueta.
- Frames a resolución nativa 256×256.
- Fondo gris.
- 37 archivos.

Estas guías no se usan en el juego; son para QA y revisión de movimiento.

### Paso 12 — Atlas y manifiesto

#### Master

- 3072×3840.
- RGBA transparente.
- 12 columnas × 15 filas.
- 180 celdas de 256×256.
- Frames en orden global.

#### `manifest.json`

Incluye:

- Persona y foto de origen.
- Hash de la foto.
- Expresión.
- Fondo.
- Frames totales.
- 37 animaciones con rango, cantidad, hojas, loop y guía.
- Configuración del grid.
- Modelo de imagen usado.
- Guía de movimientos.
- Warnings de QA.

#### `run.json`

- `completed: true`
- Hash de la foto.
- Fecha.
- 180 frames.
- Referencia al master.

### Paso 13 — Publicación atómica

1. Se escribe todo dentro del stage.
2. Se escribe `run.json` al final.
3. Si ya existe una salida para esa persona:
   - Se mueve a `sprites_salida/.historico/<persona>_<timestamp>/`.
4. Se hace `os.replace(stage, final_dir)`.
5. Solo después del éxito:
   - La foto original se mueve a `fotos_procesadas/`.
   - Si la foto venía de `--photo` fuera de la entrada, no se mueve.
6. El proceso termina o vuelve a vigilar.

---

## 9. Catálogo de las 37 animaciones

| # | ID | Etiqueta | Frames | N | Hojas | Loop |
|---:|---|---|---|---:|---|---|
| 1 | `idle` | Quieto / guardia neutral | 1–6 | 6 | 1 | sí |
| 2 | `idle_long` | Quieto prolongado / ajuste de ropa | 7–16 | 10 | 1 | no |
| 3 | `walk_forward` | Caminar adelante manteniendo guardia | 17–23 | 7 | 1 | sí |
| 4 | `walk_backward` | Caminar atrás defensivo | 24–30 | 7 | 1 | sí |
| 5 | `dash` | Dash / impulso rápido | 31–34 | 4 | 1 | no |
| 6 | `jump_vertical` | Salto vertical | 35–39 | 5 | 1, 2 | no |
| 7 | `jump_forward` | Salto adelante diagonal | 40–44 | 5 | 2 | no |
| 8 | `jump_backward` | Salto atrás con giro de torso | 45–49 | 5 | 2 | no |
| 9 | `punch_neutral` | Golpe quieto (punch) | 50–53 | 4 | 2 | no |
| 10 | `punch_high` | Golpe alto extendido | 54–57 | 4 | 2 | no |
| 11 | `punch_air` | Golpe en el aire | 58–61 | 4 | 2 | no |
| 12 | `punch_crouch` | Golpe agachado | 62–65 | 4 | 2 | no |
| 13 | `kick_neutral` | Patada quieta (kick) | 66–70 | 5 | 2 | no |
| 14 | `kick_high` | Patada alta | 71–75 | 5 | 2, 3 | no |
| 15 | `kick_sweep` | Patada agachada / barrida baja | 76–80 | 5 | 3 | no |
| 16 | `kick_air` | Patada en el aire | 81–84 | 4 | 3 | no |
| 17 | `grab` | Agarre hacia adelante | 85–88 | 4 | 3 | no |
| 18 | `grabbed` | Estado agarrado por el rival | 89–91 | 3 | 3 | no |
| 19 | `crouch_transition` | Agacharse / ponerse de pie | 92–93 | 2 | 3 | no |
| 20 | `stun` | Mareo / stun desequilibrado | 94–98 | 5 | 3 | no |
| 21 | `block_standing` | Bloqueo de pie / guardia alta | 99–101 | 3 | 3 | no |
| 22 | `block_crouching` | Bloqueo agachado / guardia baja | 102–104 | 3 | 3 | no |
| 23 | `block_air` | Bloqueo en el aire | 105–106 | 2 | 3 | no |
| 24 | `block_reaction` | Reacción a bloqueo | 107–109 | 3 | 3, 4 | no |
| 25 | `hurt_high_light` | Daño alto leve | 110–112 | 3 | 4 | no |
| 26 | `hurt_high_heavy` | Daño alto pesado | 113–116 | 4 | 4 | no |
| 27 | `hurt_crouch` | Daño agachado encogido | 117–119 | 3 | 4 | no |
| 28 | `hurt_air` | Daño en el aire / retroceso | 120–122 | 3 | 4 | no |
| 29 | `knockdown` | Derribo / caída de espaldas | 123–127 | 5 | 4 | no |
| 30 | `wake_up` | Levantarse (wake-up) | 128–132 | 5 | 4 | no |
| 31 | `special_1` | Especial 1 / proyectil de energía | 133–138 | 6 | 4 | no |
| 32 | `special_2` | Especial 2 / variante pesada | 139–145 | 7 | 4, 5 | no |
| 33 | `special_3` | Especial 3 / golpe ascendente anti-aéreo | 146–152 | 7 | 5 | no |
| 34 | `special_4` | Especial 4 / ataque giratorio con remate | 153–158 | 6 | 5 | no |
| 35 | `combo_1` | Combo 1 / cadena rápida A-A-A | 159–165 | 7 | 5 | no |
| 36 | `combo_2` | Combo 2 / cadena pesada B-B-B | 166–173 | 8 | 5 | no |
| 37 | `combo_3` | Combo 3 / combinación mixta A-B-A | 174–180 | 7 | 5 | no |

---

## 10. Generación por lotes 3×2

### Por qué no 5 imágenes

El diseño original intentaba generar una hoja completa de 36 celdas con una sola llamada. En la práctica, el modelo produjo:

- 3×2 (6 personajes).
- 4×3 (12).
- 3×3 (9).
- Hojas con personajes cortados.
- Fondos beige con sombras.

El recorte automático de 6×6 sobre esas imágenes generaba fragmentos de cuerpos.

### Solución actual

Seis poses por lote son mucho más manejables:

```text
Por hoja: 36 / 6 = 6 lotes
Por personaje: 5 hojas × 6 lotes = 30 lotes
```

Cada lote se genera en 3×2. La imagen final 6×6 se reconstruye desde los seis personajes extraídos, no se deja al azar del modelo.

### Ventajas

- El layout final es determinista.
- Es posible validar cada lote antes de incorporarlo.
- Un fallo afecta a 6 frames, no a 36.
- Se puede reanudar sin regenerar todo.
- El modelo se concentra en seis acciones.

### Costes de esta decisión

- Se necesitan 30 generaciones por persona.
- Más tiempo y más costo que 5 imágenes.
- Puede haber variaciones de escala/pose entre lotes.
- La composición 3×2 no coincide con las filas finales; el script reordena.

---

## 11. Recorte, fondo y limpieza

### Fondo

El prompt pide `#808080`, pero los modelos no siempre lo respetan. Por eso el matting es adaptativo:

1. Color de fondo = mediana de los píxeles del borde.
2. Distancia máxima por canal; tolerancia 30 por defecto.
3. Flood fill desde todos los bordes.
4. Eliminación adicional de píxeles muy próximos al color de fondo (tolerancia 12), incluidos huecos internos.
5. Limpieza de sombras grises en la parte inferior.

### Sombras

Se detectan píxeles:

- Con poca diferencia entre canales (baja saturación).
- Con luminancia intermedia.
- En la zona baja del personaje.
- Por debajo del umbral de luminancia del fondo.

No se eliminan píxeles oscuros del contorno ni los blancos brillantes.

### Componentes y layout

Se etiquetan componentes conexos con BFS sobre una versión reducida de la máscara (máximo 768 px de lado).

Se aceptan seis componentes que cumplan:

- Área suficiente.
- Altura mínima.
- Formación en dos filas de tres.
- Sin cruces graves.

Si un personaje toca el borde, se conserva pero se deja un warning de revisión.

### Escala

- Factor común por lote.
- Objetivo de altura: 226 px.
- Ancho máximo: 244 px.
- Factor máximo: 1.6.
- Alineación al pie: 8 px desde el borde inferior.
- Alfa endurecido.

### Limitaciones del matting

- Ropa gris muy parecida al fondo puede quedar con huecos.
- Sombras muy claras o muy unidas al zapato pueden no eliminarse del todo.
- Efectos de energía separados se conservan si son suficientemente grandes.
- El proceso no usa segmentación semántica; es geometría + color.

---

## 12. Ensamble de hojas, frames y atlas

### Hojas fuente

- 5 hojas.
- 1536×1536.
- Fondo `#808080`.
- 36 frames.
- Reconstruidas desde los frames recortados.
- No son el material crudo de generación.

### Frames

- 180 PNG.
- 256×256.
- RGBA.
- Fondo transparente.
- Nombres `frame_001.png` … `frame_180.png`.
- Son la salida principal para el motor.

### Master

- 3072×3840.
- 12 columnas.
- 15 filas.
- 180 celdas.
- Fondo transparente.
- Orden global.

### `lotes/`

Los lotes crudos se conservan en la salida final:

- 30 lotes válidos.
- Intentos fallidos si los hubo.
- Actualmente 31 archivos y ~40 MB en Franklin.
- No son necesarios para el juego.
- Se pueden borrar para ahorrar disco.

### `qa/` y guía

- `guia_movimientos.png`.
- 37 tiras individuales.
- No son necesarias para el motor.
- Se pueden borrar si solo interesa el set de sprites.

---

## 13. Guía de movimientos y QA

### 13.1 `guia_movimientos.png`

- 37 filas, una por animación.
- Orden del catálogo.
- Etiqueta con ID, rango y nombre.
- Miniaturas de 96×96.
- Fondo oscuro para las etiquetas.
- Fondo gris para cada sprite.

### 13.2 `qa/animaciones/<id>.png`

- Un archivo por animación.
- Width = `N_frames × 256`.
- Height = 290 (256 + header de 34).
- Header con ID, rango y etiqueta.
- Útil para revisar la secuencia sin abrir 180 archivos.

### 13.3 QA técnico automático

El código valida:

- 180 frames existentes.
- Nombres exactos.
- 256×256 y RGBA.
- Celdas no vacías.
- Master 3072×3840.
- 37 animaciones.
- Cobertura 1–180 sin huecos.
- Hojas de 1536×1536.
- Duplicados exactos.
- `run.json` completo.

Actualmente Franklin:

```text
frames:          180
tamaño:          256×256
modo:            RGBA
vacías:          0
esquinas opacas: 0
con  warnings:    []
master:          3072×3840 RGBA
animaciones:     37
```

### 13.4 QA visual

Revisar:

- 5 hojas.
- `guia_movimientos.png`.
- Las 37 tiras.
- Las cuatro animaciones que cruzan hojas:
  - `jump_vertical` (1→2).
  - `kick_high` (2→3).
  - `block_reaction` (3→4).
  - `special_2` (4→5).
- Loops:
  - `idle`.
  - `walk_forward`.
  - `walk_backward`.
- Expresión y ropa.
- Que no haya texto, sombras, fondos beige o personajes cortados.

### 13.5 Estado visual actual

- Layout 6×6 correcto.
- 36 personajes completos por hoja.
- Sin sombras.
- Sin etiquetas.
- Identidad y ropa estables.
- Las poses son aproximadas: Qwen interpreta las descripciones, no copia las hojas base de GNDU.
- `dash`, `stun`, `special_3` y `special_4` no coinciden exactamente con los movimientos del personaje base.
- `special_1` tiene energía visible, pero no un proyectil viajero grande como el Hadoken base.

---

## 14. Contratos de las APIs

### 14.1 OpenCode Go — visión

```text
POST https://opencode.ai/inference/go/openai/v1/chat/completions
```

Headers:

```text
Authorization: Bearer <OPENCODE_GO_KEY>
User-Agent: feria-sprites-agent/1.0
x-opencode-session: feria-sprites-001
Content-Type: application/json
```

Body resumido:

```json
{
  "model": "deepseek-v4.1-flash",
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": [
      {"type": "text", "text": "..."},
      {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
    ]}
  ],
  "temperature": 0.2,
  "max_tokens": 4096,
  "stream": false,
  "response_format": {"type": "json_object"}
}
```

Manejo especial:

- Si el razonamiento consume todo `max_tokens`, se reintenta con 8192.
- Hasta dos reparaciones de JSON.
- `max_tokens` incluye tokens de razonamiento.
- La imagen se manda en Base64.

### 14.2 Pollinations — generación

Endpoint principal:

```text
GET https://gen.pollinations.ai/image/{prompt_url_encoded}
```

Parámetros:

```text
model=qwen/qwen-image-2.1-turbo
width=1536
height=1536
seed=424242
image=<URL de referencia>
```

Headers:

```text
Authorization: Bearer <POLLINATIONS_API_KEY>
User-Agent: feria-sprites-agent/1.0
```

Fallbacks:

- Si la URL es demasiado larga: `/v1/images/generations`.
- Si se envía la referencia en Base64: `/v1/images/edits`.
- Si no hay URL de referencia: POST de generación.

### 14.3 Pollinations Media

```text
POST https://media.pollinations.ai/upload?safe=privacy
```

- Sube la foto compacta o el ancla.
- Devuelve una URL no listada.
- Se usa para el parámetro `image=`.
- No se necesita una generación extra.
- Las URLs expiran según la política de Pollinations.

### 14.4 Retry

`http_request`:

- 5 intentos por defecto.
- Backoff exponencial con jitter.
- Reintenta 408, 425, 429 y 5xx.
- Respeta `Retry-After` cuando existe.
- No reintenta 4xx de autenticación, saldo o petición inválida.

Generación de lotes:

- Hasta 2 intentos por lote.
- Si el primer intento produce un layout inválido, se guarda una copia de debug.
- Si se puede reutilizar un lote crudo en caché, no se paga de nuevo.

---

## 15. Consumos: llamadas, costo, tiempo, disco y RAM

### 15.1 Llamadas por personaje nuevo

| Operación | Cantidad mínima | Notas |
|---|---:|---|
| Análisis de visión | 1 | Hasta 2 reparaciones; no siempre |
| Subida de foto a media | 1 | Solo si `POLLINATIONS_UPLOAD_REFERENCES=1` |
| Subida del ancla a media | 1 | Solo si la subida de referencias está activa |
| Imagen del ancla | 1 | Qwen Turbo |
| Lotes de sprites | 30 | 5 hojas × 6 lotes |
| **Total de imágenes facturables** | **31** | Ancla + 30 lotes |
| **Total HTTP mínimo aproximado** | **34** | Incluye 3 llamadas de visión/upload; no incluye reintentos |

Si todas las referencias se envían por Base64 (`POLLINATIONS_UPLOAD_REFERENCES=0`), se eliminan las subidas a media, pero no las generaciones.

### 15.2 Costos de generación

Tarifa observada/consultada:

| Modelo | Precio por imagen | Fuente |
|---|---:|---|
| `qwen/qwen-image-2.1-turbo` | **USD 0.016** tarifa fija | Pollinations |
| `kontext` (FLUX.1 Kontext Pro) | **USD 0.030** | Error real de API/observación |
| Qwen 2.1 Pro | USD 0.040 fija | Catálogo |
| Qwen 2.1 base | USD 0.036667/MP en edición | Catálogo; depende de resolución |
| Nano Banana Pro | ~USD 0.12–0.15 por imagen | Estimado por tokens |
| Nano Banana 2 | ~USD 0.06–0.08 por imagen | Estimado por tokens |

### 15.3 Costo por personaje con el flujo actual

Con **Qwen 2.1 Turbo**:

```text
31 imágenes × USD 0.016 = USD 0.496
Análisis de visión: < USD 0.001 (según plan/Go)
Total: ≈ USD 0.50
```

Con un lote que requiere un segundo intento:

```text
32 imágenes × 0.016 = USD 0.512
```

Peor caso si todos los 30 lotes requieren 2 intentos:

```text
(1 ancla + 60 lotes) × 0.016 = USD 0.976
```

Sin contar ancla fallback adicional ni visión.

Costos equivalentes si se cambia el modelo (31 imágenes):

| Modelo | Coste aproximado por personaje |
|---|---:|
| Qwen Turbo | ~USD 0.50 |
| Qwen Pro | ~USD 1.24 |
| Kontext Pro | ~USD 0.93 |
| Nano Banana Pro | ~USD 3.7–4.6 |
| Nano Banana 2 | ~USD 1.9–2.5 |

Los precios de Nano dependen de la resolución y de la tarifa por tokens.

### 15.4 Costos de visión

Una llamada de visión observada:

- Prompt con imagen: ~1.100 tokens.
- Salida con razonamiento: ~970 tokens.
- Coste listado de OpenCode Go: ~USD 0.0006.
- Puede estar incluido en el plan/allowance de Go.
- Es dos o tres órdenes de magnitud menor que el coste de imágenes.

El coste real de DeepSeek no domina el presupuesto.

### 15.5 Tiempo

Medido en el entorno actual:

- Cada lote: **15–24 segundos**.
- 30 lotes: **8–12 minutos**.
- Ancla: ~15–25 segundos.
- Análisis: ~10–30 segundos; reintentos posibles.
- Reconstrucción + guías: unos segundos a un minuto.
- Ejemplo Franklin completo con reintento: ~10 minutos en total.

Con reintentos de layout, el tiempo puede aumentar en tandas de 15–25 segundos.

### 15.6 Disco

Salida actual de Franklin:

| Elemento | Tamaño |
|---|---:|
| `frames/` (180 PNG) | 6.7 MB |
| `hojas/` (5 PNG) | 5.5 MB |
| `lotes/` (31 PNG crudos) | **39.6 MB** |
| `qa/` (37 tiras) | 5.7 MB |
| `master_sheet_180.png` | 6.2 MB |
| `guia_movimientos.png` | 1.3 MB |
| `anchor.png` | 169 KB |
| **Total del personaje** | **~66 MB** |
| `.venv/` | ~130 MB |
| Proyecto completo actual | ~200 MB |

El peso incluye material de QA/debug que no es necesario en el runtime:

- Sin `lotes/`: ~26 MB por personaje.
- Sin `lotes/` y sin `qa/`: ~20 MB por personaje.

Para 100 personas:

- Con todo: ~6.6 GB.
- Sin lotes crudos: ~2.6 GB.
- Solo frames + master + hojas: ~2 GB.

### 15.7 RAM y CPU

- No hay modelo local ni GPU.
- El pico local está dominado por:
  - El master RGBA de 3072×3840 (~47 MB de datos).
  - Una hoja 1536² (~7 MB RGB).
  - Máscaras y arrays de componentes.
- El proceso completo cabe razonablemente en menos de 1 GB adicional de RAM, aunque el sistema puede usar más por caché del sistema y otras aplicaciones.
- `rembg` no se usa para evitar picos de memoria.
- El CPU se usa para BFS, máscaras, composición y PNG.

### 15.8 Red

- Se sube una foto compacta JPEG.
- Se sube un ancla PNG de ~169 KB.
- Se descargan 31 imágenes generadas de ~1.3 MB → ~40 MB.
- Total aproximado por personaje: **~41–45 MB de tráfico**.
- La guía y los frames no se suben a ningún servicio.

### 15.9 Medios temporales

- Las dos referencias (foto y ancla) se alojan en `media.pollinations.ai`.
- Son URLs no listadas, no necesariamente privadas.
- Expiran según la política de Pollinations, aproximadamente 30 días.
- Se puede desactivar la subida con `POLLINATIONS_UPLOAD_REFERENCES=0`.

---

## 16. Manejo de errores y reanudación

### Flujo de fallo

Si falla cualquier etapa:

- La foto **no se mueve** de su ubicación.
- El stage permanece en `.trabajo/`.
- Los lotes y frames ya generados se conservan.
- El siguiente intento reutiliza:
  - `analysis.json`,
  - `anchor.png`,
  - lotes crudos válidos,
  - frames ya extraídos.

### Errores comunes

| Error | Significado | Acción |
|---|---|---|
| HTTP 401 | Clave inválida | Revisar `.env` |
| HTTP 402 | Saldo insuficiente | Recargar Pollinations |
| HTTP 403 | Modelo/permiso no habilitado | Revisar modelo/plan |
| HTTP 429 | Rate limit | El cliente reintenta; esperar |
| `BatchLayoutError` | Lote sin 6 personajes válidos | Reintentar; revisar `lotes/` |
| `ImageGenerationError` | Imagen inválida o vacía | Reintentar; revisar modelo |
| Timeout estable | Archivo incompleto | Reintentar la foto |
| Frames faltantes | Estado de stage incompleto | Reanudar con el mismo comando |

No ejecutar dos instancias al mismo tiempo: no hay lock de proceso y podrían procesar la misma foto dos veces.

---

## 17. QA: validaciones automáticas y revisión visual

### Validaciones automáticas

- 37 animaciones.
- 180 frames.
- Nombres exactos.
- 256×256.
- RGBA.
- No vacíos.
- Duplicados exactos.
- Hojas 1536×1536.
- Master 3072×3840.
- Manifest con rangos.
- Cobertura de animaciones sin huecos.
- Lotes con seis personajes.
- Layout 3+3.
- Bordes con warning.
- Limpieza de motas y etiquetas.
- Alpha duro.

### QA visual por personaje

1. Abrir `anchor.png`: identidad, cara, ropa, colores.
2. Abrir las 5 hojas:
   - 36 personajes completos.
   - Sin texto.
   - Sin fondos beige.
   - Sin sombras.
   - Sin personajes cortados.
   - Expresión y ropa consistentes.
   - Sin efectos fuera de celda.
3. Abrir `guia_movimientos.png`.
4. Revisar las tiras por animación.
5. Revisar las cuatro costuras entre hojas.
6. Revisar loops.
7. Revisar en el motor:
   - Filtro Nearest.
   - Sin mipmaps.
   - Alpha.
   - Pivote de pies.
   - Tamaño de frame.

### Puntos que el QA no resuelve automáticamente

- Fidelidad subjetiva de la cara.
- Calidad exacta de una pose.
- Si una expresión “se siente” como la persona.
- Si el efecto se corta en el borde de una celda.
- Si el frame está bien anclado al suelo en el motor.

---

## 18. Seguridad, privacidad y licencias

### Seguridad operativa

- `.env` está en `.gitignore`.
- No se imprimen las claves.
- `chmod 600 .env`.
- Las URLs de media no listadas no son privacidad fuerte; son secretas por oscuridad.
- Las fotos pueden contener datos biométricos y EXIF; el pipeline elimina metadatos en la copia procesada, pero la foto original se conserva en `fotos_procesadas/`.

### Consentimiento

Antes de procesar personas reales:

- Obtener consentimiento para usar la foto.
- Explicar que se envía a APIs externas.
- Definir plazo de conservación y borrado.
- No procesar menores sin autorización.

### Privacidad de referencias

- `POLLINATIONS_UPLOAD_REFERENCES=1`: sube la foto y el ancla a media polling.
- `POLLINATIONS_UPLOAD_REFERENCES=0`: usa Base64, sin URL temporal, pero la imagen sigue viajando a la API.
- En ambos casos, el proveedor recibe la imagen.

### Licencias de modelos

- **Qwen Image 2.1 Turbo**: vía Pollinations, servicio de API. No es open source.
- **Qwen Image 2.1 base**: pesos abiertos bajo **Qwen Research License** (no comercial).
- **FLUX.1 Kontext Pro**: API propietaria.
- **FLUX.1 Kontext Dev**: pesos abiertos, licencia no comercial.
- **FLUX.1 Schnell**: Apache 2.0, pero texto→imagen sin referencia.
- La licencia del código del subproyecto no está declarada aquí; revisar el repositorio padre.

---

## 19. Limitaciones conocidas

1. **No usa las hojas base de GNDU como referencia de pose.** Las animaciones se describen en texto.
2. **No hay consistencia matemática del 100 %.** El seed ayuda, pero no garantiza todos los frames.
3. **La expresión no es aleatoria.** DeepSeek elige una y se repite; Qwen puede no reproducirla con exactitud.
4. **La fidelidad de poses especiales es limitada.** Dash, stun, Shoryuken y Tatsumaki no coinciden exactamente con las hojas base.
5. **El matting no es semántico.** Ropa gris similar al fondo puede perder zonas.
6. **No hay pivotes, hitboxes ni hurtboxes.** Hay que añadirlos en el motor.
7. **No hay multi-foto por persona.** Una foto = un personaje.
8. **No hay lock entre procesos.** No ejecutar dos instancias.
9. **Los lotes crudos y las guías se conservan en la salida final** y ocupan disco.
10. **No hay regeneración selectiva por lote desde la CLI.** `--force` regenera todo; el caché crudo puede reutilizarse.
11. **El modelo es externo y puede cambiar** de comportamiento, precio o disponibilidad.
12. **No hay una validación visual automática de la calidad de la pose.**
13. **Las imágenes se normalizan por lote, no por una altura global de personaje.** Puede haber pequeñas diferencias de escala.
14. **El generador directo de 5 hojas 6×6 no es fiable**; por eso se usan 30 lotes.

---

## 20. Operación recomendada en feria

### Primera vez

```bash
cd ~/sprite-pipeline/feria_sprites
chmod 600 .env
.venv/bin/python generar_sprites.py --photo /ruta/foto_piloto.jpg
```

- Usar una foto fuera de `fotos_entrada` para no moverla.
- Revisar el resultado.
- Revisar `analysis.json`, 5 hojas, frames, guía.

### Persona nueva en la feria

```bash
cp "/ruta/Sergio Rojas.jpg" fotos_entrada/sergio_rojas.jpg
.venv/bin/python generar_sprites.py --once
```

Después de validar el primer día, se puede dejar el watcher:

```bash
.venv/bin/python generar_sprites.py
```

### Reglas operativas

- Una sola instancia.
- Una foto por persona.
- Nombres únicos, sin espacios ni acentos si es posible.
- No borrar `.trabajo/` mientras haya fallos pendientes.
- Revisar saldo antes de una tanda grande.
- Revisar cada salida con la guía.
- Archivar y borrar lotes/QA si el disco se llena.
- No usar `--force` sin necesidad; regenera el ancla y los 30 lotes.

---

## 21. Solución de problemas

### “OpenCode Go devolvió contenido vacío”

- Ocurrió por `max_tokens` insuficiente por razonamiento.
- Ya corregido: 4096 con reintento a 8192.
- Si vuelve a ocurrir, revisar el nuevo mensaje con `finish_reason`.

### “HTTP 402: Insufficient balance”

- No hay saldo en Pollinations.
- Recargar.
- Coste actual: ~USD 0.50 por personaje con Qwen Turbo.

### “El lote fue rechazado”

- Revisar `sprites_salida/.trabajo/.../lotes/`.
- Si es un falso positivo por borde, el lote puede reutilizarse.
- Si hay seis cuerpos pero no 3+3, se reintenta.

### “La salida ya existe”

- Se salta si `run.json` coincide con el hash.
- Usar `--force` solo si se quiere regenerar todo.

### “Quiero procesar una foto ya movida”

```bash
.venv/bin/python generar_sprites.py --photo fotos_procesadas/persona.jpg
```

- No se mueve otra vez.
- Si la salida existe, se omite.
- Para regenerar, `--force`.

### “Se llenó el disco”

Eliminar material de QA no necesario:

```bash
rm -rf sprites_salida/persona/lotes
rm -rf sprites_salida/persona/qa
```

No borrar `frames/`, `master_sheet_180.png` ni `hojas/` si se quieren conservar los assets.

---

## 22. Comparación con el diseño original de 5 imágenes

| Aspecto | 5 imágenes directas | 30 lotes actuales |
|---|---|---|
| Coste con Kontext | ~USD 0.15 | ~USD 0.90 |
| Coste con Qwen Turbo | ~USD 0.08 | ~USD 0.50 |
| Layout 6×6 | Muy poco fiable | Controlado |
| Frames completos | A menudo fragmentos | Validados |
| Personajes por lote | 36 | 6 |
| Reintentos | Hoja completa | Lote de 6 |
| Tiempo | Menos | ~8–12 min |
| QA | Difícil | Guía + lotes + frames |
| Reanudación | Costosa | Granular |

La ruta de 5 imágenes sigue siendo una posible optimización si se encuentra un modelo que respete 36 celdas de forma consistente. Actualmente no está garantizado.

---

## 23. Mejoras posibles

1. **Usar las hojas base de GNDU como referencias de pose.**
   - Qwen Turbo admite hasta 10 referencias.
   - El cliente actual solo manda una; habría que extenderlo.
2. **Generar una tira por animación** en lugar de lotes de frames.
3. **Añadir una comprobación visual automática** de pose/identidad.
4. **Exportar pivotes, hitboxes y hurtboxes** para el motor.
5. **Generar un archivo de configuración para Godot**.
6. **Limpiar automáticamente `lotes/` y `qa/`** tras aprobación.
7. **Soporte para varias fotos por persona** (frente/perfil/pose).
8. **Añadir un modo de prueba de una sola hoja** con modelo alternativo.
9. **Lock de instancia única**.
10. **Comparación lado a lado con las referencias base** en la guía.

---

## 24. Glosario

- **Ancla:** sprite 512×512 que fija identidad, ropa y estilo.
- **Batch/lote:** generación de 6 poses en 3×2.
- **Frame:** imagen individual RGBA 256×256.
- **Hoja fuente:** imagen 1536×1536 con 36 frames sobre fondo gris.
- **Master:** atlas 3072×3840 con 180 frames transparentes.
- **Seed:** semilla 424242 para reducir variación.
- **Matting:** separación del personaje respecto al fondo.
- **Flood fill:** relleno de región para identificar fondo conectado.
- **Componente conexo:** grupo de píxeles conectados que puede ser un personaje, una sombra o una mota.
- **Stage:** directorio temporal reanudable en `.trabajo/`.
- **Manifest:** JSON que mapea animaciones, frames y guías.
- **Loop:** animación que debe encadenar el último frame con el primero.

---

## 25. Apéndice: inventario actual y comandos

### 25.1 Comandos

```bash
cd ~/sprite-pipeline/feria_sprites

# Vigilancia continua
.venv/bin/python generar_sprites.py

# Procesar pendientes y salir
.venv/bin/python generar_sprites.py --once

# Procesar una sola foto
.venv/bin/python generar_sprites.py --photo /ruta/foto.jpg

# Regenerar
.venv/bin/python generar_sprites.py --photo /ruta/foto.jpg --force

# Log más detallado
.venv/bin/python generar_sprites.py --log-level DEBUG
```

### 25.2 Comprobar salida

```bash
find sprites_salida/franklin_moreno/frames -name 'frame_*.png' | wc -l
# 180

file sprites_salida/franklin_moreno/master_sheet_180.png
# PNG ... 3072 x 3840

ls sprites_salida/franklin_moreno/hojas
# hoja_01.png ... hoja_05.png

ls sprites_salida/franklin_moreno/qa/animaciones | wc -l
# 37
```

### 25.3 Inventario actual de Franklin

| Concepto | Valor |
|---|---:|
| Modelo de imagen | `qwen/qwen-image-2.1-turbo` |
| Ancla | Generada originalmente con Kontext y reutilizada desde caché |
| Expresión | `deadpan serious glare` |
| Frames | 180 |
| Hojas | 5 |
| Animaciones | 37 |
| Master | 3072×3840 RGBA |
| Guía | 1319×3830 |
| Tiras QA | 37 |
| Tamaño salida | ~66 MB |
| Lotes crudos | 31 (30 válidos + 1 fallback) |
| Coste de las hojas Qwen de esta salida | ~USD 0.50 (no incluye el ancla antigua de Kontext) |
| Coste estimado de un personaje nuevo | ~USD 0.50 + visión (<USD 0.001) |
| Tiempo observado | ~10 min con reintento |

### 25.4 Variables de entorno

| Variable | Obligatoria | Uso |
|---|---|---|
| `OPENCODE_GO_KEY` | sí | Visión DeepSeek |
| `POLLINATIONS_API_KEY` | sí | Imagen y media |
| `POLLINATIONS_UPLOAD_REFERENCES` | no | `1` URL / `0` Base64 |
| `POLLINATIONS_IMAGE_MODEL` | no | Cambiar modelo de imagen |
| `LOG_LEVEL` | no | Nivel de log |

### 25.5 Estado del código

- `generar_sprites.py` compila sin errores.
- `ruff check generar_sprites.py` pasa.
- `requirements.txt` incluye las cinco dependencias necesarias.
- `.env.example` está documentado y no contiene claves reales.
- `.gitignore` excluye `.env`, `.venv`, fotos y salidas.
- La salida de Franklin está completa y validada técnicamente.
- La guía de movimientos y las 37 tiras QA están generadas.

---

*Fin del documento.*
