import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

GAME = "steamapps/common/incremental-factory/resources/app"
USUAL_LIBRARIES = (Path("C:/Program Files (x86)/Steam"), Path("D:/SteamLibrary"), Path("E:/SteamLibrary"))


# CODE_INTERACT: Asks Steam which folders it keeps games in, so the game is found on any drive.
def steam_libraries() -> List[Path]:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
        text = (steam / "steamapps/libraryfolders.vdf").read_text(encoding="utf-8", errors="ignore")
    except (ImportError, OSError):
        return []
    return [steam] + [Path(found.replace("\\\\", "\\")) for found in re.findall(r'"path"\s+"([^"]+)"', text)]


# INFO: Where Steam can have put the game: its own list first, then the usual places.
GAME_FOLDERS = tuple(dict.fromkeys((library / GAME).resolve() for library in [*steam_libraries(), *USUAL_LIBRARIES]))
GAME_ICONS = tuple(folder / "assets" for folder in GAME_FOLDERS)

# SPECIAL_CASE: Items the game spells differently, for the picture and for the name.
SPELLED: Dict[str, Tuple[str, str]] = {
    'aluminum': ('aluminium', 'Aluminium'),
    'batteries': ('battery', 'Battery'),
    'heat_sink': ('heatsink', 'Heatsink'),
    'hg_copper_plates': ('hgCopperPlate', 'Hg Copper Plate'),
    'low_k_dielectric': ('lowkDielectric', 'Low-k Dielectric'),
    'high_k_dielectric': ('highkDielectric', 'High-k Dielectric'),
    'ap_material': ('apMaterial', 'AP Material'),
    'rocket_control_units': ('rocketControlUnit', 'Rocket Control Unit'),
    'satellite': ('satelite', 'Satellite'),
    'power': ('energy', 'Power'),
}


def shown_name(item: str) -> str:
    return SPELLED[item][1] if item in SPELLED else item.replace('_', ' ').title()


def game_id(item: str) -> str:
    first, *rest = item.split('_')
    return SPELLED[item][0] if item in SPELLED else first + ''.join(word.title() for word in rest)


def icon_file(item: str) -> str:
    return f"{game_id(item)}-96.png"


# INFO: Finds an item's picture in the game's folder.
def find_icon(item: str, folders: Iterable[Path] = GAME_ICONS) -> Optional[Path]:
    return next((folder / icon_file(item) for folder in folders if (folder / icon_file(item)).is_file()), None)
