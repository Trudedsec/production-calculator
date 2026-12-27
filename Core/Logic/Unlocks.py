from __future__ import annotations

from dataclasses import dataclass

from Core.errors import CalcError
from Core.Logic.Layout import Layout
from Core.Logic.Optimizer import GOALS, Optimizer
from Core.Logic.Plan import Plan
from Core.Logic.Selector import Selector


# INFO: What one more research would do for a plan; steps is everything still to research for it.
@dataclass(frozen=True)
class Unlock:
    research: str
    steps: list[str]
    now: int
    after: int
    reaches: bool


EVERYTHING = "All research"


# INFO: Plans the same product again with each research that could make it smaller or let it reach its rate.
class Unlocks:
    KINDS = ("parcel", "beacon", "link")
    LADDERS = ("beacon", "patch_cable", "edge_throughput", "node_output", "hub_ports")
    WORTH_IT = 0.95

    def __init__(self, switch: Selector):
        self.switch = switch

    def For(self, product: str, rate: float) -> list[Unlock]:
        names = self._next()
        if not names:
            return []
        plan, now = self._plan(self.switch, product, rate)
        found = []
        for name in [*names, EVERYTHING]:
            steps = self.switch.Steps(names if name == EVERYTHING else [name])
            try:
                better, after = self._plan(self.switch.With(steps), product, rate)
            except CalcError:
                continue
            reaches = better.is_valid() and not plan.is_valid()
            if reaches or (better.is_valid() == plan.is_valid() and after <= now * self.WORTH_IT):
                found.append(Unlock(name, steps, now * self.switch.copies, after * self.switch.copies, reaches))
        return [unlock for unlock in found if not any(self._beats(other, unlock) for other in found)]

    # INFO: Whether another research does as much for this plan with less to research first.
    def _beats(self, other: Unlock, unlock: Unlock) -> bool:
        return (
            len(other.steps) < len(unlock.steps) and other.reaches >= unlock.reaches
            and unlock.after > other.after * self.WORTH_IT
        )

    def _next(self) -> list[str]:
        switch = self.switch
        names = [switch.unlocks.get(part.name) for part in switch.parts.values() if part.kind in self.KINDS and not part.can]
        names += [switch.unlocks.get(f"{ladder}_{switch.tiers[ladder] + 1}") for ladder in self.LADDERS]
        names += [level.research for levels in switch.supply.values() for level in levels]
        return [name for name in dict.fromkeys(names) if name and name not in switch.research]

    @staticmethod
    def _plan(switch: Selector, product: str, rate: float) -> tuple[Plan, int]:
        plan = Optimizer(switch).plan(product, rate, weights=GOALS["Fewest parcels"])
        return plan, Layout(plan, switch).total_parcels
