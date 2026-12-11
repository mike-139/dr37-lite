"""
DR-37 Lite - Ziele, die abgerufen werden duerfen.

Die Integration ruft Adressen ab, die in Home Assistant eingetragen werden,
und laeuft meist im Heimnetz. Ohne Schutz liesse sich damit alles im LAN
ansprechen (Router, andere Geraete). Deshalb gilt fuer jeden Abruf, auch
fuer Weiterleitungen:

  - nur https (http nur fuer Pruefreihen),
  - der Name muss zu oeffentlichen Adressen aufloesen. Loopback, private,
    Link-Local-, CGNAT-, Multicast- und reservierte Bereiche sind gesperrt.

Restrisiko: zwischen Namensaufloesung und Verbindung liegt ein kurzes
Fenster (DNS-Rebinding). Es ist klein, aber nicht null.
"""
import ipaddress
import os
import socket
from urllib.parse import urlsplit


class ZielGesperrt(ValueError):
    """Das Ziel liegt nicht im oeffentlichen Internet."""


def private_erlaubt() -> bool:
    """Nur fuer Pruefreihen."""
    return os.environ.get("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "0") == "1"


def adresse_oeffentlich(adresse: str) -> bool:
    try:
        ip = ipaddress.ip_address(adresse.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def host_pruefen(host: str) -> None:
    """Blockierend (DNS). In Home Assistant ueber den Executor aufrufen."""
    if private_erlaubt():
        return
    host = (host or "").strip().strip("[]").rstrip(".").lower()
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ZielGesperrt("Das Ziel ist nicht oeffentlich erreichbar.")
    try:
        ipaddress.ip_address(host.split("%")[0])
        adressen = [host]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        except OSError:
            raise ZielGesperrt("Der Name laesst sich nicht aufloesen.") from None
        adressen = sorted({i[4][0] for i in infos})
    if not adressen or not all(adresse_oeffentlich(a) for a in adressen):
        raise ZielGesperrt("Das Ziel ist nicht oeffentlich erreichbar.")


def ziel_pruefen(url: str) -> None:
    """Blockierend. Wirft ZielGesperrt, wenn url kein erlaubtes Ziel ist."""
    try:
        teile = urlsplit(url or "")
        host = teile.hostname
    except ValueError:
        raise ZielGesperrt("Ungueltige Adresse.") from None
    erlaubt = ("https", "http") if private_erlaubt() else ("https",)
    if teile.scheme not in erlaubt:
        raise ZielGesperrt("Nur https ist erlaubt.")
    if teile.username or teile.password:
        raise ZielGesperrt("Zugangsdaten in der Adresse sind nicht erlaubt.")
    host_pruefen(host or "")


def adresse_formal_pruefen(url: str) -> str:
    """Fuer Eingaben (ohne Namensaufloesung): https, ein Rechnername, keine Zugangsdaten."""
    try:
        t = urlsplit((url or "").strip())
        host = t.hostname
    except ValueError:
        raise ValueError("Ungueltige Adresse.") from None
    erlaubt = ("https", "http") if private_erlaubt() else ("https",)
    if t.scheme not in erlaubt:
        raise ValueError("Die Adresse muss mit https:// beginnen.")
    if not host:
        raise ValueError("Die Adresse enthaelt keinen Rechnernamen.")
    if t.username or t.password:
        raise ValueError("Zugangsdaten gehoeren nicht in die Adresse.")
    if not private_erlaubt():
        h = host.lower().rstrip(".")
        if h == "localhost" or h.endswith((".localhost", ".local", ".internal")):
            raise ValueError("Diese Adresse ist nicht oeffentlich erreichbar.")
        try:
            ipaddress.ip_address(h)
        except ValueError:
            pass
        else:
            if not adresse_oeffentlich(h):
                raise ValueError("Diese Adresse ist nicht oeffentlich erreichbar.")
    return (url or "").strip()
