# Sicherheit

[English](SECURITY.md) | Deutsch

## Schwachstelle melden

Bitte **nicht** als öffentliches Issue. Nutze auf GitHub unter *Security →
Report a vulnerability* (Private Vulnerability Reporting) dieses Repositorys.
Schreib dazu, welche Version betroffen ist und wie sich das Problem
nachvollziehen lässt. DR-37 Lite ist ein Hobbyprojekt ohne Garantie.

## Unterstützte Versionen

Nur das jeweils neueste Release bekommt Korrekturen.

## Was DR-37 Lite absichert

* Abrufe nur zu öffentlichen `https://`-Adressen, auch bei Weiterleitungen (Schutz vor Zugriffen aufs Heimnetz).
* Keine Zugangsdaten in Adressen, keine Anmeldung bei Shops, keine gespeicherten Geheimnisse.
* Begrenzte Seitengröße und Wartezeit beim Abruf.
* Bot-Prüfungen werden nie umgangen.

## Restrisiko

Zwischen Namensauflösung und Verbindung liegt ein kurzes Zeitfenster
(DNS-Rebinding).
