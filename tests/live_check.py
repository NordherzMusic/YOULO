"""Prueft den laufenden YOULO-Server ueber echtes HTTP (Standardbibliothek).

Start:  .venv\\Scripts\\python.exe tests\\live_check.py [basis_url]
Standard: http://127.0.0.1:8800
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8800").rstrip("/")
passed = 0
failed: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    global passed
    if condition:
        passed += 1
        print(f"  [OK]   {label}")
    else:
        failed.append(label + (f": {detail}" if detail else ""))
        print(f"  [FAIL] {label}" + (f" -> {detail}" if detail else ""))


def req(method: str, path: str, token: str | None = None, body: dict | None = None, raw: bool = False):
    url = BASE + path
    data = None
    headers = {"Accept": "*/*"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = response.read()
            status = response.status
            resp_headers = dict(response.headers.items())
    except urllib.error.HTTPError as error:
        payload = error.read()
        status = error.code
        resp_headers = dict(error.headers.items())
    if raw:
        return status, payload, resp_headers
    try:
        return status, json.loads(payload.decode("utf-8")), resp_headers
    except Exception:
        return status, payload.decode("utf-8", errors="replace"), resp_headers


def main() -> int:
    print(f"Live-Pruefung gegen {BASE}")
    status, payload, headers = req("GET", "/api/health")
    check("GET /api/health -> 200", status == 200 and payload.get("status") == "ok", str(status))
    status, payload, headers = req("GET", "/")
    check("GET / -> 200 mit PWA-Skripten", status == 200 and "js/core.js" in payload and "js/actions.js" in payload, str(status))
    check("CSP-Header vorhanden", "default-src 'self'" in {k.lower(): v for k, v in headers.items()}.get("content-security-policy", ""))
    for path in ("/manifest.webmanifest", "/sw.js", "/static/styles.css", "/static/js/core.js",
                 "/static/js/social.js", "/static/js/chat-live.js", "/static/js/community.js",
                 "/static/js/staff.js", "/static/js/actions.js", "/static/icons/icon-192.png",
                 "/uploads/avatars/mara.png", "/uploads/videos/seed-mara-1.mp4"):
        status, payload, _ = req("GET", path, raw=True)
        check(f"GET {path} -> 200", status == 200, str(status))
    status, payload, _ = req("GET", "/api/videos")
    check("Feed ohne Anmeldung -> 401", status == 401, str(status))
    status, payload, _ = req("GET", "/api/meta")
    check("GET /api/meta -> 4 Rollen", status == 200 and len(payload.get("roles", [])) == 4, str(status))
    status, payload, _ = req("POST", "/api/auth/login", body={"email": "admin@youlo.local", "password": "YouloAdmin!2026"})
    check("Admin-Login -> 200 + JWT", status == 200 and bool(payload.get("token")), str(status))
    token = payload.get("token") if status == 200 else None
    if not token:
        print("Ohne Token koennen die weiteren Pruefungen nicht laufen.")
        return 1
    status, payload, _ = req("GET", "/api/videos?tab=foryou", token=token)
    check("Feed 'Fuer dich' -> 3 Beispielvideos", status == 200 and len(payload.get("items", [])) == 3, f"{status}, {len(payload.get('items', [])) if isinstance(payload, dict) else '?'}")
    status, payload, _ = req("GET", "/api/videos?tab=chronological", token=token)
    check("Feed chronologisch -> 3 Beispielvideos", status == 200 and len(payload.get("items", [])) == 3, str(status))
    status, payload, _ = req("GET", "/api/communities", token=token)
    check("Communitys -> 3", status == 200 and len(payload.get("items", [])) == 3, str(status))
    status, payload, _ = req("GET", "/api/live", token=token)
    check("Live-Lobby -> 1 live + 1 geplant", status == 200 and len(payload.get("live", [])) == 1 and len(payload.get("scheduled", [])) == 1, str(status))
    status, payload, _ = req("GET", "/api/music/radio", token=token)
    check("Radio-Shows -> 2", status == 200 and len(payload.get("items", [])) == 2, str(status))
    status, payload, _ = req("GET", "/api/music/songs", token=token)
    check("Songs -> 3", status == 200 and len(payload.get("items", [])) == 3, str(status))
    status, payload, _ = req("GET", "/api/moderation/verification-requests?status=pending", token=token)
    check("Sicherheitszentrale -> 1 offener Pruefantrag", status == 200 and len(payload.get("items", [])) == 1, str(status))
    status, payload, _ = req("GET", "/api/moderation/reports?status=all", token=token)
    check("Sicherheitszentrale -> Meldungen abrufbar", status == 200 and payload.get("items") == [], str(status))
    status, payload, _ = req("GET", "/api/admin/users", token=token)
    check("Admin -> 4 Demo-Konten", status == 200 and len(payload.get("items", [])) == 4, str(status))
    status, payload, _ = req("GET", "/api/contacts/requests", token=token)
    check("Kontaktanfragen abrufbar", status == 200 and "incoming" in payload, str(status))
    print()
    if failed:
        print(f"FEHLGESCHLAGEN: {len(failed)} von {passed + len(failed)}")
        for item in failed:
            print(" -", item)
        return 1
    print(f"LIVE-PRUEFUNG BESTANDEN: {passed} Pruefungen gegen {BASE} fehlerfrei.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
