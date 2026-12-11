"""Einrichtungsdialog und Entitaeten im Home-Assistant-Testsystem."""
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResultType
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
    holen = {"abruf": fetch.Abruf(fetch.OK, html=SEITE, status=200)}

    async def _holen(_hass, _url):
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
    assert hass.states.get("sensor.dr37_lite_grafikkarte_x_check_interval").state == "60"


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
    assert [x["type"] for x in ereignisse] == ["price_drop", "below_limit"]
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
    assert f"dr37_lite_{e.entry_id}_price_drop" in n and f"dr37_lite_{e.entry_id}_below_limit" in n
    inhalt = n[f"dr37_lite_{e.entry_id}_price_drop"]
    assert "Elf" in inhalt["title"] and "(https://shop.example.org/p/11)" in inhalt["message"]
    await hass.services.async_call(DOMAIN, "test_notification", blocking=True)   # zaehlt als eingestellt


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
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    j = dt_util.now()
    f = "%Y-%m-%d %H:%M:%S"
    return ((j + timedelta(minutes=minuten_ab_jetzt_start)).strftime(f),
            (j + timedelta(minutes=minuten_ab_jetzt_ende)).strftime(f))


async def test_drop_zeitfenster_stellt_abstand_um(hass, _kein_netz, freezer):
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    start, ende = _fenster(10, 20)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u13",
                        data={"url": "https://shop.example.org/p/13", "name": "Dreizehn", "interval": 60,
                              "drop_start": start, "drop_end": ende, "drop_interval": 2})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    c = e.runtime_data
    assert c.update_interval == timedelta(minutes=60)               # vor dem Fenster normal
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert c.update_interval == timedelta(minutes=2)                # im Fenster kurz
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert c.update_interval == timedelta(minutes=60)               # danach wieder normal


async def test_start_mitten_im_fenster_und_nie_laenger_als_normal(hass, _kein_netz):
    from datetime import timedelta
    start, ende = _fenster(-5, 30)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u14",
                        data={"url": "https://shop.example.org/p/14", "name": "Vierzehn", "interval": 1,
                              "drop_start": start, "drop_end": ende, "drop_interval": 5})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.runtime_data.update_interval == timedelta(minutes=1)    # Fensterabstand nie laenger als normal


async def test_drop_fenster_pruefung_im_dialog(hass, _kein_netz):
    start, ende = _fenster(10, 20)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "url": "https://shop.example.org/p/15", "interval": 1, "agb_ok": True, "drop_start": start})
    assert r["errors"]["base"] == "drop_window_incomplete"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "url": "https://shop.example.org/p/15", "interval": 1, "agb_ok": True,
        "drop_start": ende, "drop_end": start})
    assert r["errors"]["base"] == "drop_window_order"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "url": "https://shop.example.org/p/15", "interval": 1, "agb_ok": True,
        "drop_start": start, "drop_end": ende, "drop_interval": 2})
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "confirm"


async def test_optionen_drop_fenster(hass, _kein_netz):
    start, ende = _fenster(10, 20)
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u16",
                        data={"url": "https://shop.example.org/p/16", "name": "Sechzehn", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    r = await hass.config_entries.options.async_init(e.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"interval": 60, "drop_end": ende})
    assert r["type"] is FlowResultType.FORM and r["errors"]["base"] == "drop_window_incomplete"
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"interval": 60, "drop_start": start, "drop_end": ende, "drop_interval": 1})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    c = e.runtime_data
    assert c.drop_interval == 1 and c.drop_start is not None and c.drop_end > c.drop_start


async def test_preisgrenze_sensoren(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u17",
                        data={"url": "https://shop.example.org/p/17", "name": "Siebzehn", "interval": 60,
                              "price_limit": 250.0, "price_drop_percent": 10})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    grenze = hass.states.get("sensor.dr37_lite_siebzehn_price_limit")
    ziel = hass.states.get("sensor.dr37_lite_siebzehn_target_price")
    prozent = hass.states.get("sensor.dr37_lite_siebzehn_price_drop_percent")
    assert grenze is not None and ziel is not None and prozent is not None
    assert float(ziel.state) == 250.0 and float(prozent.state) == 10.0
    start = grenze.attributes["start_price"]
    aus_prozent = round(start * 0.9, 2)
    assert float(grenze.state) == max(250.0, aus_prozent)
    assert grenze.attributes["limit_from_percent"] == aus_prozent
    assert grenze.attributes["applies"] == ("percent" if aus_prozent > 250.0 else "target_price")


async def test_preisgrenze_ohne_einstellung(hass, _kein_netz):
    e = MockConfigEntry(domain=DOMAIN, title="T", unique_id="u18",
                        data={"url": "https://shop.example.org/p/18", "name": "Achtzehn", "interval": 60})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.dr37_lite_achtzehn_price_limit").state == "unknown"
    assert hass.states.get("sensor.dr37_lite_achtzehn_price_limit").attributes["applies"] is None
