import importlib

__all__ = ["BeaconInfo","EXTRACTED_RESOURCES","Production_Chain","TechUpgrades","TechManager","COAL_PLANT","SOLAR_ARRAY","Reactor","EMPIRE","INFINITE","MODES","PARCELS","SUPPLY","RESEARCH",]# type: ignore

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
    elif name in {"COAL_PLANT", "SOLAR_ARRAY", "Reactor"}:
        mod = importlib.import_module(".power", __package__)
        return getattr(mod, name)
    elif name in {"EMPIRE", "INFINITE", "MODES"}:
        mod = importlib.import_module(".modes", __package__)
        return getattr(mod, name)
    elif name in {"PARCELS", "SUPPLY", "RESEARCH"}:
        mod = importlib.import_module(f".{name.lower()}", __package__)
        return getattr(mod, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")