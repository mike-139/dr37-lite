"""Knopf: jetzt pruefen."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Dr37LiteConfigEntry
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([CheckNowButton(entry.runtime_data)])


class CheckNowButton(Dr37LiteEntity, ButtonEntity):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "check_now")

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
