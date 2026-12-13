"""Produktfoto: das Bild der Produktseite, mit denselben Schutzpruefungen geladen wie die Seite selbst."""
from __future__ import annotations

from typing import Optional

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import Dr37LiteConfigEntry, drossel, fetch
from .entity import Dr37LiteEntity


async def async_setup_entry(hass: HomeAssistant, entry: Dr37LiteConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([ProductImage(entry.runtime_data)])


class ProductImage(Dr37LiteEntity, ImageEntity):
    """Das Bild wird erst beim Aufruf geladen und gemerkt, bis sich die Bildadresse aendert."""

    def __init__(self, coordinator) -> None:
        Dr37LiteEntity.__init__(self, coordinator, "photo")
        ImageEntity.__init__(self, coordinator.hass)
        self._adresse: Optional[str] = coordinator.data.image_url
        self._bild: Optional[tuple[bytes, str]] = None
        if self._adresse:
            self._attr_image_last_updated = dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        neu = self.coordinator.data.image_url
        if neu != self._adresse:
            self._adresse, self._bild = neu, None
            self._attr_image_last_updated = dt_util.utcnow() if neu else None
            self.async_update_token()
        super()._handle_coordinator_update()

    async def async_image(self) -> Optional[bytes]:
        url = self._adresse
        if not url:
            return None
        if self._bild is None:
            if drossel.fuer(self.hass).pause_rest(drossel.host_von(url)) > 0:
                return None
            self._bild = await fetch.bild_holen(self.hass, url)
            if self._bild is None:
                return None
            self._attr_content_type = self._bild[1]
        return self._bild[0]
