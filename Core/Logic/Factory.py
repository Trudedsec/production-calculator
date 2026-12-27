from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import cache, cached_property

import pandas as pd

from Core.errors import InvalidInput, lookup
from Core.Logic.FactorySim import FactoryRun, FactorySim
from Core.Logic.Layout import Layout
from Core.Logic.BuildCost import BuildCost
from Core.Logic.Nodes import MAX_CONNECTIONS, TOLERANCE
from Core.Logic.Optimizer import GOALS, RATE_BAND, Optimizer
from Core.Logic.Plan import Plan
from Core.Logic.Selector import Selector, Weights
from Core.Logic.SupEng import SupEng
from Core.Logic.Tick import Wire

MOST_OUTPUT = "Most output"
PRODUCT = "drone"
RATE = 200.0


# INFO: A finished plan with its layout and its simulation, shown as tables.
@dataclass(frozen=True)
class Blueprint:
    plan: Plan
    layout: Layout
    run: FactoryRun
    remarks: tuple[str, ...] = ()
    limit: float | None = None

    # INFO: How many times to build this plan for the whole amount asked for.
    @property
    def copies(self) -> int:
        return self.layout.switch.copies

    @property
    def works(self) -> bool:
        return self.run.reached and self.plan.is_valid()

    @property
    def notes(self) -> list[str]:
        return [*self.layout.notes, *self.remarks, *(problem.message for problem in self.plan.problems)]

    @property
    def power_busy(self) -> float:
        return min(1.0, self.run.power_used / self.plan.power.makes)

    # CALC_MATH: The most each raw material is taken per tick, by the plan or in the sim.
    @property
    def raw(self) -> dict[str, float]:
        return {
            item: max(self.run.raw.get(item, 0.0), option.needed if self.works else 0.0)
            for item, option in self.plan.supply.items()
        }

    @property
    def raw_used(self) -> float:
        return sum(self.raw.values())

    # CALC_MATH: The most each link has to carry, worked back from what the parcels take at the speed they run.
    # SPECIAL_CASE: The game takes no inputs while a byproduct is full, so the sim alone would show those links at 0.
    @cached_property
    def flows(self) -> dict[str, list[float]]:
        flows = {item: list(carried) for item, carried in self.run.flows.items()}
        if not self.works:
            return flows
        wires: defaultdict[str, list[Wire]] = defaultdict(list)
        for wire in self.layout.wires:
            wires[wire.item].append(wire)
        for item, links in wires.items():
            planned = self._planned(item, links)
            ends = [place for place, wire in enumerate(links) if wire.target not in self.layout.nodes]
            if sum(flows[item][place] for place in ends) < 0.98 * sum(planned[place] for place in ends):
                flows[item] = planned
        return flows

    def _planned(self, item: str, links: list[Wire]) -> list[float]:
        into, out_of = Counter(wire.target for wire in links), defaultdict(list)
        for wire in links:
            out_of[wire.source].append(wire)

        @cache
        def wants(name: str) -> float:
            if name in self.layout.nodes:
                return sum(carries(wire) for wire in out_of[name])
            if name in self.layout.parcels:
                option = self.layout.parcels[name]
                return option.inputs.get(item, 0.0) * min(1.0, self.run.steps[option.recipe].uptime)
            if name in self.layout.power:
                return self.plan.power.coal * self.layout.power[name] / sum(self.layout.power.values())
            return self.run.output if item == self.plan.product else 0.0

        def carries(wire: Wire) -> float:
            return min(wants(wire.target) / into[wire.target], wire.limit)

        return [carries(wire) for wire in links]

    def Summary(self) -> dict[str, object]:
        layout, run = self.layout, self.run
        return {
            "Per tick": round(run.output, 1),
            "Parcels": len(layout.parcels),
            "Power parcels": len(layout.power),
            "Nodes": len(layout.nodes),
            "All together": layout.total_parcels,
            "Links": len(layout.wires),
            "Power": round(run.power_used),
            "Raw per tick": round(self.raw_used),
            "First one at tick": run.first_output,
            "Warm-up in ticks": None if run.warm_up is None else round(run.warm_up),
            "Works": "yes" if self.works else "no, short of " + ", ".join(run.held_back_by or ["raw materials"]),
        }

    def Parcels(self) -> pd.DataFrame:
        rows = []
        for item, step in self.plan.steps.items():
            option = step.option
            rows.append((
                item, round(step.needed, 2), step.parcels, option.parcel, option.buildings, option.beacons,
                option.beacon_type or "-", option.extenders, option.connections, f"{self.run.steps[item].uptime:.0%}",
            ))
        power = self.plan.power
        if power.parcels:
            links = max(self.layout.connections(name) for name in self.layout.power)
            rows.append((
                f"{power.source} power", round(power.energy, 2), power.parcels, power.parcel, power.buildings, 0,
                "-", 0, links, f"{self.power_busy:.0%}",
            ))
        return pd.DataFrame(rows, columns=[
            "Item", "Per tick", "Parcels", "Parcel", "Makers", "Beacons", "Beacon type", "Extenders", "Links", "Busy",
        ])

    def Supply(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                (item, round(option.needed, 2), option.count, f"{option.kind} level {option.level}", option.rate)
                for item, option in self.plan.supply.items()
            ],
            columns=["Raw material", "Per tick", "How many", "What", "Gives"],
        )

    def Nodes(self) -> pd.DataFrame:
        layout = self.layout
        kinds: defaultdict[str, Counter[str]] = defaultdict(Counter)
        for name, node in layout.nodes.items():
            if node.resource:
                kinds[node.resource][name.removeprefix(node.resource).split()[0]] += 1
        ends: defaultdict[str, tuple[set[str], set[str]]] = defaultdict(lambda: (set(), set()))
        for wire in layout.wires:
            for side, name in enumerate((wire.source, wire.target)):
                if name not in layout.nodes:
                    ends[wire.item][side].add(name)

        def listed(names: set[str]) -> str:
            counts = Counter(
                name.rsplit(" ", 1)[0] if name in layout.parcels or name in layout.power else name
                for name in sorted(names)
            )
            return ", ".join(name if name in names else f"{count} {name}" for name, count in counts.most_common())

        return pd.DataFrame(
            [
                (
                    item, listed(givers),
                    " + ".join(f"{count} {kind}" for kind, count in kinds[item].items()) or "straight",
                    listed(takers),
                )
                for item, (givers, takers) in ends.items()
            ],
            columns=["Item", "From", "Nodes", "To"],
        )

    def Links(self, item: str | None = None) -> pd.DataFrame:
        wires = [wire for wire in self.layout.wires if item in (None, wire.item)]
        return pd.DataFrame([(wire.item, wire.source, wire.target) for wire in wires], columns=["Item", "From", "To"])

    def Options(self, item: str) -> pd.DataFrame:
        if item in self.plan.supply:
            used = self.plan.supply[item]
            return pd.DataFrame(
                [
                    (
                        "in this plan" if option.level == used.level else "instead", f"{option.kind} level {option.level}",
                        option.count, option.rate, ", ".join(f"{qty:g} {name}" for name, qty in option.cost.items()),
                    )
                    for option in SupEng({"switch": self.layout.switch}).Setups(item, used.needed)
                ],
                columns=[item, "What", "How many", "Gives", "Upgrades cost"],
            )
        lookup({**self.plan.supply, **self.plan.steps}, item, "item")
        step = self.plan.steps[item]
        rows = []
        for name, option in [("in this plan", step.option), *(("instead", other) for other in step.alternatives)]:
            rows.append((
                name, option.parcel, option.buildings, option.beacons, option.beacon_type or "-", option.connections,
                round(option.output, 2), round(option.energy, 1), round(sum(option.inputs.values()), 2),
                step.parcels if option is step.option else option.parcels_for(step.needed),
            ))
        return pd.DataFrame(rows, columns=[
            item, "Parcel", "Makers", "Beacons", "Beacon type", "Links", "Makes", "Power", "Takes", "Parcels needed",
        ])


# INFO: The calculator's main entry: a product in, 4 tested plans out.
class Factory:
    TRIES = 8
    MORE = 1.15
    BIGGEST = 5000
    # RESOURCE_LIMIT: One last node takes a full ring of nodes, each with a full ring of parcels; a bigger factory is planned as equal blocks.
    BLOCK = (MAX_CONNECTIONS - 1) ** 2
    BEST_AT: Mapping[str, Callable[[Blueprint], float]] = {
        "Fewest parcels": lambda blueprint: blueprint.layout.total_parcels,
        "Least power": lambda blueprint: blueprint.run.power_used,
        "Least raw": lambda blueprint: blueprint.raw_used,
        "Least build cost": lambda blueprint: BuildCost(blueprint).worth,
    }
    STRICTER = (0.3, 0.1)
    # EFFICIENCY_TUNING: From the most output there can be to fewer parcels; the coal that powers the beacons doesn't count as raw material here.
    MOST_WEIGHTS = tuple(
        Weights(parcels=parcels, energy=0, raw_material=1, fuel=0, tie_break=1e-7)
        for parcels in (0, 0.00003, 0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03, 0.1)
    )
    NEAR_LIMIT = 0.98
    MOST_PARCELS = 1500
    MOST_PLANS = 6
    MOST_RUNS = 6
    MOST_BUILDS = 3
    WORTH_IT = 1.01

    def __init__(self, switch: Selector | None = None):
        self.switch = switch or Selector()
        self.optimizer = Optimizer(self.switch)
        self._blocks: dict[int, Factory] = {}

    def Copies(self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None) -> int:
        parcels = self.optimizer.plan(product, rate, supply_limits, GOALS["Fewest parcels"]).parcels
        return math.ceil(parcels / self.BLOCK)

    # CALC_MATH: The rate itself, or the most the Sources can keep going when they give too little for it.
    def Within(self, product: str, rate: float) -> float:
        for _ in range(self.MOST_PLANS):
            problems = self.optimizer.plan(product, rate, weights=GOALS["Fewest parcels"]).problems
            short = max((problem.severity for problem in problems if problem.kind == "supply"), default=1.0)
            if short <= 1:
                break
            rate /= short * (1 + TOLERANCE)
        return rate

    # INFO: This factory's planner for one of its equal blocks.
    def Block(self, copies: int) -> Factory:
        if copies == self.switch.copies:
            return self
        if copies not in self._blocks:
            self._blocks[copies] = Factory(self.switch.Split(copies))
        return self._blocks[copies]

    # INFO: Builds one plan per goal and checks each one wins at its own goal.
    def Projected(
        self, product: str = PRODUCT, rate: float = RATE, supply_limits: Mapping[str, float] | None = None,
        done: Callable[[str, Blueprint], object] = lambda goal, blueprint: None,
    ) -> dict[str, Blueprint]:
        copies = self.Copies(product, rate, supply_limits) if self.switch.copies == 1 else 1
        if copies > 1:
            limits = {item: limit / copies for item, limit in (supply_limits or {}).items()}
            return self.Block(copies).Projected(product, rate / copies, limits, done)
        plans = {}
        ran: list[Blueprint] = []
        for goal, weights in GOALS.items():
            plans[goal] = self.Build(product, rate, weights, supply_limits, RATE_BAND.get(goal, 0.0), ran)
            done(goal, plans[goal])

        for goal, weights in GOALS.items():
            for stricter in self.STRICTER:
                if goal == "Fewest parcels" or self._winner(goal, plans, rate) is plans[goal]:
                    break
                tried = self.Build(product, rate, replace(weights, parcels=weights.parcels * stricter), supply_limits,
                                   RATE_BAND.get(goal, 0.0), ran)
                plans[goal] = self._winner(goal, {"before": plans[goal], "stricter": tried}, rate)
        winners = {goal: self._winner(goal, plans, rate) for goal in plans}
        for goal, winner in winners.items():
            if winner is not plans[goal]:
                done(goal, winner)
        return winners

    # INFO: The limit of what a plan's raw materials can make, and the smallest factory that comes close to it.
    def Most(self, base: Blueprint, supply_limits: Mapping[str, float] | None = None) -> Blueprint:
        if not base.works:
            return base
        if base.copies != self.switch.copies:
            return self.Block(base.copies).Most(base, supply_limits)
        found = [(self._stretch(base, weights, supply_limits), weights) for weights in self.MOST_WEIGHTS]
        limit = max(plan.rate for plan, _ in found)
        fits = [(plan, weights) for plan, weights in found if plan.is_valid() and plan.parcels <= self.MOST_PARCELS]
        near = sorted((one for one in fits if one[0].rate >= limit * self.NEAR_LIMIT), key=lambda one: one[0].parcels)
        rest = sorted((one for one in fits if one[0].rate < limit * self.NEAR_LIMIT), key=lambda one: -one[0].rate)

        for plan, weights in [*near, *rest][:self.MOST_BUILDS]:
            rate = plan.rate
            for _ in range(self.MOST_RUNS):
                if rate <= base.plan.rate * self.WORTH_IT:
                    break
                tried = self.Build(base.plan.product, rate, weights, supply_limits)
                more = self._room(base.plan, tried.plan)
                if tried.works and more >= 1 - TOLERANCE:
                    return replace(tried, limit=max(limit, rate))
                rate *= more if more < 1 - TOLERANCE else 0.97
        # SPECIAL_CASE: The limit is still worth showing when only a factory too big to plan comes near it.
        return replace(base, limit=limit) if limit > base.plan.rate * self.WORTH_IT else base

    @staticmethod
    def _room(base: Plan, tried: Plan) -> float:
        have = base.feed
        return min((have.get(item, 0.0) / amount for item, amount in tried.feed.items()), default=1.0)

    # CALC_MATH: Raises the rate until the plan takes all of the raw material that runs out first.
    def _stretch(self, base: Blueprint, weights: Weights, supply_limits: Mapping[str, float] | None) -> Plan:
        rate = base.plan.rate
        for _ in range(self.MOST_PLANS):
            plan = self.optimizer.plan(base.plan.product, rate, supply_limits, weights)
            more = self._room(base.plan, plan)
            if not more or 1 - TOLERANCE <= more < 1.001:
                break
            rate *= more
        return plan

    # SPECIAL_CASE: Only a goal with a band may win with a plan that makes less than asked.
    def _winner(self, goal: str, plans: Mapping[str, Blueprint], rate: float) -> Blueprint:
        own = plans.get(goal)
        band = RATE_BAND.get(goal, 0.0)
        allowed = [plan for plan in plans.values() if plan.plan.rate >= rate * (1 - band) - TOLERANCE] or [own]
        return min(allowed, key=lambda plan: (not plan.works, self.BEST_AT[goal](plan), plan is not own))

    @staticmethod
    def Same(blueprints: Mapping[str, Blueprint]) -> list[str]:
        goals: defaultdict[int, list[str]] = defaultdict(list)
        for goal, blueprint in blueprints.items():
            goals[id(blueprint)].append(goal)
        return [
            "One plan is the best at everything here." if len(same) == len(blueprints)
            else f"{', '.join(same[:-1])} and {same[-1]} are the same plan here: it's the best at "
                 + ("both." if len(same) == 2 else "all of them.")
            for same in goals.values() if len(same) > 1
        ]

    # INFO: Plans and simulates one factory, then adds room where it ran short.
    def Build(
        self, product: str = PRODUCT, rate: float = RATE, weights: Weights | None = None,
        supply_limits: Mapping[str, float] | None = None, band: float = 0.0, ran: list[Blueprint] | None = None,
    ) -> Blueprint:
        asked = rate
        ran = [] if ran is None else ran
        rate = self.optimizer.best_rate(product, rate, band, supply_limits, weights)
        boost: dict[str, float] = {}
        at_least: dict[str, float] = {}
        best: Blueprint | None = None
        for _ in range(self.TRIES):
            plan = self.optimizer.plan(product, rate, supply_limits, weights, boost, at_least)
            if plan.parcels > self.BIGGEST:
                raise InvalidInput(
                    f"{rate:,.10g} '{product}' per tick takes {plan.parcels:,} parcels, and more than {self.BIGGEST:,} "
                    "take too long to simulate. Plan a smaller factory and build it more than once."
                )
            tried = self._run(plan, ran)
            if best is None or tried.run.share > best.run.share:
                best = tried
            if tried.run.reached:
                break
            for name in tried.run.held_back_by:
                boost[name] = boost.get(name, 1.0) * self.MORE
            for item, step in tried.run.steps.items():
                if item != product and step.made > step.needed:
                    at_least[item] = step.made + plan.byproducts.get(item, 0.0)
        assert best is not None
        if abs(rate - asked) > TOLERANCE:
            best = replace(best, remarks=(
                f"This plan makes {rate:,.4g} per tick, {rate / asked:.1%} of the goal: within {band:.0%} of it, "
                "that was the cheapest to build.",
            ))
        return best

    # EFFICIENCY_TUNING: Two goals often end on the same factory, so it's only simulated once.
    def _run(self, plan: Plan, ran: list[Blueprint]) -> Blueprint:
        for before in ran:
            if plan.same_factory(before.plan):
                return Blueprint(plan, before.layout, before.run)
        layout = Layout(plan, self.switch)
        ran.append(Blueprint(plan, layout, FactorySim(layout).Run()))
        return ran[-1]

    @staticmethod
    def Compare(blueprints: Mapping[str, Blueprint]) -> pd.DataFrame:
        return pd.DataFrame({name: blueprint.Summary() for name, blueprint in blueprints.items()})
