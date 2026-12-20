from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from Core.Data import COAL, COAL_ASH, COAL_PLANT, FREE_ENERGY, OWN_POWER, POWER, SOLAR_ARRAY, SUPPLY_STORAGE
from Core.errors import require_whole
from Core.Logic.Layout import Layout
from Core.Logic.ProdEng import ProdEng
from Core.Logic.Tick import UNLIMITED, Network, Wire, Work, power, run_parcel


@dataclass(frozen=True)
class StepRun:
    item: str
    made: float
    needed: float
    uptime: float


@dataclass(frozen=True)
class FactoryRun:
    product: str
    target: float
    output: float
    first_output: int | None
    warm_up: float | None
    ticks: int
    raw: dict[str, float]
    power_used: float
    power_share: float
    steps: dict[str, StepRun]
    held_back_by: list[str]
    history: list[float] = field(repr=False)
    flows: dict[str, list[float]] = field(default_factory=dict, repr=False)

    @property
    def share(self) -> float:
        return self.output / self.target

    @property
    def raw_used(self) -> float:
        return sum(self.raw.values())

    @property
    def reached(self) -> bool:
        return self.share >= FactorySim.CLOSE_ENOUGH


# INFO: Runs the whole factory tick by tick until its output settles.
class FactorySim:
    CLOSE_ENOUGH = 0.995
    BUSY = 0.995
    SHORTEST = 1000
    LONGEST = 32000
    SAME = 0.002
    SAME_ON_TARGET = 0.02
    LOOK = 7
    A_LOT = 0.2
    AT_ESTIMATE = 0.005
    DRAINING = 0.02

    def __init__(self, layout: Layout, quirks: bool = True):
        self.layout = layout
        self.quirks = quirks
        self.multiplier = layout.switch.energy_multiplier
        engine = ProdEng({"switch": layout.switch})
        works: dict[int, tuple[Work, ...]] = {}
        self.works: dict[str, tuple[Work, ...]] = {}
        for name, option in layout.parcels.items():
            if id(option) not in works:
                works[id(option)] = engine.Works(option)
            self.works[name] = works[id(option)]

        self.free = FREE_ENERGY
        storage = {name: kinds[0].storage for name, kinds in self.works.items()}
        for name, buildings in layout.power.items():
            kind = layout.switch.parcels[layout.plan.power.parcel]
            if layout.plan.power.source == SOLAR_ARRAY.name:
                self.free += buildings * SOLAR_ARRAY.energy
                continue
            self.works[name] = (Work(
                COAL_ASH, buildings, tuple(COAL_PLANT.inputs.items()), tuple(COAL_PLANT.outputs.items()),
                kind.storage, makes_energy=COAL_PLANT.energy,
            ),)
            storage[name] = kind.storage
        if layout.plan.power.source == OWN_POWER:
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
        self.demand = self.coal_power = 0.0
        self.power_share = 1.0
        self.history: list[float] = []
        self.demands: list[float] = []
        self.shares: list[float] = []
        self._start_counting()

    def Tick(self) -> float:
        stocks, made_so_far = self.stocks, self.made
        coal_share, self.power_share = power(self.demand, self.coal_power, self.free)
        demand = coal_power = 0.0
        for name, kinds in self.works.items():
            for work, made in zip(kinds, run_parcel(kinds, stocks[name], self.power_share, coal_share, self.quirks)):
                demand += (made.wanted + work.beacon_energy) * self.multiplier
                coal_power += made.coal_power
                if name in self.layout.parcels:
                    made_so_far[work.item] += made.output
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
        if ticks is not None:
            ticks = require_whole("Ticks", ticks, minimum=2)
            self._advance(ticks // 2)
            self._start_counting()
            self._advance(ticks - ticks // 2)
            return self._result(ticks - ticks // 2)

        rate, estimate = self.layout.plan.rate, self.layout.plan.estimate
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
            if last or (before > 0 and abs(now - before) <= same * rate) or self._at_estimate(window, estimate):
                return self._result(window)
            before = now
            length *= 2

    def _advance(self, ticks: int) -> None:
        for _ in range(ticks):
            self.Tick()

    def _held(self) -> defaultdict[str, float]:
        held: defaultdict[str, float] = defaultdict(float)
        for name in self.works:
            for item, amount in self.stocks[name].items():
                held[item] += amount
        return held

    def _start_counting(self) -> None:
        self.held = self._held()
        self.made: defaultdict[str, float] = defaultdict(float)
        self.raw: dict[str, float] = dict.fromkeys(self.layout.supply, 0.0)
        for network in self.networks.values():
            network.carried = [0.0] * len(network.wires)
        self.looks = 0
        self.waits: dict[str, defaultdict[str, float]] = {item: defaultdict(float) for item in self.layout.plan.steps}

    def _look(self) -> None:
        self.looks += 1
        for name in self.layout.parcels:
            stock = self.stocks[name]
            for work in self.works[name]:
                if work.inputs:
                    crafts, item = min((stock.get(item, 0.0) / qty, item) for item, qty in work.inputs)
                    if crafts < work.count:
                        self.waits[work.item][item] += 1 - math.floor(crafts) / work.count

    # EFFICIENCY_TUNING: Stops once the whole window and both its halves make what the math says, without living off its stock.
    def _at_estimate(self, window: int, estimate: float) -> bool:
        end = len(self.history)
        held = self._held()
        if any(held.get(item, 0.0) < amount * (1 - self.DRAINING) - 1 for item, amount in self.held.items()):
            return False
        return all(
            abs(self._between(start, stop) - estimate) <= estimate * self.AT_ESTIMATE
            for start, stop in [(end - window, end), (end - window, end - window // 2), (end - window // 2, end)]
        )

    def _average(self, window: int) -> float:
        return self._between(len(self.history) - window, len(self.history))

    def _between(self, start: int, end: int) -> float:
        history = self.history
        starts = [tick for tick in range(max(start, 1), end) if history[tick] > 0 and history[tick - 1] <= 0]
        if len(starts) > 2:
            return sum(history[starts[0]:starts[-1]]) / (starts[-1] - starts[0])
        return sum(history[start:end]) / (end - start)

    def _result(self, window: int) -> FactoryRun:
        plan = self.layout.plan
        output = self._average(window)
        made = {item: amount / window for item, amount in self.made.items()}
        steps = {
            item: StepRun(item, made.get(item, 0.0), step.needed, made.get(item, 0.0) / step.output)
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
            flows={item: [amount / window for amount in network.carried] for item, network in self.networks.items()},
        )

    # INFO: Follows what the product waits for, down to what runs short.
    def _bottlenecks(self, steps: dict[str, StepRun], raw: dict[str, float], power_share: float) -> list[str]:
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
                    found.append(item)
        return list(dict.fromkeys(found))

    def _waiting(self, step: StepRun) -> bool:
        lost = sum(self.waits[step.item].values()) / (self.looks * self.layout.plan.steps[step.item].parcels)
        return lost >= (1 - step.uptime) / 2
