"""Ereignislogik und Abruflauf mit Attrappen, ohne laufendes Home Assistant."""
import types

from custom_components.dr37_lite import coordinator as co
from custom_components.dr37_lite import fetch
from custom_components.dr37_lite.const import (
    EVENT_BACK_IN_STOCK, EVENT_BELOW_LIMIT, EVENT_OUT_OF_STOCK, EVENT_PRICE_DROP,
    STATUS_BLOCKED, STATUS_ERROR, STATUS_FORBIDDEN, STATUS_OK, STATUS_UNREADABLE,
)


def D(**k):
    d = co.ItemData(last_ok_at="x", status=STATUS_OK)
    for a, b in k.items():
        setattr(d, a, b)
    return d


def test_erste_messung_ohne_ereignis():
    assert co.bewerte(co.ItemData(), D(price=5.0, available=True), 10.0) == []


def test_preissenkung():
    assert co.bewerte(D(price=10.0), D(price=9.0), None) == [EVENT_PRICE_DROP]
    assert co.bewerte(D(price=10.0), D(price=11.0), None) == []
    assert co.bewerte(D(price=10.0), D(price=10.0), None) == []


def test_verfuegbarkeit():
    assert co.bewerte(D(available=False), D(available=True), None) == [EVENT_BACK_IN_STOCK]
    assert co.bewerte(D(available=True), D(available=False), None) == [EVENT_OUT_OF_STOCK]
    assert co.bewerte(D(available=None), D(available=True), None) == []


def test_preisgrenze_nur_beim_uebergang():
    assert EVENT_BELOW_LIMIT in co.bewerte(D(price=120.0, available=True), D(price=99.0, available=True), 100.0)
    assert co.bewerte(D(price=90.0, available=True), D(price=89.0, available=True), 100.0) == [EVENT_PRICE_DROP]
    # ausverkauft zaehlt nicht als erfuellt, Rueckkehr in den Bestand schon
    ev = co.bewerte(D(price=90.0, available=False), D(price=90.0, available=True), 100.0)
    assert EVENT_BELOW_LIMIT in ev and EVENT_BACK_IN_STOCK in ev
    assert co.bewerte(D(price=90.0, available=True), D(price=90.0, available=False), 100.0) == [EVENT_OUT_OF_STOCK]


class Bus:
    def __init__(self):
        self.events = []

    def async_fire(self, name, data):
        self.events.append((name, data))


def baue(limit=None):
    c = co.Dr37LiteCoordinator.__new__(co.Dr37LiteCoordinator)
    bus = Bus()

    async def ausfuehren(f, *a):
        return f(*a)

    c.hass = types.SimpleNamespace(bus=bus, async_add_executor_job=ausfuehren)
    c.config_entry = types.SimpleNamespace(
        entry_id="e1", data={"url": "https://shop.example.org/p", "name": "Test"}, options={"price_limit": limit})
    c._store = types.SimpleNamespace(async_delay_save=lambda *a, **k: None)
    c.data = co.ItemData()
    c._loaded = True
    return c, bus


SEITE = ('<html><head><title>T</title><script type="application/ld+json">{{"@type":"Product","offers":'
         '{{"price":"{p}","priceCurrency":"EUR","availability":"https://schema.org/{a}"}}}}</script></head></html>')


async def lauf(c, html=None, abruf=None):
    async def holen(_hass, _url):
        return abruf or fetch.Abruf(fetch.OK, html=html, status=200)
    echt = fetch.holen
    fetch.holen = holen
    try:
        return await c._async_update_data()
    finally:
        fetch.holen = echt


async def test_ablauf_ereignisse_und_tiefstpreis():
    c, bus = baue(limit=100.0)
    d = await lauf(c, SEITE.format(p="120.00", a="InStock"))
    assert d.price == 120.0 and d.status == STATUS_OK and d.lowest == 120.0 and bus.events == []
    d = await lauf(c, SEITE.format(p="99.00", a="InStock"))
    arten = [e[1]["type"] for e in bus.events]
    assert arten == [EVENT_PRICE_DROP, EVENT_BELOW_LIMIT] and d.lowest == 99.0
    await lauf(c, SEITE.format(p="110.00", a="InStock"))
    assert c.data.lowest == 99.0     # Tiefstpreis bleibt
    assert bus.events[0][1]["previous_price"] == 120.0 and bus.events[0][0] == "dr37_lite_event"


async def test_fehlerzustaende_aendern_nichts_und_loesen_nichts_aus():
    c, bus = baue()
    await lauf(c, SEITE.format(p="50.00", a="InStock"))
    n = len(bus.events)
    d = await lauf(c, abruf=fetch.Abruf(fetch.BLOCKIERT, status=403, meldung="HTTP 403"))
    assert d.status == STATUS_BLOCKED and d.price == 50.0
    d = await lauf(c, abruf=fetch.Abruf(fetch.FEHLER, meldung="ClientError"))
    assert d.status == STATUS_ERROR and d.price == 50.0
    d = await lauf(c, abruf=fetch.Abruf(fetch.GESPERRT, meldung="x"))
    assert d.status == STATUS_FORBIDDEN
    d = await lauf(c, "<html><body>nichts</body></html>")
    assert d.status == STATUS_UNREADABLE and d.price == 50.0
    d = await lauf(c, "<html><body>Bitte das CAPTCHA loesen</body></html>")
    assert d.status == STATUS_BLOCKED
    assert len(bus.events) == n
    d = await lauf(c, SEITE.format(p="50.00", a="InStock"))
    assert d.status == STATUS_OK and len(bus.events) == n   # kein Ereignis nur wegen der Pause
