"""Demo- und Startdaten fuer YOULO (idempotent).

Legt beim ersten Start an:
- Hauptadministrator (admin@youlo.local)
- drei Demo-Mitglieder (zwei verifiziert, eines unverifiziert mit offenem Pruefantrag)
- drei Beispiel-Communitys mit Beitraegen
- drei echte 9:16-Beispielvideos inkl. Likes und Kommentaren
- einen aktiven und einen geplanten Livestream
- vorbereitete Musik-Eintraege (Radio & Songs)
"""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import config, security
from .database import get_db, init_db, now_iso

UTC = timezone.utc


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds")


def _copy_asset(src_rel: str, target_dir: Path, target_name: str) -> None:
    src = config.SEED_ASSETS_DIR / src_rel
    if not src.exists():
        raise FileNotFoundError(
            f"Seed-Medium fehlt: {src}. Bitte 'python scripts/make_seed_media.py' ausfuehren."
        )
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target_dir / target_name)


def seed_demo() -> None:
    init_db()
    now = datetime.now(UTC)
    with get_db() as conn:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            return

        # --- Medien in den Upload-Ordner kopieren -------------------------
        for asset, target in (
            ("avatars/admin.png", "admin.png"),
            ("avatars/mara.png", "mara.png"),
            ("avatars/jonas.png", "jonas.png"),
            ("avatars/lina.png", "lina.png"),
        ):
            _copy_asset(asset, config.AVATAR_DIR, target)
        for asset, target in (
            ("videos/mara-1.mp4", "seed-mara-1.mp4"),
            ("videos/jonas-1.mp4", "seed-jonas-1.mp4"),
            ("videos/lina-1.mp4", "seed-lina-1.mp4"),
        ):
            _copy_asset(asset, config.VIDEO_DIR, target)

        # --- Konten --------------------------------------------------------
        def add_user(
            email: str, password: str, display_name: str, legal_name: str, birth_date: str,
            role: str, avatar: str, created_days_ago: int, verified_days_ago: int | None = None,
            extended_safety: bool = False,
        ) -> int:
            created = _iso(now - timedelta(days=created_days_ago))
            verified_at = _iso(now - timedelta(days=verified_days_ago)) if verified_days_ago is not None else None
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, display_name, legal_name, birth_date, role, status, "
                "verified_at, extended_safety, avatar_url, age_confirmed_at, terms_accepted_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, ?)",
                (
                    email, security.hash_password(password), display_name, legal_name, birth_date, role,
                    verified_at, 1 if extended_safety else 0, f"/uploads/avatars/{avatar}", created, created, created,
                ),
            )
            return int(cur.lastrowid)

        admin_id = add_user(
            config.SEED_ADMIN_EMAIL, config.SEED_ADMIN_PASSWORD, "YOULO Hauptadmin", "YOULO Administration",
            "1988-05-12", "admin", "admin.png", 60, verified_days_ago=60,
        )
        mara_id = add_user(
            "mara@youlo.local", config.SEED_DEMO_PASSWORD, "Mara Klang", "Mara Hoffmann",
            "1996-03-21", "verified", "mara.png", 21, verified_days_ago=12, extended_safety=True,
        )
        jonas_id = add_user(
            "jonas@youlo.local", config.SEED_DEMO_PASSWORD, "Jonas Ton", "Jonas Weber",
            "1991-11-02", "verified", "jonas.png", 17, verified_days_ago=9,
        )
        lina_id = add_user(
            "lina@youlo.local", config.SEED_DEMO_PASSWORD, "Lina Licht", "Lina Schubert",
            "2000-07-14", "unverified", "lina.png", 4, extended_safety=False,
        )

        # --- Offener, kostenloser Verifizierungsantrag fuer Lina -----------
        last4, fingerprint = security.doc_fingerprint("T22000129")
        conn.execute(
            "INSERT INTO verification_requests (user_id, full_name, document_type, doc_last4, doc_hash, motivation, "
            "status, created_at) VALUES (?, ?, 'id_card', ?, ?, ?, 'pending', ?)",
            (
                lina_id, "Lina Schubert", last4, fingerprint,
                "Ich moechte eigene Livestreams starten und mein Profil mit dem kostenlosen Echtheitszeichen zeigen.",
                _iso(now - timedelta(hours=20)),
            ),
        )

        # --- Videos --------------------------------------------------------
        def add_video(user_id: int, caption: str, filename: str, hours_ago: float, shares: int) -> int:
            cur = conn.execute(
                "INSERT INTO videos (user_id, caption, video_path, mime_type, size_bytes, share_count, created_at) "
                "VALUES (?, ?, ?, 'video/mp4', ?, ?, ?)",
                (
                    user_id, caption, f"videos/{filename}",
                    (config.VIDEO_DIR / filename).stat().st_size, shares,
                    _iso(now - timedelta(hours=hours_ago)),
                ),
            )
            return int(cur.lastrowid)

        video_mara = add_video(
            mara_id,
            "Hallo YOULO! Nach drei Jahren Stille endlich wieder Musik. Wie fuehlt sich eure Stimme heute an?",
            "seed-mara-1.mp4", 2.0, 4,
        )
        video_jonas = add_video(
            jonas_id,
            "Hinter den Kulissen: So entsteht ein Gitarren-Riff in 60 Sekunden. Fragt mich alles!",
            "seed-jonas-1.mp4", 5.0, 2,
        )
        video_lina = add_video(
            lina_id,
            "Mein erster Songtext – roh und ungeschliffen. Seid ehrlich, aber freundlich.",
            "seed-lina-1.mp4", 9.0, 1,
        )

        def add_like(video_id: int, user_id: int, hours_ago: float) -> None:
            conn.execute(
                "INSERT OR IGNORE INTO likes (video_id, user_id, created_at) VALUES (?, ?, ?)",
                (video_id, user_id, _iso(now - timedelta(hours=hours_ago))),
            )

        for uid in (admin_id, jonas_id, lina_id):
            add_like(video_mara, uid, 1.5)
        for uid in (admin_id, mara_id):
            add_like(video_jonas, uid, 4.0)
        for uid in (admin_id, mara_id, jonas_id):
            add_like(video_lina, uid, 7.5)

        def add_comment(video_id: int, user_id: int, body: str, hours_ago: float) -> None:
            conn.execute(
                "INSERT INTO comments (video_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
                (video_id, user_id, body, _iso(now - timedelta(hours=hours_ago))),
            )

        add_comment(video_mara, jonas_id, "Willkommen zurueck, Mara! Die Stimme klingt fantastisch.", 1.2)
        add_comment(video_mara, lina_id, "Das motiviert mich fuer meinen ersten Song. Danke!", 0.8)
        add_comment(video_jonas, mara_id, "Starke Idee. Das Riff koennte noch eine Bridge vertragen.", 3.5)
        add_comment(video_lina, admin_id, "Willkommen bei YOULO, Lina! Dein Antrag auf Verifizierung liegt uns vor.", 6.0)

        # --- Communitys ----------------------------------------------------
        def add_community(name: str, slug: str, description: str, topic: str, owner_id: int, days_ago: int) -> int:
            cur = conn.execute(
                "INSERT INTO communities (name, slug, description, topic, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name, slug, description, topic, owner_id, _iso(now - timedelta(days=days_ago))),
            )
            conn.execute(
                "INSERT INTO community_members (community_id, user_id, role, joined_at) VALUES (?, ?, 'owner', ?)",
                (cur.lastrowid, owner_id, _iso(now - timedelta(days=days_ago))),
            )
            return int(cur.lastrowid)

        def join(community_id: int, user_id: int, days_ago: float) -> None:
            conn.execute(
                "INSERT OR IGNORE INTO community_members (community_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
                (community_id, user_id, _iso(now - timedelta(days=days_ago))),
            )

        def add_post(community_id: int, user_id: int, body: str, hours_ago: float) -> None:
            conn.execute(
                "INSERT INTO community_posts (community_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
                (community_id, user_id, body, _iso(now - timedelta(hours=hours_ago))),
            )

        c_music = add_community(
            "Musik & unabhaengige Kuenstler",
            "musik-unabhaengige-kuenstler",
            "Raum fuer eigene Songs, Songtexte, Feedback und gemeinsame Projekte. Kleine Kuenstler sind hier ausdruecklich willkommen.",
            "Musik", mara_id, 14,
        )
        c_safety = add_community(
            "Aufklaerung & Sicherheit",
            "aufklaerung-sicherheit",
            "Gemeinsam gegen Love-Scamming und Betrug. Teilt Erfahrungen, Warnsignale und Tipps fuer einen sicheren Umgang.",
            "Aufklaerung", admin_id, 14,
        )
        c_fun = add_community(
            "Unterhaltung & Kreativitaet",
            "unterhaltung-kreativitaet",
            "Challenges, kreative Ideen, Serien-Talk und alles, was euren Alltag leichter macht.",
            "Unterhaltung", jonas_id, 12,
        )
        for cid in (c_music, c_safety, c_fun):
            join(cid, admin_id, 11)
        join(c_music, jonas_id, 10)
        join(c_music, lina_id, 3)
        join(c_safety, mara_id, 10)
        join(c_safety, lina_id, 3)
        join(c_fun, mara_id, 9)
        join(c_fun, lina_id, 2)

        add_post(c_music, mara_id, "Willkommen! Stellt hier gern eure neuen Songs vor. Schreibt dazu, was euch beim Schreiben inspiriert hat.", 26)
        add_post(c_music, jonas_id, "Sucht noch jemand ein Gitarren-Feature fuer eine Demo? Ich waere dabei.", 8)
        add_post(c_safety, admin_id, "Willkommen in der Sicherheitszentrale. Drei Regeln: Niemals Geld an Unbekannte senden, keine Codes weitergeben, verdaechtige Nachrichten sofort melden.", 48)
        add_post(c_safety, lina_id, "Danke fuer den sicheren Start hier. Ich habe schon gemerkt, dass neue Konten weniger Kontaktanfragen senden koennen.", 18)
        add_post(c_fun, jonas_id, "Wochenend-Challenge: Schreibt in vier Zeilen eine Geschichte ueber euren Lieblingssong.", 12)
        add_post(c_fun, lina_id, "Ich schreibe gerade an einer Ballade ueber das Ankommen in einer neuen Stadt.", 6)

        # --- Livestreams ---------------------------------------------------
        conn.execute(
            "INSERT INTO live_rooms (host_id, title, description, room_type, status, started_at, created_at) "
            "VALUES (?, ?, ?, 'solo', 'live', ?, ?)",
            (
                jonas_id, "Studio-Nacht: Songs & Fragen",
                "Jonas spielt Ausschnitte aus neuen Demos und beantwortet Fragen zur Produktion. Der Live-Chat ist offen.",
                _iso(now - timedelta(minutes=25)), _iso(now - timedelta(hours=3)),
            ),
        )
        conn.execute(
            "INSERT INTO live_rooms (host_id, cohost_id, title, description, room_type, status, scheduled_at, created_at) "
            "VALUES (?, ?, ?, ?, 'cohost', 'scheduled', ?, ?)",
            (
                mara_id, jonas_id, "Unplugged am Freitag: Mara & Jonas",
                "Zwei Stimmen, eine Gitarre und eure Fragen. Gemeinsamer Co-Host-Raum mit Live-Chat.",
                _iso(now + timedelta(days=2, hours=3)), _iso(now - timedelta(hours=6)),
            ),
        )

        # --- Musik-Schnittstelle (Phase 1 vorbereitet) --------------------
        conn.execute(
            "INSERT INTO radio_shows (title, description, host_user_id, status, scheduled_at, created_at) VALUES (?, ?, ?, 'planned', ?, ?)",
            (
                "YOULO Radio: Indie-Stunde",
                "Geplante Radiosendung mit unabhaengigen Kuenstlern aus der Community. Der Stream wird in Phase 2 angeschlossen.",
                jonas_id, _iso(now + timedelta(days=1, hours=2)), _iso(now - timedelta(hours=4)),
            ),
        )
        conn.execute(
            "INSERT INTO radio_shows (title, description, host_user_id, status, scheduled_at, created_at) VALUES (?, ?, ?, 'planned', ?, ?)",
            (
                "Songwerkstatt: Feedback-Runde",
                "Mara hoert sich Demo-Einsendungen an und gibt Tipps zu Text und Aufnahme.",
                mara_id, _iso(now + timedelta(days=3, hours=5)), _iso(now - timedelta(hours=2)),
            ),
        )
        for title, artist, desc, uid, hours in (
            ("Nachtfahrt", "Mara Klang", "Eine leise Ballade ueber das Losfahren und Ankommen.", mara_id, 10),
            ("Leise Toene", "Jonas Ton", "Akustik-Demo, aufgenommen in einem kleinen Proberaum.", jonas_id, 7),
            ("Offenes Fenster", "Lina Licht", "Erster Songtext, noch ohne Aufnahme. Feedback willkommen.", lina_id, 4),
        ):
            conn.execute(
                "INSERT INTO songs (user_id, title, artist, description, created_at) VALUES (?, ?, ?, ?, ?)",
                (uid, title, artist, desc, _iso(now - timedelta(hours=hours))),
            )


def seed_owner_admin() -> None:
    """Legt das persoenliche Hauptadmin-Konto idempotent an oder aktualisiert es."""
    init_db()
    email = config.SEED_OWNER_EMAIL
    if not email:
        return
    now = datetime.now(UTC).isoformat(timespec="seconds")
    pw_hash = security.hash_password(config.SEED_OWNER_PASSWORD)
    avatar_src = config.SEED_ASSETS_DIR / "avatars" / "admin.png"
    avatar_dst = config.AVATAR_DIR / "admin.png"
    if avatar_src.exists() and not avatar_dst.exists():
        avatar_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(avatar_src, avatar_dst)
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE users SET password_hash = ?, display_name = ?, legal_name = ?, birth_date = ?, "
                "role = 'admin', status = 'active', status_reason = NULL, suspended_until = NULL, "
                "verified_at = COALESCE(verified_at, ?), extended_safety = 1, "
                "avatar_url = COALESCE(avatar_url, ?) WHERE id = ?",
                (
                    pw_hash,
                    config.SEED_OWNER_NAME,
                    config.SEED_OWNER_LEGAL,
                    config.SEED_OWNER_BIRTH,
                    now,
                    "/uploads/avatars/admin.png",
                    existing["id"],
                ),
            )
        else:
            conn.execute(
                "INSERT INTO users (email, password_hash, display_name, legal_name, birth_date, role, status, "
                "verified_at, extended_safety, avatar_url, age_confirmed_at, terms_accepted_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'admin', 'active', ?, 1, ?, ?, ?, ?)",
                (
                    email,
                    pw_hash,
                    config.SEED_OWNER_NAME,
                    config.SEED_OWNER_LEGAL,
                    config.SEED_OWNER_BIRTH,
                    now,
                    "/uploads/avatars/admin.png",
                    now,
                    now,
                    now,
                ),
            )


if __name__ == "__main__":
    seed_demo()
    seed_owner_admin()
    print("YOULO Seed-Daten wurden angelegt.")
    with get_db() as c:
        print("Nutzer:", c.execute("SELECT COUNT(*) FROM users").fetchone()[0])
        print("Communitys:", c.execute("SELECT COUNT(*) FROM communities").fetchone()[0])
        print("Videos:", c.execute("SELECT COUNT(*) FROM videos").fetchone()[0])
