"""TLS-Vorgaben des Abrufs (angelehnt an die BSI-Richtlinie TR-02102-2)."""
import ssl

from custom_components.dr37_lite import fetch


def test_mindestens_tls_12():
    assert fetch.tls_kontext().minimum_version >= ssl.TLSVersion.TLSv1_2


def test_zertifikat_und_rechnername_werden_geprueft():
    k = fetch.tls_kontext()
    assert k.verify_mode == ssl.CERT_REQUIRED
    assert k.check_hostname is True


def test_tls_13_wird_angeboten():
    assert fetch.tls_kontext().maximum_version in (ssl.TLSVersion.MAXIMUM_SUPPORTED, ssl.TLSVersion.TLSv1_3)


def test_keine_zertifikatspruefung_im_code():
    import pathlib
    for p in pathlib.Path(fetch.__file__).parent.glob("*.py"):
        t = p.read_text()
        assert "verify_ssl=False" not in t and "no_verify" not in t and "CERT_NONE" not in t, p.name
