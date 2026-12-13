"""Abruf gegen einen lokalen Testserver, inklusive Weiterleitungen."""
import types

import aiohttp
from aiohttp import web

import pytest

from custom_components.dr37_lite import fetch, netzschutz


@pytest.fixture(autouse=True)
def _lokale_sockets(socket_enabled):
    yield


async def _lauf(routen, start, pruefer=None, bild=False):
    app = web.Application()
    for pfad, h in routen.items():
        app.router.add_get(pfad, h)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    sitzung = aiohttp.ClientSession()
    fetch.async_get_clientsession = lambda _h: sitzung
    if pruefer:
        netzschutz.ziel_pruefen = pruefer

    async def ausfuehren(f, *a):
        return f(*a)
    hass = types.SimpleNamespace(async_add_executor_job=ausfuehren)
    try:
        ziel = f"http://127.0.0.1:{port}{start}"
        return await (fetch.bild_holen(hass, ziel) if bild else fetch.holen(hass, ziel))
    finally:
        await sitzung.close()
        await runner.cleanup()


async def test_ok(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")

    async def seite(_r):
        return web.Response(text="<html>hallo</html>", content_type="text/html", charset="utf-8")
    a = await _lauf({"/p": seite}, "/p")
    assert a.art == fetch.OK and "hallo" in a.html


async def test_status_blockiert_und_fehler(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")

    async def h403(_r):
        return web.Response(status=403)

    async def h404(_r):
        return web.Response(status=404)
    assert (await _lauf({"/p": h403}, "/p")).art == fetch.BLOCKIERT
    assert (await _lauf({"/p": h404}, "/p")).art == fetch.FEHLER


async def test_weiterleitung_wird_einzeln_geprueft(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")
    echt = netzschutz.ziel_pruefen

    async def hin(_r):
        raise web.HTTPFound("/geheim")

    async def geheim(_r):
        return web.Response(text="geheim")

    def pruefer(url):
        if url.endswith("/geheim"):
            raise netzschutz.ZielGesperrt("nicht oeffentlich")
        echt(url)
    try:
        a = await _lauf({"/p": hin, "/geheim": geheim}, "/p", pruefer)
    finally:
        netzschutz.ziel_pruefen = echt
    assert a.art == fetch.GESPERRT


async def test_zu_viele_weiterleitungen(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")

    async def schleife(_r):
        raise web.HTTPFound("/p")
    a = await _lauf({"/p": schleife}, "/p")
    assert a.art == fetch.FEHLER


async def test_ohne_ausnahme_ist_localhost_gesperrt():
    async def seite(_r):
        return web.Response(text="x")
    a = await _lauf({"/p": seite}, "/p")
    assert a.art == fetch.GESPERRT


def test_bot_seite_erkennung():
    assert fetch.ist_bot_seite("<html>Please solve the CAPTCHA</html>")
    assert not fetch.ist_bot_seite("<html>normales Produkt</html>")


async def test_429_meldet_wartezeit(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")

    async def h429(_r):
        return web.Response(status=429, headers={"Retry-After": "60"})
    a = await _lauf({"/p": h429}, "/p")
    assert a.art == fetch.BLOCKIERT and a.status == 429 and "60" in a.meldung


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


async def test_bild_ok_und_nur_bildtypen(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")

    async def png(_r):
        return web.Response(body=PNG, content_type="image/png")

    async def html(_r):
        return web.Response(text="<html></html>", content_type="text/html")

    async def svg(_r):
        return web.Response(text="<svg onload='x'></svg>", content_type="image/svg+xml")
    assert await _lauf({"/b": png}, "/b", bild=True) == (PNG, "image/png")
    assert await _lauf({"/b": html}, "/b", bild=True) is None
    assert await _lauf({"/b": svg}, "/b", bild=True) is None      # SVG kann Skripte tragen


async def test_bild_zu_gross_fehler_und_weiterleitung_zum_gesperrten_ziel(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")
    monkeypatch.setattr(fetch, "MAX_BILD_BYTES", 50)
    echt = netzschutz.ziel_pruefen

    async def gross(_r):
        return web.Response(body=PNG, content_type="image/png")

    async def h404(_r):
        return web.Response(status=404)

    async def hin(_r):
        raise web.HTTPFound("/geheim")

    async def geheim(_r):
        return web.Response(body=PNG, content_type="image/png")

    def pruefer(url):
        if url.endswith("/geheim"):
            raise netzschutz.ZielGesperrt("nicht oeffentlich")
        echt(url)
    assert await _lauf({"/b": gross}, "/b", bild=True) is None
    assert await _lauf({"/b": h404}, "/b", bild=True) is None
    try:
        assert await _lauf({"/b": hin, "/geheim": geheim}, "/b", pruefer, bild=True) is None
    finally:
        netzschutz.ziel_pruefen = echt
