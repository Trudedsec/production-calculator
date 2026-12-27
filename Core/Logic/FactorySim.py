from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from Core.Data import COAL, FREE_ENERGY, OWN_POWER, POWER, SOLAR_ARRAY, SUPPLY_STORAGE
from Core.Logic.Alike import alike
from Core.Logic.Engine import Engine
from Core.Logic.Layout import Layout
from Core.Logic.ProdEng import ProdEng
from Core.Logic.Tick import UNLIMITED, Made, Wire, Work
from Core.Logic.Works import coal_work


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
class FactorySim(Engine[FactoryRun]):
    CLOSE_ENOUGH = 0.995
    BUSY = 0.995
    SAME = 0.002
    SAME_ON_TARGET = 0.02
    A_LOT = 0.2
    AT_ESTIMATE = 0.005
    DRAINING = 0.02

    def __init__(self, layout: Layout, quirks: bool = True):
        self.layout = layout
        engine = ProdEng({"switch": layout.switch})
        made: dict[int, tuple[Work, ...]] = {}
        works: dict[str, tuple[Work, ...]] = {}
        for name, option in layout.parcels.items():
            if id(option) not in made:
                made[id(option)] = engine.Works(option)
            works[name] = made[id(option)]

        self.free = FREE_ENERGY
        storage = {name: kinds[0].storage for name, kinds in works.items()}
        for name, buildings in layout.power.items():
            kind = layout.switch.parcels[layout.plan.power.parcel]
            if layout.plan.power.source == SOLAR_ARRAY.name:
                self.free += buildings * SOLAR_ARRAY.energy
                continue
            works[name] = (coal_work(buildings, kind.storage),)
            storage[name] = kind.storage
        if layout.plan.power.source == OWN_POWER:
            self.free = UNLIMITED
        storage[layout.exit] = UNLIMITED
        for name, source in layout.supply.items():
            storage[name] = max(SUPPLY_STORAGE * source.count, source.rate)

        same = alike({name: (works.get(name, name), room) for name, room in storage.items()}, layout.wires)
        works = {name: kinds for name, kinds in works.items() if name in same.sizes}
        wires = self._links(layout.wires, same.stands_in)
        self.history: list[float] = []
        self.demands: list[float] = []
        self.shares: list[float] = []
        self.before = 0.0
        super().__init__(
            works, {name: room for name, room in storage.items() if name in same.sizes}, wires,
            layout.switch.energy_multiplier, quirks, sizes=same.sizes,
        )
        self.stocks |= {name: self.stocks[same.stands_in[name]] for name in storage}

    # INFO: One wire for all the equal links between two kinds of places, and which of them each link of the factory is.
    def _links(self, links: Iterable[Wire], stands_in: Mapping[str, str]) -> dict[str, list[Wire]]:
        leaving: Counter[tuple] = Counter()
        coming: Counter[tuple] = Counter()
        kinds: defaultdict[str, dict[tuple, int]] = defaultdict(dict)
        self.one_of: defaultdict[str, list[int]] = defaultdict(list)
        for wire in links:
            kind = stands_in[wire.source], stands_in[wire.target], wire.item, wire.limit
            leaving[kind] += wire.source == kind[0]
            coming[kind] += wire.target == kind[1]
            self.one_of[wire.item].append(kinds[wire.item].setdefault(kind, len(kinds[wire.item])))
        return {
            item: [Wire(source, target, name, limit, leaving[kind], coming[kind]) for kind in found for source, target, name, limit in [kind]]
            for item, found in kinds.items()
        }

    def _free_power(self) -> float:
        return self.free

    def _count(self, name: str, place: int, work: Work, made: Made) -> None:
        if name in self.layout.parcels:
            self.made[work.item] += made.output * self.sizes[name]

    def _bring_in(self) -> None:
        for name, option in self.layout.supply.items():
            stock = self.stocks[name]
            have = stock.get(option.item, 0.0)
            added = max(0.0, min(option.rate, self.storage[name] - have))
            stock[option.item] = have + added
            self.raw[name] += added

    def _take_out(self) -> float:
        return self.stocks[self.layout.exit].pop(self.layout.plan.product, 0.0)

    def _after_tick(self, out: float) -> None:
        self.history.append(out)
        self.demands.append(self.demand)
        self.shares.append(self.power_share)

    def _start_counting(self) -> None:
        super()._start_counting()
        self.made: defaultdict[str, float] = defaultdict(float)
        self.raw: dict[str, float] = dict.fromkeys(self.layout.supply, 0.0)
        self.waits: dict[str, defaultdict[str, float]] = {item: defaultdict(float) for item in self.layout.plan.steps}

    def _look(self, name: str, place: int, work: Work, stock: Mapping[str, float], waits: tuple[str, float] | None) -> None:
        if waits and name in self.layout.parcels:
            item, lost = waits
            self.waits[work.item][item] += lost * self.sizes[name]

    # EFFICIENCY_TUNING: Stops once two windows make the same, with more slack when both reach the target.
    def _settled(self, window: int) -> bool:
        rate, now, before = self.layout.plan.rate, self._average(window), self.before
        self.before = now
        same = self.SAME_ON_TARGET if min(now, before) >= rate * self.CLOSE_ENOUGH else self.SAME
        return (before > 0 and abs(now - before) <= same * rate) or self._at_estimate(window, self.layout.plan.estimate)

    def _total(self, held: Mapping[str, Mapping[str, float]]) -> defaultdict[str, float]:
        total: defaultdict[str, float] = defaultdict(float)
        for name, stock in held.items():
            for item, amount in stock.items():
                total[item] += amount * self.sizes[name]
        return total

    # EFFICIENCY_TUNING: Stops once the window and both its halves hit the expected rate without drawing down stock.
    def _at_estimate(self, window: int, estimate: float) -> bool:
        end = len(self.history)
        held = self._total({name: self.stocks[name] for name in self.works})
        if any(held.get(item, 0.0) < amount * (1 - self.DRAINING) - 1 for item, amount in self._total(self.held).items()):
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
            flows={
                item: [self.networks[item].carried[kind] / window for kind in kinds] for item, kinds in self.one_of.items()
            },
        )

    # INFO: Traces what the product waits on, down to what's actually short.
    def _bottlenecks(self, steps: dict[str, StepRun], raw: dict[str, float], power_share: float) -> list[str]:
        supply = self.layout.plan.supply
        empty = {item for item, used in raw.items() if used >= supply[item].rate * self.BUSY}
        if power_share < self.BUSY:
            return [COAL] if COAL in empty else [POWER]

        found: list[str] = []
        trail = [self.layout.plan.product]
        seen = set(trail)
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
                    if name not in seen:
                        seen.add(name)
                        trail.append(name)
                else:
                    found.append(item)
        return list(dict.fromkeys(found))

    def _waiting(self, step: StepRun) -> bool:
        lost = sum(self.waits[step.item].values()) / (self.looks * self.layout.plan.steps[step.item].parcels)
        return lost >= (1 - step.uptime) / 2
