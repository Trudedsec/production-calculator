from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from Core.errors import require_number
from Core.Logic.Nodes import TOLERANCE


# INFO: One way to fill a parcel, with what it makes, takes and uses per tick.
@dataclass(frozen=True)
class ParcelOption:
    recipe: str
    buildings: int
    output: float
    max_connections: int
    inputs: Mapping[str, float] = field(default_factory=dict)
    beacons: int = 0
    beacon_type: str | None = None
    energy: float = 0.0
    mined: float = 0.0
    parcel: str = "production"
    links: Mapping[str, int] = field(default_factory=dict)
    extenders: int = 0
    byproducts: Mapping[str, float] = field(default_factory=dict)
    idle: float = 0.0

    def __post_init__(self):
        require_number(f"Output of '{self.recipe}'", self.output, above=0)
        for name, value in {**self.inputs, "energy": self.energy, "idle": self.idle, "mined": self.mined}.items():
            require_number(f"'{name}' of '{self.recipe}'", value, minimum=0)

    @property
    def energy_each(self) -> float:
        return round(self.energy / self.output, 6)

    @property
    def connections(self) -> int:
        return sum(self.links.values())

    @property
    def fits(self) -> bool:
        return self.connections <= self.max_connections

    def parcels_for(self, rate: float) -> int:
        return max(1, math.ceil(rate / self.output - TOLERANCE))


def strong(setups: list[ParcelOption], share: float) -> list[ParcelOption]:
    best = max(option.output for option in setups)
    return [option for option in setups if option.output >= best * share]


# INFO: Parcels each projected option takes for every item in a list of (item, amount).
def parcels_needed(resource_list, projected) -> dict[str, dict[str, int]]:
    return {
        item: {
            name: option.parcels_for(require_number(f"Quantity of '{item}'", qty, above=0))
            for name, option in projected(item).items()
        }
        for item, qty in resource_list
    }
