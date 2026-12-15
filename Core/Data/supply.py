from dataclasses import dataclass, field
from typing import Dict, List, Optional

from Core.Data.modes import EMPIRE, INFINITE

SUPPLY_STORAGE = 1250


@dataclass(frozen=True)
class SupplyLevel:
    level: int
    rate: float
    cost: Dict[str, float] = field(default_factory=dict)
    research: Optional[str] = None


SOURCE_RANKS = 17
SOURCE_PRICES = (30, 120, 600)
SOURCE_PAID_IN = {
    'stone': 'bricks',
    'coal': 'bricks',
    'iron_ore': 'bricks',
    'copper_ore': 'gears',
    'quartz': 'copper_cables',
    'bauxite_ore': 'gen1_chip',
    'oil_barrel': 'aluminum',
    'graphite': 'batteries',
    'hafnium_ore': 'gen3_chip',
    'titanium_ore': 'gen4_chip',
    'cobalt_ore': 'titanium_plate',
    'thorium_ore': 'gen5_chip',
}
FIRST_PRICE = {'stone': 15}
LAST_RANK_RESEARCH = {
    'stone': 'Patch Cables',
    'coal': 'Energy Efficiency Tier 13',
    'iron_ore': 'Energy Efficiency Tier 16',
}


def _source(item: str) -> List[SupplyLevel]:
    levels = [SupplyLevel(0, 4)]
    for rank in range(1, SOURCE_RANKS + 1):
        price = SOURCE_PRICES[rank - 1] if rank <= 3 else SOURCE_PRICES[2] * 2 ** (rank - 3)
        if rank == 1:
            price = FIRST_PRICE.get(item, price)
        research = LAST_RANK_RESEARCH.get(item) if rank == SOURCE_RANKS else None
        levels.append(SupplyLevel(rank, 4 * 2 ** rank, {SOURCE_PAID_IN[item]: price}, research))
    return levels


HUB_LEVELS = [
    SupplyLevel(0, 1),
    SupplyLevel(1, 2, {'iron_plates': 15}),
    SupplyLevel(2, 4, {'iron_plates': 45}),
    SupplyLevel(3, 8, {'gears': 50}),
    SupplyLevel(4, 16, {'gears': 100}),
    SupplyLevel(5, 24, {'gears': 200}),
    SupplyLevel(6, 32, {'gears': 300}),
    SupplyLevel(7, 48, {'steel': 100}),
    SupplyLevel(8, 64, {'steel': 1000}),
    SupplyLevel(9, 96, {'gen1_chip': 1000}),
    SupplyLevel(10, 128, {'gen1_chip': 5000}),
    SupplyLevel(11, 196, {'gen2_chip': 1000}),
    SupplyLevel(12, 256, {'gen2_chip': 5000}),
    SupplyLevel(13, 320, {'gen3_chip': 1000}),
    SupplyLevel(14, 448, {'gen3_chip': 5000}),
    SupplyLevel(15, 576, {'gen4_chip': 1000}),
    SupplyLevel(16, 704, {'gen4_chip': 5000}),
    SupplyLevel(17, 832, {'gen5_chip': 1000}),
    SupplyLevel(18, 1024, {'gen5_chip': 5000}),
    SupplyLevel(19, 1250, {f'gen{tier}_chip': 10000 for tier in range(1, 6)}),
]

# INFO: What every hub or Source level brings in, for each mode.
SUPPLY: Dict[str, Dict[str, List[SupplyLevel]]] = {
    EMPIRE: {item: HUB_LEVELS for item in SOURCE_PAID_IN},
    INFINITE: {item: _source(item) for item in SOURCE_PAID_IN},
}
ONE_PER_ITEM = {EMPIRE: False, INFINITE: True}

# RESOURCE_LIMIT: Kinds of items a production hub lets in and out, by tier.
HUB_PORTS = (7, 8, 9, 10, 11, 12, 13, 14, 15, 16)

ELECTROLYSIS_OXYGEN = 16
ELECTROLYSIS_ENERGY = 6000
