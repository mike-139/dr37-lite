"""Ereignislogik und Abruflauf mit Attrappen, ohne laufendes Home Assistant."""
import types

from custom_components.dr37_lite import drossel, coordinator as co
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
    assert arten == [EVENT_PRICE_DROP, "new_low", EVENT_BELOW_LIMIT] and d.lowest == 99.0
    await lauf(c, SEITE.format(p="110.00", a="InStock"))
    assert c.data.lowest == 99.0     # Tiefstpreis bleibt
    assert bus.events[0][1]["previous_price"] == 120.0 and bus.events[0][0] == "dr37_lite_event"


async def test_fehlerzustaende_aendern_nichts_und_loesen_nichts_aus():
    c, bus = baue()
    await lauf(c, SEITE.format(p="50.00", a="InStock"))
    n = len(bus.events)
    d = await lauf(c, abruf=fetch.Abruf(fetch.BLOCKIERT, status=403, meldung="HTTP 403"))
    assert d.status == STATUS_BLOCKED and d.price == 50.0
    drossel._STANDARD._pause_bis.clear()      # Pause nach Ablehnung hier nicht Gegenstand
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


async def test_pause_nach_ablehnung_ruft_nicht_erneut_ab():
    c, bus = baue()
    await lauf(c, SEITE.format(p="50.00", a="InStock"))
    d = await lauf(c, abruf=fetch.Abruf(fetch.BLOCKIERT, status=429, meldung="HTTP 429", wartezeit=60))
    assert d.status == STATUS_BLOCKED
    aufrufe = []

    async def holen(_h, _u):
        aufrufe.append(1)
        return fetch.Abruf(fetch.OK, html=SEITE.format(p="40.00", a="InStock"), status=200)
    echt = fetch.holen
    fetch.holen = holen
    try:
        d = await c._async_update_data()
    finally:
        fetch.holen = echt
    assert aufrufe == [] and d.status == STATUS_BLOCKED and "Pause" in d.detail and d.price == 50.0


def test_meldungen_ohne_grenze_unveraendert():
    arten = [EVENT_PRICE_DROP, EVENT_BACK_IN_STOCK, EVENT_OUT_OF_STOCK]
    assert co.meldungsarten(arten, None) == arten


def test_meldungen_mit_grenze_keine_normale_preissenkung():
    assert co.meldungsarten([EVENT_PRICE_DROP], 100.0) == []
    assert co.meldungsarten([EVENT_PRICE_DROP, EVENT_BELOW_LIMIT], 100.0) == [EVENT_BELOW_LIMIT]
    assert co.meldungsarten([EVENT_OUT_OF_STOCK], 100.0) == [EVENT_OUT_OF_STOCK]
    assert co.meldungsarten([EVENT_BACK_IN_STOCK], 100.0) == [EVENT_BACK_IN_STOCK]
    # wieder lieferbar und schon unter der Grenze: nur die Meldung zur Preisgrenze
    assert co.meldungsarten([EVENT_BACK_IN_STOCK, EVENT_BELOW_LIMIT], 100.0) == [EVENT_BELOW_LIMIT]


async def test_nachrichten_mit_grenze_nur_grenze_und_verfuegbarkeit(monkeypatch):
    gesendet = []

    async def senden(hass, dienst, art, daten):
        gesendet.append(art)
    monkeypatch.setattr(co.benachrichtigung, "senden", senden)
    c, bus = baue(limit=100.0)
    c.config_entry.options["notify_service"] = ["mobile_app_x"]
    await lauf(c, SEITE.format(p="120.00", a="InStock"))
    await lauf(c, SEITE.format(p="110.00", a="InStock"))          # normale Senkung: keine Nachricht
    assert gesendet == []
    await lauf(c, SEITE.format(p="99.00", a="InStock"))           # Grenze erreicht
    assert gesendet == [EVENT_BELOW_LIMIT]
    await lauf(c, SEITE.format(p="99.00", a="OutOfStock"))        # ausverkauft wird gemeldet
    await lauf(c, SEITE.format(p="99.00", a="InStock"))           # wieder da, unter Grenze: nur Grenze
    assert gesendet == [EVENT_BELOW_LIMIT, EVENT_OUT_OF_STOCK, EVENT_BELOW_LIMIT]
    # das Ereignis fuer Automationen gibt es trotzdem fuer jede Art
    arten = [e[1]["type"] for e in bus.events]
    assert EVENT_PRICE_DROP in arten and EVENT_BACK_IN_STOCK in arten


async def test_nachrichten_ohne_grenze_wie_bisher(monkeypatch):
    gesendet = []

    async def senden(hass, dienst, art, daten):
        gesendet.append(art)
    monkeypatch.setattr(co.benachrichtigung, "senden", senden)
    c, _ = baue(limit=None)
    c.config_entry.options["notify_service"] = ["mobile_app_x"]
    await lauf(c, SEITE.format(p="120.00", a="InStock"))
    await lauf(c, SEITE.format(p="110.00", a="InStock"))
    assert gesendet == ["new_low"]       # Preissenkung unter den bisherigen Tiefstpreis: eine Meldung, die genauere


async def test_wieder_verfuegbar_loest_ereignis_aus():
    c, bus = baue()
    await lauf(c, SEITE.format(p="299.00", a="OutOfStock"))
    assert bus.events == []
    await lauf(c, SEITE.format(p="299.00", a="InStock"))
    assert [e[1]["type"] for e in bus.events] == [EVENT_BACK_IN_STOCK]


def _utc(j, m, t, h, mi=0):
    from datetime import datetime
    from homeassistant.util import dt as dt_util
    return dt_util.as_utc(datetime(j, m, t, h, mi, tzinfo=dt_util.DEFAULT_TIME_ZONE))


def test_fenster_taeglich_ohne_datum():
    jetzt = _utc(2026, 12, 12, 9, 0)
    liste = co.fenster_liste("10:00:00", "12:00:00", None, jetzt)
    assert (_utc(2026, 12, 12, 10), _utc(2026, 12, 12, 12)) in liste
    assert (_utc(2026, 12, 13, 10), _utc(2026, 12, 13, 12)) in liste      # morgen wieder
    assert len(liste) == 3


def test_fenster_mit_datum_nur_einmal():
    jetzt = _utc(2026, 12, 12, 9, 0)
    assert co.fenster_liste("10:00:00", "12:00:00", "2026-12-15", jetzt) == [
        (_utc(2026, 12, 15, 10), _utc(2026, 12, 15, 12))]


def test_fenster_ueber_mitternacht():
    jetzt = _utc(2026, 12, 12, 9, 0)
    assert co.fenster_liste("22:00:00", "02:00:00", "2026-12-15", jetzt) == [
        (_utc(2026, 12, 15, 22), _utc(2026, 12, 16, 2))]


def test_fenster_unvollstaendig_oder_gleich_ist_leer():
    jetzt = _utc(2026, 12, 12, 9, 0)
    assert co.fenster_liste(None, "12:00:00", None, jetzt) == []
    assert co.fenster_liste("10:00:00", None, None, jetzt) == []
    assert co.fenster_liste("10:00:00", "10:00:00", None, jetzt) == []
    assert co.fenster_liste("kaputt", "12:00:00", None, jetzt) == []


def test_neues_tief_nur_unter_dem_bisherigen_tiefstpreis():
    from custom_components.dr37_lite.const import EVENT_NEW_LOW
    # unter dem bisherigen Tiefstpreis: neues Tief (und normale Preissenkung)
    ev = co.bewerte(D(price=10.0, lowest=10.0), D(price=9.0, lowest=9.0), None)
    assert ev == [EVENT_PRICE_DROP, EVENT_NEW_LOW]
    # gesunken, aber nicht unter dem frueheren Tief: kein neues Tief
    assert co.bewerte(D(price=12.0, lowest=8.0), D(price=10.0, lowest=8.0), None) == [EVENT_PRICE_DROP]
    # ohne bekanntes Tief (z. B. Daten vor dem Update): kein neues Tief
    assert co.bewerte(D(price=10.0, lowest=None), D(price=9.0, lowest=9.0), None) == [EVENT_PRICE_DROP]


def test_neues_tief_ersetzt_die_preissenkung_in_der_nachricht_und_schweigt_mit_grenze():
    from custom_components.dr37_lite.const import EVENT_NEW_LOW
    assert co.meldungsarten([EVENT_PRICE_DROP, EVENT_NEW_LOW], None) == [EVENT_NEW_LOW]
    assert co.meldungsarten([EVENT_PRICE_DROP], None) == [EVENT_PRICE_DROP]
    assert co.meldungsarten([EVENT_PRICE_DROP, EVENT_NEW_LOW], 100.0) == []
