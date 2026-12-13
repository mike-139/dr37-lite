"""Optionale Benachrichtigung ueber einen notify-Dienst."""
from custom_components.dr37_lite import benachrichtigung as b
from custom_components.dr37_lite.const import (
    EVENT_BACK_IN_STOCK, EVENT_BELOW_LIMIT, EVENT_OUT_OF_STOCK, EVENT_PRICE_DROP)

D = {"name": "Karte", "url": "https://shop.example.org/p", "price": 99.0, "previous_price": 120.0,
     "currency": "EUR", "limit": 100.0}


def test_texte_deutsch():
    t, m = b.text(EVENT_PRICE_DROP, D, True)
    assert t == "Preis gesunken: Karte" and "120,00 EUR -> 99,00 EUR" in m and "https://shop.example.org/p" in m
    assert "Grenze 100,00 EUR" in b.text(EVENT_BELOW_LIMIT, D, True)[1]
    assert b.text(EVENT_BACK_IN_STOCK, D, True)[0].startswith("Wieder verfügbar")
    assert b.text(EVENT_OUT_OF_STOCK, D, True)[0].startswith("Ausverkauft")


def test_texte_englisch():
    t, m = b.text(EVENT_PRICE_DROP, D, False)
    assert t == "Price dropped: Karte" and "120.00 EUR -> 99.00 EUR" in m


async def test_senden_ruft_dienst_auf(hass):
    aufrufe = []

    async def dienst(call):
        aufrufe.append(dict(call.data))
    hass.services.async_register("notify", "mobile_app_test", dienst)
    hass.services.async_register("notify", "send_message", dienst)
    assert b.dienste(hass) == ["mobile_app_test"]
    await b.senden(hass, "mobile_app_test", EVENT_PRICE_DROP, D)
    assert aufrufe and aufrufe[0]["title"].startswith("Price dropped") and "99.00" in aufrufe[0]["message"]


async def test_fehlender_dienst_wirft_nicht(hass):
    await b.senden(hass, "gibt_es_nicht", EVENT_PRICE_DROP, D)


def test_aeltere_einzelwerte_werden_zur_liste():
    from custom_components.dr37_lite.config_flow import _als_liste
    assert _als_liste("a") == ["a"] and _als_liste(["a", "b"]) == ["a", "b"] and _als_liste(None) == []


async def test_handy_meldung_oeffnet_artikelseite(hass):
    aufrufe = {}

    def dienst(name):
        async def f(call):
            aufrufe[name] = dict(call.data)
        return f
    hass.services.async_register("notify", "mobile_app_handy", dienst("handy"))
    hass.services.async_register("notify", "persistent_notification", dienst("pn"))
    await b.senden(hass, "mobile_app_handy", EVENT_BACK_IN_STOCK, D)
    await b.senden(hass, "persistent_notification", EVENT_BACK_IN_STOCK, D)
    assert aufrufe["handy"]["data"] == {"url": D["url"], "clickAction": D["url"]}
    assert "data" not in aufrufe["pn"]            # andere Dienste bekommen kein data-Feld


def test_text_neues_tief():
    from custom_components.dr37_lite import benachrichtigung as b
    d = {"name": "X", "price": 9.0, "previous_price": 10.0, "currency": "EUR", "url": "https://s.example.org/p"}
    titel, msg = b.text("new_low", d, True)
    assert titel == "Neuer Tiefstpreis: X" and "9" in msg
    titel, _ = b.text("new_low", d, False)
    assert titel == "New lowest price: X"
