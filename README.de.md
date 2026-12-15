<p align="center"><img src="docs/logo.png" width="200" alt="DR-37 Lite"></p>

# DR-37 Lite

[English](README.md) | Deutsch

## Spenden

DR-37 Lite ist kostenlos. Wenn es dir nützt, freue ich mich über einen Kaffee:

[![Buy Me A Coffee](https://cdn.buymeacoffee.com/buttons/default-blue.png)](https://buymeacoffee.com/mike139)

## Worum es geht

DR-37 Lite beobachtet Preis und Verfügbarkeit einer Produktseite direkt in
Home Assistant. Du brauchst dafür keinen extra Server und keinen Browser, und
gekauft wird nie etwas. Du trägst die Adresse ein, die Integration liest Preis
und Lagerstand selbst aus und legt Sensoren und Ereignisse an, auf die du mit
Automationen reagieren kannst.

Das große Gegenstück ist [DR-37](https://github.com/mike-139/dr37), ein eigener
Dienst mit Weboberfläche, Browser-Abruf und Kaufautomatik. DR-37 Lite ist die
kleine Variante für Home Assistant.

## Bitte zuerst lesen

Du nutzt DR-37 Lite auf eigene Verantwortung.

Es gibt keine Garantie und keine Haftung, weder für die Funktion noch für
Fehler und deren Folgen. Das gilt auch für falsch erkannte Preise oder
Verfügbarkeiten und für verpasste oder doppelte Meldungen.

Sperren durch Webseiten oder Shops, etwa eine Sperre deiner IP-Adresse wegen
zu vieler Abrufe, gehen allein auf deine Verantwortung.
Dafür haftet niemand außer dir.

Die Nutzungsbedingungen der Webseiten musst du selbst prüfen. Viele Seiten
schränken automatische Abrufe ein oder verbieten sie. Schau dir das bei jeder
Seite an, die du einträgst. Wähle auch keine zu kurzen Abstände: Der kleinste
Wert ist 1 Minute, der Standard 60. Unter 5 Minuten wird eine Sperre deutlich
wahrscheinlicher, ebenso bei vielen Artikeln. Zeigt der Status „Blockiert“,
nimm einen größeren Abstand. Beim Anlegen bestätigst du, dass du dafür
verantwortlich bist.

Bot-Prüfungen werden nicht umgangen. Zeigt eine Seite statt des Produkts eine
Prüfung (CAPTCHA, „Zugriff verweigert“), meldet die Integration „Blockiert“ und
ändert nichts. Diese Seite lässt sich dann mit DR-37 Lite nicht beobachten.

Es gibt auch sonst keine Umgehung von Schutzmaßnahmen: keine Proxys, keine
wechselnden Adressen, kein Lösen von CAPTCHAs, keine Anmeldung, keine Konten.
Lehnt eine Webseite einen Abruf ab (zum Beispiel mit HTTP 403 oder 429),
pausiert die Integration für diese Webseite und versucht es nicht anders.
Abrufe an dieselbe Webseite laufen nacheinander, mit mindestens 10 Sekunden
Abstand. Als Kennzeichen (User-Agent) nutzt der Abruf das eines üblichen
Browsers, damit die Seite so ausgeliefert wird, wie ein Besucher sie sieht.
Weiter verstellt sich nichts.

DR-37 Lite ist ein unabhängiges Projekt. Namen und Marken gehören ihren
Inhabern. Es gibt keine Zusammenarbeit mit den beobachteten Webseiten oder
Shops und keine Billigung durch sie.

Gedacht ist die Integration für den privaten Gebrauch.

Ob ein Abruf erlaubt ist, hängt von den Bedingungen der Webseite und vom
geltenden Recht ab. Das zu prüfen liegt in der Verantwortung des Benutzers. Vor
dem Anlegen eines Artikels bestätigst du deshalb, dass du für die Einhaltung
der Bedingungen der jeweiligen Webseite verantwortlich bist.

## Was sie kann

Beim Anlegen gibst du Adresse, Name, Prüfabstand und optional eine Preisgrenze
in Euro an. Die Seite wird einmal abgerufen, und du siehst gleich, was gefunden
wurde.

Pro Artikel entsteht ein Gerät mit diesen Einträgen:

* Preis, mit der Währung aus der Seite
* Tiefstpreis und Höchstpreis seit Beginn der Beobachtung, der Zeitpunkt steht
  im Attribut `since`. Den Höchstpreis trägt die Integration beim ersten Start
  nach dem Update einmal aus dem Verlauf von Home Assistant nach, soweit dort
  noch etwas gespeichert ist.
* Ersparnis in Euro und in Prozent des aktuellen Preises (Grenze minus Preis,
  also positiv). Beide Sensoren gibt es nur, solange eine Preisgrenze gesetzt ist
  und der Preis auf oder unter ihr liegt. Liegt er darüber, sind sie
  ausgeblendet. Beispiel: Grenze 30, Preis 27 ergibt 3 Euro und 11,1 Prozent.
* Foto, falls die Produktseite ein Bild angibt
* Verfügbar (an oder aus)
* Quelle (In Ordnung, Blockiert, Nicht lesbar, Abruf fehlgeschlagen und so weiter)
* ein Knopf „Jetzt prüfen“
* Einstellungen direkt auf der Geräteseite: Preisgrenze (Zahlenfeld, 0 heißt
  keine Grenze), Prüfabstand (Zahlenfeld) und ein Schalter für die Anzeige in
  Home Assistant

### Ereignisse

Die Integration löst `dr37_lite_event` aus, das Feld `type` sagt, worum es geht:

* `price_drop`: der Preis ist gesunken
* `new_low`: der Preis liegt unter dem bisherigen Tiefstpreis (kommt zusätzlich
  zu `price_drop`)
* `back_in_stock` und `out_of_stock`: die Verfügbarkeit hat gewechselt
* `below_limit`: die Preisgrenze wurde erreicht oder unterschritten, und der
  Artikel ist nicht ausverkauft

Die erste Messung und Zeiten, in denen die Seite nicht lesbar war, lösen nie ein
Ereignis aus.

### Benachrichtigungen

Du kannst dir Meldungen ohne eigene Automation schicken lassen. Wähle beim
Einrichten oder unter *Konfigurieren* bei „Benachrichtigen über“ einen
vorhandenen Benachrichtigungsdienst, zum Beispiel dein Handy (`mobile_app_…`).
Du kannst mehrere wählen. Gesendet wird bei Preissenkung (nur ohne Preisgrenze),
bei erreichter Preisgrenze, wenn der Artikel wieder verfügbar ist und wenn er
ausverkauft ist. Die Nachricht enthält Titel, Preise und Adresse. Bei Diensten
der Home-Assistant-App öffnet ein Tipp auf die Meldung die Artikelseite. Lass
das Feld leer, wenn du nur die Ereignisse oder eigene Automationen nutzen willst.

Mit „Zusätzlich in Benachrichtigungen anzeigen“ erscheint
jede Meldung auch in der Seitenleiste unter *Benachrichtigungen* und bleibt
dort, bis du sie wegklickst. Pro Artikel und Meldungsart steht nur die
neueste. Das geht auch ohne gewählten Benachrichtigungsdienst.

Die Aktion `dr37_lite.test_notification` schickt eine Beispielmeldung über die
beim Artikel gewählten Dienste. Damit prüfst du den ganzen Weg, ohne auf eine
Preisänderung zu warten.

### Preisgrenze

Ist eine Preisgrenze gesetzt, meldet die Integration normale Preissenkungen
nicht mehr, sondern erst, wenn der Preis die Grenze erreicht oder
unterschreitet (und der Artikel nicht ausverkauft ist). „Wieder verfügbar“ und
„ausverkauft“ kommen weiterhin. Ist der Artikel wieder lieferbar und der Preis
liegt schon unter der Grenze, kommt nur die Meldung zur Preisgrenze.

Das Ereignis `below_limit` kommt nur beim Unterschreiten, und erst wieder, wenn
der Preis die Grenze zwischendurch überschritten hat. Die Ereignisse für eigene
Automationen gibt es weiter für jede Art, auch `price_drop`. Ohne Preisgrenze
wird jede Preissenkung gemeldet.

### Rücksicht auf die Webseiten

Abrufe an dieselbe Webseite laufen nacheinander mit mindestens 10 Sekunden
Abstand, auch bei vielen Artikeln. Lehnt eine Webseite einen Abruf ab (etwa mit
HTTP 429), ruft die Integration sie für die Dauer der Pause nicht mehr ab. Die
Dauer richtet sich nach der Angabe der Webseite, sonst sind es 30 Minuten. Der
Status zeigt dann „Blockiert“ mit der restlichen Pause.

### Drop-Zeitfenster

Für einen Drop, der zu einer bestimmten Zeit startet, kannst du beim Anlegen
oder unter *Konfigurieren* ein Zeitfenster eintragen: Beginn und Ende (Uhrzeit
in deiner Ortszeit) und einen kürzeren Abstand von 1 bis 60 Minuten. Ohne Datum
gilt das Fenster jeden Tag, mit Datum nur an diesem Tag. Liegt das Ende vor dem
Beginn, reicht das Fenster über Mitternacht.

Nur im Fenster wird öfter geprüft, danach gilt wieder der normale Abstand. Am
Anfang und am Ende des Fensters wird sofort geprüft. Das belastet die Webseite
viel weniger als dauerhaft kurze Abstände. Die Pause nach einer Ablehnung gilt
auch im Fenster.

### Einstellungen am Gerät

Preisgrenze, Prüfabstand und die Anzeige in Home Assistant änderst du direkt am
Gerät (Bereich „Konfiguration“). Die Änderung gilt sofort, ohne Neuladen und
ohne zusätzlichen Abruf. Ein neuer Prüfabstand läuft ab dem Zeitpunkt der
Änderung. Alles andere, also Benachrichtigungsdienste und Drop-Zeitfenster,
findest du unter *Konfigurieren*.

### Weitere Aktionen und Sensoren

* `dr37_lite.check_all` ruft alle Artikel sofort ab. Du kannst die Aktion als
  Knopf im Dashboard (Tippen-Aktion) oder in einem Skript nutzen. Die Pause nach
  einer Ablehnung bleibt dabei bestehen.
* Der Diagnose-Sensor „Letzte Prüfung“ zeigt, wann zuletzt abgerufen wurde, auch
  wenn sich der Preis nicht geändert hat.

## Was sie nicht kann

* Sie kauft nichts, kennt keinen Warenkorb und meldet sich in keinem Shop an.
* Sie hat keinen Browser. Es zählt nur, was die Seite beim einfachen Abruf im HTML
  mitliefert: schema.org-Daten (JSON-LD oder Microdata), Meta-Angaben und die
  Aufbauten einiger verbreiteter Shopsysteme. Seiten, die Preise erst per
  JavaScript nachladen, bleiben „nicht lesbar“, Seiten mit Bot-Prüfung
  „blockiert“. Dafür gibt es DR-37 mit Browser-Abruf.

## Installation

**Ab Home Assistant 2026.11 (Marketplace):** Öffne *Einstellungen → Marketplace*
und wähle „Über Link hinzufügen“. Füge diese Adresse ein, wähle die Version und
installiere:

`https://github.com/mike-139/dr37-lite`

Für eigene Repository-Einträge verlangt der Marketplace eine GitHub-Verbindung.
Danach unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* „DR-37
Lite“ wählen.

**Ältere Versionen (HACS):** In [HACS](https://hacs.xyz) *Benutzerdefinierte
Repositories* öffnen, dieselbe Adresse eintragen und als Kategorie *Integration*
wählen. Dann herunterladen, Home Assistant neu starten und wie oben „DR-37 Lite“
hinzufügen.

Voraussetzung ist Home Assistant 2026.9.0 oder neuer.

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

Abgerufen werden nur öffentliche `https://`-Adressen. Auch Weiterleitungen
werden einzeln geprüft, Adressen im Heimnetz sind gesperrt. Was geprüft wurde
(Abhängigkeiten, TLS, Checkliste) und was nicht, steht in
[docs/sicherheit.de.md](docs/sicherheit.de.md). Meldewege findest du in
[SECURITY.de.md](SECURITY.de.md).

## Lizenz

[GNU AGPL v3 oder neuer](LICENSE)
