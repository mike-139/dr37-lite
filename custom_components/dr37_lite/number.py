"""Einstellbare Zahlen auf der Geraeteseite: Preisgrenze und Pruefabstand."""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .const import CONF_INTERVAL, CONF_LIMIT, MAX_INTERVAL, MIN_INTERVAL
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([PriceLimitNumber(c), IntervalNumber(c)])


class PriceLimitNumber(Dr37LiteEntity, NumberEntity):
    """Preisgrenze: Meldung, wenn der Preis diesen Wert erreicht oder darunter liegt. 0 = keine Grenze."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 1000000
    _attr_native_step = 0.01

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "price_limit")

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.currency

    @property
    def native_value(self) -> float:
        return self.coordinator.target_price or 0.0

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_setze(**{CONF_LIMIT: float(value) if value else None})


class IntervalNumber(Dr37LiteEntity, NumberEntity):
    """Normaler Pruefabstand in Minuten (im Drop-Zeitfenster gilt der dort eingestellte, kuerzere)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_min_value = MIN_INTERVAL
    _attr_native_max_value = MAX_INTERVAL
    _attr_native_step = 1

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "interval")

    @property
    def native_value(self) -> int:
        return self.coordinator.normal_interval

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_setze(**{CONF_INTERVAL: int(value)})
