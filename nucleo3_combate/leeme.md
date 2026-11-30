# 🥊 Núcleo 3: Motor de Combate, Físicas y Colisiones

Bienvenido a la documentación del **Núcleo 3 (Combate)** del proyecto **GNDU**.

---

## 📌 1. Resumen y Rol del Núcleo
El Núcleo 3 actúa como el **árbitro central de la batalla**:
- Gobierna la simulación cinemática 2D de los luchadores (salto parabólico, gravedad, límites de escenario y límites dinámicos de cámara).
- Controla la **Máquina de Estados Finitos (FSM)** con fases estrictas de inicio (*startup*), activo (*active*) y recuperación (*recovery*).
- Gestiona el **sistema de 3 cajas**:
  - **Pushbox:** Impide que los personajes se traspasen en el suelo y en el aire.
  - **Hurtbox:** Cuerpo vulnerable segmentado en estándar y baja (agachado).
  - **Hitbox:** Cajas ofensivas segmentadas en alta, media y baja.
- Aplica las reglas oficiales de combate:
  - Cálculo de daño balanceado y aturdimiento (*hitstun* y *blockstun*).
  - Encadenamiento de combos con contador reactivo (`combo_count`).
  - Detección de daño y *air juggles* en el aire.
  - Agarre y lanzamientos con rebote físico en el suelo.
  - Reglas de asaltos (primero a 2 rounds) y cronómetro de 99 segundos.
  - Impacto final con **cámara lenta dramática** y **fondo rojo de victoria**.
- Emite el reporte oficial hacia el Bus Central mediante `on_combat_event`.

---

## 🎮 2. Cómo Ejecutar la Prueba Local de Combate
1. Abrir el proyecto en **Godot 4.x** (probado y compatible con Godot 4.x / modo GL Compatibility).
2. Ejecutar la escena de combate independiente:
   - **Ruta de la escena:** `res://scenes/escenario.tscn`
   - O presionar `F6` teniendo abierta `scenes/escenario.tscn`.
3. También puede ejecutarse a través de la interfaz integrada en `res://nucleo4_interfaz/scenes/Menu_Principal.tscn` o `res://nucleo4_interfaz/scenes/pantalla_combate.tscn`.

---

## 🕹️ 3. Controles Predeterminados

| Acción | Jugador 1 (Teclado) | Jugador 2 (Teclado) | Mando USB / Gamepad |
| :--- | :---: | :---: | :---: |
| **Mover izquierda** | `A` | `←` | D-pad / Stick Izq. |
| **Mover derecha** | `D` | `→` | D-pad / Stick Der. |
| **Agacharse** | `S` | `↓` | D-pad / Stick Abajo |
| **Salto** | `Espacio` | `/` | Botón Sur / `A` |
| **Puño (Punch)** | `H` | `Shift Der.` | `X` / Cuadrado |
| **Patada (Kick)** | `J` | `Enter` | `A` / Cruz |
| **Bloqueo (Guardia)** | `K` | `Ctrl Der.` | `RB` / `R1` |
| **Agarre (Grab)** | `L` | `Alt Gr` | `LB` / `L1` |
| **Ataque Especial** | `Abajo, Adelante + Puño` (Hadoken) / `Adelante, Abajo, Adelante + Puño` (Shoryuken) | Igual | Idem |

---

## 🔍 4. Visor de Colisiones (Hitbox Viewer)
- En la esquina superior izquierda de `scenes/escenario.tscn` se encuentra el botón **`Hitboxes: ON/OFF`**.
- Al activarlo, dibuja en tiempo real con colores diferenciados:
  - 🟦 **Pushbox (Cian):** Límites físicos del cuerpo.
  - 🟩 **Hurtboxes (Verde):** Áreas vulnerables corporales activas.
  - 🟥 **Hitboxes (Rojo):** Cajas de impacto ofensivo durante los fotogramas activos.

---

## 📡 5. Contrato de Datos: Evento Oficial `on_combat_event`
Publicado en consola y hacia `/root/EventBus`:

```json
{
  "event_name": "on_combat_event",
  "source_core": "nucleo3_combate",
  "frame": 1240,
  "data": {
    "type": "HIT",
    "attacker": 1,
    "defender": 2,
    "damage": 2.5,
    "current_hp": 97.5,
    "combo_count": 1,
    "is_ko": false,
    "sound_id": "sfx_heavy_hit"
  }
}
```

- **Tipos de evento (`type`):**
  - `"HIT"`: Impacto conectado.
  - `"BLOCK"`: Impacto bloqueado en la altura correcta.
  - `"WHIFF"`: Golpe lanzado al aire sin conectar.
  - `"TIME_OVER"`: Fin de los 99 segundos de asalto.
  - `"KO"`: Vida del defensor reducida a 0.
- **Identificadores sonoros (`sound_id`):** `"sfx_light_hit"`, `"sfx_heavy_hit"`, `"sfx_block"`, `"sfx_whiff"`, `"voice_ko"`, `"voice_time_over"`.

---

## 📁 6. Archivos del Módulo
- **Escena de prueba:** `scenes/escenario.tscn`
- **Árbitro y gestor de combate:** `scripts/escenario.gd`
- **Lógica del luchador y FSM:** `scripts/jugador.gd`
- **Cámara dinámica sincronizada:** `scripts/Camara.gd`
- **Proyectiles:** `scripts/proyectil_hadoken.gd` y `scenes/proyectil_hadoken.tscn`
- **Documentación ampliada:** `docs/combate/README.md`
