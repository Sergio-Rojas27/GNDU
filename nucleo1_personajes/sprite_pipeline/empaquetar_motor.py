#!/usr/bin/env python3
"""Empaqueta las animaciones en el orden y con los nombres del motor GNDU.

Uso normal (una persona):

    .venv/bin/python empaquetar_motor.py andres_ramirez

Uso por lote:

    .venv/bin/python empaquetar_motor.py --all

Por cada persona genera:

  - sprites_salida/<persona>/spritesheet_motor.png
  - sprites_salida/<persona>/motor_config.json
  - assets/Fighters/<persona>/spritesheet.png
  - assets/Fighters/<persona>/spriteframes.tres

El mapeo se hace por ID de animación del manifest y por índices relativos, no
por números de frame absolutos. Funciona con cualquier set estándar de 180
frames y 37 animaciones. No llama a ninguna API y no necesita flags extra.
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from empaquetar_luchador import (
    BOTTOM_MARGIN,
    CELL,
    render_cell,
    trim_alpha,
    upright_heights,
)

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"
PROYECTO = ROOT.parent.parent
ASSETS_FIGHTERS = PROYECTO / "assets" / "Fighters"
ALTURA_ESTANDAR = 250

# (nombre del motor, id del manifest, frames relativos, loop, duración en s)
# "all" = todos los frames; "reverse" = todos al revés; lista = índices 0-based.
# El orden de esta lista es el orden canónico del motor.
ENGINE_ANIMATIONS = [
    ("Reposo", "idle", "all", True, 0.6),
    ("Caminar_Adelante", "mixed", [7, 14, 18, 21, 17, 27], True, 0.8),
    ("Caminar_Atras", "mixed", [27, 17, 21, 18, 14, 7], True, 0.8),
    ("Agachado", "block_crouching", [0], True, 0.2),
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
    "Caminar_Adelante": "mezcla: idle_long F007,F014 + walk_forward F017,F018,F021 + walk_backward F027; orden 7,14,18,21,17,27.",
    "Caminar_Atras": "misma mezcla en orden inverso: 27,17,21,18,14,7.",
    "Agachado": "primer frame de block_crouching: crouch compacto + escala 0.80; antes usaba kick_sweep, que era un kneel muy abierto.",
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

# Los frames ya llegan con la altura correcta desde generar_sprites.py
# (agachado 166 px, de pie 226 px, horizontal 220 px), así que el pack del
# motor no reescala por animación.
SCALE_OVERRIDES = {
    "Agachado": 1.0,
    "Punio_Abajo": 1.0,
    "Bloqueo_Bajo": 1.0,
    "Agarrado": 1.0,
    "Tumbar": 1.0,
    "Patada_Abajo": 1.0,
}

# El catálogo compacto recorta punch_air/kick_air a 2 frames. Los índices del
# motor [0,2] se salían de rango y perdían el segundo frame; en compacto se
# usan los dos frames disponibles.
COMPACT_SPEC_OVERRIDES = {
    "Punio_Aire": [0, 1],
    "Patada_Aire": [0, 1],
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


def generar_tres(config: dict, sheet_res_path: str) -> str:
    """Genera el texto de un SpriteFrames.tres para Godot 4."""
    cell = config["spritesheet"]["cell_px"]
    animations = config["animations"]
    total_frames = sum(animation["frame_count"] for animation in animations)
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={total_frames + 2} format=3]',
        "",
        f'[ext_resource type="Texture2D" path="{sheet_res_path}" id="1_sheet"]',
        "",
    ]

    atlas_ids: list[str] = []
    for animation in animations:
        for frame in animation["frames"]:
            atlas_id = f"AtlasTexture_{len(atlas_ids):04d}"
            atlas_ids.append(atlas_id)
            x = frame["column"] * cell
            y = animation["row"] * cell
            lines.extend(
                [
                    f'[sub_resource type="AtlasTexture" id="{atlas_id}"]',
                    'atlas = ExtResource("1_sheet")',
                    f"region = Rect2({x}, {y}, {cell}, {cell})",
                    "",
                ]
            )

    lines.append("[resource]")
    blocks: list[str] = []
    cursor = 0
    for animation in animations:
        name = animation["name"]
        frame_blocks: list[str] = []
        for _ in range(animation["frame_count"]):
            atlas_id = atlas_ids[cursor]
            cursor += 1
            frame_blocks.append(
                "{\n"
                '"duration": 1.0,\n'
                f'"texture": SubResource("{atlas_id}")\n'
                "}"
            )
        loop = "true" if animation["loop"] else "false"
        blocks.append(
            "{\n"
            f'"frames": [{", ".join(frame_blocks)}],\n'
            f'"loop": {loop},\n'
            f'"name": &"{name}",\n'
            f'"speed": {animation["fps"]}\n'
            "}"
        )
    lines.append(f"animations = [{', '.join(blocks)}]")
    return "\n".join(lines) + "\n"


def publicar(config: dict, sheet_path: Path, persona: str) -> tuple[Path, Path]:
    """Copia la lámina y genera el SpriteFrames.tres dentro del proyecto Godot."""
    assets_dir = ASSETS_FIGHTERS / persona
    assets_dir.mkdir(parents=True, exist_ok=True)
    dest_sheet = assets_dir / "spritesheet.png"
    shutil.copy2(sheet_path, dest_sheet)
    sheet_res = f"res://assets/Fighters/{persona}/spritesheet.png"
    tres_path = assets_dir / "spriteframes.tres"
    tres_path.write_text(generar_tres(config, sheet_res), encoding="utf-8")
    base = SPRITES_SALIDA / persona
    for name in ("preview.png", "portrait.png"):
        source = base / name
        if source.exists():
            shutil.copy2(source, assets_dir / name)
    return dest_sheet, tres_path


def empaquetar(
    persona: str,
    *,
    altura: int = ALTURA_ESTANDAR,
    publicar_assets: bool = True,
) -> dict:
    """Genera la lámina, el config y, si corresponde, los assets de Godot."""
    if not 1 <= altura <= 250:
        raise SystemExit("[error] la altura debe estar entre 1 y 250.")

    base = SPRITES_SALIDA / persona
    manifest_path = base / "manifest.json"
    frames_dir = base / "frames"
    if not manifest_path.is_file():
        raise SystemExit(f"[error] {persona}: falta {manifest_path}.")
    if not frames_dir.is_dir():
        raise SystemExit(f"[error] {persona}: falta {frames_dir}.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    compact = manifest.get("catalog") == "compact"
    animations_by_id = {
        animation["id"]: animation
        for animation in manifest.get("animations", [])
        if "id" in animation
    }
    required_ids = {
        source_id
        for _, source_id, _, _, _ in ENGINE_ANIMATIONS
        if source_id != "mixed"
    }
    missing = sorted(required_ids - set(animations_by_id))
    if missing:
        raise SystemExit(
            f"[error] {persona}: faltan animaciones en el manifest: "
            f"{', '.join(missing)}"
        )

    frame_paths = sorted(frames_dir.glob("frame_*.png"))
    if not frame_paths:
        raise SystemExit(f"[error] {persona}: no hay frames en {frames_dir}.")
    expected_frames = int(manifest.get("frame_count") or 180)
    if len(frame_paths) != expected_frames:
        print(
            f"[aviso] {persona}: {len(frame_paths)} frames "
            f"(el manifest declara {expected_frames})."
        )
    images = {
        int(path.stem.split("_")[1]): Image.open(path).convert("RGBA")
        for path in frame_paths
    }

    heights = upright_heights(list(images.values()))
    if not heights:
        raise SystemExit("[error] no hay poses de pie para fijar la escala.")
    reference_height = float(statistics.median(heights))
    max_dim = max(
        max(trim_alpha(image).width, trim_alpha(image).height)
        for image in images.values()
    )
    safe_height = max(
        1, min(altura, int(250 * reference_height / max_dim))
    )
    if safe_height != altura:
        print(
            f"[ajuste] {persona}: altura {altura} -> {safe_height} px para "
            f"que ningún frame se recorte (máximo {max_dim} px)."
        )
    scale = safe_height / reference_height
    print(
        f"[escala] {persona}: mediana de pie {reference_height:.0f} px -> "
        f"{safe_height} px (factor {scale:.6f})"
    )

    warnings: list[str] = []
    resolved: list[dict] = []
    for name, source_id, spec, loop, duration_s in ENGINE_ANIMATIONS:
        if compact and name in COMPACT_SPEC_OVERRIDES:
            spec = COMPACT_SPEC_OVERRIDES[name]
        source_parts: list[dict] = []
        if source_id == "mixed":
            source_frames = [int(frame) for frame in spec]
            source_indices = []
            source_animation = "mixed"
            for frame in source_frames:
                for anim_id, anim in animations_by_id.items():
                    start = int(anim["start_frame"])
                    if start <= frame < start + int(anim["frame_count"]):
                        source_parts.append(
                            {
                                "animation": anim_id,
                                "index": frame - start,
                                "frame": frame,
                            }
                        )
                        break
        else:
            source = animations_by_id[source_id]
            source_indices = resolve_indices(
                spec, int(source["frame_count"]), name, source_id, warnings
            )
            source_frames = [
                int(source["start_frame"]) + index for index in source_indices
            ]
            source_animation = source_id
        missing_frames = [frame for frame in source_frames if frame not in images]
        if missing_frames:
            raise SystemExit(
                f"[error] {name}: faltan frames {missing_frames} de {source_id}."
            )
        resolved.append(
            {
                "name": name,
                "source_id": source_animation,
                "source_indices": source_indices,
                "source_frames": source_frames,
                "source_parts": source_parts,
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
        scale_factor = SCALE_OVERRIDES.get(name, 1.0)
        frame_entries: list[dict] = []
        for column, source_frame in enumerate(item["source_frames"]):
            cell, meta = render_cell(images[source_frame], scale * scale_factor)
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
            "scale_factor": scale_factor,
            "source_animation": item["source_id"],
            "source_indices": item["source_indices"],
            "source_frames": item["source_frames"],
            "source_parts": item["source_parts"],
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

    base.mkdir(parents=True, exist_ok=True)
    sheet_path = base / "spritesheet_motor.png"
    config_path = base / "motor_config.json"
    sheet.save(sheet_path, format="PNG", compress_level=6)

    payload = {
        "schema_version": 1,
        "person": persona,
        "generated_utc": utc_now(),
        "engine": "GNDU / scenes/jugador.tscn",
        "sprite_height_px": safe_height,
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
    if publicar_assets:
        payload["published"] = {
            "spritesheet": f"res://assets/Fighters/{persona}/spritesheet.png",
            "spriteframes": f"res://assets/Fighters/{persona}/spriteframes.tres",
        }
    config_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    dest_sheet = None
    tres_path = None
    if publicar_assets:
        dest_sheet, tres_path = publicar(payload, sheet_path, persona)

    total_frames = sum(len(item["source_frames"]) for item in resolved)
    print(
        f"[ok] {persona}: {rows} animaciones, {total_frames} frames, "
        f"{sheet.size[0]}x{sheet.size[1]}"
    )
    if warnings:
        print(f"[aviso] {persona}: {len(warnings)} avisos; ver {config_path}")

    return {
        "person": persona,
        "animations": rows,
        "frames": total_frames,
        "sheet": str(sheet_path),
        "config": str(config_path),
        "assets_sheet": str(dest_sheet) if dest_sheet else None,
        "tres": str(tres_path) if tres_path else None,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("persona", nargs="?", help="ID de la persona")
    parser.add_argument(
        "--all",
        action="store_true",
        help="empaqueta todas las personas publicadas",
    )
    args = parser.parse_args()

    if args.all and args.persona:
        parser.error("usa una persona o --all, no ambos.")
    if not args.all and not args.persona:
        parser.error("indica una persona o usa --all.")

    if args.all:
        personas = sorted(
            path.name
            for path in SPRITES_SALIDA.iterdir()
            if (path / "manifest.json").is_file()
            and (path / "frames").is_dir()
        )
        if not personas:
            parser.error("no hay personas publicadas en sprites_salida/.")
    else:
        personas = [args.persona]

    errors: list[str] = []
    for persona in personas:
        try:
            result = empaquetar(persona)
            print(f"     sheet: {result['sheet']}")
            if result["tres"]:
                print(f"     tres:  {result['tres']}")
        except SystemExit as exc:
            print(str(exc))
            errors.append(persona)

    if errors:
        print(f"[error] fallaron: {', '.join(errors)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
