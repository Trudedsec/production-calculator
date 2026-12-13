from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from Core.Data import Production_Chain
from Core.Data.power import COAL_PLANT, PARCEL_SLOTS
from Core.Data.recipes import ingredients_of
from Core.errors import InvalidInput, NoUsableOption, require_number
from Core.Logic.Nodes import TOLERANCE, NodeLimits, Problem
from Core.Logic.RecipeBreakDown import BreakdownEngine

COAL = "coal"
COAL_PER_ENERGY = COAL_PLANT.inputs["coal"] / COAL_PLANT.energy
ASH_PER_ENERGY = COAL_PLANT.outputs["coal_ash"] / COAL_PLANT.energy
POWER_PARCEL = COAL_PLANT.parcel_energy
MINING_PARCEL = 16.0
MAX_ATTEMPTS = 30
ALTERNATIVES = 3


@dataclass(frozen=True)
class Weights:
    parcels: float = 1.0
    energy: float = 1.0
    raw_material: float = 0.25

    def __post_init__(self):
        for name, value in vars(self).items():
            require_number(f"Weight '{name}'", value, minimum=0)


@dataclass(frozen=True)
class ParcelOption:
    """One way to fill a parcel. Rates are per tick for the whole parcel.

    `energy` is before the energy efficiency upgrade. The Optimizer applies it.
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

    def __post_init__(self):
        require_number(f"Output of '{self.recipe}'", self.output, above=0)
        for name, value in {**self.inputs, "energy": self.energy, "mined": self.mined}.items():
            require_number(f"'{name}' of '{self.recipe}'", value, minimum=0)

    def connections(self, limits: NodeLimits) -> int:
        """Fewest links it needs when nodes supply it and take its output."""
        return 1 + sum(math.ceil(rate / limits.output_limit - TOLERANCE) for rate in self.inputs.values())


@dataclass(frozen=True)
class Step:
    item: str
    option: ParcelOption
    needed: float
    parcels: int
    cost: float
    alternatives: list[ParcelOption]

    @property
    def spare(self) -> float:
        return self.parcels * self.option.output - self.needed


@dataclass(frozen=True)
class Power:
    """Coal plants for a plan. Their coal is already part of the plan's coal step."""
    plants: int
    parcels: int
    coal: float
    coal_ash: float  # left over, not used by the plan

    @classmethod
    def for_demand(cls, energy: float) -> Power:
        plants = math.ceil(energy / COAL_PLANT.energy - TOLERANCE)
        return cls(
            plants, math.ceil(plants / PARCEL_SLOTS), energy * COAL_PER_ENERGY, energy * ASH_PER_ENERGY
        )


@dataclass(frozen=True)
class Plan:
    steps: dict[str, Step]
    cost: float
    problems: list[Problem]
    energy: float  # after the energy efficiency upgrade
    power: Power | None = None  # None when coal_power is off

    @property
    def parcels(self) -> int:
        return sum(step.parcels for step in self.steps.values()) + (self.power.parcels if self.power else 0)

    def is_valid(self) -> bool:
        return not self.problems


OptionSource = Callable[[str], Iterable[ParcelOption]]


class Optimizer:
    """`extract` and `produce` take an item name and return its possible setups.

    `energy_multiplier` comes from TechManager. With `coal_power` off, the plan
    still adds up its energy but leaves the supply to you.
    """

    def __init__(
        self,
        production_chain: Production_Chain,
        extract: OptionSource,
        produce: OptionSource,
        limits: NodeLimits,
        weights: Weights | None = None,
        energy_multiplier: float = 1.0,
        coal_power: bool = True,
    ):
        self.chain = production_chain
        self.breakdown = BreakdownEngine(production_chain)
        self.extract = extract
        self.produce = produce
        self.limits = limits
        self.weights = weights or Weights()
        self.energy_multiplier = require_number("Energy multiplier", energy_multiplier, above=0)
        self.coal_power = coal_power

    def plan(self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None) -> Plan:
        """Cheapest plan found for `rate` of `product` per tick.

        `supply_limits` caps how much of an item the factory can get per tick.
        If the plan goes over, that item is priced higher and the chain is
        planned again. If it never fits, the closest plan is returned with its
        `problems`.
        """
        rate = require_number("Rate", rate, above=0)
        caps = {
            item: require_number(f"Supply limit for '{item}'", cap, minimum=0)
            for item, cap in (supply_limits or {}).items()
        }
        for item in caps:
            self.chain.get_recipe(item)

        order = self.breakdown.products_first(product)
        if self.coal_power:
            # Last, because every other step adds to the power it has to cover
            order = [item for item in order if item != COAL] + [COAL]
        options = {item: self.usable_options(item) for item in order}
        scarcity = dict.fromkeys(order, 1.0)

        plans: list[Plan] = []
        for _ in range(MAX_ATTEMPTS):
            plan = self._build(order, options, rate, caps, scarcity)
            if plan.is_valid():
                return plan
            plans.append(plan)
            for problem in plan.problems:
                if problem.resource is not None:
                    scarcity[problem.resource] *= 2
        return min(plans, key=lambda p: (max(x.severity for x in p.problems), p.cost))

    def usable_options(self, item: str) -> list[ParcelOption]:
        recipe = self.chain.get_recipe(item)
        is_raw = self.breakdown.is_raw(item)
        expected = set() if is_raw else ingredients_of(recipe).keys()

        offered = list(self.extract(item) if is_raw else self.produce(item))
        for option in offered:
            if option.recipe != item or option.inputs.keys() != expected:
                raise InvalidInput(
                    f"Option for '{item}' is for '{option.recipe}' with inputs {sorted(option.inputs)}, "
                    f"but the recipe needs {sorted(expected)}."
                )
        usable = [o for o in offered if o.connections(self.limits) <= o.max_connections]
        if not usable:
            raise NoUsableOption(f"None of the {len(offered)} setups for '{item}' fit their connections.")
        return usable

    def _build(
        self,
        order: list[str],
        options: dict[str, list[ParcelOption]],
        rate: float,
        caps: dict[str, float],
        scarcity: dict[str, float],
    ) -> Plan:
        prices: dict[str, float] = {}
        for item in reversed(order):
            if self.coal_power and item == COAL:
                prices[item] = scarcity[item] * min(
                    self._cost(o, 1 / self._net_coal(o), o.output / self._net_coal(o))
                    for o in self._self_powered(options[item])
                )
            else:
                prices[item] = scarcity[item] * min(
                    self._cost(o, 1 / o.output, 1.0, prices) for o in options[item]
                )

        needs = dict.fromkeys(order, 0.0)
        needs[order[0]] = rate
        steps: dict[str, Step] = {}
        for item in order:
            if self.coal_power and item == COAL:
                step = self._choose_coal(needs[item] + self._energy(steps) * COAL_PER_ENERGY, options[item])
                needs[item] = step.needed
            else:
                step = self._choose(item, needs[item], options[item], prices)
            steps[item] = step
            for ingredient, qty in step.option.inputs.items():
                needs[ingredient] += qty * step.needed / step.option.output

        problems = [
            Problem("supply", f"Needs {needs[item]:g} {item}, but only {cap:g} is available.", needs[item], cap, item)
            for item, cap in caps.items()
            if item in needs and needs[item] > cap + TOLERANCE
        ]
        own_cost = sum(self._cost(s.option, s.parcels, s.needed) for s in steps.values())
        energy = self._energy(steps)
        return Plan(
            steps, own_cost, sorted(problems, key=lambda p: p.severity, reverse=True),
            energy, Power.for_demand(energy) if self.coal_power else None,
        )

    def _energy(self, steps: Mapping[str, Step]) -> float:
        return self.energy_multiplier * sum(step.parcels * step.option.energy for step in steps.values())

    def _net_coal(self, option: ParcelOption) -> float:
        """Coal a mining parcel has left after powering itself."""
        return option.output - option.energy * self.energy_multiplier * COAL_PER_ENERGY

    def _self_powered(self, options: list[ParcelOption]) -> list[ParcelOption]:
        usable = [option for option in options if self._net_coal(option) > TOLERANCE]
        if not usable:
            raise NoUsableOption("No coal setup mines enough coal to power itself.")
        return usable

    def _choose_coal(self, needed: float, options: list[ParcelOption]) -> Step:
        """`needed` is the coal for everything except the coal parcels' own power."""
        ranked = []
        for option in self._self_powered(options):
            parcels = max(1, math.ceil(needed / self._net_coal(option) - TOLERANCE))
            total = needed + parcels * (option.output - self._net_coal(option))
            ranked.append((self._cost(option, parcels, total), parcels, total, option))
        ranked.sort(key=lambda entry: entry[:2])
        cost, parcels, total, option = ranked[0]
        return Step(COAL, option, total, parcels, cost, [entry[-1] for entry in ranked[1:ALTERNATIVES + 1]])

    def _choose(
        self, item: str, needed: float, options: list[ParcelOption], prices: Mapping[str, float]
    ) -> Step:
        ranked = []
        for option in options:
            parcels = max(1, math.ceil(needed / option.output - TOLERANCE))
            ranked.append((self._cost(option, parcels, needed, prices), parcels, option))
        ranked.sort(key=lambda entry: entry[:2])
        cost, parcels, option = ranked[0]
        return Step(item, option, needed, parcels, cost, [o for _, _, o in ranked[1:ALTERNATIVES + 1]])

    def _cost(
        self, option: ParcelOption, parcels: float, needed: float, prices: Mapping[str, float] | None = None
    ) -> float:
        """Parcels and power are paid for in full. Mining and inputs only for what is used."""
        weights = self.weights
        running = needed / option.output
        energy = weights.energy * option.energy * self.energy_multiplier
        cost = parcels * (weights.parcels + energy / POWER_PARCEL)
        cost += weights.raw_material * running * option.mined / MINING_PARCEL
        if prices is not None:
            cost += sum(running * qty * prices[name] for name, qty in option.inputs.items())
            if self.coal_power:
                cost += parcels * energy * COAL_PER_ENERGY * prices[COAL]
        return cost
