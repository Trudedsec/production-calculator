from dataclasses import dataclass, field
from typing import Dict

from Core.Data.modes import EMPIRE, INFINITE

# INFO: Connection Tech (Factory Empire): a production parcel gets more connections
# the fewer slots are in use. (connections, most slots in use). Beacons use slots too.
CONNECTION_TECH = ((8, 2), (7, 8), (6, 14), (5, 20), (4, 26), (3, 32))

# INFO: Connection Extender (Infinite): takes 4 slots and gives 1 connection. Uses no power.
EXTENDER_SLOTS = 4


@dataclass(frozen=True)
class ParcelType:
    """`cost` is for the first few. The game raises it as you build more."""
    name: str
    slots: int
    connections: int
    storage: float  # of each item
    cost: Dict[str, float] = field(default_factory=dict)

    def connections_at(self, used_slots: int, connection_tech: bool = False) -> int:
        """Links it may have with this many slots in use."""
        if connection_tech and self.name == "production":
            return next(count for count, slots in CONNECTION_TECH if used_slots <= slots)
        return self.connections

    def room(self, links: int, connection_tech: bool = False, extenders: bool = False) -> int:
        """Slots left for buildings when it needs this many links. 0 when it can't have them."""
        if connection_tech and self.name == "production":
            return max((slots for count, slots in CONNECTION_TECH if count >= links), default=0)
        missing = max(0, links - self.connections)
        if missing and not extenders:
            return 0
        return max(0, self.slots - missing * EXTENDER_SLOTS)


# INFO: Parcels that hold buildings. Only the ones the mode lets you build.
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

# INFO: A node holds nothing. What comes in leaves again in the same tick,
# with no limit on how much. It can only carry one kind of item.
NODE = ParcelType("node", 0, 25, 0, {"bricks": 2})

# INFO: Infinite. A warehouse can only be fed by nodes, and only takes what buildings,
# Source ranks and research are paid with.
WAREHOUSE_CONNECTIONS = 8
BANKED = {
    'stone', 'bricks', 'iron_plates', 'copper_plates', 'gears', 'steel', 'copper_cables',
    'aluminum', 'batteries', 'titanium_plate', 'drone',
    'gen1_chip', 'gen2_chip', 'gen3_chip', 'gen4_chip', 'gen5_chip',
    'red_science', 'green_science', 'blue_science', 'purple_science', 'yellow_science', 'white_science',
}
