"""Sensoren: Preis, Tiefstpreis, Zustand der Quelle."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .const import STATUSES
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([PriceSensor(c), LowestSensor(c), StatusSensor(c), IntervalSensor(c), LastCheckSensor(c),
                        LimitSensor(c), TargetPriceSensor(c), DropPercentSensor(c)])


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
                "limit": self.coordinator.limit, "start_price": d.start_price,
                "last_ok": d.last_ok_at}


class LowestSensor(_PriceBase):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "lowest")

    @property
    def native_value(self):
        return self.coordinator.data.lowest

    @property
    def extra_state_attributes(self):
        return {"since": self.coordinator.data.lowest_at}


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


class IntervalSensor(Dr37LiteEntity, SensorEntity):
    """Zeigt den eingestellten Pruefabstand (aenderbar ueber Konfigurieren)."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "interval")

    @property
    def native_value(self):
        return int(self.coordinator.update_interval.total_seconds() // 60)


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


class _EinstellungsSensor(Dr37LiteEntity, SensorEntity):
    """Lesender Sensor fuer eine Einstellung; geaendert wird sie unter Konfigurieren."""

    _attr_suggested_display_precision = 2


class LimitSensor(_EinstellungsSensor):
    """Wirksame Preisgrenze: ab diesem Preis kommt die Meldung."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "price_limit")

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.currency

    @property
    def native_value(self):
        return self.coordinator.limit

    @property
    def extra_state_attributes(self):
        c = self.coordinator
        start = c.data.start_price
        aus_prozent = round(start * (1 - c.percent / 100), 2) if c.percent is not None and start is not None else None
        if c.limit is None:
            gilt = None
        elif aus_prozent is not None and aus_prozent == c.limit:
            gilt = "percent"
        else:
            gilt = "target_price"
        return {"start_price": start, "target_price": c.target_price, "percent": c.percent,
                "limit_from_percent": aus_prozent, "applies": gilt}


class TargetPriceSensor(_EinstellungsSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "target_price")

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.currency

    @property
    def native_value(self):
        return self.coordinator.target_price


class DropPercentSensor(_EinstellungsSensor):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "drop_percent")

    @property
    def native_value(self):
        return self.coordinator.percent
