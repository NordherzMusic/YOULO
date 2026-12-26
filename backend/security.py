"""Sicherheitsfunktionen: Passwoerter, JWT, Rollen, Ratenlimits, Scam-Erkennung.

Es werden bewusst nur Module der Standardbibliothek genutzt:
- Passwoerter: Scrypt mit zufaelligem Salt
- Tokens: JWT im Format HS256 (kompatibel zu PyJWT), Secret aus Umgebung oder Datei
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import date, datetime, timezone
from typing import Any

from . import config

# ---------------------------------------------------------------------------
# Rollen & Berechtigungen
# ---------------------------------------------------------------------------

ROLE_UNVERIFIED = "unverified"
ROLE_VERIFIED = "verified"
ROLE_MODERATOR = "moderator"
ROLE_ADMIN = "admin"
ALL_ROLES = (ROLE_UNVERIFIED, ROLE_VERIFIED, ROLE_MODERATOR, ROLE_ADMIN)
VERIFIED_ROLES = (ROLE_VERIFIED, ROLE_MODERATOR, ROLE_ADMIN)
STAFF_ROLES = (ROLE_MODERATOR, ROLE_ADMIN)

ROLE_LABELS = {
    ROLE_UNVERIFIED: "Unverifiziertes Mitglied",
    ROLE_VERIFIED: "Verifiziertes Mitglied",
    ROLE_MODERATOR: "Moderator / Sicherheitsteam",
    ROLE_ADMIN: "Hauptadministration",
}

BADGE_TOOLTIP = (
    "Bestätigt die geprüfte Identität – nicht käuflich, keine Garantie für "
    "ehrliches Verhalten"
)

SAFETY_WARNING = (
    "Deine Sicherheit ist uns wichtig. Überweise kein Geld und teile keine "
    "Zahlungsdaten, Zugangsdaten oder Codes. Prüfe die Person persönlich, "
    "bevor du etwas sendest. Melde verdächtige Nachrichten über die "
    "Sicherheitszentrale."
)

REPORT_REASONS = {
    "scam": "Betrug / Love-Scamming / Zahlungsaufforderung",
    "fake_profile": "Fake-Profil / Identitaetstaeuschung",
    "harassment": "Belaestigung / Drohung",
    "hate": "Hassrede / Diskriminierung",
    "sexual": "Sexuelle oder unangemessene Inhalte",
    "violence": "Gewalt / Gefaehrliche Inhalte",
    "spam": "Spam / Werbung",
    "other": "Sonstiger Verstoss",
}

PERMISSIONS: dict[str, list[str]] = {
    ROLE_UNVERIFIED: [
        "Feed ansehen, Videos liken, kommentieren und teilen",
        "Eigene Kurzvideos hochladen (begrenztes Tageslimit)",
        "An Communities teilnehmen und Beitraege schreiben",
        "Livestreams ansehen und im Live-Chat schreiben",
        "Kontaktanfragen: maximal 3 pro 24 Stunden, hoechstens 5 offen",
        "Keine eigenen Livestreams und keine Co-Host-Rollen",
        "Keine Bilder in Chats, solange die Gegenseite nicht geantwortet hat",
        "Kostenlose Identitaetspruefung beantragen",
        "Inhalte melden und Einspruch gegen Sperren einlegen",
    ],
    ROLE_VERIFIED: [
        "Alle Rechte eines unverifizierten Mitglieds",
        "Eigene Livestreams (Solo oder mit verifiziertem Co-Host) starten",
        "Kontaktanfragen: maximal 20 pro 24 Stunden, hoechstens 50 offen",
        "Chatbilder senden, sobald die Gegenseite geantwortet hat",
        "Communities gruenden und Musikbeitraege einreichen",
        "Kostenloses Echtheitszeichen im Profil",
    ],
    ROLE_MODERATOR: [
        "Alle Rechte eines verifizierten Mitglieds",
        "Identitaetspruefungen fachlich pruefen und freischalten",
        "Meldungen in der Sicherheitszentrale bearbeiten",
        "Inhalte entfernen, Verwarnungen aussprechen, Konten sperren (max. 30 Tage)",
        "Live-Chat moderieren: Nachrichten loeschen und Nutzer aus dem Raum verweisen",
        "Beweise und Pruefdaten einsehen (strict need-to-know)",
    ],
    ROLE_ADMIN: [
        "Alle Rechte des Sicherheitsteams",
        "Rollen vergeben und entziehen",
        "Dauerhafte Sperren aussprechen",
        "Einsprueche gegen Sperren entscheiden",
        "Keine Sperre gegen sich selbst oder andere Hauptadministratoren",
    ],
}


def is_verified_role(role: str) -> bool:
    return role in VERIFIED_ROLES


def is_staff_role(role: str) -> bool:
    return role in STAFF_ROLES


# ---------------------------------------------------------------------------
# Passwoerter (Scrypt)
# ---------------------------------------------------------------------------

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_DKLEN
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(hash_hex) // 2,
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def validate_password_strength(password: str) -> str | None:
    """Gibt eine Fehlermeldung zurueck oder None, wenn das Passwort passt."""
    if len(password) < 10:
        return "Das Passwort muss mindestens 10 Zeichen lang sein."
    if len(password) > 128:
        return "Das Passwort darf hoechstens 128 Zeichen lang sein."
    if not re.search(r"[A-Za-zÄÖÜäöüß]", password) or not re.search(r"\d", password):
        return "Das Passwort muss mindestens einen Buchstaben und eine Zahl enthalten."
    return None


# ---------------------------------------------------------------------------
# JWT (HS256)
# ---------------------------------------------------------------------------

class TokenError(Exception):
    pass


_secret_lock = threading.Lock()
_secret_cache: dict[str, bytes] = {}


def _load_secret() -> bytes:
    env_secret = os.environ.get("YOULO_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    key = str(config.DATA_DIR / "secret.key")
    with _secret_lock:
        if key in _secret_cache:
            return _secret_cache[key]
        config.ensure_dirs()
        path = config.DATA_DIR / "secret.key"
        if path.exists():
            value = path.read_text(encoding="utf-8").strip().encode("utf-8")
        else:
            value = secrets.token_hex(32).encode("utf-8")
            try:
                path.write_text(value.decode("ascii"), encoding="utf-8")
                try:
                    os.chmod(path, 0o600)
                except OSError:
                    pass
            except OSError:
                pass
        _secret_cache[key] = value
        return value


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_token(user_id: int, token_type: str = "access", ttl_seconds: int | None = None) -> str:
    """Erstellt ein signiertes JWT. token_type ist 'access' oder 'appeal'."""
    if ttl_seconds is None:
        ttl_seconds = config.ACCESS_TOKEN_TTL_SECONDS if token_type == "access" else config.APPEAL_TOKEN_TTL_SECONDS
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + int(ttl_seconds),
        "jti": secrets.token_hex(8),
    }
    header_part = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_part = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    signature = hmac.new(_load_secret(), signing_input, hashlib.sha256).digest()
    return f"{header_part}.{payload_part}.{_b64url_encode(signature)}"


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Prueft Signatur, Typ und Ablauf. Wirft TokenError bei jedem Fehler."""
    try:
        header_part, payload_part, signature_part = token.split(".")
        header = json.loads(_b64url_decode(header_part))
        if header.get("alg") != "HS256" or header.get("typ") != "JWT":
            raise TokenError("invalid header")
        signing_input = f"{header_part}.{payload_part}".encode("ascii")
        expected_sig = hmac.new(_load_secret(), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url_decode(signature_part), expected_sig):
            raise TokenError("invalid signature")
        payload = json.loads(_b64url_decode(payload_part))
        if payload.get("type") != expected_type:
            raise TokenError("wrong token type")
        if int(payload.get("exp", 0)) <= int(time.time()):
            raise TokenError("expired")
        int(payload["sub"])
        return payload
    except TokenError:
        raise
    except Exception as exc:  # noqa: BLE001 - jeder Dekodierfehler ist ein Tokenfehler
        raise TokenError("malformed token") from exc


# ---------------------------------------------------------------------------
# Ratenlimit (pro Prozess, In-Memory)
# ---------------------------------------------------------------------------

class RateLimiter:
    """Einfaches Sliding-Window-Limit. Fuer mehrere Worker spaeter Redis nutzen."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: float) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            if len(self._hits) > 5000:
                cutoff = now - 3600
                for k in [k for k, v in self._hits.items() if not v or v[-1] < cutoff]:
                    self._hits.pop(k, None)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()


# ---------------------------------------------------------------------------
# Scam-/Betrugserkennung
# ---------------------------------------------------------------------------

_SCAM_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "geldtransfer",
        re.compile(
            r"\b(?:überweis\w*|ueberweis\w*|banktransfer|bank\s+transfer|send\s+money|"
            r"wire\s+transfer|western\s+union|moneygram|iban|kontodaten|bankdaten|"
            r"zahlungsdaten|vorkasse|anzahlung|kaution|zollgebühr\w*|zoll)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "gutschein",
        re.compile(
            r"\b(?:gift\s*cards?|geschenkkarten?|steam\s*cards?|itunes\s*cards?|"
            r"paysafecard|google\s*play\s*cards?|amazon\s*cards?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "krypto",
        re.compile(
            r"\b(?:bitcoin|btc|krypto\w*|crypto\w*|usdt|ethereum|ether|wallet|"
            r"börsenkonto|garantierte\s+rendite|verdoppel\w*\s+(?:dein|ihr)\s+geld)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "zahlungsdienst",
        re.compile(
            r"\b(?:paypal|money\s*request|zahlungsanforderung|gebühr|freischaltungsgebühr|"
            r"bearbeitungsgebühr|fee|processing\s+fee)\b",
            re.IGNORECASE,
        ),
    ),
]

_LINK_RE = re.compile(
    r"(?:https?://|www\.)|\b[a-z0-9][a-z0-9-]*\.(?:com|de|net|org|io|ru|xyz|info|shop|link|me|app|co|biz|top)\b",
    re.IGNORECASE,
)


def detect_scam(text: str) -> dict[str, Any]:
    """Prueft Text auf typische Betrugs-/Love-Scamming-Muster."""
    clean = (text or "").strip()
    categories: list[str] = []
    for name, pattern in _SCAM_RULES:
        if pattern.search(clean):
            categories.append(name)
    return {
        "is_suspicious": bool(categories),
        "categories": categories,
        "warning": SAFETY_WARNING if categories else None,
    }


def contains_link(text: str) -> bool:
    return bool(_LINK_RE.search(text or ""))


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def valid_email(email: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}", email or ""))


def normalize_display_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip())


def age_in_years(birth_date: date, today: date | None = None) -> int:
    today = today or date.today()
    years = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def parse_birth_date(value: str) -> date | None:
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None


def public_user(row: Any) -> dict[str, Any]:
    """Oeffentliche Profildaten. Niemals E-Mail, Klarname, Geburtsdatum oder Pruefdaten."""
    role = row["role"]
    role_label = ROLE_LABELS.get(role, role)
    verified = is_verified_role(role)
    return {
        "id": row["id"],
        "display_name": row["display_name"],
        "avatar_url": row["avatar_url"],
        "role": role,
        "role_label": role_label,
        "is_verified": verified,
        "verified_at": row["verified_at"] if verified else None,
        "badge_tooltip": BADGE_TOOLTIP if verified else None,
        "created_at": row["created_at"],
    }


def private_user(row: Any) -> dict[str, Any]:
    """Eigene Kontodaten fuer eingeloggte Nutzer."""
    data = public_user(row)
    data.update(
        {
            "email": row["email"],
            "legal_name": row["legal_name"],
            "birth_date": row["birth_date"],
            "status": row["status"],
            "status_reason": row["status_reason"],
            "suspended_until": row["suspended_until"],
            "warning_count": row["warning_count"],
            "extended_safety": bool(row["extended_safety"]),
        }
    )
    return data


def issue_appeal_token(user_id: int) -> str:
    return create_token(user_id, token_type="appeal", ttl_seconds=config.APPEAL_TOKEN_TTL_SECONDS)


def doc_fingerprint(document_number: str) -> tuple[str, str]:
    """Gibt (letzte 4 Zeichen, HMAC-Fingerabdruck) zurueck. Rohe Nummer wird nie gespeichert."""
    normalized = re.sub(r"[\s\-]", "", document_number or "").upper()
    last4 = normalized[-4:]
    digest = hmac.new(_load_secret(), f"doc:{normalized}".encode("utf-8"), hashlib.sha256).hexdigest()
    return last4, digest
