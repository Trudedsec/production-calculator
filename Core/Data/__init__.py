import importlib
from .beacons import BeaconInfo
from .recipes import EXTRACTED_RESOURCES, Production_Chain
from .upgrades import UpgradeSettings, TechUpgrades, TechManager

__all__ = [
    "BeaconInfo",
    "EXTRACTED_RESOURCES",
    "Production_Chain",
    "UpgradeSettings",
    "TechUpgrades",
    "TechManager",
]

def __getattr__(name):
    if name == "BeaconInfo":
        mod = importlib.import_module(".beacons", __package__)
        return mod.BeaconInfo
    elif name in {"EXTRACTED_RESOURCES", "Production_Chain"}:
        mod = importlib.import_module(".recipes", __package__)
        return getattr(mod, name)
    elif name in {"UpgradeSettings", "TechUpgrades", "TechManager"}:
        mod = importlib.import_module(".upgrades", __package__)
        return getattr(mod, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name}")
