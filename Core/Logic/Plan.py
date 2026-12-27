from __future__ import annotations

from dataclasses import dataclass

from Core.Data import COAL
from Core.Logic.Nodes import TOLERANCE, Problem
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

    # CALC_MATH: The raw materials a steady run takes for the product; coal burned for power is left out.
    @property
    def feed(self) -> dict[str, float]:
        taken = {item: option.needed - (self.power.coal if item == COAL else 0.0) for item, option in self.supply.items()}
        return {item: amount for item, amount in taken.items() if amount > TOLERANCE}

    # CALC_MATH: How many times over each item covers what the plan needs of it.
    @property
    def room(self) -> dict[str, float]:
        room = {item: step.output / step.needed for item, step in self.steps.items() if step.needed > TOLERANCE}
        return room | {item: option.rate / option.needed for item, option in self.supply.items() if option.needed > TOLERANCE}

    # CALC_MATH: The most the plan can make on paper, set by its tightest parcel or raw material.
    @property
    def estimate(self) -> float:
        return self.rate * min(self.room.values(), default=1.0)

    @property
    def limited_by(self) -> str:
        return min(self.room, key=self.room.__getitem__, default=self.product)

    # INFO: Whether both plans build the same factory; what they cost and what else could be built don't matter.
    def same_factory(self, other: Plan) -> bool:
        def built(plan: Plan) -> tuple:
            steps = [(step.item, step.option, step.needed, step.parcels) for step in plan.steps.values()]
            return plan.product, plan.rate, steps, list(plan.supply.items()), list(plan.byproducts.items()), plan.power

        return built(self) == built(other)

    def is_valid(self) -> bool:
        return not self.problems
