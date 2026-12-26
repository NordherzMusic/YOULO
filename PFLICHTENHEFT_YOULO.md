# Pflichtenheft & Architektur – YOULO

| Feld | Inhalt |
|---|---|
| Produkt | YOULO – Echte Menschen. Echte Community. Sicherheit von Anfang an. |
| Phase | Phase 1 – Geschlossene Beta ab 18 Jahren |
| Version | 1.0 (verbindlich für Phase 1) |
| Stand | 26.12.2026 |
| Projektordner | `C:\pinokio\api\YOULO` |
| Technik | Python 3.10, FastAPI, SQLite (WAL), Vanilla-JS-PWA, lokale Dateiablage |

## 1. Ziel, Geltungsbereich und Grundsätze

### 1.1 Ziel

YOULO ist eine sichere Social-Media-Plattform für echte Menschen. Phase 1 ist eine geschlossene Beta ab 18 Jahren mit Kurzvideos, Livestream-Lobby und Live-Räumen, Communitys, kostenloser Identitätsprüfung, wirksamem Schutz vor Love-Scamming und Betrug sowie einer transparenten, menschlich geführten Sicherheitszentrale.

### 1.2 Verbindliche Grundsätze (Muss)

1. **Echtheitszeichen sind kostenlos und nicht käuflich.** Es gibt keine Funktion, mit der man ein Echtheitszeichen kaufen, beschleunigen oder erzwingen kann.
2. **Das Echtheitszeichen bedeutet:** „Bestätigt die geprüfte Identität – nicht käuflich, keine Garantie für ehrliches Verhalten“. Dieser Text ist im Tooltip und in den Prüfansichten verbindlich.
3. **Klarname, Geburtsdatum, E-Mail und Prüfdaten sind niemals öffentlich.** Öffentlich sichtbar sind nur Künstlername, Profilbild, Rolle, Echtheitszeichen und Inhalte.
4. **Menschliche Entscheidung:** Verifizierungen, Sperren, Inhaltsentfernungen und Einsprüche werden von Menschen entschieden und mit Begründung protokolliert.
5. **Opferschutz vor Abschreckung:** Verdächtige Zahlungsaufforderungen werden sofort mit einem Sicherheitshinweis markiert und der Sicherheitszentrale gemeldet, ohne den Chat zu blockieren.
6. **Keine dunklen Muster, keine Werbung, kein Tracking.** Phase 1 enthält keine Werbung, keine Analyse- oder Marketing-Cookies und keine externen Schrift- oder Skript-Dienste.
7. **Kleine Creator sichtbar machen:** Der Feed bietet neben „Für dich“ immer eine chronologische Ansicht; „Für dich“ bevorzugt kleine Creator.
8. **Mindestalter 18 Jahre:** Die Registrierung ist nur mit bestätigtem Alter ab 18 Jahren möglich.

### 1.3 Abgrenzung Phase 1

Enthalten: Konten, Login, Profil, kostenlose Verifizierung, Kurzvideos, Feed, Likes, Kommentare, Teilen, Kontaktanfragen, Direktchats, Livestream-Lobby, Live-Räume mit Chat und Moderation, Communitys, Musik-Schnittstelle, Meldewesen mit Beweissicherung, Sicherheitszentrale, Einspruchsverfahren, Rollenverwaltung, PWA-Grundfunktion.

Nicht in Phase 1 (Phase 2): tatsächliche Videoübertragung für Livestreams, Audio-Wiedergabe für Radio und Songs, E-Mail-Bestätigung und Passwort-Zurücksetzen, Konto-Export und Selbstlöschung, Push-Benachrichtigungen, externe Identitätsdienste, persönliche Blockierlisten, Mehrsprachigkeit.

## 2. Funktionskatalog Phase 1

Legende: **Muss** = für Phase 1 verbindlich; **Ist** = in dieser Version umgesetzt.

| Nr. | Funktion | Anforderung | Status |
|---|---|---|---|
| F-01 | Registrierung ab 18 | E-Mail, Passwort (mind. 10 Zeichen, Buchstabe + Zahl), öffentlicher Künstlername (2–30 Zeichen, eindeutig), privater Klarname, privates Geburtsdatum, Bestätigung 18+, Zustimmung zu Bedingungen/Datenschutz. Unter 18 wird mit Code `underage` abgelehnt. | Muss / Ist |
| F-02 | Login & Sitzung | E-Mail + Passwort; JWT (HS256) 12 Stunden gültig; HttpOnly-Cookie `youlo_token` (SameSite=Lax) und optionaler Bearer-Header; Logout löscht Cookie. | Muss / Ist |
| F-03 | Geschützte Konten | Gesperrte Konten erhalten beim Login oder mit alten Tokens HTTP 403 `ACCOUNT_BLOCKED` samt 30-Minuten-Einspruchs-Token; kein Zugriff auf Inhalte oder Schreibfunktionen. | Muss / Ist |
| F-04 | Profil | Öffentliches Profil mit Künstlername, Avatar, Rolle, Echtheitszeichen inkl. Tooltip, Mitglied-seit, Videos, erhaltenen Likes. Eigene Einstellungen: Avatar, Künstlername, erweiterter Sicherheitsmodus, Abmelden. | Muss / Ist |
| F-05 | Kostenlose Verifizierung | Antrag mit Prüfname (muss Klarname entsprechen), Ausweisart (Personalausweis, Reisepass, Aufenthaltstitel), Ausweisnummer, optionalem Lichtbild/Scan (JPG/PNG/WebP, max. 8 MB) und optionaler Begründung. Speicherung der Ausweisnummer nur als letzte 4 Zeichen + HMAC-Prüfsumme. Ein offener Antrag pro Konto. | Muss / Ist |
| F-06 | Prüfung durch Sicherheitsteam | Personal sieht Prüfdaten, Kontoabgleich und optionales Dokument (Aufruf wird protokolliert), schaltet frei oder lehnt mit Begründung ab. Freischaltung setzt Rolle `verified` und `verified_at`; Ablehnung erlaubt erneuten Antrag. | Muss / Ist |
| F-07 | Kurzvideo-Feed | Vertikale 9:16-Karten mit Video, Autor, Echtheitszeichen, Bildunterschrift, Likes, Kommentaren, Shares. Tabs „Für dich“ und „Chronologisch“; „Für dich“ = Aktualität + Interaktion + Bonus für Creator mit weniger als 3 aktiven Videos + Vielfalt (max. 2 Beiträge desselben Creators hintereinander). | Muss / Ist |
| F-08 | Video-Upload | MP4, M4V, MOV oder WebM, max. 80 MB, Endung + Magic Bytes geprüft, Bildunterschrift max. 300 Zeichen. Tageslimit: 5 für unverifizierte, 20 für verifizierte Konten pro 24 Stunden. | Muss / Ist |
| F-09 | Interaktionen | Like an/aus, Kommentar (max. 1000 Zeichen), Teilen (Zähler + Link `/#/video/{id}`), Löschen eigener Inhalte; Sicherheitsteam kann Kommentare und Videos entfernen. | Muss / Ist |
| F-10 | Kontaktanfragen | Nur nach Annahme entsteht ein Chat. Unverifiziert: max. 3 Anfragen pro 24 Stunden, max. 5 offen. Verifiziert: max. 20 pro 24 Stunden, max. 50 offen. Doppelte oder bereits verbundene Anfragen werden abgelehnt. | Muss / Ist |
| F-11 | Direktnachrichten | Text (max. 2000 Zeichen) und Bilder (JPG/PNG/WebP, max. 8 MB). **Bilder in neuen Chats sind blockiert**, bis die Gegenseite mindestens eine Nachricht geschrieben hat. Bilder liegen privat und sind nur für Beteiligte und Sicherheitsteam abrufbar. | Muss / Ist |
| F-12 | Erweiterter Sicherheitsmodus | Freiwillig pro Konto. Nimmt nur Kontaktanfragen verifizierter Mitglieder an; blockiert Links unverifizierter Konten in Kommentaren unter eigenen Videos und in Chats; erlaubt Bilder in Chats nur verifizierten Absendern nach einer Antwort der Gegenseite. | Muss / Ist |
| F-13 | Scam-Erkennung | Automatische Prüfung von Kommentaren, Direktnachrichten, Live-Chat und Community-Beiträgen auf Geldtransfer, Gutscheine, Krypto und Zahlungsdienste. Bei Verdacht: Sicherheitshinweis für Absender und Empfänger/Leser, Markierung und automatische Meldung mit hoher Priorität an die Sicherheitszentrale. | Muss / Ist |
| F-14 | Livestream-Lobby | Übersicht aktiver und geplanter Einzel-Lives und Co-Host-Räume. Eigene Livestreams und Co-Host-Rollen nur für verifizierte Mitglieder. Planung mit zukünftigem Zeitpunkt; Host kann geplanten Raum starten, absagen oder beenden. | Muss / Ist |
| F-15 | Live-Raum & Live-Chat | Bühne mit Status (live/geplant/beendet), Host, Co-Host, Beschreibung, Chat (max. 500 Zeichen) mit Polling alle 6 Sekunden. In Phase 1 sind Raumstruktur und Chat aktiv; die Videoübertragung folgt in Phase 2. | Muss / Ist |
| F-16 | Live-Moderation | Host, Co-Host und Sicherheitsteam können Nachrichten löschen, Mitglieder mit Begründung aus dem Raum verweisen (Chat-Sperre) und Räume beenden. Hosts können keine Staff-Konten verweisen. | Muss / Ist |
| F-17 | Communitys | Themenräume mit Name, Beschreibung, Thema, Mitgliedern und Beiträgen. Gründung durch verifizierte Mitglieder (Gründer wird Owner), Beitritt/Veraustritt für alle, Beiträge nur für Mitglieder. Drei Beispiel-Communitys: Musik & unabhängige Künstler, Aufklärung & Sicherheit, Unterhaltung & Kreativität. | Muss / Ist |
| F-18 | Musik-Schnittstelle | Vorbereitete API und Oberfläche für Live-Radio (geplante Sendungen) und Songpräsentationen (Titel, Künstler*in, Beschreibung). Ankündigen/Einreichen nur für verifizierte Mitglieder; Wiedergabe und Streams folgen in Phase 2. | Muss / Ist |
| F-19 | Meldewesen | Melde-Button bei Video, Kommentar, Profil, Livestream, Live-Nachricht, Direktnachricht und Community-Beitrag. Gründe: Betrug/Love-Scamming, Fake-Profil, Belästigung, Hassrede, sexuelle Inhalte, Gewalt, Spam, Sonstiges. Automatischer Beweisschnappschuss + optionales Beweismittel (Bild/Video, max. 15 MB). Keine doppelte offene Meldung desselben Nutzers. Eigene Inhalte können nicht gemeldet werden. | Muss / Ist |
| F-20 | Sicherheitszentrale | Geschützte Oberfläche für Moderator/Sicherheitsteam und Hauptadministration: Meldungen filterbar nach Status, Detailansicht mit Schnappschuss, Beweisen, Kontoinfos und Vorgeschichte, Entscheidung mit Pflichtbegründung. Maßnahmen: Verwarnung, Inhalt entfernen, befristete Sperre 1–30 Tage, dauerhafte Sperre (nur Admin), Meldung abschließen. | Muss / Ist |
| F-21 | Einspruchsverfahren | Gesperrte Konten können mit dem Einspruchs-Token aus dem Login Stellungnahme einreichen (10–2000 Zeichen), Aktenzeichen `YL-XXXXXXXX` erhalten und den Status abfragen. Pro Konto maximal ein offener Einspruch. Nur die Hauptadministration nimmt an oder lehnt mit Begründung ab. | Muss / Ist |
| F-22 | Rollenverwaltung | Nur Hauptadministration: Nutzer suchen, Rolle zuweisen/entziehen (unverifiziert, verifiziert, Moderator/Sicherheitsteam, Hauptadministration) mit Begründung. Eigene Rolle nicht änderbar; letzter aktiver Admin nicht herabstufbar. | Muss / Ist |
| F-23 | Protokoll | Jede Verwarnung, Inhaltsentfernung, Sperre, Verifizierungsentscheidung, Rollenänderung, Einsicht in Prüfdokumente, Live-Verweisung und Einspruchsentscheidung wird mit Akteur, Ziel, Begründung und Zeitpunkt gespeichert und ist für Staff einsehbar. | Muss / Ist |
| F-24 | PWA | Manifest, Icons 192/512, Service Worker mit App-Hülle (ohne API- oder Upload-Caching), installierbar auf Smartphone/Desktop, offline nur statische Hülle. | Muss / Ist |
| F-25 | Design | Offizielles Marken-Design: Dunkelviolett `#0E081C`/`#150D29`, Violett-Lila `#9D50FF`/`#B565FF` und Mint-Türkis `#1DE9B6`/`#00E5B0` für Buttons, Akzente und das kostenlose Echtheitszeichen; Logo (Y-O-Emblem, Stern-Funken, Claim „Deine Bühne. Deine Welt. Sei du selbst.“) in Navigation, Login/Registrierung, Favicon und PWA-Icon; Kartenlayout, klare Typografie, voll responsiv (Sidebar ab 900 px, mobile Top-Leiste + Bottom-Navigation darunter). | Muss / Ist |

## 3. Rollen- und Berechtigungssystem

### 3.1 Rollen

| Technischer Wert | Bezeichnung | Bedeutung |
|---|---|---|
| `unverified` | Unverifiziertes Mitglied | Standard nach Registrierung. Basisrechte mit bewusst begrenzten Kontakt- und Upload-Rechten. |
| `verified` | Verifiziertes Mitglied | Kostenlose Identitätsprüfung erfolgreich. Darf Livestreams starten, Communitys gründen, Musik einreichen; höhere Limits; Echtheitszeichen. |
| `moderator` | Moderator / Sicherheitsteam | Geprüfte, verifizierte Vertrauensrolle. Prüft Verifizierungen und Meldungen, moderiert Inhalte und Live-Räume, spricht Verwarnungen und befristete Sperren aus. |
| `admin` | Hauptadministration | Vollzugriff inklusive Rollenverwaltung, dauerhafter Sperren und Entscheidung über Einsprüche. |

`is_verified = true` gilt für `verified`, `moderator` und `admin`. `is_staff = true` gilt für `moderator` und `admin`. Die öffentliche Anzeige erfolgt über `role_label` und das Echtheitszeichen; `moderator`/`admin` werden zusätzlich als Sicherheitsteam-Kennzeichnung angezeigt.

### 3.2 Berechtigungsmatrix

Legende: ✓ = erlaubt, – = nicht erlaubt, ✓* = mit Einschränkung.

| Funktion | Unverifiziert | Verifiziert | Moderator / Sicherheitsteam | Hauptadministration |
|---|---|---|---|---|
| Feed ansehen, liken, kommentieren, teilen, melden | ✓ | ✓ | ✓ | ✓ |
| Eigenes Kurzvideo hochladen | ✓* max. 5/24 h | ✓* max. 20/24 h | ✓* max. 20/24 h | ✓* max. 20/24 h |
| Community beitreten, Beiträge schreiben | ✓ | ✓ | ✓ | ✓ |
| Community gründen | – | ✓ | ✓ | ✓ |
| Livestream ansehen, Live-Chat schreiben | ✓ | ✓ | ✓ | ✓ |
| Eigenen Livestream starten / Co-Host sein | – | ✓ | ✓ | ✓ |
| Kontaktanfrage senden | ✓* 3/24 h, 5 offen | ✓* 20/24 h, 50 offen | ✓* 20/24 h, 50 offen | ✓* 20/24 h, 50 offen |
| Kontaktanfrage an Konto mit erweitertem Modus | – | ✓ | ✓ | ✓ |
| Textnachricht nach angenommener Anfrage | ✓ | ✓ | ✓ | ✓ |
| Bild im Chat | ✓* erst nach Antwort der Gegenseite; bei erweitertem Modus der Gegenseite nur verifiziert | ✓* wie links | ✓* wie links | ✓* wie links |
| Radio/Song einreichen | – | ✓ | ✓ | ✓ |
| Kostenlose Verifizierung beantragen | ✓ | – (bereits verifiziert) | – | – |
| Erweiterten Sicherheitsmodus aktivieren | ✓ | ✓ | ✓ | ✓ |
| Einspruch gegen eigene Sperre | ✓ | ✓ | ✓ | ✓ |
| Meldungen einsehen / bearbeiten | – | – | ✓ | ✓ |
| Verifizierungsanträge prüfen / freischalten | – | – | ✓ | ✓ |
| Verwarnung, Inhalt entfernen, Sperre 1–30 Tage | – | – | ✓* nur gegen `unverified`/`verified` | ✓* nicht gegen sich selbst oder andere Admins |
| Dauerhafte Sperre | – | – | – | ✓* nicht gegen sich selbst oder andere Admins |
| Live-Raum moderieren (Nachricht löschen, Verweis, Ende) | – | ✓* nur eigenen/co-hosteten Raum | ✓ | ✓ |
| Einsprüche einsehen | – | – | ✓ | ✓ |
| Über Einsprüche entscheiden | – | – | – | ✓ |
| Rollen ändern | – | – | – | ✓* nicht eigene Rolle, letzter Admin geschützt |

### 3.3 Schutzregeln (Muss)

- Kein Staff-Mitglied kann gegen sich selbst handeln.
- Moderatoren können nur `unverified` und `verified` moderieren; Admin-Konten sind geschützt.
- Die Hauptadministration kann Moderatoren und normale Konten moderieren, aber keine anderen Admins und nicht sich selbst.
- Ein Host oder Co-Host ohne Staff-Rolle kann nur `unverified` oder `verified` aus seinem Raum verweisen, niemals Staff.
- Dauerhafte Sperren und Einspruchsentscheidungen sind ausschließlich der Hauptadministration vorbehalten.
- Der letzte aktive Admin kann nicht herabgestuft werden; die eigene Rolle kann niemand ändern.
- Jede Maßnahme mit Zielkonto erfordert eine Begründung (mind. 3 Zeichen, bei Ablehnungen mind. 5 Zeichen).

## 4. Systemarchitektur

### 4.1 Überblick

```
┌──────────────────────────── Browser / Smartphone ───────────────────────────┐
│  PWA (Vanilla JS, 6 Skripte)   index.html · styles.css · manifest · sw.js   │
│  Ansichten: Auth · Feed · Live · Communitys · Nachrichten · Profil · Staff  │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ HTTPS lokal: HTTP 127.0.0.1:8800
                                │ Same-Origin REST /api/* · HttpOnly-Cookie JWT
┌───────────────────────────────▼──────────────────────────────────────────────┐
│  FastAPI (backend/main.py) – Uvicorn, 1 Prozess                             │
│  Middleware: Größenlimit · Origin-Prüfung · CSP & Security-Header           │
│  Auth/RBAC · Ratenlimits · Scam-Erkennung · Upload-Prüfung · Protokoll      │
└──────┬───────────────────────────────┬───────────────────────────┬───────────┘
       │ SQL (parametrisiert)          │ öffentliche Dateien       │ private Dateien
┌──────▼──────────────────┐   ┌────────▼─────────────────┐ ┌───────▼───────────────────┐
│ SQLite data/youlo.db    │   │ data/uploads/public      │ │ data/uploads/private      │
│ WAL, Foreign Keys       │   │ avatars/ · videos/       │ │ chat/ · evidence/         │
│ 20 Tabellen             │   │ (öffentlich, /uploads/*) │ │ verification/ (nur Staff) │
└─────────────────────────┘   └──────────────────────────┘ └───────────────────────────┘
```

Phase 1 läuft bewusst als lokale Einzelinstanz ohne externe Dienste: kein CDN, keine Fremdschriften, keine Analyse, keine Cloud-Abhängigkeit im Laufzeitbetrieb. Das erleichtert Datenschutz und Angriffsfläche, ist aber nicht horizontal skalierbar (siehe Produktivstart).

### 4.2 Komponenten

| Komponente | Datei | Aufgabe |
|---|---|---|
| Konfiguration | `backend/config.py` | Pfade, Limits, Token-Laufzeiten, Kontaktlimits, Seed-Zugänge (per Umgebung überschreibbar) |
| Datenbank | `backend/database.py` | Verbindungen (WAL, `foreign_keys=ON`, `busy_timeout`), Schema mit 20 Tabellen, Transaktionskontext |
| Sicherheit | `backend/security.py` | Scrypt-Hashing, JWT HS256, Rollen/Berechtigungen, Ratenlimit, Scam-Muster, öffentliche/private Serialisierung, Dokument-Fingerabdruck |
| Uploads | `backend/uploads.py` | Größenlimit beim Streamen, Formatprüfung (Endung + Magic Bytes/Pillow), Zufallsnamen |
| API & Auslieferung | `backend/main.py` | Alle REST-Endpunkte, Abhängigkeiten, PWA-Routen, Sicherheitsheader, statische Mounts |
| Seed | `backend/seed.py` | Idempotente Demo-Daten (Admin, 3 Mitglieder, 3 Communitys, 3 Videos, 1 Live, 1 geplant, Musik) |
| Start | `run.py`, `Start_YOULO.bat` | Uvicorn auf `127.0.0.1:8800`, optionaler Browser-Start |
| Frontend | `static/js/core.js`, `social.js`, `chat-live.js`, `community.js`, `staff.js`, `actions.js` | Kern/Auth, Feed/Profil, Chats/Live, Communitys/Musik, Sicherheitszentrale, Router/Events |

### 4.3 Request-Ablauf

1. Browser lädt die PWA-Hülle; Service Worker cached nur statische Dateien.
2. `GET /api/auth/me` prüft die Sitzung (Bearer-Header oder HttpOnly-Cookie).
3. Jeder geschützte Endpunkt löst den Nutzer frisch aus der Datenbank auf, hebt abgelaufene befristete Sperren automatisch auf und prüft Kontostatus sowie Rolle.
4. Schreibende Aktionen prüfen zuerst Rate-/Tageslimits, Validierung, Rechte und Hierarchie.
5. Antworten unter `/api/*` werden mit `Cache-Control: no-store` ausgeliefert; statische Dateien und öffentliche Uploads dürfen gecacht werden.
6. Bei `ACCOUNT_BLOCKED` liefert die API ein 30-Minuten-Einspruchs-Token; die PWA wechselt automatisch zur Einspruchsansicht.

### 4.4 Verzeichnisstruktur

```
YOULO/
├─ PFLICHTENHEFT_YOULO.md · README.md · requirements.txt · requirements-dev.txt
├─ Start_YOULO.bat · run.py · .gitignore
├─ backend/   config.py · database.py · security.py · uploads.py · seed.py · main.py
├─ static/    index.html · styles.css · manifest.webmanifest · sw.js · icons/ · js/
├─ seed_assets/ avatars/ · videos/
├─ scripts/   make_seed_media.py
├─ tests/     smoke_test.py
├─ logs/      smoke_test.log · server.log (Laufzeit)
└─ data/      youlo.db · secret.key · uploads/public · uploads/private (Laufzeit, nicht in Git)
```

## 5. Datenmodell

SQLite, 20 Tabellen, alle Fremdschlüssel mit `ON DELETE CASCADE` bzw. `SET NULL`, Zeitstempel als UTC-ISO-Text (`YYYY-MM-DDTHH:MM:SS+00:00`).

| Tabelle | Zweck | Wichtige Felder | Sensitivität |
|---|---|---|---|
| `users` | Konten | `email` (unique), `password_hash`, `display_name` (unique), `legal_name`, `birth_date`, `role`, `status` (active/suspended/banned), `status_reason`, `suspended_until`, `warning_count`, `verified_at`, `extended_safety`, `avatar_url`, `age_confirmed_at`, `terms_accepted_at`, `created_at` | hoch (E-Mail, Klarname, Geburtsdatum, Hash) |
| `verification_requests` | Prüfanträge | `user_id`, `full_name`, `document_type`, `doc_last4`, `doc_hash` (HMAC), `motivation`, `document_path`, `document_mime`, `status`, `review_note`, `reviewed_by`, `reviewed_at`, `created_at`; partieller Unique-Index: ein offener Antrag pro Konto | hoch (Dokument, Prüfdaten) |
| `videos` | Kurzvideos | `user_id`, `caption`, `video_path`, `mime_type`, `size_bytes`, `share_count`, `is_removed`, `removed_reason`, `created_at` | öffentlich (bis Entfernung) |
| `likes` | Likes | `video_id`, `user_id`, `created_at` (PK zusammengesetzt) | niedrig |
| `comments` | Kommentare | `video_id`, `user_id`, `body`, `safety_warning`, `flagged`, `is_hidden`, `created_at` | öffentlich (bis Verbergung) |
| `contact_requests` | Kontaktanfragen | `sender_id`, `receiver_id`, `note`, `status` (pending/accepted/rejected), `created_at`, `responded_at` | mittel |
| `conversations` | 1:1-Chats | `user_a`, `user_b` (sortiert, unique), `created_at` | mittel |
| `messages` | Nachrichten | `conversation_id`, `sender_id`, `kind` (text/image), `body`, `image_path`, `safety_warning`, `flagged`, `is_removed`, `created_at` | hoch (Inhalt, Bilder) |
| `live_rooms` | Livestreams | `host_id`, `cohost_id`, `title`, `description`, `room_type` (solo/cohost), `status` (scheduled/live/ended), `scheduled_at`, `started_at`, `ended_at`, `created_at` | öffentlich |
| `live_messages` | Live-Chat | `room_id`, `user_id`, `body`, `safety_warning`, `flagged`, `is_deleted`, `created_at` | öffentlich (bis Löschung) |
| `room_bans` | Raum-Verweise | `room_id`, `user_id` (unique je Raum), `banned_by`, `reason`, `created_at` | mittel |
| `communities` | Themenräume | `name`, `slug` (unique), `description`, `topic`, `created_by`, `created_at` | öffentlich |
| `community_members` | Mitgliedschaften | `community_id`, `user_id`, `role` (owner/member), `joined_at` | niedrig |
| `community_posts` | Beiträge | `community_id`, `user_id`, `body`, `safety_warning`, `flagged`, `is_hidden`, `created_at` | öffentlich (bis Verbergung) |
| `radio_shows` | Radio-Schnittstelle | `title`, `description`, `host_user_id`, `status` (planned/live/offline), `scheduled_at`, `stream_url` (Phase 2), `created_at` | öffentlich |
| `songs` | Song-Schnittstelle | `user_id`, `title`, `artist`, `description`, `audio_url` (Phase 2), `created_at` | öffentlich |
| `reports` | Meldungen | `reporter_id` (null = System), `source` (user/automatic), `target_type`, `target_id`, `target_user_id`, `reason`, `details`, `evidence_snapshot` (JSON), `status`, `priority`, `created_at`, `handled_by`, `resolution`, `action_taken`, `handled_at` | hoch (Beweise, Moderation) |
| `report_evidence` | Beweisdateien | `report_id`, `file_path`, `original_name`, `mime_type`, `size_bytes`, `created_at` | hoch (privat) |
| `appeals` | Einsprüche | `user_id`, `reason`, `reference_code` (unique), `status` (open/accepted/rejected), `created_at`, `decided_by`, `decision_note`, `decided_at` | hoch |
| `moderation_actions` | Audit-Protokoll | `actor_id`, `action`, `target_type`, `target_id`, `target_user_id`, `reason`, `report_id`, `created_at` | hoch (unveränderlich gedacht) |

**Datenminimierung:** Ausweisnummern werden nie im Klartext gespeichert (`doc_last4` + HMAC-SHA256 mit Server-Secret). Öffentliche Serialisierungen (`public_user`, `_public_card`) enthalten ausschließlich `id`, `display_name`, `avatar_url`, `role`, `role_label`, `is_verified`, `verified_at` (nur wenn verifiziert) und `badge_tooltip`. E-Mail, Klarname, Geburtsdatum, Prüfdaten und Kontostatus werden nie öffentlich ausgegeben.

## 6. REST-API (Überblick)

Basis: `/api`. JSON, außer Datei-Uploads (`multipart/form-data`) und Dateiabrufen. Fehlerformat: `{"detail": {"code": "...", "message": "..."}}`; Validierungsfehler liefern HTTP 422.

| Bereich | Endpunkte |
|---|---|
| Öffentlich / PWA | `GET /api/health` · `GET /api/meta` · `GET /` · `GET /manifest.webmanifest` · `GET /sw.js` · `GET /api/openapi.json` |
| Auth | `POST /api/auth/register` · `POST /api/auth/login` · `POST /api/auth/logout` · `GET /api/auth/me` · `PATCH /api/auth/me` · `POST /api/auth/avatar` |
| Verifizierung (Nutzer) | `GET /api/verification/me` · `POST /api/verification/requests` |
| Verifizierung (Staff) | `GET /api/moderation/verification-requests` · `GET /api/moderation/verification-requests/{id}/document` · `POST /api/moderation/verification-requests/{id}/review` |
| Mitglieder & Profile | `GET /api/members` · `GET /api/users/{user_id}` · `GET /api/users/{user_id}/videos` |
| Kurzvideos | `POST /api/videos` · `GET /api/videos` · `GET /api/videos/{id}` · `DELETE /api/videos/{id}` · `POST /api/videos/{id}/like` · `POST /api/videos/{id}/share` · `GET /api/videos/{id}/comments` · `POST /api/videos/{id}/comments` · `DELETE /api/videos/{id}/comments/{comment_id}` |
| Kontakte & Chats | `GET /api/contacts/requests` · `POST /api/contacts/requests` · `POST /api/contacts/requests/{id}/respond` · `GET /api/conversations` · `GET /api/conversations/{id}/messages` · `POST /api/conversations/{id}/messages` · `POST /api/conversations/{id}/images` · `GET /api/media/messages/{message_id}/image` |
| Livestreams | `GET /api/live` · `POST /api/live` · `GET /api/live/{id}` · `POST /api/live/{id}/start` · `POST /api/live/{id}/end` · `GET /api/live/{id}/messages` · `POST /api/live/{id}/messages` · `DELETE /api/live/{id}/messages/{message_id}` · `POST /api/live/{id}/ban` |
| Communitys | `GET /api/communities` · `POST /api/communities` · `GET /api/communities/{id}` · `POST /api/communities/{id}/join` · `DELETE /api/communities/{id}/join` · `GET /api/communities/{id}/posts` · `POST /api/communities/{id}/posts` · `DELETE /api/communities/{id}/posts/{post_id}` |
| Musik | `GET /api/music/radio` · `POST /api/music/radio` · `GET /api/music/songs` · `POST /api/music/songs` |
| Meldewesen | `POST /api/reports` · `GET /api/moderation/reports` · `GET /api/moderation/reports/{id}` · `GET /api/moderation/evidence/{evidence_id}` · `POST /api/moderation/reports/{id}/resolve` · `GET /api/moderation/actions` |
| Einsprüche | `POST /api/appeals` · `GET /api/appeals/me` · `GET /api/moderation/appeals` · `POST /api/moderation/appeals/{id}/decide` |
| Hauptadministration | `GET /api/admin/users` · `PATCH /api/admin/users/{user_id}/role` |

## 7. Sicherheitsarchitektur

### 7.1 Authentifizierung und Sitzungen

- **Passwörter:** Scrypt (`N=16384`, `r=8`, `p=1`, 16-Byte-Salt, 64-Byte-Ausgabe), Vergleich mit `hmac.compare_digest`. Mindestens 10 Zeichen, mindestens ein Buchstabe und eine Ziffer, maximal 128 Zeichen. Bei unbekannter E-Mail wird gegen einen Dummy-Hash geprüft, um Timing-Unterschiede zu verringern.
- **JWT:** HS256, Header `alg=HS256`, `typ=JWT`; Payload `sub`, `type` (`access` oder `appeal`), `iat`, `exp`, `jti`. Access-Token 12 Stunden, Einspruchs-Token 30 Minuten. Secret kommt aus `YOULO_SECRET_KEY` oder wird einmalig als 64-Hex-Zeichen in `data/secret.key` erzeugt. Signatur, Typ und Ablauf werden konstantzeitgeprüft.
- **Ablage:** Access-Token im HttpOnly-Cookie `youlo_token` mit `SameSite=Lax`, `Path=/` und `Secure` bei `YOULO_COOKIE_SECURE=1`; kein `localStorage`. Für API-Clients wird das Token zusätzlich im Login-/Register-Body geliefert und per `Authorization: Bearer` akzeptiert. Das Einspruchs-Token wird nur per Authorization-Header akzeptiert und nie als Cookie gesetzt.
- **CSRF:** SameSite=Lax plus Origin-Prüfung bei allen POST/PUT/PATCH-Anfragen mit Origin-Header (Vergleich mit Host). Zusätzlich erschwert die JSON-Pflicht für die meisten schreibenden Endpunkte einfache Cross-Site-Formulare.
- **Kontostatus:** Jede Anfrage lädt den Nutzer frisch aus der Datenbank. Abgelaufene befristete Sperren werden automatisch aufgehoben. Gesperrte Konten erhalten keine Daten, sondern nur `ACCOUNT_BLOCKED` mit Einspruchs-Token.

### 7.2 Autorisierung

Alle Rechte werden serverseitig aus der Datenbankrolle abgeleitet, nie aus Client-Angaben. Abhängigkeiten: `get_current_user`, `get_staff` (Moderator/Admin), `get_admin`, `get_appeal_user` (nur Einspruchs-Token) sowie `_can_act_on_user` für die Hierarchie. Besitz- und Teilnehmerprüfungen erfolgen an jedem einzelnen Objekt (Chats, Nachrichten, Räume, Communitys, Kommentare). Fremde Chats und Chatbilder liefern 404 statt 403, um Existenz nicht zu verraten.

### 7.3 Raten- und Mengenlimits

| Bereich | Limit | Umsetzung |
|---|---|---|
| Login | 40 pro 5 Min. pro IP | In-Memory-Sliding-Window |
| Registrierung | 20 pro 10 Min. pro IP | In-Memory |
| Verifizierungsantrag / Einspruch | 10 pro 10 Min. pro IP | In-Memory |
| Meldungen | 15 pro 10 Min. pro IP | In-Memory; zusätzlich keine doppelte offene Meldung |
| Kommentare / Direktnachrichten | 40 bzw. 60 pro Min. pro IP | In-Memory |
| Chatbilder / Community-Beiträge | 20 bzw. 30 pro Min. pro IP | In-Memory |
| Live-Chat | 10 Nachrichten pro 15 Sek. pro Konto | In-Memory |
| Kontaktanfragen | 3 bzw. 20 pro 24 h, 5 bzw. 50 offen | Datenbankzählung (überlebt Neustart) |
| Video-Uploads | 5 bzw. 20 pro 24 h | Datenbankzählung |
| Upload-Größen | Video 80 MB, Avatar 5 MB, Chatbild 8 MB, Beweis 15 MB, Prüfdokument 8 MB; Request max. 110 MB | Header-Vorprüfung + Zählung beim Lesen |

Die In-Memory-Limits gelten pro Prozess und werden bei Neustart zurückgesetzt. Für Mehrprozess- oder Mehrserverbetrieb muss auf einen gemeinsamen Speicher (z. B. Redis) umgestellt werden.

### 7.4 Uploads und Dateien

- **Typ-Prüfung:** Endung **und** Inhalt. Videos: `ftyp` bei MP4/M4V/MOV, EBML-Signatur bei WebM. Bilder: Pillow `verify()`, Format nur JPEG/PNG/WebP, maximale Abmessungen 12000 × 12000 und 40 Megapixel. SVG, HTML, PDF und unbekannte Endungen sind gesperrt.
- **Namen:** Zufällige 128-Bit-Hex-Namen mit erlaubter Endung. Originalnamen werden nur als Anzeige-Text bei Beweismitteln gespeichert (gekürzt, nie als Pfad).
- **Trennung:** Avatare und Videos liegen unter `data/uploads/public` (Mount `/uploads`). Chatbilder, Beweismittel und Prüfdokumente liegen unter `data/uploads/private` und sind **nicht** als statischer Ordner eingebunden. Zugriff nur über authentifizierte Endpunkte mit Teilnehmer- bzw. Staff-Prüfung und Pfad-Containment (`Path.is_relative_to`).
- **Header:** `X-Content-Type-Options: nosniff`, restriktive CSP, `Content-Disposition: inline` mit neutralem Dateinamen bei privaten Dateien, `Cache-Control: private, no-store`.
- **Bekannte Lücke Phase 1:** EXIF-/Metadaten in hochgeladenen Bildern werden nicht entfernt; Dokumente liegen unverschlüsselt im privaten Datenordner. Vor Produktivstart: Bilder neu kodieren, Dokumente verschlüsseln (Envelope Encryption/KMS), Virenscan und Object-Storage mit Zugriffskontrolle.

### 7.5 Browser- und Transportschutz

- **CSP:** `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`.
- Weitere Header: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, HSTS nur bei HTTPS. API-Antworten: `Cache-Control: no-store`.
- **XSS-Abwehr:** Alle nutzergenerierten Texte werden im Frontend über `esc()` HTML-escaped oder per `textContent` gesetzt; keine Inline-Event-Handler (`onclick`), keine externen Skripte, keine `eval`-Aufrufe. Formularfehler und Toasts werden als Text injiziert.
- **SQL-Injection:** Ausschließlich parametrisierte Queries. Dynamische SQL-Fragmente bestehen nur aus festen, internen Whitelist-Strings; Nutzereingaben werden nie in SQL-Texte eingesetzt.
- **Transport:** In Phase 1 lokal HTTP auf `127.0.0.1`. Jede andere Bindung erfordert TLS-Reverse-Proxy, `YOULO_COOKIE_SECURE=1`, HSTS und Trusted-Host-Konfiguration.

### 7.6 Bedrohungsmodell (Auszug)

| Bedrohung | Maßnahme in Phase 1 | Restrisiko / Phase 2 |
|---|---|---|
| Love-Scamming / Zahlungsbetrug | Limits für neue Konten, keine Bilder in neuen Chats, Scam-Erkennung mit sofortigem Hinweis und Auto-Meldung, erweiterter Sicherheitsmodus, menschliche Prüfung | Erkenntnis nur muster- und schlüsselwortbasiert; Täter können Umschreibungen nutzen. Phase 2: bessere Klassifikation, Meldeketten, externe Hinweise |
| Fake-Profile / Identitätstäuschung | Kostenlose manuelle Verifizierung, eindeutiger Künstlername, reservierte Namen, Echtheitszeichen mit ehrlichem Tooltip | Verifizierung bestätigt nur Identität, nicht Ehrlichkeit; kein externer Dokumentenabgleich |
| Kontoübernahme | Scrypt, Rate-Limits, HttpOnly-Cookie, keine Tokens im localStorage, kurze Einspruchs-Tokens | Kein MFA/Passkeys, keine Login-Benachrichtigung, kein Passwort-Reset in Phase 1 |
| Spam / Massenanfragen | Kontakt- und Upload-Limits, Ratenlimits, offene Anfrage-Limits | In-Memory-Limits nur pro Prozess |
| Schädliche Uploads | Endung + Magic Bytes/Pillow, Größenlimits, Zufallsnamen, getrennte private Ablage, CSP | Kein Virenscan, EXIF nicht entfernt |
| XSS / CSRF | Escaping, CSP ohne Inline-Skripte, SameSite-Cookie, Origin-Prüfung | `style-src 'unsafe-inline'` erlaubt; kein Nonce-System nötig, da keine Nutzer-Styles |
| IDOR / Datenleck | Objektbezogene Berechtigungsprüfungen, sanitisierte öffentliche Serialisierung, 404 für fremde Chats | Regelmäßige Pentests vor Produktivstart |
| Beweismanipulation | Schnappschuss bei Meldung, private Ablage, keine Lösch-API, Protokoll | Keine Signatur/Hash-Kette; DB-Administratoren könnten Einträge ändern. Phase 2: Append-only-Log, Hashes |
| Insider-Missbrauch | Need-to-know, Protokollierung jeder Dokumenteinsicht und Maßnahme, Hierarchieschutz | Kein Vier-Augen-Prinzip, keine regelmäßige Rezertifizierung |
| Überlastung | Größenlimits, Ratenlimits, SQLite-WAL | Einprozess-Betrieb; Phase 2: Reverse-Proxy-Limits, Postgres, Worker |
| Demo-Zugangsdaten | Nur lokale Beta, Dokumentation, Umgebungsvariablen | Vor jedem externen Betrieb zwingend ändern und Demo-DB löschen |

## 8. Anti-Scam-System und Opferschutz

### 8.1 Automatische Erkennung

`detect_scam(text)` prüft (case-insensitiv, deutsch/englisch) vier Kategorien:

| Kategorie | Beispiele für Muster |
|---|---|
| Geldtransfer | überweisen/Überweisung, Banktransfer, send money, Western Union, MoneyGram, IBAN, Kontodaten, Bankdaten, Zahlungsdaten, Vorkasse, Anzahlung, Kaution, Zoll |
| Gutscheine | Gift Card, Geschenkkarte, Steam Card, iTunes Card, Paysafecard, Google Play Card, Amazon Card |
| Krypto | Bitcoin, BTC, Krypto, Crypto, USDT, Ethereum, Wallet, garantierte Rendite, Geld verdoppeln |
| Zahlungsdienste | PayPal, Money Request, Zahlungsanforderung, Gebühr, Freischaltungsgebühr, Bearbeitungsgebühr, Fee |

Bei Treffer erhalten Kommentar, Direktnachricht, Live-Chat-Nachricht oder Community-Beitrag den Warnhinweis:

> **Sicherheitshinweis:** „Deine Sicherheit ist uns wichtig. Überweise kein Geld und teile keine Zahlungsdaten, Zugangsdaten oder Codes. Prüfe die Person persönlich, bevor du etwas sendest. Melde verdächtige Nachrichten über die Sicherheitszentrale.“

Zusätzlich entsteht automatisch eine Meldung mit `source='automatic'`, `reason='scam'`, `priority='high'` und Beweisschnappschuss. Der Inhalt bleibt zunächst sichtbar (Meinungsfreiheit, Kontext), wird aber im Feed/Chat sofort gewarnt und in der Sicherheitszentrale priorisiert. Das Sicherheitsteam kann ihn entfernen oder das Konto verwarnen/sperren.

### 8.2 Kontrollierte Freischaltung

- Unverifizierte Konten: keine eigenen Livestreams, keine Co-Host-Rollen, keine Community-Gründung, keine Musik-Einreichung; Kontaktanfragen max. 3 pro 24 h und max. 5 offen; Video-Uploads max. 5 pro 24 h.
- Verifizierte Konten: Kontaktanfragen max. 20 pro 24 h und max. 50 offen; Video-Uploads max. 20 pro 24 h; Livestreams, Community-Gründung und Musik freigeschaltet.
- Doppelte Anfragen, bereits angenommene Anfragen und Selbstanfragen werden abgelehnt; abgelehnte Anfragen zählen weiterhin zum Tageslimit.

### 8.3 Schutz vor unaufgeforderten Bildern

1. **Basisregel:** In jedem Chat sind Bilder gesperrt, solange die Gegenseite noch keine Nachricht geschrieben hat (`new_chat_image_blocked`).
2. **Erweiterter Modus der Gegenseite:** Zusätzlich nur verifizierte Absender; unverifizierte Absender erhalten `extended_safety_image` bzw. `extended_safety_link`.
3. Chatbilder sind privat; Abruf nur für die beiden Gesprächsteilnehmer und Staff. Entfernte Nachrichten sind als Platzhalter sichtbar, das Bild nicht mehr abrufbar.

### 8.4 Erweiterter Sicherheitsmodus

Freiwillig in den Profileinstellungen aktivierbar. Wirkung auf alle neuen Vorgänge:

- Kontaktanfragen nur von verifizierten Mitgliedern.
- Kommentare unverifizierter Konten unter eigenen Videos mit Link/URL/Domain werden abgelehnt.
- Direktnachrichten unverifizierter Konten mit Link/URL/Domain werden abgelehnt.
- Chatbilder nur von verifizierten Absendern, weiterhin erst nach einer Antwort der Gegenseite.

### 8.5 Sicherheitszentrale, Maßnahmen und Einspruch

- **Meldewege:** Jede Meldung erzeugt einen unveränderlichen Schnappschuss (Inhalt, Autor, Ziel, Zeitpunkt, erkannte Muster). Optional kann der Melder ein Bild-/Videobeweismittel anhängen.
- **Priorisierung:** `scam` und `fake_profile` erhalten `high`; automatische Meldungen sind immer `high`. Offene Meldungen stehen vor erledigten.
- **Maßnahmen:** Verwarnung (Zähler am Konto), Inhalt entfernen (Video, Kommentar, Live-Nachricht, DM, Community-Beitrag; Livestream beenden), befristete Sperre 1–30 Tage, dauerhafte Sperre (nur Admin). Jede Maßnahme braucht Begründung und wird protokolliert.
- **Sperrfolgen:** Gesperrte Konten können sich nicht anmelden; Profil, Videos und Kontaktaufnahme sind für andere nicht mehr nutzbar (404). Bestehende Anzeigen werden beim nächsten Abruf ausgeblendet.
- **Einspruch:** Über den Login erhalten gesperrte Personen ein 30-Minuten-Token, können einmal einen offenen Einspruch mit Aktenzeichen einlegen und den Stand abfragen. Nur die Hauptadministration entscheidet mit Begründung; bei Annahme wird das Konto sofort reaktiviert. Abgelehnte Personen können nach erneutem Login einen neuen Einspruch einlegen.

## 9. DSGVO-Checkliste

Status: **Umgesetzt** = in Phase 1 technisch/organisatorisch vorhanden; **Teilweise** = Grundlage vorhanden, aber nicht vollständig; **Offen** = muss vor einem öffentlichen/kommerziellen Betrieb geklärt werden. Diese Checkliste ist keine Rechtsberatung.

| Bereich | Anforderung | Status Phase 1 | Offen vor Produktivstart |
|---|---|---|---|
| Art. 6 Rechtsgrundlage | Vertrag (Konto/Nutzung), Einwilligung (optionale Verifizierung, optionales Dokument), berechtigtes Interesse (Betrugsprävention, Moderation, Sicherheit) | Teilweise | Rechtsgrundlagen je Verarbeitung schriftlich festlegen und in Datenschutzerklärung abbilden |
| Art. 12–14 Transparenz | Verständliche Informationen zu Zwecken, Daten, Rechten, Speicherdauer, Empfängern | Teilweise | Vollständige Datenschutzerklärung, Datenschutzhinweise bei Registrierung und Verifizierung, Versionsstand |
| Art. 7 Einwilligung | Getrennte Bestätigung 18+, Bedingungen/Datenschutz; optionales Prüfdokument; keine Marketing-Einwilligung | Teilweise | Einwilligungstexte und Widerrufsmöglichkeit dokumentieren; Nachweisbarkeit (Version/Zeit) |
| Art. 5(1)(c) Datenminimierung | Ausweisnummer nur letzte 4 Zeichen + HMAC; öffentliche Serialisierung ohne private Felder; kein Tracking | Umgesetzt | Regelmäßige Review der Felder |
| Art. 5(1)(e) Speicherbegrenzung | Konten, Chats, Beweise, Prüfdokumente und Protokolle brauchen Löschfristen | Offen | Löschkonzept mit Fristen (z. B. Prüfdokument nach Entscheidung + Frist, Beweise nach Abschluss, Chats nach Inaktivität) und automatischer Job |
| Art. 15 Auskunft | Eigene Daten über `/api/auth/me` und `/api/verification/me` einsehbar | Teilweise | Vollständige Datenkopie (maschinenlesbar) auf Anfrage |
| Art. 16 Berichtigung | Künstlername und Avatar selbst änderbar; Klarname/Geburtsdatum nicht self-service | Teilweise | Prozess für Berichtigung von Klarname/Geburtsdatum/E-Mail |
| Art. 17 Löschung | Schema mit Kaskaden; kein Self-Service-Löschen | Offen | Konto- und Inhaltslöschung mit Fristen, Ausnahmen (Beweise, gesetzliche Aufbewahrung) |
| Art. 18/21 Einschränkung/Widerspruch | Kein Self-Service; Kontaktweg nötig | Offen | Verantwortliche Stelle und Prozess benennen |
| Art. 20 Datenübertragbarkeit | Kein Export | Offen | Export von Profil, Videos, Beiträgen, Nachrichten in gängigem Format |
| Art. 24/25 Privacy by Design/Default | Datenschutzfreundliche Voreinstellungen (Konto unverifiziert, erweiterter Modus optional, keine Bilder in neuen Chats, kein Tracking, keine Profilbildung) | Umgesetzt | Datenschutz-Folgenabschätzung als Nachweis |
| Art. 28 Auftragsverarbeitung | Phase 1 nutzt keine externen Auftragsverarbeiter zur Laufzeit | Umgesetzt (lokal) | Bei Hosting, E-Mail, Storage, Identitätsdienst: AVV abschließen |
| Art. 30 Verzeichnis der Verarbeitungstätigkeiten | Noch nicht erstellt | Offen | Verzeichnis anlegen (Konten, Verifizierung, Kommunikation, Moderation, Sicherheit) |
| Art. 32 TOM | Scrypt, JWT, RBAC, CSP, Upload-Prüfung, private Ablage, Protokoll, Ratenlimits | Teilweise | Verschlüsselung at rest (DB, Dokumente), Backups mit Restore-Test, Malware-Scan, Schwachstellenmanagement, MFA für Staff |
| Art. 33/34 Datenschutzverletzungen | Kein Meldeverfahren definiert | Offen | Alarm- und Meldekette (72 Stunden), Kontaktliste, Übung |
| Art. 35 DPIA | Risikoverarbeitung Identitätsprüfung, Altersschutz, Betrugserkennung, Beweisspeicherung | Offen | DPIA durchführen und dokumentieren; vermutlich erforderlich |
| Art. 44 Drittlandtransfer | Keine externen Dienste in Phase 1 | Umgesetzt (lokal) | Bei Cloud/Drittland: Garantien und Transfer-Folgenabschätzung |
| § 25 TTDSG / Cookies | Nur technisch notwendiges Cookie `youlo_token` (HttpOnly, SameSite=Lax), kein Analytics/Marketing | Umgesetzt | Rechtliche Bewertung, ob Hinweis nötig; Cookie-Doku |
| Minderjährige | Geschlossene Beta ab 18; Altersbestätigung bei Registrierung; optionale Ausweisprüfung im Verifizierungsprozess | Teilweise | Konzept bei Kenntnis von Minderjährigen (Sperre/Löschung), Risikoanalyse, keine an Kinder gerichtete Gestaltung |
| Beschäftigte / Staff-Daten | Staff sieht Prüfdaten und Beweise nur bei Bedarf; Einsicht protokolliert | Teilweise | Rollen- und Berechtigungskonzept, Vertraulichkeitsverpflichtung, Schulung, Rezertifizierung |
| Datenpannen an Nutzer | Kein Benachrichtigungsprozess | Offen | Prozess und Templates |
| Datenschutzbeauftragter | Nicht benannt | Offen | Prüfen, ob Pflicht besteht; Kontakt veröffentlichen |
| Einwilligung in Bild-/Video-Uploads | Nutzer laden eigene Inhalte hoch; Rechteeinräumung nur als Checkbox-Text erwähnt | Offen | Nutzungsbedingungen mit Rechten an Inhalten, Widerruf und Meldewegen |

## 10. DSA-Checkliste (Verordnung (EU) 2022/2065)

YOULO ist ein Hostingdienst für nutzergenerierte Inhalte. Die Einordnung als Kleinstunternehmen/Mikrounternehmen und die daraus folgenden Erleichterungen sind vor Produktivstart rechtlich zu prüfen; die folgenden Pflichten sind unabhängig davon als gute Praxis umgesetzt.

| DSA-Bereich | Anforderung | Status Phase 1 | Offen vor Produktivstart |
|---|---|---|---|
| Art. 14 Bedingungen | Klare, verständliche und faire Nutzungsbedingungen; Information über Beschränkungen | Teilweise | Vollständige Nutzungsbedingungen und Community-Regeln veröffentlichen und versionieren; Zustimmung nachweisen |
| Art. 16 Melde- und Abhilfeverfahren | Leicht zugängliche Meldewege für illegale Inhalte, Bestätigung, Prüfung, Entscheidung | Umgesetzt | Meldebestätigung mit Vorgangsnummer für Melder; Kategorien für Straftaten (CSAM, Terrorismus, Hasskriminalität) mit Eskalationsweg |
| Art. 16(2) Begründungspflicht | Meldungen müssen ausreichend begründet sein | Teilweise | Hinweise im Meldeformular, Rückfragen bei unklaren Meldungen |
| Art. 17 Begründung von Beschränkungen | Betroffene müssen über Maßnahme, Gründe, Rechtsgrundlage, Beschwerdeweg informiert werden | Teilweise | Gesperrte sehen Begründung beim Login und im Einspruch (umgesetzt). Bei Inhaltsentfernung fehlt eine proaktive In-App-Nachricht an den Ersteller (offen) |
| Art. 18 Meldung an Behörden | Verdacht auf Straftaten mit Lebensgefahr/öffentlicher Sicherheit melden | Offen | Interne Eskalations- und Meldeprozesse; Kontaktliste |
| Art. 19 Information Betroffener | Nutzer über gegen sie gerichtete Meldungen informieren, soweit zulässig | Offen | Entscheidung über Informationspflicht und Umsetzung |
| Art. 20 Internes Beschwerdesystem | Beschwerden gegen Einschränkungen, menschliche Nachprüfung, Fristen | Teilweise | Für Kontosperren vollständig umgesetzt (Aktenzeichen, Begründung, Admin-Entscheidung, Reaktivierung). Beschwerden gegen einzelne Inhaltsentfernungen und Fristen fehlen noch |
| Art. 21 Außergerichtliche Streitbeilegung | Information über zertifizierte Streitbeilegungsstellen | Offen | Informationen und Kontaktweg ergänzen |
| Menschliche Überprüfung | Keine automatisierte Endentscheidung ohne Mensch | Umgesetzt | Automatische Scam-Meldungen sind nur Hinweise; jede Maßnahme entscheidet ein Mensch mit Begründung |
| Art. 22 Trusted Flagger | Vorrangige Behandlung vertrauenswürdiger Melder | Offen (Phase 2) | Aufnahme, Prüfung und Kennzeichnung von Trusted Flaggern |
| Art. 23 Maßnahmen gegen missbräuchliche Meldungen | Schutz vor Spam-Meldungen und Missbrauch | Teilweise | Ratenlimits, Duplikatprüfung, Eigenmeldungsverbot (umgesetzt); Mustererkennung für Melde-Missbrauch offen |
| Art. 24/42 Transparenzberichte | Regelmäßige Berichte über Moderation, Maßnahmen, Beschwerden | Offen | Berichtsprozess, Kennzahlen aus `reports`, `appeals`, `moderation_actions` |
| Art. 25 Dark Patterns | Keine manipulativen Designs, keine irreführenden Bestätigungsdialoge, einfacher Abbruch | Umgesetzt | Design-Review dokumentieren |
| Art. 26 Werbung | Keine Werbung, kein Profiling für Werbung | Umgesetzt | Bei späterer Werbung: besondere Transparenz- und Profiling-Pflichten |
| Art. 27 Single Point of Contact | Leicht auffindbare Kontaktstelle für Nutzer und Behörden | Offen | Kontaktstelle einrichten und veröffentlichen (auch für Repeat-Infringement/Behörden) |
| Art. 28 Empfehlungssysteme | Transparenz der Hauptparameter; nicht profilerstellende Option | Umgesetzt | „Für dich“ ist dokumentiert (Frische, Interaktion, kleiner-Creator-Bonus, Vielfalt); „Chronologisch“ ist immer verfügbar und Standard-Alternative. Parameter zusätzlich in Nutzungsbedingungen aufnehmen |
| Art. 30/31 Händler-Rückverfolgbarkeit | Nur für Online-Marktplätze relevant | Nicht anwendbar | Beobachten, falls Musik-/Verkaufsfunktionen kommen |
| Art. 32–37 Systemische Risiken | Risikobewertung, Minderung, unabhängige Audits | Offen | Vor Wachstum: Risikobewertung (Betrug, Desinformation, Minderjährigenschutz), Minderungsmaßnahmen, Audit |
| Sanktionen | Wirksame, verhältnismäßige und abschreckende Maßnahmen | Umgesetzt | Katalog: Verwarnung, Inhaltsentfernung, Raumverweis, befristete Sperre, dauerhafte Sperre (Admin), Einspruch |
| Rechtsbehelf / Begründung | Nachvollziehbare Entscheidungen | Umgesetzt | Protokoll `moderation_actions` mit Akteur, Ziel, Begründung, Zeitpunkt |

## 11. Betrieb, Start und Demo-Daten

### 11.1 Start

- `Start_YOULO.bat` liegt im Projektordner und auf dem Desktop. Sie wechselt nach `C:\pinokio\api\YOULO`, setzt `YOULO_OPEN_BROWSER=1` und startet `.venv\Scripts\python.exe -u run.py`.
- Server: `http://127.0.0.1:8800`, Standardbindung nur lokal. Beenden mit `Strg+C` im Fenster.
- Beim ersten Start werden `data/youlo.db`, `data/secret.key` und die Demo-Daten angelegt. Weitere Starts erkennen vorhandene Nutzer und legen nichts doppelt an.
- Wichtige Umgebungsvariablen: `YOULO_HOST`, `YOULO_PORT`, `YOULO_DATA_DIR`, `YOULO_SECRET_KEY`, `YOULO_ADMIN_EMAIL`, `YOULO_ADMIN_PASSWORD`, `YOULO_DEMO_PASSWORD`, `YOULO_COOKIE_SECURE`.

### 11.2 Angelegte Demo-Daten

| Element | Inhalt |
|---|---|
| Hauptadministration | `admin@youlo.local` / `YouloAdmin!2026` (nur lokale Beta, per Umgebung überschreibbar) |
| Verifizierte Mitglieder | Mara Klang (`mara@youlo.local`, erweiterter Sicherheitsmodus aktiv), Jonas Ton (`jonas@youlo.local`) |
| Unverifiziertes Mitglied | Lina Licht (`lina@youlo.local`, offener Prüfantrag) |
| Passwort Demo-Mitglieder | `YouloDemo!2026` |
| Communitys | Musik & unabhängige Künstler · Aufklärung & Sicherheit · Unterhaltung & Kreativität (mit Beiträgen und Mitgliedschaften) |
| Videos | 3 echte 9:16-MP4-Beispielvideos (je ca. 3,5 s) mit Likes, Kommentaren und Share-Zählern |
| Livestreams | 1 aktives Einzel-Live (Jonas), 1 geplanter Co-Host-Raum (Mara mit Jonas) |
| Musik | 2 geplante Radiosendungen, 3 Songpräsentationen |

> **Sicherheitshinweis:** Die Demo-Zugänge sind öffentlich dokumentiert. Vor jedem Hosten außerhalb von `127.0.0.1` zuerst neue Zugangsdaten setzen, `data/` löschen und den Server mit den neuen Werten neu starten sowie HTTPS erzwingen.

### 11.3 Logs und Diagnose

- `GET /api/health` liefert Status, Version und UTC-Zeit.
- `GET /api/meta` liefert Rollen, Rechte, Meldegruende, Limits, Tooltip und Sicherheitshinweis.
- `GET /api/openapi.json` beschreibt alle Endpunkte maschinenlesbar (Swagger-UI ist bewusst nicht aktiviert).
- Server-Logs unter `logs/server.log` (bei Hintergrundstart) bzw. im Startfenster; Testprotokoll unter `logs/smoke_test.log`.

## 12. Test, Abnahme und offene Punkte

### 12.1 Automatisierte Prüfung

`tests/smoke_test.py` startet die App gegen eine isolierte temporäre Datenbank und prüft **352 Einzelbedingungen** über alle REST-Endpunkte:

- Health, Meta, PWA-Dateien, Sicherheitsheader, nicht authentifizierter Zugriff
- Registrierung (inkl. unter 18, doppelte E-Mail/Name), Login, Cookie-Sitzung, Logout, Profiländerung, Avatar
- Öffentliche Profile ohne private Felder, Mitgliedersuche, Profilvideos
- Verifizierungsantrag, Namensabgleich, Datenminimierung, Ablehnung, korrigierter Neuantrag, Freischaltung, Dokumentenschutz
- Feed-Sortierungen, Upload, ungültige Datei, Like, Share, Kommentare, Scam-Warnung, Link-Blockade im Schutzmodus, Löschrechte
- Kontaktlimits (3/24 h), erweiterter Schutzmodus, Annahme/Ablehnung, Chats, Bildsperre in neuen Chats, Bildabruf nur für Beteiligte
- Livestreams: Start nur verifiziert, Co-Host-Prüfung, Planung, Start, Ende, Chat, Scam-Warnung, Löschen, Raumverweis, Staff-Schutz
- Communitys: Gründung nur verifiziert, Beitritt/Veraustritt, Owner-Schutz, Beiträge, Scam-Warnung, Entfernung
- Musik-Schnittstelle: Listen, Berechtigungen, Anlegen
- Meldungen für alle sieben Zieltypen, Beweismittel, Duplikat-/Eigenmeldungsschutz, nicht mögliche Fremd-DM-Meldung
- Sicherheitszentrale: Rollen, Meldungsdetails, Beweisabruf, `in_review`, Ablehnung, Verwarnung, Inhaltsentfernung, Hierarchieschutz, Admin-Vorbehalt
- Einsprüche: Sperre, Blockierung, Einspruch, Ablehnung, erneuter Einspruch, Annahme, Reaktivierung, dauerhafte Sperre
- Rollenverwaltung, Protokollvollständigkeit, private Ablage nicht öffentlich

Ergebnis des letzten Laufs: **352 von 352 Prüfungen bestanden** (Protokoll: `logs/smoke_test.log`).

### 12.2 Weitere Prüfungen

- Python-Kompilierung aller Backend-Module: bestanden.
- JavaScript-Syntaxprüfung (`node --check`) aller Frontend-Skripte: bestanden.
- Statische Prüfung auf undefinierte Icons und nicht behandelte `data-action`-Werte: bestanden.

### 12.3 Bewusst nicht automatisiert geprüft / offene Abnahme

- **Visuelle Prüfung im echten Browser** (Desktop und Smartphone): muss durch den Auftraggeber erfolgen; die Oberfläche wurde hier nicht per Screenshot oder Klicktest begutachtet.
- **Interaktive Browserabläufe** (Modal-Dialoge, Dateiauswahl, Kopieren in die Zwischenablage, Service-Worker-Installation): nicht per E2E-Test geprüft.
- **Echte Videoübertragung für Livestreams** und **Audio-Wiedergabe** sind nicht Teil von Phase 1.
- **Mehrprozessbetrieb, HTTPS-Reverse-Proxy, Backups, E-Mail-Versand** sind nicht eingerichtet.

### 12.4 Produktivstart-Checkliste (Muss vor öffentlichem Betrieb)

1. Demo-Datenbank und Demo-Zugänge entfernen; starke, einzigartige Admin-Zugangsdaten setzen; `YOULO_SECRET_KEY` zufällig und geheim halten.
2. HTTPS über Reverse-Proxy, `YOULO_COOKIE_SECURE=1`, HSTS, Trusted Hosts, Firewall; SQLite durch PostgreSQL ersetzen oder sauberes Backup-/Restore-Verfahren nachweisen.
3. Rechtliches: vollständige Nutzungsbedingungen, Datenschutzerklärung, Community-Regeln, Impressum, Datenschutz-Folgenabschätzung, Verzeichnis der Verarbeitungstätigkeiten, Lösch- und Aufbewahrungskonzept, DPIA, Meldeprozess für Datenschutzverletzungen.
4. Identitätsprüfung: Verschlüsselung der Prüfdokumente at rest, Malware-Scan, EXIF-Entfernung, klare Aufbewahrungsfrist und Löschjob, Schulung und Vertraulichkeitsverpflichtung des Sicherheitsteams, Rezertifizierung der Zugriffe.
5. Sicherheit: MFA/Passkeys für Staff, Passwort-Reset und E-Mail-Bestätigung, externe Ratenlimit-Speicherung, Schwachstellen- und Penetrationstest, Abhängigkeits-Scan, Monitoring und Alarmierung, Signierung/Hash-Kette für Beweise und Protokolle.
6. DSA: Vorgangsnummern und Statusmeldungen für Melder, In-App-Bescheid bei Inhaltsentfernungen, Beschwerden gegen Inhaltsentfernungen, Trusted-Flagger-Prozess, Kontaktstelle, Transparenzberichte, Eskalationswege für schwere Straftaten, Streitbeilegungsinformationen.
7. Barrierefreiheit und Datenschutz-Folgen: Tastaturbedienung, Fokusführung in Dialogen, Screenreader-Test, Kontrastprüfung, rechtliche Bewertung der Altersprüfung.
8. Betrieb: Backups mit Restore-Test, Notfallplan, Zuständigkeiten, Reaktionszeiten für Meldungen, regelmäßige Rechte-Reviews.

## 13. Roadmap Phase 2

| Thema | Geplante Erweiterung |
|---|---|
| Livestreams | WebRTC-/SFU-Anbindung mit Kamera- und Mikrofonfreigabe, Aufnahmezustimmung, Raum-Publikum, Co-Host-Steuerung |
| Radio & Songs | Audio-Upload (MP3/OGG/AAC) oder Stream-URL, Player in der Musik-Sektion, Moderation von Audiodateien |
| Konten | E-Mail-Bestätigung, Passwort-Zurücksetzen, Konto-Export, Selbstlöschung mit Fristen, Zwei-Faktor/Passkeys |
| Sicherheit | MFA für Staff, vertrauliche Chats mit Verschlüsselung, feinere Scam-Erkennung, externe Identitätsprüfung mit Datenschutzfolgenabschätzung, persönliche Blockierlisten |
| Moderation | Beschwerden gegen Inhaltsentfernungen, Vorgangsnummern für Melder, Trusted Flagger, Transparenzberichte, Aufbewahrungs- und Löschautomatik |
| Skalierung | PostgreSQL, Redis für Ratenlimits, Object Storage mit signierten URLs, CDN, mehrere Worker, Monitoring |

## 14. Glossar

| Begriff | Bedeutung |
|---|---|
| Echtheitszeichen | Kostenlose Kennzeichnung „Verifiziert“ nach menschlicher Prüfung der Identität; nicht käuflich, keine Garantie für ehrliches Verhalten |
| Unverifiziert | Konto ohne abgeschlossene Identitätsprüfung mit begrenzten Kontakt-, Upload- und Livestream-Rechten |
| Erweiterter Sicherheitsmodus | Freiwillige Verschärfung: nur verifizierte Kontakte, keine Links unverifizierter Konten, Bilder nur von verifizierten nach Antwort |
| Beweisschnappschuss | Automatisch bei einer Meldung gespeicherte Kopie der gemeldeten Inhaltsdaten mit Autor, Ziel und Zeitpunkt |
| Einspruchs-Token | Kurzlebiges JWT (30 Min.), das ein gesperrtes Konto nach korrektem Login für die Einspruchsansicht erhält |
| Sicherheitszentrale | Geschützter Arbeitsbereich für Moderator/Sicherheitsteam und Hauptadministration |
| „Für dich“ | Transparenter Feed-Mix aus Frische, Interaktion, Bonus für kleine Creator und Vielfalt; Alternative „Chronologisch“ ist immer verfügbar |

---

*Ende des Pflichtenhefts – YOULO Phase 1, Version 1.0.*

