import importlib

__all__ = ["Data","Gui","Logic","Resources"]  # type: ignore

def __getattr__(name):
    if name in {"Data","Gui","Logic","Resources"}:
        return importlib.import_module(f".{name}",__package__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
