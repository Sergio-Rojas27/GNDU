#!/usr/bin/env python3
"""API HTTP local para la app Android por USB.

No inicia el pipeline ni el watcher: solo recibe fotos, consulta el estado que
escribe `generar_sprites.py` y sirve resultados ya publicados.

Uso:
    python servidor_api.py
    adb reverse tcp:8765 tcp:8765   # en el PC, con el teléfono por USB

La app usa http://127.0.0.1:8765 desde el teléfono.
"""

from __future__ import annotations

import argparse
import io
import json
import mimetypes
import os
import re
import unicodedata
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parent
FOTOS_ENTRADA = ROOT / "fotos_entrada"
SPRITES_SALIDA = ROOT / "sprites_salida"
STATUS_FILE = SPRITES_SALIDA / ".estado.json"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
SPECIAL_MARKER = ".app_special"

STATIC_TOP_LEVEL = {
    "anchor.png",
    "master_sheet_180.png",
    "master_sheet_108.png",
    "guia_movimientos.png",
    "portrait.png",
    "preview.png",
    "manifest.json",
    "analysis.json",
    "run.json",
    "scale.json",
    "sheet_grids.json",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: UP017


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", ascii_value).strip("._-").lower()
    return value or "foto"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 1000):
        candidate = path.with_name(f"{path.stem}_{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"No se pudo encontrar un nombre libre para {path.name}")


def read_status() -> dict:
    if not STATUS_FILE.exists():
        return {
            "person": None,
            "phase": "idle",
            "message": "Sin trabajo en curso",
            "progress": 0.0,
            "output": None,
            "updated_utc": None,
        }
    try:
        payload = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except (OSError, ValueError):
        return {
            "person": None,
            "phase": "unknown",
            "message": "Estado ilegible",
            "progress": None,
            "output": None,
            "updated_utc": None,
        }


def pending_photos() -> list[str]:
    if not FOTOS_ENTRADA.exists():
        return []
    pending: list[str] = []
    for path in FOTOS_ENTRADA.iterdir():
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            pending.append(path.name)
        elif path.is_dir() and (path / SPECIAL_MARKER).is_file():
            pending.append(path.name)
    return sorted(pending)


def special_pair_ready(folder: Path) -> bool:
    return any(folder.glob("1.*")) and any(folder.glob("2.*"))


def list_people() -> list[dict]:
    if not SPRITES_SALIDA.exists():
        return []
    people: list[dict] = []
    for directory in sorted(SPRITES_SALIDA.iterdir()):
        if not directory.is_dir() or directory.name.startswith("."):
            continue
        run_file = directory / "run.json"
        if not run_file.exists():
            continue
        try:
            run = json.loads(run_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            run = {}
        people.append(
            {
                "person": directory.name,
                "completed": bool(run.get("completed")),
                "completed_utc": run.get("completed_utc"),
                "frame_count": run.get("frame_count"),
                "master_sheet": run.get("master_sheet"),
                "manifest_url": f"/api/people/{directory.name}/manifest",
            }
        )
    return people


def safe_person(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9._-]+", value)) and value not in {
        ".",
        "..",
    }


def safe_result_file(person: str, relative_path: str) -> Path | None:
    if not safe_person(person):
        return None
    base = (SPRITES_SALIDA / person).resolve()
    target = (base / relative_path).resolve()
    if target != base and base not in target.parents:
        return None
    try:
        parts = target.relative_to(base).parts
    except ValueError:
        return None
    if not parts or target.suffix.lower() not in {".png", ".json"}:
        return None
    if parts[0] in {"hojas", "frames", "qa"}:
        return target if target.is_file() else None
    if target.name in STATIC_TOP_LEVEL:
        return target if target.is_file() else None
    return None


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "FeriaSpritesAPI/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[api] {self.address_string()} {fmt % args}")

    def _headers(
        self,
        status: int,
        content_type: str,
        length: int,
        extra: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Access-Control-Allow-Origin", "*")
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()

    def _json(self, payload: object, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self._headers(status, "application/json; charset=utf-8", len(data))
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def _file(self, path: Path) -> None:
        data = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            self._headers(
                200,
                content_type,
                len(data),
                {"Cache-Control": "no-store"},
            )
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def _not_found(self, message: str = "No encontrado") -> None:
        self._json({"error": message}, HTTPStatus.NOT_FOUND)

    def do_OPTIONS(self) -> None:
        self._headers(
            HTTPStatus.NO_CONTENT,
            "text/plain",
            0,
            {
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, X-Filename",
            },
        )

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path in {"/", "/api"}:
            self._json(
                {
                    "name": "Feria Sprites API",
                    "status": "/api/status",
                    "people": "/api/people",
                    "upload": "POST /api/photos (raw image + X-Filename)",
                }
            )
            return
        if path in {"/health", "/api/health"}:
            self._json({"ok": True, "time": utc_now()})
            return
        if path in {"/status", "/api/status"}:
            self._json({"status": read_status(), "pending": pending_photos()})
            return
        if path in {"/people", "/api/people"}:
            self._json({"people": list_people()})
            return

        prefix = "/api/people/"
        if path.startswith(prefix):
            rest = path[len(prefix) :]
            if not rest:
                self._not_found("Falta la persona")
                return
            person, _, action = rest.partition("/")
            person = unquote(person)
            if not safe_person(person):
                self._not_found("Persona inválida")
                return
            if action in {"", "manifest"}:
                target = SPRITES_SALIDA / person / "manifest.json"
                if target.is_file():
                    self._file(target)
                else:
                    self._not_found("Manifest no encontrado")
                return
            if action == "file":
                relative_path = parse_qs(parsed.query).get("path", [""])[0]
                target = safe_result_file(person, unquote(relative_path))
                if target is None:
                    self._not_found("Archivo no permitido")
                    return
                self._file(target)
                return
        self._not_found()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        is_special = parsed.path.rstrip("/") == "/api/photos/special"
        if not is_special and parsed.path.rstrip("/") not in {
            "/api/photos",
            "/photos",
        }:
            self._not_found()
            return
        slot = (self.headers.get("X-Slot") or "").strip()
        if is_special and slot not in {"1", "2"}:
            self._json(
                {"error": "X-Slot debe ser 1 o 2"},
                HTTPStatus.BAD_REQUEST,
            )
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._json({"error": "Cuerpo vacío"}, HTTPStatus.BAD_REQUEST)
            return
        if length > MAX_UPLOAD_BYTES:
            self._json(
                {"error": f"Máximo {MAX_UPLOAD_BYTES // (1024 * 1024)} MB"},
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
            return
        raw = self.rfile.read(length)
        content_type = self.headers.get("Content-Type", "").split(";")[0].lower()
        filename = (
            self.headers.get("X-Filename")
            or parse_qs(parsed.query).get("name", [""])[0]
            or (f"{slot}.jpg" if is_special else "foto.jpg")
        )
        suffix = Path(unquote(filename)).suffix.lower()
        if suffix not in IMAGE_EXTENSIONS:
            suffix = ".jpg" if content_type in {"image/jpeg", "image/jpg"} else ""
            if content_type == "image/png":
                suffix = ".png"
        if suffix not in IMAGE_EXTENSIONS:
            self._json({"error": "Formato no soportado"}, HTTPStatus.BAD_REQUEST)
            return
        try:
            with Image.open(io.BytesIO(raw)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError):
            self._json({"error": "Imagen inválida"}, HTTPStatus.BAD_REQUEST)
            return

        FOTOS_ENTRADA.mkdir(parents=True, exist_ok=True)

        if is_special:
            folder_name = slugify(unquote(self.headers.get("X-Folder", "")))
            if not re.fullmatch(
                r"(profesor|estudiante)_[a-z0-9._-]+", folder_name
            ):
                self._json(
                    {"error": "X-Folder inválido"},
                    HTTPStatus.BAD_REQUEST,
                )
                return
            folder = FOTOS_ENTRADA / folder_name
            folder.mkdir(parents=True, exist_ok=True)
            marker = folder / SPECIAL_MARKER
            marker.unlink(missing_ok=True)
            for old in folder.glob(f"{slot}.*"):
                if old.name != f"{slot}{suffix}":
                    old.unlink(missing_ok=True)
            target = folder / f"{slot}{suffix}"
            temporary = folder / f".{slot}{suffix}.part"
            temporary.write_bytes(raw)
            os.replace(temporary, target)
            ready = special_pair_ready(folder)
            if ready:
                marker.write_text(
                    json.dumps(
                        {
                            "created_utc": utc_now(),
                            "source": "app",
                            "folder": folder_name,
                        },
                        ensure_ascii=False,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            self._json(
                {
                    "ok": True,
                    "folder": folder_name,
                    "slot": slot,
                    "filename": target.name,
                    "ready": ready,
                    "pending": len(pending_photos()),
                },
                HTTPStatus.CREATED,
            )
            return

        stem = slugify(Path(unquote(filename)).stem)
        target = unique_path(FOTOS_ENTRADA / f"{stem}{suffix}")
        temporary = target.with_name(f".{target.name}.part")
        temporary.write_bytes(raw)
        os.replace(temporary, target)
        self._json(
            {
                "ok": True,
                "filename": target.name,
                "pending": len(pending_photos()),
            },
            HTTPStatus.CREATED,
        )


class ApiServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    server = ApiServer((args.host, args.port), ApiHandler)
    print(f"API escuchando en http://{args.host}:{args.port}")
    print(f"USB: adb reverse tcp:{args.port} tcp:{args.port}")
    print("Watcher: .venv/bin/python generar_sprites.py")
    print("Ctrl+C para detener.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDetenido.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
