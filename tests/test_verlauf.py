"""Verlauf aus der Datenbank von Home Assistant (Recorder)."""
from datetime import timedelta

from homeassistant.util import dt as dt_util

from custom_components.dr37_lite import verlauf


async def test_ohne_recorder_kein_verlauf(hass):
    assert await verlauf.preise(hass, "sensor.x_price") is None


async def test_preise_aus_dem_recorder(recorder_mock, hass):
    from homeassistant.components import recorder
    eid = "sensor.verlauf_price"
    for wert in ("30.0", "unknown", "33.5", "unavailable", "31.0", "kein-preis"):
        hass.states.async_set(eid, wert)
        await hass.async_block_till_done()
    await recorder.get_instance(hass).async_block_till_done()
    daten = await verlauf.preise(hass, eid)
    assert [p for p, _ in daten] == [30.0, 33.5, 31.0]          # nur Zahlen, in zeitlicher Reihenfolge
    assert all(dt_util.utcnow() - t < timedelta(minutes=5) for _, t in daten)
    assert await verlauf.preise(hass, "sensor.gibt_es_nicht") == []
