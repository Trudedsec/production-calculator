from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from Core.errors import require_number


@dataclass(frozen=True)
class ParcelOption:
    """One way to fill a parcel. Rates are per tick for the whole parcel at full speed.

    `energy` is before the energy efficiency upgrade. The Optimizer applies it.
    `idle` is the part of it that is used even when the parcel waits (beacons).
    `links` is how many each item needs, for what goes in and what comes out.
    `mined` is what it drains from the resource's yield. Bonus output from tier
    and productivity beacons is free, so it can be lower than `output`.
    """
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
    byproducts: Mapping[str, float] = field(default_factory=dict)  # only the ones that get a link
    idle: float = 0.0

    def __post_init__(self):
        require_number(f"Output of '{self.recipe}'", self.output, above=0)
        for name, value in {**self.inputs, "energy": self.energy, "idle": self.idle, "mined": self.mined}.items():
            require_number(f"'{name}' of '{self.recipe}'", value, minimum=0)

    @property
    def connections(self) -> int:
        return sum(self.links.values())

    @property
    def fits(self) -> bool:
        return self.connections <= self.max_connections
