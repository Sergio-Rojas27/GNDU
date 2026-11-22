# App Android — Feria Sprites

Proyecto Kotlin que se creará mañana. El plan completo, contrato HTTP y setup USB
están en [`../docs/APP_KOTLIN_USB.md`](../docs/APP_KOTLIN_USB.md).

## Base

- `servidor_api.py` corre en el PC en `127.0.0.1:8765`.
- USB: `adb reverse tcp:8765 tcp:8765`.
- La app usa `http://127.0.0.1:8765`.
- Paquete previsto: `com.feria.sprites`.
- Stack: Kotlin, Compose, CameraX, OkHttp, Coil, Coroutines.

## Estructura prevista

```text
android/
└── app/src/main/java/com/feria/sprites/
    ├── MainActivity.kt
    ├── api/ApiClient.kt
    ├── api/Models.kt
    ├── data/SpritesRepository.kt
    └── ui/
        ├── camera/CameraScreen.kt
        ├── status/StatusScreen.kt
        ├── results/ResultsScreen.kt
        └── viewer/ImageViewerScreen.kt
```

## Antes de abrir Android Studio

1. Conectar el teléfono por USB y aceptar depuración.
2. `adb devices`
3. `adb reverse tcp:8765 tcp:8765`
4. Arrancar `../servidor_api.py` y `../generar_sprites.py`.
5. Probar `curl http://127.0.0.1:8765/api/health`.
