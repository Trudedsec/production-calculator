import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

GAME = "steamapps/common/incremental-factory/resources/app"
USUAL_LIBRARIES = (Path("C:/Program Files (x86)/Steam"), Path("D:/SteamLibrary"), Path("E:/SteamLibrary"))


# CODE_INTERACT: Gets Steam's library folders so the game is found on any drive.
def steam_libraries() -> List[Path]:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
        text = (steam / "steamapps/libraryfolders.vdf").read_text(encoding="utf-8", errors="ignore")
    except (ImportError, OSError):
        return []
    return [steam] + [Path(found.replace("\\\\", "\\")) for found in re.findall(r'"path"\s+"([^"]+)"', text)]


# INFO: Where to look for the game: Steam's libraries first, then the default install paths.
GAME_FOLDERS = tuple(dict.fromkeys((library / GAME).resolve() for library in [*steam_libraries(), *USUAL_LIBRARIES]))
GAME_ICONS = tuple(folder / "assets" for folder in GAME_FOLDERS)

# SPECIAL_CASE: Items the game spells differently, as (icon id, display name).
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


# INFO: The order items are listed in: from the ground up to science, in groups.
ITEM_GROUPS: Dict[str, Tuple[str, ...]] = {
    'Raw materials': (
        'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel', 'bauxite_ore', 'graphite', 'oxygen',
        'hafnium_ore', 'titanium_ore', 'cobalt_ore',
    ),
    'Smelting': (
        'bricks', 'iron_plates', 'copper_plates', 'steel', 'silicon', 'aluminum', 'coal_ash', 'hg_copper_ore',
        'hg_copper_plates', 'graphene', 'hafnium_plate', 'titanium_plate', 'cobalt_plate',
    ),
    'Parts': (
        'gears', 'copper_cables', 'insulated_wire', 'batteries', 'circuit_board', 'relay', 'servo', 'heat_sink',
        'hg_copper_cables', 'nanowires', 'metal_gate', 'gate_array', 'drone',
    ),
    'Chemicals': (
        'petroleum_barrel', 'plastics', 'sulfur', 'electrolyte', 'phenolic_resin', 'silicon_dioxide', 'germanium',
        'silicon_germanium', 'germanium_sulfide', 'low_k_dielectric', 'high_k_dielectric', 'ap_material',
    ),
    'Chips': ('gen1_chip', 'gen2_chip', 'gen3_chip', 'gen4_chip', 'gen5_chip'),
    'Rocket': ('fuel_cell', 'light_density_structures', 'rocket_control_units', 'rocket_parts', 'satellite'),
    'Science': (
        'red_science', 'green_science', 'blue_science', 'purple_science', 'yellow_science', 'white_science', 'dark_science',
    ),
}
_PLACES = {item: (group, place) for place, (group, item) in enumerate(
    (group, item) for group, items in ITEM_GROUPS.items() for item in items)}


def item_group(item: str) -> str:
    return _PLACES.get(item, ('Other', 0))[0]


def in_order(items: Iterable[str]) -> List[str]:
    return sorted(items, key=lambda item: (_PLACES.get(item, ('', len(_PLACES)))[1], shown_name(item)))


def shown_name(item: str) -> str:
    return SPELLED[item][1] if item in SPELLED else item.replace('_', ' ').title()


def game_id(item: str) -> str:
    first, *rest = item.split('_')
    return SPELLED[item][0] if item in SPELLED else first + ''.join(word.title() for word in rest)


def icon_file(item: str) -> str:
    return f"{game_id(item)}-96.png"


# INFO: Finds an item's icon in the game folder.
def find_icon(item: str, folders: Iterable[Path] = GAME_ICONS) -> Optional[Path]:
    return next((folder / icon_file(item) for folder in folders if (folder / icon_file(item)).is_file()), None)
