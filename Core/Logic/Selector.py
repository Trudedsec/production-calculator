from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import pandas as pd

from Core.Data.beacons import BeaconInfo
from Core.Data.modes import EMPIRE, MODES, find_mode
from Core.Data.parcels import PARCELS
from Core.Data.power import POWER_SOURCES
from Core.Data.recipes import Production_Chain
from Core.Data.research import RESEARCH, unlocked_by
from Core.Data.supply import HUB_PORTS, SUPPLY
from Core.Data.upgrades import TechManager, energy_share
from Core.errors import InvalidInput, NotAvailable, lookup, require_number, require_whole
from Core.Logic.Nodes import NodeLimits
from Core.Logic.RecipeBreakDown import BreakdownEngine

OWN_POWER = "own"  # you bring the power, the plan only says how much
LAST_ENERGY_TIER = 20  # after this one Dark Science keeps adding tiers


@dataclass(frozen=True)
class Weights:
    """What the plan should save on. Higher means it costs more."""
    parcels: float = 1.0
    energy: float = 1.0
    raw_material: float = 0.25

    def __post_init__(self):
        for name, value in vars(self).items():
            require_number(f"Weight '{name}'", value, minimum=0)


@dataclass(frozen=True)
class Part:
    """One thing the mode has, and whether the factory can and will use it."""
    name: str
    kind: str       # "recipe" | "raw" | "parcel" | "beacon" | "link" | "power"
    can: bool       # your research allows it
    will: bool      # and you didn't switch it off
    why: str = ""   # what stops it

    @property
    def status(self) -> str:
        return "on" if self.will else "off" if self.can else "locked"


class Selector:
    """The switch: which mode, what can and will be used, and how the factory runs.

    research: what you have done, by its name in the game. What comes before it
              counts as done too. Leave it out to have everything.
    off:      things you could use but don't want to, like "speed_beacon" or "foundry".
    tiers:    hold an upgrade back, like {"beacon": 1, "energy_efficiency": 5}.
              "supply" is the highest rank of your Sources, or level of your hubs.
    power:    "coal", "solar" (Infinite) or "own".
    headroom: spare capacity for everything but the product. Without any, a factory
              takes forever to fill its storages and runs short until it has.
    """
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
        self.limits = self._limits()
        # How many kinds of items a production hub lets in and out. Infinite has no such limit.
        self.ports = HUB_PORTS[self.tiers["hub_ports"]] if self.mode.name == EMPIRE else None

    # ------------------------------------------------------------ what you can ask it
    def part(self, name: str) -> Part:
        self._in_this_mode(name)
        return lookup(self.parts, name, "part")

    def can(self, name: str) -> bool:
        return name in self.parts and self.parts[name].can

    def will(self, name: str) -> bool:
        return name in self.parts and self.parts[name].will

    def missing(self, product: str) -> dict[str, str]:
        """What stops you from making it: item -> why. Empty when nothing does."""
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
        """Everything the mode has: on, off (by you) or locked (by research)."""
        return pd.DataFrame(
            [(part.name, part.kind, part.status, part.why) for part in self.parts.values()],
            columns=["Part", "Kind", "Status", "Why"],
        )

    # ------------------------------------------------------------ how it gets there
    def _in_this_mode(self, name: str) -> None:
        """Says so when only the other mode has it, instead of not knowing it at all."""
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
        tiers["supply"] = max(len(levels) for levels in self.supply.values()) - 1  # bought, not researched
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
        # Sulfur from Infinite's refineries, ash from coal plants: linked up if the plan can use it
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
        patch = self.mode.patch_cables[self.tiers["patch_cable"]] if self.will("patch_cable") else 1
        if self.mode.link is not None and self.mode.node_multiplier is not None:
            return NodeLimits(self.mode.link, self.mode.node_multiplier, patch_cable=patch)
        return NodeLimits.from_tech(TechManager(
            edge_throughput=self.tiers["edge_throughput"], tech_tier=self.tiers["node_output"],
        ))
