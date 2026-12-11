"""Ruecksicht auf Webseiten: Abrufe an dieselbe Adresse nacheinander, nach einer Sperre eine Pause.

Alle Artikel einer Seite teilen sich eine Warteschlange. Zwischen zwei Abrufen an dieselbe Seite liegt ein
Mindestabstand. Lehnt die Seite einen Abruf ab (z. B. HTTP 429), werden alle Artikel dieser Seite fuer die Dauer
der Pause nicht mehr abgerufen. Die Pause richtet sich nach der Angabe der Seite, sonst nach dem Standardwert.
"""
from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable, Optional
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant

from . import fetch
from .const import DOMAIN

ABSTAND = 10.0           # Sekunden zwischen zwei Abrufen an dieselbe Seite
PAUSE_STANDARD = 1800    # Sekunden Pause nach einer Ablehnung ohne Angabe der Seite
PAUSE_MAX = 86400        # laengste Pause, auch wenn die Seite mehr verlangt


def host_von(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


class Drossel:
    def __init__(self, abstand: Optional[float] = None) -> None:
        self.abstand = ABSTAND if abstand is None else abstand
        self._sperren: dict[str, asyncio.Lock] = {}
        self._letzter: dict[str, float] = {}
        self._pause_bis: dict[str, float] = {}

    def pause_rest(self, host: str) -> float:
        """Verbleibende Pause in Sekunden (0, wenn keine)."""
        return max(0.0, self._pause_bis.get(host, 0.0) - time.monotonic())

    async def abrufen(self, url: str, abruf: Callable[[], Awaitable[fetch.Abruf]]) -> tuple[Optional[fetch.Abruf], float]:
        """Fuehrt den Abruf aus. Ergebnis (Abruf, 0) oder (None, Rest der Pause), wenn pausiert wird."""
        host = host_von(url)
        rest = self.pause_rest(host)
        if rest > 0:
            return None, rest
        sperre = self._sperren.setdefault(host, asyncio.Lock())
        async with sperre:
            rest = self.pause_rest(host)          # waehrend des Wartens kann eine Pause begonnen haben
            if rest > 0:
                return None, rest
            warte = self._letzter.get(host, 0.0) + self.abstand - time.monotonic()
            if warte > 0:
                await asyncio.sleep(warte)
            try:
                ergebnis = await abruf()
            finally:
                self._letzter[host] = time.monotonic()
            if ergebnis.art == fetch.BLOCKIERT:
                dauer = ergebnis.wartezeit if ergebnis.wartezeit else PAUSE_STANDARD
                self._pause_bis[host] = time.monotonic() + min(float(dauer), PAUSE_MAX)
            return ergebnis, 0.0


_STANDARD = Drossel()


def fuer(hass: HomeAssistant) -> Drossel:
    daten = getattr(hass, "data", None)
    if not isinstance(daten, dict):
        return _STANDARD
    return daten.setdefault(DOMAIN, {}).setdefault("drossel", Drossel())
