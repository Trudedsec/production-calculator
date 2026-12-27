from __future__ import annotations

import base64
import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from Core.Data import find_icon, shown_name
from Core.Gui.Updater import GAME_VERSION, VERSION

FOLDER = Path(__file__).parent


# INFO: Fills a page with its data and with the colours and helpers every page shares, so it works as one file.
def fill(page: str, data: Mapping) -> str:
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    shared = (FOLDER / "shared.html").read_text(encoding="utf-8").rstrip("\n")
    shared = shared.replace("/*VERSION*/", f"Production Calculator {VERSION} for game {GAME_VERSION}")
    return (FOLDER / page).read_text(encoding="utf-8").replace("<!--SHARED-->", shared).replace("/*DATA*/null", text)


def shown_names(items: Iterable[str]) -> dict[str, str]:
    return {item: shown_name(item) for item in sorted(items)}


def icons(items: Iterable[str]) -> dict[str, str]:
    found = {item: find_icon(item) for item in sorted(items)}
    return {
        item: "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
        for item, path in found.items() if path is not None
    }
