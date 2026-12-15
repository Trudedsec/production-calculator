import importlib

_FOUND_IN = {
    "BeaconInfo": "beacons",
    "EXTRACTED_RESOURCES": "recipes",
    "Production_Chain": "recipes",
    "TechManager": "upgrades",
    "TechUpgrades": "upgrades",
    "COAL_PLANT": "power",
    "SOLAR_ARRAY": "power",
    "Reactor": "power",
    "EMPIRE": "modes",
    "INFINITE": "modes",
    "MODES": "modes",
    "PARCELS": "parcels",
    "SUPPLY": "supply",
    "RESEARCH": "research",
}
__all__ = list(_FOUND_IN)  # type: ignore


def __getattr__(name):
    if name in _FOUND_IN:
        return getattr(importlib.import_module(f".{_FOUND_IN[name]}", __package__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
