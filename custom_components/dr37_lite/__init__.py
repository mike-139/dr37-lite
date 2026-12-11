"""DR-37 Lite - Preis und Verfuegbarkeit einer Produktseite beobachten."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .coordinator import Dr37LiteCoordinator

PLATFORMS = ["sensor", "binary_sensor", "button"]

type Dr37LiteConfigEntry = ConfigEntry[Dr37LiteCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> bool:
    coordinator = Dr37LiteCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry) -> None:
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN, STORAGE_VERSION
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
