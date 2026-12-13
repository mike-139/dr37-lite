"""Sensoren: Preis, Tiefstpreis, Zustand der Quelle."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.const import PERCENTAGE
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .const import DOMAIN, STATUSES
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([PriceSensor(c), LowestSensor(c), HighestSensor(c),
                        StatusSensor(c), LastCheckSensor(c)])

    # Differenz zur Preisgrenze (Euro und Prozent) gibt es nur, solange eine Preisgrenze gesetzt ist.
    schluessel = ("price_difference", "price_difference_percent")
    zustand = {"da": False}

    @callback
    def _abgleichen() -> None:
        if c.limit is not None and not zustand["da"]:
            zustand["da"] = True
            async_add_entities([DifferenceSensor(c), DifferencePercentSensor(c)])
        elif c.limit is None and (zustand["da"] or not zustand.get("geprueft")):
            zustand["da"] = False
            registry = er.async_get(hass)
            for k in schluessel:
                eid = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{k}")
                if eid:
                    registry.async_remove(eid)
        zustand["geprueft"] = True

    _abgleichen()
    entry.async_on_unload(c.async_add_listener(_abgleichen))


class _PriceBase(Dr37LiteEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.currency


class PriceSensor(_PriceBase):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "price")

    @property
    def native_value(self):
        return self.coordinator.data.price

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        return {"title": d.title, "url": self.coordinator.url,
                "limit": self.coordinator.limit, "last_ok": d.last_ok_at}


class LowestSensor(_PriceBase):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "lowest")

    @property
    def native_value(self):
        return self.coordinator.data.lowest

    @property
    def extra_state_attributes(self):
        return {"since": self.coordinator.data.lowest_at}


class HighestSensor(_PriceBase):
    """Hoechster Preis seit Beobachtung (beginnt mit der ersten Pruefung nach dem Einrichten)."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "highest")

    @property
    def native_value(self):
        return self.coordinator.data.highest

    @property
    def extra_state_attributes(self):
        return {"since": self.coordinator.data.highest_at}


class DifferenceSensor(_PriceBase):
    """Aktueller Preis minus Preisgrenze; negativ heisst unter der Grenze. Ohne Grenze ohne Wert."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "price_difference")

    @property
    def native_value(self):
        preis, grenze = self.coordinator.data.price, self.coordinator.limit
        if preis is None or grenze is None:
            return None
        return round(preis - grenze, 2)


class DifferencePercentSensor(Dr37LiteEntity, SensorEntity):
    """Abstand zur Preisgrenze in Prozent des aktuellen Preises (Preis minus Grenze, durch Preis)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "price_difference_percent")

    @property
    def native_value(self):
        preis, grenze = self.coordinator.data.price, self.coordinator.limit
        if preis is None or grenze is None or preis <= 0:
            return None
        return round((preis - grenze) / preis * 100, 1)


class StatusSensor(Dr37LiteEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self):
        return self.coordinator.data.status

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        return {"detail": d.detail, "checked": d.checked_at}


class LastCheckSensor(Dr37LiteEntity, SensorEntity):
    """Zeitpunkt der letzten Pruefung, auch wenn sich der Preis nicht aendert."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "last_check")

    @property
    def native_value(self):
        wert = self.coordinator.data.checked_at
        return dt_util.parse_datetime(wert) if wert else None
