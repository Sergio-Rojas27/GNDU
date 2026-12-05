#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PY=".venv/bin/python"
APK="android/app/build/outputs/apk/debug/app-debug.apk"
API_PID=""
WATCHER_PID=""
ADB_WATCHDOG_PID=""

cleanup() {
    trap - EXIT INT TERM
    if [[ -n "$ADB_WATCHDOG_PID" ]] && kill -0 "$ADB_WATCHDOG_PID" 2>/dev/null; then
        kill "$ADB_WATCHDOG_PID" 2>/dev/null || true
    fi
    if [[ -n "$WATCHER_PID" ]] && kill -0 "$WATCHER_PID" 2>/dev/null; then
        kill "$WATCHER_PID" 2>/dev/null || true
    fi
    if [[ -n "$API_PID" ]] && kill -0 "$API_PID" 2>/dev/null; then
        kill "$API_PID" 2>/dev/null || true
    fi
    wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [[ ! -x "$PY" ]]; then
    echo "[error] falta .venv. Creá el entorno e instalá requirements.txt."
    exit 1
fi
if [[ ! -f ".env" ]]; then
    echo "[error] falta .env. Copiá .env.example y completá las claves."
    exit 1
fi

echo "== Feria Sprites =="
echo "API local: http://127.0.0.1:8765"
echo "[modo] compacto 108 frames / 3 hojas por defecto (--full = legacy 180/5)"
echo "[especiales] ESPECIALES_AUTO=${ESPECIALES_AUTO:-0} (1 = procesar carpetas 1/2)"

if command -v adb >/dev/null 2>&1; then
    DEVICE="$(adb devices | awk 'NR > 1 && $2 == "device" {print $1; exit}')"
    if [[ -n "$DEVICE" ]]; then
        echo "[adb] teléfono: $DEVICE"
        adb reverse tcp:8765 tcp:8765 >/dev/null 2>&1 || true
        if [[ -f "$APK" ]]; then
            if ! adb shell pm path com.feria.sprites >/dev/null 2>&1; then
                echo "[adb] instalando app..."
                adb install -r "$APK"
            else
                echo "[adb] app ya instalada; para actualizar: adb install -r $APK"
            fi
        fi
    else
        echo "[adb] sin teléfono conectado."
        echo "      Cuando lo conectes: adb install -r $APK"
    fi
fi

echo ""
"$PY" servidor_api.py &
API_PID=$!
sleep 1
if ! kill -0 "$API_PID" 2>/dev/null; then
    echo "[error] el API no arrancó. ¿Está ocupado el puerto 8765?"
    exit 1
fi

"$PY" generar_sprites.py &
WATCHER_PID=$!

if command -v adb >/dev/null 2>&1; then
    (
        LAST_DEV=""
        while true; do
            DEV="$(adb devices 2>/dev/null | awk 'NR > 1 && $2 == "device" {print $1; exit}')"
            if [[ -n "$DEV" ]]; then
                if ! adb -s "$DEV" reverse --list 2>/dev/null | grep -q "tcp:8765"; then
                    if adb -s "$DEV" reverse tcp:8765 tcp:8765 >/dev/null 2>&1; then
                        echo "[adb] túnel tcp:8765 activo en $DEV"
                    fi
                fi
                LAST_DEV="$DEV"
            elif [[ -n "$LAST_DEV" ]]; then
                echo "[adb] teléfono desconectado; esperando reconexión USB…"
                LAST_DEV=""
            fi
            sleep 2
        done
    ) &
    ADB_WATCHDOG_PID=$!
fi

echo ""
echo "Backend, watcher y auto-reconexión USB activos. Ctrl+C para detener."
echo "Abrí la app y enviá la foto."
wait "$WATCHER_PID"
