#!/usr/bin/env bash
# Procesa UNA carpeta especial completa:
#   1) detiene el watcher (para liberar el lock)
#   2) genera set compacto de 108 frames + preview desde 1/2
#   3) reescala todas las figuras contra la figura 1.1 (sin API)
#   4) corrige el walk de 6 frames con una pose sheet (1 imagen)
#   5) repara y verifica todos los targets de tamaño (sin API)
#   6) vuelve a levantar backend + watcher con ESPECIALES_AUTO=0
#
# Uso:
#   ./procesar_especial.sh fotos_entrada/profesor_XXX
#   ./procesar_especial.sh fotos_entrada/estudiante_XXX --yes
set -euo pipefail

cd "$(dirname "$0")"
PY=".venv/bin/python"
PIDFILE="/tmp/opencode/arrancar_live.pid"
LOG="/tmp/opencode/arrancar_live.log"
FOLDER=""
ASSUME_YES=0

for arg in "$@"; do
    case "$arg" in
        --yes|-y) ASSUME_YES=1 ;;
        -h|--help)
            echo "uso: $0 fotos_entrada/profesor_XXX [--yes]"
            exit 0
            ;;
        *)
            if [[ -n "$FOLDER" ]]; then
                echo "[error] sobra el argumento: $arg" >&2
                exit 2
            fi
            FOLDER="$arg"
            ;;
    esac
done

if [[ -z "$FOLDER" ]]; then
    echo "uso: $0 fotos_entrada/profesor_XXX [--yes]" >&2
    exit 2
fi

FOLDER="$(cd "$(dirname "$FOLDER")" && pwd)/$(basename "$FOLDER")"
if [[ ! -d "$FOLDER" ]]; then
    echo "[error] no existe la carpeta $FOLDER" >&2
    exit 2
fi

PERSON="$("$PY" - "$FOLDER" <<'PY'
import sys
from pathlib import Path
import generar_sprites as g
folder = Path(sys.argv[1]).resolve()
job = g.special_job_for_folder(folder, require_gate=False)
if job is None:
    raise SystemExit(
        "[error] la carpeta debe empezar por profesor_/estudiante_ y tener 1.* y 2.*"
    )
print(job.person)
PY
)"

echo "== Caso especial =="
echo "Carpeta : $FOLDER"
echo "Persona : $PERSON"
echo ""
echo "Esto gastará:"
echo "  - set compacto + preview: ~8-11 imágenes (USD 0.128-0.176)"
echo "  - corrección de caminar: 1 imagen (USD 0.016)"
echo "  - total estimado: USD 0.144-0.192"
echo ""

if [[ "$ASSUME_YES" -ne 1 ]]; then
    read -r -p "¿Continuar? [s/N] " answer
    case "$answer" in
        s|S|si|SI|sí|SÍ) ;;
        *) echo "Cancelado."; exit 1 ;;
    esac
fi

WATCHER_WAS_RUNNING=0
cleanup() {
    if [[ "$WATCHER_WAS_RUNNING" -eq 1 ]]; then
        echo ""
        echo "[watcher] levantando backend + watcher…"
        ESPECIALES_AUTO=0 nohup ./arrancar.sh >"$LOG" 2>&1 &
        echo $! >"$PIDFILE"
    fi
}
trap cleanup EXIT

if [[ -f "$PIDFILE" ]]; then
    pid="$(cat "$PIDFILE" 2>/dev/null || true)"
    if [[ -n "$pid" ]] && ps -o args= -p "$pid" 2>/dev/null | grep -q 'arrancar.sh'; then
        echo "[watcher] deteniendo PID $pid…"
        kill -TERM "$pid" 2>/dev/null || true
        for _ in $(seq 1 30); do
            if ! kill -0 "$pid" 2>/dev/null; then break; fi
            sleep 0.5
        done
        WATCHER_WAS_RUNNING=1
    fi
fi

echo ""
echo "[1/4] Generando set compacto + preview…"
"$PY" generar_sprites.py --photo "$FOLDER"

echo ""
echo "[2/4] Reescalando contra la figura 1.1…"
"$PY" reescalar_referencia.py --person "$PERSON"

echo ""
echo "[3/4] Corrigiendo caminar…"
"$PY" corregir_caminar.py --person "$PERSON"

echo ""
echo "[4/4] Reparando y verificando tamaños…"
"$PY" verificar_tamanos.py --person "$PERSON" --fix

echo ""
echo "[ok] $PERSON listo en sprites_salida/$PERSON"
echo "     preview: sprites_salida/$PERSON/preview.png"
echo "     motor  : sprites_salida/$PERSON/spritesheet_motor.png"
