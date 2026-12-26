# YOULO – Phase 1 (Geschlossene Beta ab 18 Jahren)

**Echte Menschen. Echte Community. Sicherheit von Anfang an.**

YOULO ist eine sichere Social-Media-Plattform als installierbare PWA (Progressive Web App):
Kurzvideos im 9:16-Format, Livestream-Lobby und Live-Räume mit Chat, Communitys, Musik-Schnittstelle,
kostenlose Verifizierung, Anti-Scam-Schutz, Sicherheitszentrale mit Einspruchsverfahren.

Verbindliches Konzept: [PFLICHTENHEFT_YOULO.md](PFLICHTENHEFT_YOULO.md)

## Schnellstart

- Doppelklick auf `Start_YOULO.bat` (Projektordner oder Desktop).
- Server: <http://127.0.0.1:8800>
- Der Start legt beim ersten Lauf die SQLite-Datenbank `data/youlo.db` und die Demo-Daten an.
- Der Server läuft bereits im Hintergrund; ein zweiter Start auf Port 8800 ist nicht nötig.

### Zugänge der lokalen Beta

| Rolle | E-Mail | Passwort | Hinweis |
|---|---|---|---|
| Hauptadministration (persönlich) | `nordherzmusic@gmail.com` | `NordherzYoulo!2026` | Cloud-Start legt dieses Konto automatisch an |
| Hauptadministration (Demo) | `admin@youlo.local` | `YouloAdmin!2026` | Sicherheitszentrale, Rollen, Einsprüche |
| Verifiziertes Mitglied | `mara@youlo.local` | `YouloDemo!2026` | Erweiterter Sicherheitsmodus aktiv |
| Verifiziertes Mitglied | `jonas@youlo.local` | `YouloDemo!2026` | Host des Beispiel-Livestreams |
| Unverifiziertes Mitglied | `lina@youlo.local` | `YouloDemo!2026` | Offener Prüfantrag vorhanden |

> Diese Zugänge sind nur für die lokale Demo. Vor jedem Hosten außerhalb von `127.0.0.1` zuerst
> `YOULO_ADMIN_PASSWORD`, `YOULO_DEMO_PASSWORD` und `YOULO_SECRET_KEY` setzen und die Demo-Datenbank löschen.

## Technik

- **Backend:** Python, FastAPI, Uvicorn, SQLite (WAL), REST-API unter `/api`
- **Frontend:** Vanilla JavaScript (6 kleine Skripte), responsives CSS, PWA mit Manifest und Service Worker
- **Sicherheit:** Scrypt-Passwörter, HS256-JWT (HttpOnly-Cookie + Bearer), CSP, CSRF-Origin-Prüfung,
  Rollen/Hierarchie, Upload-Prüfung per Magic Bytes/Pillow, private Beweisablage, Protokoll aller Moderationsentscheidungen
- **Daten:** `data/youlo.db`, öffentliche Uploads unter `data/uploads/public`, private Dateien unter `data/uploads/private`

## Projektstruktur

```
YOULO/
├─ PFLICHTENHEFT_YOULO.md     Verbindliches Pflichtenheft, Architektur, DSGVO/DSA-Checkliste
├─ Start_YOULO.bat            Start auf Port 8800 (liegt auch auf dem Desktop)
├─ run.py                     Uvicorn-Start
├─ requirements.txt           Laufzeit-Abhängigkeiten
├─ requirements-dev.txt       Zusätzlich imageio-ffmpeg, httpx2 (nur für Medien/Tests)
├─ backend/
│  ├─ config.py               Pfade, Limits, Demo-Zugänge
│  ├─ database.py             SQLite-Schema & Transaktionen
│  ├─ security.py             Scrypt, JWT, Rollen, Ratenlimits, Scam-Erkennung
│  ├─ uploads.py              Upload-Validierung (Größe, Typ, Magic Bytes, Pillow)
│  ├─ seed.py                 Demo-Daten (Admin, Mitglieder, 3 Communitys, 3 Videos …)
│  └─ main.py                 REST-API, PWA-Auslieferung, Sicherheitsheader
├─ static/
│  ├─ index.html, styles.css, js/*.js, icons/, manifest.webmanifest, sw.js
├─ seed_assets/               Erzeugte Avatare & 9:16-Beispielvideos
├─ scripts/make_seed_media.py Erzeugt Seed-Medien neu (Pillow + imageio-ffmpeg)
├─ tests/smoke_test.py        Vollständiger API-Smoke-Test (352 Prüfungen)
└─ data/                      Laufzeitdaten (nicht für Git)
```

## Tests

```powershell
.\.venv\Scripts\python.exe tests\smoke_test.py
```

Der Test nutzt einen getrennten temporären Datenordner und lässt `data/youlo.db` unverändert.
Er prüft alle REST-Endpunkte inklusive Rollen, Anti-Scam-Limits, Einspruchsverfahren und Protokoll.

## Wichtige Umgebungsvariablen

| Variable | Standard | Bedeutung |
|---|---|---|
| `YOULO_HOST` | `0.0.0.0` | Bind-Adresse |
| `PORT` / `YOULO_PORT` | `8800` | Port (Cloud-Vorgabe `PORT` hat Vorrang) |
| `YOULO_SECRET_KEY` | Datei `data/secret.key` | JWT-Secret (mind. 32 zufällige Zeichen, in der Cloud setzen) |
| `YOULO_DATA_DIR` | `./data` (Cloud mit `/data`: `/data`) | Datenordner für SQLite und Uploads |
| `YOULO_OWNER_EMAIL` / `YOULO_OWNER_PASSWORD` | `nordherzmusic@gmail.com` / `NordherzYoulo!2026` | Persönlicher Hauptadmin (Cloud-Start) |
| `YOULO_ADMIN_EMAIL` / `YOULO_ADMIN_PASSWORD` | siehe Tabelle | Start-Admin (nur beim ersten Seed) |
| `YOULO_DEMO_PASSWORD` | `YouloDemo!2026` | Passwort der Demo-Mitglieder |
| `YOULO_COOKIE_SECURE` | Cloud: `1`, lokal: `0` | Cookies nur über HTTPS |
| `YOULO_ALLOWED_ORIGINS` | leer | Zusätzliche erlaubte CORS-Ursprünge (kommagetrennt) |

## Cloud-Deployment (Railway / Render)

- `Procfile` (`web: python run.py`), `railway.json`, `Dockerfile` und `requirements.txt` sind enthalten.
- Beim ersten Start werden Datenbank, 3 Communitys, Beispielvideos, Logo/Assets, Demo-Zugänge und das Hauptadmin-Konto `nordherzmusic@gmail.com` automatisch angelegt.
- Für dauerhafte Daten in Railway ein Volume anlegen und unter `/data` einhängen (wird automatisch genutzt), sonst werden die Daten bei jedem Deploy neu angelegt.
- Empfohlene Variablen: `YOULO_SECRET_KEY` (lang und zufällig), `YOULO_OWNER_PASSWORD`, `YOULO_ADMIN_PASSWORD`, `YOULO_DEMO_PASSWORD`, `YOULO_DATA_DIR=/data`.

## Phase 1 – bewusst noch nicht enthalten

- Videoübertragung für Livestreams (Lobby, Räume, Chat und Moderation sind fertig; Streams folgen in Phase 2)
- Audio-Wiedergabe für Radio und Songs (Schnittstelle und Datenmodell vorbereitet)
- E-Mail-Verifizierung, Passwort-Zurücksetzen, Konto-Export/Löschung per Self-Service, Push-Benachrichtigungen
- Persönliche Blockierlisten, externe Identitätsprüfung, bezahlte Funktionen (es gibt keine)

Details und Produktivstart-Checklisten stehen im Pflichtenheft.
