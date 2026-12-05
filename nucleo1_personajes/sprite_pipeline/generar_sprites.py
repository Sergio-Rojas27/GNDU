#!/usr/bin/env python3
"""
generar_sprites.py — pipeline automático de sprites para una feria.

Catálogo estándar:
    compacto: 1 ancla + 3 hojas 6x6 = 108 frames / 24 animaciones fuente.
              Mantiene las 26 animaciones del motor. Es el modo de las fotos
              sueltas y de las carpetas especiales profesor_/estudiante_ con
              1.* y 2.*; estas últimas generan un preview aparte inspirado
              solo en la foto 2.

Modo legacy:
    normal:   1 ancla + 5 hojas 6x6 = 180 frames / 37 animaciones.
              Solo se usa con --full para una foto suelta.

Flujo:
    fotos_entrada/  ->  DeepSeek (rasgos + expresión)  ->  sprite ancla
                    ->  hojas de cuadrícula             ->  PNG RGBA
                    ->  master_sheet_<n>.png
                    ->  fotos_procesadas/

Uso:
    python generar_sprites.py                 # vigila la carpeta de forma continua
    python generar_sprites.py --once          # procesa lo que haya y termina
    python generar_sprites.py --photo ruta.jpg              # compacto estándar
    python generar_sprites.py --photo ruta.jpg --full       # legacy 180/5
    python generar_sprites.py --photo fotos_entrada/profesor_oswuald
    python generar_sprites.py --force         # regenera aunque exista caché/salida
"""

from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import io
import json
import logging
import os
import queue
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import unicodedata
from collections import deque
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from itertools import pairwise
from pathlib import Path
from typing import Any
from urllib.parse import quote

import numpy as np
import requests
from dotenv import load_dotenv
from PIL import (
    Image,
    ImageDraw,
    ImageFilter,
    ImageFont,
    ImageOps,
    UnidentifiedImageError,
)
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

# ---------------------------------------------------------------------------
# Configuración general
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

FOTOS_ENTRADA = ROOT / "fotos_entrada"
FOTOS_PROCESADAS = ROOT / "fotos_procesadas"
SPRITES_SALIDA = ROOT / "sprites_salida"
APP_SPECIAL_MARKER = ".app_special"
WORK_DIR = SPRITES_SALIDA / ".trabajo"
HISTORY_DIR = SPRITES_SALIDA / ".historico"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".webp", ".bmp", ".tif", ".tiff"}

VISION_ENDPOINT = (
    "https://opencode.ai/inference/go/openai/v1/chat/completions"
)
VISION_MODEL = "deepseek-v4.1-flash"
VISION_USER_AGENT = "feria-sprites-agent/1.0"
VISION_SESSION = "feria-sprites-001"
VISION_MAX_TOKENS = 1536
VISION_TOKEN_LADDER = (1536, 4096, 8192)

POLLINATIONS_BASE = "https://gen.pollinations.ai"
POLLINATIONS_MEDIA_UPLOAD = "https://media.pollinations.ai/upload"
POLLINATIONS_MODELS_URL = f"{POLLINATIONS_BASE}/image/models"
KONTEXT_MODEL = "kontext"  # legado: versión Pro de Kontext
FLUX_MODEL = "flux"
# Motor principal de imágenes. Se puede cambiar sin tocar el código:
#   POLLINATIONS_IMAGE_MODEL=qwen/qwen-image-2.1-turbo
IMAGE_MODEL = os.environ.get(
    "POLLINATIONS_IMAGE_MODEL", "qwen/qwen-image-2.1-turbo"
).strip() or "qwen/qwen-image-2.1-turbo"
IMAGE_SEED = 424242

ANCHOR_SIZE = 512
SHEET_COLUMNS = 6
SHEET_ROWS = 6
CELL_SIZE = 256
SHEET_SIZE = 1536
FRAMES_PER_SHEET = SHEET_COLUMNS * SHEET_ROWS
SHEET_COUNT = 5
TOTAL_FRAMES = FRAMES_PER_SHEET * SHEET_COUNT

# Generación por lotes pequeños: el modelo no respeta una rejilla 6x6 en una
# sola llamada. El layout interno es configurable; por defecto 4x3 (12 poses,
# 15 lotes). Fallbacks: 3x3 (9 poses, 20 lotes) y 3x2 (6 poses, 30 lotes).


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser un entero; recibido: {raw!r}") from exc


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, str(default)).strip()
    try:
        return float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser un número; recibido: {raw!r}") from exc


def _parse_grid_chain(raw: str) -> tuple[tuple[int, int], ...]:
    """Convierte '6x3,4x3' en ((6,3),(4,3)). Vacío = sin fallback por hoja."""
    raw = raw.strip()
    if not raw:
        return ()
    grids: list[tuple[int, int]] = []
    for token in raw.replace("×", "x").split(","):
        token = token.strip().lower()
        if not token:
            continue
        if "x" not in token:
            raise RuntimeError(
                f"SHEET_FALLBACK_GRIDS inválido: {token!r}; usa por ejemplo 6x3,4x3."
            )
        left, right = token.split("x", 1)
        try:
            cols = int(left)
            rows = int(right)
        except ValueError as exc:
            raise RuntimeError(
                f"SHEET_FALLBACK_GRIDS inválido: {token!r}; usa por ejemplo 6x3,4x3."
            ) from exc
        if cols <= 0 or rows <= 0:
            raise RuntimeError(
                f"SHEET_FALLBACK_GRIDS inválido: {token!r}; las dimensiones deben ser > 0."
            )
        grids.append((cols, rows))
    return tuple(grids)


BATCH_GRID_COLS = _env_int("BATCH_GRID_COLS", 4)
BATCH_GRID_ROWS = _env_int("BATCH_GRID_ROWS", 3)
BATCH_FRAMES = BATCH_GRID_COLS * BATCH_GRID_ROWS
BATCHES_PER_SHEET = FRAMES_PER_SHEET // BATCH_FRAMES if BATCH_FRAMES else 0
BATCH_CANVAS_SIZE = _env_int("BATCH_IMAGE_SIZE", 1536)
BATCH_CONCURRENCY = _env_int("BATCH_CONCURRENCY", 5)
# Precio estimado por imagen para el informe de --dry-run. Ajustar si cambia.
IMAGE_PRICE_USD = _env_float("IMAGE_PRICE_USD", 0.016)
# Cadena de fallback por hoja, de más barata a más segura: 6x3 -> 4x3.
SHEET_FALLBACK_GRIDS = _parse_grid_chain(
    os.environ.get("SHEET_FALLBACK_GRIDS", "").strip()
)
BATCH_MAX_ATTEMPTS = 2
BATCH_BG_TOLERANCE = 30
BATCH_BG_CLOSE_TOLERANCE = 12
KEEP_RAW_BATCHES = os.environ.get("KEEP_RAW_BATCHES", "1").strip().lower() not in {
    "0", "false", "no", "off", "n"
}
# Acabado pixel-art obligatorio: reduce la resolución interna, limita la paleta
# y añade un contorno negro de 1 px para que el resultado sea un sprite CPS-2,
# no una ilustración digital suavizada.
PIXEL_ART_ENABLED = os.environ.get("PIXEL_ART", "1").strip().lower() not in {
    "0", "false", "no", "off", "n"
}
# Referencia pixelada para los lotes. Con Qwen conviene 0: usar el ancla suave
# evita que el modelo copie la pose del ancla. El ancla final se sigue pixelando.
PIXEL_ART_ANCHOR_REF = os.environ.get(
    "PIXEL_ART_ANCHOR_REF", "0"
).strip().lower() not in {"0", "false", "no", "off", "n"}
_pixel_size_raw = _env_int("PIXEL_ART_SIZE", 0)
# 0 = bajar el recorte directamente con NEAREST (nitidez maxima).
# >0 = pixelado extra a esa resolucion interna (mas bloqueado, mas suave).
PIXEL_ART_SIZE = (
    0 if _pixel_size_raw <= 0 else max(32, min(CELL_SIZE, _pixel_size_raw))
)
PIXEL_ART_COLORS = max(0, min(256, _env_int("PIXEL_ART_COLORS", 0)))
PIXEL_ART_OUTLINE = os.environ.get("PIXEL_ART_OUTLINE", "0").strip().lower() not in {
    "0", "false", "no", "off", "n"
}
LOCK_FILE = SPRITES_SALIDA / ".pipeline.lock"
STATUS_FILE = SPRITES_SALIDA / ".estado.json"

MASTER_COLUMNS = 12
MASTER_ROWS = 15
MASTER_WIDTH = MASTER_COLUMNS * CELL_SIZE
MASTER_HEIGHT = MASTER_ROWS * CELL_SIZE

BG_RGB = np.array([128, 128, 128], dtype=np.int16)
BG_TOLERANCE = 15
BG_HEX = "#808080"

EXPRESSIONS: tuple[str, ...] = (
    "fierce angry scowl",
    "manic joyful grin",
    "dizzy drunk goofy face",
    "wide-eyed terrified panic",
    "shocked jaw-drop surprise",
    "deadpan serious glare",
)

LOG = logging.getLogger("feria_sprites")

# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------


class PipelineError(RuntimeError):
    """Error controlado del pipeline."""


class ConfigError(PipelineError):
    """Falta configuración o una clave de API."""


class AnalysisError(PipelineError):
    """La respuesta de visión no cumple el contrato JSON."""


class ImageGenerationError(PipelineError):
    """No se pudo obtener/decodificar una imagen generada."""


class BatchLayoutError(PipelineError):
    """Un lote de seis poses no contiene seis personajes completos."""


class URLTooLongError(PipelineError):
    """La petición GET supera el límite de URL; hay que usar POST."""


class APIError(PipelineError):
    """Error HTTP de una API externa."""

    def __init__(self, service: str, status: int, message: str, code: str = "") -> None:
        super().__init__(f"{service} HTTP {status}: {message}")
        self.service = service
        self.status = status
        self.message = message
        self.code = code


# ---------------------------------------------------------------------------
# Concurrencia, configuración de lotes y bloqueo de instancia
# ---------------------------------------------------------------------------


class RateLimitGate:
    """Pausa compartida entre workers cuando Pollinations devuelve 429."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._blocked_until = 0.0

    def wait(self) -> None:
        while True:
            with self._lock:
                remaining = self._blocked_until - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 5.0))

    def pause(self, seconds: float) -> None:
        with self._lock:
            self._blocked_until = max(
                self._blocked_until,
                time.monotonic() + max(0.0, seconds),
            )


class PipelineLock:
    """Evita dos instancias del pipeline sobre el mismo directorio."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle: Any = None

    def __enter__(self) -> Any:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+", encoding="utf-8")
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self.handle.close()
            self.handle = None
            raise ConfigError(
                f"Ya hay otra instancia del pipeline usando {self.path}. "
                "Cierra la instancia anterior antes de continuar."
            ) from exc
        self.handle.seek(0)
        self.handle.truncate()
        self.handle.write(str(os.getpid()))
        self.handle.flush()
        return self

    def __exit__(self, *_args: object) -> None:
        if self.handle is None:
            return
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


def validate_batch_config() -> None:
    if BATCH_GRID_COLS <= 0 or BATCH_GRID_ROWS <= 0:
        raise ConfigError("BATCH_GRID_COLS y BATCH_GRID_ROWS deben ser mayores que cero.")
    if BATCH_FRAMES <= 0 or TOTAL_FRAMES % BATCH_FRAMES != 0:
        raise ConfigError(
            f"{TOTAL_FRAMES} frames no se pueden repartir en lotes de "
            f"{BATCH_GRID_COLS}x{BATCH_GRID_ROWS}={BATCH_FRAMES}."
        )
    if FRAMES_PER_SHEET % BATCH_FRAMES != 0:
        raise ConfigError(
            f"El tamaño de lote {BATCH_FRAMES} no divide los {FRAMES_PER_SHEET} "
            "frames de una hoja."
        )
    if BATCH_CANVAS_SIZE < 256:
        raise ConfigError("BATCH_IMAGE_SIZE debe ser >= 256.")
    if BATCH_CONCURRENCY < 1:
        raise ConfigError("BATCH_CONCURRENCY debe ser >= 1.")
    for cols, rows in SHEET_FALLBACK_GRIDS:
        frames = cols * rows
        if (
            frames <= 0
            or TOTAL_FRAMES % frames != 0
            or FRAMES_PER_SHEET % frames != 0
        ):
            raise ConfigError(
                f"El grid {cols}x{rows} de SHEET_FALLBACK_GRIDS no divide "
                f"{TOTAL_FRAMES} frames ni {FRAMES_PER_SHEET} frames por hoja."
            )


# ---------------------------------------------------------------------------
# Catálogo de 37 animaciones y 180 frames
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Animation:
    id: str
    label: str
    start: int
    end: int
    poses: tuple[str, ...]
    loop: bool = False

    @property
    def frame_count(self) -> int:
        return self.end - self.start + 1


ANIMATIONS: tuple[Animation, ...] = (
    Animation(
        "idle",
        "Quieto / guardia neutral",
        1,
        6,
        (
            "Neutral fighting guard, side stance, fists raised at chest height, chest at rest.",
            "Small inhale, shoulders lift, spine tall, fists steady in front of the chin.",
            "Elbows settle, rear heel planted, guard relaxes by a fraction.",
            "Exhale, shoulders drop, weight sinks into the rear leg, chin tucked.",
            "Tiny head bob with the same guard, front foot adjusting half an inch.",
            "Return exactly to the starting guard silhouette for a clean breathing loop.",
        ),
        loop=True,
    ),
    Animation(
        "idle_long",
        "Quieto prolongado / ajuste de ropa",
        7,
        16,
        (
            "Shift weight to the rear leg, fists lower slightly, torso opens.",
            "Front hand tugs the hem of the shirt while the other stays in guard.",
            "Smooth the jacket front with an open palm, chin level.",
            "Roll the rear shoulder back, lift the chin slightly, chest expands.",
            "Adjust the waistband with the free hand, guard hand still up.",
            "Roll the neck slowly, torso relaxed, knees soft.",
            "Drop both fists to waist level, hips settle, shoulders loose.",
            "Bounce once on the toes, loose guard, ready to reset.",
            "Raise both fists again, lower the chin, tighten the stance.",
            "Settle into the signature guard, clothes straight, ready to loop.",
        ),
    ),
    Animation(
        "walk_forward",
        "Caminar adelante manteniendo guardia",
        17,
        23,
        (
            "Lead knee lifts, torso stays upright, both fists keep guard.",
            "Lead foot reaches forward, heel leading, rear arm guarding the ribs.",
            "Heel contacts, weight starts to transfer, guard remains high.",
            "Full weight on the lead leg, rear heel peels off the ground.",
            "Rear foot lifts and passes beneath the hips, torso advances.",
            "Rear leg swings forward, shoulders level, guard tight.",
            "Rear foot lands beside the lead foot, stance resets for the next step.",
        ),
        loop=True,
    ),
    Animation(
        "walk_backward",
        "Caminar atrás defensivo",
        24,
        30,
        (
            "Rear foot slides straight back, guard high, weight centered.",
            "Weight shifts onto the rear leg, front toe light on the ground.",
            "Front toe pivots, torso leans slightly away, arms defensive.",
            "Front foot lifts and pulls back under the body.",
            "Front leg reaches back, shoulders square, guard unbroken.",
            "Front foot plants beside the rear foot, stance compressed.",
            "Defensive reset, knees bent, fists protecting the head.",
        ),
        loop=True,
    ),
    Animation(
        "dash",
        "Dash / impulso rápido",
        31,
        34,
        (
            "Deep coil, torso pitched forward, rear arm drawn back, legs loaded.",
            "Explosive push-off, lead leg driving, body stretched low over the ground.",
            "Low airborne dash, both feet off the ground, trailing arm extended.",
            "Braking skid on the lead foot, torso recovering, fists return to guard.",
        ),
    ),
    Animation(
        "jump_vertical",
        "Salto vertical",
        35,
        39,
        (
            "Deep crouch, both arms swing behind, knees compressed for takeoff.",
            "Full takeoff extension, both feet leave the ground, arms rising.",
            "Airborne apex tuck, knees pulled up, fists held tight in guard.",
            "Descent, legs extend toward the ground, arms spread for balance.",
            "Landing crouch, knees absorb impact, fists snap back to guard.",
        ),
    ),
    Animation(
        "jump_forward",
        "Salto adelante diagonal",
        40,
        44,
        (
            "Crouched wind-up, torso angled forward, arms drawn behind the hips.",
            "Diagonal launch, lead knee drives up, body stretched toward the target.",
            "Apex of the forward jump, legs tucked, torso pitched ahead.",
            "Descent, lead leg reaches down, rear leg folded, guard in front.",
            "Landing with a forward skid, knees bent, torso low, guard recovering.",
        ),
    ),
    Animation(
        "jump_backward",
        "Salto atrás con giro de torso",
        45,
        49,
        (
            "Crouch and twist the torso away, fists pulled close, weight on the balls of the feet.",
            "Backward push-off, hips lead, shoulders rotate, guard crosses the face.",
            "Airborne backward arc, torso twisted, legs trailing toward the opponent.",
            "Rotate the torso back toward the opponent, feet reach for the ground.",
            "Backward landing, deep knee bend, rear foot braced, guard rising.",
        ),
    ),
    Animation(
        "punch_neutral",
        "Golpe quieto (punch)",
        50,
        53,
        (
            "Small wind-up, rear fist pulls to the ribs, front hand guards.",
            "Rear straight punch drives forward at chest height, torso rotates.",
            "Full extension, rear heel pivots, free hand protects the chin.",
            "Snap retraction, shoulders square, both fists return to guard.",
        ),
    ),
    Animation(
        "punch_high",
        "Golpe alto extendido",
        54,
        57,
        (
            "Rear fist chambers beside the jaw, shoulder coiled, front hand up.",
            "Rising straight punch toward head height, hips and torso extend.",
            "Full high extension, chin tucked behind the shoulder, rear heel lifted.",
            "Quick retraction to the signature high guard.",
        ),
    ),
    Animation(
        "punch_air",
        "Golpe en el aire",
        58,
        61,
        (
            "Airborne tuck, rear fist chambered, front arm guarding.",
            "Punch thrusts forward from the air, legs tucked beneath the torso.",
            "Full airborne extension, torso twisted, free arm balancing.",
            "Retract the punch and tighten guard for landing.",
        ),
    ),
    Animation(
        "punch_crouch",
        "Golpe agachado",
        62,
        65,
        (
            "Deep crouch, low guard, rear fist pulled under the ribs.",
            "Low straight punch at midsection height, hips rotate inside the crouch.",
            "Full crouched extension, front hand covers the head.",
            "Retract the fist, begin rising, guard still low.",
        ),
    ),
    Animation(
        "kick_neutral",
        "Patada quieta (kick)",
        66,
        70,
        (
            "Weight shifts to the rear leg, lead knee begins to lift.",
            "Lead knee chambers at waist height, fists balance the torso.",
            "Lead foot snaps forward at waist height, torso leans back.",
            "Full kick extension, leg straight, arms counterbalancing, guard hand forward.",
            "Retract the leg and plant the foot, guard returning.",
        ),
    ),
    Animation(
        "kick_high",
        "Patada alta",
        71,
        75,
        (
            "Lead knee chambers toward the chest, hips rotate, arms tight.",
            "High kick begins to unfold upward, torso leans away.",
            "Full high kick, heel above the head, supporting leg straight.",
            "Impact hold, leg fully extended, body taut, arms wide for balance.",
            "Retract the knee and snap back to the high guard.",
        ),
    ),
    Animation(
        "kick_sweep",
        "Patada agachada / barrida baja",
        76,
        80,
        (
            "Drop into a low crouch, one hand reaching toward the floor.",
            "Low leg begins to extend along the ground, hips low.",
            "Full sweep, leg arcs across the floor, supporting knee deeply bent.",
            "Follow-through, hips rotate, free hand balances the low body.",
            "Recover from the sweep, pull the leg back under the torso.",
        ),
    ),
    Animation(
        "kick_air",
        "Patada en el aire",
        81,
        84,
        (
            "Jump upward with both legs tucked, fists tight in guard.",
            "Thrust the lead leg forward while both feet stay off the ground.",
            "Full airborne kick, torso arched back, rear leg folded.",
            "Retract the kick and prepare for a two-foot landing.",
        ),
    ),
    Animation(
        "grab",
        "Agarre hacia adelante",
        85,
        88,
        (
            "Step in with both hands reaching forward at chest height.",
            "Both hands close at chest height, elbows slightly bent, fingers hooked.",
            "Pull the grip toward the chest, torso braced, knees bent.",
            "Wide planted stance, elbows tight, holding the grab securely.",
        ),
    ),
    Animation(
        "grabbed",
        "Estado agarrado por el rival",
        89,
        91,
        (
            "Torso jerks forward, arms trapped close to the ribs, shoulders hunched.",
            "Body pulls off balance, elbows pinned, knees bending under the force.",
            "Strain against the hold, wide stance, fists tight, torso twisting.",
        ),
    ),
    Animation(
        "crouch_transition",
        "Agacharse / ponerse de pie",
        92,
        93,
        (
            "Knees bend and torso lowers, fists remain in front of the chest.",
            "Compact crouch, hips low, guard ready, weight over both feet.",
        ),
    ),
    Animation(
        "stun",
        "Mareo / stun desequilibrado",
        94,
        98,
        (
            "Torso wobbles backward, arms loosen and fall away from guard.",
            "Knees buckle, head lolls forward, shoulders rounded.",
            "Sway to the opposite side, one foot staggers sideways.",
            "Arms swing loosely, balance lost, torso tilted.",
            "Catch the weight, knees still wobbling, guard barely rising.",
        ),
    ),
    Animation(
        "block_standing",
        "Bloqueo de pie / guardia alta",
        99,
        101,
        (
            "Both forearms rise across the face, elbows tight, shoulders raised.",
            "Brace behind the forearms, weight on the rear leg, chin tucked.",
            "Hold a compact high guard, feet planted, body stable.",
        ),
    ),
    Animation(
        "block_crouching",
        "Bloqueo agachado / guardia baja",
        102,
        104,
        (
            "Crouch low with both forearms covering the head and chest.",
            "Brace deeper, elbows tight, hips under the torso.",
            "Hold the low compact guard, knees bent, feet ready.",
        ),
    ),
    Animation(
        "block_air",
        "Bloqueo en el aire",
        105,
        106,
        (
            "Jump with arms crossed in a tight guard, knees tucked.",
            "Midair guard hold, knees up, forearms shielding the head.",
        ),
    ),
    Animation(
        "block_reaction",
        "Reacción a bloqueo",
        107,
        109,
        (
            "Guard pushed inward, forearms fold toward the face, torso leans back.",
            "Rear foot slides, shoulders absorb the impact, elbows compressed.",
            "Recover the footing, high guard steady, weight redistributed.",
        ),
    ),
    Animation(
        "hurt_high_light",
        "Daño alto leve",
        110,
        112,
        (
            "Head snaps back, shoulders twist, arms break slightly from guard.",
            "Torso follows the head, rear foot takes a short step back.",
            "Regain balance, guard loose, weight sinking into the rear leg.",
        ),
    ),
    Animation(
        "hurt_high_heavy",
        "Daño alto pesado",
        113,
        116,
        (
            "Hard head recoil, chest opens, arms thrown outward.",
            "Full torso arch backward, rear heel lifting, guard completely broken.",
            "Rear foot catches the body, knees buckle, shoulders collapse inward.",
            "Hunch forward and recover slowly, arms dragging back toward guard.",
        ),
    ),
    Animation(
        "hurt_crouch",
        "Daño agachado encogido",
        117,
        119,
        (
            "Crouched torso folds around the midsection, elbows pulled in.",
            "Shoulders curl, head lowers, knees compress further.",
            "Knees wobble, torso slowly uncurls, guard still low.",
        ),
    ),
    Animation(
        "hurt_air",
        "Daño en el aire / retroceso",
        120,
        122,
        (
            "Airborne impact arches the torso backward, limbs trailing.",
            "Body begins to fall, arms loose, legs swinging forward.",
            "Twist toward the ground, feet reaching down, arms bracing.",
        ),
    ),
    Animation(
        "knockdown",
        "Derribo / caída de espaldas",
        123,
        127,
        (
            "Both feet leave the ground, body stretching horizontally backward.",
            "Back approaches the floor, arms and legs loose, torso horizontal.",
            "Back impact, limbs bounce upward, head lifted off the ground.",
            "Bounce settles, one knee bends, arms falling to the sides.",
            "Flat on the back, legs relaxed, arms resting beside the torso.",
        ),
    ),
    Animation(
        "wake_up",
        "Levantarse (wake-up)",
        128,
        132,
        (
            "Roll to one side, elbow planting on the ground, knees curling.",
            "Push the torso up from the floor, head rising.",
            "Pull one knee under the body, hand supporting the weight.",
            "Rise to one knee, free hand lifting into guard.",
            "Stand into a crouched guard, feet under the hips, fists up.",
        ),
    ),
    Animation(
        "special_1",
        "Especial 1 / proyectil de energía",
        133,
        138,
        (
            "Rear hand draws back at hip level, palm open, small energy glow forming.",
            "Crouch, bring the charged palm forward, energy orb compact at the waist.",
            "Thrust both palms forward, release a bright energy projectile.",
            "Full release extension, torso driven forward, arms straight.",
            "Recoil from the blast, elbows bending, torso pulling back.",
            "Return to guard as small energy sparks fade around the hands.",
        ),
    ),
    Animation(
        "special_2",
        "Especial 2 / variante pesada",
        139,
        145,
        (
            "Wide stance, both palms chamber at the rear hip, energy gathering.",
            "Crouch deeper, larger energy sphere compressed between the palms.",
            "Step forward and coil, energy pulled to the chest.",
            "Explosive double-palm thrust, heavy energy blast leaving the hands.",
            "Full release, torso and arms extended, rear heel lifted.",
            "Recoil from the heavy blast, arms folding back, weight dropping.",
            "Return to guard, last embers fading from the palms.",
        ),
    ),
    Animation(
        "special_3",
        "Especial 3 / golpe ascendente anti-aéreo",
        146,
        152,
        (
            "Deep crouch, rear fist chambered at the hip, shoulders coiled.",
            "Drive upward, legs extending, fist starting to rise.",
            "Rising uppercut, fist climbing in front of the body.",
            "Airborne apex, fist overhead, body fully stretched.",
            "Peak hold, legs trailing, free arm braced across the chest.",
            "Descend, retract the fist, knees pulling under the body.",
            "Landing crouch, guard reforming, impact settled.",
        ),
    ),
    Animation(
        "special_4",
        "Especial 4 / ataque giratorio con remate",
        153,
        158,
        (
            "Crouched wind-up, arms crossed over the chest, torso coiled.",
            "Explode into a spin, arms opening wide, one heel lifting.",
            "Mid-spin backfist, torso rotating, profile still readable.",
            "Spinning low kick, leg extended, arms counterbalancing.",
            "Rise into a descending double-fist finisher, hands overhead.",
            "Land in guard, torso settling, fists returning to position.",
        ),
    ),
    Animation(
        "combo_1",
        "Combo 1 / cadena rápida A-A-A",
        159,
        165,
        (
            "Guard stance, rear fist chambered, hips loaded.",
            "First straight punch extends, torso rotating behind it.",
            "Retract the first fist, shoulders winding for the second.",
            "Second punch with the other fist reaches full extension.",
            "Retract and load the hips for the final blow.",
            "Third punch drives through, full body rotation, arm straight.",
            "Recover to guard, feet reset after the three-hit chain.",
        ),
    ),
    Animation(
        "combo_2",
        "Combo 2 / cadena pesada B-B-B",
        166,
        173,
        (
            "Lead knee lifts, hips rotating for the first kick.",
            "First kick extends at waist height, arms balancing.",
            "Retract the leg and pivot the support foot.",
            "Second kick snaps out at waist height, torso leaning back.",
            "Retract and coil deeper, hips loading the finisher.",
            "Third kick rises toward head height.",
            "Third kick reaches full high extension with a hard hip turn.",
            "Follow through, plant the foot, return to guard.",
        ),
    ),
    Animation(
        "combo_3",
        "Combo 3 / combinación mixta A-B-A",
        174,
        180,
        (
            "Jab fist chambers, front foot light, torso squared.",
            "Jab snaps out at chest height, shoulder driving forward.",
            "Retract the jab and drop the stance, hips loading low.",
            "Low kick extends at shin height, supporting knee bent.",
            "Retract the low kick and rise, rear fist cocking back.",
            "Final downward punch drives through at head height, torso committed.",
            "Return to the signature guard, completing the mixed chain.",
        ),
    ),
)


@dataclass(frozen=True)
class Frame:
    number: int
    anim_id: str
    anim_label: str
    pose: str
    legacy_frame: int | None = None


def _build_frames() -> tuple[Frame, ...]:
    if len(ANIMATIONS) != 37:
        raise RuntimeError(f"Se esperaban 37 animaciones y hay {len(ANIMATIONS)}")
    rows: list[Frame] = []
    expected = 1
    for anim in ANIMATIONS:
        if anim.start != expected:
            raise RuntimeError(
                f"Rango discontinuo en {anim.id}: se esperaba {expected}, "
                f"empieza en {anim.start}"
            )
        if anim.frame_count != len(anim.poses):
            raise RuntimeError(
                f"{anim.id}: rango {anim.start}-{anim.end} "
                f"({anim.frame_count} frames) contra {len(anim.poses)} poses"
            )
        for offset, pose in enumerate(anim.poses):
            rows.append(Frame(anim.start + offset, anim.id, anim.label, pose))
        expected = anim.end + 1
    if expected != TOTAL_FRAMES + 1:
        raise RuntimeError(
            f"El catálogo termina en {expected - 1}; se esperaban {TOTAL_FRAMES}"
        )
    return tuple(rows)


FRAMES = _build_frames()
FRAME_BY_NUMBER = {frame.number: frame for frame in FRAMES}

# Alturas objetivo por frame relativo. Las animaciones que mezclan agachado y
# de pie necesitan objetivos distintos dentro de la misma animación: si se
# normaliza todo el grupo a la misma altura, el agachado queda enorme y el
# frame de pie queda chico (F076 vs F080 de kick_sweep).
# 166 px = 73,5 % de 226, la proporción del agachado del sprite base.
FRAME_HEIGHT_TARGETS: dict[str, dict[int, float]] = {
    "punch_crouch": {0: 166.0, 1: 226.0, 2: 166.0, 3: 226.0},
    "kick_sweep": {0: 166.0, 1: 226.0, 2: 226.0, 3: 226.0, 4: 226.0},
    "jump_vertical": {0: 166.0, 1: 226.0, 2: 166.0, 3: 226.0, 4: 166.0},
    "jump_forward": {0: 226.0, 1: 226.0, 2: 166.0, 3: 226.0, 4: 166.0},
    "jump_backward": {0: 226.0, 1: 226.0, 2: 226.0, 3: 226.0, 4: 166.0},
    "grabbed": {0: 226.0, 1: 226.0, 2: 226.0},
    "crouch_transition": {0: 226.0, 1: 188.0},
    # 205 px = 91 % de 226, la proporción del bloqueo bajo del sprite base.
    "block_crouching": {0: 166.0, 1: 205.0, 2: 205.0},
    "block_air": {0: 205.0, 1: 205.0},
    "block_standing": {0: 226.0, 1: 226.0, 2: 226.0},
    "block_reaction": {0: 205.0, 1: 205.0, 2: 226.0},
    "hurt_crouch": {0: 188.0, 1: 226.0, 2: 226.0},
    "hurt_air": {0: 226.0, 1: 226.0, 2: 226.0},
    "kick_high": {0: 226.0, 1: 226.0, 2: 226.0, 3: 226.0, 4: 226.0},
    "stun": {0: 226.0, 1: 226.0, 2: 226.0, 3: 226.0, 4: 226.0},
    "special_1": {1: 205.0},
    "special_2": {1: 205.0},
}
HORIZONTAL_ANIMATIONS = frozenset({"knockdown"})
UPRIGHT_TARGET_PX = 226.0
HORIZONTAL_TARGET_PX = 220.0

# Biblioteca de referencias de pose. Cada frame se clasifica por silueta
# contra estos frames y toma la altura de su clase. Los números de frame son
# los del catálogo estándar; los descriptores se calculan del set generado,
# así que la regla se adapta a cualquier personaje.
REFERENCE_POSES: tuple[tuple[int, str], ...] = (
    (1, "stand"),
    (40, "stand"),
    (45, "stand"),
    (51, "stand"),
    (80, "stand"),
    (109, "stand"),
    (116, "stand"),
    (118, "stand"),
    (119, "stand"),
    (120, "stand"),
    (121, "stand"),
    (125, "stand"),
    (131, "stand"),
    (132, "stand"),
    (133, "stand"),
    (135, "stand"),
    (137, "stand"),
    (138, "stand"),
    (139, "stand"),
    (141, "stand"),
    (142, "stand"),
    (144, "stand"),
    (103, "block"),
    (105, "block"),
    (107, "block"),
    (126, "block"),
    (130, "block"),
    (37, "crouch"),
    (42, "crouch"),
    (76, "crouch"),
    (127, "sit"),
    (128, "sit"),
    (93, "transition"),
    (117, "transition"),
    (134, "special_block"),
    (140, "special_block"),
    (124, "lying"),
)
POSE_TARGET_PX: dict[str, float] = {
    "stand": 226.0,
    "block": 205.0,
    "crouch": 166.0,
    "sit": 188.0,
    "transition": 188.0,
    "special_block": 205.0,
    "lying": 220.0,
}
HORIZONTAL_POSE_CLASSES = frozenset({"lying", "sit"})


@dataclass(frozen=True)
class Catalog:
    """Catálogo completo (180) o compacto (108) de un trabajo."""

    name: str
    compact: bool
    animations: tuple[Animation, ...]
    frames: tuple[Frame, ...]
    sheet_count: int
    master_rows: int
    legacy_to_compact: dict[int, int]
    reference_poses: tuple[tuple[int, str], ...]

    @property
    def total_frames(self) -> int:
        return len(self.frames)

    @property
    def sheet_rows(self) -> int:
        return self.sheet_count * SHEET_ROWS

    @property
    def master_width(self) -> int:
        return MASTER_COLUMNS * CELL_SIZE

    @property
    def master_height(self) -> int:
        return self.master_rows * CELL_SIZE

    @property
    def master_name(self) -> str:
        return f"master_sheet_{self.total_frames}.png"

    @property
    def frame_by_number(self) -> dict[int, Frame]:
        return {frame.number: frame for frame in self.frames}

    @property
    def animation_by_id(self) -> dict[str, Animation]:
        return {animation.id: animation for animation in self.animations}


ANIMATION_BY_ID = {animation.id: animation for animation in ANIMATIONS}
NORMAL_CATALOG = Catalog(
    name="full",
    compact=False,
    animations=ANIMATIONS,
    frames=FRAMES,
    sheet_count=SHEET_COUNT,
    master_rows=MASTER_ROWS,
    legacy_to_compact={},
    reference_poses=REFERENCE_POSES,
)


# Catálogo compacto validado: 24 animaciones fuente, 108 frames y 3 hojas 6x6.
# Las 26 animaciones del motor siguen completas; se eliminan 72 frames que el
# motor no usaba y se conservan 30 frames extra para QA/preview.
COMPACT_ANIMATION_SPECS: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("idle", (1, 2, 3, 4, 5, 6)),
    ("idle_long", (7, 8, 9, 10, 11, 12, 13, 14, 15, 16)),
    ("walk_forward", (17, 18, 19, 20, 21, 22, 23)),
    ("walk_backward", (24, 25, 26, 27, 28, 29, 30)),
    ("dash", (31, 32, 33, 34)),
    ("jump_vertical", (35, 36, 37, 38, 39)),
    ("jump_forward", (40, 41, 42, 43, 44)),
    ("jump_backward", (45, 46, 47, 48, 49)),
    ("block_standing", (99, 100, 101)),
    ("block_crouching", (102, 103, 104)),
    ("grab", (85, 86, 87, 88)),
    ("grabbed", (89, 90, 91)),
    ("stun", (94, 95, 96, 97, 98)),
    ("knockdown", (123, 124, 125, 126, 127)),
    ("punch_neutral", (50, 51, 52, 53)),
    ("punch_crouch", (62, 63)),
    ("punch_air", (58, 60)),
    ("kick_neutral", (66, 67, 68)),
    ("kick_high", (71, 72)),
    ("kick_sweep", (76, 77)),
    ("kick_air", (81, 83)),
    ("special_1", (133, 134, 135, 136, 137, 138)),
    ("special_3", (146, 147, 148, 149, 150, 151, 152)),
    ("special_4", (153, 154, 155, 156, 157, 158)),
)


def _build_compact_catalog() -> Catalog:
    animations: list[Animation] = []
    frames: list[Frame] = []
    legacy_to_compact: dict[int, int] = {}
    expected = 1
    normal_animation_by_id = NORMAL_CATALOG.animation_by_id
    normal_frame_by_number = NORMAL_CATALOG.frame_by_number
    for anim_id, legacy_frames in COMPACT_ANIMATION_SPECS:
        source = normal_animation_by_id[anim_id]
        poses = tuple(
            normal_frame_by_number[legacy].pose for legacy in legacy_frames
        )
        animation = Animation(
            anim_id,
            source.label,
            expected,
            expected + len(legacy_frames) - 1,
            poses,
            loop=source.loop,
        )
        animations.append(animation)
        for offset, legacy in enumerate(legacy_frames):
            number = expected + offset
            if legacy in legacy_to_compact:
                raise RuntimeError(f"Frame legacy duplicado en compacto: {legacy}")
            legacy_to_compact[legacy] = number
            frames.append(
                Frame(
                    number,
                    anim_id,
                    source.label,
                    normal_frame_by_number[legacy].pose,
                    legacy_frame=legacy,
                )
            )
        expected += len(legacy_frames)

    if len(frames) != 108 or len(animations) != 24:
        raise RuntimeError(
            f"Catálogo compacto inválido: {len(animations)} animaciones, "
            f"{len(frames)} frames (se esperaban 24/108)."
        )
    if len(frames) % FRAMES_PER_SHEET != 0:
        raise RuntimeError("El catálogo compacto no llena hojas 6x6 completas.")
    compact = Catalog(
        name="compact",
        compact=True,
        animations=tuple(animations),
        frames=tuple(frames),
        sheet_count=len(frames) // FRAMES_PER_SHEET,
        master_rows=len(frames) // MASTER_COLUMNS,
        legacy_to_compact=legacy_to_compact,
        reference_poses=tuple(
            (legacy_to_compact[number], pose_class)
            for number, pose_class in REFERENCE_POSES
            if number in legacy_to_compact
        ),
    )
    if compact.total_frames != 108 or compact.sheet_count != 3:
        raise RuntimeError("El catálogo compacto no quedó en 108 frames / 3 hojas.")
    return compact


COMPACT_CATALOG = _build_compact_catalog()

BODY_SILHOUETTE_GRID = 20
SHEETS: tuple[tuple[Frame, ...], ...] = tuple(
    tuple(FRAMES[index * FRAMES_PER_SHEET : (index + 1) * FRAMES_PER_SHEET])
    for index in range(SHEET_COUNT)
)
SHEET_NAMES = (
    "Locomoción y saltos",
    "Saltos y ataques básicos",
    "Patadas, agarres, transiciones y defensa",
    "Defensa, daño, impactos y especiales",
    "Especiales y combos",
)

# ---------------------------------------------------------------------------
# Base de estilo, prompts de visión y prompts de imagen
# ---------------------------------------------------------------------------

BASE_STYLE = (
    "Authentic 1990s arcade fighting-game pixel art in the exact style of Marvel vs. "
    "Capcom and Capcom CPS-2: chunky, clearly visible square pixels; hard-edged color "
    "clusters; clean thick near-black outlines; deliberate 3-to-4-tone cel shading; a "
    "limited 16-to-24-color palette; high contrast; no anti-aliasing, no soft gradients, "
    "no vector art, no photorealism, no 3D render, no painterly rendering, no modern "
    "digital illustration. Full-body arcade sprite with heroic 7-to-7.5-head proportions, "
    "large readable hands and feet, strong silhouette, no chibi proportions. The character "
    "faces screen-right in a three-quarter side view. No logos, watermarks, signatures, "
    "frame numbers, captions, UI, borders, grid lines, checkerboards, floor lines, scenery "
    "or cast shadows."
)

STYLE_LOCK = (
    "STYLE LOCK — authentic 1990s Marvel vs. Capcom / Capcom CPS-2 arcade "
    "pixel-art sprite. Chunky visible pixel blocks, thick hard black outline, "
    "hard 3-tone cel shading, limited 16-to-24-color palette, high contrast. "
    "It must look like a real 16-bit arcade sprite, NOT a smooth digital "
    "illustration, NOT vector art, NOT anime key art, NOT a modern cartoon. "
)

VISION_SYSTEM_PROMPT = (
    "You are a meticulous casting, face and costume analyst for a 1990s arcade "
    "fighting-game sprite pipeline. You describe only what is needed to reproduce the "
    "same real person as a game character. You never mention the photo background. "
    "Think briefly and return the final JSON immediately, with no preamble."
)

VISION_PROMPT = """Analyze the person in the supplied photograph for a fighting-game character design.

Return ONLY one valid JSON object with exactly these two string keys, without markdown,
code fences or commentary:
{"appearance": "...", "expression": "..."}

appearance:
- Write one dense English paragraph of 60 to 75 words (aim for 66).
- Describe the exact face shape, eyes and eye color if visible, eyebrows, nose, skin tone, hairstyle and hair color, facial hair, glasses, apparent age and build.
- Describe the exact outfit: shirt/jacket type, collar, buttons, pockets, visible logos, exact colors, trousers, shoes, and accessories such as a watch, rings or bracelets.
- Be specific enough to reproduce the same person and the same clothing in every sprite.
- Ignore the background completely and never mention it.
- Do not use bullet points or line breaks. If a lower-body detail is not visible, infer the simplest neutral matching garment and describe it.

expression:
- Choose exactly one of these strings, copying it verbatim, based on the person's visible facial gesture:
  "fierce angry scowl", "manic joyful grin", "dizzy drunk goofy face",
  "wide-eyed terrified panic", "shocked jaw-drop surprise", "deadpan serious glare".
- The chosen expression will be used identically in all 180 frames.

Return JSON only."""


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", text))


def canonical_expression(value: str) -> str | None:
    """Normaliza variantes mínimas sin aceptar una expresión distinta."""
    if not value:
        return None
    normalized = " ".join(str(value).lower().strip().strip(".,;:!\"'").split())
    if normalized in EXPRESSIONS:
        return normalized

    aliases = {
        "angry": "fierce angry scowl",
        "fierce": "fierce angry scowl",
        "scowl": "fierce angry scowl",
        "manic": "manic joyful grin",
        "joyful": "manic joyful grin",
        "grin": "manic joyful grin",
        "dizzy": "dizzy drunk goofy face",
        "drunk": "dizzy drunk goofy face",
        "goofy": "dizzy drunk goofy face",
        "terrified": "wide-eyed terrified panic",
        "panic": "wide-eyed terrified panic",
        "shocked": "shocked jaw-drop surprise",
        "jaw-drop": "shocked jaw-drop surprise",
        "surprise": "shocked jaw-drop surprise",
        "deadpan": "deadpan serious glare",
        "serious": "deadpan serious glare",
        "glare": "deadpan serious glare",
    }
    if normalized in aliases:
        return aliases[normalized]

    matches = [option for option in EXPRESSIONS if option in normalized]
    if len(matches) == 1:
        return matches[0]
    for token, option in aliases.items():
        if re.search(rf"\b{re.escape(token)}\b", normalized):
            return option
    return None


# Términos que indican barba/bigote en la descripción de visión. Se revisan
# primero las negaciones para no convertir "no facial hair" en una orden de
# añadir barba.
_FACIAL_HAIR_TERMS = (
    "beard",
    "bearded",
    "goatee",
    "mustache",
    "moustache",
    "stubble",
    "facial hair",
    "sideburns",
    "chin strap",
)
_NO_FACIAL_HAIR_PHRASES = (
    "no facial hair",
    "without facial hair",
    "no beard",
    "without beard",
    "beardless",
    "clean-shaven",
    "clean shaven",
    "no mustache",
    "no moustache",
)
_NO_FACIAL_HAIR_RE = re.compile(
    r"\b(?:no|without|free of|lacks?)\b[^.;]{0,40}"
    r"\b(?:beard|bearded|goatee|mustache|moustache|stubble|facial hair|"
    r"sideburns|chin strap)\b",
    re.IGNORECASE,
)


def _has_facial_hair(appearance: str) -> bool:
    lowered = appearance.lower()
    if any(phrase in lowered for phrase in _NO_FACIAL_HAIR_PHRASES):
        return False
    if _NO_FACIAL_HAIR_RE.search(lowered):
        return False
    return any(term in lowered for term in _FACIAL_HAIR_TERMS)


def _facial_hair_clause(appearance: str) -> str:
    """Orden explícita para conservar o prohibir el vello facial."""
    if _has_facial_hair(appearance):
        return (
            "Keep the exact facial hair described above: same beard or mustache, "
            "same length and shape. "
        )
    return (
        "FACIAL HAIR: none at all. The face is completely clean-shaven with "
        "smooth skin. "
    )


def build_anchor_prompt(appearance: str, expression: str, has_reference: bool) -> str:
    if has_reference:
        reference = (
            "Use the supplied photograph ONLY as an identity, face, hair and costume "
            "reference. Rebuild the person as the game sprite; do not copy the photo "
            "background, pose, lighting or camera perspective. "
        )
    else:
        reference = (
            "Create the character from the written description; there is no photo to copy. "
        )
    return (
        f"{STYLE_LOCK}"
        "Create exactly ONE single full-body character sprite. This is an individual "
        "master character anchor, not a sprite sheet and not a grid. "
        f"{reference}"
        f"IDENTITY AND OUTFIT, MUST REMAIN EXACT: {appearance} "
        f"{_facial_hair_clause(appearance)} "
        "Do not change the person's sex, age, skin tone or body build. "
        f"CHARACTER EXPRESSION, IDENTICAL IN EVERY FRAME: {expression}. "
        "POSE: the character stands in a lateral three-quarter fighting guard, facing "
        "screen-right, knees soft, feet apart, both fists raised at chest height. "
        f"STYLE: {BASE_STYLE} "
        f"CLEAN COMPOSITION: one character only, centered, entire body from head to feet, "
        f"no cropping, about 88% of the frame height, flat uniform neutral gray {BG_HEX} "
        "background covering every other pixel. No shadow, no floor, no border, no text, "
        "no logo, no additional person, no duplicate limbs. Output one 512x512 sprite."
    )


def build_special_preview_prompt(appearance: str, expression: str) -> str:
    """Preview separado: la foto 2 inspira la pose; la identidad viene del análisis."""
    return (
        f"{STYLE_LOCK}"
        "Use the supplied photograph ONLY as a pose and attitude reference of the SAME person. "
        "Do not copy the photo background, lighting or exact pose. Strongly inspire a fun preview "
        "or victory pose from its gesture, arm position, lean and energy, adapted to the arcade "
        "sprite; it must not be an exact copy. "
        f"IDENTITY AND OUTFIT, MUST REMAIN EXACT: {appearance} "
        f"{_facial_hair_clause(appearance)} "
        f"CHARACTER EXPRESSION: {expression}. "
        "Create exactly ONE single full-body preview sprite, centered, entire body from head to "
        f"feet, about 88% of the frame height, flat uniform neutral gray {BG_HEX} background. "
        f"STYLE: {BASE_STYLE} "
        "No text, no logo, no floor, no shadow, no border, no extra people, no duplicate limbs. "
        "Output one 512x512 sprite."
    )


def build_sheet_prompt(
    sheet_number: int,
    frames: Sequence[Frame],
    appearance: str,
    expression: str,
    sheet_count: int = SHEET_COUNT,
) -> str:
    if len(frames) != FRAMES_PER_SHEET:
        raise ValueError("Una hoja debe contener exactamente 36 frames")

    rows: list[str] = []
    for row in range(SHEET_ROWS):
        cells: list[str] = []
        for col in range(SHEET_COLUMNS):
            frame = frames[row * SHEET_COLUMNS + col]
            cells.append(f"cell {col + 1}: {frame.pose}")
        rows.append(f"ROW {row + 1}: " + " | ".join(cells))
    frame_plan = "\n".join(rows)

    actions: list[str] = []
    for frame in frames:
        if not actions or actions[-1] != frame.anim_label:
            actions.append(frame.anim_label)

    return (
        f"{STYLE_LOCK}"
        f"Create sprite sheet {sheet_number} of {sheet_count} for the SAME character as "
        "the supplied anchor image. The anchor is the absolute visual reference: copy "
        "the exact face structure, eyes, eyebrows, nose, skin tone, hair, glasses, "
        "apparent age, body build, every clothing item, collar, buttons, "
        "pockets, logos, trousers, shoes, watch and accessories. Do not redesign, "
        "recast, rejuvenate, change the outfit, change the colors or change the body "
        "proportions.\n\n"
        f"IDENTITY AND OUTFIT: {appearance}\n"
        f"{_facial_hair_clause(appearance)} "
        "Do not change the person's sex, age, skin tone or body build.\n"
        f"EXPRESSION, IDENTICAL IN ALL 36 CELLS: {expression}.\n\n"
        f"OUTPUT FORMAT: one single square image exactly 1536x1536 pixels, divided into "
        "a strict invisible 6-column by 6-row grid of 36 equal cells, each cell exactly "
        "256x256 pixels. Reading order is left-to-right, top-to-bottom. Every cell must "
        "contain exactly one complete character in the described pose. There must be 36 distinct "
        "animation phases, not a repeated static pose. Each character is fully inside "
        "its own cell with a small margin; no body part crosses into another cell. Keep "
        "the same scale and camera in every cell. Grounded poses share an invisible foot "
        "baseline; airborne poses are clearly lifted but keep the same scale.\n\n"
        f"SHEET CONTENT: {' / '.join(actions)}.\n\n"
        "FRAME PLAN, TOP TO BOTTOM AND LEFT TO RIGHT:\n"
        f"{frame_plan}\n\n"
        f"STYLE: {BASE_STYLE}\n\n"
        "CRITICAL RULES:\n"
        f"- Every pixel outside the 36 characters is one perfectly flat uniform neutral "
        f"gray {BG_HEX}. No gradients, vignette, floor, horizon, scenery or shadows.\n"
        "- Do NOT draw visible grid lines, cell borders, dividers, gutters, labels, "
        "numbers, text, arrows, watermarks or UI. The 6x6 grid is implied only by even "
        "spacing and clean gray space.\n"
        "- Exactly one copy of the character per cell. No opponent, no clone, no "
        "afterimage, no motion blur, no duplicate limbs, no close-up, no portrait, no "
        "blank cell and no extra character.\n"
        "- Keep the exact same black outline weight, pixel size, cel-shading language, "
        "palette and expression in all 36 cells.\n"
        "- The character faces screen-right except where the pose explicitly says "
        "otherwise. Keep the face readable in every cell.\n"
        "- Small contained energy effects are allowed only for special moves; never "
        "allow an effect to cover the body or leave its cell.\n"
        f"- Output exactly 1536x1536 pixels, 6 columns x 6 rows, 36 cells, seed {IMAGE_SEED}."
    )


def build_batch_prompt(
    sheet_number: int,
    batch_number: int,
    frames: Sequence[Frame],
    appearance: str,
    expression: str,
    attempt: int = 1,
    grid_cols: int | None = None,
    grid_rows: int | None = None,
    batches_per_sheet: int | None = None,
    canvas_size: int | None = None,
    sheet_count: int | None = None,
) -> str:
    """Prompt dinámico para una cuadrícula configurable (4x3, 6x3, etc.)."""
    cols = grid_cols or BATCH_GRID_COLS
    rows = grid_rows or BATCH_GRID_ROWS
    batches = (
        batches_per_sheet
        if batches_per_sheet is not None
        else BATCHES_PER_SHEET
    )
    canvas = canvas_size or BATCH_CANVAS_SIZE
    total_sheets = sheet_count or SHEET_COUNT
    expected_count = cols * rows
    if len(frames) != expected_count:
        raise ValueError(
            f"Un lote {cols}x{rows} debe contener exactamente {expected_count} frames"
        )

    cells: list[str] = []
    for index, frame in enumerate(frames):
        row = index // cols + 1
        col = index % cols + 1
        cells.append(f"row {row}, column {col}: {frame.pose}")
    cell_plan = "\n".join(cells)

    retry_note = ""
    if attempt > 1:
        retry_note = (
            "The previous attempt had the wrong number or layout of characters. "
            f"This is a strict retry: exactly {expected_count} characters in "
            f"{cols} columns and {rows} rows.\n"
        )

    return (
        f"{STYLE_LOCK}"
        "NO TEXT AT ALL: no letters, numbers, frame codes, labels, captions, UI, "
        "watermarks or signatures anywhere in the image. Only the characters and "
        "the flat background. "
        f"LAYOUT LOCK: exactly {cols} columns by {rows} rows, "
        f"{expected_count} characters total. "
        f"{'Do not use 4 columns. ' if cols != 4 else ''}"
        f"Create a sprite batch for sheet {sheet_number} of {total_sheets}. This is batch "
        f"{batch_number} of {batches} with {expected_count} consecutive poses.\n"
        f"{retry_note}"
        "Use the supplied character anchor image as the ABSOLUTE identity and costume "
        "reference. Preserve the exact face, hair, glasses if present, skin tone, "
        "body build, shirt, collar, pockets, logo, trousers, shoes, watch, accessories "
        "and expression. Do not redesign or recolor anything.\n"
        "The anchor is ONLY an identity/costume reference. DO NOT copy its standing pose. "
        "Change the arms, torso and legs to match each described action. Never make all "
        f"the characters stand in the same guard or point a finger instead of attacking.\n\n"
        f"IDENTITY AND OUTFIT: {appearance}\n"
        f"{_facial_hair_clause(appearance)} "
        "Do not change the person's sex, age, skin tone or body build.\n"
        f"EXPRESSION, IDENTICAL IN ALL {expected_count}: {expression}.\n\n"
        "ACTIONS ARE MANDATORY: each cell must show its described motion clearly, with "
        "the limbs in the stated position. Attack frames must have an extended punch or "
        "kick, not an idle stance. All poses must be visibly different from each other.\n\n"
        f"LAYOUT: exactly {expected_count} full-body characters, arranged in exactly "
        f"{cols} COLUMNS by {rows} ROWS ({expected_count} cells). "
        "Do not use any other layout. Each character occupies its own imaginary cell. "
        "Leave clear empty background gutters between all columns and all rows. No "
        "character may touch or cross into a neighboring cell. Each character's entire "
        "head, torso, arms, legs and feet must be visible. Every character must have "
        "exactly the same body height, foot baseline and camera distance; never draw "
        "the second row smaller than the first row.\n\n"
        f"{expected_count} CONSECUTIVE POSES, reading left-to-right, top-to-bottom:\n"
        f"{cell_plan}\n\n"
        f"STYLE: {BASE_STYLE}\n\n"
        "STRICT CLEANUP RULES:\n"
        f"- The background is exactly the medium gray {BG_HEX} (RGB 128,128,128) "
        "everywhere outside the characters. It is NOT white, off-white, cream or beige.\n"
        f"- Flat uniform neutral gray background {BG_HEX} everywhere outside the "
        f"{expected_count} characters. No beige, cream or white background.\n"
        "- Absolutely no contact shadow, oval shadow under the feet, floor, horizon, "
        "scenery, vignette or gradient.\n"
        "- No visible grid lines, dividers, borders, labels, numbers, text, logos or UI.\n"
        "- One copy of the character per cell, no opponent, no clone, no afterimage, no "
        "motion blur, no duplicate limbs and no extra character.\n"
        "- Keep the same pixel size, black outline weight, cel shading, palette and "
        "camera scale in all poses.\n"
        "- Only small contained energy effects may appear in special moves, and they "
        "must stay inside their own cell.\n"
        f"- COUNT CHECK: exactly {expected_count} characters, {cols} per row.\n"
        f"- Output one square image, {canvas}x{canvas}, "
        f"{cols} columns by {rows} rows, exactly "
        f"{expected_count} characters, seed {IMAGE_SEED}."
    )


# ---------------------------------------------------------------------------
# Utilidades de archivos, imágenes y JSON
# ---------------------------------------------------------------------------


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: UP017


def local_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def slugify_person(stem: str, photo_hash: str) -> str:
    normalized = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", normalized).strip("._-").lower()
    value = re.sub(r"_+", "_", value)
    value = value[:80].rstrip("._-")
    return value or f"persona_{photo_hash[:8]}"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(1, 10_000):
        candidate = path.with_name(f"{path.stem}_{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise PipelineError(f"No se pudo encontrar un nombre libre para {path}")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def write_status(
    person: str,
    phase: str,
    message: str = "",
    progress: float | None = None,
    output: Path | None = None,
) -> None:
    """Escribe el estado para la app móvil. Nunca interrumpe el pipeline."""
    try:
        write_json(
            STATUS_FILE,
            {
                "person": person,
                "phase": phase,
                "message": message,
                "progress": progress,
                "output": str(output) if output is not None else None,
                "updated_utc": utc_now(),
            },
        )
    except OSError as exc:
        LOG.debug("No se pudo escribir el estado: %s", exc)


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/TTF/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def save_png_atomic(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp.png")
    try:
        image.save(temporary, format="PNG", compress_level=6)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)


def _manifest_scale(stage: Path) -> dict[str, Any] | None:
    path = stage / "scale.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def open_png(path: Path) -> Image.Image:
    try:
        with Image.open(path) as image:
            image.load()
            return image.copy()
    except (UnidentifiedImageError, OSError) as exc:
        raise PipelineError(f"PNG inválido: {path} ({exc})") from exc


def image_has_content(image: Image.Image, min_ratio: float = 0.0025) -> bool:
    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    non_background = np.any(np.abs(rgb - BG_RGB) > BG_TOLERANCE, axis=2)
    return float(non_background.mean()) >= min_ratio


def _border_background_color(rgb: np.ndarray, thickness: int = 4) -> np.ndarray:
    """Color dominante del borde de una celda; tolera fondos beige o grises."""
    border = np.concatenate(
        (
            rgb[0:thickness].reshape(-1, 3),
            rgb[-thickness:].reshape(-1, 3),
            rgb[:, 0:thickness].reshape(-1, 3),
            rgb[:, -thickness:].reshape(-1, 3),
        )
    )
    return np.median(border, axis=0).astype(np.int16)


def _flood_background_mask(rgb: np.ndarray, bg: np.ndarray, tolerance: int) -> np.ndarray:
    """Máscara booleana del fondo conectado a los bordes de la celda."""
    height, width, _ = rgb.shape
    color_distance = np.max(np.abs(rgb.astype(np.int16) - bg), axis=2)
    candidate = color_distance <= tolerance
    visited = np.zeros((height, width), dtype=bool)
    queue: deque[int] = deque()

    def seed(y: int, x: int) -> None:
        if candidate[y, x] and not visited[y, x]:
            visited[y, x] = True
            queue.append(y * width + x)

    for x in range(width):
        seed(0, x)
        seed(height - 1, x)
    for y in range(height):
        seed(y, 0)
        seed(y, width - 1)

    while queue:
        index = queue.popleft()
        y, x = divmod(index, width)
        if y > 0:
            ny, nx = y - 1, x
            if candidate[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append(ny * width + nx)
        if y + 1 < height:
            ny, nx = y + 1, x
            if candidate[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append(ny * width + nx)
        if x > 0:
            ny, nx = y, x - 1
            if candidate[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append(ny * width + nx)
        if x + 1 < width:
            ny, nx = y, x + 1
            if candidate[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append(ny * width + nx)
    return visited


def _flood_mask_from_seeds(
    candidate: np.ndarray,
    seeds: np.ndarray,
) -> np.ndarray:
    """Expande una máscara candidata solo desde píxeles semilla conectados."""
    height, width = candidate.shape
    visited = np.zeros((height, width), dtype=bool)
    queue: deque[int] = deque()
    ys, xs = np.where(candidate & seeds)
    for y, x in zip(ys.tolist(), xs.tolist()):
        visited[y, x] = True
        queue.append(y * width + x)
    while queue:
        index = queue.popleft()
        y, x = divmod(index, width)
        if y > 0 and candidate[y - 1, x] and not visited[y - 1, x]:
            visited[y - 1, x] = True
            queue.append((y - 1) * width + x)
        if y + 1 < height and candidate[y + 1, x] and not visited[y + 1, x]:
            visited[y + 1, x] = True
            queue.append((y + 1) * width + x)
        if x > 0 and candidate[y, x - 1] and not visited[y, x - 1]:
            visited[y, x - 1] = True
            queue.append(y * width + x - 1)
        if x + 1 < width and candidate[y, x + 1] and not visited[y, x + 1]:
            visited[y, x + 1] = True
            queue.append(y * width + x + 1)
    return visited


def _adjacent_to_mask(mask: np.ndarray) -> np.ndarray:
    adj = np.zeros_like(mask, dtype=bool)
    adj[1:, :] |= mask[:-1, :]
    adj[:-1, :] |= mask[1:, :]
    adj[:, 1:] |= mask[:, :-1]
    adj[:, :-1] |= mask[:, 1:]
    return adj


def _enclosed_background_holes(
    rgb: np.ndarray,
    bg: np.ndarray,
    exterior_bg: np.ndarray,
    close_tolerance: int = 8,
) -> np.ndarray:
    """Detecta huecos de fondo encerrados (ej. entre brazo y torso) sin morder ropa gris.

    Solo elimina una región interior plana de color de fondo si al menos el 72%
    de su borde inmediato está formado por contorno oscuro (luminancia <= 75),
    evitando perforar pantalones, zapatillas o camisas grises.
    """
    height, width, _ = rgb.shape
    distance = np.max(np.abs(rgb.astype(np.int16) - bg), axis=2)
    candidate = (~exterior_bg) & (distance <= close_tolerance)
    luminance = rgb.astype(np.int16).mean(axis=2)
    visited = np.zeros((height, width), dtype=bool)
    holes = np.zeros((height, width), dtype=bool)
    ys, xs = np.where(candidate)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        comp: list[tuple[int, int]] = []
        queue: deque[int] = deque([sy * width + sx])
        visited[sy, sx] = True
        border_total = 0
        border_dark = 0
        while queue:
            index = queue.popleft()
            y, x = divmod(index, width)
            comp.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < height and 0 <= nx < width:
                    if candidate[ny, nx]:
                        if not visited[ny, nx]:
                            visited[ny, nx] = True
                            queue.append(ny * width + nx)
                    elif not exterior_bg[ny, nx]:
                        border_total += 1
                        if luminance[ny, nx] <= 75:
                            border_dark += 1
        if (
            len(comp) >= 12
            and border_total > 0
            and (border_dark / border_total) >= 0.72
        ):
            for y, x in comp:
                holes[y, x] = True
    return holes


def _alpha_from_flat_background(
    rgb: np.ndarray,
    tolerance: int = BATCH_BG_TOLERANCE,
    close_tolerance: int = BATCH_BG_CLOSE_TOLERANCE,
) -> tuple[np.ndarray, np.ndarray]:
    """Separa el personaje de fondos planos y elimina sombras de contacto exteriores."""
    height, _width, _ = rgb.shape
    bg = _border_background_color(rgb)
    background = _flood_background_mask(rgb, bg, tolerance)
    # Solo borra huecos de fondo encerrados rodeados de contorno oscuro,
    # evitando perforar ropa o pantalones grises del personaje.
    background |= _enclosed_background_holes(
        rgb, bg, background, close_tolerance=min(close_tolerance, 8)
    )

    alpha = np.where(background, 0, 255).astype(np.uint8)
    foreground_y, _ = np.where(alpha > 0)
    if foreground_y.size == 0:
        return alpha, bg

    top = int(foreground_y.min())
    bottom = int(foreground_y.max())
    if bottom - top < 8:
        return alpha, bg

    y_grid = np.indices(alpha.shape)[0]
    top_band = y_grid <= max(6, int(height * 0.12))
    bottom_band = y_grid >= int(top + (bottom - top) * 0.58)
    rgb_i = rgb.astype(np.int16)
    chroma = rgb_i.max(axis=2) - rgb_i.min(axis=2)
    luminance = rgb_i.mean(axis=2)
    bg_luminance = float(bg.mean())
    shadow_like = (
        (alpha > 0)
        & (chroma <= 22)
        & (luminance >= 80)
        & (luminance <= min(bg_luminance - 8.0, 205.0))
        & (top_band | bottom_band)
    )
    # Solo elimina sombras conectadas al fondo exterior para no morder ropa gris.
    exterior_adj = _adjacent_to_mask(alpha == 0)
    alpha[_flood_mask_from_seeds(shadow_like, exterior_adj)] = 0
    return alpha, bg


def _remove_contact_shadow(
    rgb: np.ndarray,
    alpha: np.ndarray,
    bg: np.ndarray,
) -> np.ndarray:
    """Elimina sombras grises de contacto conectadas al exterior del personaje."""
    height, width = alpha.shape
    if height < 8 or width < 8:
        return alpha
    y_indices, _ = np.where(alpha > 0)
    if y_indices.size == 0:
        return alpha
    top = int(y_indices.min())
    bottom = int(y_indices.max())
    if bottom - top < 8:
        return alpha
    y_grid = np.indices(alpha.shape)[0]
    bottom_band = y_grid >= int(top + (bottom - top) * 0.58)
    rgb_i = rgb.astype(np.int16)
    chroma = rgb_i.max(axis=2) - rgb_i.min(axis=2)
    luminance = rgb_i.mean(axis=2)
    bg_luminance = float(bg.mean())
    shadow = (
        (alpha > 0)
        & bottom_band
        & (chroma <= 22)
        & (luminance >= 80)
        & (luminance <= min(bg_luminance - 8.0, 205.0))
    )
    alpha = alpha.copy()
    exterior_adj = _adjacent_to_mask(alpha == 0)
    alpha[_flood_mask_from_seeds(shadow, exterior_adj)] = 0
    return alpha


def _foreground_components(
    alpha: np.ndarray,
    max_side: int = 768,
) -> list[tuple[float, tuple[int, int, int, int]]]:
    """Etiqueta componentes conexas sobre una versión reducida de la máscara."""
    height, width = alpha.shape
    scale = min(1.0, max_side / float(max(height, width)))
    if scale < 1.0:
        small_width = max(1, round(width * scale))
        small_height = max(1, round(height * scale))
        small = np.asarray(
            Image.fromarray(alpha).resize(
                (small_width, small_height), Image.Resampling.NEAREST
            )
        )
    else:
        small_width, small_height = width, height
        small = alpha
    mask = small > 0
    visited = np.zeros((small_height, small_width), dtype=bool)
    total = float(small_width * small_height)
    components: list[tuple[float, tuple[int, int, int, int]]] = []

    for start_y in range(small_height):
        for start_x in range(small_width):
            start = start_y * small_width + start_x
            if not mask[start_y, start_x] or visited[start_y, start_x]:
                continue
            queue: deque[int] = deque([start])
            visited[start_y, start_x] = True
            area = 0
            min_x = max_x = start_x
            min_y = max_y = start_y
            while queue:
                index = queue.popleft()
                y, x = divmod(index, small_width)
                area += 1
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
                if y > 0:
                    ny, nx = y - 1, x
                    if mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        queue.append(ny * small_width + nx)
                if y + 1 < small_height:
                    ny, nx = y + 1, x
                    if mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        queue.append(ny * small_width + nx)
                if x > 0:
                    ny, nx = y, x - 1
                    if mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        queue.append(ny * small_width + nx)
                if x + 1 < small_width:
                    ny, nx = y, x + 1
                    if mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        queue.append(ny * small_width + nx)

            inverse = 1.0 / scale
            x0 = max(0, int(min_x * inverse))
            y0 = max(0, int(min_y * inverse))
            x1 = min(width - 1, int((max_x + 1) * inverse) - 1)
            y1 = min(height - 1, int((max_y + 1) * inverse) - 1)
            components.append((area / total, (x0, y0, x1, y1)))
    return components


def _clean_frame_artifacts(image: Image.Image) -> Image.Image:
    """Elimina motas y restos de texto pequeños sin tocar el personaje."""
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8).copy()
    alpha = rgba[:, :, 3]
    height, width = alpha.shape
    visited = np.zeros((height, width), dtype=bool)
    remove: list[tuple[int, int]] = []

    for start_y in range(height):
        for start_x in range(width):
            if alpha[start_y, start_x] == 0 or visited[start_y, start_x]:
                continue
            queue: deque[int] = deque([start_y * width + start_x])
            visited[start_y, start_x] = True
            points: list[tuple[int, int]] = []
            colors: list[np.ndarray] = []
            while queue:
                index = queue.popleft()
                y, x = divmod(index, width)
                points.append((y, x))
                colors.append(rgba[y, x, :3])
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = y + dy, x + dx
                    if (
                        0 <= ny < height
                        and 0 <= nx < width
                        and alpha[ny, nx] > 0
                        and not visited[ny, nx]
                    ):
                        visited[ny, nx] = True
                        queue.append(ny * width + nx)
            area = len(points)
            if area > 80:
                continue
            if area <= 12:
                remove.extend(points)
                continue
            mean_color = np.mean(colors, axis=0)
            chroma = float(mean_color.max() - mean_color.min())
            luminance = float(mean_color.mean())
            # Restos de texto/etiquetas: pequeños, grises y oscuros.
            if chroma < 25.0 and luminance < 200.0:
                remove.extend(points)

    for y, x in remove:
        rgba[y, x] = 0
    return Image.fromarray(rgba, "RGBA")


def _group_characters_to_grid(
    characters: Sequence[tuple[float, tuple[int, int, int, int]]],
    columns: int,
    rows: int,
    label: str,
) -> list[tuple[float, tuple[int, int, int, int]]]:
    """Ordena componentes en filas y columnas sin asumir una rejilla fija."""
    expected = columns * rows
    if len(characters) != expected:
        raise BatchLayoutError(
            f"{label}: {len(characters)} personajes para una rejilla "
            f"{columns}x{rows} ({expected} esperados)."
        )
    ordered_by_y = sorted(
        characters,
        key=lambda item: (item[1][1] + item[1][3]) / 2,
    )
    if rows == 1:
        groups = [list(ordered_by_y)]
    else:
        centers = [(bbox[1] + bbox[3]) / 2 for _, bbox in ordered_by_y]
        gaps = [
            (centers[index + 1] - centers[index], index + 1)
            for index in range(len(centers) - 1)
        ]
        split_indices = sorted(
            index for _, index in sorted(gaps, reverse=True)[: rows - 1]
        )
        groups = []
        previous = 0
        for split in split_indices + [len(ordered_by_y)]:
            groups.append(list(ordered_by_y[previous:split]))
            previous = split
        if any(len(group) != columns for group in groups):
            sizes = ", ".join(str(len(group)) for group in groups)
            raise BatchLayoutError(
                f"{label}: no se pudo agrupar en {rows} filas de {columns}: {sizes}."
            )
        for previous_group, current_group in pairwise(groups):
            previous_bottom = max(bbox[3] for _, bbox in previous_group)
            current_top = min(bbox[1] for _, bbox in current_group)
            height_reference = max(
                max(bbox[3] - bbox[1] + 1 for _, bbox in previous_group),
                max(bbox[3] - bbox[1] + 1 for _, bbox in current_group),
            )
            if current_top < previous_bottom - 0.20 * height_reference:
                raise BatchLayoutError(
                    f"{label}: las filas se solapan verticalmente demasiado."
                )

    ordered: list[tuple[float, tuple[int, int, int, int]]] = []
    for group in groups:
        group.sort(key=lambda item: (item[1][0] + item[1][2]) / 2)
        ordered.extend(group)
    return ordered


def _render_crop_to_frame(crop: Image.Image, scale: float) -> Image.Image:
    """Aplica una escala global y coloca el recorte en una celda 256x256."""
    if crop.width <= 0 or crop.height <= 0:
        raise BatchLayoutError("Recorte de personaje vacío")
    scale = max(scale, 0.001)
    if crop.width * scale > 244.0:
        scale = 244.0 / crop.width
    if crop.height * scale > 240.0:
        scale = 240.0 / crop.height
    new_width = max(1, round(crop.width * scale))
    new_height = max(1, round(crop.height * scale))
    scaled = crop.resize((new_width, new_height), Image.Resampling.BOX)
    array = np.asarray(scaled, dtype=np.uint8).copy()
    solid = array[:, :, 3] >= 96
    array[~solid] = 0
    array[solid, 3] = 255
    scaled = Image.fromarray(array, "RGBA")
    scaled = _clean_frame_artifacts(scaled)
    canvas = Image.new("RGBA", (CELL_SIZE, CELL_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(
        scaled,
        ((CELL_SIZE - new_width) // 2, CELL_SIZE - 8 - new_height),
    )
    return canvas


def _quantize_rgba(image: Image.Image, colors: int) -> Image.Image:
    """Limita la paleta sin perder el canal alfa."""
    alpha = image.getchannel("A")
    flattened = Image.new("RGB", image.size, tuple(int(value) for value in BG_RGB))
    flattened.paste(image.convert("RGB"), mask=alpha)
    quantized = flattened.quantize(
        colors=colors,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    ).convert("RGB")
    result = quantized.convert("RGBA")
    result.putalpha(alpha.point(lambda value: 255 if value >= 96 else 0))
    return result


def _add_sprite_outline(image: Image.Image) -> Image.Image:
    """Contorno exterior de 1 px, como los sprites de CPS-2/Marvel vs. Capcom."""
    mask = image.getchannel("A").point(lambda value: 255 if value >= 96 else 0)
    dilated = mask.filter(ImageFilter.MaxFilter(3))
    outline = Image.new("RGBA", image.size, (16, 16, 20, 255))
    outline.putalpha(dilated)
    result = Image.new("RGBA", image.size, (0, 0, 0, 0))
    result.alpha_composite(outline)
    result.alpha_composite(image)
    return result


def _pixelate_frame(image: Image.Image) -> Image.Image:
    """Aplica paleta limitada y contorno sin suavizar el sprite original."""
    if not PIXEL_ART_ENABLED:
        return image
    if PIXEL_ART_SIZE > 0:
        size = max(32, min(PIXEL_ART_SIZE, image.width))
        small = image.resize((size, size), Image.Resampling.BOX)
        result = _quantize_rgba(small, max(8, PIXEL_ART_COLORS))
        result = result.resize(image.size, Image.Resampling.NEAREST)
    elif PIXEL_ART_COLORS > 0:
        result = _quantize_rgba(image, PIXEL_ART_COLORS)
    else:
        result = image
    if PIXEL_ART_OUTLINE:
        result = _add_sprite_outline(result)
    return result


def _pixelate_anchor(image: Image.Image) -> Image.Image:
    """Acabado pixel-art para el ancla 512x512 (bloques de 2x2)."""
    if not PIXEL_ART_ENABLED:
        return image
    size = max(64, image.width // 2)
    small = image.convert("RGB").resize((size, size), Image.Resampling.NEAREST)
    anchor_colors = PIXEL_ART_COLORS if PIXEL_ART_COLORS > 0 else 32
    quantized = small.quantize(
        colors=max(8, anchor_colors),
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    ).convert("RGB")
    return quantized.resize(image.size, Image.Resampling.NEAREST)


def normalize_square(image: Image.Image, size: int, label: str) -> Image.Image:
    if image.mode != "RGB":
        image = image.convert("RGB")
    if image.size != (size, size):
        LOG.warning(
            "%s: la API devolvió %sx%s; se normaliza a %sx%s para cumplir el contrato.",
            label,
            image.width,
            image.height,
            size,
            size,
        )
        image = image.resize((size, size), Image.Resampling.LANCZOS)
    return image


def prepare_photo_for_api(path: Path) -> bytes:
    """Foto compacta y orientada para visión y como referencia de identidad."""
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source)
            image.load()
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=92, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise PipelineError(f"No se pudo leer la foto {path}: {exc}") from exc


def wait_for_stable_image(
    path: Path,
    timeout: float = 120.0,
    settle: float = 2.0,
    poll: float = 0.4,
) -> None:
    """Espera a que el archivo deje de cambiar y Pillow pueda abrirlo completo."""
    started = time.monotonic()
    last_signature: tuple[int, int] | None = None
    stable_since = time.monotonic()
    invalid_verified = False

    while True:
        if not path.exists():
            raise PipelineError(f"La foto desapareció antes de procesarse: {path}")
        try:
            stat = path.stat()
        except OSError:
            time.sleep(poll)
            continue

        if stat.st_size <= 0:
            last_signature = None
            stable_since = time.monotonic()
        else:
            signature = (stat.st_size, stat.st_mtime_ns)
            now = time.monotonic()
            if signature != last_signature:
                last_signature = signature
                stable_since = now
                invalid_verified = False
            elif now - stable_since >= settle:
                try:
                    with Image.open(path) as image:
                        image.verify()
                    with Image.open(path) as image:
                        image.load()
                    return
                except (UnidentifiedImageError, OSError):
                    # Puede ser un archivo aún escribiéndose: reinicia el margen.
                    stable_since = now
                    invalid_verified = True

        if time.monotonic() - started > timeout:
            suffix = " (la imagen sigue siendo ilegible)" if invalid_verified else ""
            raise PipelineError(
                f"Tiempo de espera agotado para que la foto termine de guardarse: "
                f"{path.name}{suffix}"
            )
        time.sleep(poll)


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", cleaned):
        try:
            value, _ = decoder.raw_decode(cleaned[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("La respuesta no contiene un objeto JSON válido")


def validate_analysis_payload(
    payload: dict[str, Any],
) -> tuple[Analysis | None, list[str]]:
    issues: list[str] = []
    appearance = payload.get("appearance")
    expression_raw = payload.get("expression")

    if not isinstance(appearance, str) or not appearance.strip():
        issues.append("falta la clave appearance o no es texto")
    else:
        appearance = " ".join(appearance.split())
        count = word_count(appearance)
        if not 60 <= count <= 75:
            issues.append(
                f"appearance tiene {count} palabras; el contrato exige entre 60 y 75"
            )
    if not isinstance(expression_raw, str) or not expression_raw.strip():
        issues.append("falta la clave expression o no es texto")
        expression = None
    else:
        expression = canonical_expression(expression_raw)
        if expression is None:
            issues.append(
                f"expression '{expression_raw}' no es una de las seis opciones permitidas"
            )

    if issues:
        return None, issues
    return Analysis(appearance=appearance, expression=expression), []


@dataclass(frozen=True)
class Analysis:
    appearance: str
    expression: str


def response_error(response: requests.Response) -> tuple[str, str]:
    code = ""
    message = ""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            code = str(error.get("code") or "")
            message = str(error.get("message") or error.get("detail") or "")
        elif error:
            message = str(error)
        if not message:
            message = str(payload.get("message") or payload.get("detail") or "")
    if not message:
        message = response.text[:500].strip() or response.reason or "sin detalle"
    return code, " ".join(message.split())[:700]


def ensure_http_ok(response: requests.Response, service: str) -> None:
    if 200 <= response.status_code < 300:
        return
    code, detail = response_error(response)
    raise APIError(service, response.status_code, detail, code)


def retry_after_seconds(response: requests.Response) -> float | None:
    header = response.headers.get("Retry-After")
    if not header:
        return None
    try:
        return max(0.0, float(header))
    except ValueError:
        return None


def http_request(
    session: requests.Session,
    method: str,
    url: str,
    *,
    label: str,
    attempts: int = 5,
    base_delay: float = 1.5,
    max_delay: float = 60.0,
    timeout: tuple[float, float] | float = (15.0, 300.0),
    rate_gate: RateLimitGate | None = None,
    **kwargs: Any,
) -> requests.Response:
    """Petición con reintentos exponenciales para red, 429 y errores 5xx."""
    retry_statuses = {408, 425, 429, 500, 502, 503, 504}
    last_network_error: requests.RequestException | None = None

    for attempt in range(1, attempts + 1):
        if rate_gate is not None:
            rate_gate.wait()
        try:
            response = session.request(method, url, timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            last_network_error = exc
            if attempt >= attempts:
                break
            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
            delay *= random.uniform(0.85, 1.15)
            LOG.warning(
                "%s: error de red (%s). Reintento %d/%d en %.1f s.",
                label,
                exc.__class__.__name__,
                attempt + 1,
                attempts,
                delay,
            )
            time.sleep(delay)
            continue

        if response.status_code == 429 and rate_gate is not None:
            pause_for = retry_after_seconds(response)
            if pause_for is None:
                pause_for = min(base_delay * (2 ** (attempt - 1)), max_delay)
            rate_gate.pause(min(pause_for, max_delay))

        if response.status_code in retry_statuses and attempt < attempts:
            server_wait = retry_after_seconds(response)
            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
            delay *= random.uniform(0.85, 1.15)
            if server_wait is not None:
                delay = max(delay, min(server_wait, max_delay))
            if rate_gate is not None and response.status_code == 429:
                rate_gate.pause(delay)
            LOG.warning(
                "%s: HTTP %d. Reintento %d/%d en %.1f s.",
                label,
                response.status_code,
                attempt + 1,
                attempts,
                delay,
            )
            response.close()
            time.sleep(delay)
            continue

        if response.status_code in retry_statuses:
            LOG.error(
                "%s: HTTP %d después de %d intentos.",
                label,
                response.status_code,
                attempts,
            )
        return response

    detail = last_network_error.__class__.__name__ if last_network_error else "desconocido"
    raise APIError(
        label,
        0,
        f"No se pudo completar la petición tras {attempts} intentos ({detail}).",
    ) from last_network_error


# ---------------------------------------------------------------------------
# Cliente de visión (OpenCode Go / DeepSeek)
# ---------------------------------------------------------------------------


class VisionClient:
    def __init__(self, api_key: str) -> None:
        if not api_key.strip():
            raise ConfigError("OPENCODE_GO_KEY está vacía.")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {api_key.strip()}",
                "User-Agent": VISION_USER_AGENT,
                "x-opencode-session": VISION_SESSION,
            }
        )

    def _chat(
        self,
        messages: list[dict[str, Any]],
        label: str,
        max_tokens: int = VISION_MAX_TOKENS,
    ) -> str:
        payload: dict[str, Any] = {
            "model": VISION_MODEL,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "stream": False,
            "response_format": {"type": "json_object"},
        }
        response = http_request(
            self.session,
            "POST",
            VISION_ENDPOINT,
            label=label,
            attempts=5,
            base_delay=1.5,
            timeout=(15.0, 240.0),
            json=payload,
        )

        # Algunos proxies no aceptan response_format. Se reintenta una vez sin
        # parámetros opcionales antes de declarar el fallo.
        if response.status_code == 400:
            LOG.warning(
                "%s: la API rechazó parámetros opcionales; reintentando sin "
                "response_format/temperature.",
                label,
            )
            retry_payload = dict(payload)
            retry_payload.pop("response_format", None)
            retry_payload.pop("temperature", None)
            response = http_request(
                self.session,
                "POST",
                VISION_ENDPOINT,
                label=f"{label} (sin JSON mode)",
                attempts=5,
                base_delay=1.5,
                timeout=(15.0, 240.0),
                json=retry_payload,
            )

        ensure_http_ok(response, "OpenCode Go")
        try:
            data = response.json()
        except ValueError as exc:
            raise AnalysisError("OpenCode Go devolvió una respuesta que no es JSON.") from exc

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise AnalysisError(f"OpenCode Go no devolvió choices: {str(data)[:300]}")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            finish_reason = choices[0].get("finish_reason")
            usage = data.get("usage") or {}
            completion_tokens = usage.get("completion_tokens", "?")
            reasoning_tokens = (usage.get("completion_tokens_details") or {}).get(
                "reasoning_tokens", "?"
            )
            refusal = message.get("refusal")

            next_limit = next(
                (limit for limit in VISION_TOKEN_LADDER if limit > max_tokens),
                None,
            )
            if finish_reason == "length" and next_limit is not None:
                LOG.warning(
                    "%s: contenido vacío porque el razonamiento agotó max_tokens=%d "
                    "(completion=%s, reasoning=%s). Reintentando con max_tokens=%d.",
                    label,
                    max_tokens,
                    completion_tokens,
                    reasoning_tokens,
                    next_limit,
                )
                return self._chat(
                    messages,
                    f"{label} (reintento por longitud)",
                    max_tokens=next_limit,
                )

            detail = (
                f"finish_reason={finish_reason}, completion_tokens={completion_tokens}, "
                f"reasoning_tokens={reasoning_tokens}"
            )
            raise AnalysisError(
                "OpenCode Go devolvió contenido vacío"
                + (f" (refusal: {refusal})" if refusal else "")
                + f" [{detail}]."
            )
        return content

    def analyze(self, jpeg_bytes: bytes) -> Analysis:
        data_url = "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes).decode()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": VISION_PROMPT},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ]
        raw = self._chat(messages, "análisis de rasgos")

        analysis, issues = self._try_validate(raw)
        if analysis is not None:
            return analysis

        LOG.warning("El análisis no cumple el contrato: %s", "; ".join(issues))
        previous = raw
        for repair_attempt in (1, 2):
            repair_prompt = (
                "Your previous response violated the strict output contract.\n"
                f"Issues: {'; '.join(issues)}.\n\n"
                f"Previous response:\n{previous[:6000]}\n\n"
                "Rewrite it and return ONLY a valid JSON object with exactly two keys: "
                '"appearance" and "expression". The appearance must be an English '
                "paragraph of exactly 60 to 75 words (target: 66 words) that preserves "
                "every facial and clothing detail from the previous response and does "
                "not mention the background. The expression must be copied verbatim "
                "from one of these six options: "
                + ", ".join(f'"{value}"' for value in EXPRESSIONS)
                + ".\nNo markdown, no commentary, no extra keys."
            )
            raw = self._chat(
                [
                    {"role": "system", "content": VISION_SYSTEM_PROMPT},
                    {"role": "user", "content": repair_prompt},
                ],
                f"reparación de análisis {repair_attempt}/2",
            )
            analysis, issues = self._try_validate(raw)
            if analysis is not None:
                LOG.info("Análisis corregido en el intento %d/2.", repair_attempt)
                return analysis
            LOG.warning(
                "Reparación %d/2 insuficiente: %s",
                repair_attempt,
                "; ".join(issues),
            )
            previous = raw

        raise AnalysisError(
            "DeepSeek no produjo el JSON contractual tras dos reparaciones: "
            + "; ".join(issues)
        )

    @staticmethod
    def _try_validate(raw: str) -> tuple[Analysis | None, list[str]]:
        try:
            payload = extract_json_object(raw)
        except ValueError as exc:
            return None, [str(exc)]
        return validate_analysis_payload(payload)


# ---------------------------------------------------------------------------
# Cliente de Pollinations
# ---------------------------------------------------------------------------


class PollinationsClient:
    def __init__(
        self,
        api_key: str,
        upload_references: bool,
        rate_gate: RateLimitGate | None = None,
    ) -> None:
        if not api_key.strip():
            raise ConfigError("POLLINATIONS_API_KEY está vacía.")
        self.api_key = api_key.strip()
        self.upload_references = upload_references
        self.rate_gate = rate_gate
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "feria-sprites-agent/1.0", "Accept": "image/*, application/json"}
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def upload_reference(
        self,
        data: bytes,
        filename: str,
        content_type: str,
    ) -> str | None:
        """Sube una referencia para poder usar image=<URL>. Si falla, devuelve None."""
        if not self.upload_references:
            return None
        try:
            response = http_request(
                self.session,
                "POST",
                POLLINATIONS_MEDIA_UPLOAD,
                label="subida de referencia",
                attempts=4,
                base_delay=1.2,
                timeout=(15.0, 180.0),
                rate_gate=self.rate_gate,
                headers=self._headers(),
                params={"safe": "privacy"},
                files={"file": (filename, data, content_type)},
            )
            if response.status_code >= 400:
                code, detail = response_error(response)
                LOG.warning(
                    "No se pudo subir la referencia (HTTP %d%s): %s. "
                    "Se usará la vía Base64 directa.",
                    response.status_code,
                    f" {code}" if code else "",
                    detail[:300],
                )
                return None
            payload = response.json()
            url = payload.get("url") if isinstance(payload, dict) else None
            if not isinstance(url, str) or not url.startswith("https://"):
                LOG.warning(
                    "La subida de referencia no devolvió una URL válida; "
                    "se usará Base64 directo."
                )
                return None
            LOG.info("Referencia visual subida a Pollinations (URL temporal no listada).")
            return url
        except (APIError, ValueError) as exc:
            LOG.warning("Subida de referencia fallida: %s. Se usará Base64 directo.", exc)
            return None

    def generate_image(
        self,
        *,
        prompt: str,
        width: int,
        height: int,
        model: str,
        label: str,
        seed: int = IMAGE_SEED,
        reference_url: str | None = None,
        reference_bytes: bytes | None = None,
        reference_mime: str = "image/png",
    ) -> Image.Image:
        """Usa /image/{prompt} con image=URL; cae a POST si hace falta."""
        if reference_url:
            try:
                return self._get_image(
                    prompt=prompt,
                    width=width,
                    height=height,
                    seed=seed,
                    model=model,
                    reference_url=reference_url,
                    label=label,
                )
            except URLTooLongError:
                LOG.warning(
                    "%s: el prompt no cabe en una URL; se usa POST "
                    "/v1/images/generations.",
                    label,
                )
                try:
                    return self._post_generation(
                        prompt=prompt,
                        width=width,
                        height=height,
                        seed=seed,
                        model=model,
                        reference_url=reference_url,
                        label=f"{label} (POST)",
                    )
                except APIError as exc:
                    if reference_bytes is None or exc.status not in (400, 413, 422):
                        raise
                    LOG.warning(
                        "%s: POST con image=URL falló (%s); se usa la referencia "
                        "directa en Base64.",
                        label,
                        exc,
                    )
            except APIError as exc:
                if exc.status in (401, 402) or exc.code in {
                    "content_policy_violation",
                    "content_blocked",
                    "INSUFFICIENT_BALANCE",
                    "KEY_BUDGET_EXHAUSTED",
                }:
                    raise
                if reference_bytes is None:
                    raise
                LOG.warning(
                    "%s: fallo con image=URL (%s); se intenta la referencia directa "
                    "en Base64.",
                    label,
                    exc,
                )

        if reference_bytes:
            return self._post_edit(
                prompt=prompt,
                width=width,
                height=height,
                seed=seed,
                model=model,
                reference_bytes=reference_bytes,
                reference_mime=reference_mime,
                label=f"{label} (edits)",
            )

        if reference_url:
            return self._post_generation(
                prompt=prompt,
                width=width,
                height=height,
                seed=seed,
                model=model,
                reference_url=reference_url,
                label=f"{label} (POST)",
            )

        try:
            return self._get_image(
                prompt=prompt,
                width=width,
                height=height,
                seed=seed,
                model=model,
                reference_url=None,
                label=label,
            )
        except URLTooLongError:
            LOG.warning(
                "%s: el prompt no cabe en una URL; se usa POST /v1/images/generations.",
                label,
            )
            return self._post_generation(
                prompt=prompt,
                width=width,
                height=height,
                seed=seed,
                model=model,
                reference_url=None,
                label=f"{label} (POST)",
            )

    def _get_image(
        self,
        *,
        prompt: str,
        width: int,
        height: int,
        seed: int,
        model: str,
        reference_url: str | None,
        label: str,
    ) -> Image.Image:
        url = f"{POLLINATIONS_BASE}/image/{quote(prompt, safe='')}"
        params: dict[str, Any] = {
            "model": model,
            "width": width,
            "height": height,
            "seed": seed,
        }
        if reference_url:
            params["image"] = reference_url

        response = http_request(
            self.session,
            "GET",
            url,
            label=label,
            attempts=5,
            base_delay=2.0,
            timeout=(20.0, 600.0),
            rate_gate=self.rate_gate,
            headers=self._headers(),
            params=params,
        )
        if response.status_code in (414, 431):
            raise URLTooLongError(f"{label}: URL demasiado larga (HTTP 414/431)")
        ensure_http_ok(response, "Pollinations")
        content_type = response.headers.get("Content-Type", "").split(";")[0].lower()
        try:
            return self._decode_image(response.content, content_type, label)
        except ImageGenerationError:
            if not content_type.startswith("image/"):
                raise ImageGenerationError(
                    f"{label}: Pollinations devolvió {content_type or 'sin tipo'} "
                    f"en vez de una imagen."
                )
            raise

    def _post_generation(
        self,
        *,
        prompt: str,
        width: int,
        height: int,
        seed: int,
        model: str,
        reference_url: str | None,
        label: str,
    ) -> Image.Image:
        body: dict[str, Any] = {
            "prompt": prompt,
            "model": model,
            "n": 1,
            "size": f"{width}x{height}",
            "seed": seed,
            "response_format": "b64_json",
            "output_format": "png",
        }
        if reference_url:
            body["image"] = reference_url
        return self._post_image_json("/v1/images/generations", body, label)

    def _post_edit(
        self,
        *,
        prompt: str,
        width: int,
        height: int,
        seed: int,
        model: str,
        reference_bytes: bytes,
        reference_mime: str,
        label: str,
    ) -> Image.Image:
        data_url = (
            f"data:{reference_mime};base64,"
            + base64.b64encode(reference_bytes).decode("ascii")
        )
        body: dict[str, Any] = {
            "prompt": prompt,
            "image": data_url,
            "model": model,
            "n": 1,
            "size": f"{width}x{height}",
            "seed": seed,
            "response_format": "b64_json",
            "output_format": "png",
        }
        return self._post_image_json("/v1/images/edits", body, label)

    def _post_image_json(self, endpoint: str, body: dict[str, Any], label: str) -> Image.Image:
        response = http_request(
            self.session,
            "POST",
            f"{POLLINATIONS_BASE}{endpoint}",
            label=label,
            attempts=5,
            base_delay=2.0,
            timeout=(20.0, 600.0),
            rate_gate=self.rate_gate,
            headers={**self._headers(), "Content-Type": "application/json"},
            json=body,
        )
        ensure_http_ok(response, "Pollinations")
        try:
            payload = response.json()
        except ValueError as exc:
            raise ImageGenerationError(
                f"{label}: respuesta JSON inválida de Pollinations."
            ) from exc

        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise ImageGenerationError(
                f"{label}: Pollinations no devolvió data[0]: {str(payload)[:300]}"
            )
        item = data[0]
        encoded = item.get("b64_json")
        if isinstance(encoded, str) and encoded.strip():
            if encoded.startswith("data:") and "," in encoded:
                encoded = encoded.split(",", 1)[1]
            try:
                raw = base64.b64decode(encoded)
            except (ValueError, TypeError) as exc:
                raise ImageGenerationError(
                    f"{label}: base64 de imagen inválido."
                ) from exc
            return self._decode_image(raw, item.get("media_type", ""), label)

        url = item.get("url")
        if isinstance(url, str) and url.startswith("https://"):
            download = http_request(
                self.session,
                "GET",
                url,
                label=f"{label} (descarga)",
                attempts=3,
                base_delay=1.0,
                timeout=(15.0, 180.0),
                rate_gate=self.rate_gate,
            )
            ensure_http_ok(download, "media Pollinations")
            return self._decode_image(
                download.content,
                download.headers.get("Content-Type", ""),
                label,
            )
        raise ImageGenerationError(f"{label}: respuesta sin b64_json ni URL.")

    @staticmethod
    def _decode_image(raw: bytes, content_type: str, label: str) -> Image.Image:
        try:
            with Image.open(io.BytesIO(raw)) as image:
                image.load()
                if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    background = Image.new(
                        "RGB", rgba.size, tuple(int(value) for value in BG_RGB)
                    )
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    return background
                return image.convert("RGB")
        except (UnidentifiedImageError, OSError) as exc:
            raise ImageGenerationError(
                f"{label}: bytes de imagen inválidos "
                f"({content_type or 'tipo desconocido'}, {len(raw)} bytes)."
            ) from exc


# ---------------------------------------------------------------------------
# Configuración y procesamiento de una persona
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:
    opencode_key: str
    pollinations_key: str
    upload_references: bool
    keep_raw_batches: bool = True

    @classmethod
    def from_env(cls) -> Settings:
        missing: list[str] = []
        opencode = os.environ.get("OPENCODE_GO_KEY", "").strip()
        pollinations = os.environ.get("POLLINATIONS_API_KEY", "").strip()
        if not opencode:
            missing.append("OPENCODE_GO_KEY")
        if not pollinations:
            missing.append("POLLINATIONS_API_KEY")
        if missing:
            raise ConfigError(
                "Faltan variables de entorno: "
                + ", ".join(missing)
                + f". Copia {ROOT / '.env.example'} a {ROOT / '.env'} y completa las claves."
            )
        upload_raw = os.environ.get("POLLINATIONS_UPLOAD_REFERENCES", "1").strip().lower()
        upload = upload_raw not in {"0", "false", "no", "off", "n"}
        return cls(
            opencode_key=opencode,
            pollinations_key=pollinations,
            upload_references=upload,
            keep_raw_batches=KEEP_RAW_BATCHES,
        )


class FairSpritePipeline:
    def __init__(self, settings: Settings, force: bool = False) -> None:
        self.settings = settings
        self.force = force
        self.catalog = NORMAL_CATALOG
        self.vision = VisionClient(settings.opencode_key)
        self.pollinations = PollinationsClient(
            settings.pollinations_key,
            settings.upload_references,
        )

    def process_photo(
        self,
        source: Path | PhotoJob,
        preview_source: Path | None = None,
    ) -> Path:
        started = time.monotonic()
        job = source if isinstance(source, PhotoJob) else PhotoJob(source, preview_source)
        self.catalog = COMPACT_CATALOG if job.compact else NORMAL_CATALOG
        catalog = self.catalog
        source = job.source.expanduser().resolve()
        preview_source = job.preview
        wait_for_stable_image(source)

        photo_hash = sha256_file(source)
        person = job.person or slugify_person(source.stem, photo_hash)
        final_dir = SPRITES_SALIDA / person
        log_queue_position = ""
        write_status(person, "queued", "Foto recibida", 0.0)

        LOG.info("=" * 78)
        LOG.info(
            "PERSONA: %s | archivo: %s | catálogo: %s (%d frames, %d hojas)%s",
            person,
            source.name,
            catalog.name,
            catalog.total_frames,
            catalog.sheet_count,
            log_queue_position,
        )
        LOG.info("=" * 78)

        if not self.force and self._output_is_complete(final_dir, photo_hash):
            LOG.info(
                "[SKIP] Ya existe una salida completa para esta misma foto (%s). "
                "No se gastan llamadas a la API.",
                person,
            )
            write_status(
                person,
                "done",
                "Salida existente reutilizada",
                1.0,
                final_dir,
            )
            self._archive_source(job)
            return final_dir

        # La foto compacta se usa tanto para visión como para el modelo de imágenes.
        photo_bytes = prepare_photo_for_api(source)
        stage = self._prepare_stage(person, photo_hash)

        try:
            write_status(person, "analyzing", "Analizando rasgos y vestuario", 0.05)
            LOG.info("[1/4] Analizando rasgos, vestuario y expresión con %s…", VISION_MODEL)
            analysis = self._get_analysis(stage, photo_bytes)
            LOG.info(
                "[1/4] Expresión fijada: %s (%d palabras de apariencia).",
                analysis.expression,
                word_count(analysis.appearance),
            )
            write_status(person, "analyzing", "Rasgos analizados", 0.15)

            write_status(person, "anchor", "Generando sprite ancla", 0.18)
            LOG.info("[2/4] Generando sprite ancla %dx%d…", ANCHOR_SIZE, ANCHOR_SIZE)
            anchor_path = self._get_anchor(stage, analysis, photo_bytes)
            LOG.info("[2/4] Ancla lista: %s", relative(anchor_path))
            write_status(person, "anchor", "Ancla lista", 0.30)

            write_status(
                person,
                "generating",
                f"Generando {catalog.sheet_count} hojas",
                0.35,
            )

            LOG.info(
                "[3/4] Generando %d lotes %dx%d (%d hojas × %d lotes), "
                "concurrencia %d, y recortando los %d personajes…",
                catalog.sheet_count * BATCHES_PER_SHEET,
                BATCH_GRID_COLS,
                BATCH_GRID_ROWS,
                catalog.sheet_count,
                BATCHES_PER_SHEET,
                BATCH_CONCURRENCY,
                catalog.total_frames,
            )
            sheet_paths = self._get_sheets(stage, analysis, anchor_path)
            self._apply_size_corrections(stage / "frames")
            # Las hojas se recomponen con los frames ya corregidos.
            for sheet_index in range(catalog.sheet_count):
                self._compose_clean_sheet(
                    stage / "frames",
                    sheet_index,
                    stage / "hojas" / f"hoja_{sheet_index + 1:02d}.png",
                )
            LOG.info(
                "[3/4] Las %d hojas limpias están compuestas con tamaños corregidos.",
                catalog.sheet_count,
            )
            write_status(
                person,
                "generating",
                f"{catalog.sheet_count} hojas compuestas",
                0.85,
            )

            write_status(person, "assembling", "Montando frames y atlas", 0.90)
            LOG.info(
                "[4/4] Montando los %d frames y el atlas maestro…",
                catalog.total_frames,
            )
            self._assemble(stage, person, source, photo_hash, analysis, anchor_path, sheet_paths)
            if not self.settings.keep_raw_batches:
                self._discard_raw_batches(stage)
            self._finalize(stage, final_dir, person, source, photo_hash)
            self._package_output(person)
            if preview_source is not None and preview_source.exists():
                self._generate_special_preview(
                    final_dir, person, analysis, preview_source
                )
            write_status(person, "done", "Set publicado", 1.0, final_dir)
        except Exception as exc:
            write_status(
                person,
                "error",
                f"{type(exc).__name__}: {str(exc)[:400]}",
                None,
            )
            LOG.error(
                "El trabajo de %s queda en %s para poder reanudarlo. "
                "La foto permanece en fotos_entrada.",
                person,
                relative(stage),
            )
            raise

        elapsed = time.monotonic() - started
        minutes, seconds = divmod(int(elapsed), 60)
        LOG.info(
            "[OK] %s completado en %dm %02ds. %d frames + master %dx%d.",
            person,
            minutes,
            seconds,
            catalog.total_frames,
            catalog.master_width,
            catalog.master_height,
        )
        LOG.info("     Frames : %s", relative(final_dir / "frames"))
        LOG.info("     Atlas  : %s", relative(final_dir / catalog.master_name))
        self._archive_source(job)
        return final_dir

    def _prepare_stage(self, person: str, photo_hash: str) -> Path:
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        suffix = "_compact" if self.catalog.compact else ""
        stage = WORK_DIR / f"{person}_{photo_hash[:12]}{suffix}"
        if self.force and stage.exists():
            shutil.rmtree(stage)
        if stage.exists():
            LOG.info("Reanudando trabajo previo desde %s", relative(stage))
        stage.mkdir(parents=True, exist_ok=True)
        return stage

    def _output_is_complete(self, final_dir: Path, photo_hash: str) -> bool:
        run_file = final_dir / "run.json"
        if not run_file.exists():
            return False
        try:
            run = json.loads(run_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not run.get("completed") or run.get("photo_sha256") != photo_hash:
            return False
        if run.get("catalog", "full") != self.catalog.name:
            return False

        catalog = self.catalog
        frames = sorted((final_dir / "frames").glob("frame_*.png"))
        master = final_dir / catalog.master_name
        if len(frames) != catalog.total_frames or not master.exists():
            return False
        try:
            with Image.open(master) as image:
                return image.size == (catalog.master_width, catalog.master_height)
        except (UnidentifiedImageError, OSError):
            return False

    def _get_analysis(self, stage: Path, photo_bytes: bytes) -> Analysis:
        cache_path = stage / "analysis.json"
        if cache_path.exists() and not self.force:
            try:
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                analysis, issues = validate_analysis_payload(payload)
                if analysis is not None:
                    LOG.info("Reutilizando análisis válido en caché.")
                    return analysis
                LOG.warning("Análisis en caché inválido (%s); se regenera.", issues)
            except (OSError, ValueError):
                LOG.warning("Análisis en caché ilegible; se regenera.")

        analysis = self.vision.analyze(photo_bytes)
        write_json(
            cache_path,
            {
                "appearance": analysis.appearance,
                "expression": analysis.expression,
                "model": VISION_MODEL,
                "created_utc": utc_now(),
                "word_count": word_count(analysis.appearance),
            },
        )
        return analysis

    def _anchor_reference(self, stage: Path, anchor_path: Path) -> Path:
        """Crea una copia pixel-art del ancla para que los lotes copien el estilo."""
        if not (PIXEL_ART_ENABLED and PIXEL_ART_ANCHOR_REF):
            return anchor_path
        reference_path = stage / "anchor_ref.png"
        try:
            if (
                reference_path.exists()
                and reference_path.stat().st_mtime >= anchor_path.stat().st_mtime
            ):
                return reference_path
            anchor = open_png(anchor_path)
            save_png_atomic(_pixelate_anchor(anchor), reference_path)
            LOG.info(
                "Referencia de estilo pixel-art para los lotes: %s",
                relative(reference_path),
            )
        except (OSError, PipelineError) as exc:
            LOG.warning("No se pudo crear la referencia pixel-art: %s", exc)
            return anchor_path
        return reference_path

    def _get_anchor(self, stage: Path, analysis: Analysis, photo_bytes: bytes) -> Path:
        anchor_path = stage / "anchor.png"
        if anchor_path.exists() and not self.force:
            try:
                image = open_png(anchor_path)
                if image.size == (ANCHOR_SIZE, ANCHOR_SIZE) and image_has_content(image):
                    LOG.info("Reutilizando ancla 512x512 en caché.")
                    return self._anchor_reference(stage, anchor_path)
            except PipelineError:
                pass
            LOG.warning("Ancla en caché inválida; se regenera.")

        photo_url: str | None = None
        if self.settings.upload_references:
            photo_url = self.pollinations.upload_reference(
                photo_bytes, "referencia.jpg", "image/jpeg"
            )

        prompt = build_anchor_prompt(
            analysis.appearance,
            analysis.expression,
            has_reference=True,
        )
        image: Image.Image | None = None
        try:
            LOG.info(
                "Ancla: modelo=%s, seed=%d, referencia=%s.",
                IMAGE_MODEL,
                IMAGE_SEED,
                "image=URL" if photo_url else "Base64 directo",
            )
            image = self.pollinations.generate_image(
                prompt=prompt,
                width=ANCHOR_SIZE,
                height=ANCHOR_SIZE,
                model=IMAGE_MODEL,
                label="ancla 512x512",
                seed=IMAGE_SEED,
                reference_url=photo_url,
                reference_bytes=photo_bytes,
                reference_mime="image/jpeg",
            )
            image = normalize_square(image, ANCHOR_SIZE, "ancla")
            if not image_has_content(image):
                LOG.warning("El ancla de %s salió prácticamente vacía.", IMAGE_MODEL)
                image = None
        except APIError as exc:
            if exc.status in (401, 402):
                raise
            LOG.warning("%s no pudo crear el ancla: %s", IMAGE_MODEL, exc)
        except ImageGenerationError as exc:
            LOG.warning("El ancla de %s no se pudo decodificar: %s", IMAGE_MODEL, exc)

        if image is None:
            LOG.warning(
                "Se activa el fallback permitido: modelo=%s con descripción detallada.",
                FLUX_MODEL,
            )
            flux_prompt = build_anchor_prompt(
                analysis.appearance,
                analysis.expression,
                has_reference=False,
            )
            image = self.pollinations.generate_image(
                prompt=flux_prompt,
                width=ANCHOR_SIZE,
                height=ANCHOR_SIZE,
                model=FLUX_MODEL,
                label="ancla 512x512 (flux)",
                seed=IMAGE_SEED,
            )
            image = normalize_square(image, ANCHOR_SIZE, "ancla (flux)")
            if not image_has_content(image):
                raise ImageGenerationError("El ancla generada está vacía.")

        save_png_atomic(image, anchor_path)
        LOG.info("Ancla guardada: %s", relative(anchor_path))
        return self._anchor_reference(stage, anchor_path)

    def _files_ready(
        self,
        directory: Path,
        first_number: int,
        count: int,
        size: tuple[int, int] | None,
    ) -> bool:
        for number in range(first_number, first_number + count):
            path = directory / f"frame_{number:03d}.png"
            if not path.exists():
                return False
            try:
                with Image.open(path) as image:
                    if image.mode != "RGBA":
                        return False
                    if size is not None and image.size != size:
                        return False
            except (UnidentifiedImageError, OSError):
                return False
        return True

    def _frames_ready(self, frames_dir: Path, first_frame: int, count: int) -> bool:
        return self._files_ready(
            frames_dir, first_frame, count, (CELL_SIZE, CELL_SIZE)
        )

    def _crops_ready(self, crops_dir: Path, first_frame: int) -> bool:
        return self._files_ready(crops_dir, first_frame, BATCH_FRAMES, None)

    def _extract_batch_characters(
        self,
        image: Image.Image,
        batch_frames: Sequence[Frame],
        label: str,
        grid_cols: int | None = None,
        grid_rows: int | None = None,
    ) -> list[Image.Image]:
        """Encuentra expected_count personajes y devuelve recortes RGBA crudos."""
        cols = grid_cols or BATCH_GRID_COLS
        rows = grid_rows or BATCH_GRID_ROWS
        expected_count = cols * rows
        if len(batch_frames) != expected_count:
            raise BatchLayoutError(
                f"{label}: el lote no tiene {expected_count} frames."
            )
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        height, width, _ = rgb.shape
        if width < 600 or height < 600:
            raise BatchLayoutError(f"{label}: imagen demasiado pequeña ({width}x{height})")
        if abs(width - height) > max(20, int(max(width, height) * 0.08)):
            raise BatchLayoutError(
                f"{label}: se esperaba un lote cuadrado y llegó {width}x{height}"
            )

        alpha, bg = _alpha_from_flat_background(rgb)
        components = _foreground_components(alpha)
        characters: list[tuple[float, tuple[int, int, int, int]]] = []
        for area_fraction, bbox in components:
            bbox_height = bbox[3] - bbox[1] + 1
            bbox_width = bbox[2] - bbox[0] + 1
            if area_fraction < 0.0025:
                continue
            # Una pose tumbada es ancha y baja: no se puede filtrar solo por altura.
            if bbox_height < height * 0.14 and bbox_width < width * 0.14:
                continue
            characters.append((area_fraction, bbox))

        if len(characters) != expected_count:
            raise BatchLayoutError(
                f"{label}: se detectaron {len(characters)} personajes grandes; "
                f"se esperaban exactamente {expected_count}."
            )

        ordered = _group_characters_to_grid(
            characters,
            cols,
            rows,
            label,
        )

        # Validación de layout antes de recortar: bordes, escala y solapes.
        # El solape de bboxes no es una prueba de fallo por sí solo; se tolera
        # hasta un 10 % y solo se rechaza si es severo (>35 % o IoU >20 %).
        upright_heights = [
            y1 - y0 + 1
            for _, (x0, y0, x1, y1) in ordered
            if (x1 - x0 + 1) <= (y1 - y0 + 1) * 1.25
        ]
        median_upright = (
            float(np.median(upright_heights)) if upright_heights else 0.0
        )
        for index, (_area, (x0, y0, x1, y1)) in enumerate(ordered):
            if x0 <= 1 or x1 >= width - 2 or y0 <= 1 or y1 >= height - 2:
                raise BatchLayoutError(
                    f"{label}: el personaje {index + 1} toca el borde del lienzo "
                    f"(bbox {x0},{y0},{x1},{y1}); layout rechazado."
                )
            if median_upright > 0:
                bbox_height = y1 - y0 + 1
                bbox_width = x1 - x0 + 1
                if (
                    bbox_width <= bbox_height * 1.25
                    and bbox_height < median_upright * 0.55
                ):
                    raise BatchLayoutError(
                        f"{label}: el personaje {index + 1} es demasiado pequeño "
                        f"({bbox_width}x{bbox_height} vs mediana "
                        f"{median_upright:.0f}); layout rechazado."
                    )
            for other_index, (_oarea, (ox0, oy0, ox1, oy1)) in enumerate(
                ordered[index + 1 :], start=index + 2
            ):
                ix0 = max(x0, ox0)
                iy0 = max(y0, oy0)
                ix1 = min(x1, ox1)
                iy1 = min(y1, oy1)
                if ix1 < ix0 or iy1 < iy0:
                    continue
                intersection = (ix1 - ix0 + 1) * (iy1 - iy0 + 1)
                area_a = (x1 - x0 + 1) * (y1 - y0 + 1)
                area_b = (ox1 - ox0 + 1) * (oy1 - oy0 + 1)
                ratio = intersection / min(area_a, area_b)
                iou = intersection / (area_a + area_b - intersection)
                if ratio > 0.35 or iou > 0.20:
                    raise BatchLayoutError(
                        f"{label}: solape severo entre personajes {index + 1} y "
                        f"{other_index} (ratio {ratio:.0%}, IoU {iou:.0%}); "
                        "layout rechazado."
                    )
                if ratio > 0.10:
                    LOG.warning(
                        "%s: solape moderado entre personajes %d y %d "
                        "(ratio %.0f%%, IoU %.0f%%); se conserva para QA.",
                        label,
                        index + 1,
                        other_index,
                        ratio * 100,
                        iou * 100,
                    )

        figures: list[Image.Image] = []
        for index, (_area, (x0, y0, x1, y1)) in enumerate(ordered):
            bbox_height = y1 - y0 + 1
            bbox_width = x1 - x0 + 1
            if bbox_width < width * 0.04 or (
                bbox_height < height * 0.14 and bbox_width < width * 0.14
            ):
                raise BatchLayoutError(
                    f"{label}: el personaje {index + 1} tiene una silueta incompleta."
                )

            crop_rgb = rgb[y0 : y1 + 1, x0 : x1 + 1]
            crop_alpha = _remove_contact_shadow(
                crop_rgb,
                alpha[y0 : y1 + 1, x0 : x1 + 1],
                bg,
            )
            shadow_y, shadow_x = np.where(crop_alpha > 0)
            if shadow_y.size < 600:
                raise BatchLayoutError(
                    f"{label}: el personaje {index + 1} quedó vacío tras limpiar sombras."
                )
            local_y0, local_y1 = shadow_y.min(), shadow_y.max()
            local_x0, local_x1 = shadow_x.min(), shadow_x.max()
            local_height = local_y1 - local_y0 + 1
            local_width = local_x1 - local_x0 + 1
            if local_height < height * 0.12 and local_width < width * 0.12:
                raise BatchLayoutError(
                    f"{label}: el personaje {index + 1} quedó incompleto "
                    "tras limpiar sombras."
                )
            padding = 3
            local_y0 = max(0, int(local_y0) - padding)
            local_x0 = max(0, int(local_x0) - padding)
            local_y1 = min(crop_alpha.shape[0] - 1, int(local_y1) + padding)
            local_x1 = min(crop_alpha.shape[1] - 1, int(local_x1) + padding)
            rgba = np.dstack(
                (
                    crop_rgb[local_y0 : local_y1 + 1, local_x0 : local_x1 + 1],
                    crop_alpha[local_y0 : local_y1 + 1, local_x0 : local_x1 + 1],
                )
            )
            figures.append(Image.fromarray(rgba, "RGBA"))

        if len(figures) != expected_count:
            raise BatchLayoutError(
                f"{label}: no se obtuvieron {expected_count} poses."
            )
        return figures

    def _frame_scale_for_crop(
        self, number: int, crop: Image.Image
    ) -> tuple[float, str]:
        """Escala cada pose a una altura coherente, sin depender de la fila del lote."""
        catalog = self.catalog
        frame = catalog.frame_by_number.get(number)
        if frame is None:
            raise PipelineError(f"No existe el frame F{number:03d}.")
        horizontal = frame.anim_id in HORIZONTAL_ANIMATIONS or (
            frame.anim_id == "wake_up" and crop.width >= crop.height * 1.25
        )
        if horizontal:
            return (
                max(HORIZONTAL_TARGET_PX / max(crop.width, crop.height), 0.01),
                "horizontal",
            )
        animation = catalog.animation_by_id.get(frame.anim_id)
        relative = frame.number - animation.start if animation else -1
        target = FRAME_HEIGHT_TARGETS.get(frame.anim_id, {}).get(
            relative, UPRIGHT_TARGET_PX
        )
        mode = "crouch" if target < 200.0 else "upright"
        return max(target / crop.height, 0.01), mode

    @staticmethod
    def _body_features(
        image: Image.Image,
    ) -> tuple[np.ndarray, float, float, tuple[int, int, int, int]] | None:
        """Descriptor de silueta del cuerpo, sin efectos de energía."""
        array = np.asarray(image.convert("RGBA"))
        red = array[..., 0].astype(np.int16)
        green = array[..., 1].astype(np.int16)
        blue = array[..., 2].astype(np.int16)
        visible = array[..., 3] > 96
        energy = ((red > 190) & (green > 190) & (blue > 190)) | (
            (green > 175) & (blue > 175) & (red < 170)
        )
        body = visible & ~energy
        ys, xs = np.where(body)
        if ys.size == 0:
            return None
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        width = x1 - x0 + 1
        height = y1 - y0 + 1
        crop = body[y0 : y1 + 1, x0 : x1 + 1]
        small = np.asarray(
            Image.fromarray((crop * 255).astype(np.uint8)).resize(
                (BODY_SILHOUETTE_GRID, BODY_SILHOUETTE_GRID),
                Image.Resampling.BOX,
            )
        ) > 127
        return (
            small.astype(np.float32).ravel(),
            width / height,
            float(crop.mean()),
            (x0, y0, x1, y1),
        )

    @staticmethod
    def _face_bbox(image: Image.Image) -> tuple[int, int, int] | None:
        """Devuelve (ancho, alto, área) de la cara, o None si no la encuentra."""
        array = np.asarray(image.convert("RGBA"))
        red = array[..., 0].astype(np.int16)
        green = array[..., 1].astype(np.int16)
        blue = array[..., 2].astype(np.int16)
        visible = array[..., 3] > 96
        skin = (
            visible
            & (red > 95)
            & (green > 45)
            & (blue < 135)
            & (red > green + 12)
            & (green > blue + 3)
        )
        for _ in range(2):
            grown = skin.copy()
            grown[1:, :] |= skin[:-1, :]
            grown[:-1, :] |= skin[1:, :]
            grown[:, 1:] |= skin[:, :-1]
            grown[:, :-1] |= skin[:, 1:]
            skin = grown
        height, width = skin.shape
        seen = np.zeros_like(skin, dtype=bool)
        best: tuple[int, int, int, int, int] | None = None
        for y in range(height):
            for x in range(width):
                if not skin[y, x] or seen[y, x]:
                    continue
                queue = deque([(y, x)])
                seen[y, x] = True
                ys: list[int] = []
                xs: list[int] = []
                while queue:
                    cy, cx = queue.popleft()
                    ys.append(cy)
                    xs.append(cx)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if (
                            0 <= ny < height
                            and 0 <= nx < width
                            and skin[ny, nx]
                            and not seen[ny, nx]
                        ):
                            seen[ny, nx] = True
                            queue.append((ny, nx))
                if len(ys) < 120:
                    continue
                candidate = (min(ys), min(xs), max(ys), max(xs), len(ys))
                if best is None or candidate[0] < best[0] or (
                    candidate[0] == best[0] and candidate[4] > best[4]
                ):
                    best = candidate
        if best is None:
            return None
        y0, x0, y1, x1, area = best
        return x1 - x0 + 1, y1 - y0 + 1, area

    def _normalize_frame_proportions(self, frames_dir: Path) -> None:
        """Escala cada frame contra el frame de referencia de su clase de pose.

        La clase se elige automáticamente por similitud de silueta contra la
        biblioteca REFERENCE_POSES y, cuando la cara es visible, se verifica
        frame por frame midiendo la cabeza contra la del frame 1. La clase
        solo queda como respaldo para poses con la cara tapada.
        """
        catalog = self.catalog
        references: list[
            tuple[
                int,
                str,
                tuple[np.ndarray, float, float, tuple[int, int, int, int]],
            ]
        ] = []
        for number, pose_class in catalog.reference_poses:
            path = frames_dir / f"frame_{number:03d}.png"
            if not path.exists():
                continue
            features = self._body_features(open_png(path))
            if features is not None:
                references.append((number, pose_class, features))
        if not references:
            return

        # Cabeza de referencia: la del frame 1 (celda 1,1 de hoja 1).
        reference_face: float | None = None
        first_path = frames_dir / "frame_001.png"
        if first_path.exists():
            face = self._face_bbox(open_png(first_path))
            if face is not None:
                face_w, face_h, face_area = face
                if (
                    28 <= face_w <= 60
                    and 40 <= face_h <= 70
                    and 0.5 <= face_w / face_h <= 1.4
                    and 800 <= face_area <= 2800
                ):
                    reference_face = float(max(face_w, face_h))

        counts: dict[str, int] = {}
        adjusted = 0
        head_verified = 0
        for number in range(1, catalog.total_frames + 1):
            path = frames_dir / f"frame_{number:03d}.png"
            if not path.exists():
                return
            image = open_png(path)
            features = self._body_features(image)
            if features is None:
                continue
            descriptor, aspect, fill, bbox = features
            best: tuple[float, str] | None = None
            for _ref_number, pose_class, ref in references:
                ref_descriptor, ref_aspect, ref_fill, _ = ref
                distance = (
                    np.mean((descriptor - ref_descriptor) ** 2)
                    + 0.6 * (aspect - ref_aspect) ** 2
                    + 0.6 * (fill - ref_fill) ** 2
                )
                if best is None or distance < best[0]:
                    best = (distance, pose_class)
            if best is None:
                continue
            pose_class = best[1]
            target = POSE_TARGET_PX[pose_class]
            frame = catalog.frame_by_number.get(number)
            animation = catalog.animation_by_id.get(frame.anim_id) if frame else None
            relative = frame.number - animation.start if animation else -1
            map_target = (
                FRAME_HEIGHT_TARGETS.get(frame.anim_id, {}).get(relative)
                if frame and animation
                else None
            )
            if map_target is not None:
                target = map_target
            x0, y0, x1, y1 = bbox
            body_width = x1 - x0 + 1
            body_height = y1 - y0 + 1
            horizontal = pose_class in HORIZONTAL_POSE_CLASSES
            if not horizontal and reference_face is not None:
                face = self._face_bbox(image)
                if face is not None:
                    face_w, face_h, face_area = face
                    face_ratio = face_w / face_h
                    face_height_ratio = face_h / body_height
                    face_area_ratio = face_area / (body_width * body_height)
                    if (
                        0.15 <= face_height_ratio <= 0.35
                        and 0.55 <= face_ratio <= 0.95
                        and 0.01 <= face_area_ratio <= 0.08
                    ):
                        # Verificación por frame: la cabeza debe medir lo
                        # mismo que la del frame 1. La clase solo queda como
                        # respaldo cuando la cara está tapada.
                        head_height = body_height * (
                            reference_face / max(face_w, face_h)
                        )
                        target = max(150.0, min(250.0, head_height))
                        head_verified += 1
            reference_size = (
                max(body_width, body_height) if horizontal else body_height
            )
            factor = target / reference_size
            if abs(factor - 1.0) < 0.005:
                counts[pose_class] = counts.get(pose_class, 0) + 1
                continue
            new_width = max(1, round(image.width * factor))
            new_height = max(1, round(image.height * factor))
            scaled = image.resize(
                (new_width, new_height), Image.Resampling.NEAREST
            )
            body_center_x = (x0 + x1 + 1) / 2.0 * factor
            body_bottom = (y1 + 1) * factor
            canvas = Image.new("RGBA", (CELL_SIZE, CELL_SIZE), (0, 0, 0, 0))
            canvas.alpha_composite(
                scaled,
                (
                    round(CELL_SIZE / 2 - body_center_x),
                    round(CELL_SIZE - 3 - body_bottom),
                ),
            )
            canvas.save(path, format="PNG", compress_level=6)
            counts[pose_class] = counts.get(pose_class, 0) + 1
            adjusted += 1
        LOG.info(
            "Proporciones por referencia: %d frames ajustados, %d verificados "
            "por cabeza (%s).",
            adjusted,
            head_verified,
            ", ".join(f"{name}={count}" for name, count in sorted(counts.items())),
        )

    def _finalize_frames_from_crops(self, stage: Path) -> None:
        """Normaliza cada pose y escribe los frames finales 256x256."""
        crops_dir = stage / "crops"
        frames_dir = stage / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        expected = [
            f"frame_{number:03d}.png"
            for number in range(1, self.catalog.total_frames + 1)
        ]
        actual = sorted(path.name for path in crops_dir.glob("frame_*.png"))
        if actual != expected:
            missing = sorted(set(expected) - set(actual))
            raise PipelineError(
                "No se pueden finalizar los frames: faltan recortes "
                + ", ".join(missing[:8])
            )

        entries: list[dict[str, Any]] = []
        for number in range(1, self.catalog.total_frames + 1):
            crop = open_png(crops_dir / f"frame_{number:03d}.png")
            scale, mode = self._frame_scale_for_crop(number, crop)
            frame = _render_crop_to_frame(crop, scale)
            frame = _pixelate_frame(frame)
            frame.save(
                frames_dir / f"frame_{number:03d}.png",
                format="PNG",
                compress_level=6,
            )
            entries.append(
                {
                    "frame": f"F{number:03d}",
                    "mode": mode,
                    "crop_height": crop.height,
                    "scale": round(scale, 6),
                }
            )

        write_json(
            stage / "scale.json",
            {
                "mode": "per_frame",
                "target_height_px": int(UPRIGHT_TARGET_PX),
                "crouch_target_height_px": 166,
                "horizontal_target_px": int(HORIZONTAL_TARGET_PX),
                "frame_targets": FRAME_HEIGHT_TARGETS,
                "max_width_px": 244,
                "max_height_px": 240,
                "pixel_art": {
                    "enabled": PIXEL_ART_ENABLED,
                    "size": PIXEL_ART_SIZE,
                    "colors": PIXEL_ART_COLORS,
                    "outline": PIXEL_ART_OUTLINE,
                },
                "anchor_pixelated": False,
                "frames": entries,
            },
        )
        shutil.rmtree(crops_dir, ignore_errors=True)
        LOG.info(
            "Escala por frame: %d poses normalizadas (226 px de pie, "
            "166 px agachado, 220 px horizontal).",
            self.catalog.total_frames,
        )

    def _compose_clean_sheet(
        self,
        frames_dir: Path,
        sheet_index: int,
        output_path: Path,
    ) -> None:
        sheet = Image.new("RGB", (SHEET_SIZE, SHEET_SIZE), tuple(int(v) for v in BG_RGB))
        first_frame = sheet_index * FRAMES_PER_SHEET + 1
        for local_index in range(FRAMES_PER_SHEET):
            frame_number = first_frame + local_index
            frame = open_png(frames_dir / f"frame_{frame_number:03d}.png")
            if frame.size != (CELL_SIZE, CELL_SIZE):
                raise BatchLayoutError(
                    f"frame {frame_number:03d} mide {frame.size}, se esperaba 256x256"
                )
            x = (local_index % SHEET_COLUMNS) * CELL_SIZE
            y = (local_index // SHEET_COLUMNS) * CELL_SIZE
            sheet.paste(frame, (x, y), frame)
        save_png_atomic(sheet, output_path)

    def _generate_batch_worker(
        self,
        *,
        sheet_index: int,
        batch_index: int,
        global_batch_number: int,
        batch_frames: Sequence[Frame],
        raw_path: Path,
        crops_dir: Path,
        anchor_url: str | None,
        anchor_bytes: bytes,
        analysis: Analysis,
        rate_gate: RateLimitGate,
        grid_cols: int | None = None,
        grid_rows: int | None = None,
        batches_per_sheet: int | None = None,
        canvas_size: int | None = None,
    ) -> str:
        """Genera un lote o reutiliza su caché y escribe recortes crudos."""
        cols = grid_cols or BATCH_GRID_COLS
        rows = grid_rows or BATCH_GRID_ROWS
        frames_per_batch = cols * rows
        batches = (
            batches_per_sheet
            if batches_per_sheet is not None
            else BATCHES_PER_SHEET
        )
        canvas = canvas_size or BATCH_CANVAS_SIZE
        sheet_number = sheet_index + 1
        batch_number = batch_index + 1
        label = (
            f"hoja {sheet_number}/{self.catalog.sheet_count} "
            f"lote {batch_number}/{batches}"
        )
        first_frame = batch_frames[0].number
        last_frame = batch_frames[-1].number

        if raw_path.exists():
            try:
                cached_image = open_png(raw_path)
                cached_figures = self._extract_batch_characters(
                    cached_image,
                    batch_frames,
                    f"{label} (lote cacheado)",
                    grid_cols=cols,
                    grid_rows=rows,
                )
            except PipelineError as cache_exc:
                LOG.warning(
                    "%s: no se pudo reutilizar el lote cacheado (%s); se regenera.",
                    label,
                    cache_exc,
                )
            else:
                for frame, figure in zip(batch_frames, cached_figures):
                    figure.save(
                        crops_dir / f"frame_{frame.number:03d}.png",
                        format="PNG",
                        compress_level=6,
                    )
                LOG.info(
                    "[Hoja %d/%d] Lote %d/%d reutilizado desde caché.",
                    sheet_number,
                    self.catalog.sheet_count,
                    batch_number,
                    batches,
                )
                return label

        client = PollinationsClient(
            self.settings.pollinations_key,
            upload_references=False,
            rate_gate=rate_gate,
        )
        try:
            for attempt in range(1, BATCH_MAX_ATTEMPTS + 1):
                started = time.monotonic()
                image: Image.Image | None = None
                attempt_prompt = build_batch_prompt(
                    sheet_number,
                    batch_number,
                    batch_frames,
                    analysis.appearance,
                    analysis.expression,
                    attempt=attempt,
                    grid_cols=cols,
                    grid_rows=rows,
                    batches_per_sheet=batches,
                    canvas_size=canvas,
                    sheet_count=self.catalog.sheet_count,
                )
                try:
                    LOG.info(
                        "[Hoja %d/%d] Lote %d/%d | F%03d-F%03d | "
                        "generando %d poses %dx%d…",
                        sheet_number,
                        self.catalog.sheet_count,
                        batch_number,
                        batches,
                        first_frame,
                        last_frame,
                        frames_per_batch,
                        cols,
                        rows,
                    )
                    image = client.generate_image(
                        prompt=attempt_prompt,
                        width=canvas,
                        height=canvas,
                        model=IMAGE_MODEL,
                        label=f"{label} intento {attempt}",
                        seed=IMAGE_SEED,
                        reference_url=anchor_url,
                        reference_bytes=anchor_bytes,
                        reference_mime="image/png",
                    )
                    if image.width < 600 or image.height < 600:
                        raise BatchLayoutError(
                            f"{label}: la API devolvió una imagen demasiado pequeña "
                            f"({image.width}x{image.height})"
                        )
                    save_png_atomic(image, raw_path)
                    figures = self._extract_batch_characters(
                        image,
                        batch_frames,
                        f"{label} intento {attempt}",
                        grid_cols=cols,
                        grid_rows=rows,
                    )
                except (BatchLayoutError, ImageGenerationError) as exc:
                    if attempt < BATCH_MAX_ATTEMPTS:
                        failed_path = raw_path.with_name(
                            f"{raw_path.stem}_fallo_{attempt}.png"
                        )
                        try:
                            if image is not None:
                                save_png_atomic(image, failed_path)
                        except OSError as save_exc:
                            LOG.debug(
                                "No se pudo guardar el lote fallido: %s", save_exc
                            )
                        LOG.warning("%s rechazado: %s", label, exc)
                        continue
                    raise

                for frame, figure in zip(batch_frames, figures):
                    figure.save(
                        crops_dir / f"frame_{frame.number:03d}.png",
                        format="PNG",
                        compress_level=6,
                    )
                LOG.info(
                    "[Hoja %d/%d] Lote %d/%d OK en %.1f s.",
                    sheet_number,
                    self.catalog.sheet_count,
                    batch_number,
                    batches,
                    time.monotonic() - started,
                )
                return label
        finally:
            client.session.close()

        raise BatchLayoutError(f"{label}: no se pudo generar un lote válido")

    def _generate_sheet_with_grid(
        self,
        *,
        stage: Path,
        sheet_index: int,
        grid_cols: int,
        grid_rows: int,
        analysis: Analysis,
        anchor_url: str | None,
        anchor_bytes: bytes,
        rate_gate: RateLimitGate,
    ) -> None:
        """Genera una hoja completa con un grid concreto. Lanza si falla."""
        frames_per_batch = grid_cols * grid_rows
        batches_per_sheet = FRAMES_PER_SHEET // frames_per_batch
        crops_dir = stage / "crops"
        batches_dir = stage / "lotes"
        specs: list[tuple[int, Sequence[Frame], Path, int]] = []
        for batch_index in range(batches_per_sheet):
            first = (
                sheet_index * FRAMES_PER_SHEET
                + batch_index * frames_per_batch
            )
            batch_frames = self.catalog.frames[first : first + frames_per_batch]
            global_batch = (
                sheet_index * batches_per_sheet + batch_index + 1
            )
            raw_path = batches_dir / (
                f"lote_{grid_cols}x{grid_rows}_{global_batch:02d}.png"
            )
            specs.append((batch_index, batch_frames, raw_path, global_batch))

        def run(spec: tuple[int, Sequence[Frame], Path, int]) -> str:
            batch_index, batch_frames, raw_path, global_batch = spec
            return self._generate_batch_worker(
                sheet_index=sheet_index,
                batch_index=batch_index,
                global_batch_number=global_batch,
                batch_frames=batch_frames,
                raw_path=raw_path,
                crops_dir=crops_dir,
                anchor_url=anchor_url,
                anchor_bytes=anchor_bytes,
                analysis=analysis,
                rate_gate=rate_gate,
                grid_cols=grid_cols,
                grid_rows=grid_rows,
                batches_per_sheet=batches_per_sheet,
                canvas_size=BATCH_CANVAS_SIZE,
            )

        # Preflight: el primer lote se prueba solo. Si falla, no gastamos el
        # resto de la hoja con ese grid; el llamador probará el siguiente.
        first_spec = specs[0]
        run(first_spec)
        remaining = specs[1:]
        if not remaining:
            return
        errors: list[str] = []
        with ThreadPoolExecutor(
            max_workers=min(BATCH_CONCURRENCY, len(remaining))
        ) as executor:
            futures = [executor.submit(run, spec) for spec in remaining]
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
                    LOG.error(
                        "Hoja %d/%d falló en un lote %dx%d: %s",
                        sheet_index + 1,
                        self.catalog.sheet_count,
                        grid_cols,
                        grid_rows,
                        exc,
                    )
        if errors:
            raise PipelineError("; ".join(errors))

    def _get_sheets_with_fallback(
        self,
        stage: Path,
        analysis: Analysis,
        anchor_path: Path,
    ) -> list[Path]:
        """Genera cada hoja con la cadena SHEET_FALLBACK_GRIDS, de barata a segura."""
        sheets_dir = stage / "hojas"
        frames_dir = stage / "frames"
        crops_dir = stage / "crops"
        batches_dir = stage / "lotes"
        for directory in (sheets_dir, frames_dir, crops_dir, batches_dir):
            directory.mkdir(parents=True, exist_ok=True)

        sheet_grids_path = stage / "sheet_grids.json"
        sheet_grids: dict[str, str] = {}
        rejected: list[dict[str, str]] = []
        if sheet_grids_path.exists():
            try:
                payload = json.loads(sheet_grids_path.read_text(encoding="utf-8"))
                sheet_grids = payload.get("grids", {}) or {}
                rejected = payload.get("rejected", []) or []
            except (OSError, ValueError):
                LOG.warning("sheet_grids.json inválido; se reconstruye.")

        if not self._frames_ready(frames_dir, 1, self.catalog.total_frames):
            anchor_bytes = anchor_path.read_bytes()
            anchor_url: str | None = None
            if self.settings.upload_references:
                anchor_url = self.pollinations.upload_reference(
                    anchor_bytes, "ancla.png", "image/png"
                )
            gate = RateLimitGate()
            chain = " → ".join(f"{cols}x{rows}" for cols, rows in SHEET_FALLBACK_GRIDS)
            LOG.info("Fallback por hoja activo: %s", chain)

            for sheet_index in range(self.catalog.sheet_count):
                first_frame = sheet_index * FRAMES_PER_SHEET + 1
                last_frame = first_frame + FRAMES_PER_SHEET - 1
                ready = all(
                    (crops_dir / f"frame_{number:03d}.png").exists()
                    for number in range(first_frame, last_frame + 1)
                )
                if ready:
                    LOG.info(
                        "[Hoja %d/%d] Recortes ya presentes; se reutiliza.",
                        sheet_index + 1,
                        self.catalog.sheet_count,
                    )
                    sheet_grids.setdefault(
                        f"hoja_{sheet_index + 1:02d}", "cache"
                    )
                    continue
                # Limpiar recortes parciales de una ejecución anterior.
                for number in range(first_frame, last_frame + 1):
                    (crops_dir / f"frame_{number:03d}.png").unlink(
                        missing_ok=True
                    )

                errors: list[str] = []
                success = False
                for grid_cols, grid_rows in SHEET_FALLBACK_GRIDS:
                    LOG.info(
                        "[Hoja %d/%d] Probando grid %dx%d…",
                        sheet_index + 1,
                        self.catalog.sheet_count,
                        grid_cols,
                        grid_rows,
                    )
                    try:
                        self._generate_sheet_with_grid(
                            stage=stage,
                            sheet_index=sheet_index,
                            grid_cols=grid_cols,
                            grid_rows=grid_rows,
                            analysis=analysis,
                            anchor_url=anchor_url,
                            anchor_bytes=anchor_bytes,
                            rate_gate=gate,
                        )
                    except Exception as exc:  # noqa: BLE001
                        errors.append(f"{grid_cols}x{grid_rows}: {exc}")
                        rejected.append(
                            {
                                "sheet": f"hoja_{sheet_index + 1:02d}",
                                "grid": f"{grid_cols}x{grid_rows}",
                                "error": str(exc)[:300],
                            }
                        )
                        LOG.warning(
                            "[Hoja %d/%d] Grid %dx%d rechazado: %s",
                            sheet_index + 1,
                            self.catalog.sheet_count,
                            grid_cols,
                            grid_rows,
                            exc,
                        )
                        for number in range(first_frame, last_frame + 1):
                            (crops_dir / f"frame_{number:03d}.png").unlink(
                                missing_ok=True
                            )
                        continue
                    LOG.info(
                        "[Hoja %d/%d] OK con grid %dx%d.",
                        sheet_index + 1,
                        self.catalog.sheet_count,
                        grid_cols,
                        grid_rows,
                    )
                    sheet_grids[f"hoja_{sheet_index + 1:02d}"] = (
                        f"{grid_cols}x{grid_rows}"
                    )
                    success = True
                    break
                if not success:
                    raise PipelineError(
                        f"La hoja {sheet_index + 1} falló en todos los grids: "
                        + "; ".join(errors)
                    )

            LOG.info(
                "Aplicando escala por frame y escribiendo %d frames…",
                self.catalog.total_frames,
            )
            self._finalize_frames_from_crops(stage)
            self._normalize_frame_proportions(stage / "frames")
        else:
            LOG.info(
                "Los %d frames ya existen; se reutilizan.",
                self.catalog.total_frames,
            )

        write_json(
            sheet_grids_path,
            {
                "chain": [
                    f"{cols}x{rows}" for cols, rows in SHEET_FALLBACK_GRIDS
                ],
                "grids": sheet_grids,
                "rejected": rejected,
            },
        )

        sheet_paths: list[Path] = []
        for sheet_index in range(self.catalog.sheet_count):
            path = sheets_dir / f"hoja_{sheet_index + 1:02d}.png"
            self._compose_clean_sheet(frames_dir, sheet_index, path)
            sheet_paths.append(path)
            LOG.info(
                "[Hoja %d/%d] Compuesta limpia: %s",
                sheet_index + 1,
                self.catalog.sheet_count,
                relative(path),
            )
        return sheet_paths

    def _apply_size_corrections(self, frames_dir: Path) -> None:
        """Aplica, repara y verifica la corrección contra F001."""
        try:
            import reescalar_referencia as size_correction

            entries, _info = size_correction.rescale_frames_dir(
                frames_dir,
                self.catalog,
            )
            violations = size_correction.verify_frames_dir(
                frames_dir,
                self.catalog,
            )
            repaired: list[dict] = []
            if violations:
                repaired = size_correction.repair_frames_dir(
                    frames_dir,
                    self.catalog,
                )
                violations = size_correction.verify_frames_dir(
                    frames_dir,
                    self.catalog,
                )
            write_json(
                frames_dir.parent / "size_verification.json",
                {
                    "tolerance_px": 12,
                    "frame_count": len(entries),
                    "repaired": repaired,
                    "violations": violations,
                },
            )
            if violations:
                LOG.warning(
                    "Quedan %d frames fuera de target tras reparar: %s. "
                    "El set se publica igual; revisar size_verification.json.",
                    len(violations),
                    ", ".join(
                        item["frame"] for item in violations[:8]
                    ),
                )
            else:
                LOG.info(
                    "Corrección de tamaños verificada: %d frames "
                    "(reparados %d).",
                    len(entries),
                    len(repaired),
                )
        except Exception as exc:  # noqa: BLE001
            LOG.warning(
                "No se pudo aplicar/verificar la corrección de tamaños: %s. "
                "El set se conserva sin esa pasada.",
                exc,
            )

    def _get_sheets(
        self,
        stage: Path,
        analysis: Analysis,
        anchor_path: Path,
    ) -> list[Path]:
        """Genera lotes en paralelo, recorta caras y compone las hojas."""
        if SHEET_FALLBACK_GRIDS:
            return self._get_sheets_with_fallback(stage, analysis, anchor_path)
        sheets_dir = stage / "hojas"
        frames_dir = stage / "frames"
        crops_dir = stage / "crops"
        batches_dir = stage / "lotes"
        sheets_dir.mkdir(parents=True, exist_ok=True)
        frames_dir.mkdir(parents=True, exist_ok=True)
        crops_dir.mkdir(parents=True, exist_ok=True)
        batches_dir.mkdir(parents=True, exist_ok=True)

        if not self._frames_ready(frames_dir, 1, self.catalog.total_frames):
            missing: list[tuple[int, int, Sequence[Frame]]] = []
            for sheet_index in range(self.catalog.sheet_count):
                for batch_index in range(BATCHES_PER_SHEET):
                    first_frame = (
                        sheet_index * FRAMES_PER_SHEET
                        + batch_index * BATCH_FRAMES
                        + 1
                    )
                    batch_frames = self.catalog.frames[
                        first_frame - 1 : first_frame - 1 + BATCH_FRAMES
                    ]
                    if not self._crops_ready(crops_dir, first_frame):
                        missing.append((sheet_index, batch_index, batch_frames))

            if missing:
                anchor_bytes = anchor_path.read_bytes()
                anchor_url: str | None = None
                if self.settings.upload_references:
                    anchor_url = self.pollinations.upload_reference(
                        anchor_bytes, "ancla.png", "image/png"
                    )
                gate = RateLimitGate()
                LOG.info(
                    "Generando %d lotes en paralelo con concurrencia %d…",
                    len(missing),
                    BATCH_CONCURRENCY,
                )
                errors: list[str] = []
                with ThreadPoolExecutor(
                    max_workers=min(BATCH_CONCURRENCY, len(missing))
                ) as executor:
                    futures = {}
                    for sheet_index, batch_index, batch_frames in missing:
                        global_batch = (
                            sheet_index * BATCHES_PER_SHEET + batch_index + 1
                        )
                        raw_path = batches_dir / (
                            f"lote_{BATCH_GRID_COLS}x{BATCH_GRID_ROWS}_"
                            f"{global_batch:02d}.png"
                        )
                        future = executor.submit(
                            self._generate_batch_worker,
                            sheet_index=sheet_index,
                            batch_index=batch_index,
                            global_batch_number=global_batch,
                            batch_frames=batch_frames,
                            raw_path=raw_path,
                            crops_dir=crops_dir,
                            anchor_url=anchor_url,
                            anchor_bytes=anchor_bytes,
                            analysis=analysis,
                            rate_gate=gate,
                        )
                        futures[future] = global_batch
                    for future in as_completed(futures):
                        global_batch = futures[future]
                        try:
                            future.result()
                        except Exception as exc:  # noqa: BLE001
                            errors.append(f"lote {global_batch:02d}: {exc}")
                            LOG.error(
                                "Lote global %02d falló: %s", global_batch, exc
                            )
                if errors:
                    raise PipelineError(
                        "Fallaron uno o más lotes: " + "; ".join(errors)
                    )

            LOG.info(
                "Aplicando escala global y escribiendo %d frames…",
                self.catalog.total_frames,
            )
            self._finalize_frames_from_crops(stage)
            self._normalize_frame_proportions(stage / "frames")
        else:
            LOG.info(
                "Los %d frames ya existen; se reutilizan.",
                self.catalog.total_frames,
            )

        sheet_paths: list[Path] = []
        for sheet_index in range(self.catalog.sheet_count):
            path = sheets_dir / f"hoja_{sheet_index + 1:02d}.png"
            self._compose_clean_sheet(frames_dir, sheet_index, path)
            sheet_paths.append(path)
            LOG.info(
                "[Hoja %d/%d] Compuesta limpia: %s",
                sheet_index + 1,
                self.catalog.sheet_count,
                relative(path),
            )
        return sheet_paths

    def _assemble(
        self,
        stage: Path,
        person: str,
        source: Path,
        photo_hash: str,
        analysis: Analysis,
        anchor_path: Path,
        sheet_paths: Sequence[Path],
    ) -> None:
        """Ensambla el atlas y el manifiesto a partir de los frames limpios."""
        catalog = self.catalog
        frames_dir = stage / "frames"
        expected = [
            f"frame_{number:03d}.png"
            for number in range(1, catalog.total_frames + 1)
        ]
        actual = sorted(path.name for path in frames_dir.glob("frame_*.png"))
        if actual != expected:
            missing = sorted(set(expected) - set(actual))
            extra = sorted(set(actual) - set(expected))
            raise PipelineError(
                f"Faltan frames o sobran archivos (faltan={missing[:5]}, "
                f"sobran={extra[:5]})."
            )

        warnings: list[str] = []
        empty_frames: list[int] = []
        duplicates: list[str] = []
        seen_hashes: dict[str, int] = {}
        master = Image.new(
            "RGBA",
            (catalog.master_width, catalog.master_height),
            (0, 0, 0, 0),
        )

        for number in range(1, catalog.total_frames + 1):
            path = frames_dir / f"frame_{number:03d}.png"
            frame_image = open_png(path)
            if frame_image.size != (CELL_SIZE, CELL_SIZE):
                raise PipelineError(
                    f"{path.name} mide {frame_image.size}; se esperaba "
                    f"{CELL_SIZE}x{CELL_SIZE}."
                )
            if frame_image.mode != "RGBA":
                raise PipelineError(f"{path.name} no está en RGBA.")

            alpha = np.asarray(frame_image.getchannel("A"))
            if int(np.count_nonzero(alpha)) < 65:
                empty_frames.append(number)
            digest = hashlib.sha1(
                np.ascontiguousarray(np.asarray(frame_image)).tobytes()
            ).hexdigest()
            if digest in seen_hashes:
                duplicates.append(
                    f"frames {seen_hashes[digest]:03d} y {number:03d} idénticos"
                )
            else:
                seen_hashes[digest] = number

            index = number - 1
            x = (index % MASTER_COLUMNS) * CELL_SIZE
            y = (index // MASTER_COLUMNS) * CELL_SIZE
            master.paste(frame_image, (x, y))

        if empty_frames:
            warnings.append(
                "Celdas casi vacías: " + ", ".join(f"{n:03d}" for n in empty_frames)
            )
            LOG.warning(
                "Hay %d frames con muy poca silueta visible: %s.",
                len(empty_frames),
                ", ".join(f"{n:03d}" for n in empty_frames[:12]),
            )
        if duplicates:
            warnings.append("Posibles frames repetidos: " + "; ".join(duplicates[:20]))
            LOG.warning(
                "Se detectaron %d pares de frames idénticos; revisa las hojas.",
                len(duplicates),
            )

        master_path = stage / catalog.master_name
        save_png_atomic(master, master_path)
        LOG.info(
            "Master sheet: %s (%dx%d, %dx%d celdas).",
            relative(master_path),
            catalog.master_width,
            catalog.master_height,
            MASTER_COLUMNS,
            catalog.master_rows,
        )

        self._build_movement_guides(stage, person)

        analysis_path = stage / "analysis.json"
        write_json(
            analysis_path,
            {
                "appearance": analysis.appearance,
                "expression": analysis.expression,
                "model": VISION_MODEL,
                "created_utc": utc_now(),
                "word_count": word_count(analysis.appearance),
            },
        )
        anchor_source = stage / "anchor.png"
        batches_dir = stage / "lotes"
        if batches_dir.exists():
            for failed in batches_dir.glob("*_fallo_*.png"):
                try:
                    failed.unlink()
                except OSError as exc:
                    LOG.warning(
                        "No se pudo borrar el lote fallido %s: %s", failed.name, exc
                    )

        scale_payload = _manifest_scale(stage) or {}
        if (
            PIXEL_ART_ENABLED
            and anchor_source.exists()
            and not scale_payload.get("anchor_pixelated")
        ):
            anchor = open_png(anchor_source)
            if anchor.size == (ANCHOR_SIZE, ANCHOR_SIZE):
                save_png_atomic(_pixelate_anchor(anchor), anchor_source)
            scale_payload["anchor_pixelated"] = True
            write_json(stage / "scale.json", scale_payload)

        reference_path = stage / "anchor_ref.png"
        if reference_path.exists():
            reference_path.unlink(missing_ok=True)

        self._write_manifest(
            stage=stage,
            person=person,
            source=source,
            photo_hash=photo_hash,
            analysis=analysis,
            anchor_path=anchor_source,
            warnings=warnings,
        )
        for path in sheet_paths:
            if not path.exists():
                raise PipelineError(f"Falta la hoja compuesta {path.name}")

    def _build_movement_guides(self, stage: Path, person: str) -> tuple[Path, Path]:
        """Crea una guía consolidada y una tira por animación desde los frames."""
        frames_dir = stage / "frames"
        guide_dir = stage / "qa" / "animaciones"
        guide_dir.mkdir(parents=True, exist_ok=True)

        catalog = self.catalog
        thumb = 96
        gap = 4
        label_width = 315
        header_height = 52
        row_height = thumb + 6
        max_frames = max(animation.frame_count for animation in catalog.animations)
        width = label_width + max_frames * (thumb + gap) + gap
        height = header_height + len(catalog.animations) * row_height + gap
        overview = Image.new("RGB", (width, height), (30, 30, 30))
        draw = ImageDraw.Draw(overview)
        title_font = _load_font(18, bold=True)
        id_font = _load_font(13, bold=True)
        label_font = _load_font(12)
        draw.text(
            (12, 14),
            f"GUÍA DE MOVIMIENTOS · {person} · {len(catalog.animations)} "
            f"animaciones · {catalog.total_frames} frames",
            fill=(245, 245, 245),
            font=title_font,
        )

        y = header_height
        for index, animation in enumerate(catalog.animations):
            row_color = (42, 42, 42) if index % 2 == 0 else (36, 36, 36)
            draw.rectangle((0, y, width, y + row_height - 1), fill=row_color)
            draw.text(
                (12, y + 10),
                f"{animation.id} · F{animation.start:03d}-{animation.end:03d}",
                fill=(255, 255, 255),
                font=id_font,
            )
            label = animation.label
            if len(label) > 38:
                label = label[:35] + "…"
            draw.text(
                (12, y + 33),
                label,
                fill=(190, 190, 190),
                font=label_font,
            )

            for frame_offset in range(animation.frame_count):
                number = animation.start + frame_offset
                frame = open_png(frames_dir / f"frame_{number:03d}.png")
                thumb_image = frame.resize(
                    (thumb, thumb), Image.Resampling.LANCZOS
                )
                tile = Image.new("RGB", (thumb, thumb), tuple(int(v) for v in BG_RGB))
                tile.paste(thumb_image, (0, 0), thumb_image)
                x = label_width + gap + frame_offset * (thumb + gap)
                overview.paste(tile, (x, y + 3))
            y += row_height

        overview_path = stage / "guia_movimientos.png"
        save_png_atomic(overview, overview_path)

        for animation in catalog.animations:
            strip_width = animation.frame_count * CELL_SIZE
            strip = Image.new(
                "RGB",
                (strip_width, CELL_SIZE + 34),
                tuple(int(v) for v in BG_RGB),
            )
            strip_draw = ImageDraw.Draw(strip)
            strip_draw.rectangle((0, 0, strip_width, 34), fill=(30, 30, 30))
            strip_draw.text(
                (10, 8),
                f"{animation.id} · F{animation.start:03d}-F{animation.end:03d} · "
                f"{animation.label}",
                fill=(255, 255, 255),
                font=_load_font(16, bold=True),
            )
            for frame_offset in range(animation.frame_count):
                number = animation.start + frame_offset
                frame = open_png(frames_dir / f"frame_{number:03d}.png")
                strip.paste(
                    frame,
                    (frame_offset * CELL_SIZE, 34),
                    frame,
                )
            strip.save(
                guide_dir / f"{animation.id}.png",
                format="PNG",
                compress_level=6,
            )

        LOG.info("Guía de movimientos: %s", relative(overview_path))
        LOG.info("Tiras por animación: %s", relative(guide_dir))
        return overview_path, guide_dir

    @staticmethod
    def _cut_sheet(sheet_path: Path) -> list[Image.Image]:
        sheet = open_png(sheet_path)
        if sheet.size != (SHEET_SIZE, SHEET_SIZE):
            raise PipelineError(
                f"{sheet_path.name} mide {sheet.width}x{sheet.height}; "
                f"se esperaba {SHEET_SIZE}x{SHEET_SIZE}."
            )
        rgba = np.asarray(sheet.convert("RGBA"), dtype=np.uint8).copy()
        cells: list[Image.Image] = []
        for row in range(SHEET_ROWS):
            for col in range(SHEET_COLUMNS):
                left = col * CELL_SIZE
                top = row * CELL_SIZE
                cell_rgba = rgba[top : top + CELL_SIZE, left : left + CELL_SIZE].copy()
                cell_rgb = cell_rgba[:, :, :3]
                background = _flood_background_mask(cell_rgb, BG_RGB, BG_TOLERANCE)
                background |= _enclosed_background_holes(
                    cell_rgb, BG_RGB, background, close_tolerance=2
                )
                cell_rgba[background, 3] = 0
                # Neutraliza el RGB oculto para que no aparezcan halos grises al filtrar.
                cell_rgba[background, 0:3] = 0
                cells.append(Image.fromarray(cell_rgba))
        if len(cells) != FRAMES_PER_SHEET:
            raise PipelineError("Error interno recortando una hoja.")
        return cells

    def _write_manifest(
        self,
        *,
        stage: Path,
        person: str,
        source: Path,
        photo_hash: str,
        analysis: Analysis,
        anchor_path: Path,
        warnings: list[str],
    ) -> None:
        catalog = self.catalog
        animations_payload: list[dict[str, Any]] = []
        for animation in catalog.animations:
            sheet_numbers = sorted(
                {
                    (frame.number - 1) // FRAMES_PER_SHEET + 1
                    for frame in catalog.frames
                    if frame.anim_id == animation.id
                }
            )
            entry: dict[str, Any] = {
                "id": animation.id,
                "label": animation.label,
                "start_frame": animation.start,
                "end_frame": animation.end,
                "frame_count": animation.frame_count,
                "sheets": sheet_numbers,
                "loop": animation.loop,
                "guide": f"qa/animaciones/{animation.id}.png",
            }
            if catalog.compact:
                entry["legacy_frames"] = [
                    frame.legacy_frame
                    for frame in catalog.frames
                    if frame.anim_id == animation.id
                ]
            animations_payload.append(entry)

        actual_grids: dict[str, str] = {}
        rejected_attempts: list[dict[str, str]] = []
        sheet_grids_path = stage / "sheet_grids.json"
        if sheet_grids_path.exists():
            try:
                payload = json.loads(sheet_grids_path.read_text(encoding="utf-8"))
                actual_grids = payload.get("grids", {}) or {}
                rejected_attempts = payload.get("rejected", []) or []
            except (OSError, ValueError):
                actual_grids = {}
        actual_total_batches = 0
        for grid in actual_grids.values():
            if "x" in grid:
                cols, rows = grid.split("x", 1)
                try:
                    actual_total_batches += FRAMES_PER_SHEET // (
                        int(cols) * int(rows)
                    )
                except (ValueError, ZeroDivisionError):
                    pass

        manifest = {
            "schema_version": 1,
            "person": person,
            "source_photo": source.name,
            "photo_sha256": photo_hash,
            "created_utc": utc_now(),
            "style": "capcom_cps2_16_32bit_pixel_art",
            "expression": analysis.expression,
            "background_color": BG_HEX,
            "background_extraction": "adaptive border flood fill + shadow removal",
            "background_tolerance_rgb": BATCH_BG_TOLERANCE,
            "generation": {
                "mode": (
                    "per_sheet_fallback"
                    if SHEET_FALLBACK_GRIDS
                    else f"batch_{BATCH_GRID_COLS}x{BATCH_GRID_ROWS}"
                ),
                "image_model": IMAGE_MODEL,
                "batch_columns": BATCH_GRID_COLS,
                "batch_rows": BATCH_GRID_ROWS,
                "batch_image_size": BATCH_CANVAS_SIZE,
                "batch_concurrency": BATCH_CONCURRENCY,
                "frames_per_batch": BATCH_FRAMES,
                "batches_per_sheet": BATCHES_PER_SHEET,
                "total_batches": catalog.sheet_count * BATCHES_PER_SHEET,
                "sheet_fallback_grids": [
                    f"{cols}x{rows}" for cols, rows in SHEET_FALLBACK_GRIDS
                ],
                "sheet_grids": actual_grids,
                "actual_total_batches": actual_total_batches or None,
                "rejected_attempts": rejected_attempts,
                "seed": IMAGE_SEED,
            },
            "frame_scale": _manifest_scale(stage),
            "raw_batches": {
                "directory": "lotes",
                "kept": self.settings.keep_raw_batches,
                "cleanup_flag": "--discard-raw-batches",
            },
            "frame_count": catalog.total_frames,
            "animation_count": len(catalog.animations),
            "frame_pattern": "frames/frame_{frame:03d}.png",
            "anchor": "anchor.png",
            "movement_guide": "guia_movimientos.png",
            "animation_guides_dir": "qa/animaciones",
            "source_sheets": [
                f"hojas/hoja_{index + 1:02d}.png"
                for index in range(catalog.sheet_count)
            ],
            "master_sheet": {
                "file": catalog.master_name,
                "width": catalog.master_width,
                "height": catalog.master_height,
                "columns": MASTER_COLUMNS,
                "rows": catalog.master_rows,
                "cell_width": CELL_SIZE,
                "cell_height": CELL_SIZE,
            },
            "sheet_grid": {
                "columns": SHEET_COLUMNS,
                "rows": SHEET_ROWS,
                "cell_width": CELL_SIZE,
                "cell_height": CELL_SIZE,
                "sheet_width": SHEET_SIZE,
                "sheet_height": SHEET_SIZE,
                "sheet_count": catalog.sheet_count,
            },
            "animations": animations_payload,
            "warnings": warnings,
        }
        if catalog.compact:
            manifest["catalog"] = "compact"
            manifest["legacy_to_compact"] = {
                str(legacy): compact
                for legacy, compact in sorted(catalog.legacy_to_compact.items())
            }
        write_json(stage / "manifest.json", manifest)
        if not anchor_path.exists():
            raise PipelineError("Falta anchor.png antes de finalizar.")

    def _discard_raw_batches(self, stage: Path) -> None:
        directory = stage / "lotes"
        if not directory.exists():
            return
        removed = 0
        for path in directory.glob("*.png"):
            try:
                path.unlink()
                removed += 1
            except OSError as exc:
                LOG.warning("No se pudo borrar %s: %s", path.name, exc)
        LOG.info("Lotes crudos descartados: %d archivo(s).", removed)

    def _finalize(
        self,
        stage: Path,
        final_dir: Path,
        person: str,
        source: Path,
        photo_hash: str,
    ) -> None:
        run_payload = {
            "completed": True,
            "person": person,
            "source_photo": source.name,
            "photo_sha256": photo_hash,
            "completed_utc": utc_now(),
            "frame_count": self.catalog.total_frames,
            "master_sheet": self.catalog.master_name,
        }
        if self.catalog.compact:
            run_payload["catalog"] = "compact"
        write_json(stage / "run.json", run_payload)

        final_dir.parent.mkdir(parents=True, exist_ok=True)
        backup: Path | None = None
        if final_dir.exists():
            HISTORY_DIR.mkdir(parents=True, exist_ok=True)
            backup = unique_path(HISTORY_DIR / f"{person}_{local_stamp()}")
            LOG.warning(
                "La salida %s ya existía con otra foto; se conserva en %s.",
                person,
                relative(backup),
            )
            shutil.move(str(final_dir), str(backup))

        try:
            os.replace(stage, final_dir)
        except OSError:
            if backup is not None and backup.exists() and not final_dir.exists():
                shutil.move(str(backup), str(final_dir))
            raise

        LOG.info("Salida publicada de forma atómica en %s.", relative(final_dir))

    def _package_output(self, person: str) -> None:
        """Genera portrait, preview y pack del motor tras publicar el set."""
        script = ROOT / "empaquetar_luchador.py"
        if not script.exists():
            return
        try:
            result = subprocess.run(
                [sys.executable, str(script), "--person", person],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            LOG.warning(
                "No se pudo generar portrait/preview de %s: %s", person, exc
            )
            return
        if result.returncode != 0:
            lines = (result.stderr or result.stdout or "").strip().splitlines()
            LOG.warning(
                "Portrait/preview de %s falló (código %s): %s",
                person,
                result.returncode,
                lines[-1] if lines else "sin detalle",
            )
            return
        LOG.info("Portrait y preview generados para %s.", person)
        motor_script = ROOT / "empaquetar_motor.py"
        if not motor_script.exists():
            return
        try:
            motor_res = subprocess.run(
                [sys.executable, str(motor_script), person],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            LOG.warning(
                "No se pudo publicar el pack del motor de %s: %s", person, exc
            )
            return
        if motor_res.returncode != 0:
            lines = (motor_res.stderr or motor_res.stdout or "").strip().splitlines()
            LOG.warning(
                "Pack del motor de %s falló (código %s): %s",
                person,
                motor_res.returncode,
                lines[-1] if lines else "sin detalle",
            )
            return
        LOG.info("Pack del motor publicado en assets/Fighters/%s.", person)

    def _generate_special_preview(
        self,
        final_dir: Path,
        person: str,
        analysis: Analysis,
        preview_source: Path,
    ) -> None:
        """Genera un preview aparte usando SOLO la foto 2 como inspiración de pose."""
        try:
            preview_bytes = prepare_photo_for_api(preview_source)
            prompt = build_special_preview_prompt(
                analysis.appearance, analysis.expression
            )
            hero = self.pollinations.generate_image(
                prompt=prompt,
                width=512,
                height=512,
                model=IMAGE_MODEL,
                label=f"preview especial {person}",
                seed=IMAGE_SEED,
                reference_bytes=preview_bytes,
                reference_mime="image/jpeg",
            )
            hero_path = final_dir / "preview_hero.png"
            hero.save(hero_path, format="PNG", compress_level=6)
            preview = self._preview_256(hero)
            preview_path = final_dir / "preview.png"
            preview.save(preview_path, format="PNG", compress_level=6)

            assets_dir = ROOT.parent.parent / "assets" / "Fighters" / person
            if assets_dir.is_dir():
                shutil.copy2(preview_path, assets_dir / "preview.png")

            pack_path = final_dir / "pack.json"
            if pack_path.exists():
                try:
                    pack = json.loads(pack_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pack = {}
                pack["preview"] = {
                    "file": "preview.png",
                    "size_px": 256,
                    "mode": "special_preview",
                    "source": relative(preview_source),
                    "sheet": None,
                    "row": None,
                    "column": None,
                    "animation": None,
                    "index": None,
                    "frame": None,
                    "pose": "special_preview",
                    "pose_label": "Preview especial (foto 2)",
                    "configured_by": "flujo especial 1/2",
                    "background": "transparent",
                    "hero_file": "preview_hero.png",
                }
                write_json(pack_path, pack)
            LOG.info(
                "Preview especial generado con %s (1 imagen).",
                relative(preview_source),
            )
        except Exception as exc:
            LOG.warning(
                "No se pudo generar el preview especial de %s: %s. "
                "Se conserva el preview del set.",
                person,
                exc,
            )

    @staticmethod
    def _preview_256(image: Image.Image) -> Image.Image:
        """Recorta el fondo plano del preview y lo deja en una celda 256x256."""
        rgb = image.convert("RGB")
        array = np.asarray(rgb).astype(np.int16)
        corners = np.concatenate(
            [
                array[:16, :16].reshape(-1, 3),
                array[:16, -16:].reshape(-1, 3),
                array[-16:, :16].reshape(-1, 3),
                array[-16:, -16:].reshape(-1, 3),
            ]
        )
        background = np.median(corners, axis=0)
        mask = (np.abs(array - background).max(axis=2) > 26).astype(np.uint8) * 255
        rgba = np.dstack((np.asarray(rgb, dtype=np.uint8), mask))
        figure = Image.fromarray(rgba, "RGBA")
        bbox = figure.getchannel("A").point(
            lambda value: 255 if value >= 96 else 0
        ).getbbox()
        if bbox:
            figure = figure.crop(bbox)
        scale = min(250 / max(1, figure.width), 250 / max(1, figure.height))
        figure = figure.resize(
            (
                max(1, round(figure.width * scale)),
                max(1, round(figure.height * scale)),
            ),
            Image.Resampling.NEAREST,
        )
        canvas = Image.new("RGBA", (CELL_SIZE, CELL_SIZE), (0, 0, 0, 0))
        canvas.alpha_composite(
            figure,
            (
                (CELL_SIZE - figure.width) // 2,
                CELL_SIZE - 3 - figure.height,
            ),
        )
        return canvas

    def _archive_source(self, job: PhotoJob) -> None:
        source = job.root or job.source
        try:
            source.relative_to(FOTOS_ENTRADA)
        except ValueError:
            LOG.info("La foto de origen está fuera de fotos_entrada; no se mueve.")
            return
        if not source.exists():
            LOG.warning("La foto ya no está en fotos_entrada: %s", source.name)
            return
        try:
            FOTOS_PROCESADAS.mkdir(parents=True, exist_ok=True)
            target = unique_path(FOTOS_PROCESADAS / source.name)
            shutil.move(str(source), str(target))
            LOG.info("Origen movido a %s", relative(target))
        except OSError as exc:
            LOG.error(
                "No se pudo mover la foto a fotos_procesadas: %s. "
                "La salida está bien; mueve el archivo manualmente.",
                exc,
            )


# ---------------------------------------------------------------------------
# Vigilancia de carpeta
# ---------------------------------------------------------------------------


def is_photo_candidate(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.name.startswith(".") or path.name.startswith("~$"):
        return False
    return path.suffix.lower() in IMAGE_EXTENSIONS


@dataclass(frozen=True)
class PhotoJob:
    """Una foto suelta o una carpeta especial con 1.* para frames y 2.* para preview.

    El set compacto es el modo estándar de ambos flujos; ``compact=False`` queda
    solo como opción legacy.
    """

    source: Path
    preview: Path | None = None
    person: str | None = None
    root: Path | None = None
    compact: bool = True


def _special_pair(folder: Path) -> tuple[Path, Path] | None:
    main: Path | None = None
    preview: Path | None = None
    try:
        entries = list(folder.iterdir())
    except OSError:
        return None
    for path in entries:
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if path.stem == "1":
            main = path
        elif path.stem == "2":
            preview = path
    if main is None or preview is None:
        return None
    return main, preview


def special_job_for_folder(
    folder: Path, require_gate: bool = True
) -> PhotoJob | None:
    """Devuelve un job especial si la carpeta profesor_/estudiante_ tiene 1 y 2.

    Requiere ESPECIALES_AUTO=1 para que el vigilante no procese estas carpetas
    por accidente. Los archivos sueltos siguen funcionando igual que siempre.
    El modo explícito ``--photo carpeta`` puede saltarse la compuerta.
    """
    app_authorized = (folder / APP_SPECIAL_MARKER).is_file()
    if (
        require_gate
        and not app_authorized
        and os.environ.get("ESPECIALES_AUTO", "0").strip().lower()
        not in {"1", "true", "yes", "on"}
    ):
        return None
    if not folder.is_dir():
        return None
    name = folder.name.lower()
    if not (name.startswith("profesor_") or name.startswith("estudiante_")):
        return None
    pair = _special_pair(folder)
    if pair is None:
        return None
    main, preview = pair
    return PhotoJob(
        source=main.resolve(),
        preview=preview.resolve(),
        person=slugify_person(folder.name, "00000000"),
        root=folder.resolve(),
        compact=True,
    )


def pending_photos() -> list[PhotoJob]:
    try:
        entries = list(FOTOS_ENTRADA.iterdir())
    except OSError:
        return []

    jobs: list[PhotoJob] = []
    for path in entries:
        if path.is_dir():
            job = special_job_for_folder(path)
            if job is not None:
                jobs.append(job)
        elif is_photo_candidate(path):
            jobs.append(PhotoJob(source=path))

    def sort_key(job: PhotoJob) -> tuple[int, str]:
        try:
            return (job.source.stat().st_mtime_ns, job.source.name)
        except OSError:
            return (0, job.source.name)

    return sorted(jobs, key=sort_key)


class PhotoEventHandler(FileSystemEventHandler):
    def __init__(self, service: WatcherService) -> None:
        self.service = service

    def on_created(self, event: FileSystemEvent) -> None:
        self.service.enqueue(Path(event.src_path))

    def on_moved(self, event: FileSystemEvent) -> None:
        destination = getattr(event, "dest_path", "")
        if destination:
            self.service.enqueue(Path(destination))


class WatcherService:
    def __init__(self, pipeline: FairSpritePipeline) -> None:
        self.pipeline = pipeline
        self.stop_event = threading.Event()
        self.observer = Observer()
        self.queue: queue.Queue[PhotoJob | None] = queue.Queue()
        self.pending: set[Path] = set()
        self.pending_lock = threading.Lock()
        self.worker = threading.Thread(
            target=self._worker,
            name="feria-sprites-worker",
            daemon=True,
        )

    def enqueue(self, path: Path) -> None:
        try:
            resolved = path.expanduser().resolve()
        except OSError:
            return
        job: PhotoJob | None = None
        if resolved.is_dir():
            job = special_job_for_folder(resolved)
        elif resolved.is_file():
            parent = resolved.parent
            if parent != FOTOS_ENTRADA and (
                parent.name.lower().startswith("profesor_")
                or parent.name.lower().startswith("estudiante_")
            ):
                job = special_job_for_folder(parent)
            elif parent == FOTOS_ENTRADA and is_photo_candidate(resolved):
                job = PhotoJob(source=resolved)
        if job is not None:
            self.enqueue_job(job)

    def enqueue_job(self, job: PhotoJob) -> None:
        key = job.root or job.source
        with self.pending_lock:
            if key in self.pending:
                return
            self.pending.add(key)
        LOG.info(
            "Origen detectado: %s (%d en cola).",
            key.name,
            self.queue.qsize() + 1,
        )
        self.queue.put(job)

    def _worker(self) -> None:
        while not self.stop_event.is_set():
            try:
                item = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            key = item.root or item.source
            if self.stop_event.is_set():
                with self.pending_lock:
                    self.pending.discard(key)
                continue
            try:
                self.pipeline.process_photo(item)
            except Exception as exc:
                LOG.error(
                    "[FALLO] %s: %s. El origen queda en fotos_entrada para reintentar.",
                    key.name,
                    exc,
                )
                LOG.debug("Detalle del fallo", exc_info=True)
            finally:
                with self.pending_lock:
                    self.pending.discard(key)

    def _scan_existing(self, silent: bool = False) -> None:
        candidates = pending_photos()
        if not candidates and not silent:
            LOG.info("No hay fotos pendientes al arrancar.")
        for job in candidates:
            self.enqueue_job(job)

    def _handle_signal(self, signum: int, _frame: Any) -> None:
        LOG.info("Señal %s recibida; cerrando el vigilante…", signum)
        self.stop_event.set()

    def run(self, process_existing: bool = True) -> None:
        FOTOS_ENTRADA.mkdir(parents=True, exist_ok=True)
        handler = PhotoEventHandler(self)
        # Recursivo: una carpeta copiada puede crear el directorio antes que
        # 1.jpg y 2.jpg; los eventos internos permiten reintentar el job.
        self.observer.schedule(handler, str(FOTOS_ENTRADA), recursive=True)
        self.observer.start()
        self.worker.start()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, self._handle_signal)
            except (ValueError, OSError):
                pass

        if process_existing:
            self._scan_existing()
        LOG.info(
            "Vigilando %s de forma continua. Pulsa Ctrl+C para detener.",
            relative(FOTOS_ENTRADA),
        )

        try:
            while not self.stop_event.wait(0.5):
                pass
        except KeyboardInterrupt:
            self.stop_event.set()
        finally:
            self.observer.stop()
            self.observer.join(timeout=5.0)
            self.queue.put(None)
            self.worker.join(timeout=3.0)
            LOG.info("Vigilante detenido.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def list_image_models() -> int:
    """Consulta el catálogo real de modelos de imagen de Pollinations."""
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    session = requests.Session()
    session.headers.update(
        {"User-Agent": "feria-sprites-agent/1.0", "Accept": "application/json"}
    )
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        response = http_request(
            session,
            "GET",
            POLLINATIONS_MODELS_URL,
            label="catálogo de modelos",
            attempts=4,
            base_delay=1.0,
            timeout=(15.0, 90.0),
            headers=headers,
        )
        ensure_http_ok(response, "Pollinations catálogo")
        payload = response.json()
    except (APIError, ValueError, requests.RequestException) as exc:
        LOG.error("No se pudo consultar el catálogo: %s", exc)
        return 1
    finally:
        session.close()

    models = payload if isinstance(payload, list) else payload.get("data", [])
    relevant = [
        model
        for model in models
        if isinstance(model, dict)
        and "image" in (model.get("input_modalities") or [])
        and "image" in (model.get("output_modalities") or [])
    ]
    relevant.sort(key=lambda model: str(model.get("name", "")))
    print(f"Catálogo: {POLLINATIONS_MODELS_URL}")
    print(f"Modelos de imagen con soporte de referencia: {len(relevant)}\n")
    print(f"{'ID':50} {'refs':>4}  {'flat':>5}  precio")
    print("-" * 125)
    for model in relevant:
        name = str(model.get("name") or "")
        refs = model.get("max_reference_images")
        flat = model.get("flat_rate")
        price = json.dumps(model.get("pricing") or {}, ensure_ascii=False)
        refs_text = str(refs) if refs is not None else "-"
        flat_text = str(flat) if flat is not None else "-"
        print(f"{name:50} {refs_text:>4}  {flat_text:>5}  {price}")
    targets = {
        "black-forest-labs/flux.2-klein-4b",
        "qwen-image-edit-2511",
        "qwen/qwen-image-2.1",
        "qwen/qwen-image-2.1-turbo",
    }
    found = {str(model.get("name")) for model in relevant}
    print("\nIDs objetivo:")
    for target in sorted(targets):
        print(f"  {target}: {'ENCONTRADO' if target in found else 'no encontrado'}")
    return 0


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Convierte fotos de feria en sprites de pelea. El modo estándar es "
            "el set compacto de 108 frames/3 hojas; --full genera el set legacy "
            "de 180 frames/5 hojas."
        )
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="procesa las fotos existentes y termina (no deja el vigilante activo)",
    )
    parser.add_argument(
        "--photo",
        type=Path,
        default=None,
        help="procesa una sola foto concreta y termina",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help=(
            "compatibilidad: el set compacto de 108 frames/3 hojas ya es el "
            "modo predeterminado para fotos sueltas y carpetas especiales"
        ),
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help=(
            "legacy: para una foto suelta, genera el set completo de 180 "
            "frames/5 hojas en lugar del compacto"
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="ignora caché y salidas existentes y regenera todo",
    )
    parser.add_argument(
        "--no-process-existing",
        action="store_true",
        help="en modo continuo, no procesa fotos que ya estaban al arrancar",
    )
    parser.add_argument(
        "--discard-raw-batches",
        action="store_true",
        help="elimina lotes/*.png después de crear el master y las guías",
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="consulta el catálogo de Pollinations y lista modelos con referencias",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "muestra configuración, lotes, imágenes y coste estimado sin llamar "
            "a la API"
        ),
    )
    parser.add_argument(
        "--log-level",
        default=os.environ.get("LOG_LEVEL", "INFO"),
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        help="nivel de log (por defecto INFO)",
    )
    return parser.parse_args(argv)


def process_batch(pipeline: FairSpritePipeline, sources: Iterable[PhotoJob]) -> int:
    failures = 0
    for job in sources:
        try:
            pipeline.process_photo(job)
        except Exception as exc:
            failures += 1
            LOG.error("[FALLO] %s: %s", job.source.name, exc)
            LOG.debug("Detalle del fallo", exc_info=True)
    return 1 if failures else 0


def run_pipeline_mode(pipeline: FairSpritePipeline, args: argparse.Namespace) -> int:
    if args.photo is not None:
        source = args.photo.expanduser()
        if not source.is_absolute():
            source = (Path.cwd() / source).resolve()
        if not source.exists():
            LOG.error("La foto indicada no existe: %s", source)
            return 2
        if source.is_dir():
            job = special_job_for_folder(source, require_gate=False)
            if job is None:
                LOG.error(
                    "La carpeta %s no es un caso especial válido: debe empezar "
                    "por profesor_/estudiante_ y tener 1.* y 2.*.",
                    source,
                )
                return 2
            return process_batch(pipeline, [job])
        if not source.is_file():
            LOG.error("La foto indicada no es un archivo: %s", source)
            return 2
        if source.suffix.lower() not in IMAGE_EXTENSIONS:
            LOG.error("Formato de imagen no soportado: %s", source.suffix)
            return 2
        return process_batch(
            pipeline, [PhotoJob(source=source, compact=not args.full)]
        )

    if args.once:
        sources = pending_photos()
        if not sources:
            LOG.info("No hay fotos en %s.", relative(FOTOS_ENTRADA))
            return 0
        LOG.info("Procesando %d foto(s) en modo --once.", len(sources))
        return process_batch(pipeline, sources)

    service = WatcherService(pipeline)
    service.run(process_existing=not args.no_process_existing)
    return 0


def log_project_config() -> None:
    LOG.info("Proyecto: %s", ROOT)
    LOG.info(
        "Catálogo normal: %d animaciones, %d frames, %d hojas de %dx%d.",
        len(ANIMATIONS),
        len(FRAMES),
        SHEET_COUNT,
        SHEET_COLUMNS,
        SHEET_ROWS,
    )
    LOG.info(
        "Catálogo compacto estándar: %d animaciones, %d frames, %d hojas de "
        "%dx%d (fotos sueltas y carpetas especiales 1/2).",
        len(COMPACT_CATALOG.animations),
        COMPACT_CATALOG.total_frames,
        COMPACT_CATALOG.sheet_count,
        SHEET_COLUMNS,
        SHEET_ROWS,
    )
    LOG.info(
        "Lotes: %dx%d = %d poses; %d por hoja; %d total; imagen %dpx; "
        "concurrencia %d; seed %d.",
        BATCH_GRID_COLS,
        BATCH_GRID_ROWS,
        BATCH_FRAMES,
        BATCHES_PER_SHEET,
        SHEET_COUNT * BATCHES_PER_SHEET,
        BATCH_CANVAS_SIZE,
        BATCH_CONCURRENCY,
        IMAGE_SEED,
    )
    LOG.info(
        "Modelo: %s; precio estimado USD %.4f/imagen.",
        IMAGE_MODEL,
        IMAGE_PRICE_USD,
    )
    if SHEET_FALLBACK_GRIDS:
        LOG.info(
            "Fallback por hoja: %s",
            " → ".join(f"{cols}x{rows}" for cols, rows in SHEET_FALLBACK_GRIDS),
        )
    if "klein" in IMAGE_MODEL.lower() and BATCH_FRAMES > 6:
        LOG.warning(
            "El modelo %s no respeta de forma estable la rejilla de %d poses. "
            "La configuración probada es 3x2 (6 poses). Considera cambiar "
            "BATCH_GRID_ROWS a 2.",
            IMAGE_MODEL,
            BATCH_FRAMES,
        )


def dry_run_report() -> int:
    LOG.info("DRY RUN: no se llamará a la API.")
    if SHEET_FALLBACK_GRIDS:
        first_cols, first_rows = SHEET_FALLBACK_GRIDS[0]
        first_batches = FRAMES_PER_SHEET // (first_cols * first_rows)
        rest_per_sheet = sum(
            FRAMES_PER_SHEET // (cols * rows)
            for cols, rows in SHEET_FALLBACK_GRIDS[1:]
        )
        best_images = SHEET_COUNT * first_batches + 1
        # Peor caso realista con preflight: el primer lote de la cadena falla
        # en todas las hojas y se pasa al siguiente grid.
        worst_images = SHEET_COUNT * (BATCH_MAX_ATTEMPTS + rest_per_sheet) + 1
        LOG.info(
            "Cadena por hoja: %s",
            " → ".join(f"{cols}x{rows}" for cols, rows in SHEET_FALLBACK_GRIDS),
        )
        LOG.info(
            "Mejor caso (todos los grids baratos pasan): %d imágenes ≈ USD %.3f.",
            best_images,
            best_images * IMAGE_PRICE_USD,
        )
        LOG.info(
            "Peor caso (el primer lote de la cadena falla en todas las hojas): "
            "%d imágenes ≈ USD %.3f.",
            worst_images,
            worst_images * IMAGE_PRICE_USD,
        )
        if any(cols * rows >= 18 for cols, rows in SHEET_FALLBACK_GRIDS):
            LOG.warning(
                "La cadena incluye 6x3/18 poses: es experimental. Valida hoja "
                "por hoja antes de lanzar el set completo."
            )
    else:
        batches = SHEET_COUNT * BATCHES_PER_SHEET
        images = batches + 1
        cost = images * IMAGE_PRICE_USD
        LOG.info(
            "Lotes: %d (%d por hoja × %d hojas).",
            batches,
            BATCHES_PER_SHEET,
            SHEET_COUNT,
        )
        LOG.info(
            "Imágenes estimadas: %d (incluye 1 ancla si no hay caché).",
            images,
        )
        LOG.info(
            "Coste estimado: USD %.3f (USD %.4f/imagen).",
            cost,
            IMAGE_PRICE_USD,
        )
        if BATCH_FRAMES >= 18:
            LOG.warning(
                "6x3 es experimental: valida hoja por hoja antes de lanzar el set "
                "completo."
            )
    compact_grids = SHEET_FALLBACK_GRIDS or (
        (BATCH_GRID_COLS, BATCH_GRID_ROWS),
    )
    first_grid = compact_grids[0]
    last_grid = compact_grids[-1]
    first_batches = COMPACT_CATALOG.sheet_count * (
        FRAMES_PER_SHEET // (first_grid[0] * first_grid[1])
    )
    last_batches = COMPACT_CATALOG.sheet_count * (
        FRAMES_PER_SHEET // (last_grid[0] * last_grid[1])
    )
    # Incluye ancla + preview especial de la foto 2.
    compact_best = first_batches + 2
    compact_worst = last_batches + 2
    LOG.info(
        "Compacto estándar (108 frames/3 hojas, fotos sueltas y especiales): "
        "%d imágenes ≈ USD %.3f con %dx%d; %d imágenes ≈ USD %.3f con %dx%d "
        "(ancla + preview).",
        compact_best,
        compact_best * IMAGE_PRICE_USD,
        first_grid[0],
        first_grid[1],
        compact_worst,
        compact_worst * IMAGE_PRICE_USD,
        last_grid[0],
        last_grid[1],
    )
    LOG.info(
        "Fallback recomendado: 4x3/1536 (15 lotes, ~USD 0.256) o "
        "3x3/1536 (20 lotes, ~USD 0.336)."
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    configure_logging(args.log_level)

    if args.list_models:
        return list_image_models()

    try:
        validate_batch_config()
    except ConfigError as exc:
        LOG.error(str(exc))
        return 2

    log_project_config()
    if args.dry_run:
        return dry_run_report()

    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        LOG.error(str(exc))
        return 2

    for directory in (FOTOS_ENTRADA, FOTOS_PROCESADAS, SPRITES_SALIDA):
        directory.mkdir(parents=True, exist_ok=True)

    if not settings.upload_references:
        LOG.info(
            "POLLINATIONS_UPLOAD_REFERENCES=0: las referencias se envían por "
            "Base64 a /v1/images/edits, sin URL pública temporal."
        )

    try:
        with PipelineLock(LOCK_FILE):
            if args.discard_raw_batches:
                settings = replace(settings, keep_raw_batches=False)
            pipeline = FairSpritePipeline(settings, force=args.force)
            return run_pipeline_mode(pipeline, args)
    except ConfigError as exc:
        LOG.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
