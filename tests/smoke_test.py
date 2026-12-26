"""Vollstaendiger API-Smoke-Test fuer YOULO (laufende Pruefung aller Endpunkte).

Start:  .venv\\Scripts\\python.exe tests\\smoke_test.py
Nutzt eine getrennte Testdatenbank in data/_smoke (wird vor jedem Lauf geleert)
und ein zufaelliges JWT-Secret. Die echte data/youlo.db bleibt unberuehrt.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP_DATA = Path(tempfile.mkdtemp(prefix="youlo_smoke_"))
os.environ["YOULO_DATA_DIR"] = str(TMP_DATA)
os.environ["YOULO_SECRET_KEY"] = "smoke-test-secret-key-" + "x" * 40

sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

VIDEO_BYTES = (ROOT / "seed_assets" / "videos" / "lina-1.mp4").read_bytes()
PNG_BYTES = (ROOT / "seed_assets" / "avatars" / "admin.png").read_bytes()
PNG_BYTES_2 = (ROOT / "seed_assets" / "avatars" / "mara.png").read_bytes()

ADMIN_ID, MARA_ID, JONAS_ID, LINA_ID = 1, 2, 3, 4
ADMIN_EMAIL, ADMIN_PW = "admin@youlo.local", "YouloAdmin!2026"
DEMO_PW = "YouloDemo!2026"

passed = 0
failures: list[str] = []
client: TestClient


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def check(label: str, condition: bool, detail: str = "") -> None:
    global passed
    if condition:
        passed += 1
        print(f"  [OK]   {label}")
    else:
        failures.append(f"{label}: {detail}" if detail else label)
        print(f"  [FAIL] {label}" + (f" -> {detail}" if detail else ""))


def call(label: str, method: str, path: str, token: str | None = None, expect: int = 200,
         allow_cookie: bool = False, **kwargs):
    if token:
        headers = dict(kwargs.pop("headers", {}) or {})
        headers["Authorization"] = "Bearer " + token
        kwargs["headers"] = headers
    elif not allow_cookie:
        client.cookies.clear()
    response = client.request(method, path, **kwargs)
    ok = response.status_code == expect
    body = response.text[:260].replace("\n", " ")
    check(label, ok, f"erwartet {expect}, bekam {response.status_code}: {body}")
    return response


def detail(response):
    try:
        return response.json().get("detail")
    except Exception:
        return None


def detail_code(response) -> str | None:
    d = detail(response)
    return d.get("code") if isinstance(d, dict) else None


def login(label: str, email: str, password: str, expect: int = 200):
    return call(label, "POST", "/api/auth/login", expect=expect, json={"email": email, "password": password})


def register(label: str, email: str, display: str, legal: str = "Test Person", birth: str = "1995-05-05", expect: int = 201):
    return call(label, "POST", "/api/auth/register", expect=expect, json={
        "email": email, "password": "TestPasswort!2026", "display_name": display, "legal_name": legal,
        "birth_date": birth, "age_confirmed": True, "accept_terms": True,
    })


def make_report(token: str, target_type: str, target_id: int, reason: str = "scam", details: str = "",
                files=None, expect: int = 201, label: str | None = None):
    data = {"target_type": target_type, "target_id": str(target_id), "reason": reason, "details": details}
    return call(label or f"Meldung {target_type} #{target_id}", "POST", "/api/reports", token=token, expect=expect, data=data, files=files)


def run() -> int:
    global client
    with TestClient(app) as c:
        client = c
        # ==================================================================
        section("1. Oeffentliche Endpunkte, PWA und Sicherheitsheader")
        # ==================================================================
        r = call("Health", "GET", "/api/health")
        check("Health meldet ok", r.json().get("status") == "ok")
        r = call("Meta", "GET", "/api/meta")
        meta = r.json()
        check("Meta: 4 Rollen", len(meta.get("roles", [])) == 4, str(len(meta.get("roles", []))))
        check("Meta: Badge-Tooltip nicht kaeuflich", "nicht käuflich" in meta.get("badge_tooltip", ""))
        check("Meta: Sicherheitshinweis vorhanden", "Überweise kein Geld" in meta.get("safety_warning", ""))
        check("Meta: 8 Meldegruende", len(meta.get("report_reasons", [])) == 8)
        r = call("Startseite /", "GET", "/")
        check("Startseite laedt PWA-Skripte", any(x in r.text for x in ("core.js", "actions.js")) and "styles.css" in r.text)
        check("CSP-Header gesetzt", "default-src 'self'" in r.headers.get("content-security-policy", ""))
        check("X-Content-Type-Options nosniff", r.headers.get("x-content-type-options") == "nosniff")
        check("X-Frame-Options DENY", r.headers.get("x-frame-options") == "DENY")
        for path in ("/manifest.webmanifest", "/sw.js", "/static/styles.css",
                     "/static/js/core.js", "/static/js/social.js", "/static/js/chat-live.js",
                     "/static/js/community.js", "/static/js/staff.js", "/static/js/actions.js",
                     "/static/icons/icon-192.png", "/static/icons/icon-512.png",
                     "/uploads/avatars/mara.png", "/uploads/videos/seed-mara-1.mp4"):
            call(f"Statische Datei {path}", "GET", path)
        r = call("Health ohne Cache", "GET", "/api/health")
        check("API-Antworten mit Cache-Control no-store", "no-store" in r.headers.get("cache-control", ""))
        call("Feed ohne Anmeldung -> 401", "GET", "/api/videos", expect=401)

        # ==================================================================
        section("2. Registrierung, Login, Konto, Avatar")
        # ==================================================================
        r = register("Registrierung unter 18 abgelehnt", "kind@youlo.local", "Zu Jung", birth="2012-01-01", expect=403)
        check("Unter-18-Code", detail_code(r) == "underage")
        r = register("Registrierung Testmitglied A", "test.a@youlo.local", "Test Kuenstler", legal="Test Kuenstler")
        tok_a = r.json()["token"]
        check("A startet unverifiziert", r.json()["user"]["role"] == "unverified")
        check("A ohne Passwort-Hash im Response", "password_hash" not in r.text and "scrypt" not in r.text)
        register("Doppelte E-Mail abgelehnt", "test.a@youlo.local", "Anderer Name", expect=409)
        register("Doppelter Kuenstlername abgelehnt", "andere@youlo.local", "Test Kuenstler", expect=409)
        login("Login mit falschem Passwort -> 401", "test.a@youlo.local", "FalschesPasswort1", expect=401)
        login("Login A (setzt Cookie)", "test.a@youlo.local", "TestPasswort!2026")
        # Cookie bleibt erhalten, weil allow_cookie=True gesetzt ist
        r = call("Auth/me nur per HttpOnly-Cookie", "GET", "/api/auth/me", allow_cookie=True)
        check("Cookie-Anmeldung liefert A", r.json().get("user", {}).get("email") == "test.a@youlo.local")
        r = call("Logout", "POST", "/api/auth/logout", allow_cookie=True)
        check("Logout entfernt Cookie", "youlo_token" not in r.headers.get("set-cookie", "") or "Max-Age=0" in r.headers.get("set-cookie", ""))
        call("Auth/me nach Logout ohne Token -> 401", "GET", "/api/auth/me", expect=401)
        tok_a = login("Login A", "test.a@youlo.local", "TestPasswort!2026").json()["token"]
        r = register("Registrierung Testmitglied B (wird Moderator)", "test.b@youlo.local", "Bann Test", legal="Bann Test")
        tok_b = r.json()["token"]
        r = register("Registrierung Testmitglied C (wird gesperrt)", "test.c@youlo.local", "Sperr Test", legal="Sperr Test")
        tok_c = r.json()["token"]
        tok_admin = login("Login Hauptadmin", ADMIN_EMAIL, ADMIN_PW).json()["token"]
        tok_mara = login("Login Mara", "mara@youlo.local", DEMO_PW).json()["token"]
        tok_jonas = login("Login Jonas", "jonas@youlo.local", DEMO_PW).json()["token"]
        r = login("Login Lina (unverifiziert)", "lina@youlo.local", DEMO_PW)
        tok_lina = r.json()["token"]
        check("Lina ist unverifiziert", r.json()["user"]["role"] == "unverified")
        r = login("Login Mara: erweiterter Modus aktiv", "mara@youlo.local", DEMO_PW)
        check("Mara extended_safety", r.json()["user"]["extended_safety"] is True)
        r = call("Profilname aendern", "PATCH", "/api/auth/me", token=tok_a, json={"display_name": "Test Kuenstler"}, expect=200)
        check("Neuer Name gespeichert", r.json()["user"]["display_name"] == "Test Kuenstler")
        r = call("Erweiterten Modus einschalten", "PATCH", "/api/auth/me", token=tok_a, json={"extended_safety": True})
        check("extended_safety true", r.json()["user"]["extended_safety"] is True)
        r = call("Erweiterten Modus ausschalten", "PATCH", "/api/auth/me", token=tok_a, json={"extended_safety": False})
        check("extended_safety false", r.json()["user"]["extended_safety"] is False)
        r = call("Avatar-Upload", "POST", "/api/auth/avatar", token=tok_a, files={"file": ("avatar.png", PNG_BYTES, "image/png")})
        avatar_url = r.json()["user"]["avatar_url"]
        check("Avatar-URL gesetzt", avatar_url.startswith("/uploads/avatars/"), avatar_url)
        call("Avatar oeffentlich abrufbar", "GET", avatar_url)
        call("Ungueltiger Avatar abgelehnt", "POST", "/api/auth/avatar", token=tok_a, files={"file": ("falsch.png", b"kein bild", "image/png")}, expect=422)
        r = call("Oeffentliches Profil Mara", "GET", f"/api/users/{MARA_ID}", token=tok_a)
        prof = r.json()["profile"]
        check("Profil ohne E-Mail/Klarname/Geburtsdatum", all(k not in prof for k in ("email", "legal_name", "birth_date")))
        check("Profiltext ohne private Daten", "mara@youlo.local" not in r.text and "Hoffmann" not in r.text)
        check("Mara ist verifiziert", prof["is_verified"] is True and "nicht käuflich" in prof["badge_tooltip"])
        r = call("Mitgliedersuche nur verifiziert", "GET", "/api/members?verified_only=true", token=tok_a)
        check("Nur verifizierte Mitglieder", all(u["is_verified"] for u in r.json()["items"]) and len(r.json()["items"]) >= 3)
        r = call("Videos von Mara", "GET", f"/api/users/{MARA_ID}/videos", token=tok_a)
        check("Mara hat 1 Seed-Video", len(r.json()["items"]) == 1)

        # ==================================================================
        section("3. Kostenlose Verifizierung (Antrag)")
        # ==================================================================
        r = call("Verifizierungsstatus A", "GET", "/api/verification/me", token=tok_a)
        check("A kann beantragen", r.json()["can_submit"] is True and r.json()["request"] is None)
        r = call("Antrag mit falschem Namen abgelehnt", "POST", "/api/verification/requests", token=tok_a,
                 data={"full_name": "Falscher Name", "document_type": "id_card", "document_number": "T22000129", "motivation": "Test"},
                 expect=422)
        check("Code name_mismatch", detail_code(r) == "name_mismatch")
        r = call("Gueltiger Verifizierungsantrag A", "POST", "/api/verification/requests", token=tok_a, expect=201,
                 data={"full_name": "Test Kuenstler", "document_type": "id_card", "document_number": "T22000129",
                       "motivation": "Ich moechte Livestreams starten."},
                 files={"document_file": ("ausweis.png", PNG_BYTES_2, "image/png")})
        verif = r.json()["request"]
        verif_a_id = verif["id"]
        check("Antrag pending", verif["status"] == "pending")
        check("Nur letzte 4 Zeichen der Ausweisnummer", verif["doc_last4"] == "0129" and "T22000129" not in r.text)
        check("Dokument liegt vor", verif["has_document"] is True)
        call("Zweiter Antrag waehrend Pruefung -> 409", "POST", "/api/verification/requests", token=tok_a,
             data={"full_name": "Test Kuenstler", "document_type": "id_card", "document_number": "T22000129"}, expect=409)
        r = call("Verifizierungsstatus nach Antrag", "GET", "/api/verification/me", token=tok_a)
        check("Status pending sichtbar", r.json()["request"]["status"] == "pending" and r.json()["can_submit"] is False)

        # ==================================================================
        section("4. Kurzvideos, Feed, Likes, Kommentare, Shares")
        # ==================================================================
        r = call("Seed-Daten: Communitys", "GET", "/api/communities", token=tok_a)
        check("3 Beispiel-Communitys", len(r.json()["items"]) == 3)
        r = call("Feed 'Fuer dich'", "GET", "/api/videos?tab=foryou", token=tok_a)
        check("3 Seed-Videos im Feed", len(r.json()["items"]) == 3, str(len(r.json()["items"])))
        r = call("Feed chronologisch", "GET", "/api/videos?tab=chronological", token=tok_a)
        check("Chronologisch: neuestes zuerst", [v["id"] for v in r.json()["items"]] == [1, 2, 3], str([v["id"] for v in r.json()["items"]]))
        check("For-You-Feed nutzbar", call("Feed erneut", "GET", "/api/videos?tab=foryou&limit=2", token=tok_a).json()["has_more"] is True)
        call("Ungueltiger Feed-Tab -> 422", "GET", "/api/videos?tab=quatsch", token=tok_a, expect=422)
        r = call("Einzelvideo", "GET", "/api/videos/1", token=tok_a)
        check("Video 1 mit Autor", r.json()["video"]["author"]["display_name"] == "Mara Klang")
        r = call("Video-Upload A", "POST", "/api/videos", token=tok_a, expect=201, data={"caption": "Mein erstes Testvideo"},
                 files={"file": ("test.mp4", VIDEO_BYTES, "video/mp4")})
        vid_a = r.json()["video"]["id"]
        vid_a_url = r.json()["video"]["video_url"]
        call("Hochgeladenes Video abrufbar", "GET", vid_a_url)
        call("Ungueltige Videodatei abgelehnt", "POST", "/api/videos", token=tok_a, data={"caption": "x"},
             files={"file": ("fake.mp4", b"das ist kein video", "video/mp4")}, expect=422)
        r = call("Like auf Video 1", "POST", "/api/videos/1/like", token=tok_a)
        check("Like gesetzt (4)", r.json()["liked"] is True and r.json()["like_count"] == 4, str(r.json()))
        r = call("Like entfernen", "POST", "/api/videos/1/like", token=tok_a)
        check("Like entfernt (3)", r.json()["liked"] is False and r.json()["like_count"] == 3, str(r.json()))
        r = call("Video teilen", "POST", "/api/videos/1/share", token=tok_a)
        check("Share-Zaehler + Link", r.json()["share_count"] == 5 and "/#/video/1" in r.json()["share_url"])
        r = call("Kommentare Video 1", "GET", "/api/videos/1/comments", token=tok_a)
        check("2 Seed-Kommentare", len(r.json()["items"]) == 2)
        r = call("Kommentar A (harmlos)", "POST", "/api/videos/1/comments", token=tok_a, expect=201, json={"body": "Toller Song!"})
        comment_a = r.json()["comment"]["id"]
        check("Kommentar ohne Warnung", r.json()["safety_warning"] is None)
        r = call("Kommentar A (Scam-Muster)", "POST", "/api/videos/1/comments", token=tok_a, expect=201,
                 json={"body": "Bitte ueberweise 200 Euro per Western Union, sonst verliere ich mein Konto."})
        comment_scam = r.json()["comment"]["id"]
        check("Scam-Warnung im Kommentar", "Überweise kein Geld" in (r.json()["safety_warning"] or ""))
        r = call("Link von Unverifizierten bei Maras Schutzmodus blockiert", "POST", "/api/videos/1/comments", token=tok_lina,
                 json={"body": "Schau mal hier: https://example.com"}, expect=422)
        check("Code extended_safety_link", detail_code(r) == "extended_safety_link")
        r = call("Kommentar Lina (harmlos)", "POST", "/api/videos/2/comments", token=tok_lina, expect=201, json={"body": "Starkes Riff!"})
        lina_comment_on_jonas = r.json()["comment"]["id"]
        r = call("Eigenen Kommentar loeschen", "DELETE", f"/api/videos/1/comments/{comment_a}", token=tok_a)
        r = call("Kommentare nach Loeschen", "GET", "/api/videos/1/comments", token=tok_a)
        check("Geloeschter Kommentar nicht mehr sichtbar", comment_a not in [c["id"] for c in r.json()["items"]])
        call("Kommentar von Lina auf Video 1 (normal)", "POST", "/api/videos/1/comments", token=tok_lina, expect=201, json={"body": "Willkommen zurueck, Mara!"})
        r = call("Fremden Kommentar loeschen verboten", "DELETE", f"/api/videos/2/comments/{lina_comment_on_jonas}", token=tok_a, expect=403)
        call("Video A loeschen", "DELETE", f"/api/videos/{vid_a}", token=tok_a)
        call("Geloeschtes Video nicht mehr abrufbar", "GET", f"/api/videos/{vid_a}", token=tok_a, expect=404)

        # ==================================================================
        section("5. Kontaktanfragen, Anti-Scam-Limits und Chats")
        # ==================================================================
        r = call("Kontaktanfrage A -> Lina", "POST", "/api/contacts/requests", token=tok_a, expect=201, json={"receiver_id": LINA_ID, "note": "Hallo Lina!"})
        req_lina = r.json()["request"]["id"]
        check("2 Anfragen heute uebrig", r.json()["remaining_today"] == 2)
        r = call("Doppelte Anfrage -> 409", "POST", "/api/contacts/requests", token=tok_a, expect=409, json={"receiver_id": LINA_ID})
        check("Code request_pending", detail_code(r) == "request_pending")
        r = call("Kontaktanfrage an Mara (Schutzmodus) blockiert", "POST", "/api/contacts/requests", token=tok_a, json={"receiver_id": MARA_ID}, expect=403)
        check("Code extended_safety_contact", detail_code(r) == "extended_safety_contact")
        r = call("Lina sieht eingehende Anfrage", "GET", "/api/contacts/requests", token=tok_lina)
        check("Anfrage in incoming", any(x["id"] == req_lina and x["status"] == "pending" for x in r.json()["incoming"]))
        r = call("Lina nimmt Kontaktanfrage an", "POST", f"/api/contacts/requests/{req_lina}/respond", token=tok_lina, json={"accept": True})
        conv_a = r.json()["conversation_id"]
        check("Chat nach Annahme erstellt", r.json()["status"] == "accepted" and isinstance(conv_a, int))
        call("Antwort auf bereits beantwortete Anfrage -> 409", "POST", f"/api/contacts/requests/{req_lina}/respond", token=tok_lina, json={"accept": False}, expect=409)
        call("Erneute Anfrage an verbundenes Mitglied -> 409", "POST", "/api/contacts/requests", token=tok_a, json={"receiver_id": LINA_ID}, expect=409)
        r = call("Kontaktanfrage A -> Jonas", "POST", "/api/contacts/requests", token=tok_a, expect=201, json={"receiver_id": JONAS_ID})
        check("1 Anfrage heute uebrig", r.json()["remaining_today"] == 1)
        r = call("Kontaktanfrage A -> Admin", "POST", "/api/contacts/requests", token=tok_a, expect=201, json={"receiver_id": ADMIN_ID})
        check("0 Anfragen heute uebrig", r.json()["remaining_today"] == 0)
        req_admin = r.json()["request"]["id"]
        r = call("Vierte Anfrage A -> B ueberschreitet Limit", "POST", "/api/contacts/requests", token=tok_a, expect=429, json={"receiver_id": 6})
        check("Code contact_limit", detail_code(r) == "contact_limit")
        r = call("Admin lehnt Anfrage ab", "POST", f"/api/contacts/requests/{req_admin}/respond", token=tok_admin, json={"accept": False})
        check("Status rejected", r.json()["status"] == "rejected")
        r = call("A sieht Unterhaltungen", "GET", "/api/conversations", token=tok_a)
        check("Unterhaltung mit Lina", any(c["id"] == conv_a and c["other"]["id"] == LINA_ID for c in r.json()["items"]))
        r = call("Chatverlauf (leer)", "GET", f"/api/conversations/{conv_a}/messages", token=tok_a)
        check("Bilder in neuem Chat verboten", r.json()["conversation"]["can_send_image"] is False)
        r = call("Erste Textnachricht A -> Lina", "POST", f"/api/conversations/{conv_a}/messages", token=tok_a, expect=201, json={"body": "Hallo Lina!"})
        check("Text ohne Warnung", r.json()["safety_warning"] is None)
        r = call("Bild vor Antwort blockiert", "POST", f"/api/conversations/{conv_a}/images", token=tok_a,
                 files={"file": ("bild.png", PNG_BYTES, "image/png")}, expect=403)
        check("Code new_chat_image_blocked", detail_code(r) == "new_chat_image_blocked")
        call("Lina antwortet", "POST", f"/api/conversations/{conv_a}/messages", token=tok_lina, expect=201, json={"body": "Hi Test!"})
        r = call("Bild nach Antwort erlaubt", "POST", f"/api/conversations/{conv_a}/images", token=tok_a, expect=201,
                 files={"file": ("bild.png", PNG_BYTES, "image/png")})
        img_msg = r.json()["message"]["id"]
        check("Bildnachricht mit geschuetztem Abruf", r.json()["message"]["image_url"] == f"/api/media/messages/{img_msg}/image")
        r = call("Chatbild als Teilnehmer abrufen", "GET", f"/api/media/messages/{img_msg}/image", token=tok_lina)
        check("Chatbild ist das hochgeladene PNG", r.content == PNG_BYTES and r.headers.get("content-type", "").startswith("image/png"))
        call("Chatbild fuer Aussenstehende nicht abrufbar", "GET", f"/api/media/messages/{img_msg}/image", token=tok_b, expect=404)
        call("Fremder Chatverlauf nicht abrufbar", "GET", f"/api/conversations/{conv_a}/messages", token=tok_b, expect=404)
        r = call("Scam-Nachricht im Chat", "POST", f"/api/conversations/{conv_a}/messages", token=tok_a, expect=201,
                 json={"body": "Bitte ueberweise 500 Euro per Western Union, dann schicke ich das Paket."})
        dm_scam_msg = r.json()["message"]["id"]
        check("Sicherheitswarnung in DM", "Überweise kein Geld" in (r.json()["safety_warning"] or ""))
        r = call("Lina liest Chat", "GET", f"/api/conversations/{conv_a}/messages", token=tok_lina)
        offending = [m for m in r.json()["items"] if m["id"] == dm_scam_msg]
        check("Warnung ist fuer Empfaenger sichtbar", bool(offending) and "Überweise kein Geld" in (offending[0]["safety_warning"] or ""))

        # ==================================================================
        section("6. Livestreams: Lobby, Start nur verifiziert, Chat & Moderation")
        # ==================================================================
        r = call("Live-Lobby", "GET", "/api/live", token=tok_a)
        lobby = r.json()
        check("1 aktives und 1 geplantes Seed-Live", len(lobby["live"]) == 1 and len(lobby["scheduled"]) == 1, f"{len(lobby['live'])}/{len(lobby['scheduled'])}")
        check("A darf nicht streamen", lobby["can_start_live"] is False)
        r = call("Unverifizierter Live-Start abgelehnt", "POST", "/api/live", token=tok_a, json={"title": "Mein Live", "room_type": "solo"}, expect=403)
        check("Code verification_required", detail_code(r) == "verification_required")
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(timespec="seconds")
        r = call("Co-Host muss verifiziert sein", "POST", "/api/live", token=tok_mara,
                 json={"title": "Test Co-Host", "room_type": "cohost", "cohost_id": 5, "scheduled_at": future}, expect=422)
        check("Code invalid_cohost", detail_code(r) == "invalid_cohost")
        r = call("Mara plant Co-Host-Raum", "POST", "/api/live", token=tok_mara, expect=201,
                 json={"title": "Test Co-Host", "description": "Geplanter Testraum", "room_type": "cohost", "cohost_id": JONAS_ID, "scheduled_at": future})
        live_planned = r.json()["room"]["id"]
        check("Raum geplant", r.json()["room"]["status"] == "scheduled")
        r = call("Mara startet Solo-Live sofort", "POST", "/api/live", token=tok_mara, expect=201,
                 json={"title": "Test Solo", "description": "Sofort live", "room_type": "solo"})
        live_solo = r.json()["room"]["id"]
        check("Raum sofort live", r.json()["room"]["status"] == "live")
        r = call("Raumdetails Mara", "GET", f"/api/live/{live_planned}", token=tok_mara)
        check("Host darf moderieren", r.json()["room"]["can_moderate"] is True and r.json()["room"]["is_host"] is True)
        call("Fremder Start verboten", "POST", f"/api/live/{live_planned}/start", token=tok_a, expect=403)
        r = call("Host startet geplanten Raum", "POST", f"/api/live/{live_planned}/start", token=tok_mara)
        check("Status live", r.json()["room"]["status"] == "live")
        call("Beenden durch Host", "POST", f"/api/live/{live_solo}/end", token=tok_mara)
        call("Raum bereits beendet -> 409", "POST", f"/api/live/{live_solo}/end", token=tok_mara, expect=409)
        r = call("Live-Chat Raum 1 lesen", "GET", "/api/live/1/messages", token=tok_a)
        check("Seed-Chat leer", r.json()["items"] == [] and r.json()["can_moderate"] is False)
        r = call("A schreibt in Live-Chat", "POST", "/api/live/1/messages", token=tok_a, expect=201, json={"body": "Hallo Runde!"})
        live_msg_a = r.json()["message"]["id"]
        check("Live-Nachricht ohne Warnung", r.json()["safety_warning"] is None)
        r = call("Lina schreibt in Live-Chat", "POST", "/api/live/1/messages", token=tok_lina, expect=201, json={"body": "Ich bin auch da."})
        live_msg_lina = r.json()["message"]["id"]
        r = call("Scam-Nachricht im Live-Chat", "POST", "/api/live/1/messages", token=tok_a, expect=201, json={"body": "Bitte zahlt 100 Euro Gebuehr per PayPal an mich."})
        live_msg_scam = r.json()["message"]["id"]
        check("Live-Chat zeigt Scam-Warnung", "Überweise kein Geld" in (r.json()["safety_warning"] or ""))
        call("Leere Live-Nachricht -> 422", "POST", "/api/live/1/messages", token=tok_a, json={"body": "   "}, expect=422)
        call("Fremde Live-Nachricht loeschen verboten", "DELETE", f"/api/live/1/messages/{live_msg_lina}", token=tok_a, expect=403)
        call("Admin loescht Live-Nachricht", "DELETE", f"/api/live/1/messages/{live_msg_lina}", token=tok_admin)
        r = call("Live-Chat nach Loeschen", "GET", "/api/live/1/messages", token=tok_admin)
        check("Geloeschte Nachricht nicht mehr sichtbar", live_msg_lina not in [m["id"] for m in r.json()["items"]])
        call("Nicht-Host kann nicht verbannen", "POST", "/api/live/1/ban", token=tok_a, json={"user_id": JONAS_ID, "reason": "Test"}, expect=403)
        call("Host kann Staff nicht verbannen", "POST", "/api/live/1/ban", token=tok_jonas, json={"user_id": ADMIN_ID, "reason": "Test"}, expect=403)
        r = call("Host verweist A aus Raum 1", "POST", "/api/live/1/ban", token=tok_jonas, json={"user_id": 5, "reason": "Wiederholte Betrugsversuche"})
        check("Ban bestaetigt", r.json().get("ok") is True and r.json().get("banned_user_id") == 5)
        r = call("Verwiesener A kann nicht mehr schreiben", "POST", "/api/live/1/messages", token=tok_a, json={"body": "Noch da?"}, expect=403)
        check("Code room_banned", detail_code(r) == "room_banned")
        call("Admin beendet Seed-Live", "POST", "/api/live/1/end", token=tok_admin)
        call("Mara beendet geplanten Testraum", "POST", f"/api/live/{live_planned}/end", token=tok_mara)
        r = call("Live-Lobby nach Ende", "GET", "/api/live", token=tok_a)
        check("Keine aktiven Raeume mehr", len(r.json()["live"]) == 0, str(len(r.json()["live"])))

        # ==================================================================
        section("7. Communitys, Beitraege und Musik-Schnittstelle")
        # ==================================================================
        call("Unverifizierter Community-Start abgelehnt", "POST", "/api/communities", token=tok_a, json={"name": "Test", "description": "x", "topic": "Test"}, expect=403)
        r = call("Mara gruendet Community", "POST", "/api/communities", token=tok_mara, expect=201, json={"name": "Test Community", "description": "Raum fuer Tests", "topic": "Test"})
        comm = r.json()["community"]
        comm_id = comm["id"]
        check("Gruender ist Owner und Mitglied", comm["is_owner"] is True and comm["joined_by_me"] is True)
        r = call("Community-Details", "GET", f"/api/communities/{comm_id}", token=tok_a)
        check("Community sichtbar", r.json()["community"]["name"] == "Test Community")
        call("Beitrag ohne Mitgliedschaft verboten", "POST", f"/api/communities/{comm_id}/posts", token=tok_a, json={"body": "Hallo"}, expect=403)
        r = call("A tritt bei", "POST", f"/api/communities/{comm_id}/join", token=tok_a)
        check("joined true", r.json()["community"]["joined_by_me"] is True)
        r = call("A verlaesst Community", "DELETE", f"/api/communities/{comm_id}/join", token=tok_a)
        check("joined false", r.json()["community"]["joined_by_me"] is False)
        call("Owner kann Community nicht verlassen", "DELETE", f"/api/communities/{comm_id}/join", token=tok_mara, expect=409)
        call("A tritt erneut bei", "POST", f"/api/communities/{comm_id}/join", token=tok_a)
        r = call("A schreibt Community-Beitrag", "POST", f"/api/communities/{comm_id}/posts", token=tok_a, expect=201, json={"body": "Hallo, ich freue mich auf Feedback!"})
        post_a = r.json()["post"]["id"]
        check("Beitrag ohne Warnung", r.json()["safety_warning"] is None)
        r = call("Scam-Beitrag in Community", "POST", f"/api/communities/{comm_id}/posts", token=tok_a, expect=201, json={"body": "Sendet bitte 50 Euro Vorkasse per PayPal, dann gibt es den Link."})
        post_scam = r.json()["post"]["id"]
        check("Warnung im Community-Beitrag", "Überweise kein Geld" in (r.json()["safety_warning"] or ""))
        r = call("Community-Beitraege lesen", "GET", f"/api/communities/{comm_id}/posts", token=tok_a)
        check("Beide Beitraege sichtbar", {post_a, post_scam}.issubset({p["id"] for p in r.json()["items"]}))
        call("A loescht eigenen Beitrag", "DELETE", f"/api/communities/{comm_id}/posts/{post_a}", token=tok_a)
        r = call("Musik: Radio-Shows", "GET", "/api/music/radio", token=tok_a)
        check("2 Seed-Radiosendungen", len(r.json()["items"]) == 2)
        r = call("Musik: Songs", "GET", "/api/music/songs", token=tok_a)
        check("3 Seed-Songs", len(r.json()["items"]) == 3)
        call("Unverifizierter Radio-Start abgelehnt", "POST", "/api/music/radio", token=tok_a, json={"title": "Testradio"}, expect=403)
        call("Mara kuendigt Radiosendung an", "POST", "/api/music/radio", token=tok_mara, expect=201, json={"title": "Testradio", "description": "Interface-Test"})
        call("Unverifizierter Song abgelehnt", "POST", "/api/music/songs", token=tok_a, json={"title": "Testsong", "artist": "Test"}, expect=403)
        call("Mara praesentiert Song", "POST", "/api/music/songs", token=tok_mara, expect=201, json={"title": "Testsong", "artist": "Mara Klang", "description": "Interface-Test"})

        # ==================================================================
        section("8. Meldewesen mit Beweissicherung")
        # ==================================================================
        r = make_report(tok_a, "video", 2, reason="spam", details="Testmeldung mit Beweis",
                        files={"evidence_file": ("beweis.png", PNG_BYTES, "image/png")}, label="Meldung Video 2 mit Beweismittel")
        report_evidence = r.json()["id"]
        check("Meldung angelegt, Schnappschuss gesichert", r.json()["status"] == "open")
        call("Doppelte Meldung -> 409", "POST", "/api/reports", token=tok_a,
             data={"target_type": "video", "target_id": "2", "reason": "spam", "details": "nochmal"}, expect=409)
        rep_profile_mara = make_report(tok_a, "profile", MARA_ID, reason="fake_profile", label="Meldung Profil Mara").json()["id"]
        rep_comment_lina = make_report(tok_a, "comment", lina_comment_on_jonas, reason="harassment", label="Meldung Kommentar Lina").json()["id"]
        rep_live = make_report(tok_a, "live", 1, reason="other", label="Meldung Live-Raum 1").json()["id"]
        rep_live_msg = make_report(tok_a, "live_message", live_msg_lina, reason="harassment", label="Meldung Live-Nachricht Lina").json()["id"]
        rep_dm = make_report(tok_lina, "message", dm_scam_msg, reason="scam", details="Geld gefordert", label="Meldung Scam-DM").json()["id"]
        r = make_report(tok_b, "message", dm_scam_msg, reason="scam", expect=404, label="Meldung fremder DM nicht moeglich")
        check("Code target_not_found", detail_code(r) == "target_not_found")
        r = make_report(tok_a, "community_post", post_scam, reason="scam", expect=400, label="Eigene Meldung abgelehnt")
        check("Code own_content", detail_code(r) == "own_content")
        rep_post_scam = make_report(tok_lina, "community_post", post_scam, reason="scam", label="Meldung Scam-Beitrag").json()["id"]
        rep_admin_profile = make_report(tok_a, "profile", ADMIN_ID, reason="other", details="Hierarchie-Test", label="Meldung Profil Admin (Hierarchietest)").json()["id"]
        make_report(tok_a, "video", 999999, expect=404, label="Meldung unbekanntes Ziel -> 404")
        r = make_report(tok_a, "video", 1, reason="unfug", expect=422, label="Ungueltiger Meldegrund -> 422")
        check("Code invalid_reason", detail_code(r) == "invalid_reason")
        call("Nicht-Staff darf Meldungen nicht sehen", "GET", "/api/moderation/reports", token=tok_a, expect=403)
        call("Meldungen ohne Anmeldung -> 401", "GET", "/api/moderation/reports", expect=401)

        # ==================================================================
        section("9. Sicherheitszentrale: Team, Massnahmen, Beweise, Protokoll")
        # ==================================================================
        r = call("Admin ernennt B zum Moderator", "PATCH", f"/api/admin/users/6/role", token=tok_admin, json={"role": "moderator", "reason": "Aufnahme ins Sicherheitsteam (Test)"})
        check("B ist Moderator und verifiziert", r.json()["user"]["role"] == "moderator" and r.json()["user"]["is_verified"] is True)
        call("Moderator darf keine Rollen aendern", "GET", "/api/admin/users", token=tok_b, expect=403)
        r = call("Staff sieht alle Meldungen", "GET", "/api/moderation/reports?status=all&limit=200", token=tok_b)
        reports = r.json()["items"]
        check("Meldungen vorhanden", len(reports) >= 10, str(len(reports)))
        auto_reports = {(x["target_type"], x["target_id"]): x for x in reports if x["source"] == "automatic"}
        check("Auto-Meldung fuer Scam-Kommentar", ("comment", comment_scam) in auto_reports)
        check("Auto-Meldung fuer Scam-DM", ("message", dm_scam_msg) in auto_reports)
        check("Auto-Meldung fuer Scam-Live-Chat", ("live_message", live_msg_scam) in auto_reports)
        check("Auto-Meldung fuer Scam-Community-Beitrag", ("community_post", post_scam) in auto_reports)
        auto_comment = auto_reports[("comment", comment_scam)]["id"]
        auto_dm = auto_reports[("message", dm_scam_msg)]["id"]
        r = call("Meldungsdetails mit Beweis", "GET", f"/api/moderation/reports/{report_evidence}", token=tok_b)
        detail_report = r.json()["report"]
        check("Schnappschuss enthaelt Video-Beschriftung", detail_report["snapshot"].get("caption") == "Hinter den Kulissen: So entsteht ein Gitarren-Riff in 60 Sekunden. Fragt mich alles!")
        check("Beweismittel verknuepft", len(detail_report["evidence"]) == 1)
        evidence_id = detail_report["evidence"][0]["id"]
        r = call("Staff oeffnet Beweismittel", "GET", f"/api/moderation/evidence/{evidence_id}", token=tok_b)
        check("Beweis ist das PNG", r.content == PNG_BYTES)
        call("Nicht-Staff oeffnet Beweismittel nicht", "GET", f"/api/moderation/evidence/{evidence_id}", token=tok_a, expect=403)
        # In Pruefung -> ablehnen
        call("Meldung auf 'in_review' setzen", "POST", f"/api/moderation/reports/{rep_comment_lina}/resolve", token=tok_b,
             json={"status": "in_review", "action": "none", "resolution": "Wird fachlich geprueft."})
        r = call("Meldung ablehnen (kein Verstoss)", "POST", f"/api/moderation/reports/{rep_comment_lina}/resolve", token=tok_b,
                 json={"status": "dismissed", "action": "none", "resolution": "Kein Verstoss erkennbar."})
        check("Status dismissed", r.json()["status"] == "dismissed")
        call("Bereits geschlossene Meldung -> 409", "POST", f"/api/moderation/reports/{rep_comment_lina}/resolve", token=tok_b,
             json={"status": "resolved", "action": "none", "resolution": "Nochmal."}, expect=409)
        call("Massnahme ohne Status resolved -> 422", "POST", f"/api/moderation/reports/{rep_live}/resolve", token=tok_b,
             json={"status": "in_review", "action": "warn", "resolution": "Test"}, expect=422)
        r = call("Moderator verwarnt A wegen Scam-Kommentar", "POST", f"/api/moderation/reports/{auto_comment}/resolve", token=tok_b,
                 json={"status": "resolved", "action": "warn", "resolution": "Verwarnung wegen Betrugsversuch im Kommentar."})
        check("Aktion warn", r.json()["action"] == "warn")
        r = call("A hat jetzt 1 Verwarnung", "GET", "/api/auth/me", token=tok_a)
        check("warning_count == 1", r.json()["user"]["warning_count"] == 1)
        r = call("Moderator darf Admin nicht sperren", "POST", f"/api/moderation/reports/{rep_admin_profile}/resolve", token=tok_b,
                 json={"status": "resolved", "action": "suspend_user", "resolution": "Test gegen Admin", "duration_days": 3}, expect=403)
        check("Code forbidden_target", detail_code(r) == "forbidden_target")
        r = call("Moderator darf nicht dauerhaft sperren", "POST", f"/api/moderation/reports/{rep_post_scam}/resolve", token=tok_b,
                 json={"status": "resolved", "action": "ban_user", "resolution": "Dauerhafte Sperre wegen Betrug."}, expect=403)
        check("Code admin_only", detail_code(r) == "admin_only")
        call("Admin entfernt Scam-Community-Beitrag", "POST", f"/api/moderation/reports/{rep_post_scam}/resolve", token=tok_admin,
             json={"status": "resolved", "action": "remove_content", "resolution": "Betrugsbeitrag entfernt."})
        r = call("Beitraege nach Entfernung", "GET", f"/api/communities/{comm_id}/posts", token=tok_a)
        check("Scam-Beitrag nicht mehr sichtbar", post_scam not in [p["id"] for p in r.json()["items"]])
        call("Admin entfernt Scam-DM", "POST", f"/api/moderation/reports/{rep_dm}/resolve", token=tok_admin,
             json={"status": "resolved", "action": "remove_content", "resolution": "Betrugsnachricht entfernt."})
        r = call("Chat nach Entfernung", "GET", f"/api/conversations/{conv_a}/messages", token=tok_lina)
        removed = [m for m in r.json()["items"] if m["id"] == dm_scam_msg]
        check("Entfernte Nachricht nur als Platzhalter", bool(removed) and removed[0]["is_removed"] is True and "entfernt" in removed[0]["body"] and removed[0]["safety_warning"] is None)
        r = call("Protokoll lesbar", "GET", "/api/moderation/actions", token=tok_b)
        check("Massnahmen protokolliert", len(r.json()["items"]) >= 4)
        call("Professionelle Meldung ohne Massnahme abschliessen", "POST", f"/api/moderation/reports/{rep_live}/resolve", token=tok_b,
             json={"status": "resolved", "action": "none", "resolution": "Raum wurde bereits beendet, kein weiterer Handlungsbedarf."})

        # ==================================================================
        section("10. Verifizierungspruefung & Freischaltung")
        # ==================================================================
        r = call("Staff sieht Pruefantraege", "GET", "/api/moderation/verification-requests?status=all", token=tok_b)
        ver_requests = r.json()["items"]
        lina_request = next((x for x in ver_requests if x["user_id"] == LINA_ID and x["status"] == "pending"), None)
        check("Linas Seed-Antrag vorhanden", lina_request is not None)
        lina_request_id = lina_request["id"] if lina_request else -1
        call("Staff oeffnet Pruefdokument von A", "GET", f"/api/moderation/verification-requests/{verif_a_id}/document", token=tok_b)
        call("Nicht-Staff oeffnet Pruefdokument nicht", "GET", f"/api/moderation/verification-requests/{verif_a_id}/document", token=tok_a, expect=403)
        call("Ablehnung ohne Begruendung -> 422", "POST", f"/api/moderation/verification-requests/{lina_request_id}/review", token=tok_b,
             json={"approve": False, "note": ""}, expect=422)
        r = call("Moderator lehnt Linas Antrag ab", "POST", f"/api/moderation/verification-requests/{lina_request_id}/review", token=tok_b,
                 json={"approve": False, "note": "Name auf dem Dokument nicht lesbar."})
        check("Antrag abgelehnt", r.json()["request"]["status"] == "rejected")
        r = call("Lina sieht Ablehnung und kann erneut einreichen", "GET", "/api/verification/me", token=tok_lina)
        check("Ablehnungsgrund sichtbar", r.json()["request"]["status"] == "rejected" and "nicht lesbar" in (r.json()["request"]["review_note"] or "") and r.json()["can_submit"] is True)
        r = call("Lina reicht korrigiert erneut ein", "POST", "/api/verification/requests", token=tok_lina, expect=201,
                 data={"full_name": "Lina Schubert", "document_type": "id_card", "document_number": "L01X00T47", "motivation": "Korrigierter Antrag."})
        lina_request2 = r.json()["request"]["id"]
        check("Neuer Antrag pending", r.json()["request"]["status"] == "pending")
        r = call("Moderator schaltet A frei", "POST", f"/api/moderation/verification-requests/{verif_a_id}/review", token=tok_b,
                 json={"approve": True, "note": "Pruefdaten stimmen mit dem Konto ueberein."})
        check("Antrag freigeschaltet", r.json()["request"]["status"] == "approved")
        call("Bereits entschiedener Antrag -> 409", "POST", f"/api/moderation/verification-requests/{verif_a_id}/review", token=tok_b,
             json={"approve": True, "note": "Nochmal."}, expect=409)
        r = call("A ist jetzt verifiziert", "GET", "/api/auth/me", token=tok_a)
        check("Rolle verified + Badge-Tooltip", r.json()["user"]["role"] == "verified" and r.json()["user"]["is_verified"] is True)
        r = call("Verifizierungsstatus A", "GET", "/api/verification/me", token=tok_a)
        check("is_verified true, kein neuer Antrag", r.json()["is_verified"] is True and r.json()["can_submit"] is False)
        r = call("A (jetzt verifiziert) startet eigenes Live", "POST", "/api/live", token=tok_a, expect=201, json={"title": "Jetzt verifiziert", "room_type": "solo"})
        live_a = r.json()["room"]["id"]
        check("Live-Start freigeschaltet", r.json()["room"]["status"] == "live")
        call("A beendet eigenes Live", "POST", f"/api/live/{live_a}/end", token=tok_a)

        # ==================================================================
        section("11. Befristete Sperre, Einspruch und Aufhebung")
        # ==================================================================
        r = call("Admin sperrt A befristet (2 Tage)", "POST", f"/api/moderation/reports/{auto_dm}/resolve", token=tok_admin,
                 json={"status": "resolved", "action": "suspend_user", "resolution": "Voruebergehende Sperre wegen Betrugsversuch in DM.", "duration_days": 2})
        check("Aktion suspend_user", r.json()["action"] == "suspend_user")
        r = call("A mit altem Token blockiert", "GET", "/api/auth/me", token=tok_a, expect=403)
        check("Code ACCOUNT_BLOCKED", detail_code(r) == "ACCOUNT_BLOCKED")
        r = login("Login A waehrend Sperre", "test.a@youlo.local", "TestPasswort!2026", expect=403)
        blocked = detail(r)
        check("Login liefert Appeal-Token + Status suspended", isinstance(blocked, dict) and blocked.get("status") == "suspended" and bool(blocked.get("appeal_token")))
        appeal_token = blocked["appeal_token"]
        call("Einspruch ohne Appeal-Token -> 401", "POST", "/api/appeals", json={"reason": "Bitte erneut pruefen, ich bin unschuldig."}, expect=401)
        r = call("A legt Einspruch ein", "POST", "/api/appeals", token=appeal_token, expect=201, json={"reason": "Bitte prueft den Fall erneut, ich habe niemanden betrogen."})
        appeal1 = r.json()["appeal"]["id"]
        check("Aktenzeichen erzeugt", r.json()["appeal"]["reference_code"].startswith("YL-"))
        call("Zweiter offener Einspruch -> 409", "POST", "/api/appeals", token=appeal_token, json={"reason": "Noch ein Einspruch mit langem Text."}, expect=409)
        r = call("A fragt Einspruchsstatus ab", "GET", "/api/appeals/me", token=appeal_token)
        check("Konto suspended, 1 Einspruch", r.json()["account_status"] == "suspended" and len(r.json()["appeals"]) == 1)
        r = call("Moderator sieht Einspruch", "GET", "/api/moderation/appeals?status=all", token=tok_b)
        check("Einspruch in Liste", any(a["id"] == appeal1 for a in r.json()["items"]))
        call("Moderator darf Einspruch nicht entscheiden", "POST", f"/api/moderation/appeals/{appeal1}/decide", token=tok_b,
             json={"accept": True, "note": "Ich hebe das mal auf."}, expect=403)
        r = call("Admin lehnt ersten Einspruch ab", "POST", f"/api/moderation/appeals/{appeal1}/decide", token=tok_admin,
                 json={"accept": False, "note": "Sperre bleibt bestehen, Betrugsversuch bestaetigt."})
        check("Einspruch abgelehnt", r.json()["appeal"]["status"] == "rejected")
        r = login("A meldet sich erneut an (immer noch gesperrt)", "test.a@youlo.local", "TestPasswort!2026", expect=403)
        appeal_token2 = detail(r)["appeal_token"]
        r = call("A legt zweiten Einspruch ein", "POST", "/api/appeals", token=appeal_token2, expect=201, json={"reason": "Neue Stellungnahme: Ich war selbst betroffen und bitte um Milde."})
        appeal2 = r.json()["appeal"]["id"]
        r = call("Admin nimmt zweiten Einspruch an", "POST", f"/api/moderation/appeals/{appeal2}/decide", token=tok_admin,
                 json={"accept": True, "note": "Sperre aufgehoben, Fall erneut geprueft."})
        check("Einspruch angenommen", r.json()["appeal"]["status"] == "accepted")
        r = login("A nach Aufhebung wieder anmeldbar", "test.a@youlo.local", "TestPasswort!2026")
        tok_a = r.json()["token"]
        check("Konto wieder aktiv", r.json()["user"]["status"] == "active")
        r = call("A alter Einspruch bleibt dokumentiert", "GET", "/api/appeals/me", token=appeal_token2)
        check("Beide Einsprueche sichtbar", len(r.json()["appeals"]) == 2 and r.json()["account_status"] == "active")

        # ==================================================================
        section("12. Dauerhafte Sperre (nur Admin) und Rollenschutz")
        # ==================================================================
        rep_c = make_report(tok_a, "profile", 7, reason="scam", details="Test fuer dauerhafte Sperre", label="Meldung Profil C").json()["id"]
        call("Moderator darf C nicht dauerhaft sperren", "POST", f"/api/moderation/reports/{rep_c}/resolve", token=tok_b,
             json={"status": "resolved", "action": "ban_user", "resolution": "Dauerhafte Sperre wegen Betrugs."}, expect=403)
        r = call("Admin sperrt C dauerhaft", "POST", f"/api/moderation/reports/{rep_c}/resolve", token=tok_admin,
                 json={"status": "resolved", "action": "ban_user", "resolution": "Dauerhafte Sperre wegen wiederholten Betrugsversuchen."})
        check("Aktion ban_user", r.json()["action"] == "ban_user")
        r = login("Login C gesperrt", "test.c@youlo.local", "TestPasswort!2026", expect=403)
        check("Status banned", detail(r).get("status") == "banned")
        c_appeal_token = detail(r)["appeal_token"]
        r = call("C legt Einspruch ein", "POST", "/api/appeals", token=c_appeal_token, expect=201, json={"reason": "Ich bitte um eine zweite Pruefung meines Falles."})
        c_appeal = r.json()["appeal"]["id"]
        call("Admin lehnt C's Einspruch ab", "POST", f"/api/moderation/appeals/{c_appeal}/decide", token=tok_admin,
             json={"accept": False, "note": "Dauerhafte Sperre wird bestaetigt."})
        r = login("C bleibt gesperrt", "test.c@youlo.local", "TestPasswort!2026", expect=403)
        check("Weiterhin banned", detail(r).get("status") == "banned")
        r = call("Admin sucht Nutzer", "GET", "/api/admin/users?query=test.b", token=tok_admin)
        check("Suche findet Moderator B", any(u["email"] == "test.b@youlo.local" and u["role"] == "moderator" for u in r.json()["items"]))
        call("Admin kann eigene Rolle nicht aendern", "PATCH", f"/api/admin/users/{ADMIN_ID}/role", token=tok_admin,
             json={"role": "verified", "reason": "Test"}, expect=400)
        r = call("Admin setzt C auf verified (Rollenwechsel trotz Sperre)", "PATCH", "/api/admin/users/7/role", token=tok_admin,
                 json={"role": "verified", "reason": "Rollenwechsel-Test."})
        check("Rolle C geaendert", r.json()["user"]["role"] == "verified")
        r = call("Rollen-Nichtaenderung -> 409", "PATCH", "/api/admin/users/7/role", token=tok_admin,
                 json={"role": "verified", "reason": "Nochmal."}, expect=409)
        call("Admin setzt C zurueck auf unverified", "PATCH", "/api/admin/users/7/role", token=tok_admin,
             json={"role": "unverified", "reason": "Test abgeschlossen."})

        # ==================================================================
        section("13. Abschluss: Beweisablage nicht oeffentlich, Protokoll komplett")
        # ==================================================================
        r = call("Oeffentliche Uploads enthalten keine Beweise", "GET", "/uploads/private/evidence/", expect=404)
        r = call("Abschluss-Protokoll", "GET", "/api/moderation/actions?limit=200", token=tok_admin)
        actions = {a["action"] for a in r.json()["items"]}
        for needed in ("warn", "remove_content", "suspend_user", "ban_user", "verification_approved", "appeal_accepted", "role_changed", "live_user_banned"):
            check(f"Protokoll enthaelt '{needed}'", needed in actions)

    print("\n" + "=" * 78)
    if failures:
        print(f"FEHLGESCHLAGEN: {len(failures)} von {passed + len(failures)} Pruefungen")
        for f in failures:
            print("  -", f)
        return 1
    print(f"ALLE {passed} PRUEFUNGEN BESTANDEN – alle getesteten Endpunkte laufen fehlerfrei.")
    return 0


if __name__ == "__main__":
    try:
        code = run()
    finally:
        client_close = getattr(locals().get("client"), "close", None)
        shutil.rmtree(TMP_DATA, ignore_errors=True)
    raise SystemExit(code)
