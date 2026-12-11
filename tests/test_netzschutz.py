import pytest

from custom_components.dr37_lite import netzschutz as n


def test_adressen():
    assert n.adresse_oeffentlich("8.8.8.8")
    for a in ("127.0.0.1", "10.0.0.1", "192.168.1.5", "169.254.1.1", "100.64.0.1", "::1", "fe80::1"):
        assert not n.adresse_oeffentlich(a), a


def test_formal():
    assert n.adresse_formal_pruefen("https://shop.example.org/p/1")
    for falsch in ("http://shop.example.org/", "https://user:pw@shop.example.org/", "https://localhost/",
                   "https://192.168.1.1/", "ftp://x.example.org/", "https://", "nur text"):
        with pytest.raises(ValueError):
            n.adresse_formal_pruefen(falsch)


def test_ziel_pruefen_sperrt_private_adressen():
    for url in ("https://127.0.0.1/", "https://10.1.2.3/x", "https://[::1]/", "http://8.8.8.8/"):
        with pytest.raises(n.ZielGesperrt):
            n.ziel_pruefen(url)


def test_ziel_pruefen_namen(monkeypatch):
    import socket

    def privat(*_a, **_k):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.1", 0))]

    def oeffentlich(*_a, **_k):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", privat)
    with pytest.raises(n.ZielGesperrt):
        n.ziel_pruefen("https://shop.example.org/")
    monkeypatch.setattr(socket, "getaddrinfo", oeffentlich)
    n.ziel_pruefen("https://shop.example.org/")


def test_ausnahme_fuer_pruefreihen(monkeypatch):
    monkeypatch.setenv("DR37_LITE_ERLAUBE_PRIVATE_ZIELE", "1")
    n.ziel_pruefen("http://127.0.0.1:1234/")
