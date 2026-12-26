"""Zentrale Konfiguration von YOULO.

Alle Pfade lassen sich ueber Umgebungsvariablen umlenken, damit Tests mit
einem getrennten Datenordner laufen koennen.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Cloud-Erkennung: Railway, Render und lokale PORT-Vorgabe
IS_CLOUD = any(
    os.environ.get(key)
    for key in ("RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_ID", "RENDER", "DYNO", "PORT")
)


def _resolve_data_dir() -> Path:
    configured = os.environ.get("YOULO_DATA_DIR", "").strip()
    if configured:
        return Path(configured).resolve()
    # Railway/Render-Volume: /data nutzen, falls vorhanden
    if IS_CLOUD and Path("/data").is_dir():
        return Path("/data")
    return (BASE_DIR / "data").resolve()


DATA_DIR = _resolve_data_dir()
DB_PATH = DATA_DIR / "youlo.db"
UPLOAD_DIR = DATA_DIR / "uploads"
PUBLIC_UPLOAD_DIR = UPLOAD_DIR / "public"
AVATAR_DIR = PUBLIC_UPLOAD_DIR / "avatars"
VIDEO_DIR = PUBLIC_UPLOAD_DIR / "videos"
PRIVATE_UPLOAD_DIR = UPLOAD_DIR / "private"
CHAT_IMAGE_DIR = PRIVATE_UPLOAD_DIR / "chat"
EVIDENCE_DIR = PRIVATE_UPLOAD_DIR / "evidence"
VERIFICATION_DOC_DIR = PRIVATE_UPLOAD_DIR / "verification"
SEED_ASSETS_DIR = BASE_DIR / "seed_assets"
STATIC_DIR = BASE_DIR / "static"
LOGS_DIR = BASE_DIR / "logs"

APP_NAME = "YOULO"
APP_VERSION = "1.0.0-phase1-beta"
APP_TAGLINE = "Deine Bühne. Deine Welt. Sei du selbst."

HOST = os.environ.get("YOULO_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT") or os.environ.get("YOULO_PORT") or "8800")

# Cookies nur im Cloud-Betrieb (HTTPS) standardmaessig "secure"
COOKIE_SECURE = (
    os.environ.get("YOULO_COOKIE_SECURE", "")
    or ("1" if IS_CLOUD else "0")
) == "1"

# Zusaetzliche erlaubte CORS-Ursprünge (kommagetrennt), z. B. eigene Domain
ALLOWED_ORIGINS = [
    item.strip().rstrip("/")
    for item in os.environ.get("YOULO_ALLOWED_ORIGINS", "").split(",")
    if item.strip()
]

# Groessenlimits (Bytes)
MAX_REQUEST_BYTES = 110 * 1024 * 1024
MAX_VIDEO_BYTES = 80 * 1024 * 1024
MAX_AVATAR_BYTES = 5 * 1024 * 1024
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_EVIDENCE_BYTES = 15 * 1024 * 1024
MAX_DOC_BYTES = 8 * 1024 * 1024

# Sitzungen
ACCESS_TOKEN_TTL_SECONDS = 12 * 60 * 60
APPEAL_TOKEN_TTL_SECONDS = 30 * 60

# Anti-Scam-Limits fuer Kontaktanfragen
CONTACT_LIMITS = {
    "unverified": {"per_day": 3, "open": 5},
    "verified": {"per_day": 20, "open": 50},
}

MIN_AGE_YEARS = 18
MAX_AGE_YEARS = 120

SEED_ADMIN_EMAIL = os.environ.get("YOULO_ADMIN_EMAIL", "admin@youlo.local")
SEED_ADMIN_PASSWORD = os.environ.get("YOULO_ADMIN_PASSWORD", "YouloAdmin!2026")
SEED_DEMO_PASSWORD = os.environ.get("YOULO_DEMO_PASSWORD", "YouloDemo!2026")

# Persoenliches Hauptadmin-Konto (wird bei jedem Start idempotent sichergestellt)
SEED_OWNER_EMAIL = os.environ.get("YOULO_OWNER_EMAIL", "nordherzmusic@gmail.com").strip().lower()
SEED_OWNER_PASSWORD = os.environ.get("YOULO_OWNER_PASSWORD", "NordherzYoulo!2026")
SEED_OWNER_NAME = os.environ.get("YOULO_OWNER_NAME", "Nordherz Music")
SEED_OWNER_LEGAL = os.environ.get("YOULO_OWNER_LEGAL", "Nordherz Music")
SEED_OWNER_BIRTH = os.environ.get("YOULO_OWNER_BIRTH", "1990-01-01")


def ensure_dirs() -> None:
    """Legt alle benoetigten Datenordner an."""
    for folder in (
        DATA_DIR,
        UPLOAD_DIR,
        PUBLIC_UPLOAD_DIR,
        AVATAR_DIR,
        VIDEO_DIR,
        CHAT_IMAGE_DIR,
        PRIVATE_UPLOAD_DIR,
        EVIDENCE_DIR,
        VERIFICATION_DOC_DIR,
        LOGS_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)
