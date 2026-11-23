# Entorno Android/Kotlin — instalado y verificado

**Fecha:** 2026-11-23
**Sistema:** Fedora Linux 44, x86_64
**Alcance:** toolchain instalado en modo usuario, sin `sudo`.

El proyecto Android real todavía no está creado. Esta nota registra las
herramientas que ya están disponibles y la prueba de compilación que las valida.

---

## Versiones instaladas

| Herramienta | Versión | Ruta |
|---|---|---|
| JDK Temurin | 21.0.13.1 LTS | `$HOME/.local/opt/temurin-21` |
| Gradle | 9.9.2 | `$HOME/.local/opt/gradle-9.9.2` |
| Android SDK | cmdline-tools 22.0 | `$HOME/Android/Sdk` |
| Platform-tools / `adb` | 37.0.3 | `$HOME/Android/Sdk/platform-tools` |
| Android Platform | 36, 37.0 y 37.2 | `$HOME/Android/Sdk/platforms` |
| Build-tools | 36.0.0 y 37.0.0 | `$HOME/Android/Sdk/build-tools` |
| Android Studio | 2026.2.2 Patch 2 (Rabbit 2) | `$HOME/.local/opt/android-studio` |

Lanzador de Android Studio:

```bash
studio
```

También aparece como **Android Studio** en el menú de aplicaciones.

---

## Configuración del shell

Bloque agregado a `~/.zshrc`:

```bash
export JAVA_HOME="$HOME/.local/opt/temurin-21"
export ANDROID_HOME="$HOME/Android/Sdk"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$HOME/.local/opt/gradle/bin:$PATH"
```

Gradle usa JDK 21 aunque el shell tenga otro Java, gracias a
`~/.gradle/gradle.properties`:

```properties
org.gradle.java.home=/home/cframo/.local/opt/temurin-21
```

Abrir una terminal nueva o recargar la configuración:

```bash
source ~/.zshrc
java -version    # 21.0.13.1
gradle --version # 9.9.2
adb version      # 37.0.3
studio --version # 2026.2.2 Patch 2
```

---

## Validación de compilación

Se compiló un proyecto Android de prueba fuera del repo
(`/tmp/opencode/android-smoke`) con:

- AGP **9.5.2**
- Gradle **9.9.2**
- Kotlin/Compose
- `compileSdk 37` + `compileSdkMinor 2` (API 37.2)
- `targetSdk 37`, `minSdk 26`

Resultado:

```text
BUILD SUCCESSFUL in 22s
app-debug.apk = 13 MB
```

> Compose BOM 2026.11 requiere compilar contra API 37.1 o superior. Por eso el
> proyecto debe usar `compileSdk = 37` y `compileSdkMinor = 2`; con 37.0 la
> compilación falla por metadatos AAR.

También se verificó el backend local:

```json
{"ok": true, "time": "2026-11-23T02:41:32+00:00"}
```

---

## Uso con el teléfono por USB

```bash
# 1. Conectar el teléfono y aceptar la huella RSA
adb devices

# 2. Reenviar el puerto del API al PC
adb reverse tcp:8765 tcp:8765

# 3. Backend y pipeline en el PC
.venv/bin/python servidor_api.py
.venv/bin/python generar_sprites.py

# 4. Comprobar desde el PC
curl http://127.0.0.1:8765/api/health
```

Si `adb devices` muestra `no permissions`, falta una regla udev para el
fabricante del teléfono. Es el único paso pendiente que requiere `sudo`; se
resuelve cuando se conozca la marca/modelo.

---

## Pendientes

1. Regla udev si el teléfono no aparece autorizado.
2. Crear el proyecto real en `android/` con el paquete `com.feria.sprites`.
3. Añadir CameraX, OkHttp, Coil y kotlinx.serialization al proyecto.
4. Probar `adb reverse` y el flujo de cámara/estado/resultados en el teléfono.

---

## Notas

- El SDK ocupa ~935 MB; Android Studio ~3.6 GB; el caché de Gradle ~772 MB.
- No se versionan SDKs, APKs, fotos, `.env` ni salidas de sprites.
- El smoke test no forma parte del repo: solo valida el toolchain.
