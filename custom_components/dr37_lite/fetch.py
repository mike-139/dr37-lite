"""
DR-37 Lite - Produktseite holen.

Ein einfacher HTTP-Abruf ueber die Sitzung von Home Assistant. Jede
Weiterleitung wird einzeln auf ein erlaubtes Ziel geprueft. Zeigt die Seite
statt des Produkts eine Bot-Pruefung, wird das als "blockiert" gemeldet; sie
wird nie umgangen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import ssl as ha_ssl

from . import netzschutz

KOPFZEILEN = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
}
ZEITLIMIT = 30
MAX_BYTES = 5 * 1024 * 1024
MAX_WEITERLEITUNGEN = 5
MAX_BILD_BYTES = 3 * 1024 * 1024
BILDTYPEN = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"}   # kein SVG: kann Skripte tragen

# Hinweise auf eine Bot-Pruefung statt der Produktseite
BOT_SEITE = re.compile(r"captcha|robot check|are you a human|unusual traffic|"
                       r"geben sie die zeichen|access denied|verifying you are human", re.I)

# Ergebnis-Arten
OK = "ok"
BLOCKIERT = "blockiert"
GESPERRT = "gesperrt"
FEHLER = "fehler"


@dataclass
class Abruf:
    art: str
    html: Optional[str] = None
    status: int = 0
    meldung: str = ""
    wartezeit: int = 0     # Sekunden laut Retry-After der Seite, sonst 0


def ist_bot_seite(html: str) -> bool:
    return bool(BOT_SEITE.search((html or "")[:20000]))


def tls_kontext():
    """TLS-Kontext des Abrufs: mindestens TLS 1.2, Zertifikat und Rechnername werden geprueft."""
    return ha_ssl.get_default_context()


async def holen(hass: HomeAssistant, url: str) -> Abruf:
    sitzung = async_get_clientsession(hass)
    ziel = url
    try:
        for _ in range(MAX_WEITERLEITUNGEN + 1):
            try:
                await hass.async_add_executor_job(netzschutz.ziel_pruefen, ziel)
            except netzschutz.ZielGesperrt as e:
                return Abruf(GESPERRT, meldung=str(e))
            async with sitzung.get(ziel, headers=KOPFZEILEN, allow_redirects=False, ssl=tls_kontext(),
                                   timeout=aiohttp.ClientTimeout(total=ZEITLIMIT)) as r:
                if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                    ziel = urljoin(ziel, r.headers["Location"])
                    continue
                if r.status in (401, 403, 429, 503):
                    wartezeit = r.headers.get("Retry-After", "")
                    zusatz = f", Wartezeit laut Webseite: {wartezeit}" if wartezeit else ""
                    sek = int(wartezeit) if wartezeit.strip().isdigit() else 0
                    return Abruf(BLOCKIERT, status=r.status, meldung=f"HTTP {r.status}{zusatz}", wartezeit=sek)
                if r.status >= 400:
                    return Abruf(FEHLER, status=r.status, meldung=f"HTTP {r.status}")
                teile = []
                gesamt = 0
                async for stueck in r.content.iter_chunked(65536):
                    gesamt += len(stueck)
                    if gesamt > MAX_BYTES:
                        return Abruf(FEHLER, status=r.status, meldung="Seite zu gross")
                    teile.append(stueck)
                roh = b"".join(teile)
                try:
                    text = roh.decode(r.charset or "utf-8", errors="replace")
                except LookupError:
                    text = roh.decode("utf-8", errors="replace")
                return Abruf(OK, html=text, status=r.status)
        return Abruf(FEHLER, meldung="Zu viele Weiterleitungen")
    except (aiohttp.ClientError, TimeoutError) as e:
        return Abruf(FEHLER, meldung=type(e).__name__)


async def bild_holen(hass: HomeAssistant, url: str) -> Optional[tuple[bytes, str]]:
    """Produktbild laden: gleiche Schutzpruefungen wie die Seite (nur oeffentliche Ziele, jede Weiterleitung
    einzeln), nur Bildtypen ohne Skripte, begrenzte Groesse. Ergebnis (Bytes, Typ) oder None."""
    sitzung = async_get_clientsession(hass)
    ziel = url
    kopf = {**KOPFZEILEN, "Accept": "image/avif,image/webp,image/png,image/jpeg,image/gif;q=0.8"}
    try:
        for _ in range(MAX_WEITERLEITUNGEN + 1):
            try:
                await hass.async_add_executor_job(netzschutz.ziel_pruefen, ziel)
            except netzschutz.ZielGesperrt:
                return None
            async with sitzung.get(ziel, headers=kopf, allow_redirects=False, ssl=tls_kontext(),
                                   timeout=aiohttp.ClientTimeout(total=ZEITLIMIT)) as r:
                if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                    ziel = urljoin(ziel, r.headers["Location"])
                    continue
                if r.status != 200:
                    return None
                typ = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if typ not in BILDTYPEN:
                    return None
                teile, gesamt = [], 0
                async for stueck in r.content.iter_chunked(65536):
                    gesamt += len(stueck)
                    if gesamt > MAX_BILD_BYTES:
                        return None
                    teile.append(stueck)
                return b"".join(teile), typ
        return None
    except (aiohttp.ClientError, TimeoutError):
        return None
