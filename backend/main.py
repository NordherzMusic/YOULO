"""YOULO REST-API und PWA-Auslieferung (FastAPI).

Phase 1: Geschlossene Beta ab 18 Jahren.
Start:  python run.py   (Port 8800)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import unicodedata
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, security
from .database import get_db, init_db, now_iso, parse_iso
from .security import (
    ALL_ROLES,
    BADGE_TOOLTIP,
    PERMISSIONS,
    REPORT_REASONS,
    ROLE_ADMIN,
    ROLE_LABELS,
    ROLE_MODERATOR,
    ROLE_UNVERIFIED,
    ROLE_VERIFIED,
    SAFETY_WARNING,
    STAFF_ROLES,
    VERIFIED_ROLES,
    ROLE_LABELS as _ROLE_LABELS,
    TokenError,
    age_in_years,
    contains_link,
    create_token,
    decode_token,
    detect_scam,
    doc_fingerprint,
    hash_password,
    is_staff_role,
    is_verified_role,
    normalize_display_name,
    normalize_email,
    parse_birth_date,
    private_user,
    public_user,
    rate_limiter,
    valid_email,
    validate_password_strength,
    verify_password,
)
from .uploads import (
    api_error,
    detect_evidence,
    new_filename,
    read_upload,
    validate_image,
    validate_video,
)

config.ensure_dirs()

CONTACT_LIMITS = config.CONTACT_LIMITS
COOKIE_NAME = "youlo_token"
UTC = timezone.utc

# ---------------------------------------------------------------------------
# App & Middleware
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(_: FastAPI):
    config.ensure_dirs()
    init_db()
    from .seed import seed_demo, seed_owner_admin

    seed_demo()
    # Hauptadmin-Konto automatisch im Cloud-Betrieb (oder per Flag) anlegen
    if config.IS_CLOUD or os.environ.get("YOULO_SEED_OWNER", "0") == "1":
        seed_owner_admin()
    yield


app = FastAPI(
    title="YOULO API",
    version=config.APP_VERSION,
    docs_url=None,
    redoc_url=None,
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# CORS fuer oeffentliche Domains (Railway/Render/eigene Domain)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_origin_regex=r"^https?://([a-z0-9-]+\.)*(up\.railway\.app|onrender\.com|railway\.app)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"],
)


def _origin_matches_host(origin: str, host: str) -> bool:
    if not origin or not host:
        return False
    origin_netloc = urlsplit(origin).netloc.lower()
    origin_host = (urlsplit(origin).hostname or "").lower()
    host_clean = host.lower()
    host_name = host_clean.split(":", 1)[0]
    if origin_netloc == host_clean or origin_host == host_name:
        return True
    if origin.rstrip("/") in config.ALLOWED_ORIGINS:
        return True
    suffix = ".up.railway.app", ".onrender.com"
    return origin_host.endswith(suffix)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # 1) Fruehe Groessenpruefung gegen riesige Request-Bodies
    if request.method in ("POST", "PUT", "PATCH"):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > config.MAX_REQUEST_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": {"code": "request_too_large", "message": "Die Anfrage ist zu gross."}},
            )
        # 2) CSRF-Zusatzschutz fuer Cookie-Anfragen: Origin muss zur eigenen Host passen
        #    (inkl. Reverse-Proxy-Header und Railway/Render-Domains)
        origin = request.headers.get("origin")
        if origin:
            host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
            if not _origin_matches_host(origin, host):
                return JSONResponse(
                    status_code=403,
                    content={"detail": {"code": "bad_origin", "message": "Ungueltige Herkunft der Anfrage."}},
                )

    response = await call_next(request)

    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "no-referrer")
    headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    headers.setdefault(
        "Content-Security-Policy",
        os.environ.get(
            "YOULO_CSP",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
            "worker-src 'self' blob:; manifest-src 'self'; font-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        ),
    )
    if request.url.path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
    if request.url.scheme == "https":
        headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


# ---------------------------------------------------------------------------
# Datenbankabhaengigkeit & Auth-Abhaengigkeiten
# ---------------------------------------------------------------------------


def db_session() -> Iterator[sqlite3.Connection]:
    with get_db() as conn:
        yield conn


def _token_from_request(request: Request, allow_cookie: bool = True) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if token:
            return token
    if allow_cookie:
        cookie = request.cookies.get(COOKIE_NAME)
        if cookie:
            return cookie
    return None


def _refresh_account_status(conn: sqlite3.Connection, row: sqlite3.Row) -> sqlite3.Row:
    """Hebt abgelaufene befristete Sperren automatisch auf."""
    if row["status"] == "suspended" and row["suspended_until"]:
        until = parse_iso(row["suspended_until"])
        if until and until <= datetime.now(UTC):
            conn.execute(
                "UPDATE users SET status = 'active', status_reason = NULL, suspended_until = NULL WHERE id = ?",
                (row["id"],),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return row


def _blocked_detail(user_row: sqlite3.Row) -> dict[str, Any]:
    if user_row["status"] == "suspended":
        message = "Dein Konto ist voruebergehend gesperrt. Du kannst Einspruch einlegen."
    else:
        message = "Dein Konto wurde dauerhaft gesperrt. Du kannst Einspruch einlegen."
    return {
        "code": "ACCOUNT_BLOCKED",
        "message": message,
        "status": user_row["status"],
        "status_reason": user_row["status_reason"],
        "suspended_until": user_row["suspended_until"],
        "appeal_token": security.issue_appeal_token(user_row["id"]),
        "appeal_expires_in": config.APPEAL_TOKEN_TTL_SECONDS,
    }


def get_current_user(
    request: Request, conn: sqlite3.Connection = Depends(db_session)
) -> sqlite3.Row:
    token = _token_from_request(request, allow_cookie=True)
    if not token:
        raise api_error(401, "Bitte melde dich an.", "not_authenticated")
    try:
        payload = decode_token(token, expected_type="access")
    except TokenError:
        raise api_error(401, "Deine Sitzung ist ungueltig oder abgelaufen. Bitte melde dich erneut an.", "invalid_token")
    row = conn.execute("SELECT * FROM users WHERE id = ?", (int(payload["sub"]),)).fetchone()
    if not row:
        raise api_error(401, "Konto nicht gefunden. Bitte melde dich erneut an.", "invalid_token")
    row = _refresh_account_status(conn, row)
    if row["status"] != "active":
        raise HTTPException(status_code=403, detail=_blocked_detail(row))
    return row


def get_staff(user: sqlite3.Row = Depends(get_current_user)) -> sqlite3.Row:
    if not is_staff_role(user["role"]):
        raise api_error(403, "Kein Zugriff. Diese Funktion ist dem Sicherheitsteam vorbehalten.", "staff_only")
    return user


def get_admin(user: sqlite3.Row = Depends(get_current_user)) -> sqlite3.Row:
    if user["role"] != ROLE_ADMIN:
        raise api_error(403, "Kein Zugriff. Diese Funktion ist der Hauptadministration vorbehalten.", "admin_only")
    return user


def get_appeal_user(request: Request, conn: sqlite3.Connection = Depends(db_session)) -> sqlite3.Row:
    """Authentifiziert ein kurzlebiges Einspruchs-Token (nur Authorization-Header)."""
    token = _token_from_request(request, allow_cookie=False)
    if not token:
        raise api_error(401, "Einspruchs-Sitzung fehlt. Bitte melde dich erneut an, um Einspruch einzulegen.", "appeal_token_missing")
    try:
        payload = decode_token(token, expected_type="appeal")
    except TokenError:
        raise api_error(401, "Die Einspruchs-Sitzung ist abgelaufen. Bitte melde dich erneut an.", "appeal_token_invalid")
    row = conn.execute("SELECT * FROM users WHERE id = ?", (int(payload["sub"]),)).fetchone()
    if not row:
        raise api_error(401, "Konto nicht gefunden.", "appeal_token_invalid")
    return _refresh_account_status(conn, row)


def _enforce_rate(request: Request, bucket: str, limit: int, window_seconds: int) -> None:
    host = request.client.host if request.client else "unknown"
    if not rate_limiter.check(f"{bucket}:{host}", limit, window_seconds):
        raise api_error(429, "Zu viele Anfragen. Bitte warte einen Moment und versuche es erneut.", "rate_limited")


def _hours_ago_iso(hours: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours)).isoformat(timespec="seconds")


def _raw_request_origin(request: Request) -> str:
    return str(request.base_url).rstrip("/")


# ---------------------------------------------------------------------------
# Antwort-Helfer
# ---------------------------------------------------------------------------

_DISPLAY_RE = re.compile(r"^[0-9A-Za-zÄÖÜäöüßÀ-ÿ._\- ]+$")
_RESERVED_NAMES = {
    "admin", "administrator", "moderator", "moderation", "youlo", "youlo support",
    "youlo team", "sicherheitsteam", "support", "offiziell", "official",
}
_LIVE_MSG_LIMIT = (10, 15)


def _set_auth_cookie(response: JSONResponse, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=config.ACCESS_TOKEN_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        path="/",
    )


def _auth_response(user_row: sqlite3.Row, status_code: int = 200) -> JSONResponse:
    token = create_token(user_row["id"], token_type="access")
    response = JSONResponse({"token": token, "user": private_user(user_row)}, status_code=status_code)
    _set_auth_cookie(response, token)
    return response


def _validate_display_name(raw: str) -> str:
    name = normalize_display_name(raw)
    if len(name) < 2 or len(name) > 30:
        raise api_error(422, "Der oeffentliche Kuenstlername muss 2 bis 30 Zeichen lang sein.", "invalid_display_name")
    if not _DISPLAY_RE.fullmatch(name) or not any(ch.isalpha() for ch in name):
        raise api_error(
            422,
            "Der Kuenstlername darf nur Buchstaben, Zahlen, Leerzeichen, Punkt, Bindestrich und Unterstrich enthalten.",
            "invalid_display_name",
        )
    if any(ch.isdigit() for ch in name) and sum(ch.isalpha() for ch in name) < 2:
        raise api_error(422, "Bitte gib einen lesbaren Kuenstlernamen an.", "invalid_display_name")
    if name.casefold().strip(" ._-") in _RESERVED_NAMES:
        raise api_error(422, "Dieser Name ist reserviert. Bitte waehle einen anderen Kuenstlernamen.", "reserved_display_name")
    return name


def _validate_legal_name(raw: str) -> str:
    name = normalize_display_name(raw)
    if len(name) < 2 or len(name) > 120:
        raise api_error(422, "Bitte gib deinen Klarnamen mit 2 bis 120 Zeichen an.", "invalid_legal_name")
    if re.search(r"[<>{}\x00-\x1f]", name) or sum(ch.isalpha() for ch in name) < 2:
        raise api_error(422, "Bitte gib einen gueltigen Klarnamen an.", "invalid_legal_name")
    return name


def _validate_birth_date(raw: str) -> str:
    born = parse_birth_date(raw or "")
    if not born:
        raise api_error(422, "Bitte gib ein gueltiges Geburtsdatum im Format JJJJ-MM-TT an.", "invalid_birth_date")
    if born > date.today():
        raise api_error(422, "Das Geburtsdatum liegt in der Zukunft.", "invalid_birth_date")
    age = age_in_years(born)
    if age < config.MIN_AGE_YEARS:
        raise api_error(403, "YOULO ist in Phase 1 eine geschlossene Beta ab 18 Jahren. Du musst mindestens 18 Jahre alt sein.", "underage")
    if age > config.MAX_AGE_YEARS:
        raise api_error(422, "Bitte pruefe dein Geburtsdatum.", "invalid_birth_date")
    return born.isoformat()


def _public_card(row: sqlite3.Row, prefix: str = "author_", id_override: int | None = None) -> dict[str, Any]:
    keys = set(row.keys())
    role = row[f"{prefix}role"]
    verified = is_verified_role(role)
    return {
        "id": id_override if id_override is not None else row[f"{prefix}id"],
        "display_name": row[f"{prefix}display_name"],
        "avatar_url": row[f"{prefix}avatar_url"] if f"{prefix}avatar_url" in keys else None,
        "role": role,
        "role_label": _ROLE_LABELS.get(role, role),
        "is_verified": verified,
        "verified_at": (row[f"{prefix}verified_at"] if f"{prefix}verified_at" in keys else None) if verified else None,
        "badge_tooltip": BADGE_TOOLTIP if verified else None,
    }


def _fetch_user(conn: sqlite3.Connection, user_id: int | None) -> sqlite3.Row | None:
    if user_id is None:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def _log_action(
    conn: sqlite3.Connection,
    actor_id: int | None,
    action: str,
    target_type: str | None,
    target_id: int | None,
    target_user_id: int | None,
    reason: str,
    report_id: int | None = None,
) -> None:
    conn.execute(
        "INSERT INTO moderation_actions (actor_id, action, target_type, target_id, target_user_id, reason, report_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (actor_id, action, target_type, target_id, target_user_id, reason, report_id, now_iso()),
    )


def _can_act_on_user(actor: sqlite3.Row, target: sqlite3.Row, room_host_mode: bool = False) -> bool:
    """Hierarchie: Moderator > normale Mitglieder; Admin > Moderator; niemand > Admin."""
    if actor["id"] == target["id"]:
        return False
    if actor["role"] == ROLE_ADMIN:
        return target["role"] != ROLE_ADMIN
    if room_host_mode and not is_staff_role(actor["role"]):
        return target["role"] not in STAFF_ROLES
    if actor["role"] == ROLE_MODERATOR:
        return target["role"] not in STAFF_ROLES
    return False


# ---------------------------------------------------------------------------
# Pydantic-Eingabemodelle
# ---------------------------------------------------------------------------


class RegisterIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)
    display_name: str = Field(max_length=80)
    legal_name: str = Field(max_length=160)
    birth_date: str = Field(max_length=20)
    age_confirmed: bool = False
    accept_terms: bool = False


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class MeUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    extended_safety: bool | None = None


class ContactRequestIn(BaseModel):
    receiver_id: int
    note: str = Field(default="", max_length=200)


class ContactRespondIn(BaseModel):
    accept: bool


class MessageIn(BaseModel):
    body: str = Field(max_length=2000)


class CommentIn(BaseModel):
    body: str = Field(max_length=1000)


class LiveCreateIn(BaseModel):
    title: str = Field(max_length=120)
    description: str = Field(default="", max_length=500)
    room_type: str = "solo"
    cohost_id: int | None = None
    scheduled_at: str | None = None


class LiveMessageIn(BaseModel):
    body: str = Field(max_length=500)


class LiveBanIn(BaseModel):
    user_id: int
    reason: str = Field(max_length=300)


class CommunityCreateIn(BaseModel):
    name: str = Field(max_length=60)
    description: str = Field(default="", max_length=500)
    topic: str = Field(default="", max_length=40)


class CommunityPostIn(BaseModel):
    body: str = Field(max_length=2000)


class SongIn(BaseModel):
    title: str = Field(max_length=100)
    artist: str = Field(max_length=80)
    description: str = Field(default="", max_length=500)


class RadioShowIn(BaseModel):
    title: str = Field(max_length=100)
    description: str = Field(default="", max_length=500)
    scheduled_at: str | None = None


class AppealIn(BaseModel):
    reason: str = Field(max_length=2000)


class AppealDecideIn(BaseModel):
    accept: bool
    note: str = Field(max_length=1500)


class VerificationReviewIn(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=1000)


class ResolveIn(BaseModel):
    status: str = Field(max_length=20)
    action: str = Field(default="none", max_length=30)
    resolution: str = Field(max_length=1500)
    duration_days: int | None = None


class RoleUpdateIn(BaseModel):
    role: str = Field(max_length=20)
    reason: str = Field(max_length=500)


# ---------------------------------------------------------------------------
# Meta, Health, PWA-Auslieferung
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health(conn: sqlite3.Connection = Depends(db_session)) -> dict[str, Any]:
    conn.execute("SELECT 1").fetchone()
    return {"status": "ok", "app": config.APP_NAME, "version": config.APP_VERSION, "time": now_iso()}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    return {
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
        "tagline": config.APP_TAGLINE,
        "phase": "Geschlossene Beta ab 18 Jahren",
        "min_age": config.MIN_AGE_YEARS,
        "badge_tooltip": BADGE_TOOLTIP,
        "safety_warning": SAFETY_WARNING,
        "roles": [
            {"value": role, "label": ROLE_LABELS[role], "permissions": PERMISSIONS[role]}
            for role in ALL_ROLES
        ],
        "report_reasons": [{"value": k, "label": v} for k, v in REPORT_REASONS.items()],
        "contact_limits": CONTACT_LIMITS,
        "upload_limits_mb": {
            "video": config.MAX_VIDEO_BYTES // (1024 * 1024),
            "avatar": config.MAX_AVATAR_BYTES // (1024 * 1024),
            "chat_image": config.MAX_IMAGE_BYTES // (1024 * 1024),
            "evidence": config.MAX_EVIDENCE_BYTES // (1024 * 1024),
            "verification_document": config.MAX_DOC_BYTES // (1024 * 1024),
        },
        "verification_document_types": {
            "id_card": "Personalausweis",
            "passport": "Reisepass",
            "residence_permit": "Aufenthaltstitel",
        },
    }


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker() -> FileResponse:
    return FileResponse(
        config.STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


# ---------------------------------------------------------------------------
# Authentifizierung
# ---------------------------------------------------------------------------


def _dummy_hash() -> str:
    return hash_password("YOULO-dummy-password-1")


@app.post("/api/auth/register", status_code=201)
async def register(
    body: RegisterIn, request: Request, conn: sqlite3.Connection = Depends(db_session)
):
    _enforce_rate(request, "register", 20, 600)
    email = normalize_email(body.email)
    if not valid_email(email):
        raise api_error(422, "Bitte gib eine gueltige E-Mail-Adresse an.", "invalid_email")
    pw_error = validate_password_strength(body.password)
    if pw_error:
        raise api_error(422, pw_error, "weak_password")
    display_name = _validate_display_name(body.display_name)
    legal_name = _validate_legal_name(body.legal_name)
    birth_date = _validate_birth_date(body.birth_date)
    if not body.age_confirmed:
        raise api_error(422, "Bitte bestaetige, dass du mindestens 18 Jahre alt bist.", "age_not_confirmed")
    if not body.accept_terms:
        raise api_error(422, "Bitte akzeptiere die Nutzungsbedingungen und die Datenschutzhinweise.", "terms_not_accepted")

    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise api_error(409, "Fuer diese E-Mail-Adresse gibt es bereits ein Konto. Bitte melde dich an.", "email_taken")
    if conn.execute("SELECT 1 FROM users WHERE display_name = ?", (display_name,)).fetchone():
        raise api_error(409, "Dieser Kuenstlername ist bereits vergeben. Bitte waehle einen anderen.", "display_name_taken")

    now = now_iso()
    try:
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, display_name, legal_name, birth_date, role, status, "
            "age_confirmed_at, terms_accepted_at, created_at) VALUES (?, ?, ?, ?, ?, 'unverified', 'active', ?, ?, ?)",
            (email, hash_password(body.password), display_name, legal_name, birth_date, now, now, now),
        )
    except sqlite3.IntegrityError:
        raise api_error(409, "E-Mail-Adresse oder Kuenstlername ist bereits vergeben.", "already_taken")
    row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _auth_response(row, status_code=201)


@app.post("/api/auth/login")
async def login(
    body: LoginIn, request: Request, conn: sqlite3.Connection = Depends(db_session)
):
    _enforce_rate(request, "login", 40, 300)
    email = normalize_email(body.email)
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row:
        verify_password(body.password, _dummy_hash())
        raise api_error(401, "E-Mail-Adresse oder Passwort ist falsch.", "invalid_credentials")
    if not verify_password(body.password, row["password_hash"]):
        raise api_error(401, "E-Mail-Adresse oder Passwort ist falsch.", "invalid_credentials")
    row = _refresh_account_status(conn, row)
    if row["status"] != "active":
        return JSONResponse(status_code=403, content={"detail": _blocked_detail(row)})
    return _auth_response(row, status_code=200)


@app.post("/api/auth/logout")
def logout() -> JSONResponse:
    response = JSONResponse({"ok": True})
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return response


@app.get("/api/auth/me")
def auth_me(user: sqlite3.Row = Depends(get_current_user)) -> dict[str, Any]:
    return {"user": private_user(user)}


@app.patch("/api/auth/me")
def update_me(
    body: MeUpdateIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if body.display_name is None and body.extended_safety is None:
        raise api_error(422, "Keine Aenderungen angegeben.", "empty_update")
    if body.display_name is not None:
        name = _validate_display_name(body.display_name)
        other = conn.execute("SELECT id FROM users WHERE display_name = ? AND id <> ?", (name, user["id"])).fetchone()
        if other:
            raise api_error(409, "Dieser Kuenstlername ist bereits vergeben. Bitte waehle einen anderen.", "display_name_taken")
        try:
            conn.execute("UPDATE users SET display_name = ? WHERE id = ?", (name, user["id"]))
        except sqlite3.IntegrityError:
            raise api_error(409, "Dieser Kuenstlername ist bereits vergeben.", "display_name_taken")
    if body.extended_safety is not None:
        conn.execute(
            "UPDATE users SET extended_safety = ? WHERE id = ?", (1 if body.extended_safety else 0, user["id"])
        )
    fresh = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return {"user": private_user(fresh)}


@app.post("/api/auth/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    data = await read_upload(file, config.MAX_AVATAR_BYTES, "Profilbild")
    ext, _mime = validate_image(data, file.filename)
    filename = new_filename(ext)
    target = config.AVATAR_DIR / filename
    target.write_bytes(data)
    url = f"/uploads/avatars/{filename}"
    old = user["avatar_url"]
    conn.execute("UPDATE users SET avatar_url = ? WHERE id = ?", (url, user["id"]))
    if old and old.startswith("/uploads/avatars/"):
        old_path = config.AVATAR_DIR / Path(old).name
        try:
            if old_path.exists() and old_path.parent == config.AVATAR_DIR:
                old_path.unlink()
        except OSError:
            pass
    fresh = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return {"user": private_user(fresh)}


# ---------------------------------------------------------------------------
# Kostenlose Verifizierung
# ---------------------------------------------------------------------------

_DOC_TYPES = {"id_card": "Personalausweis", "passport": "Reisepass", "residence_permit": "Aufenthaltstitel"}


def _verification_out(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "full_name": row["full_name"],
        "document_type": row["document_type"],
        "document_type_label": _DOC_TYPES.get(row["document_type"], row["document_type"]),
        "doc_last4": row["doc_last4"],
        "motivation": row["motivation"],
        "has_document": bool(row["document_path"]),
        "status": row["status"],
        "review_note": row["review_note"],
        "reviewed_at": row["reviewed_at"],
        "created_at": row["created_at"],
    }


@app.get("/api/verification/me")
def my_verification(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    latest = conn.execute(
        "SELECT * FROM verification_requests WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user["id"],)
    ).fetchone()
    return {
        "is_verified": is_verified_role(user["role"]),
        "badge_tooltip": BADGE_TOOLTIP,
        "request": _verification_out(latest) if latest else None,
        "can_submit": (not is_verified_role(user["role"])) and (latest is None or latest["status"] != "pending"),
    }


@app.post("/api/verification/requests", status_code=201)
async def submit_verification(
    request: Request,
    full_name: str = Form(...),
    document_type: str = Form(...),
    document_number: str = Form(...),
    motivation: str = Form(""),
    document_file: UploadFile | None = File(None),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
):
    _enforce_rate(request, "verification", 10, 600)
    if is_verified_role(user["role"]):
        raise api_error(409, "Dein Konto ist bereits verifiziert. Das Echtheitszeichen ist dauerhaft kostenlos.", "already_verified")
    pending = conn.execute(
        "SELECT id FROM verification_requests WHERE user_id = ? AND status = 'pending'", (user["id"],)
    ).fetchone()
    if pending:
        raise api_error(409, "Deine Identitaetspruefung wird bereits geprueft. Bitte warte auf die Entscheidung.", "verification_pending")
    if document_type not in _DOC_TYPES:
        raise api_error(422, "Bitte waehle eine gueltige Ausweisart.", "invalid_document_type")
    check_name = normalize_display_name(full_name)
    if check_name.casefold() != normalize_display_name(user["legal_name"]).casefold():
        raise api_error(
            422,
            "Der Pruefname muss mit dem bei der Registrierung angegebenen Klarnamen uebereinstimmen.",
            "name_mismatch",
        )
    normalized_number = re.sub(r"[\s\-]", "", document_number or "").upper()
    if not re.fullmatch(r"[A-Z0-9]{6,40}", normalized_number):
        raise api_error(422, "Bitte gib eine gueltige Ausweisnummer mit 6 bis 40 Zeichen an.", "invalid_document_number")
    motivation_clean = (motivation or "").strip()
    if len(motivation_clean) > 500:
        raise api_error(422, "Die Begruendung darf hoechstens 500 Zeichen lang sein.", "motivation_too_long")

    doc_saved_path: str | None = None
    doc_mime: str | None = None
    if document_file is not None and document_file.filename:
        data = await read_upload(document_file, config.MAX_DOC_BYTES, "Pruefdokument")
        ext, doc_mime = validate_image(data, document_file.filename)
        filename = new_filename(ext)
        (config.VERIFICATION_DOC_DIR / filename).write_bytes(data)
        doc_saved_path = f"verification/{filename}"
    elif document_file is not None and not document_file.filename:
        document_file = None

    last4, fingerprint = doc_fingerprint(normalized_number)
    try:
        cur = conn.execute(
            "INSERT INTO verification_requests (user_id, full_name, document_type, doc_last4, doc_hash, motivation, "
            "document_path, document_mime, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
            (user["id"], check_name, document_type, last4, fingerprint, motivation_clean or None,
             doc_saved_path, doc_mime, now_iso()),
        )
    except sqlite3.IntegrityError:
        if doc_saved_path:
            try:
                (config.PRIVATE_UPLOAD_DIR / doc_saved_path).unlink(missing_ok=True)
            except OSError:
                pass
        raise api_error(409, "Deine Identitaetspruefung wird bereits geprueft.", "verification_pending")
    row = conn.execute("SELECT * FROM verification_requests WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {
        "request": _verification_out(row),
        "message": "Dein Antrag ist eingegangen. Das Sicherheitsteam prueft ihn von Hand. Die Verifizierung ist kostenlos und nicht kaeuflich.",
    }


# ---------------------------------------------------------------------------
# Oeffentliche Profile
# ---------------------------------------------------------------------------


@app.get("/api/members")
def list_members(
    query: str = Query("", max_length=60),
    verified_only: bool = Query(False),
    limit: int = Query(24, ge=1, le=50),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    """Oeffentliches Mitgliederverzeichnis fuer Kontakte und Co-Host-Auswahl."""
    q = query.strip()
    sql = "SELECT * FROM users WHERE id <> ? AND status = 'active'"
    params: list[Any] = [user["id"]]
    if verified_only:
        sql += " AND role IN ('verified', 'moderator', 'admin')"
    if q:
        sql += " AND display_name LIKE ?"
        params.append(f"%{q}%")
    sql += " ORDER BY CASE role WHEN 'admin' THEN 0 WHEN 'moderator' THEN 1 WHEN 'verified' THEN 2 ELSE 3 END, display_name COLLATE NOCASE ASC LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return {"items": [public_user(r) for r in rows]}


@app.get("/api/users/{user_id}")
def public_profile(
    user_id: int,
    viewer: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    row = _fetch_user(conn, user_id)
    if not row:
        raise api_error(404, "Profil nicht gefunden.", "not_found")
    active_row = _refresh_account_status(conn, row)
    data = public_user(active_row)
    data.update(
        {
            "is_self": viewer["id"] == user_id,
            "stats": {
                "videos": conn.execute(
                    "SELECT COUNT(*) FROM videos WHERE user_id = ? AND is_removed = 0", (user_id,)
                ).fetchone()[0],
                "likes_received": conn.execute(
                    "SELECT COUNT(*) FROM likes l JOIN videos v ON v.id = l.video_id WHERE v.user_id = ? AND v.is_removed = 0",
                    (user_id,),
                ).fetchone()[0],
            },
        }
    )
    # Hinweis: Bei gesperrten Konten bleibt das Profil oeffentlich nicht sichtbar.
    if active_row["status"] != "active":
        raise api_error(404, "Profil nicht gefunden.", "not_found")
    return {"profile": data}


# ---------------------------------------------------------------------------
# Kurzvideos
# ---------------------------------------------------------------------------

_VIDEO_SELECT = """
SELECT v.id, v.user_id, v.caption, v.video_path, v.mime_type, v.size_bytes, v.share_count, v.is_removed, v.created_at,
       v.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url,
       u.role AS author_role, u.verified_at AS author_verified_at,
       (SELECT COUNT(*) FROM likes l WHERE l.video_id = v.id) AS like_count,
       (SELECT COUNT(*) FROM comments c WHERE c.video_id = v.id AND c.is_hidden = 0) AS comment_count,
       EXISTS(SELECT 1 FROM likes l2 WHERE l2.video_id = v.id AND l2.user_id = ?) AS liked_by_me
FROM videos v JOIN users u ON u.id = v.user_id
"""


def _video_out(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "caption": row["caption"],
        "video_url": f"/uploads/{row['video_path']}",
        "mime_type": row["mime_type"],
        "share_count": row["share_count"],
        "like_count": row["like_count"],
        "comment_count": row["comment_count"],
        "liked_by_me": bool(row["liked_by_me"]),
        "created_at": row["created_at"],
        "author": _public_card(row),
    }


def _get_active_video(conn: sqlite3.Connection, video_id: int, viewer_id: int) -> sqlite3.Row | None:
    return conn.execute(
        _VIDEO_SELECT + " WHERE v.id = ? AND v.is_removed = 0", (viewer_id, video_id)
    ).fetchone()


@app.post("/api/videos", status_code=201)
async def upload_video(
    request: Request,
    caption: str = Form(""),
    file: UploadFile = File(...),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    daily_limit = 20 if is_verified_role(user["role"]) else 5
    recent = conn.execute(
        "SELECT COUNT(*) FROM videos WHERE user_id = ? AND created_at >= ?", (user["id"], _hours_ago_iso(24))
    ).fetchone()[0]
    if recent >= daily_limit:
        code = "daily_video_limit"
        if is_verified_role(user["role"]):
            raise api_error(429, f"Tageslimit erreicht: Du kannst als verifiziertes Mitglied hoechstens {daily_limit} Videos pro 24 Stunden hochladen.", code)
        raise api_error(
            429,
            f"Tageslimit erreicht: Unverifizierte Konten koennen hoechstens {daily_limit} Videos pro 24 Stunden hochladen. Mit kostenloser Verifizierung steigt das Limit auf 20.",
            code,
        )
    caption_clean = (caption or "").strip()
    if len(caption_clean) > 300:
        raise api_error(422, "Die Bildunterschrift darf hoechstens 300 Zeichen lang sein.", "caption_too_long")
    data = await read_upload(file, config.MAX_VIDEO_BYTES, "Video")
    ext, mime = validate_video(data, file.filename)
    filename = new_filename(ext)
    (config.VIDEO_DIR / filename).write_bytes(data)
    rel_path = f"videos/{filename}"
    try:
        cur = conn.execute(
            "INSERT INTO videos (user_id, caption, video_path, mime_type, size_bytes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], caption_clean, rel_path, mime, len(data), now_iso()),
        )
    except Exception:
        try:
            (config.VIDEO_DIR / filename).unlink(missing_ok=True)
        except OSError:
            pass
        raise
    row = _get_active_video(conn, cur.lastrowid, user["id"])
    return {"video": _video_out(row)}


def _foryou_order(rows: list[sqlite3.Row], author_counts: dict[int, int]) -> list[sqlite3.Row]:
    """Transparenter For-You-Mix: Frische + Interaktion + Extra-Sichtbarkeit fuer kleine Creator."""
    now = datetime.now(UTC)
    scored: list[tuple[float, sqlite3.Row]] = []
    for row in rows:
        created = parse_iso(row["created_at"]) or now
        age_hours = max(0.0, (now - created).total_seconds() / 3600.0)
        engagement = row["like_count"] * 2 + row["comment_count"] * 3 + row["share_count"] * 2
        score = 3.0 / (1.0 + age_hours / 18.0) + 0.6 * engagement
        # Kleine Creator (weniger als 3 aktive Videos) erhalten einen Bonus.
        if author_counts.get(row["user_id"], 0) < 3:
            score += 2.5
        if not is_verified_role(row["author_role"]):
            score += 0.3
        scored.append((score, row))
    scored.sort(key=lambda item: (item[0], item[1]["created_at"], item[1]["id"]), reverse=True)
    ordered = [row for _score, row in scored]
    # Vielfalt: nicht mehr als 2 Beitraege desselben Creators direkt hintereinander.
    result: list[sqlite3.Row] = []
    remaining = ordered[:]
    while remaining:
        pick_index = 0
        if len(result) >= 2 and result[-1]["user_id"] == result[-2]["user_id"]:
            for idx, candidate in enumerate(remaining):
                if candidate["user_id"] != result[-1]["user_id"]:
                    pick_index = idx
                    break
        result.append(remaining.pop(pick_index))
    return result


@app.get("/api/videos")
def list_videos(
    tab: str = Query("foryou"),
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=10000),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if tab not in ("foryou", "chronological"):
        raise api_error(422, "Unbekannter Feed-Tab. Erlaubt: foryou, chronological.", "invalid_tab")
    if tab == "chronological":
        rows = conn.execute(
            _VIDEO_SELECT + " WHERE v.is_removed = 0 ORDER BY v.created_at DESC, v.id DESC LIMIT ? OFFSET ?",
            (user["id"], limit, offset),
        ).fetchall()
        items = [_video_out(r) for r in rows]
    else:
        candidates = conn.execute(
            _VIDEO_SELECT + " WHERE v.is_removed = 0 ORDER BY v.created_at DESC LIMIT 600", (user["id"],)
        ).fetchall()
        counts = {
            r["user_id"]: r["n"]
            for r in conn.execute(
                "SELECT user_id, COUNT(*) AS n FROM videos WHERE is_removed = 0 GROUP BY user_id"
            ).fetchall()
        }
        ordered = _foryou_order(list(candidates), counts)
        items = [_video_out(r) for r in ordered[offset: offset + limit]]
    return {"tab": tab, "items": items, "limit": limit, "offset": offset, "has_more": len(items) == limit}


@app.get("/api/videos/{video_id}")
def get_video(
    video_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    row = _get_active_video(conn, video_id, user["id"])
    if not row:
        raise api_error(404, "Video nicht gefunden oder wurde entfernt.", "not_found")
    return {"video": _video_out(row)}


@app.get("/api/users/{user_id}/videos")
def list_user_videos(
    user_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    owner = _fetch_user(conn, user_id)
    if not owner:
        raise api_error(404, "Profil nicht gefunden.", "not_found")
    owner = _refresh_account_status(conn, owner)
    if owner["status"] != "active":
        raise api_error(404, "Profil nicht gefunden.", "not_found")
    rows = conn.execute(
        _VIDEO_SELECT + " WHERE v.user_id = ? AND v.is_removed = 0 ORDER BY v.created_at DESC, v.id DESC LIMIT 50",
        (user["id"], user_id),
    ).fetchall()
    return {"items": [_video_out(r) for r in rows]}


@app.post("/api/videos/{video_id}/like")
def toggle_like(
    video_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not _get_active_video(conn, video_id, user["id"]):
        raise api_error(404, "Video nicht gefunden oder wurde entfernt.", "not_found")
    existing = conn.execute(
        "SELECT 1 FROM likes WHERE video_id = ? AND user_id = ?", (video_id, user["id"])
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM likes WHERE video_id = ? AND user_id = ?", (video_id, user["id"]))
        liked = False
    else:
        conn.execute(
            "INSERT OR IGNORE INTO likes (video_id, user_id, created_at) VALUES (?, ?, ?)",
            (video_id, user["id"], now_iso()),
        )
        liked = True
    count = conn.execute("SELECT COUNT(*) FROM likes WHERE video_id = ?", (video_id,)).fetchone()[0]
    return {"liked": liked, "like_count": count}


_COMMENT_SELECT = """
SELECT c.id, c.video_id, c.body, c.safety_warning, c.is_hidden, c.created_at,
       c.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url,
       u.role AS author_role, u.verified_at AS author_verified_at
FROM comments c JOIN users u ON u.id = c.user_id
"""


def _comment_out(row: sqlite3.Row, viewer: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "video_id": row["video_id"],
        "body": row["body"],
        "safety_warning": row["safety_warning"],
        "created_at": row["created_at"],
        "author": _public_card(row),
        "can_delete": viewer["id"] == row["author_id"] or is_staff_role(viewer["role"]),
    }


@app.get("/api/videos/{video_id}/comments")
def list_comments(
    video_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not _get_active_video(conn, video_id, user["id"]):
        raise api_error(404, "Video nicht gefunden oder wurde entfernt.", "not_found")
    rows = conn.execute(
        _COMMENT_SELECT + " WHERE c.video_id = ? AND c.is_hidden = 0 ORDER BY c.created_at ASC, c.id ASC",
        (video_id,),
    ).fetchall()
    return {"items": [_comment_out(r, user) for r in rows]}


def _create_auto_report(
    conn: sqlite3.Connection,
    target_type: str,
    target_id: int,
    target_user_id: int | None,
    snapshot: dict[str, Any],
    details: str,
) -> int:
    cur = conn.execute(
        "INSERT INTO reports (reporter_id, source, target_type, target_id, target_user_id, reason, details, "
        "evidence_snapshot, status, priority, created_at) VALUES (NULL, 'automatic', ?, ?, ?, 'scam', ?, ?, 'open', 'high', ?)",
        (target_type, target_id, target_user_id, details, json.dumps(snapshot, ensure_ascii=False), now_iso()),
    )
    return int(cur.lastrowid)


@app.post("/api/videos/{video_id}/comments", status_code=201)
def add_comment(
    video_id: int,
    payload: CommentIn,
    request: Request,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "comment", 40, 60)
    text = (payload.body or "").strip()
    if not text:
        raise api_error(422, "Bitte schreibe einen Kommentar.", "empty_comment")
    if len(text) > 1000:
        raise api_error(422, "Der Kommentar darf hoechstens 1000 Zeichen lang sein.", "comment_too_long")
    video_meta = conn.execute(
        "SELECT v.id, v.user_id, u.role AS author_role, u.extended_safety AS author_extended_safety "
        "FROM videos v JOIN users u ON u.id = v.user_id WHERE v.id = ? AND v.is_removed = 0",
        (video_id,),
    ).fetchone()
    if not video_meta:
        raise api_error(404, "Video nicht gefunden oder wurde entfernt.", "not_found")
    if video_meta["author_extended_safety"] and not is_verified_role(user["role"]) and contains_link(text):
        raise api_error(
            422,
            "Der erweiterte Sicherheitsmodus des Video-Erstellers blockiert Links von unverifizierten Konten.",
            "extended_safety_link",
        )
    detection = detect_scam(text)
    warning = detection["warning"]
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO comments (video_id, user_id, body, safety_warning, flagged, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (video_id, user["id"], text, warning, 1 if detection["is_suspicious"] else 0, now),
    )
    comment_id = int(cur.lastrowid)
    if detection["is_suspicious"]:
        snapshot = {
            "type": "comment", "id": comment_id, "video_id": video_id, "body": text,
            "author": {"id": user["id"], "display_name": user["display_name"]},
            "categories": detection["categories"], "captured_at": now,
        }
        _create_auto_report(
            conn, "comment", comment_id, user["id"], snapshot,
            "Automatische Scam-Erkennung im Kommentarbereich: " + ", ".join(detection["categories"]),
        )
    row = conn.execute(_COMMENT_SELECT + " WHERE c.id = ?", (comment_id,)).fetchone()
    return {"comment": _comment_out(row, user), "safety_warning": warning}


@app.delete("/api/videos/{video_id}/comments/{comment_id}")
def delete_comment(
    video_id: int,
    comment_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id, user_id, is_hidden FROM comments WHERE id = ? AND video_id = ?", (comment_id, video_id)
    ).fetchone()
    if not row:
        raise api_error(404, "Kommentar nicht gefunden.", "not_found")
    if row["user_id"] != user["id"] and not is_staff_role(user["role"]):
        raise api_error(403, "Du darfst diesen Kommentar nicht loeschen.", "forbidden")
    if not row["is_hidden"]:
        conn.execute("UPDATE comments SET is_hidden = 1 WHERE id = ?", (comment_id,))
        if is_staff_role(user["role"]) and row["user_id"] != user["id"]:
            _log_action(conn, user["id"], "comment_removed", "comment", comment_id, row["user_id"],
                        "Kommentar durch das Sicherheitsteam entfernt.")
    return {"ok": True}


@app.post("/api/videos/{video_id}/share")
def share_video(
    video_id: int,
    request: Request,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not _get_active_video(conn, video_id, user["id"]):
        raise api_error(404, "Video nicht gefunden oder wurde entfernt.", "not_found")
    conn.execute("UPDATE videos SET share_count = share_count + 1 WHERE id = ?", (video_id,))
    count = conn.execute("SELECT share_count FROM videos WHERE id = ?", (video_id,)).fetchone()[0]
    return {"share_count": count, "share_url": f"{_raw_request_origin(request)}/#/video/{video_id}"}


@app.delete("/api/videos/{video_id}")
def delete_video(
    video_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    row = conn.execute("SELECT id, user_id, is_removed FROM videos WHERE id = ?", (video_id,)).fetchone()
    if not row or row["is_removed"]:
        raise api_error(404, "Video nicht gefunden oder wurde bereits entfernt.", "not_found")
    if row["user_id"] != user["id"] and not is_staff_role(user["role"]):
        raise api_error(403, "Du darfst dieses Video nicht loeschen.", "forbidden")
    conn.execute("UPDATE videos SET is_removed = 1, removed_reason = ? WHERE id = ?", ("Vom Ersteller geloescht" if row["user_id"] == user["id"] else "Vom Sicherheitsteam entfernt", video_id))
    if row["user_id"] != user["id"]:
        _log_action(conn, user["id"], "video_removed", "video", video_id, row["user_id"], "Video durch das Sicherheitsteam entfernt.")
    return {"ok": True}


# ---------------------------------------------------------------------------
# Kontaktanfragen & Direktnachrichten
# ---------------------------------------------------------------------------


def _request_out(conn: sqlite3.Connection, row: sqlite3.Row, other_id: int) -> dict[str, Any]:
    other = _fetch_user(conn, other_id)
    conversation_id = None
    if row["status"] == "accepted":
        a, b = sorted((row["sender_id"], row["receiver_id"]))
        conv = conn.execute("SELECT id FROM conversations WHERE user_a = ? AND user_b = ?", (a, b)).fetchone()
        conversation_id = conv["id"] if conv else None
    return {
        "id": row["id"],
        "note": row["note"],
        "status": row["status"],
        "created_at": row["created_at"],
        "responded_at": row["responded_at"],
        "conversation_id": conversation_id,
        "user": public_user(other) if other else None,
    }


@app.get("/api/contacts/requests")
def list_contact_requests(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    incoming = conn.execute(
        "SELECT * FROM contact_requests WHERE receiver_id = ? ORDER BY created_at DESC, id DESC LIMIT 100", (user["id"],)
    ).fetchall()
    outgoing = conn.execute(
        "SELECT * FROM contact_requests WHERE sender_id = ? ORDER BY created_at DESC, id DESC LIMIT 100", (user["id"],)
    ).fetchall()
    return {
        "incoming": [_request_out(conn, r, r["sender_id"]) for r in incoming],
        "outgoing": [_request_out(conn, r, r["receiver_id"]) for r in outgoing],
    }


@app.post("/api/contacts/requests", status_code=201)
def create_contact_request(
    payload: ContactRequestIn,
    request: Request,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "contact_request", 20, 3600)
    if payload.receiver_id == user["id"]:
        raise api_error(422, "Du kannst keine Kontaktanfrage an dich selbst senden.", "self_contact")
    receiver = _fetch_user(conn, payload.receiver_id)
    if not receiver:
        raise api_error(404, "Mitglied nicht gefunden.", "not_found")
    receiver = _refresh_account_status(conn, receiver)
    if receiver["status"] != "active":
        raise api_error(404, "Mitglied nicht gefunden.", "not_found")
    a, b = sorted((user["id"], receiver["id"]))
    if conn.execute("SELECT 1 FROM conversations WHERE user_a = ? AND user_b = ?", (a, b)).fetchone():
        raise api_error(409, "Ihr habt bereits eine Unterhaltung.", "already_connected")
    existing = conn.execute(
        "SELECT id, status FROM contact_requests WHERE ((sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?)) "
        "AND status IN ('pending', 'accepted') ORDER BY id DESC LIMIT 1",
        (user["id"], receiver["id"], receiver["id"], user["id"]),
    ).fetchone()
    if existing:
        if existing["status"] == "pending":
            raise api_error(409, "Zwischen euch gibt es bereits eine offene Kontaktanfrage.", "request_pending")
        raise api_error(409, "Ihr habt bereits eine angenommene Kontaktanfrage.", "already_connected")
    if receiver["extended_safety"] and not is_verified_role(user["role"]):
        raise api_error(
            403,
            "Diese Person hat den erweiterten Sicherheitsmodus aktiviert und nimmt nur Kontaktanfragen verifizierter Mitglieder an.",
            "extended_safety_contact",
        )
    limits = CONTACT_LIMITS["verified" if is_verified_role(user["role"]) else "unverified"]
    day_count = conn.execute(
        "SELECT COUNT(*) FROM contact_requests WHERE sender_id = ? AND created_at >= ?", (user["id"], _hours_ago_iso(24))
    ).fetchone()[0]
    if day_count >= limits["per_day"]:
        if is_verified_role(user["role"]):
            message = f"Tageslimit erreicht: Du kannst hoechstens {limits['per_day']} Kontaktanfragen pro 24 Stunden senden."
        else:
            message = (
                f"Limit erreicht: Unverifizierte Konten koennen hoechstens {limits['per_day']} Kontaktanfragen pro 24 Stunden senden. "
                "Mit der kostenlosen Verifizierung steigt das Limit auf 20."
            )
        raise api_error(429, message, "contact_limit")
    open_count = conn.execute(
        "SELECT COUNT(*) FROM contact_requests WHERE sender_id = ? AND status = 'pending'", (user["id"],)
    ).fetchone()[0]
    if open_count >= limits["open"]:
        raise api_error(429, f"Du hast bereits {limits['open']} offene Kontaktanfragen. Bitte warte auf Antworten.", "contact_open_limit")
    note_clean = (payload.note or "").strip()
    try:
        cur = conn.execute(
            "INSERT INTO contact_requests (sender_id, receiver_id, note, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
            (user["id"], receiver["id"], note_clean or None, now_iso()),
        )
    except sqlite3.IntegrityError:
        raise api_error(409, "Kontaktanfrage konnte nicht erstellt werden.", "request_failed")
    row = conn.execute("SELECT * FROM contact_requests WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"request": _request_out(conn, row, row["receiver_id"]), "remaining_today": max(0, limits["per_day"] - day_count - 1)}


@app.post("/api/contacts/requests/{request_id}/respond")
def respond_to_contact_request(
    request_id: int,
    payload: ContactRespondIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM contact_requests WHERE id = ?", (request_id,)).fetchone()
    if not row:
        raise api_error(404, "Kontaktanfrage nicht gefunden.", "not_found")
    if row["receiver_id"] != user["id"]:
        raise api_error(403, "Nur die empfangende Person kann auf diese Anfrage antworten.", "forbidden")
    if row["status"] != "pending":
        raise api_error(409, "Diese Kontaktanfrage wurde bereits beantwortet.", "already_answered")
    now = now_iso()
    if not payload.accept:
        conn.execute("UPDATE contact_requests SET status = 'rejected', responded_at = ? WHERE id = ?", (now, request_id))
        return {"status": "rejected", "conversation_id": None}
    a, b = sorted((user["id"], row["sender_id"]))
    conn.execute("UPDATE contact_requests SET status = 'accepted', responded_at = ? WHERE id = ?", (now, request_id))
    conn.execute("INSERT OR IGNORE INTO conversations (user_a, user_b, created_at) VALUES (?, ?, ?)", (a, b, now))
    conv = conn.execute("SELECT id FROM conversations WHERE user_a = ? AND user_b = ?", (a, b)).fetchone()
    return {"status": "accepted", "conversation_id": conv["id"]}


_MESSAGE_SELECT = """
SELECT m.id, m.conversation_id, m.sender_id, m.kind, m.body, m.image_path, m.safety_warning, m.is_removed, m.created_at,
       m.sender_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url,
       u.role AS author_role, u.verified_at AS author_verified_at
FROM messages m JOIN users u ON u.id = m.sender_id
"""


def _message_out(row: sqlite3.Row, viewer_id: int) -> dict[str, Any]:
    removed = bool(row["is_removed"])
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "sender": _public_card(row),
        "kind": row["kind"],
        "body": "Diese Nachricht wurde vom Sicherheitsteam entfernt." if removed else row["body"],
        "image_url": (f"/api/media/messages/{row['id']}/image" if row["kind"] == "image" and not removed else None),
        "safety_warning": None if removed else row["safety_warning"],
        "created_at": row["created_at"],
        "is_mine": row["sender_id"] == viewer_id,
        "is_removed": removed,
    }


def _get_conversation(conn: sqlite3.Connection, conversation_id: int, user_id: int) -> sqlite3.Row:
    conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    if not conv or user_id not in (conv["user_a"], conv["user_b"]):
        raise api_error(404, "Unterhaltung nicht gefunden.", "not_found")
    return conv


def _other_participant(conv: sqlite3.Row, user_id: int) -> int:
    return conv["user_b"] if conv["user_a"] == user_id else conv["user_a"]


@app.get("/api/conversations")
def list_conversations(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM conversations WHERE user_a = ? OR user_b = ? ORDER BY created_at DESC, id DESC", (user["id"], user["id"])
    ).fetchall()
    items = []
    for conv in rows:
        other_id = _other_participant(conv, user["id"])
        other = _fetch_user(conn, other_id)
        if not other:
            continue
        last = conn.execute(
            "SELECT kind, body, is_removed, created_at, sender_id FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 1",
            (conv["id"],),
        ).fetchone()
        preview = None
        if last:
            if last["is_removed"]:
                preview = "[Nachricht entfernt]"
            elif last["kind"] == "image":
                preview = "[Bild]"
            else:
                preview = last["body"][:80]
        items.append(
            {
                "id": conv["id"],
                "other": public_user(other),
                "last_message_preview": preview,
                "last_message_at": last["created_at"] if last else None,
                "last_message_from_me": (last["sender_id"] == user["id"]) if last else None,
                "created_at": conv["created_at"],
            }
        )
    return {"items": items}


@app.get("/api/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    conv = _get_conversation(conn, conversation_id, user["id"])
    other_id = _other_participant(conv, user["id"])
    other = _fetch_user(conn, other_id)
    rows = conn.execute(
        _MESSAGE_SELECT + " WHERE m.conversation_id = ? ORDER BY m.id ASC LIMIT 500", (conversation_id,)
    ).fetchall()
    other_spoke = conn.execute(
        "SELECT 1 FROM messages WHERE conversation_id = ? AND sender_id = ? LIMIT 1", (conversation_id, other_id)
    ).fetchone()
    return {
        "conversation": {
            "id": conv["id"],
            "other": public_user(other) if other else None,
            "created_at": conv["created_at"],
            "can_send_image": bool(other_spoke) and not (other and other["extended_safety"] and not is_verified_role(user["role"])),
            "other_has_spoken": bool(other_spoke),
        },
        "items": [_message_out(r, user["id"]) for r in rows],
    }


def _ensure_message_allowed(conn: sqlite3.Connection, conv: sqlite3.Row, user: sqlite3.Row) -> None:
    other_id = _other_participant(conv, user["id"])
    other = _fetch_user(conn, other_id)
    if not other or other["status"] != "active":
        raise api_error(403, "Diese Unterhaltung ist nicht mehr verfuegbar.", "conversation_closed")


@app.post("/api/conversations/{conversation_id}/messages", status_code=201)
def send_message(
    conversation_id: int,
    payload: MessageIn,
    request: Request,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "dm", 60, 60)
    conv = _get_conversation(conn, conversation_id, user["id"])
    _ensure_message_allowed(conn, conv, user)
    other_id = _other_participant(conv, user["id"])
    other = _fetch_user(conn, other_id)
    text = (payload.body or "").strip()
    if not text:
        raise api_error(422, "Bitte schreibe eine Nachricht.", "empty_message")
    if len(text) > 2000:
        raise api_error(422, "Die Nachricht darf hoechstens 2000 Zeichen lang sein.", "message_too_long")
    if other["extended_safety"] and not is_verified_role(user["role"]) and contains_link(text):
        raise api_error(
            422,
            "Der erweiterte Sicherheitsmodus deines Gegenuebers blockiert Links von unverifizierten Konten.",
            "extended_safety_link",
        )
    detection = detect_scam(text)
    warning = detection["warning"]
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO messages (conversation_id, sender_id, kind, body, safety_warning, flagged, created_at) VALUES (?, ?, 'text', ?, ?, ?, ?)",
        (conversation_id, user["id"], text, warning, 1 if detection["is_suspicious"] else 0, now),
    )
    message_id = int(cur.lastrowid)
    if detection["is_suspicious"]:
        snapshot = {
            "type": "message", "id": message_id, "conversation_id": conversation_id, "body": text,
            "sender": {"id": user["id"], "display_name": user["display_name"]},
            "receiver": {"id": other["id"], "display_name": other["display_name"]},
            "categories": detection["categories"], "captured_at": now,
        }
        _create_auto_report(
            conn, "message", message_id, user["id"], snapshot,
            "Automatische Scam-Erkennung in Direktnachricht: " + ", ".join(detection["categories"]),
        )
    row = conn.execute(_MESSAGE_SELECT + " WHERE m.id = ?", (message_id,)).fetchone()
    return {"message": _message_out(row, user["id"]), "safety_warning": warning}


@app.post("/api/conversations/{conversation_id}/images", status_code=201)
async def send_chat_image(
    conversation_id: int,
    request: Request,
    file: UploadFile = File(...),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "dm_image", 20, 60)
    conv = _get_conversation(conn, conversation_id, user["id"])
    _ensure_message_allowed(conn, conv, user)
    other_id = _other_participant(conv, user["id"])
    other = _fetch_user(conn, other_id)
    if other["extended_safety"] and not is_verified_role(user["role"]):
        raise api_error(
            403,
            "Der erweiterte Sicherheitsmodus deines Gegenuebers erlaubt Bilder nur von verifizierten Mitgliedern.",
            "extended_safety_image",
        )
    other_spoke = conn.execute(
        "SELECT 1 FROM messages WHERE conversation_id = ? AND sender_id = ? LIMIT 1", (conversation_id, other_id)
    ).fetchone()
    if not other_spoke:
        raise api_error(
            403,
            "Bilder in neuen Chats sind blockiert. Warte, bis dein Gegenueber dir geschrieben hat.",
            "new_chat_image_blocked",
        )
    data = await read_upload(file, config.MAX_IMAGE_BYTES, "Bild")
    ext, _mime = validate_image(data, file.filename)
    filename = new_filename(ext)
    (config.CHAT_IMAGE_DIR / filename).write_bytes(data)
    rel_path = f"chat/{filename}"
    now = now_iso()
    try:
        cur = conn.execute(
            "INSERT INTO messages (conversation_id, sender_id, kind, body, image_path, created_at) VALUES (?, ?, 'image', '', ?, ?)",
            (conversation_id, user["id"], rel_path, now),
        )
    except Exception:
        try:
            (config.CHAT_IMAGE_DIR / filename).unlink(missing_ok=True)
        except OSError:
            pass
        raise
    row = conn.execute(_MESSAGE_SELECT + " WHERE m.id = ?", (cur.lastrowid,)).fetchone()
    return {"message": _message_out(row, user["id"]), "safety_warning": None}


@app.get("/api/media/messages/{message_id}/image")
def get_message_image(
    message_id: int,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
):
    row = conn.execute(
        "SELECT m.id, m.kind, m.image_path, m.is_removed, c.user_a, c.user_b FROM messages m "
        "JOIN conversations c ON c.id = m.conversation_id WHERE m.id = ?",
        (message_id,),
    ).fetchone()
    if not row or row["kind"] != "image" or not row["image_path"] or row["is_removed"]:
        raise api_error(404, "Bild nicht gefunden.", "not_found")
    if user["id"] not in (row["user_a"], row["user_b"]) and not is_staff_role(user["role"]):
        raise api_error(404, "Bild nicht gefunden.", "not_found")
    path = (config.PRIVATE_UPLOAD_DIR / row["image_path"]).resolve()
    if not path.is_relative_to(config.PRIVATE_UPLOAD_DIR.resolve()) or not path.exists():
        raise api_error(404, "Bild nicht gefunden.", "not_found")
    return FileResponse(path, headers={"Cache-Control": "private, no-store"})


# ---------------------------------------------------------------------------
# Livestreams
# ---------------------------------------------------------------------------

_LIVE_SELECT = """
SELECT r.id, r.host_id, r.cohost_id, r.title, r.description, r.room_type, r.status, r.scheduled_at,
       r.started_at, r.ended_at, r.created_at,
       r.host_id AS author_id, h.display_name AS author_display_name, h.avatar_url AS author_avatar_url,
       h.role AS author_role, h.verified_at AS author_verified_at
FROM live_rooms r JOIN users h ON h.id = r.host_id
"""


def _live_out(conn: sqlite3.Connection, row: sqlite3.Row, viewer_id: int) -> dict[str, Any]:
    room = {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "room_type": row["room_type"],
        "status": row["status"],
        "scheduled_at": row["scheduled_at"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "created_at": row["created_at"],
        "host": _public_card(row),
        "cohost": None,
        "is_host": row["host_id"] == viewer_id,
    }
    if row["cohost_id"]:
        cohost = _fetch_user(conn, row["cohost_id"])
        if cohost:
            room["cohost"] = public_user(cohost)
    return room


def _get_live_room(conn: sqlite3.Connection, room_id: int) -> sqlite3.Row:
    row = conn.execute(_LIVE_SELECT + " WHERE r.id = ?", (room_id,)).fetchone()
    if not row:
        raise api_error(404, "Live-Raum nicht gefunden.", "not_found")
    return row


def _can_moderate_room(room: sqlite3.Row, user: sqlite3.Row) -> bool:
    return user["id"] in (room["host_id"], room["cohost_id"]) or is_staff_role(user["role"])


def _get_live_message(conn: sqlite3.Connection, room_id: int, message_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT lm.id, lm.room_id, lm.user_id, lm.body, lm.safety_warning, lm.is_deleted, lm.created_at, "
        "lm.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url, "
        "u.role AS author_role, u.verified_at AS author_verified_at "
        "FROM live_messages lm JOIN users u ON u.id = lm.user_id WHERE lm.id = ? AND lm.room_id = ?",
        (message_id, room_id),
    ).fetchone()
    if not row:
        raise api_error(404, "Live-Chat-Nachricht nicht gefunden.", "not_found")
    return row


def _live_message_out(row: sqlite3.Row, viewer: sqlite3.Row, can_moderate: bool) -> dict[str, Any]:
    return {
        "id": row["id"],
        "room_id": row["room_id"],
        "body": row["body"],
        "safety_warning": row["safety_warning"],
        "created_at": row["created_at"],
        "author": _public_card(row),
        "is_mine": row["user_id"] == viewer["id"],
        "can_delete": can_moderate or row["user_id"] == viewer["id"],
    }


@app.get("/api/live")
def live_lobby(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    live_rows = conn.execute(_LIVE_SELECT + " WHERE r.status = 'live' ORDER BY r.started_at DESC, r.id DESC LIMIT 50").fetchall()
    scheduled_rows = conn.execute(
        _LIVE_SELECT + " WHERE r.status = 'scheduled' ORDER BY COALESCE(r.scheduled_at, r.created_at) ASC, r.id ASC LIMIT 50"
    ).fetchall()
    return {
        "live": [_live_out(conn, r, user["id"]) for r in live_rows],
        "scheduled": [_live_out(conn, r, user["id"]) for r in scheduled_rows],
        "can_start_live": is_verified_role(user["role"]),
        "verification_required_hint": "Nur verifizierte Mitglieder koennen eigene Livestreams starten. Die Verifizierung ist kostenlos.",
    }


@app.post("/api/live", status_code=201)
def create_live_room(
    payload: LiveCreateIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not is_verified_role(user["role"]):
        raise api_error(
            403,
            "Nur verifizierte Mitglieder koennen eigene Livestreams starten. Beantrage zuerst deine kostenlose Verifizierung.",
            "verification_required",
        )
    title = (payload.title or "").strip()
    if len(title) < 3 or len(title) > 100:
        raise api_error(422, "Der Titel muss 3 bis 100 Zeichen lang sein.", "invalid_title")
    description = (payload.description or "").strip()
    if len(description) > 500:
        raise api_error(422, "Die Beschreibung darf hoechstens 500 Zeichen lang sein.", "description_too_long")
    if payload.room_type not in ("solo", "cohost"):
        raise api_error(422, "Raumtyp muss 'solo' oder 'cohost' sein.", "invalid_room_type")
    cohost_id = payload.cohost_id if payload.room_type == "cohost" else None
    if payload.room_type == "cohost":
        if not cohost_id:
            raise api_error(422, "Fuer einen Co-Host-Raum bitte ein verifiziertes Mitglied auswaehlen.", "cohost_required")
        if cohost_id == user["id"]:
            raise api_error(422, "Du kannst nicht dein eigener Co-Host sein.", "invalid_cohost")
        cohost = _fetch_user(conn, cohost_id)
        if not cohost or not is_verified_role(cohost["role"]) or cohost["status"] != "active":
            raise api_error(422, "Co-Hosts muessen verifizierte, aktive Mitglieder sein.", "invalid_cohost")
    elif payload.cohost_id is not None:
        raise api_error(422, "Co-Host ist nur bei Raumtyp 'cohost' erlaubt.", "invalid_cohost")
    now = now_iso()
    scheduled_at = None
    status = "live"
    started_at = now
    if payload.scheduled_at and payload.scheduled_at.strip():
        dt = parse_iso(payload.scheduled_at.strip())
        if not dt:
            raise api_error(422, "Ungueltiger Zeitpunkt fuer die Planung.", "invalid_schedule")
        if dt <= datetime.now(UTC) + timedelta(seconds=30):
            raise api_error(422, "Der geplante Zeitpunkt muss in der Zukunft liegen.", "invalid_schedule")
        scheduled_at = dt.isoformat(timespec="seconds")
        status = "scheduled"
        started_at = None
    cur = conn.execute(
        "INSERT INTO live_rooms (host_id, cohost_id, title, description, room_type, status, scheduled_at, started_at, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user["id"], cohost_id, title, description, payload.room_type, status, scheduled_at, started_at, now),
    )
    row = _get_live_room(conn, cur.lastrowid)
    return {"room": _live_out(conn, row, user["id"])}


@app.get("/api/live/{room_id}")
def get_live_room(
    room_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    row = _get_live_room(conn, room_id)
    room = _live_out(conn, row, user["id"])
    room["can_moderate"] = _can_moderate_room(row, user)
    room["is_banned"] = bool(conn.execute(
        "SELECT 1 FROM room_bans WHERE room_id = ? AND user_id = ?", (room_id, user["id"])
    ).fetchone())
    room["is_cohost"] = row["cohost_id"] == user["id"]
    return {"room": room}


def _ensure_verified_live_host(host: sqlite3.Row) -> None:
    if not is_verified_role(host["role"]):
        raise api_error(403, "Nur verifizierte Mitglieder koennen Livestreams starten.", "verification_required")


@app.post("/api/live/{room_id}/start")
def start_live_room(
    room_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    row = _get_live_room(conn, room_id)
    if row["host_id"] != user["id"]:
        raise api_error(403, "Nur der Host kann diesen Livestream starten.", "forbidden")
    _ensure_verified_live_host(user)
    if row["status"] != "scheduled":
        raise api_error(409, "Dieser Raum ist nicht geplant oder wurde bereits gestartet.", "invalid_state")
    if row["cohost_id"]:
        cohost = _fetch_user(conn, row["cohost_id"])
        if not cohost or not is_verified_role(cohost["role"]):
            raise api_error(422, "Der Co-Host ist nicht mehr verifiziert. Bitte waehle einen anderen Co-Host.", "invalid_cohost")
    now = now_iso()
    conn.execute("UPDATE live_rooms SET status = 'live', started_at = ? WHERE id = ?", (now, room_id))
    fresh = _get_live_room(conn, room_id)
    return {"room": _live_out(conn, fresh, user["id"])}


@app.post("/api/live/{room_id}/end")
def end_live_room(
    room_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    row = _get_live_room(conn, room_id)
    if row["host_id"] != user["id"] and not is_staff_role(user["role"]):
        raise api_error(403, "Nur der Host oder das Sicherheitsteam kann den Raum beenden.", "forbidden")
    if row["status"] == "ended":
        raise api_error(409, "Dieser Raum ist bereits beendet.", "invalid_state")
    conn.execute("UPDATE live_rooms SET status = 'ended', ended_at = ? WHERE id = ?", (now_iso(), room_id))
    if row["host_id"] != user["id"]:
        _log_action(conn, user["id"], "live_ended", "live", room_id, row["host_id"], "Live-Raum durch das Sicherheitsteam beendet.")
    fresh = _get_live_room(conn, room_id)
    return {"room": _live_out(conn, fresh, user["id"])}


@app.get("/api/live/{room_id}/messages")
def list_live_messages(
    room_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    room = _get_live_room(conn, room_id)
    can_mod = _can_moderate_room(room, user)
    rows = conn.execute(
        "SELECT lm.id, lm.room_id, lm.user_id, lm.body, lm.safety_warning, lm.is_deleted, lm.created_at, "
        "lm.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url, "
        "u.role AS author_role, u.verified_at AS author_verified_at "
        "FROM live_messages lm JOIN users u ON u.id = lm.user_id "
        "WHERE lm.room_id = ? AND lm.is_deleted = 0 ORDER BY lm.id ASC LIMIT 300",
        (room_id,),
    ).fetchall()
    return {"items": [_live_message_out(r, user, can_mod) for r in rows], "can_moderate": can_mod}


@app.post("/api/live/{room_id}/messages", status_code=201)
def send_live_message(
    room_id: int,
    payload: LiveMessageIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    room = _get_live_room(conn, room_id)
    if room["status"] == "ended":
        raise api_error(409, "Dieser Live-Raum ist beendet. Der Chat ist geschlossen.", "room_ended")
    if conn.execute("SELECT 1 FROM room_bans WHERE room_id = ? AND user_id = ?", (room_id, user["id"])).fetchone():
        raise api_error(403, "Du wurdest aus dem Live-Chat dieses Raums verwiesen.", "room_banned")
    if not rate_limiter.check(f"livechat:{user['id']}", _LIVE_MSG_LIMIT[0], _LIVE_MSG_LIMIT[1]):
        raise api_error(429, "Du schreibst sehr schnell. Bitte warte einen Moment.", "rate_limited")
    text = (payload.body or "").strip()
    if not text:
        raise api_error(422, "Bitte schreibe eine Nachricht.", "empty_message")
    if len(text) > 500:
        raise api_error(422, "Live-Chat-Nachrichten duerfen hoechstens 500 Zeichen lang sein.", "message_too_long")
    detection = detect_scam(text)
    warning = detection["warning"]
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO live_messages (room_id, user_id, body, safety_warning, flagged, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (room_id, user["id"], text, warning, 1 if detection["is_suspicious"] else 0, now),
    )
    message_id = int(cur.lastrowid)
    if detection["is_suspicious"]:
        snapshot = {
            "type": "live_message", "id": message_id, "room_id": room_id, "room_title": room["title"], "body": text,
            "author": {"id": user["id"], "display_name": user["display_name"]},
            "categories": detection["categories"], "captured_at": now,
        }
        _create_auto_report(
            conn, "live_message", message_id, user["id"], snapshot,
            "Automatische Scam-Erkennung im Live-Chat: " + ", ".join(detection["categories"]),
        )
    row = _get_live_message(conn, room_id, message_id)
    return {"message": _live_message_out(row, user, _can_moderate_room(room, user)), "safety_warning": warning}


@app.delete("/api/live/{room_id}/messages/{message_id}")
def delete_live_message(
    room_id: int, message_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    room = _get_live_room(conn, room_id)
    row = _get_live_message(conn, room_id, message_id)
    can_mod = _can_moderate_room(room, user)
    if row["user_id"] != user["id"] and not can_mod:
        raise api_error(403, "Du darfst diese Nachricht nicht loeschen.", "forbidden")
    if not row["is_deleted"]:
        conn.execute("UPDATE live_messages SET is_deleted = 1 WHERE id = ?", (message_id,))
        if can_mod and row["user_id"] != user["id"]:
            _log_action(conn, user["id"], "live_message_deleted", "live_message", message_id, row["user_id"],
                        "Live-Chat-Nachricht durch Moderation entfernt.")
    return {"ok": True}


@app.post("/api/live/{room_id}/ban")
def ban_from_live_room(
    room_id: int,
    payload: LiveBanIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    room = _get_live_room(conn, room_id)
    if not _can_moderate_room(room, user):
        raise api_error(403, "Nur Host, Co-Host oder Sicherheitsteam koennen Nutzer aus dem Raum verweisen.", "forbidden")
    reason = (payload.reason or "").strip()
    if len(reason) < 3 or len(reason) > 300:
        raise api_error(422, "Bitte gib eine Begruendung mit 3 bis 300 Zeichen an.", "invalid_reason")
    target = _fetch_user(conn, payload.user_id)
    if not target:
        raise api_error(404, "Mitglied nicht gefunden.", "not_found")
    if target["id"] in (room["host_id"], room["cohost_id"]) or target["id"] == user["id"]:
        raise api_error(422, "Host, Co-Host und du selbst koennen nicht aus dem Raum verwiesen werden.", "invalid_target")
    room_host_mode = not is_staff_role(user["role"]) or user["id"] in (room["host_id"], room["cohost_id"])
    # Ein Host ohne Staff-Rolle darf nie Staff-Mitglieder entfernen; Moderatoren nie Moderatoren/Admins.
    allowed = _can_act_on_user(user, target, room_host_mode=room_host_mode and not is_staff_role(user["role"]))
    if not allowed:
        raise api_error(403, "Du kannst dieses Mitglied nicht aus dem Raum verweisen.", "forbidden")
    now = now_iso()
    conn.execute(
        "INSERT INTO room_bans (room_id, user_id, banned_by, reason, created_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(room_id, user_id) DO UPDATE SET banned_by = excluded.banned_by, reason = excluded.reason, created_at = excluded.created_at",
        (room_id, target["id"], user["id"], reason, now),
    )
    _log_action(conn, user["id"], "live_user_banned", "live", room_id, target["id"], reason)
    return {"ok": True, "banned_user_id": target["id"], "reason": reason}


# ---------------------------------------------------------------------------
# Communitys / Themenraeume
# ---------------------------------------------------------------------------

_COMMUNITY_SELECT = """
SELECT c.id, c.name, c.slug, c.description, c.topic, c.created_by, c.created_at,
       (SELECT COUNT(*) FROM community_members m WHERE m.community_id = c.id) AS member_count,
       (SELECT COUNT(*) FROM community_posts p WHERE p.community_id = c.id AND p.is_hidden = 0) AS post_count,
       EXISTS(SELECT 1 FROM community_members m2 WHERE m2.community_id = c.id AND m2.user_id = ?) AS joined_by_me
FROM communities c
"""


def _community_out(row: sqlite3.Row, viewer_id: int | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "slug": row["slug"],
        "description": row["description"],
        "topic": row["topic"],
        "member_count": row["member_count"],
        "post_count": row["post_count"],
        "joined_by_me": bool(row["joined_by_me"]),
        "is_owner": bool(viewer_id is not None and row["created_by"] == viewer_id),
        "created_at": row["created_at"],
    }


def _slugify(conn: sqlite3.Connection, name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "community"
    base = base[:40].strip("-") or "community"
    slug = base
    suffix = 2
    while conn.execute("SELECT 1 FROM communities WHERE slug = ?", (slug,)).fetchone():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def _get_community(conn: sqlite3.Connection, community_id: int, viewer_id: int) -> sqlite3.Row:
    row = conn.execute(_COMMUNITY_SELECT + " WHERE c.id = ?", (viewer_id, community_id)).fetchone()
    if not row:
        raise api_error(404, "Community nicht gefunden.", "not_found")
    return row


@app.get("/api/communities")
def list_communities(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    rows = conn.execute(_COMMUNITY_SELECT + " ORDER BY c.id ASC", (user["id"],)).fetchall()
    return {"items": [_community_out(r, user["id"]) for r in rows]}


@app.post("/api/communities", status_code=201)
def create_community(
    payload: CommunityCreateIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not is_verified_role(user["role"]):
        raise api_error(403, "Nur verifizierte Mitglieder koennen neue Communitys gruenden. Die Verifizierung ist kostenlos.", "verification_required")
    name = normalize_display_name(payload.name)
    if len(name) < 3 or len(name) > 60:
        raise api_error(422, "Der Name der Community muss 3 bis 60 Zeichen lang sein.", "invalid_name")
    description = (payload.description or "").strip()
    if len(description) > 500:
        raise api_error(422, "Die Beschreibung darf hoechstens 500 Zeichen lang sein.", "description_too_long")
    topic = (payload.topic or "").strip()
    if len(topic) > 40:
        raise api_error(422, "Das Thema darf hoechstens 40 Zeichen lang sein.", "topic_too_long")
    now = now_iso()
    slug = _slugify(conn, name)
    cur = conn.execute(
        "INSERT INTO communities (name, slug, description, topic, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (name, slug, description, topic, user["id"], now),
    )
    community_id = int(cur.lastrowid)
    conn.execute(
        "INSERT INTO community_members (community_id, user_id, role, joined_at) VALUES (?, ?, 'owner', ?)",
        (community_id, user["id"], now),
    )
    return {"community": _community_out(_get_community(conn, community_id, user["id"]), user["id"])}


@app.get("/api/communities/{community_id}")
def get_community(
    community_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    return {"community": _community_out(_get_community(conn, community_id, user["id"]), user["id"])}


@app.post("/api/communities/{community_id}/join")
def join_community(
    community_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    _get_community(conn, community_id, user["id"])
    conn.execute(
        "INSERT OR IGNORE INTO community_members (community_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
        (community_id, user["id"], now_iso()),
    )
    return {"community": _community_out(_get_community(conn, community_id, user["id"]), user["id"])}


@app.delete("/api/communities/{community_id}/join")
def leave_community(
    community_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    row = _get_community(conn, community_id, user["id"])
    membership = conn.execute(
        "SELECT role FROM community_members WHERE community_id = ? AND user_id = ?", (community_id, user["id"])
    ).fetchone()
    if membership and membership["role"] == "owner":
        raise api_error(409, "Als Gruender kannst du deine Community nicht verlassen.", "owner_cannot_leave")
    conn.execute("DELETE FROM community_members WHERE community_id = ? AND user_id = ?", (community_id, user["id"]))
    fresh = _get_community(conn, community_id, user["id"])
    return {"community": _community_out(fresh, user["id"])}


_POST_SELECT = """
SELECT p.id, p.community_id, p.body, p.safety_warning, p.is_hidden, p.created_at,
       p.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url,
       u.role AS author_role, u.verified_at AS author_verified_at
FROM community_posts p JOIN users u ON u.id = p.user_id
"""


def _community_post_out(row: sqlite3.Row, viewer: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "community_id": row["community_id"],
        "body": row["body"],
        "safety_warning": row["safety_warning"],
        "created_at": row["created_at"],
        "author": _public_card(row),
        "can_delete": viewer["id"] == row["author_id"] or is_staff_role(viewer["role"]),
    }


@app.get("/api/communities/{community_id}/posts")
def list_community_posts(
    community_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    _get_community(conn, community_id, user["id"])
    rows = conn.execute(
        _POST_SELECT + " WHERE p.community_id = ? AND p.is_hidden = 0 ORDER BY p.created_at DESC, p.id DESC LIMIT 100",
        (community_id,),
    ).fetchall()
    return {"items": [_community_post_out(r, user) for r in rows]}


@app.post("/api/communities/{community_id}/posts", status_code=201)
def create_community_post(
    community_id: int,
    payload: CommunityPostIn,
    request: Request,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "community_post", 30, 60)
    community = _get_community(conn, community_id, user["id"])
    if not community["joined_by_me"]:
        raise api_error(403, "Bitte tritt der Community bei, bevor du einen Beitrag schreibst.", "not_member")
    text = (payload.body or "").strip()
    if not text:
        raise api_error(422, "Bitte schreibe einen Beitrag.", "empty_post")
    if len(text) > 2000:
        raise api_error(422, "Der Beitrag darf hoechstens 2000 Zeichen lang sein.", "post_too_long")
    detection = detect_scam(text)
    warning = detection["warning"]
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO community_posts (community_id, user_id, body, safety_warning, flagged, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (community_id, user["id"], text, warning, 1 if detection["is_suspicious"] else 0, now),
    )
    post_id = int(cur.lastrowid)
    if detection["is_suspicious"]:
        snapshot = {
            "type": "community_post", "id": post_id, "community_id": community_id, "community_name": community["name"],
            "body": text, "author": {"id": user["id"], "display_name": user["display_name"]},
            "categories": detection["categories"], "captured_at": now,
        }
        _create_auto_report(
            conn, "community_post", post_id, user["id"], snapshot,
            "Automatische Scam-Erkennung im Community-Beitrag: " + ", ".join(detection["categories"]),
        )
    row = conn.execute(_POST_SELECT + " WHERE p.id = ?", (post_id,)).fetchone()
    return {"post": _community_post_out(row, user), "safety_warning": warning}


@app.delete("/api/communities/{community_id}/posts/{post_id}")
def delete_community_post(
    community_id: int, post_id: int, user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    _get_community(conn, community_id, user["id"])
    row = conn.execute(
        "SELECT id, user_id, is_hidden FROM community_posts WHERE id = ? AND community_id = ?", (post_id, community_id)
    ).fetchone()
    if not row:
        raise api_error(404, "Beitrag nicht gefunden.", "not_found")
    if row["user_id"] != user["id"] and not is_staff_role(user["role"]):
        raise api_error(403, "Du darfst diesen Beitrag nicht loeschen.", "forbidden")
    if not row["is_hidden"]:
        conn.execute("UPDATE community_posts SET is_hidden = 1 WHERE id = ?", (post_id,))
        if row["user_id"] != user["id"]:
            _log_action(conn, user["id"], "community_post_removed", "community_post", post_id, row["user_id"],
                        "Community-Beitrag durch das Sicherheitsteam entfernt.")
    return {"ok": True}


# ---------------------------------------------------------------------------
# Musik-Schnittstelle (Phase 1 vorbereitet: Live-Radio & Songpraesentationen)
# ---------------------------------------------------------------------------


@app.get("/api/music/radio")
def list_radio_shows(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT r.*, r.host_user_id AS author_id, u.display_name AS author_display_name, "
        "u.avatar_url AS author_avatar_url, u.role AS author_role, u.verified_at AS author_verified_at "
        "FROM radio_shows r LEFT JOIN users u ON u.id = r.host_user_id "
        "ORDER BY CASE r.status WHEN 'live' THEN 0 WHEN 'planned' THEN 1 ELSE 2 END, "
        "COALESCE(r.scheduled_at, r.created_at) ASC LIMIT 100"
    ).fetchall()
    items = []
    for row in rows:
        items.append(
            {
                "id": row["id"],
                "title": row["title"],
                "description": row["description"],
                "status": row["status"],
                "scheduled_at": row["scheduled_at"],
                "stream_url": row["stream_url"],
                "created_at": row["created_at"],
                "host": _public_card(row) if row["author_id"] else None,
            }
        )
    return {
        "items": items,
        "phase_note": "Schnittstelle vorbereitet: Live-Radio-Streams werden in Phase 2 angeschlossen. Geplante Sendungen koennen bereits angekuendigt werden.",
    }


@app.post("/api/music/radio", status_code=201)
def create_radio_show(
    payload: RadioShowIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not is_verified_role(user["role"]):
        raise api_error(403, "Nur verifizierte Mitglieder koennen Radiosendungen ankuendigen.", "verification_required")
    title = (payload.title or "").strip()
    if len(title) < 3 or len(title) > 100:
        raise api_error(422, "Der Sendungstitel muss 3 bis 100 Zeichen lang sein.", "invalid_title")
    description = (payload.description or "").strip()
    if len(description) > 500:
        raise api_error(422, "Die Beschreibung darf hoechstens 500 Zeichen lang sein.", "description_too_long")
    scheduled_at = None
    if payload.scheduled_at and payload.scheduled_at.strip():
        dt = parse_iso(payload.scheduled_at.strip())
        if not dt:
            raise api_error(422, "Ungueltiger Zeitpunkt fuer die Sendung.", "invalid_schedule")
        scheduled_at = dt.isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO radio_shows (title, description, host_user_id, status, scheduled_at, created_at) VALUES (?, ?, ?, 'planned', ?, ?)",
        (title, description, user["id"], scheduled_at, now_iso()),
    )
    return {
        "show": {
            "id": cur.lastrowid, "title": title, "description": description, "status": "planned",
            "scheduled_at": scheduled_at, "stream_url": None, "host": public_user(user),
        }
    }


@app.get("/api/music/songs")
def list_songs(
    user: sqlite3.Row = Depends(get_current_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT s.*, s.user_id AS author_id, u.display_name AS author_display_name, u.avatar_url AS author_avatar_url, "
        "u.role AS author_role, u.verified_at AS author_verified_at "
        "FROM songs s JOIN users u ON u.id = s.user_id ORDER BY s.created_at DESC, s.id DESC LIMIT 100"
    ).fetchall()
    return {
        "items": [
            {
                "id": r["id"], "title": r["title"], "artist": r["artist"], "description": r["description"],
                "audio_url": r["audio_url"], "created_at": r["created_at"], "submitted_by": _public_card(r),
            }
            for r in rows
        ],
        "phase_note": "Schnittstelle vorbereitet: Songpraesentationen mit Audio-Einbettung folgen in Phase 2.",
    }


@app.post("/api/music/songs", status_code=201)
def create_song(
    payload: SongIn,
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if not is_verified_role(user["role"]):
        raise api_error(403, "Nur verifizierte Mitglieder koennen Songs praesentieren.", "verification_required")
    title = (payload.title or "").strip()
    artist = (payload.artist or "").strip()
    description = (payload.description or "").strip()
    if len(title) < 1 or len(title) > 100:
        raise api_error(422, "Der Songtitel muss 1 bis 100 Zeichen lang sein.", "invalid_title")
    if len(artist) < 2 or len(artist) > 80:
        raise api_error(422, "Der Kuenstlername muss 2 bis 80 Zeichen lang sein.", "invalid_artist")
    if len(description) > 500:
        raise api_error(422, "Die Beschreibung darf hoechstens 500 Zeichen lang sein.", "description_too_long")
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO songs (user_id, title, artist, description, created_at) VALUES (?, ?, ?, ?, ?)",
        (user["id"], title, artist, description, now),
    )
    return {
        "song": {
            "id": cur.lastrowid, "title": title, "artist": artist, "description": description,
            "audio_url": None, "created_at": now, "submitted_by": public_user(user),
        }
    }


# ---------------------------------------------------------------------------
# Meldewesen / Sicherheitszentrale
# ---------------------------------------------------------------------------


def _build_report_snapshot(
    conn: sqlite3.Connection, target_type: str, target_id: int, reporter: sqlite3.Row
) -> tuple[int, dict[str, Any]]:
    """Liefert (target_user_id, Beweisschnappschuss) oder wirft 404/403."""
    now = now_iso()
    if target_type == "video":
        row = conn.execute(
            "SELECT v.id, v.user_id, v.caption, v.video_path, v.share_count, v.created_at, u.display_name, u.role "
            "FROM videos v JOIN users u ON u.id = v.user_id WHERE v.id = ? AND v.is_removed = 0", (target_id,)
        ).fetchone()
        if not row:
            raise api_error(404, "Gemeldetes Video wurde nicht gefunden.", "target_not_found")
        return row["user_id"], {
            "type": "video", "id": row["id"], "caption": row["caption"], "video_url": f"/uploads/{row['video_path']}",
            "share_count": row["share_count"], "author": {"id": row["user_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "comment":
        row = conn.execute(
            "SELECT c.id, c.video_id, c.user_id, c.body, c.created_at, u.display_name, u.role, v.caption AS video_caption "
            "FROM comments c JOIN users u ON u.id = c.user_id JOIN videos v ON v.id = c.video_id WHERE c.id = ?",
            (target_id,),
        ).fetchone()
        if not row:
            raise api_error(404, "Gemeldeter Kommentar wurde nicht gefunden.", "target_not_found")
        return row["user_id"], {
            "type": "comment", "id": row["id"], "video_id": row["video_id"], "video_caption": row["video_caption"],
            "body": row["body"], "author": {"id": row["user_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "profile":
        row = _fetch_user(conn, target_id)
        if not row:
            raise api_error(404, "Gemeldetes Profil wurde nicht gefunden.", "target_not_found")
        return row["id"], {
            "type": "profile", "id": row["id"], "display_name": row["display_name"], "role": row["role"],
            "verified": is_verified_role(row["role"]), "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "live":
        row = conn.execute(
            "SELECT r.id, r.host_id, r.cohost_id, r.title, r.description, r.status, r.created_at, u.display_name, u.role "
            "FROM live_rooms r JOIN users u ON u.id = r.host_id WHERE r.id = ?", (target_id,)
        ).fetchone()
        if not row:
            raise api_error(404, "Gemeldeter Live-Raum wurde nicht gefunden.", "target_not_found")
        return row["host_id"], {
            "type": "live", "id": row["id"], "title": row["title"], "description": row["description"], "status": row["status"],
            "host": {"id": row["host_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "live_message":
        row = conn.execute(
            "SELECT lm.id, lm.room_id, lm.user_id, lm.body, lm.created_at, u.display_name, u.role, r.title AS room_title "
            "FROM live_messages lm JOIN users u ON u.id = lm.user_id JOIN live_rooms r ON r.id = lm.room_id WHERE lm.id = ?",
            (target_id,),
        ).fetchone()
        if not row:
            raise api_error(404, "Gemeldete Live-Chat-Nachricht wurde nicht gefunden.", "target_not_found")
        return row["user_id"], {
            "type": "live_message", "id": row["id"], "room_id": row["room_id"], "room_title": row["room_title"], "body": row["body"],
            "author": {"id": row["user_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "message":
        row = conn.execute(
            "SELECT m.id, m.conversation_id, m.sender_id, m.kind, m.body, m.image_path, m.created_at, "
            "c.user_a, c.user_b, u.display_name, u.role "
            "FROM messages m JOIN conversations c ON c.id = m.conversation_id JOIN users u ON u.id = m.sender_id WHERE m.id = ?",
            (target_id,),
        ).fetchone()
        if not row or reporter["id"] not in (row["user_a"], row["user_b"]):
            raise api_error(404, "Gemeldete Nachricht wurde nicht gefunden.", "target_not_found")
        return row["sender_id"], {
            "type": "message", "id": row["id"], "conversation_id": row["conversation_id"], "kind": row["kind"],
            "body": row["body"] if row["kind"] == "text" else "[Bildnachricht]",
            "image_url": f"/api/media/messages/{row['id']}/image" if row["kind"] == "image" else None,
            "sender": {"id": row["sender_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    if target_type == "community_post":
        row = conn.execute(
            "SELECT p.id, p.community_id, p.user_id, p.body, p.created_at, u.display_name, u.role, c.name AS community_name "
            "FROM community_posts p JOIN users u ON u.id = p.user_id JOIN communities c ON c.id = p.community_id WHERE p.id = ?",
            (target_id,),
        ).fetchone()
        if not row:
            raise api_error(404, "Gemeldeter Beitrag wurde nicht gefunden.", "target_not_found")
        return row["user_id"], {
            "type": "community_post", "id": row["id"], "community_id": row["community_id"], "community_name": row["community_name"],
            "body": row["body"], "author": {"id": row["user_id"], "display_name": row["display_name"], "role": row["role"]},
            "created_at": row["created_at"], "captured_at": now,
        }
    raise api_error(422, "Unbekannter Meldetyp.", "invalid_target_type")


@app.post("/api/reports", status_code=201)
async def create_report(
    request: Request,
    target_type: str = Form(...),
    target_id: int = Form(...),
    reason: str = Form(...),
    details: str = Form(""),
    evidence_file: UploadFile | None = File(None),
    user: sqlite3.Row = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "report", 15, 600)
    if reason not in REPORT_REASONS:
        raise api_error(422, "Bitte waehle einen gueltigen Meldegrund.", "invalid_reason")
    details_clean = (details or "").strip()
    if len(details_clean) > 1500:
        raise api_error(422, "Die Beschreibung darf hoechstens 1500 Zeichen lang sein.", "details_too_long")
    target_user_id, snapshot = _build_report_snapshot(conn, target_type, target_id, user)
    if target_user_id == user["id"]:
        raise api_error(400, "Du kannst deine eigenen Inhalte nicht melden. Nutze die Loeschen-Funktion.", "own_content")
    duplicate = conn.execute(
        "SELECT id FROM reports WHERE reporter_id = ? AND target_type = ? AND target_id = ? AND status IN ('open', 'in_review') LIMIT 1",
        (user["id"], target_type, target_id),
    ).fetchone()
    if duplicate:
        raise api_error(409, "Du hast diesen Inhalt bereits gemeldet. Das Sicherheitsteam prueft ihn.", "already_reported")

    evidence_bytes: bytes | None = None
    evidence_meta: tuple[str, str, str, str] | None = None  # kind, ext, mime, original
    if evidence_file is not None and evidence_file.filename:
        evidence_bytes = await read_upload(evidence_file, config.MAX_EVIDENCE_BYTES, "Beweismittel")
        kind, ext, mime = detect_evidence(evidence_bytes, evidence_file.filename)
        evidence_meta = (kind, ext, mime, Path(evidence_file.filename.replace("\\", "/")).name[:120] or f"beweis.{ext}")

    priority = "high" if reason in ("scam", "fake_profile") else "normal"
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO reports (reporter_id, source, target_type, target_id, target_user_id, reason, details, "
        "evidence_snapshot, status, priority, created_at) VALUES (?, 'user', ?, ?, ?, ?, ?, ?, 'open', ?, ?)",
        (user["id"], target_type, target_id, target_user_id, reason, details_clean,
         json.dumps(snapshot, ensure_ascii=False), priority, now),
    )
    report_id = int(cur.lastrowid)
    if evidence_meta and evidence_bytes is not None:
        kind, ext, mime, original = evidence_meta
        filename = f"report_{report_id}_{new_filename(ext)}"
        target = config.EVIDENCE_DIR / filename
        target.write_bytes(evidence_bytes)
        rel_path = f"evidence/{filename}"
        try:
            conn.execute(
                "INSERT INTO report_evidence (report_id, file_path, original_name, mime_type, size_bytes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (report_id, rel_path, original, mime, len(evidence_bytes), now),
            )
        except Exception:
            target.unlink(missing_ok=True)
            raise
    return {
        "id": report_id,
        "status": "open",
        "message": "Danke. Deine Meldung ist bei der Sicherheitszentrale eingegangen. Ein Beweisschnappschuss wurde automatisch gesichert.",
    }


def _report_brief(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    reporter = _fetch_user(conn, row["reporter_id"])
    target_user = _fetch_user(conn, row["target_user_id"])
    handler = _fetch_user(conn, row["handled_by"])
    evidence_count = conn.execute("SELECT COUNT(*) FROM report_evidence WHERE report_id = ?", (row["id"],)).fetchone()[0]
    try:
        snapshot = json.loads(row["evidence_snapshot"])
    except (TypeError, ValueError):
        snapshot = {}
    subject = None
    if target_user:
        subject = public_user(target_user)
        subject.update({"status": target_user["status"], "warning_count": target_user["warning_count"]})
    return {
        "id": row["id"],
        "source": row["source"],
        "target_type": row["target_type"],
        "target_id": row["target_id"],
        "reason": row["reason"],
        "reason_label": REPORT_REASONS.get(row["reason"], row["reason"]),
        "details": row["details"],
        "status": row["status"],
        "priority": row["priority"],
        "created_at": row["created_at"],
        "handled_at": row["handled_at"],
        "resolution": row["resolution"],
        "action_taken": row["action_taken"],
        "reporter": public_user(reporter) if reporter else {"id": None, "display_name": "Automatische Sicherheitsprüfung", "is_system": True},
        "subject": subject,
        "handled_by": {"id": handler["id"], "display_name": handler["display_name"]} if handler else None,
        "evidence_count": evidence_count,
        "snapshot": snapshot,
    }


@app.get("/api/moderation/reports")
def moderation_reports(
    status: str = Query("open"),
    target_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=200),
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    allowed = ("open", "in_review", "resolved", "dismissed", "all")
    if status not in allowed:
        raise api_error(422, "Ungueltiger Statusfilter.", "invalid_status")
    if target_type and target_type not in ("video", "comment", "profile", "live", "live_message", "message", "community_post"):
        raise api_error(422, "Ungueltiger Zieltyp.", "invalid_target_type")
    sql = "SELECT * FROM reports WHERE 1 = 1"
    params: list[Any] = []
    if status != "all":
        sql += " AND status = ?"
        params.append(status)
    if target_type:
        sql += " AND target_type = ?"
        params.append(target_type)
    sql += (
        " ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'in_review' THEN 1 ELSE 2 END, "
        "CASE priority WHEN 'high' THEN 0 ELSE 1 END, created_at DESC, id DESC LIMIT ?"
    )
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    counts = {
        r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM reports GROUP BY status").fetchall()
    }
    return {"items": [_report_brief(conn, r) for r in rows], "counts": counts}


def _get_report_detail(conn: sqlite3.Connection, report_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not row:
        raise api_error(404, "Meldung nicht gefunden.", "not_found")
    data = _report_brief(conn, row)
    evidence_rows = conn.execute("SELECT * FROM report_evidence WHERE report_id = ? ORDER BY id ASC", (report_id,)).fetchall()
    data["evidence"] = [
        {
            "id": e["id"], "original_name": e["original_name"], "mime_type": e["mime_type"],
            "size_bytes": e["size_bytes"], "created_at": e["created_at"],
            "url": f"/api/moderation/evidence/{e['id']}",
        }
        for e in evidence_rows
    ]
    target_user = _fetch_user(conn, row["target_user_id"])
    data["subject_account"] = None
    if target_user:
        data["subject_account"] = {
            "id": target_user["id"], "email": target_user["email"], "display_name": target_user["display_name"],
            "role": target_user["role"], "status": target_user["status"], "status_reason": target_user["status_reason"],
            "suspended_until": target_user["suspended_until"], "warning_count": target_user["warning_count"],
            "is_verified": is_verified_role(target_user["role"]), "created_at": target_user["created_at"],
        }
    data["history"] = [
        {
            "id": a["id"], "action": a["action"], "reason": a["reason"], "created_at": a["created_at"],
            "actor_id": a["actor_id"],
        }
        for a in conn.execute(
            "SELECT * FROM moderation_actions WHERE target_user_id = ? ORDER BY id DESC LIMIT 20", (row["target_user_id"],)
        ).fetchall()
    ] if row["target_user_id"] else []
    # can_act wird in der Route anhand des angemeldeten Staff-Mitglieds gesetzt.
    return data


@app.get("/api/moderation/reports/{report_id}")
def moderation_report_detail(
    report_id: int, staff: sqlite3.Row = Depends(get_staff), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    data = _get_report_detail(conn, report_id)
    row = conn.execute("SELECT target_user_id FROM reports WHERE id = ?", (report_id,)).fetchone()
    target = _fetch_user(conn, row["target_user_id"])
    data["can_act"] = bool(target is None or _can_act_on_user(staff, target))
    return {"report": data}


@app.get("/api/moderation/evidence/{evidence_id}")
def moderation_evidence(
    evidence_id: int, staff: sqlite3.Row = Depends(get_staff), conn: sqlite3.Connection = Depends(db_session)
):
    row = conn.execute("SELECT * FROM report_evidence WHERE id = ?", (evidence_id,)).fetchone()
    if not row:
        raise api_error(404, "Beweismittel nicht gefunden.", "not_found")
    path = (config.PRIVATE_UPLOAD_DIR / row["file_path"]).resolve()
    if not path.is_relative_to(config.PRIVATE_UPLOAD_DIR.resolve()) or not path.exists():
        raise api_error(404, "Beweismittel nicht gefunden.", "not_found")
    ext = path.suffix.lstrip(".") or "bin"
    headers = {
        "Cache-Control": "private, no-store",
        "Content-Disposition": f'inline; filename="beweis-{evidence_id}.{ext}"',
    }
    return FileResponse(path, media_type=row["mime_type"], headers=headers)


@app.post("/api/moderation/reports/{report_id}/resolve")
def resolve_report(
    report_id: int,
    payload: ResolveIn,
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    report = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not report:
        raise api_error(404, "Meldung nicht gefunden.", "not_found")
    if report["status"] in ("resolved", "dismissed"):
        raise api_error(409, "Diese Meldung ist bereits abgeschlossen.", "already_closed")
    new_status = payload.status
    action = payload.action
    allowed_status = ("in_review", "resolved", "dismissed")
    allowed_actions = ("none", "warn", "remove_content", "suspend_user", "ban_user")
    if new_status not in allowed_status:
        raise api_error(422, "Ungueltiger Zielstatus fuer eine Meldung.", "invalid_status")
    if action not in allowed_actions:
        raise api_error(422, "Ungueltige Massnahme.", "invalid_action")
    if action != "none" and new_status != "resolved":
        raise api_error(422, "Eine Massnahme kann nur mit Status 'resolved' ausgefuehrt werden.", "invalid_action_status")
    note = (payload.resolution or "").strip()
    if len(note) < 3:
        raise api_error(422, "Bitte gib eine nachvollziehbare Begruendung mit mindestens 3 Zeichen an.", "resolution_required")
    if len(note) > 1500:
        raise api_error(422, "Die Begruendung darf hoechstens 1500 Zeichen lang sein.", "resolution_too_long")

    target = _fetch_user(conn, report["target_user_id"])
    if action in ("warn", "suspend_user", "ban_user", "remove_content") and target is not None:
        if not _can_act_on_user(staff, target):
            raise api_error(403, "Du kannst gegen dieses Konto keine Massnahme aussprechen (Hierarchie oder eigenes Konto).", "forbidden_target")
    if action in ("warn", "suspend_user", "ban_user") and target is None:
        raise api_error(422, "Das gemeldete Konto existiert nicht mehr.", "target_missing")
    if action == "ban_user" and staff["role"] != ROLE_ADMIN:
        raise api_error(403, "Dauerhafte Sperren darf nur die Hauptadministration aussprechen.", "admin_only")
    if new_status == "in_review" and action != "none":
        raise api_error(422, "Bei 'in_review' ist keine Massnahme erlaubt.", "invalid_action_status")

    now = now_iso()
    action_taken: str | None = None
    if new_status == "in_review":
        conn.execute(
            "UPDATE reports SET status = 'in_review', handled_by = ?, resolution = ? WHERE id = ?",
            (staff["id"], note, report_id),
        )
        return {"ok": True, "id": report_id, "status": "in_review", "action": "none"}

    if action == "warn":
        conn.execute("UPDATE users SET warning_count = warning_count + 1 WHERE id = ?", (target["id"],))
        action_taken = "warn"
    elif action == "remove_content":
        t, tid = report["target_type"], report["target_id"]
        if t == "video":
            conn.execute("UPDATE videos SET is_removed = 1, removed_reason = ? WHERE id = ?", ("Vom Sicherheitsteam entfernt", tid))
        elif t == "comment":
            conn.execute("UPDATE comments SET is_hidden = 1 WHERE id = ?", (tid,))
        elif t == "live_message":
            conn.execute("UPDATE live_messages SET is_deleted = 1 WHERE id = ?", (tid,))
        elif t == "message":
            conn.execute("UPDATE messages SET is_removed = 1 WHERE id = ?", (tid,))
        elif t == "community_post":
            conn.execute("UPDATE community_posts SET is_hidden = 1 WHERE id = ?", (tid,))
        elif t == "live":
            conn.execute("UPDATE live_rooms SET status = 'ended', ended_at = COALESCE(ended_at, ?) WHERE id = ?", (now, tid))
        else:
            raise api_error(422, "Fuer diesen Meldetyp gibt es keinen entfernbaren Inhalt. Nutze eine Konto-Massnahme.", "invalid_action_for_target")
        action_taken = "remove_content"
    elif action == "suspend_user":
        days = payload.duration_days if payload.duration_days is not None else 7
        if days < 1 or days > 30:
            raise api_error(422, "Die Sperrdauer muss zwischen 1 und 30 Tagen liegen.", "invalid_duration")
        until = (datetime.now(UTC) + timedelta(days=days)).isoformat(timespec="seconds")
        conn.execute(
            "UPDATE users SET status = 'suspended', status_reason = ?, suspended_until = ? WHERE id = ?",
            (note[:500], until, target["id"]),
        )
        action_taken = "suspend_user"
    elif action == "ban_user":
        conn.execute(
            "UPDATE users SET status = 'banned', status_reason = ?, suspended_until = NULL WHERE id = ?",
            (note[:500], target["id"]),
        )
        action_taken = "ban_user"
    else:
        action_taken = "none"

    log_action = action if action != "none" else ("report_dismissed" if new_status == "dismissed" else "report_resolved")
    _log_action(conn, staff["id"], log_action, report["target_type"], report["target_id"], report["target_user_id"], note, report_id)
    conn.execute(
        "UPDATE reports SET status = ?, handled_by = ?, resolution = ?, action_taken = ?, handled_at = ? WHERE id = ?",
        (new_status, staff["id"], note, action_taken, now, report_id),
    )
    return {"ok": True, "id": report_id, "status": new_status, "action": action_taken}


@app.get("/api/moderation/actions")
def moderation_actions(
    limit: int = Query(50, ge=1, le=200),
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT a.*, u.display_name AS actor_name FROM moderation_actions a LEFT JOIN users u ON u.id = a.actor_id "
        "ORDER BY a.id DESC LIMIT ?", (limit,)
    ).fetchall()
    return {
        "items": [
            {
                "id": r["id"], "actor_id": r["actor_id"], "actor_name": r["actor_name"], "action": r["action"],
                "target_type": r["target_type"], "target_id": r["target_id"], "target_user_id": r["target_user_id"],
                "reason": r["reason"], "report_id": r["report_id"], "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


# ---------------------------------------------------------------------------
# Verifizierungspruefung (Sicherheitsteam)
# ---------------------------------------------------------------------------


def _verification_admin_out(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "full_name": row["full_name"],
        "document_type": row["document_type"],
        "document_type_label": _DOC_TYPES.get(row["document_type"], row["document_type"]),
        "doc_last4": row["doc_last4"],
        "motivation": row["motivation"],
        "has_document": bool(row["document_path"]),
        "document_url": f"/api/moderation/verification-requests/{row['id']}/document" if row["document_path"] else None,
        "status": row["status"],
        "review_note": row["review_note"],
        "reviewed_by": row["reviewed_by"],
        "reviewed_at": row["reviewed_at"],
        "created_at": row["created_at"],
        "account": {
            "id": row["user_id"],
            "email": row["email"],
            "display_name": row["display_name"],
            "legal_name": row["legal_name"],
            "birth_date": row["birth_date"],
            "role": row["role"],
            "status": row["status"],
            "warning_count": row["warning_count"],
            "created_at": row["user_created_at"],
        },
    }


_VERIFICATION_ADMIN_SELECT = """
SELECT vr.*, u.email, u.display_name, u.legal_name, u.birth_date, u.role, u.status, u.warning_count,
       u.created_at AS user_created_at
FROM verification_requests vr JOIN users u ON u.id = vr.user_id
"""


@app.get("/api/moderation/verification-requests")
def list_verification_requests(
    status: str = Query("pending"),
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    allowed = ("pending", "approved", "rejected", "all")
    if status not in allowed:
        raise api_error(422, "Ungueltiger Statusfilter.", "invalid_status")
    sql = _VERIFICATION_ADMIN_SELECT
    params: list[Any] = []
    if status != "all":
        sql += " WHERE vr.status = ?"
        params.append(status)
    sql += " ORDER BY vr.created_at ASC, vr.id ASC LIMIT 200"
    rows = conn.execute(sql, params).fetchall()
    counts = {
        r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM verification_requests GROUP BY status").fetchall()
    }
    return {"items": [_verification_admin_out(r) for r in rows], "counts": counts}


@app.get("/api/moderation/verification-requests/{request_id}/document")
def verification_document(
    request_id: int, staff: sqlite3.Row = Depends(get_staff), conn: sqlite3.Connection = Depends(db_session)
):
    row = conn.execute("SELECT * FROM verification_requests WHERE id = ?", (request_id,)).fetchone()
    if not row or not row["document_path"]:
        raise api_error(404, "Pruefdokument nicht vorhanden.", "not_found")
    path = (config.PRIVATE_UPLOAD_DIR / row["document_path"]).resolve()
    if not path.is_relative_to(config.PRIVATE_UPLOAD_DIR.resolve()) or not path.exists():
        raise api_error(404, "Pruefdokument nicht vorhanden.", "not_found")
    _log_action(conn, staff["id"], "verification_document_viewed", "verification_request", request_id, row["user_id"],
                "Pruefdokument eingesehen (need-to-know).")
    ext = path.suffix.lstrip(".") or "bin"
    return FileResponse(
        path,
        media_type=row["document_mime"] or "application/octet-stream",
        headers={"Cache-Control": "private, no-store", "Content-Disposition": f'inline; filename="pruefdokument-{request_id}.{ext}"'},
    )


@app.post("/api/moderation/verification-requests/{request_id}/review")
def review_verification(
    request_id: int,
    payload: VerificationReviewIn,
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    req = conn.execute("SELECT * FROM verification_requests WHERE id = ?", (request_id,)).fetchone()
    if not req:
        raise api_error(404, "Pruefantrag nicht gefunden.", "not_found")
    if req["status"] != "pending":
        raise api_error(409, "Dieser Pruefantrag wurde bereits entschieden.", "already_reviewed")
    target = _fetch_user(conn, req["user_id"])
    if not target:
        raise api_error(404, "Zugehoeriges Konto nicht gefunden.", "not_found")
    note = (payload.note or "").strip()
    if len(note) > 1000:
        raise api_error(422, "Die Notiz darf hoechstens 1000 Zeichen lang sein.", "note_too_long")
    if not payload.approve and len(note) < 5:
        raise api_error(422, "Bitte gib bei einer Ablehnung eine nachvollziehbare Begruendung mit mindestens 5 Zeichen an.", "note_required")
    now = now_iso()
    if payload.approve:
        if target["role"] == ROLE_UNVERIFIED:
            conn.execute("UPDATE users SET role = 'verified', verified_at = ? WHERE id = ?", (now, target["id"]))
        elif target["verified_at"] is None:
            conn.execute("UPDATE users SET verified_at = ? WHERE id = ?", (now, target["id"]))
        conn.execute(
            "UPDATE verification_requests SET status = 'approved', review_note = ?, reviewed_by = ?, reviewed_at = ? WHERE id = ?",
            (note or "Identitaet bestaetigt. Kostenlose Verifizierung freigeschaltet.", staff["id"], now, request_id),
        )
        _log_action(conn, staff["id"], "verification_approved", "verification_request", request_id, target["id"],
                    note or "Identitaet anhand der Pruefdaten bestaetigt.")
    else:
        conn.execute(
            "UPDATE verification_requests SET status = 'rejected', review_note = ?, reviewed_by = ?, reviewed_at = ? WHERE id = ?",
            (note, staff["id"], now, request_id),
        )
        _log_action(conn, staff["id"], "verification_rejected", "verification_request", request_id, target["id"], note)
    row = conn.execute(_VERIFICATION_ADMIN_SELECT + " WHERE vr.id = ?", (request_id,)).fetchone()
    return {"request": _verification_admin_out(row), "message": "Pruefantrag freigeschaltet." if payload.approve else "Pruefantrag abgelehnt."}


# ---------------------------------------------------------------------------
# Einsprueche gegen Sperren
# ---------------------------------------------------------------------------


def _appeal_out(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"], "reference_code": row["reference_code"], "reason": row["reason"], "status": row["status"],
        "created_at": row["created_at"], "decision_note": row["decision_note"], "decided_at": row["decided_at"],
    }


@app.post("/api/appeals", status_code=201)
def create_appeal(
    payload: AppealIn,
    request: Request,
    user: sqlite3.Row = Depends(get_appeal_user),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    _enforce_rate(request, "appeal", 10, 600)
    if user["status"] not in ("suspended", "banned"):
        raise api_error(400, "Dein Konto ist nicht gesperrt. Du kannst dich normal anmelden.", "not_blocked")
    reason = (payload.reason or "").strip()
    if len(reason) < 10:
        raise api_error(422, "Bitte begruende deinen Einspruch mit mindestens 10 Zeichen.", "reason_too_short")
    if len(reason) > 2000:
        raise api_error(422, "Die Begruendung darf hoechstens 2000 Zeichen lang sein.", "reason_too_long")
    if conn.execute("SELECT 1 FROM appeals WHERE user_id = ? AND status = 'open'", (user["id"],)).fetchone():
        raise api_error(409, "Du hast bereits einen offenen Einspruch. Bitte warte auf die Entscheidung der Hauptadministration.", "appeal_open")
    code = "YL-" + secrets.token_hex(4).upper()
    cur = conn.execute(
        "INSERT INTO appeals (user_id, reason, reference_code, status, created_at) VALUES (?, ?, ?, 'open', ?)",
        (user["id"], reason, code, now_iso()),
    )
    row = conn.execute("SELECT * FROM appeals WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {
        "appeal": _appeal_out(row),
        "message": "Dein Einspruch ist eingegangen. Die Hauptadministration prueft ihn von Hand. Bewahre deinen Aktenzeichen-Code auf.",
    }


@app.get("/api/appeals/me")
def my_appeals(
    user: sqlite3.Row = Depends(get_appeal_user), conn: sqlite3.Connection = Depends(db_session)
) -> dict[str, Any]:
    rows = conn.execute("SELECT * FROM appeals WHERE user_id = ? ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    return {
        "account_status": user["status"],
        "status_reason": user["status_reason"],
        "suspended_until": user["suspended_until"],
        "appeals": [_appeal_out(r) for r in rows],
    }


@app.get("/api/moderation/appeals")
def list_appeals(
    status: str = Query("open"),
    staff: sqlite3.Row = Depends(get_staff),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    allowed = ("open", "accepted", "rejected", "all")
    if status not in allowed:
        raise api_error(422, "Ungueltiger Statusfilter.", "invalid_status")
    sql = "SELECT * FROM appeals"
    params: list[Any] = []
    if status != "all":
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, created_at ASC, id ASC LIMIT 200"
    rows = conn.execute(sql, params).fetchall()
    items = []
    for r in rows:
        u = _fetch_user(conn, r["user_id"])
        decider = _fetch_user(conn, r["decided_by"])
        item = _appeal_out(r)
        item["user"] = None
        if u:
            item["user"] = {
                "id": u["id"], "display_name": u["display_name"], "email": u["email"], "role": u["role"],
                "status": u["status"], "status_reason": u["status_reason"], "suspended_until": u["suspended_until"],
                "warning_count": u["warning_count"],
            }
        item["decided_by"] = {"id": decider["id"], "display_name": decider["display_name"]} if decider else None
        items.append(item)
    counts = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM appeals GROUP BY status").fetchall()}
    return {"items": items, "counts": counts}


@app.post("/api/moderation/appeals/{appeal_id}/decide")
def decide_appeal(
    appeal_id: int,
    payload: AppealDecideIn,
    admin: sqlite3.Row = Depends(get_admin),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    appeal = conn.execute("SELECT * FROM appeals WHERE id = ?", (appeal_id,)).fetchone()
    if not appeal:
        raise api_error(404, "Einspruch nicht gefunden.", "not_found")
    if appeal["status"] != "open":
        raise api_error(409, "Dieser Einspruch wurde bereits entschieden.", "already_decided")
    note = (payload.note or "").strip()
    if len(note) < 5:
        raise api_error(422, "Bitte gib eine nachvollziehbare Begruendung mit mindestens 5 Zeichen an.", "note_required")
    if len(note) > 1500:
        raise api_error(422, "Die Begruendung darf hoechstens 1500 Zeichen lang sein.", "note_too_long")
    target = _fetch_user(conn, appeal["user_id"])
    if not target:
        raise api_error(404, "Zugehoeriges Konto nicht gefunden.", "not_found")
    if target["id"] == admin["id"]:
        raise api_error(400, "Du kannst nicht ueber deinen eigenen Einspruch entscheiden.", "self_decision")
    now = now_iso()
    if payload.accept:
        conn.execute(
            "UPDATE users SET status = 'active', status_reason = NULL, suspended_until = NULL WHERE id = ?", (target["id"],)
        )
        new_status = "accepted"
        action = "appeal_accepted"
        message = "Einspruch angenommen. Das Konto ist wieder aktiv."
    else:
        new_status = "rejected"
        action = "appeal_rejected"
        message = "Einspruch abgelehnt. Die Sperre bleibt bestehen."
    conn.execute(
        "UPDATE appeals SET status = ?, decided_by = ?, decision_note = ?, decided_at = ? WHERE id = ?",
        (new_status, admin["id"], note, now, appeal_id),
    )
    _log_action(conn, admin["id"], action, "appeal", appeal_id, target["id"], note)
    row = conn.execute("SELECT * FROM appeals WHERE id = ?", (appeal_id,)).fetchone()
    return {"appeal": _appeal_out(row), "message": message}


# ---------------------------------------------------------------------------
# Hauptadministration: Rollenverwaltung
# ---------------------------------------------------------------------------


@app.get("/api/admin/users")
def admin_list_users(
    query: str = Query("", max_length=80),
    limit: int = Query(50, ge=1, le=100),
    admin: sqlite3.Row = Depends(get_admin),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    q = query.strip()
    if q:
        like = f"%{q}%"
        rows = conn.execute(
            "SELECT * FROM users WHERE display_name LIKE ? OR email LIKE ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (like, like, limit),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM users ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)).fetchall()
    items = []
    for r in rows:
        items.append(
            {
                "id": r["id"], "email": r["email"], "display_name": r["display_name"], "avatar_url": r["avatar_url"],
                "role": r["role"], "role_label": ROLE_LABELS.get(r["role"], r["role"]),
                "status": r["status"], "status_reason": r["status_reason"], "suspended_until": r["suspended_until"],
                "warning_count": r["warning_count"], "is_verified": is_verified_role(r["role"]),
                "verified_at": r["verified_at"], "extended_safety": bool(r["extended_safety"]),
                "created_at": r["created_at"],
            }
        )
    return {"items": items}


@app.patch("/api/admin/users/{user_id}/role")
def admin_set_role(
    user_id: int,
    payload: RoleUpdateIn,
    admin: sqlite3.Row = Depends(get_admin),
    conn: sqlite3.Connection = Depends(db_session),
) -> dict[str, Any]:
    if payload.role not in ALL_ROLES:
        raise api_error(422, "Ungueltige Rolle.", "invalid_role")
    reason = (payload.reason or "").strip()
    if len(reason) < 3:
        raise api_error(422, "Bitte begruende die Rollenaenderung mit mindestens 3 Zeichen.", "reason_required")
    target = _fetch_user(conn, user_id)
    if not target:
        raise api_error(404, "Konto nicht gefunden.", "not_found")
    if target["id"] == admin["id"]:
        raise api_error(400, "Du kannst deine eigene Rolle nicht aendern. Bitte einen anderen Hauptadministrator darum.", "self_role_change")
    if target["role"] == payload.role:
        raise api_error(409, "Diese Rolle ist bereits gesetzt.", "role_unchanged")
    now = now_iso()
    if target["role"] == ROLE_ADMIN and payload.role != ROLE_ADMIN:
        admins = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND status = 'active'").fetchone()[0]
        if admins <= 1:
            raise api_error(400, "Der letzte aktive Hauptadministrator kann nicht herabgestuft werden.", "last_admin")
    verified_at = target["verified_at"]
    if payload.role == ROLE_UNVERIFIED:
        verified_at = None
    elif payload.role in VERIFIED_ROLES and not verified_at:
        verified_at = now
    conn.execute("UPDATE users SET role = ?, verified_at = ? WHERE id = ?", (payload.role, verified_at, target["id"]))
    _log_action(conn, admin["id"], "role_changed", "user", target["id"], target["id"],
                f"Rolle von '{target['role']}' zu '{payload.role}' geaendert. Begruendung: {reason}")
    fresh = _fetch_user(conn, target["id"])
    return {
        "user": {
            "id": fresh["id"], "email": fresh["email"], "display_name": fresh["display_name"], "role": fresh["role"],
            "role_label": ROLE_LABELS.get(fresh["role"], fresh["role"]), "is_verified": is_verified_role(fresh["role"]),
            "verified_at": fresh["verified_at"], "status": fresh["status"],
        }
    }


# ---------------------------------------------------------------------------
# Statische Dateien (nach den API-Routen mounten)
# ---------------------------------------------------------------------------

app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(config.PUBLIC_UPLOAD_DIR)), name="uploads")
