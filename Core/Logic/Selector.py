from __future__ import annotations

from copy import copy
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import pandas as pd

from Core.Data import (
    EMPIRE, HUB_PORTS, LAST_ENERGY_TIER, MODES, OWN_POWER, PARCELS, POWER_SOURCES, RESEARCH, SUPPLY,
    BeaconInfo, Production_Chain, TechUpgrades, energy_share, find_mode, unlocked_by,
)
from Core.errors import InvalidInput, NotAvailable, lookup, require_number, require_whole
from Core.Logic.Nodes import NodeLimits
from Core.Logic.RecipeBreakDown import BreakdownEngine


# EFFICIENCY_TUNING: How much parcels, power and raw material count when plans are compared.
@dataclass(frozen=True)
class Weights:
    parcels: float = 1.0
    energy: float = 1.0
    raw_material: float = 0.25
    build: float = 0.0
    fuel: float = 1.0
    tie_break: float = 0.01

    def __post_init__(self):
        for name, value in vars(self).items():
            require_number(f"Weight '{name}'", value, minimum=0)


@dataclass(frozen=True)
class Part:
    name: str
    kind: str
    can: bool
    will: bool
    why: str = ""

    @property
    def status(self) -> str:
        return "on" if self.will else "off" if self.can else "locked"


# INFO: Settings for a run: the mode, research, and what the factory may use.
class Selector:
    TIERS = ("beacon", "patch_cable", "edge_throughput", "node_output", "hub_ports", "energy_efficiency", "supply")

    def __init__(
        self,
        mode: str = EMPIRE,
        research: Iterable[str] | None = None,
        off: Iterable[str] = (),
        tiers: Mapping[str, int] | None = None,
        power: str = "coal",
        weights: Weights | None = None,
        headroom: float = 0.05,
    ):
        self.asked: dict[str, Any] = {"off": off, "tiers": dict(tiers or {}), "power": power, "weights": weights, "headroom": headroom}
        self.copies = 1
        self.mode = find_mode(mode)
        self.weights = weights or Weights()
        self.headroom = require_number("Headroom", headroom, minimum=0)
        self.chain = Production_Chain(self.mode.name)
        self.supply = SUPPLY[self.mode.name]
        self.unlocks = unlocked_by(self.mode.name)
        self.research = self._done(research)
        self.tiers = self._tiers(dict(tiers or {}))

        self.parts = {part.name: part for part in self._parts()}
        for name in ([off] if isinstance(off, str) else off):
            part = self.part(name)
            if part.can:
                self.parts[name] = Part(part.name, part.kind, True, False, "switched off")

        self.power = self._power(power)
        self.parcels = {name: kind for name, kind in PARCELS[self.mode.name].items() if self.will(name)}
        if not self.parcels:
            raise InvalidInput("Every parcel is switched off, so there is nothing to build in.")
        self.extenders = self.will("connection_extender")
        self.connection_tech = self.will("connection_tech")
        self.beacon_tier = f"Tier {self.tiers['beacon']}" if self.tiers["beacon"] else None
        self.beacons = {
            kind: BeaconInfo.efficiency(kind, self.beacon_tier)
            for kind in ("Speed", "Productivity") if self.beacon_tier and self.will(f"{kind.lower()}_beacon")
        }
        self.beacon_energy = BeaconInfo.energy(self.beacon_tier) if self.beacon_tier else 0
        self.energy_multiplier = energy_share(self.tiers["energy_efficiency"])
        self.lanes = min(self.tiers["patch_cable"] + 1, len(self.mode.patch_cables)) if self.will("patch_cable") else 1
        self.limits = self._limits()
        self.ports = HUB_PORTS[self.tiers["hub_ports"]] if self.mode.name == EMPIRE else None

    # INFO: The same settings for one of several equal blocks; the blocks share each Source.
    def Split(self, copies: int) -> Selector:
        block = copy(self)
        block.copies = require_whole("Copies", copies, minimum=1)
        return block

    # INFO: The same settings with more research done.
    def With(self, research: Iterable[str]) -> Selector:
        more = Selector(self.mode.name, self.research | set(research), **self.asked)
        more.copies = self.copies
        return more

    # INFO: The research an item still needs, in the order to do it.
    def Ahead(self, product: str) -> list[str]:
        self._in_this_mode(product)
        needed = {self.unlocks[item] for item in self.missing(product) if not self.can(item) and item in self.unlocks}
        return self.Steps(needed)

    def Steps(self, research: Iterable[str]) -> list[str]:
        order: dict[str, None] = {}

        def add(name: str) -> None:
            for before in RESEARCH[name].needs:
                add(before)
            if name not in self.research:
                order[name] = None

        for name in RESEARCH:
            if name in set(research):
                add(name)
        return list(order)

    def part(self, name: str) -> Part:
        self._in_this_mode(name)
        return lookup(self.parts, name, "part")

    def can(self, name: str) -> bool:
        return name in self.parts and self.parts[name].can

    def will(self, name: str) -> bool:
        return name in self.parts and self.parts[name].will

    def missing(self, product: str) -> dict[str, str]:
        self._in_this_mode(product)
        needed = BreakdownEngine(self.chain).products_first(product)
        return {item: self.parts[item].why for item in needed if not self.will(item)}

    def require(self, product: str) -> None:
        reasons: dict[str, list[str]] = {}
        for item, why in self.missing(product).items():
            reasons.setdefault(why, []).append(item)
        if reasons:
            listed = "; ".join(f"{why}: {', '.join(items)}" for why, items in reasons.items())
            raise NotAvailable(f"'{product}' can't be made in {self.mode.name} with this switch. {listed}.")

    def table(self) -> pd.DataFrame:
        return pd.DataFrame(
            [(part.name, part.kind, part.status, part.why) for part in self.parts.values()],
            columns=["Part", "Kind", "Status", "Why"],
        )

    def _in_this_mode(self, name: str) -> None:
        if name in self.parts:
            return
        for other in MODES:
            if other != self.mode.name and (name in SUPPLY[other] or name in PARCELS[other] or name in unlocked_by(other)):
                raise NotAvailable(f"'{name}' is only in {other}.")

    def _done(self, research: Iterable[str] | None) -> set[str]:
        available = {name for name, entry in RESEARCH.items() if self.mode.name in entry.modes}
        if research is None:
            return available
        names = {name.lower(): name for name in RESEARCH}
        done: set[str] = set()
        to_add = [research] if isinstance(research, str) else list(research)
        while to_add:
            name = names.get(str(to_add[-1]).strip().lower(), to_add[-1])
            to_add.pop()
            entry = lookup(RESEARCH, name, "research")
            if name not in available:
                raise NotAvailable(f"The research '{name}' is only in {entry.modes[0]}.")
            if name not in done:
                done.add(name)
                to_add.extend(entry.needs)
        return done

    def _tiers(self, wanted: dict[str, int]) -> dict[str, int]:
        tiers = {}
        for name in self.TIERS:
            top = 0
            while self.unlocks.get(f"{name}_{top + 1}") in self.research:
                top += 1
            tiers[name] = top
        tiers["supply"] = max(len(levels) for levels in self.supply.values()) - 1
        for name, tier in wanted.items():
            top = lookup(tiers, name, "tier")
            tier = require_whole(f"Tier of '{name}'", tier)
            endless = name == "energy_efficiency" and top == LAST_ENERGY_TIER and "Dark Science" in self.research
            if tier > top and not endless:
                needs = self.unlocks.get(f"{name}_{tier}")
                raise NotAvailable(
                    f"Tier {tier} of '{name}' needs the research '{needs}'." if needs
                    else f"'{name}' goes up to tier {top} in {self.mode.name}."
                )
            tiers[name] = tier
        return tiers

    def _parts(self) -> Iterable[Part]:
        def part(name, kind, unlock=None):
            research = self.unlocks.get(unlock or name)
            can = research is None or research in self.research
            return Part(name, kind, can, can, "" if can else f"needs {research}")

        for item in self.supply:
            yield Part(item, "raw", True, True)
        for item in self.chain.production_chain:
            if item not in self.supply:
                yield part(item, "recipe")
        for name in PARCELS[self.mode.name]:
            yield part(name, "parcel")
        for name in ("speed_beacon", "productivity_beacon"):
            yield part(name, "beacon", "beacon_1")
        if self.mode.name == EMPIRE:
            yield part("connection_tech", "link")
        else:
            yield part("connection_extender", "link")
            yield part("patch_cable", "link", "patch_cable_1")
        yield Part("byproducts", "link", True, True)
        for name in POWER_SOURCES[self.mode.name]:
            yield part(f"{name}_power", "power", name if name != "coal" else None)

    def _power(self, power: str) -> str:
        sources = POWER_SOURCES[self.mode.name]
        if power == OWN_POWER:
            return power
        if power not in sources:
            for other, theirs in POWER_SOURCES.items():
                if power in theirs:
                    raise NotAvailable(f"You can only build {power} power inside the factory in {other}.")
        lookup({**sources, OWN_POWER: None}, power, "power source")
        part = self.parts[f"{power}_power"]
        if not part.will:
            raise NotAvailable(f"The factory can't run on {power}: {part.why}.")
        return power

    def _limits(self) -> NodeLimits:
        patch = self.mode.patch_cables[self.lanes - 1]
        if self.mode.link is not None and self.mode.node_multiplier is not None:
            return NodeLimits(self.mode.link, self.mode.node_multiplier, patch_cable=patch)
        return NodeLimits.from_tech(TechUpgrades(
            edge_throughput=self.tiers["edge_throughput"], tech_tier=self.tiers["node_output"],
        ))
