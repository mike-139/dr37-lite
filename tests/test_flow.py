"""Einrichtungsdialog und Entitaeten im Home-Assistant-Testsystem."""
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dr37_lite import fetch
from custom_components.dr37_lite.const import DOMAIN

SEITE = ('<html><head><title>Grafikkarte X</title><script type="application/ld+json">{"@type":"Product",'
         '"offers":{"price":"299.00","priceCurrency":"EUR","availability":"https://schema.org/InStock"}}'
         '</script></head></html>')


@pytest.fixture(autouse=True)
def _aktivieren(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def _kein_netz():
    """Kein Netz und kein DNS: Abruf und Adresspruefung ersetzen."""
    holen = {"abruf": fetch.Abruf(fetch.OK, html=SEITE, status=200), "n": 0}

    async def _holen(_hass, _url):
        holen["n"] += 1
        return holen["abruf"]
    with patch("custom_components.dr37_lite.fetch.holen", _holen), \
         patch("custom_components.dr37_lite.config_flow.fetch.holen", _holen), \
         patch("custom_components.dr37_lite.coordinator.fetch.holen", _holen):
        yield holen


async def _start(hass, **eingabe):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "user"
    daten = {"url": "https://shop.example.org/p/1", "interval": 60, "agb_ok": True}
    daten.update(eingabe)
    return await hass.config_entries.flow.async_configure(r["flow_id"], daten)


async def test_flow_erfolg(hass):
    r = await _start(hass, price_limit=250)
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "confirm"
    assert "299.00" in r["description_placeholders"]["price"]
    assert r["description_placeholders"]["name"] == "Grafikkarte X"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"]["price_limit"] == 250.0 and r["data"]["interval"] == 60
    await hass.async_block_till_done()
    st = hass.states.get("sensor.dr37_lite_grafikkarte_x_price")
    assert st is not None and st.state == "299.0"
    assert hass.states.get("binary_sensor.dr37_lite_grafikkarte_x_available").state == "on"
    assert hass.states.get("sensor.dr37_lite_grafikkarte_x_lowest_price").state == "299.0"
    assert hass.states.get("sensor.dr37_lite_grafikkarte_x_source").state == "ok"
    assert hass.states.get("button.dr37_lite_grafikkarte_x_check_now") is not None
    assert float(hass.states.get("number.dr37_lite_grafikkarte_x_check_interval").state) == 60


async def test_flow_fehler(hass, _kein_netz):
    r = await _start(hass, url="http://shop.example.org/")
    assert r["errors"]["url"] == "invalid_url"
    r = await _start(hass, agb_ok=False)
    assert r["errors"]["agb_ok"] == "terms_required"
    for art, fehler in ((fetch.BLOCKIERT, "blocked"), (fetch.GESPERRT, "forbidden"), (fetch.FEHLER, "fetch_failed")):
        _kein_netz["abruf"] = fetch.Abruf(art, status=403, meldung="x")
        hass.data.get(DOMAIN, {}).get("drossel") and hass.data[DOMAIN]["drossel"]._pause_bis.clear()
        r = await _start(hass)
        assert r.get("errors", {}).get("base") == fehler, (art, r)
    hass.data[DOMAIN]["drossel"]._pause_bis.clear()
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html="<html>leer</html>", status=200)
    assert (await _start(hass))["errors"]["base"] == "unreadable"
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html="<html>bitte CAPTCHA</html>", status=200)
    assert (await _start(hass))["errors"]["base"] == "blocked"


async def test_flow_doppelt(hass):
    r = await _start(hass)
    await hass.config_entries.flow.async_configure(r["flow_id"], {})
    r = await _start(hass, url="https://shop.example.org/p/1/")
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


async def test_optionen_und_entfernen(hass):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u",
                        data={"url": "https://shop.example.org/p/2", "name": "Zwei", "interval": 60, "price_limit": None})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.runtime_data.limit is None
    async def dienst(call):
        pass
    hass.services.async_register("notify", "mobile_app_test", dienst)
    hass.services.async_register("notify", "mobile_app_zweit", dienst)
    assert e.runtime_data.notify_services == []
    r = await hass.config_entries.options.async_init(e.entry_id)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"interval": 30, "price_limit": 100, "notify_service": ["mobile_app_test", "mobile_app_zweit"]})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert e.runtime_data.limit == 100.0
    assert e.runtime_data.notify_services == ["mobile_app_test", "mobile_app_zweit"]
    assert e.runtime_data.update_interval.total_seconds() == 1800
    assert await hass.config_entries.async_remove(e.entry_id)


async def test_ereignis_auf_dem_bus(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u3",
                        data={"url": "https://shop.example.org/p/3", "name": "Drei", "interval": 60, "price_limit": 250.0})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    ereignisse = []
    @callback
    def _merken(ev):
        ereignisse.append(ev.data)
    hass.bus.async_listen("dr37_lite_event", _merken)
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=SEITE.replace("299.00", "240.00"), status=200)
    await e.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert [x["type"] for x in ereignisse] == ["price_drop", "new_low", "below_limit"]
    assert ereignisse[0]["name"] == "Drei" and ereignisse[0]["price"] == 240.0


async def test_pause_nach_ablehnung_gilt_auch_beim_einrichten(hass, _kein_netz):
    _kein_netz["abruf"] = fetch.Abruf(fetch.BLOCKIERT, status=429, meldung="HTTP 429", wartezeit=60)
    r = await _start(hass)
    assert r["errors"]["base"] == "rate_limited"
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=SEITE, status=200)
    r = await _start(hass)
    assert r["errors"]["base"] == "rate_limited"          # Pause laeuft noch, kein neuer Abruf


async def test_dienst_alle_pruefen(hass, _kein_netz):
    for nr in (1, 2):
        e = MockConfigEntry(domain=DOMAIN, title=f"T{nr}", unique_id=f"u{nr}",
                            data={"url": f"https://shop{nr}.example.org/p", "name": f"A{nr}", "interval": 60})
        e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(hass.config_entries.async_entries(DOMAIN)[0].entry_id)
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, "check_all")
    zaehler = []
    echt = _kein_netz["abruf"]

    async def _holen(_h, _u):
        zaehler.append(1)
        return echt
    with patch("custom_components.dr37_lite.coordinator.fetch.holen", _holen):
        await hass.services.async_call(DOMAIN, "check_all", blocking=True)
    assert len(hass.config_entries.async_loaded_entries(DOMAIN)) == 2 and len(zaehler) == 2


async def test_testmeldung_und_letzte_pruefung(hass, _kein_netz):
    aufrufe = []

    async def dienst(call):
        aufrufe.append(dict(call.data))
    hass.services.async_register("notify", "mobile_app_test", dienst)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u9",
                        data={"url": "https://shop.example.org/p/9", "name": "Neun", "interval": 60,
                              "notify_service": ["mobile_app_test"]})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    zustand = hass.states.get("sensor.dr37_lite_neun_last_check") or hass.states.get("sensor.dr37_lite_neun_letzte_prufung")
    assert zustand is not None and zustand.state not in ("unknown", "unavailable")
    await hass.services.async_call(DOMAIN, "test_notification", blocking=True)
    assert len(aufrufe) == 1 and "TEST Neun" in aufrufe[0]["title"] and "https://shop.example.org/p/9" in aufrufe[0]["message"]
    assert aufrufe[0]["data"]["url"] == "https://shop.example.org/p/9"


async def test_testmeldung_ohne_dienst_meldet_fehler(hass, _kein_netz):
    import pytest
    from homeassistant.exceptions import ServiceValidationError
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u10",
                        data={"url": "https://shop.example.org/p/10", "name": "Zehn", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "test_notification", blocking=True)


async def test_anzeige_in_home_assistant(hass, _kein_netz):
    from homeassistant.components import persistent_notification as pn
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u11",
                        data={"url": "https://shop.example.org/p/11", "name": "Elf", "interval": 60,
                              "persistent_notification": True, "price_limit": 250.0})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert not pn._async_get_or_create_notifications(hass)          # erste Messung: nichts
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=SEITE.replace("299.00", "240.00"), status=200)
    await e.runtime_data.async_refresh()
    await hass.async_block_till_done()
    n = pn._async_get_or_create_notifications(hass)
    assert f"dr37_lite_{e.entry_id}_below_limit" in n
    assert f"dr37_lite_{e.entry_id}_price_drop" not in n            # mit Preisgrenze keine normale Preissenkung
    inhalt = n[f"dr37_lite_{e.entry_id}_below_limit"]
    assert "Elf" in inhalt["title"] and "(https://shop.example.org/p/11)" in inhalt["message"]
    await hass.services.async_call(DOMAIN, "test_notification", blocking=True)   # zaehlt als eingestellt


async def test_anzeige_ohne_grenze_zeigt_preissenkung(hass, _kein_netz):
    from homeassistant.components import persistent_notification as pn
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u11b",
                        data={"url": "https://shop.example.org/p/11b", "name": "Elfb", "interval": 60,
                              "persistent_notification": True})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=SEITE.replace("299.00", "240.00"), status=200)
    await e.runtime_data.async_refresh()
    await hass.async_block_till_done()
    n = pn._async_get_or_create_notifications(hass)
    assert f"dr37_lite_{e.entry_id}_new_low" in n                    # genauere Meldung statt der Preissenkung
    assert f"dr37_lite_{e.entry_id}_price_drop" not in n


async def test_optionen_speichern_anzeige(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u12",
                        data={"url": "https://shop.example.org/p/12", "name": "Zwoelf", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.runtime_data.persistent is False
    r = await hass.config_entries.options.async_init(e.entry_id)
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"interval": 30, "persistent_notification": True})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert e.runtime_data.persistent is True


def _fenster(minuten_ab_jetzt_start, minuten_ab_jetzt_ende):
    """(Datum, Beginn, Ende) in lokaler Zeit, wie der Dialog sie liefert."""
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    j = dt_util.now()
    a, b = j + timedelta(minutes=minuten_ab_jetzt_start), j + timedelta(minutes=minuten_ab_jetzt_ende)
    return a.strftime("%Y-%m-%d"), a.strftime("%H:%M:%S"), b.strftime("%H:%M:%S")


async def _tick(hass, freezer, **dauer):
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    freezer.tick(timedelta(**dauer))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def test_drop_zeitfenster_mit_datum_einmalig(hass, _kein_netz, freezer):
    from datetime import timedelta
    datum, start, ende = _fenster(10, 20)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u13",
                        data={"url": "https://shop.example.org/p/13", "name": "Dreizehn", "interval": 60,
                              "drop_date": datum, "drop_start": start, "drop_end": ende, "drop_interval": 2})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    c = e.runtime_data
    assert c.update_interval == timedelta(minutes=60)               # vor dem Fenster normal
    await _tick(hass, freezer, minutes=11)
    assert c.update_interval == timedelta(minutes=2)                # im Fenster kurz
    await _tick(hass, freezer, minutes=10)
    assert c.update_interval == timedelta(minutes=60)               # danach wieder normal
    await _tick(hass, freezer, hours=24, minutes=1)                 # am naechsten Tag nicht erneut
    assert c.update_interval == timedelta(minutes=60)
    assert c.naechste_grenze(__import__("homeassistant.util.dt", fromlist=["utcnow"]).utcnow()) is None


async def test_drop_zeitfenster_taeglich_ohne_datum(hass, _kein_netz, freezer):
    from datetime import timedelta
    _datum, start, ende = _fenster(10, 20)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u13b",
                        data={"url": "https://shop.example.org/p/13b", "name": "Dreizehnb", "interval": 60,
                              "drop_start": start, "drop_end": ende, "drop_interval": 2})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    c = e.runtime_data
    assert c.update_interval == timedelta(minutes=60)
    await _tick(hass, freezer, minutes=11)
    assert c.update_interval == timedelta(minutes=2)
    await _tick(hass, freezer, minutes=10)
    assert c.update_interval == timedelta(minutes=60)
    await _tick(hass, freezer, hours=23, minutes=50)                # naechster Tag, mitten im Fenster
    assert c.update_interval == timedelta(minutes=2)
    await _tick(hass, freezer, minutes=10)
    assert c.update_interval == timedelta(minutes=60)


async def test_start_mitten_im_fenster_und_nie_laenger_als_normal(hass, _kein_netz):
    from datetime import timedelta
    datum, start, ende = _fenster(-5, 30)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u14",
                        data={"url": "https://shop.example.org/p/14", "name": "Vierzehn", "interval": 1,
                              "drop_date": datum, "drop_start": start, "drop_end": ende, "drop_interval": 5})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.runtime_data.update_interval == timedelta(minutes=1)    # Fensterabstand nie laenger als normal


async def test_drop_fenster_pruefung_im_dialog(hass, _kein_netz):
    _datum, start, ende = _fenster(10, 20)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    basis = {"url": "https://shop.example.org/p/15", "interval": 1, "agb_ok": True}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {**basis, "drop_start": start})
    assert r["errors"]["base"] == "drop_window_incomplete"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {**basis, "drop_date": "2030-01-01"})
    assert r["errors"]["base"] == "drop_window_incomplete"           # Datum allein genuegt nicht
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {**basis, "drop_start": start, "drop_end": start})
    assert r["errors"]["base"] == "drop_window_order"                # gleiche Uhrzeit
    r = await hass.config_entries.flow.async_configure(              # Ende vor Beginn: ueber Mitternacht, erlaubt
        r["flow_id"], {**basis, "drop_start": ende, "drop_end": start, "drop_interval": 2})
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "confirm"


async def test_dialog_taegliches_fenster_wird_gespeichert(hass, _kein_netz):
    r = await _start(hass, drop_start="10:00:00", drop_end="12:00:00", drop_interval=3)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["data"]["drop_start"] == "10:00:00" and r["data"]["drop_end"] == "12:00:00"
    assert r["data"]["drop_date"] is None and "price_drop_percent" not in r["data"]


async def test_optionen_drop_fenster(hass, _kein_netz):
    datum, start, ende = _fenster(10, 20)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u16",
                        data={"url": "https://shop.example.org/p/16", "name": "Sechzehn", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    r = await hass.config_entries.options.async_init(e.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"interval": 60, "drop_end": ende})
    assert r["type"] is FlowResultType.FORM and r["errors"]["base"] == "drop_window_incomplete"
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"interval": 60, "drop_start": start, "drop_end": ende, "drop_date": datum,
                       "drop_interval": 1})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    c = e.runtime_data
    assert c.drop_interval == 1 and c.naechste_grenze(__import__("homeassistant.util.dt", fromlist=["utcnow"]).utcnow())


async def test_zahlenfelder_und_schalter_ohne_neuladen(hass, _kein_netz):
    from datetime import timedelta
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u17",
                        data={"url": "https://shop.example.org/p/17", "name": "Siebzehn", "interval": 60,
                              "price_limit": 250.0})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    c = e.runtime_data
    grenze = "number.dr37_lite_siebzehn_price_limit"
    abstand = "number.dr37_lite_siebzehn_check_interval"
    schalter = "switch.dr37_lite_siebzehn_also_show_in_notifications"
    assert float(hass.states.get(grenze).state) == 250.0
    assert float(hass.states.get(abstand).state) == 60
    assert hass.states.get(schalter).state == "off"
    abrufe = _kein_netz["n"]

    await hass.services.async_call("number", "set_value", {"entity_id": grenze, "value": 199.5}, blocking=True)
    await hass.services.async_call("number", "set_value", {"entity_id": abstand, "value": 15}, blocking=True)
    await hass.services.async_call("switch", "turn_on", {"entity_id": schalter}, blocking=True)
    await hass.async_block_till_done()

    assert e.runtime_data is c                                   # nicht neu geladen
    assert _kein_netz["n"] == abrufe                             # kein neuer Abruf
    assert c.limit == 199.5 and c.normal_interval == 15 and c.persistent is True
    assert c.update_interval == timedelta(minutes=15)            # Abstand sofort umgestellt
    assert float(hass.states.get(grenze).state) == 199.5
    assert float(hass.states.get(abstand).state) == 15
    assert hass.states.get(schalter).state == "on"
    assert e.options["price_limit"] == 199.5 and e.options["interval"] == 15

    await hass.services.async_call("number", "set_value", {"entity_id": grenze, "value": 0}, blocking=True)
    await hass.async_block_till_done()
    assert c.limit is None and float(hass.states.get(grenze).state) == 0
    assert e.runtime_data is c and _kein_netz["n"] == abrufe

    # eine Aenderung im Dialog laedt dagegen weiter neu
    r = await hass.config_entries.options.async_init(e.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"interval": 30})
    await hass.async_block_till_done()
    assert e.runtime_data is not c and e.runtime_data.normal_interval == 30


async def test_gleicher_wert_blockiert_spaetere_dialogaenderung_nicht(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u17b",
                        data={"url": "https://shop.example.org/p/17b", "name": "Siebzehnb", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    c = e.runtime_data
    await hass.services.async_call("number", "set_value", {
        "entity_id": "number.dr37_lite_siebzehnb_check_interval", "value": 60}, blocking=True)
    await hass.async_block_till_done()
    assert c.eigene_aenderung is False
    r = await hass.config_entries.options.async_init(e.entry_id)
    await hass.config_entries.options.async_configure(r["flow_id"], {"interval": 30})
    await hass.async_block_till_done()
    assert e.runtime_data is not c


async def test_preisgrenze_ohne_einstellung(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u18",
                        data={"url": "https://shop.example.org/p/18", "name": "Achtzehn", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get("number.dr37_lite_achtzehn_price_limit").state) == 0
    assert e.runtime_data.limit is None


async def test_alte_sensoren_und_einstellungen_werden_umgebaut(hass, _kein_netz):
    from homeassistant.helpers import entity_registry as er
    e = MockConfigEntry(
        domain=DOMAIN, title="T", unique_id="u19",
        data={"url": "https://shop.example.org/p/19", "name": "Neunzehn", "interval": 60,
              "price_limit": 40.0, "price_drop_percent": 10.0,
              "drop_start": "2026-12-15 10:00:00", "drop_end": "2026-12-15 12:30:00", "drop_interval": 2})
    e.add_to_hass(hass)
    reg = er.async_get(hass)
    for schluessel in ("price_limit", "interval", "target_price", "drop_percent"):
        reg.async_get_or_create("sensor", DOMAIN, f"{e.entry_id}_{schluessel}", config_entry=e)
    reg.async_get_or_create("sensor", DOMAIN, f"{e.entry_id}_price", config_entry=e)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    for schluessel in ("price_limit", "interval", "target_price", "drop_percent"):
        assert reg.async_get_entity_id("sensor", DOMAIN, f"{e.entry_id}_{schluessel}") is None
    assert reg.async_get_entity_id("sensor", DOMAIN, f"{e.entry_id}_price") is not None
    assert "price_drop_percent" not in e.data and e.data["price_limit"] == 40.0
    assert e.data["drop_date"] == "2026-12-15"
    assert e.data["drop_start"] == "10:00:00" and e.data["drop_end"] == "12:30:00"
    assert e.runtime_data.limit == 40.0


async def test_neuer_abstand_aus_zahlenfeld_loest_naechste_pruefung_aus(hass, _kein_netz, freezer):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u20",
                        data={"url": "https://shop.example.org/p/20", "name": "Zwanzig", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    n0 = _kein_netz["n"]
    await hass.services.async_call("number", "set_value", {
        "entity_id": "number.dr37_lite_zwanzig_check_interval", "value": 5}, blocking=True)
    await hass.async_block_till_done()
    assert _kein_netz["n"] == n0                                  # sofort kein Abruf
    await _tick(hass, freezer, minutes=4, seconds=30)
    assert _kein_netz["n"] == n0                                  # noch nicht faellig
    await _tick(hass, freezer, seconds=40)
    assert _kein_netz["n"] == n0 + 1                              # nach 5 Minuten geprueft


async def test_andere_einstellung_verschiebt_die_naechste_pruefung_nicht(hass, _kein_netz, freezer):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u21",
                        data={"url": "https://shop.example.org/p/21", "name": "Einundzwanzig", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    n0 = _kein_netz["n"]
    await hass.services.async_call("number", "set_value", {
        "entity_id": "number.dr37_lite_einundzwanzig_check_interval", "value": 5}, blocking=True)
    await _tick(hass, freezer, minutes=1, seconds=30)
    await hass.services.async_call("number", "set_value", {
        "entity_id": "number.dr37_lite_einundzwanzig_price_limit", "value": 30}, blocking=True)
    await hass.services.async_call("switch", "turn_on", {
        "entity_id": "switch.dr37_lite_einundzwanzig_also_show_in_notifications"},
        blocking=True)
    await _tick(hass, freezer, minutes=3, seconds=40)             # 5:10 nach der Abstandsaenderung
    assert _kein_netz["n"] == n0 + 1


async def _einrichten(hass, name, **extra):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id=f"u-{name}",
                        data={"url": f"https://shop.example.org/p/{name}", "name": name, "interval": 60, **extra})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e


async def _preis_setzen(hass, e, holen, preis):
    holen["abruf"] = fetch.Abruf(fetch.OK, html=SEITE.replace("299.00", preis), status=200)
    await e.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_hoechstpreis_steigt_nur_und_bleibt_sonst(hass, _kein_netz):
    e = await _einrichten(hass, "Hoch")
    sid = "sensor.dr37_lite_hoch_highest_price"
    assert hass.states.get(sid).state == "299.0"
    await _preis_setzen(hass, e, _kein_netz, "320.00")
    assert hass.states.get(sid).state == "320.0"
    since = hass.states.get(sid).attributes["since"]
    assert since
    await _preis_setzen(hass, e, _kein_netz, "250.00")
    assert hass.states.get(sid).state == "320.0" and hass.states.get(sid).attributes["since"] == since
    assert hass.states.get("sensor.dr37_lite_hoch_lowest_price").state == "250.0"


async def test_alte_gespeicherte_daten_ohne_hoechstpreis_laden(hass, _kein_netz, hass_storage):
    hass_storage["dr37_lite.alt1"] = {"version": 1, "key": "dr37_lite.alt1", "data": {
        "price": 280.0, "available": True, "currency": "EUR", "title": "Alt", "lowest": 270.0,
        "lowest_at": "2026-12-01T10:00:00+00:00", "status": "ok", "detail": "",
        "checked_at": "2026-12-01T10:00:00+00:00", "last_ok_at": "2026-12-01T10:00:00+00:00"}}
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u-alt", entry_id="alt1",
                        data={"url": "https://shop.example.org/p/alt", "name": "Alt", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    # Hoechstpreis beginnt mit dem Preis der ersten Pruefung nach dem Update, der Tiefstpreis bleibt
    assert hass.states.get("sensor.dr37_lite_alt_highest_price").state == "299.0"
    assert hass.states.get("sensor.dr37_lite_alt_lowest_price").state == "270.0"


def _diff_ids(name):
    return (f"sensor.dr37_lite_{name}_difference_to_price_limit",
            f"sensor.dr37_lite_{name}_difference_to_price_limit_percent")


def _da(hass, name):
    from homeassistant.helpers import entity_registry as er
    reg = er.async_get(hass)
    zustand = [hass.states.get(e) is not None for e in _diff_ids(name)]
    eintrag = [reg.async_get(e) is not None for e in _diff_ids(name)]
    assert zustand == eintrag                           # nie ein Rest in der Registry
    assert zustand[0] == zustand[1]                     # beide oder keiner
    return zustand[0]


async def test_ersparnis_nur_auf_oder_unter_der_grenze(hass, _kein_netz):
    e = await _einrichten(hass, "Diff", price_limit=250.0)      # Preis 299: ueber der Grenze
    assert not _da(hass, "diff")
    await _preis_setzen(hass, e, _kein_netz, "240.00")          # unter der Grenze: erscheint
    euro, prozent = _diff_ids("diff")
    assert hass.states.get(euro).state == "10.0"                # 250 - 240, positive Ersparnis
    assert hass.states.get(prozent).state == "4.2"              # 10 / 240 * 100
    assert hass.states.get(prozent).attributes["unit_of_measurement"] == "%"
    await _preis_setzen(hass, e, _kein_netz, "250.00")          # genau auf der Grenze: 0
    assert hass.states.get(euro).state == "0.0" and hass.states.get(prozent).state == "0.0"
    await _preis_setzen(hass, e, _kein_netz, "260.00")          # wieder darueber: weg
    assert not _da(hass, "diff")
    await _preis_setzen(hass, e, _kein_netz, "200.00")          # wieder darunter: da, gleiche ID
    assert hass.states.get(euro).state == "50.0" and hass.states.get(prozent).state == "25.0"


async def test_ersparnis_prozent_bezogen_auf_den_preis(hass, _kein_netz):
    e = await _einrichten(hass, "Bsp", price_limit=30.0)
    await _preis_setzen(hass, e, _kein_netz, "27.00")
    assert hass.states.get(_diff_ids("bsp")[0]).state == "3.0"
    assert hass.states.get(_diff_ids("bsp")[1]).state == "11.1"  # 3 / 27 * 100


async def test_ersparnis_nur_mit_preisgrenze(hass, _kein_netz):
    e = await _einrichten(hass, "Ohne")                         # Preis 299, keine Grenze
    assert not _da(hass, "ohne")
    c = e.runtime_data
    await c.async_setze(price_limit=350.0)                      # Grenze ueber dem Preis: erscheint
    await hass.async_block_till_done()
    euro, prozent = _diff_ids("ohne")
    assert hass.states.get(euro).state == "51.0" and hass.states.get(prozent).state == "17.1"
    await c.async_setze(price_limit=0)                          # Grenze auf 0: verschwindet
    await hass.async_block_till_done()
    assert not _da(hass, "ohne")
    await c.async_setze(price_limit=300.0)
    await hass.async_block_till_done()
    assert hass.states.get(euro).state == "1.0"
    await c.async_setze(price_limit=250.0)                      # Preis liegt jetzt darueber: weg
    await hass.async_block_till_done()
    assert not _da(hass, "ohne")
    assert e.runtime_data is c and e.state.value == "loaded"    # ohne Neuladen


async def test_ersparnis_nach_neuladen_ohne_grenze_oder_ueber_grenze_weg(hass, _kein_netz):
    e = await _einrichten(hass, "Neu", price_limit=350.0)
    assert _da(hass, "neu")
    hass.config_entries.async_update_entry(e, data={**e.data, "price_limit": 250.0},
                                           options={"price_limit": 250.0})   # Neuladen, Preis darueber
    await hass.async_block_till_done()
    assert not _da(hass, "neu")
    hass.config_entries.async_update_entry(e, data={**e.data, "price_limit": 350.0},
                                           options={"price_limit": 350.0})
    await hass.async_block_till_done()
    assert _da(hass, "neu")
    hass.config_entries.async_update_entry(e, data={**e.data, "price_limit": None},
                                           options={"price_limit": None})
    await hass.async_block_till_done()
    assert not _da(hass, "neu")


async def test_ereignis_neues_tief_auf_dem_bus(hass, _kein_netz):
    e = await _einrichten(hass, "Tief")
    ereignisse = []

    @callback
    def _merken(ev):
        ereignisse.append(ev.data["type"])
    hass.bus.async_listen("dr37_lite_event", _merken)
    await _preis_setzen(hass, e, _kein_netz, "280.00")
    await _preis_setzen(hass, e, _kein_netz, "290.00")          # gestiegen: nichts
    await _preis_setzen(hass, e, _kein_netz, "285.00")          # gesunken, aber nicht unter 280: nur Preissenkung
    assert ereignisse == ["price_drop", "new_low", "price_drop"]


BILD_SEITE = SEITE.replace("<title>", '<meta property="og:image" content="https://cdn.example.org/foto.png"><title>')
PNG_DATEN = b"\x89PNG\r\n\x1a\n" + b"0" * 50


async def test_produktfoto_wird_geladen_und_nur_bei_neuer_adresse_neu(hass, _kein_netz):
    from homeassistant.components.image import async_get_image
    from homeassistant.exceptions import HomeAssistantError
    geladen = []

    async def _bild(_hass, url):
        geladen.append(url)
        return PNG_DATEN, "image/png"
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=BILD_SEITE, status=200)
    with patch("custom_components.dr37_lite.fetch.bild_holen", _bild):
        e = await _einrichten(hass, "Foto")
        eid = "image.dr37_lite_foto_photo"
        bild = await async_get_image(hass, eid)
        assert bild.content == PNG_DATEN and bild.content_type == "image/png"
        await async_get_image(hass, eid)
        assert geladen == ["https://cdn.example.org/foto.png"]          # zweiter Zugriff aus dem Zwischenspeicher
        _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=BILD_SEITE.replace("foto.png", "neu.png"), status=200)
        await e.runtime_data.async_refresh()
        await hass.async_block_till_done()
        await async_get_image(hass, eid)
        assert geladen[-1] == "https://cdn.example.org/neu.png" and len(geladen) == 2


async def test_produktfoto_ohne_bild_auf_der_seite(hass, _kein_netz):
    from homeassistant.components.image import async_get_image
    from homeassistant.exceptions import HomeAssistantError
    await _einrichten(hass, "OhneFoto")
    with pytest.raises(HomeAssistantError):
        await async_get_image(hass, "image.dr37_lite_ohnefoto_photo")


async def test_produktfoto_nicht_waehrend_der_pause_nach_ablehnung(hass, _kein_netz):
    from homeassistant.components.image import async_get_image
    from homeassistant.exceptions import HomeAssistantError
    from custom_components.dr37_lite import drossel

    async def _bild(_hass, url):
        raise AssertionError("wuerde laden")
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=BILD_SEITE, status=200)
    with patch("custom_components.dr37_lite.fetch.bild_holen", _bild):
        await _einrichten(hass, "Pause")
        drossel.fuer(hass)._pause_bis["cdn.example.org"] = __import__("time").monotonic() + 600
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, "image.dr37_lite_pause_photo")


async def test_diagnose_ohne_adressen_und_zugangsdaten(hass, _kein_netz):
    import json
    from custom_components.dr37_lite import diagnostics
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=BILD_SEITE, status=200)
    e = await _einrichten(hass, "Diag", price_limit=250.0, notify_service=["mobile_app_mikes_handy"])
    d = await diagnostics.async_get_config_entry_diagnostics(hass, e)
    text = json.dumps(d, default=str)
    assert "shop.example.org" not in text and "cdn.example.org" not in text      # keine Adresse
    assert "mobile_app_mikes_handy" not in text                                  # kein Dienstname
    assert d["daten"]["status"] == "ok" and d["daten"]["price"] == 299.0
    assert d["daten"]["highest"] == 299.0 and d["daten"]["image_url"] == "**REDACTED**"
    assert d["einstellungen"]["price_limit"] == 250.0 and d["einstellungen"]["url"] == "**REDACTED**"
    assert d["pause_rest_sekunden"] == 0
    from custom_components.dr37_lite import drossel
    drossel.fuer(hass)._pause_bis["shop.example.org"] = __import__("time").monotonic() + 600
    d = await diagnostics.async_get_config_entry_diagnostics(hass, e)
    assert 590 <= d["pause_rest_sekunden"] <= 600


async def test_diagnose_zeigt_die_ursache_bei_blockade(hass, _kein_netz):
    from custom_components.dr37_lite import diagnostics
    _kein_netz["abruf"] = fetch.Abruf(fetch.OK, html=SEITE, status=200)
    e = await _einrichten(hass, "Blockiert")
    _kein_netz["abruf"] = fetch.Abruf(fetch.BLOCKIERT, status=429, meldung="HTTP 429, Wartezeit laut Webseite: 60", wartezeit=60)
    await e.runtime_data.async_refresh()
    d = await diagnostics.async_get_config_entry_diagnostics(hass, e)
    assert d["daten"]["status"] == "blocked" and "429" in d["daten"]["detail"]


async def _alt_einrichten(hass, name, gespeichert, mit_sensor=True):
    from homeassistant.helpers import entity_registry as er
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id=f"u-{name}", entry_id=f"id{name}",
                        data={"url": f"https://shop.example.org/p/{name}", "name": name, "interval": 60})
    e.add_to_hass(hass)
    if mit_sensor:
        er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"id{name}_price", config_entry=e,
                                               suggested_object_id=f"verlauf_{name}_price")
    return e


def _verlauf_merken(monkeypatch, antwort):
    from custom_components.dr37_lite import verlauf
    aufrufe = []

    async def _preise(hass, eid):
        aufrufe.append(eid)
        return antwort
    monkeypatch.setattr(verlauf, "preise", _preise)
    return aufrufe


ALT = {"price": 299.0, "available": True, "currency": "EUR", "title": "Alt", "lowest": 280.0,
       "lowest_at": "2026-12-01T10:00:00+00:00", "highest": 299.0, "highest_at": "2026-12-13T12:30:00+00:00",
       "status": "ok", "detail": "", "checked_at": "2026-12-13T12:30:00+00:00",
       "last_ok_at": "2026-12-13T12:30:00+00:00"}


async def test_hoechstpreis_aus_dem_verlauf_nachtragen(hass, _kein_netz, hass_storage, monkeypatch):
    hass_storage["dr37_lite.idv1"] = {"version": 1, "key": "dr37_lite.idv1", "data": dict(ALT)}
    t = dt_util.utcnow() - timedelta(hours=5)
    aufrufe = _verlauf_merken(monkeypatch, [(295.0, t - timedelta(hours=1)), (310.0, t), (299.0, t + timedelta(hours=1))])
    e = await _alt_einrichten(hass, "v1", ALT)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert aufrufe == ["sensor.verlauf_v1_price"]
    s = hass.states.get("sensor.dr37_lite_v1_highest_price")
    assert s.state == "310.0" and s.attributes["since"] == t.isoformat(timespec="seconds")
    assert e.runtime_data.data.verlauf_geprueft is True


async def test_verlauf_nur_einmal_und_nur_wenn_hoeher(hass, _kein_netz, hass_storage, monkeypatch):
    hass_storage["dr37_lite.idv2"] = {"version": 1, "key": "dr37_lite.idv2", "data": dict(ALT)}
    aufrufe = _verlauf_merken(monkeypatch, [(250.0, dt_util.utcnow() - timedelta(hours=2))])
    e = await _alt_einrichten(hass, "v2", ALT)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.dr37_lite_v2_highest_price").state == "299.0"    # Verlauf niedriger: unveraendert
    await hass.config_entries.async_reload(e.entry_id)
    await hass.async_block_till_done()
    assert len(aufrufe) == 1                                                         # kein zweites Mal


async def test_verlauf_neuer_artikel_ohne_abfrage(hass, _kein_netz, monkeypatch):
    aufrufe = _verlauf_merken(monkeypatch, [(999.0, dt_util.utcnow())])
    e = await _einrichten(hass, "vneu")
    assert aufrufe == []                                        # noch keine Entitaet, nichts nachzutragen
    assert e.runtime_data.data.verlauf_geprueft is True
    assert hass.states.get("sensor.dr37_lite_vneu_highest_price").state == "299.0"


async def test_verlauf_ohne_recorder_spaeter_erneut(hass, _kein_netz, hass_storage, monkeypatch):
    hass_storage["dr37_lite.idv3"] = {"version": 1, "key": "dr37_lite.idv3", "data": dict(ALT)}
    aufrufe = _verlauf_merken(monkeypatch, None)                # Recorder nicht verfuegbar
    e = await _alt_einrichten(hass, "v3", ALT)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.dr37_lite_v3_highest_price").state == "299.0"
    assert e.runtime_data.data.verlauf_geprueft is False        # beim naechsten Start nochmal versuchen


async def test_bestaetigung_verfuegbar_folgt_der_sprache(hass):
    for sprache, erwartet in (("en", "Yes"), ("de", "ja")):
        hass.config.language = sprache
        r = await _start(hass, url=f"https://shop.example.org/p/{sprache}")
        assert r["description_placeholders"]["available"] == erwartet
        hass.config_entries.flow.async_abort(r["flow_id"])


async def test_geraetemodell_folgt_der_sprache(hass):
    from homeassistant.helpers import device_registry as dr
    for sprache, erwartet, nr in (("en", "Product page", 31), ("de", "Produktseite", 32)):
        hass.config.language = sprache
        e = MockConfigEntry(domain=DOMAIN, title="T", unique_id=f"u{nr}",
                            data={"url": f"https://shop.example.org/p/{nr}", "name": f"Gerät {nr}", "interval": 60})
        e.add_to_hass(hass)
        assert await hass.config_entries.async_setup(e.entry_id)
        await hass.async_block_till_done()
        geraet = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, e.entry_id), e.entry_id)
        assert geraet is not None and geraet.model == erwartet


async def test_testmeldung_fehler_kommt_aus_den_uebersetzungen(hass, _kein_netz):
    from homeassistant.exceptions import ServiceValidationError
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u33",
                        data={"url": "https://shop.example.org/p/33", "name": "DreiDrei", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as fehler:
        await hass.services.async_call(DOMAIN, "test_notification", blocking=True)
    assert fehler.value.translation_domain == DOMAIN
    assert fehler.value.translation_key == "no_notification"
