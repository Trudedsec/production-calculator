from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence

from Core.errors import require_whole
from Core.Logic.Tick import Made, Network, Wire, Work, power, run_parcel


# CALC_MATH: The input a parcel is shortest of and the share of its makers waiting for it, or None when all can run.
def waiting_on(work: Work, stock: Mapping[str, float]) -> tuple[str, float] | None:
    if not work.inputs:
        return None
    crafts, item = min((stock.get(item, 0.0) / qty, item) for item, qty in work.inputs)
    return (item, 1 - math.floor(crafts) / work.count) if crafts < work.count else None


# INFO: Runs parcels and links tick by tick in the game's order; each simulator adds what comes in, what it counts and when it stops.
class Engine[Result]:
    LOOK = 7
    SHORTEST = 1000
    LONGEST = 32000

    def __init__(
        self, works: Mapping[str, Sequence[Work]], storage: Mapping[str, float], wires: Mapping[str, Iterable[Wire]],
        multiplier: float, quirks: bool = True, beacon_energy: float = 0.0, sizes: Mapping[str, int] | None = None,
    ):
        self.works, self.storage, self.multiplier, self.quirks = works, storage, multiplier, quirks
        self.beacon_energy = beacon_energy
        self.sizes = sizes or dict.fromkeys(works, 1)
        self.stocks: dict[str, dict[str, float]] = {name: {} for name in storage}
        self.networks = {item: Network(item, links, storage) for item, links in wires.items()}
        self.tick = 0
        self.demand = self.coal_power = 0.0
        self.power_share = 1.0
        self._start_counting()

    def Tick(self) -> float:
        stocks = self.stocks
        coal_share, self.power_share = self._power()
        demand, coal_power = self.beacon_energy * self.multiplier, 0.0
        overdrawn = set()
        for name, works in self.works.items():
            size = self.sizes[name]
            for place, (work, made) in enumerate(
                zip(works, run_parcel(works, stocks[name], self.power_share, coal_share, self.quirks))
            ):
                demand += (made.wanted + work.beacon_energy) * self.multiplier * size
                coal_power += made.coal_power * size
                if made.overdrawn:
                    overdrawn.add(name)
                self._count(name, place, work, made)
        self.demand, self.coal_power = demand, coal_power

        self._bring_in()
        for network in self.networks.values():
            network.move(stocks)
        out = self._take_out()
        # SPECIAL_CASE: Speed beacons can take more than there is; the game sets that stock back to 0 after items move.
        for name in overdrawn:
            for item, amount in stocks[name].items():
                if amount < 0:
                    stocks[name][item] = 0.0

        self.tick += 1
        self._after_tick(out)
        if self.tick % self.LOOK == 0:
            self.looks += 1
            for name, works in self.works.items():
                for place, work in enumerate(works):
                    self._look(name, place, work, stocks[name], waiting_on(work, stocks[name]))
        return out

    # INFO: Runs a fixed number of ticks and counts the second half, or doubles the length until it settles.
    def Run(self, ticks: int | None = None) -> Result:
        if ticks is not None:
            ticks = require_whole("Ticks", ticks, minimum=2)
            self._advance(ticks // 2)
            return self._result(self._window(ticks - ticks // 2))

        length = self.SHORTEST
        while True:
            last = length >= self.LONGEST
            window = length // 4 if last else length // 2
            self._advance(length - window - self.tick)
            self._window(window)
            if self._settled(window) or last:
                return self._result(window)
            length *= 2

    def _window(self, ticks: int) -> int:
        self._start_counting()
        self._advance(ticks)
        return ticks

    def _advance(self, ticks: int) -> None:
        for _ in range(ticks):
            self.Tick()

    def _start_counting(self) -> None:
        self.held = {name: dict(self.stocks[name]) for name in self.works}
        self.looks = 0
        for network in self.networks.values():
            network.carried = [0.0] * len(network.wires)

    def _power(self) -> tuple[float, float]:
        return power(self.demand, self.coal_power, self._free_power())

    def _free_power(self) -> float:
        raise NotImplementedError

    def _count(self, name: str, place: int, work: Work, made: Made) -> None:
        raise NotImplementedError

    def _bring_in(self) -> None:
        raise NotImplementedError

    def _take_out(self) -> float:
        raise NotImplementedError

    def _after_tick(self, out: float) -> None:
        raise NotImplementedError

    def _look(self, name: str, place: int, work: Work, stock: Mapping[str, float], waits: tuple[str, float] | None) -> None:
        raise NotImplementedError

    def _settled(self, window: int) -> bool:
        raise NotImplementedError

    def _result(self, window: int) -> Result:
        raise NotImplementedError
