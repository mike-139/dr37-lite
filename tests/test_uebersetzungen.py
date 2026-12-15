"""Anzeigetexte aus den Uebersetzungsdateien."""
import json
from pathlib import Path

DIR = Path(__file__).parent.parent / "custom_components" / "dr37_lite" / "translations"


def _lade(sprache: str) -> dict:
    return json.loads((DIR / f"{sprache}.json").read_text(encoding="utf-8"))


def test_verfuegbar_zeigt_ja_und_nein():
    assert _lade("de")["entity"]["binary_sensor"]["available"]["state"] == {"on": "Ja", "off": "Nein"}
    assert _lade("en")["entity"]["binary_sensor"]["available"]["state"] == {"on": "Yes", "off": "No"}


def test_schalter_anzeige_in_benachrichtigungen_kurz_benannt():
    for sprache, text in (("de", "Zusätzlich in Benachrichtigungen anzeigen"),
                          ("en", "Also show in Notifications")):
        d = _lade(sprache)
        assert d["entity"]["switch"]["persistent_notification"]["name"] == text
        for schritt in ("user", "init"):
            pfad = d["config"]["step"].get(schritt) if schritt == "user" else d["options"]["step"].get(schritt)
            assert pfad["data"]["persistent_notification"] == text


def test_fehlermeldung_ohne_benachrichtigung_in_beiden_sprachen():
    for sprache in ("de", "en"):
        assert _lade(sprache)["exceptions"]["no_notification"]["message"].strip()


def test_englischer_titel_der_bestaetigung():
    assert _lade("en")["config"]["step"]["confirm"]["title"] == "Product found"


def test_bestaetigung_nennt_den_knopf_der_jeweiligen_oberflaeche():
    assert "„OK“" in _lade("de")["config"]["step"]["confirm"]["description"]
    text = _lade("en")["config"]["step"]["confirm"]["description"]
    assert "Submit" in text and "OK" not in text
