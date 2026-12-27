from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from operator import mul


EPS = 1e-9
UNLIMITED = (2 ** 53 - 1) / 32


@dataclass(frozen=True)
class Work:
    item: str
    count: int
    inputs: tuple[tuple[str, float], ...]
    outputs: tuple[tuple[str, float], ...]
    storage: float
    energy: float = 0.0
    makes_energy: float = 0.0
    production: float = 1.0
    speed: float = 1.0
    beacon_energy: float = 0.0

    # CALC_MATH: What the makers take per tick at full speed.
    @cached_property
    def takes(self) -> dict[str, float]:
        return {item: self.count * qty * self.speed for item, qty in self.inputs}

    # CALC_MATH: What the makers give per tick at full speed, byproducts included.
    @cached_property
    def gives(self) -> dict[str, float]:
        return {item: self.count * value * self.production for item, value in self.outputs}


@dataclass(slots=True)
class Made:
    output: float = 0.0
    wanted: float = 0.0
    coal_power: float = 0.0
    taken: float = 0.0
    on_the_side: tuple[tuple[str, float], ...] = ()
    overdrawn: bool = False


# CALC_MATH: How hard the coal plants work and how fast the factory runs on that power.
def power(demand: float, coal_power: float, free: float) -> tuple[float, float]:
    if demand >= coal_power + free:
        coal_share = 1.0
    elif coal_power <= 0:
        coal_share = 0.0
    else:
        coal_share = max((demand - free) / coal_power, 0.0)
    supplied = coal_power * coal_share + free
    return coal_share, min(supplied / demand, 1.0) if demand >= supplied and demand > 0 else 1.0


# SPECIAL_CASE: One parcel's output for a tick, including the game's bugs when quirks is on.
def make(
    work: Work, stock: dict[str, float], power_share: float, coal_share: float, quirks: bool = True
) -> Made:
    running = work.count
    for name, qty in work.inputs:
        running = min(running, math.floor(stock.get(name, 0.0) / qty))

    if work.makes_energy:
        return _burn(work, stock, running, coal_share)

    made = Made()
    share = power_share if work.energy > 0 else 1.0
    if not work.inputs:
        for name, value in work.outputs:
            before = stock.get(name, 0.0)
            full = value * work.count * work.production
            output = min(before + full * share, work.storage) - before
            wanted = (min(before + full, work.storage) - before) * work.speed / full
            stock[name] = math.floor(min(before + full * share, work.storage) * 1e3) / 1e3
            made.output = output
            made.wanted += work.energy * work.count * wanted
        return made
    if running <= 0:
        return made

    used = asked = 0.0
    for place, (name, value) in enumerate(work.outputs):
        before = stock.get(name, 0.0)
        full = value * running * work.production
        after = min(before + full * share, work.storage)
        stock[name] = after
        if place == 0:
            made.output = after - before
        else:
            made.on_the_side += ((name, after - before),)
        if place == 0 or quirks:
            used = min(max((after - before) * work.speed / full, 0.0), work.speed)
            asked = min(max((min(before + full, work.storage) - before) * work.speed / full, 0.0), work.speed)
    made.taken = running * used * share if quirks else running * used
    for name, qty in work.inputs:
        left = stock[name] - qty * made.taken
        stock[name] = left
        if left < 0:
            made.overdrawn = True
    made.wanted = work.energy * running * asked
    return made


# SPECIAL_CASE: A parcel runs each kind of building in the order it was built, all on the parcel's one stock.
def run_parcel(
    works: Sequence[Work], stock: dict[str, float], power_share: float, coal_share: float, quirks: bool = True
) -> list[Made]:
    return [make(work, stock, power_share, coal_share, quirks) for work in works]


def _burn(work: Work, stock: dict[str, float], running: int, coal_share: float) -> Made:
    made = Made()
    filled = 1.0
    for name, qty in work.inputs:
        have, need = stock.get(name, 0.0), qty * work.count
        if running > 0 and have < need:
            filled = min(filled, have / need)
    if running > 0:
        made.coal_power = work.makes_energy * work.count * filled
        for name, value in work.outputs:
            before = stock.get(name, 0.0)
            stock[name] = min(before + value * running * work.production * coal_share, work.storage)
            made.output = stock[name] - before
    for name, qty in work.inputs:
        burned = qty * work.count * filled * coal_share
        if stock.get(name, 0.0) >= burned:
            stock[name] = stock.get(name, 0.0) - burned
            made.taken = work.count * filled * coal_share
    return made


# CALC_MATH: Splits items evenly over the links, never more than a link asks for; counts says how many equal links each want stands for.
def share(total: float, wants: Sequence[float], counts: Sequence[int] | None = None) -> list[float]:
    given = [0.0] * len(wants)
    if len(wants) == 1:
        if wants[0] > EPS and total > EPS:
            given[0] = min(total / counts[0] if counts else total, wants[0])
        return given
    if (sum(map(mul, wants, counts)) if counts else sum(wants)) <= total:
        return [want if want > EPS else 0.0 for want in wants]
    active = [i for i, want in enumerate(wants) if want > EPS]
    left = max(total, 0.0)
    while active and left > EPS:
        even = left / (sum([counts[i] for i in active]) if counts else len(active))
        limit = even + EPS
        small = [i for i in active if wants[i] <= limit]
        if not small:
            for i in active:
                given[i] = even
            break
        for i in small:
            given[i] = wants[i]
            left -= wants[i] * counts[i] if counts else wants[i]
        active = [i for i in active if wants[i] > limit]
    return given


@dataclass(frozen=True)
class Wire:
    source: str
    target: str
    item: str
    limit: float
    out_of: int = 1
    into: int = 1


# INFO: Moves one kind of item over all of its links every tick, or repeats the last move when no stock it reads has changed.
class Network:
    def __init__(self, item: str, wires: Iterable[Wire], storage: Mapping[str, float]):
        self.item = item
        self.wires = list(wires)
        self.storage = storage
        self.into: dict[str, list[int]] = {}
        self.out_of: dict[str, list[int]] = {}
        for i, wire in enumerate(self.wires):
            self.out_of.setdefault(wire.source, []).append(i)
            self.into.setdefault(wire.target, []).append(i)
        # INFO: How many equal links each wire stands for at its source and at its target.
        self.leaving = [wire.out_of for wire in self.wires]
        self.coming = [wire.into for wire in self.wires]

        self.reach = [(wire.limit, wire.source if wire.source in storage else None) for wire in self.wires]
        self.takers = [(name, storage[name], links, self._equal(links, self.coming)) for name, links in self.into.items() if name in storage]
        self.givers = [(name, links, self._equal(links, self.leaving)) for name, links in self.out_of.items() if name in storage]
        self.nodes = [
            (name, into, onward, self._equal(into, self.coming), self._equal(onward, self.leaving))
            for name in self._node_order() for into, onward in [(self.into.get(name, []), self.out_of.get(name, []))]
        ]
        self.carried = [0.0] * len(self.wires)
        self.ends = [name for name, *_ in self.givers] + [name for name, *_ in self.takers]
        self.before: list[float] = []
        self.moved: list[float] = []
        self.left: list[tuple[str, float]] = []

    # EFFICIENCY_TUNING: Links that each stand for just one link don't need counting.
    @staticmethod
    def _equal(links: list[int], counts: list[int]) -> list[int] | None:
        found = [counts[i] for i in links]
        return found if any(count > 1 for count in found) else None

    def _node_order(self) -> list[str]:
        feeds: dict[str, list[str]] = {}
        waiting: dict[str, int] = {}
        for wire in self.wires:
            for name in (wire.source, wire.target):
                if name not in self.storage:
                    waiting.setdefault(name, 0)
            if wire.source not in self.storage and wire.target not in self.storage:
                feeds.setdefault(wire.source, []).append(wire.target)
                waiting[wire.target] += 1
        order = [name for name, count in waiting.items() if count == 0]
        for name in order:
            for target in feeds.get(name, ()):
                waiting[target] -= 1
                if waiting[target] == 0:
                    order.append(target)
        if len(order) < len(waiting):
            raise ValueError(f"The {self.item} nodes are linked in a circle.")
        return order

    def move(self, stocks: Mapping[str, dict[str, float]]) -> list[float]:
        item, reach = self.item, self.reach
        now = [stocks[name].get(item, 0.0) for name in self.ends]
        if now == self.before:
            for name, amount in self.left:
                stocks[name][item] = amount
            self.carried = [total + amount for total, amount in zip(self.carried, self.moved)]
            return self.moved
        self.before, self.left = now, []
        held = dict(zip(self.ends, now[:len(self.givers)]))
        booked = [0.0] * len(reach)
        moved = [0.0] * len(reach)

        for name, storage, links, counts in self.takers:
            room = storage - stocks[name].get(item, 0.0)
            if room > EPS:
                self._book(room, links, held, booked, counts)
        for _, links, onward, counts, _ in reversed(self.nodes):
            total = 0.0
            for i in onward:
                total += booked[i] * self.leaving[i]
            if total > EPS and links:
                self._book(total, links, held, booked, counts)

        arrived: dict[str, float] = {}
        for name, links, counts in self.givers:
            if held[name] > EPS:
                sent = self._send(held[name], links, booked, moved, arrived, counts)
                if sent > 0:
                    self._leave(stocks, name, max(0.0, held[name] - sent))
        for name, _, onward, _, counts in self.nodes:
            if arrived.get(name, 0.0) > EPS:
                self._send(arrived[name], onward, booked, moved, arrived, counts)

        for name, storage, *_ in self.takers:
            if name in arrived:
                self._leave(stocks, name, min(stocks[name].get(item, 0.0) + arrived[name], storage))
        self.moved = moved
        return moved

    def _leave(self, stocks: Mapping[str, dict[str, float]], name: str, amount: float) -> None:
        stocks[name][self.item] = amount
        self.left.append((name, amount))

    def _book(
        self, total: float, links: list[int], held: dict[str, float], booked: list[float], counts: list[int] | None
    ) -> None:
        wants = []
        for i in links:
            limit, source = self.reach[i]
            wants.append(limit if source is None else min(limit, held[source]))
        for i, amount in zip(links, share(total, wants, counts)):
            booked[i] = amount if amount > EPS else 0.0

    def _send(
        self, total: float, links: list[int], booked: list[float], moved: list[float], arrived: dict[str, float],
        counts: list[int] | None,
    ) -> float:
        sent = 0.0
        for i, amount in zip(links, share(total, [booked[i] for i in links], counts)):
            if amount > EPS:
                moved[i] = amount
                self.carried[i] += amount
                target = self.wires[i].target
                arrived[target] = arrived.get(target, 0.0) + amount * self.coming[i]
                sent += amount * self.leaving[i]
        return sent
