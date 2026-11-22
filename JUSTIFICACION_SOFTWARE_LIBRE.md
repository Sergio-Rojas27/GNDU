# Justificación ante una cátedra de software libre

**Proyecto:** pipeline de sprites para feria  
**Modelo usado:** `qwen/qwen-image-2.1-turbo` vía Pollinations  
**Fecha:** 2026-11-21

> No soy abogado. Las licencias y los términos de Pollinations deben verificarse
> antes de publicar o usar el proyecto comercialmente.

---

## 1. La respuesta honesta

**El sistema completo no es 100 % software libre.**

- El **código del pipeline** puede ser software libre (MIT/AGPL), pero todavía
  no tiene un archivo `LICENSE`.
- El **modelo** Qwen-Image-2.1-Turbo está bajo **Qwen Research License**
  (`license: other`, `license_name: qwen-research`), que permite uso
  **no comercial / de investigación**, no es OSI y no garantiza las cuatro
  libertades sobre el modelo.
- **Pollinations** es una plataforma open-source (repo MIT), pero el **servicio
  hospedado** y el acceso al modelo tienen términos aparte.
- La inferencia ocurre en un servicio remoto: es un caso de **SaaSS** (Service
  as a Software Substitute). El usuario no puede estudiar, modificar ni
  redistribuir el modelo que hace el trabajo principal.

Presentarlo como “100 % libre” sería falso. La justificación defendible es otra:
**software libre con un backend de inferencia no libre, explícito, opcional y
reemplazable, más una ruta totalmente libre documentada.**

---

## 2. Qué es libre y qué no

| Componente | Licencia / estado | ¿Libre? |
|---|---|---|
| Pipeline `generar_sprites.py` | Sin `LICENSE` todavía; se puede liberar MIT/AGPL | **Sí, si se añade licencia** |
| Pollinations (código) | MIT | Sí |
| Pollinations (servicio) | Términos del servicio | No es software libre |
| Qwen-Image-2.1 / 2.1-Turbo | **Qwen Research License** (no comercial) | **No** |
| Qwen-Image (original) | Apache 2.0 | Sí (open-weight) |
| Qwen-Image-Edit / Edit-2511 | Apache 2.0 | Sí (open-weight) |
| FLUX.2 Klein 4B / FLUX 3 Klein | Open-weight, licencias a verificar | Parcial |
| FLUX.2 Dev free (community) | Open-weight, pero registra prompts | Parcial |
| Stable Diffusion 3.5 | Stability Community License | No OSI; con restricciones |
| SDXL + ControlNet | CreativeML OpenRAIL++-M / licencias varias | Abierto con restricciones |
| ComfyUI | GPL-3.0 | Sí |

**Conclusión:** el “corazón” generativo de la versión actual no es libre. Lo que
sí es libre es la orquestación, el formato, los prompts, el post-proceso y la
posibilidad de cambiar de backend.

---

## 3. Por qué se eligió Qwen 2.1 Turbo

No fue por moda: fue una decisión de ingeniería medida.

| Modelo | Layout | Acciones | Identidad | Coste |
|---|---|---|---|---|
| Qwen 2.1 Turbo 4×3 | 15 lotes; 3/3 en hoja 4 | **Correctas** | Buena | ~USD 0.256/persona |
| FLUX.2 Klein 4B | 30/30 | **No**: todo en guardia | Buena | ~USD 0.15 |
| FLUX 3 Klein | 6/6 en prueba | Parcial | Buena | ~USD 0.27 |
| FLUX.2 Dev free | 3×3 falló; 3×2 layout sí | **No** en hojas | Parcial | USD 0.00, pero registra prompts |
| Qwen 3×3 a 1024 | 0/2 en prueba | No probado | — | — |

Qwen 2.1 Turbo fue el único que completó **180 frames, 37 animaciones, 5 hojas**
con acciones legibles y un coste/tiempo razonables.

La alternativa totalmente libre (Qwen-Image-Edit-2511 Apache 2.0, Qwen-Image
Apache 2.0 o SDXL + ControlNet) es viable, pero:

- requiere GPU NVIDIA para una velocidad aceptable;
- esta máquina solo tiene **Intel Iris Xe**;
- el pipeline actual no tiene todavía un backend local intercambiable.

---

## 4. Cómo defenderlo sin mentir

### Marco conceptual

1. **Separá “programa” de “servicio”.**  
   El programa es libre; el servicio de inferencia no. Es el mismo patrón que un
   cliente libre que habla con un servidor propietario.

2. **El modelo es un proveedor intercambiable.**  
   El código no está acoplado a Qwen: la prompt, el tamaño, el seed y el modelo
   son configurables. Se puede sustituir por un backend Apache 2.0.

3. **Hay una ruta totalmente libre.**  
   Qwen-Image-Edit-2511 (Apache 2.0) o SDXL + ControlNet local. El proyecto no
   depende estructuralmente de Qwen 2.1 Turbo.

4. **Transparencia legal.**  
   La versión actual es un **prototipo de investigación no comercial**, amparado
   por la Qwen Research License. Para uso comercial en la feria haría falta una
   licencia comercial de Qwen o cambiar a un modelo Apache 2.0.

5. **SaaSS.**  
   Reconocer que la inferencia remota limita la libertad del usuario. No es un
   detalle menor; es la crítica principal que puede hacer la cátedra.

### Frase para la presentación

> “El pipeline es software libre; el modelo actual es un backend de inferencia
> no libre, bajo una licencia de investigación no comercial. Lo elegí porque las
> alternativas libres que probé no respetaban las poses. El código es
> model-agnostic y la versión totalmente libre se puede ejecutar con
> Qwen-Image-Edit-2511 Apache 2.0 o SDXL + ControlNet en una máquina con GPU.
> No afirmo que el sistema completo sea libre: afirmo que la arquitectura
> preserva la libertad del código y permite reemplazar el corazón no libre.”

---

## 5. Guion de 5 diapositivas

1. **Arquitectura en capas**  
   Código libre → backend de inferencia → salida. Marcar en rojo el backend no
   libre.

2. **Licencias exactas**  
   Tabla de la sección 2. Destacar Qwen Research License (no comercial) y
   Apache 2.0 para Qwen-Image-Edit-2511.

3. **Evidencia de ingeniería**  
   Tabla de modelos: FLUX falló poses, Qwen 2.1 Turbo funcionó, free falló hojas.
   Mostrar la comparación de Cecilia.

4. **Ruta totalmente libre**  
   Qwen-Image-Edit-2511 / SDXL + ControlNet + ComfyUI; requisitos de GPU;
   interfaz de backend; coste API cero.

5. **Límites y cumplimiento**  
   SaaSS, uso no comercial, consentimiento de fotos, atribución, reproducibilidad
   (modelo hospedado puede cambiar), y qué haría falta para producción.

---

## 6. Preguntas probables y respuestas

**“¿El corazón es libre?”**  
No. El modelo Qwen 2.1 Turbo está bajo Qwen Research License, no comercial. El
código sí puede ser libre. Para una versión totalmente libre hay que cambiar el
backend a Qwen-Image-Edit-2511 Apache 2.0 o SDXL + ControlNet local.

**“¿Por qué no usaste un modelo libre?”**  
Porque las alternativas probadas fallaron la adherencia a las poses o requerían
GPU. Qwen 2.1 Turbo fue el único que completó el set con calidad y tiempo
razonables. Es una decisión de ingeniería documentada, no una excusa.

**“¿Es software libre?”**  
El programa puede serlo; el servicio de inferencia no. Es un caso de SaaSS. La
libertad sobre el modelo/servicio no está garantizada.

**“¿Puedo distribuirlo?”**  
El código sí, con su licencia. Los pesos de Qwen 2.1 no se distribuyen con este
proyecto; su licencia es no comercial. Los outputs y el uso del servicio dependen
de los términos de Pollinations.

**“¿Puedo usarlo en la feria?”**  
Si la feria es comercial, necesitás licencia comercial de Qwen o un modelo
Apache 2.0. La Qwen Research License es para investigación/evaluación.

---

## 7. Qué falta para que la defensa sea sólida

1. Añadir `LICENSE` al código (MIT o AGPL; elegir una).
2. Añadir `THIRD_PARTY_LICENSES.md` con los textos y links.
3. Implementar una interfaz de backend:
   - `PollinationsQwenTurbo` (actual, no libre)
   - `LocalQwenImageEdit` (Apache 2.0)
   - `LocalSDXLControlNet` (open-source)
4. Documentar que el modelo es reemplazable y cómo.
5. Incluir consentimiento de las personas fotografiadas y política de datos.
6. Si la cátedra exige un núcleo libre, cambiar el backend por defecto a
   Qwen-Image-Edit-2511 o SDXL + ControlNet.

---

## 8. Conclusión

La justificación más fuerte no es “Qwen es open source”. Es:

> “El código es libre, el backend no libre es explícito y opcional, y existe una
> ruta totalmente libre. La versión actual es un prototipo de investigación no
> comercial; no pretendo que sea un sistema 100 % libre.”

Si la cátedra exige que el corazón sea libre, **Qwen 2.1 Turbo no cumple**. En
ese caso, la respuesta correcta es cambiar el backend a un modelo Apache 2.0
(Qwen-Image-Edit-2511) o a SDXL + ControlNet local, aceptando el coste de GPU y
calidad.
