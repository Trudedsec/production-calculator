from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from Core.Data.power import POWER_SOURCES
from Core.Logic.Factory import Blueprint
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Optimizer import COAL, COAL_ASH, POWER
from Core.Logic.Options import ParcelOption
from Core.Logic.SupEng import SupEng

MADE = "made"          # in parcels
RAW = "raw"            # a hub or Source brings it in
ON_THE_SIDE = "side"   # only comes out of parcels that make something else
OUT = "out"            # what leaves the factory


@dataclass(frozen=True)
class Choice:
    """A way to make or bring in an item, and how many of it that takes."""
    what: str
    count: int
    gives: float                # one of them, per tick at full speed
    makers: int = 0
    beacons: int = 0
    beacon_type: str | None = None
    extenders: int = 0
    links: int = 0
    energy: float = 0.0         # one of them at full speed, before the energy upgrade
    cost: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Branch:
    """One item of the factory. Rates are per tick for everything together."""
    item: str
    kind: str
    needed: float
    used: Choice | None                 # None when it only comes on the side
    busy: float | None
    energy: float                       # after the energy upgrade
    nodes: int
    takes: dict[str, float]             # what goes into it
    goes_to: dict[str, float]           # who uses it. OUT is what leaves the factory.
    on_the_side: dict[str, float]       # what makes some of it next to something else
    links: dict[str, int]               # in one parcel, for every item
    instead: list[Choice]

    @property
    def spare(self) -> float:
        """Made, but not used by anything."""
        return max(0.0, self.needed - sum(self.goes_to.values()))


@dataclass(frozen=True)
class Twig:
    """One place in the tree. `share` is how much of all of the item this place takes."""
    item: str
    amount: float
    share: float
    level: int


class FactoryTree:
    """Takes a finished plan apart, from the product down to the raw materials."""
    LEVELS_SHOWN = 4  # of the other hub or Source levels, the ones closest to what the plan uses

    def __init__(self, blueprint: Blueprint):
        self.blueprint = blueprint
        self.plan = blueprint.plan
        self.switch = blueprint.layout.switch
        self.takes = self._takes()
        self.goes_to: defaultdict[str, dict[str, float]] = defaultdict(dict, {self.plan.product: {OUT: self.plan.rate}})
        for taker, items in self.takes.items():
            for item, amount in items.items():
                self.goes_to[item][taker] = amount
        self.on_the_side = self._on_the_side()
        self.nodes = Counter(node.resource for node in blueprint.layout.nodes.values())
        self.branches = {branch.item: branch for branch in self._branches()}

    @property
    def roots(self) -> list[str]:
        return [self.plan.product, *([POWER] if POWER in self.branches else [])]

    def Walk(self, depth: int | None = None) -> list[Twig]:
        """Every place an item has in the tree, top down."""
        twigs: list[Twig] = []

        def grow(item: str, amount: float, level: int) -> None:
            branch = self.branches[item]
            share = amount / branch.needed if branch.needed else 1.0
            twigs.append(Twig(item, amount, share, level))
            if depth is None or level < depth:
                for name, qty in branch.takes.items():
                    grow(name, qty * share, level + 1)

        for root in self.roots:
            grow(root, self.branches[root].needed, 0)
        return twigs

    # ------------------------------------------------------------ what goes where
    def _takes(self) -> dict[str, dict[str, float]]:
        takes = {
            item: {name: qty * step.needed / step.option.output for name, qty in step.option.inputs.items()}
            for item, step in self.plan.steps.items()
        }
        if self.plan.power.coal:
            takes[POWER] = {COAL: self.plan.power.coal}
        return takes

    def _on_the_side(self) -> dict[str, dict[str, float]]:
        """Only what the plan counts on, split over the parcels it comes from."""
        made: defaultdict[str, dict[str, float]] = defaultdict(dict)
        for item, step in self.plan.steps.items():
            for name, qty in step.option.byproducts.items():
                made[name][item] = qty * step.needed / step.option.output
        if self.plan.power.coal_ash:
            made[COAL_ASH][POWER] = self.plan.power.coal_ash
        counted = {}
        for name, amount in self.plan.byproducts.items():
            total = sum(made[name].values())
            counted[name] = {maker: amount * qty / total for maker, qty in made[name].items()}
        return counted

    # ------------------------------------------------------------ the items
    def _branches(self) -> list[Branch]:
        branches = [self._made(item) for item in self.plan.steps]
        branches += [
            Branch(
                item, ON_THE_SIDE, amount, None, None, 0.0, self.nodes[item], {},
                self.goes_to[item], self.on_the_side[item], {}, [],
            )
            for item, amount in self.plan.byproducts.items() if item not in self.plan.steps
        ]
        branches += [self._raw(item) for item in self.plan.supply]
        if self.plan.power.energy > TOLERANCE:
            branches.append(self._power())
        return branches

    def _made(self, item: str) -> Branch:
        step = self.plan.steps[item]

        def choice(option: ParcelOption, count: int) -> Choice:
            return Choice(
                option.parcel, count, option.output, option.buildings, option.beacons, option.beacon_type,
                option.extenders, option.connections, option.energy,
            )

        return Branch(
            item, MADE, step.needed + self.plan.byproducts.get(item, 0.0), choice(step.option, step.parcels),
            self.blueprint.run.steps[item].uptime, step.energy * self.switch.energy_multiplier, self.nodes[item],
            self.takes[item], self.goes_to[item], self.on_the_side.get(item, {}), dict(step.option.links),
            [
                choice(option, max(1, math.ceil(step.needed / option.output - TOLERANCE)))
                for option in step.alternatives
            ],
        )

    def _raw(self, item: str) -> Branch:
        used = self.plan.supply[item]
        ways = {
            option.level: Choice(f"{option.kind} level {option.level}", option.count, option.rate / option.count, cost=dict(option.cost))
            for option in [used, *SupEng({"switch": self.switch}).Setups(item, used.needed)]
        }
        mine = ways.pop(used.level)
        near = sorted(sorted(ways, key=lambda level: abs(level - used.level))[:self.LEVELS_SHOWN])
        return Branch(
            item, RAW, used.needed, mine, min(1.0, used.needed / used.rate), 0.0, self.nodes[item], {},
            self.goes_to[item], {}, {}, [ways[level] for level in near],
        )

    def _power(self) -> Branch:
        power = self.plan.power
        used, busy = None, None
        if power.parcels:
            gives = power.buildings * POWER_SOURCES[self.switch.mode.name][power.source].energy
            used = Choice(f"{power.parcel}, {power.source}", power.parcels, gives, power.buildings)
            busy = min(1.0, self.blueprint.run.power_used / (power.parcels * gives))
        return Branch(
            POWER, POWER, power.energy, used, busy, 0.0, 0, self.takes.get(POWER, {}),
            {item: step.energy * self.switch.energy_multiplier for item, step in self.plan.steps.items() if step.energy}, {}, {}, [],
        )
