"""Einrichtung: Adresse eintragen, Probeabruf zeigen, bestaetigen."""
from __future__ import annotations

import logging

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import benachrichtigung, drossel, fetch, netzschutz, parser
from .coordinator import fenster_zeit
from .const import (
    CONF_AGB,
    CONF_INTERVAL,
    CONF_LIMIT,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_DROP_END,
    CONF_DROP_INTERVAL,
    CONF_DROP_START,
    CONF_PERCENT,
    CONF_PERSISTENT,
    CONF_URL,
    DEFAULT_INTERVAL,
    DOMAIN,
    MAX_INTERVAL,
    DEFAULT_DROP_INTERVAL,
    MAX_DROP_INTERVAL,
    MIN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

_INTERVAL = selector.NumberSelector(selector.NumberSelectorConfig(
    min=MIN_INTERVAL, max=MAX_INTERVAL, step=1, unit_of_measurement="min",
    mode=selector.NumberSelectorMode.BOX))
_DROP_INTERVAL = selector.NumberSelector(selector.NumberSelectorConfig(
    min=MIN_INTERVAL, max=MAX_DROP_INTERVAL, step=1, unit_of_measurement="min",
    mode=selector.NumberSelectorMode.BOX))
_ZEIT = selector.DateTimeSelector()


def _fenster_fehler(eingabe: dict[str, Any]) -> str | None:
    """Drop-Zeitfenster: entweder beide Zeiten oder keine, Ende nach Beginn."""
    a, b = eingabe.get(CONF_DROP_START), eingabe.get(CONF_DROP_END)
    if bool(a) != bool(b):
        return "drop_window_incomplete"
    if a and b and fenster_zeit(b) <= fenster_zeit(a):
        return "drop_window_order"
    return None


def _fenster_daten(eingabe: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_DROP_START: eingabe.get(CONF_DROP_START) or None,
        CONF_DROP_END: eingabe.get(CONF_DROP_END) or None,
        CONF_DROP_INTERVAL: int(eingabe.get(CONF_DROP_INTERVAL) or DEFAULT_DROP_INTERVAL),
    }


def _als_liste(wert):
    if not wert:
        return []
    return [wert] if isinstance(wert, str) else list(wert)


def _notify_auswahl(hass, aktuell=None):
    namen = benachrichtigung.dienste(hass)
    for a in _als_liste(aktuell):
        if a not in namen:
            namen.append(a)
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=sorted(namen), multiple=True, mode=selector.SelectSelectorMode.DROPDOWN, custom_value=False))


_LIMIT = selector.NumberSelector(selector.NumberSelectorConfig(
    min=0, max=1000000, step=0.01, mode=selector.NumberSelectorMode.BOX))


_PERCENT = selector.NumberSelector(selector.NumberSelectorConfig(
    min=1, max=99, step=1, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX))


def _normal(url: str) -> str:
    return url.strip().rstrip("/").lower()


class Dr37LiteConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._preview: parser.Messung | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return Dr37LiteOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        user_input = user_input or {}
        if user_input:
            url = (user_input.get(CONF_URL) or "").strip()
            try:
                netzschutz.adresse_formal_pruefen(url)
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            if not user_input.get(CONF_AGB):
                errors[CONF_AGB] = "terms_required"
            if (fehler := _fenster_fehler(user_input)):
                errors["base"] = fehler
            if not errors:
                await self.async_set_unique_id(_normal(url), raise_on_progress=False)
                self._abort_if_unique_id_configured()
                abruf, _pause = await drossel.fuer(self.hass).abrufen(url, lambda: fetch.holen(self.hass, url))
                if abruf is None:
                    errors["base"] = "rate_limited"
                elif abruf.art == fetch.GESPERRT:
                    errors["base"] = "forbidden"
                elif abruf.art == fetch.BLOCKIERT:
                    errors["base"] = "rate_limited" if abruf.status == 429 else "blocked"
                    _LOGGER.warning("Abruf abgelehnt: %s", abruf.meldung)
                elif abruf.art != fetch.OK:
                    errors["base"] = "fetch_failed"
                    _LOGGER.warning("Abruf fehlgeschlagen: %s", abruf.meldung)
                else:
                    m = await self.hass.async_add_executor_job(parser.messen, abruf.html or "")
                    if not m.vollstaendig:
                        errors["base"] = "blocked" if fetch.ist_bot_seite(abruf.html or "") else "unreadable"
                        _LOGGER.warning("Seite nicht lesbar: %s", errors["base"])
                    else:
                        name = (user_input.get(CONF_NAME) or "").strip() or (m.titel or url)[:80]
                        limit = user_input.get(CONF_LIMIT)
                        self._data = {
                            CONF_URL: url,
                            CONF_NAME: name,
                            CONF_INTERVAL: int(user_input.get(CONF_INTERVAL) or DEFAULT_INTERVAL),
                            CONF_LIMIT: float(limit) if limit else None,
                            CONF_PERCENT: float(user_input[CONF_PERCENT]) if user_input.get(CONF_PERCENT) else None,
                            CONF_NOTIFY: _als_liste(user_input.get(CONF_NOTIFY)),
                            CONF_PERSISTENT: bool(user_input.get(CONF_PERSISTENT)),
                            **_fenster_daten(user_input),
                        }
                        self._preview = m
                        return await self.async_step_confirm()
        schema = vol.Schema({
            vol.Required(CONF_URL, default=user_input.get(CONF_URL, "")): str,
            vol.Optional(CONF_NAME, default=user_input.get(CONF_NAME, "")): str,
            vol.Required(CONF_INTERVAL, default=user_input.get(CONF_INTERVAL, DEFAULT_INTERVAL)): _INTERVAL,
            vol.Optional(CONF_LIMIT): _LIMIT,
            vol.Optional(CONF_PERCENT): _PERCENT,
            vol.Optional(CONF_NOTIFY): _notify_auswahl(self.hass),
            vol.Optional(CONF_DROP_START): _ZEIT,
            vol.Optional(CONF_DROP_END): _ZEIT,
            vol.Optional(CONF_DROP_INTERVAL, default=DEFAULT_DROP_INTERVAL): _DROP_INTERVAL,
            vol.Optional(CONF_PERSISTENT, default=False): bool,
            vol.Required(CONF_AGB, default=False): bool,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=f"DR37-Lite {self._data[CONF_NAME]}", data=self._data)
        m = self._preview
        preis = "-" if m is None or m.preis is None else f"{m.preis:.2f} {m.waehrung or 'EUR'}"
        verf = "?" if m is None or m.verfuegbar is None else ("ja" if m.verfuegbar else "nein")
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self._data[CONF_NAME], "price": preis, "available": verf},
        )


class Dr37LiteOptionsFlow(OptionsFlow):
    def _wert(self, key: str, standard: Any = None) -> Any:
        e = self.config_entry
        return e.options[key] if key in e.options else e.data.get(key, standard)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if (fehler := _fenster_fehler(user_input)):
                errors["base"] = fehler
            else:
                limit = user_input.get(CONF_LIMIT)
                return self.async_create_entry(data={
                    CONF_INTERVAL: int(user_input[CONF_INTERVAL]),
                    CONF_LIMIT: float(limit) if limit else None,
                    CONF_PERCENT: float(user_input[CONF_PERCENT]) if user_input.get(CONF_PERCENT) else None,
                    CONF_NOTIFY: _als_liste(user_input.get(CONF_NOTIFY)),
                    CONF_PERSISTENT: bool(user_input.get(CONF_PERSISTENT)),
                    **_fenster_daten(user_input),
                })
        vor = user_input or {}

        def _vorgabe(key: str) -> Any:
            return vor[key] if key in vor else self._wert(key)

        aktuell = _vorgabe(CONF_NOTIFY)
        return self.async_show_form(step_id="init", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_INTERVAL, default=_vorgabe(CONF_INTERVAL) or DEFAULT_INTERVAL): _INTERVAL,
            vol.Optional(CONF_LIMIT, description={"suggested_value": _vorgabe(CONF_LIMIT)}): _LIMIT,
            vol.Optional(CONF_PERCENT, description={"suggested_value": _vorgabe(CONF_PERCENT)}): _PERCENT,
            vol.Optional(CONF_NOTIFY, description={"suggested_value": _als_liste(aktuell)}):
                _notify_auswahl(self.hass, aktuell),
            vol.Optional(CONF_DROP_START, description={"suggested_value": _vorgabe(CONF_DROP_START)}): _ZEIT,
            vol.Optional(CONF_DROP_END, description={"suggested_value": _vorgabe(CONF_DROP_END)}): _ZEIT,
            vol.Optional(CONF_DROP_INTERVAL,
                         default=_vorgabe(CONF_DROP_INTERVAL) or DEFAULT_DROP_INTERVAL): _DROP_INTERVAL,
            vol.Optional(CONF_PERSISTENT, default=bool(_vorgabe(CONF_PERSISTENT))): bool,
        }))
