#!/usr/bin/env python3
"""Reescala un set existente tomando como referencia la figura 1.1 (F001).

No llama a ninguna API. Para cada frame:

- mide la silueta visible (alfa);
- toma la altura de la figura 1.1 como altura objetivo;
- si la pose es horizontal, usa el mismo criterio con un objetivo máximo;
- reescala con NEAREST y vuelve a centrar la figura abajo.

Después recompone hojas, master, manifest, pack y spritesheet del motor,
preservando el preview especial.

Uso:
    .venv/bin/python reescalar_referencia.py --person profesor_cesar
    .venv/bin/python reescalar_referencia.py --person profesor_cesar --dry-run

Requiere el watcher detenido: usa el lock del pipeline.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

import generar_sprites as g

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"
BOTTOM_MARGIN = 3
MAX_SIDE = 250
HORIZONTAL_RATIO = 1.25
HORIZONTAL_TARGET = 220.0
HEAD_WIDTH_FRACTION = 0.45
HEAD_HEIGHT_FRACTION = 0.22
HEAD_SCALES = tuple(0.50 + 0.10 * index for index in range(13))
HEAD_MIN_SCORE = 0.82
HEAD_LIMIT = 1.25
HEAD_TRIM = 1.10
WIDTH_LIMIT_FACTOR = 2.00
AIR_JUMP_ANIMATIONS = frozenset(
    {
        "jump_vertical",
        "jump_forward",
        "jump_backward",
        "punch_air",
        "kick_air",
    }
)
SPECIAL_FULLSIZE_ANIMATIONS = frozenset({"special_3", "special_4"})
AIR_JUMP_MIN_HEIGHT = 205.0

# Targets de pose que no están en FRAME_HEIGHT_TARGETS. Se usan como techo:
# una figura agachada/de salto no debe superar la altura de su clase.
EXTRA_POSE_TARGETS: dict[str, dict[int, float]] = {
    "dash": {0: 226.0, 1: 205.0, 2: 205.0, 3: 205.0},
    "punch_air": {0: 166.0, 1: 226.0},
    "kick_air": {0: 205.0, 1: 166.0},
    # Las filas finales de especiales deben mantener el mismo tamaño que el
    # resto del set; los targets viejos 205/166 los dejaban chicos.
    "special_3": {index: 226.0 for index in range(7)},
    "special_4": {index: 226.0 for index in range(6)},
    # Levantarse (wake-up) es una transición baja, no una pose de pie.
    "wake_up": {index: 205.0 for index in range(5)},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    rgba = np.asarray(image.convert("RGBA"))
    mask = rgba[..., 3] > 96
    ys, xs = np.where(mask)
    if ys.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def pose_target(frame: g.Frame, catalog: g.Catalog) -> float | None:
    """Altura techo según la animación y el índice relativo."""
    animation = catalog.animation_by_id.get(frame.anim_id)
    relative = frame.number - animation.start if animation else -1
    target = g.FRAME_HEIGHT_TARGETS.get(frame.anim_id, {}).get(relative)
    if target is None:
        target = EXTRA_POSE_TARGETS.get(frame.anim_id, {}).get(relative)
    if frame.anim_id == "punch_crouch":
        # El puño agachado es un ataque, no un agachado profundo de suelo.
        target = 205.0 if relative % 2 == 0 else 226.0
    if frame.anim_id == "kick_sweep":
        # Las dos poses de la barrida son agachadas; no usar el 226 de la
        # extensión de pie del catálogo viejo.
        target = 166.0
    if frame.anim_id in AIR_JUMP_ANIMATIONS:
        # Un salto/aire con piernas recogidas no debe quedar del tamaño de un
        # agachado de suelo. 205 px es el piso visual para estas poses.
        target = max(target or 0.0, AIR_JUMP_MIN_HEIGHT)
    return target


def scale_frame(
    image: Image.Image,
    target_height: float,
    frame_target: float | None = None,
    *,
    allow_grow: bool = False,
) -> tuple[Image.Image, dict]:
    """Escala la figura al objetivo y la deja abajo-centro en 256x256.

    Por defecto solo achica. Las poses aéreas permiten crecer hasta su piso
    visual para que no queden diminutas.
    """
    bbox = alpha_bbox(image)
    if bbox is None:
        return image, {"empty": True}
    x0, y0, x1, y1 = bbox
    width = x1 - x0 + 1
    height = y1 - y0 + 1
    horizontal = width > height * HORIZONTAL_RATIO
    target = HORIZONTAL_TARGET if horizontal else (frame_target or target_height)
    scale = target / max(width, height) if horizontal else target / height
    if not allow_grow:
        scale = min(scale, 1.0)
    # Nunca dejar que la figura se salga de la celda.
    scale = min(scale, MAX_SIDE / width, MAX_SIDE / height)
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    crop = image.crop((x0, y0, x1 + 1, y1 + 1))
    resized = crop.resize(
        (new_width, new_height),
        Image.Resampling.NEAREST,
    )
    canvas = Image.new("RGBA", (g.CELL_SIZE, g.CELL_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(
        resized,
        (
            (g.CELL_SIZE - new_width) // 2,
            g.CELL_SIZE - BOTTOM_MARGIN - new_height,
        ),
    )
    return canvas, {
        "source_bbox": [x0, y0, x1, y1],
        "source_width": width,
        "source_height": height,
        "horizontal": horizontal,
        "scale": round(scale, 6),
        "output_width": new_width,
        "output_height": new_height,
        "limited": new_width >= MAX_SIDE or new_height >= MAX_SIDE,
    }


def build_head_template(
    image: Image.Image,
    bbox: tuple[int, int, int, int],
) -> Image.Image:
    """Recorta la cabeza de F001 usando proporciones de la propia figura."""
    x0, y0, x1, y1 = bbox
    width = x1 - x0 + 1
    height = y1 - y0 + 1
    center = (x0 + x1) // 2
    head_width = max(8, round(width * HEAD_WIDTH_FRACTION))
    head_height = max(8, round(height * HEAD_HEIGHT_FRACTION))
    left = max(0, center - head_width // 2)
    top = max(0, y0)
    return image.crop(
        (left, top, left + head_width, min(image.height, top + head_height))
    )


def match_head_scale(
    image: Image.Image,
    template: Image.Image,
) -> tuple[float, float]:
    """Busca la cabeza de F001 en el frame y devuelve score y escala."""
    def gray_alpha(source: Image.Image) -> tuple[np.ndarray, np.ndarray]:
        array = np.asarray(source.convert("RGBA")).astype(np.float32)
        gray = (
            0.299 * array[..., 0]
            + 0.587 * array[..., 1]
            + 0.114 * array[..., 2]
        )
        return gray, array[..., 3]

    target_gray, target_alpha = gray_alpha(image)
    target_size = 96
    target_gray = np.asarray(
        Image.fromarray(target_gray.astype(np.uint8)).resize(
            (target_size, target_size), Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )
    template_gray, template_alpha = gray_alpha(template)
    best_score = -1.0
    best_scale = 1.0
    for scale in HEAD_SCALES:
        tw = max(5, round(template.width * scale * target_size / 256))
        th = max(5, round(template.height * scale * target_size / 256))
        if tw >= target_size or th >= target_size:
            continue
        tpl = np.asarray(
            Image.fromarray(template_gray.astype(np.uint8)).resize(
                (tw, th), Image.Resampling.BILINEAR
            ),
            dtype=np.float32,
        )
        mask = np.asarray(
            Image.fromarray(template_alpha).resize(
                (tw, th), Image.Resampling.BILINEAR
            ),
            dtype=np.float32,
        ) > 60
        if int(mask.sum()) < 30:
            continue
        values = tpl[mask]
        values = values - values.mean()
        norm = float(np.linalg.norm(values))
        if norm < 1e-3:
            continue
        windows = sliding_window_view(target_gray, (th, tw))
        patches = windows[..., mask]
        patches = patches - patches.mean(axis=2, keepdims=True)
        patch_norm = np.linalg.norm(patches, axis=2)
        correlation = (patches @ values) / (patch_norm * norm + 1e-6)
        index = np.unravel_index(int(np.argmax(correlation)), correlation.shape)
        score = float(correlation[index])
        if score > best_score:
            best_score = score
            best_scale = scale
    return max(0.0, best_score), best_scale


def scale_existing(image: Image.Image, factor: float) -> Image.Image:
    """Aplica un factor extra a una imagen ya normalizada."""
    if abs(factor - 1.0) < 0.005:
        return image
    bbox = alpha_bbox(image)
    if bbox is None:
        return image
    x0, y0, x1, y1 = bbox
    width = x1 - x0 + 1
    height = y1 - y0 + 1
    new_width = max(1, round(width * factor))
    new_height = max(1, round(height * factor))
    if new_width > MAX_SIDE or new_height > MAX_SIDE:
        limit = min(MAX_SIDE / new_width, MAX_SIDE / new_height)
        new_width = max(1, round(new_width * limit))
        new_height = max(1, round(new_height * limit))
    crop = image.crop((x0, y0, x1 + 1, y1 + 1))
    resized = crop.resize(
        (new_width, new_height),
        Image.Resampling.NEAREST,
    )
    canvas = Image.new("RGBA", (g.CELL_SIZE, g.CELL_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(
        resized,
        (
            (g.CELL_SIZE - new_width) // 2,
            g.CELL_SIZE - BOTTOM_MARGIN - new_height,
        ),
    )
    return canvas


def fine_scale(
    image: Image.Image,
    head_template: Image.Image,
    reference_width: int,
    animation_id: str | None = None,
) -> tuple[float, dict]:
    """Corrige primeros planos usando cabeza + ancho relativo a F001."""
    bbox = alpha_bbox(image)
    if bbox is None:
        return 1.0, {"fine_skipped": "empty"}
    x0, y0, x1, y1 = bbox
    width = x1 - x0 + 1
    height = y1 - y0 + 1
    horizontal = width > height * HORIZONTAL_RATIO
    if horizontal:
        return 1.0, {"fine_skipped": "horizontal"}
    if animation_id in AIR_JUMP_ANIMATIONS:
        return 1.0, {"fine_skipped": "air_jump"}
    if animation_id in SPECIAL_FULLSIZE_ANIMATIONS:
        return 1.0, {"fine_skipped": "special_fullsize"}
    # Solo se investigan figuras realmente anchas. Además, el ancho solo no
    # alcanza: la cabeza de F001 también tiene que estar ampliada. Así se
    # evita encoger saltos o especiales con los brazos abiertos.
    if width <= reference_width * WIDTH_LIMIT_FACTOR:
        return 1.0, {"fine_skipped": "normal_width"}

    score, head_scale = match_head_scale(image, head_template)
    if score < HEAD_MIN_SCORE or head_scale <= HEAD_LIMIT:
        return 1.0, {
            "fine_skipped": "head_not_oversized",
            "head_match_score": round(score, 4),
            "head_match_scale": round(head_scale, 4),
        }
    width_trim = (reference_width * WIDTH_LIMIT_FACTOR) / width
    head_trim = HEAD_TRIM / head_scale
    factor = max(0.55, min(1.0, width_trim, head_trim))
    return factor, {
        "fine_scale": round(factor, 6),
        "head_match_score": round(score, 4),
        "head_match_scale": round(head_scale, 4),
        "head_trim": round(head_trim, 6),
        "width_trim": round(width_trim, 6),
    }


def rescale_frames_dir(
    frames_dir: Path,
    catalog: g.Catalog,
    *,
    dry_run: bool = False,
    verbose: bool = False,
) -> tuple[list[dict], dict]:
    """Aplica la corrección multi-estrategia a un directorio de frames."""
    reference_path = frames_dir / "frame_001.png"
    if not reference_path.exists():
        raise SystemExit(f"[error] falta {reference_path}")
    reference = open_png_frame(reference_path)
    reference_bbox = alpha_bbox(reference)
    if reference_bbox is None:
        raise SystemExit("[error] la figura 1.1 está vacía")
    x0, y0, x1, y1 = reference_bbox
    target_height = float(y1 - y0 + 1)
    reference_width = x1 - x0 + 1
    head_template = build_head_template(reference, reference_bbox)

    entries: list[dict] = []
    for frame in catalog.frames:
        path = frames_dir / f"frame_{frame.number:03d}.png"
        if not path.exists():
            raise SystemExit(f"[error] falta {path}")
        image = open_png_frame(path)
        frame_target = pose_target(frame, catalog)
        bbox = alpha_bbox(image)
        current_size = 0
        target_for_grow = frame_target or target_height
        if bbox is not None:
            width = bbox[2] - bbox[0] + 1
            height = bbox[3] - bbox[1] + 1
            horizontal = width > height * HORIZONTAL_RATIO
            if horizontal:
                current_size = max(width, height)
                target_for_grow = HORIZONTAL_TARGET
            else:
                current_size = height
        allow_grow = frame.anim_id in AIR_JUMP_ANIMATIONS
        if current_size and current_size >= target_for_grow * 0.65:
            # Recupera frames que quedaron algo por debajo de su target.
            # Los primeros planos muy reducidos (por ejemplo F087) quedan
            # fuera de esta recuperación.
            allow_grow = True
        rescaled, meta = scale_frame(
            image,
            target_height,
            frame_target,
            allow_grow=allow_grow,
        )
        meta["pose_target_px"] = frame_target
        fine, fine_meta = fine_scale(
            rescaled,
            head_template,
            reference_width,
            animation_id=frame.anim_id,
        )
        meta.update(fine_meta)
        if fine < 0.98:
            rescaled = scale_existing(rescaled, fine)
            meta["applied_fine_scale"] = round(fine, 6)
        entry = {
            "frame": f"F{frame.number:03d}",
            "animation": frame.anim_id,
            **meta,
        }
        entries.append(entry)
        if verbose or dry_run:
            print(f"F{frame.number:03d} {frame.anim_id:16} {meta}")
        if not dry_run:
            rescaled.save(path, format="PNG", compress_level=6)

    info = {
        "reference": {
            "frame": "F001",
            "bbox": list(reference_bbox),
            "height_px": target_height,
            "width_px": reference_width,
            "head_size": list(head_template.size),
            "horizontal_target_px": HORIZONTAL_TARGET,
            "air_jump_min_height_px": AIR_JUMP_MIN_HEIGHT,
        },
        "frames": entries,
    }
    return entries, info


def verify_frames_dir(
    frames_dir: Path,
    catalog: g.Catalog,
    *,
    tolerance: float = 12.0,
) -> list[dict]:
    """Devuelve los frames que quedaron por debajo de su target."""
    violations: list[dict] = []
    for frame in catalog.frames:
        path = frames_dir / f"frame_{frame.number:03d}.png"
        if not path.exists():
            violations.append(
                {
                    "frame": f"F{frame.number:03d}",
                    "animation": frame.anim_id,
                    "error": "missing",
                }
            )
            continue
        image = open_png_frame(path)
        bbox = alpha_bbox(image)
        if bbox is None:
            violations.append(
                {
                    "frame": f"F{frame.number:03d}",
                    "animation": frame.anim_id,
                    "error": "empty",
                }
            )
            continue
        x0, y0, x1, y1 = bbox
        width = x1 - x0 + 1
        height = y1 - y0 + 1
        horizontal = width > height * HORIZONTAL_RATIO
        target = (
            HORIZONTAL_TARGET
            if horizontal
            else (pose_target(frame, catalog) or 226.0)
        )
        actual = max(width, height) if horizontal else height
        if actual < target - tolerance:
            violations.append(
                {
                    "frame": f"F{frame.number:03d}",
                    "animation": frame.anim_id,
                    "height": height,
                    "width": width,
                    "target": target,
                    "actual": actual,
                }
            )
    return violations


def repair_frames_dir(
    frames_dir: Path,
    catalog: g.Catalog,
    *,
    tolerance: float = 12.0,
) -> list[dict]:
    """Fuerza a target los frames que quedaron fuera de rango.

    Usa exactamente el target de pose/F001 ya definido. No aplica la pasada
    fina de cabeza/ancho, para no volver a encoger lo que se está reparando.
    """
    reference_path = frames_dir / "frame_001.png"
    reference = open_png_frame(reference_path)
    reference_bbox = alpha_bbox(reference)
    if reference_bbox is None:
        return []
    target_height = float(reference_bbox[3] - reference_bbox[1] + 1)
    by_number = {frame.number: frame for frame in catalog.frames}
    repaired: list[dict] = []
    for item in verify_frames_dir(
        frames_dir, catalog, tolerance=tolerance
    ):
        frame_text = item.get("frame", "")
        try:
            number = int(frame_text[1:])
        except (TypeError, ValueError):
            continue
        frame = by_number.get(number)
        if frame is None:
            continue
        path = frames_dir / f"frame_{number:03d}.png"
        image = open_png_frame(path)
        frame_target = pose_target(frame, catalog)
        rescaled, meta = scale_frame(
            image,
            target_height,
            frame_target,
            allow_grow=True,
        )
        rescaled.save(path, format="PNG", compress_level=6)
        repaired.append(
            {
                "frame": frame_text,
                "animation": frame.anim_id,
                "target": frame_target,
                **meta,
            }
        )
    return repaired


def rebuild(person: str, base: Path, catalog: g.Catalog) -> None:
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    run = json.loads((base / "run.json").read_text(encoding="utf-8"))
    analysis_data = json.loads((base / "analysis.json").read_text(encoding="utf-8"))
    analysis = g.Analysis(
        appearance=analysis_data["appearance"],
        expression=analysis_data["expression"],
    )
    pipeline = object.__new__(g.FairSpritePipeline)
    pipeline.catalog = catalog
    pipeline.settings = SimpleNamespace(keep_raw_batches=True)

    for sheet_index in range(catalog.sheet_count):
        pipeline._compose_clean_sheet(
            base / "frames",
            sheet_index,
            base / "hojas" / f"hoja_{sheet_index + 1:02d}.png",
        )

    sheets = [
        base / "hojas" / f"hoja_{index + 1:02d}.png"
        for index in range(catalog.sheet_count)
    ]
    pipeline._assemble(
        base,
        person,
        Path(run.get("source_photo", "foto.jpg")),
        run["photo_sha256"],
        analysis,
        base / "anchor.png",
        sheets,
    )

    preview_path = base / "preview.png"
    pack_path = base / "pack.json"
    cache = base / "reescalado_referencia"
    cache.mkdir(parents=True, exist_ok=True)
    preview_backup = cache / "preview_before.png"
    pack_backup = cache / "pack_before.json"
    had_preview = preview_path.exists()
    had_pack = pack_path.exists()
    if had_preview:
        shutil.copy2(preview_path, preview_backup)
    if had_pack:
        shutil.copy2(pack_path, pack_backup)

    result = subprocess.run(
        [sys.executable, str(ROOT / "empaquetar_luchador.py"), "--person", person],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(
            "[error] falló empaquetar_luchador.py:\n"
            + (result.stderr or result.stdout)[-3000:]
        )
    if had_preview:
        shutil.copy2(preview_backup, preview_path)
    if had_pack and pack_backup.exists():
        try:
            before_pack = json.loads(pack_backup.read_text(encoding="utf-8"))
            after_pack = json.loads(pack_path.read_text(encoding="utf-8"))
            after_pack["preview"] = before_pack.get("preview", {})
            pack_path.write_text(
                json.dumps(after_pack, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except (OSError, ValueError) as exc:
            print(f"[aviso] no se pudo restaurar el preview del pack: {exc}")

    result = subprocess.run(
        [sys.executable, str(ROOT / "empaquetar_motor.py"), person],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(
            "[error] falló empaquetar_motor.py:\n"
            + (result.stderr or result.stdout)[-3000:]
        )

    warnings = json.loads((base / "manifest.json").read_text(encoding="utf-8")).get(
        "warnings", []
    )
    if warnings:
        print("[aviso] manifest:", "; ".join(warnings[:5]))
    print(f"[ok] set reescalado para {person}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", required=True)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="muestra la tabla de escalas sin modificar el set",
    )
    args = parser.parse_args(argv)

    base = SPRITES_SALIDA / args.person
    if not base.is_dir():
        raise SystemExit(f"[error] no existe {base}")
    frames_dir = base / "frames"
    reference_path = frames_dir / "frame_001.png"
    manifest_path = base / "manifest.json"
    if not reference_path.exists() or not manifest_path.exists():
        raise SystemExit(f"[error] faltan frames o manifest en {base}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    catalog = (
        g.COMPACT_CATALOG
        if manifest.get("catalog") == "compact"
        else g.NORMAL_CATALOG
    )
    lock_ctx = nullcontext() if args.dry_run else g.PipelineLock(g.LOCK_FILE)
    try:
        with lock_ctx:
            entries, info = rescale_frames_dir(
                frames_dir,
                catalog,
                dry_run=args.dry_run,
                verbose=args.dry_run,
            )
            violations = verify_frames_dir(frames_dir, catalog)
            repaired: list[dict] = []
            if violations and not args.dry_run:
                repaired = repair_frames_dir(frames_dir, catalog)
                violations = verify_frames_dir(frames_dir, catalog)
            info["repaired"] = repaired
            info["violations"] = violations
            reference = info["reference"]
            print(
                f"[ref] F001 bbox={reference['bbox']} "
                f"altura={reference['height_px']:.0f}px "
                f"ancho={reference['width_px']}px "
                f"cabeza={reference['head_size']} "
                f"(horizontal={HORIZONTAL_TARGET:.0f}px, "
                f"aire>={AIR_JUMP_MIN_HEIGHT:.0f}px)"
            )
            if args.dry_run:
                print(f"[dry-run] no se modificó {base}")
                return 0
            if repaired:
                print(f"[fix] reparados {len(repaired)} frame(s) fuera de target")
            if violations:
                print(
                    f"[aviso] quedan {len(violations)} frame(s) fuera de target; "
                    "revisar rescale.json"
                )

            cache = base / "reescalado_referencia"
            cache.mkdir(parents=True, exist_ok=True)
            info["created_utc"] = utc_now()
            (cache / "rescale.json").write_text(
                json.dumps(info, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            rebuild(args.person, base, catalog)
    except g.ConfigError as exc:
        print(f"[error] {exc}")
        print("Detené el watcher antes de reescalar.")
        return 2
    return 0


def open_png_frame(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGBA")


if __name__ == "__main__":
    raise SystemExit(main())
