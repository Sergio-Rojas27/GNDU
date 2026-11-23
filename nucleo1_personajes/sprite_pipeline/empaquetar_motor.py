#!/usr/bin/env python3
"""Empaqueta las animaciones en el orden y con los nombres del motor GNDU.

Salida en sprites_salida/<persona>/:
  - spritesheet_motor.png   26 filas x 7 columnas (celdas de 256x256)
  - motor_config.json       orden, frames, loop, fps y adaptaciones

No llama a ninguna API: reutiliza los frames ya generados. El mapeo se hace
por **ID de animación del manifest** y por índices relativos dentro de cada
animación, no por números de frame absolutos. Así funciona con cualquier
personaje que tenga el layout estándar de 37 animaciones, aunque sus rangos
cambien.

La escala es la misma del empaquetado normal (mediana de pie -> 250 px) y
todos los frames quedan anclados abajo-centro con los pies en y=252.

Uso:
    .venv/bin/python empaquetar_motor.py --person andres_ramirez
    .venv/bin/python empaquetar_motor.py --person cecilia_diaz
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from empaquetar_luchador import (
    BOTTOM_MARGIN,
    CELL,
    render_cell,
    upright_heights,
)

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"

# (nombre del motor, id del manifest, frames relativos, loop, duración en s)
# "all" = todos los frames; "reverse" = todos al revés; lista = índices 0-based.
# El orden de esta lista es el orden canónico del motor.
ENGINE_ANIMATIONS = [
    ("Reposo", "idle", "all", True, 0.6),
    ("Caminar_Adelante", "walk_forward", "all", True, 0.8),
    ("Caminar_Atras", "walk_backward", "all", True, 0.6),
    ("Agachado", "kick_sweep", [0], True, 0.2),
    ("Salto_Subida", "jump_vertical", "all", False, 0.6),
    ("Salto_Adelante", "jump_forward", "all", False, 0.8),
    ("Salto_Atras", "jump_backward", "all", False, 1.0),
    ("Dash_Adelante", "dash", "all", False, 0.25),
    ("Dash_Atras", "dash", "reverse", True, 0.25),
    ("Bloqueo_Alto", "block_standing", [1], True, 0.2),
    ("Bloqueo_Bajo", "block_crouching", [0], True, 0.2),
    ("Agarre", "grab", [1, 0], False, 0.4),
    ("Agarrado", "grabbed", [0, 1], True, 0.4),
    ("Stun", "stun", "all", False, 0.6),
    ("Tumbar", "knockdown", [0, 1], False, 0.4),
    ("Golpear", "punch_neutral", "all", False, 0.8),
    ("Punio_Arriba", "special_3", [1, 2], False, 0.4),
    ("Punio_Abajo", "punch_crouch", [0, 1], False, 0.4),
    ("Punio_Aire", "punch_air", [0, 2], False, 0.2),
    ("Patada", "kick_neutral", [0, 2], False, 0.2),
    ("Patada_Arriba", "kick_high", [0, 1], False, 0.4),
    ("Patada_Abajo", "kick_sweep", [0, 1], False, 0.2),
    ("Patada_Aire", "kick_air", [0, 2], False, 0.4),
    ("Hadoken", "special_1", [0, 1, 2, 3, 4], True, 0.9),
    ("Shoryuken", "special_3", "all", False, 1.0),
    ("Tatsumaki", "special_4", "all", False, 0.9),
]

# Referencia del SpriteFrames actual de scenes/jugador.tscn.
ENGINE_REFERENCE = {
    "Reposo": (3, 5.0, True),
    "Caminar_Adelante": (4, 5.0, True),
    "Caminar_Atras": (3, 5.0, True),
    "Agachado": (1, 5.0, True),
    "Salto_Subida": (3, 5.0, False),
    "Salto_Adelante": (4, 5.0, False),
    "Salto_Atras": (5, 5.0, False),
    "Dash_Adelante": (5, 20.0, False),
    "Dash_Atras": (3, 12.0, True),
    "Bloqueo_Alto": (1, 5.0, True),
    "Bloqueo_Bajo": (1, 5.0, True),
    "Agarre": (2, 5.0, False),
    "Agarrado": (2, 5.0, True),
    "Stun": (3, 5.0, False),
    "Tumbar": (2, 5.0, False),
    "Golpear": (4, 5.0, False),
    "Punio_Arriba": (2, 5.0, False),
    "Punio_Abajo": (2, 5.0, False),
    "Punio_Aire": (1, 5.0, False),
    "Patada": (1, 5.0, False),
    "Patada_Arriba": (2, 5.0, False),
    "Patada_Abajo": (1, 5.0, False),
    "Patada_Aire": (2, 5.0, False),
    "Hadoken": (3, 5.0, True),
    "Shoryuken": (5, 5.0, False),
    "Tatsumaki": (8, 10.0, False),
}

IMPACT_FRAME = {
    "Agarre": 1,
    "Golpear": 1,
    "Punio_Arriba": 1,
    "Punio_Abajo": 1,
    "Punio_Aire": 1,
    "Patada": 1,
    "Patada_Arriba": 1,
    "Patada_Abajo": 1,
    "Patada_Aire": 1,
}

ADAPTATIONS = {
    "Agachado": "primer frame de kick_sweep: crouch profundo neutral, loop de 1 frame.",
    "Dash_Atras": "dash en orden inverso (último frame al primero).",
    "Agarre": "grab: segundo frame (recogida) + primero (brazo extendido).",
    "Tumbar": "knockdown: frames 1-2 (caída + en el suelo); el resto no se usa.",
    "Punio_Arriba": "special_3: frames 2-3 (guardia + puño ascendente).",
    "Punio_Abajo": "punch_crouch: frames 1-2 (rodilla + puño agachado).",
    "Punio_Aire": "punch_air: frames 1 y 3 (salto + puño extendido).",
    "Patada": "kick_neutral: frames 1 y 3 (guardia + patada extendida).",
    "Patada_Abajo": "kick_sweep: frames 1-2 (crouch + barrido).",
    "Patada_Aire": "kick_air: frames 1 y 3 (salto + patada extendida).",
    "Hadoken": "special_1: frames 1-5; el proyectil cae en el frame 3.",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: UP017


def resolve_indices(
    spec: str | list[int],
    frame_count: int,
    engine_name: str,
    source_id: str,
    warnings: list[str],
) -> list[int]:
    """Convierte 'all'/'reverse'/lista en índices válidos dentro de la animación."""
    if spec == "all":
        return list(range(frame_count))
    if spec == "reverse":
        return list(reversed(range(frame_count)))

    requested = list(spec)
    indices = [index for index in requested if 0 <= index < frame_count]
    if not indices:
        indices = [0]
    if indices != requested:
        warnings.append(
            f"{engine_name}: {source_id} tiene {frame_count} frames; "
            f"índices ajustados {requested} -> {indices}"
        )
    return indices


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", required=True)
    parser.add_argument("--height", type=int, default=250)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="carpeta de salida (por defecto sprites_salida/<persona>)",
    )
    args = parser.parse_args()

    if not 1 <= args.height <= 250:
        parser.error("--height debe estar entre 1 y 250 para caber en la celda.")

    base = SPRITES_SALIDA / args.person
    manifest_path = base / "manifest.json"
    frames_dir = base / "frames"
    if not manifest_path.is_file():
        raise SystemExit(f"[error] {args.person}: falta {manifest_path}.")
    if not frames_dir.is_dir():
        raise SystemExit(f"[error] {args.person}: falta {frames_dir}.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    animations_by_id = {
        animation["id"]: animation
        for animation in manifest.get("animations", [])
        if "id" in animation
    }
    required_ids = {source_id for _, source_id, _, _, _ in ENGINE_ANIMATIONS}
    missing = sorted(required_ids - set(animations_by_id))
    if missing:
        raise SystemExit(
            f"[error] {args.person}: faltan animaciones en el manifest: "
            f"{', '.join(missing)}"
        )

    frame_paths = sorted(frames_dir.glob("frame_*.png"))
    if not frame_paths:
        raise SystemExit(f"[error] {args.person}: no hay frames en {frames_dir}.")
    if len(frame_paths) != 180:
        print(f"[aviso] {args.person}: {len(frame_paths)} frames (se esperaban 180).")
    images = {
        int(path.stem.split("_")[1]): Image.open(path).convert("RGBA")
        for path in frame_paths
    }

    heights = upright_heights(list(images.values()))
    if not heights:
        raise SystemExit("[error] no hay poses de pie para fijar la escala.")
    reference_height = float(statistics.median(heights))
    scale = args.height / reference_height
    print(
        f"[escala] mediana de pie: {reference_height:.0f} px -> "
        f"{args.height} px (factor {scale:.6f})"
    )

    warnings: list[str] = []
    resolved: list[dict] = []
    for name, source_id, spec, loop, duration_s in ENGINE_ANIMATIONS:
        source = animations_by_id[source_id]
        indices = resolve_indices(
            spec, int(source["frame_count"]), name, source_id, warnings
        )
        source_frames = [int(source["start_frame"]) + index for index in indices]
        missing_frames = [frame for frame in source_frames if frame not in images]
        if missing_frames:
            raise SystemExit(
                f"[error] {name}: faltan frames {missing_frames} de {source_id}."
            )
        resolved.append(
            {
                "name": name,
                "source_id": source_id,
                "source_indices": indices,
                "source_frames": source_frames,
                "loop": loop,
                "duration_s": duration_s,
            }
        )

    columns = max(len(item["source_frames"]) for item in resolved)
    rows = len(resolved)
    sheet = Image.new("RGBA", (columns * CELL, rows * CELL), (0, 0, 0, 0))
    animations: list[dict] = []

    for row, item in enumerate(resolved):
        name = item["name"]
        engine_count, engine_speed, engine_loop = ENGINE_REFERENCE[name]
        if bool(item["loop"]) != engine_loop:
            warnings.append(
                f"{name}: loop del mapeo={item['loop']}, motor={engine_loop}; "
                "se usa el del motor."
            )
        loop = engine_loop
        fps = round(len(item["source_frames"]) / item["duration_s"], 3)
        frame_entries: list[dict] = []
        for column, source_frame in enumerate(item["source_frames"]):
            cell, meta = render_cell(images[source_frame], scale)
            sheet.alpha_composite(cell, (column * CELL, row * CELL))
            if meta["limited"]:
                warnings.append(
                    f"{name}: frame {source_frame} limitado por {meta['limited']}"
                )
            frame_entries.append(
                {
                    "column": column,
                    "source_frame": source_frame,
                    "cell_rect": meta["cell_rect"],
                    "bottom_y": meta["bottom_y"],
                    "limited": meta["limited"],
                }
            )

        entry = {
            "name": name,
            "row": row,
            "frame_count": len(item["source_frames"]),
            "loop": loop,
            "fps": fps,
            "duration_s": item["duration_s"],
            "engine_frame_count": engine_count,
            "engine_speed": engine_speed,
            "engine_loop": engine_loop,
            "source_animation": item["source_id"],
            "source_indices": item["source_indices"],
            "source_frames": item["source_frames"],
            "frames": frame_entries,
        }
        if name in IMPACT_FRAME:
            impact_index = IMPACT_FRAME[name]
            if impact_index >= len(item["source_frames"]):
                impact_index = len(item["source_frames"]) - 1
                warnings.append(
                    f"{name}: impacto ajustado al último frame "
                    f"({impact_index}) porque la fuente es más corta."
                )
            entry["impact_frame_index"] = impact_index
        if name == "Hadoken":
            entry["projectile_frame_index"] = min(
                2, len(item["source_frames"]) - 1
            )
        if name in ADAPTATIONS:
            entry["adaptation"] = ADAPTATIONS[name]
        animations.append(entry)

    output = args.output or base
    output.mkdir(parents=True, exist_ok=True)
    sheet_path = output / "spritesheet_motor.png"
    config_path = output / "motor_config.json"
    sheet.save(sheet_path, format="PNG", compress_level=6)

    payload = {
        "schema_version": 1,
        "person": args.person,
        "generated_utc": utc_now(),
        "engine": "GNDU / scenes/jugador.tscn",
        "sprite_height_px": args.height,
        "scale_reference": {
            "method": "median_upright_height",
            "reference_height_px": reference_height,
            "scale": round(scale, 6),
        },
        "spritesheet": {
            "file": "spritesheet_motor.png",
            "columns": columns,
            "rows": rows,
            "cell_px": CELL,
            "width": columns * CELL,
            "height": rows * CELL,
            "background": "transparent",
            "bottom_margin_px": BOTTOM_MARGIN,
            "foot_baseline_y": CELL - BOTTOM_MARGIN - 1,
        },
        "pivot": {
            "x": CELL // 2,
            "y": CELL - BOTTOM_MARGIN - 1,
            "note": "pies abajo-centro; usar centered=false y offset (-128,-252) en Godot",
        },
        "animation_order": [name for name, _, _, _, _ in ENGINE_ANIMATIONS],
        "animations": animations,
        "warnings": warnings,
    }
    config_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"[ok] spritesheet_motor: {sheet_path} {sheet.size}")
    print(f"[ok] motor_config: {config_path}")
    print(
        f"[ok] animaciones: {rows}; "
        f"frames: {sum(len(item['source_frames']) for item in resolved)}"
    )
    if warnings:
        print(f"[aviso] {len(warnings)} avisos; ver motor_config.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
