"""Legt das persoenliche Hauptadmin-Konto fuer YOULO an oder aktualisiert es.

Standard: nordherzmusic@gmail.com / NordherzYoulo!2026, Rolle admin, aktiv,
kostenloses Echtheitszeichen (verified_at gesetzt), erweiterter Sicherheitsmodus.
Werte lassen sich ueber YOULO_OWNER_EMAIL / YOULO_OWNER_PASSWORD ueberschreiben.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import config, security  # noqa: E402
from backend.database import init_db  # noqa: E402

EMAIL = os.environ.get("YOULO_OWNER_EMAIL", "nordherzmusic@gmail.com").strip().lower()
PASSWORD = os.environ.get("YOULO_OWNER_PASSWORD", "NordherzYoulo!2026")
DISPLAY_NAME = os.environ.get("YOULO_OWNER_NAME", "Nordherz Music")
LEGAL_NAME = os.environ.get("YOULO_OWNER_LEGAL", "Nordherz Music")
BIRTH_DATE = os.environ.get("YOULO_OWNER_BIRTH", "1990-01-01")


def main() -> None:
    init_db()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pw_hash = security.hash_password(PASSWORD)

    with sqlite3.connect(config.DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE users SET password_hash = ?, display_name = ?, legal_name = ?, birth_date = ?, "
                "role = 'admin', status = 'active', status_reason = NULL, suspended_until = NULL, "
                "verified_at = COALESCE(verified_at, ?), extended_safety = 1, avatar_url = ? "
                "WHERE id = ?",
                (pw_hash, DISPLAY_NAME, LEGAL_NAME, BIRTH_DATE, now, "/uploads/avatars/admin.png", existing["id"]),
            )
            user_id = existing["id"]
            action = "aktualisiert"
        else:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, display_name, legal_name, birth_date, role, status, "
                "verified_at, extended_safety, avatar_url, age_confirmed_at, terms_accepted_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'admin', 'active', ?, 1, ?, ?, ?, ?)",
                (EMAIL, pw_hash, DISPLAY_NAME, LEGAL_NAME, BIRTH_DATE, now, "/uploads/avatars/admin.png", now, now, now),
            )
            user_id = cur.lastrowid
            action = "angelegt"
        conn.commit()
        row = conn.execute(
            "SELECT id, email, display_name, role, status, verified_at, extended_safety FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

    print(f"Konto {action}: #{row['id']} | {row['email']} | Name: {row['display_name']}")
    print(f"Rolle: {row['role']} | Status: {row['status']} | Echtheitszeichen: {'aktiv' if row['verified_at'] else 'fehlt'}")
    print(f"Passwort: {PASSWORD}")


if __name__ == "__main__":
    main()
