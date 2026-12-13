"""Abruf, Zustand und Ereignisse eines beobachteten Artikels."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import benachrichtigung, drossel, fetch, parser, verlauf
from .const import (
    CONF_DROP_DATE,
    CONF_DROP_END,
    CONF_DROP_INTERVAL,
    CONF_DROP_START,
    CONF_INTERVAL,
    CONF_LIMIT,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_URL,
    DEFAULT_CURRENCY,
    DEFAULT_DROP_INTERVAL,
    DEFAULT_INTERVAL,
    DOMAIN,
    EVENT,
    EVENT_BACK_IN_STOCK,
    EVENT_BELOW_LIMIT,
    EVENT_NEW_LOW,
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
    highest: Optional[float] = None
    highest_at: Optional[str] = None
    verlauf_geprueft: bool = False     # Hoechstpreis wurde einmal aus dem Verlauf von Home Assistant nachgetragen
    image_url: Optional[str] = None
    status: str = STATUS_NEW
    detail: str = ""
    checked_at: Optional[str] = None
    last_ok_at: Optional[str] = None


def _to_float(value: Optional[Decimal]) -> Optional[float]:
    return float(value) if value is not None else None


def _uhrzeit(wert: Any) -> Optional[time]:
    if not wert:
        return None
    return dt_util.parse_time(str(wert))


def fenster_liste(start: Any, ende: Any, datum: Any, jetzt: datetime) -> list[tuple[datetime, datetime]]:
    """Zeitfenster als UTC-Paare (Beginn, Ende).

    Mit Datum gibt es genau ein Fenster, ohne Datum eines je Tag (gestern, heute, morgen).
    Liegt das Ende vor dem Beginn, reicht das Fenster bis zum Folgetag (ueber Mitternacht).
    """
    a, b = _uhrzeit(start), _uhrzeit(ende)
    if a is None or b is None or a == b:
        return []
    if datum:
        tag = dt_util.parse_date(str(datum))
        if tag is None:
            return []
        tage = [tag]
    else:
        heute = dt_util.as_local(jetzt).date()
        tage = [heute + timedelta(days=i) for i in (-1, 0, 1)]
    zone = dt_util.DEFAULT_TIME_ZONE
    ergebnis = []
    for tag in tage:
        von = datetime.combine(tag, a, tzinfo=zone)
        bis = datetime.combine(tag if b > a else tag + timedelta(days=1), b, tzinfo=zone)
        ergebnis.append((dt_util.as_utc(von), dt_util.as_utc(bis)))
    return ergebnis


def meldungsarten(arten: list[str], limit: Optional[float]) -> list[str]:
    """Welche Ereignisse als Nachricht gesendet werden (das Ereignis auf dem Bus gibt es immer).

    Mit Preisgrenze keine Meldung bei normaler Preissenkung; wird ein Artikel lieferbar und liegt
    schon auf oder unter der Grenze, genuegt die Meldung zur Preisgrenze.
    """
    if limit is None:
        # ein neuer Tiefstpreis ist die genauere Meldung zur Preissenkung
        return [a for a in arten if not (a == EVENT_PRICE_DROP and EVENT_NEW_LOW in arten)]
    rest = [a for a in arten if a not in (EVENT_PRICE_DROP, EVENT_NEW_LOW)]
    if EVENT_BELOW_LIMIT in rest:
        rest = [a for a in rest if a != EVENT_BACK_IN_STOCK]
    return rest


def bewerte(vorher: ItemData | None, neu: ItemData, limit: Optional[float]) -> list[str]:
    """Ereignisse aus dem Uebergang vorher -> neu. Die erste Messung loest nie etwas aus."""
    if vorher is None or vorher.last_ok_at is None:
        return []
    arten: list[str] = []
    if (vorher.price is not None and neu.price is not None and neu.price < vorher.price):
        arten.append(EVENT_PRICE_DROP)
        if vorher.lowest is not None and neu.price < vorher.lowest:
            arten.append(EVENT_NEW_LOW)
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
        self.eigene_aenderung = False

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
    def drop_interval(self) -> int:
        v = self._opt(CONF_DROP_INTERVAL)
        return int(v) if v else DEFAULT_DROP_INTERVAL

    @property
    def normal_interval(self) -> int:
        v = self._opt(CONF_INTERVAL)
        return int(v) if v else DEFAULT_INTERVAL

    def _fenster(self, jetzt: datetime) -> list[tuple[datetime, datetime]]:
        return fenster_liste(self._opt(CONF_DROP_START), self._opt(CONF_DROP_END),
                             self._opt(CONF_DROP_DATE), jetzt)

    def abstand_jetzt(self) -> timedelta:
        """Normaler Pruefabstand, im eingestellten Drop-Zeitfenster der kuerzere."""
        jetzt = dt_util.utcnow()
        if any(a <= jetzt < b for a, b in self._fenster(jetzt)):
            return timedelta(minutes=min(self.drop_interval, self.normal_interval))
        return timedelta(minutes=self.normal_interval)

    def naechste_grenze(self, jetzt: datetime) -> Optional[datetime]:
        """Naechster Beginn oder Ende eines Zeitfensters nach jetzt."""
        zeiten = [t for fenster in self._fenster(jetzt) for t in fenster if t > jetzt]
        return min(zeiten) if zeiten else None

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
    def limit(self) -> Optional[float]:
        return self.target_price

    async def async_setze(self, **werte: Any) -> None:
        """Einstellung von einer Entitaet uebernehmen, ohne den Artikel neu zu laden und ohne Abruf."""
        e = self.config_entry
        self.eigene_aenderung = True
        if not self.hass.config_entries.async_update_entry(e, options={**e.options, **werte}):
            self.eigene_aenderung = False
        self.angewendet()

    @callback
    def angewendet(self) -> None:
        """Geaenderte Werte uebernehmen: neuer Abstand ab jetzt, Entitaeten aktualisieren."""
        neu = self.abstand_jetzt()
        if neu != self.update_interval:      # nur bei geaendertem Abstand den Zeitgeber neu starten
            self.update_interval = neu
            self._schedule_refresh()
        self.async_update_listeners()

    async def async_load(self) -> None:
        """Letzten Zustand laden, damit ein Neustart keine falschen Ereignisse ausloest."""
        gespeichert = await self._store.async_load()
        if isinstance(gespeichert, dict):
            felder = ItemData.__dataclass_fields__
            self.data = ItemData(**{k: v for k, v in gespeichert.items() if k in felder})
        self._loaded = True

    async def verlauf_nachtragen(self) -> None:
        """Einmal pro Artikel: hoechsten Preis aus dem Verlauf des Preis-Sensors uebernehmen, wenn er hoeher ist."""
        if self.data.verlauf_geprueft:
            return
        eid = er.async_get(self.hass).async_get_entity_id("sensor", DOMAIN, f"{self.config_entry.entry_id}_price")
        if eid is None:                         # neuer Artikel: es gibt noch keinen Verlauf
            self.data.verlauf_geprueft = True
            await self._store.async_save(self.data.__dict__)
            return
        werte = await verlauf.preise(self.hass, eid)
        if werte is None:                       # Recorder nicht da: beim naechsten Start nochmal
            return
        if werte:
            preis, zeit = max(werte, key=lambda w: (w[0], w[1]))
            if self.data.highest is None or preis > self.data.highest:
                self.data.highest = preis
                self.data.highest_at = zeit.isoformat(timespec="seconds")
        self.data.verlauf_geprueft = True
        await self._store.async_save(self.data.__dict__)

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
            m = await self.hass.async_add_executor_job(parser.messen, abruf.html or "", self.url)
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
                if m.bild:
                    neu.image_url = m.bild
                if neu.price is not None and (neu.lowest is None or neu.price < neu.lowest):
                    neu.lowest, neu.lowest_at = neu.price, jetzt
                if neu.price is not None and (neu.highest is None or neu.price > neu.highest):
                    neu.highest, neu.highest_at = neu.price, jetzt

        if neu.status == STATUS_OK:
            arten = bewerte(alt, neu, self.limit)
            melden = meldungsarten(arten, self.limit)
            for art in arten:
                daten = {
                    "type": art, "entry_id": self.config_entry.entry_id, "name": self.item_name,
                    "url": self.url, "price": neu.price, "previous_price": alt.price,
                    "available": neu.available, "currency": neu.currency, "limit": self.limit,
                }
                self.hass.bus.async_fire(EVENT, daten)
                if art not in melden:
                    continue
                for dienst in self.notify_services:
                    await benachrichtigung.senden(self.hass, dienst, art, daten)
                if self.persistent:
                    benachrichtigung.anzeigen(self.hass, self.config_entry.entry_id, art, daten)
        if neu.status != alt.status and neu.status != STATUS_OK:
            _LOGGER.warning("%s: %s %s", self.item_name, neu.status, neu.detail)
        self.data = neu
        await self._speichern()
        return neu
