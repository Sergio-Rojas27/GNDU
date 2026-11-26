#!/usr/bin/env python3
"""Corrige el walk de 6 frames de un set ya generado.

Usa una pose sheet genérica de caminar (3x3) construida desde
assets/sprites/Test_PJ.png y el ancla del personaje. Genera UNA imagen,
extrae 9 poses, elige 6 y reemplaza solo los frames que usa el motor:

    F007, F014, F018, F021, F017, F027

Después recompone hojas, master, manifest, pack y spritesheet del motor sin
tocar el preview especial. El lote queda cacheado en
sprites_salida/<persona>/correccion_caminar/ para no volver a gastar si se
repite el proceso.

Uso:
    .venv/bin/python corregir_caminar.py --person profesor_oswuald
    .venv/bin/python corregir_caminar.py --person profesor_oswuald --dry-run
    .venv/bin/python corregir_caminar.py --person profesor_oswuald --force

Requiere que el watcher esté detenido: toma el mismo lock del pipeline.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import requests
from dotenv import load_dotenv
from PIL import Image

import generar_sprites as g

ROOT = Path(__file__).resolve().parent
SPRITES_SALIDA = ROOT / "sprites_salida"
BASE_WALK_SHEET = ROOT.parent.parent / "assets" / "sprites" / "Test_PJ.png"
CACHE_NAME = "correccion_caminar"
COLS = 3
ROWS = 3
CANVAS = 1536
CELL_W = CANVAS // COLS
CELL_H = CANVAS // ROWS
WALK_NUMBERS = (7, 14, 18, 21, 17, 27)
CHOSEN_9 = (0, 1, 2, 4, 6, 8)

WALK_POSES = (
    "Neutral fighting guard, weight centered, both feet planted, fists up.",
    "Lead knee lifts forward, torso upright, rear foot planted, guard tight.",
    "Lead foot reaches forward, heel leading, weight starts to transfer.",
    "Full weight on the lead leg, rear heel peels off the ground, torso advances.",
    "Rear foot lifts and passes beneath the hips, guard steady, body moving forward.",
    "Rear leg swings forward, shoulders level, guard tight.",
    "Rear foot reaches forward, heel leading, rear arm guarding the ribs.",
    "Rear foot lands beside the lead foot, stance compressed and ready.",
    "Settle into the signature guard, feet planted, ready to loop.",
)

POSE_CLAUSE = (
    "\n\nTWO REFERENCE IMAGES ARE PROVIDED.\n"
    "IMAGE 1 is the character identity and costume anchor. IMAGE 2 is a "
    "black-and-white pose reference sheet with exactly the same 3-column by "
    "3-row layout as this batch.\n"
    "For each cell, copy the exact silhouette, limb directions, stance, torso "
    "tilt, head position and body height from the corresponding cell of IMAGE 2. "
    "IMAGE 2 overrides the text pose description if they conflict.\n"
    "Do NOT copy IMAGE 2's black background, white/gray flat color, mannequin "
    "face, clothing, outline, energy effects or rendering style. Use IMAGE 1 "
    "for the character's identity, face, hair, glasses, skin, clothing, colors "
    "and cel-shaded pixel-art rendering.\n"
    "Each generated character must occupy the same cell position and foot "
    "baseline as its silhouette in IMAGE 2. Do not add, remove or reorder "
    "characters.\n"
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def balance(key: str) -> float:
    response = requests.get(
        "https://gen.pollinations.ai/account/balance",
        headers={"Authorization": f"Bearer {key}"},
        timeout=30,
    )
    response.raise_for_status()
    return float(response.json().get("balance", 0.0))


def data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(
        "ascii"
    )


def walk_components(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """Separa las siluetas de la fila superior de Test_PJ por componentes."""
    array = np.asarray(image.convert("RGBA"))
    mask = array[:130, :, 3] > 20
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    components: list[tuple[int, int, int, int, int]] = []
    for y in range(height):
        for x in range(width):
            if not mask[y, x] or seen[y, x]:
                continue
            stack = [(y, x)]
            seen[y, x] = True
            points: list[tuple[int, int]] = []
            while stack:
                cy, cx = stack.pop()
                points.append((cy, cx))
                for ny, nx in (
                    (cy - 1, cx),
                    (cy + 1, cx),
                    (cy, cx - 1),
                    (cy, cx + 1),
                ):
                    if (
                        0 <= ny < height
                        and 0 <= nx < width
                        and mask[ny, nx]
                        and not seen[ny, nx]
                    ):
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(points) < 80:
                continue
            ys = [point[0] for point in points]
            xs = [point[1] for point in points]
            components.append(
                (min(xs), min(ys), max(xs), max(ys), len(points))
            )
    components.sort()
    return [(x0, y0, x1, y1) for x0, y0, x1, y1, _ in components]


def build_pose_sheet(output: Path) -> Path:
    if not BASE_WALK_SHEET.exists():
        raise SystemExit(f"[error] falta la referencia base {BASE_WALK_SHEET}")
    image = Image.open(BASE_WALK_SHEET).convert("RGBA")
    components = walk_components(image)
    if len(components) < 9:
        raise SystemExit(
            f"[error] {BASE_WALK_SHEET.name} tiene {len(components)} siluetas; "
            "se necesitan 9."
        )

    sheet = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 255))
    for index, (x0, _y0, x1, _y1) in enumerate(components[:9]):
        crop = image.crop((max(0, x0 - 2), 0, min(image.width, x1 + 3), 130))
        alpha = np.asarray(crop)[..., 3] > 20
        rgba = np.zeros((alpha.shape[0], alpha.shape[1], 4), dtype=np.uint8)
        rgba[alpha] = (255, 255, 255, 255)
        silhouette = Image.fromarray(rgba, "RGBA")
        bbox = silhouette.getchannel("A").getbbox()
        if bbox:
            silhouette = silhouette.crop(bbox)
        scale = min(
            (CELL_W * 0.72) / max(1, silhouette.width),
            (CELL_H * 0.82) / max(1, silhouette.height),
        )
        silhouette = silhouette.resize(
            (
                max(1, round(silhouette.width * scale)),
                max(1, round(silhouette.height * scale)),
            ),
            Image.Resampling.NEAREST,
        )
        x = (index % COLS) * CELL_W + (CELL_W - silhouette.width) // 2
        y = (index // COLS) * CELL_H + CELL_H - 18 - silhouette.height
        sheet.alpha_composite(silhouette, (x, y))

    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return output


def walk_frames(count: int) -> list[g.Frame]:
    return [
        g.Frame(
            number=index + 1,
            anim_id="walk_forward",
            anim_label="Caminar adelante",
            pose=WALK_POSES[index % len(WALK_POSES)],
        )
        for index in range(count)
    ]


def extract_figures(
    batch: Image.Image,
    cache: Path,
) -> tuple[list[Image.Image], tuple[int, int]]:
    """Extrae el layout que haya devuelto el modelo y elige 6 poses."""
    pipeline = object.__new__(g.FairSpritePipeline)
    errors: list[str] = []
    for cols, rows in ((3, 3), (3, 2), (4, 3)):
        count = cols * rows
        frames = walk_frames(count)
        try:
            figures = pipeline._extract_batch_characters(
                batch,
                frames,
                f"corrección caminar {cols}x{rows}",
                grid_cols=cols,
                grid_rows=rows,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cols}x{rows}: {exc}")
            continue
        if len(figures) < 6:
            errors.append(f"{cols}x{rows}: solo {len(figures)} figuras")
            continue
        if count == 6:
            indices = tuple(range(6))
        elif count == 9:
            indices = CHOSEN_9
        else:
            indices = (0, 1, 2, 4, 6, 8)
        selected = [figures[index] for index in indices]
        (cache / "figures").mkdir(parents=True, exist_ok=True)
        for index, figure in enumerate(selected):
            figure.save(cache / "figures" / f"walk_{index + 1:02d}.png")
        return selected, (cols, rows)
    raise SystemExit(
        "[error] no se pudo extraer el lote de caminar: " + "; ".join(errors)
    )


def generate_or_load_batch(
    person: str,
    base: Path,
    cache: Path,
    *,
    force: bool,
    dry_run: bool,
) -> Image.Image | None:
    batch_path = cache / "batch.png"
    if batch_path.exists() and not force:
        print(f"[cache] reutilizando lote {batch_path}")
        return Image.open(batch_path).convert("RGBA")

    pose_path = build_pose_sheet(cache / "pose_sheet.png")
    if dry_run:
        print(f"[dry-run] pose sheet: {pose_path}")
        print(f"[dry-run] no se llamará a la API; lote esperado en {batch_path}")
        return None

    load_dotenv(ROOT / ".env")
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    if not key:
        raise SystemExit("[error] falta POLLINATIONS_API_KEY en .env")

    analysis_path = base / "analysis.json"
    anchor_path = base / "anchor.png"
    if not analysis_path.exists() or not anchor_path.exists():
        raise SystemExit(
            f"[error] faltan analysis.json o anchor.png en {base}"
        )
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    prompt = g.build_batch_prompt(
        1,
        1,
        walk_frames(9),
        analysis["appearance"],
        analysis["expression"],
        attempt=1,
        grid_cols=COLS,
        grid_rows=ROWS,
        batches_per_sheet=1,
        canvas_size=CANVAS,
        sheet_count=3,
    ) + POSE_CLAUSE
    (cache / "prompt.txt").write_text(prompt, encoding="utf-8")

    before = balance(key)
    print(f"[api] balance antes: {before}")
    body = {
        "prompt": prompt,
        "image": [
            {
                "image_url": data_url(
                    Image.open(anchor_path).convert("RGBA")
                )
            },
            {"image_url": data_url(Image.open(pose_path).convert("RGBA"))},
        ],
        "model": g.IMAGE_MODEL,
        "n": 1,
        "size": f"{CANVAS}x{CANVAS}",
        "seed": g.IMAGE_SEED,
        "response_format": "b64_json",
        "output_format": "png",
    }
    response = requests.post(
        "https://gen.pollinations.ai/v1/images/edits",
        headers={"Authorization": f"Bearer {key}"},
        json=body,
        timeout=(20, 600),
    )
    print(f"[api] HTTP {response.status_code}")
    if not response.ok:
        raise SystemExit(
            "[error] la API rechazó el lote de caminar:\n"
            + response.text[:3000]
        )
    payload = response.json()
    raw = base64.b64decode(payload["data"][0]["b64_json"])
    batch = Image.open(io.BytesIO(raw)).convert("RGBA")
    batch_path.parent.mkdir(parents=True, exist_ok=True)
    batch.save(batch_path)
    after = balance(key)
    cost = {
        "before": before,
        "after": after,
        "delta": round(before - after, 6),
        "images": 1,
        "created_utc": utc_now(),
        "model": g.IMAGE_MODEL,
    }
    (cache / "cost.json").write_text(
        json.dumps(cost, indent=2),
        encoding="utf-8",
    )
    print(f"[api] balance después: {after} | gasto USD {cost['delta']:.6f}")
    return batch


def apply_walk(
    person: str,
    base: Path,
    figures: list[Image.Image],
    layout: tuple[int, int],
    cache: Path,
) -> None:
    manifest_path = base / "manifest.json"
    run_path = base / "run.json"
    analysis_path = base / "analysis.json"
    anchor_path = base / "anchor.png"
    for path in (manifest_path, run_path, analysis_path, anchor_path):
        if not path.exists():
            raise SystemExit(f"[error] falta {path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    run = json.loads(run_path.read_text(encoding="utf-8"))
    analysis_data = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis = g.Analysis(
        appearance=analysis_data["appearance"],
        expression=analysis_data["expression"],
    )
    catalog = (
        g.COMPACT_CATALOG
        if manifest.get("catalog") == "compact"
        else g.NORMAL_CATALOG
    )
    pipeline = object.__new__(g.FairSpritePipeline)
    pipeline.catalog = catalog
    pipeline.settings = SimpleNamespace(keep_raw_batches=True)

    if not (base / "frames").is_dir():
        raise SystemExit(f"[error] no hay frames en {base}")

    for number, figure in zip(WALK_NUMBERS, figures):
        scale, mode = pipeline._frame_scale_for_crop(number, figure)
        frame = g._pixelate_frame(g._render_crop_to_frame(figure, scale))
        frame.save(base / "frames" / f"frame_{number:03d}.png")
        print(f"[walk] F{number:03d} <- pose ({mode})")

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
        anchor_path,
        sheets,
    )

    # Guardar preview y su bloque de pack antes de reempaquetar.
    preview_path = base / "preview.png"
    pack_path = base / "pack.json"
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

    (cache / "applied.json").write_text(
        json.dumps(
            {
                "person": person,
                "created_utc": utc_now(),
                "layout": f"{layout[0]}x{layout[1]}",
                "walk_frames": list(WALK_NUMBERS),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    warnings = manifest.get("warnings", [])
    if warnings:
        print("[aviso] manifest:", "; ".join(warnings[:5]))
    print(f"[ok] walk corregido para {person}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", required=True)
    parser.add_argument(
        "--force",
        action="store_true",
        help="regenera el lote aunque exista en caché",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="construye la pose sheet y muestra el prompt sin llamar a la API",
    )
    args = parser.parse_args(argv)

    base = SPRITES_SALIDA / args.person
    if not base.is_dir():
        raise SystemExit(f"[error] no existe {base}")
    cache = base / CACHE_NAME
    cache.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        generate_or_load_batch(
            args.person, base, cache, force=args.force, dry_run=True
        )
        return 0

    try:
        with g.PipelineLock(g.LOCK_FILE):
            batch = generate_or_load_batch(
                args.person, base, cache, force=args.force, dry_run=False
            )
            if batch is None:
                return 1
            figures, layout = extract_figures(batch, cache)
            apply_walk(args.person, base, figures, layout, cache)
    except g.ConfigError as exc:
        print(f"[error] {exc}")
        print("Detené el watcher antes de corregir el caminar.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
