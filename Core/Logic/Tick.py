from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

# INFO: What the game does in one tick, in this order:
#   1. power     how much of the demand it can cover, from last tick's totals
#   2. make      every parcel makes what it has the inputs for
#   3. supply    Sources and hubs add their raw materials
#   4. Network   every kind of item moves over its links, straight through the nodes
# Something made this tick arrives this tick, and can be used in the next one.

EPS = 1e-9
UNLIMITED = (2 ** 53 - 1) / 32  # what the game uses for a link without a limit


@dataclass(frozen=True)
class Work:
    """The buildings in one parcel, ready for the tick."""
    item: str
    count: int
    inputs: tuple[tuple[str, float], ...]   # for one building
    outputs: tuple[tuple[str, float], ...]  # from one building. Byproducts come last.
    storage: float
    energy: float = 0.0         # one building uses
    makes_energy: float = 0.0   # one coal plant makes
    production: float = 1.0     # 1 + beacon bonus
    speed: float = 1.0          # 1 + speed beacon bonus, for what it uses
    beacon_energy: float = 0.0  # all beacons in the parcel, they always use it


@dataclass
class Made:
    """What one parcel did in one tick."""
    output: float = 0.0       # of the main item
    wanted: float = 0.0       # power its makers ask for next tick, on top of the beacons
    coal_power: float = 0.0   # power its coal plants can make next tick
    used: float = 0.0         # crafts' worth of inputs it took


def power(demand: float, coal_power: float, free: float) -> tuple[float, float]:
    """(share the coal plants run at, share of full speed for everything that uses power)."""
    if demand >= coal_power + free:
        coal_share = 1.0
    elif coal_power <= 0:
        coal_share = 0.0
    else:
        coal_share = max((demand - free) / coal_power, 0.0)
    supplied = coal_power * coal_share + free
    return coal_share, min(supplied / demand, 1.0) if demand >= supplied and demand > 0 else 1.0


def make(
    work: Work, stock: dict[str, float], power_share: float, coal_share: float, quirks: bool = True
) -> Made:
    """One parcel's production. Changes `stock`.

    QUIRKS: things 0.9 does that look like mistakes. With `quirks` off they behave
    the way you'd expect:
      - low power cuts the inputs twice, but the output once
      - when a byproduct is full, the building makes its main item for free
    """
    running = work.count
    for name, qty in work.inputs:
        running = min(running, math.floor(stock.get(name, 0.0) / qty))

    if work.makes_energy:
        return _burn(work, stock, running, coal_share)

    made = Made()
    share = power_share if work.energy > 0 else 1.0
    if not work.inputs:
        # Nothing goes in (bioreactor), so the only limit is room for the output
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
        if place == 0 or quirks:  # the game lets the last output decide
            used = min(max((after - before) * work.speed / full, 0.0), work.speed)
            asked = min(max((min(before + full, work.storage) - before) * work.speed / full, 0.0), work.speed)
    for name, qty in work.inputs:
        stock[name] -= qty * running * used * share if quirks else qty * running * used
    made.used = running * used
    made.wanted = work.energy * running * asked
    return made


def _burn(work: Work, stock: dict[str, float], running: int, coal_share: float) -> Made:
    """Coal plants. They only burn what the factory asks for, full ash or not."""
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
            made.used = work.count * filled * coal_share
    return made


def share(total: float, wants: Sequence[float]) -> list[float]:
    """Split `total` evenly, but never give more than is wanted. The rest goes to the others."""
    given = [0.0] * len(wants)
    if len(wants) == 1:
        if wants[0] > EPS and total > EPS:
            given[0] = min(total, wants[0])
        return given
    active = [i for i, want in enumerate(wants) if want > EPS]
    left = max(total, 0.0)
    while active and left > EPS:
        even = left / len(active)
        limit = even + EPS
        small = [i for i in active if wants[i] <= limit]
        if not small:
            for i in active:
                given[i] = even
            break
        for i in small:
            given[i] = wants[i]
            left -= wants[i]
        active = [i for i in active if wants[i] > limit]
    return given


@dataclass(frozen=True)
class Wire:
    """One link in a built factory. `limit` is what it carries per tick."""
    source: str
    target: str
    item: str
    limit: float


class Network:
    """Everything that carries one kind of item. Parcels hold items, nodes only pass them on."""

    def __init__(self, item: str, wires: Iterable[Wire], storage: Mapping[str, float]):
        """`storage` has every parcel that holds items. Names that aren't in it are nodes."""
        self.item = item
        self.wires = list(wires)
        self.storage = storage
        self.into: dict[str, list[int]] = {}
        self.out_of: dict[str, list[int]] = {}
        for i, wire in enumerate(self.wires):
            self.out_of.setdefault(wire.source, []).append(i)
            self.into.setdefault(wire.target, []).append(i)

        # Per link: how much fits, and the parcel it takes from (None for a node)
        self.reach = [(wire.limit, wire.source if wire.source in storage else None) for wire in self.wires]
        self.takers = [(name, storage[name], links) for name, links in self.into.items() if name in storage]
        self.givers = [(name, links) for name, links in self.out_of.items() if name in storage]
        self.nodes = [(name, self.into.get(name, []), self.out_of.get(name, [])) for name in self._node_order()]

    def _node_order(self) -> list[str]:
        """Nodes, each one after the nodes that feed it."""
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
        """One tick of moving items. Changes `stocks`, returns what every link carried."""
        item, reach = self.item, self.reach
        held = {name: stocks[name].get(item, 0.0) for name, _ in self.givers}
        booked = [0.0] * len(reach)
        moved = [0.0] * len(reach)

        # 1. Every parcel with room books it, spread over its links
        for name, storage, links in self.takers:
            room = storage - stocks[name].get(item, 0.0)
            if room > EPS:
                self._book(room, links, held, booked)
        # 2. Nodes pass the bookings on to whatever feeds them
        for _, links, onward in reversed(self.nodes):
            total = 0.0
            for i in onward:
                total += booked[i]
            if total > EPS and links:
                self._book(total, links, held, booked)

        # 3. Every parcel with items splits them over its bookings
        arrived: dict[str, float] = {}
        for name, links in self.givers:
            if held[name] > EPS:
                sent = self._send(held[name], links, booked, moved, arrived)
                if sent > 0:
                    stocks[name][item] = max(0.0, held[name] - sent)
        # 4. Nodes pass on what came in
        for name, _, onward in self.nodes:
            if arrived.get(name, 0.0) > EPS:
                self._send(arrived[name], onward, booked, moved, arrived)

        for name, _, _ in self.takers:
            if name in arrived:
                stocks[name][item] = stocks[name].get(item, 0.0) + arrived[name]
        return moved

    def _book(self, total: float, links: list[int], held: dict[str, float], booked: list[float]) -> None:
        wants = []
        for i in links:
            limit, source = self.reach[i]
            wants.append(limit if source is None else min(limit, held[source]))
        for i, amount in zip(links, share(total, wants)):
            booked[i] = amount if amount > EPS else 0.0

    def _send(
        self, total: float, links: list[int], booked: list[float], moved: list[float], arrived: dict[str, float]
    ) -> float:
        sent = 0.0
        for i, amount in zip(links, share(total, [booked[i] for i in links])):
            if amount > EPS:
                moved[i] = amount
                target = self.wires[i].target
                arrived[target] = arrived.get(target, 0.0) + amount
                sent += amount
        return sent
