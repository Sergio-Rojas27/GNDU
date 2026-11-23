# Optimización por lotes, concurrencia y pixel-art

**Copia optimizada:** `~/sprite-pipeline/feria_sprites_optimizacion/`  
**Base original sin modificar:** `~/sprite-pipeline/feria_sprites/`  
**Fecha:** 2026-11-21

---

## Configuración final recomendada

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

- **4×3 a 1536** = 12 poses por imagen, 15 lotes (base segura).
- **Qwen 2.1 Turbo** es el modelo probado que respeta las acciones.
- **Fallback por hoja 6×3 → 4×3:** intenta 6×3 (18 poses, 10 lotes,
  ~USD 0.176); si una hoja falla, la rehace en 4×3 (~USD 0.256). **4×3 es la
  última opción automática.**
  - Mejor caso: ~11 imágenes ≈ USD 0.176.
  - Peor caso realista: ~26 imágenes ≈ USD 0.416.
- **3×3 y 3×2** quedan como emergencia **manual** si 4×3 también falla.

---

## Qué se cambió respecto al baseline

### Generación

- Rejilla configurable con `BATCH_GRID_COLS` / `BATCH_GRID_ROWS`.
  - Recomendado: **4×3 = 12 poses por lote, 15 lotes**.
  - Fallback: **3×3 = 9 poses por lote, 20 lotes**.
  - Emergencia: **3×2 = 6 poses por lote, 30 lotes**.
- Tamaño de lote configurable con `BATCH_IMAGE_SIZE`:
  - **1536** para 4×3 (celdas de 384×512) y 3×3 (512×512).
  - **1024** para 3×2 (celdas de ~341×512).
- Generación paralela con `ThreadPoolExecutor` y `BATCH_CONCURRENCY=5`.
- Una sesión HTTP independiente por tarea.
- `RateLimitGate` compartido: los workers se pausan cuando aparece HTTP 429.
- Extracción dinámica de `ROWS × COLS` componentes; ya no está fija a seis.
- Agrupación por los mayores saltos verticales y ordenamiento por X.
- Validación estricta: 12/12, 9/9 o 6/6 personajes, filas sin solaparse y
  siluetas completas. Si falla, se reintenta antes de publicar.

### Identidad y prompt

- **Vello facial condicional**: si la descripción no menciona barba/bigote, el
  prompt exige cara limpia. Ya no se añade barba a personas que no la tienen.
- **Bloque de estilo al inicio** del prompt: Marvel vs. Capcom / Capcom CPS-2,
  píxeles gruesos, contorno negro, cel-shading duro y paleta limitada.
- **Sin texto ni etiquetas** dentro de la imagen. Los códigos `F###` se
  eliminaron del plan de celdas para que el modelo no los escriba.
- **Misma altura, misma línea de pies y misma cámara** en todas las celdas.
- El ancla se usa como identidad/vestuario, no como plantilla de pose.

### Escala y ensamblado

- Escala **por frame**, no global:
  - 226 px para poses de pie.
  - 205 px para poses agachadas.
  - 240 px en el lado largo para poses horizontales (derribo).
- Esto corrige los frames diminutos que aparecían cuando el modelo dibujaba
  una fila más pequeña.
- Los frames se bajan directamente con **BOX** a 256×256.
- **Sin contorno extra**: el sprite ya trae su propio contorno negro.
- **Sin cuantización de paleta por defecto**: se conservan los colores del
  modelo.
- El ancla final sí recibe acabado pixel-art; para generar se usa el ancla
  suave (`PIXEL_ART_ANCHOR_REF=0`), porque un ancla pixelada hace que Qwen
  copie su pose y pierda variedad de acciones.

### Operación

- `KEEP_RAW_BATCHES=1` por defecto.
- `--discard-raw-batches`: borra `lotes/*.png` después del master y las guías.
- Lock con `fcntl` en `sprites_salida/.pipeline.lock`.
- `--list-models`: consulta el catálogo real de Pollinations.
- Reanudación desde `sprites_salida/.trabajo/`: conserva análisis, ancla,
  lotes y recortes ya pagados.
- Publicación atómica: la salida solo aparece completa en `sprites_salida/`.

### Fallback por hoja y validaciones

- `SHEET_FALLBACK_GRIDS=6x3,4x3`: cada hoja intenta 6×3 y, si falla, se
  regenera en 4×3. 4×3 es la última opción automática.
- **Preflight del primer lote:** si el primer lote del grid falla, no se gasta
  el resto de la hoja en ese grid; se pasa al siguiente.
- **Rechazo duro:** conteo exacto, filas/columnas, personaje que toca el borde,
  personaje demasiado pequeño, silueta/alpha incompleto y solape severo
  (>35 % o IoU >20 %).
- **Warning:** solape de bboxes entre 10 % y 35 %; no se rechaza porque el
  solape de bboxes no es una prueba de fallo. En la muestra, un lote 4×3 tenía
  2,3 % de solape y era bueno.
- **Seed fijo 424242**; no se cambia en reintentos para no arriesgar identidad.
- `--dry-run`: muestra cadena, lotes, imágenes y coste estimado sin API.

---

## Pruebas reales

### 3×3 a 1024: descartado

- **FLUX 2 Klein 4B:** 16 de 20 lotes fallaron tras 2 intentos.
  - 10 lotes con 6 personajes.
  - 3 con 7, 1 con 8, 1 con 10.
  - 1 con filas solapadas.
- **Qwen 2.1 Turbo:** 0/2 intentos.
  - Intento 1: 8 personajes.
  - Intento 2: 7 personajes.
- Conclusión: a 1024, las celdas de ~341×341 no dejan margen suficiente para
  9 cuerpos completos. No es un fallo del recortador.

### 3×3 a 1536 con Qwen: aprobado en una hoja completa

- Hoja 2 (F037–F072): saltos, puñetazos altos/bajos/aéreos y patadas.
- **4/4 lotes a la primera**, sin reintentos.
- **36/36 frames** de 256×256 RGBA.
- Hoja de 1536×1536 con fondo `#808080`.
- Acciones claras: puñetazos y patada extendidos; saltos con despegue y vuelo.
- Identidad estable: gafas, coleta, camiseta 10, jeans y zapatillas.
- Sin texto, sin etiquetas y sin barba.
- Evidencia: `pruebas/qwen_3x3_1536/`.

### Set completo de Cecilia: aprobado

- **20/20 lotes** generados con Qwen 3×3 a 1536.
- **180/180 frames**, 5 hojas, 37 animaciones, master 3072×3840.
- Solo el **lote 14** (F118–F126: daño aéreo + derribo) necesitó un reintento.
  El modelo sí dibujó 9 personajes, pero el extractor descartaba al personaje
  tumbado por ser ancho y bajo. Se corrigió el filtro para aceptar siluetas
  con ancho suficiente aunque su altura sea menor al 14 %.
- Salida publicada: `sprites_salida/cecilia_diaz/`.
- Coste real: ~USD 0.35 (22 imágenes, incluyendo el reintento del lote 14).

### 4×3 a 1536: validado en la hoja más exigente

- Hoja 4 (F109–F144): daño aéreo, derribo, wake-up y especiales.
- **3/3 lotes, 12/12 personajes, 36/36 frames**.
- Poses horizontales y efectos contenidos correctamente.
- Coste de la prueba: **USD 0.048** (3 imágenes).
- Set completo: 15 lotes + ancla = **16 imágenes ≈ USD 0.256**.
- Ahorro: **24 %** frente a 3×3 y **~49 %** frente al baseline.
- Ver `PRUEBA_4X3.md` y `pruebas/qwen_4x3_1536/`.

### 6×3 a 1536: validado en el set completo de Andrés

- Lote más difícil F109–F126: **18/18 personajes, 1 intento, USD 0.016**.
- Set completo de Andrés: **5/5 hojas en 6×3**, 180 frames, 37 animaciones.
  **1 reintento** en la hoja 4 por un personaje que tocaba el borde; el reintento
  pasó. **4×3 no fue necesario.**
- Coste real: **USD 0.192** (1 ancla + 10 lotes aceptados + 1 intento fallido).
  Tiempo: **3m43s**.
- Mejor caso teórico: 11 imágenes ≈ USD 0.176. Peor caso con fallback:
  ~USD 0.416.
- La cadena **6×3 → 4×3** queda activa; 4×3 es la última opción automática.
  Ver `PRUEBA_6X3.md`.

### 3×2 con Qwen: fallback fiable

- Lote de puñetazos F050–F055: 6/6, puñetazos extendidos.
- Es la configuración de respaldo si 3×3 falla en una foto concreta.

### Modelos descartados para calidad

- **FLUX 2 Klein 4B:** layout 3×2 correcto, pero ignora las acciones: todas las
  poses quedan en guardia.
- **FLUX 3 Klein:** layout correcto y acciones parciales. Con ancla + maniquí
  de pose en dos referencias, en ambos órdenes, siguió dibujando la guardia y
  no copió el uppercut. Ver `PRUEBA_FLUX_POSE.md`.
- **FLUX.2 Dev free (open-source):** con **silueta negra** en vez de maniquí
  blanco **sí copió el uppercut** y respetó los colores en una sola pose. La
  hoja 3×3 falló: devolvió 1024×1024, 12 personajes en 4×3 y bordes. En una
  prueba 3×2 con poses limpias de Cecilia mantuvo el layout, pero **no siguió
  las poses** y desvió la identidad. No cumple para producción. Coste USD 0.00.
  Ver `PRUEBA_FLUX_DEV_FREE.md` y `PRUEBA_FREE_VS_QWEN.md`.
- **FLUX.2 Pro:** falló el layout en la prueba de 6 poses (4/6 detectados).

---

## Coste

Con Qwen 2.1 Turbo a USD 0.016/imagen:

| Configuración | Imágenes | Coste aprox. | Calidad |
|---|---:|---:|---|
| **Qwen 4×3 a 1536** | **15 + ancla** | **~USD 0.256** | **Validado en hoja 4 (la más exigente)** |
| Qwen 3×3 a 1536 | 20 + ancla | ~USD 0.336 | Set completo de Cecilia |
| Qwen 3×2 a 1024 | 30 + ancla | ~USD 0.48–0.50 | Fallback de emergencia |
| FLUX 2 Klein 3×2 | 30 + ancla | ~USD 0.155 | Poses estáticas; no sirve |
| Baseline 3×2 | 30 + ancla | ~USD 0.50 | Referencia |

- 4×3 reduce las imágenes de 30 a 15 (**-50 %**) y el coste ~49 % frente al
  baseline.
- Frente a 3×3, el ahorro es del **24 %**.
- El objetivo de 55 % no se alcanza con Qwen 4×3; para acercarse haría falta un
  modelo más barato que respete las acciones o más poses por imagen, con riesgo
  alto de layout.

---

## Tiempo

- Fallback por hoja: cada hoja se genera por separado; 6×3 usa 2 lotes y 4×3
  usa 3. En la prueba real, cada lote 4×3 a 1536 tardó ~21 s.
- Set completo: **2–3 minutos** de generación si todo pasa, más el procesado
  local de 180 frames y las guías. Un fallback por hoja añade ~20–40 s.

---

## Riesgos

- 6×3 está probado solo en el lote más difícil, no en las 5 hojas. El fallback
  por hoja lo cubre: si falla, se rehace esa hoja en 4×3.
- 4×3 está probado en la hoja 4 (la más exigente), no en las 5. Si falla, hay
  que pasar manualmente a 3×3/1536 o 3×2/1024.
- La consistencia de identidad no es matemática; revisar las hojas y el
  `manifest.json`.
- El set publicado de Isabella se conserva como muestra del flujo anterior con
  FLUX; no es la referencia de calidad final.

---

## Conclusión

La copia queda lista para usar con **fallback por hoja 6×3 → 4×3**, donde
**4×3 es la última opción automática**. El pipeline conserva el contrato de
180 frames, 37 animaciones, 5 hojas, master, guías y manifiesto. El coste va de
**USD 0.176** (todo 6×3) a **USD 0.416** (6×3 falla en todas las hojas y se
rehace en 4×3); el set real de Andrés costó **USD 0.192** con un reintento.

La vía FLUX free queda **descartada para producción**: una pose aislada
funciona, pero una hoja con varias poses no mantiene la pose ni la identidad.
Qwen es la opción fiable. Ver `PRUEBA_FREE_VS_QWEN.md` y `PRUEBA_6X3.md`.
