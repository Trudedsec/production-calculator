from __future__ import annotations

import re
from functools import cache
from pathlib import Path
from typing import Iterable

from Core.Data.modes import Mode, find_mode
from Core.Data.names import GAME_FOLDERS, game_id, shown_name
from Core.Data.research import LAST_ENERGY_TIER, RESEARCH
from Core.errors import NoUsableOption

DEFINED = re.compile(r'\["([A-Za-z0-9]+)",\{name:"([^"]+)",cost:')
TRANSLATED = re.compile(r'"research\.([A-Za-z0-9]+)\.name":"([^"]+)"')
ENDLESS_ENERGY = re.compile(r"energyEfficiencyTier(\d+)$")
BUILDING = re.compile(r'\{id:"([A-Za-z0-9]+)",name:"([^"]+)",[^{}]{0,200}?(?:inputs|outputs|rate|cost):')
MAKES = re.compile(r'outputs:\{([^}]*)\}')


def game_folder() -> Path:
    found = next((folder for folder in GAME_FOLDERS if (folder / "index.html").is_file()), None)
    if found is None:
        raise NoUsableOption("Incremental Factory isn't installed in any of these folders: "
                             + ", ".join(str(folder) for folder in GAME_FOLDERS))
    return found


# INFO: Reads every research id and its English name out of the installed game's own code.
@cache
def research_names(game: Path | None = None) -> dict[str, str]:
    names: dict[str, str] = {}
    for chunk in sorted((game or game_folder()).glob("_app/immutable/chunks/*.js")):
        text = chunk.read_text(encoding="utf-8", errors="ignore")
        for pattern in (TRANSLATED, DEFINED):
            for game_id, name in pattern.findall(text):
                names.setdefault(game_id, name.split(" (")[0])
    if not names:
        raise NoUsableOption("Couldn't find the research list in the game. A game update may have moved it.")
    return names


# INFO: Reads every building's English name out of the game, with the items it makes; empty when the game isn't installed.
@cache
def building_names(game: Path | None = None) -> tuple[dict[str, str], dict[str, str]]:
    names: dict[str, str] = {}
    makes: dict[str, str] = {}
    try:
        chunks = sorted((game or game_folder()).glob("_app/immutable/chunks/*.js"))
    except NoUsableOption:
        return names, makes
    for chunk in chunks:
        text = chunk.read_text(encoding="utf-8", errors="ignore")
        found = list(BUILDING.finditer(text))
        for here, after in zip(found, [*found[1:], None]):
            building, name = here.groups()
            if building.lower().startswith("test") or building.endswith("TestBuilding"):
                continue
            names.setdefault(building, name)
            outputs = MAKES.search(text, here.end(), min(here.end() + 700, after.start() if after else len(text)))
            for item in re.findall(r"(\w+):", outputs.group(1)) if outputs else ():
                makes.setdefault(item, name)
    return names, makes


def maker_name(item: str) -> str:
    return building_names()[1].get(game_id(item), f"{shown_name(item)} maker")


# SPECIAL_CASE: The game saves "macro" and "infinite"; Custom has no rules of its own yet, so it plans on a base mode.
def mode_from_game(game_mode: str, base: str = "macro") -> Mode:
    return find_mode(base if game_mode == "custom" else game_mode or "macro")


# INFO: Turns the research a save has finished into the calculator's research names and energy tier.
def progress(done: Iterable[str], mode: str, game: Path | None = None) -> tuple[list[str], dict[str, int], list[str]]:
    names = research_names(game)
    research, unknown, energy = [], [], 0
    for game_id in done:
        name = names.get(game_id)
        endless = ENDLESS_ENERGY.match(game_id)
        if endless:
            energy = max(energy, int(endless.group(1)))
        if name in RESEARCH and mode in RESEARCH[name].modes:
            research.append(name)
        elif name not in RESEARCH:
            unknown.append(name or game_id)
    tiers = {"energy_efficiency": energy} if energy > LAST_ENERGY_TIER else {}
    return sorted(research), tiers, sorted(unknown)

