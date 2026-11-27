#!/usr/bin/env python3
"""Empaqueta un luchador desde las hojas 6x6 ya generadas.

El manifest decide el tamaño: set normal (5 hojas/180 frames) o compacto
(3 hojas/108 frames). Salida por defecto en sprites_salida/<persona>/:
  - portrait.png      256x256 RGBA, busto desde la celda 1,1 de hoja_01
  - preview.png       256x256 RGBA, pose de presentación
  - spritesheet.png   layout A: 6 columnas x (6 filas por hoja x hojas)
  - pack.json         metadatos de escala, layout y fuentes

Preview: por defecto la celda (3,3) de hoja_02, que corresponde al frame 51
y a la pose extendida de punch_neutral. La celda se elige en .env:

    PREVIEW_SHEET=2
    PREVIEW_CELL=3,3        # fila,columna (también acepta 3.3 o 3x3)

También se puede elegir por animación + índice, que sobrevive a reordenar
las hojas (necesario para el set compacto):

    PREVIEW_ANIMATION=special_1
    PREVIEW_INDEX=2         # índice 0-based dentro de la animación

Así todos los luchadores pueden usar el mismo encuadre salvo que se cambie
explícitamente la configuración; el pack.json registra la celda usada.

La escala se fija UNA vez por personaje: la mediana de altura de las poses de
pie se lleva a la altura solicitada (250 px por defecto), ajustada
automáticamente si el frame más grande no entra en la celda de 256 px. Las
poses agachadas/horizontales conservan su proporción y se anclan abajo-centro.
El fondo de la hoja es transparente.

Uso:
    .venv/bin/python empaquetar_luchador.py --person andres_ramirez
    .venv/bin/python empaquetar_luchador.py --person andres_ramirez --portrait full
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from PIL import Image

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"

load_dotenv(ROOT / ".env")

CELL = 256
COLS = 6
ROWS_PER_SHEET = 6
SHEET_COUNT = 5
TOTAL_FRAMES = COLS * ROWS_PER_SHEET * SHEET_COUNT
SHEET_ROWS = ROWS_PER_SHEET * SHEET_COUNT
BOTTOM_MARGIN = 3
ALPHA_THRESHOLD = 96
PORTRAIT_SIZE = 256
PORTRAIT_MARGIN = 8
PORTRAIT_BUST_FRACTION = 0.42


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise SystemExit(
            f"[error] {name} debe ser un entero; recibido {raw!r}."
        ) from None
    if not minimum <= value <= maximum:
        raise SystemExit(
            f"[error] {name} debe estar entre {minimum} y {maximum}; "
            f"recibido {value}."
        )
    return value


def _env_cell(name: str, default: tuple[int, int]) -> tuple[int, int]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    parts = [part for part in re.split(r"[\s,.;xX×]+", raw) if part]
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise SystemExit(
            f"[error] {name} debe ser fila,columna (ej. 3,3); recibido {raw!r}."
        )
    row, column = (int(part) for part in parts)
    if not 1 <= row <= ROWS_PER_SHEET or not 1 <= column <= COLS:
        raise SystemExit(
            f"[error] {name}={raw!r} fuera de rango: fila 1-{ROWS_PER_SHEET}, "
            f"columna 1-{COLS}."
        )
    return row, column


# Preview configurable en .env; por defecto celda (3,3) de hoja_02 → frame 51.
PREVIEW_SHEET = _env_int("PREVIEW_SHEET", 2, 1, SHEET_COUNT)
PREVIEW_ROW, PREVIEW_COLUMN = _env_cell("PREVIEW_CELL", (3, 3))
PREVIEW_FRAME = (
    (PREVIEW_SHEET - 1) * COLS * ROWS_PER_SHEET
    + (PREVIEW_ROW - 1) * COLS
    + PREVIEW_COLUMN
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: UP017


def trim_alpha(image: Image.Image) -> Image.Image:
    alpha = image.getchannel("A")
    mask = alpha.point(lambda value: 255 if value >= ALPHA_THRESHOLD else 0)
    bbox = mask.getbbox()
    if bbox is None:
        raise ValueError("frame sin contenido alfa")
    return image.crop(bbox)


def upright_heights(frames: list[Image.Image]) -> list[int]:
    heights: list[int] = []
    for frame in frames:
        bbox = frame.getchannel("A").point(
            lambda value: 255 if value >= ALPHA_THRESHOLD else 0
        ).getbbox()
        if bbox is None:
            continue
        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]
        if width <= height * 1.25:
            heights.append(height)
    return heights


def render_cell(frame: Image.Image, scale: float) -> tuple[Image.Image, dict]:
    trimmed = trim_alpha(frame)
    width = max(1, round(trimmed.width * scale))
    height = max(1, round(trimmed.height * scale))
    limited = ""
    if width > 250:
        factor = 250.0 / width
        width = 250
        height = max(1, round(height * factor))
        limited = "ancho"
    if height > 250:
        factor = 250.0 / height
        height = 250
        width = max(1, round(width * factor))
        limited = "alto"
    resized = trimmed.resize((width, height), Image.Resampling.NEAREST)
    alpha = np.asarray(resized.getchannel("A"), dtype=np.uint8).copy()
    solid = alpha >= ALPHA_THRESHOLD
    alpha[~solid] = 0
    alpha[solid] = 255
    resized.putalpha(Image.fromarray(alpha, "L"))
    canvas = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    x = (CELL - width) // 2
    y = CELL - BOTTOM_MARGIN - height
    if y < 0:
        y = 0
        limited = "alto"
    canvas.alpha_composite(resized, (x, y))
    return canvas, {
        "source_size": [trimmed.width, trimmed.height],
        "cell_rect": [x, y, width, height],
        "bottom_y": y + height - 1,
        "limited": limited,
    }


def make_portrait(frame: Image.Image, mode: str) -> Image.Image:
    source = trim_alpha(frame)
    if mode == "bust":
        crop_height = max(1, round(source.height * PORTRAIT_BUST_FRACTION))
        source = source.crop((0, 0, source.width, crop_height))
    max_side = PORTRAIT_SIZE - PORTRAIT_MARGIN * 2
    scale = min(max_side / source.width, max_side / source.height)
    width = max(1, round(source.width * scale))
    height = max(1, round(source.height * scale))
    source = source.resize((width, height), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (PORTRAIT_SIZE, PORTRAIT_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(
        source,
        ((PORTRAIT_SIZE - width) // 2, (PORTRAIT_SIZE - height) // 2),
    )
    return canvas


def pose_for_frame(base: Path, frame_number: int) -> dict:
    """Devuelve la animación del manifest que contiene ese frame."""
    manifest_path = base / "manifest.json"
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for animation in manifest.get("animations", []):
        if animation.get("start_frame", 0) <= frame_number <= animation.get(
            "end_frame", 0
        ):
            return {
                "id": animation.get("id", ""),
                "label": animation.get("label", ""),
            }
    return {}


def resolve_preview(
    base: Path,
    default_frame: int,
    total_frames: int,
) -> tuple[int, dict, str]:
    """Resuelve el frame de preview por animación+índice o por hoja/celda."""
    animation_id = os.environ.get("PREVIEW_ANIMATION", "").strip()
    if not animation_id:
        return (
            default_frame,
            pose_for_frame(base, default_frame),
            "PREVIEW_SHEET / PREVIEW_CELL (.env)",
        )
    index = _env_int("PREVIEW_INDEX", 0, 0, total_frames - 1)
    manifest_path = base / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(
            f"[error] falta {manifest_path} para resolver el preview especial."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    animation = next(
        (a for a in manifest.get("animations", []) if a.get("id") == animation_id),
        None,
    )
    if animation is None:
        raise SystemExit(
            f"[error] preview: no existe la animación {animation_id!r} en el manifest."
        )
    count = int(animation.get("frame_count", 0))
    if not 0 <= index < count:
        raise SystemExit(
            f"[error] preview: índice {index} fuera de rango para "
            f"{animation_id} (0..{count - 1})."
        )
    frame = int(animation.get("start_frame", 1)) + index
    pose = {"id": animation_id, "label": animation.get("label", "")}
    return frame, pose, "PREVIEW_ANIMATION / PREVIEW_INDEX (.env)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", required=True)
    parser.add_argument("--height", type=int, default=250)
    parser.add_argument("--cell", type=int, default=CELL)
    parser.add_argument(
        "--portrait",
        choices=("bust", "full"),
        default="bust",
        help="busto (por defecto) o cuerpo completo",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="carpeta de salida (por defecto sprites_salida/<persona>)",
    )
    args = parser.parse_args()

    if args.cell != CELL:
        parser.error("Este empaquetador usa celdas de 256 px (layout A).")
    if not 1 <= args.height <= 250:
        parser.error("--height debe estar entre 1 y 250 para caber en la celda.")

    base = SPRITES_SALIDA / args.person
    frames_dir = base / "frames"
    manifest_path = base / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"[error] {args.person}: falta {manifest_path}.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    total_frames = int(manifest.get("frame_count") or TOTAL_FRAMES)
    sheet_grid = manifest.get("sheet_grid") or {}
    rows_per_sheet = int(sheet_grid.get("rows") or ROWS_PER_SHEET)
    sheet_count = int(sheet_grid.get("sheet_count") or SHEET_COUNT)
    sheet_rows = rows_per_sheet * sheet_count
    legacy_to_compact = manifest.get("legacy_to_compact") or {}

    frames = sorted(frames_dir.glob("frame_*.png"))
    if len(frames) != total_frames:
        raise SystemExit(
            f"[error] {args.person}: hay {len(frames)} frames; "
            f"se esperan {total_frames}."
        )

    # La celda de preview por defecto es la misma pose que el set normal
    # (punch_neutral extendido). En un manifest compacto se traduce del frame
    # legacy al frame compacto equivalente.
    default_preview_frame = PREVIEW_FRAME
    if legacy_to_compact:
        mapped = legacy_to_compact.get(str(PREVIEW_FRAME))
        if mapped is None:
            raise SystemExit(
                f"[error] preview por defecto F{PREVIEW_FRAME:03d} no existe "
                "en el set compacto; configurá PREVIEW_ANIMATION/PREVIEW_INDEX."
            )
        default_preview_frame = int(mapped)
    if not 1 <= default_preview_frame <= total_frames:
        raise SystemExit(
            f"[error] preview F{default_preview_frame:03d} fuera del set "
            f"de {total_frames} frames."
        )

    preview_frame, preview_pose, preview_configured_by = resolve_preview(
        base, default_preview_frame, total_frames
    )
    preview_animation = os.environ.get("PREVIEW_ANIMATION", "").strip()
    preview_index = (
        _env_int("PREVIEW_INDEX", 0, 0, total_frames - 1)
        if preview_animation
        else None
    )

    images = [Image.open(path).convert("RGBA") for path in frames]
    heights = upright_heights(images)
    if not heights:
        raise SystemExit("[error] no hay poses de pie para fijar la escala.")
    reference_height = float(statistics.median(heights))
    max_dim = max(
        max(trim_alpha(image).width, trim_alpha(image).height)
        for image in images
    )
    safe_height = max(
        1, min(args.height, int(250 * reference_height / max_dim))
    )
    if safe_height != args.height:
        print(
            f"[ajuste] altura {args.height} → {safe_height} px para que "
            f"ningún frame se recorte (máximo {max_dim} px)."
        )
    scale = safe_height / reference_height
    print(
        f"[escala] mediana de pie: {reference_height:.0f} px → "
        f"{safe_height} px (factor {scale:.6f})"
    )

    sheet = Image.new(
        "RGBA",
        (COLS * CELL, sheet_rows * CELL),
        (0, 0, 0, 0),
    )
    frame_meta: list[dict] = []
    warnings: list[str] = []
    for index, image in enumerate(images):
        cell, meta = render_cell(image, scale)
        column = index % COLS
        row = index // COLS
        sheet.alpha_composite(cell, (column * CELL, row * CELL))
        meta.update({"frame": index + 1, "column": column, "row": row})
        if meta["limited"]:
            warnings.append(f"frame {index + 1}: limitado a 250 px por {meta['limited']}")
        frame_meta.append(meta)

    portrait = make_portrait(images[0], args.portrait)
    if portrait.getchannel("A").getbbox() is None:
        raise SystemExit("[error] el portrait salió vacío.")

    preview, preview_meta = render_cell(images[preview_frame - 1], scale)
    if preview.getchannel("A").getbbox() is None:
        raise SystemExit("[error] el preview salió vacío.")
    if preview_meta["limited"]:
        warnings.append(
            f"preview: limitado a 250 px por {preview_meta['limited']}"
        )

    output = args.output or base
    output.mkdir(parents=True, exist_ok=True)
    portrait_path = output / "portrait.png"
    preview_path = output / "preview.png"
    sheet_path = output / "spritesheet.png"
    pack_path = output / "pack.json"
    portrait.save(portrait_path, format="PNG", compress_level=6)
    preview.save(preview_path, format="PNG", compress_level=6)
    sheet.save(sheet_path, format="PNG", compress_level=6)

    preview_sheet = (preview_frame - 1) // (COLS * ROWS_PER_SHEET) + 1
    preview_row = (
        (preview_frame - 1) % (COLS * ROWS_PER_SHEET)
    ) // COLS + 1
    preview_column = (preview_frame - 1) % COLS + 1

    payload = {
        "schema_version": 1,
        "person": args.person,
        "generated_utc": utc_now(),
        "sprite_height_px": safe_height,
        "scale_reference": {
            "method": "median_upright_height",
            "reference_height_px": reference_height,
            "scale": round(scale, 6),
        },
        "spritesheet": {
            "file": "spritesheet.png",
            "layout": "A",
            "columns": COLS,
            "rows": sheet_rows,
            "cell_px": CELL,
            "width": COLS * CELL,
            "height": sheet_rows * CELL,
            "frame_count": total_frames,
            "background": "transparent",
            "bottom_margin_px": BOTTOM_MARGIN,
            "foot_baseline_y": CELL - BOTTOM_MARGIN - 1,
        },
        "portrait": {
            "file": "portrait.png",
            "size_px": PORTRAIT_SIZE,
            "mode": args.portrait,
            "source": "hojas/hoja_01.png celda 1,1 (frames/frame_001.png)",
        },
        "preview": {
            "file": "preview.png",
            "size_px": CELL,
            "source": (
                f"manifest:{preview_animation} indice {preview_index} "
                f"(frames/frame_{preview_frame:03d}.png)"
                if preview_animation
                else (
                    f"hojas/hoja_{preview_sheet:02d}.png celda "
                    f"{preview_row},{preview_column} "
                    f"(frames/frame_{preview_frame:03d}.png)"
                )
            ),
            "sheet": None if preview_animation else preview_sheet,
            "row": None if preview_animation else preview_row,
            "column": None if preview_animation else preview_column,
            "animation": preview_animation or None,
            "index": preview_index,
            "frame": preview_frame,
            "pose": preview_pose.get("id", ""),
            "pose_label": preview_pose.get("label", ""),
            "configured_by": preview_configured_by,
            "background": "transparent",
            "cell_rect": preview_meta["cell_rect"],
            "bottom_y": preview_meta["bottom_y"],
        },
        "frames": frame_meta,
        "warnings": warnings[:20],
    }
    if "catalog" in manifest:
        payload["catalog"] = manifest["catalog"]
    pack_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"[ok] portrait: {portrait_path} {portrait.size}")
    print(f"[ok] preview: {preview_path} {preview.size}")
    print(f"[ok] spritesheet: {sheet_path} {sheet.size}")
    print(f"[ok] pack.json: {pack_path}")
    if warnings:
        print(f"[aviso] {len(warnings)} elementos limitados a 250 px; ver pack.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
