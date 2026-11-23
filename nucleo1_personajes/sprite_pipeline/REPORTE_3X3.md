# Reporte: viabilidad de 3×3 (1024 vs 1536)

> **Actualización final (2026-11-21):** 3×3 a 1024 no es viable, pero 3×3 a
> **1536 con Qwen 2.1 Turbo** pasó una hoja completa (4/4 lotes, 36/36 frames,
> acciones correctas) y después completó el set real de Cecilia: 20/20 lotes,
> 180 frames y 37 animaciones. Además, **4×3 a 1536** pasó la hoja 4 (la más
> exigente): 3/3 lotes, 12/12 personajes, 36/36 frames, con un coste de
> ~USD 0.256/persona. La configuración recomendada actual es **Qwen 4×3 a
> 1536**; fallbacks **3×3 a 1536** y **3×2 a 1024**. Ver `README.md`,
> `OPTIMIZACION_3X3.md` y `PRUEBA_4X3.md`.

**Fecha:** 2026-11-21  
**Proyecto:** `feria_sprites_optimizacion`  
**Objetivo:** generar 180 frames (5 hojas 6×6) en 20 lotes de 9 poses (3×3) para reducir coste y tiempo.

---

## 1. Resumen ejecutivo

- **3×3 a 1024 px no es fiable** con los modelos económicos probados.
- No es un fallo del recortador: el modelo no dibuja 9 cuerpos separados.
- En la ejecución real con `flux.2-klein-4b`, **16 de 20 lotes fallaron** tras 2 intentos cada uno.
- En una prueba controlada con `qwen/qwen-image-2.1-turbo`, los dos intentos 3×3 a 1024 fallaron: **8 y 7 personajes**.
- **3×3 a 1536 con Qwen sí funcionó** en una hoja completa: 4/4 lotes, 36/36 frames, acciones claras.
- **3×2 sí es estable** como fallback: 30/30 lotes con FLUX 2 Klein y 6/6 en la prueba de puñetazos con Qwen.
- **Recomendación final:** **Qwen 3×3 a 1536** para el set completo; **Qwen 3×2 a 1024** si una foto concreta falla.

---

## 2. Qué significa “3×3” en este pipeline

Cada lote es una imagen cuadrada de 1024×1024 que debe contener:

- 3 columnas × 3 filas = **9 personajes completos**.
- Fondo gris uniforme `#808080`.
- Sin líneas de rejilla, textos, etiquetas ni sombras.
- Cada personaje dentro de su celda, sin tocar a los vecinos.

Con 1024 px, cada celda mide aproximadamente **341×341 px**. Un personaje de cuerpo completo ocupa unos 250–300 px de alto, así que queda muy poco margen para brazos, patas y separación entre filas.

---

## 3. Cómo decide el pipeline que un lote es válido

El extractor (`_extract_batch_characters`) busca componentes conexos de primer plano y considera “personaje grande” si:

- el área es al menos **0.25 %** de la imagen, y
- la altura del recuadro es al menos **14 %** de la altura del lienzo.

Después exige **exactamente 9** componentes para 3×3. Si dos cuerpos se tocan o un brazo cruza la celda, los componentes se fusionan y el conteo baja a 8, 7 o 6. Si el modelo añade un clon, una sombra o un efecto, el conteo sube a 10.

Además, se valida que las filas no se solapen más de un 20 % de la altura de referencia. Si se solapan, el lote se rechaza.

Por eso los errores típicos son:

- `se detectaron 6 personajes grandes; se esperaban exactamente 9`
- `se detectaron 7...`
- `se detectaron 8...`
- `se detectaron 10...`
- `las filas se solapan verticalmente demasiado`

---

## 4. Evidencia de la ejecución real con FLUX 2 Klein 3×3

Configuración usada:

```dotenv
POLLINATIONS_IMAGE_MODEL=black-forest-labs/flux.2-klein-4b
BATCH_GRID_COLS=3
BATCH_GRID_ROWS=3
BATCH_IMAGE_SIZE=1024
BATCH_CONCURRENCY=5
```

Resultado tras 2 intentos por lote:

| Resultado | Lotes | Cantidad |
|---|---|---:|
| Válidos | 03, 06, 11, 18 | 4 |
| 6 personajes | 01, 02, 04, 05, 07, 09, 12, 14, 19, 20 | 10 |
| 7 personajes | 10, 13, 16 | 3 |
| 8 personajes | 15 | 1 |
| 10 personajes | 17 | 1 |
| Filas solapadas | 08 | 1 |
| **Total fallidos** | | **16 / 20 (80 %)** |

Con 2 intentos por lote, el coste real de los reintentos se acerca al de generar 40 imágenes, no 20. La ventaja de coste de 3×3 desaparece.

---

## 5. Evidencia de la prueba controlada con Qwen 3×3

Se generó un único lote 3×3 (9 poses) con `qwen/qwen-image-2.1-turbo`, ancla suave y el mismo prompt:

- **Intento 1:** se detectaron **8** personajes.
- **Intento 2:** se detectaron **7** personajes.
- **Éxito: 0 / 2.**

Las imágenes de evidencia están en:

- `/tmp/opencode/model_test/qwen-3x3/raw_fallo_1.png` → 8 personajes (4 arriba + 4 abajo).
- `/tmp/opencode/model_test/qwen-3x3/raw.png` → 7 personajes (4 arriba + 3 abajo).

Esto descarta que sea un problema exclusivo de FLUX 2 Klein: **el layout 3×3 en sí mismo es el cuello de botella**.

---

## 6. Pruebas 3×2 que sí funcionaron

| Prueba | Modelo | Layout | Acciones |
|---|---|---:|---|
| Lote de puñetazos F050–F055 | Qwen 2.1 Turbo | 6/6 | **Sí**: frames 51 y 55 con puñetazo extendido |
| Lote de puñetazos F050–F055 | FLUX 3 Klein | 6/6 | Parcial: algunos gestos, no todos los golpes claros |
| Lote de puñetazos F050–F055 | FLUX 2 Klein | 6/6 | **No**: todo queda en guardia |
| Ejecución completa 30 lotes | FLUX 2 Klein | 30/30 | **No**: las 37 animaciones quedan casi en guardia |
| Ejecución completa 30 lotes | Qwen 2.1 Turbo | 30/30 (baseline) | **Sí**, como en Franklin/Sergio |

Evidencia:

- `/tmp/opencode/model_test/qwen-turbo/raw.png` → 6 personajes, con puñetazos claros.
- `/tmp/opencode/model_test/flux3-klein/raw.png` → 6 personajes, acciones parciales.
- `sprites_salida/isabella_garrido/qa/animaciones/punch_neutral.png` → set actual FLUX 2 Klein: no hay puñetazo.
- `sprites_salida/isabella_garrido/qa/animaciones/kick_neutral.png` → set actual: no hay patada.

---

## 7. Por qué el modelo no respeta 3×3

1. **Demasiadas figuras para una rejilla implícita.**  
   El modelo no “ve” una cuadrícula invisible; distribuye figuras por equilibrio visual. Con 9 cuerpos tiende a hacer 4+4, 4+5 o 5+3, no 3+3+3.

2. **Celdas pequeñas y poco margen.**  
   A 1024 px, cada celda 3×3 mide ~341×341. Con un personaje de 250–300 px, cualquier brazo extendido o pierna alta invade la celda vecina y fusiona componentes.

3. **El prompt es largo y complejo.**  
   Hay que describir 9 poses, identidad, vestuario, estilo, fondo, reglas de rejilla y limpieza. Los modelos pequeños pierden las restricciones de layout antes que las de estilo.

4. **El ancla también influye.**  
   Si el ancla es una pose de guardia, el modelo tiende a repetirla. Con 6 celdas se puede corregir; con 9, la repetición y la falta de separación empeoran.

5. **Los reintentos no son gratis.**  
   Un 80 % de fallos con 2 intentos significa que se generan muchas más imágenes de las 20 previstas. El ahorro teórico se pierde.

---

## 8. ¿Se podría hacer 3×3 con otras condiciones?

Sí, pero no está probado y hay que medirlo antes de comprometer el set completo:

### Opción A: 3×3 a 1536 px

- Cada celda pasa de ~341×341 a **512×512**.
- Más margen para brazos y separación de filas.
- Coste: depende de si el modelo cobra por imagen o por píxel.
  - Si Qwen mantiene la tarifa plana de USD 0.016/imagen: 20 lotes ≈ **USD 0.32**.
  - Si escala con píxeles (~2.25×): 20 lotes ≈ **USD 0.72**, peor que 3×2.
- **No probado.** El siguiente paso barato es generar **1 solo lote** 3×3 a 1536 con Qwen (~USD 0.02–0.04) y comprobar si salen 9/9.

### Opción B: modelo más fuerte para layout

- `gpt-image-2.5`, `gemini-nano-banana-2.1`, `seedream-5.0` o `FLUX.2 Pro/Max`.
- Suelen respetar mejor el layout, pero cuestan más por imagen.
- 20 imágenes a USD 0.02–0.04 pueden costar **USD 0.40–0.80**, similar o peor que Qwen 3×2.
- Habría que probar 1 lote antes.

### Opción C: componer 3×3 a partir de tiras

- Generar 3 filas de 3 personajes por separado y componer.
- Serían 60 imágenes (3 por lote), más caro y más lento. No tiene sentido para ahorrar.

### Opción D: 3×2 y recomponer las hojas 6×6

- Es lo que ya hace el pipeline.
- 30 lotes, 6 poses por lote, celdas de ~341×512.
- Layout estable y acciones correctas con Qwen.
- **Recomendado.**

---

## 9. Coste comparado (Isabella, 180 frames)

| Esquema | Imágenes | Coste aprox. | Layout | Acciones | Estado |
|---|---:|---:|---|---|---|
| FLUX 2 Klein 3×3 | 20 + reintentos | ~USD 0.10–0.20 | 20 % éxito | No | Descartado |
| Qwen 3×3 | 20 | ~USD 0.32 (si tarifa plana) | 0/2 en prueba | No probado | No fiable |
| FLUX 2 Klein 3×2 | 30 | ~USD 0.15 | 100 % | No | Set actual, no sirve para animar |
| FLUX 3 Klein 3×2 | 30 | ~USD 0.27 (estimado) | 100 % | Parcial | Alternativa económica |
| **Qwen 3×2** | **30** | **~USD 0.48** | **100 %** | **Sí** | **Recomendado** |
| Baseline Qwen 6×6/3×2 | ~31 | ~USD 0.50 | 100 % | Sí | Referencia de calidad |

---

## 10. Recomendación

1. **Para entregar a Isabella ahora:** regenerar con **Qwen 2.1 Turbo, 3×2, 1024 px, 30 lotes**.  
   - Coste: ~USD 0.48.  
   - Tiempo: 2–3 minutos con concurrencia 5.  
   - Se reutilizan análisis y ancla; no se paga dos veces.  
   - El post-proceso de pixel-art y el contorno ya están implementados.

2. **No gastar en 20 lotes 3×3** con los modelos actuales a 1024 px: la probabilidad de fallo es demasiado alta y los reintentos encarecen el resultado.

3. **Si se quiere explorar 3×3:** hacer **1 lote de prueba a 1536 px con Qwen** (~USD 0.02–0.04).  
   - Si salen 9/9 y las acciones se leen, se puede valorar.  
   - Si falla, descartar 3×3 definitivamente.

---

## 11. Archivos y estado actual

- Set actual: `sprites_salida/isabella_garrido/`  
  - 180 frames, 5 hojas 1536×1536, master 3072×3840, 37 guías, 30 lotes crudos.  
  - Contrato técnico correcto.  
  - **Acciones incorrectas:** las 37 animaciones quedan casi en guardia.

- Respaldo del set anterior:  
  `sprites_salida/.historico/isabella_garrido_20261121_193221/`

- Configuración actual:  
  `POLLINATIONS_IMAGE_MODEL=black-forest-labs/flux.2-klein-4b`  
  `BATCH_GRID_COLS=3`, `BATCH_GRID_ROWS=2`, `BATCH_IMAGE_SIZE=1024`  
  `PIXEL_ART=1`, `PIXEL_ART_SIZE=128`, `PIXEL_ART_COLORS=32`, `PIXEL_ART_OUTLINE=1`

- Evidencia de pruebas:  
  `/tmp/opencode/model_test/qwen-3x3/`  
  `/tmp/opencode/model_test/qwen-turbo/`  
  `/tmp/opencode/model_test/flux3-klein/`  
  `/tmp/opencode/test_punch_smooth/`  
  `/tmp/opencode/test_punch_noref/`
