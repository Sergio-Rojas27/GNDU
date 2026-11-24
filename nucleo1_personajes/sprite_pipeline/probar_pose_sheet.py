#!/usr/bin/env python3
"""Prueba local: pose sheet desde los sprites base + generación de un lote.

Sin --generate solo construye la referencia. Con --generate hace UNA llamada
al API con ancla + pose sheet.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
from pathlib import Path

import numpy as np
import requests
from dotenv import load_dotenv
from PIL import Image

from generar_sprites import (
    ANIMATIONS,
    IMAGE_MODEL,
    IMAGE_SEED,
    Frame,
    build_batch_prompt,
)

ROOT = Path(__file__).resolve().parent
BASE_SPRITES = ROOT.parent.parent / "assets" / "sprites"
BASE_URL = "https://gen.pollinations.ai"
PERSON = "cecilia_diaz"
OUT = ROOT / "sprites_salida" / PERSON / "prueba_pose"
ANCHOR = ROOT / "sprites_salida" / PERSON / "anchor.png"
ANALYSIS = ROOT / "sprites_salida" / PERSON / "analysis.json"

CELL_W = 384
CELL_H = 512
COLS = 4
ROWS = 3
CANVAS = 1536

SHORYUKEN = (
    "Shoryuken (2).png",
    [(0, 0, 70, 100), (70, 0, 70, 100), (140, 0, 70, 100), (210, 0, 70, 100), (280, 0, 70, 100)],
)
TATSUMAKI = [
    ("Tatsumaki.png", (0, 0, 133, 205)),
    ("Tatsumaki.png", (133, 0, 133, 205)),
    ("Tatsumaki.png", (248, 0, 203, 205)),
    ("Tatsumaki.png", (442, 0, 176, 205)),
    ("Tatsumaki izquierda.png", (0, 0, 169, 205)),
    ("Tatsumaki.png", (784, 0, 151, 205)),
]

POSE_CLAUSE = (
    "\n\nTWO REFERENCE IMAGES ARE PROVIDED.\n"
    "IMAGE 1 is the character identity and costume anchor. IMAGE 2 is a "
    "black-and-white pose reference sheet with exactly the same 4-column by "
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


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Conserva solo la mancha conectada más grande (el cuerpo)."""
    height, width = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    best: list[tuple[int, int]] = []
    for start_y in range(height):
        for start_x in range(width):
            if not mask[start_y, start_x] or visited[start_y, start_x]:
                continue
            stack = [(start_y, start_x)]
            visited[start_y, start_x] = True
            component: list[tuple[int, int]] = []
            while stack:
                y, x = stack.pop()
                component.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if (
                        0 <= ny < height
                        and 0 <= nx < width
                        and mask[ny, nx]
                        and not visited[ny, nx]
                    ):
                        visited[ny, nx] = True
                        stack.append((ny, nx))
            if len(component) > len(best):
                best = component
    result = np.zeros_like(mask, dtype=bool)
    for y, x in best:
        result[y, x] = True
    return result


def silhouette(path: Path, region: tuple[int, int, int, int]) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    x, y, w, h = region
    image = image.crop((x, y, x + w, y + h))
    arr = np.asarray(image).astype(np.float32)
    rgb = arr[:, :, :3] / 255.0
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    saturation = (mx - mn) / np.maximum(mx, 1e-6)
    alpha = arr[:, :, 3]
    mask = (alpha > 20) & (saturation < 0.28)
    mask = _largest_component(mask)
    out = np.zeros_like(arr, dtype=np.uint8)
    out[mask, 0] = 255
    out[mask, 1] = 255
    out[mask, 2] = 255
    out[mask, 3] = 255
    sil = Image.fromarray(out, "RGBA")
    bbox = sil.getchannel("A").getbbox()
    if bbox:
        sil = sil.crop(bbox)
    scale = min((CELL_W * 0.72) / max(1, sil.width), (CELL_H * 0.86) / max(1, sil.height))
    new_size = (max(1, round(sil.width * scale)), max(1, round(sil.height * scale)))
    sil = sil.resize(new_size, Image.Resampling.NEAREST)
    cell = Image.new("RGBA", (CELL_W, CELL_H), (0, 0, 0, 255))
    cell.alpha_composite(
        sil,
        ((CELL_W - sil.width) // 2, CELL_H - 18 - sil.height),
    )
    return cell


def build_pose_sheet() -> tuple[Image.Image, list[tuple[str, tuple]]]:
    shor_frames = [
        ("Shoryuken (2).png", SHORYUKEN[1][index])
        for index in [0, 1, 2, 3, 4, 4]
    ]
    tatsu_frames = TATSUMAKI
    frames = shor_frames + tatsu_frames
    sheet = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 255))
    for index, (filename, region) in enumerate(frames):
        cell = silhouette(BASE_SPRITES / filename, region)
        x = (index % COLS) * CELL_W
        y = (index // COLS) * CELL_H
        sheet.alpha_composite(cell, (x, y))
    return sheet, frames


def build_frames() -> list[Frame]:
    by_id = {animation.id: animation for animation in ANIMATIONS}
    selected: list[Frame] = []
    for anim_id, count in (("special_3", 6), ("special_4", 6)):
        animation = by_id[anim_id]
        for offset in range(count):
            selected.append(
                Frame(
                    number=animation.start + offset,
                    anim_id=animation.id,
                    anim_label=animation.label,
                    pose=animation.poses[offset],
                )
            )
    return selected


def data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def balance(key: str) -> float:
    response = requests.get(
        f"{BASE_URL}/account/balance",
        headers={"Authorization": f"Bearer {key}"},
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    return float(payload.get("balance", 0.0))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    if not key:
        raise SystemExit("Falta POLLINATIONS_API_KEY")

    OUT.mkdir(parents=True, exist_ok=True)
    pose_sheet, pose_frames = build_pose_sheet()
    pose_path = OUT / "pose_reference.png"
    pose_sheet.save(pose_path)

    analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
    frames = build_frames()
    prompt = build_batch_prompt(
        sheet_number=5,
        batch_number=3,
        frames=frames,
        appearance=analysis["appearance"],
        expression=analysis["expression"],
        grid_cols=COLS,
        grid_rows=ROWS,
        batches_per_sheet=3,
        canvas_size=CANVAS,
    ) + POSE_CLAUSE
    (OUT / "prompt.txt").write_text(prompt, encoding="utf-8")

    print("pose_reference:", pose_path, pose_sheet.size)
    print("frames:", len(frames), "cols x rows:", COLS, "x", ROWS)
    print("pose sheet cells:", pose_frames)
    print("prompt:", OUT / "prompt.txt")

    if not args.generate:
        return 0

    before = balance(key)
    print(f"balance antes: {before}")

    body = {
        "prompt": prompt,
        "image": [
            {"image_url": data_url(Image.open(ANCHOR).convert("RGBA"))},
            {"image_url": data_url(pose_sheet)},
        ],
        "model": IMAGE_MODEL,
        "n": 1,
        "size": f"{CANVAS}x{CANVAS}",
        "seed": IMAGE_SEED,
        "response_format": "b64_json",
        "output_format": "png",
    }
    response = requests.post(
        f"{BASE_URL}/v1/images/edits",
        headers={"Authorization": f"Bearer {key}"},
        json=body,
        timeout=(15, 300),
    )
    print("HTTP", response.status_code)
    if not response.ok:
        print(response.text[:2000])
        return 1
    payload = response.json()
    b64 = payload["data"][0]["b64_json"]
    image = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")
    output = OUT / "batch_test.png"
    image.save(output)
    after = balance(key)
    print("batch_test:", output, image.size)
    print(f"balance después: {after} | delta: {before - after:.6f}")
    print("uso:", json.dumps(payload.get("usage", {}), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
