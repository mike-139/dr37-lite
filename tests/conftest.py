import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


import pytest


@pytest.fixture(autouse=True)
def _ohne_wartezeit(monkeypatch):
    """Im Test kein Mindestabstand zwischen Abrufen; Zustand der Abrufordnung zuruecksetzen."""
    from custom_components.dr37_lite import drossel
    monkeypatch.setattr(drossel, "ABSTAND", 0.0)
    monkeypatch.setattr(drossel, "_STANDARD", drossel.Drossel())
    yield
