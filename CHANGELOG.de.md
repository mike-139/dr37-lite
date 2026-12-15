# Änderungen

[English](CHANGELOG.md) | Deutsch

## 0.3.9

- Die Oberfläche ist jetzt auch auf Englisch vollständig: Der Bestätigungsdialog zeigt bei „Available“ „Yes“ und „No“ statt „ja“ und „nein“, das Gerätemodell heißt „Product page“, der Titel des Bestätigungsdialogs „Product found“, und die Fehlermeldung der Aktion `dr37_lite.test_notification` kommt aus den Übersetzungen (deutsch und englisch). Die Sprache richtet sich nach der Spracheinstellung von Home Assistant.
- Dokumentation: README, Änderungen, Sicherheitsseite und Meldeweg gibt es jetzt auf Englisch (Hauptdateien) und auf Deutsch (Dateien mit `.de`). Der Spendenabschnitt steht in der README ganz oben. Der Text der Release-Notizen kommt ab jetzt aus der englischen Änderungsdatei.

## 0.3.8

- Der Schalter heißt jetzt „Zusätzlich in Benachrichtigungen anzeigen“ (englisch „Also show in Notifications“), im Einrichtungsdialog, unter *Konfigurieren* und am Gerät. Bestehende Artikel behalten ihre bisherige Entitäts-ID, nur die angezeigte Beschriftung ändert sich; neu angelegte Artikel erhalten die ID mit dem neuen Namen.

## 0.3.7

- Differenz zur Preisgrenze (Euro und Prozent) ist jetzt die Ersparnis: Preisgrenze minus Preis, positiv, Prozent bezogen auf den aktuellen Preis (Grenze 1000, Preis 900 ergibt 100 Euro und 11,1 Prozent). Beide Sensoren gibt es nur, solange eine Preisgrenze gesetzt ist und der Preis auf oder unter ihr liegt; liegt der Preis darüber, werden sie ausgeblendet und erscheinen wieder, sobald er darunter fällt. Bisher zeigten sie auch über der Grenze einen Wert (negativ). Wer die Sensoren in Dashboards oder Automationen benutzt: Das Vorzeichen ist umgekehrt.

## 0.3.6

- Höchstpreis: Beim ersten Start nach dem Update wird der höchste Preis einmal aus dem Verlauf des Preis-Sensors in Home Assistant (Recorder) nachgetragen, wenn er höher ist als der bisher gespeicherte. Vorher begann der Höchstpreis erst mit der ersten Prüfung nach dem Update auf 0.3.3. Der Verlauf reicht so weit, wie Home Assistant ihn aufhebt (Standard 10 Tage); ohne Recorder oder bei leerem Verlauf ändert sich nichts. Die Integration liest den Verlauf nur.

## 0.3.5

- Neuer Sensor **Differenz zur Preisgrenze in Prozent** (Preis minus Grenze, geteilt durch den aktuellen Preis; Preis 30 und Grenze 27 ergibt 10 Prozent).
- Beide Differenz-Sensoren (Euro und Prozent) gibt es nur noch, solange eine Preisgrenze gesetzt ist. Stellst du die Preisgrenze auf 0, werden sie entfernt, mit neuer Grenze erscheinen sie wieder, ohne Neuladen. Beim Update verschwindet der bisherige Differenz-Sensor bei Artikeln ohne Preisgrenze.

## 0.3.4

- Foto: Seiten ohne Bildangabe in den Seitendaten (weder JSON-LD noch `og:image`) werden jetzt über ihr Hauptbild-Element gelesen (`id="landingImage"`, zuerst die große Angabe, sonst die normale). Seitendaten haben weiter Vorrang, der Abruf bleibt gleich geschützt.

## 0.3.3

- Neue Sensoren am Artikel: **Höchstpreis** (mit Zeitpunkt) und **Differenz zur Preisgrenze** (Preis minus Grenze; ohne Preisgrenze ohne Wert). Der Höchstpreis beginnt bei bestehenden Artikeln mit dem Preis der ersten Prüfung nach dem Update, ein früherer Verlauf ist nicht gespeichert.
- Neues Ereignis `new_low`, wenn der Preis unter den bisherigen Tiefstpreis fällt (nicht bei der ersten Messung). Es kommt zusätzlich zu `price_drop`. In Benachrichtigungen ersetzt „Neuer Tiefstpreis“ die Meldung „Preis gesunken“, wenn beides zutrifft; mit Preisgrenze gibt es wie bisher keine Meldung bei normalen Preissenkungen.
- Neue Bild-Entität **Foto** mit dem Bild der Produktseite (aus den Seitendaten). Das Bild wird mit denselben Schutzprüfungen geladen wie die Seite (nur öffentliche https-Ziele, jede Weiterleitung einzeln geprüft, höchstens 3 MB, nur JPEG, PNG, WebP, GIF und AVIF, kein SVG) und nicht abgerufen, solange die Pause nach einer Ablehnung gilt.
- Diagnose-Download am Gerät: Zustand, Einstellungen und Restdauer der Pause, ohne Adresse, Produktnamen und Benachrichtigungsdienste.

## 0.3.2

- „Verfügbar“ zeigt jetzt „Ja“ und „Nein“ statt „Ein“ und „Aus“ (englisch „Yes“ und „No“). Der interne Zustand bleibt `on` und `off`, Automationen und Verlauf ändern sich nicht.

## 0.3.1

- Fehlerbehebung: Wurde am Gerät eine Einstellung geändert (zum Beispiel die Preisgrenze), startete der Zeitgeber für die nächste Prüfung neu und die Prüfung verschob sich. Jetzt wird er nur noch neu gestartet, wenn sich der Prüfabstand wirklich ändert.

## 0.3.0

Achtung, einige Entitäten ändern sich (siehe unten).

- Die Prozent-Funktion entfällt. Es gibt nur noch die Preisgrenze als Preis in Euro. Ein gespeicherter Prozentwert wird beim Start entfernt; wer nur Prozent eingestellt hatte, hat danach keine Preisgrenze mehr.
- Ist eine Preisgrenze gesetzt, kommen keine Meldungen mehr bei normalen Preissenkungen, sondern nur noch bei Erreichen der Preisgrenze sowie „wieder verfügbar“ und „ausverkauft“. Ist ein Artikel wieder lieferbar und der Preis schon unter der Grenze, kommt nur die Meldung zur Preisgrenze. Die Ereignisse `dr37_lite_event` bleiben unverändert; Artikel ohne Preisgrenze verhalten sich wie bisher.
- Preisgrenze und Prüfabstand sind jetzt Zahlenfelder am Gerät (Bereich „Konfiguration“), die Anzeige in Home Assistant ein Schalter. Änderungen gelten sofort, ohne Neuladen und ohne zusätzlichen Abruf. Bei der Preisgrenze bedeutet 0: keine Grenze.
- Entfallen sind die Sensoren „Preisgrenze“, „Zielpreis“, „Preisverfall (Prozent)“ und „Prüfabstand“ (ersetzt durch die Zahlenfelder, mit neuen Entitäts-IDs `number.…`). Das Attribut `start_price` und das Feld `start_price` im Ereignis entfallen. Die alten Entitäten werden beim Start aus der Registry entfernt; Automationen, die sie nutzen, müssen angepasst werden.
- Drop-Zeitfenster: Beginn und Ende sind jetzt Uhrzeiten, dazu gibt es ein optionales Datum. Ohne Datum gilt das Fenster täglich, mit Datum einmalig; liegt das Ende vor dem Beginn, reicht es über Mitternacht. Bestehende Fenster werden beim Start umgewandelt und bleiben einmalig.
- Texte: „Zusätzlich in Home Assistant unter Benachrichtigungen anzeigen“, „Prüfen im Zeitfenster alle (Minuten)“, Hinweis zur Pause nach Ablehnung entfernt.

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
