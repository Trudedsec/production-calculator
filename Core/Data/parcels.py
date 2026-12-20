from dataclasses import dataclass, field
from typing import Dict

from Core.Data.modes import EMPIRE, INFINITE

# RESOURCE_LIMIT: Links a production parcel can have, and the most slots it can use with them.
CONNECTION_TECH = ((8, 2), (7, 8), (6, 14), (5, 20), (4, 26), (3, 32))

# RESOURCE_LIMIT: Slots one Connection Extender takes for 1 more link.
EXTENDER_SLOTS = 4
EXTENDER = "connectionExtender"
EXTENDER_COST = {"copper_cables": 200, "gen1_chip": 50}


# RESOURCE_LIMIT: What a link carries by the game's route table (unlimited, a node's output, or the edge throughput); HQ links unlimited as the hub.
UNLIMITED_ROUTE, NODE_ROUTE, BASE_ROUTE = "unlimited", "nodeOutput", "base"
ROUTES = {
    "extraction": {"node": UNLIMITED_ROUTE, "connectorInput": UNLIMITED_ROUTE},
    "node": {"node": UNLIMITED_ROUTE, "connector": UNLIMITED_ROUTE, "connectorInput": UNLIMITED_ROUTE,
             "warehouse": UNLIMITED_ROUTE, "*": NODE_ROUTE},
    "connector": {"*": UNLIMITED_ROUTE},
    "connectorOutput": {"*": UNLIMITED_ROUTE},
    "source": {"*": UNLIMITED_ROUTE},
    "HQ": {"*": UNLIMITED_ROUTE},
    "*": {"connectorInput": UNLIMITED_ROUTE, "HQ": UNLIMITED_ROUTE},
}


# INFO: How the game draws a parcel on its map: a box with a handle per item every row, or a circle for a node.
DRAWING = {"width": 160, "height": 96, "row": 48, "node_x": 28, "node_y": 48, "node_r": 28, "handle_gap": 28, "handle_r": 20}
ROUND_SHAPES = ("node", "connectorInput", "connectorOutput", "source")
NO_BUILDINGS = ROUND_SHAPES + ("connector", "warehouse", "HQ", "extraction")


def route(source: str, target: str) -> str:
    own, every = ROUTES.get(source, {}), ROUTES["*"]
    return own.get(target) or own.get("*") or every.get(target) or every.get("*") or BASE_ROUTE


@dataclass(frozen=True)
class ParcelType:
    name: str
    slots: int
    connections: int
    storage: float
    cost: Dict[str, float] = field(default_factory=dict)

    def connections_at(self, used_slots: int, connection_tech: bool = False) -> int:
        if connection_tech and self.name == "production":
            return next(count for count, slots in CONNECTION_TECH if used_slots <= slots)
        return self.connections

    def room(self, links: int, connection_tech: bool = False, extenders: bool = False) -> int:
        if connection_tech and self.name == "production":
            return max((slots for count, slots in CONNECTION_TECH if count >= links), default=0)
        missing = max(0, links - self.connections)
        if missing and not extenders:
            return 0
        return max(0, self.slots - missing * EXTENDER_SLOTS)


# INFO: The parcels you can put buildings in, for each mode.
PARCELS: Dict[str, Dict[str, ParcelType]] = {
    EMPIRE: {
        "production": ParcelType("production", 32, 3, 256, {"stone": 2}),
    },
    INFINITE: {
        "workshop": ParcelType("workshop", 16, 3, 256, {"stone": 2}),
        "assembly": ParcelType("assembly", 32, 6, 384, {"steel": 12, "bricks": 24, "copper_cables": 30}),
        "foundry": ParcelType("foundry", 64, 5, 512, {"steel": 80, "gen2_chip": 24, "bricks": 120}),
    },
}

NODE = ParcelType("node", 0, 25, 0, {"bricks": 2})

WAREHOUSE_CONNECTIONS = 8
# RESOURCE_LIMIT: The only items a warehouse takes.
BANKED = {
    'stone', 'bricks', 'iron_plates', 'copper_plates', 'gears', 'steel', 'copper_cables',
    'aluminum', 'batteries', 'titanium_plate', 'drone',
    'gen1_chip', 'gen2_chip', 'gen3_chip', 'gen4_chip', 'gen5_chip',
    'red_science', 'green_science', 'blue_science', 'purple_science', 'yellow_science', 'white_science',
}
