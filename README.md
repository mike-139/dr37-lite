<p align="center"><img src="docs/logo.png" width="200" alt="DR-37 Lite"></p>

# DR-37 Lite

Preis und Verfügbarkeit einer Produktseite in **Home Assistant** beobachten –
ohne zusätzlichen Server, ohne Browser und **ohne automatisches Kaufen**.
Adresse eintragen, fertig: Die Integration erkennt Preis und Lagerstand selbst
und meldet Änderungen als Sensoren und Ereignisse, auf die du mit
Automationen reagierst.

Die große Schwester [DR-37](https://github.com/mike-139/dr37) ist ein eigener
Dienst mit Weboberfläche, Browser-Abruf und Kaufautomatik. DR-37 Lite ist die
schlanke Variante direkt in Home Assistant.

## Bitte vorher lesen

**Du benutzt DR-37 Lite auf eigene Verantwortung.**

**Keine Haftung, keine Garantie.** Weder für die Funktion noch für Fehler und
deren Folgen, insbesondere nicht für falsch erkannte Preise oder
Verfügbarkeiten, verpasste oder doppelte Meldungen und Nachteile durch
Sperren oder Beschränkungen beim Abruf von Webseiten.

**Nutzungsbedingungen der Webseiten sind deine Sache.** Viele Webseiten
schränken automatisierte Abrufe ein oder verbieten sie. Prüfe das für jede
Seite, die du einträgst, und wähle vernünftige Abstände (der kleinste
Wert ist 1 Minute, Standard 60; unter 5 Minuten ist das Risiko deutlich höher). Kurze Abstände und viele Artikel erhöhen das
Risiko, dass eine Webseite den Zugriff sperrt; zeigt der Status „Blockiert“,
wähle einen größeren Abstand. Beim Anlegen musst du bestätigen, dass du dafür verantwortlich bist.

**Bot-Prüfungen werden nie umgangen.** Zeigt eine Seite statt des Produkts
eine Prüfung (CAPTCHA, „Zugriff verweigert“), meldet die Integration „Blockiert“
und ändert nichts. Dann lässt sich diese Seite mit DR-37 Lite nicht
beobachten.

**Keine Umgehung von Schutzmaßnahmen.** Weder Proxys noch wechselnde Adressen,
kein Lösen von CAPTCHAs, keine Anmeldung und keine Konten. Lehnt eine Webseite
einen Abruf ab (zum Beispiel HTTP 403 oder 429), pausiert die Integration für
diese Webseite, statt es anders zu versuchen. Abrufe an dieselbe Webseite laufen
nacheinander mit mindestens 10 Sekunden Abstand. Der Abruf nutzt das Kennzeichen
eines üblichen Browsers (User-Agent), damit Seiten so ausgeliefert werden, wie
ein Besucher sie sieht; mehr Tarnung gibt es nicht.

**Keine Verbindung zu den beobachteten Webseiten.** DR-37 Lite ist ein
unabhängiges Projekt. Namen und Marken gehören ihren Inhabern; es gibt keine
Zusammenarbeit und keine Billigung durch eine Webseite oder einen Shop.

**Für die private Nutzung gedacht, kein Rechtsrat.** Dieser Text ersetzt keine
rechtliche Prüfung. Ob ein Abruf bei einer Webseite erlaubt ist, hängt von deren
Bedingungen und vom geltenden Recht ab, und das entscheidest du.

## Was sie kann

* Eine Adresse eintragen: Name, Prüfabstand und optional eine Preisgrenze in Euro. Beim
  Einrichten wird die Seite einmal abgerufen und du siehst, was gefunden wurde.
* Pro Artikel ein Gerät mit
  * **Preis** (Währung aus der Seite),
  * **Tiefstpreis** und **Höchstpreis** seit Beobachtungsbeginn (mit Zeitpunkt im Attribut `since`),
    (der Höchstpreis wird beim ersten Start nach dem Update einmal aus dem Verlauf von Home Assistant nachgetragen, soweit dort noch gespeichert),
  * **Differenz zur Preisgrenze** in Euro und in Prozent des aktuellen Preises: die Ersparnis (Grenze minus Preis, positiv). Beide Sensoren gibt es nur, solange eine Preisgrenze gesetzt ist und der Preis auf oder unter ihr liegt; liegt er darüber, sind sie ausgeblendet (Beispiel: Grenze 30, Preis 27 ergibt 3 Euro und 11,1 Prozent),
  * **Foto** (Bild der Produktseite, falls sie eines angibt),
  * **Verfügbar** (an/aus),
  * **Quelle** (In Ordnung, Blockiert, Nicht lesbar, Abruf fehlgeschlagen, …),
  * Knopf **Jetzt prüfen**,
  * Einstellungen direkt auf der Geräteseite: **Preisgrenze** (Zahlenfeld, 0 = keine Grenze), **Prüfabstand**
    (Zahlenfeld) und ein Schalter für die Anzeige in Home Assistant.
* Ereignisse `dr37_lite_event` mit `type`:
  * `price_drop` – der Preis ist gesunken,
  * `new_low` – der Preis liegt unter dem bisherigen Tiefstpreis (kommt zusätzlich zu `price_drop`),
  * `back_in_stock` / `out_of_stock` – Verfügbarkeit hat gewechselt,
  * `below_limit` – die Preisgrenze wurde erreicht oder unterschritten (und der Artikel ist nicht ausverkauft).
* **Benachrichtigung ohne Automation:** Beim Einrichten oder unter *Konfigurieren*
  wählst du bei „Benachrichtigen über“ einen vorhandenen Benachrichtigungsdienst
  (zum Beispiel dein Handy, `mobile_app_…`); mehrere sind möglich, etwa dein Handy und das deiner Frau. Bei Preissenkung (nur ohne Preisgrenze), Preisgrenze erreicht, wieder
  verfügbar und ausverkauft sendet die Integration dann selbst eine Nachricht mit
  Titel, Preisen und Adresse. Bei Diensten der Home-Assistant-App (`mobile_app_…`) öffnet
  das Tippen auf die Meldung direkt die Artikelseite. Leer lassen, wenn du nur Ereignisse oder eigene
  Automationen nutzen willst.
* **Anzeige in Home Assistant:** Mit „Zusätzlich in Home Assistant unter Benachrichtigungen anzeigen“ erscheint jede Meldung zusätzlich
  unter *Benachrichtigungen* in der Seitenleiste und bleibt dort, bis du sie wegklickst. Pro Artikel
  und Meldungsart steht nur die neueste. Funktioniert auch ohne gewählten Benachrichtigungsdienst.
* **Preisgrenze:** Du trägst einen Preis in Euro ein. Ist eine Preisgrenze gesetzt, gibt es
  keine Meldung bei normalen Preissenkungen, sondern nur, wenn der Preis die Grenze erreicht oder
  unterschreitet (und der Artikel nicht ausverkauft ist). Weiter gemeldet werden „wieder verfügbar“
  und „ausverkauft“; ist der Artikel wieder lieferbar und der Preis schon unter der Grenze, kommt nur
  die Meldung zur Preisgrenze. Das Ereignis `below_limit` kommt nur beim Unterschreiten und erst
  wieder, nachdem der Preis die Grenze zwischendurch überschritten hat. Die Ereignisse
  `dr37_lite_event` für eigene Automationen gibt es weiterhin für jede Art, auch `price_drop`.
  Ohne Preisgrenze wird wie bisher jede Preissenkung gemeldet.
* **Rücksicht auf Webseiten:** Abrufe an dieselbe Webseite laufen nacheinander mit
  mindestens 10 Sekunden Abstand, auch bei vielen Artikeln. Lehnt eine Webseite
  einen Abruf ab (zum Beispiel HTTP 429), ruft die Integration diese Webseite für
  die Dauer der Pause nicht mehr ab (Angabe der Webseite, sonst 30 Minuten). Der
  Status zeigt dann „Blockiert“ mit der restlichen Pause.
* **Drop-Zeitfenster:** Für einen Drop (Start zu einer bestimmten Zeit) kannst du beim Anlegen
  oder unter *Konfigurieren* ein Zeitfenster mit Beginn und Ende (Uhrzeit, deine Ortszeit) und einem
  kürzeren Abstand (1 bis 60 Minuten) eintragen. Ohne Datum gilt das Fenster jeden Tag, mit Datum nur an
  diesem Tag. Liegt das Ende vor dem Beginn, reicht es über Mitternacht. Nur im Fenster wird öfter geprüft,
  danach gilt wieder der normale Abstand. Am Anfang und am Ende des Fensters wird sofort geprüft. Das
  belastet die Webseite viel weniger als dauerhaft kurze Abstände; die Pause nach einer Ablehnung gilt auch im Fenster.
* **Einstellungen auf der Geräteseite:** Preisgrenze, Prüfabstand und die Anzeige in Home Assistant lassen sich
  direkt am Gerät ändern (Bereich „Konfiguration“). Die Änderung gilt sofort, ohne Neuladen und ohne
  zusätzlichen Abruf. Der neue Prüfabstand läuft ab dem Zeitpunkt der Änderung. Alles Weitere (Benachrichtigungsdienste,
  Drop-Zeitfenster) steht unter *Konfigurieren*.
* **Alle jetzt prüfen:** Die Aktion `dr37_lite.check_all` ruft alle Artikel sofort
  ab. Du kannst sie als Knopf im Dashboard (Tippen-Aktion) oder in einem Skript
  nutzen. Die Pause nach einer Ablehnung bleibt dabei bestehen.
* **Testmeldung:** Die Aktion `dr37_lite.test_notification` sendet eine Beispielmeldung
  über die beim Artikel gewählten Benachrichtigungsdienste. Tippen auf die Meldung
  öffnet die Artikelseite. So lässt sich der ganze Weg prüfen, ohne auf eine
  Preisänderung zu warten.
* **Letzte Prüfung:** Der Diagnose-Sensor „Letzte Prüfung“ zeigt, wann zuletzt abgerufen
  wurde, auch wenn sich der Preis nicht geändert hat.
* Die erste Messung und Zeiten, in denen die Seite nicht lesbar war, lösen nie ein Ereignis aus.

## Was sie nicht kann

* **Kein Kaufen, kein Warenkorb, keine Anmeldung in Shops.**
* **Kein Browser.** Es zählt, was die Seite beim einfachen Abruf im HTML
  mitliefert (schema.org-Daten als JSON-LD oder Microdata, Meta-Angaben und die
  Aufbauten einiger verbreiteter Shopsysteme). Seiten, die Preise erst per
  JavaScript nachladen, oder Seiten mit Bot-Prüfung bleiben „nicht lesbar“
  bzw. „blockiert“. Dafür ist DR-37 mit Browser-Abruf gedacht.

## Installation

Über [HACS](https://hacs.xyz): *Benutzerdefinierte Repositories* →
`https://github.com/mike-139/dr37-lite`, Kategorie *Integration*. Herunterladen,
Home Assistant neu starten, dann *Einstellungen → Geräte & Dienste →
Integration hinzufügen → DR-37 Lite*.

Benötigt Home Assistant 2026.9.0 oder neuer.

## Beispiel: eigene Automation bei erreichter Preisgrenze

Das brauchst du nur, wenn du mehr willst als die eingebaute Benachrichtigung.

```yaml
automation:
  - alias: Preisgrenze erreicht
    triggers:
      - trigger: event
        event_type: dr37_lite_event
        event_data:
          type: below_limit
    actions:
      - action: notify.notify
        data:
          title: "{{ trigger.event.data.name }}"
          message: "Jetzt {{ trigger.event.data.price }} {{ trigger.event.data.currency }}"
```

## Sicherheit

Es werden nur öffentliche `https://`-Adressen abgerufen (auch Weiterleitungen
werden einzeln geprüft); Adressen im Heimnetz sind gesperrt. Was geprüft
wurde (Abhängigkeiten, TLS, Checkliste) und was nicht, steht in
[docs/sicherheit.md](docs/sicherheit.md), Meldewege in [SECURITY.md](SECURITY.md).

## Spenden

DR-37 Lite ist kostenlos. Wenn es dir nützt: <https://buymeacoffee.com/mike139>

## Lizenz

[GNU AGPL v3 oder neuer](LICENSE).
