from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple

# INFO: Where Steam puts the game's pictures. Without them the tree shows letters.
GAME_ICONS = (
    Path("C:/Program Files (x86)/Steam/steamapps/common/incremental-factory/resources/app/assets"),
    Path("D:/SteamLibrary/steamapps/common/incremental-factory/resources/app/assets"),
    Path("E:/SteamLibrary/steamapps/common/incremental-factory/resources/app/assets"),
)

# QUIRKS: items the game spells differently: its name for the picture, and the name it shows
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
    """What the game calls it."""
    return SPELLED[item][1] if item in SPELLED else item.replace('_', ' ').title()


def icon_file(item: str) -> str:
    first, *rest = item.split('_')
    name = SPELLED[item][0] if item in SPELLED else first + ''.join(word.title() for word in rest)
    return f"{name}-96.png"


def find_icon(item: str, folders: Iterable[Path] = GAME_ICONS) -> Optional[Path]:
    """None when the game isn't installed in any of the folders."""
    return next((folder / icon_file(item) for folder in folders if (folder / icon_file(item)).is_file()), None)
