#!/usr/bin/env python3
"""Publica personajes generados en assets/Fighters/ y actualiza Godot.

Compatible con Windows, Linux y macOS.

Uso:
    python actualizar_personajes.py                 # todos los de sprites_salida/
    python actualizar_personajes.py <personaje>     # solo un personaje
    python actualizar_personajes.py --caminar [id]  # aplica corregir_caminar.py (usa API)
    python actualizar_personajes.py --no-import     # omite reimportar en Godot
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROYECTO = ROOT.parent.parent
SPRITES_SALIDA = ROOT / "sprites_salida"


def _pipeline_python() -> str:
    """Usa el Python del .venv local (Windows o POSIX) si existe."""
    candidates = [
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _find_godot_cmd() -> list[str] | None:
    """Detecta cómo invocar Godot en Windows, Linux o macOS."""
    env_bin = os.environ.get("GODOT_BIN", "").strip()
    if env_bin:
        return [env_bin]

    for name in ("godot", "godot4", "Godot", "Godot_console"):
        found = shutil.which(name)
        if found:
            return [found]

    if os.name == "nt":
        win_roots = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Godot",
            Path(os.environ.get("ProgramFiles", "")) / "Godot",
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Godot",
            Path(os.environ.get("USERPROFILE", "")) / "scoop" / "shims",
        ]
        for folder in win_roots:
            if not folder.is_dir():
                continue
            for exe in sorted(folder.glob("*Godot*.exe"), reverse=True):
                if "console" in exe.name.lower():
                    return [str(exe)]
            for exe in sorted(folder.glob("*Godot*.exe"), reverse=True):
                return [str(exe)]
    else:
        flatpak = shutil.which("flatpak")
        if flatpak:
            probe = subprocess.run(
                [flatpak, "info", "org.godotengine.Godot"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if probe.returncode == 0:
                return [flatpak, "run", "org.godotengine.Godot"]

    return None


def _run(cmd: list[str], label: str) -> int:
    print(label)
    res = subprocess.run(cmd, cwd=ROOT, check=False)
    return res.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("persona", nargs="?", help="ID de un personaje específico")
    parser.add_argument(
        "--caminar",
        action="store_true",
        help="Ejecuta corregir_caminar.py si falta (consume API)",
    )
    parser.add_argument(
        "--no-import",
        action="store_true",
        help="No ejecuta Godot --import al finalizar",
    )
    args = parser.parse_args()

    py = _pipeline_python()

    if args.caminar:
        caminar_script = str(ROOT / "corregir_caminar.py")
        if args.persona:
            rc = _run(
                [py, caminar_script, "--person", args.persona],
                f"[caminar] Corrigiendo caminata de {args.persona}...",
            )
            if rc != 0:
                return rc
        else:
            print("[caminar] Buscando personajes sin correccion_caminar/...")
            if SPRITES_SALIDA.is_dir():
                for entry in sorted(SPRITES_SALIDA.iterdir()):
                    if not entry.is_dir():
                        continue
                    if not (entry / "manifest.json").is_file() or not (entry / "frames").is_dir():
                        continue
                    if not (entry / "correccion_caminar").is_dir():
                        rc = _run(
                            [py, caminar_script, "--person", entry.name],
                            f"  -> {entry.name}",
                        )
                        if rc != 0:
                            return rc

    pack_cmd = [py, str(ROOT / "empaquetar_motor.py")]
    pack_cmd.append(args.persona if args.persona else "--all")
    rc = _run(pack_cmd, "[pack] Publicando en assets/Fighters/...")
    if rc != 0:
        return rc

    if not args.no_import:
        godot_cmd = _find_godot_cmd()
        if godot_cmd is None:
            print(
                "[aviso] No se encontró Godot en PATH (o GODOT_BIN). "
                "Abre el proyecto en el editor o inicia el juego: igual cargará desde disco."
            )
        else:
            rc = _run(
                [*godot_cmd, "--headless", "--path", str(PROYECTO), "--import"],
                "[godot] Actualizando caché de importación...",
            )
            if rc != 0:
                print(
                    f"[aviso] Godot --import terminó con código {rc}; "
                    "el combate cargará los sprites directos desde disco si hace falta."
                )

    print("[ok] Personajes actualizados y listos para la grilla y el combate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
