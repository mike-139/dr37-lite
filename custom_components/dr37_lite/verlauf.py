"""Verlauf des Preis-Sensors aus der Datenbank von Home Assistant (Recorder), nur lesend."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

# so weit zurueck wird gesucht; die Datenbank hebt ohnehin nur ihre eingestellte Zeit auf
MAX_TAGE = 3650


async def preise(hass: HomeAssistant, entity_id: str) -> Optional[list[tuple[float, datetime]]]:
    """Alle gespeicherten Zahlenwerte der Entitaet mit Zeitpunkt, alt nach neu.

    None, wenn der Recorder nicht verfuegbar ist; leere Liste, wenn es nichts gibt."""
    if "recorder" not in hass.config.components:
        return None
    try:
        from homeassistant.components.recorder import get_instance, history
        instanz = get_instance(hass)
    except (ImportError, KeyError):
        return None
    start = dt_util.utcnow() - timedelta(days=MAX_TAGE)
    daten = await instanz.async_add_executor_job(
        history.state_changes_during_period, hass, start, None, entity_id, True)
    ergebnis: list[tuple[float, datetime]] = []
    for st in daten.get(entity_id.lower(), []):
        try:
            ergebnis.append((float(st.state), st.last_updated))
        except (TypeError, ValueError):
            continue
    return ergebnis
