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

# (nombre del motor, id del manifest, frames relativos o pasos mixtos, loop, duración en s)
# "all" = todos los frames; "reverse" = todos al revés;
# lista de ints = índices 0-based dentro de source_id;
# lista de (anim_id, index) = mezcla entre animaciones del manifest (funciona en 108 y 180 frames).
# El orden de esta lista es el orden canónico del motor.
ENGINE_ANIMATIONS = [
    ("Reposo", "idle", [0, 1, 2, 4, 5, 4, 2, 1], True, 0.96),
    ("Caminar_Adelante", "walk_forward", "all", True, 0.78),
    ("Caminar_Atras", "walk_backward", [0, 1, 2, 4, 5, 6], True, 0.67),
    ("Agachado", "block_crouching", [0], True, 0.2),
    ("Salto_Subida", "jump_vertical", [0, 1, 2, 3, 4], False, 1.50),
    ("Salto_Adelante", "jump_forward", [0, 1, 2, 3, 4], False, 1.50),
    ("Salto_Atras", "jump_backward", [0, 1, 2, 3, 4], False, 1.50),
    ("Dash_Adelante", "dash", [0, 1, 2, 3], False, 0.22),
    ("Dash_Atras", "jump_backward", [1, 2, 3, 4], False, 0.22),
    ("Bloqueo_Alto", "block_standing", [0], True, 0.2),
    ("Bloqueo_Bajo", "block_crouching", [0], True, 0.2),
    ("Agarre", "grab", [2, 0, 3], False, 0.34),
    ("Agarrado", "grabbed", [0, 1, 2, 1], True, 0.48),
    ("Stun", "stun", [0, 1, 2, 3, 4], False, 0.45),
    ("Tumbar", "knockdown", [3, 2, 0, 1], False, 0.48),
    ("Golpear", "punch_neutral", [0, 1, 2, 3], False, 0.26),
    (
        "Punio_Arriba",
        "mixed",
        [("special_3", 0), ("special_3", 3), ("special_3", 4), ("punch_neutral", 3)],
        False,
        0.34,
    ),
    (
        "Punio_Abajo",
        "mixed",
        [
            ("punch_crouch", 0),
            ("punch_crouch", 1),
            ("block_crouching", 1),
            ("block_crouching", 0),
        ],
        False,
        0.30,
    ),
    ("Punio_Aire", "punch_air", [0, 2, 0], False, 0.30),
    (
        "Patada",
        "mixed",
        [("kick_neutral", 1), ("special_4", 3), ("kick_neutral", 4), ("punch_neutral", 0)],
        False,
        0.30,
    ),
    (
        "Patada_Arriba",
        "mixed",
        [("kick_high", 0), ("kick_high", 2), ("kick_high", 4), ("idle", 0)],
        False,
        0.32,
    ),
    (
        "Patada_Abajo",
        "mixed",
        [("kick_sweep", 0), ("kick_sweep", 2), ("kick_sweep", 0)],
        False,
        0.32,
    ),
    ("Patada_Aire", "kick_air", [0, 2, 0], False, 0.30),
    ("Hadoken", "special_1", [0, 1, 2, 3, 4, 5], False, 0.90),
    ("Shoryuken", "special_3", [0, 1, 2, 3, 4, 5, 6], False, 1.4625),
    ("Tatsumaki", "special_4", [0, 1, 3, 2, 3, 2, 4, 5], False, 0.90),
]

# Referencia de SpriteFrames de scenes/jugador.tscn (actualizada con los loops
# coherentes para Dash_Atras y Hadoken).
ENGINE_REFERENCE = {
    "Reposo": (3, 5.0, True),
    "Caminar_Adelante": (4, 5.0, True),
    "Caminar_Atras": (3, 5.0, True),
    "Agachado": (1, 5.0, True),
    "Salto_Subida": (3, 5.0, False),
    "Salto_Adelante": (4, 5.0, False),
    "Salto_Atras": (5, 5.0, False),
    "Dash_Adelante": (5, 20.0, False),
    "Dash_Atras": (3, 12.0, False),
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
    "Hadoken": (3, 5.0, False),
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
    "Reposo": "idle [0,1,2,4,5,4,2,1]: respiración suave en bucle evitando el salto de pierna de idle[3].",
    "Caminar_Adelante": "si tiene correccion_caminar usa walk_backward(3)+idle_long(7)+walk_forward(1,4,0) sin pose duplicada; si no, walk_forward completo.",
    "Caminar_Atras": "walk_backward [0,1,2,4,5,6] (retroceso defensivo real, saltando F027).",
    "Agachado": "primer frame de block_crouching: crouch compacto.",
    "Salto_Subida": "jump_vertical [0..4] con duración por frame sincronizada al arco aéreo (~1.50s).",
    "Salto_Adelante": "jump_forward [0..4] con duración por frame sincronizada al arco aéreo (~1.50s).",
    "Salto_Atras": "jump_backward [0..4] con duración por frame sincronizada al arco aéreo (~1.50s).",
    "Dash_Atras": "jump_backward [1,2,3,4] sin loop: impulso rápido hacia atrás en lugar de dash invertido.",
    "Bloqueo_Alto": "block_standing[0]: antebrazos cubriendo el rostro.",
    "Agarre": "grab [2,0,3]: entrada compacta -> alcance hacia adelante (hitbox frame 1) -> sujeción amplia.",
    "Agarrado": "grabbed [0,1,2,1]: forcejeo continuo en ping-pong.",
    "Tumbar": "knockdown [3,2,0,1]: rodillas doblándose -> caída de espaldas -> rebote en suelo -> plano.",
    "Golpear": "punch_neutral [0,1,2,3] rápido (0.26s): arranque corto -> impacto con retención -> recogida.",
    "Punio_Arriba": "special_3[0] (carga agachada) -> special_3[3] (uppercut) -> special_3[4] (bajada) -> punch_neutral[3].",
    "Punio_Abajo": "punch_crouch[0] -> punch_crouch[1] -> block_crouching[1] (transición intermedia) -> block_crouching[0].",
    "Punio_Aire": "punch_air [0,1,0] (compact) / [0,2,0] (full): preparación -> puño aéreo -> recogida.",
    "Patada": "cámara kick_neutral -> patada extendida special_4[3] -> cámara -> guardia.",
    "Patada_Arriba": "kick_high cámara -> patada alta -> cámara -> idle[0].",
    "Patada_Abajo": "kick_sweep crouch -> barrida -> crouch.",
    "Patada_Aire": "kick_air preparación -> patada aérea -> recogida.",
    "Hadoken": "special_1 [0..5] sin loop (0.90s); el proyectil sale en el frame 2.",
    "Shoryuken": "special_3 [0..6] con retención aérea en el ápice (~1.46s).",
    "Tatsumaki": "special_4 [0,1,3,2,3,2,4,5]: doble patada giratoria con remate y aterrizaje.",
}

# Duraciones relativas por frame en SpriteFrames (1.0 = duración estándar a `fps`).
# Afinan anticipación, impacto/ápice y recuperación manteniendo la duración total.
FRAME_DURATIONS = {
    "Salto_Subida": [0.35, 1.3, 4.2, 4.6, 1.55],
    "Salto_Adelante": [0.35, 1.4, 4.0, 4.7, 1.55],
    "Salto_Atras": [0.35, 1.4, 4.0, 4.7, 1.55],
    "Dash_Adelante": [0.6, 1.1, 1.3, 1.0],
    "Dash_Atras": [0.6, 1.1, 1.3, 1.0],
    "Golpear": [0.7, 1.1, 1.1, 0.9],
    "Punio_Arriba": [0.8, 1.2, 0.9, 0.8],
    "Punio_Abajo": [0.8, 1.2, 0.8, 0.8],
    "Patada": [0.8, 1.3, 0.9, 0.8],
    "Patada_Arriba": [0.8, 1.3, 0.9, 0.8],
    "Patada_Abajo": [0.8, 1.4, 0.9],
    "Hadoken": [0.8, 1.0, 1.4, 1.6, 1.2, 1.2],
    "Shoryuken": [0.5, 1.0, 1.2, 2.5, 2.8, 2.5, 1.2],
    "Tatsumaki": [0.6, 0.8, 1.1, 0.9, 1.1, 0.9, 1.0, 0.8],
}

# Escala adicional por frame dentro de una animación (por defecto 1.0).
FRAME_SCALE_OVERRIDES: dict[tuple[str, int], float] = {}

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

# Ajustes para el catálogo compacto (108 frames / 24 animaciones), donde
# kick_neutral, kick_high, kick_sweep, punch_air y kick_air tienen 2-3 frames.
COMPACT_SPEC_OVERRIDES = {
    "Punio_Aire": ("punch_air", [0, 1, 0]),
    "Patada": (
        "mixed",
        [("kick_neutral", 2), ("special_4", 3), ("kick_neutral", 2), ("punch_neutral", 0)],
    ),
    "Patada_Arriba": (
        "mixed",
        [("kick_high", 0), ("kick_high", 1), ("kick_high", 0), ("idle", 0)],
    ),
    "Patada_Abajo": (
        "mixed",
        [("kick_sweep", 0), ("kick_sweep", 1), ("kick_sweep", 0)],
    ),
    "Patada_Aire": ("kick_air", [0, 1, 0]),
}

WALK_CORRECTION_SPEC = [
    ("walk_backward", 3),
    ("idle_long", 7),
    ("walk_forward", 1),
    ("walk_forward", 4),
    ("walk_forward", 0),
]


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
        for frame in animation["frames"]:
            atlas_id = atlas_ids[cursor]
            cursor += 1
            duration = frame.get("duration", 1.0)
            frame_blocks.append(
                "{\n"
                f'"duration": {duration},\n'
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


def _resolve_mixed_frames(
    spec: list,
    animations_by_id: dict[str, dict],
    engine_name: str,
    warnings: list[str],
) -> tuple[list[int], list[dict]]:
    """Resuelve una lista mixta de (anim_id, index) o frames absolutos."""
    source_frames: list[int] = []
    source_parts: list[dict] = []
    for item in spec:
        if isinstance(item, tuple):
            anim_id, req_index = item
            anim = animations_by_id[anim_id]
            count = int(anim["frame_count"])
            index = req_index if 0 <= req_index < count else max(0, min(req_index, count - 1))
            if index != req_index:
                warnings.append(
                    f"{engine_name}: {anim_id} tiene {count} frames; "
                    f"índice {req_index} -> {index}"
                )
            frame = int(anim["start_frame"]) + index
            source_frames.append(frame)
            source_parts.append(
                {"animation": anim_id, "index": index, "frame": frame}
            )
        else:
            frame = int(item)
            source_frames.append(frame)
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
    return source_frames, source_parts


def _copy_if_changed(src: Path, dst: Path) -> None:
    if dst.exists() and src.stat().st_size == dst.stat().st_size:
        if src.read_bytes() == dst.read_bytes():
            return
    shutil.copy2(src, dst)


def _write_if_changed(dst: Path, text: str) -> None:
    if dst.exists() and dst.read_text(encoding="utf-8") == text:
        return
    dst.write_text(text, encoding="utf-8")


def publicar(config: dict, sheet_path: Path, persona: str) -> tuple[Path, Path]:
    """Copia la lámina y genera el SpriteFrames.tres dentro del proyecto Godot."""
    assets_dir = ASSETS_FIGHTERS / persona
    assets_dir.mkdir(parents=True, exist_ok=True)
    dest_sheet = assets_dir / "spritesheet.png"
    _copy_if_changed(sheet_path, dest_sheet)
    sheet_res = f"res://assets/Fighters/{persona}/spritesheet.png"
    tres_path = assets_dir / "spriteframes.tres"
    _write_if_changed(tres_path, generar_tres(config, sheet_res))
    _write_if_changed(
        assets_dir / "motor_config.json",
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
    )
    base = SPRITES_SALIDA / persona
    for name in ("preview.png", "portrait.png"):
        source = base / name
        if source.exists():
            _copy_if_changed(source, assets_dir / name)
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
    for _, source_id, spec, _, _ in ENGINE_ANIMATIONS:
        if source_id == "mixed":
            for part in spec:
                if isinstance(part, tuple):
                    required_ids.add(part[0])
    has_walk_correction = (base / "correccion_caminar" / "applied.json").is_file()
    if has_walk_correction:
        for anim_id, _ in WALK_CORRECTION_SPEC:
            required_ids.add(anim_id)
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
        if name == "Caminar_Adelante" and has_walk_correction:
            source_id = "mixed"
            spec = WALK_CORRECTION_SPEC
            duration_s = 0.55
        elif compact and name in COMPACT_SPEC_OVERRIDES:
            source_id, spec = COMPACT_SPEC_OVERRIDES[name]
        source_parts: list[dict] = []
        if source_id == "mixed":
            source_frames, source_parts = _resolve_mixed_frames(
                spec, animations_by_id, name, warnings
            )
            source_indices = []
            source_animation = "mixed"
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
        loop = bool(item["loop"])
        if loop != engine_loop:
            warnings.append(
                f"{name}: loop del mapeo={loop}, referencia={engine_loop}."
            )
        raw_durations = FRAME_DURATIONS.get(name)
        frame_count = len(item["source_frames"])
        if raw_durations and len(raw_durations) == frame_count:
            durations = [float(d) for d in raw_durations]
        else:
            durations = [1.0] * frame_count
        fps = round(sum(durations) / item["duration_s"], 3)
        scale_factor = SCALE_OVERRIDES.get(name, 1.0)
        frame_entries: list[dict] = []
        for column, source_frame in enumerate(item["source_frames"]):
            frame_scale = scale_factor * FRAME_SCALE_OVERRIDES.get(
                (name, column), 1.0
            )
            cell, meta = render_cell(images[source_frame], scale * frame_scale)
            sheet.alpha_composite(cell, (column * CELL, row * CELL))
            if meta["limited"]:
                warnings.append(
                    f"{name}: frame {source_frame} limitado por {meta['limited']}"
                )
            frame_entries.append(
                {
                    "column": column,
                    "source_frame": source_frame,
                    "duration": durations[column],
                    "scale_factor": round(frame_scale, 3),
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
