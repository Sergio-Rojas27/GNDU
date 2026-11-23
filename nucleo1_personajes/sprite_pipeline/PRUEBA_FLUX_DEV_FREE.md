# Prueba FLUX.2 Dev free con referencia de pose

**Fecha:** 2026-11-21  
**Modelo:** `community/scriptsnsenses-sys/flux-2-dev-free`  
**Coste:** **USD 0.00** (el saldo no cambió)  
**Datos:** ancla sintética + maniquí/silueta; **no se usó la foto de ninguna persona real**.

---

## Por qué esta prueba

FLUX 3 Klein ignoró la pose del maniquí en los dos órdenes de referencias.  
FLUX.2 Dev free es open-source, acepta `/v1/images/edits` y estaba healthy
(100 % en las últimas 50 peticiones). Era la forma de comprobar si el problema
era el modelo pequeño o el método.

---

## Prueba 1: maniquí blanco

- Imagen 1: ancla sintética (personaje con gorra verde, gafas, camiseta roja,
  pantalón azul).
- Imagen 2: maniquí blanco haciendo un uppercut.
- Resultado: **copió el uppercut**, pero el brazo levantado quedó blanco y
  deformado, como si hubiera pegado el brazo del maniquí.

Archivo: `pruebas/flux_dev_free/result_mannequin.png`

---

## Prueba 2: silueta negra

- Imagen 1: la misma ancla sintética.
- Imagen 2: **silueta negra** del uppercut (solo forma, sin color ni textura).
- Prompt: usar solo la silueta como pose; el cuerpo entero debía llevar la piel,
  camiseta, pantalón y zapatos del personaje.
- Resultado:
  - **Pose correcta:** brazo levantado, otro puño al pecho, piernas abiertas.
  - **Color correcto:** brazo con piel y manga roja, sin brazo blanco.
  - Identidad sintética conservada: gorra verde, gafas, camiseta roja,
    pantalón azul, zapatos negros.
  - Estilo pixel-art, fondo gris.
  - Pequeños artefactos: la cara tiene sombreado de barba que el ancla no tenía;
    el sombreado es más ruidoso que el de Qwen.

Archivo: `pruebas/flux_dev_free/result_silhouette.png`

---

## Prueba 3: hoja 3×3 de siluetas

- Entrada: ancla sintética + rejilla de 1536×1536 con **9 siluetas idénticas**
  de uppercut.
- Prompt: 3 columnas × 3 filas, una pose por celda, sin bordes, sin texto.
- Resultado:
  - Devolvió **1024×1024**, no 1536.
  - Pintó **12 personajes en 4×3**, no 9 en 3×3.
  - Añadió **bordes de celda** visibles, aunque el prompt los prohibía.
  - Cambió el uppercut de un brazo por una pose de **dos brazos levantados**.
  - Identidad y colores sintéticos: correctos.
- Coste: **USD 0.00**.

Archivo: `pruebas/flux_dev_free/probe_3x3.png`

Conclusión: el modelo free sirve para **un personaje por imagen**, pero no para
una hoja 3×3 fiable. Su sesgo natural parece ser 4 columnas y su salida interna
es 1024, no 1536.

---

## Conclusión

El método **sí funciona** con FLUX.2 Dev free si la referencia de pose es una
**silueta negra**, pero solo para **un personaje por imagen**. La hoja 3×3 falló:
devolvió 1024×1024, 12 personajes en 4×3, bordes y una pose distinta.

Estado:

1. **Una pose / un personaje:** funciona.
2. **Hoja 3×3:** no funciona.
3. **Hoja 3×2 con poses limpias de Cecilia:** el layout 3×2 sí, pero **no
   siguió las poses** y desvió la identidad. Ver `PRUEBA_FREE_VS_QWEN.md`.
4. **Hoja 4×3 (12 poses):** no probada. Su sesgo natural es 4 columnas y su
   salida es 1024; las celdas serían pequeñas y la fidelidad de pose es dudosa.
5. **Producción con fotos reales:** el modelo free registra prompts y
   completions; requiere consentimiento explícito.

Para producción, la opción segura sigue siendo **Qwen 3×3 a 1536**. La vía
FLUX free no cumple: una pose aislada funciona, pero no sostiene una hoja con
poses e identidad consistentes.

---

## Privacidad

El modelo free **registra prompts y completions** y los usa para datasets
internos. Las pruebas de una pose y 3×3 usaron un personaje sintético. La
comparación 3×2 usó el ancla de Cecilia con autorización explícita del usuario.
No usar fotos de terceros sin consentimiento.

---

## Coste

| Concepto | Valor |
|---|---:|
| Balance antes | USD 1.7635418 |
| Balance después | USD 1.7635418 |
| **Coste** | **USD 0.00** |
