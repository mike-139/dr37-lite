"""Verfuegbarkeit."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([AvailableSensor(entry.runtime_data)])


class AvailableSensor(Dr37LiteEntity, BinarySensorEntity):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "available")

    @property
    def is_on(self):
        return self.coordinator.data.available
