"""Preis und Verfuegbarkeit aus Testseiten lesen."""
from decimal import Decimal
from pathlib import Path

from custom_components.dr37_lite import parser, systeme

SEITEN = Path(__file__).parent / "seiten"


def messen(datei):
    return parser.messen((SEITEN / datei).read_text(encoding="utf-8"))


def test_json_ld_vorbestellung():
    m = messen("vorbestellung.html")
    assert m.preis == Decimal("220.99") and m.verfuegbar is False and m.vollstaendig


def test_json_ld_lieferbar():
    m = messen("lieferbar.html")
    assert m.preis == Decimal("66.99") and m.verfuegbar is True


def test_microdata():
    assert messen("microdata-lieferbar.html").verfuegbar is True
    m = messen("microdata-ausverkauft.html")
    assert m.preis == Decimal("12.50") and m.verfuegbar is False


def test_mehrere_angebote_nimmt_euro():
    assert messen("mehrere-angebote.html").preis is not None


def test_leere_seite_ist_unvollstaendig():
    m = messen("leer.html")
    assert m.preis is None and m.verfuegbar is None and m.vollstaendig is False


def test_marktplatz_ohne_schema_ueber_system():
    html = (SEITEN / "marktplatz-lieferbar.html").read_text(encoding="utf-8")
    assert systeme.erkennen(html) == "001"
    m = parser.messen(html)
    assert m.preis is not None and m.verfuegbar is True and m.vollstaendig


def test_marktplatz_ausverkauft():
    m = messen("marktplatz-ausverkauft.html")
    assert m.verfuegbar is False


def test_preis_lesen():
    assert parser.preis_lesen("1.299,99 €") == Decimal("1299.99")
    assert parser.preis_lesen("EUR 1,299.00") == Decimal("1299.00")
    assert parser.preis_lesen("220.99") == Decimal("220.99")
    assert parser.preis_lesen("kostenlos") is None


def test_waehrung_und_titel():
    html = ('<html><head><title>Test Produkt</title><script type="application/ld+json">'
            '{"@type":"Product","offers":{"price":"9.5","priceCurrency":"chf",'
            '"availability":"https://schema.org/InStock"}}</script></head></html>')
    m = parser.messen(html)
    assert m.waehrung == "CHF" and m.titel == "Test Produkt" and m.preis == Decimal("9.5")


def _seite(kopf):
    return f"<html><head>{kopf}</head><body></body></html>"


def test_bild_aus_open_graph_und_json_ld():
    og = parser.messen(_seite('<meta property="og:image" content="https://cdn.example.org/a.jpg">'))
    assert og.bild == "https://cdn.example.org/a.jpg"
    ld = '<script type="application/ld+json">{"@type":"Product","image":%s,"offers":{"price":"5"}}</script>'
    assert parser.messen(_seite(ld % '"https://cdn.example.org/b.jpg"')).bild == "https://cdn.example.org/b.jpg"
    assert parser.messen(_seite(ld % '["https://cdn.example.org/c.jpg","https://cdn.example.org/d.jpg"]')).bild \
        == "https://cdn.example.org/c.jpg"
    assert parser.messen(_seite(ld % '{"@type":"ImageObject","url":"https://cdn.example.org/e.jpg"}')).bild \
        == "https://cdn.example.org/e.jpg"


def test_bild_relativ_wird_aufgeloest_und_nur_https_gilt():
    rel = _seite('<meta property="og:image" content="/img/x.png">')
    assert parser.messen(rel, "https://shop.example.org/p/1").bild == "https://shop.example.org/img/x.png"
    assert parser.messen(rel).bild is None                      # ohne Seitenadresse nicht aufloesbar
    assert parser.messen(_seite('<meta property="og:image" content="http://cdn.example.org/a.jpg">')).bild is None
    assert parser.messen(_seite('<meta property="og:image" content="javascript:alert(1)">')).bild is None
    assert parser.messen(_seite("")).bild is None


def test_bild_rueckfall_auf_hauptbild_element():
    img = ('<img id="landingImage" src="https://cdn.example.org/klein.jpg" '
           'data-old-hires="https://cdn.example.org/gross.jpg">')
    assert parser.messen(_seite(img)).bild == "https://cdn.example.org/gross.jpg"
    nur_src = '<img id="landingImage" src="https://cdn.example.org/klein.jpg">'
    assert parser.messen(_seite(nur_src)).bild == "https://cdn.example.org/klein.jpg"
    # Seitendaten haben Vorrang
    og = '<meta property="og:image" content="https://cdn.example.org/og.jpg">'
    assert parser.messen(_seite(og + img)).bild == "https://cdn.example.org/og.jpg"
    # unbrauchbare Angaben: kein Bild
    assert parser.messen(_seite('<img id="landingImage" src="http://cdn.example.org/a.jpg">')).bild is None
    assert parser.messen(_seite('<img id="landingImage" src="data:image/gif;base64,R0lGOD">')).bild is None
    assert parser.messen(_seite('<img id="anderes" src="https://cdn.example.org/a.jpg">')).bild is None
