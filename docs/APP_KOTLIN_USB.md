# App Android/Kotlin por USB — plan de trabajo

**Objetivo:** el teléfono toma la foto, la envía por USB, muestra el estado del
pipeline y permite ver las hojas, frames y animaciones resultantes.

**Decisión de transporte:** USB con **ADB reverse**. El teléfono no necesita
Wi-Fi ni conocer la IP del PC: la app usa `http://127.0.0.1:8765` y `adb reverse`
reenvía ese puerto al PC.

---

## Arquitectura

```text
Teléfono (Kotlin)
  CameraX -> JPEG -> POST /api/photos
  polling GET /api/status
  GET /api/people, /manifest, /file
        │  USB (adb reverse tcp:8765 tcp:8765)
        ▼
PC: servidor_api.py (127.0.0.1:8765)
        │  lee/escribe
        ▼
fotos_entrada/  +  sprites_salida/.estado.json  +  sprites_salida/<persona>/
        ▲
        │ watcher
generar_sprites.py (procesa la foto)
```

El servidor **no inicia** el watcher. Hay que arrancar ambos:

```bash
# Terminal 1: pipeline
.venv/bin/python generar_sprites.py

# Terminal 2: API
.venv/bin/python servidor_api.py

# Terminal 3: USB
adb reverse tcp:8765 tcp:8765
```

---

## Contrato HTTP

Base: `http://127.0.0.1:8765`

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/health` | Comprobar que el servidor vive |
| GET | `/api/status` | Estado actual + fotos pendientes |
| POST | `/api/photos` | Subir foto JPEG/PNG (cuerpo binario) |
| GET | `/api/people` | Personas con salida publicada |
| GET | `/api/people/{persona}/manifest` | Manifest completo |
| GET | `/api/people/{persona}/file?path=...` | Hoja, frame, ancla, QA, etc. |

### Subida

```http
POST /api/photos
Content-Type: image/jpeg
X-Filename: andres_ramirez.jpg

<bytes JPEG>
```

Respuesta:

```json
{"ok": true, "filename": "andres_ramirez.jpg", "pending": 1}
```

La foto se guarda en `fotos_entrada/`; el watcher la procesa. El servidor no
dispara la generación por sí solo.

### Estado

```json
{
  "status": {
    "person": "andres_ramirez",
    "phase": "generating",
    "message": "Generando 5 hojas",
    "progress": 0.35,
    "output": null,
    "updated_utc": "2026-11-22T05:00:00+00:00"
  },
  "pending": []
}
```

Fases: `idle`, `queued`, `analyzing`, `anchor`, `generating`, `assembling`,
`done`, `error`.

### Personas

```json
{
  "people": [
    {
      "person": "andres_ramirez",
      "completed": true,
      "completed_utc": "2026-11-22T05:01:55+00:00",
      "frame_count": 180,
      "master_sheet": "master_sheet_180.png",
      "manifest_url": "/api/people/andres_ramirez/manifest"
    }
  ]
}
```

### Archivos permitidos

`path` debe ser relativo a la persona:

- `anchor.png`
- `master_sheet_180.png`
- `guia_movimientos.png`
- `manifest.json`, `analysis.json`, `run.json`, `scale.json`, `sheet_grids.json`
- `hojas/hoja_01.png` … `hoja_05.png`
- `frames/frame_001.png` … `frame_180.png`
- `qa/animaciones/<id>.png`

El servidor bloquea `..`, rutas fuera de la persona y extensiones no permitidas.

---

## App Kotlin

### Stack propuesto

- Kotlin + Jetpack Compose + Material 3.
- **CameraX** para captura y vista previa.
- **OkHttp** para HTTP y subida binaria.
- **kotlinx.serialization** o Moshi para JSON.
- **Coil** para miniaturas y visor de hojas/frames.
- Coroutines + Flow; `ViewModel` por pantalla.
- `minSdk 26`, `targetSdk` actual.

### Módulos

```text
android/
├── app/
│   ├── src/main/java/com/feria/sprites/
│   │   ├── MainActivity.kt
│   │   ├── api/ApiClient.kt
│   │   ├── api/Models.kt
│   │   ├── data/SpritesRepository.kt
│   │   ├── ui/camera/CameraScreen.kt
│   │   ├── ui/status/StatusScreen.kt
│   │   ├── ui/results/ResultsScreen.kt
│   │   └── ui/viewer/ImageViewerScreen.kt
│   └── src/main/res/xml/network_security_config.xml
└── README.md
```

### Pantallas

1. **Cámara**
   - Vista previa CameraX.
   - Botón de captura.
   - Compresión JPEG razonable (~1280 px de alto).
   - Subida con `POST /api/photos` y `X-Filename`.
   - Mostrar “foto enviada; esperando pipeline”.

2. **Estado**
   - Polling cada 1 s a `/api/status`.
   - Mostrar persona, fase, mensaje y progreso.
   - Si `phase=error`, mostrar mensaje y botón de reintento.
   - Si `phase=done`, botón “Ver resultados”.

3. **Resultados**
   - Lista de personas (`/api/people`).
   - Al elegir una: ancla, 5 hojas, master, guía y tiras QA.
   - Miniaturas con Coil; tocar abre visor con zoom.
   - Selector de hoja/frame; quizá grid de frames.

### Red y USB

`network_security_config.xml`:

```xml
<network-security-config>
    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">127.0.0.1</domain>
    </domain-config>
</network-security-config>
```

`AndroidManifest.xml`: `android:networkSecurityConfig="@xml/network_security_config"`.

Permisos:

- `CAMERA`
- `INTERNET`
- `READ_MEDIA_IMAGES` solo si se elige foto de galería.

### Flujo USB

1. Activar opciones de desarrollador y depuración USB.
2. Conectar el teléfono; aceptar la huella RSA.
3. `adb devices` debe listar el dispositivo.
4. `adb reverse tcp:8765 tcp:8765`.
5. Arrancar `servidor_api.py` y `generar_sprites.py` en el PC.
6. En la app, base URL `http://127.0.0.1:8765`.

### Seguridad

- Servidor bind a `127.0.0.1`; no exponer a la red.
- Sin claves API en la app: el teléfono solo habla con el servidor local.
- El servidor no sirve `.env` ni archivos fuera de `sprites_salida/<persona>/`.
- Si más adelante se usa Wi-Fi, añadir token de sesión y TLS; no reutilizar este
  servidor abierto en `0.0.0.0`.

---

## Hitos para mañana

1. **M1 — USB + API:** proyecto Android vacío, `adb reverse`, health/status.
2. **M2 — Cámara + subida:** CameraX, JPEG, `POST /api/photos`, pending.
3. **M3 — Estado:** polling, fases, progreso, error/done.
4. **M4 — Resultados:** lista de personas, hojas, frames y visor.
5. **M5 — Pulido:** manejo de permisos, reconexión, mensajes y pruebas en el
   teléfono.

---

## Notas

- El pipeline puede tardar 2–4 minutos por persona; la app debe tolerar espera
  y reconexión.
- El estado es global (una persona a la vez). Si se procesan varias, la app debe
  mostrar `pending` y el estado de la persona actual.
- No commitear fotos, `.env`, `.venv`, `sprites_salida/` ni `pruebas/`.
