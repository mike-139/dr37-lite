"""Diagnose-Download: Zustand ohne Adressen und Dienstnamen, damit er in einem Fehlerbericht stehen darf."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import Dr37LiteConfigEntry, drossel
from .const import CONF_NOTIFY, CONF_URL

GESCHWAERZT = {CONF_URL, CONF_NOTIFY, "image_url", "title", "name"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> dict[str, Any]:
    c = entry.runtime_data
    return {
        "einstellungen": async_redact_data({**entry.data, **entry.options}, GESCHWAERZT),
        "daten": async_redact_data(dict(c.data.__dict__), GESCHWAERZT),
        "abstand_minuten": c.update_interval.total_seconds() / 60 if c.update_interval else None,
        "pause_rest_sekunden": round(drossel.fuer(hass).pause_rest(drossel.host_von(c.url))),
    }
