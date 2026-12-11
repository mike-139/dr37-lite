# Änderungen

## 0.2.5

- Neue Sensoren am Artikel: „Preisgrenze“ (wirksamer Wert, berechnet aus Zielpreis und Prozent vom Startpreis, mit Attributen zur Herkunft) sowie unter Diagnose „Zielpreis“ und „Preisverfall (Prozent)“.

## 0.2.4

- Neu: Drop-Zeitfenster. Für einen Drop lässt sich ein Zeitfenster mit Beginn, Ende und kürzerem Prüfabstand (1 bis 60 Minuten) eintragen. Nur dort wird öfter geprüft; am Anfang und am Ende wird sofort geprüft.
- Der kleinste Prüfabstand ist jetzt 1 Minute (vorher 5), mit deutlicher Warnung vor erhöhtem Sperrrisiko. Für kurze Zeiträume ist das Drop-Zeitfenster die bessere Wahl.
- Die Pause nach einer Ablehnung durch eine Webseite gilt auch im Zeitfenster.
- Erweiterter Rechtshinweis im README.

## 0.2.3

- Neu: Meldungen lassen sich zusätzlich unter Benachrichtigungen in der Seitenleiste von Home Assistant anzeigen (Häkchen „In Home Assistant anzeigen“ beim Anlegen und unter Konfigurieren). Sie bleiben dort, bis man sie wegklickt, und enthalten einen Link zur Artikelseite.
- Prüfreihen laufen jetzt unter Python 3.14 mit Home Assistant 2026.10.

## 0.2.2

- Neuer Sensor „Letzte Prüfung“ (Diagnose): zeigt, wann zuletzt abgerufen wurde, auch wenn sich der Preis nicht geändert hat.
- Neue Aktion `dr37_lite.test_notification`: sendet eine Beispielmeldung über die gewählten Benachrichtigungsdienste.

## 0.2.1

- Tippen auf die Handy-Meldung öffnet die Artikelseite.

## 0.2.0

- Abrufe an dieselbe Webseite laufen nacheinander mit Mindestabstand; nach einer Ablehnung pausiert die Integration für diese Webseite.
- Preisgrenze auch als Prozent unter dem Startpreis.
- Neue Aktion `dr37_lite.check_all`: alle Artikel sofort prüfen.

## 0.1.x

- Benachrichtigung ohne eigene Automation, mehrere Dienste wählbar.
- Meldung und Wartezeit bei abgelehntem Abruf (HTTP 429), Protokolleintrag bei Ablehnung.
- Sensor „Prüfabstand“, Warnhinweis am Abstandsfeld, Geräte und Entitäten mit Vorsatz „DR37-Lite“.
- Sicherheit: TLS-Prüfungen, Abhängigkeiten mit Hashes, `pip-audit` in der CI, Dependabot.

## 0.1.0

- Erste Version: Preis und Verfügbarkeit einer Produktseite in Home Assistant beobachten.
