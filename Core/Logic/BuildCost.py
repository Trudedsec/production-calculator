from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from Core.Data import BEACON_COST, EXTENDER_COST, NODE, PARCELS, POWER_SOURCES
from Core.Logic.Factory import Blueprint

MAKER = "maker"
BEACON = "beacon"
EXTENDER = "extender"
PARCEL = "parcel"
NODES = "node"
GENERATOR = "generator"
SUPPLY = "supply"


@dataclass(frozen=True)
class Bill:
    what: str
    kind: str
    count: int
    each: Mapping[str, float]
    detail: str = ""

    @property
    def total(self) -> dict[str, float]:
        return {item: qty * self.count for item, qty in self.each.items()}


# INFO: Reads a finished plan and adds up what it costs to build; it only counts, so planning never runs it.
class BuildCost:
    def __init__(self, blueprint: Blueprint):
        self.blueprint = blueprint
        self.switch = blueprint.layout.switch
        self.recipes = self.switch.chain.production_chain
        self.parcel_types = PARCELS[self.switch.mode.name]
        self.bills = [bill for bill in self._bills() if bill.count and bill.each]

    @property
    def total(self) -> dict[str, float]:
        summed: Counter[str] = Counter()
        for bill in self.bills:
            summed.update(bill.total)
        return dict(summed.most_common())

    def _bills(self) -> Iterable[Bill]:
        layout, plan = self.blueprint.layout, self.blueprint.plan
        placed = list(layout.parcels.values())

        makers: Counter[str] = Counter()
        beacons: Counter[str] = Counter()
        parcels: Counter[str] = Counter()
        for option in placed:
            makers[option.recipe] += option.buildings
            parcels[option.parcel] += 1
            if option.beacons:
                beacons[option.beacon_type] += option.beacons
        for item, count in makers.items():
            yield Bill(item, MAKER, count, self.recipes.get(item, {}).get("Build", {}))
        for kind, count in beacons.items():
            yield Bill(f"{kind} beacon", BEACON, count, BEACON_COST.get(self.switch.beacon_tier, {}))
        yield Bill("Connection extender", EXTENDER, sum(option.extenders for option in placed), EXTENDER_COST)

        power = plan.power
        if power.parcels:
            parcels[power.parcel] += power.parcels
            source = POWER_SOURCES[self.switch.mode.name].get(power.source)
            yield Bill(f"{power.source} generator", GENERATOR, power.parcels * power.buildings, source.cost if source else {})
        for name, count in parcels.items():
            yield Bill(f"{name} parcel", PARCEL, count, self.parcel_types[name].cost)
        yield Bill("node", NODES, len(layout.nodes), NODE.cost)

        for item, used in plan.supply.items():
            each = {name: qty / used.count for name, qty in used.cost.items()} if used.count else {}
            yield Bill(item, SUPPLY, used.count, each, f"{used.kind} level {used.level}")
