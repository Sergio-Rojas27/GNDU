#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ -x ".venv/bin/python" ]]; then
    PY=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PY="python3"
else
    echo "[error] falta python3 o .venv/bin/python en $(pwd)." >&2
    exit 1
fi

exec "$PY" actualizar_personajes.py "$@"
