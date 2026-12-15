# Sicherheit von DR-37 Lite

[English](sicherheit.md) | Deutsch

Stand: 0.3.9. Diese Seite beschreibt, was geprueft wurde und was nicht. Sie ist keine Zertifizierung und kein
Konformitaetsnachweis. Das BSI zertifiziert Produkte nur in eigenen Verfahren, DR-37 Lite durchlaeuft keines.

## 1. Schwachstellen in Abhaengigkeiten (CVE)

- Ausgeliefert wird nur eine Abhaengigkeit: `beautifulsoup4` (mit `soupsieve`). Alles andere stellt Home Assistant.
- `requirements.txt` enthaelt diese Pakete mit Hashes. Die CI prueft sie bei jedem Push und woechentlich mit
  `pip-audit`. Ein Fund laesst den Lauf fehlschlagen.
- `requirements-test.txt` ist nur die Testumgebung (Home Assistant 2026.10 unter Python 3.14, mit Hashes). Sie wird
  mit geprueft, ein Fund dort ist ein Hinweis, kein Fehler: Die Pakete werden nicht ausgeliefert. Home Assistant
  pinnt Pillow auf einen Stand mit bekannten Luecken; `requirements-test-ersatz.txt` erzwingt dafuer in den
  Pruefreihen einen neueren Stand. Offen bleiben Meldungen zu `orjson`, fuer die es noch keine korrigierte Version
  gibt (Stand 2026-12-11). Im Betrieb laeuft Home Assistant mit seinen eigenen Paketen, halte es aktuell.
- Dependabot meldet Updates fuer pip und GitHub Actions woechentlich.

## 2. Kryptografie (BSI TR-02102-2, TLS)

Die TR-02102-2 (Ausgabe 2026-01) bevorzugt TLS 1.3 und laesst TLS 1.2 nur befristet zu. Umsetzung:

| Punkt | Umsetzung | Pruefung |
|---|---|---|
| Nur verschluesselt | Nur `https://`, auch bei Weiterleitungen (jede wird neu geprueft) | `tests/test_netzschutz.py` |
| Mindestversion | TLS 1.2, TLS 1.3 wird angeboten und bevorzugt | `tests/test_tls.py` |
| Zertifikat | Zertifikat und Rechnername werden immer geprueft, kein Abschalten im Code | `tests/test_tls.py` |
| Cipher-Suites | Standardliste von Home Assistant, nicht von DR-37 Lite veraendert | nicht eigens geprueft |

Grenzen: Die Cipher-Suites bestimmt Home Assistant mit der Python-/OpenSSL-Version deines Systems. Ob jede
ausgehandelte Suite die TR-02102-2 erfuellt, haengt davon und vom Server der Gegenseite ab. Das ist hier nicht
nachgewiesen. Eine Vorgabe fuer Post-Quanten-Verfahren setzt Lite nicht selbst um.

## 3. Checkliste zur sicheren Softwareentwicklung (Themen des Bausteins CON.8)

Die offizielle Anforderungsliste von CON.8 konnte ich nicht abrufen. Die Punkte unten sind deshalb eine eigene
Checkliste zu den ueblichen Themen des Bausteins, ohne Anforderungsnummern. Eine Erfuellung des Bausteins wird
damit nicht behauptet.

| Thema | Stand |
|---|---|
| Versionskontrolle mit nachvollziehbarer Historie | Ja (Git, GitHub) |
| Automatisierte Tests bei jedem Push | Ja (Tests, hassfest, HACS-Pruefung) |
| Abhaengigkeiten festgelegt und geprueft | Ja (Hashes, pip-audit, Dependabot) |
| Eingaben pruefen | Ja (Adresse formal, Namensaufloesung, nur oeffentliche Ziele) |
| Schutz vor Zugriffen auf das eigene Netz (SSRF) | Ja (private, lokale und Link-Local-Ziele gesperrt, auch nach Weiterleitung) |
| Begrenzung von Groesse, Zeit, Weiterleitungen | Ja (Seite 5 MB, Bild 3 MB, 30 s, 5 Weiterleitungen) |
| Produktbild | Gleiche Pruefungen wie die Seite (nur oeffentliche https-Ziele, jede Weiterleitung einzeln), nur Bildtypen ohne Skripte (kein SVG) |
| Verlauf | Liest nur den Verlauf des eigenen Preis-Sensors aus dem Recorder, keine Schreibzugriffe, keine Verbindung nach aussen |
| Diagnose-Download | Adresse, Produktname, Bildadresse und Benachrichtigungsdienste geschwaerzt |
| Keine Zugangsdaten gespeichert | Ja (Lite meldet sich nirgends an) |
| Fehlerbehandlung ohne Datenabfluss | Ja (Meldungen enthalten keine Seiteninhalte) |
| Pruefung durch eine zweite Person | Nein (Einzelentwickler) |
| Bedrohungsanalyse | Nur dieser Abschnitt, keine formale Analyse |
| Statische Code-Analyse (SAST) | Nein |
| Signierte Releases | Nein |

## Meldung von Schwachstellen

Siehe `SECURITY.de.md`.
