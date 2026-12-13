"""DR-37 Lite - Preis und Verfuegbarkeit einer Produktseite beobachten."""
from __future__ import annotations

import asyncio

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util
from homeassistant.helpers.typing import ConfigType

from . import benachrichtigung
from .const import (
    CONF_DROP_DATE,
    CONF_DROP_END,
    CONF_DROP_START,
    CONF_PERCENT,
    DOMAIN,
    EVENT_PRICE_DROP,
)
from .coordinator import Dr37LiteCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = ["sensor", "binary_sensor", "button", "number", "switch", "image"]

# Sensoren aus aelteren Versionen, ersetzt durch Zahlenfelder bzw. entfallen (ab 0.3.0)
VERALTETE_SENSOREN = ("price_limit", "interval", "target_price", "drop_percent")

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
                "currency": c.data.currency, "limit": c.limit,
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
    _alte_einstellungen_umbauen(hass, entry)
    _veraltete_entitaeten_entfernen(hass, entry)
    coordinator = Dr37LiteCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.verlauf_nachtragen()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _fenster_planen(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


def _alte_einstellungen_umbauen(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    """Einstellungen aus aelteren Versionen: Prozent entfaellt, Zeitfenster mit Datum wird zu Datum plus Uhrzeit."""
    def _umbauen(werte: dict) -> dict:
        neu = dict(werte)
        neu.pop(CONF_PERCENT, None)
        a, b = neu.get(CONF_DROP_START), neu.get(CONF_DROP_END)
        da = dt_util.parse_datetime(str(a)) if a else None
        db = dt_util.parse_datetime(str(b)) if b else None
        if da and db:
            neu[CONF_DROP_DATE] = da.date().isoformat()
            neu[CONF_DROP_START] = da.time().replace(microsecond=0).isoformat()
            neu[CONF_DROP_END] = db.time().replace(microsecond=0).isoformat()
        return neu

    daten, optionen = _umbauen(entry.data), _umbauen(entry.options)
    if daten != dict(entry.data) or optionen != dict(entry.options):
        hass.config_entries.async_update_entry(entry, data=daten, options=optionen)


def _veraltete_entitaeten_entfernen(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    """Sensoren, die es nicht mehr gibt, aus der Entitaeten-Registry nehmen (keine Reste)."""
    registry = er.async_get(hass)
    for eintrag in er.async_entries_for_config_entry(registry, entry.entry_id):
        if eintrag.domain == "sensor" and any(
                eintrag.unique_id == f"{entry.entry_id}_{k}" for k in VERALTETE_SENSOREN):
            registry.async_remove(eintrag.entity_id)


def _fenster_planen(hass: HomeAssistant, entry: Dr37LiteConfigEntry, c: Dr37LiteCoordinator) -> None:
    """Zu Beginn und Ende des Drop-Zeitfensters Abstand umstellen und sofort neu pruefen."""
    halter: dict = {"abmelden": None}

    def _naechste() -> None:
        zeit = c.naechste_grenze(dt_util.utcnow())
        if zeit is not None:
            halter["abmelden"] = async_track_point_in_utc_time(hass, _umstellen, zeit)

    async def _umstellen(_jetzt) -> None:
        halter["abmelden"] = None
        c.update_interval = c.abstand_jetzt()
        _naechste()
        await c.async_refresh()      # plant den naechsten Abruf mit dem neuen Abstand

    @callback
    def _abmelden() -> None:
        if halter["abmelden"] is not None:
            halter["abmelden"]()

    entry.async_on_unload(_abmelden)
    _naechste()


async def _async_options_updated(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    c = entry.runtime_data
    if c.eigene_aenderung:      # kam von einer Entitaet und ist schon uebernommen: kein Neuladen, kein Abruf
        c.eigene_aenderung = False
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN, STORAGE_VERSION
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
