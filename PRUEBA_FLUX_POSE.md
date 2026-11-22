# Prueba FLUX 3 Klein con referencia de pose

> **Actualización final:** FLUX 3 Klein falló en ambos órdenes. FLUX.2 Dev free
> copió una pose aislada con silueta negra, pero en la comparación 3×2 con
> Cecilia no siguió las poses. La línea FLUX queda **cerrada para producción**.
> Ver `PRUEBA_FLUX_DEV_FREE.md` y `PRUEBA_FREE_VS_QWEN.md`.

**Fecha:** 2026-11-21  
**Objetivo:** comprobar si FLUX 3 Klein puede copiar una pose concreta usando dos referencias: ancla de identidad + maniquí de pose.  
**Peticiones:** **2 en total**, una por cada orden de referencias, sin reintentos.

---

## Entrada

- **Imagen 1 (identidad):** `sprites_salida/cecilia_diaz/anchor.png`
- **Imagen 2 (pose):** `pruebas/flux_pose_test/pose_single.png`
  - Maniquí blanco con un uppercut: brazo derecho levantado, otro puño al pecho.
- **Modelo:** `black-forest-labs/flux-3-image-klein`
- **Endpoint:** `POST /v1/images/edits`
- **Referencias:** array `image: [{image_url}, {image_url}]`
- **Tamaño:** 512×512
- **Seed:** 424242

Prompt resumido:

> Imagen 1 = identidad y vestuario. Imagen 2 = pose. Dibuja a la mujer de la imagen 1 en la pose exacta del maniquí de la imagen 2. No copies la pose de guardia de la imagen 1. Un solo personaje, fondo gris, pixel-art Marvel vs. Capcom.

---

## Resultado

| Aspecto | Resultado |
|---|---|
| Petición | HTTP 200 |
| Imagen | 512×512 RGB |
| Identidad | **Correcta**: pelo rizado, gafas, camiseta roja, shorts beige, descalza, sonrisa |
| Estilo | **Correcto**: pixel-art CPS-2 |
| Fondo | Gris uniforme |
| Texto/etiquetas | Ninguno |
| **Pose** | **Incorrecta**: volvió a la guardia con ambos puños al pecho, no al uppercut |

La imagen está en:

`pruebas/flux_pose_test/flux_pose_test.png`

---

## Prueba 2: orden invertido

Se repitió la prueba con el **maniquí como imagen 1** (base/pose) y el **ancla como imagen 2** (identidad), para descartar que el orden fuera el problema.

| Aspecto | Resultado |
|---|---|
| Petición | HTTP 200 |
| Imagen | 512×512 RGB |
| Identidad | Correcta |
| Estilo | Correcto |
| **Pose** | **Incorrecta**: otra vez guardia con ambos puños al pecho |

La imagen está en:

`pruebas/flux_pose_test/flux_pose_test_swap.png`

Conclusión parcial: el orden no es el problema. FLUX 3 Klein prioriza la imagen del personaje y no usa el maniquí como control de pose.

---

## Coste

| Concepto | Valor |
|---|---:|
| Balance antes de la prueba 1 | USD 1.779542 |
| Balance después de la prueba 2 | USD 1.7635418 |
| Coste prueba 1 | USD 0.008 |
| Coste prueba 2 | USD 0.008 |
| **Coste total** | **USD 0.016** |

---

## Conclusión

FLUX 3 Klein **sí acepta múltiples referencias**, pero en los dos órdenes probados priorizó la imagen del personaje y no la pose del maniquí. La identidad y el estilo son buenos; el problema es la adherencia a la pose.

Esta vía queda cerrada con el método actual. Las alternativas serían:

1. **Imagen compuesta**: ancla + pose en una sola imagen con instrucciones espaciales. No probado; probabilidad moderada-baja.
2. **ControlNet/OpenPose local**: la forma robusta de forzar la pose, pero requiere GPU y un pipeline nuevo.
3. **Qwen 3×3**: ya probado y funcionando; coste ~USD 0.32 por persona.

**Recomendación:** quedarse con Qwen 3×3. No gastar más en FLUX salvo que se decida montar ControlNet local.
