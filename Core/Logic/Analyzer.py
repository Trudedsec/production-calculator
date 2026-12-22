from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from copy import copy
from dataclasses import dataclass, replace

from Core.Data import (
    COAL_PLANT, EXTENDER, EXTENDER_SLOTS, SOLAR_ARRAY, BeaconInfo, game_buildings, item_names, source_rate,
)
from Core.errors import InvalidInput, require_number, require_whole
from Core.Logic.Engine import Engine
from Core.Logic.Nodes import HUB_INPUT, HUB_OUTPUT, NODE
from Core.Logic.Selector import Selector
from Core.Logic.Tick import EPS, UNLIMITED, Made, Wire, Work
from Core.Logic.Works import coal_work, recipe_work, whole_makers


@dataclass(frozen=True)
class PlannedParcel:
    id: str
    name: str
    kind: str
    slots: int
    links: int
    storage: float
    buildings: tuple[tuple[str, int], ...]
    split: str = "equal-share"
    x: float | None = None
    y: float | None = None

    @property
    def used_slots(self) -> int:
        return sum(count * (EXTENDER_SLOTS if building == EXTENDER else 1) for building, count in self.buildings)


def _place(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


@dataclass(frozen=True)
class PlannedLink:
    source: str
    target: str
    item: str
    lanes: int = 1

    def end(self, way: str) -> str:
        return self.target if way == "in" else self.source

    def other(self, way: str) -> str:
        return self.source if way == "in" else self.target

    def touches(self, parcel: str) -> bool:
        return parcel in (self.source, self.target)


# INFO: One parcel's links for one item, coming "in" or going "out".
def port_links(links: Iterable[PlannedLink], parcel: str, way: str, item: str) -> list[PlannedLink]:
    return [link for link in links if link.item == item and link.end(way) == parcel]


def linked(parcel: str, way: str, item: str, other: str, lanes: int = 1) -> PlannedLink:
    source, target = (other, parcel) if way == "in" else (parcel, other)
    return PlannedLink(source, target, item, lanes)


def with_lanes(links: Iterable[PlannedLink], port: list[PlannedLink], lanes: int) -> list[PlannedLink]:
    return [replace(link, lanes=lanes) if link in port else link for link in links]


def without(links: Iterable[PlannedLink], source: str, target: str, item: str) -> list[PlannedLink]:
    return [link for link in links if (link.source, link.target, link.item) != (source, target, item)]


@dataclass(frozen=True)
class OutsideEnd:
    name: str
    kind: str
    x: float | None = None
    y: float | None = None
    rate: float | None = None
    storage: float = 0.0


# INFO: The parcels and links from a Ctrl+C copy, with buildings in build order.
class FactoryPlan:
    def __init__(self, data: Mapping):
        if not isinstance(data, Mapping) or not isinstance(data.get("parcels"), list):
            raise InvalidInput("That isn't a copy from the game: it has no parcels.")
        if not data["parcels"]:
            raise InvalidInput("Nothing was copied. Select parcels in the game and press Ctrl+C, then paste in the Calculator panel.")
        self.mode = str(data.get("mode", "macro"))
        self.save = str(data.get("save", ""))
        self.parcels = {parcel.id: parcel for parcel in map(self._parcel, data["parcels"])}
        self.outside = {
            str(key): OutsideEnd(
                str(end.get("name", key)), str(end.get("type", "unknown")), _place(end.get("x")), _place(end.get("y")),
                source_rate(end.get("rung"), end.get("awake", True)) if "rung" in end else None,
                _place(end.get("storage")) or 0.0,
            )
            for key, end in (data.get("outside") or {}).items()
        }
        self._set_links([self._link(raw) for raw in data.get("links") or []])

    def _set_links(self, links: list[PlannedLink]) -> None:
        self.links = [link for link in links if link.source in self.parcels and link.target in self.parcels]
        self.links_out = [link for link in links if (link.source in self.parcels) != (link.target in self.parcels)]

    @property
    def every_link(self) -> list[PlannedLink]:
        return self.links + self.links_out

    @property
    def kinds(self) -> dict[str, str]:
        parcels = {name: parcel.kind for name, parcel in self.parcels.items()}
        return parcels | {name: end.kind for name, end in self.outside.items()}

    def Groups(self) -> list[list[str]]:
        joined: dict[str, set[str]] = {name: set() for name in self.parcels}
        for link in self.links:
            joined[link.source].add(link.target)
            joined[link.target].add(link.source)
        groups, seen = [], set()
        for start in self.parcels:
            if start in seen:
                continue
            group, waiting = [], [start]
            seen.add(start)
            while waiting:
                name = waiting.pop()
                group.append(name)
                for other in sorted(joined[name] - seen):
                    seen.add(other)
                    waiting.append(other)
            groups.append(sorted(group, key=lambda name: self.parcels[name].name))
        return sorted(groups, key=len, reverse=True)

    def Ports(self, parcel: str) -> tuple[dict[str, int], dict[str, int]]:
        into: dict[str, int] = {}
        out_of: dict[str, int] = {}
        for link in self.links:
            if link.target == parcel:
                into[link.item] = into.get(link.item, 0) + 1
            if link.source == parcel:
                out_of[link.item] = out_of.get(link.item, 0) + 1
        return into, out_of

    def Used(self, parcel: str) -> int:
        return sum(link.touches(parcel) for link in self.every_link)

    def With(self, links: list[PlannedLink]) -> FactoryPlan:
        changed = copy(self)
        changed._set_links(links)
        return changed

    # RESOURCE_LIMIT: The game takes one link per item between two parcels, so each extra link needs another node with that item.
    def MoreLinks(self, parcel: str, way: str, item: str, many: int) -> list[PlannedLink]:
        links = [link for link in self.every_link if link.item == item]
        port = port_links(links, parcel, way, item)
        near = {parcel} | {end for link in links if link.touches(parcel) for end in (link.source, link.target)}
        passing = {link.end(way) for link in links if link.end(way) in self.parcels}
        beyond = {link.other(way) for link in links if link.other(way) in self.outside}
        kinds, joins = self.kinds, (NODE, HUB_OUTPUT if way == "in" else HUB_INPUT)
        free = {name: self.parcels[name].links - self.Used(name) for name in passing | {parcel}}
        ends = [name for name in (passing | beyond) - near if kinds[name] in joins and free.get(name, 1) > 0]
        ends.sort(key=lambda name: (name in beyond, -free.get(name, 0), name))
        lanes = max((link.lanes for link in port), default=1)
        return [linked(parcel, way, item, end, lanes) for end in ends[:max(0, min(many, free[parcel]))]]

    def Outside(self, parcel: str) -> tuple[list[tuple[str, OutsideEnd]], list[tuple[str, OutsideEnd]]]:
        unknown = OutsideEnd("a parcel outside the copy", "unknown")
        into = [(link.item, self.outside.get(link.source, unknown)) for link in self.links_out if link.target == parcel]
        out_of = [(link.item, self.outside.get(link.target, unknown)) for link in self.links_out if link.source == parcel]
        return into, out_of

    @staticmethod
    def _parcel(raw: Mapping) -> PlannedParcel:
        if not isinstance(raw, Mapping) or not raw.get("id"):
            raise InvalidInput("A copied parcel has no id.")
        name = str(raw.get("name") or raw["id"])
        buildings = tuple(
            (str(building), require_whole(f"'{building}' in {name}", count, minimum=0))
            for building, count in raw.get("buildings") or [] if count
        )
        return PlannedParcel(
            id=str(raw["id"]), name=name, kind=str(raw.get("type", "production")),
            slots=require_whole(f"Slots of {name}", raw.get("slots", 0), minimum=0),
            links=require_whole(f"Links of {name}", raw.get("links", 0), minimum=0),
            storage=require_number(f"Storage of {name}", raw.get("storage", 0), minimum=0),
            buildings=buildings, split=str(raw.get("split") or "equal-share"),
            x=_place(raw.get("x")), y=_place(raw.get("y")),
        )

    @staticmethod
    def _link(raw: Mapping) -> PlannedLink:
        if not isinstance(raw, Mapping) or not raw.get("source") or not raw.get("target"):
            raise InvalidInput("A copied link has no ends.")
        item = str(raw.get("item", ""))
        return PlannedLink(str(raw["source"]), str(raw["target"]), item_names().get(item, item), int(raw.get("lanes") or 1))


@dataclass(frozen=True)
class KindRun:
    parcel: str
    building: str
    item: str
    count: int
    made: float
    full: float
    short: dict[str, float]
    blocked: float

    @property
    def uptime(self) -> float:
        return self.made / self.full if self.full else 0.0


@dataclass(frozen=True)
class LinkRun:
    link: PlannedLink
    carried: float
    limit: float

    @property
    def busy(self) -> float:
        return self.carried / self.limit if self.limit < UNLIMITED else 0.0


@dataclass
class ItemCheck:
    item: str
    made_full: float = 0.0
    used_full: float = 0.0
    made: float = 0.0
    used: float = 0.0
    taken_in: float = 0.0
    sent_out: float = 0.0
    in_limit: float = 0.0
    maker: str = ""
    each: float = 0.0

    # CALC_MATH: Makers missing (positive) or spare (negative) to feed everything inside that uses this item at full speed.
    @property
    def makers_off(self) -> float:
        if not self.each or not self.used_full or self.in_limit:
            return 0.0
        return (self.used_full - self.made_full) / self.each


@dataclass(frozen=True)
class LinkShort:
    parcel: str
    item: str
    way: str
    carry: float
    need: float
    links: int
    each: float
    others: tuple[str, ...] = ()

    @property
    def share(self) -> float:
        return self.carry / self.need

    @property
    def more(self) -> int:
        return math.ceil((self.need - self.carry) / self.each - 1e-9)


# CALC_MATH: An outside input against what its users need; 512 ore for 16 parcels needing 64 each runs them at half speed.
@dataclass(frozen=True)
class InputBudget:
    item: str
    supply: float | None
    need: float
    users: tuple[tuple[str, float], ...]
    each: float = 0.0

    @property
    def more(self) -> int:
        return 0 if self.supply is None or not self.each else whole_makers(self.supply - self.need, self.each)

    @property
    def share(self) -> float:
        return 1.0 if self.supply is None or self.need <= EPS else min(1.0, self.supply / self.need)


@dataclass(frozen=True)
class CopyRun:
    ticks: int
    kinds: list[KindRun]
    links: list[LinkRun]
    items: dict[str, ItemCheck]
    power_used: float
    power_made: float
    skipped: list[tuple[str, str]]
    power_share: float = 1.0

    def carried(self, parcel: str, way: str) -> float:
        return round(sum(run.carried for run in self.links if run.link.end(way) == parcel), 3)


# CALC_MATH: One kind's rate; when it mostly waits, it's counted from the start of its first batch to the start of its last.
@dataclass
class Pace:
    going: bool = False
    total: float = 0.0
    busy: int = 0
    batches: int = 0
    first: int = 0
    last: int = 0
    before_first: float = 0.0
    before_last: float = 0.0

    def Add(self, tick: int, output: float) -> None:
        if output > 0:
            if not self.going:
                self.batches += 1
                self.last, self.before_last = tick, self.total
                if self.batches == 1:
                    self.first, self.before_first = tick, self.total
            self.busy += 1
            self.total += output
        self.going = output > 0

    def waits(self, window: int) -> bool:
        return 0 < self.busy < window / 2

    def rate(self, window: int) -> float:
        if self.waits(window) and self.batches > 2:
            return (self.before_last - self.before_first) / (self.last - self.first)
        return self.total / window


# INFO: Runs a copy tick by tick as built; outside ends give their known rate and take everything sent to them.
class CopySim(Engine[CopyRun]):
    SAME = 0.002
    BATCHES = 3

    def __init__(
        self, plan: FactoryPlan, switch: Selector, quirks: bool = True, open_links: bool = False,
        supply: Mapping[str, float] | None = None, energy: float | None = None,
    ):
        self.plan, self.switch, self.open_links = plan, switch, open_links
        known = {name: end.rate for name, end in plan.outside.items() if end.rate is not None}
        self.supply = {name: float(rate) for name, rate in {**known, **(supply or {})}.items() if rate is not None}
        self.energy = energy
        self.solar = 0.0
        self.beacon_energy = 0.0
        self.skipped: list[tuple[str, str]] = []
        self.kinds: dict[str, list[tuple[str, Work]]] = {name: self._kinds(parcel) for name, parcel in plan.parcels.items()}
        works = {name: [work for _, work in kinds] for name, kinds in self.kinds.items() if kinds}

        kind_of = plan.kinds
        storage = {name: parcel.storage for name, parcel in plan.parcels.items() if parcel.kind != "node"}
        self.feeds: dict[str, set[str]] = defaultdict(set)
        self.ends: set[str] = set()
        for link in plan.links_out:
            end = link.target if link.source in plan.parcels else link.source
            storage[end] = UNLIMITED
            self.ends.add(end)
            if end == link.source:
                self.feeds[end].add(link.item)

        self.wires: dict[str, list[tuple[PlannedLink, Wire]]] = defaultdict(list)
        for link in plan.every_link:
            limit = self._limit(kind_of.get(link.source, "unknown"), kind_of.get(link.target, "unknown"), link.lanes)
            self.wires[link.item].append((link, Wire(link.source, link.target, link.item, limit)))
        self.made: dict[tuple[str, int], Pace] = {}
        self.before: dict[tuple[str, int], float] | None = None
        try:
            super().__init__(
                works, storage, {item: [wire for _, wire in pairs] for item, pairs in self.wires.items()},
                switch.energy_multiplier, quirks, self.beacon_energy,
            )
        except ValueError as error:
            raise InvalidInput(f"This copy can't be run: {error}") from error

    def _kinds(self, parcel: PlannedParcel) -> list[tuple[str, Work]]:
        speed = productivity = 0.0
        for building, count in parcel.buildings:
            beacon = BeaconInfo.from_building(building)
            if beacon:
                bonus = BeaconInfo.efficiency(*beacon) * count
                speed += bonus if beacon[0] == "Speed" else 0.0
                productivity += bonus if beacon[0] == "Productivity" else 0.0
                self.beacon_energy += BeaconInfo.energy(beacon[1]) * count
        names, items = game_buildings(), item_names()
        kinds = []
        for building, count in parcel.buildings:
            if building == EXTENDER or BeaconInfo.from_building(building):
                continue
            if building == SOLAR_ARRAY.building:
                self.solar += SOLAR_ARRAY.energy * count
                continue
            if building == COAL_PLANT.building:
                kinds.append((building, coal_work(count, parcel.storage)))
                continue
            _, makes = names.get(building, (building, ()))
            item = items.get(makes[0]) if makes else None
            recipe = self.switch.chain.production_chain.get(item) if item else None
            if item is None or recipe is None:
                self.skipped.append((parcel.id, building))
                continue
            kinds.append((building, recipe_work(
                item, recipe, count, parcel.storage, production=1 + speed + productivity, speed=1 + speed,
            )))
        return kinds

    # INFO: Fewest patch cable lanes the research allows that carry enough, and what one link carries with them.
    def Lanes(self, short: LinkShort) -> tuple[int, float] | None:
        cables = self.switch.mode.patch_cables
        for lanes in range(2, self.switch.lanes + 1):
            if short.each * cables[lanes - 1] * short.links >= short.need - EPS:
                return lanes, short.each * cables[lanes - 1]
        return None

    # RESOURCE_LIMIT: Link capacity comes from the two parcel types it joins, times the patch cable lanes.
    def _limit(self, source: str, target: str, lanes: int) -> float:
        if self.open_links:
            return UNLIMITED
        boost = self.switch.mode.patch_cables[lanes - 1] if 1 < lanes <= self.switch.lanes else 1
        return min(replace(self.switch.limits, patch_cable=boost).link_limit(source, target), UNLIMITED)

    def Port(self, parcel: str, way: str, item: str) -> list[tuple[PlannedLink, Wire]]:
        return [(link, wire) for link, wire in self.wires.get(item, ()) if link.end(way) == parcel]

    # RESOURCE_LIMIT: Finds links that carry less than their parcel uses or makes at full speed.
    def Shorts(self) -> list[LinkShort]:
        kinds = self.plan.kinds
        found = []
        for name, works in self.works.items():
            flow: defaultdict[str, float] = defaultdict(float)
            for work in works:
                for item, need in work.takes.items():
                    flow[item] -= need
                for item, full in work.gives.items():
                    flow[item] += full
            for item, amount in flow.items():
                way = "out" if amount > 0 else "in"
                port = self.Port(name, way, item)
                wires = [wire for _, wire in port]
                if abs(amount) <= EPS or any(wire.limit >= UNLIMITED for wire in wires):
                    continue
                carry = sum(wire.limit for wire in wires)
                ends = ("node", kinds[name]) if way == "in" else (kinds[name], "node")
                each = max((wire.limit for wire in wires), default=self._limit(*ends, 1))
                others = tuple(dict.fromkeys(link.other(way) for link, _ in port))
                if carry < abs(amount) - EPS:
                    found.append(LinkShort(name, item, way, carry, abs(amount), len(wires), each, others))
        return found

    # CALC_MATH: For each item from outside, how much comes in against what its users need at full speed.
    def Inputs(self) -> list[InputBudget]:
        budgets = []
        for item in sorted({item for items in self.feeds.values() for item in items}):
            ends = [end for end, items in self.feeds.items() if item in items]
            rates = [self.supply.get(end) for end in ends]
            users = []
            each = min((work.takes[item] / work.count for works in self.works.values() for work in works if work.takes.get(item)), default=0.0)
            for name, works in self.works.items():
                need = sum(work.takes.get(item, 0.0) for work in works)
                if need > EPS:
                    users.append((name, need))
            budgets.append(InputBudget(
                item, None if None in rates else sum(rates), sum(need for _, need in users), tuple(users), each,
            ))
        return budgets

    def _power(self) -> tuple[float, float]:
        return (1.0, 1.0) if self.energy is None else super()._power()

    def _free_power(self) -> float:
        return (self.energy or 0.0) + self.solar

    def _count(self, name: str, place: int, work: Work, made: Made) -> None:
        self.made[name, place].Add(self.tick, made.output)
        self.wanted += made.wanted
        self.coal_made += made.coal_power
        for item, qty in work.inputs:
            self.used[item] += qty * made.taken
        for item, amount in made.on_the_side:
            self.byproducts[item] += amount

    # RESOURCE_LIMIT: A Source adds its rate each tick and banks what isn't taken, up to its storage.
    def _bring_in(self) -> None:
        for end in self.ends:
            stock, bank = self.stocks[end], self.plan.outside[end].storage if end in self.plan.outside else 0.0
            for item in self.feeds[end]:
                rate, have = self.supply.get(end, UNLIMITED), stock.get(item, 0.0)
                stock[item] = have + min(rate, max(bank, rate) - have)

    def _take_out(self) -> float:
        out = 0.0
        for name in self.ends:
            stock = self.stocks[name]
            for item in [item for item in stock if item not in self.feeds[name]]:
                out += stock.pop(item)
        return out

    def _after_tick(self, out: float) -> None:
        self.shares += self.power_share

    # EFFICIENCY_TUNING: Stops once every kind makes the same in two windows, and none is on its first few batches or still filling up.
    def _settled(self, window: int) -> bool:
        before, now = self.before, {kind: pace.rate(window) for kind, pace in self.made.items()}
        self.before = now
        if before is None or any(abs(rate - before[kind]) > self.SAME * max(rate, before[kind]) for kind, rate in now.items()):
            return False
        return not any(
            pace.waits(window) and pace.batches < self.BATCHES or not pace.busy and self._filling(*kind)
            for kind, pace in self.made.items()
        )

    def _filling(self, name: str, place: int) -> bool:
        stock, held = self.stocks[name], self.held[name]
        short = [item for item, qty in self.works[name][place].inputs if stock.get(item, 0.0) < qty]
        return bool(short) and all(stock.get(item, 0.0) > held.get(item, 0.0) + EPS for item in short)

    def _start_counting(self) -> None:
        super()._start_counting()
        self.made = {
            (name, place): Pace(going=(name, place) in self.made and self.made[name, place].going)
            for name, works in self.works.items() for place in range(len(works))
        }
        self.used: defaultdict[str, float] = defaultdict(float)
        self.byproducts: defaultdict[str, float] = defaultdict(float)
        self.wanted = self.coal_made = self.shares = 0.0
        self.short: defaultdict[tuple[str, int], defaultdict[str, float]] = defaultdict(lambda: defaultdict(float))
        self.blocked: defaultdict[tuple[str, int], int] = defaultdict(int)

    # INFO: Records which buildings are waiting on an input or are full.
    def _look(self, name: str, place: int, work: Work, stock: Mapping[str, float], waits: tuple[str, float] | None) -> None:
        if stock.get(work.outputs[0][0], 0.0) >= work.storage - EPS:
            self.blocked[name, place] += 1
        if waits:
            item, lost = waits
            self.short[name, place][item] += lost

    def _result(self, window: int) -> CopyRun:
        looks = max(self.looks, 1)
        kinds, items = [], {}
        check = lambda item: items.setdefault(item, ItemCheck(item))
        names = game_buildings()
        for name, pairs in self.kinds.items():
            for place, (building, work) in enumerate(pairs):
                item, full = next(iter(work.gives.items()))
                kind = KindRun(
                    name, building, item, work.count, self.made[name, place].rate(window), full,
                    {short: lost / looks for short, lost in self.short[name, place].items()},
                    self.blocked[name, place] / looks,
                )
                kinds.append(kind)
                made = check(item)
                made.made_full += full
                made.made += kind.made
                if not made.maker or full / work.count > made.each:
                    made.maker, made.each = names.get(building, (building, ()))[0], full / work.count
                for needed, need in work.takes.items():
                    check(needed).used_full += need
        for item, amount in self.used.items():
            check(item).used = amount / window
        for item, amount in self.byproducts.items():
            check(item).made += amount / window

        links = []
        for item, pairs in self.wires.items():
            carried = self.networks[item].carried
            for (link, wire), amount in zip(pairs, carried):
                links.append(LinkRun(link, amount / window, wire.limit))
                if link.source in self.ends:
                    check(item).taken_in += amount / window
                    check(item).in_limit += wire.limit
                elif link.target in self.ends:
                    check(item).sent_out += amount / window
        multiplier = self.switch.energy_multiplier
        return CopyRun(
            ticks=self.tick, kinds=kinds, links=links, items=items,
            power_used=(self.wanted / window + self.beacon_energy) * multiplier,
            power_made=self.coal_made / window + self.solar,
            power_share=self.shares / window,
            skipped=self.skipped,
        )


@dataclass(frozen=True)
class Change:
    parcel: str
    item: str
    way: str
    links: int = 0
    lanes: int = 0
    other: str = ""
    why_not: str = ""


# INFO: Suggests more links or lanes where a link is too small, then keeps only the changes that help.
def improve(plan: FactoryPlan, switch: Selector, rounds: int = 6, **given) -> tuple[FactoryPlan, list[Change]]:
    start = plan
    changes: list[Change] = []
    tried: set[tuple[str, str, str]] = set()
    for _ in range(rounds):
        sim = CopySim(plan, switch, **given)
        shorts = [short for short in sim.Shorts() if (short.parcel, short.item, short.way) not in tried]
        if not shorts:
            break
        for short in shorts:
            tried.add((short.parcel, short.item, short.way))
            port = short.parcel, short.way, short.item
            mine = port_links(plan.every_link, *port)
            if not mine:
                changes.append(Change(short.parcel, short.item, short.way, why_not="it has no link of this item to add to"))
                continue
            other = mine[0].other(short.way)
            more, lanes = plan.MoreLinks(*port, short.more), sim.Lanes(short)
            if len(more) < short.more and lanes:
                plan = plan.With(with_lanes(plan.every_link, mine, lanes[0]))
                changes.append(Change(short.parcel, short.item, short.way, lanes=lanes[0], other=other))
                continue
            parcel = plan.parcels[short.parcel]
            full = parcel.links - plan.Used(short.parcel) < short.more
            plan = plan.With(plan.every_link + more)
            changes += [Change(short.parcel, short.item, short.way, links=1, other=link.other(short.way)) for link in more]
            if len(more) < short.more:
                changes.append(Change(short.parcel, short.item, short.way, other=other, why_not=(
                    f"no links free on {parcel.name}" if full
                    else "the game allows one link to each node, and only another node with this item can add to it"
                )))
    plan, changes = _untangle(plan, switch, changes, given)
    return _proven(start, switch, changes, given)


# EFFICIENCY_TUNING: Short runs are enough to compare two versions of a copy.
TRIAL_TICKS = 800


# INFO: Tries removing each node-to-node link and keeps the removal that raises output most, while one still helps.
def _untangle(plan: FactoryPlan, switch: Selector, changes: list[Change], given: Mapping) -> tuple[FactoryPlan, list[Change]]:
    def sent(trial: FactoryPlan) -> float:
        return _sent(trial, switch, given)

    best = sent(plan)
    for _ in range(3):
        nodes = {name for name, parcel in plan.parcels.items() if parcel.kind == "node"}
        between = list(dict.fromkeys(link for link in plan.links if link.source in nodes and link.target in nodes))
        tried = [(sent(cut), link, cut) for link in between for cut in [plan.With([other for other in plan.every_link if other != link])]]
        if not tried:
            break
        top, link, cut = max(tried, key=lambda trial: trial[0])
        if top <= best * 1.005 + EPS:
            break
        count = plan.every_link.count(link)
        changes.append(Change(link.source, link.item, "out", links=-count, other=link.target))
        plan, best = cut, top
    return plan, changes


def _sent(plan: FactoryPlan, switch: Selector, given: Mapping) -> float:
    return sum(check.sent_out for check in CopySim(plan, switch, **given).Run(TRIAL_TICKS).items.values())


# EFFICIENCY_TUNING: A change must raise output by at least 0.5% to be kept.
PROVEN = 0.005


# INFO: Drops any change that doesn't raise output with the real input, so no links are added for ore that isn't there.
def _proven(start: FactoryPlan, switch: Selector, changes: list[Change], given: Mapping) -> tuple[FactoryPlan, list[Change]]:
    kept = [change for change in changes if not change.why_not]
    best = _sent(_apply(start, kept), switch, given)
    for place in range(len(kept) - 1, -1, -1):
        trial = kept[:place] + kept[place + 1:]
        if _sent(_apply(start, trial), switch, given) >= best * (1 - PROVEN) - EPS:
            kept = trial
    plan = _apply(start, kept)
    advice = [change for change in changes if change.why_not]
    if advice:
        now = _made(CopySim(plan, switch, **given).Run(TRIAL_TICKS))
        opened = _made(CopySim(plan, switch, open_links=True, **given).Run(TRIAL_TICKS))
        advice = [change for change in advice if opened[change.parcel] > now[change.parcel] * (1 + PROVEN) + EPS]
    return plan, [change for change in changes if change in kept or change in advice]


def _made(run: CopyRun) -> defaultdict[str, float]:
    made: defaultdict[str, float] = defaultdict(float)
    for kind in run.kinds:
        made[kind.parcel] += kind.made
    return made


# INFO: Applies suggested changes to a copy: links added or removed, lanes set.
def _apply(plan: FactoryPlan, changes: list[Change]) -> FactoryPlan:
    links = plan.every_link
    for change in changes:
        mine = port_links(links, change.parcel, change.way, change.item)
        if change.links > 0:
            lanes = max((link.lanes for link in mine), default=1)
            links = links + [linked(change.parcel, change.way, change.item, change.other, lanes)]
        elif change.links < 0:
            links = without(links, change.parcel, change.other, change.item)
        if change.lanes:
            links = with_lanes(links, mine, change.lanes)
    return plan.With(links)


# INFO: Applies the edits made on the page: building counts, added and removed links, link counts and lanes.
def edit(plan: FactoryPlan, changes: Mapping) -> FactoryPlan:
    parcels = dict(plan.parcels)
    for name, buildings in (changes.get("buildings") or {}).items():
        if name in parcels:
            counts = tuple((str(building), require_whole(f"'{building}' in {parcels[name].name}", count, minimum=0))
                           for building, count in buildings)
            parcels[name] = replace(parcels[name], buildings=tuple(pair for pair in counts if pair[1]))
    links = plan.every_link
    for source, target, item in changes.get("add") or []:
        port = (target, "in", item) if target in parcels else (source, "out", item)
        lanes = max((link.lanes for link in port_links(links, *port)), default=1)
        if not any((link.source, link.target, link.item) == (source, target, item) for link in links):
            links = links + [PlannedLink(source, target, item, lanes)]
    for name, wanted in (changes.get("links") or {}).items():
        for port, count in wanted.items():
            way, _, item = port.partition(":")
            mine = port_links(links, name, way, item)
            count = require_whole(f"Links of {item}", count, minimum=0)
            if mine and count > len(mine):
                links = links + plan.With(links).MoreLinks(name, way, item, count - len(mine))
            elif count < len(mine):
                links = list(links)
                for link in mine[count:]:
                    links.remove(link)
    for name, wanted in (changes.get("lanes") or {}).items():
        for port, lanes in wanted.items():
            way, _, item = port.partition(":")
            lanes = require_whole(f"Lanes of {item}", lanes, minimum=1)
            links = with_lanes(links, port_links(links, name, way, item), lanes)
    for source, target, item in changes.get("cut") or []:
        links = without(links, source, target, item)
    changed = plan.With(links)
    changed.parcels = parcels
    return changed
