# FLUX.2 Dev free vs Qwen 3×3 — Cecilia, F050–F055

**Fecha:** 2026-11-21  
**Objetivo:** comparar el re-render del modelo free contra la generación original
de Cecilia, usando poses limpias de sus propios frames.  
**Peticiones:** 1 sola, sin reintentos.  
**Coste:** **USD 0.00**.

---

## Entrada

- **Identidad:** `sprites_salida/cecilia_diaz/anchor.png`
- **Poses:** `pruebas/free_vs_qwen/pose_grid_qwen_050_055.png`
  - Rejilla 3×2 con 6 siluetas negras limpias, sacadas de los frames
    originales F050–F055 de Qwen.
- **Modelo:** `community/scriptsnsenses-sys/flux-2-dev-free`
- **Endpoint:** `POST /v1/images/edits`
- **Tamaño:** 1024×1024
- **Seed:** 424242

Prompt resumido:

> Imagen 1 = identidad de Cecilia. Imagen 2 = rejilla 3×2 de siluetas.
> Usa solo las formas de las siluetas, no su color negro. Redibuja a Cecilia en
> las seis poses, mismo orden y layout, pixel-art Marvel vs. Capcom, fondo gris,
> sin texto ni bordes.

---

## Resultado

| Aspecto | Resultado |
|---|---|
| Layout | **3×2, 6 personajes**: correcto |
| Poses | **Incorrectas**: guardias y brazos a medio levantar; no hay puñetazos extendidos |
| Identidad | **Parcial**: pelo mucho más grande, piel más oscura, texto de la camiseta ilegible, shorts más cortos |
| Estilo | Más ruidoso y recargado; no es el CPS-2 limpio de Qwen |
| Fondo | Gris uniforme |
| Bordes | Sin bordes de celda |
| Coste | USD 0.00 |

Archivos:

- `pruebas/free_vs_qwen/comparison_original_vs_free.png`
- `pruebas/free_vs_qwen/free_output.png`
- `pruebas/free_vs_qwen/pose_grid_qwen_050_055.png`

---

## Conclusión

El modelo free puede copiar **una sola pose** con una silueta (prueba anterior),
pero **no puede atar seis poses distintas a seis celdas**. En la rejilla trata
las siluetas como un patrón de layout y generaliza las poses; la identidad
también se desvía.

No es apto para producir las hojas de 180 frames. Para producción, Qwen 3×3
sigue siendo la opción fiable.

---

## Privacidad

El modelo free registra prompts y completions. Esta prueba usó el ancla de
Cecilia porque el usuario lo autorizó explícitamente. No se debe usar con fotos
de terceros sin consentimiento.

---

## Saldo

| Concepto | Valor |
|---|---:|
| Balance antes | USD 1.7635418 |
| Balance después | USD 1.7635418 |
| **Coste** | **USD 0.00** |
