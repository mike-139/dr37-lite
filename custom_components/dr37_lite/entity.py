"""Gemeinsame Basis der Entitaeten."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import Dr37LiteCoordinator


class Dr37LiteEntity(CoordinatorEntity[Dr37LiteCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: Dr37LiteCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        deutsch = str(coordinator.hass.config.language or "").lower().startswith("de")
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"DR37-Lite {coordinator.item_name}",
            manufacturer="DR-37 Lite",
            model="Produktseite" if deutsch else "Product page",
            configuration_url=coordinator.url,
        )
