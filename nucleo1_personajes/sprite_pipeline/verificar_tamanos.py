#!/usr/bin/env python3
"""Verifica que todos los frames respeten su target de tamaño.

Uso:
    .venv/bin/python verificar_tamanos.py
    .venv/bin/python verificar_tamanos.py --compact-only
    .venv/bin/python verificar_tamanos.py --person estudiante_isabella
    .venv/bin/python verificar_tamanos.py --compact-only --fix

--fix requiere el watcher detenido: llama a reescalar_referencia.py.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import generar_sprites as g
import reescalar_referencia as rr

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"


def people() -> list[Path]:
    return sorted(
        path
        for path in SPRITES_SALIDA.iterdir()
        if path.is_dir()
        and (path / "manifest.json").is_file()
        and (path / "frames").is_dir()
    )


def catalog_for(base: Path) -> g.Catalog:
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    return (
        g.COMPACT_CATALOG
        if manifest.get("catalog") == "compact"
        else g.NORMAL_CATALOG
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", default="")
    parser.add_argument("--compact-only", action="store_true")
    parser.add_argument("--tolerance", type=float, default=12.0)
    parser.add_argument("--fix", action="store_true")
    args = parser.parse_args(argv)

    selected = [
        base
        for base in people()
        if not args.person or base.name == args.person
    ]
    if not selected:
        print("[error] no hay personas para verificar")
        return 2

    failed = 0
    for base in selected:
        catalog = catalog_for(base)
        if args.compact_only and not catalog.compact:
            continue
        violations = rr.verify_frames_dir(
            base / "frames",
            catalog,
            tolerance=args.tolerance,
        )
        if args.fix and violations:
            print(f"[fix] {base.name}: {len(violations)} frame(s); reescalando…")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "reescalar_referencia.py"),
                    "--person",
                    base.name,
                ],
                cwd=ROOT,
            )
            if result.returncode != 0:
                print(f"[error] no se pudo corregir {base.name}")
                failed += 1
                continue
            violations = rr.verify_frames_dir(
                base / "frames",
                catalog,
                tolerance=args.tolerance,
            )
        if violations:
            failed += 1
            print(
                f"[FALLA] {base.name}: {len(violations)} frame(s) "
                f"por debajo del target"
            )
            for item in violations[:8]:
                print(
                    f"    {item['frame']} {item['animation']} "
                    f"actual={item.get('actual')} target={item.get('target')}"
                )
        else:
            print(f"[OK] {base.name}: todos los frames dentro del target")

    if failed:
        print(f"\nResumen: {failed} set(s) con problemas.")
        return 1
    print("\nResumen: todos los sets verificados están dentro del target.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
