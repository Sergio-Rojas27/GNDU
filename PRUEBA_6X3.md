# Prueba 6×3 a 1536 — lote más difícil (F109–F126)

**Fecha:** 2026-11-21  
**Modelo:** `qwen/qwen-image-2.1-turbo`  
**Configuración:** 6 columnas × 3 filas = **18 poses por lote**, 1536 px  
**Lote probado:** F109–F126 (daño leve/pesado, agachado, aéreo y derribo)  
**Peticiones:** 1, sin reintentos  
**Coste:** **USD 0.016**

---

## Resultado

| Aspecto | Resultado |
|---|---|
| Lote | **OK a la primera** |
| Personajes | **18/18** |
| Frames renderizados | 18/18 |
| Poses horizontales | Incluidas; el tumbado entra completo |
| Identidad | Consistente |
| Texto/etiquetas | Ninguno |
| Fondo | Gris uniforme |
| Calidad | Comparable al 3×3, con algunas poses más genéricas |

Archivos:

- `pruebas/qwen_6x3_1536/lote_6x3_07.png`
- `pruebas/qwen_6x3_1536/montage_18frames.png`
- `pruebas/qwen_6x3_1536/comparison_18poses.png`

---

## Proyección de coste

| Esquema | Lotes | Imágenes + ancla | Coste |
|---|---:|---:|---:|
| 3×3 | 20 | 21 | USD 0.336 |
| 4×3 | 15 | 16 | USD 0.256 |
| **6×3** | **10** | **11** | **USD 0.176** |
| Ahorro 6×3 vs 3×3 | −10 lotes | −10 imágenes | **−48 %** |
| Ahorro vs baseline | — | — | **~65 %** |

Para que el ahorro sea real, **los 10 lotes deben salir a la primera**. Un reintento
cuesta USD 0.016 y reduce el margen.

---

## Validación full set: Andrés Ramírez

Después del lote aislado se ejecutó el set completo de Andrés con la cadena
6×3 → 4×3:

- **5/5 hojas en 6×3**; 4×3 no fue necesario.
- **180/180 frames**, 37 animaciones, master 3072×3840.
- **1 reintento** en la hoja 4: el primer intento tenía un personaje tocando el
  borde izquierdo; la validación lo rechazó y el segundo intento pasó.
- Coste real: **USD 0.192** (1 ancla + 10 lotes aceptados + 1 intento fallido).
- Tiempo: **3m43s**.
- Salida: `sprites_salida/andres_ramirez/`.

Esto valida 6×3 en las 5 hojas para una persona real. El fallback 4×3 queda
como red de seguridad para otras fotos/poses.

---

## Riesgo residual

A 6 columnas, las celdas miden 256×512. En Andrés entraron todas, pero otras
poses (patadas altas, brazos muy extendidos) pueden tocar bordes o cruzar
celdas. El pipeline lo detecta y rehace la hoja en 4×3.

---

## Estado

- **Cadena actual por hoja:** 6×3 → 4×3; **4×3 es la última opción automática**.
- **6×3** no es el default único: se intenta primero y, si una hoja falla, se
  rehace en 4×3.
- **Emergencia manual:** 3×3/1536 y 3×2/1024 si 4×3 también falla.
- Saldo actual: **USD 1.5075418**.
