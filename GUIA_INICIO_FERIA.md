# Guía rápida de inicio (Feria / Demo GNDU)

Comandos exactos y carpeta donde ejecutar cada uno para levantar todo el flujo (render por app Android USB + actualización de personajes + juego en Godot).

---

## 1. Levantar servicios de render, API y túnel USB (PC con Python)

**Dónde ejecutarlo:** `nucleo1_personajes/sprite_pipeline/`

```bash
cd nucleo1_personajes/sprite_pipeline
./arrancar.sh
```

Qué levanta automáticamente:
- **API HTTP local** (`servidor_api.py`) en `http://127.0.0.1:8765`.
- **Watcher de render** (`generar_sprites.py`) vigilando `fotos_entrada/` (al terminar un personaje publica automáticamente en `assets/Fighters/<personaje>/`).
- **Auto-reconexión USB (`adb`)**: revisa cada 2 s si el teléfono está conectado y mantiene activo `adb reverse tcp:8765 tcp:8765` aunque se reconecte el cable.

> Si es la primera vez en ese PC o cambió la versión de Python del sistema:
> ```bash
> cd nucleo1_personajes/sprite_pipeline
> python3 -m venv --clear .venv
> .venv/bin/pip install -r requirements.txt
> cp .env.example .env   # completar claves API en .env
> ```

---

## 2. Conectar / actualizar la app Android en el teléfono

Con el teléfono conectado por USB (Depuración USB activa y pantalla desbloqueada):

**Dónde ejecutarlo:** `nucleo1_personajes/sprite_pipeline/`

```bash
# Verificar que el teléfono aparece como "device"
adb devices

# Instalar o actualizar el APK compilado
adb install -r android/app/build/outputs/apk/debug/app-debug.apk

# (Opcional si no usas arrancar.sh) activar el túnel USB manualmente
adb reverse tcp:8765 tcp:8765
```

Si modificas código Kotlin de la app y necesitas recompilar el APK:

**Dónde ejecutarlo:** `nucleo1_personajes/sprite_pipeline/android/`

```bash
cd nucleo1_personajes/sprite_pipeline/android
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

---

## 3. Actualizar todos los personajes para Godot (Linux y Windows)

Usa esto cuando bajes cambios del repositorio o quieras sincronizar todos los personajes de `sprites_salida/` hacia `assets/Fighters/` y refrescar la caché de Godot:

**Dónde ejecutarlo:** `nucleo1_personajes/sprite_pipeline/`

- **Linux / macOS:**
  ```bash
  cd nucleo1_personajes/sprite_pipeline
  ./actualizar_personajes.sh
  ```
- **Windows (CMD / PowerShell / doble clic):**
  ```bat
  cd nucleo1_personajes\sprite_pipeline
  actualizar_personajes.bat
  ```

Opciones útiles (funcionan en `.sh`, `.bat` y `python actualizar_personajes.py`):
- Un solo personaje: `./actualizar_personajes.sh <personaje>`
- Si Godot ya está abierto: `./actualizar_personajes.sh --no-import`
- Con corrección de caminata (consume 1 llamada API por personaje): `./actualizar_personajes.sh --caminar [personaje]`

---

## 4. Abrir el juego en Godot

**Dónde ejecutarlo:** raíz del repositorio (`GNDU/`)

- **Abrir directo en el menú de selección de personajes (Linux / Flatpak):**
  ```bash
  flatpak run org.godotengine.Godot --path . res://nucleo4_interfaz/scenes/menu_seleccion_personajes.tscn
  ```
- **Abrir el juego completo desde el menú principal:**
  ```bash
  flatpak run org.godotengine.Godot --path .
  ```
- **Solo reimportar texturas sin abrir el editor (si regeneraste spritesheets manualmente):**
  ```bash
  flatpak run org.godotengine.Godot --headless --path . --import
  ```
- **En Windows:** abrir el proyecto `project.godot` en Godot 4 o ejecutar el `.exe` exportado (si la carpeta `Fighters/` está junto al `.exe`, tanto la grilla como el combate cargan personajes nuevos directo desde disco).

---

## 5. Verificación y diagnóstico rápido

**Dónde ejecutarlo:** cualquier terminal en el PC servidor

```bash
# 1) Confirmar que la API responde
curl -s http://127.0.0.1:8765/api/health

# 2) Ver estado actual del render y cola pendiente
curl -s http://127.0.0.1:8765/api/status

# 3) Confirmar teléfono y túnel USB activo
adb devices
adb reverse --list

# 4) Ejecutar suite de pruebas del proyecto Godot (desde raíz GNDU/)
flatpak run org.godotengine.Godot --headless --path . --script res://tests/run_tests.gd
```

- En la app Android, el indicador superior muestra **`USB OK`** (verde) cuando el túnel está activo y **`Sin USB`** (rojo) si el cable se desconectó; al reconectar el USB, la app reintenta automáticamente cualquier subida pendiente.
