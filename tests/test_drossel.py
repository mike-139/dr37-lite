"""Abrufordnung: nacheinander, Mindestabstand, Pause nach Ablehnung."""
import asyncio
import time

from custom_components.dr37_lite import drossel, fetch


def _ok():
    async def f():
        return fetch.Abruf(fetch.OK, html="x", status=200)
    return f


async def test_abrufe_an_dieselbe_seite_laufen_nacheinander():
    d = drossel.Drossel(abstand=0.0)
    laufend, spitze = [], [0]

    async def f():
        laufend.append(1)
        spitze[0] = max(spitze[0], len(laufend))
        await asyncio.sleep(0.01)
        laufend.pop()
        return fetch.Abruf(fetch.OK, html="x", status=200)
    await asyncio.gather(*(d.abrufen("https://a.example.org/p", f) for _ in range(5)))
    assert spitze[0] == 1


async def test_verschiedene_seiten_blockieren_sich_nicht():
    d = drossel.Drossel(abstand=0.0)
    r1 = await d.abrufen("https://a.example.org/p", _ok())
    r2 = await d.abrufen("https://b.example.org/p", _ok())
    assert r1[0] is not None and r2[0] is not None


async def test_mindestabstand():
    d = drossel.Drossel(abstand=0.2)
    t = time.monotonic()
    await d.abrufen("https://a.example.org/1", _ok())
    await d.abrufen("https://a.example.org/2", _ok())
    assert time.monotonic() - t >= 0.19


async def test_pause_nach_ablehnung_nach_angabe_der_seite():
    d = drossel.Drossel(abstand=0.0)

    async def f():
        return fetch.Abruf(fetch.BLOCKIERT, status=429, meldung="x", wartezeit=60)
    erg, rest = await d.abrufen("https://a.example.org/p", f)
    assert erg.art == fetch.BLOCKIERT and rest == 0
    erg, rest = await d.abrufen("https://a.example.org/q", _ok())
    assert erg is None and 55 < rest <= 60
    erg, rest = await d.abrufen("https://b.example.org/q", _ok())
    assert erg is not None                                # andere Seite nicht betroffen


async def test_pause_ohne_angabe_und_obergrenze():
    d = drossel.Drossel(abstand=0.0)

    async def f():
        return fetch.Abruf(fetch.BLOCKIERT, status=403, meldung="x")
    await d.abrufen("https://a.example.org/p", f)
    assert 1700 < d.pause_rest("a.example.org") <= drossel.PAUSE_STANDARD

    async def g():
        return fetch.Abruf(fetch.BLOCKIERT, status=429, meldung="x", wartezeit=10**9)
    await d.abrufen("https://c.example.org/p", g)
    assert d.pause_rest("c.example.org") <= drossel.PAUSE_MAX
