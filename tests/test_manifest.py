"""Manifest, Uebersetzungen und hacs.json passen zusammen."""
import json
from pathlib import Path

W = Path(__file__).parent.parent
C = W / "custom_components" / "dr37_lite"


def schluessel(d, vor=""):
    out = set()
    for k, v in d.items():
        p = f"{vor}.{k}" if vor else k
        out.add(p)
        if isinstance(v, dict):
            out |= schluessel(v, p)
    return out


def test_uebersetzungen_gleich():
    de = json.loads((C / "translations" / "de.json").read_text(encoding="utf-8"))
    en = json.loads((C / "translations" / "en.json").read_text(encoding="utf-8"))
    assert schluessel(de) == schluessel(en)


def test_manifest():
    m = json.loads((C / "manifest.json").read_text(encoding="utf-8"))
    assert m["domain"] == "dr37_lite" and m["config_flow"] is True
    assert (W / "hacs.json").exists()


def test_status_uebersetzt():
    from custom_components.dr37_lite.const import STATUSES
    en = json.loads((C / "translations" / "en.json").read_text(encoding="utf-8"))
    assert set(STATUSES) == set(en["entity"]["sensor"]["status"]["state"])


def test_manifest_schluessel_sortiert_wie_hassfest():
    import json
    import pathlib
    p = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "dr37_lite" / "manifest.json"
    schluessel = list(json.loads(p.read_text(encoding="utf-8")))
    assert schluessel[:2] == ["domain", "name"]
    assert schluessel[2:] == sorted(schluessel[2:])
