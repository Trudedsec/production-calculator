from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

import pandas as pd

from Core.Data.power import POWER_SOURCES
from Core.errors import InvalidInput, lookup
from Core.Logic.FactorySim import FactoryRun, FactorySim
from Core.Logic.Layout import Layout
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Optimizer import GOALS, Optimizer, Plan
from Core.Logic.Selector import Selector, Weights
from Core.Logic.SupEng import SupEng

PRODUCT = "drone"
RATE = 200.0


@dataclass(frozen=True)
class Blueprint:
    """A plan, drawn out, with what it did when it was simulated."""
    plan: Plan
    layout: Layout
    run: FactoryRun

    @property
    def works(self) -> bool:
        return self.run.reached and self.plan.is_valid()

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
            "Raw per tick": round(sum(run.raw.values())),
            "First one at tick": run.first_output,
            "Warm-up in ticks": None if run.warm_up is None else round(run.warm_up),
            "Works": "yes" if self.works else "no, short of " + ", ".join(run.held_back_by or ["raw materials"]),
        }

    def Parcels(self) -> pd.DataFrame:
        """What to put in the parcels of every item. `Busy` is from the simulation."""
        rows = []
        for item, step in self.plan.steps.items():
            option = step.option
            rows.append((
                item, round(step.needed, 2), step.parcels, option.parcel, option.buildings, option.beacons,
                option.beacon_type or "-", option.extenders, option.connections, f"{self.run.steps[item].uptime:.0%}",
            ))
        power = self.plan.power
        if power.parcels:
            source = POWER_SOURCES[self.layout.switch.mode.name][power.source]
            busy = min(1.0, self.run.power_used / (power.parcels * power.buildings * source.energy))
            links = max(self.layout.connections(name) for name in self.layout.power)
            rows.append((
                f"{power.source} power", round(power.energy, 2), power.parcels, power.parcel, power.buildings, 0,
                "-", 0, links, f"{busy:.0%}",
            ))
        return pd.DataFrame(rows, columns=[
            "Item", "Per tick", "Parcels", "Parcel", "Makers", "Beacons", "Beacon type", "Extenders", "Links", "Busy",
        ])

    def Supply(self) -> pd.DataFrame:
        """What the hubs or Sources have to bring in."""
        return pd.DataFrame(
            [
                (item, round(option.needed, 2), option.count, f"{option.kind} level {option.level}", option.rate)
                for item, option in self.plan.supply.items()
            ],
            columns=["Raw material", "Per tick", "How many", "What", "Gives"],
        )

    def Nodes(self) -> pd.DataFrame:
        """How every item gets from the parcels that make it to the ones that use it."""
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
                name.rsplit(" ", 1)[0] if name in layout.parcels or name in layout.power else name for name in names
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
        """Every single link, or only the ones that carry `item`."""
        wires = [wire for wire in self.layout.wires if item in (None, wire.item)]
        return pd.DataFrame([(wire.item, wire.source, wire.target) for wire in wires], columns=["Item", "From", "To"])

    def Options(self, item: str) -> pd.DataFrame:
        """What the plan uses for this item, and the best of every other kind of parcel or level."""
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
                step.parcels if option is step.option else max(1, math.ceil(step.needed / option.output - TOLERANCE)),
            ))
        return pd.DataFrame(rows, columns=[
            item, "Parcel", "Makers", "Beacons", "Beacon type", "Links", "Makes", "Power", "Takes", "Parcels needed",
        ])


class Factory:
    """The whole calculator. The switch says what it may use, the rest is worked out.

    Every plan is drawn out and simulated before you get it. If it falls short, the
    next try gives more room to what held it back, and plans for what the parcels
    really took. A satellite maker for one takes all it can get, needed or not.
    """
    TRIES = 8
    MORE = 1.15     # extra room for whatever held the factory back
    BIGGEST = 5000  # parcels. One try with this many takes about a minute.
    # What each of the 3 plans has to be the best at, in the finished factory
    BEST_AT: Mapping[str, Callable[[Blueprint], float]] = {
        "Fewest parcels": lambda blueprint: blueprint.layout.total_parcels,
        "Least power": lambda blueprint: blueprint.run.power_used,
        "Least raw": lambda blueprint: sum(blueprint.run.raw.values()),
    }
    STRICTER = (0.3, 0.1)  # how much a parcel still counts when a plan loses at its own goal

    def __init__(self, switch: Selector | None = None):
        self.switch = switch or Selector()
        self.optimizer = Optimizer(self.switch)

    def Projected(
        self, product: str = PRODUCT, rate: float = RATE, supply_limits: Mapping[str, float] | None = None,
        done: Callable[[str, Blueprint], object] = lambda goal, blueprint: None,
    ) -> dict[str, Blueprint]:
        """3 ways to build it, each the best of the 3 at its own goal.

        One that loses tries again and cares less about parcels. If it can't win, it
        takes over the plan that does, so two goals can end up with the same plan.
        `done` is called with every plan that's ready, because a big one can take a minute.
        """
        plans = {}
        for goal, weights in GOALS.items():
            plans[goal] = self.Build(product, rate, weights, supply_limits)
            done(goal, plans[goal])

        for goal, weights in GOALS.items():
            for stricter in self.STRICTER:
                if goal == "Fewest parcels" or self._winner(goal, plans) is plans[goal]:
                    break
                tried = self.Build(product, rate, replace(weights, parcels=weights.parcels * stricter), supply_limits)
                plans[goal] = self._winner(goal, {"before": plans[goal], "stricter": tried})
        winners = {goal: self._winner(goal, plans) for goal in plans}
        for goal, winner in winners.items():
            if winner is not plans[goal]:
                done(goal, winner)
        return winners

    def _winner(self, goal: str, plans: Mapping[str, Blueprint]) -> Blueprint:
        """The best of these at the goal. A factory that works beats one that doesn't, and a tie goes to its own plan."""
        own = plans.get(goal)
        return min(plans.values(), key=lambda plan: (not plan.works, self.BEST_AT[goal](plan), plan is not own))

    @staticmethod
    def Same(blueprints: Mapping[str, Blueprint]) -> list[str]:
        """Says which goals ended up with the same plan."""
        goals: defaultdict[int, list[str]] = defaultdict(list)
        for goal, blueprint in blueprints.items():
            goals[id(blueprint)].append(goal)
        return [f"{' and '.join(same)} are the same plan here: it's the best at both." if len(same) == 2
                else "One plan is the best at everything here." for same in goals.values() if len(same) > 1]

    def Build(
        self, product: str = PRODUCT, rate: float = RATE, weights: Weights | None = None,
        supply_limits: Mapping[str, float] | None = None,
    ) -> Blueprint:
        """One factory. Without weights it uses the ones from the switch."""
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
            layout = Layout(plan, self.switch)
            tried = Blueprint(plan, layout, FactorySim(layout).Run())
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
        return best

    @staticmethod
    def Compare(blueprints: Mapping[str, Blueprint]) -> pd.DataFrame:
        """The options next to each other."""
        return pd.DataFrame({name: blueprint.Summary() for name, blueprint in blueprints.items()})
