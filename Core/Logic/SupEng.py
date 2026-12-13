from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from Core.Data.supply import ONE_PER_ITEM, SupplyLevel
from Core.errors import InvalidInput, NoUsableOption, require_keys, require_number, require_whole
from Core.Logic.Nodes import TOLERANCE


@dataclass(frozen=True)
class SupplyOption:
    """What brings in one raw material. Rates are per tick for all of them together."""
    item: str
    kind: str     # "source" | "hub"
    level: int
    count: int    # Infinite has one Source per item, so there it is always 1
    rate: float
    needed: float
    cost: Mapping[str, float] = field(default_factory=dict)  # every upgrade up to this level

    @property
    def spare(self) -> float:
        return self.rate - self.needed


class SupEng:
    """Raw materials. `switch` is the Selector, which also says how high your hubs or Sources go."""
    REQUIRED = ("switch",)

    def __init__(self, config: dict):
        require_keys(config, self.REQUIRED, "SupEng")
        self.switch = config["switch"]
        self.kind = self.switch.mode.raw_from
        self.one_each = ONE_PER_ITEM[self.switch.mode.name]

    def Levels(self, item: str) -> list[SupplyLevel]:
        """The levels you can get."""
        if item not in self.switch.supply:
            raise InvalidInput(f"'{item}' isn't a raw material, so no {self.kind} brings it in.")
        return [
            level for level in self.switch.supply[item]
            if level.level <= self.switch.tiers["supply"]
            and (level.research is None or level.research in self.switch.research)
        ]

    def Setup(self, item: str, level: int, needed: float) -> SupplyOption:
        """As many as it takes at this level."""
        needed = require_number(f"Rate of '{item}'", needed, above=0)
        levels = self.Levels(item)
        level = require_whole("Level", level)
        if level >= len(levels):
            raise InvalidInput(f"The {item} {self.kind} goes up to level {len(levels) - 1}, got {level}.")
        rate = levels[level].rate
        count = max(1, math.ceil(needed / rate - TOLERANCE))
        if self.one_each and count > 1:
            raise NoUsableOption(f"The {item} {self.kind} gives {rate:g} per tick at level {level}, not {needed:g}.")
        cost: dict[str, float] = {}
        for step in levels[:level + 1]:
            for name, qty in step.cost.items():
                cost[name] = cost.get(name, 0) + qty * count
        return SupplyOption(item, self.kind, level, count, rate * count, needed, cost)

    def Setups(self, item: str, needed: float) -> list[SupplyOption]:
        """Every level that can bring in this much. Lowest first."""
        found = []
        for level in range(len(self.Levels(item))):
            try:
                found.append(self.Setup(item, level, needed))
            except NoUsableOption:
                continue
        if not found:
            best = self.Levels(item)[-1]
            raise NoUsableOption(
                f"The factory needs {needed:g} {item} per tick, but its {self.kind} stops at {best.rate:g} (level {best.level})."
            )
        return found

    def Most(self, item: str) -> float:
        """The most you can get per tick. No limit when you can build more of them."""
        return self.Levels(item)[-1].rate if self.one_each else math.inf

    def Best(self, item: str, needed: float) -> SupplyOption:
        """As few as possible, at the lowest level that does it."""
        return min(self.Setups(item, needed), key=lambda option: (option.count, option.level))
