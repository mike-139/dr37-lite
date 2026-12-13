"""Optionale Benachrichtigung ueber einen vorhandenen Dienst des Bereichs notify."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    EVENT_BACK_IN_STOCK,
    EVENT_BELOW_LIMIT,
    EVENT_NEW_LOW,
    EVENT_OUT_OF_STOCK,
    EVENT_PRICE_DROP,
)

_LOGGER = logging.getLogger(__name__)

# Dienste, die keine einfache Textnachricht annehmen (sie brauchen eine Zielentitaet)
_AUSGENOMMEN = {"send_message"}


def dienste(hass: HomeAssistant) -> list[str]:
    """Namen der vorhandenen Benachrichtigungsdienste (ohne Bereichsnamen)."""
    vorhanden = hass.services.async_services().get("notify", {})
    return sorted(n for n in vorhanden if n not in _AUSGENOMMEN)


def _preis(wert: Any, waehrung: str | None, de: bool) -> str:
    if wert is None:
        return "-"
    text = f"{float(wert):.2f}"
    if de:
        text = text.replace(".", ",")
    return f"{text} {waehrung or 'EUR'}"


def text(art: str, d: dict[str, Any], de: bool) -> tuple[str, str]:
    """Titel und Nachricht zu einem Ereignis (deutsch oder englisch)."""
    name = d.get("name") or ""
    w = d.get("currency")
    neu = _preis(d.get("price"), w, de)
    alt = _preis(d.get("previous_price"), w, de)
    grenze = _preis(d.get("limit"), w, de)
    if art == EVENT_PRICE_DROP:
        titel = f"Preis gesunken: {name}" if de else f"Price dropped: {name}"
        zeile = f"{alt} -> {neu}"
    elif art == EVENT_NEW_LOW:
        titel = f"Neuer Tiefstpreis: {name}" if de else f"New lowest price: {name}"
        zeile = f"{alt} -> {neu}"
    elif art == EVENT_BELOW_LIMIT:
        titel = f"Preisgrenze erreicht: {name}" if de else f"Price limit reached: {name}"
        zeile = (f"Preis {neu} (Grenze {grenze})" if de else f"Price {neu} (limit {grenze})")
    elif art == EVENT_BACK_IN_STOCK:
        titel = f"Wieder verfügbar: {name}" if de else f"Back in stock: {name}"
        zeile = f"Preis {neu}" if de else f"Price {neu}"
    elif art == EVENT_OUT_OF_STOCK:
        titel = f"Ausverkauft: {name}" if de else f"Out of stock: {name}"
        zeile = f"Zuletzt {neu}" if de else f"Last price {neu}"
    else:
        titel, zeile = name, art
    url = d.get("url")
    return titel, f"{zeile}\n{url}" if url else zeile


async def senden(hass: HomeAssistant, dienst: str, art: str, daten: dict[str, Any]) -> None:
    de = str(hass.config.language or "").lower().startswith("de")
    titel, nachricht = text(art, daten, de)
    daten_aufruf: dict[str, Any] = {"title": titel, "message": nachricht}
    url = daten.get("url")
    if url and dienst.startswith("mobile_app_"):
        # Companion-App: Tippen oeffnet die Artikelseite (iOS: url, Android: clickAction)
        daten_aufruf["data"] = {"url": url, "clickAction": url}
    try:
        await hass.services.async_call("notify", dienst, daten_aufruf, blocking=True)
    except Exception as err:  # Dienst weg oder fehlerhaft: Beobachtung laeuft weiter
        _LOGGER.warning("Benachrichtigung ueber notify.%s fehlgeschlagen: %s", dienst, type(err).__name__)


def anzeigen(hass: HomeAssistant, entry_id: str, art: str, daten: dict[str, Any]) -> None:
    """Meldung unter Benachrichtigungen in der Seitenleiste von Home Assistant (bleibt bis zum Wegklicken)."""
    de = str(hass.config.language or "").lower().startswith("de")
    titel, nachricht = text(art, daten, de)
    url = daten.get("url")
    if url:
        nachricht = nachricht.replace(url, f"[{'Artikelseite öffnen' if de else 'Open item page'}]({url})")
    persistent_notification.async_create(
        hass, nachricht, title=titel, notification_id=f"{DOMAIN}_{entry_id}_{art}")
