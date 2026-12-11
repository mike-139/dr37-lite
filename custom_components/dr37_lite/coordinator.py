"""Abruf, Zustand und Ereignisse eines beobachteten Artikels."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import benachrichtigung, drossel, fetch, parser
from .const import (
    CONF_DROP_END,
    CONF_DROP_INTERVAL,
    CONF_DROP_START,
    CONF_INTERVAL,
    CONF_LIMIT,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERCENT,
    CONF_PERSISTENT,
    CONF_URL,
    DEFAULT_CURRENCY,
    DEFAULT_DROP_INTERVAL,
    DEFAULT_INTERVAL,
    DOMAIN,
    EVENT,
    EVENT_BACK_IN_STOCK,
    EVENT_BELOW_LIMIT,
    EVENT_OUT_OF_STOCK,
    EVENT_PRICE_DROP,
    STATUS_BLOCKED,
    STATUS_ERROR,
    STATUS_FORBIDDEN,
    STATUS_NEW,
    STATUS_OK,
    STATUS_UNREADABLE,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class ItemData:
    """Letzter bekannter Zustand. Eine unvollstaendige Messung aendert ihn nie."""

    price: Optional[float] = None
    available: Optional[bool] = None
    currency: str = DEFAULT_CURRENCY
    title: Optional[str] = None
    lowest: Optional[float] = None
    lowest_at: Optional[str] = None
    start_price: Optional[float] = None   # Preis bei Beobachtungsbeginn (erste lesbare Messung)
    status: str = STATUS_NEW
    detail: str = ""
    checked_at: Optional[str] = None
    last_ok_at: Optional[str] = None


def _to_float(value: Optional[Decimal]) -> Optional[float]:
    return float(value) if value is not None else None


def fenster_zeit(wert: Any) -> Optional[datetime]:
    """Zeitangabe aus dem Einstellungsdialog (lokale Zeit) als UTC-Zeitpunkt, sonst None."""
    if not wert:
        return None
    t = dt_util.parse_datetime(str(wert))
    return dt_util.as_utc(t) if t else None


def bewerte(vorher: ItemData | None, neu: ItemData, limit: Optional[float]) -> list[str]:
    """Ereignisse aus dem Uebergang vorher -> neu. Die erste Messung loest nie etwas aus."""
    if vorher is None or vorher.last_ok_at is None:
        return []
    arten: list[str] = []
    if (vorher.price is not None and neu.price is not None and neu.price < vorher.price):
        arten.append(EVENT_PRICE_DROP)
    if vorher.available is False and neu.available is True:
        arten.append(EVENT_BACK_IN_STOCK)
    if vorher.available is True and neu.available is False:
        arten.append(EVENT_OUT_OF_STOCK)
    if limit is not None:
        def erfuellt(d: ItemData) -> bool:
            return d.price is not None and d.price <= limit and d.available is not False
        if erfuellt(neu) and not erfuellt(vorher):
            arten.append(EVENT_BELOW_LIMIT)
    return arten


class Dr37LiteCoordinator(DataUpdateCoordinator[ItemData]):
    """Pro Artikel ein Coordinator."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        minutes = entry.options.get(CONF_INTERVAL, entry.data.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN}_{entry.entry_id}",
                         update_interval=timedelta(minutes=int(minutes)))
        self.update_interval = self.abstand_jetzt()
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.data = ItemData()
        self._loaded = False

    @property
    def url(self) -> str:
        return self.config_entry.data[CONF_URL]

    @property
    def item_name(self) -> str:
        return self.config_entry.data[CONF_NAME]

    @property
    def notify_services(self) -> list[str]:
        """Gewaehlte Benachrichtigungsdienste (aeltere Eintraege speichern einen einzelnen Namen)."""
        o, d = self.config_entry.options, self.config_entry.data
        v = o[CONF_NOTIFY] if CONF_NOTIFY in o else d.get(CONF_NOTIFY)
        if not v:
            return []
        return [v] if isinstance(v, str) else [x for x in v if x]

    def _opt(self, key: str) -> Any:
        o, d = self.config_entry.options, self.config_entry.data
        return o[key] if key in o else d.get(key)

    @property
    def drop_start(self) -> Optional[datetime]:
        return fenster_zeit(self._opt(CONF_DROP_START))

    @property
    def drop_end(self) -> Optional[datetime]:
        return fenster_zeit(self._opt(CONF_DROP_END))

    @property
    def drop_interval(self) -> int:
        v = self._opt(CONF_DROP_INTERVAL)
        return int(v) if v else DEFAULT_DROP_INTERVAL

    @property
    def normal_interval(self) -> int:
        v = self._opt(CONF_INTERVAL)
        return int(v) if v else DEFAULT_INTERVAL

    def abstand_jetzt(self) -> timedelta:
        """Normaler Pruefabstand, im eingestellten Drop-Zeitfenster der kuerzere."""
        a, b = self.drop_start, self.drop_end
        if a and b and a <= dt_util.utcnow() < b:
            return timedelta(minutes=min(self.drop_interval, self.normal_interval))
        return timedelta(minutes=self.normal_interval)

    @property
    def persistent(self) -> bool:
        """Meldung zusaetzlich unter Benachrichtigungen in Home Assistant anzeigen."""
        o, d = self.config_entry.options, self.config_entry.data
        return bool(o[CONF_PERSISTENT] if CONF_PERSISTENT in o else d.get(CONF_PERSISTENT, False))

    @property
    def target_price(self) -> Optional[float]:
        v = self.config_entry.options.get(CONF_LIMIT, self.config_entry.data.get(CONF_LIMIT))
        return float(v) if v not in (None, "", 0) else None

    @property
    def percent(self) -> Optional[float]:
        o, d = self.config_entry.options, self.config_entry.data
        v = o[CONF_PERCENT] if CONF_PERCENT in o else d.get(CONF_PERCENT)
        return float(v) if v not in (None, "", 0) else None

    def grenze(self, start_price: Optional[float]) -> Optional[float]:
        """Wirksame Preisgrenze: Zielpreis oder Prozent unter dem Startpreis, es gilt die hoehere (zuerst erreichte)."""
        kandidaten = []
        if self.target_price is not None:
            kandidaten.append(self.target_price)
        if self.percent is not None and start_price is not None:
            kandidaten.append(round(start_price * (1 - self.percent / 100), 2))
        return max(kandidaten) if kandidaten else None

    @property
    def limit(self) -> Optional[float]:
        return self.grenze(self.data.start_price)

    async def async_load(self) -> None:
        """Letzten Zustand laden, damit ein Neustart keine falschen Ereignisse ausloest."""
        gespeichert = await self._store.async_load()
        if isinstance(gespeichert, dict):
            felder = ItemData.__dataclass_fields__
            self.data = ItemData(**{k: v for k, v in gespeichert.items() if k in felder})
        self._loaded = True

    async def _speichern(self) -> None:
        self._store.async_delay_save(lambda: self.data.__dict__, 5)

    async def _async_update_data(self) -> ItemData:
        if not self._loaded:
            await self.async_load()
        alt = self.data
        jetzt = dt_util.utcnow().isoformat(timespec="seconds")
        abruf, pause = await drossel.fuer(self.hass).abrufen(
            self.url, lambda: fetch.holen(self.hass, self.url))

        neu = ItemData(**alt.__dict__)
        neu.checked_at = jetzt

        if abruf is None:
            neu.status = STATUS_BLOCKED
            neu.detail = f"Pause nach Ablehnung, noch {max(1, round(pause / 60))} Min"
        elif abruf.art == fetch.GESPERRT:
            neu.status, neu.detail = STATUS_FORBIDDEN, abruf.meldung
        elif abruf.art == fetch.BLOCKIERT:
            neu.status, neu.detail = STATUS_BLOCKED, abruf.meldung
        elif abruf.art != fetch.OK:
            neu.status, neu.detail = STATUS_ERROR, abruf.meldung
        else:
            m = await self.hass.async_add_executor_job(parser.messen, abruf.html or "")
            if not m.vollstaendig:
                blockiert = fetch.ist_bot_seite(abruf.html or "")
                neu.status = STATUS_BLOCKED if blockiert else STATUS_UNREADABLE
                neu.detail = "Bot-Pruefung" if blockiert else "Keine Preis-/Lagerdaten gefunden"
            else:
                neu.status, neu.detail = STATUS_OK, ""
                neu.last_ok_at = jetzt
                if m.preis is not None:
                    neu.price = _to_float(m.preis)
                if m.verfuegbar is not None:
                    neu.available = m.verfuegbar
                if m.waehrung:
                    neu.currency = m.waehrung
                if m.titel:
                    neu.title = m.titel
                if neu.start_price is None and neu.price is not None:
                    neu.start_price = neu.price
                if neu.price is not None and (neu.lowest is None or neu.price < neu.lowest):
                    neu.lowest, neu.lowest_at = neu.price, jetzt

        if neu.status == STATUS_OK:
            for art in bewerte(alt, neu, self.grenze(neu.start_price)):
                daten = {
                    "type": art, "entry_id": self.config_entry.entry_id, "name": self.item_name,
                    "url": self.url, "price": neu.price, "previous_price": alt.price,
                    "available": neu.available, "currency": neu.currency, "limit": self.grenze(neu.start_price),
                    "start_price": neu.start_price,
                }
                self.hass.bus.async_fire(EVENT, daten)
                for dienst in self.notify_services:
                    await benachrichtigung.senden(self.hass, dienst, art, daten)
                if self.persistent:
                    benachrichtigung.anzeigen(self.hass, self.config_entry.entry_id, art, daten)
        if neu.status != alt.status and neu.status != STATUS_OK:
            _LOGGER.warning("%s: %s %s", self.item_name, neu.status, neu.detail)
        self.data = neu
        await self._speichern()
        return neu
