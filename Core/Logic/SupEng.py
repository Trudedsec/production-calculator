from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from Core.Data import ONE_PER_ITEM, SupplyLevel
from Core.errors import InvalidInput, NoUsableOption, require_keys, require_number, require_whole
from Core.Logic.Nodes import TOLERANCE


@dataclass(frozen=True)
class SupplyOption:
    item: str
    kind: str
    level: int
    count: int
    rate: float
    needed: float
    cost: Mapping[str, float] = field(default_factory=dict)

    @property
    def spare(self) -> float:
        return self.rate - self.needed


# INFO: Finds the hub or Source level that brings in enough raw material.
class SupEng:
    REQUIRED = ("switch",)

    def __init__(self, config: dict):
        require_keys(config, self.REQUIRED, "SupEng")
        self.switch = config["switch"]
        self.kind = self.switch.mode.raw_from
        self.one_each = ONE_PER_ITEM[self.switch.mode.name]
        # CALC_MATH: Equal blocks share one Source, so each block gets its part of the rate and of the upgrade cost.
        self.shared_by = self.switch.copies if self.one_each else 1

    def Levels(self, item: str) -> list[SupplyLevel]:
        if item not in self.switch.supply:
            raise InvalidInput(f"'{item}' isn't a raw material, so no {self.kind} brings it in.")
        return [
            level for level in self.switch.supply[item]
            if level.level <= self.switch.tiers["supply"]
            and (level.research is None or level.research in self.switch.research)
        ]

    def Setup(self, item: str, level: int, needed: float) -> SupplyOption:
        needed = require_number(f"Rate of '{item}'", needed, above=0)
        levels = self.Levels(item)
        level = require_whole("Level", level)
        if level >= len(levels):
            raise InvalidInput(f"The {item} {self.kind} goes up to level {len(levels) - 1}, got {level}.")
        rate = levels[level].rate / self.shared_by
        count = max(1, math.ceil(needed / rate - TOLERANCE))
        if self.one_each and count > 1:
            raise NoUsableOption(f"The {item} {self.kind} gives {rate * self.shared_by:g} per tick at level {level}, not {needed * self.shared_by:g}.")
        cost: dict[str, float] = {}
        for step in levels[:level + 1]:
            for name, qty in step.cost.items():
                cost[name] = cost.get(name, 0) + qty * count / self.shared_by
        return SupplyOption(item, self.kind, level, count, rate * count, needed, cost)

    def Setups(self, item: str, needed: float) -> list[SupplyOption]:
        found = []
        for level in range(len(self.Levels(item))):
            try:
                found.append(self.Setup(item, level, needed))
            except NoUsableOption:
                continue
        if not found:
            best = self.Levels(item)[-1]
            raise NoUsableOption(
                f"The factory needs {needed * self.shared_by:g} {item} per tick, but its {self.kind} stops at {best.rate:g} (level {best.level})."
            )
        return found

    def Most(self, item: str) -> float:
        return self.Levels(item)[-1].rate / self.shared_by if self.one_each else math.inf

    def Best(self, item: str, needed: float) -> SupplyOption:
        return min(self.Setups(item, needed), key=lambda option: (option.count, option.level))
