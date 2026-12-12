"""Schalter auf der Geraeteseite: Meldungen zusaetzlich in Home Assistant anzeigen."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .const import CONF_PERSISTENT
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([PersistentSwitch(entry.runtime_data)])


class PersistentSwitch(Dr37LiteEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "persistent_notification")

    @property
    def is_on(self) -> bool:
        return self.coordinator.persistent

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_setze(**{CONF_PERSISTENT: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_setze(**{CONF_PERSISTENT: False})
