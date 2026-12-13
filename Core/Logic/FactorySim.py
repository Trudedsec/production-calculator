from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from Core.Data.power import COAL_PLANT, FREE_ENERGY, SOLAR_ARRAY
from Core.Data.supply import SUPPLY_STORAGE
from Core.errors import require_whole
from Core.Logic.Layout import Layout
from Core.Logic.Optimizer import COAL, COAL_ASH, POWER
from Core.Logic.ProdEng import ProdEng
from Core.Logic.Tick import UNLIMITED, Network, Wire, Work, make, power


@dataclass(frozen=True)
class StepRun:
    """What all parcels of one item did together, per tick once the factory settled."""
    item: str
    made: float
    needed: float   # what the plan asked of them
    uptime: float   # share of what the parcels could make, 0 to 1


@dataclass(frozen=True)
class FactoryRun:
    """What a simulated factory did. Rates are the average per tick once it settled."""
    product: str
    target: float
    output: float
    first_output: int | None    # tick the first one left the factory, None if none did
    warm_up: float | None       # ticks of output you miss at the start
    ticks: int
    raw: dict[str, float]
    power_used: float
    power_share: float          # on average, 1 is full speed
    steps: dict[str, StepRun]
    held_back_by: list[str]     # what to add more of, empty when it reaches the target
    history: list[float] = field(repr=False)  # what left the factory in every tick

    @property
    def share(self) -> float:
        """Output next to what the plan promised. 1 is right on target."""
        return self.output / self.target

    @property
    def reached(self) -> bool:
        return self.share >= FactorySim.CLOSE_ENOUGH


class FactorySim:
    """Runs a whole layout tick by tick, starting empty. The rules are in Tick.py.

    quirks: copy what looks like mistakes in the game as well (see Tick.make).
            On by default, because that is what the game does today.
    """
    CLOSE_ENOUGH = 0.995
    BUSY = 0.995          # parcels that work this much of the time can't make more
    SHORTEST = 1000       # ticks before it looks at the result
    LONGEST = 32000       # only a factory that takes thousands of ticks to fill up gets this far
    SAME = 0.002          # two results this close are the same. On target they can be further apart.
    SAME_ON_TARGET = 0.02
    LOOK = 7              # ticks between looks at what the parcels wait for
    A_LOT = 0.2           # share of the waiting that makes an input worth looking into

    def __init__(self, layout: Layout, quirks: bool = True):
        self.layout = layout
        self.quirks = quirks
        self.multiplier = layout.switch.energy_multiplier
        engine = ProdEng({"switch": layout.switch})
        works: dict[int, Work] = {}
        self.works: dict[str, Work] = {}
        for name, option in layout.parcels.items():
            if id(option) not in works:
                works[id(option)] = engine.Work(option)
            self.works[name] = works[id(option)]

        self.free = FREE_ENERGY
        storage = {name: work.storage for name, work in self.works.items()}
        for name, buildings in layout.power.items():
            kind = layout.switch.parcels[layout.plan.power.parcel]
            if layout.plan.power.source == SOLAR_ARRAY.name:
                self.free += buildings * SOLAR_ARRAY.energy
                continue
            self.works[name] = Work(
                COAL_ASH, buildings, tuple(COAL_PLANT.inputs.items()), tuple(COAL_PLANT.outputs.items()),
                kind.storage, makes_energy=COAL_PLANT.energy,
            )
            storage[name] = kind.storage
        if layout.plan.power.source == "own":
            self.free = UNLIMITED
        storage[layout.exit] = UNLIMITED
        for name, source in layout.supply.items():
            storage[name] = max(SUPPLY_STORAGE * source.count, source.rate)

        self.storage = storage
        self.stocks: dict[str, dict[str, float]] = {name: {} for name in storage}
        wires: defaultdict[str, list[Wire]] = defaultdict(list)
        for wire in layout.wires:
            wires[wire.item].append(wire)
        self.networks = {item: Network(item, links, storage) for item, links in wires.items()}

        self.tick = 0
        self.demand = self.coal_power = 0.0  # what the parcels asked for and could make last tick
        self.power_share = 1.0
        self.history: list[float] = []
        self.demands: list[float] = []
        self.shares: list[float] = []
        self._start_counting()

    def Tick(self) -> float:
        """One tick. Returns what left the factory."""
        stocks, made_so_far = self.stocks, self.made
        coal_share, self.power_share = power(self.demand, self.coal_power, self.free)
        demand = coal_power = 0.0
        for name, work in self.works.items():
            made = make(work, stocks[name], self.power_share, coal_share, self.quirks)
            demand += made.wanted * self.multiplier
            demand += work.beacon_energy * self.multiplier
            coal_power += made.coal_power
            made_so_far[name] += made.output
        self.demand, self.coal_power = demand, coal_power

        for name, option in self.layout.supply.items():
            stock = stocks[name]
            have = stock.get(option.item, 0.0)
            added = max(0.0, min(option.rate, self.storage[name] - have))
            stock[option.item] = have + added
            self.raw[name] += added

        for network in self.networks.values():
            network.move(stocks)

        out = stocks[self.layout.exit].pop(self.layout.plan.product, 0.0)
        for name in self.works:
            stock, limit = stocks[name], self.storage[name]
            for item, amount in stock.items():
                if amount < 0:
                    stock[item] = 0.0
                elif amount > limit:
                    stock[item] = limit

        self.tick += 1
        self.history.append(out)
        self.demands.append(self.demand)
        self.shares.append(self.power_share)
        if self.tick % self.LOOK == 0:
            self._look()
        return out

    def Run(self, ticks: int | None = None) -> FactoryRun:
        """Run until the output settles, or for exactly this many ticks. Only the last part counts."""
        if ticks is not None:
            ticks = require_whole("Ticks", ticks, minimum=2)
            self._advance(ticks // 2)
            self._start_counting()
            self._advance(ticks - ticks // 2)
            return self._result(ticks - ticks // 2)

        rate = self.layout.plan.rate
        before = 0.0
        length = self.SHORTEST
        while True:
            last = length >= self.LONGEST
            window = length // 4 if last else length // 2
            self._advance(length - window - self.tick)
            self._start_counting()
            self._advance(window)
            now = self._average(window)
            same = self.SAME_ON_TARGET if min(now, before) >= rate * self.CLOSE_ENOUGH else self.SAME
            if last or (before > 0 and abs(now - before) <= same * rate):
                return self._result(window)
            before = now
            length *= 2

    def _advance(self, ticks: int) -> None:
        for _ in range(ticks):
            self.Tick()

    def _start_counting(self) -> None:
        self.made: dict[str, float] = dict.fromkeys(self.works, 0.0)  # by parcel
        self.raw: dict[str, float] = dict.fromkeys(self.layout.supply, 0.0)
        self.looks = 0
        # item -> the input it waits for -> how many of its parcels stood still, over all looks
        self.waits: dict[str, defaultdict[str, float]] = {item: defaultdict(float) for item in self.layout.plan.steps}

    def _look(self) -> None:
        """Count the parcels that stand still, by the input they are waiting for."""
        self.looks += 1
        for name in self.layout.parcels:
            work, stock = self.works[name], self.stocks[name]
            if work.inputs:
                crafts, item = min((stock.get(item, 0.0) / qty, item) for item, qty in work.inputs)
                if crafts < work.count:
                    self.waits[work.item][item] += 1 - math.floor(crafts) / work.count

    def _average(self, window: int) -> float:
        """Product per tick. When it comes in bursts, only whole ones count."""
        history = self.history
        start = len(history) - window
        starts = [tick for tick in range(max(start, 1), len(history)) if history[tick] > 0 and history[tick - 1] <= 0]
        if len(starts) > 2:
            return sum(history[starts[0]:starts[-1]]) / (starts[-1] - starts[0])
        return sum(history[start:]) / window

    def _result(self, window: int) -> FactoryRun:
        plan = self.layout.plan
        output = self._average(window)
        made: defaultdict[str, float] = defaultdict(float)
        for name, amount in self.made.items():
            if name in self.layout.parcels:
                made[self.works[name].item] += amount / window
        steps = {
            item: StepRun(item, made[item], step.needed, made[item] / step.output)
            for item, step in plan.steps.items()
        }
        raw = {self.layout.supply[name].item: amount / window for name, amount in self.raw.items()}
        power_share = sum(self.shares[-window:]) / window
        return FactoryRun(
            product=plan.product,
            target=plan.rate,
            output=output,
            first_output=next((tick for tick, amount in enumerate(self.history, 1) if amount > 0), None),
            warm_up=max(0.0, self.tick - sum(self.history) / output) if output > 0 else None,
            ticks=self.tick,
            raw=raw,
            power_used=sum(self.demands[-window:]) / window,
            power_share=power_share,
            steps=steps,
            held_back_by=[] if output >= plan.rate * self.CLOSE_ENOUGH else self._bottlenecks(steps, raw, power_share),
            history=self.history,
        )

    def _bottlenecks(self, steps: dict[str, StepRun], raw: dict[str, float], power_share: float) -> list[str]:
        """Follow what the product waits for, down to what can't give any more."""
        supply = self.layout.plan.supply
        empty = {item for item, used in raw.items() if used >= supply[item].rate * self.BUSY}
        if power_share < self.BUSY:
            return [COAL] if COAL in empty else [POWER]

        found: list[str] = []
        trail = [self.layout.plan.product]
        for item in trail:
            waits = self.waits[item]
            if steps[item].uptime >= self.BUSY or not waits:
                found.append(item)
                continue
            for name, lost in waits.items():
                if lost < self.A_LOT * sum(waits.values()):
                    continue
                if name in empty or (name not in supply and name not in steps):
                    found.append(name)
                elif name in steps and (steps[name].uptime >= self.BUSY or self._waiting(steps[name])):
                    if name not in trail:
                        trail.append(name)
                else:
                    found.append(item)  # there is enough of it, the links just don't bring it
        return list(dict.fromkeys(found))

    def _waiting(self, step: StepRun) -> bool:
        """Do these parcels stand still because something doesn't arrive? If not, their storage is full."""
        lost = sum(self.waits[step.item].values()) / (self.looks * self.layout.plan.steps[step.item].parcels)
        return lost >= (1 - step.uptime) / 2
