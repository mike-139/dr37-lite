"""Anzeigetexte aus den Uebersetzungsdateien."""
import json
from pathlib import Path

DIR = Path(__file__).parent.parent / "custom_components" / "dr37_lite" / "translations"


def _lade(sprache: str) -> dict:
    return json.loads((DIR / f"{sprache}.json").read_text(encoding="utf-8"))


def test_verfuegbar_zeigt_ja_und_nein():
    assert _lade("de")["entity"]["binary_sensor"]["available"]["state"] == {"on": "Ja", "off": "Nein"}
    assert _lade("en")["entity"]["binary_sensor"]["available"]["state"] == {"on": "Yes", "off": "No"}
