# Prueba 4×3 a 1536 — hoja 4 (la más exigente)

**Fecha:** 2026-11-21  
**Modelo:** `qwen/qwen-image-2.1-turbo`  
**Configuración:** 4 columnas × 3 filas = 12 poses por lote, 1536 px  
**Hoja probada:** hoja 4, F109–F144  
**Lotes:** 3 (12 poses cada uno)  
**Peticiones:** 3, sin reintentos  
**Coste:** **USD 0.048** (3 × USD 0.016)

---

## Por qué esta hoja

La hoja 4 contiene las poses más difíciles:

- daño alto leve y pesado,
- daño agachado,
- daño en el aire,
- **derribo (knockdown)**,
- **levantarse (wake-up)**,
- especiales con efectos de energía.

Si 4×3 aguanta esta hoja, tiene una probabilidad razonable en las demás.

---

## Resultado

| Aspecto | Resultado |
|---|---|
| Lotes | **3/3 OK a la primera** |
| Personajes | **12/12 por lote** |
| Frames | **36/36** |
| Hoja | 1536×1536, 6×6 |
| Poses horizontales | **Incluidas y recortadas correctamente** |
| Knockdown / wake-up | Correctos |
| Especiales con efectos | Correctos y contenidos |
| Identidad | Consistente |
| Texto/etiquetas | Ninguno |
| Estilo | Pixel-art limpio, comparable al 3×3 |

La hoja 4 en 4×3 se ve prácticamente igual que la original en 3×3. La comparación
está en:

`pruebas/qwen_4x3_1536/comparison_sheet4.png`

Archivos:

- `pruebas/qwen_4x3_1536/hoja_04_4x3.png`
- `pruebas/qwen_4x3_1536/lote_knockdown_4x3.png`

---

## Coste del set completo

| Esquema | Lotes | Imágenes + ancla | Coste |
|---|---:|---:|---:|
| 3×3 actual | 20 | 21 | USD 0.336 |
| **4×3** | **15** | **16** | **USD 0.256** |
| Ahorro | −5 lotes | −5 imágenes | **−24 %** |

Frente al baseline de 31 imágenes (~USD 0.50), el ahorro es de **~49 %**.

---

## Conclusión

**4×3 a 1536 es viable** y reduce el coste un 24 % sin pérdida visible de
calidad en la hoja más exigente.

Queda como configuración recomendada para personas nuevas, con 3×3 como
fallback si una hoja concreta falla.

---

## Saldo

| Concepto | Valor |
|---|---:|
| Balance antes | USD 1.7635418 |
| Balance después | USD 1.7155418 |
| **Coste** | **USD 0.048** |
