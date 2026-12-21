# INFO: The one door to the game facts: everything outside Core/Data imports from here, files inside import each other directly.
from Core.Data.beacons import BEACON_COST, BeaconInfo
from Core.Data.game import (
    building_names, game_buildings, game_folder, item_names, maker_name, mode_from_game, progress, research_names,
)
from Core.Data.modes import EMPIRE, INFINITE, MODES, find_mode
from Core.Data.names import GAME_FOLDERS, GAME_ICONS, find_icon, game_id, icon_file, shown_name
from Core.Data.parcels import (
    BANKED, DRAWING, EXTENDER, EXTENDER_COST, EXTENDER_SLOTS, NO_BUILDINGS, NODE, NODE_ROUTE, PARCELS, ROUND_SHAPES,
    UNLIMITED_ROUTE, WAREHOUSE_CONNECTIONS, ParcelType, route,
)
from Core.Data.power import (
    ASH_PER_ENERGY, COAL, COAL_ASH, COAL_PER_ENERGY, COAL_PLANT, FREE_ENERGY, NUCLEAR_LOOP, OWN_POWER, POWER,
    POWER_SOURCES, SOLAR_ARRAY, Reactor,
)
from Core.Data.recipes import EXTRACTED_RESOURCES, RECIPE_TAGS, Production_Chain, ingredients_of
from Core.Data.research import LAST_ENERGY_TIER, RESEARCH, unlocked_by
from Core.Data.sources import SOURCE_TOP_RANK, SOURCE_WAKE_RATE, source_rate
from Core.Data.supply import HUB_PORTS, ONE_PER_ITEM, SUPPLY, SUPPLY_STORAGE, SupplyLevel
from Core.Data.upgrades import TechUpgrades, energy_share
