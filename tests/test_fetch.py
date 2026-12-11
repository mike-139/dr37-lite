"""Abruf gegen einen lokalen Testserver, inklusive Weiterleitungen."""
import types

import aiohttp
from aiohttp import web

import pytest

from custom_components.dr37_lite import fetch, netzschutz


@pytest.fixture(autouse=True)
def _lokale_sockets(socket_enabled):
    yield


async def _lauf(routen, start, pruefer=None):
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
        return await fetch.holen(hass, f"http://127.0.0.1:{port}{start}")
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
