"""DR-37 Lite - Preis und Verfuegbarkeit einer Produktseite beobachten."""
from __future__ import annotations

import asyncio

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util
from homeassistant.helpers.typing import ConfigType

from . import benachrichtigung
from .const import DOMAIN, EVENT_PRICE_DROP
from .coordinator import Dr37LiteCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = ["sensor", "binary_sensor", "button"]

type Dr37LiteConfigEntry = ConfigEntry[Dr37LiteCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def _alle_pruefen(_call: ServiceCall) -> None:
        coordinators = [e.runtime_data for e in hass.config_entries.async_loaded_entries(DOMAIN)]
        await asyncio.gather(*(c.async_refresh() for c in coordinators))

    async def _testmeldung(_call: ServiceCall) -> None:
        """Beispielmeldung ueber die gewaehlten Dienste, mit echter Artikeladresse."""
        gesendet = 0
        for e in hass.config_entries.async_loaded_entries(DOMAIN):
            c = e.runtime_data
            preis = c.data.price
            daten = {
                "name": f"TEST {c.item_name}", "url": c.url, "price": preis,
                "previous_price": round(preis * 1.1, 2) if preis is not None else None,
                "currency": c.data.currency, "limit": c.grenze(c.data.start_price),
            }
            for dienst in c.notify_services:
                await benachrichtigung.senden(hass, dienst, EVENT_PRICE_DROP, daten)
                gesendet += 1
            if c.persistent:
                benachrichtigung.anzeigen(hass, e.entry_id, EVENT_PRICE_DROP, daten)
                gesendet += 1
        if not gesendet:
            raise ServiceValidationError(
                "Keine Benachrichtigung eingestellt. Beim Artikel unter Konfigurieren "
                "einen Dienst bei „Benachrichtigen über“ wählen oder die Anzeige in Home Assistant einschalten.")

    hass.services.async_register(DOMAIN, "check_all", _alle_pruefen)
    hass.services.async_register(DOMAIN, "test_notification", _testmeldung)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> bool:
    coordinator = Dr37LiteCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _fenster_planen(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


def _fenster_planen(hass: HomeAssistant, entry: Dr37LiteConfigEntry, c: Dr37LiteCoordinator) -> None:
    """Zu Beginn und Ende des Drop-Zeitfensters Abstand umstellen und sofort neu pruefen."""
    async def _umstellen(_jetzt) -> None:
        c.update_interval = c.abstand_jetzt()
        await c.async_refresh()      # plant den naechsten Abruf mit dem neuen Abstand

    jetzt = dt_util.utcnow()
    for zeit in (c.drop_start, c.drop_end):
        if zeit and zeit > jetzt:
            entry.async_on_unload(async_track_point_in_utc_time(hass, _umstellen, zeit))


async def _async_options_updated(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN, STORAGE_VERSION
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
