from __future__ import annotations

from dataclasses import dataclass

from Core.Logic.Nodes import Problem
from Core.Logic.Options import ParcelOption
from Core.Logic.SupEng import SupplyOption


# INFO: One item the factory makes and the parcels that make it.
@dataclass(frozen=True)
class Step:
    item: str
    option: ParcelOption
    needed: float
    parcels: int
    cost: float
    alternatives: list[ParcelOption]

    @property
    def output(self) -> float:
        return self.parcels * self.option.output

    @property
    def spare(self) -> float:
        return self.output - self.needed

    @property
    def uptime(self) -> float:
        return self.needed / self.output

    @property
    def energy(self) -> float:
        return self.parcels * (self.option.idle + (self.option.energy - self.option.idle) * self.uptime)


@dataclass(frozen=True)
class Power:
    source: str
    energy: float
    parcels: int = 0
    buildings: int = 0
    parcel: str = ""
    makes: float = 0.0
    coal: float = 0.0
    coal_ash: float = 0.0


# INFO: Everything to build for one product.
@dataclass(frozen=True)
class Plan:
    product: str
    rate: float
    steps: dict[str, Step]
    supply: dict[str, SupplyOption]
    byproducts: dict[str, float]
    power: Power
    cost: float
    problems: list[Problem]

    @property
    def energy(self) -> float:
        return self.power.energy

    @property
    def parcels(self) -> int:
        return sum(step.parcels for step in self.steps.values()) + self.power.parcels

    @property
    def raw(self) -> float:
        return sum(option.needed for option in self.supply.values())

    def is_valid(self) -> bool:
        return not self.problems
