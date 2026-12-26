"""Datei-Uploads: Pruefung von Typ, Inhalt und Groesse.

Dateien werden nie unter ihrem Originalnamen gespeichert. Der Typ wird ueber
Endung UND Magic Bytes bzw. Pillow geprueft. SVG, HTML und PDF sind gesperrt.
"""
from __future__ import annotations

import io
import secrets
from pathlib import PurePosixPath

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from . import config

_CHUNK = 1024 * 1024
_IMAGE_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}
_VIDEO_TYPES = {
    "mp4": "video/mp4",
    "m4v": "video/mp4",
    "webm": "video/webm",
    "mov": "video/quicktime",
}


def api_error(status_code: int, message: str, code: str = "error", **extra) -> HTTPException:
    detail = {"code": code, "message": message}
    detail.update(extra)
    return HTTPException(status_code=status_code, detail=detail)


async def read_upload(file: UploadFile, max_bytes: int, label: str = "Datei") -> bytes:
    """Liest einen Upload mit hartem Groessenlimit."""
    data = bytearray()
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise api_error(413, f"{label} ist zu gross. Erlaubt sind hoechstens {limit_mb} MB.", "file_too_large")
    if not data:
        raise api_error(422, f"{label} ist leer.", "file_empty")
    return bytes(data)


def _suffix(filename: str | None) -> str:
    if not filename:
        return ""
    return PurePosixPath(filename.replace("\\", "/")).suffix.lower().lstrip(".")


def validate_video(data: bytes, filename: str | None) -> tuple[str, str]:
    ext = _suffix(filename)
    if ext not in _VIDEO_TYPES:
        raise api_error(422, "Nicht unterstuetztes Videoformat. Erlaubt sind MP4, M4V, MOV und WebM.", "invalid_video_type")
    if len(data) < 16:
        raise api_error(422, "Die Videodatei ist ungueltig.", "invalid_video")
    if ext in ("mp4", "m4v", "mov"):
        if data[4:8] != b"ftyp":
            raise api_error(422, "Die Videodatei ist kein gueltiges MP4/MOV.", "invalid_video")
    elif ext == "webm":
        if data[:4] != b"\x1a\x45\xdf\xa3":
            raise api_error(422, "Die Videodatei ist kein gueltiges WebM.", "invalid_video")
    return ext, _VIDEO_TYPES[ext]


def validate_image(data: bytes, filename: str | None = None) -> tuple[str, str]:
    """Prueft ein Bild mit Pillow und liefert (Endung, MIME-Typ)."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").upper()
            img.verify()
        if fmt not in _IMAGE_FORMATS:
            raise api_error(422, "Nicht unterstuetztes Bildformat. Erlaubt sind JPG, PNG und WebP.", "invalid_image_type")
        with Image.open(io.BytesIO(data)) as img2:
            width, height = img2.size
        if width < 1 or height < 1 or width > 12000 or height > 12000 or width * height > 40_000_000:
            raise api_error(422, "Die Bildabmessungen sind zu gross.", "invalid_image_size")
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise api_error(422, "Die Bilddatei ist beschaedigt oder ungueltig.", "invalid_image")
    ext, mime = _IMAGE_FORMATS[fmt]
    if filename is not None:
        declared = _suffix(filename)
        allowed_declared = {"jpg", "jpeg", "png", "webp"}
        if declared and declared not in allowed_declared:
            raise api_error(422, "Nicht unterstuetztes Bildformat. Erlaubt sind JPG, PNG und WebP.", "invalid_image_type")
    return ext, mime


def detect_evidence(data: bytes, filename: str | None) -> tuple[str, str, str]:
    """Erkennt Bild oder Video als Beweismittel. Liefert (kind, ext, mime)."""
    ext = _suffix(filename)
    if ext in _VIDEO_TYPES:
        video_ext, mime = validate_video(data, filename)
        return "video", video_ext, mime
    if ext in ("jpg", "jpeg", "png", "webp"):
        image_ext, mime = validate_image(data, filename)
        return "image", image_ext, mime
    raise api_error(422, "Beweismittel: Erlaubt sind JPG, PNG, WebP, MP4, M4V, MOV und WebM.", "invalid_evidence_type")


def new_filename(ext: str) -> str:
    return f"{secrets.token_hex(16)}.{ext}"
